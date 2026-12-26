import sys

data = sys.stdin.buffer.read().split()
n = int(data[0])
t = list(map(int, data[1:1 + n]))
print(sum(1 for i in range(1, n) if t[i] > t[i - 1]))
