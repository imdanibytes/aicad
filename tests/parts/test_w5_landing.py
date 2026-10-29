"""W5 Task 2 (spec §2): a cable's cores on its ends' pins (`aicad.parts.landing`). A bed of small parts with declared
pins: a supply's +/- on a driver's +V/GND (a DC pair, a strip's pins shared out), a board's E S D G on an opto input
over a 3-core cable (one core bridged onto PUL- and DIR-, ENA open), a limit switch's C/NO/NC (wired NC) on a header's
5V/GND/IO, a stepper's stock lead through a junction to a driver's motor block (its own pins fix its cores), derived
pins on both ends, declared `wiring=` overriding the match, and every refusal: `bad-wiring` at the cable's line, a
landing's kept as text and raised by `Landing.check()`."""
from dataclasses import replace

import pytest

from aicad import A, Assembly, Box, Datum, Part, Pin, Power, V, mm
from aicad.check_run import CheckRun, running
from aicad.parts import Cable, WiringError
from aicad.parts.cable_data import HARWIN_254, JST_XH
from aicad.parts.landing import Landing, earth_core, landings
from tests.w3_fixtures import BLOCK, Junction, Load, Src, w1_motor_to_tray

FIX = "aicad's W5 test bed"
DC = (Pin("+V", "+"), Pin("GND", "-"))
STRIP = (Pin("L", "L"), Pin("N", "N"), Pin("FG", "PE"), Pin("V-(1)", "-"), Pin("V-(2)", "-"), Pin("V-(3)", "-"),
         Pin("V+(1)", "+"), Pin("V+(2)", "+"), Pin("V+(3)", "+"))
OPTO = (Pin("PUL+", "in+", net="step"), Pin("PUL-", "in-", net="step"), Pin("DIR+", "in+", net="dir"),
        Pin("DIR-", "in-", net="dir"), Pin("ENA+", "in+", net="enable"), Pin("ENA-", "in-", net="enable"))
ESDG = (Pin("E", "out", net="enable"), Pin("S", "out", net="step"), Pin("D", "out", net="dir"), Pin("G", "-"))
HEADER = (Pin("5V", "+"), Pin("GND", "-"), Pin("IO", "in", net="limit"))
CONTACT = (Pin("C", "com"), Pin("NO", "no"), Pin("NC", "nc"))
COILS = (Pin("A+", "coil", net="A+"), Pin("A-", "coil", net="A-"), Pin("B+", "coil", net="B+"),
         Pin("B-", "coil", net="B-"))
LEAD = (Pin("BK", "coil", net="A+"), Pin("GN", "coil", net="A-"), Pin("RD", "coil", net="B+"),
        Pin("BU", "coil", net="B-"))

POWERS = {
    "dc_out": lambda: Power.out(24 * V, 10 * A, source=FIX),
    "dc_in": lambda: Power.into(24 * V, amps=2 * A, source=FIX),
    "logic_out": lambda: Power.signal("out", volts=5 * V, form="logic"),
    "logic_in": lambda: Power.signal("in", form="logic"),
    "limit_in": lambda: Power.signal("in", volts=3.3 * V, supply=5 * V),
    "contact": lambda: Power.signal("out", form="contact"),
    "motor": lambda: Power.out(None, 5.6 * A, set_by="motor", source=FIX),
    "lead": lambda: Power.into(None, amps=2 * A, source=FIX),
}


def brick(power=None, pins=None, x=0, *, wiring=None, hardware=BLOCK, name="Brick"):
    """A one-port part (`p`, a frame port at +x) at `x` mm: `power` a `POWERS` key (or None), `pins` its pins (None:
    derived), `wiring` a switch's ("nc" or "no")."""

    def build(self):
        self.body = Box(20 * mm, 10 * mm, 5 * mm)
        self.frame = Datum.frame(at=(10 * mm, 0 * mm, 2.5 * mm), normal="+x")
        self.port("p", self.frame, power=None if power is None else POWERS[power](), pins=pins, hardware=hardware)

    attrs = {"build": build, "process": "none", "material": "aluminium_6061"}
    if wiring is not None:
        attrs["wiring"] = wiring
    return type(name, (Part,), attrs)().at(x * mm, 0 * mm, 0 * mm)


def bed(a, b, spec="CF9_4X05", **cable):
    """An assembly of bricks `a` and `b` (each `brick(...)` keyword dicts) and one cable `c` between their ports."""

    class Bed(Assembly):
        def build(self):
            self.a = brick(x=0, **a)
            self.b = brick(x=200, **b)
            self.c = Cable(spec, ends=(self.a.p, self.b.p), **cable)

    asm = Bed()
    asm.record()
    return asm


