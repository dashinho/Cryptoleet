"""Everything that doesn't need a real sandbox."""
import json
import threading

import pytest
from helpers import judge_job, result, run_job
from redis.exceptions import ConnectionError as RedisConnectionError

from worker import loop, metrics
from worker.judge import MB, JobError, bank_path, classify, handle
from worker.sandbox import Limits, Outcome, Run, bwrap_args
from worker.text import same_tokens, truncate


def printed(text: str, **more) -> Outcome:
    return Outcome(exit_code=0, stdout=text.encode(), **more)


@pytest.mark.parametrize(
    "actual, expected, same",
    [("3\n", "3", True), ("1  2\r\n3 \n\n", "1 2 3", True), ("", "\n", True), ("1 2", "1 2 3", False), ("12", "1 2", False), ("1\x1c2", "1 2", False), ("1\ufeff2", "1 2", True)],
)
def test_outputs_compare_by_their_values(actual, expected, same):
    assert same_tokens(actual.encode(), expected.encode()) is same


def test_truncating_keeps_whole_characters():
    assert truncate("héllo", 2) == "h"
    assert truncate("abc", 10) == "abc"


@pytest.mark.parametrize(
    "outcome, status",
    [
        (Outcome(exit_code=0), "OK"),
        (Outcome(timed_out=True), "TLE"),
        (Outcome(exit_code=137), "TLE"),
        (Outcome(exit_code=152), "TLE"),
        (Outcome(exit_code=1, stderr="Traceback...\nMemoryError\n"), "MLE"),
        (Outcome(exit_code=134, stderr="terminate called after throwing an instance of 'std::bad_alloc'"), "MLE"),
        (Outcome(exit_code=139), "RE"),
        (Outcome(exit_code=1, stderr="ZeroDivisionError"), "RE"),
    ],
)
def test_how_a_run_ended(outcome, status):
    assert classify(outcome) == status


def test_bank_paths_cannot_leave_the_bank(bank):
    assert bank_path(str(bank), "p/1.in") == str(bank / "p" / "1.in")
    for path in ("../etc/passwd", "/etc/passwd", "p/../../x", ".", f"../{bank.name}-other/x"):
        with pytest.raises(JobError, match="escapes"):
            bank_path(str(bank), path)


def test_the_sandbox_command():
    run = Run("/boxes/1", writable=False, command=["./main"], limits=Limits(2, 1, 1, 256, 1, 64, 1000, 1, 1))
    args = bwrap_args(run)
    for flag in ("--unshare-all", "--unshare-user", "--disable-userns", "--die-with-parent", "--new-session", "--clearenv", "--remount-ro"):
        assert flag in args
    assert "--share-net" not in args and "--bind" not in args, "nothing is writable during a run"
    assert args[args.index("--cap-drop") + 1] == "ALL"
    at = args.index("/boxes/1")
    assert args[at - 1 : at + 2] == ["--ro-bind", "/boxes/1", "/box"]
    assert args.index("/bin/sh") < args.index("/usr/bin/prlimit")
    assert "--nproc=256" in args and "--core=0" in args and args[-2:] == ["--", "./main"]
    writable = bwrap_args(Run("/boxes/1", writable=True, command=["g++"], limits=run.limits))
    assert writable.count("--bind") == 1


def test_judging_stops_at_the_first_failing_test(scripted, bank):
    deps = scripted(printed("3\n"), printed("11\n"))
    reply_to, r = handle(judge_job(), deps)
    assert reply_to == "judge:results:game"
    assert r == {"id": "j1", "kind": "judge", "verdict": "WA", "testsPassed": 1, "testsTotal": 3}
    compiled, first, _ = deps.sandbox.runs
    assert compiled.writable and not first.writable
    assert first.stdin_file == str(bank / "p" / "1.in")


def test_all_tests_passing_is_ac_and_a_run_shows_each_output(scripted):
    r = result(judge_job(includeOutput=True), scripted(printed("3"), printed("6"), printed("2000000000")))
    assert (r["verdict"], r["testsPassed"]) == ("AC", 3)
    assert r["tests"] == [{"passed": True, "stdout": out} for out in ("3", "6", "2000000000")]


