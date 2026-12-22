"""Head housing and pivot parts: CNC 6061 Yoke (608 bearing barrel, tilt clevis ears, smooth oscillation motor shelf),
CNC 6061 MotorMount (single filleted tongue/spine/rear-tab chassis, NEMA 17 bulkhead for DcMotor 42BLF02), moulded ABS
MotorShell (drafted bullet cowling with tapered front-opening U-slot), and moulded ABS TiltKnob."""
import math

from aicad import (
    Cylinder, Datum, Extrude, Fillet, Holes, M3, M3_FLAT, M4, M6, Part, Revolve, Sketch, deg, hole, mm, polar,
)
from aicad.cards import nema_motor
from aicad.kits.mech import B608

from lib.specs import BULKHEAD_R, BULKHEAD_T, BULKHEAD_Z, FAN_Y, G_Y, TILT_Z

MOTOR_CARD = nema_motor.face(17)
SHELL_LEN = 88.5           # mm: z_f = -39.5..+49.0 (inside rear face at z_f = -36.0)
SHELL_WALL = 3.5           # mm


class Yoke(Part):
    """CNC 6061 oscillating yoke in Head frame (z=0 is Z_PIVOT, pivot O=(0,0), OscMotor axis G=(0, G_Y))."""

    process, material = "cnc", "aluminium_6061"

    def build(self):
        self.barrel = Cylinder(16.0 * mm, 30.0 * mm).at(0 * mm, 0 * mm, 4.0 * mm)
        # Single smooth 12mm shelf z = 22..34: R=21 semicircular nose at O=(0,0), straight sides x=±21 to y=96
        # (rounded R=4 rear corners), giving 8mm edge margin on all four OscMotor M3 holes with no step corner.
        self.arm_level = Datum.offset(self.origin, 22.0 * mm)
        arm_sketch = (
            Sketch.path(start=(21.0 * mm, 0 * mm))
            .line_to((21.0 * mm, (G_Y + 21.0) * mm))
            .fillet(4.0 * mm)
            .line_to((-21.0 * mm, (G_Y + 21.0) * mm))
            .fillet(4.0 * mm)
            .line_to((-21.0 * mm, 0 * mm))
            .arc_to((21.0 * mm, 0 * mm), center=(0 * mm, 0 * mm), ccw=True)
            .close()
        )
        self.arm = Extrude(arm_sketch.on(self.arm_level), 12.0 * mm)
        # Bearing through bore (Ø18 leaves Ø20 housing shoulder for 608 outer ring) and both 608 press seats
        self.barrel_bore = Holes(18.0 * mm).through(self.barrel.top)
        self.lo_seat = Holes(hole.bore(B608, fit="press"), 7.0 * mm).through(self.barrel.bottom)
        self.hi_seat = Holes(hole.bore(B608, fit="press"), 7.0 * mm).through(self.barrel.top)
        # Oscillation motor pilot clearance and 4 x M3 mounting holes (driven from below)
        self.osc_pilot_frame = Datum.frame(at=(0 * mm, G_Y * mm, 34.0 * mm), normal="+z")
        self.osc_pilot_bore = Holes(14.0 * mm).through(self.osc_pilot_frame)
        self.osc_screws_frame = Datum.frame(at=(0 * mm, G_Y * mm, 22.0 * mm), normal="-z")
        self.osc_screws = Holes(
            hole.clearance(M3),
            at=[(-13.0 * mm, -13.0 * mm), (13.0 * mm, -13.0 * mm), (13.0 * mm, 13.0 * mm), (-13.0 * mm, 13.0 * mm)],
        ).through(self.osc_screws_frame)
        # Two tilt clevis ears standing on the flat z=34 shelf (z = 34..64, pivot axis at z = TILT_Z = 50)
        ear_h = TILT_Z - 34.0
        ear_sketch = (
            Sketch.path(start=(-14.0 * mm, 0 * mm))
            .line_to((14.0 * mm, 0 * mm))
            .line_to((14.0 * mm, ear_h * mm))
            .arc_to((-14.0 * mm, ear_h * mm), center=(0 * mm, ear_h * mm), ccw=True)
            .close()
        )
        self.ear_l_frame = Datum.frame(at=(-14.0 * mm, 0 * mm, 34.0 * mm), normal="-x")
        self.ear_r_frame = Datum.frame(at=(14.0 * mm, 0 * mm, 34.0 * mm), normal="+x")
        self.ear_l = Extrude(ear_sketch.on(self.ear_l_frame), 6.0 * mm)
        self.ear_r = Extrude(ear_sketch.on(self.ear_r_frame), 6.0 * mm)
        self.tilt_l_frame = Datum.frame(at=(-20.0 * mm, 0 * mm, TILT_Z * mm), normal="-x")
        self.tilt_r_frame = Datum.frame(at=(20.0 * mm, 0 * mm, TILT_Z * mm), normal="+x")
        self.tilt_clear = Holes(hole.clearance(M6)).through(self.tilt_l_frame)
        self.tilt_tap = Holes(hole.tapped(M6)).through(self.tilt_r_frame)

        self.tilt_axis_frame = Datum.frame(at=(0 * mm, 0 * mm, TILT_Z * mm), normal="-x")
        self.port("bearing_lo_seat", self.lo_seat)
        self.port("bearing_hi_seat", self.hi_seat)
        osc_seat = self.port("osc_seat", self.arm.end, load="down")
        self.allow(
            "port-obstructed",
            on=osc_seat,
            reason="OscMotor mounts at y=56.5..93.5 on the rear half of the shelf, 42.5mm clear of the clevis ears "
                   "at y=-14..14",
        )
        self.port("osc_screws", self.osc_screws)
        self.port("tilt_axis", self.tilt_axis_frame)
        self.port("tilt_clear", self.tilt_clear)


