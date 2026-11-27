"""A core plug: a pressed steel cup (an expansion plug, ISO/SAE J1271 class) closing one of the water jacket core's
print holes, pressed into its bore. Bought. Its own axes: its rim's face at z 0, the cup's bottom toward +z (into the
bore)."""
from aicad import Cylinder, Extrude, Length, Part, Sketch, mm


class CorePlug(Part):
    process = "none"
    material = "steel"
    d: Length = 32 * mm
    depth: Length = 7 * mm
    wall: Length = 1.2 * mm

    def build(self):
        self.cup = Cylinder(self.d / 2, self.depth)
        self.inside = Extrude(Sketch.circle(self.d / 2 - self.wall).on(self.cup.start), self.depth - self.wall, cut=True)

    @property
    def designation(self) -> str:
        return f"core plug, cup type, {self.d.value:g}mm, zinc-plated steel"
