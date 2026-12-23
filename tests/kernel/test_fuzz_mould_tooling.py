"""Fuzz mould tooling's invariants: a stepped parting surface's height is its step's on the step's region and the
base's off every region; a drafted block's mould, parted at any height along the pull (flat or with a step), splits
its block into pieces whose volumes and the scaled part's sum to the block's. `ci` profile in the suite;
`--hypothesis-profile=fuzz` for more."""
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Extrude, Part, Shell, Sketch, build, deg, mm
from aicad.kits.formed import Mould, Parting
from aicad.kits.mould.kernel import fab_mould
from aicad.profile import Profile

ABS = Profile(process="mould", material="abs", sections={"mould": {"draft": 1 * deg}})


def _rect(x0, y0, w, h):
    return [(x0 * mm, y0 * mm), ((x0 + w) * mm, y0 * mm), ((x0 + w) * mm, (y0 + h) * mm), (x0 * mm, (y0 + h) * mm)]


cell = st.tuples(st.floats(0.5, 4.5), st.floats(0.5, 4.5), st.floats(-20, 20))  # a step's size in its cell, its height


@given(st.floats(-10, 10), st.lists(cell, min_size=1, max_size=4),
       st.lists(st.tuples(st.floats(-1, 21), st.floats(-1, 6)), min_size=1, max_size=20))
def test_a_stepped_surface_is_each_step_s_height_on_its_region_and_the_base_s_elsewhere(base, cells, points):
    rects = [(5.0 * i, 0.0, w, h, at) for i, (w, h, at) in enumerate(cells)]  # each in its own 5mm cell: disjoint
    p = Parting.stepped(base * mm, steps=[Parting.step(_rect(x, y, w, h), at=at * mm) for x, y, w, h, at in rects])
    for a, b in points:
        inside = [at for x, y, w, h, at in rects if x - 1e-9 <= a <= x + w + 1e-9 and y - 1e-9 <= b <= y + h + 1e-9]
        assert p.height(a, b) == (inside[0] if inside else base)


class Block(Part):
    w, d, h, hollow = 40.0, 30.0, 20.0, False

    def build(self):
        self.block = Extrude(Sketch.rect(self.w * mm, self.d * mm), self.h * mm, taper=2 * deg)
        if self.hollow:
            self.inside = Shell(self.block.start, 2 * mm)


@settings(deadline=None)
@given(st.floats(20, 60), st.floats(20, 60), st.floats(8, 30), st.floats(0, 1), st.booleans(), st.booleans())
def test_the_pieces_and_the_scaled_part_fill_the_block(w, d, h, at, stepped, hollow):
    cut = at * h
    if stepped:  # a step over the +x third, 3mm above the plane: a riser through the part
        parting = Parting.stepped(cut * mm, steps=[Parting.step(_rect(w / 6, -d, w, 2 * d), at=(cut + 3) * mm)])
    else:
        parting = cut * mm
    part = type("B", (Block,), {"w": w, "d": d, "h": h, "hollow": hollow,
                                "mould": Mould.two_plate("+z", parting=parting)})()
    tool = fab_mould.pieces(build(part, ABS).built, ABS)
    assert not tool.failed and all(p.shape is not None for p in tool.pieces)
    total = sum(p.volume for p in tool.pieces) + fab_mould._volume(tool.part)
    block = fab_mould._volume(tool.block)
    assert abs(total - block) <= 1e-3 * block, (total, block, [(p.name, p.volume) for p in tool.pieces])
