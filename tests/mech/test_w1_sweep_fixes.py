"""W1 review fixes in `turns` with cables (soundness review findings 1 to 3; Task 3 review I1).

- A swing's bisection bound is the farthest a point moves: a re-solved cable's turned arc reaches its swung end's
  distance from the axis plus 2R, past the swing's parts (soundness 2, Task 3 I1).
- The bound does not hold across a span's change of shape (Task 3 I1's second half): such an interval is bisected.
- A drag chain is drawn as its open channel but measured and swept as R1's closed envelope (soundness 3): a part
  dipping into its open side, or onto the cables riding it, is met as R1 met it.
"""
from types import SimpleNamespace

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, deg, mm, no_interference
from aicad.kernel.measure import Sample, _jumped, _refine
from aicad.kits import mech
from aicad.parts import Cable, DragChain


class Block(Part):
    process = "none"
    material = "aluminium_6061"
    l: Length = 40 * mm
    w: Length = 40 * mm
    h: Length = 10 * mm

    def build(self):
        self.body = Box(self.l, self.w, self.h)
        self.lead_frame = Datum.frame(at=(0 * mm, self.w / 2, self.h / 2), normal="+y")
        self.port("lead", self.lead_frame)


class Arm(Part):
    """A 5mm arm (a servo horn's size), its tip port pointing out along it."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(5 * mm, 10 * mm, 10 * mm).at(2.5 * mm, 0 * mm, 0 * mm)
        self.pivot_frame = Datum.frame(at=(0 * mm, 0 * mm, 5 * mm), normal="+z")
        self.tip_frame = Datum.frame(at=(5 * mm, 0 * mm, 5 * mm), normal="+x")
        self.port("pivot", self.pivot_frame)
        self.port("tip", self.tip_frame)


def _snag(spec, lo, hi, base_y, pin, steps):
    class Snag(Assembly):
        def build(self):
            self.base = Block().at(0 * mm, base_y * mm, 0 * mm)
            self.arm = Arm().at(0 * mm, 0 * mm, 20 * mm)
            self.swing = mech.Swing(self.arm, about=self.arm.pivot, range=(lo * deg, hi * deg), at=0 * deg)
            self.cable = Cable(spec, ends=(self.arm.tip, self.base.lead))
            x, y, z = pin  # a 0.5mm still pin centred on the cable's neutral line at one angle between two steps
            self.pin = Block(l=0.5 * mm, w=0.5 * mm, h=0.5 * mm).at(x * mm, y * mm, (z - 0.25) * mm)

        def checks(self):
            yield mech.turns(self, self.swing) if steps is None else mech.turns(self, self.swing, steps=steps)

    return Snag()


SNAGS = {  # the Task 3 verifier's: every cables_ok rule passes on both, and the span keeps its shape between steps
    # CF9_4X05, steps=4: the pin sits on the cable at 48.75deg; a 60-step sweep touches at 43deg
    "cf9-4-steps": ("CF9_4X05", -60, 60, -150, (41.88840497923971, 6.485498044573884, 18.32239451725547), 4),
    # CF130UL_4G05 (R48.75), the default 10 steps: on the cable at 52.5deg; an 80-step sweep touches at 48.75deg
    "cf130-default": ("CF130UL_4G05", -90, 60, -250, (69.9529213179494, 14.052436828138191, 17.946185895902385),
                      None),
}


@pytest.mark.parametrize("case", sorted(SNAGS))
def test_a_swing_sweeps_its_cable_against_a_still_part_between_steps(case):
    [turns] = build(_snag(*SNAGS[case])).checks
    assert not turns.passed and "touch or overlap" in turns.message, turns.message


@pytest.mark.parametrize("case", sorted(SNAGS))
def test_the_pin_is_in_the_cable_way(case):
    """The control: swept finely, the same machine fails (the pin is a real clash)."""
    spec, lo, hi, base_y, pin, _ = SNAGS[case]
    [turns] = build(_snag(spec, lo, hi, base_y, pin, 80)).checks
    assert not turns.passed and "touch or overlap" in turns.message, turns.message


def test_a_swing_with_its_cable_clear_passes():
    """The pin moved off the cable's way: the larger bound bisects more, and proves it apart."""
    spec, lo, hi, base_y, (x, y, z), _ = SNAGS["cf130-default"]
    [turns] = build(_snag(spec, lo, hi, base_y, (x, y, z + 40), None)).checks
    assert turns.passed, turns.message


