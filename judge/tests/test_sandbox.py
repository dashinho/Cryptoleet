"""Real programs in the real sandbox. Needs Linux with bubblewrap, python3 and g++."""
import os
import subprocess
import threading
import time

import pytest
from helpers import judge_job, result, run_job

from worker.judge import MB
from worker.sandbox import Limits, Run, run_in_sandbox

try:
    available = subprocess.run(["bwrap", "--version"], capture_output=True).returncode == 0
except OSError:
    available = False
pytestmark = pytest.mark.skipif(not available, reason="needs Linux with bubblewrap")

SUM = "a, b = map(int, input().split())\nprint(a + b)"
CPP = "#include <iostream>\n#include <vector>\nint main(){ long long a,b; std::cin>>a>>b; %s }"
LIMITS = Limits(1, 64 * MB, 8 * MB, 256, 0, 16, 5000, 1024, 1024)


@pytest.fixture
def deps(make_deps):
    return make_deps(run_in_sandbox)


@pytest.fixture
def run(deps):
    def go(code, time_ms=2000, memory=128, **one_run):
        r = result(run_job(code=code, limits={"timeMs": time_ms, "memoryMb": memory}, runs=[one_run]), deps)
        assert r["compile"]["ok"], r
        return r["runs"][0]

    return go


@pytest.mark.parametrize(
    "lang, code, verdict, passed",
    [
        ("python3", SUM, "AC", 3),
        ("python3", "a, b = map(int, input().split())\nprint(a + b if a < 5 else 0)", "WA", 1),
        ("python3", "while True: pass", "TLE", 0),
        ("python3", "import time\ntime.sleep(30)", "TLE", 0),
        ("python3", "x = bytearray(1024 * 1024 * 1024)", "MLE", 0),
        ("python3", "print(1 // 0)", "RE", 0),
        ("python3", "def broken(:\n  pass", "CE", 0),
        ("cpp17", CPP % 'std::cout<<a+b<<"\\n";', "AC", 3),
        ("cpp17", CPP % "std::cout<<a+b+(a>5);", "WA", 1),
        ("cpp17", "int main(){ volatile unsigned long x=0; for(;;) x++; }", "TLE", 0),
        # Grown bit by bit and printed, so the compiler can't remove the allocation.
        ("cpp17", CPP % "std::vector<long long> v; for (long long i=0;i<400000000;i++) v.push_back(i); std::cout<<v.back();", "MLE", 0),
        ("cpp17", "int main(){ volatile int* p = nullptr; return *p; }", "RE", 0),
        ("cpp17", "int main(){ return undeclared; }", "CE", 0),
    ],
)
def test_verdicts(deps, lang, code, verdict, passed):
    started = time.monotonic()
    r = result(judge_job(lang=lang, code=code), deps)
    assert (r["verdict"], r["testsPassed"]) == (verdict, passed), r
    assert time.monotonic() - started < 10
    if verdict == "CE":
        assert "SyntaxError" in r["compileOutput"] or "undeclared" in r["compileOutput"]


def test_the_compiler_cannot_read_host_files(deps, bank):
    r = result(judge_job(lang="cpp17", code=f'#include "{bank}/SECRET"\nint main(){{}}'), deps)
    assert r["verdict"] == "CE" and "answers" not in r["compileOutput"]


def test_no_network(run):
    r = run('import socket\ns = socket.socket()\ns.settimeout(2)\ntry:\n  s.connect(("1.1.1.1", 53)); print("CONNECTED")\nexcept OSError: print("blocked")')
    assert r["stdout"] == "blocked\n"


def test_nothing_outside_the_box_is_visible(run, bank):
    r = run(f"""import os
print([p for p in ["/home", "/mnt", "/root", "/proc", "/sys", "/app", "/var", {str(bank)!r}, "/etc/passwd", "/etc/shadow"] if os.path.exists(p)])
print(sorted(os.listdir("/etc")), sorted(os.listdir("/")), [f for f in os.listdir("/box") if f != "__pycache__"])
print([f for f in os.listdir("/dev/fd")] if os.path.exists("/dev/fd") else "no fds")""")
    hidden, listed, fds = r["stdout"].splitlines()
    assert hidden == "[]"
    assert listed == "['ld.so.cache'] ['bin', 'box', 'dev', 'etc', 'lib', 'lib64', 'sbin', 'tmp', 'usr'] ['main.py']"
    assert fds == "no fds"


def test_no_file_descriptor_of_the_worker_leaks_in(run):
    r = run("import os\nfound = []\nfor fd in range(3, 64):\n  try: os.fstat(fd); found.append(fd)\n  except OSError: pass\nprint(found)")
    assert r["stdout"] == "[]\n"


def test_the_file_system_is_read_only_apart_from_a_small_tmp(run):
    r = run(
        """for p in ["/usr/evil", "/box/evil", "/etc/evil", "/evil"]:
    try: open(p, "w").write("x"); print("WRITTEN", p)
    except OSError: pass
open("/tmp/ok", "w").write("fine"); print("tmp ok")
try:
    for n in range(10):
        with open(f"/tmp/big{n}", "wb") as f: f.write(b"x" * (10 * 1024 * 1024))
    print("WRITTEN 100 MB")
except OSError: print("tmp is full")""",
        time_ms=5000,
    )
    assert r["stdout"] == "tmp ok\ntmp is full\n"