def land(asm, cable=None) -> Landing:
    return landings(asm).of(cable if cable is not None else asm.c)


def table(ld: Landing) -> list:
    """Each core as `(number, a pin names, b pin names, rule)`; a spare `(number, (), (), "spare")`."""
    return [(c.number, tuple(t.pin.name for t in c.a), tuple(t.pin.name for t in c.b), c.rule) for c in ld.cores]


# ---- DC ---------------------------------------------------------------------------------------------------------

def test_a_supply_lands_plus_to_plus_and_minus_to_minus_a_dc_pair():
    ld = land(bed(dict(power="dc_out", pins=DC), dict(power="dc_in", pins=(Pin("V+", "+"), Pin("0V", "-")))))
    assert ld.how == "matched" and ld.refusal is None and ld.open == () and ld.short == ()
    assert table(ld) == [(1, ("+V",), ("V+",), "1 same role"), (2, ("GND",), ("0V",), "1 same role"),
                         (3, (), (), "spare"), (4, (), (), "spare")]  # W3 Decision 7: one pair, two spare
    assert [c.number for c in ld.spares] == [3, 4] and ld.needs == 2 and ld.bridges == ()
    assert all(c.how == "matched" for c in ld.landed)


def test_the_strips_pins_are_shared_out_over_its_cables_in_tree_order():
    class Shelf(Assembly):
        def build(self):
            self.psu = brick("dc_out", STRIP[3:], 0)
            self.d0 = brick("dc_in", DC, 200)
            self.d1 = brick("dc_in", DC, 300)
            self.f0 = Cable("CF9_4X05", ends=(self.psu.p, self.d0.p))
            self.f1 = Cable("CF9_4X05", ends=(self.psu.p, self.d1.p))

    s = Shelf()
    s.record()
    found = landings(s)
    # in end a's order: the strip prints its V- first
    assert table(found.of(s.f0))[:2] == [(1, ("V-(1)",), ("GND",), "1 same role"), (2, ("V+(1)",), ("+V",), "1 same role")]
    assert table(found.of(s.f1))[:2] == [(1, ("V-(2)",), ("GND",), "1 same role"), (2, ("V+(2)",), ("+V",), "1 same role")]
    assert found.refusals == []


def test_a_declared_doubled_pair_lands_two_cores_on_each_pin():
    ld = land(bed(dict(power="dc_out", pins=DC), dict(power="dc_in", pins=DC),
                  wiring={1: ("+V", "+V"), 2: ("GND", "GND"), 3: ("+V", "+V"), 4: ("GND", "GND")}))
    assert ld.how == "declared" and ld.refusal is None
    assert [(n, a, b) for n, a, b, _ in table(ld)] == [(1, ("+V",), ("+V",)), (2, ("GND",), ("GND",)),
                                                       (3, ("+V",), ("+V",)), (4, ("GND",), ("GND",))]
    plus = (ld.ends[0], "+V")
    assert [c.number for c in ld.on(0, plus)] == [1, 3] and all(c.how == "declared" for c in ld.cores)


# ---- signals ----------------------------------------------------------------------------------------------------

def test_esdg_on_an_opto_input_over_three_cores_bridges_the_common_at_the_driver_and_leaves_ena_open():
    ld = land(bed(dict(power="logic_out", pins=ESDG), dict(power="logic_in", pins=OPTO), "CF9_3X014"))
    assert ld.refusal is None and ld.short == () and ld.open == ()
    assert table(ld) == [(1, ("S",), ("PUL+",), "2 signal"), (2, ("D",), ("DIR+",), "2 signal"),
                         (3, ("G",), ("PUL-", "DIR-"), "2 common cathode")]
    assert [(c.number, e) for c, e in ld.bridges] == [(3, 1)]


def test_a_fourth_core_lands_ena_and_bridges_its_cathode_too():
    ld = land(bed(dict(power="logic_out", pins=ESDG), dict(power="logic_in", pins=OPTO), "CF9_4X05"))
    assert ld.refusal is None
    assert table(ld) == [(1, ("S",), ("PUL+",), "2 signal"), (2, ("D",), ("DIR+",), "2 signal"),
                         (3, ("G",), ("PUL-", "DIR-", "ENA-"), "2 common cathode"), (4, ("E",), ("ENA+",), "2 signal")]


