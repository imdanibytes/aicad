"""The drive's bought-in data (G2b Task 2, spec §1, §9.1): GT2 pulleys, idlers and belt, the Gates rules, servos,
feet, boards, NEMA 17 torque; every value sourced or labelled; unknown sizes are bad-part naming what exists."""
import pytest

from aicad import N, deg, g, kg, m, mm, rpm, s
from aicad.cards import Sourced
from aicad.kits.mech.catalogue import data
from aicad.kits.mech import drive_data as dd
from aicad.kits.cnc import board_data as bd
from aicad.parts import foot_data as fd
from aicad.parts.data import PartError


def test_gt2_pulleys_are_the_profile_and_misumi():
    """Spec §9.1: 20T PD 12.73 and OD 12.22."""
    p = dd.pulley(20)
    assert p is dd.PULLEY_20T and p.pd.value == pytest.approx(12.732, abs=1e-3) and p.od == 12.22 * mm
    assert p.pd.source.kind == "standard" and p.od.source.kind == "maker" and "Misumi" in p.od.source.title
    assert (p.face, p.flange_t, p.bore, p.grub.name) == (7 * mm, 1 * mm, 5 * mm, "M3")
    assert dd.pulley(16).od == 9.68 * mm and dd.pulley(20, belt=9 * mm).grub.name == "M4"
    assert p.length == p.hub_l + 2 * p.flange_t + p.face and p.flange_d.tolerance == (16 * mm, 18 * mm)
    assert p.part == "Pulley(20, bore=5*mm, belt=6*mm)"


def test_idlers_are_nopscadlibs():
    i = dd.idler(20)
    assert i.toothed and i.od == 12.22 * mm and i.face == 6.5 * mm and i.flange_d == 18 * mm and i.bore == 3 * mm
    smooth = dd.idler(None)
    assert not smooth.toothed and smooth.od == 12.0 * mm and dd.idler(20, bore=5 * mm).bore == 5 * mm
    assert dd.idler(20, belt=9 * mm).face == 10 * mm and i.typical


def test_the_gt2_belt():
    """Spec §9.1: the 6mm belt's EA 16.9kN (Gates Table 6)."""
    b = dd.gt2_belt(6 * mm)
    assert b.ea.value == pytest.approx(16903, abs=1) and b.ea.dim == "force" and "Table 6" in b.ea.source.where
    assert (b.pitch, b.thickness, b.tooth_h, b.pitch_offset) == (2 * mm, 1.38 * mm, 0.75 * mm, 0.254 * mm)
    assert b.pitch_height.value == pytest.approx(1.004)
    assert b.mass_per_m.to(g / m) == pytest.approx(11.0) and b.mass_per_m_alt.to(g / m) == pytest.approx(6.7)
    assert (round(b.t_min.value, 1), round(b.t_general.value, 1)) == (9.3, 44.5)
    assert round(b.rated_for(20).value, 1) == 173.5 and round(b.rated_for(12).value, 1) == 169.0
    nine = dd.gt2_belt(9 * mm)
    assert round(nine.t_general.value, 1) == 75.6 and nine.ea.value == pytest.approx(25355, abs=1)


def test_the_gates_rules():
    """Spec §9.1: Gates teeth in mesh, the smooth idler minimums 12.7 and 25.4."""
    assert (dd.BACK_IDLER_OD, dd.TOOTH_IDLER_OD) == (12.7 * mm, 25.4 * mm)
    assert [dd.teeth_factor(n) for n in (7, 6, 5, 4, 3, 2)] == [1.0, 1.0, 0.8, 0.6, 0.4, 0.0]
    assert dd.MIN_GROOVES == 12 and dd.MESH_TEETH == 6 and dd.MIN_WRAP == 60 * deg
    assert (dd.FACE_FLANGED, dd.FACE_UNFLANGED, dd.MISALIGN) == (1.0 * mm, 3.0 * mm, 0.25 * deg)
    assert dd.cd_tolerance(856 * mm) == 0.33 * mm and dd.cd_tolerance(240 * mm) == 0.20 * mm
    assert 240 in dd.stock_lengths(6 * mm) and 852 in dd.stock_lengths(6 * mm) and 852 not in dd.GATES_2MR
    assert dd.CLAMP_TEETH_MIN == 6 and dd.CLAMP_TEETH == 8 and dd.INSTALL_SLACK.typical


