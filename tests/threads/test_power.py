"""A screw that clamps (`aicad.thread.power`, the vise's finding 8): the power-screw equation against Shigley's square
thread example and a Tr16x4 by hand, the checks' figures by hand, and the refusals at the user's line."""
import math

import pytest

from aicad import N, kN, mm, thread
from aicad.core.units import Quantity, UnitError
from aicad.thread import ThreadError
from aicad.thread.power import power_screw_force, screw_torque_factor, tooth_width

TR16 = thread.trapezoidal("Tr16x4")


def nm(x):
    return Quantity(x, "torque")


def test_a_square_thread_as_shigley_example_8_1():
    """Shigley's Example 8-1 (from memory): a double square thread, 32mm major and 4mm pitch (d_m 30mm, lead 8mm),
    mu 0.08 and a 40mm collar at mu_c 0.08, raising 6.4kN: T_R = F d_m/2 (l + pi mu d_m) / (pi d_m - mu l) =
    6400 x 15 x (8 + 7.540) / (94.248 - 0.64) = 15.94N·m, the collar 6400 x 0.08 x 20 = 10.24N·m, 26.18N·m in all.
    A square thread's flank is 0deg: tan(phi + rho) with tan(rho) = mu is the same expression."""
    thread_k, collar_k = screw_torque_factor(30.0, 8.0, 0.0, 0.08, 20.0, 0.08)
    t_r = 6400 * 15 * (8 + math.pi * 0.08 * 30) / (math.pi * 30 - 0.08 * 8)
    assert 6400 * thread_k == pytest.approx(t_r, rel=1e-12) and t_r == pytest.approx(15937, abs=1)
    assert 6400 * collar_k == pytest.approx(10240)
    assert power_screw_force(t_r + 10240, 30.0, 8.0, 0.0, 0.08, 20.0, 0.08) == pytest.approx(6400, rel=1e-12)


def test_the_vises_tr16x4_by_hand():
    """Tr16x4: d2 14mm, lead 4mm: phi = atan(4 / (pi 14)) = 5.197deg; rho' = atan(0.15 / cos 15deg) = 8.827deg;
    d2/2 tan(14.024deg) = 7 x 0.24983 = 1.7488mm; the collar 0.15 x 11 = 1.65mm; 26.7N·m: F = 26700 / 3.3988 =
    7856N."""
    phi = math.atan(4 / (math.pi * 14))
    rho = math.atan(0.15 / math.cos(math.radians(15)))
    by_hand = 26700 / (7 * math.tan(phi + rho) + 0.15 * 11)
    f = thread.clamp_force(TR16, torque=nm(26.7), friction=0.15, collar=22 * mm)
    assert f.dim == "force" and f.value == pytest.approx(by_hand, rel=1e-12) and f.value == pytest.approx(7856, abs=1)
    # no collar (a thrust bearing): the thread alone; a second start doubles the lead and lowers the force
    assert thread.clamp_force(TR16, torque=nm(26.7)).value == pytest.approx(26700 / (7 * math.tan(phi + rho)))
    assert thread.clamp_force(TR16, torque=nm(26.7), starts=2).value < thread.clamp_force(TR16, torque=nm(26.7)).value
    # a metric thread's 30deg flank wedges more: less force for the torque than a square one would give
    m16 = thread.metric("M16")
    lead_d2 = (m16.pitch_d.value, m16.pitch.value)
    assert (thread.clamp_force(m16, torque=nm(26.7)).value
            < power_screw_force(26700, *lead_d2, 0.0, 0.15))


def test_the_teeth_are_wider_at_their_roots():
    """The basic Tr profile: P/2 at the pitch line; the screw's tooth at its minor diameter P/2 + (d2 - d3) tan 15deg
    = 2 + 2 x 0.26795 = 2.536mm, the nut's at the major P/2 + (d - d2) tan 15deg, the same."""
    assert tooth_width(TR16, 7.0) == pytest.approx((2.0, 2.0))
    assert tooth_width(TR16, 6.0)[0] == pytest.approx(2 + 2 * math.tan(math.radians(15)))
    assert tooth_width(TR16, 8.0)[1] == pytest.approx(2 + 2 * math.tan(math.radians(15)))


def _checks(**over):
    args = {"torque": nm(26.7), "peak": nm(53.4), "rated": 5 * kN, "collar": 22 * mm, "engaged": 50 * mm, "free_length": 109 * mm,
                "screw": "steel", "nut": "grey_iron"}
    args.update(over)
    return thread.clamp_checks(TR16, **args)


