"""W1 review fixes in `turns` with cables (soundness review findings 1 to 3; Task 3 review I1).

- A swing's bisection bound is the farthest a point moves: a re-solved cable's turned arc reaches its swung end's
  distance from the axis plus 2R, past the swing's parts (soundness 2, Task 3 I1).
- The bound does not hold across a span's change of shape (Task 3 I1's second half): such an interval is bisected.
- A drag chain is drawn as its open channel but measured and swept as R1's closed envelope (soundness 3): a part
  dipping into its open side, or onto the cables riding it, is met as R1 met it.
"""
import math
from types import SimpleNamespace

import numpy as np
import pytest

from aicad import Assembly, Box, Datum, Length, Part, SignedLength, build, deg, mm, no_interference
from aicad.kits import mech
from aicad.kits.wiring import Cable
from aicad.kits.cnc import DragChain
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep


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
            yield mech.turns_ok(self, self.swing) if steps is None else mech.turns_ok(self, self.swing, steps=steps)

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
    whose pieces change at `jump_at` (its motion read across it as large as can be: inf)."""
    from aicad.kernel.measure import Sample

    decl = SimpleNamespace(clear=SimpleNamespace(value=1e-6), stroke=100.0, ts=(0.0, 1.0))

    def probe(t):
        inside = touch[0] < t < touch[1]
        return (0.0, Sample(f"t {t}", "a", "b", 0.0, (0, 0, 0))) if inside else (60.0, None)

    return decl, probe, (lambda t0, t1: math.inf if t0 < jump_at < t1 else 0.0)


def test_an_interval_where_a_cable_jumps_is_bisected():
    """Task 3 review I1's second half: the bound does not hold across a change of a span's shape (an arc-line-arc
    becoming its chord, Decision 33's jump), so two readings that sum past it prove nothing there."""
    from aicad.kernel.measure import _refine

    decl, probe, motion = _jumping()
    assert _refine(decl, probe, [60.0, 60.0], [False, False], True, True) is None  # the bound alone: proved apart
    k, sample = _refine(decl, probe, [60.0, 60.0], [False, False], True, True, motion)
    assert k == 0 and sample.label.startswith("t 0.60")


def test_a_cable_moving_faster_than_its_share_widens_the_bound():
    """A 3D span's near half turn swings its arc's plane faster than its ends move (a 178deg arc: 2.9 times a swing's
    (r + 2R)·Δφ): the measured motion is the bound's when larger."""
    from aicad.kernel.measure import _refine

    decl, probe, _ = _jumping(touch=(0.3, 0.32), jump_at=2.0)
    assert _refine(decl, probe, [60.0, 60.0], [False, False], True, True, lambda t0, t1: 0.0) is None
    k, sample = _refine(decl, probe, [60.0, 60.0], [False, False], True, True, lambda t0, t1: 3000.0 * (t1 - t0))
    assert k == 0 and sample.label.startswith("t 0.3")


def test_a_cables_motion_is_its_points_matched_across_a_change_of_pieces():
    """Each point's displacement. A cable's readings name its spans (their indices), the same at every pose: a span
    that can't turn is its chord, its points matched by their fractions of it, so a change of its shape reads as its
    points' jump, large and finite (fix batch 2: the "no bound" path it had was never reached). Two readings of
    different spans are no cable's: refused."""
    from aicad.kernel.measure import _line_moved, _span_points
    from aicad.kits.wiring.path import PathLine, Way, span

    one = (np.array([[0.0, 0, 0], [10.0, 0, 0]]),)
    assert [list(m) for m in _line_moved(((0,), (2,), one), ((0,), (2,), (one[0] + [0, 3, 4],)))] == [[5.0, 5.0]]
    a, b = Way((0.0, 0.0, 0.0), (1.0, 0.0, 0.0)), Way((100.0, 60.0, 0.0), (1.0, 0.0, 0.0))

    def read(pieces):
        return (0,), (33,), [_span_points(SimpleNamespace(pieces=pieces, way_a=a), 33)]

    [jump] = _line_moved(read(span(a, b, 30.0).pieces), read((PathLine(a.point, b.point),)))
    assert jump[0] == pytest.approx(0, abs=1e-9) and jump[-1] == pytest.approx(0, abs=1e-9), jump  # its ends
    assert 3 < jump.max() < 100, jump  # an S across 60mm and its chord
    with pytest.raises(ValueError):
        _line_moved(((0,), (2,), one), ((1,), (2,), one))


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

    dip: SignedLength = 3 * mm
    bar_x: Length = 60 * mm

    def build(self):
        self.base = Tray()
        self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm, tray=self.base).at(0 * mm, 0 * mm, 20 * mm)
        self.carriage = Plate().at(0 * mm, 0 * mm, 200 * mm)
        self.bar = Bar().at(self.bar_x, 0 * mm, CHAIN_TOP * mm - self.dip)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                chains=[self.chain])

    def checks(self):
        yield mech.turns_ok(self, self.slide)
        yield no_interference(self.chain, self.bar)


