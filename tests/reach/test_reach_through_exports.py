"""reach through exports (A1 spec §4): an exported part's screws reached from the machine above it, the part in the
way named by its path; at= a position of an exported motion, moved in its own assembly's axes; without= an exported
part."""
import pytest

from aicad import Assembly, build, deg, mm, reach
from aicad.core.graph import ModelError
from aicad.kits import mech
from tests.reach.test_reach_positions_and_holes import Block, Roof
from tests.reach.test_reach import Head
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the whole approach


class Covered(Assembly):
    """A block's M3 pilot under a roof 10mm over it, the roof on a slide along its x; all three exported."""

    def build(self):
        self.block = Block()
        self.cover = Roof()
        self.lid = mech.Slide(self.cover, along="+x", range=(0 * mm, 60 * mm))
        for name in ("block", "cover", "lid"):
            self.port(name, getattr(self, name))


def _reach(declare):
    class Bench(Assembly):
        def build(self):
            self.box = Covered().at(100 * mm, 0 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield declare(self)

    [c] = [c for c in build(Bench()).checks if c.name.startswith("reach")]
    return c


def test_the_cover_inside_the_box_blocks_and_is_named_by_its_path():
    c = _reach(lambda b: reach(b.box.block.holes))
    assert c.status == "fail" and c.code == "tool-blocked", c.message
    assert c.name == "reach(box.block.holes)" and "is blocked by box.cover" in c.message, c.message


def test_at_a_position_of_the_boxs_own_slide_clears_it():
    c = _reach(lambda b: reach(b.box.block.holes, at=b.box.lid.to(60 * mm)))
    assert c.status == "pass" and c.name == "reach(box.block.holes) at box.cover at 60mm", c.name
    assert "1 screw reachable at box.cover at 60mm" in c.message, c.message


def test_without_the_exported_cover_it_passes():
    c = _reach(lambda b: reach(b.box.block.holes, without=[b.box.cover]))
    assert c.status == "pass" and c.name == "reach(box.block.holes) without box.cover", c.name
    assert "without box.cover" in c.message, c.message


def test_without_takes_a_part_exported_under_another_name():
    """A1 final fixes (carry-over 20): without= unwraps a part port, as every other entry point does."""

    class Renamed(Covered):
        def build(self):
            super().build()
            self.port("roof", self.cover)

    class Bench(Assembly):
        def build(self):
            self.box = Renamed().at(100 * mm, 0 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield reach(self.box.block.holes, without=[self.box.roof])

    [c] = [c for c in build(Bench()).checks if c.path == "bench"]
    assert c.status == "pass" and c.name == "reach(box.block.holes) without box.cover", (c.name, c.message)


# --- Task 6 fix: a whole sub-assembly in without= or moved by at=, a port through an export --------------------------

class Lid(Assembly):
    """The roof inside a sub-assembly of its own (D1-era: a Slide or without= on a whole child assembly)."""

    def build(self):
        self.roof = Roof()


def _lidded(declare):
    class Box_(Assembly):
        def build(self):
            self.block = Block()
            self.cover = Lid()
            self.lid = mech.Slide(self.cover, along="+x", range=(0 * mm, 60 * mm))

        def checks(self):
            yield declare(self)

    [c] = [c for c in build(Box_()).checks if c.name.startswith("reach")]
    return c


def test_a_sub_assembly_blocks_by_its_parts_path():
    c = _lidded(lambda b: reach(b.block.holes))
    assert c.status == "fail" and "is blocked by cover.roof" in c.message, c.message


def test_without_a_sub_assembly_leaves_out_its_parts():
    c = _lidded(lambda b: reach(b.block.holes, without=[b.cover]))
    assert c.status == "pass" and c.name == "reach(block.holes) without cover", c.message
    assert "without cover:" in c.message, c.message


def test_at_a_slide_of_a_whole_sub_assembly_moves_its_parts():
    c = _lidded(lambda b: reach(b.block.holes, at=b.lid.to(60 * mm)))
    assert c.status == "pass" and "1 screw reachable at cover at 60mm" in c.message, c.message


def test_without_refuses_an_assembly_holding_the_target():
    """E1's rule up the tree: leaving out the box that holds the block leaves out the screws' own part."""
    class Bench(Assembly):
        def build(self):
            self.box = Covered()

    b = Bench()
    b.record()
    with pytest.raises(ModelError, match="leaves out box, which holds the screws it reaches"):
        reach(b.box.block.holes, without=[b.box])


class ExportedHead(Head):
    def build(self):
        super().build()
        self.port("coupler", self.coupler)
        self.port("plate", self.plate)


def test_an_exported_parts_port_is_reached_where_its_sub_assembly_put_it():
    """The head turned 90deg: the coupler's set screw points along world +y, at the exported plate, named by path."""
    class Rig(Assembly):
        def build(self):
            self.head = ExportedHead().at(10 * mm, 0 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield reach([self.head.coupler.set_a])

    [c] = [c for c in build(Rig()).checks if c.name.startswith("reach")]
    assert c.status == "fail" and c.code == "tool-blocked", c.message
    assert c.message.startswith("rig.head.coupler.set_a's") and "is blocked by head.plate" in c.message, c.message
    assert "at (10, 47.25, 4.5)mm" in c.message, c.message


# --- A1 batch fixes (T6 leftovers): a head seated on a part inside the same sub-assembly; any_of over an exported slide

def test_a_head_seats_on_the_plate_it_clamps_inside_the_sub_assembly():
    from tests.reach.test_reach_positions_and_holes import Clamped

    class Exporting(Clamped):
        def build(self):
            super().build()
            self.port("block", self.block)

    class Bench(Assembly):
        def build(self):
            self.box = Exporting().at(100 * mm, 0 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield reach(self.box.block.holes)

    [c] = [c for c in build(Bench()).checks if c.path == "bench"]
    assert c.status == "pass" and "head on box.cover" in c.message, c.message


def test_any_of_over_an_exported_slide():
    from aicad import any_of

    c = _reach(lambda b: reach(b.box.block.holes, at=any_of([b.box.lid.to(0 * mm), b.box.lid.to(60 * mm)])))
    assert c.status == "pass" and "each in one position at least" in c.message, c.message
    assert "at box.cover at 60mm: bench.box.block.holes (1)" in c.message, c.message
    c = _reach(lambda b: reach(b.box.block.holes, at=any_of([b.box.lid.to(0 * mm), b.box.lid.to(5 * mm)])))
    assert c.status == "fail" and "blocked in every position" in c.message, c.message
    assert c.message.endswith("; at box.cover at 5mm: bench.box.block.holes blocked by box.cover"), c.message


def test_the_seat_casts_rays_only_at_units_near_the_screws_axis(monkeypatch):
    """`_seat`'s box prefilter: parts away from the screw's axis are never ray-cast (a deep machine's many parts)."""
    import aicad.hole.kernel.hole_checks as hc
    from tests.reach.test_reach_positions_and_holes import Clamped

    class Far(Roof):
        def build(self):
            from aicad import Box

            self.plate = Box(10 * mm, 10 * mm, 3 * mm).at(200 * mm, 0 * mm, 21.5 * mm)

    class Crowded(Clamped):
        def build(self):
            super().build()
            self.far = Far()

    cast = []

    class Counting(hc.Rays):
        def __init__(self, shape):
            import inspect

            if any(f.function == "_seat" for f in inspect.stack()[1:3]):
                cast.append(shape)
            super().__init__(shape)

    monkeypatch.setattr(hc, "Rays", Counting)
    [c] = [c for c in build(Crowded()).checks if c.name.startswith("reach")]
    assert c.status == "pass" and "head on cover" in c.message, c.message
    assert len(cast) == 1, len(cast)
