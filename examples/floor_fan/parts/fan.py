"""16-inch (Ø392mm) oscillating standing floor fan.

Intake
- Purpose: floor-standing cooling fan with manual vertical pitch tilt (-10deg to +20deg), telescoping column height
  (0 to 250mm extension), and continuous ~81deg horizontal oscillation driven by a 5rpm geared motor (given).
- Carries / loads: self-weight (~6kg, dominated by cast-iron base ballast) carried down through OuterPole, BaseCover,
  and BaseWeight onto 5 rated EPDM feet on the floor; rotor aerodynamic torque (~55mN·m at 1200rpm) reacted into
  MotorMount bulkhead; oscillating head inertia reacted through dual 608 bearings into NeckBase and InnerPole (assumed).
- Finish / style: conventional domestic 16in pedestal fan — 16-spoke chromed formed-wire guards, continuous front-sliding
  ABS bezel trim band (`GuardRim` retained by 4 spring clips), bullet motor cowling, front pole control pod with 5
  buttons, domed weighted base (assumed).
- Constraints: multi-process (mould ABS, cast grey iron, CNC 6061/brass, bought steel tubes/guards/motors/bearings),
  no external library changes; every clearance, fit, fastener length, reach, oscillation sweep, tip stability, and
  build order proved by aicad (assumed).

Options
- Weighted cast-iron base ballast (`lib/stand.py`, chosen) vs. unweighted all-ABS base
  (`variants/stand_unweighted.py`), from `aicad compare lib/stand.py --option "unweighted variants/stand_unweighted.py"`:
  - `stand`: `ok`, `410 x 410 x 943mm`, `8330.79g` (CG `z = 98.98mm`), 11 parts, `16/16` checks. Full fan:
    `11415.20g`, CG `(0.11, -13.20, 357.74)mm`, tip angle `21.11deg`, IEC 60335-2-80 10deg margin `75.00mm` (PASS >20mm).
  - `unweighted`: `ok`, `410 x 410 x 943mm`, `3180.65g` (CG `z = 233.09mm`), 11 parts, `7/7` checks. Full fan:
    `6265.06g`, CG `(0.20, -24.05, 638.55)mm`, tip angle `11.27deg`, IEC 60335-2-80 10deg margin `14.64mm` (FAIL <20mm).
  - Why chosen: the 5.15kg cast grey-iron ballast lowers the full fan's CG by 280.8mm and adds +60.4mm of 10deg tip margin.
- Four-bar crank-rocker oscillation (chosen: continuous unidirectional 5rpm motor, smooth sinusoidal dwell, >=44.2deg
  transmission angle, exact analytical synthesis) vs. direct stepper swing (rejected: needs homing/endstops and
  adds controller cost).

Checklists (evidence)
- designing-an-object: intake recorded above; two options compared with `aicad compare`; one Part per physical piece
  with explicit `process`/`material`; `load=` on `BaseCover.feet_seat`/`pole_seat`, `OuterPole.base`, `NeckBase.pivot_top`,
  `PivotWasher`, and `Yoke.osc_seat`; verified via `aicad run verify` (heavy); sizes measured with `aicad measure`
  (`bbox = 436 x 410 x 1296mm`, `mass = 11415.2g`, rotor Ø392mm class).
- building-mechanisms: bought-in catalogue parts (`DcMotor("42BLF02")`, `DcMotor(spec=OSC_MOTOR)`, `BallBearing("608")`,
  `Rod`, `Foot(spec=FAN_FOOT)`); `MotorMount` follows `nema_motor.face(17)` card; `mech.turns_ok` on `Spin` (rotor),
  `Swing` (tilt -10..+20deg), and `Linkage` (oscillate 0..360deg crank -> ±40.55deg); `mech.drives_ok` on both 42BLF02
  and OSC_24V_5RPM; `mech.transmission_ok` >=40deg (44.2deg actual); `reach()` on flange bolts, control pod screws,
  motor shell screws, and osc-motor screws.
- fitting-parts: every hole sized from its mating part (`hole.clearance`, `hole.tapped`, `hole.bore`, `hole.pilot`,
  `fit()`); `608` housing shoulder Ø18mm checked between `shaft_shoulder_max` (12.2mm) and `housing_shoulder` (20mm);
  every `screw_fits` passes with narrow `allow("short-engagement")` only on lightly loaded static RearGuard M4x8 screws
  (5.0mm engaged in 6mm 6061 bulkhead).
- machining-parts & moulding/casting: CNC 6061/brass parts (`NeckBase`, `PivotWasher`, `DragLink`, `Crank`, `Yoke`,
  `MotorMount`) pass with 0 CNC warnings; cast grey-iron `BaseWeight` passes with 0 cast warnings (2deg draft, 3mm
  inside fillets, machined top/bottom); moulded ABS parts (`Rotor`, `BaseCover`, `ControlPod`, `HeightCollar`,
  `MotorShell`, `TiltKnob`) use 1.5-2deg draft and narrow justified `allow()`s only for straight short core pins,
  ground D-bore core pin, stepped fan-rotor parting surface, fused button caps, and OCCT fillet limits on pitched roots /
  curved U-slot exit.
- working-to-a-standard: `MotorMount` calls `self.follows(nema_motor.face(17), ...)`, and `Fan.checks()` enforces
  IEC 60335-2-80 10deg inclined-plane stability.
"""
import math

from aicad import (
    Angle, Assembly, Length, build_order, buy, centre_of_mass, check, deg, mm, no_interference, rpm, s,
)
from aicad.kits import mech, structure
from aicad.kits.mech import Rod

