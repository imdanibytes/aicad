"""The drill housing's capabilities (2026-10-27): `Fillet(..., continuity="G2")` (a curvature-continuous blend in
place of the rolling ball), `Extrude(..., until=faces, offset=...)` (up to a face), `Sketch.text` (lettering) and a
tapered extrude of a smooth spline outline (ruled sides, OCCT-161's way round).

Expected values come from the shapes' own sizes: a slot's height, a 0.5mm rise, a 1/r jump."""
import math

import pytest
from OCP.BRepExtrema import BRepExtrema_DistShapeShape

from aicad import (
    Datum,
    Extrude,
    Fillet,
    Part,
    Revolve,
    Shell,
    Sketch,
    build,
    deg,
    mm,
    smooth,
)
from aicad.errors import AicadError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import extent_along, is_valid, volume
from aicad.profile import Profile
from tests.kernel.test_mould_lints import plastic


def _built(part):
    return build(part, Profile(process="none"))


def _errors(result):
    return [d for d in result.diagnostics if d.level == "error"]


def _faces(built, ref):
    return [k.face for k in built.faces(ref)]


def _distance(a, b) -> float:
    d = BRepExtrema_DistShapeShape(a, b)
    d.Perform()
    return d.Value()


def oval():
    """A smooth closed outline of two splines meeting tangent at the ends of the long axis."""
    return (Sketch.path(start=(-30 * mm, 0 * mm))
            .spline_through([(-20 * mm, -14 * mm), (0 * mm, -10 * mm), (25 * mm, -15 * mm), (32 * mm, 0 * mm)],
                            start_tangent=(0, -1), end_tangent=(0, 1), key="lower")
            .spline_through([(20 * mm, 14 * mm), (0 * mm, 9 * mm), (-22 * mm, 13 * mm), (-30 * mm, 0 * mm)],
                            start_tangent=(0, 1), end_tangent=(0, -1), key="upper")
            .close())


class Slot(Part):
    """A slot's whole top rim rounded: G2 (curvature continuous) or the rolling ball's G1."""

    r, level = 6.0, "G2"

    def build(self):
        self.body = Extrude(Sketch.slot(60 * mm, 30 * mm), 20 * mm)
        self.round = Fillet(self.r * mm, edges_between=(self.body.end, self.body.side), continuity=self.level)

    def checks(self):
        yield smooth(self.body.end, self.round.faces, "G2")
        yield smooth(self.body.side, self.round.faces, "G2")


class Oval(Part):
    """A tapered smooth spline outline (ruled sides) with its top rim rounded G2."""

    r, taper = 4.0, 3.0

    def build(self):
        self.body = Extrude(oval(), 20 * mm, taper=self.taper * deg)
        self.round = Fillet(self.r * mm, edges_between=(self.body.end, self.body.side), continuity="G2")

    def checks(self):
        yield smooth(self.body.end, self.round.faces, "G2")
        yield smooth(self.body.side["lower"], self.round.faces, "G2")
        yield smooth(self.body.side["upper"], self.round.faces, "G2")


class Dome(Part):
    """A shelled puck, its top rim rounded G2, with a boss grown to the round's inside, a pad raised 0.5mm from the
    top and a slot sunk 0.4mm into the round."""

    boss_at, rise = 17.0, 0.5

    def build(self):
        self.body = Extrude(Sketch.circle(25 * mm), 20 * mm)
        self.round = Fillet(12 * mm, edges_of=self.body.end, continuity="G2")
        self.hollow = Shell(self.body.start, 2 * mm)
        self.boss = Extrude(Sketch.circle(2.5 * mm).at(self.boss_at * mm, 0 * mm, 0 * mm),
                            until=self.hollow.inner(self.round.faces), taper=-1 * deg)
        self.pad = Extrude(Sketch.rect(6 * mm, 3 * mm).at(0 * mm, 0 * mm, 10 * mm), until=self.body.end,
                           offset=self.rise * mm)
        self.dent = Extrude(Sketch.slot(10 * mm, 3 * mm).at(0 * mm, 19 * mm, 40 * mm), cut=True,
                            until=self.round.faces, offset=-0.4 * mm)


def test_a_g2_rim_is_curvature_continuous_where_the_rolling_ball_jumps():
    g2 = {c.name: c for c in _built(Slot()).checks}
    assert all(c.status == "pass" for c in g2.values()), [c.message for c in g2.values()]
    g1 = Slot()
    g1.level = "G1"
    jumps = [c for c in _built(g1).checks if c.status == "fail"]
    assert jumps and any("jumps" in c.message for c in jumps)


def test_a_g2_rim_on_a_tapered_spline_outline():
    result = _built(Oval())
    assert not _errors(result)
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]
    assert is_valid(result.built.body.shape)


def test_a_g2_round_shells():
    built = evaluate(Dome())
    assert is_valid(built.body.shape)


def test_a_g2_round_may_end_on_a_flat_face():
    """Once refused (a G2 round had to close its loop): freeform round two rebuilds the end face round its section."""
    class Open(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(40 * mm, 30 * mm), 20 * mm)
            self.round = Fillet(4 * mm, edges_between=(self.body.end, self.body.side["+u"]), continuity="G2")

    assert not _errors(_built(Open()))


def test_fillet_continuity_is_g1_or_g2():
    with pytest.raises(AicadError, match="G1"):
        class Bad(Part):
            def build(self):
                self.body = Extrude(Sketch.rect(40 * mm, 30 * mm), 20 * mm)
                self.round = Fillet(4 * mm, edges_of=self.body.end, continuity="G3")

        evaluate(Bad())


