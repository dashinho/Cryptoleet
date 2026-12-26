"""One `generate` run: a batch of drafts, each checked by the gates."""
import secrets
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from generator import bank
from generator.bank import TestFile
from generator.gates import GateFailure, run_gates
from generator.judge import JudgeError, JudgeRunner
from generator.llm import DraftError, Drafter, DraftRequest
from generator.package import MalformedPackage, parse_package
from problems.models import GenerationBatch


@dataclass
class Summary:
    batch_id: str
    accepted: list[str] = field(default_factory=list)
    rejected_by_gate: Counter[int] = field(default_factory=Counter)
    malformed: int = 0  # not the shape or the sizes we asked for
    errors: list[str] = field(default_factory=list)  # the model or the judge failed


def random_seed() -> int:
    return secrets.randbelow(2**31 - 2) + 1


def generate_batch(
    drafter: Drafter,
    judge: JudgeRunner,
    bank_dir: Path,
    topic: str,
    difficulty: int,
    count: int,
    log: Callable[[str], None] = lambda line: None,
    seed: Callable[[], int] = random_seed,
) -> Summary:
    batch = GenerationBatch.objects.create(model=drafter.model, prompt_version=drafter.prompt_version)
    batch.refresh_from_db()
    summary = Summary(str(batch.id))
    for i in range(1, count + 1):
        variation = seed()
        log(f'draft {i}/{count}: asking {drafter.model} (topic "{topic}", difficulty {difficulty})')
        try:
            package = parse_package(drafter.draft(DraftRequest(topic, difficulty, variation)))
        except DraftError as err:
            summary.errors.append(f"draft {i}: {err}")
            log(f"  failed: {err}")
            if err.fatal:
                log("  stopping: the remaining drafts would fail the same way")
                break
            continue
        except MalformedPackage as err:
            summary.malformed += 1
            log(f"  malformed package: {err}")
            continue

        problem = bank.insert_draft(batch, variation, package)
        log(f'  "{package.title}" ({problem.id}): running gates')
        try:
            passed = run_gates(package, judge)
        except JudgeError as err:
            bank.mark_rejected(problem, None, f"not validated: {err}")
            summary.errors.append(f"draft {i}: {err}")
            log(f"  judge unavailable: {err}")
            continue
        except GateFailure as failure:
            bank.mark_rejected(problem, failure.gate, failure.note)
            summary.rejected_by_gate[failure.gate] += 1
            log(f"  rejected at gate {failure.gate}: {failure.note}")
            continue

        tests = [TestFile("sample", n, s.input, s.output) for n, s in enumerate(package.samples, 1)]
        tests += [TestFile("hidden", n, t.input, t.output, t.seed, t.size) for n, t in enumerate(passed.hidden, 1)]
        bank.mark_pending_review(problem, passed.time_limit_ms, passed.memory_limit_mb, bank.write_tests(bank_dir, problem.id, tests))
        summary.accepted.append(str(problem.id))
        skipped = f" (gate {', '.join(map(str, passed.skipped))} skipped)" if passed.skipped else ""
        log(f"  passed{skipped}; time limit {passed.time_limit_ms} ms; waiting for review")
    return summary
