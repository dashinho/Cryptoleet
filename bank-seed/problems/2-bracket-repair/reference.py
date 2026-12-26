import sys

s = sys.stdin.readline().strip()
depth = 0
needed = 0
for c in s:
    if c == "(":
        depth += 1
    elif depth > 0:
        depth -= 1
    else:
        needed += 1
print(needed + depth)
