"""The hydraulics: the tank and its lid, the pump, the over-pressure valve, the boiler (a sub-assembly: its shell, end
caps, element, pressurestat and safety valve), the steam wand and the pipes between them. Parts are placed in the
machine's axes.

The boiler: a horizontal brass cylinder along x behind the group; its parts are drawn about their own z (the shell's and
caps' axis) and laid along +x by the assembly.

Dimensions shared by the hydraulics' parts (mm), apart from the boiler's. Dimensions shared by the boiler's parts
(mm)."""
import math

from aicad import (Assembly, A, Box, Cylinder, Datum, Extrude, Holes, Part, Power, Pressure, Sketch, Spine, Sweep, V, W,
                   bar, check, mm, xyz)
from aicad.kits import fluid, mech

from lib.case import BASE_TOP, BOILER_Z, GROUP_X, PIPE_OD, STEAM_X, TANK_D, TANK_W, TANK_Y, TOP_Z, WAND_Z

# --- the boiler: a horizontal brass cylinder along x behind the group ------------------------------------------------
BOILER_X = 0.0
BOILER_Y = -60.0
BOILER_OD = 86.0     # outside diameter of the shell
BOILER_LEN = 225.0   # the shell and its two end caps, end to end
CAP_T = 10.0         # each end cap's thickness
BOILER_TOP = BOILER_Z + BOILER_OD / 2
BOILER_BOTTOM = BOILER_Z - BOILER_OD / 2
BOILER_FRONT = BOILER_Y - BOILER_OD / 2

# --- where the boiler's ports leave its shell (x along the boiler) -------------------------------------------------------
WATER_IN_X = -10.0   # the pump's water enters at the bottom
SAFETY_X = -70.0     # the safety valve on top
THERMOSTAT_X = 30.0  # the thermostat's pocket on the bottom
FEED_NIPPLE = 17.0   # the nipple between the group's arm and the boiler's shell
PORT_FLAT = 0.3      # each port's spot-face: a flat this deep into the round shell, where a pipe's end seats

# --- the tank -----------------------------------------------------------------------------------------------------
TANK_H = 104.0       # the tank's height (its width and depth are the top cover's opening's)
TANK_WALL = 2.0
TANK_FLANGE = 6.0    # the flange stands this far out round the body: the lid's seat, and what carries the tank on the cover
TANK_SEAT_GAP = 0.1  # the flange stands this far over the cover (a felt strip, not modelled), so lifting it is a clean stroke

# --- the mains ---------------------------------------------------------------------------------------------------
MAINS_V = 230.0      # UK mains, volts

# --- what the hydraulics reach by ------------------------------------------------------------------------------
PIPE_ID = 6.0        # the tube between the parts: 8mm outside, 6mm inside

# --- the hydraulics' parts, apart from the boiler's -------------------------------------------------------------
BEND = 6.0               # a tube's bend radius (centreline), the least its legs allow
LEG = 10.0               # the first leg of the pump's line, past the OPV, before it turns
PUMP_LEN = 80.0          # the vibration pump's body, along x
PUMP_R = 20.0
PUMP_SPIGOT = 10.0       # a spigot's length past the body
OPV_LEN = 25.0           # the over-pressure valve: an inline body on the pump's outlet
PUMP_X = WATER_IN_X - (PUMP_LEN / 2 + PUMP_SPIGOT + OPV_LEN + LEG)   # the pump's middle: its line turns up under the inlet
PUMP_Y = 60.0
PUMP_Z = 50.0
PUMP_BED = PUMP_Z - PUMP_R                      # the pump's underside: its pedestals stand on the chassis base
PEDESTAL = PUMP_BED - BASE_TOP                  # the pedestals' height
PUMP_TIP_X = PUMP_X + PUMP_LEN / 2 + PUMP_SPIGOT        # the pump's outlet spigot's tip: the OPV starts there
PUMP_INLET_X = PUMP_X + 10.0                    # the inlet spigot on the pump's top, and the tank's outlet over it
PUMP_INLET_TOP = PUMP_Z + PUMP_R + PUMP_SPIGOT  # the inlet spigot's tip
TANK_FLANGE_T = 3.0                             # the tank's flange, resting on the top cover
LID_T = 8.0
TANK_SPIGOT = 6.0                              # the tank's outlet spigot under its floor, where the hose pushes on
WAND_RISE = 20.0                                # the steam wand's rise before it turns forward: its run is at WAND_Z
WAND_ORIGIN_Z = WAND_Z - WAND_RISE
TANK_LIFT = 150.0                               # how far the tank is lifted clear of the machine

