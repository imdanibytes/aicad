"""Messages show a Quantity as `1mm` (its `str()`), and a tuple or list of
them item by item, never as `Quantity(value=1.0, dim='length')` (M2a final
review). Each case below gives a Quantity-bearing value where a message
echoes it back; a meta-test keeps `!r` off message values in the model
layer. Also: `Datum._one_frame`'s errors carry a path."""
import ast
import re
from pathlib import Path

import pytest

from aicad import (Box, Cylinder, Datum, Extrude, Part, Shell, Sketch, check, clearance, deg, fits, joint, mm,
                   polar)
from aicad.catalog import M3, fit
from aicad.core.directions import direction
from aicad.core.units import value_text
from aicad.errors import AicadError

SRC = Path(__file__).parents[1] / "src" / "aicad"
Q = 1 * mm


def test_value_text():
    assert value_text(Q) == "1mm"
    assert value_text((Q, 2 * mm)) == "(1mm, 2mm)"
    assert value_text([Q]) == "[1mm]"
    assert value_text((Q,)) == "(1mm,)"
    assert value_text((Q, (2 * mm, 3 * deg))) == "(1mm, (2mm, 3deg))"
    assert value_text("x") == "'x'" and value_text(None) == "None"


def _in_part(body):
    class P(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            self.cyl = Cylinder(2 * mm, 2 * mm).on(self.base.top)
            self.pins = Cylinder(1 * mm, 2 * mm).on(self.base.top).at_each([(0 * mm, 0 * mm), (5 * mm, 0 * mm)])
            body(self)

    P().record()


class _Other(Part):
    def build(self):
        self.base = Box(5 * mm, 5 * mm, 5 * mm)
        self.port("top", self.base.top)


def _joint(**kw):
    from aicad import Assembly

    class A(Assembly):
        def build(self):
            self.a = _Other()
            self.b = _Other()
            joint(self.a.top, self.b.top, **kw)

    A().record()


CASES = {
    "Datum.offsets heights": lambda: _in_part(lambda s: Datum.offsets(s.base.top, Q)),
    "Datum.frame at": lambda: _in_part(lambda s: Datum.frame(at=(Q, Q))),
    "Datum.frame normal": lambda: _in_part(lambda s: Datum.frame(normal=(Q, Q, Q))),
    "direction": lambda: direction((Q, 0, 0), "normal", None),
    "joint offset": lambda: _joint(offset=(Q, Q)),
    "joint flip": lambda: _joint(flip=Q),
    "placement offset": lambda: _in_part(lambda s: Box(Q, Q, Q).on(s.base.top, offset=(Q,))),
    "face reference": lambda: _in_part(lambda s: setattr(s, "sh", Shell(Q, Q))),
    "Extrude cut": lambda: _in_part(lambda s: Extrude(Sketch.rect(Q, Q).on(s.base.top), Q, cut=Q)),
    "circle side key": lambda: _in_part(lambda s: s.cyl.side[Q]),
    "pattern index": lambda: _in_part(lambda s: s.pins[Q]),
    "non-pattern index": lambda: _in_part(lambda s: s.base[Q]),
    "at_each list": lambda: _in_part(lambda s: Box(Q, Q, Q).on(s.base.top).at_each(Q)),
    "at_each pose": lambda: _in_part(lambda s: Box(Q, Q, Q).on(s.base.top).at_each([(Q,)])),
    "polar n": lambda: polar(Q, 5 * mm),
    "polygon n": lambda: Sketch.polygon(Q, across_flats=Q),
    "polygon points": lambda: Sketch.polygon(points=[(Q,), (Q,), (Q,)]),
    "fits part": lambda: fits(Q, inside=Q),
    "check name": lambda: check(Q, True),
    "unit mismatch": lambda: Q + 1 * deg,
    "clearance fit": lambda: clearance(M3, fit=Q),
    "fit mode": lambda: fit(M3, Q),
}


@pytest.mark.parametrize("name", list(CASES))
def test_no_message_shows_a_quantity_repr(name):
    with pytest.raises((AicadError, TypeError, AttributeError)) as info:
        CASES[name]()
    message = str(getattr(info.value, "message", info.value))
    assert "Quantity(" not in message, message
    assert "1mm" in message, message


_ECHO = re.compile(r"\{[^{}]*!r\}")
_ALLOWED = {  # (file, line text fragment): values that are never Quantities
    ("core/part_marks.py", "not a diagnostic code that can be allowed"),
    ("core/part.py", "has no attribute"),
    ("core/units.py", "a bound's op must be one of"),
    ("core/probes.py", "sim.probe {name!r}"),  # a probe's name, a str by then
}


def test_the_model_layer_never_echoes_a_value_by_repr():
    """In `core/`, `checks.py` and the catalog, a message echoes a user's
    value through `value_text()`, never `!r` (which prints a Quantity's
    repr)."""
    found = []
    for path in [*sorted((SRC / "core").glob("*.py")), SRC / "checks.py", SRC / "catalog" / "__init__.py"]:
        rel = str(path.relative_to(SRC))
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.JoinedStr):
                text = ast.unparse(node)
                if _ECHO.search(text) and not any(rel == f and frag in text for f, frag in _ALLOWED):
                    found.append(f"{rel}:{node.lineno}: {text}")
    assert found == []


def test_one_frame_errors_carry_a_path():
    class P(Part):
        def build(self):
            self.b = Box(5 * mm, 5 * mm, 5 * mm)
            self.levels = Datum.offsets(self.b.top, [1 * mm, 2 * mm])
            self.d = Datum.offset(self.levels, 1 * mm)

    class Q2(Part):
        def build(self):
            self.b = Box(5 * mm, 5 * mm, 5 * mm)
            self.d = Datum.offset([self.b.top, self.b.bottom], 1 * mm)

    for part, path, words in [(P, "p.levels", "p.levels is a pattern of 2 datums"), (Q2, "q2", "got 2 frames")]:
        with pytest.raises(AicadError) as info:
            part().record()
        err = info.value
        assert err.code == "bad-feature-args" and err.path == path and words in err.message
