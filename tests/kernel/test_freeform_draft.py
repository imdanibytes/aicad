"""Freeform round two (2026-10-28): `Draft` on curved faces: a cylinder by OCCT's draft (a cone), the side of a
spline outline by aicad's own ruled draft (`kernel.ruled_draft`), and the refusals.

Expected values come from the shapes: a smooth convex outline of area A and perimeter P drafted `a` over a height h
holds h·A - P·tan(a)·h²/2 + pi·tan(a)²·h³/3 (each level's section is the outline offset in by its height·tan(a))."""
import math

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GCPnts import GCPnts_AbscissaPoint
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

from aicad import Draft, Extrude, Fillet, Loft, Part, Sketch, build, deg, mm
from aicad.kernel.faces import exact_volume as volume, faces_of, is_valid, surface_props
from aicad.profile import Profile
from tests.kernel.test_drill_features import oval

PLATE = 100 * 60 * 5
H = 12.0


def _built(part):
    return build(part, Profile(process="none"))


def _errors(result):
    return [d for d in result.diagnostics if d.level == "error"]


def _area(face) -> float:
    return surface_props(face).Mass()


class Boss(Part):
    """A boss standing on a plate, its side drafted about the plate's top (`angle` 0: not drafted)."""

    angle, outline = 3.0, "oval"

    def sketch(self):
        if self.outline == "oval":
            return oval()
        if self.outline == "circle":
            return Sketch.circle(8 * mm)
        return Sketch.spline([(30 * mm, 0 * mm), (10 * mm, 15 * mm), (-20 * mm, 12 * mm), (-28 * mm, -5 * mm),
                              (0 * mm, -14 * mm)])

    def build(self):
        self.plate = Extrude(Sketch.rect(100 * mm, 60 * mm).at(0 * mm, 0 * mm, -5 * mm), 5 * mm)
        self.boss = Extrude(self.sketch(), H * mm)
        if self.angle:
            self.draft = Draft(self.boss.side, self.angle * deg, neutral=self.plate.end)


class Tapered(Boss):
    """The same boss as a tapered extrude: its sides ruled at the taper (`sweeps._ruled_draft`), the draft's twin."""

    def build(self):
        self.plate = Extrude(Sketch.rect(100 * mm, 60 * mm).at(0 * mm, 0 * mm, -5 * mm), 5 * mm)
        self.boss = Extrude(self.sketch(), H * mm, taper=self.angle * deg)


def _exact(outline: str, angle: float) -> float:
    """Steiner's formula: a level h over the neutral plane holds the outline offset in by h·tan(a), of area
    A - P·d + pi·d², summed over the boss's height."""
    straight = Boss()
    straight.angle, straight.outline = 0, outline
    body = _built(straight).built.body.shape
    [top] = [f for f in faces_of(body) if surface_props(f).CentreOfMass().Z() > H - 1e-6]
    explorer, around = TopExp_Explorer(top, TopAbs_EDGE), 0.0
    while explorer.More():
        around += GCPnts_AbscissaPoint.Length_s(BRepAdaptor_Curve(TopoDS.Edge(explorer.Current())), 1e-12)
        explorer.Next()
    t = math.tan(math.radians(angle))
    return PLATE + surface_props(top).Mass() * H - around * t * H**2 / 2 + math.pi * t * t * H**3 / 3


@pytest.mark.parametrize("outline, angle", [("oval", 3.0), ("oval", 1.0), ("oval", -2.0), ("spline", 3.0),
                                            ("circle", 3.0)])
def test_a_curved_boss_drafts_to_its_exact_volume_and_its_tapered_twin_near_it(outline, angle):
    part = Boss()
    part.angle, part.outline = angle, outline
    result = _built(part)
    assert not _errors(result), [d.message for d in _errors(result)]
    shape = result.built.body.shape
    assert is_valid(shape)
    exact = _exact(outline, angle)
    assert volume(shape) == pytest.approx(exact, rel=1e-10)
    # the twin's tapered sides rule to OCCT's own conversion of the offset rim (OCCT-473), which leaves gaps: the oval's
    # at 1 degree is 6.2e-4mm3 off where the Draft's is 1.5e-6mm3 off (rel=1e-8 held while OCCT summed both)
    twin = Tapered()
    twin.angle, twin.outline = angle, outline
    assert volume(_built(twin).built.body.shape) == pytest.approx(exact, rel=2e-8)
    # the drafted faces carry the draft's tag and the boss's own
    assert result.built.faces(part.draft.faces) and result.built.faces(part.boss.side)


