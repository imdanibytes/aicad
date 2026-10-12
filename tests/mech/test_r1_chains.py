"""Drag chains (R1 spec §2): igus' series 08 and a generic 10x15, the length from the stroke (L = S/2 + K, whole
links), the bend's place, and its loop rolling at half the slide's travel in turns."""
import pytest

from aicad import Assembly, Box, Length, Part, build, evaluate, mm
from aicad.checks import Shift
from aicad.kernel.faces import bounds
from aicad.kits import mech
from aicad.parts import DragChain, PartError, frame_data as fd
from tests.mech.test_slide import Glide


def test_igus_series_08():
    c = fd.drag_chain("IGUS_08_20_R38")
    assert (c.inner_w, c.inner_h, c.outer_w, c.outer_h) == (20 * mm, 15 * mm, 28.2 * mm, 19.3 * mm)
    assert (c.r, c.bend_h, c.k, c.pitch) == (38 * mm, 95 * mm, 160 * mm, 20 * mm) and c.r.source is fd.IGUS_08
    assert fd.drag_chain("IGUS_08_10_R25").k == 120 * mm and fd.CHAIN_10X15.pitch is None
    with pytest.raises(PartError) as exc:
        fd.drag_chain("IGUS_08_20_R25X")
    assert "igus series 08 (IGUS_08_<inner width>_R<radius>" in exc.value.message


def test_the_length_from_the_stroke():
    """igus: L = S/2 + K with the fixed end at mid-stroke, in whole links: 600mm on R38: 300 + 160 = 460, 23 links."""
    chain = DragChain("IGUS_08_20_R38", stroke=600 * mm)
    assert chain.length == 460 * mm and chain.links == 23
    assert DragChain("IGUS_08_20_R38", stroke=300 * mm).length == 320 * mm  # 310 up to whole links
    assert chain.bend(0 * mm).value == pytest.approx((460 - 3.14159265 * 38) / 2, abs=1e-6)
    assert chain.bend(300 * mm).value - chain.bend(0 * mm).value == pytest.approx(150)  # half the travel


def test_a_generic_chains_pitch_is_a_parameter():
    with pytest.raises(PartError) as exc:
        DragChain("CHAIN_10X15_R18", stroke=300 * mm).length
    assert "its pitch is unpublished: give it, pitch=15*mm" in exc.value.message
    # K = π·R + 2·pitch (igus' rule, unpublished for it): 150 + 86.5 = 236.5, 16 links of 15
    assert DragChain("CHAIN_10X15_R18", stroke=300 * mm, pitch=15 * mm).length == 240 * mm


def test_the_loop_is_a_half_ring_of_its_outer_section():
    x0, y0, z0, x1, y1, z1 = bounds(evaluate(DragChain("IGUS_08_20_R38", stroke=600 * mm)).shape)
    assert (x0, x1) == pytest.approx((0.0, 38 + 9.65), abs=1e-6) and y1 - y0 == pytest.approx(28.2)
    assert (z0, z1) == pytest.approx((-9.65, 2 * 38 + 9.65), abs=1e-6)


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


