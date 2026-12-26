import math


def js_round(x: float) -> int:
    """Rounds halves up like JavaScript's Math.round. Python's round() sends them to the even
    number, which would change ratings."""
    return math.floor(x + 0.5)