def test_until_grows_a_boss_to_a_curved_wall_and_offsets_a_face():
    part = Dome()
    built = evaluate(part)
    assert is_valid(built.body.shape)
    inner = _faces(built, part.hollow.inner(part.round.faces))
    side = _faces(built, part.boss.side)
    assert side and min(_distance(s, f) for s in side for f in inner) < 1e-6  # the boss meets the round's inside
    lo, hi = extent_along(built.body.shape, (0, 0, 0), (0, 0, 1))
    assert hi == pytest.approx(20.5, abs=1e-6)  # the pad stands 0.5mm proud of the top
    (dent,) = [k.face for k in built.faces(part.dent.end)] or [None]
    assert dent is not None
    outer = _faces(built, part.round.faces)
    assert min(_distance(dent, f) for f in outer) == pytest.approx(0.4, abs=2e-3)  # sunk 0.4mm


def test_until_refuses_a_sketch_past_the_faces_edge():
    part = Dome()
    part.boss_at = 21.5  # the boss's section reaches past the inner round, into the wall
    [err] = _errors(_built(part))
    assert "does not stop the sketch" in err.message and err.path == "dome.boss"


@pytest.mark.parametrize("kwargs, words", [
    (dict(depth=5 * mm, until="end"), "until"),
    (dict(offset=1 * mm), "until"),
    (dict(until="end", twist=10 * deg), "twist"),
])
def test_until_refuses_bad_arguments(kwargs, words):
    class Bad(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(40 * mm, 30 * mm), 20 * mm)
            args = dict(kwargs)
            if args.get("until") == "end":
                args["until"] = self.body.end
            depth = args.pop("depth", None)
            self.post = Extrude(Sketch.circle(2 * mm), depth, **args)

    with pytest.raises(AicadError, match=words):
        evaluate(Bad())


class Lettered(Part):
    def build(self):
        self.body = Extrude(Sketch.circle(25 * mm), 20 * mm)
        self.side_txt = Datum.frame(at=(0 * mm, -10 * mm, 4 * mm), normal="-y")
        self.flat = Extrude(Sketch.text("AICAD", 5 * mm).at(0 * mm, 0 * mm, 20 * mm), 0.6 * mm)
        self.raised = Extrude(Sketch.text("18V", 5 * mm).on(self.side_txt), until=self.body.side, offset=0.4 * mm)
        self.sunk = Extrude(Sketch.text("CE", 4 * mm).at(0 * mm, -5 * mm, 25 * mm), cut=True, until=self.body.end,
                            offset=-0.3 * mm)


def test_lettering_raised_on_flat_and_curved_faces_and_sunk():
    part = Lettered()
    built = evaluate(part)
    assert is_valid(built.body.shape)
    cylinder = math.pi * 25 ** 2 * 20
    assert volume(built.body.shape) > cylinder  # the raised letters outweigh the sunk ones
    lo, hi = extent_along(built.body.shape, (0, 0, 0), (0, 0, 1))
    assert hi == pytest.approx(20.6, abs=1e-6)
    lo, hi = extent_along(built.body.shape, (0, 0, 0), (0, -1, 0))
    assert hi == pytest.approx(25.4, abs=2e-3)  # "18V" 0.4mm proud of the side
    for ref, count in ((part.flat.end, 5), (part.raised.end, 3), (part.sunk.end, 2)):
        assert len(built.faces(ref)) >= count  # one face or more a glyph


def test_lettering_is_drafted_by_its_own_inset():
    """Once refused (OCCT-200): freeform round two insets each glyph's outline itself (`lettering.inset_wire`)."""
    import numpy as np

    from aicad.kernel import surfaces

    class Drafted(Part):
        def build(self):
            self.body = Extrude(Sketch.circle(25 * mm), 20 * mm)
            self.text = Extrude(Sketch.text("CSD", 5 * mm).at(0 * mm, 0 * mm, 20 * mm), 0.6 * mm, taper=2 * deg)

    part = Drafted()
    built = evaluate(part)
    assert is_valid(built.body.shape)
    worst = 0.0
    for key in built.faces(part.text.side):
        for u, v in surfaces.samples_uv(key.face, 5):
            _, n = surfaces.normal(key.face, u, v)
            lean = math.degrees(math.asin(min(1.0, abs(float(np.dot(n, (0, 0, 1)))))))
            worst = max(worst, abs(lean - 2.0))
    assert worst < 0.05  # the moulding lint's own reading tolerance


def test_lettering_too_thin_for_its_draft_is_refused():
    class Thin(Part):
        def build(self):
            self.body = Extrude(Sketch.circle(25 * mm), 20 * mm)
            self.text = Extrude(Sketch.text("I", 3 * mm).at(0 * mm, 0 * mm, 20 * mm), 5 * mm, taper=10 * deg)

    with pytest.raises(AicadError, match="too thin"):
        evaluate(Thin())


def test_a_text_sketch_is_extruded_only():
    class Turned(Part):
        def build(self):
            self.body = Revolve(Sketch.text("A", 5 * mm).at(10 * mm, 0 * mm, 0 * mm), axis="v")

    with pytest.raises(AicadError, match="Extrude"):
        evaluate(Turned())


@pytest.mark.parametrize("taper", [1.0, 3.0])
def test_a_tapered_smooth_spline_outline_has_ruled_sides_at_its_taper(taper):
    class Plate(Part):
        def build(self):
            self.body = Extrude(oval(), 10 * mm, taper=taper * deg)

    result = build(Plate(), plastic(draft=taper - 0.5))
    assert not _errors(result) and not [d for d in result.diagnostics if d.code == "mould-draft"]
    [over] = [d for d in build(Plate(), plastic(draft=taper + 0.5)).diagnostics if d.code == "mould-draft"]
    assert float(over.measured.removesuffix("deg")) == pytest.approx(taper, abs=0.05)
