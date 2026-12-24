"""cables_ok's per-cable rules past the turn (W1 spec §6, §7): reaches, strain, length, slack, current, resistance and
life. A rig: a NEMA 23 (23HS22, 2.8A, 0.9Ω) on a carriage over a 300mm stroke, its stock 500mm lead to a junction
on the carriage (a JST_XH), a CF10_4X05C from there through an IGUS_08_30_R48 to a ferrule on the base, and a
CF9_4X05 straight from the carriage's side to the base: a span the slide moves apart."""
import math

import pytest

from aicad.kits.cnc import chain_data
from aicad import A, Assembly, Box, Datum, Length, Part, build, mm
from aicad.kits import mech
from aicad.kits.wiring import FERRULE_05, JST_PH, JST_VH, JST_XH, Cable, cables_ok
from aicad.kits.cnc import DragChain
from aicad.kits.mech import Nema

SPEC = chain_data.drag_chain("IGUS_08_30_R48")
H = 2 * SPEC.r.value + SPEC.outer_h.value / 2  # the moving bracket's height over the fixed one's base: 105.65mm
LEAD_AT = (0.0, -35.2, -50.5)  # a 23HS22's lead port in its own frame (W1 Task 2: the connector keep-out's face)


class Base(Part):
    process = "none"
    material = "aluminium_6061"
    t_x = -150.0  # the ferrule's terminal, 150mm behind the fixed bracket
    clamp_x = -40.0  # an external clamp's port, 40mm outside the fixed bracket

    def build(self):
        self.body = Box(700 * mm, 300 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.t_frame = Datum.frame(at=(self.t_x * mm, 0 * mm, 30 * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_05)
        self.clamp_frame = Datum.frame(at=(self.clamp_x * mm, 0 * mm, SPEC.outer_h / 2), normal="-x")
        self.port("clamp", self.clamp_frame)
        self.k_frame = Datum.frame(at=(50 * mm, 140 * mm, 30 * mm), normal="+z")
        self.port("k", self.k_frame)


class Carriage(Part):
    process = "none"
    material = "aluminium_6061"
    junction = JST_XH

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 10 * mm).at(0 * mm, 0 * mm, 200 * mm)
        self.j_frame = Datum.frame(at=(-150 * mm, 0 * mm, 160 * mm), normal="+x")  # in line with the moving bracket
        self.port("j", self.j_frame, hardware=self.junction)
        self.k_frame = Datum.frame(at=(0 * mm, 100 * mm, 160 * mm), normal="+y")
        self.port("k", self.k_frame)


class Rig(Assembly):
    """`motor_y` how far to the side of the junction the motor's lead leaves; `lead_spec` its lead, `z_spec` the chain
    cable's; `clamps` the chain's (each "bracket", None or "clamp": the base's port); `z_length`, `side_length`
    lengths the cables are already cut to."""

    pos: Length = 0 * mm
    motor_y = 100.0
    clamps = ("bracket", "bracket")
    lead_spec = "LEAD_23HS22"
    z_spec = "CF10_4X05C"
    z_length = None
    z_current = None
    side_length = None
    base_kind = Base
    carriage_kind = Carriage

    def build(self):
        self.base = self.base_kind()
        clamps = tuple(self.base.clamp if c == "clamp" else c for c in self.clamps)
        self.chain = DragChain(spec=SPEC, stroke=300 * mm, position=self.pos, separator=1.5 * mm, tray=self.base,
                               clamps=clamps)
        self.carriage = self.carriage_kind().at(self.pos, 0 * mm, (H - 160) * mm)
        # the lead leaves 100mm behind the junction and motor_y to its side, at its height, heading away (-y)
        x, y, z = (-250.0 - LEAD_AT[0], self.motor_y - LEAD_AT[1], H - LEAD_AT[2])
        self.motor = Nema(23, model="23HS22-2804S").at(self.pos + x * mm, y * mm, z * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=self.pos,
                                chains=[self.chain], carried=[self.motor])
        self.lead = Cable(self.lead_spec, ends=(self.motor.lead, self.carriage.j))
        self.z = Cable(self.z_spec, ends=(self.carriage.j, self.base.t), via=[self.chain],
                       length=None if self.z_length is None else self.z_length * mm,
                       current=None if self.z_current is None else self.z_current * A)
        self.side = Cable("CF9_4X05", ends=(self.carriage.k, self.base.k),
                          length=None if self.side_length is None else self.side_length * mm)

    def checks(self):
        yield from cables_ok(self, by=[self.slide])


def _rules(**attrs) -> dict:
    result = build(type("Rig", (Rig,), attrs)())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return {c.name.removeprefix("cables_ok(").replace("): ", ":"): c for c in result.checks}


@pytest.fixture(scope="module")
def rules():
    return _rules()


def _inputs(check) -> dict:
    return {i.name: i.value for i in check.inputs}


def _lead_need(motor_y: float) -> float:
    """The lead's path, out along -y and into the junction along +x 100mm on: two arcs at 10·4mm + 2mm (W2 spec §6:
    k·d + d/2) turning 90deg in all and the tangent between their centres (LSL), and the JST_XH's 10mm (its exit takes
    none)."""
    r = 42
    return r * math.pi / 2 + math.hypot(100 - r, motor_y - r) + 10


def test_a_stock_lead_reaches_its_junction_with_a_coil_to_stow(rules):
    """Spec §6: the lead's path and its terminal, of the 23HS22's 500 ± 10mm (its drawing, 2026-10-27; a reseller's
    300mm before)."""
    reaches = rules["lead:reaches"]
    need = _lead_need(100)  # 21π + 58√2 + 10 = 158.0mm (W2: R42)
    assert reaches.passed and f"lead reaches as built (no listed motion moves its ends apart): {round(need, 1):g}mm " \
        f"needed of LEAD_23HS22's 500mm less its 10mm tolerance" in reaches.message, reaches.message
    assert f"{round(490 - need, 1):g}mm over: a coil to stow" in reaches.message


def test_a_stock_lead_too_short_names_the_shortfall_and_the_fix():
    reaches = _rules(motor_y=470.0)["lead:reaches"]
    need = _lead_need(470)  # 21π + 431.9 + 10 = 507.9mm (W2: R42), over the 490 the lead gives
    assert not reaches.passed and "lead is too short as built" in reaches.message and \
        f"{round(need, 1):g}mm needed" in reaches.message and \
        "a junction nearer motor and an extension Cable from it" in reaches.message, reaches.message


class TurnAllowed(Rig):
    """The lead leaves 10mm to the junction's side: no span turns at its 10·d + d/2 (R42) as built; cable-turn
    allowed."""

    motor_y = 10.0

    def build(self):
        super().build()
        self.allow("cable-turn", reason="a test: the lead bends tighter than aicad's 10·d")


def test_a_span_that_cant_turn_counts_no_chord():
    """W1 fixes (soundness 4): a stock lead's span that can't turn at 10·d is only a warning (allowed here), but it has
    no length there: reaches and length fail, naming the span and pointing at the turn line, and never count its
    100.5mm chord (the lead needs more than the chord at any radius); no cut, no record for the cut list."""
    result = build(TurnAllowed())
    rules = {c.name.removeprefix("cables_ok(").replace("): ", ":"): c for c in result.checks}
    turn = rules["lead:turn"]
    assert turn.passed and turn.warns == "cable-turn" and "as built: 100.5mm between them" in turn.message
    span = "its span 0 (motor.lead to carriage.j) can't turn at R42 as built"  # W2: k·d + d/2
    for rule in ("reaches", "length"):
        line = rules[f"lead:{rule}"]
        assert not line.passed and span in line.message and "aicad never counts its chord" in line.message and \
            "the turn line's fix first" in line.message, line.message
    assert not rules["lead:length"].inputs and "110.5mm" not in rules["lead:reaches"].message


def test_a_lead_that_cant_turn_reads_its_resistance_over_the_length_it_comes_in():
    """Fix batch 2 (rules re-review M3): a stock lead's (or a length= cable's) resistance doesn't depend on its path;
    it said "not checked: no length where ..." before reading the length it comes in."""
    from aicad.core.units import mm2
    from aicad.kits.wiring import CableSpec

    mine = CableSpec("MY_LEAD", od=4 * mm, cores=4, mm2=0.5 * mm2, stock=300 * mm, flex_rated=False, source="a test")
    result = build(type("TurnAllowed", (TurnAllowed,), {"lead_spec": mine})())
    rules = {c.name.removeprefix("cables_ok(").replace("): ", ":"): c for c in result.checks}
    assert not rules["lead:length"].passed  # its span can't turn: no cut
    line = rules["lead:resistance"]
    assert line.passed and "Ω out and back over 300mm of 0.5mm²" in line.message, line.message


def test_a_cut_cable_from_a_motors_exit_says_its_lead_is_taken_as_cut_off():
    """The rules re-review's untested branch: a cable cut to length that starts at a motor's exit, where the motor's
    own lead leaves, reaches as if the lead were cut off, and says how to keep it."""
    rules = _rules(lead_spec="CF9_4X05")
    line = rules["lead:reaches"]
    assert line.passed and "lead starts at motor's exit, where its LEAD_23HS22 leaves: as if the lead were cut off; " \
        "to keep it, end the lead at a junction (Cable(\"LEAD_23HS22\", ends=(motor.lead, junction)))" in \
        line.message, line.message


def test_a_stock_lead_is_not_cut(rules):
    """A stock lead comes in its length: its length line gives the run, not a cut (the reaches line compares)."""
    length = rules["lead:length"]
    assert length.message.startswith("lead: not cut (a stock lead of 500mm: the reaches line compares): its run "
                                     "158mm: free 148mm (one length: no listed motion moves its ends apart) + "
                                     "motor's exit 0 (its lead starts there) + JST_XH 10"), length.message
    assert _inputs(length)["given"].value == 500


def test_the_length_record_names_each_values_source(rules):
    """W1 fixes (task 6 minor 3): a catalogue row's values are its maker's (LEAD_23HS22, sourced, read "typical" for
    not being flex-rated; CF10_4X05C's section and weight named no source); the slack names its own."""
    lead = {i.name: i for i in rules["lead:length"].inputs}
    z = {i.name: i for i in rules["z:length"].inputs}
    assert lead["spec"].provenance == "datasheet" and "StepperOnline 23HS22-2804S drawing" in lead["spec"].source
    assert lead["od"].provenance == "typical" and lead["given"].provenance == "datasheet"
    assert z["mm2"].source.startswith("igus") and z["g_per_m"].source.startswith("igus")
    assert z["slack"].source.startswith("Solid Edge") and z["cut"].source.startswith("rounded up to 10mm (Autodesk")


def test_the_length_record_gives_the_step_its_refinement_reached(monkeypatch):
    """W1 fix batch 5 (the fix-batch-4 re-review's minor 1): the record said "refined to 0.01mm" even where the
    refinement's budget stopped it short (a 600mm U-turn stops at 0.016mm). Every edge of the side span read as a
    change of word, and the budget cut to 1,000 solves: it stops at 0.25mm, and the record and the line say so."""
    import numpy as np

    from aicad.kits.wiring import path as cable_path

    monkeypatch.setattr(cable_path, "_differ", lambda r0, r1: np.ones(len(r0.t1), dtype=bool))
    monkeypatch.setattr(cable_path, "REFINE_MAX", 1000)
    length = _rules()["side:length"]
    bound = {i.name: i for i in length.inputs}["bound"].source
    assert "refined where a span's word may change down to 0.25mm only, short of 0.01mm: its 1,000 refining solves " \
           "ran out" in bound, bound
    assert "refined only to 0.25mm where a span's word may change" in length.message, length.message


def test_a_cable_given_a_length_must_reach_with_it():
    reaches = _rules(z_length=300.0)["z:reaches"]
    assert not reaches.passed and "its length= 300mm" in reaches.message, reaches.message
    assert _rules(z_length=2000.0)["z:reaches"].passed


def test_a_cable_too_short_at_one_pose_fails_at_that_pose():
    """Spec §10: the side cable's span is longest at a stroke's end: 250mm reaches as built, not at -o pos=-150mm."""
    reaches = _rules(side_length=250.0)["side:reaches"]
    assert not reaches.passed and "side is too short at -o pos=-150mm: 261.2mm needed" in reaches.message, \
        reaches.message


def test_a_chain_cable_with_no_fixed_length_is_cut_to_it(rules):
    assert "cut to length (its length line): no fixed length to reach" in rules["z:reaches"].message


def test_the_cut_length_is_its_terms_rounded_up(rules):
    """Spec §7: L_cut = ceil10(free·1.05 + chain + clamps + ends + loop), each term in the record; the chain section
    is DragChain.length in whole links; the marks are along the cut cable from end a."""
    length = rules["z:length"]
    got = _inputs(length)
    free, chain, cut = got["free"].value, got["chain"].value, got["cut"].value
    exact = free * 1.05 + chain + 10 + 11
    assert cut == 10 * math.ceil(exact / 10 - 1e-9) and cut - exact < 10 and got["band"].value == 51
    assert f"z: cut {cut:g}mm +51/−0 (A-620): free {free:.1f}mm (one length: no listed motion moves its ends " \
        f"apart; ×1.05, typical) + chain {chain:g}mm (" in length.message, length.message
    assert "links; ±13mm off its neutral line) + JST_XH 10 (typical) + FERRULE_05 11 (sourced)" in length.message
    assert got["marks"] == f"chain.moving {10 + 150 * 1.05:g}mm; chain.fixed {10 + 150 * 1.05 + chain:g}mm"
    assert got["terminal a"] == "JST_XH" and got["terminal b"] == "FERRULE_05" and got["g_per_m"] == 68
    assert got["weight"].value == pytest.approx(68 * cut / 1000)


def test_a_span_across_the_slide_is_sampled_with_its_worst_and_shortest_poses(rules):
    """Spec §4, §7: the side cable's span changes with the slide: its worst at a stroke end (the base's port is 50mm
    along +x), named as -o pos=..., its 0.5mm bound included; the slack line names the excess at the shortest."""
    length, slack = rules["side:length"], rules["side:slack"]
    got = _inputs(length)
    assert got["worst"] == "-o pos=-150mm" and got["shortest"].startswith("-o pos=") and got["bound"].value == 0.5
    assert "at -o pos=-150mm (sampled at 1mm, its 0.5mm bound included; ×1.05, typical)" in length.message
    assert slack.passed and "its span 0 (carriage.k to base.k): " in slack.message and "at its shortest (-o pos=" in \
        slack.message and "a loop or a clip takes it up (drawn taut)" in slack.message, slack.message
    assert "no free span changes length" in rules["z:slack"].message


def test_the_motors_current_reaches_the_chain_cable_through_the_junction():
    """Decision 20: the 23HS22's 2.8A on the lead and, through the junction, on the chain cable. W3: every link it
    passes, the conductor first (CF10's 10A at 30°C, 8.7A at 40°C), the junction a JST_VH (XH does not hold a 0.5mm²
    core)."""
    rules = _rules(carriage_kind=type("Carriage", (Carriage,), {"junction": JST_VH}))
    current = rules["z:current"]
    assert current.passed and current.warns is None and "2.8A (motor's winding): CF10_4X05C rated 8.7A at 40°C" in \
        current.message and "JST_VH rated 7A" in current.message and \
        "FERRULE_05: no rating published, not checked" in current.message, current.message
    assert "2.8A (motor's winding)" in rules["lead:current"].message


def test_a_terminal_under_its_current_warns():
    """Spec §6: "2.8A on JST_PH, rated 2A (JST)", naming one rated for it. The lead's AWG 22 core (0.326mm², its
    drawing, 2026-10-27; unpublished before, its fit not read) is not held by a PH (AWG 30 to 24): cable-fit, naming
    JST_XH, and its 2A named too; so is the chain cable's 0.5mm² core, naming JST_VH."""
    xh_less = type("Carriage", (Carriage,), {"junction": JST_PH})
    rules = _rules(carriage_kind=xh_less)
    current = rules["lead:current"]
    assert not current.passed and current.code == "cable-fit" and "on JST_PH, rated 2A (JST" in current.message and \
        "crimp JST_XH" in current.message, current.message
    current = rules["z:current"]
    assert not current.passed and current.code == "cable-fit" and "JST_PH at carriage.j holds" in current.message \
        and "crimp JST_VH" in current.message, current.message


def test_a_cables_current_is_its_own_when_given():
    """W1 fixes (task 6 review Important 1, Decision 20): "its current=, else the largest winding": a driver set to
    1.5A passes JST_PH's 2A on z; the lead, given none, still carries the motor's 2.8A through the junction. W3: z's
    0.5mm² core is not held by the PH (cable-fit); its rating reads 1.5A all the same."""
    xh_less = type("Carriage", (Carriage,), {"junction": JST_PH})
    rules = _rules(carriage_kind=xh_less, z_current=1.5)
    current = rules["z:current"]
    assert current.code == "cable-fit" and current.message.startswith("1.5A (z's current=): ") and \
        "on JST_PH" not in current.message, current.message  # under its 2A: no cable-current
    assert "rating 2A; amps 1.5A" in _inputs(current)["terminal: JST_PH"], _inputs(current)
    assert rules["lead:current"].code == "cable-fit" and "2.8A (motor's winding)" in rules["lead:current"].message


def test_a_cable_given_its_length_is_weighed_and_measured_at_it():
    """W1 fixes (task 6 review Important 2, Decision 32): a cable given length= comes in that length: its weight and
    resistance are its 2000mm (68g/m: 136g; 0.156Ω), not a cut it never has, and its marks carry no slack."""
    rules = _rules(z_length=2000.0)
    got = _inputs(rules["z:length"])
    assert got["weight"].value == pytest.approx(136) and got["slack"] == ""
    assert "0.156Ω out and back over 2000mm of 0.5mm²" in rules["z:resistance"].message, rules["z:resistance"].message
    assert got["marks"] == f"chain.moving 160mm; chain.fixed {160 + got['chain'].value:g}mm"


def test_a_cable_given_too_short_a_length_names_the_length_to_give():
    """W1 fixes (task 6 minor 2): the fix for a length= cable is the length to give, its loop counted."""
    reaches = _rules(z_length=600.0)["z:reaches"]  # 682.4mm needed
    assert not reaches.passed and "give length= at least 690mm, or leave length= out to cut it to its length line" \
        in reaches.message, reaches.message


def test_resistance_is_a_share_of_the_winding(rules):
    """Spec §6: IEC 60228's 39.0Ω/km at 0.5mm², out and back over the cut, against the 23HS22's 0.9Ω."""
    cut = _inputs(rules["z:length"])["cut"].value
    ohm = 2 * cut / 1e6 * 39.0
    resistance = rules["z:resistance"]
    assert f"{ohm:.3g}Ω out and back over {cut:g}mm of 0.5mm²" in resistance.message and \
        f"{100 * ohm / 0.9:.0f}% of motor's 0.9Ω winding" in resistance.message, resistance.message
    # the lead's AWG 22 (0.326mm², its drawing) is not an IEC 60228 size: its resistance is not read
    assert "0.325534mm²: aicad has IEC 60228 class 5" in rules["lead:resistance"].message and \
        rules["lead:resistance"].message.endswith("only: not checked"), rules["lead:resistance"].message


def test_life_at_the_k_used(rules):
    """igus: 5 million double strokes at 5·d; the chain bends CF10_4X05C at 48/7 = 6.86·d."""
    assert "CF10_4X05C bends at 6.86·d in chain (R48): 5 million double strokes guaranteed" in rules["z:life"].message
    assert "CF9_4X05 bends at 5·d on its span 0" in rules["side:life"].message
    assert "flexes nowhere" in rules["lead:life"].message


def test_both_brackets_clamp_by_default(rules):
    strain = rules["z:strain"]
    assert strain.passed and strain.warns is None and "chain.fixed at its bracket's own clamp; chain.moving at its " \
        "bracket's own clamp" in strain.message, strain.message
    assert "rides no chain" in rules["side:strain"].message


def test_an_external_clamp_is_a_stop_and_a_term():
    """Decision 24: the clamp port is passed just outside its bracket; its span is the cut's bracket-to-clamp term
    (no slack), within 30·d; the marks put the fixed end's at the clamp."""
    rules = _rules(clamps=("clamp", "bracket"))
    strain, got = rules["z:strain"], _inputs(rules["z:length"])
    assert strain.passed and "chain.fixed at base.clamp, 40mm from the bracket (within 30·d, 210mm)" in \
        strain.message, strain.message
    assert got["clamps"].value == pytest.approx(40) and "+ clamps 40mm (bracket to clamp)" in rules["z:length"].message
    assert got["marks"].endswith(f"base.clamp {10 + 150 * 1.05 + got['chain'].value + 40:g}mm"), got["marks"]


def test_a_clamp_at_31d_warns():
    """Spec §10: an external clamp at 31·d (217mm for 7mm) warns."""
    far = type("Base", (Base,), {"clamp_x": -217.0, "t_x": -400.0})
    strain = _rules(clamps=("clamp", "bracket"), base_kind=far)["z:strain"]
    assert strain.warns == "cable-clamp" and "chain.fixed's clamp base.clamp is 217mm from the bracket, over 30·d " \
        "(210mm" in strain.message, strain.message


def test_removed_clamps():
    """igus: 'at least the moving end': its clamp removed fails; the fixed end's warns."""
    moving = _rules(clamps=("bracket", None))["z:strain"]
    assert not moving.passed and "chain's moving end has no strain relief" in moving.message, moving.message
    fixed = _rules(clamps=(None, "bracket"))["z:strain"]
    assert fixed.warns == "cable-clamp" and "chain's fixed end has no strain relief" in fixed.message
