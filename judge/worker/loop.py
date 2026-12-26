"""The queue loop: take a job, judge it, send exactly one result."""
import json
import logging
import threading
import time
from typing import Any

from redis import Redis
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import RedisError, TimeoutError as RedisTimeoutError

from worker import metrics
from worker.judge import Deps, handle

RACE_QUEUE = "judge:queue:race"
# BLPOP looks at the lists in this order: a waiting race job always goes before the generator's.
QUEUES = [RACE_QUEUE, "judge:queue:validation"]
RETRY_SECONDS = 1

log = logging.getLogger("judge")


def connect(url: str) -> Redis:
    """One connection per loop: BLPOP blocks it."""
    return Redis.from_url(url, decode_responses=True, encoding_errors="replace", socket_connect_timeout=5, socket_timeout=10)


def work(number: int, queue: Redis, deps: Deps, stopped: threading.Event) -> None:
    """Runs until `stopped`. The job in progress is always finished."""
    while not stopped.is_set():
        try:
            item = queue.blpop(QUEUES, 2)
        except RedisError:
            log.exception("queue read failed; retrying", extra={"fields": {"worker": number}})
            stopped.wait(RETRY_SECONDS)
            continue
        if item:
            try:
                _one(number, *item, queue, deps, stopped)
            except Exception:  # one bad job must not end the loop
                log.exception("a job could not be handled", extra={"fields": {"worker": number}})
    queue.close()


def _one(number: int, key: str, raw: str, queue: Redis, deps: Deps, stopped: threading.Event) -> None:
    started = time.monotonic()
    with metrics.busy_workers.track_inprogress():
        handled = handle(raw, deps)
    if not handled:
        log.warning("dropped a job with no id or replyTo", extra={"fields": {"worker": number, "queue": key}})
        return
    reply_to, result = handled
    seconds = time.monotonic() - started
    label, summary = _describe(result)
    # `kind` comes from the job: anything unknown shares one label.
    kind = result["kind"] if result["kind"] in ("judge", "run") else "unknown"
    metrics.jobs.labels("race" if key == RACE_QUEUE else "validation", kind, label).inc()
    metrics.job_duration.labels(kind).observe(seconds)
    fields = {"worker": number, "queue": key, "job": result["id"], "kind": result["kind"], "ms": int(seconds * 1000), **summary}
    log.info("job done", extra={"fields": fields})
    _send(reply_to, json.dumps(result, separators=(",", ":")), queue, stopped, fields)


def _describe(result: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """The metric's `result` label and the fields of the log line. Code is never logged."""
    if "error" in result:
        return "error", {"error": result["error"]}
    if result["kind"] == "judge":
        return result["verdict"], {"verdict": result["verdict"], "passed": f"{result['testsPassed']}/{result['testsTotal']}"}
    ok = result["compile"]["ok"]
    return "compiled" if ok else "CE", {"compiled": ok, "runs": len(result["runs"])}


def _send(reply_to: str, text: str, queue: Redis, stopped: threading.Event, fields: dict[str, Any]) -> None:
    """Keeps trying while Redis is away: someone is waiting for this result. Sending it twice does no
    harm, since a second result with the same id is ignored."""
    while True:
        try:
            queue.rpush(reply_to, text)
            return
        except RedisError as err:
            log.exception("could not send the result", extra={"fields": {"worker": fields["worker"], "job": fields["job"]}})
            if stopped.is_set() or not isinstance(err, (RedisConnectionError, RedisTimeoutError)):
                return
            stopped.wait(RETRY_SECONDS)
