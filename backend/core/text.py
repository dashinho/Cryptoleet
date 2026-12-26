# What JavaScript's trim() removes. Python's strip() also removes control characters like \x1c.
JS_WHITESPACE = "\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"


def well_formed(text: str) -> str:
    """JSON can hold half of a surrogate pair, which UTF-8 can't. Like Node, replace it."""
    return text.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
