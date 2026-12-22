"""Drag chains (R1 spec §2): igus' series 08 and a generic 10x15, the length from the stroke (L = S/2 + K, whole
links), the bend's place, and its loop rolling at half the slide's travel in turns."""
import math

import pytest

from aicad import Assembly, Box, Length, Part, SignedLength, build, deg, evaluate, mm
from aicad.checks import Roll, Shift
from aicad.core.part import ParamError
from aicad.kernel.faces import bounds, volume
from aicad.kits import cnc, mech
from aicad.parts import PartError
from tests.mech.test_slide import Glide
from tests.mech.test_chain_mounts import Riser


def test_igus_series_08():
    c = cnc.chain_data.drag_chain("IGUS_08_20_R38")
    assert (c.inner_w, c.inner_h, c.outer_w, c.outer_h) == (20 * mm, 15 * mm, 28.2 * mm, 19.3 * mm)
    assert (c.r, c.bend_h, c.k, c.pitch) == (38 * mm, 95 * mm, 160 * mm, 20 * mm) and c.r.source is cnc.chain_data.IGUS_08
    assert cnc.chain_data.drag_chain("IGUS_08_10_R25").k == 120 * mm and cnc.chain_data.CHAIN_10X15.pitch is None
    with pytest.raises(PartError) as exc:
        cnc.chain_data.drag_chain("IGUS_08_20_R25X")
    assert "igus series 08 (IGUS_08_<inner width>_R<radius>" in exc.value.message


def test_the_length_from_the_stroke():
    """igus: L = S/2 + K with the fixed end at mid-stroke, in whole links: 600mm on R38: 300 + 160 = 460, 23 links."""
    chain = cnc.DragChain("IGUS_08_20_R38", stroke=600 * mm)
    assert chain.length.value == pytest.approx(460) and chain.links == 23
    assert cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm).length.value == pytest.approx(320)  # 310 up to whole links
    assert chain.bend(0 * mm).value == pytest.approx((460 - 3.14159265 * 38) / 2, abs=1e-6)
    assert chain.bend(300 * mm).value - chain.bend(0 * mm).value == pytest.approx(150)  # half the travel


def test_a_generic_chains_pitch_is_a_parameter():
    with pytest.raises(PartError) as exc:
        cnc.DragChain("CHAIN_10X15_R18", stroke=300 * mm).length
    assert "its pitch is unpublished: give it, pitch=15*mm" in exc.value.message
    # K = π·R + 2·pitch (igus' rule, unpublished for it): 150 + 86.5 = 236.5, 16 links of 15
    assert cnc.DragChain("CHAIN_10X15_R18", stroke=300 * mm, pitch=15 * mm).length.value == pytest.approx(240)


# --- batch 7 (USER-VISIBLE): the whole chain, its runs and its bend, at its moving end's place ----------------------

HALF_RING = math.pi * ((38 + 9.65) ** 2 - (38 - 9.65) ** 2) / 2 * 28.2  # the bend's half annulus, mm³
SECTION = 28.2 * 19.3  # a run's outer section, mm²


@pytest.mark.parametrize("position, lower, upper", [(-300, 20.31, 320.31), (0, 170.31, 170.31),
                                                     (300, 320.31, 20.31)])
def test_the_runs_at_both_stroke_ends_and_mid(position, lower, upper):
    """600mm of stroke on R38: L 460, L - π·R = 340.62 shared by the runs, the lower (fixed end to bend)
    (340.62 + p)/2, the upper (bend back to the moving end) (340.62 - p)/2; the chain built there: its lower run from
    0.01 (its end short of its port) to the bend, the ring 47.65 past it, its upper run back to the moving end at p,
    the whole 95.3 tall (2·R + outer height: igus' bend height H 95) and 28.2 wide."""
    chain = cnc.DragChain("IGUS_08_20_R38", stroke=600 * mm, position=position * mm)
    low, up = chain.runs(position * mm)
    assert (low.value, up.value) == pytest.approx((lower, upper), abs=0.01)
    built = evaluate(chain)
    x0, y0, z0, x1, y1, z1 = bounds(built.shape)
    assert x0 == pytest.approx(min(0, position) + 0.01, abs=1e-6) and x1 == pytest.approx(lower + 47.65, abs=0.01)
    assert (z0, z1) == pytest.approx((0.0, 95.3), abs=1e-6) and y1 - y0 == pytest.approx(28.2)
    # W1 Task 4: an open channel now, weighing what this envelope did (its density PA's times envelope over channel)
    assert volume(built.shape) * chain.own_density(chain.material).value == pytest.approx(
        1.12 * ((low.value + up.value - 0.02) * SECTION + HALF_RING), rel=1e-6)
    assert len(built.solids()) == 1


def test_a_chains_ports_are_its_ends():
    chain = cnc.DragChain("IGUS_08_20_R38", stroke=600 * mm, position=-120 * mm)
    built = evaluate(chain)
    fixed, moving = (built.frame_of(chain.ports[name].ref) for name in ("fixed", "moving"))
    assert tuple(fixed.origin) == pytest.approx((0, 0, 9.65)) and tuple(fixed.n) == pytest.approx((-1, 0, 0))
    assert tuple(moving.origin) == pytest.approx((-120, 0, 76 + 9.65)) and tuple(moving.n) == pytest.approx((-1, 0, 0))


