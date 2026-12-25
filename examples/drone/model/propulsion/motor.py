"""The motor, T-Motor's AIR2216II KV920, as it stands on its mount: a bought part."""
import math

from aicad import M3, Cylinder, Datum, Holes, Part, hole, mm
from aicad.kits import circuit
from model.propulsion.specs import HOVER_AMPS, HOVER_HEATS
from model.power.leads import SOLDERED

BODY_D, BODY_H = 27.8, 33.0  # MAD's 2216 V1.0: T-Motor publishes no drawing of the AIR2216II (assumed the same, as its size is)
SCREWS_R = 8.0
LEAD_Z = 5.0                 # its wires leave its foot


class Motor(Part):
    """Its foot at z 0, its axis along z, its lead toward -x. The bell turns about the foot; both are drawn as one body."""

    process, material = "none", "motor_2216"  # 64g with its wires by its maker, less the nut: project.toml has its density
    designation = "T-Motor AIR2216II KV920 brushless motor, with its 6mm propeller adapter"
    source = "store.tmotor.com/goods.php?id=1220"

    def build(self):
        self.body = Cylinder(BODY_D / 2 * mm, BODY_H * mm)
        self.adapter = Cylinder(3 * mm, 17 * mm).on(self.body.top)
        r = SCREWS_R / math.sqrt(2)
        self.screw_holes = Holes(hole.tapped(M3), at=[(u * r * mm, v * r * mm) for u in (-1, 1) for v in (-1, 1)],
                                 depth=5 * mm).through(self.body.bottom)
        self.shaft_at = Datum.frame(at=(0 * mm, 0 * mm, BODY_H * mm))
        self.port("shaft", self.shaft_at)
        self.port("foot", self.body.bottom)
        self.port("nose", self.body.top)
        self.lead_at = Datum.frame(at=(-BODY_D / 2 * mm, 0 * mm, LEAD_Z * mm), normal="-x")
        self.port("lead", self.lead_at, hardware=SOLDERED)
        # what it takes from the battery, hovering, and the share of that it turns to heat rather than to the propeller
        self.takes = circuit.CurrentDraw(amps=HOVER_AMPS, heats=HOVER_HEATS)
