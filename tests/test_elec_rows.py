"""W3 Task 3 (spec §1's four kinds and `ToolSpec.volts`; Decisions 18, 20, 29): the switch, supply, driver and speed
controller rows, each value against the research and every number with a source and a URL, the derating, the
spindle's volts, the kinds found by their names."""
import json
import math

import pytest

from aicad.library.catalogue_search import lookup
from aicad.library.lookup_kinds import KINDS as KIT_KINDS, NOT_YET, not_yet
from aicad.cli import main
from aicad.core.units import A, V
from aicad.parts.data import PartError
from aicad.kits.devices.device_catalogue import (
    CONTROLLERS, DRIVERS, SUPPLIES, SWITCHES, ControllerSpec, DriverSpec, SupplySpec, SwitchSpec, controller, driver,
    supply, switch,
)
from aicad.electrics.device_sockets import SOCKETS
from aicad.kits.cnc.tool_data import SPINDLES, spindle

ROWS = [*SWITCHES.values(), *SUPPLIES.values(), *DRIVERS.values(), *CONTROLLERS.values()]


def test_the_ss5gl_row_is_omrons():
    s = switch("SS-5GL")
    assert (s.op, s.op_tol, s.ot, s.md, s.fp, s.of) == (8.8, 0.8, 1.0, 1.0, 13.6, 0.49)
    assert s.pretravel == pytest.approx(4.8) and s.dc == () and "SS-5F" in s.dc_note
    assert s.op_window() == (pytest.approx(4.0), pytest.approx(5.6))
    assert s.ac == ((125, 5.0), (250, 3.0)) and s.hole_pitch == 9.5


def test_the_sealed_long_hinge_row_is_omrons():
    s = switch("D2HW_LONG_HINGE")
    assert (s.op, s.op_tol, s.ot, s.md, s.fp, s.ip) == (13.3, 0.8, 2.5, 0.8, 15.5, "IP67")
    assert s.dc == ((12, 2.0), (24, 1.0), (42, 0.5))


def test_a_row_without_fp_takes_op_plus_the_tabled_pretravel():
    assert switch("V-156-1C25").fp == pytest.approx(24.7) and switch("V-156-1C25").pretravel == pytest.approx(4.0)
    assert switch("D2F").fp == pytest.approx(6.0)
    assert switch("V-153-1C25").op_tol == 3.2  # +2.6/-3.2: the larger, labelled


def test_the_inductive_rows_are_held_to_their_gap():
    lj = switch("LJ12A3-4-Z-BX")
    assert (lj.sn, lj.sa, lj.supply, lj.form) == (4.0, 3.2, (6, 36), "npn")
    assert lj.factor("aluminium") == 0.4 and lj.factor("unobtainium") is None
    assert lj.source_of("hysteresis").kind == "standard" and "assumed" in lj.source_of("hysteresis").note
    e2e = switch("E2E-X4MD1")
    assert (e2e.form, e2e.residual, e2e.supply) == ("two_wire", 3.0, (10, 30))
    assert switch("EE-SX670").gap == 5.0 and switch("TCST2103").aperture == 1.0


def test_the_lrs350_48_row():
    s = supply("LRS-350-48")
    assert (s.volts, s.amps, s.watts, s.efficiency, s.overload, s.peak) == (48, 7.3, 350.4, 0.89, (110, 140), (150, 1.0))
    assert s.size == (215, 115, 30) and s.holes == (150, 50) and s.base_thread == (4, "M4", 3)
    assert "p4 drawing" in s.source_of("holes").where and s.mode == "hiccup"


def test_the_dm556_row():
    d = driver("DM556")
    assert (d.volts, d.amps, d.share, d.rms) == ((20, 45), (0.5, 5.6), 0.67, 4.0)
    assert "Gecko" in d.source_of("share").title and "50%-70%" in d.source_of("volts").where


def test_the_governor_row():
    c = controller("KIT_GOVERNOR_500W")
    assert (c.volts_out, c.amps, c.ac_in) == ((0, 100), 6.0, True) and "0-10V" in c.control
    assert "assumed" in c.source_of("size").note
    p = controller("PWM_10_50V_40A")
    assert (p.volts_in, p.amps, p.peak_amps) == ((10, 50), 40.0, 60.0) and "knob" in p.control


@pytest.mark.parametrize("row", ROWS, ids=lambda r: r.name)
def test_every_number_has_a_source_with_a_url(row):
    for f in row.numbers():
        src = row.source_of(f)
        assert src.url and src.url.startswith("https://"), (row.name, f)


def test_the_derating_starts_at_one_and_never_rises():
    s = supply("LRS-350-48")
    assert s.derate(25)[0] == 1.0
    fr = [s.derate(t)[0] for t in range(25, 71, 5)]
    assert all(f is not None for f in fr) and fr == sorted(fr, reverse=True)
    assert s.derate(80)[0] is None and "last point" in s.derate(80)[1]
    assert s.curve is not None and "derating not read" not in s.derate(40)[1]  # fix batch 3: the curve is read


