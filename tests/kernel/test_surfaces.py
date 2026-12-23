"""Freeform surface readings (the mouse): `kernel.surfaces` (principal curvatures signed convex/concave, a face's
least radii, how two faces meet), `aicad measure`'s `curvature()` and `continuity()`, and the `smooth()` check.

Expected values are written here from the shapes' own sizes: a ball's radius, a bore's, a fillet's 1/r jump."""
import pytest

from aicad import Box, Cylinder, Fillet, Holes, Part, build, deg, mm, smooth
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import faces_of
from aicad.kernel.measure_expr import measure
from aicad.kernel import surfaces
from aicad.profile import Profile


class Rounded(Part):
    r = 4.0

    def build(self):
        self.block = Box(40 * mm, 30 * mm, 20 * mm)
        self.round = Fillet(self.r * mm, edges_between=(self.block.top, self.block.front))


class Bored(Part):
    def build(self):
        self.block = Box(40 * mm, 40 * mm, 10 * mm)
        self.bore = Holes(12 * mm, at=[(0 * mm, 0 * mm)]).through(self.block.top)


class Post(Part):
    def build(self):
        self.post = Cylinder(5 * mm, 20 * mm)


def _built(part):
    return build(part, Profile(process="none"))


def _faces(part, ref):
    return [k.face for k in evaluate(part).faces(ref)]


def test_a_cylinder_reads_its_radius_convex_and_a_bore_concave():
    post = Post()
    built = evaluate(post)
    curved = [f for f in faces_of(built.body.shape) if surfaces.curvature(f).convex is not None]
    assert len(curved) == 1
    c = surfaces.curvature(curved[0])
    assert c.convex[0] == pytest.approx(5.0, abs=1e-6) and c.concave is None
    bored = Bored()
    (wall,) = _faces(bored, bored.bore.wall)
    c = surfaces.curvature(wall)
    assert c.concave[0] == pytest.approx(6.0, abs=1e-6) and c.convex is None


def test_a_plane_reads_no_curvature():
    rounded = Rounded()
    (top,) = _faces(rounded, rounded.block.top)
    c = surfaces.curvature(top)
    assert c.convex is None and c.concave is None and c.samples > 0


@pytest.mark.parametrize("r", [2.0, 4.0, 7.5])
def test_a_fillet_meets_its_faces_tangent_with_a_jump_of_one_over_r(r):
    part = Rounded()
    part.r = r
    built = evaluate(part)
    (fillet,) = [k.face for k in built.faces(part.round.faces)]
    (top,) = [k.face for k in built.faces(part.block.top)]
    c = surfaces.continuity(top, fillet)
    assert c is not None and c.edges == 1
    assert c.gap[0] < 1e-6
    assert c.angle[0] < 1e-3
    assert c.jump[0] == pytest.approx(1 / r, rel=1e-3)


def test_a_sharp_edge_reads_its_angle():
    part = Rounded()
    built = evaluate(part)
    (top,) = [k.face for k in built.faces(part.block.top)]
    (side,) = [k.face for k in built.faces(part.block.right)]
    c = surfaces.continuity(top, side)
    assert c.angle[0] == pytest.approx(90.0, abs=1e-6)
    assert surfaces.sharpest_edge(built.body.shape)[0] == pytest.approx(90.0, abs=1e-6)


def test_faces_that_share_no_edge_read_none():
    part = Rounded()
    built = evaluate(part)
    (top,) = [k.face for k in built.faces(part.block.top)]
    (bottom,) = [k.face for k in built.faces(part.block.bottom)]
    assert surfaces.continuity(top, bottom) is None


def test_measure_curvature_and_continuity():
    result = _built(Rounded())
    out = measure(result, "curvature(rounded.round.faces)")
    assert out["value"]["convex"]["value"] == pytest.approx(4.0, abs=1e-6)
    assert out["value"]["concave"] is None
    out = measure(result, "continuity(rounded.block.top, rounded.round.faces)")
    v = out["value"]
    assert v["level"] == "G1" and v["angle"]["value"] < 1e-3 and v["jump"]["value"] == pytest.approx(0.25, rel=1e-3)
    assert v["jump"]["unit"] == "1/mm"
    out = measure(result, "continuity(rounded.block.top, rounded.block.right)")
    assert out["value"]["level"] == "G0" and out["value"]["angle"]["value"] == pytest.approx(90.0)
    out = measure(result, "continuity(rounded.block.top, rounded.block.bottom)")
    assert out["error"]["code"] == "not-measurable" and "share no edge" in out["error"]["message"]
    out = measure(result, "curvature(rounded)")
    assert out["error"]["code"] == "not-measurable" and "measures faces" in out["error"]["message"]


