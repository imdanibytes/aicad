"""A part's colour (the small gaps, 2026-10-27; LEGO findings 5): what it looks like, for the renders, the STEP
files and the BOM. A part sets `colour` as a class attribute or a constructor keyword (`Brick1x4(colour="red")`);
None defers to the nearest owner that sets one, then to none (the renders' palette, the STEP's process colour, an
empty BOM cell). It is not geometry: no check reads it.

A colour is one of:
- `"#RRGGBB"` (or `"#RGB"`), sRGB;
- a name of `NAMED` (`"red"`, `"dark grey"`), the CSS colour of that name where CSS has one;
- a name of your own and its value, `"LEGO bright red #C91A09"`: the name is what the BOM shows, the value what is
  drawn.

Anything else is `bad-colour` (it stops the build), read when the tree is recorded (`check_colours`).

Pure Python: never imports OCP or `aicad.kernel`."""
import re

from aicad.errors import AicadError

# CSS's named colours (CSS Color Module Level 4) of the commonest names, and the greys spelt both ways.
NAMED = {
    "black": "#000000", "white": "#FFFFFF", "red": "#FF0000", "green": "#008000", "blue": "#0000FF",
    "yellow": "#FFFF00", "orange": "#FFA500", "purple": "#800080", "pink": "#FFC0CB", "brown": "#A52A2A",
    "tan": "#D2B48C", "beige": "#F5F5DC", "navy": "#000080", "teal": "#008080", "olive": "#808000",
    "maroon": "#800000", "silver": "#C0C0C0", "gold": "#FFD700", "grey": "#808080", "gray": "#808080",
    "light grey": "#D3D3D3", "light gray": "#D3D3D3", "dark grey": "#A9A9A9", "dark gray": "#A9A9A9",
}

_HEX = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})")


class ColourError(AicadError):
    """A part's `colour` that is none of `aicad.colour`'s forms."""

    code = "bad-colour"


def _expanded(value: str) -> str:
    h = value[1:]
    return "#" + (h if len(h) == 6 else "".join(c * 2 for c in h)).upper()


def parse(value) -> tuple[str, str]:
    """`(name, "#RRGGBB")` of a colour: its name as the BOM shows it (the hex itself for a bare value) and its sRGB
    value; `ColourError` for anything else."""
    if isinstance(value, str):
        text = " ".join(value.split())
        if _HEX.fullmatch(text):
            return _expanded(text), _expanded(text)
        if text.lower() in NAMED:
            return text, NAMED[text.lower()]
        name, _, last = text.rpartition(" ")
        if name and _HEX.fullmatch(last):
            return name, _expanded(last)
    shown = f"{value!r}" if isinstance(value, str) else f"(expected a string, got {type(value).__name__})"
    raise ColourError(f"colour {shown} is not a colour: give \"#RRGGBB\", a name ({', '.join(sorted(NAMED))}), "
                      f"or a name and its value, \"bright red #C91A09\"")


def rgb(value: str) -> tuple[int, int, int]:
    """A colour's sRGB value, 0-255 each."""
    h = parse(value)[1]
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def declared(part):
    """`(colour, part that set it)`: the nearest of `part` and its owners whose `colour` is not None; `(None, None)`."""
    node = part
    while node is not None:
        value = getattr(node, "colour", None)
        if value is not None:
            return value, node
        node = node.__dict__.get("_owner")
    return None, None


def colour_of(part) -> str | None:
    """`part`'s effective colour as given (its own, else its nearest owner's), None where no part sets one."""
    return declared(part)[0]


def check_colours(root) -> None:
    """Raise `bad-colour` for the first part in `root`'s recorded tree (parents first) whose own colour is none of
    the forms, at the line of the class (or the call) that set it."""
    stack = [root]
    while stack:
        part = stack.pop()
        value = getattr(part, "colour", None)
        if value is not None:
            try:
                parse(value)
            except ColourError as err:
                err.path = getattr(part, "path", None)
                if "colour" in vars(part):  # a constructor keyword: the call's line
                    err.source = getattr(part, "_call_source", None)
                else:
                    from aicad.process import (
                        _setter_source,  # the class line that set it, as process's are
                    )

                    err.source = _setter_source(part, "colour")
                raise
        stack.extend(reversed(list(part.__dict__.get("_children", {}).values())))
