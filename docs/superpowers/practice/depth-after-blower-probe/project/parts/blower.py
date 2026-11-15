"""A centrifugal blower for a small fume extractor: a 120mm backward-curved impeller in a printed spiral volute,
driven by a bought 24V brushless motor.

Intake
- purpose: move fume-laden air from a soldering bench through a 40 x 40mm duct (given)
- impeller about 120mm across, 12 to 16 backward-curved blades, hub disc, front shroud with a round eye (given)
- a spiral volute, a bell-mouth inlet, a square outlet flange for a 40 x 40mm duct with four screw holes (given)
- two printable halves joined by screws, a motor mount on the back half (given)
- PETG, 0.4mm nozzle, 250 x 250mm bed (given)
- the motor: a 24V BLDC with a 5mm D-shaft, the 42BLF01 (26W, 4000rpm rated; aicad catalog 42blf01) (given: a
  real ~24V motor with a 5mm shaft; the model assumed)
- running at 4000rpm (assumed): tips at 25m/s
- the operating point (assumed, an Euler estimate): pressure coefficient psi 1.0 on rho u2^2/2 (backward blades,
  0.9 to 1.1), so 0.38kPa; flow coefficient 0.15 on pi D2 b2 u2, so 0.023m3/s (82m3/h); 50% efficiency: 17W at the
  shaft, 0.041N.m at 4000rpm

Options
- the impeller: one piece (a support-filled print) or a wheel and a glued shroud (chosen: impeller.py)
- the housing split: through the axis or across it (chosen: across, at z 12: housing.py)
- the motor: a NEMA 17 stepper (a 5mm D shaft too, but a stepper is no fan motor: 1000rpm useful, noisy) or the
  42BLF01 BLDC (chosen: 4000rpm rated, 24V, the same 31mm M3 square, a catalogue torque line for drives)

Checks answered (aicad build parts/blower.py: 23 checks pass)
- clearance: turns(wheel) proves the whole turn by the revolved envelope (closest: the shroud to the bell-mouth's
  nozzle, 1.96mm); the tips 6mm from the scroll and 5.98mm from the cut-off's nose (gap checks, >= 1.5mm given)
- screws: screw_fits M3x8 into the motor's 4.5mm taps (4.0mm engaged), M3x18 into the front half's inserts
  (6.0 of 6.7mm); reach of both set screws with a ball-end key with the front half and shroud off (build_order
  glues the shroud on after); insert walls 3.09mm (lugs) and 1.68mm (hub) >= 1.6mm
- balance: the impeller's centre of mass 2.4um off the axis (G6.3 allows 15um at 4000rpm), the two set screws
  and inserts opposite each other (aicad weighs neither: counted by hand in the check)
- printing: min_wall and max_overhang pass on every printed part; the back half prints back face down, the front
  half and the shroud front face down (print_direction), the wheel disc down; each fits the 250mm bed (221 x 206mm)
- motor: drives(motor) 1.02x at 4000rpm with the fan-law drag (tight: the 42BLF02 doubles the margin)
- not done: no bed chamfer (see housing.py); no fillets at the blade roots (the blades are 2mm, a 1mm fillet
  would narrow the passages at the root, and nothing aicad checks bends them)

Axes: the motor's face at z 0, its shaft along +z; the impeller turns right-handed about +z (anticlockwise seen
from the front); the outlet points +y.
"""
from aicad import Assembly, build_order, buy, step_note, centre_of_mass, check, gap, ball_key, hypot, mass, mm, N, reach, rpm, s, screw_fits
from aicad.catalog import M3
from aicad.kits import mech
from aicad.parts import DcMotor

from parts.housing import SPLIT, BackHalf, FrontHalf
from parts.impeller import BLADE_H, DISC_T, GROOVE, Shroud, Wheel

WHEEL_Z = SPLIT                          # the wheel's disc back, 12mm in front of the motor's face
SHROUD_Z = WHEEL_Z + DISC_T + BLADE_H    # 30.5


