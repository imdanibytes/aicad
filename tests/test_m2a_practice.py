"""The M2a practice parts (Task 3): the Tier 1 and Tier 2 practice designs
whose missing piece was a cut of a shape other than a round hole, redone
with `Sketch` and `Extrude(..., cut=True)` (the success criterion "the
missing generic subtract is expressible"). Each builds with no error and
no `deprecated` row and passes its own `checks()`."""
import importlib.util
from pathlib import Path

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane

from aicad import Extrude, Sketch, build_file, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import centroid, plane_normal, volume

ROOT = Path(__file__).parent / "fixtures" / "projects" / "m2a_practice"
PARTS = ["hex_organizer", "cable_clip", "shelf_bracket", "pillow_block", "picture_frame_rail", "sliding_box", "knob",
         "wall_hook"]

_results: dict = {}


def result_of(name: str):
    if name not in _results:
        _results[name] = build_file(f"parts/{name}.py", root=ROOT)
    return _results[name]


def _module(name: str):
    spec = importlib.util.spec_from_file_location(f"m2a_practice_{name}", ROOT / "parts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def surface(face):
    return BRepAdaptor_Surface(face).GetType()


@pytest.mark.parametrize("name", PARTS)
def test_every_practice_part_builds_and_passes_its_checks(name):
    result = result_of(name)
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert errors == [], str(result)
    assert not any(d.code == "deprecated" for d in result.diagnostics)
    assert result.checks and all(c.passed for c in result.checks), str(result)
    assert result.ok


def test_the_hex_sockets_measure_across_flats_and_have_six_walls():
    result = result_of("hex_organizer")
    built, part = result.built, result.built.part
    for socket, size in [(part.socket1, 3.2), (part.socket2, 4.2), (part.socket3, 5.2)]:
        a, b = (built.faces(socket.side[k]).one().face for k in (0, 3))
        n = plane_normal(a)
        assert plane_normal(b) == pytest.approx(tuple(-c for c in n), abs=1e-9)
        distance = abs(sum((p - q) * c for p, q, c in zip(centroid(a), centroid(b), n)))
        assert distance == pytest.approx(size, abs=1e-6)
        assert len(built.faces(socket.side)) == 6
        assert all(surface(f.face) == GeomAbs_Plane for f in built.faces(socket.side))


def test_the_knobs_bore_has_a_flat_and_a_6mm_arc():
    result = result_of("knob")
    built, knob = result.built, result.built.part
    flat = built.faces(knob.bore.side["flat"]).one().face
    arc = built.faces(knob.bore.side["arc"]).one().face
    assert surface(flat) == GeomAbs_Plane
    assert surface(arc) == GeomAbs_Cylinder
    assert 2 * BRepAdaptor_Surface(arc).Cylinder().Radius() == pytest.approx(6.0, abs=1e-9)
    # the flat faces +v of body.bottom's frame (+y), 4.5mm from the far side of the circle
    assert plane_normal(flat) == pytest.approx((0, -1, 0), abs=1e-9)  # outward from the solid: into the bore
    assert centroid(flat)[1] == pytest.approx(4.5 - 3.0, abs=1e-9)


def test_the_wall_hooks_countersinks_are_conical():
    result = result_of("wall_hook")
    built, hook = result.built, result.built.part
    faces = list(built.faces(hook.countersink.faces))
    assert len(faces) == 2
    assert all(surface(f.face) == GeomAbs_Cone for f in faces)


def test_the_picture_frame_rebate_is_cut_along_the_back_inner_edge():
    result = result_of("picture_frame_rail")
    built, rail = result.built, result.built.part
    assert volume(built.body.shape) == pytest.approx(20 * 200 * 15 - 8 * 200 * 6)
    floor = built.frame_of(rail.rebate.end)
    assert rail.rebate.end.tag in built.body.frames  # a blind cut's floor has a nominal frame
    assert floor.n == pytest.approx((0, 0, -1), abs=1e-9)
    assert floor.origin[2] == pytest.approx(6)


def test_the_picture_frame_rebate_floor_stays_put_when_a_second_pocket_is_added():
    PictureFrameRail = _module("picture_frame_rail").PictureFrameRail

    class WithHanger(PictureFrameRail):
        def build(self):
            super().build()
            # a hanger recess in the rebate floor, off its centre
            self.hanger = Extrude(Sketch.rect(4 * mm, 10 * mm).on(self.rebate.end, offset=(0 * mm, 60 * mm)), 2 * mm,
                                  cut=True)

    plain = evaluate(PictureFrameRail())
    varied = evaluate(WithHanger())
    before, after = plain.frame_of(plain.part.rebate.end), varied.frame_of(varied.part.rebate.end)
    assert after == before
    assert volume(varied.body.shape) == pytest.approx(volume(plain.body.shape) - 4 * 10 * 2)
    # the centroid frame would have moved: the floor lost the recess's opening off its centre
    assert centroid(varied.faces(varied.part.rebate.end).one().face) != pytest.approx(before.origin)


def test_the_sliding_box_grooves_cut_the_walls():
    result = result_of("sliding_box")
    built, box = result.built, result.built.part
    shelled = 150 * 100 * 40 - 138 * 88 * 34
    back = 144 * 3 * 5
    side = 3 * 97 * 5 - 3 * 3 * 5 + 1 * 6 * 5  # less its crossing of the back groove, plus the front wall's end
    entry = 138 * 6 * 13 - 2 * 1 * 6 * 5 + 2 * 3 * 7 * 8
    assert volume(built.body.shape) == pytest.approx(shelled - back - 2 * side - entry)
    for groove in (box.back_groove, box.left_groove, box.right_groove):
        assert len(built.faces(groove.end)) == 0  # each groove opens into the cavity
        assert len(built.faces(groove.side)) >= 2


def test_the_cable_clips_snap_slot_opens_into_the_channel():
    result = result_of("cable_clip")
    built, clip = result.built, result.built.part
    walls = built.faces(clip.snap.side)
    assert {k for k in ("+v", "-v") if len(built.faces(clip.snap.side[k]))} == {"+v", "-v"}
    assert len(built.faces(clip.snap.end)) == 0  # its floor lies inside the channel
    assert len(walls) == 2


def test_the_slots_are_slots():
    result = result_of("shelf_bracket")
    built, bracket = result.built, result.built.part
    for slot in (bracket.upper_slot, bracket.lower_slot):
        assert surface(built.faces(slot.side["+u"]).one().face) == GeomAbs_Cylinder
        assert surface(built.faces(slot.side["+v"]).one().face) == GeomAbs_Plane
        # turned 90deg on the wall's back: the round ends are above and below
        assert centroid(built.faces(slot.side["+u"]).one().face)[2] > centroid(
            built.faces(slot.side["-u"]).one().face)[2]
    result = result_of("pillow_block")
    block = result.built.part
    for slot in (block.left_slot, block.right_slot):
        assert len(result.built.faces(slot.side)) == 4
