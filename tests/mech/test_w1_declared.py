"""What a cable is declared with (W1 spec §1, §3, Decision 38), from the review's findings. A cable and a terminal of
your own through `cables_ok`: their plain values are labelled given, so every rule reads them, and each line passes
or fails on its numbers, never "the kernel failed to measure". The rig is `test_w1_cable_rules`'s (a 23HS22's stock
lead to a junction on the carriage, a chain cable through an IGUS_08_30_R48 to a ferrule on the base, a side cable
the slide moves apart), one part of it swapped for your own. And what `Cable(...)` refuses in aicad's words: a stock
lead of your own through a chain, a chain's own bracket port as an end or a clip."""
import pytest

from aicad import Assembly, build, mm
from aicad.core.units import mm2
from aicad.parts import Cable, CableSpec, Terminal
from aicad.kits.cnc import DragChain

from tests.mech.test_w1_cable_rules import Carriage, _inputs, _lead_need, _rules
from tests.mech.test_w1_depth import Block

KERNEL_FAILED = "the kernel failed to measure"


def _clean(rules: dict) -> None:
    """No line of any cable is a kernel failure (a stray AttributeError read off a plain value)."""
    failed = {name: c.message for name, c in rules.items() if KERNEL_FAILED in c.message}
    assert not failed, failed


def test_a_lead_of_your_own_is_read_as_given():
    """A stock length and od of your own (the plotter's SG90 lead: stated, no maker's): reaches and length read them,
    their source your text."""
    sg90 = CableSpec("SG90_LEAD", od=4 * mm, cores=3, flex_rated=False, stock=150 * mm, source="stated: a typical lead")
    rules = _rules(lead_spec=sg90)
    _clean(rules)
    reaches = rules["lead:reaches"]
    assert not reaches.passed and "SG90_LEAD's 150mm (no tolerance published: none taken off; stated: a typical lead)" \
        in reaches.message, reaches.message
    assert rules["lead:length"].message.startswith("lead: not cut (a stock lead of 150mm"), rules["lead:length"].message
    assert _inputs(rules["lead:length"])["given"].value == 150


def test_a_lead_of_your_own_long_enough_reaches_on_its_numbers():
    """The same lead at 300mm and 15mm tolerance reaches: its need (the path and the junction's 10mm) of 285mm."""
    own = CableSpec("MY_LEAD", od=4 * mm, cores=4, flex_rated=False, stock=300 * mm, tolerance=15 * mm,
                    source="its drawing")
    rules = _rules(lead_spec=own)
    _clean(rules)
    reaches = rules["lead:reaches"]
    need = _lead_need(100)
    assert reaches.passed and f"{round(need, 1):g}mm needed of MY_LEAD's 300mm less its 15mm tolerance (its drawing)" \
        in reaches.message and f"{round(285 - need, 1):g}mm over" in reaches.message, reaches.message  # W2: 158mm


def test_a_chain_cable_of_your_own_is_cut_on_its_numbers():
    """replies.py's own cable line (od, k, mm2, its datasheet) as the chain cable: the length line names its od's
    source, the resistance line reads its section, and no line fails in the kernel."""
    own = CableSpec(name="MY_CABLE", od=6 * mm, cores=4, k_moving=7.5, k_fixed=4, mm2=0.5 * mm2,
                    source="its datasheet")
    rules = _rules(z_spec=own)
    _clean(rules)
    length = rules["z:length"]
    od = next(i for i in length.inputs if i.name == "od")
    assert length.passed and od.value.value == 6 and (od.provenance, od.source) == ("typical", "its datasheet")
    assert "out and back over" in rules["z:resistance"].message and "of 0.5mm²" in rules["z:resistance"].message


