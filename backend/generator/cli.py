"""The commands: python -m generator <command>. Exit codes: 0 done, 2 wrong use or refused, 1 anything
else."""
import argparse
import os
import sys
from pathlib import Path
from uuid import UUID

from core.text import JS_WHITESPACE
from generator import bank, bank_file
from generator.drafters import create_drafter
from generator.generate import generate_batch
from generator.judge import RedisJudgeRunner
from generator.llm import DraftError
from problems.models import Problem, ProblemProgram, TestCase

STATUSES = ["validating", "rejected", "pending_review", "approved", "retired"]
CHECK = "Check: the statement is clear, each input has exactly one correct output, and it isn't a near-duplicate of a bank problem."
ENVIRONMENT = """environment: DATABASE_URL, BANK_DIR, and for generate also REDIS_URL and ANTHROPIC_API_KEY or
DEEPSEEK_API_KEY. Optional: LLM_PROVIDER, ANTHROPIC_MODEL, DEEPSEEK_MODEL, JUDGE_TIMEOUT_MS
(default 120000)."""


class UsageError(Exception):
    pass


def env(name: str) -> str:
    if value := os.environ.get(name):
        return value
    raise UsageError(f"{name} is not set (see .env.example)")


def whole(low: int, high: int):
    def parse(text: str) -> int:
        try:
            value = int(text)
        except ValueError:
            value = low - 1
        if not low <= value <= high:
            raise argparse.ArgumentTypeError(f"must be an integer from {low} to {high}")
        return value

    return parse


def topic(text: str) -> str:
    if not (text := text.strip(JS_WHITESPACE)):
        raise argparse.ArgumentTypeError("is required")
    return text


def identifier(text: str) -> str:
    try:
        return str(UUID(text))
    except ValueError:
        raise argparse.ArgumentTypeError(f"not an id: {text}") from None


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="generator", description="Fills the problem bank.", epilog=ENVIRONMENT, allow_abbrev=False)
    commands = root.add_subparsers(metavar="<command>")

    def command(run, name: str, about: str, *arguments: str):
        sub = commands.add_parser(name, help=about, description=about, allow_abbrev=False)
        sub.set_defaults(run=run)
        for argument in arguments:
            sub.add_argument(argument, type=identifier if argument in ("id", "batch_id") else str)
        return sub

    sub = command(generate, "generate", "draft problems with a language model and check them")
    sub.add_argument("--topic", type=topic, required=True)
    sub.add_argument("--difficulty", type=whole(800, 3000), required=True, help="800 to 3000")
    sub.add_argument("--count", type=whole(1, 50), default=1, help="1 to 50")
    command(show_list, "list", "list the problems, newest first").add_argument("--status", choices=STATUSES)
    command(show, "review", "show a problem", "id").add_argument("--programs", action="store_true", help="with the source of its programs")
    command(approve, "approve", "let a reviewed problem into races", "id").add_argument("--by", required=True, metavar="LOGIN")
    sub = command(reject, "reject", "refuse a reviewed problem", "id")
    sub.add_argument("--by", required=True, metavar="LOGIN")
    sub.add_argument("--note", required=True)
    command(retire, "retire", "take a problem out of races", "id")
    command(retire_batch, "retire-batch", "take a whole batch out of races", "batch_id")
    command(export_file, "export-bank", "write every approved problem to a file", "file")
    command(import_file, "import-bank", "add the problems of such a file", "file")
    return root


def generate(args) -> None:
    drafter = create_drafter(os.environ)
    bank_dir = Path(env("BANK_DIR"))
    try:
        timeout_ms = int(os.environ.get("JUDGE_TIMEOUT_MS") or 120_000)
    except ValueError:
        raise UsageError("JUDGE_TIMEOUT_MS must be a whole number") from None
    judge = RedisJudgeRunner(env("REDIS_URL"), timeout_ms)
    try:
        s = generate_batch(drafter, judge, bank_dir, args.topic, args.difficulty, args.count, log=lambda line: print(line, flush=True))
    finally:
        judge.close()
    print(f"\nbatch {s.batch_id}: {len(s.accepted)} of {args.count} passed every gate and wait for review")
    for gate, n in sorted(s.rejected_by_gate.items()):
        print(f"  rejected at gate {gate}: {n}")
    if s.malformed:
        print(f"  malformed drafts: {s.malformed}")
    for error in s.errors:
        print(f"  error: {error}")


def show_list(args) -> None:
    problems = Problem.objects.order_by("-created_at")
    if args.status:
        problems = problems.filter(status=args.status)
    for p in problems:
        gate = f" (gate {p.failed_gate})" if p.failed_gate else ""
        print(f"{p.id}  {p.status:<14}{gate:<10} {p.estimated_difficulty:>4}  {p.title}")
    if not problems:
        print("no problems")


def show(args) -> None:
    p = Problem.objects.filter(id=args.id).first()
    if not p:
        raise UsageError(f"no problem {args.id}")
    bank_dir = Path(env("BANK_DIR"))
    print(f"# {p.title}\n")
    print(f"id {p.id} · status {p.status} · tags {', '.join(p.tags)}")
    print(f"difficulty {p.estimated_difficulty}: {p.difficulty_note or ''}")
    print(f"limits {p.time_limit_ms} ms, {p.memory_limit_mb} MB")
    if p.failure_note:
        print(f"failed gate {p.failed_gate or '-'}: {p.failure_note}")
    print(f"\n{p.statement_md}\n")
    for t in TestCase.objects.filter(problem=p).order_by("kind", "ordinal"):
        if t.kind == "sample" or t.ordinal <= 2:
            given, expected = (cut(bank.read_test(bank_dir, path)) for path in (t.input_path, t.output_path))
            print(f"--- {t.kind} {t.ordinal} input\n{given}--- reference output\n{expected}")
    if args.programs:
        for g in ProblemProgram.objects.filter(problem=p).order_by("kind"):
            print(f"\n--- {g.kind} ({g.lang})\n{g.source}")
    print(f"\n{CHECK}")


def cut(text: str) -> str:
    return f"{text[:400]}\n... ({len(text)} chars)" if len(text) > 400 else text


def approve(args) -> None:
    bank.review(args.id, "approved", args.by, None)
    print(f"{args.id} approved")


def reject(args) -> None:
    bank.review(args.id, "rejected", args.by, args.note)
    print(f"{args.id} rejected")


def retire(args) -> None:
    print(f"{args.id} retired" if bank.retire(id=args.id) else f"{args.id} is not approved or pending review")


def retire_batch(args) -> None:
    print(f"{bank.retire(batch_id=args.batch_id)} problems retired")


def export_file(args) -> None:
    print(f"exported {bank_file.export_to(Path(env('BANK_DIR')), Path(args.file))} approved problems to {args.file}")


def import_file(args) -> None:
    added, existing = bank_file.import_from(Path(env("BANK_DIR")), Path(args.file))
    print(f"imported {added} problems ({existing} already present)")


def main() -> int:
    root = parser()
    args = root.parse_args()
    if "run" not in args:
        root.print_help()
        return 2
    try:
        args.run(args)
    except (UsageError, DraftError, bank.ReviewError) as err:
        print(err, file=sys.stderr)
        return 2
    return 0
