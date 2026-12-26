import json

from worker.judge import handle


def judge_job(**changes) -> str:
    job = {
        "id": "j1",
        "kind": "judge",
        "replyTo": "judge:results:game",
        "lang": "python3",
        "code": "print(1)",
        "limits": {"timeMs": 1000, "memoryMb": 128},
        "tests": [{"input": f"p/{n}.in", "output": f"p/{n}.out"} for n in (1, 2, 3)],
    }
    return json.dumps(job | changes)


def run_job(**changes) -> str:
    job = {"id": "r1", "kind": "run", "replyTo": "gen:1", "lang": "python3", "code": "pass", "limits": {"timeMs": 2000, "memoryMb": 128}, "runs": [{}]}
    return json.dumps(job | changes)


def result(raw: str, deps) -> dict:
    return handle(raw, deps)[1]
