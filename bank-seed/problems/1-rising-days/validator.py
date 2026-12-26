import re
import sys

text = sys.stdin.read()
if not re.fullmatch(r"\d+\n-?\d+( -?\d+)*\n", text):
    sys.exit(1)
lines = text.split("\n")
n = int(lines[0])
t = [int(x) for x in lines[1].split()]
if not (1 <= n <= 2 * 10**4 and len(t) == n and all(-100 <= x <= 100 for x in t)):
    sys.exit(1)
