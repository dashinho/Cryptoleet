"""The problem bank: rows in PostgreSQL and test files under BANK_DIR.

Tests are written once, when a problem passes the gates, and never change after that. The database has
their paths (relative to BANK_DIR) and SHA-256 hashes."""
import hashlib
from pathlib import Path
from typing import NamedTuple

from django.db import transaction
from django.db.models.functions import Now

from generator.gates import LANG, MEMORY_LIMIT_MB
from generator.package import ProblemPackage
from problems.models import Problem, ProblemProgram, TestCase


class TestFile(NamedTuple):
    __test__ = False  # not a pytest class
    kind: str  # "sample" or "hidden"
    ordinal: int
    input: str
    output: str
    gen_seed: int | None = None
    gen_size: int | None = None


class ReviewError(Exception):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def bank_path(bank: Path, relative: str) -> Path:
    """The full path of a bank file, refusing anything outside the bank."""
    root = bank.resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"path escapes the bank: {relative}")
    return path


def read_test(bank: Path, relative: str) -> str:
    return bank_path(bank, relative).read_bytes().decode()  # bytes: text mode would change \r\n


def write_tests(bank: Path, problem_id, tests: list[TestFile]) -> list[TestCase]:
    """Writes <problem id>/<kind>/NN.in and NN.out, and returns the rows to store."""
    rows = []
    for t in tests:
        base = f"{problem_id}/{t.kind}/{t.ordinal:02}"
        given, expected = t.input.encode(), t.output.encode()
        bank_path(bank, base).parent.mkdir(parents=True, exist_ok=True)
        bank_path(bank, f"{base}.in").write_bytes(given)
        bank_path(bank, f"{base}.out").write_bytes(expected)
        rows.append(
            TestCase(
                problem_id=problem_id,
                kind=t.kind,
                ordinal=t.ordinal,
                input_path=f"{base}.in",
                output_path=f"{base}.out",
                input_sha256=sha256(given),
                output_sha256=sha256(expected),
                gen_seed=t.gen_seed,
                gen_size=t.gen_size,
            )
        )
    return rows


@transaction.atomic
def insert_draft(batch, seed: int, package: ProblemPackage) -> Problem:
    """Stores a draft and its four programs, as `validating`."""
    problem = Problem.objects.create(
        batch=batch,
        generation_seed=seed,
        status="validating",
        title=package.title,
        statement_md=package.statement_md,
        tags=package.tags,
        time_limit_ms=0,  # gate 5 decides
        memory_limit_mb=MEMORY_LIMIT_MB,
        estimated_difficulty=package.estimated_difficulty,
        difficulty_note=package.difficulty_note,
    )
    ProblemProgram.objects.bulk_create(ProblemProgram(problem=problem, kind=kind, lang=LANG, source=source) for kind, source in package.programs.model_dump().items())
    return problem


def mark_rejected(problem: Problem, gate: int | None, note: str) -> None:
    Problem.objects.filter(id=problem.id).update(status="rejected", failed_gate=gate, failure_note=note[:2000])


@transaction.atomic
def mark_pending_review(problem: Problem, time_limit_ms: int, memory_limit_mb: int, tests: list[TestCase]) -> None:
    TestCase.objects.bulk_create(tests)
    Problem.objects.filter(id=problem.id).update(status="pending_review", time_limit_ms=time_limit_ms, memory_limit_mb=memory_limit_mb)


def review(problem_id, decision: str, by: str, note: str | None) -> None:
    """Approves or rejects a problem that waits for review."""
    changed = Problem.objects.filter(id=problem_id, status="pending_review").update(status=decision, reviewed_by=by, reviewed_at=Now(), review_note=note)
    if not changed:
        problem = Problem.objects.filter(id=problem_id).first()
        raise ReviewError(f"problem {problem_id} is {problem.status}, not pending_review" if problem else f"no problem {problem_id}")


def retire(**which) -> int:
    """Takes problems out of races. They are never deleted: match history refers to them."""
    return Problem.objects.filter(status__in=["approved", "pending_review"], **which).update(status="retired")