def test_the_sg90():
    """Spec §9.1: SG90 27.1 hole spacing, 0.177N·m."""
    sv = dd.servo("SG90")
    assert sv.hole_pitch == 27.1 * mm and sv.stall.to(N * m) == pytest.approx(0.177) and sv.stall.dim == "torque"
    assert (sv.body_l, sv.body_w, sv.tabs_l, sv.mass) == (22.7 * mm, 12.2 * mm, 32.3 * mm, 9 * g)
    assert sv.tab_under.tolerance == (15.9 * mm, 17 * mm) and (sv.range_lo, sv.range_hi) == (0 * deg, 150 * deg)
    assert dd.servo("MG90S").mass == 13.4 * g and dd.servo("MG90S").hole_pitch.typical
    assert dd.horn("single").arm.source.note.startswith("assumed")


def test_feet_and_boards():
    assert (fd.foot("SJ5027").d, fd.foot("SJ5027").h) == (16 * mm, 7.9 * mm)
    k = fd.foot("720")
    assert (k.d, k.h, k.hole_d, k.screw.name) == (12.7 * mm, 6.4 * mm, 3.2 * mm, "M3")
    ebb = bd.board("eibotboard")
    assert ebb.length.value == pytest.approx(56.896)
    pattern = ebb.pattern()
    assert [round(u.value, 3) for u, _ in pattern] == [-24.13, 24.13, -24.13, 24.13]
    uno = bd.board("arduino_uno")
    assert (uno.length, uno.width, uno.hole_d) == (68.58 * mm, 53.34 * mm, 3.2 * mm) and len(uno.holes) == 4
    assert bd.board("skr_mini_e3_v3").hole_d.typical and bd.board("mks_dlc32").length == 90 * mm


def test_nema_17_torque():
    """Spec §9.1: the NEMA 17-40 pull-out fraction at 600rpm, within the table's range."""
    t = data.nema(17).torque
    assert t.holding.to(N * m) == pytest.approx(0.48) and t.rotor.to(g * (10 * mm) ** 2) == pytest.approx(57)
    assert t.pullout_at(600) == pytest.approx(0.56) and t.pullout_at(450) == pytest.approx((0.69 + 0.56) / 2)
    assert t.available(300 * rpm).to(N * m) == pytest.approx(0.48 * 0.69)
    assert t.pullout_at(2000) is None and t.holding.tolerance == (0.35 * N * m, 0.50 * N * m)
    assert data.nema(17, 48 * mm).torque.rotor.to(g * (10 * mm) ** 2) == pytest.approx(82)
    assert data.nema(23).torque is None and data.nema(17, 20 * mm).torque is None
    own = data.nema(17, torque=0.45 * N * m, inertia=60 * g * (10 * mm) ** 2)
    assert own.torque.holding == 0.45 * N * m and own.torque.pullout == data.nema(17).torque.pullout
    assert not isinstance(own.torque.holding, Sourced)  # a datasheet value the user gives: declared


def test_695_bearings_have_no_shoulders():
    assert (data.F695.bore, data.F695.od, data.F695.width, data.F695.flange_d) == (5 * mm, 13 * mm, 4 * mm, 15 * mm)
    assert data.F695.shaft_shoulder is None and data.ball_bearing("F695") is data.F695


def test_a_695_bore_wants_its_lip_given():
    """B695 has no sourced shoulders: `shoulder=True` is a hole error naming the fix, not an AttributeError."""
    from aicad import hole
    from aicad.hole import HoleError

    with pytest.raises(HoleError) as exc:
        hole.bore(data.B695, shoulder=True)
    assert "shoulder=<the lip's diameter>" in exc.value.message
    assert hole.bore(data.B695, shoulder=11 * mm) is not None


@pytest.mark.parametrize("call, words", [
    (lambda: dd.pulley(24), "16, 20, 60, 62, 68, 72, 74, 80, 90, 100, 120 teeth"),
    (lambda: dd.pulley(20, bore=8 * mm), "8mm bores start at 24-28T"),
    (lambda: dd.idler(None, belt=9 * mm), "no smooth idler for a 9mm belt"),
    (lambda: dd.idler(16, bore=5 * mm), "3mm"),
    (lambda: dd.gt2_belt(10 * mm), "6 and 9mm"),
    (lambda: dd.servo("MG996R"), "SG90, MG90S"),
    (lambda: dd.horn("disc"), "single, double, cross"),
    (lambda: fd.foot("SJ9999"), "SJ5003"),
    (lambda: bd.board("rpi4"), "arduino_uno, eibotboard, skr_mini_e3_v3, mks_dlc32"),
])
def test_an_unknown_size_is_bad_part(call, words):
    with pytest.raises(PartError) as exc:
        call()
    assert exc.value.code == "bad-part" and words in exc.value.message, exc.value.message


