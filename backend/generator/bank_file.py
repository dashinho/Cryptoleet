"""export-bank and import-bank: one JSON file with every approved problem, its programs and its tests.
It lets a bank be shared without an API key. bank-seed/starter-bank.json is such a file."""
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from django.db import transaction
from pydantic import Field, ValidationError

from core import strict_json
from core.text import well_formed
from core.times import iso
from generator.bank import TestFile, read_test, sha256, write_tests
from generator.package import CamelModel, first_problem
from problems.models import GenerationBatch, Problem, ProblemProgram, TestCase

Uuid = Annotated[UUID, Field(strict=False)]  # JSON has it as text
Positive = Annotated[int, Field(gt=0)]


class Batch(CamelModel):
    id: Uuid
    model: str
    prompt_version: str


class Program(CamelModel):
    kind: Literal["reference", "brute_force", "test_generator", "validator"]
    lang: str
    source: str


class Test(CamelModel):
    kind: Literal["sample", "hidden"]
    ordinal: Positive
    input: str
    output: str
    gen_seed: int | None
    gen_size: int | None


class BankProblem(CamelModel):
    id: Uuid
    batch: Batch
    generation_seed: int
    title: Annotated[str, Field(min_length=1)]
    statement_md: Annotated[str, Field(min_length=1)]
    tags: list[str]
    time_limit_ms: Positive
    memory_limit_mb: Positive
    estimated_difficulty: int
    difficulty_note: str | None
    reviewed_by: str | None
    reviewed_at: Annotated[datetime, Field(strict=False)] | None
    programs: list[Program]
    tests: Annotated[list[Test], Field(min_length=1)]


class BankFile(CamelModel):
    format: Literal["cryptoleet-bank"]
    version: Literal[1]
    exported_at: str
    problems: list[BankProblem]


def export_bank(bank: Path) -> dict:
    problems = []
    for p in Problem.objects.filter(status="approved").select_related("batch").order_by("created_at"):
        tests = []
        for t in TestCase.objects.filter(problem=p).order_by("kind", "ordinal"):
            given, expected = read_test(bank, t.input_path), read_test(bank, t.output_path)
            if sha256(given.encode()) != t.input_sha256 or sha256(expected.encode()) != t.output_sha256:
                raise ValueError(f"test file changed on disk since approval: {t.input_path}")
            tests.append({"kind": t.kind, "ordinal": t.ordinal, "input": given, "output": expected, "genSeed": t.gen_seed, "genSize": t.gen_size})
        problems.append(
            {
                "id": str(p.id),
                "batch": {"id": str(p.batch.id), "model": p.batch.model, "promptVersion": p.batch.prompt_version},
                "generationSeed": p.generation_seed,
                "title": p.title,
                "statementMd": p.statement_md,
                "tags": p.tags,
                "timeLimitMs": p.time_limit_ms,
                "memoryLimitMb": p.memory_limit_mb,
                "estimatedDifficulty": p.estimated_difficulty,
                "difficultyNote": p.difficulty_note,
                "reviewedBy": p.reviewed_by,
                "reviewedAt": iso(p.reviewed_at) if p.reviewed_at else None,
                "programs": [{"kind": g.kind, "lang": g.lang, "source": g.source} for g in ProblemProgram.objects.filter(problem=p).order_by("kind")],
                "tests": tests,
            }
        )
    return {"format": "cryptoleet-bank", "version": 1, "exportedAt": iso(datetime.now(timezone.utc)), "problems": problems}


def import_bank(bank: Path, raw) -> tuple[int, int]:
    """(added, already there). Importing the same file again is harmless: ids are kept, existing rows
    stay as they are (a retired problem stays retired), and the test files are written again."""
    try:
        data = BankFile.model_validate(raw)
    except ValidationError as err:
        raise ValueError(f"not a valid bank file: {first_problem(err)}") from None
    added = 0
    for p in data.problems:
        # Files first: the rows refer to them.
        rows = write_tests(bank, p.id, [TestFile(**t.model_dump()) for t in p.tests])
        added += _import_rows(p, rows)
    return added, len(data.problems) - added


@transaction.atomic
def _import_rows(p: BankProblem, rows: list[TestCase]) -> bool:
    """False if the problem was already there."""
    if Problem.objects.filter(id=p.id).exists():
        for r in rows:  # keep the hashes in step with the files just written
            TestCase.objects.filter(problem_id=p.id, kind=r.kind, ordinal=r.ordinal).update(input_sha256=r.input_sha256, output_sha256=r.output_sha256)
        return False
    GenerationBatch.objects.bulk_create([GenerationBatch(**p.batch.model_dump())], ignore_conflicts=True)
    fields = p.model_dump(exclude={"batch", "programs", "tests"})
    Problem.objects.create(batch_id=p.batch.id, status="approved", **fields)
    ProblemProgram.objects.bulk_create(ProblemProgram(problem_id=p.id, **g.model_dump()) for g in p.programs)
    TestCase.objects.bulk_create(rows)
    return True


def export_to(bank: Path, file: Path) -> int:
    data = export_bank(bank)
    file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8", newline="")
    return len(data["problems"])


def import_from(bank: Path, file: Path) -> tuple[int, int]:
    return import_bank(bank, strict_json.loads(well_formed(file.read_text(encoding="utf-8"))))
