"""Prometheus metrics of the game service, under the names the dashboards already use (infra/)."""
from prometheus_client import Counter, Gauge, Histogram

import core.metrics  # noqa: F401  (turns off the extra *_created series)

ws_connections = Gauge("cryptoleet_ws_connections", "Open WebSocket connections")
rooms = Gauge("cryptoleet_rooms", "Open rooms by race state", ["state"])
submissions = Counter("cryptoleet_submissions_total", "Judged submissions by verdict", ["verdict"])
races = Counter("cryptoleet_races_total", "Races that ended, by outcome", ["outcome"])
judge_turnaround = Histogram(
    "cryptoleet_judge_turnaround_seconds",
    "Time from queueing a Run or Submit to receiving its result",
    ["kind"],
    buckets=[0.1, 0.25, 0.5, 1, 2, 5, 10, 30, 60],
)
