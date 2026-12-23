"""Plain-language kernel causes (spec §5.5) and `debug=` (plan 1c Task 5).

When a kernel op fails or has no effect, the error names a likely cause in
the user's terms (the limiting face, the body's extent, a fillet thinner
than the wall, the tool's bounds); `KernelOpError.cause` holds it on its
own. With `debug=True` an error diagnostic also carries `detail`, the
formatted exception chain."""
import re
import textwrap
from pathlib import Path

import pytest

from aicad import build
from aicad.core.features import Box, Fillet
from aicad.core.part import Part
from aicad.core.units import Length, mm
from aicad.diagnostics import format_result
from aicad.kernel import explain
from aicad.kernel.faces import edges_of_keys, shared_edges, volume
from aicad.kernel.ops import cylinder, fuse
from aicad.kernel.blend_ops import chamfer, fillet, shell
from aicad.kernel.op_guards import box, cut
from aicad.kernel.tagged import KernelOpError
from aicad.project import build_file

SIDE = r"plate\.(front|back|left|right)"


def raised(fn, *args) -> KernelOpError:
    with pytest.raises(KernelOpError) as exc:
        fn(*args)
    return exc.value


# --- fillet ------------------------------------------------------------------------------------


def test_a_too_large_fillet_on_a_3mm_plate_names_the_limiting_face_and_its_width():
    plate = box("plate", 40, 30, 3)
    err = raised(fillet, plate, edges_of_keys(plate.ref("plate", "top")), 5, "round")
    assert err.code == "feature-failed"
    assert re.fullmatch(rf"adjacent face {SIDE} is only 3mm wide", err.cause), err.cause
    assert err.message.startswith("fillet r=5mm failed on ") and f"; {err.cause}" in err.message
    assert err.to_dict()["cause"] == err.cause


def test_a_fillet_equal_to_the_width_says_the_radius_must_be_smaller():
    plate = box("plate", 40, 30, 3)
    err = raised(fillet, plate, edges_of_keys(plate.ref("plate", "top")), 3, "round")
    assert re.fullmatch(rf"adjacent face {SIDE} is only 3mm wide \(radius must be smaller\)", err.cause), err.cause


def test_a_fillet_failure_without_a_cause_keeps_todays_message(monkeypatch):
    """An explanation that raises (or finds nothing) never hides the error."""
    def broken(*args):
        raise RuntimeError("explainer bug")

    monkeypatch.setattr(explain, "explain_fillet", broken)
    plate = box("plate", 40, 30, 3)
    err = raised(fillet, plate, edges_of_keys(plate.ref("plate", "top")), 5, "round")
    assert err.message.startswith("fillet r=5mm failed on ") and err.cause is None
    assert "cause" not in err.to_dict()


def test_explain_fillet_finds_nothing_for_a_radius_that_fits():
    plate = box("plate", 40, 30, 3)
    assert explain.explain_fillet(plate, edges_of_keys(plate.ref("plate", "top")), 1) is None


# --- shell -------------------------------------------------------------------------------------


def test_a_thick_shell_names_the_bodys_extent():
    base = box("base", 40, 30, 20)
    err = raised(shell, base, base.ref("base", "top"), 16, "shell")
    assert err.code == "no-effect"
    assert err.cause == "the body is only 20mm thick along z, so walls of 16mm leave no cavity"
    assert err.message == f"shell thickness=16mm failed: {err.cause}"


@pytest.mark.parametrize("wall", [2, 3])
def test_a_shell_no_thinner_than_a_fillet_is_sharp_inside_it(wall):
    """The fillet's inner offset vanishes, so the cavity is the unrounded box's; the fillet stays on the outside."""
    base = box("base", 40, 30, 20)
    part = fillet(base, shared_edges(base.ref("base", "front"), base.ref("base", "left")), 2, "round")
    hollow = shell(part, part.ref("base", "top"), wall, "shell")
    cavity = (40 - 2 * wall) * (30 - 2 * wall) * (20 - wall)
    assert volume(hollow.shape) == pytest.approx(volume(part.shape) - cavity)
    names = {str(t) for tags in hollow.table.faces.values() for t in tags}
    assert {"shell.inner[base.front]", "shell.inner[base.left]", "shell.inner[base.bottom]", "shell.rim",
            "round.faces"} <= names
    assert not any("inner[round" in name for name in names)


