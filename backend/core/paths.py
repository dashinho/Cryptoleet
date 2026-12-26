class Segment:
    """One part of a path, possibly empty: the view, not the router, refuses a bad value."""

    regex = "[^/]*"

    def to_python(self, value: str) -> str:
        return value

    def to_url(self, value: str) -> str:
        return value
