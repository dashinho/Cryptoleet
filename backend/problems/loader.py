"""Loads a problem for a race: its row, its tests' paths and the contents of the samples."""
from pathlib import Path

from problems.models import Problem, TestCase
from races.engine.ports import Candidate, RaceProblem, TestPaths
from races.engine.selection import difficulty_band, effective_rating


def read_bank_file(bank: Path, relative: str) -> str:
    root = bank.resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"test path escapes the bank: {relative}")
    return path.read_bytes().decode("utf-8", "replace")  # bytes: text mode would change \r\n


def load_race_problem(problem_id: str, bank: Path, min_games: int) -> RaceProblem:
    p = Problem.objects.select_related("learned").get(id=problem_id)
    learned = getattr(p, "learned", None)
    tests: dict[str, list[TestPaths]] = {"sample": [], "hidden": []}
    for kind, input_path, output_path in TestCase.objects.filter(problem=p).order_by("ordinal").values_list("kind", "input_path", "output_path"):
        tests[kind].append({"input": input_path, "output": output_path})
    if not tests["hidden"]:
        raise ValueError(f"problem {problem_id} has no hidden tests")
    rating = effective_rating(Candidate(str(p.id), p.estimated_difficulty, learned and learned.rating, learned.games_played if learned else 0), min_games)
    return RaceProblem(
        id=str(p.id),
        title=p.title,
        statement_md=p.statement_md,
        limits={"timeMs": p.time_limit_ms, "memoryMb": p.memory_limit_mb},
        estimated_difficulty=p.estimated_difficulty,
        band=difficulty_band(rating),
        samples=[{name: read_bank_file(bank, path) for name, path in t.items()} for t in tests["sample"]],
        sample_tests=tests["sample"],
        hidden_tests=tests["hidden"],
    )