@pytest.mark.parametrize("make, words", [
    (lambda: cnc.DragChain("IGUS_08_20_R38", stroke=-5 * mm), "DragChain.stroke: must be > 0, got -5mm"),
    (lambda: cnc.DragChain("IGUS_08_20_R38", stroke=0 * mm), "DragChain.stroke: must be > 0, got 0mm"),
    (lambda: cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm, position=200 * mm),
     "position is its moving end's place from mid-stroke (its fixed end), within ±150mm for its stroke 300mm, got "
     "200mm: a longer stroke=, or a place within it"),
    (lambda: cnc.DragChain("IGUS_08_20_R38", stroke=600 * mm).bend(-400 * mm),
     "bend position is its moving end's place from mid-stroke (its fixed end), within ±300mm for its stroke 600mm, "
     "got -400mm"),
    (lambda: cnc.DragChain("IGUS_08_20_R38", stroke=600 * mm, tray="beam"), "tray is the part its lower run rests on, a "
                                                                          "child part like tray=self.beam"),
])
def test_a_chain_refuses_what_it_cannot_be(make, words):
    """m10: a stroke of 0 or under was accepted; m15: bend(-400) on a 600mm stroke read -29.7mm."""
    with pytest.raises((PartError, ParamError)) as exc:
        make()
    assert words in exc.value.message, exc.value.message


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(40 * mm, 60 * mm, 10 * mm)


class Post(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 60 * mm, 120 * mm)


LIFT = -9.65 * mm  # the chain's lower run's pitch line on z = 0 (the loop's tests placed it so)


def _chain():
    """A 300mm chain, its fixed end at x = 0, its moving end at mid-stroke over it, its bend at 100.31."""
    return cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm).at(0 * mm, 0 * mm, LIFT)


class Run(Assembly):
    """A carriage over a 300mm stroke, its chain's fixed end at x = 0 and its moving end built at mid-stroke, a post
    at `post_x` in the bend's way: the bend reaches 148mm + half the carriage's travel at the post's lower end."""

    post_x: Length = 400 * mm
    stroke: Length = 300 * mm  # the chain's
    turn = 0 * deg  # the chain's, about z

    def build(self):
        self.chain = cnc.DragChain("IGUS_08_20_R38", stroke=self.stroke).at(0 * mm, 0 * mm, LIFT, turn=self.turn)
        self.carriage = Plate().at(0 * mm, 0 * mm, 200 * mm)
        self.post = Post().at(self.post_x, 0 * mm, 60 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                chains=[self.chain])

    def checks(self):
        yield mech.turns_ok(self, self.slide)


@pytest.mark.parametrize("post_x, passed", [(400, True), (260, True), (210, False)])
def test_the_loop_rolls_at_half_the_slides_travel(post_x, passed):
    """At 260 a full-speed loop would reach the post (148 + 150 > 255); at half speed it stops at 223."""
    [c] = [c for c in build(Run(post_x=post_x * mm)).checks if c.name.startswith("turns")]
    assert c.passed is passed, c.message
    if not passed:
        assert c.message.startswith("at carriage at 124.863mm, run.chain and run.post touch or overlap"), c.message


def test_slide_chains_takes_drag_chains():
    class Bad(Run):
        def build(self):
            super().build()
            self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), chains=[self.post])

    result = build(Bad())
    assert not result.ok and any("Slide chains takes cnc.DragChain children" in d.message
                                 for d in result.diagnostics), [d.message for d in result.diagnostics]


def test_a_chain_is_not_also_carried():
    class Twice(Run):
        def build(self):
            super().build()
            self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), carried=[self.chain],
                                    chains=[self.chain])

    result = build(Twice())
    assert not result.ok and any("chain is also the slide's part or carried" in d.message
                                 for d in result.diagnostics), [d.message for d in result.diagnostics]


# --- the loop in every sweep kind (R1 Task 10): two slides, three or more, against its own slide's parts, exported ---


def _turns(assembly):
    [c] = [c for c in build(assembly).checks if c.name.startswith("turns")]
    return c


def _at(message: str) -> float:
    """The carriage's position a failing sweep names: "at carriage at 124.863mm, ..." -> 124.863."""
    return float(message.split("carriage at ", 1)[1].split("mm", 1)[0])


class Grid(Run):
    """Run with a table sliding along y carrying a block (a Post at `block_x`, 100mm off across y as built: it meets
    the loop's width with the table at -55.9mm or under) and, `three`, a head sliding along z clear of both."""

    block_x: SignedLength = 400 * mm
    three = False

    def build(self):
        super().build()
        self.block = Post().at(self.block_x, 100 * mm, 60 * mm)
        self.head = Plate().at(-400 * mm, 0 * mm, 0 * mm)
        self.y = mech.Slide(self.block, along="+y", range=(-100 * mm, 100 * mm), at=0 * mm)
        self.z = mech.Slide(self.head, along="+z", range=(0 * mm, 50 * mm), at=0 * mm)

    def checks(self):
        yield mech.turns_ok(self, [self.slide, self.y, self.z] if self.three else [self.slide, self.y])


@pytest.mark.parametrize("three", [False, True])
def test_the_loop_rolls_at_half_speed_over_several_slides(three):
    """Against a still part (a line along the carriage's slide) and against a part another slide moves (the
    rectangle; three slides: each in turn): at a part's underside 60mm up the loop's front reaches 217.6mm at half
    speed, a full-speed one's 292.6mm."""
    kind = type("G", (Grid,), {"three": three})
    still = _turns(kind(post_x=210 * mm))
    assert not still.passed and "g.chain and g.post touch or overlap" in still.message, still.message
    assert _at(still.message) == pytest.approx(124.863, abs=0.01), still.message
    moved = _turns(kind(block_x=210 * mm))
    assert not moved.passed and "g.chain and g.block touch or overlap" in moved.message, moved.message
    # the loop's x where it reaches the block's face or past it, with the table where the block meets its width
    assert 124.8 <= _at(moved.message) <= 150 and float(moved.message.split("block at ", 1)[1].split("mm", 1)[0]) \
        <= -55.9, moved.message
    clear = _turns(kind(post_x=260 * mm, block_x=240 * mm))
    assert clear.passed, clear.message


class Fin(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 60 * mm, 20 * mm)


