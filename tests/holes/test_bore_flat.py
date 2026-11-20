"""hole.bore(D_SHAFT_6, flat=...) (probe FINDINGS quick fix 12): a D-bore's flat faces +v of the drilled face, which
a sketch's turn flips (the Strandbeest lost 4 calls to it, with no message). `flat=` pins the direction: the drilled
face's "+u", "-u", "+v", "-v" (as a nut trap's slot=), or the part's own "+x", "-x", "+y", "-y", "+z", "-z" (its
in-plane component), which a turned sketch does not move."""
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Plane

from aicad import D_SHAFT_6, Holes, Part, build, hole, mm
from aicad.hole.spec import HoleError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import centroid
from tests.holes.test_kernel import faces, plate, upright

R, FLAT = 3.0, 4.5  # D_SHAFT_6, process "none"


def flat_offset(p, face):
    """Where p.h's flat stands from the bore's axis, as a vector (part axes) in mm."""
    built = evaluate(p)
    [plane] = [f for f in faces(built, p.h.wall) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane]
    axis = built.frame_of(face if face is not None else p.body.end).origin
    return tuple(c - a for c, a in zip(centroid(plane), axis))


def test_the_default_flat_is_still_on_plus_v_of_the_face():
    p = plate(hole.bore(D_SHAFT_6), "none", depth=8 * mm)
    top = evaluate(p).frame_of(p.body.top)
    off = flat_offset(p, p.body.top)
    assert sum(o * v for o, v in zip(off, top.v)) == pytest.approx(FLAT - R)


@pytest.mark.parametrize("flat, axis, sign", [("+x", 0, 1), ("-x", 0, -1), ("+y", 1, 1), ("-y", 1, -1)])
def test_a_part_axis_pins_the_flat(flat, axis, sign):
    p = plate(hole.bore(D_SHAFT_6, flat=flat), "none", depth=8 * mm)
    off = flat_offset(p, p.body.top)
    assert off[axis] == pytest.approx(sign * (FLAT - R)) and abs(off[1 - axis]) < 1e-6


@pytest.mark.parametrize("flat, du, dv", [("+u", 1, 0), ("-u", -1, 0), ("+v", 0, 1), ("-v", 0, -1)])
def test_a_face_direction_pins_the_flat_as_a_slot_does(flat, du, dv):
    p = plate(hole.bore(D_SHAFT_6, flat=flat), "none", depth=8 * mm)
    top = evaluate(p).frame_of(p.body.top)
    off = flat_offset(p, p.body.top)
    assert sum(o * (du * u + dv * v) for o, u, v in zip(off, top.u, top.v)) == pytest.approx(FLAT - R)


def test_a_part_axis_is_projected_onto_the_face():
    """On the front face (a wall along y) "+z" is in the face: the flat stands above the bore."""
    p = plate(hole.bore(D_SHAFT_6, flat="+z"), "none", depth=8 * mm, face="front")
    off = flat_offset(p, p.body.front)
    assert off[2] == pytest.approx(FLAT - R) and abs(off[0]) < 1e-6


def _turned(spec):
    from aicad import Extrude, Sketch, deg

    class Turned(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(30 * mm, 30 * mm).at(0 * mm, 0 * mm, turn=180 * deg), 10 * mm)
            self.h = Holes(spec, 8 * mm).through(self.body.end)

    return Turned()


def test_a_turned_sketch_flips_the_default_flat_but_not_a_part_axis():
    """The Strandbeest case: the end face of a sketch turned 180deg has its v on -y, so the default flat follows."""
    assert flat_offset(_turned(hole.bore(D_SHAFT_6)), None)[1] == pytest.approx(-(FLAT - R))
    assert flat_offset(_turned(hole.bore(D_SHAFT_6, flat="+y")), None)[1] == pytest.approx(FLAT - R)


def test_the_call_and_explain_say_the_flat():
    spec = hole.bore(D_SHAFT_6, flat="+x")
    assert str(spec) == "hole.bore(D_SHAFT_6, flat='+x')"
    assert "+x" in spec.explain(process="none")
    assert str(hole.bore(D_SHAFT_6)) == "hole.bore(D_SHAFT_6)"


def test_a_flat_that_lies_along_the_axis_is_an_error_at_the_line():
    p = plate(hole.bore(D_SHAFT_6, flat="+z"), "none", depth=8 * mm)  # the top face's axis is z
    result = build(p)
    assert not result.ok
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "bad-hole" and "along the hole's axis" in error.message and "+x" in error.message


@pytest.mark.parametrize("shaft, flat", [(D_SHAFT_6, "up"), (D_SHAFT_6, "+w"), (D_SHAFT_6, 1)])
def test_a_bad_direction_is_refused_with_the_choices(shaft, flat):
    with pytest.raises(HoleError, match=r"flat is '\+u'.*'\+x'"):
        hole.bore(shaft, flat=flat)


def test_a_round_bore_has_no_flat_to_aim():
    with pytest.raises(HoleError, match="D-shaft"):
        hole.bore(6 * mm, flat="+x")


def test_an_aimed_flat_across_a_horizontal_fdm_axis_is_not_turned_to_the_print_direction():
    """Unaimed, an FDM D across a horizontal axis turns its flat up the print (info hole-flat-turned); `flat=` is the
    user's word: the flat stays on +x, the teardrop is not cut."""
    p = upright(hole.bore(D_SHAFT_6, flat="+x"))
    result = build(p)
    assert not [d for d in result.diagnostics if d.code == "hole-flat-turned"], [d.message for d in result.diagnostics]
    built = result.built
    [flat] = [f for f in faces(built, p.h.wall) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane]
    assert centroid(flat)[0] == pytest.approx(4.75 - 3.125)
