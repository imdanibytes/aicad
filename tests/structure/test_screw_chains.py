"""Which holes on one axis a screw joins, and which round faces hold a rod (`kernel.connections`): the head's bore of a
counterbored ply, a clevis's washer gaps, a split ring that only wraps half its rod."""
import pytest

from aicad import M5, Assembly, Box, Cylinder, Datum, Extrude, Holes, Part, Sketch, build, build_order, deg, hole, mm, xyz
from aicad.kernel import connections


def ear(t, spec):
    """A 30 x 30 plate `t` thick, bored on its middle by `spec` from its -x side."""

    class Ear(Part):
        def build(self):
            self.body = Box(t, 30 * mm, 30 * mm).at(t / 2, 0 * mm, -15 * mm)
            self.side = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-x")
            self.bore = Holes(spec, at=[xyz(y=0 * mm, z=0 * mm)]).through(self.side)

    return Ear()


def clevis(far):
    """Two ears 28 mm apart on a bridge below: a clearance hole in the -x one, `far` in the +x one."""

    class Clevis(Part):
        def build(self):
            self.bridge = Box(40 * mm, 30 * mm, 10 * mm).at(0 * mm, 0 * mm, -45 * mm)
            self.ear_l = Box(6 * mm, 30 * mm, 60 * mm).at(-17 * mm, 0 * mm, -45 * mm)
            self.ear_r = Box(6 * mm, 30 * mm, 60 * mm).at(17 * mm, 0 * mm, -45 * mm)
            self.left = Datum.frame(at=(-20 * mm, 0 * mm, 0 * mm), normal="-x")
            self.right = Datum.frame(at=(20 * mm, 0 * mm, 0 * mm), normal="+x")
            self.clear = Holes(hole.clearance(M5), 6 * mm, at=[xyz(y=0 * mm, z=0 * mm)]).through(self.left)
            self.taken = Holes(far, 6 * mm, at=[xyz(y=0 * mm, z=0 * mm)]).through(self.right)

    return Clevis()


def _screws(assembly):
    r = build(assembly)
    assert r.built is not None, r.diagnostics
    return connections.graph(r.built).all_screws


@pytest.mark.parametrize("far", [hole.tapped(M5), hole.clearance(M5)], ids=["tapped", "nut"])
@pytest.mark.parametrize("gap", [0.2, 1.0, 7.0])
def test_a_clevis_bolt_starts_outside_its_ears_whatever_the_washer_gap(far, gap):
    """#251: past a gap over 0.5mm the screw was read as starting inside the clevis, at the tongue."""

    class Tilt(Assembly):
        def build(self):
            wide = (28 - 2 * gap) * mm
            self.yoke = clevis(far)
            self.tongue = ear(wide, hole.clearance(M5)).at(-wide / 2, 0 * mm, 0 * mm)

    [s] = _screws(Tilt())
    assert (s.a, s.b) == ("yoke", "tongue")
    assert s.through is not None and s.through.owner.name == "yoke"


@pytest.mark.parametrize("gap, joined", [(1.0, {("cover", "base")}), (8.0, {("plate", "base")})])
def test_a_screw_starts_past_a_gap_only_where_its_head_fits(gap, joined):
    """A cover 1mm over a plate is held by the plate's screw; one 8mm over it, an M5's 5mm head between, is not."""

    class Stack(Assembly):
        def build(self):
            self.cover = ear(4 * mm, hole.clearance(M5))
            self.plate = ear(4 * mm, hole.clearance(M5)).at((4 + gap) * mm, 0 * mm, 0 * mm)
            self.base = ear(12 * mm, hole.tapped(M5)).at((8 + gap) * mm, 0 * mm, 0 * mm)

    [s] = _screws(Stack())
    assert {(s.a, s.b)} == joined
    assert [name for name, _ in s.clamped] == (["plate"] if gap == 1.0 else [])


@pytest.mark.parametrize("way", [1, -1])
def test_the_head_bears_on_the_outer_bore_of_its_ply(way):
    """#177: of a ply's bores the innermost was read as the head's, so a counterbore's depth was lost."""
    from types import SimpleNamespace

    import numpy as np

    def bore(kid, spec, at, length):
        return connections._Bore(kid=kid, holes=SimpleNamespace(spec=spec), lo=0.0, hi=length,
                                 mouth=np.array([0.0, 0.0, way * at]), d=np.array([0.0, 0.0, float(way)]))

    seat = hole.clearance(M5, seat="counterbore")
    top = [bore("top", seat, 0.0, 3.0), bore("top", hole.clearance(M5), 3.0, 7.0)]
    [s] = connections._chained([*top, bore("bot", hole.tapped(M5), 10.0, 10.0)])
    assert s.through.spec is seat


class Ring(Part):
    """A ring round +z, bored 40mm, 20mm tall."""

    def build(self):
        self.tube = Cylinder(30 * mm, 20 * mm)
        self.bore = Holes(hole.bore(40 * mm, fit="press"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.tube.top)


class HalfRing(Ring):
    def build(self):
        super().build()
        self.across = Datum.frame(at=(0 * mm, -19.8 * mm, 20 * mm), normal="+z")
        self.gone = Extrude(Sketch.rect(80 * mm, 40 * mm).on(self.across), 20 * mm, cut=True)


class Post(Part):
    def build(self):
        self.rod = Cylinder(19.7 * mm, 60 * mm)


@pytest.mark.parametrize("ring, slides", [(HalfRing, 0), (Ring, 1)])
def test_only_a_ring_that_wraps_its_post_slides_on_it(ring, slides):
    """#252: half a clamp ring round a post was held to the post's axis, and could not be drawn off sideways."""

    class Clamp(Assembly):
        def build(self):
            self.post = Post().at(0 * mm, 0 * mm, -20 * mm)
            self.ring = ring().at(0 * mm, 0 * mm, 0 * mm, 30 * deg)

        def checks(self):
            yield build_order(self)

    r = build(Clamp(), level="heavy")
    assert r.built is not None, r.diagnostics
    assert len(connections.graph(r.built).link("post", "ring").slides) == slides
    assert all(c.passed for c in r.checks), [c.message for c in r.checks]