class Carried(Run):
    """Run with a fin carried on the carriage between the loop's runs, behind its bend (`fin_x`): the loop rolls
    toward it at half the carriage's speed and meets the inside of the bend at the carriage at 142mm (a loop left
    still would meet it at 71mm; one moving with the carriage never)."""

    fin_x: SignedLength = 50 * mm
    grid = False

    def build(self):
        super().build()
        self.fin = Fin().at(self.fin_x, 0 * mm, 30 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                carried=[self.fin], chains=[self.chain])
        self.y = mech.Slide(self.post, along="+y", range=(0 * mm, 10 * mm), at=0 * mm)

    def checks(self):
        yield mech.turns_ok(self, [self.slide, self.y] if self.grid else self.slide)


@pytest.mark.parametrize("grid", [False, True])
def test_the_loop_against_its_own_slides_parts(grid):
    """inner radius 28.35 at z = 50: 25.685 in from the bend at 100.31: 55 + p = 126.0 + p/2 at p = 142.0."""
    c = _turns(type("C", (Carried,), {"grid": grid})())
    assert not c.passed and "chain" in c.message and "fin" in c.message, c.message
    assert _at(c.message) == pytest.approx(142.0, abs=0.2), c.message
    assert _turns(type("C", (Carried,), {"grid": grid})(fin_x=0 * mm)).passed


class Axis(Assembly):
    """A1: the carriage, its chain and its slide in a sub-assembly that exports the slide."""

    def build(self):
        self.chain = _chain()
        self.carriage = Plate().at(0 * mm, 0 * mm, 200 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                chains=[self.chain])
        self.port("travel", self.slide)


class OnAxis(Assembly):
    """The axis placed 20mm along x, a post 230mm along (210 from the chain's fixed end), and, `grid`, a lift
    sliding along z clear of both: `turns` over the exported travel alone, or with the lift's."""

    post_x: Length = 230 * mm
    grid = False

    def build(self):
        self.axis = Axis().at(20 * mm, 0 * mm, 0 * mm)
        self.post = Post().at(self.post_x, 0 * mm, 60 * mm)
        self.lift = Plate().at(-400 * mm, 0 * mm, 0 * mm)
        self.z = mech.Slide(self.lift, along="+z", range=(0 * mm, 50 * mm), at=0 * mm)

    def checks(self):
        yield mech.turns_ok(self, [self.axis.travel, self.z] if self.grid else self.axis.travel)


@pytest.mark.parametrize("grid", [False, True])
def test_an_exported_slide_rolls_its_loop(grid):
    kind = type("OnAxis", (OnAxis,), {"grid": grid})
    c = _turns(kind())
    assert not c.passed and "axis.chain and on_axis.post touch or overlap" in c.message, c.message
    assert _at(c.message) == pytest.approx(124.863, abs=0.01), c.message
    assert _turns(kind(post_x=280 * mm)).passed


def test_slide_to_moves_the_loop_half_as_far():
    """Its bend half as far (batch 7: a `Roll`, which the kernel re-solves the whole chain at: its moving end at
    100mm)."""
    run = Run().record()
    moved = run.slide.to(100 * mm)
    moves = {id(u): m for u, m in moved.moves}
    assert moves[id(run.carriage)] == Shift((100.0, 0.0, 0.0)) and moves[id(run.chain)] == Roll((50.0, 0.0, 0.0))


class Lifted(Glide):
    """D1's lead-screw stage (`tests.mech.test_slide.Glide`) driven through a Train whose screw link's b is the Slide,
    with a chain on the slide off to one side, its runs up along z (its fixed end at z 0, x 300), and a block
    `block_z` up over its bend: the bend rises at half the carriage's 60mm, its top at 100.31 + 47.65 = 147.96mm as
    built, so it meets a block at 170mm with the carriage at 2·(170 − 147.96) = 44.08mm (a full-speed bend at
    22.04mm, a still one never; batch 7: the whole chain, along its slide, re-solved at every step)."""

    block_z: Length = 170 * mm

    def build(self):
        super().build()
        self.chain = cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm).at(300 * mm, 0 * mm, 0 * mm, axis="+x",
                                                                      turn=90 * deg)
        self.block = Post().at(347.65 * mm, 0 * mm, self.block_z)

    def slide(self, hi=60 * mm):
        return mech.Slide(self.carriage, along="+z", range=(0 * mm, hi), carried=[self.bearings, self.nut],
                          rides=[self.rods, self.screw], chains=[self.chain])

    def checks(self):
        lead = mech.LeadScrewPair(self.screw, self.nut)
        yield mech.turns_ok(self, mech.Train([(lead, self.screw, self.slide())]), over=60 * mm)


def test_a_train_driven_slide_rolls_its_loop():
    c = _turns(Lifted())
    assert not c.passed and "lifted.chain and lifted.block touch or overlap" in c.message, c.message
    assert float(c.message.split("(carriage +", 1)[1].split("mm", 1)[0]) == pytest.approx(44.08, abs=0.1), c.message
    assert _turns(Lifted(block_z=200 * mm)).passed


class Gantry(Assembly):
    """The axis (its exported travel and chain, 20mm along x) carried along y by a gantry slide, a post `post_y`
    across: its parts move with both slides, so the loop meets a post 110mm across only with the axis 65.9mm or more
    along y and the carriage 124.86mm or more along x (and the carriage a tower at x 100 with the axis 50mm along).
    `three` adds a lift sliding along z clear of all."""

    post_x: Length = 230 * mm
    post_y: Length = 110 * mm
    tower = False
    three = False

    def build(self):
        self.axis = Axis().at(20 * mm, 0 * mm, 0 * mm)
        self.post = Post().at(*((100 * mm, self.post_y, 150 * mm) if self.tower else
                                (self.post_x, self.post_y, 60 * mm)))
        self.lift = Plate().at(-400 * mm, 0 * mm, 0 * mm)
        self.y = mech.Slide(self.axis, along="+y", range=(-100 * mm, 100 * mm), at=0 * mm)
        self.z = mech.Slide(self.lift, along="+z", range=(0 * mm, 50 * mm), at=0 * mm)

    def checks(self):
        yield mech.turns_ok(self, [self.axis.travel, self.y, self.z] if self.three else [self.axis.travel, self.y])


