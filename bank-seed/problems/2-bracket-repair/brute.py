import sys

s = sys.stdin.readline().strip()
# Matched pairs can be removed without changing the answer; what is left is
# ")))...(((", and each leftover needs its own partner.
while "()" in s:
    s = s.replace("()", "")
print(len(s))
