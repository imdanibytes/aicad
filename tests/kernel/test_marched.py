"""Rounds along freeform faces, marched by aicad and pasted on, and the skin built in runs that carry on smoothly."""
import math

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Curve

from aicad import Box, Datum, Extrude, Fillet, Part, Sketch, Skin, mm
from aicad.core.graph import ModelError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import area, edge_length, edges_of, faces_of, shared_edges, sound_solid, volume
from aicad.kernel.fillet_heal import roll
from aicad.kernel.surfaces import normal_near
from aicad.kernel.marched import marched
from aicad.kernel.nondestructive import nd_common


def ring(at, r, out, n=24):
    """A ring of radius `r` round the point `at` (x, y), square to the way round the z axis there: `out` is outward."""
    return [((at[0] + r * math.cos(2 * math.pi * k / n) * out[0]) * mm,
             (at[1] + r * math.cos(2 * math.pi * k / n) * out[1]) * mm, r * math.sin(2 * math.pi * k / n) * mm)
            for k in range(n)]


def volute(turns=8, step=30):
    """Rings that grow as they go round a disc of radius 40."""
    rings = []
    for k in range(turns):
        a, r = math.radians(step * k), 14 + 1.2 * k
        rings.append(ring(((40 + 0.6 * r) * math.cos(a), (40 + 0.6 * r) * math.sin(a)), r, (math.cos(a), math.sin(a))))
    return rings


class Disc(Part):
    def build(self):
        self.low = Datum.offset(self.origin, -8 * mm)
        self.disc = Extrude(Sketch.circle(45 * mm).on(self.low), 16 * mm)
        self.tube = Skin(volute())


def named(body) -> dict:
    """The body's faces by the feature and role that made them."""
    by = {}
    for key, tags in body.table.faces.items():
        for tag in tags:
            by.setdefault((tag.feature.name, tag.role), []).append(key)
    return by


@pytest.fixture(scope="module")
def disc():
    return evaluate(Disc()).body


@pytest.mark.parametrize("r", [1.0, 2.5, 4.0, 6.0])
def test_a_ball_is_followed_along_a_freeform_face(disc, r):
    """The wedge it leaves is sound, and lies wholly outside the body it was rolled on."""
    by = named(disc)
    [edge] = shared_edges(by["tube", "side"], by["disc", "end"])
    made, why = roll(disc.shape, edge, r, [edge])
    assert made is not None, why
    assert sound_solid(made.solid)
    assert volume(nd_common(made.solid, disc.shape).Shape()) < 1e-3 * volume(made.solid)


def test_a_wedge_between_flat_faces_is_the_corner_a_circle_leaves():
    """Marched along a straight inside corner, where the answer is known."""
    class Step(Part):
        def build(self):
            self.base = Box(40 * mm, 60 * mm, 10 * mm)
            self.wall = Box(10 * mm, 60 * mm, 20 * mm).on(self.base.top)
    body = evaluate(Step()).body
    by = named(body)
    edge = next(e for e in shared_edges(by["wall", "side"], by["base", "end"]) if edge_length(e) > 50)
    a = next(k.face for k in by["wall", "side"] if any(e.IsSame(edge) for e in edges_of(k.face)))
    wedge, why = marched(edge, a, by["base", "end"][0].face, 5.0, 0.0)
    assert not why
    assert volume(wedge.solid) == pytest.approx((1 - math.pi / 4) * 25 * 60, rel=1e-6)
    assert area(wedge.blend) == pytest.approx(math.pi / 2 * 5 * 60, rel=1e-6)


def test_a_closed_edge_is_marched_all_round():
    class Boss(Part):
        def build(self):
            self.base = Box(80 * mm, 80 * mm, 10 * mm)
            self.horn = Skin([[((12 + 0.02 * z * z) * math.cos(t) * mm, (9 + 0.02 * z * z) * math.sin(t) * mm, z * mm)
                               for t in (2 * math.pi * k / 24 for k in range(24))] for z in (0, 8, 16, 24, 32)])
    body = evaluate(Boss()).body
    by = named(body)
    edges = shared_edges(by["horn", "side"], by["base", "end"])
    assert len(edges) == 1
    made, why = roll(body.shape, edges[0], 3.0, edges)
    assert made is not None, why
    assert sound_solid(made.solid)


def test_a_fillet_rounds_what_occt_does_not():
    """The volute's shoulder: OCCT's fillet fails at this radius (OCCT-1031), and the body comes out rounded all the
    same, one face of it the round, named as any fillet's."""
    class Rounded(Disc):
        def build(self):
            super().build()
            self.shoulder = Fillet(3 * mm, edges_between=(self.tube.side, self.disc.end))
    built = evaluate(Rounded())
    body = built.body
    assert sound_solid(body.shape)
    by = named(body)
    assert len(by["shoulder", "faces"]) == 1
    assert not shared_edges(by["tube", "side"], by["disc", "end"])  # nothing of the edge is left sharp


def test_two_runs_of_one_skin_meet_without_a_crease():
    rings = volute()

    class Runs(Part):
        def build(self):
            self.one = Skin(rings, run=(0, 4))
            self.two = Skin(rings, run=(4, 7))
    body = evaluate(Runs()).body
    by = named(body)
    whole = evaluate(whole_skin(rings)).body
    assert volume(body.shape) == pytest.approx(volume(whole.shape), rel=1e-3)
    for a in by["one", "side"]:
        for b in by["two", "side"]:
            for edge in shared_edges([a], [b]):
                curve = BRepAdaptor_Curve(edge)
                p = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
                n, m = (normal_near(k.face, (p.X(), p.Y(), p.Z()))[0] for k in (a, b))
                assert sum(x * y for x, y in zip(n, m)) == pytest.approx(1, abs=1e-9)
    assert len(faces_of(body.shape)) >= 3


def whole_skin(rings):
    class Whole(Part):
        def build(self):
            self.one = Skin(rings)
    return Whole()


@pytest.mark.parametrize("run", [(4, 2), (0, 9), (0,), (True, 3), "all"])
def test_a_run_names_two_of_its_rings(run):
    with pytest.raises(ModelError, match="run= is the first and last ring"):
        Skin(volute(), run=run)


def test_a_side_of_edges_between_may_be_several_faces():
    class Two(Part):
        def build(self):
            self.base = Box(60 * mm, 40 * mm, 10 * mm)
            self.a = Extrude(Sketch.rect(10 * mm, 10 * mm).on(self.base.top, offset=(-15 * mm, 0 * mm)), 10 * mm)
            self.b = Extrude(Sketch.rect(10 * mm, 10 * mm).on(self.base.top, offset=(15 * mm, 0 * mm)), 10 * mm)
            self.root = Fillet(2 * mm, edges_between=((self.a.side, self.b.side), self.base.top))
    body = evaluate(Two()).body
    by = named(body)
    assert len(by["root", "faces"]) == 8  # four sides of each