def test_a_part_dipping_into_a_chains_open_side_is_met_as_r1_met_it():
    [turns] = build(Dipped(), only="turns").checks  # named: in a whole run its sweep waits for the overlap to go
    [overlap] = build(Dipped(), only="no_interference").checks
    assert not turns.passed and "chain and dipped.bar touch or overlap" in turns.message, turns.message
    assert float(turns.message.split("carriage at ", 1)[1].split("mm", 1)[0]) == pytest.approx(-133.887, abs=0.01)
    assert not overlap.passed and "overlap by" in overlap.message, overlap.message  # as built, where the run is


def test_a_part_over_the_chain_clear_of_its_envelope_passes():
    turns, overlap = build(Dipped(dip=-1 * mm)).checks
    assert turns.passed and overlap.passed, (turns.message, overlap.message)


class Axis(Assembly):
    """A sub-assembly holding a chain (the sweeps re-review's `sub_chain.py`)."""

    def build(self):
        self.base = Tray()
        self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm, tray=self.base).at(0 * mm, 0 * mm, 20 * mm)
        self.carriage = Plate().at(0 * mm, 0 * mm, 200 * mm)
        self.port("chain", self.chain)


class Held(Assembly):
    dip: SignedLength = 3 * mm

    def build(self):
        self.axis = Axis()
        self.bar = Bar().at(60 * mm, 0 * mm, CHAIN_TOP * mm - self.dip)

    def checks(self):
        yield no_interference(self.axis, self.bar)


@pytest.mark.parametrize("dip, met", [(3, True), (-1, False)])
def test_a_sub_assembly_holding_a_chain_is_measured_with_its_envelope(dip, met):
    """Fix batch 2 (sweeps re-review minor 6): an assembly measured whole read its chain's open channel, so a bar 3mm
    into the chain's top passed `no_interference(self.axis, self.bar)` where `no_interference(chain, bar)` failed."""
    [check] = build(Held(dip=dip * mm)).checks
    assert check.passed is not met, check.message


def test_a_part_dipping_onto_a_chains_cable_is_met():
    """r3b: a cable rides the chain (its in-chain section is not swept), a bar dipping 8mm onto it over the upper
    run's travel: the chain's envelope, which holds its cables, meets it."""
    from tests.mech.test_cable_turns import Bench

    class Loaded(Bench):
        def build(self):
            super().build()
            self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 100 * mm), at=0 * mm,
                                    chains=[self.chain])
            self.bar = Bar().at(120 * mm, 0 * mm, (CHAIN_TOP - 8) * mm)

    [turns] = build(Loaded()).checks
    assert not turns.passed and "loaded.chain and loaded.bar touch or overlap" in turns.message, turns.message


C0 = (-180.0, -220.0, -150.0)
POST = (-139.016, -176.861, -125.458)  # on the cable's centre line at x = y = 37.5mm, 35mm from every line


class FrameEnd(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 20 * mm).at(15 * mm, 0 * mm, 0 * mm)
        self.out_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-x")
        self.port("out", self.out_frame)


