"""reach through exports (A1 spec §4): an exported part's screws reached from the machine above it, the part in the
way named by its path; at= a position of an exported motion, moved in its own assembly's axes; without= an exported
part."""
from aicad import Assembly, build, deg, mm, reach
from aicad.kits import mech
from tests.reach.test_g2b_reach import Block, Roof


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
