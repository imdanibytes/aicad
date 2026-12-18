"""The head: its casting, the gasket under it, the ten cam caps and their twenty bolts, the sixteen valve guides and seat
inserts pressed into it, the sixteen follower trains in them (each valve, bucket, retainer and collets, stood on its
lobe at `crank_angle`: the engine's cam drives lift them) and their sixteen springs (each a `mech.SpringBetween` from
its pocket's floor to its retainer, drawn at the train's lift and re-solved at every pose that lifts it), and the
four chambers' spaces (`ChamberSpace`,
a measuring solid, never made). In the engine's axes: the gasket on the block's deck, the head on the gasket. The
ten head bolts that hold it to the block are the engine's own children (`parts/engine.py`): they join two of its
sub-assemblies (each one's thread in the block's tap a found thread relation)."""
from aicad import M6, Angle, Assembly, deg, mm, screw_fits
from aicad.kits import mech
from aicad.parts import Screw, ScrewPlug, SealingRing, screw_plug, sealing_ring
from model.dims import (
    CAM_Z,
    CYL_X,
    EXHAUST_HEAD_D,
    HEAD_Z,
    INTAKE_HEAD_D,
    cam_s,
    cam_y,
    valve_line,
    valve_point,
    valves,
)
from model.head.cam_cap import CamCap
from model.head.chamber_space import ChamberSpace
from model.head.dims import (
    CAP_BOLT,
    CAP_BOLT_DY,
    CAP_H,
    HEAD_FRONT,
    HEAD_REAR,
    OIL_DY,
    OIL_PLUG,
    OIL_RISER,
    OIL_Z,
    SADDLES,
    TOP_Z,
    oil_side_y,
)
from model.head.head_casting import HeadCasting
from model.head.head_gasket import HeadGasket
from model.head.seat_insert import SeatInsert
from model.head.valve_guide import ValveGuide
from model.valvetrain.assembly import ExhaustValveSet, IntakeValveSet
from model.valvetrain.valve_spring import ValveSpring
from model.valvetrain.dims import (
    CAM_RATIO,
    EXHAUST_TIMING,
    GUIDE_L,
    GUIDE_PROUD,
    INTAKE_TIMING,
    THROAT,
    lash,
    spring_seat_s,
)
from model.valvetrain.exhaust_camshaft import ExhaustCamshaft
from model.valvetrain.intake_camshaft import IntakeCamshaft


def train_s(side: int, j: int, crank: float) -> float:
    """Where follower train `j` of a side (its bucket's face) stands along its valve's axis at crank angle `crank`
    (deg): the cam's axis less where the drive stands it from the axis, its lobe's `reach` (the kit's: the base circle
    out by the lift or the lash) with the cam at its tie's angle to the crank. The one copy is the kit's, which the
    engine's cam drive stands it at too (`mech.CamDrive`, checked: `linkage-pose`); the drive, made later in the
    engine's build(), cannot place a train inside this sub-assembly itself (#88)."""
    shaft, timing = (IntakeCamshaft, INTAKE_TIMING) if side > 0 else (ExhaustCamshaft, EXHAUST_TIMING)
    return cam_s(side) - shaft.spec.lobes[j].reach(CAM_RATIO * crank + timing, lash=lash(side))