def test_a_stock_lead_of_your_own_through_a_chain_is_refused_in_aicads_words():
    """Task 1 review: a plain stock= raised an AttributeError from the stock-lead refusal itself; it is bad-cable,
    naming the junction and the chain cable."""
    own = CableSpec("MY_LEAD", od=4 * mm, cores=4, flex_rated=False, stock=500 * mm, source="its drawing")

    class Bench(Assembly):
        def build(self):
            self.a = Block()
            self.b = Block().at(200 * mm, 0 * mm, 0 * mm)
            self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm).at(0 * mm, 200 * mm, 0 * mm)
            self.cable = Cable(own, ends=(self.a.lead, self.b.lead), via=[self.chain])

    [error] = [d for d in build(Bench()).diagnostics if d.level == "error"]
    assert error.code == "bad-cable" and "MY_LEAD is not chain-rated (its drawing: a plain lead): end it at a port " \
        "on the carriage before the chain's moving bracket" in error.message, error.message


def test_a_flex_rated_cable_bought_cut_to_length_rides_a_chain():
    """W1 fix batch 4 (final review m3): the chain refusal read stock=, so a chain-rated cable of your own that comes
    cut to a length (its datasheet's k) was refused as "a plain lead"; it rides the chain, its length reached."""
    own = CableSpec("MY_FLEX", od=6 * mm, cores=4, k_moving=7.5, k_fixed=4, stock=2000 * mm, source="its datasheet")

    class Bench(Assembly):
        def build(self):
            self.a = Block()
            self.b = Block().at(200 * mm, 0 * mm, 0 * mm)
            self.chain = DragChain("IGUS_08_20_R48", stroke=300 * mm).at(0 * mm, 200 * mm, 0 * mm)
            self.cable = Cable(own, ends=(self.a.lead, self.b.lead), via=[self.chain])

    assert not [d.message for d in build(Bench()).diagnostics if d.code == "bad-cable"]


def test_a_stock_cable_of_your_own_that_cant_turn_at_its_own_k_fails_turn():
    """Final review m3: "its 10·d is aicad's choice, so this is a warning" was printed for any spec with a stock, a k
    from your own datasheet too. The warning is for a k that is aicad's choice (Kabelschlepp's 10·d, a stock lead's);
    one from your datasheet that can't turn fails, as a cut cable's does, naming its own figure."""
    from tests.mech.test_w1_cable_rules import TurnAllowed

    mine = CableSpec("MY_LEAD", od=4 * mm, cores=4, k_moving=10, k_fixed=10, stock=300 * mm, source="its drawing")
    result = build(type("Own", (TurnAllowed,), {"lead_spec": mine})())
    turn = next(c for c in result.checks if c.name == "cables_ok(lead): turn")
    assert not turn.passed and turn.warns is None and "(k_fixed 10·4mm, its drawing)" in turn.message, turn.message
    assert "aicad's choice" not in turn.message, turn.message
    lead = build(TurnAllowed())  # the 23HS22's stock lead: its 10·d is aicad's, a warning (allowed in the rig)
    turn = next(c for c in lead.checks if c.name == "cables_ok(lead): turn")
    assert turn.passed and turn.warns == "cable-turn" and "its 10·d is aicad's choice" in turn.message, turn.message


def test_an_unrated_cable_with_its_own_k_is_laid_at_it():
    """Final review m3: rated said "laid at 10·d" whatever the k; an unrated cable of your own with a datasheet k is
    laid at that k, named with its source."""
    from tests.mech.test_w1_chain_rules import _rules as chain_rules

    plain = CableSpec("PLAIN75", od=5 * mm, cores=4, k_moving=7.5, k_fixed=4, flex_rated=False,
                      source="its datasheet")
    rated = chain_rules(cables=(plain,))[0]["c0:rated"]
    assert rated.warns == "cable-unrated" and "laid at 7.5·d (its datasheet)" in rated.message, rated.message
    assert "10·d" not in rated.message, rated.message