@pytest.mark.parametrize("three", [False, True])
def test_a_slide_inside_a_sub_assembly_another_slide_moves(three):
    """A part with a slide of its own (the axis' carriage, its chain) inside a sub-assembly another slide moves (the
    gantry's): moved by both, its own slide's and the sub-assembly's."""
    kind = type("Gantry", (Gantry,), {"three": three})
    chain = _turns(kind())
    assert not chain.passed and "axis.chain and gantry.post touch or overlap" in chain.message, chain.message
    tower = _turns(type("Gantry", (kind,), {"tower": True})())
    assert not tower.passed and "axis.carriage and gantry.post touch or overlap" in tower.message, tower.message
    assert _turns(kind(post_x=280 * mm)).passed


# --- batch 6 (Task 10 review I2): the loop touches none of its slide's rides by design (a rail, the lead screw, their
# end blocks): it is swept against them as against any still part ---------------------------------------------------


def _ride(slide, post):
    return mech.Slide(slide.part, along="+x", range=(slide.lo * mm, slide.hi * mm), at=slide.at * mm,
                      carried=list(slide.carried), rides=[*slide.rides, post], chains=list(slide.chains))


@pytest.mark.parametrize("kind", ["one", "two", "three"])
def test_the_loop_is_swept_against_its_slides_rides(kind):
    """The post at 210 listed in the carriage's rides=: the loop still meets it at 124.863mm, for one slide, the
    rectangle and the box (it passed: a ride was left out for the loop as for the carriage)."""
    class Riding(Grid):
        def build(self):
            super().build()
            self.slide = _ride(self.slide, self.post)

        def checks(self):
            if kind == "one":
                yield mech.turns_ok(self, self.slide)
            else:
                yield mech.turns_ok(self, [self.slide, self.y, self.z] if kind == "three" else [self.slide, self.y])

    c = _turns(Riding(post_x=210 * mm))
    assert not c.passed and "riding.chain and riding.post touch or overlap" in c.message, c.message
    assert _at(c.message) == pytest.approx(124.863, abs=0.01), c.message
    assert _turns(Riding(post_x=260 * mm)).passed  # the carriage still rides on it: never swept against it


class LiftedRide(Lifted):
    """Lifted with the block among the slide's rides."""

    def slide(self, hi=60 * mm):
        s = super().slide(hi)
        return mech.Slide(self.carriage, along="+z", range=(0 * mm, hi), carried=list(s.carried),
                          rides=[*s.rides, self.block], chains=[self.chain])


def test_a_train_driven_loop_is_swept_against_its_slides_rides():
    c = _turns(LiftedRide())
    assert not c.passed and "lifted_ride.chain and lifted_ride.block touch or overlap" in c.message, c.message
    assert float(c.message.split("(carriage +", 1)[1].split("mm", 1)[0]) == pytest.approx(44.08, abs=0.1), c.message


# --- batch 6 (Task 10 follow-ups): reach at an exported slide's position rolls its loop; a Train's export holds its
# slides' chains; the your-own line for a chain ------------------------------------------------------------------------


def test_reach_at_an_exported_slides_position_rolls_its_loop():
    """reach(at=self.axis.travel.to(p)) refused the chain the export carries ("axis.chain is inside axis, which does
    not export it"). Moved, the loop (x 120 to 168 as built) is over a pilot at x 195 with the carriage at 100mm,
    and clear of it at -100mm."""
    from aicad import reach
    from tests.reach.test_reach_positions_and_holes import Block

    class Bench(Assembly):
        def build(self):
            self.axis = Axis().at(20 * mm, 0 * mm, 0 * mm)
            self.block = Block().at(195 * mm, 0 * mm, -40 * mm)

        def checks(self):
            yield reach(self.block.holes, at=self.axis.travel.to(100 * mm), name="over")
            yield reach(self.block.holes, at=self.axis.travel.to(-100 * mm), name="away")

    got = {c.name: c for c in build(Bench()).checks}
    assert got["over"].status == "fail" and got["over"].code == "tool-blocked", got["over"].message
    assert "by axis.chain; fix:" in got["over"].message, got["over"].message
    assert got["away"].status == "pass", got["away"].message


def test_a_belt_driven_slide_rolls_its_chain():
    """T10 review gap: a chain on a slide a belt link drives (G2b) is re-solved as on a lead screw's: 200mm of stroke
    (L 260, L - π·R 140.62), its moving end built 100mm behind its fixed end, its bend 20.31 out, its ring's front
    67.96; it reaches a block 98mm out with the carriage at 2·(98 - 47.65) - 140.62 + 100 = 60.08mm."""
    from tests.mech.test_belt_motion import Axis as BeltAxis

    class Belted(BeltAxis):
        block_x = 98 * mm

        def build(self):
            super().build()
            self.chain = cnc.DragChain("IGUS_08_20_R38", stroke=200 * mm, position=-100 * mm).at(0 * mm, 60 * mm, 0 * mm)
            self.block = Post().at(self.block_x + 5 * mm, 60 * mm, 0 * mm)

        def slide(self):
            return mech.Slide(self.carriage, along="+x", range=(self.lo, self.hi), at=self.start, chains=[self.chain])

        def checks(self):
            yield mech.turns_ok(self, mech.Train([(self.belt, self.pulley, self.slide())]), over=100 * mm)

    c = _turns(Belted())
    assert not c.passed and "belted.chain and belted.block touch or overlap" in c.message, c.message
    assert float(c.message.split("(carriage +", 1)[1].split("mm", 1)[0]) == pytest.approx(60.08, abs=0.1), c.message
    assert _turns(type("B", (Belted,), {"block_x": 120 * mm})()).passed