def test_a_shell_opening_a_face_tangent_to_a_fillet_names_both():
    """OCCT's thick solid cannot open a face that a fillet runs into
    smoothly, at any thickness under its radius (the shell corpus's box rounded on every
    edge, M2 decision 2026-10-01): the cause says so, and what to do."""
    base = box("base", 40, 30, 20)
    part = fillet(base, edges_of_keys(base.ref("base", "front")), 2, "round")
    for thickness in (0.5, 1):
        err = raised(shell, part, part.ref("base", "top"), thickness, "shell")
        assert err.cause == (
            "the opening base.top runs smoothly into round.face[base.front, base.top] (tangent along their edge), "
            "and a shell cannot open a face that blends into the next: shell first and round the rim after "
            "(Fillet(r, edges_of=<shell>.rim)), or leave that edge sharp"), err.cause
    whole = shell(part, part.ref("base", "top"), 2, "shell")  # the fillet has no inside: the cavity is the plain box's
    assert volume(whole.shape) == pytest.approx(volume(part.shape) - 36 * 26 * 18)


def test_a_shell_thicker_than_a_post_names_the_post():
    """A convex round face (a post, a boss) whose radius is no larger than
    the wall vanishes inward, as a fillet's does."""
    base = box("base", 40, 30, 20)
    part = fuse(base, cylinder("post", 2, 6, at=(20, 15, 20)), "post")
    err = raised(shell, part, part.ref("base", "bottom"), 2, "shell")
    assert err.cause == "the round face post.side (r=2mm) is thinner than the wall; use thickness < 2mm", err.cause


def test_a_shell_past_a_rim_all_round():
    base = box("base", 40, 30, 20)
    part = fillet(base, edges_of_keys(base.ref("base", "top")), 2, "round")
    hollow = shell(part, part.ref("base", "bottom"), 3, "shell")
    assert volume(hollow.shape) == pytest.approx(volume(part.shape) - 34 * 24 * 17)


class _Vented(Part):
    """Friction 20: a row of COUNT 3mm vents on a `pitch` cut `depth` into
    the front of a solid box, then a 2mm `Shell` open at the top."""

    COUNT = 6
    depth: Length = 3 * mm
    pitch: Length = 6 * mm

    def build(self):
        from aicad import Extrude, Shell, Sketch, grid

        b = self.body = Box(80 * mm, 50 * mm, 30 * mm)
        self.vents = Extrude(Sketch.rect(3 * mm, 10 * mm).on(b.front).at_each(
            grid(self.COUNT, 1, self.pitch, 0 * mm)), self.depth, cut=True)
        self.cavity = Shell(b.top, 2 * mm)


class _OneVent(_Vented):
    COUNT = 1


def test_vents_cut_deeper_than_the_wall_name_the_colliding_walls():
    """Friction 20: the vents' walls, offset into the 3mm web between two
    vents, collide (two 2mm walls need 4mm). The cause names both faces,
    where, how thick the material is, and the fix. A web of exactly two
    walls (7mm pitch, a 4mm web) fails too, and is named the same way."""
    from aicad import evaluate

    for pitch, web, limit in ((6, "3", r"1\.5"), (7, "4", "2")):
        with pytest.raises(KernelOpError) as exc:
            evaluate(_Vented(pitch=pitch * mm))
        err = exc.value
        assert err.code == "feature-failed"
        assert re.fullmatch(
            r"the walls offset from __vented\.vents\[\d\]\.side\[[+-]u\] and __vented\.vents\[\d\]\.side\[[+-]u\] "
            rf"collide near \(-?[\d.]+, -?[\d.]+, -?[\d.]+\): the material between them is only {web}mm thick, no "
            r"thicker than two walls \(4mm\): if a feature cut before the Shell made them, deeper than the wall, cut "
            rf"it after the Shell; or use thickness < {limit}mm", err.cause), (pitch, err.cause)
        assert err.message == f"shell thickness=2mm failed: {err.cause}"


def test_walls_meeting_across_a_small_chamfer_do_not_collide():
    """base.front and base.top share no vertex once the edge between them
    is chamfered 0.5, and a point a wall behind one lies within a wall of
    the other, but their walls meet at a corner, not face to face: the
    cause must not say they collide (this shell fails for another
    reason)."""
    base = box("base", 12, 12, 6)
    part = chamfer(base, shared_edges(base.ref("base", "front"), base.ref("base", "top")), 0.5, "bevel")
    err = raised(shell, part, part.ref("base", "bottom"), 1.5, "shell")
    assert "collide" not in (err.cause or ""), err.cause
    assert explain._colliding_walls(part, 1.5, [key.face for key in part.ref("base", "bottom")]) is None


def test_vents_that_leave_room_for_both_walls_still_build():
    """The same vents shallower than the wall, alone, or 6mm apart build."""
    from aicad import evaluate

    for vented in (_Vented(depth=1.5 * mm), _OneVent(), _Vented(pitch=9 * mm)):
        evaluate(vented)


