"""reach at several positions together (R1 batch 6, the Task 10 review's follow-up): `combine` gives a unit inside a
sub-assembly another position moves (an axis' carriage on a gantry) that sub-assembly's motion with its own, as
`mech`'s grid does since b78c6d0f: the kernel gives a unit's own motion precedence over its sub-assembly's, so the
gantry's alone was dropped."""
import pytest

from aicad import Assembly, build, mm, reach
from aicad.kits import mech
from tests.reach.test_reach_positions_and_holes import Block, Roof
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the whole approach


class Carrier(Assembly):
    """A roof on a slide of its own along x, exported."""

    def build(self):
        self.cover = Roof()
        self.lid = mech.Slide(self.cover, along="+x", range=(0 * mm, 60 * mm))
        self.port("travel", self.lid)


class Gantry(Assembly):
    """A block's M3 pilot at the origin; the carrier 60mm off along -x and -y, on a slide along y: its roof is over
    the pilot only with the carrier 60mm along y and the roof 60mm along its own x."""

    at_y, at_x, flip = 60, 60, False

    def build(self):
        self.block = Block()
        self.carrier = Carrier().at(-60 * mm, -60 * mm, 0 * mm)
        self.y = mech.Slide(self.carrier, along="+y", range=(0 * mm, 60 * mm))

    def checks(self):
        both = [self.y.to(self.at_y * mm), self.carrier.travel.to(self.at_x * mm)]
        yield reach(self.block.holes, at=both[::-1] if self.flip else both, name="r")


def _reach(**attrs):
    [c] = [c for c in build(type("G", (Gantry,), attrs)()).checks if c.name == "r"]
    return c


@pytest.mark.parametrize("flip", [False, True])
def test_a_part_with_a_slide_of_its_own_inside_a_moved_sub_assembly_moves_with_both(flip):
    c = _reach(flip=flip)
    assert c.status == "fail" and c.code == "tool-blocked" and "by carrier.cover; fix: " in c.message, c.message
    assert _reach(at_x=0, flip=flip).status == "pass" and _reach(at_y=0, flip=flip).status == "pass"


def test_a_bought_parts_bare_hole_is_named_by_its_path_not_its_repr():
    """Audit m7: reach on a bought part's bare hole (a spec of your own naming no screw) printed
    `<aicad.core.features.Holes object at 0x...>`: it names the Holes by path and kind, and the field to give."""
    import dataclasses

    from aicad.core.graph import ModelError
    from aicad.kits.mech import EndSupport, screw_data

    holes = EndSupport(spec=dataclasses.replace(screw_data.BK10, screw=None)).record().holes
    with pytest.raises(ModelError) as exc:
        reach(holes)
    message = exc.value.message
    assert "object at" not in message and "got end_support.holes (Holes(6.6mm), no hole spec)" in message, message
    assert "holds no screw" in message and "EndSupportSpec(..., screw=M6)" in message, message
