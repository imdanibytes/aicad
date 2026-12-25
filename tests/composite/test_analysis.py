"""A wound vessel's strength (the COPV): netting by hand, the cylinder's layers sharing the pressure with a yielding
liner (autofrettage, residual compression, burst), and the checks passing on a sound vessel and failing, each with
its fix, on one that is not."""
import math

import pytest

from aicad import MPa, mm
from aicad.kits import composite
from aicad.kits.composite import CompositeError
from aicad.kits.composite.analysis import VesselShell, netting
from aicad.kits.composite.vessel import GAP

bar = composite.bar
DOME = composite.Dome.isotensoid(73.25 * mm, 16 * mm)


def vessel(hoops=8, helicals=3, wall=2.7, dome=DOME, reach=(16 * mm, 16 * mm), **kw):
    return composite.Vessel(dome, 378 * mm, liner=composite.Liner(composite.AL6061_T6, wall * mm),
                            helical=composite.Plies(composite.T700_EPOXY, helicals, 0.6 * mm),
                            hoop=composite.Plies(composite.T700_EPOXY, hoops, 0.4 * mm, reach=reach),
                            cover=composite.Plies(composite.EGLASS_EPOXY, 1, 0.5 * mm), **kw)


def checks(v, **kw):
    args = dict(working=300 * bar, test=450 * bar, autofrettage=520 * bar)
    return {c.name.split(": ", 1)[1]: c for c in v.checks(**{**args, **kw})}


def test_netting_on_the_cylinder_is_the_hand_formula():
    v = vessel()
    a = math.asin(16 / 73.25)
    R = (73.25 + GAP + v.cover_r()[1]) / 2
    n = netting(v, 90.0)
    assert n["helical"] == pytest.approx(90 * R / (2 * 1.8 * math.cos(a) ** 2))
    assert n["hoop"] == pytest.approx((90 * R - n["helical"] * 1.8 * math.sin(a) ** 2) / 3.2)
    assert abs(n["imbalance"]) < 1e-3  # the isotensoid carries its hoop load in the helical fibres
    # a hemisphere is not a netting dome: the helical fibres alone cannot carry its hoop load
    assert abs(netting(vessel(dome=composite.Dome.hemisphere(73.25 * mm, 16 * mm)), 90.0)["imbalance"]) > 0.2


def _forces(shell):
    """The wall's hoop force and axial force (N/mm) at the middle of the cylinder."""
    s, i = shell.shell, shell.mid
    axial = (s.weight[i] * s.circle0[i] * s.stress[i, :, 0]).sum() / shell.vessel.radius  # over the whole ring
    return axial, (s.weight[i] * s.stress[i, :, 1]).sum()


def test_the_cylinder_is_linear_below_yield_and_in_equilibrium():
    shell = VesselShell(vessel(), cracks=False)
    s0, s1, s2 = shell.path([0.0, 5.0, 10.0])
    assert s2.u - s0.u == pytest.approx(2 * (s1.u - s0.u), rel=0.01)
    assert s2.held - s0.held == pytest.approx(2 * (s1.held - s0.held), rel=0.01)
    assert s2.plastic == (0.0, 0.0)
    axial, hoop = _forces(shell)
    ri = 73.25 - 2.7
    assert hoop == pytest.approx(10.0 * ri, rel=0.01) and axial == pytest.approx(10.0 * ri ** 2 / 2 / 73.25, rel=0.01)


def test_autofrettage_leaves_the_liner_in_compression_and_the_wall_in_balance():
    shell = VesselShell(vessel())
    auto, zero = shell.path([52.0, 0.0])
    assert auto.plastic[1] > 0 and zero.plastic == pytest.approx(auto.plastic, abs=1e-6)  # it unloads elastically
    assert zero.liner[1] < -100  # left in hoop compression
    assert _forces(shell) == pytest.approx([0, 0], abs=1.0)  # of the 700 N/mm a side of the wall is holding


def test_the_cure_leaves_the_liner_pulled_and_the_winding_tension_pushes_it_back():
    def liner(**kw):
        return VesselShell(vessel(**kw)).path([0.0])[0].liner[1]

    assert liner(cure=20.0) == pytest.approx(0, abs=0.01)
    assert liner(cure=160.0) > liner(cure=120.0) > 20  # aluminium shrinks more than carbon
    assert liner(cure=20.0, tension=60 * MPa) < -20


def test_cracked_resin_stretches_further_and_bursts_sooner():
    weak, whole = VesselShell(vessel()), VesselShell(vessel(), cracks=False)
    a, b = weak.stretch(52.0), whole.stretch(52.0)
    assert a.gained > 1.05 * b.gained and a.kept > b.kept > 0
    assert a.outside_gained > a.gained  # a water jacket reads the plies' cracks opening as well
    assert 0 < a.share < 1
    assert weak.burst([52.0])[0] < whole.burst([52.0])[0]


