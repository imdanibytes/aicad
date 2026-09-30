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
from aicad.core.units import mm
from aicad.diagnostics import format_result
from aicad.kernel import explain
from aicad.kernel.faces import edges_of_keys, shared_edges
from aicad.kernel.ops import box, cut, cylinder, fillet, fuse, shell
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
    assert err.message == f"fillet r=5mm failed: {err.cause}"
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
    assert err.message == "fillet r=5mm failed" and err.cause is None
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


def test_a_shell_no_thinner_than_a_fillet_names_the_fillet():
    base = box("base", 40, 30, 20)
    part = fillet(base, shared_edges(base.ref("base", "front"), base.ref("base", "left")), 2, "round")
    err = raised(shell, part, part.ref("base", "top"), 2, "shell")
    assert re.fullmatch(
        r"the fillet round\.face\[base\.\w+, base\.\w+\] \(r=2mm\) is thinner than the wall; use thickness < 2mm, "
        r"or round that edge after the shell",
        err.cause,
    ), err.cause
    assert err.message == f"shell thickness=2mm failed: {err.cause}"


def test_a_shell_opening_a_face_tangent_to_a_fillet_names_both():
    """OCCT's thick solid cannot open a face that a fillet runs into
    smoothly, at any thickness (the shell corpus's box rounded on every
    edge, M2 decision 2026-10-01): the cause says so, and what to do."""
    base = box("base", 40, 30, 20)
    part = fillet(base, edges_of_keys(base.ref("base", "front")), 2, "round")
    for thickness in (1, 2):
        err = raised(shell, part, part.ref("base", "top"), thickness, "shell")
        assert err.cause == (
            "the opening base.top runs smoothly into round.face[base.front, base.top] (tangent along their edge), "
            "and a shell cannot open a face that blends into the next: shell first and round the rim after "
            "(Fillet(r, edges_of=<shell>.rim)), or leave that edge sharp"), err.cause


def test_a_shell_thicker_than_a_post_names_the_post():
    """A convex round face (a post, a boss) whose radius is no larger than
    the wall vanishes inward, as a fillet's does."""
    base = box("base", 40, 30, 20)
    part = fuse(base, cylinder("post", 2, 6, at=(20, 15, 20)), "post")
    err = raised(shell, part, part.ref("base", "bottom"), 2, "shell")
    assert err.cause == "the round face post.side (r=2mm) is thinner than the wall; use thickness < 2mm", err.cause


def test_a_failing_shell_thicker_than_a_fillet_names_the_fillet():
    base = box("base", 40, 30, 20)
    part = fillet(base, edges_of_keys(base.ref("base", "top")), 2, "round")
    err = raised(shell, part, part.ref("base", "bottom"), 3, "shell")
    assert err.code == "feature-failed"
    assert "(r=2mm) is thinner than the wall; use thickness < 2mm" in err.cause
    assert err.message.startswith("shell thickness=3mm failed: the fillet round.face")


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
    assert d.cause is not None and d.message == f"fillet r=5mm failed: {d.cause}"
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
    assert len(plain.splitlines()) == 2  # the row and the summary

    lines = format_result(build(ThinPlateFillet(), debug=True)).splitlines()
    assert "feature-failed" in lines[0]
    assert lines[1].startswith("    OCCT: BRepFilletAPI_MakeFillet: IsDone()=False")
    assert lines[2].startswith("    Traceback")
    assert all(line.startswith("    ") for line in lines[1:-1])
    assert lines[-1] == "FAILED — 1 error, 0 checks passed"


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
