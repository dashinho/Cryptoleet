"""Turns one job into one result: compile in the sandbox, run each test in the sandbox, compare the
outputs here. The expected outputs never enter the sandbox."""
import math
import os
import shutil
import uuid
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from worker import jobs, sandbox, strict_json
from worker.languages import LANGUAGES, Language
from worker.text import decode, same_tokens, truncate, well_formed

MB = 1024 * 1024
OUTPUT_LIMIT = 16 * MB
RETURNED_TEXT = 4096
STARTUP_ALLOWANCE_MS = 200  # starting the sandbox and the interpreter, before the program's own time
RUNTIME_OVERHEAD_MB = 64  # address space the language itself needs, on top of the problem's limit


@dataclass(frozen=True)
class Deps:
    bank_dir: str
    box_root: str
    processes: int
    sandbox: Callable[[sandbox.Run], sandbox.Outcome]


class JobError(Exception):
    """The job itself is wrong. Its message goes back to the sender."""


def handle(raw: str, deps: Deps) -> tuple[str, dict[str, Any]] | None:
    """Judges one entry of the queue: (where to reply, the result). None when there is no address to
    reply to. Never raises."""
    try:
        value = well_formed(strict_json.loads(raw))
    except ValueError:
        return None
    if not isinstance(value, dict) or not isinstance(value.get("id"), str) or not isinstance(value.get("replyTo"), str):
        return None
    try:
        result = _handle(value, deps)
    except JobError as err:
        result = {"error": str(err)}
    except Exception as err:
        result = {"error": f"judge failure: {err}"}
    kind = value.get("kind")
    return value["replyTo"], {"id": value["id"], "kind": kind if isinstance(kind, str) else "unknown", **result}


def _handle(value: dict, deps: Deps) -> dict[str, Any]:
    try:
        job = jobs.parse(value)
    except ValueError as err:
        raise JobError(f"malformed job: {err}") from None
    lang = LANGUAGES.get(job.lang)
    if not lang:
        raise JobError(f'unsupported language "{job.lang}"')
    return _judge(job, lang, deps) if isinstance(job, jobs.JudgeJob) else _run_programs(job, lang, deps)


def bank_path(bank_dir: str, relative: str) -> str:
    """The full path of a bank file, refusing anything outside the bank."""
    path = os.path.normpath(os.path.join(bank_dir, relative))
    if not path.startswith(bank_dir + os.sep):
        raise JobError(f"test path escapes the bank: {relative}")
    return path


def compile_limits(deps: Deps) -> sandbox.Limits:
    """Fixed and generous: the problem's limits are for the program, not for the compiler."""
    return sandbox.Limits(
        cpu_seconds=15,
        address_space_bytes=2048 * MB,
        stack_bytes=64 * MB,
        processes=deps.processes,
        file_size_bytes=64 * MB,
        open_files=128,
        wall_ms=20_000,
        stdout_bytes=64 * 1024,
        stderr_bytes=64 * 1024,
    )


def run_limits(deps: Deps, limits: jobs.Limits) -> sandbox.Limits:
    memory = (limits.memoryMb + RUNTIME_OVERHEAD_MB) * MB
    return sandbox.Limits(
        cpu_seconds=math.ceil(limits.timeMs / 1000) + 1,
        address_space_bytes=memory,
        stack_bytes=min(memory, 256 * MB),
        processes=deps.processes,
        file_size_bytes=16 * MB,
        open_files=64,
        wall_ms=limits.timeMs + STARTUP_ALLOWANCE_MS,
        stdout_bytes=OUTPUT_LIMIT,
        stderr_bytes=RETURNED_TEXT,
    )