class Run(Assembly):
    """A carriage over a 300mm stroke, its chain's fixed end at x = 0 and its bend built at mid-stroke, a post at
    `post_x` in the bend's way: the bend reaches 148mm + half the carriage's travel at the post's lower end."""

    post_x: Length = 400 * mm

    def build(self):
        chain = DragChain("IGUS_08_20_R38", stroke=300 * mm)
        self.chain = chain.at(chain.bend(0 * mm), 0 * mm, 0 * mm)
        self.carriage = Plate().at(0 * mm, 0 * mm, 200 * mm)
        self.post = Post().at(self.post_x, 0 * mm, 60 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                chains=[self.chain])

    def checks(self):
        yield mech.turns(self, self.slide)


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
    assert not result.ok and any("Slide chains takes aicad.parts.DragChain children" in d.message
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

    block_x: Length = 400 * mm
    three = False

    def build(self):
        super().build()
        self.block = Post().at(self.block_x, 100 * mm, 60 * mm)
        self.head = Plate().at(-400 * mm, 0 * mm, 0 * mm)
        self.y = mech.Slide(self.block, along="+y", range=(-100 * mm, 100 * mm), at=0 * mm)
        self.z = mech.Slide(self.head, along="+z", range=(0 * mm, 50 * mm), at=0 * mm)

    def checks(self):
        yield mech.turns(self, [self.slide, self.y, self.z] if self.three else [self.slide, self.y])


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
    assert _at(moved.message) >= 124.8, moved.message  # the loop's x where it reaches the block's face, or past it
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

    fin_x: Length = 50 * mm
    grid = False

    def build(self):
        super().build()
        self.fin = Fin().at(self.fin_x, 0 * mm, 30 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                carried=[self.fin], chains=[self.chain])
        self.y = mech.Slide(self.post, along="+y", range=(0 * mm, 10 * mm), at=0 * mm)

    def checks(self):
        yield mech.turns(self, [self.slide, self.y] if self.grid else self.slide)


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
        chain = DragChain("IGUS_08_20_R38", stroke=300 * mm)
        self.chain = chain.at(chain.bend(0 * mm), 0 * mm, 0 * mm)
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
        yield mech.turns(self, [self.axis.travel, self.z] if self.grid else self.axis.travel)


@pytest.mark.parametrize("grid", [False, True])
def test_an_exported_slide_rolls_its_loop(grid):
    kind = type("OnAxis", (OnAxis,), {"grid": grid})
    c = _turns(kind())
    assert not c.passed and "axis.chain and on_axis.post touch or overlap" in c.message, c.message
    assert _at(c.message) == pytest.approx(124.863, abs=0.01), c.message
    assert _turns(kind(post_x=280 * mm)).passed


def test_slide_to_moves_the_loop_half_as_far():
    run = Run().record()
    moved = run.slide.to(100 * mm)
    moves = {id(u): m for u, m in moved.moves}
    assert moves[id(run.carriage)] == Shift((100.0, 0.0, 0.0)) and moves[id(run.chain)] == Shift((50.0, 0.0, 0.0))


class Lifted(Glide):
    """D1's lead-screw stage (`tests.mech.test_slide.Glide`) driven through a Train whose screw link's b is the Slide,
    with a chain on the slide off to one side and a block `block_z` up over its loop: the loop rises at half the
    carriage's 60mm, its top 83.23mm up under the block's near edge (15mm out from the bend: 38 + √(47.65² − 15²)), so
    it meets a block at 106mm with the carriage at 45.54mm (a full-speed loop at 22.77mm, a still one never)."""

    block_z: Length = 106 * mm

    def build(self):
        super().build()
        chain = DragChain("IGUS_08_20_R38", stroke=300 * mm)
        self.chain = chain.at(300 * mm, 0 * mm, 0 * mm)
        self.block = Post().at(320 * mm, 0 * mm, self.block_z)

    def slide(self, hi=60 * mm):
        return mech.Slide(self.carriage, along="+z", range=(0 * mm, hi), carried=[self.bearings, self.nut],
                          rides=[self.rods, self.screw], chains=[self.chain])

    def checks(self):
        lead = mech.LeadScrewPair(self.screw, self.nut)
        yield mech.turns(self, mech.Train([(lead, self.screw, self.slide())]), over=60 * mm)


def test_a_train_driven_slide_rolls_its_loop():
    c = _turns(Lifted())
    assert not c.passed and "lifted.chain and lifted.block touch or overlap" in c.message, c.message
    assert float(c.message.split("(carriage +", 1)[1].split("mm", 1)[0]) == pytest.approx(45.54, abs=0.1), c.message
    assert _turns(Lifted(block_z=120 * mm)).passed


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
        yield mech.turns(self, [self.axis.travel, self.y, self.z] if self.three else [self.axis.travel, self.y])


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
                yield mech.turns(self, self.slide)
            else:
                yield mech.turns(self, [self.slide, self.y, self.z] if kind == "three" else [self.slide, self.y])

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
    assert float(c.message.split("(carriage +", 1)[1].split("mm", 1)[0]) == pytest.approx(45.54, abs=0.1), c.message


# --- batch 6 (Task 10 follow-ups): reach at an exported slide's position rolls its loop; a Train's export holds its
# slides' chains; the your-own line for a chain ------------------------------------------------------------------------


def test_reach_at_an_exported_slides_position_rolls_its_loop():
    """reach(at=self.axis.travel.to(p)) refused the chain the export carries ("axis.chain is inside axis, which does
    not export it"). Moved, the loop (x 120 to 168 as built) is over a pilot at x 195 with the carriage at 100mm,
    and clear of it at -100mm."""
    from aicad import reach
    from tests.reach.test_g2b_reach import Block

    class Bench(Assembly):
        def build(self):
            self.axis = Axis().at(20 * mm, 0 * mm, 0 * mm)
            self.block = Block().at(195 * mm, 0 * mm, -40 * mm)

        def checks(self):
            yield reach(self.block.holes, at=self.axis.travel.to(100 * mm), name="over")
            yield reach(self.block.holes, at=self.axis.travel.to(-100 * mm), name="away")

    got = {c.name: c for c in build(Bench()).checks}
    assert got["over"].status == "fail" and got["over"].code == "tool-blocked", got["over"].message
    assert "by axis.chain:" in got["over"].message, got["over"].message
    assert got["away"].status == "pass", got["away"].message


def test_a_trains_export_holds_its_slides_chains():
    """Exported.ported_parts names a Slide's chains; a Train's left out the chains on the slides its links drive."""
    from aicad.core.graph import ModelError

    class Cables(Assembly):
        def build(self):
            self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm)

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
    from aicad.parts import ChainSpec
    from aicad.replies import CUSTOM_BY_KIND

    line = CUSTOM_BY_KIND["drag_chain"][0]
    assert line.startswith("your own: DragChain(spec=ChainSpec("), line
    chain = eval(line.removeprefix("your own: "), {"DragChain": DragChain, "ChainSpec": ChainSpec, "mm": mm})
    assert chain.length.value == pytest.approx(320)  # 150 + π·38 + 2·20, up to whole links
    assert any("load_min=" in x and "load_max=" in x for x in CUSTOM_BY_KIND["foot"]), CUSTOM_BY_KIND["foot"]
