import re
import sys

text = sys.stdin.read()
if not re.fullmatch(r"\d+\n\d+( \d+)*\n", text):
    sys.exit(1)
lines = text.split("\n")
n = int(lines[0])
h = [int(x) for x in lines[1].split()]
if not (1 <= n <= 10**5 and len(h) == n and all(1 <= x <= 10**6 for x in h)):
    sys.exit(1)
