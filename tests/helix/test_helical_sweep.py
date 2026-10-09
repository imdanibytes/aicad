"""HelicalSweep (G2a Task 2, spec §1.2): a profile in the axial half-plane swept along a true helix, clipped 0.01mm
inside the body's material along the axis (OCCT-043), its boolean checked against the profile's Pappus volume, the
tool rebuilt per turn when the check fails, then feature-failed naming the guard."""
import math

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface

from aicad import Extrude, HelicalSweep, Sketch, build, deg, mm
from aicad.core.graph import ModelError
from aicad.kernel import helix
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import faces_of, is_valid, solids_of, volume, volume_props
from aicad.kernel.explain import bounds
from tests.helix.parts import (C, CORE_R, H, P, R, R_MINOR, Coil, Grooved, LeftThreaded, Threaded, TwoStart,
                               m10_tooth)
from tests.kernel.invariants import assert_all_faces_tagged


def _half(rho: float) -> float:
    """The basic M10 tooth's half-width at basic radius rho: P/4 at the pitch radius, 30deg flanks."""
    return P / 4 - (rho - (R - 3 * H / 8)) * math.tan(math.radians(30))


def _beyond(r_min: float, shift: float) -> tuple[float, float]:
    """Area and centroid radius of the tooth moved `shift` along u, its part at u >= r_min: a trapezoid, exact."""
    a, b = r_min, R + shift
    wa, wb = 2 * _half(a - shift), 2 * _half(b - shift)
    return (b - a) * (wa + wb) / 2, a + (b - a) * (wa + 2 * wb) / (3 * (wa + wb))


def _run(length: float, pitch: float = P) -> float:
    """The angle the clipped tooth sweeps on a `length` stock: its centre from 0.01mm + its half-extent along the
    axis to length less that."""
    half_foot = _half(R_MINOR - 0.05)
    return 2 * math.pi * (length - 2 * (0.01 + half_foot)) / pitch


def test_the_thread_is_one_solid_and_adds_the_tooth_beyond_the_core():
    built = evaluate(Threaded())
    shape = built.body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    assert_all_faces_tagged(built.body)
    area, rc = _beyond(CORE_R, -C)
    added = volume(shape) - math.pi * CORE_R ** 2 * 15
    assert added == pytest.approx(area * rc * _run(15), rel=0.005)


def test_the_tool_stays_0_01mm_inside_the_core():
    p = Threaded()
    built = evaluate(p)
    zs = [bounds(key.face) for key in built.faces(p.thread.flank)]
    assert min(b[2] for b in zs) >= 0.01 - 1e-6 and max(b[5] for b in zs) <= 15 - 0.01 + 1e-6
    assert len(built.faces(p.thread.ends)) == 2


def test_the_flank_is_the_analytic_helicoid():
    """Spec §7.2: sampled flank points, unwound by the helix, lie on the tooth's outline within 0.005mm."""
    p = Threaded()
    built = evaluate(p)
    tooth = [(u - C, v) for u, v in _outline()]  # the tooth as drawn: moved -C
    worst, seen = 0.0, 0
    for key in built.faces(p.thread.flank):
        s = BRepAdaptor_Surface(key.face)
        u0, u1, v0, v1 = s.FirstUParameter(), s.LastUParameter(), s.FirstVParameter(), s.LastVParameter()
        for a in [i / 8 for i in range(1, 8)]:
            for b in [i / 8 for i in range(1, 8)]:
                q = s.Value(u0 + a * (u1 - u0), v0 + b * (v1 - v0))
                r, th = math.hypot(q.X(), q.Y()), math.atan2(q.Y(), q.X())
                z = (q.Z() - P * th / (2 * math.pi) + P / 2) % P - P / 2
                worst = max(worst, min(_segment((r, z), tooth[i], tooth[(i + 1) % 4]) for i in range(4)))
                seen += 1
    assert seen > 100 and worst < 0.005, worst


def _outline():
    foot = R_MINOR - 0.05
    return [(foot, -_half(foot)), (R, -_half(R)), (R, _half(R)), (foot, _half(foot))]


