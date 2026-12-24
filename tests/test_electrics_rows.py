"""W3 fix batch 2 (the Task 3 review): each finding pinned. Sources of unread figures are said to be so, a spec of your
own is refused at your line, plural and spaced asks find their kinds."""
import dataclasses
import json

import pytest

from aicad.library.catalogue_search import lookup
from aicad.cli import main
from aicad.cards._core import Source
from aicad.core.units import V, mm
from aicad.parts.bought import PartError
from aicad.kits.devices.device_catalogue import (
    CONTROLLERS,
    DRIVERS,
    SUPPLIES,
    SWITCHES,
    ControllerSpec,
    DriverSpec,
    SupplySpec,
    SwitchSpec,
    switch,
)
from aicad.kits.cnc.tool_data import ToolSpec, spindle


def _sw(**kw):
    base = dict(name="X", family="lever", op=8.0, op_tol=0.5, ot=1.0, md=0.5, fp=12.0, source="s")
    return SwitchSpec(**(base | kw))


def _ps(**kw):
    base = dict(name="X", volts=24, amps=10, watts=240, source="s")
    return SupplySpec(**(base | kw))


# --- I1: the LRS-600's mode is quoted from the sheet --------------------------------------------------------------------


def test_the_lrs600_mode_quotes_the_sheets_protection_line():
    for n in ("LRS-600-24", "LRS-600-48"):
        s = SUPPLIES[n]
        assert s.mode == "shutdown"
        src = s.source_of("mode")
        assert "re-power on to recover" in src.where and src.url.startswith("https://www.meanwell.com/")
    assert SUPPLIES["LRS-600-24"].source_of("ac_amps").note  # the research's column ambiguity is on the row


def test_the_lrs50_mode_is_the_sheets_hiccup():
    s = SUPPLIES["LRS-50-24"]
    assert s.mode == "hiccup" and "Hiccup" in s.source_of("mode").where


def test_the_rsp500_mode_is_the_sheets_and_the_faq_is_in_the_note():
    s = SUPPLIES["RSP-500-48"]
    assert s.source_of("mode").url.endswith("RSP-500-SPEC.PDF") and "FAQ" in s.mode_note


# --- I2: the 100V spindle row cites nothing of the 48V listing ----------------------------------------------------------


def test_the_100v_spindle_row_cites_no_48v_text_but_on_its_volts():
    s = spindle("DC52_500W")
    for f in ("clamp_d", "body_l", "nose_d", "mass", "power_in", "power_out", "rpm_min", "rpm_max", "runout"):
        src = getattr(s, f).source
        text = " ".join(str(x) for x in (src.title, src.where, src.note))
        assert "48V" not in text and "0.6N" not in text, (f, text)
    assert "3000" in s.rpm_max.source.where and "Tindie" in s.rpm_max.source.title
    assert "derived" in s.power_out.source.note and "0.55" in s.power_out.source.where + s.power_out.source.note


def test_the_48v_sibling_cites_its_own_listing_for_speed_and_power():
    s = spindle("DC52_500W_48V")
    for f in ("rpm_max", "power_out"):
        assert "12000RPM" in getattr(s, f).source.where and "Walmart" in getattr(s, f).source.title


# --- I3: ToolSpec.volts is validated -------------------------------------------------------------------------------------


@pytest.mark.parametrize("bad", [48, -5 * V, 0 * V, 48 * mm, "48V"])
def test_a_spindles_volts_is_a_positive_voltage_or_none(bad):
    with pytest.raises(Exception, match="volts"):
        dataclasses.replace(spindle("DC52_500W"), name="MY", volts=bad)


def test_a_spindles_volts_accepts_none_and_a_voltage():
    assert dataclasses.replace(spindle("DC52_500W"), name="MY", volts=None).volts is None
    assert dataclasses.replace(spindle("DC52_500W"), name="MY", volts=24 * V).volts == 24 * V
    assert isinstance(spindle("VFD65_1500W"), ToolSpec)


def test_the_catalogue_entry_shows_the_spindles_volts():
    assert spindle("DC52_500W").extra()["volts"] == "100V"
    assert spindle("DC52_500W_48V").extra()["volts"] == "48V"
    assert "volts" not in spindle("MAKITA_RT0701C").extra()  # not published: not printed


# --- I4: cross-field and shape checks -----------------------------------------------------------------------------------


@pytest.mark.parametrize("bad", [
    dict(fp=5.0), dict(fp=8.0), dict(fp=13.6, pt=1.0, op=8.8),
])
def test_a_switch_whose_free_position_is_not_past_its_operating_position_is_refused(bad):
    with pytest.raises(PartError, match="fp|pt"):
        _sw(**bad)


def test_fp_and_pt_that_agree_are_accepted():
    assert _sw(op=8.0, fp=9.0, pt=1.0).pretravel == 1.0


@pytest.mark.parametrize("bad", [
    dict(sa=9.0), dict(form="contact"), dict(sa=-1),
])
def test_an_inductive_sensor_is_checked(bad):
    kw = dict(name="X", family="inductive", sn=4.0, supply=(10, 30), form="npn", source="s") | bad
    with pytest.raises(PartError):
        SwitchSpec(**kw)


def test_an_origin_does_not_excuse_a_missing_field():
    src = Source("t", "w", "typical", url="https://example.com")
    with pytest.raises(PartError, match="needs"):
        SwitchSpec(name="X", family="lever", origin=src)


@pytest.mark.parametrize("bad", [[1], {"op": "x"}, "x", {"op": None}])
def test_field_sources_is_a_dict_of_sources(bad):
    with pytest.raises(PartError, match="field_sources"):
        _sw(field_sources=bad)


