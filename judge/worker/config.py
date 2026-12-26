"""Settings, all from environment variables (.env.example)."""
import os
import tempfile
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    redis_url: str
    bank_dir: str
    concurrency: int
    processes: int  # RLIMIT_NPROC: counts every process and thread of the worker's user
    box_root: str
    bwrap_path: str
    log_level: str
    metrics_port: int


def _integer(name: str, default: int, minimum: int, maximum: int | None = None) -> int:
    raw = os.environ.get(name, str(default))
    try:
        value = int(raw)
    except ValueError:
        raise SystemExit(f"{name} must be a whole number, not {raw!r}") from None
    if value < minimum or (maximum is not None and value > maximum):
        raise SystemExit(f"{name} must be at least {minimum}" + (f" and at most {maximum}" if maximum else ""))
    return value


def load() -> Config:
    env = os.environ
    if not env.get("BANK_DIR"):
        raise SystemExit("BANK_DIR is required")
    return Config(
        redis_url=env.get("REDIS_URL", "redis://localhost:6379"),
        bank_dir=os.path.abspath(env["BANK_DIR"]),
        concurrency=_integer("JUDGE_CONCURRENCY", 2, 1, 32),
        processes=_integer("JUDGE_NPROC", 256, 32),
        box_root=os.path.abspath(env.get("BOX_ROOT") or os.path.join(tempfile.gettempdir(), "cryptoleet-judge")),
        bwrap_path=env.get("BWRAP_PATH", "bwrap"),
        log_level=env.get("LOG_LEVEL", "info").upper(),
        metrics_port=_integer("METRICS_PORT", 9100, 1),
    )
