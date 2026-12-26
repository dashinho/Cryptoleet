"""The whole flow on a real PostgreSQL, with a fake judge and a fake model."""
import json
import sys
from pathlib import Path

import pytest

from generator import bank, bank_file, cli
from generator.generate import generate_batch
from generator.judge import JudgeError
from generator.llm import DraftError, DraftRequest
from generator.tests.fakes import PROGRAMS, FakeDrafter, FakeJudge, ok, package
from problems.models import GenerationBatch, Problem, ProblemProgram, TestCase

pytestmark = pytest.mark.django_db
STARTER = Path(__file__).parents[3] / "bank-seed" / "starter-bank.json"


@pytest.fixture
def generate(tmp_path):
    def run(*drafts, judge=None, **options):
        return generate_batch(FakeDrafter(*drafts), judge or FakeJudge(), tmp_path, "sums", 1500, len(drafts), **options)

    return run


@pytest.fixture
def command(monkeypatch, capsys, tmp_path):
    def run(*args):
        monkeypatch.setenv("BANK_DIR", str(tmp_path))
        monkeypatch.setattr(sys, "argv", ["generator", *map(str, args)])
        try:
            code = cli.main()
        except SystemExit as stop:
            code = stop.code
        printed = capsys.readouterr()
        return code, printed.out + printed.err

    return run


def test_a_batch(tmp_path):
    wrong = "# brute force that is wrong on purpose"
    drafter = FakeDrafter(
        package(),
        {"title": "x"},
        package(title="Wrong Brute", programs=PROGRAMS | {"bruteForce": wrong}),
        DraftError("the model declined (cyber)"),
    )
    seeds = iter(range(100, 104))
    s = generate_batch(drafter, FakeJudge(**{wrong: lambda run, _: ok("-1\n")}), tmp_path, "sums", 1500, 4, seed=lambda: next(seeds))
    assert (len(s.accepted), s.rejected_by_gate, s.malformed, s.errors) == (1, {4: 1}, 1, ["draft 4: the model declined (cyber)"])
    assert drafter.requests == [DraftRequest("sums", 1500, seed) for seed in range(100, 104)]

    p = Problem.objects.get(id=s.accepted[0])
    assert (p.status, p.time_limit_ms, p.memory_limit_mb, p.generation_seed, str(p.batch_id)) == ("pending_review", 1000, 256, 100, s.batch_id)
    assert {g.kind: g.source for g in ProblemProgram.objects.filter(problem=p)}["brute_force"] == PROGRAMS["bruteForce"]
    tests = list(TestCase.objects.filter(problem=p).order_by("kind", "ordinal"))
    assert [t.kind for t in tests] == ["sample"] * 2 + ["hidden"] * 10
    first = tests[2]
    assert (first.input_path, first.gen_seed, first.gen_size) == (f"{p.id}/hidden/01.in", 1, 8)
    assert bank.sha256((tmp_path / first.output_path).read_bytes()) == first.output_sha256

    rejected = Problem.objects.get(status="rejected")
    assert (rejected.title, rejected.failed_gate) == ("Wrong Brute", 4)
    assert not TestCase.objects.filter(problem=rejected).exists()


def test_a_silent_judge_decides_nothing(generate):
    class Silent:
        def run(self, *args):
            raise JudgeError("no result from the judge within 5 ms")

    s = generate(package(), judge=Silent())
    p = Problem.objects.get()
    assert (p.status, p.failed_gate, p.failure_note) == ("rejected", None, "not validated: no result from the judge within 5 ms")
    assert s.errors and not s.rejected_by_gate


def test_a_fatal_error_stops_the_batch(generate):
    s = generate(DraftError("no balance left", fatal=True), package(), package())
    assert s.errors == ["draft 1: no balance left"] and not Problem.objects.exists()


def test_review_and_retire(generate, command):
    [pid] = generate(package()).accepted
    code, text = command("review", pid, "--programs")
    assert code == 0 and "# Sum of a List" in text and "--- hidden 2 input" in text and "hidden 3" not in text and PROGRAMS["reference"] in text
    assert command("reject", pid, "--by", "rev")[0] == 2, "a rejection needs a note"
    assert command("approve", pid, "--by", "rev") == (0, f"{pid} approved\n")
    p = Problem.objects.get(id=pid)
    assert p.status == "approved" and p.reviewed_by == "rev" and p.reviewed_at
    assert command("reject", pid, "--by", "x", "--note", "late") == (2, f"problem {pid} is approved, not pending_review\n")
    missing = "00000000-0000-4000-8000-000000000000"
    assert command("approve", missing, "--by", "x") == (2, f"no problem {missing}\n")
    assert command("retire", pid) == (0, f"{pid} retired\n")
    assert command("retire", pid) == (0, f"{pid} is not approved or pending review\n")


