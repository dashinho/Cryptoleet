import sys

data = sys.stdin.buffer.read().split()
n = int(data[0])
events = []
for i in range(n):
    s, e = int(data[1 + 2 * i]), int(data[2 + 2 * i])
    events.append((s, 1))
    events.append((e, -1))
# At equal times -1 sorts before +1: a hall is freed before it is reused.
events.sort()
current = best = 0
for _, delta in events:
    current += delta
    best = max(best, current)
print(best)