def test_the_match_is_mirrored_when_the_cable_runs_the_other_way():
    ld = land(bed(dict(power="logic_in", pins=OPTO), dict(power="logic_out", pins=ESDG), "CF9_3X014"))
    assert ld.refusal is None
    assert sorted((b, a, r) for _, a, b, r in table(ld)) == sorted(
        [(("S",), ("PUL+",), "2 signal"), (("D",), ("DIR+",), "2 signal"), (("G",), ("PUL-", "DIR-"), "2 common cathode")])


def test_a_limit_switch_wired_nc_lands_com_on_gnd_and_nc_on_io_the_headers_5v_spare():
    ld = land(bed(dict(power="contact", pins=CONTACT, wiring="nc"), dict(power="limit_in", pins=HEADER), "CF9_3X014"))
    assert ld.refusal is None and ld.open == ()
    assert table(ld) == [(1, ("C",), ("GND",), "3 contact common"), (2, ("NC",), ("IO",), "3 contact"),
                         (3, (), (), "spare")]  # in end a's order: C first


def test_a_switch_wired_no_lands_its_no_contact():
    ld = land(bed(dict(power="contact", pins=CONTACT, wiring="no"), dict(power="limit_in", pins=HEADER), "CF9_3X014"))
    assert table(ld)[1] == (2, ("NO",), ("IO",), "3 contact")


def test_optional_pins_land_when_both_ends_have_one_and_a_core_remains():
    sensor = (Pin("BN", "+"), Pin("BU", "-"), Pin("BK", "out", net="limit"))
    ld = land(bed(dict(power="logic_out", pins=sensor), dict(power="limit_in", pins=HEADER), "CF9_3X014"))
    assert table(ld) == [(1, ("BU",), ("GND",), "1 same role"), (2, ("BK",), ("IO",), "2 signal"),
                         (3, ("BN",), ("5V",), "1 same role")]  # needed first, the optional 5V on the last core
    two = land(bed(dict(power="logic_out", pins=sensor), dict(power="limit_in", pins=HEADER), "CF9_4X05"))
    assert ("BN",) in [a for _, a, _, _ in table(two)]


# ---- derived pins -----------------------------------------------------------------------------------------------

def test_derived_pins_on_both_ends_match_by_role():
    ld = land(bed(dict(power="dc_out"), dict(power="dc_in")))
    assert table(ld)[:2] == [(1, ("+",), ("+",), "1 same role"), (2, ("-",), ("-",), "1 same role")]
    sig = land(bed(dict(power="logic_out"), dict(power="logic_in"), "CF9_3X014"))
    assert sig.refusal is None
    assert table(sig) == [(1, ("out",), ("in",), "2 signal"), (2, ("-",), ("-",), "1 same role"), (3, (), (), "spare")]
    assert all(t.pin.derived for c in sig.landed for t in (*c.a, *c.b))


def test_a_derived_input_takes_the_one_output_of_a_declared_port():
    one = (Pin("S", "out", net="step"), Pin("G", "-"))
    ld = land(bed(dict(power="logic_out", pins=one), dict(power="logic_in"), "CF9_3X014"))
    assert ld.refusal is None and ("S",) in [a for _, a, _, _ in table(ld)]


def test_a_derived_contact_reads_its_switchs_wiring():
    ld = land(bed(dict(power="contact", wiring="nc"), dict(power="limit_in", pins=HEADER), "CF9_3X014"))
    assert table(ld)[:2] == [(1, ("com",), ("GND",), "3 contact common"), (2, ("nc",), ("IO",), "3 contact")]


# ---- a stepper's lead through a junction ------------------------------------------------------------------------

class MotorRun(Assembly):
    """A motor's lead (its pins `lead_pins`) on a stock lead to a junction, a chain cable on to a driver's motor
    block."""

    lead_pins = LEAD
    lead_spec = "LEAD_17HS19"
    term = JST_XH

    def build(self):
        self.motor = brick("lead", self.lead_pins, 0, hardware=None, name="Motor")
        self.join = Junction(self.term).at(100 * mm, 0 * mm, 0 * mm)
        self.drv = brick("motor", COILS, 300, name="Driver")
        self.lead = Cable(self.lead_spec, ends=(self.motor.p, self.join.j))
        self.chain = Cable("CF9_4X05", ends=(self.join.j, self.drv.p))