def test_a_drafted_section_shrinks_by_its_perimeter():
    """Steiner's formula: a level h over the neutral plane holds the outline offset in by h·tan(a), of area
    A - P·d + pi·d²: its second difference over equal steps is 2·pi·tan(a)²·step²."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt

    shape = _built(Boss()).built.body.shape
    areas = []
    for z in (3.0, 6.0, 9.0):
        slab = BRepPrimAPI_MakeBox(gp_Pnt(-60, -40, z), 120, 80, 1e-3).Shape()
        areas.append(volume(BRepAlgoAPI_Common(shape, slab).Shape()) / 1e-3)
    t = math.tan(math.radians(3.0))
    assert areas[0] - 2 * areas[1] + areas[2] == pytest.approx(2 * math.pi * t * t * 9, rel=0.02)


def test_a_curved_pocket_drafts_and_a_drafted_face_rounds():
    class Pocket(Part):
        def build(self):
            self.block = Extrude(Sketch.rect(100 * mm, 60 * mm), 20 * mm)
            self.pocket = Extrude(oval().at(0 * mm, 0 * mm, 20 * mm), 12 * mm, cut=True)
            self.draft = Draft(self.pocket.side, 2 * deg, neutral=self.pocket.end)
            self.round = Fillet(1 * mm, edges_between=(self.draft.faces, self.pocket.end))

    result = _built(Pocket())
    assert not _errors(result), [d.message for d in _errors(result)]
    assert is_valid(result.built.body.shape)


def test_a_doubly_curved_face_is_refused():
    class Dome(Part):
        def build(self):
            self.body = Loft([Sketch.circle(20 * mm), Sketch.circle(12 * mm).at(0 * mm, 0 * mm, 10 * mm),
                              Sketch.circle(4 * mm).at(0 * mm, 0 * mm, 16 * mm)])
            self.draft = Draft(self.body.side, 2 * deg, neutral=self.body.start)

    [err] = _errors(_built(Dome()))
    assert err.code == "not-planar" and "not ruled along it" in err.message and "sections" in err.message


def test_half_an_outline_is_refused():
    class Half(Boss):
        def build(self):
            self.plate = Extrude(Sketch.rect(100 * mm, 60 * mm).at(0 * mm, 0 * mm, -5 * mm), 5 * mm)
            self.boss = Extrude(oval(), H * mm)
            self.draft = Draft(self.boss.side["lower"], 3 * deg, neutral=self.plate.end)

    [err] = _errors(_built(Half()))
    assert "runs on into" in err.message and "upper" in err.message


def test_a_rounded_head_is_refused():
    class Rounded(Boss):
        def build(self):
            self.plate = Extrude(Sketch.rect(100 * mm, 60 * mm).at(0 * mm, 0 * mm, -5 * mm), 5 * mm)
            self.boss = Extrude(oval(), H * mm)
            self.round = Fillet(2 * mm, edges_between=(self.boss.end, self.boss.side))
            self.draft = Draft(self.boss.side, 3 * deg, neutral=self.plate.end)

    [err] = _errors(_built(Rounded()))
    assert "draft before you round" in err.message


def test_a_spline_outline_with_a_sharp_corner_is_refused():
    class Corner(Boss):
        def build(self):
            self.plate = Extrude(Sketch.rect(100 * mm, 60 * mm).at(0 * mm, 0 * mm, -5 * mm), 5 * mm)
            self.boss = Extrude(Sketch.path(start=(-20 * mm, 0 * mm)).line_to((20 * mm, 0 * mm), key="flat")
                                .spline_through([(10 * mm, 12 * mm), (-20 * mm, 0 * mm)], key="top").close(), H * mm)
            self.draft = Draft(self.boss.side, 3 * deg, neutral=self.plate.end)

    [err] = _errors(_built(Corner()))
    assert "sharp corner" in err.message
