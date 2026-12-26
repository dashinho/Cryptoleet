"""Supported languages. Commands run inside the sandbox, with /box as the working directory."""
from typing import NamedTuple


class Language(NamedTuple):
    source: str  # file name the code is written to
    compile: list[str]  # a non-zero exit is a compile error
    run: list[str]  # the job's arguments are added at the end


LANGUAGES = {
    "python3": Language(
        source="main.py",
        # Only a syntax check: py_compile never executes the program.
        compile=["/usr/bin/python3", "-I", "-m", "py_compile", "main.py"],
        # -I ignores PYTHON* variables and the user's packages; -B writes no .pyc (the box is read-only).
        run=["/usr/bin/python3", "-I", "-B", "main.py"],
    ),
    "cpp17": Language(
        source="main.cpp",
        compile=["/usr/bin/g++", "-std=c++17", "-O2", "-pipe", "-DONLINE_JUDGE", "-o", "main", "main.cpp"],
        run=["./main"],
    ),
}
