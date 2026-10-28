"""A split housing bored together (plan rev 2 item 10, the reducer's finding 8): a plummer-block-like housing, its
base and cap split at the bore's axis and bolted together, bored with one bar (`mech.split_bore`). Both halves are
one cylinder; `mech.split_bores` passes a split through the axis and fails one off it, naming how far; each part's
hole table lists its half with its fit, bored with the other bolted on, and its drawing's callout says so."""
import pytest

from aicad import M6, Assembly, Box, Holes, Part, build, hole, mm, xyz
from aicad.core.graph import ModelError
from aicad.kits import mech
from aicad.profile import Profile

CNC = Profile(process="cnc", material="aluminium_6061")
SPLIT = 25.0  # the split's height: the bore's axis on it
D = 30.0


class Base(Part):  # the block below the split, its feet holes and the cap's tapped holes
    def build(self):
        self.body = Box(90 * mm, 30 * mm, SPLIT * mm)
        self.taps = Holes(hole.tapped(M6, thread_length=10 * mm), depth=14 * mm,
                          at=[xyz(x=x * mm, y=0 * mm) for x in (-32, 32)]).through(self.body.top)


class Cap(Part):  # the cap above it, bolted down by two M6
    def build(self):
        self.body = Box(90 * mm, 30 * mm, 25 * mm)
        self.screws = Holes(hole.clearance(M6), at=[xyz(x=x * mm, y=0 * mm) for x in (-32, 32)]).through(self.body.top)


def housing(z: float = SPLIT, d: float = D, fit: str = "H7"):
    class Plummer(Assembly):
        def build(self):
            self.base = Base()
            self.cap = Cap().at(0 * mm, 0 * mm, SPLIT * mm)
            self.seat = mech.split_bore(self.base, self.cap, start=(0 * mm, -20 * mm, z * mm),
                                        end=(0 * mm, 20 * mm, z * mm), d=d * mm, fit=fit)

        def checks(self):
            yield from mech.split_bores(self)

    return Plummer()


@pytest.fixture(scope="module")
def plummer():
    return build(housing(), CNC)


def test_the_split_through_the_axis_passes_and_both_halves_are_the_whole_bore(plummer):
    [c] = [c for c in plummer.checks if c.name.startswith("split bore")]
    assert c.passed, c.message
    assert "base's half spans 180.0deg" in c.message and "cap's 180.0deg" in c.message, c.message
    assert "bored in one setup" in c.message
    from aicad.kernel.split_bores import halves

    kids = plummer.built.children
    got = [halves(kids[n], (0, -20, SPLIT), (0, 1, 0), D / 2) for n in ("base", "cap")]
    assert abs(sum(h.turn for h in got) - 2 * 3.141592653589793) < 1e-6  # together the whole cylinder
    assert all(abs(h.t0 - 5) < 1e-6 and abs(h.t1 - 35) < 1e-6 for h in got), got  # through the 30mm block


def test_a_split_off_the_axis_fails_naming_how_far():
    r = build(housing(z=SPLIT + 3), CNC)
    [c] = [c for c in r.checks if c.name.startswith("split bore")]
    assert not c.passed and "passes 3mm off the bore's axis" in c.message, c.message
    assert "split the housing through the axis" in c.message


def test_each_halfs_hole_table_row_and_callout_name_the_other(plummer):
    from aicad.drawing.callouts import hole_callouts
    from aicad.kernel.fab_holes import hole_rows
    from aicad.kernel.shop_frame import shop_frame

    for name, other in (("base", "cap"), ("cap", "base")):
        node = plummer.built.children[name]
        rows, found = hole_rows(node, shop_frame(node, CNC), CNC, {}, assembly=plummer.built)
        [row] = [r for r in rows if r.kind == "split bore"]
        assert row.feature == "seat (split)" and row.size == "Ø30" and row.depth == "thru", row
        assert row.for_ == f"H7 fit, bored with {other} bolted on", row.for_
        assert row.face in ("+Y", "-Y") and not found  # no unlisted-hole: half a bore is no drilled hole
        [callout] = [c for c in hole_callouts(rows) if c.feature.endswith(".seat")]
        assert callout.text == f"⌀30 H7 (+0.021/0) THRU, bored with {other} bolted on", callout.text


def test_the_drawing_calls_the_half_out_with_its_fit(plummer):
    from aicad.drawing.svg import write_svg
    from aicad.kernel.drawing import part_drawing

    sheet, _ = part_drawing(plummer, "plummer.cap", CNC)
    svg = write_svg(sheet)
    assert "H7 (+0.021/0) THRU, bored with base bolted on" in svg, [l for l in svg.splitlines() if "H7" in l]


@pytest.mark.parametrize("kwargs, words", [
    ({"d": -3 * mm}, "d= must be over 0mm"),
    ({"d": 30}, "d= is the bore's diameter, a length"),
    ({"fit": 7}, "fit= is the bore's ISO 286 class"),
    ({"end": (0 * mm, -20 * mm, 25 * mm)}, "they are the same point"),
    ({"start": (0, 0)}, "start= is a point (x, y, z)"),
])
def test_bad_arguments_are_refused_at_the_call(kwargs, words):
    args = {"start": (0 * mm, -20 * mm, 25 * mm), "end": (0 * mm, 20 * mm, 25 * mm), "d": 30 * mm, **kwargs}

    class Bad(Assembly):
        def build(self):
            self.base = Base()
            self.cap = Cap().at(0 * mm, 0 * mm, SPLIT * mm)
            self.seat = mech.split_bore(self.base, self.cap, **args)

    r = build(Bad(), CNC)
    errors = [d for d in r.diagnostics if d.level == "error"]
    assert errors and words in errors[0].message, [d.message for d in errors]


def test_a_part_bored_with_itself_or_outside_an_assembly_is_refused():
    class Self(Assembly):
        def build(self):
            self.base = Base()
            self.seat = mech.split_bore(self.base, self.base, start=(0 * mm, -20 * mm, 25 * mm),
                                        end=(0 * mm, 20 * mm, 25 * mm), d=30 * mm)

    r = build(Self(), CNC)
    assert any("can't be bored with itself" in d.message for d in r.diagnostics if d.level == "error")
    with pytest.raises(ModelError, match="belongs in an Assembly's build"):
        mech.split_bore(Base(), Cap(), start=(0 * mm, 0 * mm, 0 * mm), end=(0 * mm, 1 * mm, 0 * mm), d=3 * mm)