class Head(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.in_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")  # the cable comes down into it
        self.port("end", self.in_frame)


class Cube(Part):
    process = "none"
    material = "aluminium_6061"
    size: Length = 1 * mm

    def build(self):
        self.body = Box(self.size, self.size, self.size)


class Plotter(Assembly):
    """Soundness review 1 (r1): a cable from a fixed port to a head that X and Y both move (no chain), each ±75mm,
    and a post the cable meets only at poses near x = y = 37.5mm, between every line of G2b's grid."""

    size: Length = 1 * mm
    lift: Length = 0 * mm  # the post raised off the cable's way

    def build(self):
        self.frame = FrameEnd()
        self.gantry = Cube(size=10 * mm).at(400 * mm, 400 * mm, 400 * mm)
        self.head = Head().at(*(c * mm for c in C0))
        self.post = Cube(size=self.size).at(POST[0] * mm, POST[1] * mm, POST[2] * mm - self.size / 2 + self.lift)
        self.y = mech.Slide(self.gantry, along="+y", range=(-75 * mm, 75 * mm), at=0 * mm, carried=[self.head])
        self.x = mech.Slide(self.head, along="+x", range=(-75 * mm, 75 * mm), at=0 * mm)
        self.cable = Cable("CF130UL_4G05", ends=(self.frame.out, self.head.end))

    def checks(self):
        yield mech.turns_ok(self, [self.x, self.y])


@pytest.mark.parametrize("size", [1, 20])
def test_a_cable_two_slides_bend_is_swept_over_the_whole_box(size):
    """The verifier's: a 1mm post (4 poses of a 2.5mm grid touch) and a 20mm block (192 of 3721), none on a line."""
    [turns] = build(Plotter(size=size * mm)).checks
    assert not turns.passed and "plotter.cable and plotter.post touch or overlap" in turns.message, turns.message
    x, y = (float(turns.message.split(f"{w} at ", 1)[1].split("mm", 1)[0]) for w in ("head", "gantry"))
    assert 0 < x < 75 and 0 < y < 75, turns.message  # inside the box, off its lines


def test_a_cable_two_slides_bend_clear_of_a_post_passes():
    [turns] = build(Plotter(lift=-40 * mm)).checks  # 13.5mm from the cable at its nearest (a 5mm pose grid)
    assert turns.passed and "proved apart over the whole box" in turns.message, turns.message


class Bracket(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 30 * mm, 30 * mm)


class OnTheHead(Assembly):
    """Fix batch 2 (the sweeps re-review's new defect 1): r1's plotter with a bracket on the head beside the cable's
    exit, its near face `gap` from the cable where it leaves the head's port, carried by every slide that carries the
    head (X and Y; `lift`: a Z stage on the head too, 0 to 80mm). It moves with the cable's moving end, so the cable
    barely moves past it: proved by the cable's motion relative to it, not by both motions summed."""

    gap: Length = 1.5 * mm
    lift = False
    at = (0.0, 0.0, 0.0)  # mm: where the bracket sits off its place beside the exit, as built

    def build(self):
        r = 3.25  # CF130UL_4G05's radius
        self.frame = FrameEnd()
        self.gantry = Cube(size=10 * mm).at(400 * mm, 400 * mm, 400 * mm)
        self.head = Head().at(*(c * mm for c in C0))
        face = C0[0] - r - self.gap.value
        self.bracket = Bracket().at((face - 5 + self.at[0]) * mm, (C0[1] + self.at[1]) * mm,
                                    (C0[2] + 15.5 + self.at[2]) * mm)
        if self.lift:
            self.zc = Cube(size=10 * mm).at(-400 * mm, 400 * mm, 400 * mm)
            self.y = mech.Slide(self.gantry, along="+y", range=(-75 * mm, 75 * mm), at=0 * mm,
                                carried=[self.zc, self.head, self.bracket])
            self.x = mech.Slide(self.zc, along="+x", range=(-75 * mm, 75 * mm), at=0 * mm,
                                carried=[self.head, self.bracket])
            self.z = mech.Slide(self.head, along="+z", range=(0 * mm, 80 * mm), at=0 * mm, carried=[self.bracket])
        else:
            self.y = mech.Slide(self.gantry, along="+y", range=(-75 * mm, 75 * mm), at=0 * mm,
                                carried=[self.head, self.bracket])
            self.x = mech.Slide(self.head, along="+x", range=(-75 * mm, 75 * mm), at=0 * mm, carried=[self.bracket])
        self.cable = Cable("CF130UL_4G05", ends=(self.frame.out, self.head.end))

    def checks(self):
        yield mech.turns_ok(self, [self.x, self.y, self.z] if self.lift else [self.x, self.y])


def _cells(message: str) -> int:
    return int(message.split("over the whole box in ", 1)[1].split(" cell", 1)[0])


# on the cable's centre line at x = y = 37.5mm, 35% and 65% of its length from the frame, less the head's shift there:
# a 1mm cube carried with the head meets the cable at 35 and 207 poses of a 2.5mm grid of the box, none on a line.
# W1 fix batch 4 (fix 2 re-review minor 3): 45% pins the half-shift mutant (half the head's shift taken off the
# cable's motion past the post, `_strung_box`), which passed 35% and 65% and was caught only by a budget failure; at
# 45% it passes the box. Near the head's end (0.8 to 0.97, the re-review's guess) the mutant met all 15 islands found
# W2 (spec §6): recomputed at the cable's k·d + d/2 (R52, 48.75 before): the same fractions of its length at x = y = 37.5mm,
# but 62% for 65%: at R52 a post at 64% or more first meets the cable on the gantry's line (y 0) or past it
CARRIED = {35: (-104.592, -95.52, -38.0), 45: (-117.908, -117.501, -52.396), 62: (-140.545, -154.869, -76.87)}


class CarriedPost(Plotter):
    """The soundness-1 rig with its post carried by both slides, as the head is, at `where` as built (fix batch 2:
    the cable's motion past it, the relative bound, still meets it inside the box)."""

    where = CARRIED[35]

    def build(self):
        self.frame = FrameEnd()
        self.gantry = Cube(size=10 * mm).at(400 * mm, 400 * mm, 400 * mm)
        self.head = Head().at(*(c * mm for c in C0))
        self.post = Cube(size=1 * mm).at(self.where[0] * mm, self.where[1] * mm, (self.where[2] - 0.5) * mm)
        self.cable = Cable("CF130UL_4G05", ends=(self.frame.out, self.head.end))
        self.y = mech.Slide(self.gantry, along="+y", range=(-75 * mm, 75 * mm), at=0 * mm,
                            carried=[self.head, self.post])
        self.x = mech.Slide(self.head, along="+x", range=(-75 * mm, 75 * mm), at=0 * mm, carried=[self.post])


@pytest.mark.parametrize("along", sorted(CARRIED))
def test_a_part_the_head_carries_into_the_cable_inside_the_box_is_met(along):
    """35% pins the relative bound: with the cable's motion past the post taken at a fifth of what it reads, the
    box passed."""
    [turns] = build(type("CarriedPost", (CarriedPost,), {"where": CARRIED[along]})()).checks
    assert not turns.passed and "carried_post.post and carried_post.cable touch or overlap" in turns.message, \
        turns.message
    # W1 fix batch 4 (the after-probe's smaller frictions): the box's failure names the cable's fix too
    assert "; carried_post.cable is a cable: add a clip (a port in via=) to route its span 0 (frame.out to head.end) " \
        "round carried_post.post" in turns.message, turns.message
    x, y = (float(turns.message.split(f"{w} at ", 1)[1].split("mm", 1)[0]) for w in ("head", "gantry"))
    assert 0 < x < 75 and 0 < y < 75, turns.message  # inside the box, off its lines


@pytest.mark.parametrize("lift", [False, True])
def test_a_part_on_the_head_beside_the_cables_exit_is_proved_apart(lift):
    """The re-review's probes (`neighbour.py`, `neighbour3.py`): 1.78mm apart at the nearest of a 5mm pose grid,
    with X and Y; the old bound (the cable's whole motion plus the bracket's) failed both on the budget after 84s
    and 141s. Proved here in a few hundred cells."""
    [turns] = build(type("Lifted", (OnTheHead,), {"lift": True})() if lift else OnTheHead()).checks
    assert turns.passed and "proved apart over the whole box" in turns.message, turns.message
    assert _cells(turns.message) < 2000, turns.message
    # W1 fix batch 4 (fix 2 re-review minor 4): its counts say what they count
    assert "cells (counted by centre: a middle third shares its parent's; " in turns.message and \
        " solves, a pose dropped from the cache and asked again counted again:" in turns.message, turns.message
    assert "across a jump" not in turns.message  # every span turns over the box: no jump to blame (minor 3)


class OnARail(Assembly):
    """Fix batch 2 (sweeps re-review minor 7): r1's cable on a carriage that slides along a rail (`a` moves both its
    ends: the cable whole), its head moved across by `y` (which bends it), and a 4mm block at `where` on a carriage
    running the other way along the same line (`b`): two slides along one line and a cable a third bends, the box
    branch of `_grouped_sweep`. At (-43.5, -95.84, -62.31) the block sits on the cable's centre line at y = 30mm,
    a + b = 60mm."""

    where = (100.0, -110.0, 60.0)

    def build(self):
        self.frame = FrameEnd()
        self.head = Head().at(*(c * mm for c in C0))
        self.other = Cube(size=4 * mm).at(*(c * mm for c in self.where))
        self.a = mech.Slide(self.frame, along="+x", range=(-50 * mm, 50 * mm), at=0 * mm, carried=[self.head])
        self.y = mech.Slide(self.head, along="+y", range=(0 * mm, 60 * mm), at=0 * mm)
        self.b = mech.Slide(self.other, along="-x", range=(0 * mm, 150 * mm), at=0 * mm)
        self.cable = Cable("CF130UL_4G05", ends=(self.frame.out, self.head.end))

    def checks(self):
        yield mech.turns_ok(self, [self.a, self.b, self.y])


@pytest.mark.parametrize("where, met", [((100.0, -110.0, 60.0), False), ((-43.5, -95.84, -62.31), True)])
def test_a_cable_a_square_slide_bends_beside_slides_along_one_line_is_proved_over_the_box(where, met):
    [turns] = build(type("OnARail", (OnARail,), {"where": where})()).checks
    assert "frame and other slide along one line" in turns.message or met, turns.message
    if not met:
        assert turns.passed and "1 pair with a cable these slides bend proved apart over the whole box" in \
            turns.message, turns.message
        return
    assert not turns.passed and "on_a_rail.other and on_a_rail.cable touch or overlap" in turns.message, \
        turns.message
    assert float(turns.message.split("head at ", 1)[1].split("mm", 1)[0]) == pytest.approx(30, abs=6), turns.message


def test_a_belt_whose_idler_a_swing_moves_is_re_solved():
    """Soundness review minor 8 / Task 3 review minor 7: since W1 a swing re-solves a belt it moves a wrap or a clamp
    of (a swing-arm tensioner), as a stroke does; before, it swept the band as built and read its idler touching it."""
    from tests.mech.test_belt_motion import Axis, FarPost

    class Pivot(Part):
        process = "none"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(6 * mm, 6 * mm, 4 * mm).at(300 * mm, 30 * mm, -10 * mm)
            self.f = Datum.frame(at=(300 * mm, 30 * mm, -8 * mm), normal="+z")
            self.port("axis", self.f)

    class Swung(Axis):
        post = FarPost

        def build(self):
            super().build()
            self.pivot = Pivot()
            self.arm = mech.Swing(self.idler, about=self.pivot.axis, range=(0 * deg, 3 * deg))

        def checks(self):
            yield mech.turns_ok(self, self.arm)

    [turns] = build(Swung()).checks
    assert turns.passed and "re-solved at every step" in turns.message, turns.message


class Down(Part):
    """A port leaving -z, its block behind it."""

    process = "none"
    material = "aluminium_6061"
    n, behind = "-z", (0, 0, 8)

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm).at(*(v * mm for v in self.behind))
        self.end_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal=self.n)
        self.port("end", self.end_frame)