def test_the_checks_by_hand():
    """At 53.4N·m: F = 53400 / 3.3988 = 15711N. The root at ISO 2904's d3 = 16 - 4 - 2 x 0.25 = 11.5mm (A 103.87mm²):
    151.3MPa; the thread's torque 15711 x 1.7488 = 27.48N·m, tau = 16T / (pi 11.5³) = 92.0MPa; von Mises sqrt(151.3² +
    3 x 92.0²) = 219.7MPa, under steel's 250. Shear: 12.5 turns; the screw's teeth at d3, 2 + (14 - 11.5) tan 15deg =
    2.670mm wide: 15711 / (pi 11.5 x 2.670 x 12.5) = 13.03MPa; the nut's at the major, 2.536mm: 15711 / (pi 16 x 2.536
    x 12.5) = 9.86MPa, against 250/sqrt3 = 144.3 and 165/sqrt3 = 95.3. Buckling: r = d3/4 = 2.875mm, KL/r = 37.91
    under the transition pi sqrt(2 x 200000 / 250) = 125.7: Johnson 103.87 (250 - (250 x 37.91)² / (4 pi² 200000)) =
    24.8kN."""
    force, root, shear, buckle = _checks()
    assert all(c.ok for c in (force, root, shear, buckle))
    assert force.measured.value == pytest.approx(7856, abs=1) and "rated 5kN" in force.note
    k = 7 * math.tan(math.atan(4 / (math.pi * 14)) + math.atan(0.15 / math.cos(math.radians(15))))  # 1.7488mm
    f = 53400 / (k + 1.65)
    d3 = 11.5
    assert TR16.screw_minor_d.value == pytest.approx(d3) and TR16.minor_d.value == pytest.approx(12)
    sigma, tau = f / (math.pi * d3 ** 2 / 4), 16 * f * k / (math.pi * d3 ** 3)
    assert root.measured.value == pytest.approx(math.sqrt(sigma ** 2 + 3 * tau ** 2), rel=1e-9)
    assert root.measured.value == pytest.approx(219.7, abs=0.1) and "250MPa" in root.expected
    # the grey-iron nut governs: 9.86 of 95.3MPa (0.103) against the screw's 13.0 of 144 (0.090)
    assert shear.measured.value == pytest.approx(f / (math.pi * 16 * 2.5359 * 12.5), rel=1e-4)
    w = 2 + 2.5 * math.tan(math.radians(15))
    assert f"{f / (math.pi * d3 * w * 12.5):.3g}MPa" in shear.note and "nut <= 95.3MPa" in shear.expected
    slender = 109 / (d3 / 4)
    johnson = math.pi * d3 ** 2 / 4 * (250 - (250 * slender) ** 2 / (4 * math.pi ** 2 * 200000))
    assert buckle.measured.value == pytest.approx(f) and f"{johnson / 1000:.3g}kN" in buckle.expected
    assert johnson == pytest.approx(24790, abs=10) and "KL/r 37.9" in buckle.note


def test_the_screws_minor_diameter():
    """ISO 2904's a_c by pitch (Tr10x2 0.25mm: d3 7.5mm; Tr40x7 0.5mm: 32mm; Tr60x14 1mm: 44mm), ISO 724's metric
    d3 = d - 1.22687P (M10: 8.160mm)."""
    assert thread.trapezoidal("Tr10x2").screw_minor_d.value == pytest.approx(7.5)
    assert thread.trapezoidal("Tr40x7").screw_minor_d.value == pytest.approx(32.0)
    assert thread.trapezoidal("Tr60x14").screw_minor_d.value == pytest.approx(44.0)
    assert thread.metric("M10").screw_minor_d.value == pytest.approx(10 - 1.22687 * 1.5)
    assert thread.pipe("G3/4").screw_minor_d == thread.pipe("G3/4").minor_d


def test_the_checks_fail_naming_the_fix():
    force, *_ = _checks(rated=10 * kN)
    assert not force.ok and "under the rated 10kN" in force.fix and "thrust bearing" in force.fix
    _, root, _, buckle = _checks(peak=nm(120), free_length=400 * mm)
    assert not root.ok and "the root yields" in root.fix
    assert not buckle.ok and "the screw buckles" in buckle.fix
    _, _, shear = _checks(peak=nm(400), engaged=8 * mm, free_length=None)
    assert not shear.ok and "a longer nut" in shear.fix


@pytest.mark.parametrize("call, words", [
    (lambda: thread.clamp_force("Tr16x4", torque=nm(10)), "takes a thread spec"),
    (lambda: thread.clamp_force(TR16, torque=nm(-1)), "torque is more than 0"),
    (lambda: thread.clamp_force(TR16, torque=nm(10), friction=1.5), "friction coefficient"),
    (lambda: thread.clamp_force(TR16, torque=nm(10), collar=0 * mm), "mean diameter"),
    (lambda: thread.clamp_force(TR16, torque=nm(10), starts=0), "starts is a whole number"),
    (lambda: _checks(peak=nm(10)), "at least torque"),
    (lambda: _checks(engaged=4 * mm), "at least two pitches"),
    (lambda: _checks(ends="fixed"), '"pinned"'),
    (lambda: _checks(nut="unobtainium"), "a metal aicad has strength data for"),
    (lambda: _checks(rated=0 * N), "rated is more than 0N"),
])
def test_refusals_at_the_users_line(call, words):
    """Each refusal is bad-thread at the test's line, naming the fix (a force for a torque is the units' own
    refusal: `test_a_force_is_no_torque`)."""
    with pytest.raises(ThreadError) as err:
        call()
    assert words in str(err.value) and err.value.code == "bad-thread"
    assert (err.value.source or "").startswith("test_power.py") or "test_power.py" in (err.value.source or "")


def test_a_force_is_no_torque():
    with pytest.raises(UnitError, match="expected a torque like 0.4"):
        thread.clamp_force(TR16, torque=10 * N)
