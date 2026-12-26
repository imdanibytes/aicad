"""`Propeller`: a propeller's body, a hub with a hole for the motor's shaft and its blades, each skinned through its own
sections. Pure Python: never imports OCP or `aicad.kernel`."""
import math

from aicad.core.features import Cylinder, Extrude
from aicad.core.datums import Datum
from aicad.core.freeform import Skin
from aicad.core.graph import ModelError
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, mm
from aicad.kits.aero.wash import Wash
from aicad.kits.propeller.blade_shape import BladeShape

INTO_HUB = 0.6  # of the hub's radius: where a blade's root starts, so the two are one body
RINGS_OUT = 12
FLANGE = 1.0  # mm of hub over and under the blades' roots
WALL = 2.0  # mm: the least hub left round the hole


class Propeller(Part):
    """`propeller.Propeller(shape=propeller.shape(...), hole=6 * mm)`: it turns about its z axis and its thrust points
    along +z; its underside sits at z 0 on the motor (port `seat`; `axis` on the axis there, `nose` on top). `hole` is
    for the motor's shaft or its adapter's thread."""

    shape: BladeShape = BladeShape(160.0, 20.0, 2, (10.0, 40.0, 80.0), (15.0, 18.0, 6.0), (40.0, 14.0, 8.0), (0.16, 0.1, 0.09))
    hole: Length = 6 * mm

    def build(self):
        shape = self.shape
        if not isinstance(shape, BladeShape):
            raise ModelError("propeller.Propeller(shape=) takes a propeller.shape(thrust=, diameter=, speed=) or a BladeShape "
                             "of your own", code="bad-feature-args", source=self._source)
        if self.hole.value > shape.hub - 2 * WALL:
            raise ModelError(f"propeller.Propeller: a {self.hole} hole leaves under {WALL:g}mm of wall in a hub {shape.hub:g}mm "
                             f"across: propeller.shape(hub=)", code="bad-feature-args", source=self._source)
        inner, outer = INTO_HUB * shape.hub / 2, shape.diameter / 2
        root = shape.section(shape.hub / 2)
        low, high = root[:, 1].min(), root[:, 1].max()
        lift = FLANGE - low
        self.hub = Cylinder(shape.hub / 2 * mm, (high - low + 2 * FLANGE) * mm)
        radii = [inner] + [shape.hub / 2 + (outer - shape.hub / 2) * math.sin(math.pi / 2 * k / RINGS_OUT)
                           for k in range(RINGS_OUT + 1)]
        hand = -1 if shape.clockwise else 1
        for i in range(shape.blades):
            turn = 2 * math.pi * i / shape.blades
            c, s = math.cos(turn), math.sin(turn)
            rings = [[((r * c - hand * t * s) * mm, (r * s + hand * t * c) * mm, (lift + z) * mm)
                      for t, z in shape.section(max(r, shape.hub / 2))] for r in radii]
            setattr(self, f"blade{i}", Skin(rings))
        self.through = Extrude(Sketch.circle(self.hole / 2).on(self.hub.top), (high - low + 3 * FLANGE) * mm, cut=True)
        self.port("seat", self.hub.bottom)
        self.port("nose", self.hub.top)
        self.axis_frame = Datum.frame(normal="+z")
        self.port("axis", self.axis_frame)

    def in_air(self) -> list:
        """What the aero kit reads of it: the air it drives down, from the blades' disc."""
        shape = self.shape
        return [Wash(shape.diameter / 2, (0.0, 0.0, float(FLANGE - shape.section(shape.hub / 2)[:, 1].min())))]


__all__ = ["Propeller"]
