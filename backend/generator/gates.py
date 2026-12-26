"""The six gates every draft must pass before a person reviews it.

1. all four programs compile
2. the validator accepts every sample and every generated input
3. the reference prints the sample outputs of the statement
4. the reference and the brute force agree on 30 small inputs
5. the reference solves every hidden test; its slowest run sets the time limit
6. the brute force is too slow for the large tests (only from difficulty 1400)

Every program runs through the JudgeRunner, that is in the judge's sandbox. Nothing runs here."""
import math
from dataclasses import dataclass
from typing import NamedTuple

from core.text import JS_WHITESPACE
from generator.judge import JudgeRunner, ProgramRun, RunLimits, RunOutcome
from generator.package import ProblemPackage, TestSizes

LANG = "python3"
MEMORY_LIMIT_MB = 256
MAX_INPUT_BYTES = 1024 * 1024
NOT_TRIVIAL_FROM = 1400  # below it, a simple solution may be the intended one
MEASURE = RunLimits(time_ms=10_000, memory_mb=512)  # generous; gate 5 finds the real limit

_SPACES = str.maketrans(dict.fromkeys(JS_WHITESPACE, " "))


class TestSpec(NamedTuple):
    __test__ = False  # not a pytest class
    seed: int
    size: int


class HiddenTest(NamedTuple):
    seed: int
    size: int
    input: str
    output: str


@dataclass(frozen=True)
class Passed:
    time_limit_ms: int
    memory_limit_mb: int
    hidden: list[HiddenTest]
    skipped: list[int]  # gates that don't apply to this problem


class GateFailure(Exception):
    def __init__(self, gate: int, note: str):
        super().__init__(note)
        self.gate = gate
        self.note = note


def hidden_specs(sizes: TestSizes) -> list[TestSpec]:
    """The hidden tests in judging order: small ones first, so that a wrong program fails quickly."""
    return [TestSpec(seed, size) for seeds, size in (((1, 2, 3), sizes.small), ((101, 102, 103), sizes.medium), ((201, 202, 203, 204), sizes.large)) for seed in seeds]


def cross_check_specs(sizes: TestSizes) -> list[TestSpec]:
    return [TestSpec(1001 + i, sizes.small) for i in range(30)]


def compute_time_limit(slowest_ms: int) -> int | None:
    """3 x the slowest reference run, rounded up to 100 ms, at least 1 s. None if that is over 5 s."""
    limit = math.ceil(3 * slowest_ms / 100) * 100
    return None if limit > 5000 else max(1000, limit)


def tokens(text: str) -> list[str]:
    return [t for t in text.translate(_SPACES).split(" ") if t]


def blank(text: str) -> bool:
    return not text.strip(JS_WHITESPACE)


def short(text: str, length: int = 300) -> str:
    return (f"{text[:length]}..." if len(text) > length else text).strip()


def failed(r: RunOutcome) -> bool:
    return r.status != "OK" or bool(r.exitCode)


def describe(r: RunOutcome) -> str:
    return r.status + (f" (exit {r.exitCode})" if r.exitCode else "") + (f": {short(r.stderr, 200)}" if r.stderr else "")


