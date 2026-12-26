"""Input checks that give the same messages as the Node services (which use zod).

A rule takes a raw value and returns the clean one, or raises Invalid with the message.
"""
import math
import re
from collections.abc import Callable, Mapping
from typing import Any

from core.body import UNDEFINED
from core.errors import ApiError
from core.text import JS_WHITESPACE

UUID_PATTERN = (
    "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}"
    "|00000000-0000-0000-0000-000000000000|ffffffff-ffff-ffff-ffff-ffffffffffff"
)

MAX_SAFE_INTEGER = 2**53 - 1  # JavaScript's

Rule = Callable[[Any], Any]


class Invalid(Exception):
    """Its arguments are the messages: usually one."""


def type_name(value: Any) -> str:
    if value is UNDEFINED:
        return "undefined"
    if value is None:
        return "null"
    for kind, name in ((bool, "boolean"), ((int, float), "number"), (str, "string"), (list, "array")):
        if isinstance(value, kind):
            return name
    return "object"


def expect(kind: str, value: Any) -> Any:
    if type_name(value) != kind:
        raise Invalid(f"Invalid input: expected {kind}, received {type_name(value)}")
    return value


def text(minimum: int = 0, maximum: int | None = None, too_short: str | None = None, too_long: str | None = None) -> Rule:
    def rule(value: Any) -> str:
        problems = [] if isinstance(value, str) else [f"Invalid input: expected string, received {type_name(value)}"]
        if isinstance(value, (str, list)):  # zod measures an array too
            kind, unit = ("string", "characters") if isinstance(value, str) else ("array", "items")
            if len(value) < minimum:
                problems.append(too_short or f"Too small: expected {kind} to have >={minimum} {unit}")
            if maximum is not None and len(value) > maximum:
                problems.append(too_long or f"Too big: expected {kind} to have <={maximum} {unit}")
        if problems:
            raise Invalid(*problems)
        return value

    return rule


def pattern(regex: str, message: str) -> Rule:
    compiled = re.compile(regex)

    def rule(value: Any) -> str:
        # fullmatch: Python's $ also matches before a final newline.
        if not compiled.fullmatch(expect("string", value)):
            raise Invalid(message)
        return value

    return rule


uuid_text = pattern(UUID_PATTERN, "Invalid UUID")


def nullable(inner: Rule) -> Rule:
    return lambda value: None if value is None else inner(value)


def optional(inner: Rule, default: Any = None) -> Rule:
    return lambda value: default if value is UNDEFINED else inner(value)


def to_number(raw: Any) -> float:
    """JavaScript's Number() for a query parameter."""
    s = raw.strip(JS_WHITESPACE) if isinstance(raw, str) else "?"
    if s == "":
        return 0
    if re.fullmatch(r"0[xX][0-9a-fA-F]+|0[oO][0-7]+|0[bB][01]+", s):
        return int(s, 0)
    if re.fullmatch(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", s):
        return float(s)
    if re.fullmatch(r"[+-]?Infinity", s):
        return float(s)
    return math.nan


def query_int(minimum: int, maximum: int) -> Rule:
    def rule(raw: Any) -> int:
        n = to_number(raw)
        if not math.isfinite(n):
            raise Invalid(f"Invalid input: expected number, received {str(n).replace('inf', 'Infinity').replace('nan', 'NaN')}")
        if n != int(n):
            raise Invalid("Invalid input: expected int, received number")
        problems = []
        if abs(n) > MAX_SAFE_INTEGER:
            problems.append(f"Too big: expected int to be <={MAX_SAFE_INTEGER}" if n > 0 else f"Too small: expected int to be >=-{MAX_SAFE_INTEGER}")
        if n < minimum:
            problems.append(f"Too small: expected number to be >={minimum}")
        if n > maximum:
            problems.append(f"Too big: expected number to be <={maximum}")
        if problems:
            raise Invalid(*problems)
        return int(n)

    return rule


def check(data: Any, rules: dict[str, Rule]) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Applies one rule per key; unknown keys are ignored. Returns (clean values, problems)."""
    if not isinstance(data, Mapping):
        return {}, [{"path": "", "message": f"Invalid input: expected object, received {type_name(data)}"}]
    clean, issues = {}, []
    for key, rule in rules.items():
        try:
            clean[key] = rule(data.get(key, UNDEFINED))
        except Invalid as err:
            issues += [{"path": key, "message": message} for message in err.args]
    return clean, issues


def describe(issue: dict[str, str]) -> str:
    return f"{issue['path']}: {issue['message']}" if issue["path"] else issue["message"]


def parse(data: Any, rules: dict[str, Rule]) -> dict[str, Any]:
    """The clean values, or a 400 that lists every problem."""
    clean, issues = check(data, rules)
    if issues:
        raise ApiError(400, "invalid_input", describe(issues[0]), issues)
    return clean


def query(request) -> dict[str, Any]:
    """Query parameters; one given twice becomes a list, which no rule accepts."""
    return {key: values[0] if len(values) == 1 else values for key, values in request.GET.lists()}