def test_every_drive_item_is_sourced():
    for item in dd.ITEMS:
        values = item.values()
        assert values, item
        for name, value in values.items():
            assert isinstance(value, Sourced), (item, name)
            assert value.source.url or value.source.kind == "typical", (item, name)
    for name in ("SEAL_DRAG", "LM8UU_DYNAMIC", "SAG_LIMIT", "PEN_MAX", "G"):
        assert isinstance(getattr(dd, name), Sourced), name
    for name in ("ETA", "SAFETY", "INERTIA_OPEN", "MU_BALL_BUSHING", "MU_PRINTED", "SERVO_FRACTION"):
        factor = getattr(dd, name)
        assert isinstance(factor, dd.Factor) and factor.source.title, name
    assert dd.SERVO_FRACTION.source.note.startswith("assumed") and dd.SEAL_DRAG.typical


def test_assumed_values_are_labelled_typical():
    """Fix round 1: the 1/4 unit is Gates' unit read as degrees (typical, assumed); every typical drive source whose
    value is a guess says "assumed:"."""
    assert dd.MISALIGN.typical and dd.MISALIGN.source.note.startswith("assumed:") and "degrees" in dd.MISALIGN.source.note
    assert dd.servo("MG90S").spline_d.typical and dd.servo("MG90S").spline_d.source.note.startswith("assumed:")
    for source in (dd.THK_SEAL, dd.PBC, dd.CLAMP_PRINTED, dd.RANGE_TYPICAL, fd.KEYSTONE_SCREW, bd.MKS_HOLES,
                   dd.PRINTER_PULLEYS):
        assert source.kind == "typical" and source.note.startswith("assumed:"), source.title


def test_the_20t_idler_cites_each_value_to_its_own_source():
    i = dd.idler(20)
    assert "NopSCADlib" in i.od.source.title and "NopSCADlib" in i.flange_t.source.title
    assert "TinyTronics" in i.bore.source.title and "TinyTronics" in i.flange_d.source.title
    assert dd.IDLER_20_SMOOTH.name == "GT2_IDLER_20_SMOOTH_6" and dd.IDLER_16_SMOOTH.name == "GT2_IDLER_16_SMOOTH_6"


def test_a_keystone_727_takes_an_m2_5_and_the_rest_as_before():
    assert fd.foot("727").screw.name == "M2_5" and fd.foot("727").hole_d == 2.9 * mm
    assert [fd.foot(n).screw.name for n in ("720", "723", "726")] == ["M3", "M4", "M5"]
    # R1 Task 10: a foot's catalog line names its load window, or that it has none
    assert fd.foot("720").extra()["screw"].startswith("M3 (")
    assert fd.foot("SJ5003").extra() == {"load": "no load rating (3M publishes no load rating for a Bumpon)"}


def test_more_pins_on_the_data():
    assert dd.stock_lengths(9 * mm) == tuple(sorted(dd.GATES_2MR)) and 852 not in dd.stock_lengths(9 * mm)
    assert bd.board("EIBOTBOARD") is bd.EIBOTBOARD and bd.board(" mks_dlc32 ") is bd.MKS_DLC32
    assert len(bd.MKS_DLC32.holes) == 4 and len(bd.SKR_MINI_E3_V3.holes) == 5
    assert (dd.servo("MG90S").tab_under, dd.servo("MG90S").shaft_h) == (18.5 * mm, 32.5 * mm)
    assert fd.foot("SJ5532").family == "cylinder" and fd.foot("SJ5705").d == 32.4 * mm
    with pytest.raises(PartError) as exc:
        dd.pulley(20, bore=6 * mm)
    assert "5mm bores" in exc.value.message and "8mm bores start" not in exc.value.message


def test_a_23_motor_needs_both_torque_and_inertia():
    from aicad import N, g, mm

    with pytest.raises(PartError) as exc:
        data.nema(23, torque=1.26 * N * m)
    assert exc.value.code == "bad-part" and "give both" in exc.value.message
    both = data.nema(23, torque=1.26 * N * m, inertia=300 * g * (10 * mm) ** 2)
    assert both.torque.holding == 1.26 * N * m and both.torque.pullout is None
    ours = data.nema(17, torque=0.45 * N * m, inertia=60 * g * (10 * mm) ** 2).torque
    assert ours.current == data.nema(17).torque.current and ours.resistance == data.nema(17).torque.resistance


def test_the_import_order_that_the_nema_torque_needs_is_safe_in_a_fresh_process():
    """data.py loads drive_data while it builds its NEMA constants: both entry points must work in a clean process."""
    import subprocess
    import sys

    for line in ("import aicad.kits.mech.catalogue.drive_data", "from aicad.kits.mech import drive_data",
                 "import aicad.kits.mech.catalogue.data"):
        done = subprocess.run([sys.executable, "-c", line + "; from aicad.kits.mech.catalogue import data; "
                               "assert data.NEMA17.torque is not None"], capture_output=True, text=True)
        assert done.returncode == 0, (line, done.stderr)