class Along(Down):
    n, behind = "+y", (0, -8, 0)


class Cramped(Assembly):
    """A head 90mm from the cable's fixed end: over half of its ±60mm box the span can't turn (drawn as its chord),
    a jump of its shape across the box that no motion bound crosses; a 4mm post far from it."""

    def build(self):
        self.frame = Down()
        self.gantry = Cube(size=10 * mm).at(900 * mm, 900 * mm, 900 * mm)
        self.head = Along().at(24 * mm, 31 * mm, 83 * mm)
        self.post = Cube(size=4 * mm).at(35.15 * mm, 160 * mm, 63.88 * mm)
        self.y = mech.Slide(self.gantry, along="+y", range=(-60 * mm, 60 * mm), at=0 * mm, carried=[self.head])
        self.x = mech.Slide(self.head, along="+x", range=(-60 * mm, 60 * mm), at=0 * mm)
        self.cable = Cable("CF130UL_4G05", ends=(self.frame.end, self.head.end))

    def checks(self):
        yield mech.turns_ok(self, [self.x, self.y])


def test_a_box_across_a_jump_of_the_cables_shape_is_proved_where_it_is_far():
    """A cell the jump crosses is proved by the boxes' distances of the shapes read at its lattice, each pose near one
    of them on its side (a first cut, cutting every such cell down to its floor, read 696 poses in 52s here)."""
    [turns] = build(Cramped()).checks
    assert turns.passed and "proved apart over the whole box" in turns.message, turns.message


def test_a_touch_that_does_not_count_drops_no_later_pair(monkeypatch):
    """#185: a pair read at 0mm that is no clearance (at or under `clear`) was taken as the least so far, and every
    pair still to read was dropped as farther than it."""
    from aicad.kernel.measure import sweep
    from aicad.kernel.measure.sweep_steps import Sample

    touch, far = (Sample("", a, b, d, (0, 0, 0)) for a, b, d in (("p1", "p2", 0.0), ("p3", "p4", 2.5)))
    later = [sweep._Later(a=s.a, b=s.b, bound=bound, whole=lambda: None, read=lambda s=s: s)
             for s, bound in ((touch, 0.0), (far, 2.0))]
    monkeypatch.setattr(sweep, "_resting", lambda *a: None)
    per_step, meshed = [later], []
    sweep._settle(None, per_step, clear=0.5, meshed=meshed)
    assert far in per_step[0] and not meshed
