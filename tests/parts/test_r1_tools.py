"""Spindles, collets and cutters, and the tool tip (R1 spec §2, §4): the stickout a collet's hold leaves, an 8mm shank
refused by an ER11, a nose no maker publishes as a parameter, the Kress's drawn nose, each head weighing its catalogue
mass, the tip where a head assembly puts it; the power unit."""
import pytest

from aicad import W, Assembly, build, evaluate, joint, mm
from aicad.core.units import N, Quantity, m, s
from aicad.kernel.evaluate import port_frame
from aicad.kernel.faces import bounds, volume_props
from aicad.parts import EndMill, PartError, Spindle, tool_data as td
from aicad.process import MATERIALS


@pytest.mark.parametrize("cutter, holder, out", [
    ("C3D_201", "ER11", 45.5),  # 63.5 overall, held 18 (the ER11's length): 45.5 out
    ("C3D_102", "ER11", 20.1),  # 38.1 overall, held 18
    ("C3D_211", "ER16", 47.5),  # 75 overall, held 27.5
])
def test_the_stickout_is_overall_less_what_the_collet_holds(cutter, holder, out):
    assert td.stickout(td.end_mill(cutter), td.collet(holder)).value == pytest.approx(out, abs=0.01)
    assert EndMill(cutter, collet=holder).stickout.value == pytest.approx(out, abs=0.01)


def test_a_router_collet_holds_bosch_s_least_insertion():
    assert td.stickout(td.C3D_201, td.ROUTER_1_4).value == pytest.approx(63.5 - 20)
    assert td.ROUTER_1_4.insert_min.source is td.BOSCH_INSERT


def test_an_8mm_shank_in_an_er11_is_refused_naming_collets_that_hold_it():
    with pytest.raises(PartError) as exc:
        EndMill("C3D_211", collet="ER11").record()
    assert "its 8mm shank is outside the ER11's 0.5mm to 7mm" in exc.value.message, exc.value.message
    assert "an ER16 or ER20" in exc.value.message and 'collet="C3D_ER11_8"' in exc.value.message
    assert EndMill("C3D_211", collet="C3D_ER11_8").stickout.value == pytest.approx(75 - 18)


def test_a_nose_no_maker_publishes_is_a_parameter():
    with pytest.raises(PartError) as exc:
        Spindle("DC52_500W").record()
    assert 'Spindle("DC52_500W") needs nose=' in exc.value.message and "measure yours" in exc.value.message
    assert td.KRESS_800.nose.value == pytest.approx(27.7) and td.KRESS_800.nose.source is td.KRESS
    assert Spindle("KRESS_800").record() is not None  # its own, from the drawing


@pytest.mark.parametrize("name", list(td.SPINDLES))
def test_each_head_weighs_its_catalogue_mass(name):
    """Its body at its effective density weighs the catalogue's mass (the nose, a parameter, adds a little)."""
    spec = td.spindle(name)
    part = Spindle(name, nose=45 * mm) if spec.nose is None else Spindle(name)
    body = evaluate(part).body.shape
    grams = volume_props(body).Mass() / 1000 * MATERIALS[part.material]
    assert grams == pytest.approx(spec.mass.value, rel=0.05), (grams, spec.mass)


class Head(Assembly):
    def build(self):
        self.spindle = Spindle("DC52_500W", nose=45 * mm)
        self.cutter = EndMill("C3D_201", collet="ERM11")
        joint(self.spindle.nut, self.cutter.nut)


def test_the_tip_is_the_nut_face_less_the_stickout():
    result = build(Head())
    assert result.ok
    tip = port_frame(result.built.children["cutter"], result.built.part.cutter.tip)
    assert tip.origin == pytest.approx((0.0, 0.0, -45 - 45.5), abs=1e-6) and tip.n == pytest.approx((0, 0, -1))


def test_the_spindle_data_names_its_power_and_speed():
    s52 = td.DC52_500W
    assert (s52.power_in, s52.power_out) == (500 * W, 190 * W) and s52.collet == "ERM11"
    assert s52.power_out.source.kind == "typical"  # derived from the stall torque and free speed
    assert td.VFD80_2200W.collet == "ER20" and td.MAKITA_RT0701C.clamp_d.value == pytest.approx(65)


def test_the_watt_is_a_newton_metre_per_second():
    assert (500 * W).to(N * m / s) == pytest.approx(500) and str(500 * W) == "500W"
    assert isinstance(2 * N * 3 * m / s, Quantity) and str(2 * N * 3 * m / s) == "6W"