def run(**kw) -> MotorRun:
    asm = type("MotorRun", (MotorRun,), kw)()
    asm.record()
    return asm


def test_a_stock_leads_cores_run_through_a_junction_onto_the_drivers_phases():
    asm = run()
    found = landings(asm)
    lead, chain = found.of(asm.lead), found.of(asm.chain)
    assert lead.junction == (False, True) and chain.junction == (True, False)
    assert [(c.number, c.color) + tuple(t.pin.name for t in (*c.a, *c.b)) for c in lead.cores] == [
        (1, "BK", "BK", "1"), (2, "GN", "GN", "2"), (3, "RD", "RD", "3"), (4, "BU", "BU", "4")]
    assert all(c.rule == "junction" for c in lead.cores)
    assert [(t.pin.role, t.pin.net) for c in lead.cores for t in c.b] == [("coil", n) for n in ("A+", "A-", "B+", "B-")]
    assert table(chain) == [(1, ("1",), ("A+",), "1 same net"), (2, ("2",), ("A-",), "1 same net"),
                            (3, ("3",), ("B+",), "1 same net"), (4, ("4",), ("B-",), "1 same net")]
    assert lead.refusal is None and chain.refusal is None and found.refusals == []


def test_a_stock_leads_own_pins_fix_its_cores_whatever_order_the_motor_prints():
    asm = run(lead_pins=(LEAD[2], LEAD[0], LEAD[3], LEAD[1]))  # RD BK BU GN: the lead's BK is still A+
    lead = landings(asm).of(asm.lead)
    assert [(c.number, c.color, c.a[0].pin.net, c.b[0].pin.name) for c in lead.cores] == [
        (1, "BK", "A+", "1"), (2, "GN", "A-", "2"), (3, "RD", "B+", "3"), (4, "BU", "B-", "4")]
    chain = landings(asm).of(asm.chain)
    assert [(c.a[0].pin.name, c.b[0].pin.name) for c in chain.cores] == [("1", "A+"), ("2", "A-"), ("3", "B+"),
                                                                       ("4", "B-")]


def test_a_junction_with_fewer_pins_than_the_cores_landed_is_refused():
    asm = run(term=replace(HARWIN_254, name="HARWIN_3", pins=3))
    lead = landings(asm).of(asm.lead)
    assert lead.refusal is not None and "has 3 pins" in lead.refusal and "core 4" in lead.refusal
    with pytest.raises(WiringError) as err:
        lead.check()
    assert err.value.code == "bad-wiring" and err.value.source.startswith(__file__)


def test_a_declared_chain_cable_names_the_junctions_pins():
    asm = run()
    declared = Cable("CF9_4X05", ends=(asm.join.j, asm.drv.p), wiring={1: ("1", "A-"), 2: ("2", "A+"), 3: ("3", "B+"),
                                                                       4: ("4", "B-")})
    assert declared.wiring[1] == (("1",), ("A-",))  # a junction's names are held when it is landed


def test_a_w1_run_with_no_power_still_records_and_lands_only_its_pinned_end():
    asm = w1_motor_to_tray()
    asm.record()
    found = landings(asm)
    assert found.refusals == []
    tray = found.of(asm.cable)
    assert 1 in tray.unpinned or tray.how == "unpinned"


def test_cables_between_ports_with_no_pins_and_no_power_land_nothing():
    ld = land(bed(dict(), dict()))
    assert ld.how == "unpinned" and ld.cores == () and ld.refusal is None and ld.unpinned == (0, 1)


def test_a_w3_feed_from_the_fixtures_lands_a_dc_pair():
    class Feed(Assembly):
        def build(self):
            self.src = Src()
            self.load = Load(2 * A).at(200 * mm, 0 * mm, 0 * mm)
            self.feed = Cable("CF9_4X05", ends=(self.src.dc_out, self.load.dc_in))

    f = Feed()
    f.record()
    ld = landings(f).of(f.feed)
    assert len(ld.landed) == 2 and len(ld.spares) == 2 and ld.refusal is None


# ---- declared wiring --------------------------------------------------------------------------------------------

