"""The judge worker: python -m worker

Checks that the sandbox works, then runs JUDGE_CONCURRENCY queue loops until SIGTERM."""
import logging
import os
import signal
import threading

from worker import config, logs, metrics
from worker.judge import MB, Deps
from worker.loop import connect, work
from worker.sandbox import Limits, Run, run_in_sandbox

log = logging.getLogger("judge")


def main() -> int:
    settings = config.load()
    logs.start(settings.log_level)
    if os.getuid() == 0:
        log.error("refusing to run as root: the limit on processes does not apply to root, so a fork bomb would be unbounded")
        return 1
    os.makedirs(settings.box_root, mode=0o700, exist_ok=True)
    deps = Deps(settings.bank_dir, settings.box_root, settings.processes, lambda run: run_in_sandbox(run, settings.bwrap_path))

    # Fail now, with a clear message, if this machine can't create the sandbox.
    probe = deps.sandbox(
        Run(
            settings.box_root,
            writable=False,
            command=["/usr/bin/true"],
            limits=Limits(1, 64 * MB, 8 * MB, settings.processes, file_size_bytes=0, open_files=16, wall_ms=5000, stdout_bytes=1024, stderr_bytes=1024),
        )
    )
    if probe.spawn_error or probe.exit_code != 0:
        fields = {"spawnError": probe.spawn_error, "exitCode": probe.exit_code, "stderr": probe.stderr}
        log.error("the sandbox does not work here; see judge/README.md", extra={"fields": fields})
        return 1

    stopped = threading.Event()

    def stop(number, frame):
        stopped.set()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    threads = [threading.Thread(target=work, args=(n, connect(settings.redis_url), deps, stopped)) for n in range(1, settings.concurrency + 1)]
    for thread in threads:
        thread.start()
    # Only now, with a working sandbox: when the judge answers Prometheus, it can judge.
    metrics.serve(settings.metrics_port)
    log.info("judge ready", extra={"fields": {"concurrency": settings.concurrency, "bankDir": settings.bank_dir, "metricsPort": settings.metrics_port}})
    stopped.wait()
    log.info("stopping after the current jobs")
    for thread in threads:
        thread.join()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
