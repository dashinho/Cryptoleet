import sys

tokens = sys.stdin.read().split()
n, k = int(tokens[0]), int(tokens[1])
a = [int(x) for x in tokens[2:]]
count = 0
for l in range(n):
    total = 0
    for r in range(l, n):
        total += a[r]
        if total == k:
            count += 1
print(count)
