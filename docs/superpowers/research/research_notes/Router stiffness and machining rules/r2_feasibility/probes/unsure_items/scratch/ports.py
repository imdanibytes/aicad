"""Where an HFS5-4040 placed .at(..., axis="+x") puts its slot ports (scratch, for the weak-router probe)."""
from aicad import Assembly, mm
from aicad.parts import Extrusion


class A(Assembly):
    def build(self):
        self.beam = Extrusion("HFS5-4040", length=465 * mm).at(-235 * mm, 0 * mm, 0 * mm, axis="+x")


__main_part__ = A
