"""`Shell` on a freeform body (the mouse, OCCT-160): OCCT's join offset fails on a smooth loft through spline sections,
and the shell falls back to the simple offset of its open shell when every kept edge is tangent; it refuses a body
with a sharp kept edge (naming it and its angle) and one whose convex radius is under the wall (before OCCT is
asked), and leaves an analytic body to the join offset as before.

Expected values are computed here: a thin wall's volume against its outer area (between area x t and 0.8 x that),
the wall's thickness by distances from the inner faces' points to the outer faces, written out with OCP."""
import pytest
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.gp import gp_Pnt
from OCP.GProp import GProp_GProps

from aicad import Box, Datum, Fillet, Loft, Part, Shell, Sketch, build, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import faces_of, is_valid, volume
from aicad.kernel.surfaces import normal, samples_uv
from aicad.profile import Profile

STATIONS = [(0, 18, 14), (40, 31, 36), (80, 30, 33), (120, 12, 12)]  # x, half width, height (mm)


def _section(hw, h):
    return (Sketch.path(start=(-hw * mm, 0 * mm)).line_to((hw * mm, 0 * mm), key="bottom")
            .spline_through([(hw * 0.97 * mm, h * 0.45 * mm), (0 * mm, h * mm),
                             (-hw * 0.97 * mm, h * 0.45 * mm), (-hw * mm, 0 * mm)], key="top").close())


class Dome(Part):
    wall = 2.0
    ends = 6.0  # the nose and tail rims' fillet radius; 0: left sharp
    shelled = True

    def build(self):
        sections = []
        for i, (x, hw, h) in enumerate(STATIONS):
            station = Datum.frame(at=(x * mm, 0 * mm, 0 * mm), normal="+x")
            setattr(self, f"st{i}", station)
            sections.append(_section(hw, h).on(station))
        self.body = Loft(sections)
        if self.ends:
            self.nose = Fillet(self.ends * mm, edges_between=(self.body.start, self.body.side["top"]))
            self.tail = Fillet(self.ends * mm, edges_between=(self.body.end, self.body.side["top"]))
        if self.shelled:
            self.shell = Shell(self.body.side["bottom"], self.wall * mm)


def _dome(**kw):
    part = Dome()
    for k, v in kw.items():
        setattr(part, k, v)
    return part


def _area(faces) -> float:
    total = 0.0
    for f in faces:
        g = GProp_GProps()
        BRepGProp.SurfaceProperties_s(f, g)
        total += g.Mass()
    return total


def _diags(part, code):
    return [d for d in build(part, Profile(process="none")).diagnostics if d.code == code]


def test_a_smooth_freeform_body_is_shelled_by_the_simple_offset():
    solid = evaluate(_dome(shelled=False)).body.shape
    outer = [f for f in faces_of(solid) if not _on_floor(f)]
    part = _dome(wall=2.0)
    built = evaluate(part)
    shape = built.body.shape
    assert is_valid(shape)
    area = _area(outer)
    assert 0.8 * area * 2.0 < volume(shape) < area * 2.0
    # the roles: the top's inner face, the rim at the floor, the floor gone
    inner = [k.face for k in built.faces(part.shell.inner(part.body.side["top"]))]
    assert len(inner) == 1
    assert built.faces(part.shell.rim)
    assert not built.faces(part.body.side["bottom"])
    # the inner top lies 2mm from the outer faces, read here
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound

    builder, skin = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(skin)
    for f in outer:
        builder.Add(skin, f)
    for u, v in samples_uv(inner[0], 5):
        p, _ = normal(inner[0], u, v)
        d = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*map(float, p))).Vertex(), skin)
        assert abs(d.Value() - 2.0) < 0.02


def _on_floor(face) -> bool:
    from aicad.kernel.faces import bounds

    return bounds(face)[5] < 1e-3


def test_the_fallback_is_noted():
    found = _diags(_dome(wall=1.5, ends=4.0), "shell-smooth-offset")
    assert len(found) == 1 and found[0].level == "info"
    assert "OCCT-160" in found[0].message and "1.5mm" in found[0].message


def test_a_sharp_kept_edge_is_refused_naming_it():
    found = _diags(_dome(ends=0.0), "feature-failed")
    assert len(found) == 1
    message = found[0].message
    assert "OCCT-160" in message and "tangent" in message
    assert "side[top]" in message and "meet at" in message and "Fillet" in message


def test_a_wall_over_a_convex_radius_is_refused_before_occt_is_asked():
    found = _diags(_dome(wall=7.0, ends=6.0), "feature-failed")
    assert len(found) == 1
    message = found[0].message
    assert "convex radius of 5.9" in message and "under the 7mm wall" in message and "fold" in message


def test_an_analytic_body_keeps_the_join_offset():
    class Tray(Part):
        def build(self):
            self.box = Box(60 * mm, 40 * mm, 20 * mm)
            self.shell = Shell(self.box.top, 2 * mm)

    assert not _diags(Tray(), "shell-smooth-offset")
    shape = evaluate(Tray()).body.shape
    assert volume(shape) == pytest.approx(60 * 40 * 20 - 56 * 36 * 18, rel=1e-6)


class Leaning(Dome):
    """The dome with its nose section leaning 10deg back: the simple offset's rim wall there leans under the floor."""

    def build(self):
        import math

        a = math.radians(10)
        sections = []
        for i, (x, hw, h) in enumerate(STATIONS):
            normal = (math.cos(a), 0, -math.sin(a)) if i == 0 else "+x"
            station = Datum.frame(at=(x * mm, 0 * mm, 0 * mm), normal=normal)
            setattr(self, f"st{i}", station)
            sections.append(_section(hw, h).on(station))
        self.body = Loft(sections)
        self.nose = Fillet(self.ends * mm, edges_between=(self.body.start, self.body.side["top"]))
        self.tail = Fillet(self.ends * mm, edges_between=(self.body.end, self.body.side["top"]))
        self.shell = Shell(self.body.side["bottom"], self.wall * mm)


def test_a_rim_that_occt_cannot_cut_back_is_noted():
    """The simple offset stands the leaning nose's rim 2 sin 10deg = 0.347mm under the floor; OCCT's cut leaves it there
    (OCCT-162), so the shell keeps it and its note says how far and why (the mouse's own rim is cut back:
    `tests/examples/test_mouse.py`)."""
    import math

    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    part = Leaning()
    built = evaluate(part)
    assert is_valid(built.body.shape)
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(built.body.shape, box, False, False)
    reach = 2 * math.sin(math.radians(10))
    assert box.CornerMin().Z() == pytest.approx(-reach, abs=1e-3)
    [note] = _diags(part, "shell-smooth-offset")
    assert "OCCT-162" in note.message and f"{reach:.3g}mm past its opening's plane" in note.message
