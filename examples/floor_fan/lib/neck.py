"""Oscillation neck base and CNC-machined 6061/brass four-bar linkage parts, built in their own linkage planes
(z=0 is Z_PIVOT for NeckBase; PivotWasher, DragLink, and Crank have z=0 at their bottoms and are stacked by Fan)."""
import math

from aicad import Box, Cylinder, Datum, Extrude, Holes, M3, M5, Part, Sketch, fit, hole, mm

from lib.specs import A_ARM, AX, AY, INNER_POLE_OD, L_DRAG, R_CRANK

NECK_SOCKET_R = 21.0
NECK_ANCHOR_R = 10.0
NECK_PLATE_T = 15.0        # z = -15..0
NECK_SOCKET_H = 50.0       # z = -65..-15
DRAG_W = 14.0
DRAG_T = 6.0
CRANK_W = 15.0
CRANK_T = 6.0


def _anchor_plate_sketch() -> Sketch:
    """Smooth G1-tangent teardrop profile enclosing circle (0, 0, R=21) and circle (AX, AY, R=10)."""
    r1, r2, d = NECK_SOCKET_R, NECK_ANCHOR_R, A_ARM
    ex, ey = AX / d, AY / d
    px, py = -ey, ex
    c = (r1 - r2) / d
    s = math.sqrt(1.0 - c * c)
    nL = (c * ex + s * px, c * ey + s * py)
    nR = (c * ex - s * px, c * ey - s * py)
    p1L = (r1 * nL[0] * mm, r1 * nL[1] * mm)
    p2L = ((AX + r2 * nL[0]) * mm, (AY + r2 * nL[1]) * mm)
    p2R = ((AX + r2 * nR[0]) * mm, (AY + r2 * nR[1]) * mm)
    p1R = (r1 * nR[0] * mm, r1 * nR[1] * mm)
    return (
        Sketch.path(start=p1R)
        .line_to(p2R, key="side_r")
        .arc_to(p2L, center=(AX * mm, AY * mm), ccw=True, key="anchor_arc")
        .line_to(p1L, key="side_l")
        .arc_to(p1R, center=(0 * mm, 0 * mm), ccw=True, key="pivot_arc")
        .close()
    )


class NeckBase(Part):
    """CNC 6061 stationary ground link of the oscillation four-bar; socket clamps onto InnerPole top."""

    process, material = "cnc", "aluminium_6061"

    def build(self):
        self.socket = Cylinder(NECK_SOCKET_R * mm, (NECK_SOCKET_H + 2.0) * mm).at(
            0 * mm, 0 * mm, -(NECK_SOCKET_H + NECK_PLATE_T) * mm
        )
        self.plate_level = Datum.offset(self.origin, -NECK_PLATE_T * mm)
        self.plate = Extrude(_anchor_plate_sketch().on(self.plate_level), NECK_PLATE_T * mm)
        # Flat machined pad on back (+y) of socket for the M5 clamping set screw
        self.clamp_pad = Box(14 * mm, 8 * mm, 14 * mm).at(0 * mm, 18.5 * mm, -47.0 * mm)
        # Bottom slip bore for Ø28 InnerPole (z = -65..-19, clears InnerPole top at -20 by 1mm)
        self.pole_bore = Holes(fit(INNER_POLE_OD * mm, "clearance"), 46.0 * mm).through(self.socket.bottom)
        # Central Ø8 pivot shaft press bore (z = 0..-12, 7mm solid web above pole bore)
        self.pivot_bore = Holes(hole.bore(8 * mm, fit="press"), 12.0 * mm, at=[(0 * mm, 0 * mm)]).through(
            self.plate.end
        )
        # Anchor Ø5 pin press bore at (AX, AY) (z = 0..-10)
        self.anchor_frame = Datum.frame(at=(AX * mm, AY * mm, 0 * mm), normal="+z")
        self.anchor_bore = Holes(hole.bore(5 * mm, fit="press"), 10.0 * mm).through(self.anchor_frame)
        # M5 set-screw hole clamping the socket onto InnerPole
        self.clamp_tap = Holes(hole.tapped(M5)).through(self.clamp_pad.back)
        self.pivot_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("pivot_top", self.pivot_frame, load="down")
        self.port("socket_seat", self.socket.bottom)


class PivotWasher(Part):
    """CNC brass spacer washer separating NeckBase top (z=0) from the lower 608 inner race (z=4)."""

    process, material = "cnc", "brass"

    def build(self):
        self.body = Cylinder(6.0 * mm, 4.0 * mm)
        self.bore = Holes(8.2 * mm).through(self.body.top)
        self.port("bottom", self.body.bottom, load="up")
        self.port("top", self.body.top, load="down")


class DragLink(Part):
    """CNC 6061 four-bar coupler bar joining AnchorPin (0, 0) to CrankPin (L_DRAG, 0) at z=+2..+8 above Z_PIVOT."""

    process, material = "cnc", "aluminium_6061"

    def build(self):
        self.level = Datum.offset(self.origin, 2.0 * mm)
        self.bar = Extrude(
            Sketch.slot((L_DRAG + DRAG_W) * mm, DRAG_W * mm).on(self.level, offset=((L_DRAG / 2.0) * mm, 0 * mm)),
            DRAG_T * mm,
        )
        self.bores = Holes(
            fit(5 * mm, "close"), at=[(-L_DRAG / 2.0 * mm, 0 * mm), (L_DRAG / 2.0 * mm, 0 * mm)]
        ).through(self.bar.end)
        self.port("anchor", self.bar.start)


class Crank(Part):
    """CNC 6061 oscillation crank driven by OscMotor Ø6 shaft at (0, 0), carrying CrankPin at (R_CRANK, 0) at z=+10..+16."""

    process, material = "cnc", "aluminium_6061"

    def build(self):
        self.level = Datum.offset(self.origin, 10.0 * mm)
        self.bar = Extrude(
            Sketch.slot((R_CRANK + CRANK_W) * mm, CRANK_W * mm).on(self.level, offset=((R_CRANK / 2.0) * mm, 0 * mm)),
            CRANK_T * mm,
        )
        # Ø6.5mm set-screw-locked clearance bore around OscMotor's Ø6mm shaft (0.25mm radial clearance > 2*SLACK
        # 0.20mm so swept.py's mesh-tier envelope proves 360deg Linkage rotation without deep OCCT bisection)
        self.shaft_bore = Holes(6.5 * mm, at=[(-R_CRANK / 2.0 * mm, 0 * mm)]).through(self.bar.end)
        self.pin_bore = Holes(hole.bore(5 * mm, fit="press"), at=[(R_CRANK / 2.0 * mm, 0 * mm)]).through(self.bar.end)
        # M3 set-screw tap on the hub side (-y) locking onto OscMotor's D-flat in assembly
        self.set_frame = Datum.frame(at=(0 * mm, -(CRANK_W / 2.0) * mm, (10.0 + CRANK_T / 2.0) * mm), normal="-y")
        self.set_tap = Holes(hole.tapped(M3), 4.5 * mm).through(self.set_frame)
        self.port("bottom", self.bar.start)
