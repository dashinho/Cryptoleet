import random
import sys

seed, size = int(sys.argv[1]), int(sys.argv[2])
rng = random.Random(seed)
n = rng.randint(max(1, size // 2), size) if seed % 3 else size
shape = seed % 4
top = rng.choice([3, 50, 10**6])
if shape == 0:
    h = [rng.randint(1, top) for _ in range(n)]
elif shape == 1:
    # A noisy upward trend, so the answer is long.
    h = [min(10**6, max(1, i * 10 + rng.randint(-40, 40) + 50)) for i in range(n)]
elif shape == 2:
    # A noisy downward trend, so the answer is short.
    h = [min(10**6, max(1, 10**6 - i * 10 + rng.randint(-40, 40))) for i in range(n)]
else:
    h = sorted(rng.randint(1, top) for _ in range(n))
print(n)
print(*h)
