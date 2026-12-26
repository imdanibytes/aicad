"""`making.bolted`: a ring held to a plate by a screw through its bore, and each way that goes wrong."""
import pytest

from aicad import Cylinder, Holes, N, Part, build, kN, mm
from aicad.kits import making

HOLDER = ((40 * mm, 60 * mm),)
END = making.mill("8mm end mill", d=8 * mm, flute=20 * mm, out=30 * mm, holder=HOLDER, force=100 * N)
DRILL = making.twist_drill("12mm drill", d=12 * mm, flute=40 * mm, out=60 * mm, holder=((20 * mm, 60 * mm),), force=300 * N)


class Ring(Part):
    """A 50mm disc 10mm thick with a 12mm bore, sawn 3mm large."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Cylinder(25 * mm, 10 * mm)
        self.bore = Holes(12 * mm).through(self.body.top)


def checked(drilled=True, **kw):
    given = dict(rest=None, washer=24 * mm, seat=30 * mm, raised=10 * mm, force=10 * kN, friction=0.2) | kw

    class Routed(Ring):
        def checks(self):
            b = self.body
            top = 10 * mm
            strapped = making.straps((28 * mm, 0 * mm, top), (-28 * mm, 0 * mm, top), rest=b.bottom, away=("+x", "-x"),
                                     raised=10 * mm, force=8 * kN, friction=0.2)
            hold = making.bolted((0 * mm, 0 * mm, top), **(given | {"rest": b.bottom}))
            first = [making.setup("op10", up="+z", tools=(DRILL,), hold=strapped)] if drilled else []
            yield from making.route_ok(self, making.route(making.block(8 * mm, above=0 * mm, below=0 * mm), *first,
                                                          making.setup("op20", up="+z", tools=(END,), hold=hold), fine=1 * mm))

    return {c.name: c for c in build(Routed(), level="medium").checks}


def test_a_screw_through_the_bore_leaves_the_outside_free():
    got = checked()
    assert [c.status for c in got.values()] == ["pass"] * len(got), {k: c.message for k, c in got.items()}
    assert len(got) == 3


@pytest.mark.parametrize("given, words", [
    ({"drilled": False}, "has no hole through the part at its point yet"),
    ({"washer": 8 * mm}, "washer presses on nothing"),
    ({"force": 100 * N}, "op20"),
])
def test_what_is_wrong_with_it_is_said(given, words):
    bad = [c.message for c in checked(**given).values() if c.status == "fail"]
    assert any(words in m for m in bad), bad


def test_a_washer_over_the_metal_to_cut_is_in_the_way():
    bad = [c.message for c in checked(washer=54 * mm).values() if c.status == "fail"]
    assert any("body.side isn't made" in m for m in bad), bad
