"""Prometheus metrics, served on METRICS_PORT. Only Prometheus can reach it, inside the Docker network:
sandboxed programs have no network at all."""
from prometheus_client import Counter, Gauge, Histogram, ProcessCollector, disable_created_metrics, start_http_server

disable_created_metrics()

# result: a verdict, "compiled" for a generator's job, or "error" when it could not be judged.
jobs = Counter("cryptoleet_judge_jobs_total", "Jobs finished by the judge worker", ["queue", "kind", "result"])
job_duration = Histogram(
    "cryptoleet_judge_job_duration_seconds",
    "Time the judge spent on one job",
    ["kind"],
    buckets=[0.1, 0.25, 0.5, 1, 2, 5, 10, 30, 60],
)
busy_workers = Gauge("cryptoleet_judge_busy_workers", "Worker loops busy with a job right now")


def serve(port: int) -> None:
    ProcessCollector(namespace="cryptoleet_judge")
    start_http_server(port)
