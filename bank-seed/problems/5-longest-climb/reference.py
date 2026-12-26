import sys
from bisect import bisect_left

data = sys.stdin.buffer.read().split()
n = int(data[0])
# tails[j] = smallest last altitude of an increasing subsequence of length j + 1.
tails = []
for x in map(int, data[1:1 + n]):
    j = bisect_left(tails, x)
    if j == len(tails):
        tails.append(x)
    else:
        tails[j] = x
print(len(tails))
