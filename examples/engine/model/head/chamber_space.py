"""A combustion chamber's space as a solid: the pent roof the head's casting is cut to (`pent_roof`, the same
features), standing on the head's face. A `Tool` that cuts nothing and is never made (no BOM line, left out of
export and render): it is placed in each chamber so the chamber's volume is measured from a solid
(`aicad measure parts/engine.py "volume(engine.head.chambers[0])"`), which the compression ratio's check reads
against (tests/examples/test_engine.py). Its own axes: the bore's axis, the head's face at z 0."""
from aicad import Tool
from model.head.head_casting import pent_roof


class ChamberSpace(Tool):
    bought = False

    def build(self):
        pent_roof(self, "space", 0.0, 0.0, cut=False)