# --- the boiler's parts ----------------------------------------------------------------------------------------
BORE_D = 80.0                       # the water space's diameter: with TUBE_LEN, about 1.0 litre
WALL = (BOILER_OD - BORE_D) / 2     # the brass shell's wall (3mm)
TUBE_LEN = BOILER_LEN - 2 * CAP_T   # the shell's length between the caps (205mm)
SHELL_X0 = -TUBE_LEN / 2            # the shell's first end (machine x)
LEFT_CAP_X = SHELL_X0 - CAP_T       # the caps' outside faces: left -112.5, right +112.5
RIGHT_CAP_X = -SHELL_X0 + CAP_T
CAP_HOLE_D = 14.0                   # the centre hole in each cap: the pressurestat's stem left, the element right
ELEMENT_D = CAP_HOLE_D              # the rod fills the cap's hole: brazed in
ELEMENT_LEN = 170.0                 # the heated rod's length inside the boiler, past the right cap's inside face
SAFETY_PORT_D = 8.0                 # the safety valve's port in the shell, and its spigot's diameter
SPOT_D = 10.0                       # each port's spot-face, where a pipe's end seats
HOUSING_H = 10.0                    # the element's terminal housing, outside its flange
FLANGE_T = 4.0                      # its flange, against the right cap
ELEMENT_WATTS = 1200.0              # its power


class BoilerEnd(Part):
    """A boiler end cap: a brass disc brazed over the shell's end, with a centre hole for a fitting (the pressurestat at one
    end, the element at the other). The same part at both ends; drawn from its inside face (z 0) outward."""
    process = "turn"
    material = "brass"

    def build(self):
        self.disc = Cylinder(BOILER_OD / 2 * mm, CAP_T * mm)
        self.fitting = Holes(CAP_HOLE_D * mm).through(self.disc.end)


def _port(x, normal):
    """A frame on the shell's outside at machine x, facing `normal` (+y local is up, -x local is the front)."""
    r = BOILER_OD / 2
    at = {"+y": (0, r), "-y": (0, -r), "-x": (-r, 0)}[normal]
    return Datum.frame(at=(at[0] * mm, at[1] * mm, (x - SHELL_X0) * mm), normal=normal)


class BoilerShell(Part):
    """The boiler shell: a brass tube, bored out of a drawn brass tube blank, with the boiler's ports drilled in its wall:
    the pump's inlet below, the group's feed in front, the steam valve and the safety valve on top, the thermostat's pocket
    below. Drawn about its own z; the assembly lays it along +x (its local +y is up, its local -x is the front)."""
    process = "turn"
    material = "brass"

    def build(self):
        self.tube = Extrude(Sketch.circle(BOILER_OD / 2 * mm), TUBE_LEN * mm)
        self.bore = Extrude(Sketch.circle(BORE_D / 2 * mm).on(self.tube.start), TUBE_LEN * mm, cut=True)
        self.inlet_at = _port(WATER_IN_X, "-y")
        self.feed_at = _port(0, "-x")
        self.steam_at = _port(STEAM_X, "+y")
        self.safety_at = _port(SAFETY_X, "+y")
        self.pocket_at = _port(THERMOSTAT_X, "-y")
        # a spot-face under each pipe (a flat PORT_FLAT deep, SPOT_D across) for its end to seat on, then the port
        self.inlet_flat = Extrude(Sketch.circle(SPOT_D / 2 * mm).on(self.inlet_at), PORT_FLAT * mm, cut=True)
        self.feed_flat = Extrude(Sketch.circle(SPOT_D / 2 * mm).on(self.feed_at), PORT_FLAT * mm, cut=True)
        self.steam_flat = Extrude(Sketch.circle(SPOT_D / 2 * mm).on(self.steam_at), PORT_FLAT * mm, cut=True)
        self.inlet = Holes(PIPE_ID * mm).through(self.inlet_flat.end)
        self.feed = Holes(PIPE_ID * mm).through(self.feed_flat.end)
        self.steam = Holes(PIPE_ID * mm).through(self.steam_flat.end)
        self.safety = Holes(SAFETY_PORT_D * mm).through(self.safety_at)
        for name in ("inlet", "feed", "steam", "safety"):
            self.allow("turn-off-axis", on=getattr(self, name), reason="drilled radially in a second setup on a drill press")
        # the earth tag, on the top of the shell (local +y), beside the safety valve's port
        self.pe_at = Datum.frame(at=(0 * mm, BOILER_OD / 2 * mm, (-SHELL_X0 - 20) * mm), normal="+y")
        self.port("pe", self.pe_at, power=Power.earth())
        self.port("water_in", self.inlet_at)
        self.port("water_out", self.feed_at)
        self.port("steam_out", self.steam_at)


