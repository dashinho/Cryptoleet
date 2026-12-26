import random
import sys

seed, size = int(sys.argv[1]), int(sys.argv[2])
rng = random.Random(seed)
n = rng.randint(max(1, size // 2), size) if seed % 3 else size
bias = rng.choice([0.5, 0.5, 0.35, 0.65, 0.48])
print("".join("(" if rng.random() < bias else ")" for _ in range(n)))
