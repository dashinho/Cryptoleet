import sys

tokens = sys.stdin.read().split()
n = int(tokens[0])
temps = [int(x) for x in tokens[1:]]
count = 0
for day in range(n):
    if day == 0:
        continue
    if max(temps[day], temps[day - 1]) == temps[day] and temps[day] != temps[day - 1]:
        count += 1
print(count)
