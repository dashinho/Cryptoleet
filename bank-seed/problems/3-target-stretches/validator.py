import re
import sys

text = sys.stdin.read()
if not re.fullmatch(r"\d+ -?\d+\n-?\d+( -?\d+)*\n", text):
    sys.exit(1)
first, second = text.split("\n")[:2]
n, k = map(int, first.split())
a = [int(x) for x in second.split()]
if not (1 <= n <= 10**5 and -10**7 <= k <= 10**7 and len(a) == n and all(-100 <= x <= 100 for x in a)):
    sys.exit(1)