def run_gates(package: ProblemPackage, judge: JudgeRunner) -> Passed:
    """Raises GateFailure at the first gate that fails, and JudgeError if the judge doesn't answer."""
    programs, sizes = package.programs, package.test_sizes

    def run(gate: int, name: str, code: str, runs: list[ProgramRun], limits: RunLimits = MEASURE) -> list[RunOutcome]:
        result = judge.run(LANG, code, limits, runs)
        if not result.compile.ok:
            raise GateFailure(gate, f"{name} does not compile: {short(result.compile.output)}")
        if len(result.runs) != len(runs):
            raise GateFailure(gate, f"judge returned {len(result.runs)} results for {len(runs)} runs of {name}")
        return result.runs

    def on(inputs: list[str]) -> list[ProgramRun]:
        return [ProgramRun(stdin=text) for text in inputs]

    # Gate 1
    for name, code in (
        ("reference", programs.reference),
        ("brute force", programs.brute_force),
        ("test generator", programs.test_generator),
        ("validator", programs.validator),
    ):
        run(1, name, code, [])

    # Gate 2
    hidden, cross = hidden_specs(sizes), cross_check_specs(sizes)
    specs = hidden + cross
    inputs = []
    for spec, r in zip(specs, run(2, "test generator", programs.test_generator, [ProgramRun(args=[str(s.seed), str(s.size)]) for s in specs])):
        if failed(r):
            raise GateFailure(2, f"test generator failed for seed {spec.seed}, size {spec.size}: {describe(r)}")
        if blank(r.stdout):
            raise GateFailure(2, f"test generator printed nothing for seed {spec.seed}, size {spec.size}")
        if len(r.stdout.encode()) > MAX_INPUT_BYTES:
            raise GateFailure(2, f"input for seed {spec.seed} is over {MAX_INPUT_BYTES} bytes")
        inputs.append(r.stdout)
    samples = [s.input for s in package.samples]
    names = [f"sample {n}" for n in range(1, len(samples) + 1)] + [f"generated input (seed {s.seed})" for s in specs]
    for name, r in zip(names, run(2, "validator", programs.validator, on(samples + inputs))):
        if failed(r):
            raise GateFailure(2, f"validator rejected {name}: {describe(r)}")
    hidden_inputs, cross_inputs = inputs[: len(hidden)], inputs[len(hidden) :]

    # Gate 3
    for n, (sample, r) in enumerate(zip(package.samples, run(3, "reference", programs.reference, on(samples))), 1):
        if failed(r):
            raise GateFailure(3, f"reference failed on sample {n}: {describe(r)}")
        if tokens(r.stdout) != tokens(sample.output):
            raise GateFailure(3, f'reference output for sample {n} is "{short(r.stdout, 80)}", the statement says "{short(sample.output, 80)}"')

    # Gate 4
    expected = run(4, "reference", programs.reference, on(cross_inputs))
    simple = run(4, "brute force", programs.brute_force, on(cross_inputs))
    for spec, ref, brute in zip(cross, expected, simple):
        for name, r in (("reference", ref), ("brute force", brute)):
            if failed(r):
                raise GateFailure(4, f"{name} failed on small input (seed {spec.seed}): {describe(r)}")
        if tokens(ref.stdout) != tokens(brute.stdout):
            raise GateFailure(4, f'reference and brute force disagree on seed {spec.seed}: "{short(ref.stdout, 60)}" vs "{short(brute.stdout, 60)}"')

    # Gate 5
    answers = run(5, "reference", programs.reference, on(hidden_inputs))
    for n, (spec, r) in enumerate(zip(hidden, answers), 1):
        if failed(r):
            raise GateFailure(5, f"reference failed on hidden test {n} (seed {spec.seed}, size {spec.size}): {describe(r)}")
        if blank(r.stdout):
            raise GateFailure(5, f"reference printed nothing on hidden test {n}")
    slowest = max(r.timeMs for r in answers)
    time_limit = compute_time_limit(slowest)
    if time_limit is None:
        raise GateFailure(5, f"reference is too slow: {slowest} ms on the largest test (limit would exceed 5000 ms)")

    # Gate 6
    skipped = []
    if package.estimated_difficulty < NOT_TRIVIAL_FROM:
        skipped.append(6)
    else:
        large = [text for spec, text in zip(hidden, hidden_inputs) if spec.size == sizes.large]
        results = run(6, "brute force", programs.brute_force, on(large), RunLimits(time_limit, MEMORY_LIMIT_MB))
        if not any(r.status in ("TLE", "MLE") for r in results):
            raise GateFailure(6, f"brute force finishes every large test within {time_limit} ms, so the intended complexity doesn't matter")

    tests = [HiddenTest(spec.seed, spec.size, text, r.stdout) for spec, text, r in zip(hidden, hidden_inputs, answers)]
    return Passed(time_limit, MEMORY_LIMIT_MB, tests, skipped)
