import random
import sys

seed, size = int(sys.argv[1]), int(sys.argv[2])
rng = random.Random(seed)
n = rng.randint(max(1, size // 2), size) if seed % 3 else size
spread = rng.choice([2, 10, 100])
t = [rng.randint(-spread, spread) for _ in range(n)]
print(n)
print(*t)
