# Judge worker

Compiles and runs untrusted code (player submissions, and the generator's LLM-written programs) in a bubblewrap sandbox, and compares outputs. It's the only place in Cryptoleet that executes that code. A small Python program of its own: it shares no code with the Django backend, only the Redis queues and the JSON messages (`worker/jobs.py`).

| File | What |
|---|---|
| `worker/__main__.py` | Start: checks the sandbox, runs the loops, stops cleanly on SIGTERM |
| `worker/loop.py` | Takes jobs from Redis, sends one result each, writes the log line and metrics |
| `worker/jobs.py` | The shape and limits of a job (the contract) |
| `worker/judge.py` | One job: compile, run each test, compare, choose the verdict |
| `worker/sandbox.py` | Runs one program in bubblewrap, with its deadline and output limits |
| `worker/languages.py` | How Python and C++ are compiled and run |
| `worker/text.py`, `config.py`, `logs.py`, `metrics.py` | Comparing outputs, settings, JSON logs, Prometheus |

- Takes jobs with `BLPOP judge:queue:race judge:queue:validation`, so race jobs always go first, and pushes exactly one result to each job's `replyTo` list.
- `JUDGE_CONCURRENCY` loops (default 2), each with its own Redis connection.
- **No database access.** Test files are read from `BANK_DIR` by the worker. The bank is never mounted into the sandbox: inputs go in through stdin, and outputs are compared in the worker by whitespace-separated tokens.
- Languages: `python3` (syntax-checked with `py_compile`, which never executes the code) and `cpp17` (`g++ -std=c++17 -O2`). Compiling happens inside the sandbox too.

## The sandbox

Each compile and each run is a fresh `bwrap` invocation (`worker/sandbox.py`, `bwrap_args`):

| Measure | How |
|---|---|
| No network, own PID/IPC/UTS/cgroup/user namespaces | `--unshare-all --unshare-user` |
| No nested user namespaces | `--disable-userns` |
| Filesystem | only `/usr` read-only (plus `/bin`, `/lib`, `/lib64` symlinks and `/etc/ld.so.cache`), `/dev` minimal, a private 64 MB `/tmp`, the job's box at `/box`; the root is remounted read-only. No `/proc`, `/sys`, `/home`, `/etc/passwd`, bank or host paths. |
| Box | writable only while compiling; read-only while the program runs |
| Identity | uid/gid 65534, `--cap-drop ALL`, `--clearenv` (only `PATH`, `HOME=/tmp`, `LANG`, and `PWD` set by bwrap), `--new-session` |
| Lifetime | `--die-with-parent`: killing bwrap kills the whole PID namespace |
| rlimits (`prlimit`, hard = soft) | CPU `ceil(time limit)+1 s`, address space `memory limit + 64 MB`, stack `min(that, 256 MB)`, processes `JUDGE_NPROC`, file size 16 MB, 64 open files, no core dumps |
| Worker-enforced | wall clock `time limit + 200 ms` (SIGKILL), stdout capped at 16 MB (kill), stderr kept to 4 KB |
| Compile limits | 15 s CPU, 20 s wall, 2 GB address space |

**Detecting a broken sandbox.** A tiny `/bin/sh` step inside the sandbox writes `started` to fd 3, closes it, then execs `prlimit` and the program. If bwrap fails before that (missing box, user namespaces unavailable) there's no marker, and the job gets an `error` result instead of a verdict. A program can't fake this: it only runs after the marker is written, and printing bwrap's error text just makes it a normal runtime error.

**Startup check.** `worker/__main__.py` runs `/usr/bin/true` in the sandbox before taking jobs, and exits with a clear message if the host or container can't create it.

## Verdicts

| Outcome | Verdict |
|---|---|
| Killed at the wall-clock deadline, or by RLIMIT_CPU (exit 128+9 or 128+24) | TLE |
| Non-zero exit or signal, with `MemoryError`, `std::bad_alloc`, `Cannot allocate memory` or `out of memory` on stderr | MLE |
| Any other non-zero exit or signal | RE |
| More than 16 MB of stdout | WA (judge job) / RE with an "output limit exceeded" note (run job) |
| Exit 0, tokens match / don't match | AC / WA |

**MLE is a heuristic.** Memory is limited with `RLIMIT_AS` (there are no cgroups inside the sandbox), so running out makes allocations fail instead of killing the program. Python raises `MemoryError` and C++ throws `std::bad_alloc`, and both print that on stderr. A C-style program that ignores a failed `malloc` usually crashes and is reported as RE. The address space also counts the runtime's own mappings, which is why 64 MB are added to the problem's limit.

`timeMs` is wall time, including about 5–100 ms of sandbox and interpreter start-up; the 200 ms allowance covers it.

## RLIMIT_NPROC: the trade-off

Inside a user namespace, uid 65534 is still the worker's real uid, and RLIMIT_NPROC counts every process **and thread** of that uid: the worker's own threads, every concurrent sandbox, and the compiler's child processes. `JUDGE_NPROC` (default 256) therefore bounds all of them together.
- A fork bomb is stopped at that count and killed at its deadline, but while it runs, another concurrent job's `fork` can fail (that job then gets RE or CE). Keep `JUDGE_CONCURRENCY` low; the container's `pids_limit` is the backstop.
- **Root is exempt from RLIMIT_NPROC,** so the worker refuses to start as root. Run it as a dedicated unprivileged user with nothing else running under that uid.

## Container requirements

Image (`Dockerfile`): Debian 12, whose bubblewrap 0.8 is the oldest with `--disable-userns`, plus `python3`, `g++`, `bubblewrap` and `util-linux` (`prlimit`). The worker and players' programs use the same Debian Python 3.11, but the worker's code and packages are in `/app`, which the sandbox doesn't mount. `procps` is only needed to run the tests.

Unprivileged bubblewrap has to create user namespaces inside the container. That needs **no** `privileged` and **no** `CAP_SYS_ADMIN`, but it does need:
- **seccomp:** Docker's default profile blocks `unshare`/`clone` with `CLONE_NEWUSER` and `mount` for processes without `CAP_SYS_ADMIN`. Use `security_opt: [seccomp=unconfined]`, or a custom profile allowing `unshare`, `clone`/`clone3` with namespace flags, `mount`, `umount2`, `pivot_root` and `setns`.
- **AppArmor:** on AppArmor hosts (Ubuntu), `docker-default` denies `mount`. Use `security_opt: [apparmor=unconfined]`, or a custom profile.
- **Writable `/proc/sys`:** `--disable-userns` makes bwrap write `user.max_user_namespaces` inside the sandbox's own user namespace, and Docker mounts `/proc/sys` read-only, so bwrap fails with `cannot open /proc/sys/user/max_user_namespaces: Read-only file system`. Use `security_opt: [systempaths=unconfined]`. It also unmasks other `/proc` paths for the worker, so pair it with `no-new-privileges:true` and `cap_drop: [ALL]`: the worker is a non-root user with no capabilities and no way to gain any, so it can't write host settings (checked: writing `kernel.sysrq` is refused). The sandboxed program sees no `/proc` at all.
- **Host kernel:** unprivileged user namespaces must be allowed (`user.max_user_namespaces > 0`; on older Debian also `kernel.unprivileged_userns_clone=1`). **Ubuntu 23.10+ hosts** set `kernel.apparmor_restrict_unprivileged_userns=1`, which blocks user namespaces for unconfined processes, so either set it to 0 on the host or give the container an AppArmor profile that allows `userns`. Check this on the evaluation machines: the worker's startup check fails fast if it's wrong.
- **Also recommended:** `USER` a dedicated non-root uid; `pids_limit: 512`; the bank volume mounted read-only; a memory limit for the container.

Tested on 26 Dec 2026 on Ubuntu 22.04 with native Docker: all 58 tests pass on the host and in the production image with exactly the security options of `docker-compose.yml`. The former TypeScript worker gave the same answer to 42 jobs sent to both (every verdict, both languages, broken jobs). It had been checked in Docker Desktop on Windows and macOS; the Python worker has not. Not yet tested: Ubuntu 23.10 or newer, which restricts user namespaces (see above).

## Configuration

| Variable | Default | |
|---|---|---|
| `REDIS_URL` | `redis://localhost:6379` | |
| `BANK_DIR` | (required) | bank volume, read by the worker only |
| `JUDGE_CONCURRENCY` | 2 | jobs in parallel |
| `JUDGE_NPROC` | 256 | see above |
| `BOX_ROOT` | `<tmpdir>/cryptoleet-judge` | per-job box dirs, deleted after each job |
| `BWRAP_PATH` | `bwrap` | |
| `LOG_LEVEL` | `info` | code is never logged |
| `METRICS_PORT` | 9100 | `/metrics` for Prometheus |

## Tests

```sh
cd judge
uv sync
uv run pytest        # 58 tests; the real-sandbox ones need Linux with bubblewrap, python3 and g++
```

The real-sandbox suite (`tests/test_sandbox.py`) covers AC, WA, TLE (CPU and sleeping), MLE, RE and CE in both languages, no network, no visible host paths or bank, a read-only root and box, an empty environment, uid 65534, no nested user namespaces, a fork bomb, an output flood, stderr caps, args and stdin, box clean-up, start-up overhead, and sandbox-failure detection.

## Residual risks

- No seccomp filter inside the sandbox: the program can make any syscall its namespaces allow. Kernel bugs reachable from inside a user namespace are the main remaining risk; `--disable-userns` removes nested namespaces, which closes part of that surface.
- No per-run cgroup: memory is RLIMIT_AS (MLE detection is heuristic), and process count is the shared NPROC (above).
- CPU-time is not measured; verdicts use wall time, so a heavily loaded host can turn a borderline AC into a TLE.
- `/usr` is readable, so programs can read system files and other installed software (no secrets live there).