class Head(Assembly):
    crank_angle: Angle = 0 * deg  # the engine's crank angle: where the cams stand the follower trains

    def build(self):
        self.casting = HeadCasting()
        self.gasket = HeadGasket()
        # the front caps run on through the front wall's slots over the shafts (`CamCap`'s nose), to the cover's face
        front = {"nose": (SADDLES[0][0] - SADDLES[0][1] / 2 - HEAD_FRONT) * mm, "rise": (TOP_Z - CAM_Z - CAP_H) * mm}
        self.cam_caps = [CamCap(width=w * mm, **(front if i == 0 else {})).at(x * mm, cam_y(side) * mm, CAM_Z * mm)
                         for side in (1, -1) for i, (x, w) in enumerate(SADDLES)]
        self.cap_bolts = [Screw("ISO 4017 M6", length=CAP_BOLT * mm).at(x * mm, (cam_y(side) + dy) * mm,
                                                                           (CAM_Z + CAP_H) * mm, axis="-z")
                          for side in (1, -1) for x, _ in SADDLES for dy in (CAP_BOLT_DY, -CAP_BOLT_DY)]
        for side, key in ((1, "intake"), (-1, "exhaust")):
            _, (uy, uz) = valve_line(side)
            axis = (0.0, uy, uz)
            head_d = INTAKE_HEAD_D if side > 0 else EXHAUST_HEAD_D
            setattr(self, f"{key}_seats", [
                SeatInsert(head_d=head_d * mm, throat=THROAT[key] * mm).at(
                    *(c * mm for c in valve_point(i, k, side, 0.0)), axis=axis) for i, k in valves()])
            bottom = spring_seat_s(side) + GUIDE_PROUD - GUIDE_L
            setattr(self, f"{key}_guides", [
                ValveGuide().at(*(c * mm for c in valve_point(i, k, side, bottom)), axis=axis) for i, k in valves()])
            # the follower trains (bucket, valve, retainer, collets) in their guides, each where its lobe stands it:
            # the engine's cam drives lift them (#76.2)
            train = IntakeValveSet if side > 0 else ExhaustValveSet
            setattr(self, f"{key}_valves", [
                train().at(*(c * mm for c in valve_point(i, k, side, train_s(side, j, self.crank_angle.value))),
                           axis=axis) for j, (i, k) in enumerate(valves())])
            # each spring between its pocket's floor and its train's retainer
            setattr(self, f"{key}_springs", [
                ValveSpring(getattr(self.casting, f"{key}_spring_{j + 1}"), getattr(self, f"{key}_valves")[j].spring)
                for j in range(len(valves()))])
        self.chambers = [ChamberSpace().at(x * mm, 0 * mm, HEAD_Z * mm) for x in CYL_X]
        # the oil galleries' plugs: each gallery's end mouth (the intake's at the rear, the exhaust's at the front)
        # and each cross drilling's side mouth
        spec = screw_plug(OIL_PLUG)
        ring = sealing_ring(spec.ring)
        s = ring.s.value
        mouths = []
        for side, (rx, _) in ((1, OIL_RISER[0]), (-1, OIL_RISER[1])):
            gy = cam_y(side) + side * OIL_DY
            x0, out = (HEAD_REAR, 1.0) if rx > 0 else (HEAD_FRONT, -1.0)
            mouths.append(((x0 + out * s, gy, OIL_Z), "-x" if out > 0 else "+x"))
            mouths.append(((rx, side * (oil_side_y() + s), OIL_Z), "-y" if side > 0 else "+y"))
        self.oil_rings = [SealingRing(ring.name).at(*(c * mm for c in p), axis=a) for p, a in mouths]
        self.oil_plugs = [ScrewPlug(spec.name).at(*(c * mm for c in p), axis=a) for p, a in mouths]
        for key in ("in", "ex"):
            for i in range(len(SADDLES)):
                name = f"cam_feed_{key}_{i + 1}"
                self.port(name, getattr(self.casting, name))
        for name in ("intake", "exhaust"):
            for j in range(len(valves())):
                self.port(f"{name}_valve_{j + 1}", getattr(self.casting, f"{name}_valve_{j + 1}"))
        self.port("face", self.casting.face)
        self.port("casting", self.casting)  # the engine's checks reach its bolt holes (the head bolts' screw_fits)

    def checks(self):
        n = len(SADDLES)
        for i, cap in enumerate(self.cam_caps):
            side = "in" if i < n else "ex"
            yield screw_fits(M6, CAP_BOLT * mm, through=cap.bolts,
                             into=getattr(self.casting, f"cap_taps_{side}_{i % n + 1}"))
        yield mech.fits_ok(self)  # the guides and seat inserts pressed in (s6 in H7)
