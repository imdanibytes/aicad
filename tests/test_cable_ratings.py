"""W3 Task 2 (spec §1, §4 data; Decisions 6, 7, 14, 17): each conductor's amps with its source and base, derating by
ambient, cores and grouping, each terminal's sections, the sockets and what they hold."""
import pytest

from aicad.kits.wiring.ampacity import AMBIENT_FACTORS, GROUPED_TWO, rated_amps
from aicad.kits.wiring.cable_catalogue import CABLES, TERMINALS, awg_mm2
from aicad.kits.wiring.device_sockets import SOCKETS, socket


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
    from aicad.kits.wiring import cable_catalogue as cd
    assert "no current" in cd.PHOENIX_AI.note
    assert "20A" in cd.GX16_TYPICAL.note and TERMINALS["GX16"].rating == 5.0
    assert "archived" in cd.OZ_LEAD.note


def test_more_iec_60228_sizes_join_the_resistance_table():
    from aicad.kits.wiring.rules import RESISTANCE
    assert {0.14, 0.25, 0.34, 1.0, 2.5} <= set(RESISTANCE) and RESISTANCE[1.0] == 19.5


def test_a_terminals_wire_is_validated_at_the_users_line():
    from aicad import mm
    from aicad.kits.wiring.cable_catalogue import Terminal
    from aicad.parts.bought import PartError
    with pytest.raises(PartError, match=r"wire=\(0\.14, 1\.5\)"):
        Terminal("X", 10 * mm, wire=(2.0, 1.0))


def test_the_socket_kind_is_found():
    from aicad.library.catalogue_search import lookup
    names = {i.name for i in lookup("terminal block")}
    assert {"KF301_508", "PT_25"} <= names
    assert set(SOCKETS) <= {i.name for i in lookup("socket")}
    # review I3: the natural query for a driver's block; a bare "screw" stays the lead screws, never a socket
    screw_terminal = {i.name for i in lookup("screw terminal")}
    assert {"KF301_508", "UT_25"} <= screw_terminal
    assert not set(SOCKETS) & {i.name for i in lookup("screw")}


# --- W3 fix batch 1 (the Task 2 review) -------------------------------------------------------------------------------

def _ring():
    from aicad import mm
    from aicad.kits.wiring.cable_catalogue import Terminal
    return Terminal("MY_RING", 10 * mm, form="ring", wire=(0.5, 2.5), source="a ring lug")


def test_a_housing_is_not_a_ring_lug_review_i1():
    barrier = socket("MW_BARRIER")
    for name, mm2 in (("JST_XH", 0.25), ("GX16", 0.5), ("MINIFIT_JR", 1.0)):
        why = barrier.holds(TERMINALS[name], mm2)
        assert why is not None and name in why and "housing" in why, (name, why)
    assert barrier.holds(TERMINALS["FERRULE_15"], 1.5) is None
    assert barrier.holds(_ring(), 1.5) is None  # a ring lug it does take
    assert socket("KF301_508").holds(_ring(), 1.5) is not None  # a ferrule block takes no ring


def test_terminal_form_is_checked_and_inferred_from_per_core():
    from aicad import mm
    from aicad.kits.wiring.cable_catalogue import Terminal
    from aicad.parts.bought import PartError
    assert [TERMINALS[n].form for n in ("JST_XH", "GX16", "FERRULE_05")] == ["housing", "housing", "ferrule"]
    assert Terminal("SLEEVE", 8 * mm, per_core=True, wire=(4.0, 4.0)).form == "ferrule"
    assert Terminal("PLUG", 8 * mm).form == "housing"
    with pytest.raises(PartError, match=r'form="ring"'):
        Terminal("X", 10 * mm, form="lug")


def test_a_users_own_ferrule_is_a_ferrule_not_a_housing_review_m3():
    from aicad import mm
    from aicad.kits.wiring.cable_catalogue import Terminal
    sleeve = Terminal("MY_SLEEVE", 8 * mm, per_core=True, wire=(4.0, 4.0))
    assert socket("WAGO_221_413").holds(sleeve, 4.0) is None
    why = socket("KF301_508").holds(sleeve, 4.0)
    assert why is not None and "takes ferrules to" in why


def test_device_sockets_are_never_offered_as_the_fix_review_i2():
    device = {s.name for s in SOCKETS.values() if s.device}
    assert {"MW_BARRIER", "BLOCK_508_DEVICE"} <= device and "KF301_508" not in device
    for sname, tname, mm2 in (("JST_XH_HEADER", "FERRULE_05", 0.5), ("KF301_508", "GX16", 1.5),
                              ("KF301_508", "FERRULE_15", 2.5), ("JST_VH_HEADER", "JST_XH", 0.25)):
        why = SOCKETS[sname].holds(TERMINALS[tname], mm2)
        assert why is not None and not any(d in why.split(";")[-1] for d in device), (sname, tname, why)


@pytest.mark.parametrize("bad", [float("nan"), -1, 0, float("inf"), "1.5", True])
def test_holds_refuses_a_section_that_is_no_length_review_i2(bad):
    from aicad.parts.bought import PartError
    with pytest.raises(PartError, match="mm2"):
        socket("KF301_508").holds(TERMINALS["FERRULE_15"], bad)