def _jumping(touch=(0.6, 0.62), jump_at=0.61):
    """A fake pair for `_refine`: 60mm apart at both steps of a 100mm stroke but touching over `touch`, and a cable
    whose span changes shape at `jump_at` (`_jumped`'s reading)."""
    decl = SimpleNamespace(clear=SimpleNamespace(value=1e-6), stroke=100.0, ts=(0.0, 1.0))

    def probe(t):
        inside = touch[0] < t < touch[1]
        return (0.0, Sample(f"t {t}", "a", "b", 0.0, (0, 0, 0))) if inside else (60.0, None)

    return decl, probe, (lambda t0, t1: t0 < jump_at < t1)


def test_an_interval_where_a_cable_jumps_is_bisected():
    """Task 3 review I1's second half: the bound does not hold across a change of a span's shape (an arc-line-arc
    becoming its chord, Decision 33's jump), so two readings that sum past it prove nothing there."""
    decl, probe, jump = _jumping()
    assert _refine(decl, probe, [60.0, 60.0], [False, False], True, True) is None  # the bound alone: proved apart
    k, sample = _refine(decl, probe, [60.0, 60.0], [False, False], True, True, jump)
    assert k == 0 and sample.label.startswith("t 0.60")


def test_a_cable_jumps_where_a_span_breaks_or_its_length_outruns_the_bound():
    assert not _jumped([(False, 200.0)], [(False, 205.0)], 10.0)
    assert _jumped([(False, 200.0)], [(True, 150.0)], 100.0)  # it can't turn at one of them: drawn as its chord
    assert _jumped([(False, 200.0)], [(False, 230.0)], 10.0)  # the shortest word changed


CHAIN_TOP = 20.0 + 2 * 38.0 + 19.3  # an IGUS_08_20_R38 on a 20mm tray: its upper run's top, 115.3


class Tray(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(700 * mm, 200 * mm, 20 * mm)


class Plate(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 10 * mm)


class Bar(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(20 * mm, 10 * mm, 20 * mm)  # 10mm across the chain's 20mm inside


class Dipped(Assembly):
    """Soundness review 3 (r3a): a bar dipping `dip` into the open top of a chain's upper run, between its side
    plates, at x = `bar_x`; R1's envelope met it over the stroke."""

    dip: Length = 3 * mm
    bar_x: Length = 60 * mm

    def build(self):
        self.base = Tray()
        self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm, tray=self.base).at(0 * mm, 0 * mm, 20 * mm)
        self.carriage = Plate().at(0 * mm, 0 * mm, 200 * mm)
        self.bar = Bar().at(self.bar_x, 0 * mm, CHAIN_TOP * mm - self.dip)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                chains=[self.chain])

    def checks(self):
        yield mech.turns(self, self.slide)
        yield no_interference(self.chain, self.bar)


def test_a_part_dipping_into_a_chains_open_side_is_met_as_r1_met_it():
    turns, overlap = build(Dipped()).checks
    assert not turns.passed and "chain and dipped.bar touch or overlap" in turns.message, turns.message
    assert float(turns.message.split("carriage at ", 1)[1].split("mm", 1)[0]) == pytest.approx(-133.887, abs=0.01)
    assert not overlap.passed and "overlap by" in overlap.message, overlap.message  # as built, where the run is


def test_a_part_over_the_chain_clear_of_its_envelope_passes():
    turns, overlap = build(Dipped(dip=-1 * mm)).checks
    assert turns.passed and overlap.passed, (turns.message, overlap.message)


def test_a_part_dipping_onto_a_chains_cable_is_met():
    """r3b: a cable rides the chain (its in-chain section is not swept), a bar dipping 8mm onto it over the upper
    run's travel: the chain's envelope, which holds its cables, meets it."""
    from tests.mech.test_w1_cable_turns import Bench

    class Loaded(Bench):
        def build(self):
            super().build()
            self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 100 * mm), at=0 * mm,
                                    chains=[self.chain])
            self.bar = Bar().at(120 * mm, 0 * mm, (CHAIN_TOP - 8) * mm)

    [turns] = build(Loaded()).checks
    assert not turns.passed and "loaded.chain and loaded.bar touch or overlap" in turns.message, turns.message