def test_explaining_a_shell_on_a_body_of_many_faces_keeps_to_its_budget(monkeypatch):
    """Spec §5.5: the colliding-walls search stops after `explain._BUDGET`
    (point, other face) pairs, a count, not seconds: the same body is
    searched as far, and explained the same, however loaded the machine is.
    The full search of this body (30 slots, 156 faces) fits the budget; with
    a budget of one face's pairs, it tests that face and stops."""
    part = box("base", 200, 50, 30)
    for i in range(30):
        part = cut(part, box("slot", 3, 3, 10, at=(5 + 6.5 * i, -1, 10)), "slot")
    openings = [key.face for key in part.ref("base", "top")]
    tested = []
    facing = explain._facing
    monkeypatch.setattr(explain, "_facing", lambda q, n, c, others, t: tested.append(len(others)) or facing(q, n, c,
                                                                                                         others, t))
    cause = explain.explain_shell(part, 2, openings)
    assert cause is not None and "collide" in cause, cause
    full = sum(tested)
    assert 0 < full <= explain._BUDGET + max(tested) * 4 * 4, full
    assert explain.explain_shell(part, 2, openings) == cause  # the same answer every time
    tested.clear()
    monkeypatch.setattr(explain, "_BUDGET", 1)
    explain.explain_shell(part, 2, openings)
    assert 0 < sum(tested) < full / 10, (sum(tested), full)


def test_an_opening_too_narrow_for_the_walls_says_so():
    """A 45deg chamfer 1.5mm on the legs, opened with 1mm walls: the walls
    offset from the two faces beside it meet behind it (a leg must be over
    two walls), so the opening opens onto the wall. OCCT returns the body
    unchanged."""
    base = box("base", 20, 20, 20)
    part = chamfer(base, shared_edges(base.ref("base", "back"), base.ref("base", "bottom")), 1.5, "bevel")
    err = raised(shell, part, part.ref("bevel", "faces"), 1, "shell")
    assert err.code == "no-effect"
    assert re.fullmatch(
        r"the opening bevel\.face\[base\.back, base\.bottom\] is too narrow for walls of 1mm: no point of it lies "
        r"more than 0\.7\d*mm inside the faces around it, so their walls close it off: open a wider face, or use a "
        r"thinner wall", err.cause), err.cause


def test_an_opening_with_a_corner_of_four_faces_says_so():
    """Two chamfers meeting at a corner of the opening (top): four faces
    meet at that vertex, and OCCT's thick solid returns the body unhollowed
    (opening the bottom, away from that corner, builds)."""
    base = box("base", 30, 30, 30)
    edges = (shared_edges(base.ref("base", "front"), base.ref("base", "top"))
             + shared_edges(base.ref("base", "front"), base.ref("base", "left")))
    part = chamfer(base, edges, 2, "bevel")
    err = raised(shell, part, part.ref("base", "top"), 1, "shell")
    assert re.fullmatch(
        r"the opening base\.top has a corner near \(0, 2, 30\) where 4 faces meet \(base\.left, "
        r"bevel\.face\[base\.front, base\.left\], bevel\.face\[base\.front, base\.top\]\), and OCCT's shell fails "
        r"at a corner where more than three faces meet: shell first and add the feature that made that corner after, "
        r"or open another face", err.cause), err.cause
    shell(part, part.ref("base", "bottom"), 1, "shell")


def test_a_shell_the_builder_did_not_finish_names_offsets_error_in_the_detail():
    """The debug detail of a thick solid that is not done says which
    `BRepOffset_Error` OCCT reported."""
    from aicad import evaluate

    with pytest.raises(KernelOpError) as exc:
        evaluate(_Vented())
    assert re.fullmatch(r"BRepOffsetAPI_MakeThickSolid: IsDone\(\)=False, Error\(\)=BRepOffset_\w+",
                        exc.value.builder_status), exc.value.builder_status


# --- cut and fuse ------------------------------------------------------------------------------


def test_a_cut_that_misses_gives_both_bounds():
    base = box("base", 40, 30, 20)
    err = raised(cut, base, cylinder("hole", 1, 5, at=(100, 0, 0)), "hole")
    assert err.code == "no-effect"
    assert err.cause == (
        "the tool (bounds x 99..101mm, y -1..1mm, z 0..5mm) does not reach the body "
        "(bounds x 0..40mm, y 0..30mm, z 0..20mm)"
    )
    assert str(err) == f"hole: cut had no effect: {err.cause}"


