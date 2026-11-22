"""The oil pickup: a steel flange on the pump housing's foot (an O-ring face gland round its port), the tube bent down
and back along the sump's floor, and the strainer's cup over the floor's well (its mesh not drawn: its mouth is the
oil's opening). Bought with its strainer, as a brazed assembly. In the engine's axes."""
from aicad import (
    M6,
    Cylinder,
    Datum,
    Extrude,
    Holes,
    Part,
    Revolve,
    Sketch,
    Spine,
    Sweep,
    hole,
    mm,
)
from model.dims import SUMP_Z
from model.frames import auto, axial, pattern
from model.lubrication.dims import (
    PICKUP_D,
    PICKUP_WALL,
    PICKUP_Y,
    PORT_D,
    PORT_X,
    STRAINER,
    STRAINER_D,
)
from model.lubrication.pump import PICKUP_BOLTS, PICKUP_GLAND

FLANGE_T = 5.0
BEND = 22.0             # the tube's bends' centreline radius (mandrel bent)
RUN_Z = -100.0          # the tube's run back along x, under the counterweights' 62mm
CUP_H = 10.0


def path() -> list:
    sx, sy, sz = STRAINER
    top = SUMP_Z - FLANGE_T
    return [(PORT_X, PICKUP_Y, top + 0.5), (PORT_X, PICKUP_Y, RUN_Z), (sx, sy, RUN_Z), (sx, sy, sz + CUP_H - 2.0)]   # its bore's end below the
    # cup's inside top: open into the cup


class Pickup(Part):
    process = "none"
    material = "steel"

    def build(self):
        top = SUMP_Z - FLANGE_T
        self.plane_at = at = Datum.frame(at=(PORT_X * mm, PICKUP_Y * mm, top * mm), normal="+z")
        self.flange = Extrude(Sketch.slot(60 * mm, 24 * mm, along="v").on(at), FLANGE_T * mm)
        spine = Spine.lines([tuple(c * mm for c in p) for p in path()], bend=BEND * mm)
        self.tube = Sweep(Sketch.circle(PICKUP_D / 2 * mm), spine)
        sx, sy, sz = STRAINER
        self.cup = Cylinder(STRAINER_D / 2 * mm, CUP_H * mm).at(sx * mm, sy * mm, sz * mm)
        self.cup_inside = Holes((STRAINER_D - 3) * mm, depth=(CUP_H - 1.5) * mm).through(
            auto(self, sx, sy, sz, '-z'))
        self.bore = Sweep(Sketch.circle((PICKUP_D / 2 - PICKUP_WALL) * mm), spine, cut=True)
        self.port_hole = Holes(PORT_D * mm).through(auto(self, PORT_X, PICKUP_Y, SUMP_Z, '+z'))
        self.gland = Revolve(PICKUP_GLAND.section(0 * mm).on(axial(self, '+z', PORT_X, PICKUP_Y, SUMP_Z)), cut=True)
        # drilled from the flange's underside, where the bolts' heads seat
        bolt_holes_at_f, bolt_holes_at_o = pattern(self, "bolt_holes_at", (0, 0, top), '-z',
            [(PORT_X, PICKUP_Y + dy, top) for dy in PICKUP_BOLTS])
        self.bolt_holes = Holes(hole.clearance(M6), at=bolt_holes_at_o).through(bolt_holes_at_f)
        self.port("mouth", auto(self, sx, sy, sz, '-z'))

    @property
    def designation(self) -> str:
        return f"oil pickup, Ø{PICKUP_D:g} tube, Ø{STRAINER_D:g} strainer"
