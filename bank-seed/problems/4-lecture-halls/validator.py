import re
import sys

text = sys.stdin.read()
if not re.fullmatch(r"\d+\n(\d+ \d+\n)+", text):
    sys.exit(1)
lines = text.split("\n")
n = int(lines[0])
if not (1 <= n <= 5 * 10**4 and len(lines) == n + 2):
    sys.exit(1)
for line in lines[1:n + 1]:
    s, e = map(int, line.split())
    if not (0 <= s < e <= 10**6):
        sys.exit(1)