def test_declared_wiring_overrides_the_match_by_number_and_colour():
    asm = run()
    ld = land(bed(dict(power="logic_out", pins=ESDG), dict(power="logic_in", pins=OPTO), "CF9_4X05",
                  wiring={1: ("S", "PUL+"), 2: ("D", "DIR+"), 3: ("G", ("PUL-", "DIR-", "ENA-")), 4: ("E", "ENA+")}))
    assert ld.how == "declared" and ld.refusal is None
    assert table(ld)[2] == (3, ("G",), ("PUL-", "DIR-", "ENA-"), "declared")
    lead = Cable("LEAD_17HS19", ends=(asm.motor.p, asm.join.j), wiring={"BK": ("BK", "1"), "gn": ("GN", "2"),
                                                                         "RD": ("RD", "3")}, spare=("BU",))
    assert lead.wiring == {1: (("BK",), ("1",)), 2: (("GN",), ("2",)), 3: (("RD",), ("3",))} and lead.spare == (4,)


def test_a_declared_end_left_none_is_not_landed_and_spares_are_spare():
    ld = land(bed(dict(power="dc_out", pins=(*DC, Pin("FG", "PE"))), dict(power="dc_in", pins=DC),
                  wiring={1: ("+V", "+V"), 2: ("GND", "GND"), 3: ("FG", None)}, spare=4))
    assert table(ld)[2:] == [(3, ("FG",), (), "declared"), (4, (), (), "spare")]


def test_declared_wiring_that_leaves_a_needed_pin_open_says_so():
    ld = land(bed(dict(power="dc_out", pins=DC), dict(power="dc_in", pins=DC), wiring={1: ("+V", "+V")},
                  spare=(2, 3, 4)))
    assert ld.refusal is None and [(e, t.pin.name) for e, t in ld.open] == [(0, "GND"), (1, "GND")]


# ---- refusals ---------------------------------------------------------------------------------------------------

def _refused(make, *words):
    with pytest.raises(WiringError) as err:
        make()
    assert err.value.code == "bad-wiring", err.value
    assert err.value.source is not None and err.value.source.startswith(__file__), err.value.source
    for w in words:
        assert w in str(err.value), str(err.value)


DCS = dict(a=dict(power="dc_out", pins=DC), b=dict(power="dc_in", pins=DC))


@pytest.mark.parametrize("cable, words", [
    (dict(wiring={5: ("+V", "+V")}), ("CF9_4X05 has 4 cores, 1 to 4", "core 5")),
    (dict(wiring={"PK": ("+V", "+V")}), ("no core 'PK'",)),
    (dict(wiring={1.5: ("+V", "+V")}), ("a core is its number",)),
    (dict(wiring={1: ("+V", "V+")}, spare=(2, 3, 4)), ("pin 'V+'", "has pins +V, GND")),
    (dict(wiring={1: ("+V", "+V"), 2: ("+V", "GND")}, spare=(3, 4)), ("takes cores 1 and 2", "bridge them")),
    (dict(wiring={1: ("+V", "+V")}), ("2, 3, 4 are neither in wiring= nor in spare=", "spare=(2, 3, 4)")),
    (dict(wiring={1: ("+V", "+V")}, spare=(1, 2, 3, 4)), ("core 1 is in wiring= and in spare=",)),
    (dict(wiring={1: ("+V", "+V")}, spare=(2, 2, 3, 4)), ("spare= names core 2 twice",)),
    (dict(wiring={1: (None, None)}, spare=(2, 3, 4)), ("lands at neither end",)),
    (dict(wiring={1: ("+V",)}, spare=(2, 3, 4)), ("(pin at end a, pin at end b)",)),
    (dict(wiring={1: (3, "+V")}, spare=(2, 3, 4)), ("a pin's name",)),
    (dict(wiring={1: (("+V", "+V"), "+V")}, spare=(2, 3, 4)), ("names a pin twice",)),
    (dict(wiring=[("+V", "+V")]), ("wiring= is {core: (pin at end a, pin at end b)}",)),
    (dict(wiring={}), ("wiring= is {core",)),
    (dict(spare=(1,)), ("give wiring= with it",)),
])
def test_each_declared_wiring_refusal_is_bad_wiring_at_the_cables_line(cable, words):
    class Bed(Assembly):
        def build(self):
            self.a = brick(x=0, **DCS["a"])
            self.b = brick(x=200, **DCS["b"])
            self.c = Cable("CF9_4X05", ends=(self.a.p, self.b.p), **cable)

    _refused(lambda: Bed().record(), *words)


def test_a_core_named_by_number_and_by_colour_is_named_twice():
    asm = run()
    _refused(lambda: Cable("LEAD_17HS19", ends=(asm.motor.p, asm.join.j),
                           wiring={1: ("BK", "1"), "BK": ("BK", "2"), 2: ("GN", "3"), 3: ("RD", "4")}, spare=4),
             "names core 1 twice")