def _segment(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def test_every_seam_phase_gives_the_same_solid():
    """Spec §7.2, OCCT-043's case: an M10x30 thread through a cylinder, the tooth turned 15deg at a time against the
    core's seam: 24 phases, one valid solid of one volume each (about 1.3s a phase: the milestone's one long test)."""
    volumes = []
    for k in range(24):
        shape = evaluate(Threaded(length=30 * mm, phase=k * 15 * deg)).body.shape
        assert is_valid(shape) and len(solids_of(shape)) == 1, k
        volumes.append(volume_props(shape, exact=True).Mass())  # the default accuracy's reading varies by 5e-6
    assert max(volumes) - min(volumes) <= 1e-6 * volumes[0]
    area, rc = _beyond(CORE_R, -C)
    assert volumes[0] - math.pi * CORE_R ** 2 * 30 == pytest.approx(area * rc * _run(30), rel=0.005)


def _inside(shape, x, y, z) -> bool:
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt

    return BRepClass3d_SolidClassifier(shape, gp_Pnt(x, y, z), 1e-7).State() == TopAbs_IN


def test_a_left_hand_thread_mirrors_the_right():
    """The tooth drawn at angle 0 and v = 0 repeats every pitch; a quarter turn on (toward +y) it has risen P/4 on a
    right hand and fallen P/4 on a left one. At radius 4.6 its half-width is 0.21mm, so a point P/4 off is inside
    one hand's tooth and outside the other's."""
    right = evaluate(Threaded()).body.shape
    left = evaluate(LeftThreaded()).body.shape
    # exact volumes: OCCT's default-accuracy reading of the two mirror images differs by 6e-6
    assert volume_props(left, exact=True).Mass() == pytest.approx(volume_props(right, exact=True).Mass(), rel=1e-6)
    up, down = 5 * P + P / 4, 5 * P - P / 4
    assert _inside(right, 0.0, 4.6, up) and not _inside(right, 0.0, 4.6, down)
    assert _inside(left, 0.0, 4.6, down) and not _inside(left, 0.0, 4.6, up)


def test_two_starts_add_two_teeth():
    area, rc = _beyond(CORE_R, -C)
    added = volume(evaluate(TwoStart()).body.shape) - math.pi * CORE_R ** 2 * 15
    assert added == pytest.approx(2 * area * rc * _run(15, pitch=3.0), rel=0.005)


def test_a_cut_grooves_a_nut_inside_its_faces():
    p = Grooved()
    built = evaluate(p)
    shape = built.body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    area, rc = _beyond(R_MINOR + C, +C)
    blank = math.pi * (81 - (R_MINOR + C) ** 2) * 8.4
    assert blank - volume(shape) == pytest.approx(area * rc * _run(8.4), rel=0.005)


def test_a_coil_is_a_first_feature():
    shape = evaluate(Coil()).body.shape
    assert is_valid(shape) and volume(shape) == pytest.approx(math.pi * 0.25 * 5 * 2 * math.pi * (12 - 1.02) / 3,
                                                               rel=1e-3)


def test_a_forced_failure_retries_per_turn(monkeypatch):
    real, calls = helix._combine, []

    def sabotage(body, tool, feature, cut, expected, vt):
        calls.append(len(solids_of(tool.shape)))
        if len(calls) == 1:
            return body, vt * 0.5  # as OCCT-043 does: the boolean left the body as it was
        return real(body, tool, feature, cut, expected, vt)

    monkeypatch.setattr(helix, "_combine", sabotage)
    built = evaluate(Threaded())
    assert len(calls) == 2 and calls[0] == 1 and calls[1] > 1  # the retry's tool is one solid per turn
    assert is_valid(built.body.shape)


def test_a_failure_after_the_retry_is_feature_failed_naming_the_guard(monkeypatch):
    monkeypatch.setattr(helix, "_combine", lambda body, tool, feature, cut, expected, vt: (body, vt * 0.5))
    result = build(Threaded())
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "feature-failed" and "volume guard" in error.message and "per turn" in error.message
    assert error.source is not None and error.source.endswith("parts.py:" + str(_line("self.thread = HelicalSweep")))


def _line(text: str) -> int:
    from pathlib import Path

    lines = (Path(__file__).parent / "parts.py").read_text().splitlines()
    return next(i for i, line in enumerate(lines, 1) if text in line)


@pytest.mark.parametrize("make, words", [
    (lambda: HelicalSweep(Sketch.circle(1 * mm), 2 * mm, 10 * mm), "reaches the axis"),
    (lambda: HelicalSweep(m10_tooth(), 1 * mm, 10 * mm), "its turns would overlap"),
    (lambda: HelicalSweep(m10_tooth(), 1.5 * mm, 10 * mm, hand="up"), 'hand is "right" or "left"'),
    (lambda: HelicalSweep(m10_tooth(), 1.5 * mm, 10 * mm, starts=0), "starts is a whole number, at least 1"),
    (lambda: HelicalSweep(m10_tooth().at(0 * mm, 0 * mm, turn=10 * deg), 1.5 * mm, 10 * mm), "no turn"),
    (lambda: HelicalSweep(m10_tooth(), 1.5 * mm, 10 * mm).at_each([(0 * mm, 0 * mm)]), "never a pattern"),
    (lambda: HelicalSweep(Extrude, 1.5 * mm, 10 * mm), "needs a Sketch"),
])
def test_the_refusals_are_bad_feature_args(make, words):
    with pytest.raises(ModelError) as exc:
        make()
    assert exc.value.code == "bad-feature-args" and words in exc.value.message, exc.value.message