def test_compile_error_flood_and_timeout(scripted):
    r = result(judge_job(includeOutput=True), scripted(compiled=Outcome(exit_code=1, stderr="SyntaxError")))
    assert r == {"id": "j1", "kind": "judge", "verdict": "CE", "testsPassed": 0, "testsTotal": 3, "compileOutput": "SyntaxError", "tests": []}
    assert result(judge_job(), scripted(Outcome(stdout_overflow=True)))["verdict"] == "WA"
    assert result(judge_job(), scripted(Outcome(timed_out=True)))["verdict"] == "TLE"


def test_a_broken_sandbox_is_an_error_not_a_verdict(scripted):
    assert result(judge_job(), scripted(compiled=Outcome(spawn_error="no bwrap"))) == {"id": "j1", "kind": "judge", "error": "judge failure: sandbox unavailable: no bwrap"}


def test_the_limits_follow_the_job(scripted):
    deps = scripted(printed("3"))
    handle(judge_job(limits={"timeMs": 2500, "memoryMb": 128}, tests=[{"input": "p/1.in", "output": "p/1.out"}]), deps)
    limits = deps.sandbox.runs[1].limits
    assert (limits.cpu_seconds, limits.wall_ms, limits.address_space_bytes) == (4, 2700, (128 + 64) * MB)


def test_bad_jobs_get_an_error_or_are_dropped(scripted):
    deps = scripted()
    for raw in ("not json", "[]", "NaN", '{"kind":"judge"}', '{"id":1,"replyTo":"r"}'):
        assert handle(raw, deps) is None
    for raw, message in [
        ('{"id":"x","replyTo":"r","kind":"judge"}', "malformed job"),
        ('{"id":"x","replyTo":"r","kind":"dance"}', "malformed job"),
        (judge_job(limits={"timeMs": True, "memoryMb": 128}), "malformed job"),
        (judge_job(tests=[]), "malformed job"),
        (judge_job(lang="cobol"), "unsupported language"),
        (judge_job(tests=[{"input": "p/9.in", "output": "p/9.out"}]), "missing test file"),
        (judge_job(tests=[{"input": "../../etc/passwd", "output": "p/1.out"}]), "escapes the bank"),
    ]:
        assert message in result(raw, deps)["error"]
    assert deps.sandbox.runs == [], "nothing ran for any of them"


def test_run_jobs_compile_once_and_run_each_input(scripted):
    deps = scripted(printed("a", wall_ms=42), printed("b"))
    r = result(run_job(lang="cpp17", runs=[{"args": ["7", "100"]}, {"stdin": "1 2"}]), deps)
    assert r["compile"] == {"ok": True, "output": ""}
    assert r["runs"][0] == {"status": "OK", "exitCode": 0, "timeMs": 42, "stdout": "a", "stderr": ""}
    assert deps.sandbox.runs[1].command == ["./main", "7", "100"]
    assert deps.sandbox.runs[2].stdin == b"1 2"


def test_a_run_job_without_runs_only_compiles(scripted):
    assert result(run_job(runs=[]), scripted()) == {"id": "r1", "kind": "run", "compile": {"ok": True, "output": ""}, "runs": []}
    r = result(run_job(), scripted(compiled=Outcome(exit_code=1, stderr="error: expected ;")))
    assert r["compile"]["ok"] is False and r["runs"] == []


class FakeQueue:
    def __init__(self, stopped, failures=0, **lists):
        self.stopped, self.failures, self.lists, self.sent = stopped, failures, lists, []

    def blpop(self, keys, timeout):
        for key in keys:
            if waiting := self.lists.get(key.rsplit(":")[-1]):
                return key, waiting.pop(0)
        self.stopped.set()

    def rpush(self, key, value):
        if self.failures:
            self.failures -= 1
            raise RedisConnectionError("away")
        self.sent.append((key, json.loads(value)["id"]))

    def close(self):
        pass


def test_the_loop_sends_one_result_per_job_race_jobs_first(scripted, monkeypatch):
    monkeypatch.setattr(loop, "RETRY_SECONDS", 0.01)
    stopped = threading.Event()
    queue = FakeQueue(stopped, failures=2, validation=[run_job()], race=[judge_job(), "garbage"])
    before = metrics.jobs.labels("race", "judge", "AC")._value.get()
    loop.work(1, queue, scripted(printed("3"), printed("6"), printed("2000000000"), printed("")), stopped)
    assert queue.sent == [("judge:results:game", "j1"), ("gen:1", "r1")]
    assert metrics.jobs.labels("race", "judge", "AC")._value.get() == before + 1
    assert metrics.jobs.labels("validation", "run", "compiled")._value.get() >= 1
    assert metrics.busy_workers._value.get() == 0
