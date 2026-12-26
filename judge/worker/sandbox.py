"""The sandbox. Every compile and every run of untrusted code (players' programs and LLM-written ones)
goes through run_in_sandbox(); nothing else executes them.

bubblewrap gives each run fresh namespaces (no network, own processes, own user), a file system made
only of read-only system folders, a small /tmp and the job's box, an unprivileged user, no capabilities
and an empty environment. Inside it, prlimit sets hard limits and starts the program. The worker adds
what those limits can't do: a wall-clock deadline and a cap on the output it keeps. It enforces both by
killing bwrap, which takes every process of the sandbox with it (--die-with-parent).
"""
import io
import os
import selectors
import signal
import time
from dataclasses import dataclass

TMP_BYTES = 64 * 1024 * 1024
CHUNK = 64 * 1024


@dataclass(frozen=True)
class Limits:
    cpu_seconds: int
    address_space_bytes: int  # the memory limit; it includes what the language itself needs
    stack_bytes: int
    processes: int
    file_size_bytes: int
    open_files: int
    wall_ms: int
    stdout_bytes: int  # printing more kills the program
    stderr_bytes: int  # the rest is read and dropped


@dataclass(frozen=True)
class Run:
    box_dir: str  # the folder seen as /box
    writable: bool  # only a compiler may write in its box
    command: list[str]
    limits: Limits
    stdin: bytes = b""
    stdin_file: str | None = None  # instead of `stdin`


@dataclass(frozen=True)
class Outcome:
    exit_code: int | None = None  # the program's, or 128 + signal; None if the worker killed it
    wall_ms: int = 0
    timed_out: bool = False
    stdout: bytes = b""
    stdout_overflow: bool = False
    stderr: str = ""
    # Set when the sandbox itself failed. Never a verdict: the job gets an error instead.
    spawn_error: str | None = None


def bwrap_args(run: Run) -> list[str]:
    """The full command line, apart from "bwrap" itself."""
    limits = run.limits
    return [
        "--unshare-all",  # no network; own processes, IPC, host name, cgroup
        "--unshare-user",  # required, not just tried: --disable-userns depends on it
        "--disable-userns",  # the program can't create user namespaces of its own
        "--die-with-parent",
        "--new-session",  # can't type into our terminal
        "--clearenv",
        "--setenv", "PATH", "/usr/bin:/bin",
        "--setenv", "HOME", "/tmp",
        "--setenv", "LANG", "C.UTF-8",
        "--cap-drop", "ALL",
        "--uid", "65534",
        "--gid", "65534",
        "--hostname", "sandbox",
        "--ro-bind", "/usr", "/usr",
        "--symlink", "usr/bin", "/bin",
        "--symlink", "usr/lib", "/lib",
        "--symlink", "usr/lib64", "/lib64",
        "--symlink", "usr/sbin", "/sbin",
        "--ro-bind-try", "/etc/ld.so.cache", "/etc/ld.so.cache",
        "--dev", "/dev",
        "--size", str(TMP_BYTES), "--tmpfs", "/tmp",
        "--bind" if run.writable else "--ro-bind", run.box_dir, "/box",
        "--remount-ro", "/",
        "--chdir", "/box",
        "--",
        # Reaching this line proves the sandbox was built: tell the worker on fd 3, close it, then become
        # prlimit and then the program, which can neither see nor fake the message.
        "/bin/sh", "-c", 'printf started >&3 && exec 3>&- && exec "$@"', "sandbox",
        "/usr/bin/prlimit",
        f"--cpu={limits.cpu_seconds}",
        f"--as={limits.address_space_bytes}",
        f"--stack={limits.stack_bytes}",
        f"--nproc={limits.processes}",
        f"--fsize={limits.file_size_bytes}",
        f"--nofile={limits.open_files}",
        "--core=0",
        "--",
        *run.command,
    ]  # fmt: skip


