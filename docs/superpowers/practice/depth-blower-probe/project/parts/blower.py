"""A centrifugal blower for a small fume extractor: a printed impeller in a printed two-piece volute, on a
bought 24V BLDC motor.

Intake
- purpose: draws fume-laden air in through a bell mouth and pushes it out a 40 x 40mm duct (given).
- made: three PETG prints on a 250 x 250mm bed (given): the impeller, the volute's back and front halves.
- bought: the motor, a 42BLF01-class 24V BLDC, 42mm square, 47mm long, Ø5 shaft with a flat, four M3 on a
  31mm square, Ø22 pilot (assumed: aicad's catalogue has no BLDC, so it is placed as a NEMA 17 frame of that
  length with its own source); 13 M3 heat-set inserts (7 lugs, 4 on the outlet flange, 2 in the hub),
  4 ISO 10642 M3x8 for the motor, 7 ISO 4762 M3x20 joining the halves, 2 M3x5 set screws (ISO 4026) in the hub.
- turning: counterclockwise seen from the inlet (+z); the blades lean back against it (given).
- clearances: the impeller's tips 4mm from the cut-off and more round the scroll (given: at least 1.5mm).

Options
- the volute split across the axis into two trays (chosen; see parts/housing.py).
- a scroll split along its outlet (two side shells): rejected, both shells would print with the curved scroll
  wall as an overhanging roof.
"""
import dataclasses

from aicad import (M3, M3_FLAT, Assembly, buy, centre_of_mass, check, deg, gap, joint, mass, mm, no_interference,
                   screw_fits)
from aicad.kits import mech
from aicad.parts import Nema, nema

from parts.housing import BackHalf, FrontHalf
from parts.impeller import Impeller

BLDC = dataclasses.replace(
    nema(17), length=47 * mm,
    source="a 42BLF01-class 24V BLDC (42 x 42 x 47mm, 4000rpm, 26W, Ø5 x 24mm shaft with a flat, 4 x M3 on a "
           "31mm square, Ø22 x 2 pilot): typical of the 42BLF series' drawings; check your motor's")


class Blower(Assembly):
    def build(self):
        self.back = BackHalf()
        self.front = FrontHalf()
        self.motor = Nema(spec=BLDC)
        joint(self.back.motor_seat, self.motor.face)
        self.impeller = Impeller().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)  # the bore's flat onto the shaft's (+y)
        self.spin = mech.Swing(self.impeller, about=self.motor.shaft, range=(0 * deg, 30 * deg),
                               rides=[self.motor])  # the shaft is part of the motor body: it turns with the hub

    def checks(self):
        yield no_interference(self.impeller, self.back)
        yield no_interference(self.impeller, self.front)
        yield no_interference(self.impeller, self.motor)
        yield no_interference(self.back, self.front)
        yield no_interference(self.motor, self.back)
        yield gap(self.impeller.rim, self.back.scroll, at_least=1.5 * mm)
        yield gap(self.impeller.rim, self.back.tongue, at_least=1.5 * mm)
        yield gap(self.impeller.shroud_rim, self.front.scroll, at_least=1.5 * mm)
        yield gap(self.impeller.shroud_rim, self.front.tongue, at_least=1.5 * mm)
        yield gap(self.impeller.disc_back, self.back.floor, at_least=1.5 * mm)
        yield gap(self.impeller.shroud_front, self.front.throat_lip, at_least=1.5 * mm)
        # one blade pitch (25.7deg) and a little more: the wheel repeats every pitch, and the full 360deg sweep
        # did not finish in 25 minutes (a stuck point)
        yield mech.turns_ok(self, self.spin, steps=4)
        yield screw_fits(M3_FLAT, 8 * mm, through=self.back.motor_screws, into=self.motor.screw_holes)
        yield screw_fits(M3, 20 * mm, through=self.front.lug_screws, into=self.back.lug_inserts)
        com = centre_of_mass(self.impeller)
        off_axis = (com[0].to(mm) ** 2 + com[1].to(mm) ** 2) ** 0.5
        yield check(f"impeller's centre of mass within 0.01mm of the axis (balance; it is {off_axis:.4f}mm)",
                    off_axis <= 0.01)
        yield buy("M3x5 set screw, ISO 4026, cup point", 2, why="holds the impeller's hub on the shaft's flat")
        yield buy("M3 heat-set inserts (M3_HEATSET) for the outlet flange and the hub (the lugs' 7 are counted by the fab pack)", 6,
                  why="the duct's 4 flange screws, the 7 lug screws and the set screw thread into them")


__main_part__ = Blower
