import re
import sys

text = sys.stdin.read()
if not re.fullmatch(r"[()]{1,100000}\n", text):
    sys.exit(1)
