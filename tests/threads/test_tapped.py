"""Modelled tapped holes (G2a Task 4, spec §2.2): on FDM the bore at D1 + 2c, the groove cut inside the material
under the analytic guard, 90deg countersinks at the open ends; machined holes stay cosmetic unless modelled=True;
below M5 refused, M5 warned; modelled=False keeps M6a's refusal on FDM."""
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface

from aicad import M3, M5, M6, UNC1_4_20, UNC6_32, build, hole, mm, thread
from aicad.hole import HoleError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_valid, solids_of
from aicad.profile import Profile
from aicad.thread import ThreadError
from tests.threads.parts import M10, Nut, Tapped

FDM, CNC = Profile(process="fdm"), Profile(process="cnc")


def _cylinder_radii(built, ref) -> list[float]:
    out = []
    for key in built.faces(ref):
        s = BRepAdaptor_Surface(key.face)
        if s.GetType().name == "GeomAbs_Cylinder":
            out.append(round(s.Cylinder().Radius(), 6))
    return sorted(set(out))


def test_a_printed_nut_is_bored_grooved_and_countersunk():
    p = Nut()
    built = evaluate(p)
    assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1
    assert _cylinder_radii(built, p.tapped.wall) == [pytest.approx(8.776202 / 2, abs=1e-6)]  # D1 + 2 x 0.2, once
    assert len(built.faces(p.tapped.seat)) == 2  # a countersink at each open end
    assert len(built.faces(p.tapped.wall)) > 1  # the bore and the groove's faces


def test_the_fdm_resolution_says_what_it_built():
    resolved = hole.tapped(M10).resolve("fdm", FDM)
    assert resolved.thread is not None and not resolved.teardrop
    assert [s.d for s in resolved.segments] == [pytest.approx(8.776202, abs=1e-6)]
    text = hole.tapped(M10).explain(process="fdm", profile=FDM)
    assert "thread: M10x1.5 modelled" in text and "[fits] thread 0.2mm a side" in text
    assert "countersinks: 90deg to 13.4mm at each open end" in text


def test_a_machined_tapped_hole_stays_cosmetic_unless_modelled():
    assert hole.tapped(M6).resolve("cnc", CNC).thread is None  # today's tap drill
    resolved = hole.tapped(M6, modelled=True).resolve("cnc", CNC)
    assert resolved.thread is not None and resolved.thread.tolerance == "6H"
    assert resolved.segments[0].d == pytest.approx(6 - 1.0825318 * 1.0, abs=1e-6)  # D1, basic
    assert "class 6H on the drawing" in hole.tapped(M6, modelled=True).explain(process="cnc", profile=CNC)


def test_a_thread_spec_taps_too():
    spec = hole.tapped(thread.metric("M8"))
    assert spec.thread == "M8x1.25" and spec.thread_spec.designation == "M8x1.25"
    assert spec.resolve("fdm", FDM).thread.root_r == pytest.approx((8 - 1.0825318 * 1.25) / 2 + 0.2, abs=1e-6)


def test_below_m5_on_fdm_is_bad_thread_naming_the_insert():
    with pytest.raises(ThreadError) as exc:
        hole.tapped(M3).resolve("fdm", FDM)
    assert exc.value.message == ("M3x0.5: printed threads below M5 do not hold; use hole.insert(M3_HEATSET) or a "
                                 "pilot, hole.pilot(M3, kind='machine')")


def test_m5_builds_with_a_warning():
    result = build(Tapped(hole.tapped(M5)))
    assert result.ok, str(result)
    assert [d.code for d in result.diagnostics if d.code == "printed-thread-small"] == ["printed-thread-small"]


def test_modelled_false_keeps_m6as_refusal_on_fdm():
    with pytest.raises(HoleError) as exc:
        hole.tapped(M6, modelled=False).resolve("fdm", FDM)
    assert "aicad models no printed threads yet" not in exc.value.message
    assert "hole.tapped(M6, modelled=False) is cosmetic" in exc.value.message


def test_an_inch_screw_is_held_to_the_same_printed_floor_as_a_metric_one():
    with pytest.raises(ThreadError) as exc:
        hole.tapped(UNC6_32).resolve("fdm", FDM)
    assert "printed threads below M5 do not hold" in exc.value.message
    assert hole.tapped(UNC1_4_20).resolve("fdm", FDM).thread is not None


def test_a_blind_tapped_hole_has_one_countersink():
    p = Tapped(hole.tapped(M10), 8 * mm)
    built = evaluate(p)
    assert is_valid(built.body.shape) and len(built.faces(p.tapped.seat)) == 1


def test_a_tapped_hole_too_shallow_for_two_pitches_is_bad_thread():
    result = build(Tapped(hole.tapped(M10), 2.5 * mm))
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "bad-thread" and "needs at least two pitches (3mm) of material" in error.message
    assert error.source.endswith(f"parts.py:{_line('self.tapped = Holes(self.spec, self.depth)')}")


def test_a_modelled_bore_takes_no_hole_allowance():
    """Task 3's review: the bore is D1 + 2 x [fits] thread exactly; [fits] hole is never added on top."""
    wide = Profile(process="fdm", hole_allowance=0.5 * mm)
    resolved = hole.tapped(M10).resolve("fdm", wide)
    assert [s.d for s in resolved.segments] == [pytest.approx(8.776202, abs=1e-6)]
    assert "[fits] hole" not in hole.tapped(M10).explain(process="fdm", profile=wide)
    loose = Profile(process="fdm", hole_allowance=0.5 * mm, thread_clearance=0.3 * mm)
    assert hole.tapped(M10).resolve("fdm", loose).segments[0].d == pytest.approx(8.376202 + 0.6, abs=1e-6)


def test_a_refusal_from_the_thread_form_is_at_the_holes_line():
    """Task 3's review: a bad-thread raised while the part evaluates is at the user's Holes(...) line."""
    result = build(Tapped(hole.tapped(M3)))
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "bad-thread" and "printed threads below M5 do not hold" in error.message
    assert error.source.endswith(f"parts.py:{_line('self.tapped = Holes(self.spec, self.depth)')}")


def _line(text: str) -> int:
    from pathlib import Path

    lines = (Path(__file__).parent / "parts.py").read_text().splitlines()
    return next(i for i, line in enumerate(lines, 1) if text in line)
