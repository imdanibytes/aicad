"""The Thread feature (G2a Task 4, spec §2.2): a core at the minor diameter and the tooth swept 0.01mm inside it,
the analytic guard, the faces, the bevel, the FDM floor and the M5 warning, 20 turns under 2s."""
import math
import time

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface

from aicad import Thread, build, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_valid, solids_of, volume
from aicad.profile import Profile
from aicad.refs.faceset import UnknownReferenceError
from aicad.refs.tags import Tag
from aicad.thread import ThreadError
from tests.threads.parts import M10, Beveled, Five, Rod, Screw, Small

FDM = Profile(process="fdm")


def _swept(form, length: float) -> float:
    """The tooth beyond the core, by Pappus, over the run 0.01mm inside `length`."""
    area, rc = form.swept(form.root_r)
    v0, v1 = form.v_span
    return area * rc * 2 * math.pi * ((length - 0.01 - v1) - (0.01 - v0)) / 1.5


def test_a_printed_screw_is_its_head_core_and_tooth():
    built = evaluate(Screw())
    shape = built.body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    form = M10.form(external=True, process="fdm", profile=FDM)
    expected = math.pi * 64 * 5 + math.pi * form.root_r ** 2 * 15 + _swept(form, 15)
    assert volume(shape) == pytest.approx(expected, rel=0.005)


def test_its_faces_are_side_flank_start_and_end():
    p = Screw()
    built = evaluate(p)
    assert len(built.faces(p.thread.end)) == 1 and len(built.faces(p.thread.flank)) >= 4
    assert len(built.faces(p.thread.side)) >= 1
    end = built.body.frames[Tag(p.thread, "end")]
    assert end.origin == pytest.approx((0.0, 0.0, 20.0)) and end.n == pytest.approx((0.0, 0.0, 1.0))
    with pytest.raises(UnknownReferenceError):  # no bevel asked for: never produced, as a through hole's bottom
        built.faces(p.thread.bevel)


def test_its_frame_is_recorded_for_threads_mate():
    p = Screw()
    frame = evaluate(p).drilled[(p.thread, None)]
    assert frame.origin == pytest.approx((0.0, 0.0, 5.0)) and frame.n == pytest.approx((0.0, 0.0, 1.0))


def test_a_machined_thread_is_the_basic_profile():
    p = Rod()
    built = evaluate(p)
    radii = [BRepAdaptor_Surface(f.face).Cylinder().Radius() for f in built.faces(p.thread.side)
             if BRepAdaptor_Surface(f.face).GetType().name == "GeomAbs_Cylinder"]
    assert radii and all(r == pytest.approx(8.376202 / 2, abs=1e-6) for r in radii)


def test_twenty_turns_build_in_under_2s():
    """Spec §7.2: a 20-turn thread (M10, 30mm) builds in under 2s."""
    evaluate(Screw(length=3 * mm))  # warm the kernel's imports
    start = time.perf_counter()
    built = evaluate(Rod())
    assert time.perf_counter() - start < 2.0
    assert is_valid(built.body.shape)


def test_a_bevel_cuts_45deg_lead_ins_at_both_ends():
    p = Beveled()
    built = evaluate(p)
    assert len(built.faces(p.thread.bevel)) >= 2 and is_valid(built.body.shape)
    assert volume(built.body.shape) < volume(evaluate(Screw()).body.shape) - math.pi * 64 * 5


def test_below_m5_on_fdm_is_bad_thread_at_its_line():
    result = build(Small())
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "bad-thread"
    assert "printed threads below M5 do not hold; use hole.insert(...) or a pilot" in error.message
    assert error.source.endswith(f"parts.py:{_line('Thread(thread.metric(\"M4\")')}")


def test_m5_on_fdm_warns_and_can_be_allowed():
    result = build(Five())
    [warning] = [d for d in result.diagnostics if d.code == "printed-thread-small"]
    assert warning.level == "warning" and "M6 and up print reliably" in warning.message

    class Allowed(Five):
        def build(self):
            super().build()
            self.allow("printed-thread-small", reason="a test thread, printed once")

    assert not [d for d in build(Allowed()).diagnostics if d.code == "printed-thread-small" and not d.suppressed_reason]


def test_a_thread_too_short_is_bad_thread():
    with pytest.raises(ThreadError) as exc:
        Thread(M10, 2.9 * mm)
    assert "needs at least two pitches, 3mm" in exc.value.message
    with pytest.raises(ThreadError) as exc:
        Thread(M10, 4 * mm, bevel=True)
    assert "and its two lead-ins" in exc.value.message


def _line(text: str) -> int:
    from pathlib import Path

    lines = (Path(__file__).parent / "parts.py").read_text().splitlines()
    return next(i for i, line in enumerate(lines, 1) if text in line)
