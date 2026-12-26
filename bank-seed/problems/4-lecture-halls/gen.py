import random
import sys

seed, size = int(sys.argv[1]), int(sys.argv[2])
rng = random.Random(seed)
n = rng.randint(max(1, size // 2), size) if seed % 3 else size
horizon = rng.choice([20, 1000, 10**6])
longest = max(1, horizon // rng.choice([2, 10, 100]))
print(n)
for _ in range(n):
    s = rng.randint(0, horizon - 1)
    e = min(horizon, s + rng.randint(1, longest))
    print(s, e)