class MotorMount(Part):
    """CNC 6061 internal chassis in FanUnit frame ((0,0,0)=tilt pivot, +z=airflow, +y=up, +x=right)."""

    process, material = "cnc", "aluminium_6061"

    def build(self):
        # Single 27.5mm-wide filleted side-profile Extrude combining tilt tongue, spine, and 8mm rear shell tab.
        # On normal="+x" frame at (-13.75, 0, 0): u = y_f, v = z_f, n = +x_f (0.25mm per-side clevis gap in Yoke ears).
        self.tongue_frame = Datum.frame(at=(-13.75 * mm, 0 * mm, 0 * mm), normal="+x")
        chassis_sketch = (
            Sketch.path(start=(86.0 * mm, -36.0 * mm))
            .line_to((24.0 * mm, -36.0 * mm))
            .line_to((24.0 * mm, -14.0 * mm))
            .fillet(3.0 * mm)
            .line_to((0 * mm, -14.0 * mm))
            .arc_to((0 * mm, 14.0 * mm), center=(0 * mm, 0 * mm), ccw=False)
            .line_to((24.0 * mm, 14.0 * mm))
            .fillet(3.0 * mm)
            .line_to((24.0 * mm, 50.0 * mm))
            .line_to((36.0 * mm, 50.0 * mm))
            .line_to((36.0 * mm, -28.0 * mm))
            .fillet(3.0 * mm)
            .line_to((86.0 * mm, -28.0 * mm))
            .close()
        )
        self.chassis = Extrude(chassis_sketch.on(self.tongue_frame), 27.5 * mm)
        self.bulkhead = Cylinder(BULKHEAD_R * mm, BULKHEAD_T * mm).at(
            0 * mm, FAN_Y * mm, (BULKHEAD_Z - BULKHEAD_T) * mm
        )
        # NEMA 17 motor interface on front bulkhead
        self.pilot = Holes(MOTOR_CARD.pilot_hole()).through(self.bulkhead.top)
        self.motor_screws = Holes(
            hole.clearance(M3_FLAT, seat="countersink"), at=MOTOR_CARD.pattern()
        ).through(self.bulkhead.top)
        self.follows(MOTOR_CARD, pilot=self.pilot, holes=self.motor_screws)
        # Three M4 taps holding RearGuard centre plate (clear of the 42x42 motor body)
        self.guard_taps = Holes(hole.tapped(M4), at=polar(3, 30.0 * mm, start=90 * deg)).through(self.bulkhead.top)
        # Tilt bolt clearance bore through tongue at (0, 0, 0)
        self.tilt_bore_frame = Datum.frame(at=(-13.75 * mm, 0 * mm, 0 * mm), normal="-x")
        self.tilt_bore = Holes(hole.clearance(M6)).through(self.tilt_bore_frame)
        # Two M4 rear shell-mounting taps at y_f = 50 and 80 (FAN_Y ± 15) through 8mm rear tab
        self.shell_taps_frame = Datum.frame(at=(0 * mm, FAN_Y * mm, -36.0 * mm), normal="-z")
        self.shell_taps = Holes(hole.tapped(M4), at=[(0 * mm, -15.0 * mm), (0 * mm, 15.0 * mm)]).through(
            self.shell_taps_frame
        )
        self.motor_seat_frame = Datum.frame(at=(0 * mm, FAN_Y * mm, (BULKHEAD_Z - BULKHEAD_T) * mm), normal="-z")
        self.port("motor_seat", self.motor_seat_frame)
        self.port("guard_seat", self.bulkhead.top)
        self.port("shell_taps", self.shell_taps)
        self.port("tilt_bore", self.tilt_bore)