def test_reach_at_a_slides_position_rebuilds_the_chain_there():
    """Batch 7: at the carriage at 100mm the lower run reaches from the fixed end (x 20) to its bend at 170: a pilot
    at x 60 is under it. Moved rigidly by its bend's 50mm, the chain left x 20 to 70 bare, and the pilot read
    reachable."""
    from aicad import reach
    from tests.reach.test_reach_positions_and_holes import Block

    class Bench(Assembly):
        def build(self):
            self.axis = Axis().at(20 * mm, 0 * mm, 0 * mm)
            self.block = Block().at(60 * mm, 0 * mm, -40 * mm)

        def checks(self):
            yield reach(self.block.holes, at=self.axis.travel.to(100 * mm), name="under")

    [c] = [c for c in build(Bench()).checks if c.name == "under"]
    assert c.status == "fail" and c.code == "tool-blocked" and "by axis.chain; fix:" in c.message, c.message


def test_a_trains_export_holds_its_slides_chains():
    """Exported.ported_parts names a Slide's chains; a Train's left out the chains on the slides its links drive."""
    from aicad.core.graph import ModelError

    class Cables(Assembly):
        def build(self):
            self.chain = cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm)

    def stage(what):
        class Stage(Glide):
            def build(self):
                super().build()
                self.cables = Cables().at(300 * mm, 0 * mm, 0 * mm)
                slide = mech.Slide(self.carriage, along="+z", range=(0 * mm, 60 * mm),
                                   carried=[self.bearings, self.nut], rides=[self.rods, self.screw],
                                   chains=[self.cables.chain])
                lead = mech.LeadScrewPair(self.screw, self.nut)
                self.port("lift", slide if what == "slide" else mech.Train([(lead, self.screw, slide)]))

        return Stage

    for what in ("slide", "train"):
        with pytest.raises(ModelError) as err:
            stage(what)().record()
        assert err.value.code == "bad-port" and "cables.chain, not a child of" in err.value.message, \
            (what, err.value.message)


def test_the_your_own_line_for_a_drag_chain_makes_one():
    from aicad.kits import cnc
    from aicad.replies import own_lines

    line = own_lines("drag_chain")[0]
    assert line.startswith("your own: cnc.DragChain(spec=cnc.ChainSpec("), line
    chain = eval(line.removeprefix("your own: "), {"cnc": cnc, "mm": mm})
    assert chain.length.value == pytest.approx(320)  # 150 + π·38 + 2·20, up to whole links
    assert any("load_min=" in x and "load_max=" in x for x in own_lines("foot")), own_lines("foot")


# --- batch 7 (USER-VISIBLE): the whole chain swept, its runs re-solved at every step; its lower run on its tray ------


class Beam(Part):
    """A beam under the chain, its top `top` (0: the chain's underside, LIFT)."""

    process = "cnc"
    material = "aluminium_6061"
    top: Length = 0 * mm

    def build(self):
        self.body = Box(500 * mm, 40 * mm, 20 * mm).at(0 * mm, 0 * mm, LIFT - 20 * mm + self.top)


class Tray(Run):
    """Run with the chain's lower run on a beam (`tray`: given as its tray), and a small block `block_x` along the
    upper run's height (z 70 to 80), where only the upper run ever goes: the loop alone never reaches x under 25.3."""

    tray = True
    top: Length = 0 * mm
    block_x: SignedLength = -300 * mm
    over = None

    def build(self):
        self.beam = Beam(top=self.top)
        self.chain = cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm, tray=self.beam if self.tray else None).at(
            0 * mm, 0 * mm, LIFT)
        self.carriage = Plate().at(0 * mm, 0 * mm, 200 * mm)
        self.post = Post().at(self.post_x, 0 * mm, 60 * mm)
        self.block = Plate().at(self.block_x, 0 * mm, 70 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                chains=[self.chain])

    def checks(self):
        yield mech.turns_ok(self, self.slide, over=self.over)


def test_the_lower_run_rests_on_its_tray():
    """Its lower run on the beam it runs along (no lift) is no collision when the beam is its tray; anything else the
    chain meets is: the same beam without tray= touches it as built (it said: list it in rides=)."""
    c = _turns(Tray())
    assert c.passed and "(chain re-solved at every step)" in c.message, c.message
    bare = _turns(type("Tray", (Tray,), {"tray": False})())
    assert not bare.passed and "tray.chain and tray.beam touch or overlap" in bare.message, bare.message
    assert "if its lower run rests on beam by design, give the chain tray=self.beam" in bare.message, bare.message
    assert "rides=" not in bare.message, bare.message


def test_a_tray_into_the_chain_is_a_collision():
    """A tray 0.5mm up into the chain's lower run is no resting place: it fails as built."""
    c = _turns(Tray(top=0.5 * mm))
    assert not c.passed and "tray.chain and tray.beam touch or overlap" in c.message, c.message


def test_the_upper_run_is_swept():
    """A block where only the upper run goes, 120 to 80mm back from the fixed end at its height: the moving end
    meets it at the carriage at -80.01mm (its end 0.01mm short of its port; the loop alone never came behind
    25.3mm)."""
    c = _turns(type("Tray", (Tray,), {"over": -150 * mm})(block_x=-100 * mm))
    assert not c.passed and "tray.chain and tray.block touch or overlap" in c.message, c.message
    assert _at(c.message) == pytest.approx(-80.01, abs=0.1), c.message


