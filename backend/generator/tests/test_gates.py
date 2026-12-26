import pytest

from generator.gates import GateFailure, compute_time_limit, hidden_specs, run_gates
from generator.package import parse_package
from generator.tests import fakes
from generator.tests.fakes import CRASH, PROGRAMS, FakeJudge, ok, package, total


def failure(judge: FakeJudge, **changes) -> tuple[int, str]:
    with pytest.raises(GateFailure) as caught:
        run_gates(parse_package(package(**changes)), judge)
    return caught.value.gate, caught.value.note


@pytest.mark.parametrize("slowest, limit", [(0, 1000), (10, 1000), (333, 1000), (401, 1300), (1666, 5000), (1667, None)])
def test_the_time_limit(slowest, limit):
    assert compute_time_limit(slowest) == limit


def test_a_good_package_passes_and_the_reference_gives_the_outputs():
    judge = FakeJudge()
    p = parse_package(package())
    passed = run_gates(p, judge)
    assert (passed.time_limit_ms, passed.memory_limit_mb, passed.skipped) == (1000, 256, [])
    assert [(t.seed, t.size) for t in passed.hidden] == hidden_specs(p.test_sizes)
    assert [t.seed for t in passed.hidden] == [1, 2, 3, 101, 102, 103, 201, 202, 203, 204]
    first = passed.hidden[0]
    assert int(first.output) == sum(map(int, first.input.split()[1:]))
    assert {lang for lang, *_ in judge.jobs} == {"python3"}
    assert judge.limits_of(PROGRAMS["bruteForce"])[-1] == (1000, 256), "gate 6 uses the real limits"


def test_easy_problems_skip_gate_6():
    judge = FakeJudge()
    assert run_gates(parse_package(package(estimatedDifficulty=1000)), judge).skipped == [6]
    assert all(limits.time_ms != 1000 for limits in judge.limits_of(PROGRAMS["bruteForce"]))


def test_gate_1_a_program_does_not_compile():
    judge = FakeJudge()
    judge.broken.add(PROGRAMS["validator"])
    assert failure(judge) == (1, "validator does not compile: SyntaxError: invalid syntax")


def test_gate_2_inputs():
    assert failure(FakeJudge(testGenerator=lambda run, _: CRASH)) == (2, "test generator failed for seed 1, size 8: RE (exit 1): Traceback")
    assert failure(FakeJudge(testGenerator=lambda run, _: ok(" \n")))[1].startswith("test generator printed nothing")
    assert "over 1048576 bytes" in failure(FakeJudge(testGenerator=lambda run, _: ok("9" * 1_100_000)))[1]
    samples = [{"input": "not a list", "output": "0\n"}, {"input": "1\n1\n", "output": "1\n"}]
    assert failure(FakeJudge(), samples=samples) == (2, "validator rejected sample 1: RE (exit 1): bad input")


def test_gate_3_the_statement_and_the_reference_disagree():
    samples = [{"input": "3\n1 2 3\n", "output": "7\n"}, {"input": "1\n1\n", "output": "1\n"}]
    assert failure(FakeJudge(), samples=samples) == (3, 'reference output for sample 1 is "6", the statement says "7"')


def test_gate_4_the_brute_force_disagrees():
    gate, note = failure(FakeJudge(bruteForce=lambda run, _: ok("-1\n")))
    assert gate == 4 and "disagree on seed 1001" in note


def test_gate_5_the_reference_is_slow_or_crashes():
    slow = FakeJudge(reference=lambda run, _: ok(total(run), 2000 if run.stdin.startswith("200000") else 10))
    assert failure(slow) == (5, "reference is too slow: 2000 ms on the largest test (limit would exceed 5000 ms)")
    crashes = FakeJudge(reference=lambda run, limits: CRASH if run.stdin.startswith("1000\n") else fakes.reference(run, limits))
    assert failure(crashes) == (5, "reference failed on hidden test 4 (seed 101, size 1000): RE (exit 1): Traceback")


def test_gate_6_the_brute_force_is_fast_enough():
    gate, note = failure(FakeJudge(bruteForce=lambda run, _: ok(total(run), 50)))
    assert gate == 6 and "finishes every large test" in note