def test_a_terminal_of_your_own_is_read_as_given():
    """replies.py's own terminal line, rated 2A, as the junction: the lead reaches with its 12mm (labelled given, its
    source your text), the chain cable's cut adds it, and the 23HS22's 2.8A on it warns, naming its rating's
    source; no line fails in the kernel (six failed with "'Quantity' object has no attribute 'typical'")."""
    plug = Terminal(name="MY_PLUG", allowance=12 * mm, rating=2.0, pins=4, source="its datasheet")
    rules = _rules(carriage_kind=type("Carriage", (Carriage,), {"junction": plug}))
    _clean(rules)
    need = _lead_need(100) - 10 + 12  # the path and MY_PLUG's 12mm (the exit takes none)
    assert rules["lead:reaches"].passed and f"{round(need, 1):g}mm needed of LEAD_23HS22's 500mm" in \
        rules["lead:reaches"].message, rules["lead:reaches"].message
    length = rules["z:length"]
    assert "+ MY_PLUG 12 (typical) + FERRULE_05 11 (sourced)" in length.message, length.message
    end_a = next(i for i in length.inputs if i.name == "end a")
    assert end_a.value.value == 12 and (end_a.provenance, end_a.source) == ("typical", "MY_PLUG: its datasheet")
    for name in ("lead:current", "z:current"):
        current = rules[name]
        assert current.warns == "cable-current" and "on MY_PLUG, rated 2A (its datasheet)" in current.message, \
            current.message
    assert "out and back over" in rules["z:resistance"].message


def test_a_terminal_of_your_own_with_no_rating_is_not_checked():
    plug = Terminal(name="MY_END", allowance=0 * mm)
    rules = _rules(carriage_kind=type("Carriage", (Carriage,), {"junction": plug}))
    _clean(rules)
    assert "MY_END: no rating published, not checked" in rules["z:current"].message, rules["z:current"].message


class Stage(Assembly):
    """A chain on a stage that exports its moving bracket's port (as X exports its chain)."""

    def build(self):
        self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm)
        self.port("chain_moving", self.chain.moving)
        self.port("chain", self.chain)


@pytest.mark.parametrize("use, words", [
    ("end", "a cable's end 0 chain.moving is chain's moving bracket: a cable rides a chain with via=[chain]"),
    ("end 1", "a cable's end 1 chain.fixed is chain's fixed bracket: a cable rides a chain with via=[chain]"),
    ("clip", "a cable's clip chain.fixed is chain's fixed bracket: a cable rides a chain with via=[chain]"),
    ("forwarded", "a cable's end 0 stage.chain_moving is stage.chain's moving bracket: a cable rides a chain with "
                  "via=[stage.chain]"),
    # fix batch 2: Task 1 review I2's own case (the sweeps re-review's f3_variants.py (b)), both ends the brackets
    # of the chain it rides: turns read "span 0 (chain.moving to chain.moving)" before
    ("both", "a cable's end 0 chain.moving is chain's moving bracket: a cable rides a chain with via=[chain]"),
])
def test_a_chains_own_bracket_port_is_no_end_or_clip(use, words):
    """Task 1 review: a bracket port as an end or a clip was moved by the chain's Roll, half the travel (75mm off at
    150mm), its span read at the wrong k and cut ~300mm wrong. Refused at the Cable's line, naming via= and a port
    beside the bracket; a port forwarded from the bracket is the bracket's."""
    class Bench(Assembly):
        def build(self):
            self.a = Block()
            self.b = Block().at(200 * mm, 0 * mm, 0 * mm)
            self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm).at(0 * mm, 200 * mm, 0 * mm)
            self.stage = Stage().at(0 * mm, -300 * mm, 0 * mm)
            ends, via = {"end": ((self.chain.moving, self.b.lead), ()),
                         "end 1": ((self.a.lead, self.chain.fixed), ()),
                         "clip": ((self.a.lead, self.b.lead), (self.chain.fixed,)),
                         "forwarded": ((self.stage.chain_moving, self.b.lead), ()),
                         "both": ((self.chain.moving, self.chain.fixed), (self.chain,))}[use]
            self.cable = Cable("CF9_4X05", ends=ends, via=via)

    [error] = [d for d in build(Bench()).diagnostics if d.level == "error"]
    assert error.code == "bad-cable" and words in error.message, error.message
    assert "end it (or clip it) at a port on the part beside the bracket (a junction on the carriage by the moving " \
        "bracket, a terminal on the frame by the fixed one)" in error.message, error.message