def test_retire_batch_and_list(generate, command):
    s = generate(package(), package())
    assert command("list", "--status", "approved") == (0, "no problems\n")
    code, text = command("list")
    assert code == 0 and f"{s.accepted[0]}  pending_review           1500  Sum of a List\n" in text
    assert command("retire-batch", s.batch_id) == (0, "2 problems retired\n")
    assert set(Problem.objects.values_list("status", flat=True)) == {"retired"}


def test_wrong_use(command):
    assert command()[0] == 2 and command("dance")[0] == 2
    assert command("--help")[0] == 0
    for args in (["--difficulty", 1500], ["--topic", " ", "--difficulty", 1500], ["--topic", "x", "--difficulty", 700], ["--topic", "x", "--difficulty", 1500, "--count", 51]):
        assert command("generate", *args)[0] == 2
    assert command("review", "not-an-id")[0] == 2 and command("list", "--status", "odd")[0] == 2


def test_export_and_import(command, tmp_path):
    """The starter bank, which the TypeScript version made, comes out exactly as it went in."""
    given = json.loads(STARTER.read_text(encoding="utf-8"))
    total = len(given["problems"])
    assert command("import-bank", STARTER) == (0, f"imported {total} problems (0 already present)\n")
    out = tmp_path / "out.json"
    assert command("export-bank", out)[0] == 0
    exported = json.loads(out.read_text(encoding="utf-8"))

    def by_id(data):
        return {p["id"]: p | {"programs": sorted(p["programs"], key=lambda g: g["kind"])} for p in data["problems"]}

    assert by_id(exported) == by_id(given)
    assert exported["exportedAt"].endswith("Z")

    # Again: nothing is added, a retired problem stays retired, and a damaged file is repaired.
    problem = given["problems"][0]
    Problem.objects.filter(id=problem["id"]).update(status="retired", title="Edited")
    test = TestCase.objects.filter(problem_id=problem["id"]).first()
    (tmp_path / test.input_path).write_text("damaged")
    assert command("import-bank", STARTER) == (0, f"imported 0 problems ({total} already present)\n")
    p = Problem.objects.get(id=problem["id"])
    assert (p.status, p.title) == ("retired", "Edited")
    assert bank.sha256((tmp_path / test.input_path).read_bytes()) == test.input_sha256


def test_a_changed_test_file_is_not_exported(generate, tmp_path):
    [pid] = generate(package()).accepted
    bank.review(pid, "approved", "rev", None)
    (tmp_path / pid / "hidden" / "01.in").write_text("changed")
    with pytest.raises(ValueError, match="changed on disk since approval"):
        bank_file.export_bank(tmp_path)


def test_line_endings_and_unicode_survive(tmp_path):
    batch = GenerationBatch.objects.create(model="m", prompt_version="1")
    p = Problem.objects.create(batch=batch, generation_seed=1, status="approved", title="é\u2028", statement_md="x", tags=[], time_limit_ms=1, memory_limit_mb=1, estimated_difficulty=1)
    TestCase.objects.bulk_create(bank.write_tests(tmp_path, p.id, [bank.TestFile("hidden", 1, "a\r\nb\r", "\ufeffé")]))
    bank_file.export_to(tmp_path, tmp_path / "bank.json")
    TestCase.objects.all().delete()
    Problem.objects.all().delete()
    assert bank_file.import_from(tmp_path, tmp_path / "bank.json") == (1, 0)
    assert (tmp_path / str(p.id) / "hidden" / "01.in").read_bytes() == b"a\r\nb\r"
    assert Problem.objects.get().title == "é\u2028"


def test_paths_and_other_files_are_refused(tmp_path):
    with pytest.raises(ValueError, match="escapes"):
        bank.bank_path(tmp_path, "../x")
    for raw in ({"format": "something-else"}, [], None):
        with pytest.raises(ValueError, match="not a valid bank file"):
            bank_file.import_bank(tmp_path, raw)
