import json
from typing import Any


def _refuse_constant(name: str):
    raise ValueError(f"{name} is not JSON")


def loads(text: str | bytes) -> Any:
    """Raises ValueError for anything that isn't JSON. Python alone accepts NaN and Infinity, and
    raises a different error for very deep nesting."""
    try:
        return json.loads(text, parse_constant=_refuse_constant)
    except RecursionError:
        raise ValueError("nested too deeply") from None
