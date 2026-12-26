import pytest

from worker.judge import Deps
from worker.sandbox import Outcome


@pytest.fixture
def bank(tmp_path):
    folder = tmp_path / "bank" / "p"
    folder.mkdir(parents=True)
    for n, (given, expected) in enumerate([("1 2", "3"), ("10 -4", "6"), ("1000000000 1000000000", "2000000000")], 1):
        (folder / f"{n}.in").write_text(f"{given}\n")
        (folder / f"{n}.out").write_text(f"{expected}\n")
    (tmp_path / "bank" / "SECRET").write_text("expected answers live here")
    return tmp_path / "bank"


@pytest.fixture
def make_deps(bank, tmp_path):
    (tmp_path / "boxes").mkdir()
    return lambda sandbox: Deps(str(bank), str(tmp_path / "boxes"), 256, sandbox)


@pytest.fixture
def scripted(make_deps):
    """A fake sandbox. The compile step succeeds unless told otherwise; each run then takes the next
    outcome. `deps.sandbox.runs` lists what was asked."""

    def make(*outcomes, compiled=Outcome(exit_code=0)):
        left = list(outcomes)
        runs = []

        def sandbox(run):
            runs.append(run)
            return compiled if run.writable else left.pop(0)

        sandbox.runs = runs
        return make_deps(sandbox)

    return make
