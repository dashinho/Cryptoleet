import random
import sys

seed, size = int(sys.argv[1]), int(sys.argv[2])
rng = random.Random(seed)
n = rng.randint(max(1, size // 2), size) if seed % 3 else size
spread = rng.choice([1, 2, 5, 100])
a = [rng.randint(-spread, spread) for _ in range(n)]
mode = seed % 4
if mode == 0:
    k = 0
elif mode == 1:
    l = rng.randrange(n)
    r = rng.randrange(l, n)
    k = sum(a[l:r + 1])
elif mode == 2:
    k = rng.randint(-spread * 3, spread * 3)
else:
    k = 10**7  # usually no stretch at all
print(n, k)
print(*a)