@pytest.mark.parametrize("three", [False, True])
def test_the_upper_run_meets_a_part_another_slide_moves(three):
    """Grid's block on the y table at x -100 (its z 60 to 180, over the upper run's 66 to 86): the box's lines along
    the chain's own slide (it is re-solved there, never a rigid body) find the upper run meeting it with the table
    at -55.9mm or under and the carriage at -80mm or under."""
    kind = type("G", (Grid,), {"three": three})
    c = _turns(kind(block_x=-100 * mm))
    assert not c.passed and "g.chain and g.block touch or overlap" in c.message, c.message
    assert _at(c.message) <= -80.0 + 0.1, c.message


def test_a_chain_shorter_than_its_slides_travel_fails_where_it_runs_out():
    c = _turns(type("Short", (Run,), {})(stroke=200 * mm))
    assert not c.passed and c.message.startswith("at carriage at -150mm, short.chain's moving end is -150mm from "
                                                 "mid-stroke, past its stroke's ±100mm: a longer stroke "
                                                 "(DragChain(..., stroke=300*mm)"), c.message


def test_a_chain_across_its_slide_is_refused():
    c = _turns(type("Across", (Run,), {"turn": 90 * deg})())
    assert c.code == "bad-check-args" and "across.chain's runs lie along (0, 1, 0), but its slide moves its moving " \
                                          "end along (1, 0, 0)" in c.message, (c.code, c.message)


class TrayAxis(Assembly):
    """Tray's beam, chain (tray=self.beam) and carriage in a sub-assembly that exports the carriage's slide: the
    moving-gantry layout's X axis, carried whole by another slide."""

    def build(self):
        self.beam = Beam()
        self.chain = cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm, tray=self.beam).at(0 * mm, 0 * mm, LIFT)
        self.carriage = Plate().at(0 * mm, 0 * mm, 200 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                chains=[self.chain])
        self.port("travel", self.slide)


class OnGantry(Assembly):
    """TrayAxis carried along y by a gantry slide (its beam, the chain's tray, moves with it), swept in a box."""

    def build(self):
        self.axis = TrayAxis().at(20 * mm, 0 * mm, 0 * mm)
        self.y = mech.Slide(self.axis, along="+y", range=(-100 * mm, 100 * mm), at=0 * mm)

    def checks(self):
        yield mech.turns_ok(self, [self.axis.travel, self.y])


def test_a_tray_moved_with_its_chain_still_rests():
    """Review (batch 7 S): the tray moved by the same rigid motion as its chain (the gantry's, or the identity a box's
    other slide holds it at) is clear of the chain's whole sweep as built, measured once: never bisected down to the
    0.01mm it rests at, never read as a 0.01mm clearance."""
    c = _turns(OnGantry())
    assert c.passed and "axis.chain rests on its tray axis.beam" in c.message, c.message
    assert "0.01mm" not in c.message, c.message


class CarriedTray(Tray):
    """Tray with its beam carried by the carriage: the tray moves by another motion than its chain, so the pair is
    swept step by step (2mm of stroke, 3 steps: quick)."""

    def build(self):
        super().build()
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                carried=[self.beam], chains=[self.chain])

    def checks(self):
        yield mech.turns_ok(self, self.slide, over=2 * mm, steps=2)


class Lid(CarriedTray):
    """CarriedTray with a plate 0.5mm over the upper run's top (85.65)."""

    def build(self):
        super().build()
        self.lid = Plate().at(100 * mm, 0 * mm, 86.15 * mm)


def test_a_chain_on_its_tray_swept_step_by_step_is_no_clearance():
    """Review (batch 7 S): the 0.01mm the chain is lifted off its tray is not read as the closest clearance: the
    chain rests on its tray, and the closest reading is the next pair's."""
    c = _turns(CarriedTray())
    assert c.passed, c.message
    assert "closest carried_tray.chain and carried_tray.beam, 0.01mm" not in c.message, c.message
    assert "chain rests on its tray beam, clear of it but for that (swept step by step)" in c.message, c.message
    assert "0.01mm" not in c.message, c.message
    lid = _turns(Lid())
    assert lid.passed and "closest lid.chain and lid.lid, 0.5mm" in lid.message, lid.message
    assert "chain rests on its tray beam" in lid.message, lid.message
    low = _turns(CarriedTray(top=-0.3 * mm))  # 0.3mm under the chain: a clearance, less the lift it is read at
    assert low.passed and "closest carried_tray.chain and carried_tray.beam, 0.3mm" in low.message, low.message
    assert low.measured.value == pytest.approx(0.3, abs=1e-6), low.measured


def test_reach_at_a_chain_across_its_slide_is_refused_at_its_line():
    """Review (batch 7 S): reach(at=)'s refusal of a chain across its slide lands on the reach's line, as turns'
    does."""
    from aicad import reach
    from tests.reach.test_reach_positions_and_holes import Block

    class AcrossAxis(Assembly):
        def build(self):
            self.carriage = Plate().at(0 * mm, 0 * mm, 200 * mm)
            self.chain = cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm).at(0 * mm, 0 * mm, LIFT, turn=90 * deg)
            self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                    chains=[self.chain])
            self.port("travel", self.slide)

    class Bench(Assembly):
        def build(self):
            self.axis = AcrossAxis().at(20 * mm, 0 * mm, 0 * mm)
            self.block = Block().at(195 * mm, 0 * mm, -40 * mm)

        def checks(self):
            yield reach(self.block.holes, at=self.axis.travel.to(100 * mm), name="over")

    result = build(Bench())
    found = [(c.code, c.message, str(c.source)) for c in result.checks if c.name == "over"] + \
        [(d.code, d.message, str(d.source)) for d in result.diagnostics]
    hit = [f for f in found if "a drag chain follows its slide along its runs" in f[1]]
    assert hit and hit[0][0] == "bad-check-args", found
    assert "test_chains.py" in hit[0][2], hit


