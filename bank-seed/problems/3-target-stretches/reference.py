import sys

data = sys.stdin.buffer.read().split()
n, k = int(data[0]), int(data[1])
seen = {0: 1}
prefix = 0
answer = 0
for x in data[2:2 + n]:
    prefix += int(x)
    answer += seen.get(prefix - k, 0)
    seen[prefix] = seen.get(prefix, 0) + 1
print(answer)