class Checked(Rounded):
    def checks(self):
        yield smooth(self.block.top, self.round.faces)
        yield smooth(self.block.top, self.round.faces, "G2")
        yield smooth(self.block.top, self.round.faces, "G2", jump=0.3)
        yield smooth(self.block.top, self.block.right)
        yield smooth(self.block.top, self.block.bottom)


def test_smooth_reads_g1_and_g2():
    checks = _built(Checked()).checks
    results = {r.name: r for r in checks}
    assert results["smooth(block.top, round.faces, G1)"].status == "pass"
    g2 = [r for r in checks if r.name == "smooth(block.top, round.faces, G2)"]
    assert len(g2) == 2
    assert {r.status for r in g2} == {"pass", "fail"}
    failed = next(r for r in g2 if r.status == "fail")
    assert "jumps 0.25/mm" in failed.message and "4mm round" in failed.message
    sharp = results["smooth(block.top, block.right, G1)"]
    assert sharp.status == "fail" and "90deg" in sharp.message
    apart = results["smooth(block.top, block.bottom, G1)"]
    assert apart.status == "fail" and apart.code == "not-measurable"


@pytest.mark.parametrize("kwargs, words", [
    (dict(level="G3"), 'level is "G1" or "G2"'),
    (dict(angle=0 * deg), "more than 0deg"),
    (dict(jump=0.1), 'only level="G2"'),
    (dict(level="G2", jump=-1), "more than 0"),
])
def test_smooth_refuses_bad_arguments(kwargs, words):
    class Bad(Rounded):
        def checks(self):
            yield smooth(self.block.top, self.round.faces, **kwargs)

    found = [c for c in _built(Bad()).checks if c.code == "bad-check-args"]
    assert found and words in found[0].message


def _seam(gap=0.0, angle=0.0, jump=None):
    here = (0.0, 0.0, 0.0)
    return surfaces.Continuity((gap, here), (angle, here), None if jump is None else (jump, here), 1, 21)


@pytest.mark.parametrize("seam, level", [
    (_seam(gap=2.0), "apart"),  # alike normals do not join faces 2mm apart (#176)
    (_seam(angle=30.0), "G0"), (_seam(angle=0.2), "G1"), (_seam(jump=0.25), "G1"), (_seam(jump=0.0), "G2"),
])
def test_a_seams_level_asks_the_one_before_it(seam, level):
    assert seam.level() == level


@pytest.mark.parametrize("order", [1, -1])
def test_a_seam_of_several_pairs_keeps_the_worst_of_each_and_what_was_not_read(order):
    """#176: `max` dropped a NaN that came after a number, so a pair with no normal read as the others' angle."""
    nan = float("nan")
    worst = surfaces.joined([_seam(gap=2.0, jump=0.1), _seam(angle=0.2, jump=0.3)][::order])
    assert (worst.gap[0], worst.angle[0], worst.jump[0], worst.edges) == (2.0, 0.2, 0.3, 2)
    assert worst.unread() is None
    assert surfaces.joined([_seam(angle=0.2), _seam(angle=nan)][::order]).unread() == "its normals"
    assert surfaces.joined([_seam(jump=0.0), _seam()][::order]).level() == "G1"  # one pair's curvature not read


@pytest.mark.parametrize("seam, words", [(_seam(gap=2.0), "stand 2mm apart"), (_seam(angle=float("nan")), "normals")])
def test_smooth_and_continuity_fail_faces_apart_or_unread(monkeypatch, seam, words):
    monkeypatch.setattr(surfaces, "continuity", lambda *a, **kw: seam)
    first = build(Checked()).checks[0]
    assert first.status == "fail" and words in first.message, first.message
    out = measure(_built(Rounded()), "continuity(rounded.block.top, rounded.round.faces)")
    assert out["error"]["code"] == "not-measurable" if "normals" in words else out["value"]["level"] == "apart"
