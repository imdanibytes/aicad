"""What a part says of its faces is read where the rest of it is: in the tree and in `inspect`'s lines."""
from aicad import Box, Part, mm
from aicad.kits import gdt
from aicad.replies import _own_lines
from aicad.tree import part_tree


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        gdt.datum(self, "A", self.body.bottom)
        gdt.flat(self, self.body.bottom, 0.02 * mm)


def test_a_parts_records_are_in_its_tree_and_its_listing():
    block = Block()
    block.record()
    tree = part_tree(block)
    assert [(r["kind"], r["values"]["target"]) for r in tree["records"]] == [
        ("DatumMark", "block.body.bottom"), ("GeoTolerance", "block.body.bottom")]
    lines = "\n".join(_own_lines(tree, None, 0))
    assert "DatumMark  letter=A target=block.body.bottom" in lines
    assert "GeoTolerance  kind=flat target=block.body.bottom t=0.02" in lines

