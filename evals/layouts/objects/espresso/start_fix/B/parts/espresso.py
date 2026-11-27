"""A single-boiler home espresso machine."""
from aicad import Assembly, buy, check, gap, mm, no_interference
from aicad.kits import fluid, mech
from aicad.parts import electrics_ok

from model.case.assembly import Case
from model.electrics.assembly import Electrics
from model.electrics.cable import Cable
from model.dims import PIPE_ID, SEAT_D, TANK_SEAT_GAP, TOP_Z
from model.group.assembly import Group
from model.hydraulics.assembly import Hydraulics
from model.hydraulics.dims import LID_T, TANK_FLANGE_T
from model.portafilter.assembly import Portafilter


class Espresso(Assembly):
    def build(self):
        self.case = Case()
        self.hydraulics = Hydraulics()
        self.group = Group()
        self.portafilter = Portafilter()
        self.electrics = Electrics()
        # the live path: inlet (fused) - power switch - pressurestat - thermostat - element; the pump off the switch
        self.cable = [
            Cable((self.electrics.line, self.electrics.switch_line)),
            Cable((self.electrics.switch_load, self.hydraulics.pressurestat_line)),
            Cable((self.hydraulics.pressurestat_load, self.electrics.thermostat_line)),
            Cable((self.electrics.thermostat_load, self.hydraulics.element_supply)),
            Cable((self.hydraulics.pump_supply, self.electrics.switch_load)),
            # the protective earth, every conductor to the stud
            Cable((self.electrics.inlet_pe, self.electrics.stud), earth=True),
            Cable((self.hydraulics.element_pe, self.electrics.stud), earth=True),
            Cable((self.hydraulics.shell_pe, self.electrics.stud), earth=True),
            Cable((self.hydraulics.pump_pe, self.electrics.stud), earth=True),
        ]

    def checks(self):
        yield from electrics_ok(self)
        # nothing stands inside anything else (the wires are laid straight between terminals, not routed: they are left out)
        subs = [self.case, self.hydraulics, self.group, self.portafilter]
        for i, a in enumerate(subs):
            for b in subs[i + 1:]:
                yield no_interference(a, b)
        # the drip tray slides out of the front, and the tank lifts out of the top, clear of everything
        yield mech.turns_ok(self, self.case.tray_travel)
        yield mech.turns_ok(self, self.hydraulics.tank_travel)
        # the brief's sizes, measured on the model: a cup under the portafilter, and the footprint
        yield gap(self.portafilter.spout_bottom, self.case.grate_top, at_least=85 * mm)
        yield gap(self.case.left_outer, self.case.right_outer, at_most=300 * mm)
        yield gap(self.portafilter.tip, self.case.back_outer, at_most=416 * mm)  # + the inlet 4mm behind the back = 420
        top = TOP_Z + TANK_SEAT_GAP + TANK_FLANGE_T + LID_T    # the tank lid's top, over the floor the feet stand on
        yield check(f"the machine is at most 400mm tall ({top:.0f}mm)", top <= 400)
        yield buy("M4x8 A2 stainless pan-head screw", 40, why="fix the side panels, fascia, back panel and top cover to the "
                  "chassis (not modelled)")
        # the water side, from the pump's outlet to the group's brew face (and the wand's tip): sealed, and every wetted wall
        # holds the OPV's 12 bar with a safety factor of 4
        openings = [fluid.opening(self.hydraulics.pump_out, PIPE_ID * mm, name="pump"),
                    fluid.opening(self.group.brew, SEAT_D * mm, name="brew"),
                    fluid.opening(self.hydraulics.wand_tip, PIPE_ID * mm, name="wand")]
        yield fluid.passages_ok(*openings)
        yield fluid.walls_ok(*openings, pressure=12 * fluid.bar, safety=4)


__main_part__ = Espresso
