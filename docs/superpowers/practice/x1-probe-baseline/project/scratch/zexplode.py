"""Probe X1: Z axis (router.x.z) exploded by hand.

Stage.build() copied with each child pulled back from its seat, opposite to the way on that
`aicad build scratch/zplain.py --only build_order` reports (build_order's "along" per step, in Z's
own frame). Joint-placed children get the difference from their parent as a joint offset. The
checks are switched off: the parts overlap nothing real, they are only a picture.

ZExplodedView places it as on the machine: Z's +x (its travel, the motor's end) up, its +z (the
plate's side) toward the front (-y).
"""
from aicad import *
from aicad.kits import mech
from aicad.parts import (ONSRUD_63_620, BallNut, BallScrew, Carriage, Coupler, EndMillSpec, EndSupport, Nema, Rail,
                         Spindle, EndMill)

from lib.router_parts import BORE_Z, CAP_X, COLLET, ClampCap, cradle_x
from lib.stage import COUPLER_TURN, TRENCH_DEPTH
from parts.router import NOSE, ZStage

# where each child is pulled to, in Z's own frame (x along the travel, z out of the bed), mm, against its way on:
# the build order's step and "along" in the comment
D = {
    "bed": (0, 0, 0),             # 1  along -z (the base it sits on: X's plate)
    "rails": (0, 0, 35),          # 2,3 along -z
    "carr_minus": (-150, 0, 0),    # 4,5 carriages[2], [0]: along +x, on from the rail's -x end
    "carr_plus": (210, 0, 0),     # 6,7 carriages[3], [1]: along -x, on from the rail's +x end
    "plate": (0, 0, 140),         # 8  along -z, onto the carriages
    "bk": (0, 0, 70),             # 9  along -z, into the trench
    "screw": (-110, 0, 70),       # 10 along +x, into the BK10
    "nut": (-175, 0, 140),        # 11 along +x, onto the screw and into the plate's boss (below the plate)
    "bf": (-160, 0, 70),          # 12 along +x, onto the screw's free end
    "coupler": (80, 0, 70),       # 13 along -x, onto the screw's motor tip
    "spindle": (0, 0, 250),       # 14 along -z, into the cradle, cutter in its collet
    "cap_b": (0, 0, 340),         # 15 along -z
    "cap_a": (0, 0, 340),         # 16 along -z
    "mplate": (190, 0, 70),       # 17 along -x, onto the bed's end
    "motor": (290, 0, 70),        # 18 along -x, onto its plate (turned 180deg on its screws)
}


def mm3(v):
    return tuple(c * mm for c in v)


def rel(a, b):
    return tuple(x - y for x, y in zip(D[a], D[b]))


class ZExploded(ZStage):
    pos: Length = -40 * mm
    end_mill: EndMillSpec = ONSRUD_63_620

    def build(self):
        lay = self.layout()
        self.bed = self.make_bed(lay)
        mx, my, mz = mm3(D["mplate"])
        self.mplate = self.make_motor_plate(lay).at(mx, my, mz)
        r = mm3(D["rails"])
        self.rails = Rail("MGN12", self.rail_len).at_each(
            [Pose(-self.rail_len / 2 + r[0], y + r[1], r[2]) for y in (self.rail_y, -self.rail_y)])
        poses = []
        for sy in (-1, 1):
            for sx in (-1, 1):
                d = mm3(D["carr_minus"] if sx < 0 else D["carr_plus"])
                poses.append(Pose(self.pos + sx * self.cs / 2 + d[0], sy * self.rail_y + d[1], d[2]))
        self.carriages = Carriage("MGN12H").at_each(poses)
        p = mm3(D["plate"])
        self.plate = self.make_plate().at(self.pos + p[0], p[1], p[2])
        b = mm3(D["bk"])
        self.bk = EndSupport("BK10").at(lay["x_bk"] + b[0], b[1], -TRENCH_DEPTH + b[2], turn=-90 * deg)
        self.screw = BallScrew("SFU1204", self.screw_len)
        # anchor frames (aicad inspect): bk.shoulder n -x u -y v +z; screw.float_shoulder n -x u -y v +z;
        # screw.motor_tip n +x u +y v +z; plate.flange_seat n -x u -y v +z; plate.saddle n -x u -y v +z
        dx, dy, dz = rel("screw", "bk")
        joint(self.bk.shoulder, self.screw.shoulder, offset=mm3((-dy, dz, -dx)))
        self.bf = EndSupport("BF10")
        dx, dy, dz = rel("bf", "screw")
        joint(self.screw.float_shoulder, self.bf.shoulder, offset=mm3((-dy, dz, -dx)))
        self.nut = BallNut("SFU1204")
        dx, dy, dz = rel("nut", "plate")
        joint(self.plate.flange_seat, self.nut.flange, offset=mm3((-dy, dz, -dx)))
        self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
        dx, dy, dz = rel("coupler", "screw")
        joint(self.screw.motor_tip, self.coupler.seat_b, offset=mm3((dy, dz, dx)), turn=COUPLER_TURN)
        self.motor = Nema(23, model=self.model)
        dx, dy, dz = rel("motor", "coupler")
        # coupler.seat_a: n +x u -z v +y
        joint(self.coupler.seat_a, self.motor.shaft_tip, offset=mm3((-dz, dy, dx)), turn=self.motor_turn)
        # extras (ZStage's), pulled
        self.spindle = Spindle("DC52_500W", nose=NOSE)
        dx, dy, dz = rel("spindle", "plate")
        joint(self.plate.saddle, self.spindle.clamp, offset=mm3((-dy, dz, -dx)))
        self.cutter = EndMill(spec=self.end_mill, collet=COLLET, insert=self.insert)
        joint(self.spindle.nut, self.cutter.nut)
        cx = self.pos + cradle_x(self.cutter)
        a, bb = mm3(D["cap_a"]), mm3(D["cap_b"])
        self.cap_a = ClampCap().at(cx - CAP_X + a[0], a[1], BORE_Z + a[2])
        self.cap_b = ClampCap().at(cx + CAP_X + bb[0], bb[1], BORE_Z + bb[2])

    def checks(self):
        return iter(())


class ZExplodedView(Assembly):
    """Z exploded, turned as it stands on the machine: its travel up, its plate toward the viewer at -y."""

    def build(self):
        self.z = ZExploded().at(0 * mm, 0 * mm, 0 * mm, axis="-y", turn=90 * deg)


__main_part__ = ZExplodedView