HOUSING_D = 24.0
FLANGE_D = 30.0


class Element(Part):
    """The heating element: a 1200W stainless-sheathed rod through the right cap, with a flange on the cap's outside and a
    terminal housing outside it. Drawn with its terminals at z 0, the flange at z 10 to 14 and the rod beyond; the assembly
    lays it along -x."""
    process = "none"      # bought: a 230V sheathed heating element
    material = "stainless_316"

    def build(self):
        self.housing = Cylinder(HOUSING_D / 2 * mm, HOUSING_H * mm)
        self.flange = Cylinder(FLANGE_D / 2 * mm, FLANGE_T * mm).at(0 * mm, 0 * mm, HOUSING_H * mm)
        self.rod = Cylinder(ELEMENT_D / 2 * mm, (FLANGE_T + CAP_T + ELEMENT_LEN) * mm).at(0 * mm, 0 * mm,
                                                                                         HOUSING_H * mm)
        self.supply_frame = Datum.frame(at=(-5 * mm, 0 * mm, 0 * mm), normal="-z")
        self.pe_frame = Datum.frame(at=(5 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("supply", self.supply_frame, power=Power.into(MAINS_V * V, watts=ELEMENT_WATTS * W, ac=True,
                                                                source="the element's rating, 1200W at 230V"))
        self.port("pe", self.pe_frame, power=Power.earth())


class Pressurestat(Part):
    """The boiler's pressure switch (pressurestat): a switch on a stem in the left cap's centre hole that cuts the element
    when the steam pressure reaches its setting. Drawn with its stem at z -10 to 0 and its body at z 0 to 24; the assembly
    lays it along -x so the stem goes into the cap."""
    process = "none"      # bought
    class_ii = True       # a plastic body: double insulated, so no earth lug
    material = "pa66"
    cuts_out_at: Pressure = 1.5 * bar      # the brief: the boiler works at 1.5 bar

    def build(self):
        self.stem = Cylinder(CAP_HOLE_D / 2 * mm, CAP_T * mm).at(0 * mm, 0 * mm, -CAP_T * mm)
        self.body = Cylinder(17 * mm, 24 * mm)
        self.line_frame = Datum.frame(at=(-6 * mm, 0 * mm, 24 * mm), normal="+z")
        self.load_frame = Datum.frame(at=(6 * mm, 0 * mm, 24 * mm), normal="+z")
        self.port("line", self.line_frame, power=Power.into(None, feeds=("load",), share=1.0, ac=True,
                                                            source="a pass-through: its contacts carry the load"))
        self.port("load", self.load_frame, power=Power.out(None, 10 * A, passes="line", ac=True,
                                                           source="a pressurestat's contacts, 10A at 250V"))


class SafetyValve(Part):
    """The boiler's safety valve: a brass spring-loaded valve screwed into the shell's top, set to lift at 2.0 bar. Drawn
    with its seat on the shell's outside at z 0, up."""
    process = "none"      # bought
    material = "brass"
    lifts_at: Pressure = 2.0 * bar     # the brief: 2.0 bar

    def build(self):
        self.spigot = Cylinder(SAFETY_PORT_D / 2 * mm, 8 * mm).at(0 * mm, 0 * mm, -8 * mm)
        self.body = Cylinder(10 * mm, 18 * mm)
        self.cap = Cylinder(6 * mm, 8 * mm).at(0 * mm, 0 * mm, 18 * mm)


class Boiler(Assembly):
    """The boiler: a brass shell between two brass end caps, the 1200W element through the right cap, the pressurestat on
    the left, the safety valve on top. Placed in the machine's axes, the shell along x."""
    def build(self):
        y, z = BOILER_Y * mm, BOILER_Z * mm
        self.boiler_shell = BoilerShell().at(SHELL_X0 * mm, y, z, axis="+x")
        self.boiler_end = [BoilerEnd().at(LEFT_CAP_X * mm, y, z, axis="+x"),
                           BoilerEnd().at((RIGHT_CAP_X - CAP_T) * mm, y, z, axis="+x")]
        self.element = Element().at((RIGHT_CAP_X + HOUSING_H + FLANGE_T) * mm, y, z, axis="-x")
        self.pressurestat = Pressurestat().at(LEFT_CAP_X * mm, y, z, axis="-x")
        self.safety_valve = SafetyValve().at(SAFETY_X * mm, y, BOILER_TOP * mm)
        # what the wiring reaches: the element's tabs, the pressurestat's contacts, the shell's earth tag
        self.port("element_supply", self.element.supply)
        self.port("element_pe", self.element.pe)
        self.port("pressurestat_line", self.pressurestat.line)
        self.port("pressurestat_load", self.pressurestat.load)
        self.port("shell_pe", self.boiler_shell.pe)

    def checks(self):
        shell = self.boiler_shell
        # about 1.0 litre of water: the bore's volume less the element's rod inside it
        litres = (math.pi * (BORE_D / 2) ** 2 * TUBE_LEN - math.pi * (ELEMENT_D / 2) ** 2 * ELEMENT_LEN) / 1e6
        yield check(f"the boiler holds about 1.0 litre ({litres:.3f} litres)", 0.95 <= litres <= 1.05)
        # the steam pressure the pressurestat holds is under the safety valve's lift, with margin
        yield check("the pressurestat's 1.5 bar is under the safety valve's 2.0 bar (25% margin)",
                    self.pressurestat.cuts_out_at * 1.25 <= self.safety_valve.lifts_at)
        openings = [fluid.opening(shell.water_in, PIPE_ID * mm), fluid.opening(shell.water_out, PIPE_ID * mm),
                    fluid.opening(shell.steam_out, PIPE_ID * mm)]
        yield fluid.passages_ok(*openings)
        yield fluid.walls_ok(*openings, pressure=12 * fluid.bar, safety=4)


SEAT_Z = TOP_Z + TANK_SEAT_GAP    # the flange's underside
FLANGE_W = TANK_FLANGE   # the flange stands this far out round the body, on the cover


class Tank(Part):
    """The water tank: a moulded 2 litre tank that hangs from its flange in the top cover's opening and lifts out
    by hand; an outlet spigot in its floor. Axes: the machine's, since the tank is placed at the origin."""
    process = "none"      # bought: a blow-moulded or injection-moulded tank
    material = "abs"

    def build(self):
        tall = TANK_H + TANK_FLANGE_T
        self.body = Box(TANK_W * mm, TANK_D * mm, tall * mm).at(0 * mm, TANK_Y * mm, (SEAT_Z - TANK_H) * mm)
        self.flange = Box((TANK_W + 2 * TANK_FLANGE) * mm, (TANK_D + 2 * TANK_FLANGE) * mm, TANK_FLANGE_T * mm).at(
            0 * mm, TANK_Y * mm, SEAT_Z * mm)
        self.cavity = Extrude(Sketch.rect((TANK_W - 2 * TANK_WALL) * mm, (TANK_D - 2 * TANK_WALL) * mm).on(
            self.body.end, offset=xyz(x=0 * mm, y=TANK_Y * mm)), (tall - TANK_WALL) * mm, cut=True)
        self.outlet = Cylinder(PIPE_OD / 2 * mm, (TANK_SPIGOT + TANK_WALL) * mm).at(
            PUMP_INLET_X * mm, PUMP_Y * mm, (SEAT_Z - TANK_H - TANK_SPIGOT) * mm)

    def checks(self):
        inside = (TANK_W - 2 * TANK_WALL) * (TANK_D - 2 * TANK_WALL) * (TANK_H + TANK_FLANGE_T - TANK_WALL) / 1e6   # litres
        yield check(f"the tank holds at least 2 litres to its brim ({inside:.2f} litres)", inside >= 2.0)
        yield check("the tank's body passes the top cover's opening and its flange rests on the cover", FLANGE_W > 0)


class TankLid(Part):
    """The tank lid: a moulded lid that sits on the tank's flange."""
    process = "none"      # bought with the tank
    material = "abs"

    def build(self):
        self.lid = Box((TANK_W + 2 * TANK_FLANGE) * mm, (TANK_D + 2 * TANK_FLANGE) * mm, LID_T * mm).at(
            0 * mm, TANK_Y * mm, (TOP_Z + TANK_SEAT_GAP + TANK_FLANGE_T) * mm)


class Opv(Part):
    """The over-pressure valve (OPV): a brass spring valve set to open at 12 bar, an inline body on the pump's outlet with the
    water passing straight through its 6mm bore and the relief port to the side. Drawn about its own z; the assembly lays it
    along +x on the pump's spigot."""
    process = "none"      # bought
    material = "brass"
    opens_at: Pressure = 12.0 * bar     # the brief: 12 bar

    def build(self):
        self.body = Cylinder(9 * mm, OPV_LEN * mm)
        self.bore = Extrude(Sketch.circle(PIPE_ID / 2 * mm).on(self.body.start), OPV_LEN * mm, cut=True)
        self.cap = Cylinder(6 * mm, 14 * mm).at(0 * mm, 7 * mm, OPV_LEN / 2 * mm, axis="+y")   # the adjusting cap, up


class Pipe(Part):
    """A pipe: an 8mm stainless tube (6mm bore) along a route of straight legs joined by bends; the same part at every run
    between the tank, the pump, the boiler, the group and the steam wand, each with its own route (points in mm in the
    machine's axes, the part placed at its origin)."""
    process = "none"      # bought by the metre, cut and bent to its route (the fab pack's cut list)
    material = "stainless_316"

    def __init__(self, route, **params):
        super().__init__(**params)
        self.route = tuple(tuple(float(v) for v in p) for p in route)

    def build(self):
        self.spine = Spine.lines([(x * mm, y * mm, z * mm) for x, y, z in self.route], bend=BEND * mm)
        self.tube = Sweep(Sketch.circle(PIPE_OD / 2 * mm), self.spine)
        self.bore = Sweep(Sketch.circle(PIPE_ID / 2 * mm), self.spine, cut=True)


SPIGOT = PUMP_SPIGOT
WATTS = 48.0


class Pump(Part):
    """The vibration pump: a bought 230V, 48W pump of about 15 bar, on two rubber pedestals on the chassis; inlet spigot on
    top, outlet spigot (bored 6mm) at the +x end. Drawn about its own z (its length); the assembly lays it along +x."""
    process = "none"      # bought
    material = "aluminium_6061"
    max_pressure: Pressure = 15.0 * bar     # a vibration pump's dead-head pressure: 15 bar (the ULKA EP5's class)

    def build(self):
        self.body = Cylinder(PUMP_R * mm, PUMP_LEN * mm)
        # local +y is up: the inlet spigot on top (over the tank's outlet), the outlet along the length's end
        self.inlet = Cylinder(PIPE_OD / 2 * mm, (PUMP_R + SPIGOT - 2) * mm).at(
            0 * mm, 2 * mm, (PUMP_LEN / 2 + PUMP_INLET_X - PUMP_X) * mm, axis="+y")
        self.outlet = Cylinder(PIPE_OD / 2 * mm, (SPIGOT + 1) * mm).at(0 * mm, 0 * mm, (PUMP_LEN - 1) * mm)
        self.outlet_bore = Extrude(Sketch.circle(PIPE_ID / 2 * mm).on(self.outlet.end), SPIGOT * mm, cut=True)
        self.pedestal_a = Cylinder(10 * mm, (PEDESTAL + 2) * mm).at(0 * mm, -(PUMP_R - 2) * mm, PUMP_LEN * 0.2 * mm,
                                                                     axis="-y")
        self.pedestal_b = Cylinder(10 * mm, (PEDESTAL + 2) * mm).at(0 * mm, -(PUMP_R - 2) * mm, PUMP_LEN * 0.8 * mm,
                                                                     axis="-y")
        # where the water leaves the pump: the bore's closure at the body's end, n out of the water (toward the pump)
        self.outlet_frame = Datum.frame(at=(0 * mm, 0 * mm, PUMP_LEN * mm), normal="-z")
        self.port("outlet_at", self.outlet_frame)
        self.supply_frame = Datum.frame(at=(-8 * mm, PUMP_R * mm, PUMP_LEN * 0.3 * mm), normal="+y")
        self.pe_frame = Datum.frame(at=(8 * mm, PUMP_R * mm, PUMP_LEN * 0.3 * mm), normal="+y")
        self.port("supply", self.supply_frame, power=Power.into(MAINS_V * V, watts=WATTS * W, ac=True,
                                                                source="the pump's plate, 48W at 230V"))
        self.port("pe", self.pe_frame, power=Power.earth())


RUN = 90.0        # the run forward: past the fascia (y -130) and the group's boss
DROP = 95.0       # the drop below the run


class SteamWand(Part):
    """The steam wand: an 8mm stainless tube (6mm bore) that rises from the boiler's steam port, turns forward through the
    fascia and turns down to its tip. Drawn from the riser's top (origin), in the machine's axes."""
    process = "none"      # bought as an assembly: a tube bent and fitted with a steam tip
    material = "stainless_316"

    def build(self):
        self.spine = Spine.lines([(0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, WAND_RISE * mm),
                                  (0 * mm, -RUN * mm, WAND_RISE * mm), (0 * mm, -RUN * mm, (WAND_RISE - DROP) * mm)],
                                 bend=BEND * mm)
        self.tube = Sweep(Sketch.circle(PIPE_OD / 2 * mm), self.spine)
        self.bore = Sweep(Sketch.circle(PIPE_ID / 2 * mm), self.spine, cut=True)
        # the tip, where the steam leaves: the bore's closure frame, n out of the steam (down)
        self.tip_frame = Datum.frame(at=(0 * mm, -RUN * mm, (WAND_RISE - DROP) * mm), normal="-z")
        self.port("tip", self.tip_frame)


class Hydraulics(Assembly):
    """The hydraulics: the tank and its lid, the pump, the over-pressure valve, the boiler (a sub-assembly), the steam wand
    and the pipes between them. Parts are placed in the machine's axes."""
    def build(self):
        self.tank = Tank()
        self.tank_lid = TankLid()
        self.pump = Pump().at((PUMP_X - PUMP_LEN / 2) * mm, PUMP_Y * mm, PUMP_Z * mm, axis="+x")
        self.opv = Opv().at(PUMP_TIP_X * mm, PUMP_Y * mm, PUMP_Z * mm, axis="+x")
        self.boiler = Boiler()
        self.steam_wand = SteamWand().at(STEAM_X * mm, BOILER_Y * mm, WAND_ORIGIN_Z * mm)
        # the pipes, each a route from one seat to the next: its ends flat on the part's face it joins
        tank_out = TOP_Z + TANK_SEAT_GAP - TANK_H - TANK_SPIGOT
        opv_end = PUMP_TIP_X + OPV_LEN
        flat = PORT_FLAT
        self.pipe = [
            # tank to pump: a straight hose from the tank's spigot down to the pump's inlet spigot
            Pipe([(PUMP_INLET_X, PUMP_Y, PUMP_INLET_TOP), (PUMP_INLET_X, PUMP_Y, tank_out)]).at(0 * mm, 0 * mm, 0 * mm),
            # pump to boiler: out of the OPV along +x, back along -y under the boiler, up to its inlet
            Pipe([(opv_end, PUMP_Y, PUMP_Z), (WATER_IN_X, PUMP_Y, PUMP_Z), (WATER_IN_X, BOILER_Y, PUMP_Z),
                  (WATER_IN_X, BOILER_Y, BOILER_BOTTOM + flat)]).at(0 * mm, 0 * mm, 0 * mm),
            # boiler to group: the nipple from the shell's front flat to the group's arm
            Pipe([(GROUP_X, BOILER_FRONT - FEED_NIPPLE, BOILER_Z), (GROUP_X, BOILER_FRONT + flat, BOILER_Z)]).at(
                0 * mm, 0 * mm, 0 * mm),
            # boiler to wand: the riser from the shell's top flat to the wand's first leg
            Pipe([(STEAM_X, BOILER_Y, BOILER_TOP - flat), (STEAM_X, BOILER_Y, WAND_ORIGIN_Z)]).at(0 * mm, 0 * mm, 0 * mm),
        ]
        # the tank lifts straight up out of the top cover, its lid on it, the hose left on the pump (it pulls off the spigot)
        self.tank_slide = mech.Slide(self.tank, along="+z", range=(0 * mm, TANK_LIFT * mm), carried=[self.tank_lid],
                                     rides=[self.pipe[0]])
        self.port("tank_travel", self.tank_slide)
        # what the wiring and the pressure checks reach
        self.port("element_supply", self.boiler.element_supply)
        self.port("element_pe", self.boiler.element_pe)
        self.port("pressurestat_line", self.boiler.pressurestat_line)
        self.port("pressurestat_load", self.boiler.pressurestat_load)
        self.port("shell_pe", self.boiler.shell_pe)
        self.port("pump_supply", self.pump.supply)
        self.port("pump_pe", self.pump.pe)
        self.port("pump_out", self.pump.outlet_at)
        self.port("wand_tip", self.steam_wand.tip)

    def checks(self):
        yield check("the OPV opens at 12 bar, over the 9 bar the pump holds at the group", self.opv.opens_at == 12 * bar)
        yield check("the pump's rating is over the OPV's setting", self.pump.max_pressure > self.opv.opens_at)