def classify(o: sandbox.Outcome) -> str:
    """OK, TLE, MLE or RE.

    MLE is a guess: the limit makes allocations fail instead of killing the program. Python then raises
    MemoryError and C++ throws std::bad_alloc, which both end up on stderr. A C program that ignores a
    failed malloc usually crashes, and gets RE.
    """
    if o.timed_out:
        return "TLE"
    if o.exit_code == 0:
        return "OK"
    if o.exit_code in (128 + 9, 128 + 24):  # the CPU time limit: SIGKILL or SIGXCPU
        return "TLE"
    errors = o.stderr.lower()
    if "MemoryError" in o.stderr or "std::bad_alloc" in o.stderr or "cannot allocate memory" in errors or "out of memory" in errors:
        return "MLE"
    return "RE"


@contextmanager
def _box(deps: Deps):
    path = os.path.join(deps.box_root, str(uuid.uuid4()))
    os.makedirs(path, mode=0o700)
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def _sandbox(deps: Deps, run: sandbox.Run) -> sandbox.Outcome:
    outcome = deps.sandbox(run)
    if outcome.spawn_error is not None:
        raise RuntimeError(f"sandbox unavailable: {outcome.spawn_error}")
    return outcome


def _compile(box: str, lang: Language, code: str, deps: Deps) -> tuple[bool, str]:
    """(it worked, what the compiler said)"""
    with open(os.path.join(box, lang.source), "wb") as file:  # bytes: text mode would change \r\n
        file.write(code.encode())
    o = _sandbox(deps, sandbox.Run(box, writable=True, command=lang.compile, limits=compile_limits(deps)))
    output = truncate(o.stderr + decode(o.stdout), RETURNED_TEXT)
    if o.timed_out:
        return False, f"{output}\ncompilation timed out".strip()
    return o.exit_code == 0, output


def _judge(job: jobs.JudgeJob, lang: Language, deps: Deps) -> dict[str, Any]:
    tests = [(bank_path(deps.bank_dir, t.input), bank_path(deps.bank_dir, t.output)) for t in job.tests]
    for paths in tests:
        if not all(os.access(path, os.R_OK) for path in paths):
            raise JobError(f"missing test file for {os.path.basename(paths[0])}")

    shown: list[dict[str, Any]] = []
    passed = 0

    def result(verdict: str, **more) -> dict[str, Any]:
        return {"testsTotal": len(tests), "verdict": verdict, "testsPassed": passed, **more, **({"tests": shown} if job.includeOutput else {})}

    with _box(deps) as box:
        compiled, output = _compile(box, lang, job.code, deps)
        if not compiled:
            return result("CE", compileOutput=output)
        for input_path, output_path in tests:
            o = _sandbox(deps, sandbox.Run(box, writable=False, command=lang.run, stdin_file=input_path, limits=run_limits(deps, job.limits)))
            if o.stdout_overflow:  # more output than any answer needs
                verdict = "WA"
            elif (verdict := classify(o)) == "OK":
                with open(output_path, "rb") as file:
                    verdict = "AC" if same_tokens(o.stdout, file.read()) else "WA"
            shown.append({"passed": verdict == "AC", "stdout": truncate(decode(o.stdout), RETURNED_TEXT)})
            if verdict != "AC":
                return result(verdict)  # the first failing test decides
            passed += 1
    return result("AC")


def _run_programs(job: jobs.RunJob, lang: Language, deps: Deps) -> dict[str, Any]:
    runs = []
    with _box(deps) as box:
        compiled, output = _compile(box, lang, job.code, deps)
        for r in job.runs if compiled else []:
            o = _sandbox(deps, sandbox.Run(box, writable=False, command=[*lang.run, *r.args], stdin=r.stdin.encode(), limits=run_limits(deps, job.limits)))
            status, errors = classify(o), o.stderr
            if o.stdout_overflow:
                status, errors = "RE", f"output limit exceeded ({OUTPUT_LIMIT} bytes)\n{errors}"
            runs.append(
                {
                    "status": status,
                    "exitCode": None if o.timed_out else o.exit_code,
                    "timeMs": o.wall_ms,
                    "stdout": decode(o.stdout),
                    "stderr": truncate(errors, RETURNED_TEXT),
                }
            )
    return {"compile": {"ok": compiled, "output": output}, "runs": runs}
