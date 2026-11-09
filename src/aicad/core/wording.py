"""Small text helpers the messages, tables and reports share: one copy each.

Pure Python: imports nothing of aicad."""
from xml.sax.saxutils import escape as xml_escape  # noqa: F401  (& < > escaped, for SVG and XML text)


def and_list(items) -> str:
    """`a`, `a and b`, `a, b and c` (at least one item)."""
    items = list(items)
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def count_text(n: int, noun: str) -> str:
    """`1 hole`, `3 holes`: the noun made plural with an `s` unless `n` is 1."""
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def md_cell(value) -> str:
    """A value as one Markdown table cell: on one line, its pipes escaped, never empty."""
    return " ".join(str(value).replace("|", "\\|").split()) or " "
