"""Messages from the browser. Anything that doesn't fit gets a bad_message error."""
from core.strict_json import loads
from core.validation import Rule, check, describe, expect, pattern, text, uuid_text
from races.engine.ports import Message

_room_code: Rule = pattern("[A-HJ-NP-Z2-9]{6}", "room codes are 6 characters")
_code = {"roomId": uuid_text, "lang": text(1, 32), "code": text()}

MESSAGES: dict[str, dict[str, Rule]] = {
    "create": {},
    "join": {"roomCode": _room_code},
    "spectate": {"roomCode": _room_code},
    "ready": {"roomId": uuid_text, "ready": lambda value: expect("boolean", value)},
    "run": _code,
    "submit": _code,
    "leave": {"roomId": uuid_text},
}
_NOT_A_TYPE = "type: Invalid discriminator value. Expected " + " | ".join(f"'{name}'" for name in MESSAGES)


class BadMessage(Exception):
    def __init__(self, message: str, re: object = None):
        super().__init__(message)
        self.reply = {"type": "error", "code": "bad_message", "message": message}
        if isinstance(re, str):
            self.reply["re"] = re


def parse_message(raw: str | None) -> Message:
    """The message with checked fields, or BadMessage. Binary frames arrive here as None."""
    try:
        data = loads(raw or "")
    except ValueError:
        raise BadMessage("messages are JSON text") from None
    kind = data.get("type") if isinstance(data, dict) else None
    if isinstance(data, dict) and not (isinstance(kind, str) and kind in MESSAGES):
        raise BadMessage(_NOT_A_TYPE, kind)
    clean, issues = check(data, MESSAGES.get(kind, {}))
    if issues:
        raise BadMessage(describe(issues[0]), kind)
    return {"type": kind, **clean}