class MotorShell(Part):
    """Moulded ABS bullet cowling, pulled along own +z (placed with axis='-z' so open front meets bulkhead at z=49)."""

    process, material = "mould", "abs"

    def build(self):
        self.axial = Datum.axial("+z")
        # 1.5deg draft on outer and inner walls; open rim R=48.5..52.0; inner rear wall at z_s=85.0 (z_f=-36.0).
        profile = (
            Sketch.path(start=(48.5 * mm, 0 * mm))
            .line_to((BULKHEAD_R * mm, 0 * mm), key="rim")
            .line_to((49.6 * mm, SHELL_LEN * mm), key="outer")
            .fillet(8.0 * mm)
            .line_to((0 * mm, SHELL_LEN * mm), key="rear")
            .line_to((0 * mm, (SHELL_LEN - SHELL_WALL) * mm), key="inner_rear")
            .line_to((46.3 * mm, (SHELL_LEN - SHELL_WALL) * mm), key="inner_flat")
            .fillet(2.0 * mm)
            .close()
        )
        self.body = Revolve(profile.on(self.axial))
        # Tapered front-opening rounded U-slot on +y_s (= FanUnit -y downward) clearing MotorMount's spine (x=±13)
        self.slot_frame = Datum.frame(at=(0 * mm, 46.0 * mm, 0 * mm), normal="-z")
        self.slot = Extrude(
            Sketch.slot(42.0 * mm, 36.0 * mm, along="v").on(self.slot_frame), 66.0 * mm, cut=True, taper=2 * deg
        )
        self.allow(
            "mould-inside-corner",
            on=self.slot,
            reason="bottom of the tapered U-slot through the 3.5mm wall is filleted 1mm in the mould; OCCT Fillet "
                   "leaves sliver corners where the round meets the curved inner/outer shell walls",
        )
        # Rear mounting screw holes matching MotorMount.shell_taps (0, ±15)
        self.rear_frame = Datum.frame(at=(0 * mm, 0 * mm, SHELL_LEN * mm), normal="+z")
        self.rear_screws = Holes(
            hole.clearance(M4), at=[(0 * mm, -15.0 * mm), (0 * mm, 15.0 * mm)]
        ).through(self.rear_frame)
        self.allow(
            "mould-core-pin",
            on=self.rear_screws,
            reason="short 3.5mm through M4 clearance holes formed by straight core pins",
        )
        # Eight axial cooling vents on R=30mm avoiding the vertical rear_tab (|x| >= 17.2mm > 13mm)
        vent_pts = [
            (30.0 * math.cos(math.radians(a)) * mm, 30.0 * math.sin(math.radians(a)) * mm)
            for a in (35, 65, 115, 145, 215, 245, 295, 325)
        ]
        self.vents = Holes(7.0 * mm, at=vent_pts).through(self.rear_frame)
        self.cored(self.vents, core="axial rear cooling-vent shut-off pins")
        self.port("front_rim", self.body.side["rim"])
        self.port("rear_screws", self.rear_screws)


class TiltKnob(Part):
    """Moulded ABS 5-lobed ergonomic tilt-clamp knob placed on the -x side of Yoke's tilt bolt."""

    process, material = "mould", "abs"

    def build(self):
        from aicad import Loft

        # Two-section Loft gives clean ~2deg draft on the 5-lobed Fourier profile (OCCT tapered spline fails).
        self.top_level = Datum.offset(self.origin, 18.0 * mm)
        self.body = Loft([
            Sketch.fourier(16.0 * mm, cos={5: 2.5 * mm}),
            Sketch.fourier(15.37 * mm, cos={5: 2.4 * mm}).on(self.top_level),
        ])
        self.top_round = Fillet(2.0 * mm, edges_of=self.body.end)
        self.bore = Holes(hole.clearance(M6)).through(self.body.end)
        self.allow(
            "mould-core-pin",
            on=self.bore,
            reason="M6 through bore formed by straight core pin in knob boss",
        )
        self.port("base", self.body.start)