def test_landing_on_an_unused_pin_is_refused():
    pins = (*DC, Pin("NC", "unused"))
    _refused(lambda: bed(dict(power="dc_out", pins=pins), DCS["b"], wiring={1: ("NC", "+V")}, spare=(2, 3, 4)),
             "an unused pin")


def test_a_needed_pin_left_over_is_kept_as_text_naming_a_wiring_that_lands_it():
    two = (Pin("S", "out", net="step"), Pin("D", "out", net="dir"))  # no G: nothing at the board takes PUL-, DIR-
    asm = bed(dict(power="logic_out", pins=two), dict(power="logic_in", pins=OPTO), "CF9_4X05")  # records
    ld = land(asm)
    assert ld.refusal is not None and "left over" in ld.refusal and "PUL-" in ld.refusal and "DIR-" in ld.refusal
    assert "give the output's port its - pin" in ld.refusal
    assert "wiring={1: (\"S\", \"PUL+\"), 2: (\"D\", \"DIR+\")" in ld.refusal
    with pytest.raises(WiringError):
        ld.check()


def test_a_pin_with_two_candidates_is_ambiguous_and_refused():
    two = (Pin("S", "out", net="step"), Pin("D", "out", net="dir"), Pin("G", "-"))
    ld = land(bed(dict(power="logic_out", pins=two), dict(power="logic_in"), "CF9_4X05"))  # a derived in: net None
    assert ld.refusal is not None and "2 candidates" in ld.refusal and "wiring=" in ld.refusal


def test_a_declared_name_the_junction_does_not_carry_is_refused_when_landed():
    class Run(MotorRun):
        def build(self):
            super().build()
            self.extra = Cable("CF9_4X05", ends=(self.join.j, self.drv.p),
                               wiring={1: ("1", "A+"), 2: ("2", "A-"), 3: ("3", "B+"), 4: ("9", "B-")})

    asm = Run()
    asm.record()
    found = landings(asm)
    ld = found.of(asm.extra)
    assert ld is not None
    # the extra cable starts at the junction too: its pins are the junction's as landed by the lead
    assert ld.refusal is not None and "'9'" in ld.refusal


def test_short_cores_are_the_cores_rules_not_a_refusal():
    big = (*ESDG[1:], Pin("X", "out", net="x"))
    opto = (*OPTO[:4], Pin("X+", "in+", net="x"), Pin("X-", "in-", net="x"))
    ld = land(bed(dict(power="logic_out", pins=big), dict(power="logic_in", pins=opto), "CF9_3X014"))
    assert ld.refusal is None and ld.needs == 4 and len(ld.short) == 1


def test_a_cord_lands_its_earth_on_its_pe_ports_and_keeps_that_core():
    class Cord(Assembly):
        def build(self):
            self.a = brick(None, (Pin("L", "L"), Pin("N", "N")), 0, name="Inlet")
            self.b = brick(None, (Pin("L", "L"), Pin("N", "N")), 200, name="Strip")
            self.ea = brick(None, (Pin("PE", "PE"),), 0, name="Stud")
            self.eb = brick(None, (Pin("FG", "PE"),), 200, name="Fg")
            self.c = Cable("H05VV_F_3G1", ends=(self.a.p, self.b.p), pe=(self.ea.p, self.eb.p))

    c = Cord()
    c.record()
    ld = landings(c).of(c.c)
    assert earth_core(c.c.spec) == 3
    assert table(ld) == [(1, ("L",), ("L",), "1 same role"), (2, ("N",), ("N",), "1 same role"),
                         (3, ("PE",), ("FG",), "earth (pe=)")]


def test_landings_are_kept_once_per_check_run():
    from aicad.kernel.measure import landings_for

    asm = bed(DCS["a"], DCS["b"])
    assert landings_for(asm) is not landings_for(asm)  # outside a run: fresh
    with running(CheckRun()):
        assert landings_for(asm) is landings_for(asm)


def test_an_enable_signal_is_optional_a_driver_runs_with_its_ena_open():
    from aicad.core.pins import needed, wired_pins

    asm = bed(dict(power="logic_out", pins=ESDG), dict(power="logic_in", pins=OPTO), "CF9_3X014")
    assert [p.name for p in wired_pins(asm.b.p)] == ["PUL+", "PUL-", "DIR+", "DIR-"]
    assert not needed(asm.a.p, ESDG[0]) and needed(asm.a.p, ESDG[1])