def run_in_sandbox(run: Run, bwrap: str = "bwrap") -> Outcome:
    started = time.monotonic()
    pipes = [os.pipe() for _ in range(4)]  # stdin, stdout, stderr and the "started" message (fd 3)
    (stdin_child, stdin), (stdout, stdout_child), (stderr, stderr_child), (marker, marker_child) = pipes
    to_close = {fd for pair in pipes for fd in pair}

    def close(fd: int) -> None:
        to_close.discard(fd)
        os.close(fd)

    pid = None
    try:
        try:
            # Not subprocess.Popen, which can't give the child an fd with a chosen number.
            pid = os.posix_spawnp(
                bwrap,
                ["bwrap", *bwrap_args(run)],
                {"PATH": "/usr/bin:/bin"},
                file_actions=[(os.POSIX_SPAWN_DUP2, fd, n) for n, fd in enumerate((stdin_child, stdout_child, stderr_child, marker_child))],
                setsigdef=[signal.SIGPIPE, signal.SIGXFSZ],  # Python ignores them; programs must not
                setsigmask=[],
            )
        except OSError as err:
            return Outcome(spawn_error=str(err))
        for fd in (stdin_child, stdout_child, stderr_child, marker_child):
            close(fd)
        return _supervise(run, pid, started, stdin, stdout, stderr, marker, close)
    finally:
        # Also after an error in this file: never leave a program running or an fd open.
        if pid is not None and _still_ours(pid):
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        for fd in to_close:
            os.close(fd)


def _still_ours(pid: int) -> bool:
    try:
        return os.waitpid(pid, os.WNOHANG) == (0, 0)
    except ChildProcessError:  # already waited for
        return False


def _supervise(run: Run, pid: int, started: float, stdin: int, stdout: int, stderr: int, marker: int, close) -> Outcome:
    """Feeds the input, collects the outputs, and kills the sandbox at its deadline or output limit."""
    limits = run.limits
    deadline = started + limits.wall_ms / 1000
    limit = {stdout: limits.stdout_bytes, stderr: limits.stderr_bytes, marker: 16}
    kept = {fd: bytearray() for fd in limit}
    timed_out = overflow = False
    exited = os.pidfd_open(pid)  # readable once bwrap has ended
    waiting = {*limit, exited}
    with open(run.stdin_file, "rb") if run.stdin_file else io.BytesIO(run.stdin) as source, selectors.DefaultSelector() as selector:
        try:
            pending = memoryview(source.read(CHUNK))
            os.set_blocking(stdin, False)
            selector.register(stdin, selectors.EVENT_WRITE)
            for fd in waiting:
                selector.register(fd, selectors.EVENT_READ)
            while waiting:
                running = not (timed_out or overflow)
                events = selector.select(max(0, deadline - time.monotonic()) if running else None)
                if running and time.monotonic() >= deadline:
                    timed_out = True
                    os.kill(pid, signal.SIGKILL)
                for key, _ in events:
                    fd = key.fd
                    if fd == stdin:
                        try:
                            pending = pending[os.write(fd, pending) :] or memoryview(source.read(CHUNK))
                        except BlockingIOError:
                            continue
                        except BrokenPipeError:  # the program ended without reading everything
                            pending = memoryview(b"")
                        if not pending:
                            selector.unregister(fd)
                            close(fd)
                    elif fd != exited and (data := os.read(fd, CHUNK)):
                        # Past its limit an output is still read, so the program never waits on a full pipe.
                        free = limit[fd] - len(kept[fd])
                        kept[fd] += data[:free]
                        if fd == stdout and len(data) > free and not (timed_out or overflow):
                            overflow = True
                            os.kill(pid, signal.SIGKILL)
                    else:  # an output was closed, or bwrap ended
                        selector.unregister(fd)
                        waiting.remove(fd)
        finally:
            os.close(exited)
    code = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
    errors = kept[stderr].decode("utf-8", "replace")
    failed = not timed_out and not overflow and kept[marker] != b"started"
    return Outcome(
        exit_code=code if code >= 0 else None,
        wall_ms=int((time.monotonic() - started) * 1000),
        timed_out=timed_out,
        stdout=bytes(kept[stdout]),
        stdout_overflow=overflow,
        stderr=errors,
        spawn_error=f"bwrap failed before starting the program: {errors.strip() or f'exit {code}'}" if failed else None,
    )
