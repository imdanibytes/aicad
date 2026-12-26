"""A round hole is drilled however it was modelled (`making.kernel.round_bores`), and one a drill would spoil isn't."""
import pytest

from aicad import Box, Cylinder, Extrude, N, Part, Sketch, build, kN, mm
from aicad.kernel.faces import faces_of
from aicad.kits import making, mech
from aicad.kits.making.kernel.round_bores import round_bores

DRILL = making.twist_drill("12mm drill", d=12 * mm, flute=40 * mm, out=60 * mm, holder=((20 * mm, 60 * mm),), force=300 * N)
ROUND, KEY = Sketch.circle(6 * mm), Sketch.rect(4 * mm, 16 * mm)


def bores(*cuts, body=None):
    """`(d, depth)` of what is read in a 60 x 40 x 20mm block with each `(sketch, depth, how far along)` cut in its top."""
    class Cut(Part):
        def build(self):
            self.body = Box(60 * mm, 40 * mm, 20 * mm) if body is None else body()
            for i, (sketch, depth, *along) in enumerate(cuts):
                self.add(f"cut_{i}", Extrude(sketch.on(self.body.top, offset=((along or [0])[0] * mm, 0 * mm)), depth, cut=True))

    result = build(Cut())
    assert result.built is not None and not [d for d in result.diagnostics if d.level == "error"], result.diagnostics
    shape = result.built.local_body.shape
    faces = faces_of(shape)
    return sorted((round(b.d, 3), round(b.depth, 3)) for b in round_bores(shape, faces, range(len(faces))))


@pytest.mark.parametrize("cuts, found", [
    ([(ROUND, 20 * mm)], [(12, 20)]),
    ([(ROUND, 20 * mm), (KEY, 20 * mm)], [(12, 20)]),  # a keyway at each side
    ([(ROUND, 20 * mm), (Sketch.circle(10 * mm), 8 * mm)], [(12, 12)]),  # the wide one ends in a step
    ([(ROUND, 15 * mm)], []),  # a floor, which a drill's point would cut into
    ([(Sketch.slot(30 * mm, 12 * mm), 20 * mm)], []),
    ([(ROUND, 20 * mm, 20), (Sketch.circle(4 * mm), 20 * mm, -20)], [(8, 20), (12, 20)]),
])
def test_the_holes_a_drill_can_make(cuts, found):
    assert bores(*cuts) == found


def test_a_shaft_is_no_hole():
    assert bores(body=lambda: Cylinder(6 * mm, 20 * mm)) == []


def test_metal_in_the_way_of_the_drill():
    """A D-shaped hole, and a pin left standing in a round one."""
    class Flat(Part):
        def build(self):
            self.body = Box(60 * mm, 40 * mm, 20 * mm)
            self.bore = Extrude(ROUND.on(self.body.top), 20 * mm, cut=True)
            self.flat = Extrude(Sketch.rect(12 * mm, 4 * mm).at(0 * mm, 6 * mm), 20 * mm)

    class Pin(Part):
        def build(self):
            self.body = Box(60 * mm, 40 * mm, 20 * mm)
            self.bore = Extrude(ROUND.on(self.body.top), 20 * mm, cut=True)
            self.bar = Extrude(Sketch.rect(14 * mm, 2 * mm), 5 * mm)

    for part in (Flat, Pin):
        shape = build(part()).built.local_body.shape
        faces = faces_of(shape)
        assert any(f for f in faces) and round_bores(shape, faces, range(len(faces))) == []


class Yoke(Part):
    """Two cheeks with one hole through both, cut as a circle."""

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        self.gap = Extrude(Sketch.rect(60 * mm, 10 * mm).on(self.body.front, offset=(-10 * mm, 0 * mm)), 40 * mm, cut=True)
        self.bore = Extrude(ROUND.on(self.body.top), 20 * mm, cut=True)


def test_a_hole_across_a_gap_is_one():
    shape = build(Yoke()).built.local_body.shape
    faces = faces_of(shape)
    assert [(round(b.d, 3), round(b.depth, 3), len(b.faces)) for b in round_bores(shape, faces, range(len(faces)))] == [(12, 20, 2)]


def test_a_gears_bore_is_drilled_and_holds_it():
    """`mech.SpurGear` cuts its own bore: its drill makes it, and a screw through it then holds the gear."""
    class Geared(mech.SpurGear):
        process = "cnc"
        material = "aluminium_6061"

        def checks(self):
            low, at, top = self.teeth.start, 30 * mm, 10 * mm
            strapped = making.straps((at, at, top), (-at, -at, top), rest=low, away=("+x", "-x"), raised=10 * mm, force=8 * kN,
                                     friction=0.2)
            held = making.bolted((0 * mm, 0 * mm, top), rest=low, washer=30 * mm, seat=40 * mm, raised=10 * mm, force=15 * kN,
                                 friction=0.2)
            mill = making.mill("2mm end mill", d=2 * mm, flute=11 * mm, out=12 * mm, holder=((6 * mm, 20 * mm),), force=30 * N)
            yield from making.route_ok(self, making.route(
                making.block(3 * mm, above=0 * mm, below=0 * mm), making.setup("op10", up="+z", tools=DRILL, hold=strapped),
                making.setup("op20", up="+z", tools=mill, hold=held), fine=1 * mm))

    got = build(Geared(mech.GearSpec(20, 3 * mm), 10 * mm, bore=12 * mm), level="medium")
    assert got.checks and all(c.status == "pass" for c in got.checks), [c.message for c in got.checks]
    assert "1 holes in 2 setups" in " ".join(c.message for c in got.checks)