class Blower(Assembly):
    def build(self):
        self.motor = DcMotor("42BLF01")
        self.back = BackHalf()
        self.front = FrontHalf()
        self.wheel = Wheel().at(0 * mm, 0 * mm, WHEEL_Z)
        self.shroud = Shroud().at(0 * mm, 0 * mm, SHROUD_Z)

    def spin(self):
        return mech.Spin(self.wheel, about=self.motor.shaft, symmetry=12, carried=[self.shroud])

    def checks(self):
        # the back half, the motor screwed on from inside, the wheel on its shaft (set screws through the open eye),
        # the shroud glued onto the blades' tops in place, the front half last
        yield build_order(self, order=[self.back, self.motor, self.wheel, self.shroud, self.front])
        yield step_note(self.wheel, "push the wheel onto the shaft, its bore's flat to the shaft's flat, until the disc "
                        "is 12mm off the motor's face; tighten both M3x8 set screws (1.5mm ball-end key, tilted out "
                        "of the eye)")
        yield step_note(self.shroud, "glue the shroud onto the blades' tops, each in its groove",
                        how="2-part epoxy (or PETG-rated CA) in every groove; clamp flat until set")
        # (the joint's screws and inserts and the motor's screws are listed by their screw_fits checks)
        yield buy("M3 heat-set insert, 5.7mm (Ruthex RX-M3x5.7)", 2, why="the hub's set screws")
        yield buy("M3x8 set screw, cup point, ISO 4026", 2, why="the hub on the shaft (one on its flat)")
        yield buy("M3x12 screw, washer and nut", 4, why="the 40 x 40 duct's flange to the outlet's")
        yield buy("2-part epoxy, 5 minute", 1, unit="tube", why="the shroud onto the blades")
        yield mech.turns_ok(self, self.spin())
        yield gap(self.wheel.tip, self.back.scroll, at_least=1.5 * mm, name="tip to the scroll (back)")
        yield gap(self.wheel.tip, self.front.scroll, at_least=1.5 * mm, name="tip to the scroll (front)")
        yield gap(self.wheel.tip, self.front.nose, at_least=1.5 * mm, name="tip to the cut-off")
        yield gap(self.shroud.tip, self.front.nose, at_least=1.5 * mm, name="shroud to the cut-off")
        yield screw_fits(M3, 8 * mm, through=self.back.motor_holes, into=self.motor.screws)
        yield screw_fits(M3, 18 * mm, through=self.back.joint_holes, into=self.front.inserts)
        yield mech.drives_ok(self.motor, self.spin(), speed=4000 * rpm, accel=2 * s,
                             drag=mech.FanLaw(0.041 * N * mm * 1000, at=4000 * rpm,
                                              source="Euler estimate: psi 1.0, phi 0.15, 50% (the docstring)"))
        # the set screw is tightened with the front half off (the shroud already glued on): a ball-end key tilted
        # out of the eye over the shroud (a straight radial key meets the blades: each blade wraps 51deg, the pitch 30)
        yield reach([self.wheel.set, self.wheel.set2], tool=ball_key(size=1.5), without=[self.front, self.shroud])
        # balance: ISO 21940-11 grade G6.3 (fans): e = 6.3mm/s / omega, 15um at 4000rpm. centre_of_mass counts the
        # printed bodies; the brass inserts and steel set screws have no body, so their moment is added by hand:
        # each pair alike and opposite, the screw on the flat sitting 0.5mm deeper (typical masses: an M3 x 5.7
        # heat-set insert 0.45g (Ruthex), an M3x8 set screw 0.35g (ISO 4026 steel))
        x, y, _z = centre_of_mass(self.wheel, self.shroud)
        m = mass(self.wheel) + mass(self.shroud)
        brass = 0.35 * 0.5 / m.value * mm          # g.mm over g: the flat side's screw 0.5mm nearer the axis
        e = hypot(x, y + brass)
        yield check(f"impeller's centre of mass within G6.3's 15um of the axis at 4000rpm (ISO 21940-11), its "
                    f"set screws counted: {e}", e <= 0.015 * mm)
