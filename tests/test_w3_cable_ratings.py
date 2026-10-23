"""W3 Task 2 (spec §1, §4 data; Decisions 6, 7, 14, 17): each conductor's amps with its source and base, derating by
ambient, cores and grouping, each terminal's sections, the sockets and what they hold."""
import pytest

from aicad.parts.ampacity import AMBIENT_FACTORS, GROUPED_TWO, rated_amps
from aicad.parts.cable_data import CABLES, TERMINALS, awg_mm2
from aicad.parts.elec_data import SOCKETS, socket


def test_cf5_at_forty_is_the_researchs_ten_point_four():
    r = rated_amps(CABLES["CF5_4G075"], ambient=40)
    assert r.amps == pytest.approx(12 / 1.15, abs=0.01)
    assert "igus CF5" in r.source.title and "30°C" in r.basis and "Kollmorgen" in r.basis


def test_below_thirty_takes_no_credit_and_past_sixty_is_not_rated():
    spec = CABLES["CF5_4G075"]
    assert rated_amps(spec, ambient=20).amps == pytest.approx(12)
    assert rated_amps(spec, ambient=65) is None


def test_grouping_and_cores_multiply():
    spec = CABLES["CF5_4G075"]
    alone = rated_amps(spec, ambient=40).amps
    assert rated_amps(spec, ambient=40, grouped=GROUPED_TWO).amps == pytest.approx(alone * 0.8)
    assert rated_amps(spec, ambient=40, loaded=7).amps == pytest.approx(alone * 0.65)


def test_every_row_has_amps_and_a_named_basis():
    for spec in CABLES.values():
        r = rated_amps(spec, ambient=30)
        assert r is not None and r.amps > 0, spec.name
        assert r.source.url, spec.name  # every rating carries its URL


def test_a_small_section_takes_the_makers_table_or_vde_group_two_labelled():
    r = rated_amps(CABLES["CF9_3X014"], ambient=30)
    assert r.amps == 2.5 and "igus CF9" in r.source.title  # fetched, not the VDE 2A
    r = rated_amps(CABLES["LAPP_UNITRONIC_FDCP_2X2X025"], ambient=30)
    assert r.amps == 4.5 and "VDE 0298-4" in r.source.title and "group 2" in r.basis


def test_the_ambient_table_is_kollmorgens():
    assert AMBIENT_FACTORS[40] == 1.0 and AMBIENT_FACTORS[30] == 1.15 and AMBIENT_FACTORS[60] == 0.58


def test_ferrules_take_exactly_their_size_and_xh_its_awg_range():
    assert TERMINALS["FERRULE_15"].wire == (1.5, 1.5)
    assert TERMINALS["FERRULE_075"].wire == (0.75, 0.75) and TERMINALS["FERRULE_10"].wire == (1.0, 1.0)
    lo, hi = TERMINALS["JST_XH"].wire
    assert lo == pytest.approx(awg_mm2(30)) and hi == pytest.approx(awg_mm2(22))
    assert not (lo <= 0.5 <= hi)  # a 0.5mm² core does not fit an XH crimp (Decision 15)
    vlo, vhi = TERMINALS["JST_VH"].wire
    assert vlo <= 0.5 <= vhi and TERMINALS["JST_VH"].rating == 7.0
    assert TERMINALS["HARWIN_254"].wire is None and TERMINALS["GX16"].wire is None


def test_awg_to_mm2_is_the_researchs_table():
    for awg, mm2 in ((16, 1.31), (18, 0.823), (20, 0.519), (22, 0.327), (24, 0.205), (26, 0.128), (30, 0.0509)):
        assert awg_mm2(awg) == pytest.approx(mm2, rel=0.01)


def test_a_socket_says_what_it_holds_and_names_the_fix():
    block = socket("KF301_508")
    assert block.holds(TERMINALS["FERRULE_15"], 1.5) is None
    why = socket("JST_XH_HEADER").holds(TERMINALS["FERRULE_15"], 1.5)
    assert "JST_XH" in why and "FERRULE_15" in why
    why = block.holds(TERMINALS["FERRULE_15"], 2.5)
    assert "2.5mm²" in why and "BLOCKMASTER_508" in why  # the socket that does take it


def test_the_w1_notes_are_corrected_not_quietly_changed():
    from aicad.parts import cable_data as cd
    assert "no current" in cd.PHOENIX_AI.note
    assert "20A" in cd.GX16_TYPICAL.note and TERMINALS["GX16"].rating == 5.0
    assert "archived" in cd.OZ_LEAD.note


def test_more_iec_60228_sizes_join_the_resistance_table():
    from aicad.parts.cable_rules import RESISTANCE
    assert {0.14, 0.25, 0.34, 1.0, 2.5} <= set(RESISTANCE) and RESISTANCE[1.0] == 19.5


def test_a_terminals_wire_is_validated_at_the_users_line():
    from aicad import mm
    from aicad.parts.cable_data import Terminal
    from aicad.parts.data import PartError
    with pytest.raises(PartError, match=r"wire=\(0\.14, 1\.5\)"):
        Terminal("X", 10 * mm, wire=(2.0, 1.0))


def test_the_socket_kind_is_found():
    from aicad.catalog import lookup
    names = {i.name for i in lookup("terminal block")}
    assert {"KF301_508", "PT_25"} <= names
    assert set(SOCKETS) <= {i.name for i in lookup("socket")}