from lib.specs import (
    AX, AY, BASE_COVER_H, BASE_FOOT_COUNT, BASE_FOOT_H, BASE_FOOT_R, BETA0_DEG, DEFAULT_EXTENSION, G_Y,
    INNER_STICKOUT_BASE, L_DRAG, NECK_HEADROOM, OUTER_POLE_H, PHI0_DEG, R_CRANK,
)
from lib.head import Head
from lib.neck import Crank, DragLink, NeckBase, PivotWasher
from lib.stand import Stand


class Fan(Assembly):
    """Complete 16in oscillating standing floor fan with height extension, tilt, and crank-phase parameters."""

    extension: Length = DEFAULT_EXTENSION * mm
    tilt: Angle = 0 * deg
    crank: Angle = 0 * deg

    def build(self):
        z_pivot_mm = BASE_FOOT_H + BASE_COVER_H + OUTER_POLE_H + INNER_STICKOUT_BASE + self.extension.value + NECK_HEADROOM
        z_pivot = z_pivot_mm * mm
        self.stand = Stand(extension=self.extension)
        self.neck_base = NeckBase()
        self.head = Head(tilt=self.tilt)
        self.osc_crank = Crank()
        self.drag_link = DragLink()
        self.pivot_shaft = Rod(8 * mm, length=46 * mm)
        self.pivot_washer = PivotWasher()
        self.anchor_pin = Rod(5 * mm, length=19 * mm)
        self.crank_pin = Rod(5 * mm, length=16 * mm)

        self.osc = mech.Linkage(
            self.neck_base,
            [
                mech.LinkPin(
                    "pivot", self.neck_base, (0, 0), self.head, (0, 0), d=8 * mm,
                    bolt=[self.pivot_shaft, self.pivot_washer],
                ),
                mech.LinkPin("anchor", self.neck_base, (AX, AY), self.drag_link, (0, 0), d=5 * mm, bolt=self.anchor_pin),
                mech.LinkPin("crank_pin", self.head, (0, G_Y), self.osc_crank, (0, 0), d=6 * mm),
                mech.LinkPin(
                    "rod_crank", self.osc_crank, (R_CRANK, 0), self.drag_link, (L_DRAG, 0), d=5 * mm,
                    bolt=self.crank_pin,
                ),
            ],
            drive="crank_pin",
            range=(0 * deg, 360 * deg),
            at=self.crank,
            normal="+z",
            origin=(0 * mm, 0 * mm, z_pivot),
            guess={
                self.osc_crank: (0.0, G_Y, PHI0_DEG * deg),
                self.drag_link: (AX, AY, BETA0_DEG * deg),
            },
            name="oscillate",
        )
        self.osc.place()

        self.pivot_shaft.at(0 * mm, 0 * mm, (z_pivot_mm - 12.0) * mm)
        self.pivot_washer.at(0 * mm, 0 * mm, z_pivot)
        au, av = self.osc.pin_point("anchor")
        self.anchor_pin.at(au * mm, av * mm, (z_pivot_mm - 10.0) * mm)
        cu, cv = self.osc.pin_point("rod_crank")
        self.crank_pin.at(cu * mm, cv * mm, (z_pivot_mm + 1.0) * mm)

        self.port("osc", self.osc)

    def checks(self):
        yield no_interference(self.neck_base, self.stand)
        yield mech.turns_ok(self, self.osc)
        yield mech.transmission_ok(self.osc, "anchor", between=("pivot", "rod_crank"), least=40 * deg)
        yield mech.drives_ok(self.head.osc_drive, self.osc, speed=5 * rpm, accel=0.5 * s)
        yield structure.feet_ok(self)

        # IEC 60335-2-80 10deg inclined-plane tip stability (inscribed polygon radius of the 5 feet)
        cx, cy, cz = centre_of_mass(self)
        r_inscribed = BASE_FOOT_R * math.cos(math.pi / BASE_FOOT_COUNT)
        r_cg = math.hypot(cx.value, cy.value)
        margin = r_inscribed - (r_cg + cz.value * math.tan(math.radians(10.0)))
        tip_deg = math.degrees(math.atan2(max(0.0, r_inscribed - r_cg), cz.value))
        yield check(
            f"IEC 60335-2-80 10deg tip stability margin > 20mm (margin={margin:.1f}mm, tip angle={tip_deg:.1f}deg)",
            margin > 20.0,
        )

        # Oscillation sweep range and symmetry
        psis = [self.osc.pose(self.head, a * deg)[2] for a in range(0, 361, 5)]
        lo, hi = min(psis), max(psis)
        span = hi - lo
        yield check(
            f"oscillation sweep >= 78deg and symmetric within 1deg ({lo:.2f}deg to {hi:.2f}deg, span {span:.2f}deg)",
            span >= 78.0 and abs(lo + hi) < 1.0,
        )

        yield buy("DIN 6799 E-clip Ø5mm", 2, why="retains AnchorPin and CrankPin in DragLink")
        yield buy("DIN 6799 E-clip Ø8mm", 1, why="retains PivotShaft above upper 608 bearing")
        yield buy("ISO 4026 M3x5 set screw", 1, why="locks Crank onto OSC_24V_5RPM D-shaft flat")
        yield buy("ISO 4762 M5x8 socket screw", 1, why="clamps NeckBase socket onto InnerPole")
        yield buy("24V DC power adapter + mains cord + harness", 1, why="powers 42BLF02 fan motor and OSC_24V_5RPM")
        yield build_order(self, base=self.stand)


__main_part__ = Fan
