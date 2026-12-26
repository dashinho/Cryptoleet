"""Comparing and trimming program output."""
import re

# What separates two values of an output: exactly JavaScript's \s, which the bank was checked with.
# Python's split() also splits on control characters such as \x1c.
_TOKEN = re.compile("[^\t\n\v\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]+")


def decode(data: bytes) -> str:
    return data.decode("utf-8", "replace")


def same_tokens(actual: bytes, expected: bytes) -> bool:
    """An output is right when it has the same whitespace-separated values as the expected one."""
    return _TOKEN.findall(decode(actual)) == _TOKEN.findall(decode(expected))


def truncate(text: str, max_bytes: int) -> str:
    """At most `max_bytes` of UTF-8, without cutting a character in half."""
    data = text.encode()
    return text if len(data) <= max_bytes else data[:max_bytes].decode("utf-8", "ignore")


def well_formed(value):
    """JSON can hold half of a surrogate pair ("\\ud800"), which can't be written to a file. Replaces
    it in every string of a decoded JSON value."""
    if isinstance(value, str):
        return value.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    if isinstance(value, list):
        return [well_formed(v) for v in value]
    if isinstance(value, dict):
        return {k: well_formed(v) for k, v in value.items()}
    return value
