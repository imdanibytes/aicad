"""A cable and a terminal of your own through `cables_ok` (W1 spec §1, Decision 38): their plain values are labelled
given, so every rule reads them, and each line passes or fails on its numbers, never "the kernel failed to measure".
The rig is `test_w1_cable_rules`'s (a 23HS22's stock lead to a junction on the carriage, a chain cable through an
IGUS_08_30_R48 to a ferrule on the base, a side cable the slide moves apart), one part of it swapped for your own."""
import pytest

from aicad import Assembly, build, mm
from aicad.core.units import mm2
from aicad.parts import Cable, CableSpec, DragChain

from tests.mech.test_w1_cable_rules import _inputs, _lead_need, _rules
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
    assert reaches.passed and f"{need:.1f}mm needed of MY_LEAD's 300mm less its 15mm tolerance (its drawing)" in \
        reaches.message and f"{285 - need:.1f}mm over" in reaches.message, reaches.message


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
