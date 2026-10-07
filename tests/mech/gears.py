"""Test parts for the gear tests (G1 Tasks 3-6): a gear, a ring, and the
distance between two placed children, measured by OCCT directly."""
from OCP.BRepExtrema import BRepExtrema_DistShapeShape

from aicad import Extrude, Length, Part, Sketch, mm
from aicad.kits import mech


class Gear(Part):
    spec: mech.GearSpec = mech.GearSpec(20, 1.5 * mm)
    width: Length = 5 * mm

    def build(self):
        self.teeth = Extrude(mech.gear_sketch(self.spec), self.width)


class Ring(Part):
    spec: mech.GearSpec = mech.GearSpec(60, 1.5 * mm, internal=True)
    width: Length = 5 * mm

    def build(self):
        self.body = Extrude(Sketch.circle(self.spec.root_d / 2 + 5 * mm), self.width)
        self.teeth = Extrude(mech.ring_sketch(self.spec).on(self.body.end), cut=True)


def distance(result, a: str, b: str) -> float:
    d = BRepExtrema_DistShapeShape(result.built.children[a].shape, result.built.children[b].shape)
    return d.Value()
