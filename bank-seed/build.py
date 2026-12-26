"""Builds starter-bank.json from the problems/ folder.

Each problems/<n>-<slug>/ folder holds meta.json, statement.md and four Python programs:
reference.py, brute.py, gen.py (`gen.py <seed> <size>`) and validator.py. They follow the
same rules as LLM-generated problems (backend/generator/llm.py), and this script runs
checks in the spirit of the generator's gates, on this machine rather than in the sandbox:

  - the validator accepts every sample and every generated input;
  - the reference and the brute force agree on 30 small inputs and on every small and
    medium hidden test;
  - each sample appears verbatim in the statement's Examples.

Expected outputs come from the reference. The output file is deterministic, so rebuilding
an unchanged bank gives an identical file.

Usage: python bank-seed/build.py      (Python 3.10+, standard library only)
"""

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "starter-bank.json"
BATCH = {"id": "0b5e7c3a-2d19-4f8e-a6b4-c1d2e3f4a500", "model": "hand-written", "promptVersion": "starter-v1"}
REVIEWED_BY = "cryptoleet-team"
REVIEWED_AT = "2026-12-05T00:00:00.000Z"
CROSS_CHECK_SEEDS = range(1001, 1031)


def run(program: Path, args=(), stdin="", timeout=30.0):
    started = time.perf_counter()
    p = subprocess.run(
        [sys.executable, "-I", str(program), *map(str, args)],
        input=stdin.encode(),
        capture_output=True,
        timeout=timeout,
    )
    elapsed = time.perf_counter() - started
    if p.returncode != 0 and program.name != "validator.py":
        raise SystemExit(f"{program} failed (exit {p.returncode}): {p.stderr.decode()[-500:]}")
    return p.returncode, p.stdout.decode().replace("\r\n", "\n"), elapsed


def tokens(s: str):
    return s.split()


def build_problem(folder: Path, index: int):
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    statement = (folder / "statement.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    prog = {name: folder / f"{name}.py" for name in ("reference", "brute", "gen", "validator")}
    sizes = meta["sizes"]

    def check_input(text: str, what: str):
        code, _, _ = run(prog["validator"], stdin=text)
        if code != 0:
            raise SystemExit(f"{folder.name}: validator rejected {what}")

    def solve(text: str, what: str, brute: bool):
        _, out, secs = run(prog["reference"], stdin=text)
        if brute:
            _, expected, _ = run(prog["brute"], stdin=text, timeout=120)
            if tokens(out) != tokens(expected):
                raise SystemExit(f"{folder.name}: reference and brute force disagree on {what}:\n{text[:300]}")
        return out, secs

    tests = []
    for i, text in enumerate(meta["samples"], start=1):
        check_input(text, f"sample {i}")
        out, _ = solve(text, f"sample {i}", brute=True)
        for part in (text, out):
            if f"```\n{part}```" not in statement:
                raise SystemExit(f"{folder.name}: sample {i} is not in the statement verbatim:\n{part}")
        tests.append({"kind": "sample", "ordinal": i, "input": text, "output": out, "genSeed": None, "genSize": None})

    for seed in CROSS_CHECK_SEEDS:
        _, text, _ = run(prog["gen"], (seed, sizes["small"]))
        check_input(text, f"cross-check seed {seed}")
        solve(text, f"cross-check seed {seed}", brute=True)

    specs = [(s, sizes["small"]) for s in (1, 2, 3)] + [(s, sizes["medium"]) for s in (101, 102, 103)]
    specs += [(s, sizes["large"]) for s in (201, 202)]
    slowest = 0.0
    seen = set()
    ordinal = 0
    for seed, size in specs:
        _, text, _ = run(prog["gen"], (seed, size))
        if text in seen:
            continue
        seen.add(text)
        check_input(text, f"hidden seed {seed}")
        out, secs = solve(text, f"hidden seed {seed}", brute=size <= sizes["medium"])
        slowest = max(slowest, secs)
        ordinal += 1
        tests.append({"kind": "hidden", "ordinal": ordinal, "input": text, "output": out, "genSeed": seed, "genSize": size})

    hidden_bytes = sum(len(t["input"]) for t in tests if t["kind"] == "hidden")
    print(f"  {meta['title']}: {ordinal} hidden tests, {hidden_bytes // 1024} KiB, slowest reference {slowest * 1000:.0f} ms (limit {meta['timeLimitMs']} ms)")
    return {
        "id": meta["id"],
        "batch": BATCH,
        "generationSeed": index,
        "title": meta["title"],
        "statementMd": statement.strip() + "\n",
        "tags": meta["tags"],
        "timeLimitMs": meta["timeLimitMs"],
        "memoryLimitMb": meta["memoryLimitMb"],
        "estimatedDifficulty": meta["estimatedDifficulty"],
        "difficultyNote": meta["difficultyNote"],
        "reviewedBy": REVIEWED_BY,
        "reviewedAt": REVIEWED_AT,
        "programs": [
            {"kind": kind, "lang": "python3", "source": prog[name].read_text(encoding="utf-8").replace("\r\n", "\n")}
            for kind, name in (("reference", "reference"), ("brute_force", "brute"), ("test_generator", "gen"), ("validator", "validator"))
        ],
        "tests": tests,
    }


def main():
    folders = sorted(p for p in (ROOT / "problems").iterdir() if p.is_dir())
    print(f"building {len(folders)} problems")
    problems = [build_problem(f, i) for i, f in enumerate(folders, start=1)]
    ids = [p["id"] for p in problems]
    if len(set(ids)) != len(ids):
        raise SystemExit("two problems share an id")
    bank = {"format": "cryptoleet-bank", "version": 1, "exportedAt": REVIEWED_AT, "problems": problems}
    OUT.write_text(json.dumps(bank, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT.parent)} ({OUT.stat().st_size // 1024} KiB)")


if __name__ == "__main__":
    main()
