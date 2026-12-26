import sys

tokens = sys.stdin.read().split()
n = int(tokens[0])
talks = [(int(tokens[1 + 2 * i]), int(tokens[2 + 2 * i])) for i in range(n)]
# The busiest moment is always the start of some talk.
best = 0
for start, _ in talks:
    busy = sum(1 for s, e in talks if s <= start < e)
    best = max(best, busy)
print(best)