def test_a_fuse_inside_the_body_says_so():
    base = box("base", 40, 30, 20)
    err = raised(fuse, base, box("boss", 2, 2, 2, at=(5, 5, 5)), "boss")
    assert err.cause == (
        "the tool (bounds x 5..7mm, y 5..7mm, z 5..7mm) lies inside the body "
        "(bounds x 0..40mm, y 0..30mm, z 0..20mm)"
    )


# --- through build(): cause and debug ------------------------------------------------------------


class ThinPlateFillet(Part):
    def build(self):
        self.base = Box(40 * mm, 30 * mm, 3 * mm)
        self.round = Fillet(5 * mm, edges_of=self.base.top)


def test_the_cause_reaches_the_diagnostic():
    [d] = build(ThinPlateFillet()).diagnostics
    assert d.cause is not None and d.message.startswith("fillet r=5mm failed on ") and f"; {d.cause}" in d.message
    assert re.fullmatch(r"adjacent face thin_plate_fillet\.base\.\w+ is only 3mm wide", d.cause), d.cause
    assert d.to_dict()["cause"] == d.cause


def test_debug_adds_a_detail_absent_by_default():
    plain = build(ThinPlateFillet())
    [d] = plain.diagnostics
    assert d.detail is None and "detail" not in d.to_dict()

    debug = build(ThinPlateFillet(), debug=True)
    [d] = debug.diagnostics
    assert "KernelOpError" in d.detail and "Traceback" in d.detail
    assert debug.to_dict()["diagnostics"][0]["detail"] == d.detail


def test_the_debug_detail_says_what_the_builder_reported():
    """A builder that is not done raises no OCCT exception: the detail
    names the builder and its status, the fillet's faulty contours too."""
    [d] = build(ThinPlateFillet(), debug=True).diagnostics
    first = d.detail.splitlines()[0]
    assert re.fullmatch(
        r"OCCT: BRepFilletAPI_MakeFillet: IsDone\(\)=False, NbFaultyContours\(\)=[1-9]\d*, "
        r"faulty contours \[\d+(, \d+)*\]", first), first
    assert "Traceback" in d.detail


def test_the_builder_status_is_kept_on_the_error():
    from aicad import evaluate

    try:
        evaluate(ThinPlateFillet())
    except KernelOpError as err:
        assert err.builder_status.startswith("BRepFilletAPI_MakeFillet: IsDone()=False")
    else:
        raise AssertionError("the fillet should fail")


def test_the_text_form_shows_the_detail_indented_under_the_row_only_in_debug():
    plain = format_result(build(ThinPlateFillet()))
    assert len(plain.splitlines()) == 2  # the summary and the row

    lines = format_result(build(ThinPlateFillet(), debug=True)).splitlines()
    assert lines[0] == "FAILED — 1 error (feature-failed), 0 checks passed"
    assert "feature-failed" in lines[1]
    assert lines[2].startswith("    OCCT: BRepFilletAPI_MakeFillet: IsDone()=False")
    assert lines[3].startswith("    Traceback")
    assert all(line.startswith("    ") for line in lines[2:])


PART_FILE = """
from aicad import Box, Fillet, Part, mm


class Plate(Part):
    def build(self):
        self.base = Box(40 * mm, 30 * mm, 3 * mm)
        self.round = Fillet(5 * mm, edges_of=self.base.top)
"""


@pytest.fixture
def plate_project(tmp_path) -> Path:
    (tmp_path / "project.toml").write_text("")
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "plate.py").write_text(textwrap.dedent(PART_FILE))
    return tmp_path


def test_build_file_takes_debug(plate_project):
    [d] = build_file("parts/plate.py", root=plate_project).diagnostics
    assert d.detail is None and d.cause is not None
    [d] = build_file("parts/plate.py", root=plate_project, debug=True).diagnostics
    assert "KernelOpError" in d.detail


def test_a_load_error_carries_a_detail_in_debug(plate_project):
    (plate_project / "parts" / "bad.py").write_text("raise ValueError('nope')\n")
    [d] = build_file("parts/bad.py", root=plate_project, debug=True).diagnostics
    assert "ValueError: nope" in d.detail
    [d] = build_file("parts/bad.py", root=plate_project).diagnostics
    assert d.detail is None


def test_the_worker_threads_debug_through(plate_project):
    from aicad.client import WorkerClient

    with WorkerClient() as client:
        plain = client.build("parts/plate.py", root=str(plate_project))
        debug = client.build("parts/plate.py", root=str(plate_project), debug=True)
    [p] = plain["result"]["diagnostics"]
    [d] = debug["result"]["diagnostics"]
    assert "detail" not in p and p["cause"] == d["cause"]
    assert "KernelOpError" in d["detail"]
    assert "\n    Traceback" in debug["text"] and "Traceback" not in plain["text"]