def test_a_chain_whose_k_leaves_no_run_is_refused_at_its_line():
    """Review (batch 7 S): a ChainSpec k= under π·R leaves a run under 0 at a stroke end (k 100: L 260, L - π·38 -
    150 = -9.38, a run of -4.69mm): refused where the chain is made, naming the k= that fits; the one it names builds."""
    import dataclasses

    spec = dataclasses.replace(cnc.chain_data.IGUS_08_CHAINS["IGUS_08_20_R38"], k=100 * mm)
    with pytest.raises(PartError) as exc:
        cnc.DragChain(spec=spec, stroke=300 * mm)
    assert "a run would be -4.69026mm long at the stroke's end (position ±150mm): its length 260mm is short of π·R " \
           "+ stroke/2 (its ChainSpec k=100mm too small): a larger ChainSpec(..., k=), over π·R + 2·0.01mm " \
           "(119.401mm), or k=None for the default π·R + 2·pitch (159.381mm)" in exc.value.message, exc.value.message
    assert "test_chains.py" in str(exc.value.source), exc.value.source
    for k in (None, 120 * mm):
        chain = cnc.DragChain(spec=dataclasses.replace(spec, k=k), stroke=300 * mm, position=150 * mm)
        assert volume(build(chain).built.shape) > 0


# --- R1 final review (batch 8) carry-over 8: a chain's lines spaced under the pair's combined width, over a band ----


class Thin(Part):
    """A fin `t` thick along the chain's slide, 60mm across, 80mm tall."""

    process = "cnc"
    material = "aluminium_6061"
    t: Length = 1 * mm

    def build(self):
        self.body = Box(self.t, 60 * mm, 80 * mm)


class ThinGrid(Grid):
    """Grid with a thin fin on the y table at x -100, over the upper run (`fin_z` 100: clear of it; 60: in its way)."""

    fin_t: Length = 0.3 * mm
    fin_z: Length = 100 * mm

    def build(self):
        super().build()
        self.fin = Thin(t=self.fin_t).at(-100 * mm, 100 * mm, self.fin_z)
        self.y = mech.Slide(self.fin, along="+y", range=(-100 * mm, 100 * mm), at=0 * mm)


def test_a_thin_part_by_a_chain_is_swept_on_few_lines():
    """Carry-over 8: lines along the chain's own slide were spaced under the other's width alone, over the whole
    range: a 0.3mm fin took 1040 lines (45s in the review's case). They are spaced under the fin's width and the
    chain's height (the least any piece of it spans along the slide), over the band where the fin can meet it: 22."""
    c = _turns(ThinGrid())
    assert c.passed, c.message
    lines = int(c.message.split("each pair on its own lines of fin's range across carriage: ", 1)[1].split(" ")[0])
    assert lines <= 30, c.message
    assert "a drag chain's width along its own slide its height (its bend's thickness, its least)" in c.message


def test_a_thin_part_in_the_chains_way_is_still_found():
    c = _turns(ThinGrid(fin_z=60 * mm))
    assert not c.passed and "chain and" in c.message and "fin touch or overlap" in c.message, c.message


class Shared(Assembly):
    """A chain's carriage and a second carriage on one line (+x), and a head on z that plunges into a post: the
    one-line box with the chain is refused, the head's own line fails."""

    order = "zab"

    def build(self):
        self.chain = cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm).at(0 * mm, 0 * mm, LIFT)
        self.carriage = Plate().at(0 * mm, 0 * mm, 200 * mm)
        self.other = Plate().at(0 * mm, 0 * mm, 120 * mm)
        self.head = Plate().at(-300 * mm, 0 * mm, 300 * mm)
        self.post = Post().at(-300 * mm, 0 * mm, 160 * mm)

    def checks(self):
        a = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm, chains=[self.chain])
        b = mech.Slide(self.other, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm)
        z = mech.Slide(self.head, along="+z", range=(-150 * mm, 0 * mm), at=0 * mm)
        yield mech.turns_ok(self, [{"a": a, "b": b, "z": z}[k] for k in self.order], name="box")


@pytest.mark.parametrize("order", ["zab", "abz", "azb", "baz"])
def test_the_one_line_refusal_does_not_depend_on_the_lists_order(order):
    """R1 batch 10 B11: the refusal of slides along one line with a drag chain on one of them was raised mid-sweep,
    so a list whose other class was swept first (z's head into the post) failed on that collision instead."""
    [c] = [c for c in build(type("S", (Shared,), {"order": order})()).checks if c.name == "box"]
    assert c.code == "bad-check-args" and "slide along one line" in c.message, c.message


# --- cable-probe b's stuck point 7: a chain laid end for end takes its slide's position as is (reverse=True) ---------


@pytest.mark.parametrize("position", [-120, 0, 75, 150])
def test_a_reversed_chain_is_the_plain_chain_at_the_negated_position(position):
    """reverse=True reads position= along the chain's own -x: its body, its ports, its bend and its runs are the
    plain chain's at -position, and `place` (its moving end along its own runs) says so."""
    rev = cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm, position=position * mm, reverse=True)
    plain = cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm, position=-position * mm)
    assert rev.reverse is True and plain.reverse is False and rev.position.value == position
    assert rev.place.value == pytest.approx(-position) and plain.place.value == pytest.approx(-position)
    a, b = evaluate(rev), evaluate(plain)
    assert bounds(a.shape) == pytest.approx(bounds(b.shape), abs=1e-9)
    assert volume(a.shape) == pytest.approx(volume(b.shape), rel=1e-9)
    for name in ("fixed", "moving"):
        fa, fb = a.frame_of(rev.ports[name].ref), b.frame_of(plain.ports[name].ref)
        assert tuple(fa.origin) == pytest.approx(tuple(fb.origin)) and tuple(fa.n) == pytest.approx(tuple(fb.n))
    assert rev.bend(position * mm).value == pytest.approx(plain.bend(-position * mm).value)
    assert [r.value for r in rev.runs(position * mm)] == pytest.approx([r.value for r in plain.runs(-position * mm)])


