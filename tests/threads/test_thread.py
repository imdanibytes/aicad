"""The Thread feature (G2a Task 4, spec §2.2): a core at the minor diameter and the tooth swept 0.01mm inside it,
the analytic guard, the faces, the bevel, the FDM floor and the M5 warning, 20 turns under 2s."""
import math
import time

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from aicad import Thread, build, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_valid, solids_of, volume
from aicad.profile import Profile
from aicad.refs.faceset import UnknownReferenceError
from aicad.refs.tags import Tag
from aicad.thread import ThreadError
from tests.threads.parts import M10, Aside, AtHead, Beveled, BeveledScrew, Five, Rod, Screw, Small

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
    """Spec §7.2: a 20-turn thread (M10, 30mm) builds in under 2s (about 1.3s idle), the best of two runs, so a
    CPU busy for one run does not fail it."""
    evaluate(Screw(length=3 * mm))  # warm the kernel's imports
    times = []
    for _ in range(2):
        start = time.process_time()
        built = evaluate(Rod())
        times.append(time.process_time() - start)
        assert is_valid(built.body.shape)
        if times[-1] < 2.0:
            break
    assert min(times) < 2.0, times


def _beyond(shape, z: float, r: float, dz: float = 0.002) -> float:
    """The volume of `shape` in a slab `dz` thick at height z, outside radius r about the z axis."""
    ax = gp_Ax2(gp_Pnt(0.0, 0.0, z - dz / 2), gp_Dir(0.0, 0.0, 1.0))
    ring = BRepAlgoAPI_Cut(BRepPrimAPI_MakeCylinder(ax, 8.0, dz).Shape(),
                           BRepPrimAPI_MakeCylinder(ax, r, dz).Shape()).Shape()
    return volume(BRepAlgoAPI_Common(shape, ring).Shape())


def test_a_bevel_cuts_45deg_lead_ins_at_both_ends():
    """The lead-in is the 45deg cone from 0.05mm under the core at each end face: 0.2, 0.4 and 0.6mm in from
    either end the thread's outermost material lies within 0.02mm under the cone, never beyond it (unbevelled it
    reaches 4.22, 4.56 and 4.79mm there)."""
    p = Beveled()
    built = evaluate(p)
    shape = built.body.shape
    assert len(built.faces(p.thread.bevel)) >= 2 and is_valid(shape)
    form = M10.form(external=True, process="fdm", profile=FDM)
    for z in (0.2, 0.4, 0.6):
        cone = form.root_r - 0.05 + z
        for at in (z, 15 - z):
            assert _beyond(shape, at, cone - 0.02) > 0, (at, cone)  # material within 0.02mm of the cone
            assert _beyond(shape, at, cone + 0.003) < 1e-9, (at, cone)  # none beyond it (the slab's own 0.001)


class _Cutters:
    """Records how far proud of its face each bevel cutter stands (`threads._cone_ring`'s `proud`)."""

    def __init__(self, monkeypatch):
        from aicad.thread.kernel import threads

        self.proud, real = [], threads._cone_ring

        def spy(*args):
            self.proud.append(args[-1])
            return real(*args)

        monkeypatch.setattr(threads, "_cone_ring", spy)


@pytest.mark.parametrize("part", [BeveledScrew, AtHead], ids=["on", "at"])
def test_a_bevel_on_a_head_leaves_the_head_whole(monkeypatch, part):
    """A thread standing on its head, placed .on() its top or .at() it: the start cutter starts at the face
    (proud of it, it would groove the head)."""
    cutters = _Cutters(monkeypatch)
    shape = evaluate(part()).body.shape
    assert cutters.proud == [0.0, 0.5] and is_valid(shape) and len(solids_of(shape)) == 1
    head = BRepPrimAPI_MakeCylinder(8.0, 5.0).Shape()
    assert volume(BRepAlgoAPI_Common(shape, head).Shape()) == pytest.approx(math.pi * 64 * 5, abs=1e-6)


def test_a_bevel_with_a_free_start_stands_proud_at_both_ends(monkeypatch):
    """A thread .at() through a plate has a body but a free start: both cutters stand 0.5mm proud (flush, the
    cutter would be coplanar with the core's own start)."""
    cutters = _Cutters(monkeypatch)
    shape = evaluate(Aside()).body.shape
    assert cutters.proud == [0.5, 0.5] and is_valid(shape) and len(solids_of(shape)) == 1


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
    assert exc.value.source == f"{__file__}:{exc.traceback[0].lineno + 1}"  # this file's line, the Thread(...)
    with pytest.raises(ThreadError) as exc:
        Thread(M10, 4 * mm, bevel=True)
    assert "and its two lead-ins" in exc.value.message
    assert exc.value.source == f"{__file__}:{exc.traceback[0].lineno + 1}"


def _line(text: str) -> int:
    from pathlib import Path

    lines = (Path(__file__).parent / "parts.py").read_text().splitlines()
    return next(i for i, line in enumerate(lines, 1) if text in line)