def test_holds_takes_a_terminal_by_name_review_m4():
    from aicad.parts.bought import PartError
    assert socket("KF301_508").holds("FERRULE_15", 1.5) is None
    with pytest.raises(PartError, match=r'TERMINALS\["FERRULE_15"\]'):
        socket("KF301_508").holds(3, 1.5)


def test_the_bare_core_refusal_lists_what_the_socket_takes_review_m5():
    why = socket("KF301_508").holds(None, 1.5)
    assert "ferrule" in why and "ringed" not in why.split(";")[0]
    assert socket("WAGO_221_413").holds(None, 1.5) is None


def test_the_catalogues_import_lines_work_review_i4():
    import importlib
    from aicad.library.catalogue_search import all_items, module_of
    for item in all_items():
        if getattr(item, "bought_in", False) and item.import_name:  # every module's, not only W3's (fix 5)
            # aicad.parts' rows, or a kit's from the kit (open core O5)
            assert getattr(importlib.import_module(module_of(item)), item.import_name) is item, item.name


@pytest.mark.parametrize("base, ok", [(20, False), (29, False), (30, True), (45, True), (60, True), (61, False)])
def test_amps_base_starts_where_kollmorgens_factors_do_review_i5(base, ok):
    from aicad import mm
    from aicad.kits.wiring.cable_catalogue import CableSpec
    from aicad.parts.bought import PartError
    make = lambda: CableSpec("X", 5 * mm, 4, k_moving=7.5, k_fixed=4, amps=20, amps_base=base, source="s")  # noqa: E731
    if ok:
        assert make().amps_base == base
    else:
        with pytest.raises(PartError, match="30°C figure"):
            make()


def test_amps_source_without_amps_is_refused_review_m6():
    from aicad import mm
    from aicad.cards import Source
    from aicad.kits.wiring.cable_catalogue import CableSpec
    from aicad.parts.bought import PartError
    with pytest.raises(PartError, match="amps_source"):
        CableSpec("X", 5 * mm, 4, k_moving=7.5, k_fixed=4, amps_source=Source("t", "s", "maker"), source="s")


@pytest.mark.parametrize("kw, field", [({"grouped": 2}, "grouped"), ({"grouped": -1}, "grouped"),
                                       ({"grouped": 0}, "grouped"), ({"loaded": 0}, "loaded"),
                                       ({"loaded": -3}, "loaded"), ({"loaded": 2.5}, "loaded"),
                                       ({"ambient": float("nan")}, "ambient"), ({"ambient": "40"}, "ambient"),
                                       ({"ambient": True}, "ambient")])
def test_rated_amps_refuses_what_is_no_condition_review_m1(kw, field):
    from aicad.parts.bought import PartError
    with pytest.raises(PartError, match=field):
        rated_amps(CABLES["CF5_4G075"], **kw)


def test_loaded_cores_is_explicit_on_the_g_rows_review_m2():
    from aicad import mm
    from aicad.kits.wiring.cable_catalogue import CableSpec
    assert [CABLES[n].loaded_cores() for n in ("CF5_4G075", "CF130UL_4G05", "CF10_4G15C",
                                                "LAPP_SERVO_FD796CP_4G15", "CF9_4X05")] == [3, 3, 3, 3, 4]

    def spec(name, cores, **kw):
        return CableSpec(name, 5 * mm, cores, k_moving=7.5, k_fixed=4, source="s", **kw)
    assert spec("M1G1", 1).loaded_cores() == 1 and spec("SIGNAL2G5", 4).loaded_cores() == 4
    assert spec("my_4g15", 4).loaded_cores() == 3  # the name is a case-insensitive fallback
    assert spec("PLAIN", 4, earth=True).loaded_cores() == 3 and spec("4G1", 4, earth=False).loaded_cores() == 4
    assert spec("1G1", 1, earth=True).loaded_cores() == 1  # never under one


def test_socket_refusals_name_their_field_review_m10():
    from aicad.parts.bought import PartError
    from aicad.kits.wiring.device_sockets import Socket
    for kw, field in (({"takes": ("ferrul",)}, "takes"), ({"poles": 0}, "poles"), ({"rating": -1}, "rating"),
                      ({"wire": (2.0, 1.0)}, "wire"), ({"mate": "JST_XH"}, "mate"), ({"takes": ("mate",)}, "mate"),
                      ({"mate": 3, "takes": ("mate",)}, "mate")):
        with pytest.raises(PartError, match=field):
            Socket("X", **kw)


def test_the_derived_resistance_note_names_lapp_t11_review_m7():
    from aicad.kits.wiring import rules as cable_rules
    assert "LAPP T11" in cable_rules.IEC_60228.title


def test_a_lug_or_a_ferrule_goes_on_each_core():
    """Fix batch 4 (fix 1's re-review I1): form decides per_core, so a ring lug counts one per core, and a housing
    said to go on each core is refused, naming the fix."""
    import pytest

    from aicad.core.units import mm
    from aicad.kits.wiring.cable_catalogue import Terminal
    from aicad.parts.bought import PartError

    assert Terminal("M4_RING", 8 * mm, form="ring").per_core is True
    assert Terminal("MY_FERRULE", 10 * mm, form="ferrule").per_core is True
    assert Terminal("MY_HOUSING", 10 * mm).per_core is False
    with pytest.raises(PartError, match='form="ferrule" or form="ring"'):
        Terminal("ODD", 10 * mm, form="housing", per_core=True)