def test_a_reversed_chain_and_a_plain_one_at_one_position_are_two_bodies():
    """reverse is part of what the chain is built from (the build cache keys on it): two chains at one position=,
    one reversed, are built apart, its moving end on its own -x."""

    class Two(Assembly):
        def build(self):
            self.a = cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm, position=100 * mm, reverse=True)
            self.b = cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm, position=100 * mm).at(0 * mm, 100 * mm, 0 * mm)

    built = build(Two()).built
    a, b = (bounds(built.children[k].shape) for k in ("a", "b"))
    assert a[0] == pytest.approx(-100 + 0.01, abs=1e-6) and b[0] == pytest.approx(0.01, abs=1e-6), (a, b)


@pytest.mark.parametrize("given", ["yes", 1, 0.0])
def test_reverse_is_true_or_false(given):
    with pytest.raises(PartError) as exc:
        cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm, reverse=given)
    assert "reverse is True (a chain laid end for end, its runs along its slide's -x: position= is the slide's " \
           "position as is) or False" in exc.value.message, exc.value.message
    assert "test_chains.py" in str(exc.value.source), exc.value.source


class Flipped(Assembly):
    """cable-probe b's X axis in small (stuck point 7): the chain laid end for end at x = 0 (turn=180deg: its runs
    along the world's -x, its cables leaving its fixed end toward +x), its lower run on a beam (its tray), the
    carriage built at `pos` on a slide along +x, and a riser carried with it under the moving bracket, placed by
    .at() where the carriage is (a mount: it touches the bracket's end as built). `how` gives the chain its place:
    "reverse" (position=self.pos, reverse=True), "negated" (position=-self.pos: the probe's workaround), "plain"
    (position=self.pos: the probe's first build) or "unturned" (reverse=True on a chain not turned)."""

    pos: SignedLength = 150 * mm
    how = "reverse"

    def build(self):
        place = {"reverse": {"position": self.pos, "reverse": True}, "negated": {"position": -self.pos},
                 "plain": {"position": self.pos}, "unturned": {"position": self.pos, "reverse": True}}[self.how]
        turn = 0 * deg if self.how == "unturned" else 180 * deg
        self.beam = Beam()
        self.chain = cnc.DragChain("IGUS_08_20_R38", stroke=300 * mm, tray=self.beam, **place).at(
            0 * mm, 0 * mm, LIFT, turn=turn)
        self.carriage = Plate().at(self.pos, 0 * mm, 200 * mm)
        self.riser = Riser().at(self.pos, 0 * mm, 76 * mm, turn=turn)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=self.pos,
                                carried=[self.riser], chains=[self.chain])

    def checks(self):
        yield mech.turns_ok(self, self.slide)


def _flipped(how, pos):
    return _turns(type("Flipped", (Flipped,), {"how": how})(pos=pos * mm))


@pytest.mark.parametrize("pos", [-150, 0, 150])
@pytest.mark.parametrize("how", ["reverse", "negated"])
def test_a_chain_laid_end_for_end_takes_its_slides_position_with_reverse(how, pos):
    """The probe's case: built at either end of the stroke (-o x_pos=150mm) or mid-stroke, the reversed chain's
    moving end is where the carriage is, its riser holds the bracket, and the sweep passes, as position=-pos does."""
    c = _flipped(how, pos)
    assert c.passed, c.message
    assert "riser holds chain's moving bracket, clear of the chain's whole sweep past it (measured once)" in \
        c.message, c.message


def test_a_chain_laid_end_for_end_without_reverse_names_it():
    """The probe's first build at -o x_pos=150mm: position= along the chain's own +x, which the turn points along
    the world's -x, built its moving end at -150, 300mm from the carriage; at the slide's other end it is 450mm from
    mid-stroke. The failure leads with the fix, reverse=True or position=-150mm, then what it measured."""
    c = _flipped("plain", 150)
    assert not c.passed
    fix = "flipped.chain's position= runs against its slide: DragChain(..., reverse=True) (a chain laid end for " \
          "end, turn=180*deg, takes the slide's position as is) or position=-150mm"
    assert fix in c.message and c.message.index(fix) + len(fix) <= 200, c.message
    assert "its moving end is 450mm from mid-stroke, past its stroke's ±150mm; with position= negated, 150mm, " \
           "within it" in c.message, c.message
    assert _flipped("plain", 0).passed  # mid-stroke, the sign is moot: the probe's builds at pos 0 passed


def test_reverse_on_a_chain_not_turned_names_dropping_it():
    """The converse: reverse=True on a chain whose runs lie along its slide's travel names dropping it."""
    c = _flipped("unturned", 150)
    assert not c.passed
    fix = "flipped.chain's reverse=True reads position= against its slide: drop reverse=True (it is for a chain " \
          "laid end for end, turn=180*deg) or position=-150mm"
    assert fix in c.message and c.message.index(fix) + len(fix) <= 200, c.message


def test_a_short_chains_refusal_names_no_reverse():
    """A chain too short for its slide (position 0: negating it changes nothing) keeps the stroke's fix alone."""
    c = _turns(type("Short", (Run,), {})(stroke=200 * mm))
    assert not c.passed and "reverse" not in c.message, c.message


# check levels: these tests mean the certified sweep (the exact pose a part first meets). Rebound here, at the end, so
# no line above moves: the e4 members golden records this module's lines (its rigs' sources); `build` is read when a
# test calls it.
from tests.helpers import swept_in_full  # noqa: E402

build = swept_in_full(build)
