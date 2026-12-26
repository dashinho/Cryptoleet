"""Test doubles. No program is executed here: the fake judge finds a program by its text and answers
with a Python model of what it would print."""
from generator.judge import CompileOutcome, ProgramRun, RunLimits, RunOutcome, RunResult

PROGRAMS = {
    "reference": "# reference: print(sum(map(int, open(0).read().split()[1:])))",
    "bruteForce": "# brute force: add numbers one by one",
    "testGenerator": "# test generator: random list from seed, size",
    "validator": "# validator: n then n integers",
}


def package(**changes) -> dict:
    """A valid package for "sum of a list"."""
    return {
        "title": "Sum of a List",
        "statementMd": "## Input\nn, then n integers.\n\n## Output\nTheir sum.\n\n## Constraints\n1 <= n <= 200000\n\n## Examples\n```\n3\n1 2 3\n```\n",
        "tags": ["implementation"],
        "estimatedDifficulty": 1500,
        "difficultyNote": "Straightforward, but the large n needs a linear scan.",
        "samples": [{"input": "3\n1 2 3\n", "output": "6\n"}, {"input": "2\n-5 5\n", "output": "0\n"}],
        "testSizes": {"small": 8, "medium": 1000, "large": 200000},
        "programs": dict(PROGRAMS),
    } | changes


def ok(stdout: str, ms: int = 10) -> RunOutcome:
    return RunOutcome(status="OK", exitCode=0, timeMs=ms, stdout=stdout)


CRASH = RunOutcome(status="RE", exitCode=1, timeMs=5, stderr="Traceback")


def total(run: ProgramRun) -> str:
    return f"{sum(map(int, run.stdin.split()[1:]))}\n"


def reference(run: ProgramRun, limits: RunLimits) -> RunOutcome:
    return ok(total(run), 300)


def brute_force(run: ProgramRun, limits: RunLimits) -> RunOutcome:
    """Quadratic: fine on small inputs, too slow on the large ones."""
    ms = 60_000 if int(run.stdin.split()[0]) > 10_000 else 20
    return RunOutcome(status="TLE", timeMs=limits.time_ms) if ms > limits.time_ms else ok(total(run), ms)


def test_generator(run: ProgramRun, limits: RunLimits) -> RunOutcome:
    seed, size = map(int, run.args)
    return ok(f"{size}\n{' '.join(str((seed * 31 + i * 7) % 100) for i in range(min(size, 50)))}\n")


test_generator.__test__ = False


def validator(run: ProgramRun, limits: RunLimits) -> RunOutcome:
    lines = run.stdin.split("\n")
    good = len(lines) == 3 and lines[0].isdigit() and all(part.lstrip("-").isdigit() for part in lines[1].split())
    return ok("") if good else RunOutcome(status="RE", exitCode=1, timeMs=5, stderr="bad input")


class FakeJudge:
    def __init__(self, **changes):
        """FakeJudge(reference=…) replaces what one program does."""
        behaviours = {"reference": reference, "bruteForce": brute_force, "testGenerator": test_generator, "validator": validator}
        self.programs = {PROGRAMS.get(name, name): do for name, do in (behaviours | changes).items()}
        self.jobs = []
        self.broken: set[str] = set()

    def run(self, lang, code, limits, runs) -> RunResult:
        self.jobs.append((lang, code, limits, runs))
        if code in self.broken:
            return RunResult(compile=CompileOutcome(ok=False, output="SyntaxError: invalid syntax"), runs=[])
        return RunResult(compile=CompileOutcome(ok=True), runs=[self.programs[code](r, limits) for r in runs])

    def limits_of(self, code: str) -> list[RunLimits]:
        return [limits for _, c, limits, runs in self.jobs if c == code and runs]


class FakeDrafter:
    """Returns the scripted drafts in order; an exception is raised."""

    model = "fake-model"
    prompt_version = "v1"

    def __init__(self, *script):
        self.script = list(script)
        self.requests = []

    def draft(self, request):
        self.requests.append(request)
        draft = self.script.pop(0)
        if isinstance(draft, Exception):
            raise draft
        return draft
