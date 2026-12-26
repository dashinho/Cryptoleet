import sys

tokens = sys.stdin.read().split()
n = int(tokens[0])
h = [int(x) for x in tokens[1:]]
best = [1] * n
for i in range(n):
    for j in range(i):
        if h[j] < h[i] and best[j] + 1 > best[i]:
            best[i] = best[j] + 1
print(max(best))
