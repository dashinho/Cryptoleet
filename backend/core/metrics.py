"""Prometheus metrics, under the names the dashboards and alerts already use (infra/)."""
from prometheus_client import Counter, Histogram, ProcessCollector, disable_created_metrics

# Without this every counter also exports a *_created series that the Node services never had.
disable_created_metrics()

LABELS = ["method", "route", "status_code"]

http_requests = Counter("cryptoleet_http_requests_total", "HTTP requests answered by the API", LABELS)
http_duration = Histogram(
    "cryptoleet_http_request_duration_seconds",
    "Time to answer an HTTP request in the API",
    LABELS,
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5],
)


def start_process_metrics(prefix: str) -> None:
    """CPU, memory and file descriptors of this process, e.g. cryptoleet_api_process_*."""
    ProcessCollector(namespace=prefix)