def test_hoop_plies_that_stop_on_the_cylinder_burst_it_where_they_stop():
    short, name, z = VesselShell(vessel(reach=None)).burst([52.0])
    long, _, _ = VesselShell(vessel()).burst([52.0])
    assert short < 0.9 * long and name == "hoop"
    assert min(z, 378 - z) < 30


def test_the_burst_rises_with_the_hoop_plies_and_starts_in_them():
    low, where, _ = VesselShell(vessel(hoops=6)).burst([52.0])
    high, _, _ = VesselShell(vessel(hoops=8)).burst([52.0])
    assert low < high and where == "hoop"


def test_a_sound_vessel_passes_every_check():
    found = checks(vessel())
    assert all(c.ok for c in found.values()), {k: c.measured for k, c in found.items() if not c.ok}
    assert set(found) == {"burst", "side-wall failure", "fibre stress ratio", "autofrettage", "liner at zero",
                          "liner at working pressure", "liner at test pressure", "liner fatigue", "no bridging"}
    assert found["burst"].measured == "1033bar"


def test_too_few_hoop_plies_burst_early():
    found = checks(vessel(hoops=4))
    assert not found["burst"].ok and "more hoop or helical plies" in found["burst"].fix


def test_too_many_hoop_plies_break_the_helical_ones_first():
    found = checks(vessel(hoops=14, helicals=2))
    assert not found["side-wall failure"].ok


def test_autofrettage_below_the_test_pressure_and_one_too_high():
    assert not checks(vessel(), autofrettage=440 * bar)["autofrettage"].ok
    assert not checks(vessel(), autofrettage=440 * bar)["liner at test pressure"].ok
    assert not checks(vessel(), autofrettage=700 * bar)["liner at zero"].ok  # it yields back in compression


def test_a_dome_drawn_through_its_own_points_is_the_same_vessel():
    """The isotensoid's points, given by hand, pass as it does (#355)."""
    drawn = composite.Dome.through([(r * mm, z * mm) for r, z in DOME.outline(20)])
    a, b = checks(vessel()), checks(vessel(dome=drawn))
    assert all(c.ok for c in b.values()), {k: c.measured for k, c in b.items() if not c.ok}
    assert float(b["burst"].measured[:-3]) == pytest.approx(float(a["burst"].measured[:-3]), rel=0.02)


def test_a_flat_end_bursts_early():
    flat = vessel(dome=composite.Dome.ellipse(73.25 * mm, 25 * mm, 16 * mm), helicals=2)
    p, name, z = VesselShell(flat).burst([])
    assert name == "helical" and not 30 < z < 348 and p < 0.9 * VesselShell(vessel(helicals=2)).burst([])[0]


def test_refusals():
    v = vessel()
    with pytest.raises(CompositeError, match="above the working"):
        list(v.checks(working=450 * bar, test=300 * bar, autofrettage=520 * bar))
    with pytest.raises(CompositeError, match="a pressure like 300"):
        list(v.checks(working=300, test=450 * bar, autofrettage=520 * bar))
    with pytest.raises(CompositeError, match="needs hoop plies"):
        no_hoop = composite.Vessel(DOME, 300 * mm, liner=composite.Liner(composite.AL6061_T6, 2.7 * mm),
                                   helical=composite.Plies(composite.T700_EPOXY, 3, 0.6 * mm))
        list(no_hoop.checks(working=300 * bar, test=450 * bar, autofrettage=520 * bar))


def test_burst_is_the_first_ply_to_break_whatever_the_step():
    """Two families that break within one step: the earlier crossing is the burst, not the later or the first listed
    (#127)."""
    import dataclasses

    def cylinder(cover):
        t700 = composite.T700_EPOXY
        return composite.Vessel(composite.Dome.isotensoid(radius=50 * mm, polar=15 * mm), 200 * mm,
                                liner=composite.Liner(metal=composite.AL6061_T6, wall=2 * mm, polar_wall=4 * mm),
                                helical=composite.Plies(t700, 2, 0.5 * mm),
                                hoop=composite.Plies(t700, 1, 0.5 * mm, reach=(8 * mm, 8 * mm)),
                                cover=composite.Plies(cover, 1, 0.5 * mm, reach=(4 * mm, 4 * mm)))

    t700 = composite.T700_EPOXY
    shell = VesselShell(cylinder(t700))
    p0, _, _ = shell.burst([])
    top = shell.path([p0])[-1].highest
    # the cover's strength set to break it 1% before the hoop
    weak = dataclasses.replace(t700, xt=t700.xt * top["cover"][0] / top["hoop"][0] * 0.99)
    found = []
    for shorter in (4, 1, 0.5):
        shell = VesselShell(cylinder(weak))
        shell.step /= shorter
        found.append(shell.burst([]))
    assert {name for _, name, _ in found} == {"cover"}, found
    assert [p for p, _, _ in found] == pytest.approx([found[0][0]] * 3, rel=0.01)
