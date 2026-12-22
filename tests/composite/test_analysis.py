"""A wound vessel's strength (the COPV): netting by hand, the cylinder's layers sharing the pressure with a yielding
liner (autofrettage, residual compression, burst), and the checks passing on a sound vessel and failing, each with
its fix, on one that is not."""
import math

import pytest

from aicad import mm
from aicad.kits import composite
from aicad.kits.composite import CompositeError
from aicad.kits.composite.analysis import VesselCylinder, netting
from aicad.kits.composite.vessel import GAP

bar = composite.bar
DOME = composite.Dome.isotensoid(73.25 * mm, 16 * mm)


def vessel(hoops=7, helicals=3, wall=2.7, dome=DOME):
    return composite.Vessel(dome, 378 * mm, liner=composite.Liner(composite.AL6061_T6, wall * mm),
                            helical=composite.Plies(composite.T700_EPOXY, helicals, 0.6 * mm),
                            hoop=composite.Plies(composite.T700_EPOXY, hoops, 0.4 * mm),
                            cover=composite.Plies(composite.EGLASS_EPOXY, 1, 0.5 * mm))


def checks(v, **kw):
    args = dict(working=300 * bar, test=450 * bar, autofrettage=520 * bar)
    return {c.name.split(": ", 1)[1]: c for c in v.checks(**{**args, **kw})}


def test_netting_on_the_cylinder_is_the_hand_formula():
    v = vessel()
    a = math.asin(16 / 73.25)
    R = (73.25 + GAP + v.cover_r()[1]) / 2
    n = netting(v, 90.0)
    assert n["helical"] == pytest.approx(90 * R / (2 * 1.8 * math.cos(a) ** 2))
    assert n["hoop"] == pytest.approx((90 * R - n["helical"] * 1.8 * math.sin(a) ** 2) / 2.8)
    assert abs(n["imbalance"]) < 1e-3  # the isotensoid carries its hoop load in the helical fibres
    # a hemisphere is not a netting dome: the helical fibres alone cannot carry its hoop load
    assert abs(netting(vessel(dome=composite.Dome.hemisphere(73.25 * mm, 16 * mm)), 90.0)["imbalance"]) > 0.2


def test_the_cylinder_is_linear_below_yield_and_in_equilibrium():
    cyl = VesselCylinder(vessel())
    s1, s2 = cyl.path([5.0, 10.0])
    assert s2.ex == pytest.approx(2 * s1.ex) and s2.u == pytest.approx(2 * s1.u)
    assert s2.plastic == (0.0, 0.0)
    ri = cyl.inner
    hoop = sum((s2.liner[1] if layer.lamina is None else 0) * layer.t for layer in cyl.layers)
    assert hoop < 10.0 * ri  # the liner carries a share of the hoop load


def test_autofrettage_leaves_the_liner_in_compression_and_the_wall_in_balance():
    cyl = VesselCylinder(vessel())
    auto, zero = cyl.path([52.0, 0.0])
    assert auto.plastic[1] > 0 and zero.plastic == auto.plastic  # it yielded, and unloads elastically
    assert zero.liner[1] < -100  # left in hoop compression
    # at no pressure the liner's hoop force and the plies' balance
    from aicad.kits.composite.analysis import _qbar
    force = zero.liner[1] * cyl.layers[0].t
    for layer in cyl.layers[1:]:
        q11, q12, q22 = _qbar(layer.lamina, layer.angle)
        force += (q12 * zero.ex + q22 * zero.u / layer.r) * layer.t
    assert force == pytest.approx(0, abs=1e-3)


def test_the_burst_rises_with_the_hoop_plies_and_starts_in_them():
    low, where = VesselCylinder(vessel(hoops=5)).burst([52.0])
    high, _ = VesselCylinder(vessel(hoops=9)).burst([52.0])
    assert low < high and where == "hoop"


def test_a_sound_vessel_passes_every_check():
    found = checks(vessel())
    assert all(c.ok for c in found.values()), {k: c.measured for k, c in found.items() if not c.ok}
    assert set(found) == {"burst", "side-wall failure", "fibre stress ratio", "autofrettage", "liner at zero",
                          "liner at working pressure", "liner at test pressure", "liner fatigue", "dome shape",
                          "no bridging"}
    assert found["burst"].measured == "1020bar"


def test_too_few_hoop_plies_burst_early():
    found = checks(vessel(hoops=4))
    assert not found["burst"].ok and "more hoop or helical plies" in found["burst"].fix


def test_too_many_hoop_plies_burst_at_a_dome():
    found = checks(vessel(hoops=14, helicals=2))
    assert not found["side-wall failure"].ok


def test_autofrettage_below_the_test_pressure_and_one_too_high():
    assert not checks(vessel(), autofrettage=440 * bar)["autofrettage"].ok
    assert not checks(vessel(), autofrettage=440 * bar)["liner at test pressure"].ok
    assert not checks(vessel(), autofrettage=700 * bar)["liner at zero"].ok  # it yields back in compression


def test_a_hemispherical_dome_fails_its_shape():
    found = checks(vessel(dome=composite.Dome.hemisphere(73.25 * mm, 16 * mm)))
    assert not found["dome shape"].ok and "Dome.isotensoid" in found["dome shape"].fix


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


def test_burst_is_the_first_layer_to_break_whatever_the_step():
    """Two layers that break within one step: the earlier crossing is the burst, not the later or the first listed
    (#127)."""
    import dataclasses

    from aicad import mm
    from aicad.kits import composite

    t700 = composite.T700_EPOXY
    v = composite.Vessel(composite.Dome.isotensoid(radius=50 * mm, polar=15 * mm), 200 * mm,
                         liner=composite.Liner(metal=composite.AL6061_T6, wall=2 * mm, polar_wall=4 * mm),
                         helical=composite.Plies(t700, 2, 0.5 * mm), hoop=composite.Plies(t700, 1, 0.5 * mm),
                         cover=composite.Plies(t700, 1, 0.5 * mm))
    cyl = VesselCylinder(v)
    at = {layer.name: k for k, layer in enumerate(cyl.layers)}
    p0, _ = cyl.burst([], step=0.05)
    strain = cyl.path([p0])[-1].fibres
    # the cover's strength set to break it 0.5% before the hoop
    weak = cyl.layers[at["hoop"]].lamina.xt * strain["cover"] / strain["hoop"] * 0.995
    cover = cyl.layers[at["cover"]]
    cyl.layers[at["cover"]] = dataclasses.replace(cover, lamina=dataclasses.replace(cover.lamina, xt=weak))
    found = [cyl.burst([], step=step) for step in (0.01, 0.5, 5.0)]
    assert {name for _, name in found} == {"cover"}, found
    assert [p for p, _ in found] == pytest.approx([found[0][0]] * 3, rel=0.01)