def test_a_curve_is_interpolated_and_past_its_end_not_rated():
    s = SupplySpec(name="MY_PSU", volts=24, amps=10, watts=240, curve=((50, 1.0), (70, 0.5)), source="its datasheet")
    assert s.derate(40)[0] == 1.0 and s.derate(60)[0] == pytest.approx(0.75) and s.derate(71)[0] is None


def test_the_spindle_is_wound_for_100v_and_a_48v_sibling_exists():
    s = spindle("DC52_500W")
    assert s.volts == 100 * V and (s.power_in / s.volts).value == pytest.approx((5.0 * A).value, abs=0.05 * A.value)
    assert "Maker Forums" in s.volts.source.note
    s48 = spindle("DC52_500W_48V")
    assert s48.volts == 48 * V and s48.mass == s.mass and s48.clamp_d == s.clamp_d
    assert "DC52_500W_48V" in SPINDLES


def test_each_new_kind_is_found_by_its_names():
    for query, kind in (("limit switch", "limit_switch"), ("endstop", "limit_switch"), ("proximity sensor",
                        "limit_switch"), ("psu", "power_supply"), ("power supply", "power_supply"),
                        ("stepper driver", "stepper_driver"), ("speed controller", "speed_controller"),
                        ("governor", "speed_controller")):
        assert kind in {i.kind for i in lookup(query)}, query
    kinds = [i.kind for i in lookup("driver")]
    assert kinds.index("stepper_driver") < kinds.index("screwdriver")
    # the devices kit's kinds (open core O5 T3), each with its query
    assert all(KIT_KINDS[k].query for k in ("limit_switch", "power_supply", "stepper_driver", "speed_controller"))


def test_no_new_name_or_alias_breaks_a_screw_lookup():
    for item in lookup("screw"):
        assert item.kind not in ("limit_switch", "power_supply", "stepper_driver", "speed_controller", "socket")


def test_the_limit_switch_is_no_longer_not_yet_but_a_kw12_is():
    assert not_yet("limit switch") is None and not_yet("endstop") is None
    kw = not_yet("KW12")
    assert kw and "MY_SWITCH" in kw["own"] and "SwitchSpec" in kw["own"]
    assert not any("limit switch" in words for words, _, _ in NOT_YET)


def test_catalog_kw12_points_to_the_template(capsys):
    assert main(["catalog", "KW12"]) == 0
    out = capsys.readouterr().out
    assert "no catalog item matches 'KW12'" in out and 'SwitchSpec(name="MY_SWITCH"' in out


def test_an_unknown_name_refuses_naming_the_template():
    with pytest.raises(PartError) as e:
        switch("NOPE")
    assert 'SwitchSpec(name="MY_SWITCH", family="lever"' in e.value.message and "D2HW_ROLLER" in e.value.message
    for fn, key in ((supply, "SupplySpec(name="), (driver, "DriverSpec(name="), (controller, "ControllerSpec(name=")):
        with pytest.raises(PartError) as e:
            fn("NOPE")
        assert key in e.value.message


def test_a_spec_of_your_own_is_checked_at_your_line():
    own = SwitchSpec(name="MY_SWITCH", family="lever", op=8.0, op_tol=0.5, ot=1.0, md=0.5, fp=12.0,
                     source="its datasheet")
    assert own.pretravel == 4.0 and own.source_of("op").title == "its datasheet"
    for bad in (dict(family="knob"), dict(op=-1), dict(form="rf"), dict(ac=((125,)))):
        kw = dict(name="X", family="lever", op=8.0, op_tol=0.5, ot=1.0, md=0.5, fp=12.0, source="s") | bad
        with pytest.raises(PartError):
            SwitchSpec(**kw)
    with pytest.raises(PartError, match="fp"):
        SwitchSpec(name="X", family="lever", op=8.0, op_tol=0.5, ot=1.0, md=0.5, source="s")
    with pytest.raises(PartError, match="efficiency"):
        SupplySpec(name="X", volts=24, amps=1, watts=24, efficiency=1.5, source="s")
    with pytest.raises(PartError, match="share"):
        DriverSpec(name="X", volts=(20, 40), amps=(1, 2), share=0, source="s")
    with pytest.raises(PartError, match="volts_in"):
        ControllerSpec(name="X", volts_in=(50, 10), volts_out=(0, 50), amps=1, source="s")


def test_block_508_device_has_the_dm556s_six_pins():
    assert SOCKETS["BLOCK_508_DEVICE"].poles == 6


def test_the_catalog_json_prints_a_row(capsys):
    assert main(["catalog", "LRS-350-48", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["items"] and out["items"][0]["kind"] == "power_supply"
    assert out["items"][0]["name"] == "LRS-350-48"