def test_a_shared_field_sources_dict_is_not_mutated():
    shared = {}
    SwitchSpec(name="A", family="inductive", sn=4.0, supply=(10, 30), form="npn", source="s", field_sources=shared)
    assert shared == {}


@pytest.mark.parametrize("bad", [
    dict(peak="lots"), dict(peak=(150,)), dict(inrush=("a", 1)), dict(ac_amps=(-1, 1)), dict(size=(-1, 2, 3)),
    dict(size=(1, 2)), dict(base_thread=(4, "M4")), dict(base_thread=(0, "M4", 3)), dict(base_thread=(4, 4, 3)),
    dict(holes=(150,)), dict(holes=(0, 5)), dict(watts=5000), dict(adj=(40, 50)),
])
def test_a_supply_of_your_own_is_checked(bad):
    with pytest.raises(PartError):
        _ps(**bad)


def test_a_good_supply_of_your_own_is_accepted():
    s = _ps(peak=(150, 1.0), inrush=(None, 45), ac_amps=(1.0, 0.5), size=(100, 50, 30), base_thread=(2, "M3", None),
            holes=(80, 30), adj=(21.6, 28.8))
    assert s.volts == 24


def test_a_driver_and_a_controller_are_checked():
    with pytest.raises(PartError, match="socket"):
        DriverSpec(name="X", volts=(20, 40), amps=(1, 2), socket="NOPE", source="s")
    with pytest.raises(PartError, match="ac_in"):
        ControllerSpec(name="X", volts_in=(10, 50), volts_out=(0, 50), amps=1, ac_in="no", source="s")
    with pytest.raises(PartError, match="size"):
        ControllerSpec(name="X", volts_in=(10, 50), volts_out=(0, 50), amps=1, size=(1, 2), source="s")


def test_every_catalogue_row_still_passes_its_checks():
    assert len(SWITCHES) == 18 and len(SUPPLIES) == 8 and len(DRIVERS) == 3 and len(CONTROLLERS) == 2


# --- m1: below the working range ----------------------------------------------------------------------------------------


def test_below_the_working_range_the_rating_is_not_given():
    s = SUPPLIES["LRS-350-48"]
    f, basis = s.derate(-60)
    assert f is None and "below" in basis
    assert s.derate(-25)[0] == 1.0


# --- m2: plural and variant asks ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("query, kind", [
    ("limit switches", "limit_switch"), ("endstops", "limit_switch"), ("end stop", "limit_switch"),
    ("end stops", "limit_switch"), ("microswitches", "limit_switch"), ("micro switches", "limit_switch"),
    ("sensors", "limit_switch"), ("inductive sensor", "limit_switch"), ("optical endstop", "limit_switch"),
    ("power supplies", "power_supply"), ("stepper drivers", "stepper_driver"),
    ("speed controllers", "speed_controller"), ("governors", "speed_controller"),
])
def test_plural_and_variant_asks_find_their_kinds(query, kind):
    assert kind in {i.kind for i in lookup(query)}, query


# --- m3, m4 -------------------------------------------------------------------------------------------------------------


def test_dm556_does_not_find_the_dm542t():
    names = {i.name for i in lookup("DM556")}
    assert names == {"DM556", "DM556T"}


def test_the_lj12_row_is_found_and_looked_up_by_the_plans_spelling():
    assert switch("LJ12A3-4-Z/BX") is switch("LJ12A3-4-Z-BX")
    assert [i.name for i in lookup("LJ12A3-4-Z/BX")] == ["LJ12A3-4-Z-BX"]


# --- m5: derived values say so ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["D2F", "V-15-1C25", "V-155-1C25", "V-156-1C25", "V-153-1C25"])
def test_a_free_position_taken_from_a_pretravel_says_derived(name):
    s = switch(name)
    assert "derived" in s.source_of("fp").note and "OP + PT" in s.source_of("fp").note


def test_v15s_pretravel_is_from_the_notes_and_says_so():
    assert switch("V-15-1C25").pt == 1.2
    assert "PT 1.2" in switch("V-15-1C25").source_of("pt").note


def test_derived_hysteresis_and_output_window_say_so():
    assert "derived" in switch("E2E-X4MD1").source_of("hysteresis").note
    assert "derived" in CONTROLLERS["PWM_10_50V_40A"].source_of("volts_out").note


# --- m7 -----------------------------------------------------------------------------------------------------------------


def test_the_slot_sensors_electrical_fields():
    assert switch("TCST2103").max_amps is None and "IF" in switch("TCST2103").source_of("max_amps").note
    assert switch("EE-SX670").residual == 0.8


# --- m9: the order of a lookup is pinned --------------------------------------------------------------------------------


def test_lookup_orders_are_pinned():
    drv = [i.kind for i in lookup("driver")]
    assert drv.index("stepper_driver") < drv.index("screwdriver")
    key = [i.kind for i in lookup("key")]
    assert key.index("hex_key") < key.index("contact")  # fix 5 (re-review n4): the order, not only membership
    assert all(not getattr(i, "bought_in", False) or i.kind not in ("limit_switch", "power_supply") for i in lookup("screw"))
    ctl = [i.kind for i in lookup("controller")]
    assert ctl.index("board") < ctl.index("speed_controller")  # a kit's rows (cnc's boards) rank before the wiring's


# --- m10: the CLI finds the new kinds -----------------------------------------------------------------------------------


@pytest.mark.parametrize("query, kind", [
    ("limit switch", "limit_switch"), ("psu", "power_supply"), ("driver", "stepper_driver"),
    ("speed controller", "speed_controller"), ("terminal block", "socket"),
])
def test_the_catalog_command_finds_each_new_kind(query, kind, capsys):
    assert main(["catalog", query, "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert kind in {i["kind"] for i in out["items"]}, query