def test_no_identity_no_environment_no_new_namespaces(run):
    r = run("""import os, signal, subprocess
print(sorted(os.environ), os.getuid(), os.getgid(), os.geteuid())
print(subprocess.run(["/usr/bin/unshare", "-U", "/usr/bin/true"], capture_output=True).returncode != 0)""")
    assert r["stdout"].splitlines() == ["['HOME', 'LANG', 'PATH', 'PWD'] 65534 65534 65534", "True"]


def test_programs_get_the_default_signal_behaviour(deps):
    code = '#include <csignal>\n#include <iostream>\nint main(){ std::cout << (signal(SIGPIPE, SIG_DFL)==SIG_DFL) << (signal(SIGXFSZ, SIG_DFL)==SIG_DFL); }'
    assert result(run_job(lang="cpp17", code=code), deps)["runs"][0]["stdout"] == "11"


def processes() -> int:
    return len(subprocess.run(["ps", "-U", str(os.getuid()), "-L", "--no-headers"], capture_output=True, text=True).stdout.splitlines())


def test_a_fork_bomb_is_contained(deps, run):
    # Room above what already runs under this user, so the bomb starts but can't take the machine.
    r = result(run_job(code="import os\nwhile True:\n    try: os.fork()\n    except OSError: pass", limits={"timeMs": 1000, "memoryMb": 64}), deps)["runs"][0]
    assert r["status"] == "TLE"
    time.sleep(0.5)
    left = subprocess.run(["pgrep", "-f", "-U", str(os.getuid()), "^/usr/bin/python3 -I -B main.py"], capture_output=True, text=True).stdout
    assert left == "", "every sandboxed process is gone"
    assert result(judge_job(code=SUM), deps)["verdict"] == "AC"


def test_an_output_flood_is_cut_off(deps):
    flood = 'import sys\nwhile True: sys.stdout.write("x" * 65536)'
    limits = {"timeMs": 5000, "memoryMb": 128}
    assert result(judge_job(code=flood, limits=limits), deps)["verdict"] == "WA"
    r = result(run_job(code=flood, limits=limits), deps)["runs"][0]
    assert r["status"] == "RE" and "output limit exceeded" in r["stderr"] and len(r["stdout"]) == 16 * MB


def test_output_of_exactly_the_limit_is_allowed():
    run = Run("/tmp", writable=False, command=["/usr/bin/printf", "x" * 1024], limits=LIMITS)
    o = run_in_sandbox(run)
    assert (o.exit_code, len(o.stdout), o.stdout_overflow) == (0, 1024, False)


def test_stdin_arguments_and_stderr(run):
    r = run('import sys\nsys.stderr.write("e" * 100000)\nprint(sys.stdin.read().upper(), sys.argv[1:])', stdin="hello", args=["42", "a b"])
    assert r["stdout"] == "HELLO ['42', 'a b']\n" and len(r["stderr"]) == 4096


def test_big_inputs(run, deps, bank):
    text = "x" * (8 * MB)
    assert run("import sys\nprint(len(sys.stdin.read()))", stdin=text)["stdout"] == f"{8 * MB}\n"
    assert run("print('did not read it')", stdin=text)["stdout"] == "did not read it\n"
    (bank / "p" / "big.in").write_text(text)
    (bank / "p" / "big.out").write_text(str(8 * MB))
    job = judge_job(code="import sys\nprint(len(sys.stdin.read()))", tests=[{"input": "p/big.in", "output": "p/big.out"}])
    assert result(job, deps)["verdict"] == "AC"


def test_closing_its_outputs_does_not_stop_the_clock(run):
    r = run("import os, time\nos.close(1); os.close(2)\ntime.sleep(30)", time_ms=500)
    assert r["status"] == "TLE" and r["timeMs"] < 3000


def test_a_sandbox_that_cannot_start_is_not_a_verdict(deps):
    o = run_in_sandbox(Run("/nonexistent-box", writable=False, command=["/usr/bin/true"], limits=LIMITS))
    assert "bwrap failed before starting the program" in o.spawn_error
    assert run_in_sandbox(Run("/tmp", writable=False, command=["/usr/bin/true"], limits=LIMITS), "no-such-bwrap").spawn_error
    # A program can't fake that: printing bwrap's message is just a runtime error.
    assert result(judge_job(code='import sys\nsys.stderr.write("bwrap: Can\'t mount\\n")\nsys.exit(1)'), deps)["verdict"] == "RE"


def test_odd_source_code(deps):
    assert result(judge_job(code='# \ud800\r\n' + SUM), deps)["verdict"] == "AC"
    assert result(run_job(runs=[{"args": ["a\0b"]}]), deps)["error"].startswith("judge failure")


def test_boxes_and_descriptors_are_cleaned_up(deps):
    result(judge_job(code=SUM), deps)
    before = sorted(os.listdir("/proc/self/fd"))
    for code in (SUM, "while True: pass", "print('x' * 10**8)"):
        result(judge_job(code=code, limits={"timeMs": 300, "memoryMb": 256}), deps)
    result(run_job(runs=[{"args": ["a\0b"]}]), deps)
    assert sorted(os.listdir("/proc/self/fd")) == before
    assert os.listdir(deps.box_root) == []


def test_runs_in_parallel_do_not_mix(run):
    seen = {}

    def one(n):
        seen[n] = run("print(input() * 1000)", stdin=str(n))["stdout"] == str(n) * 1000 + "\n"

    threads = [threading.Thread(target=one, args=(n,)) for n in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert seen == dict.fromkeys(range(4), True)


def test_starting_costs_less_than_the_allowance(run):
    assert min(run("pass")["timeMs"] for _ in range(3)) < 150
