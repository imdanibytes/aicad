"""The enclosure redesign's test variant (spec `2026-11-16-aicad-router-enclosure-design.md` §4): the router as it will
stand in its cabinet, its controls and its inlet remote and its bays covered, with the control station and the inlet
plate on two stand-ins that the cabinet's fascia and back panel will replace, so the whole mains circuit is below one
assembly and every check the open router has runs on it.

    aicad build variants/remote_router.py

The enclosure redesign (lib/enclosure.py). `RemoteRouter` is the router configured, not copied: `controls_at = "remote"`
(the stop and start leave the mains box for a `ControlStation`, three control cores in through an M16 gland in the box's
front wall, landing where the buttons' wires did), `inlet_at = "remote"` (the inlet leaves the box for an `InletPlate`,
an H05VV-F 3G1 cord in through an M16 gland in its rear wall, onto a line splice, the neutral splice and the stud),
`bays = "covered"` (the drivers' cover, lib/driver_cover.py, its feet brushed; the left bay's notch brushed). The
stand-ins: the station on an L of 6061 (`StationStand`) on the base's front right corner, its upright 28mm in front of
the base's front edge, facing the operator; the plate on an L (`InletStand`) screwed to the base's right edge behind the
mains box, facing the back. An enclosing assembly does not use them: it builds the router with these three attributes
and no `remote_parts()` of its own (the router then exports `mains`), places its own `ControlStation` and `InletPlate`,
and declares the cables with lib/remote.py's `control_cores` and `inlet_cord`, its own clips as `via`, and yields
`router.mains_checks(self)`. What it checks: everything `parts/router.py` does (its own lines unchanged: the redesign's
hooks are lib/enclosure.py's), with electrics_ok, wiring_ok and estop_ok over the new circuit (their rules unchanged),
and each stand-in's and plate's screws."""
from aicad import *
from aicad import hole

from lib.remote import (PLATE, PLATE_SCREWS, STATION, STATION_SCREWS, STATION_T, ControlStation, InletPlate,
                        control_cores, inlet_cord, rounded)
from lib.stage import tap
from parts.router import Router

# the station's stand-in (world mm): its upright's front face at y -300, 28mm in front of the base's front edge, its
# foot on the base back to y -242; the station's middle over it at x 270, z 92 (its blocks behind it, clear of the
# steps' run from e1 to n1 west of x 250)
STATION_AT = (270 * mm, -303 * mm, 92 * mm)   # the station's front face: on the upright's at y -300
STAND_T = 10 * mm                    # 2·d of an M4 in each tap
STAND_FOOT = (254 * mm, 290 * mm)    # the foot's x span on the base (clear of the e1 to n1 run's sheath at x 251)
STAND_FOOT_Y = -242 * mm             # the foot's back edge
# the inlet plate's stand-in: an L whose leg on the base's right edge face (x 290) takes two M4 into it, its other leg
# across at y 170, the plate on its back (+y) face, the inlet's middle at x 345, z 70
INLET_AT = (345 * mm, 186 * mm, 70 * mm)
INLET_STAND_Y = 170 * mm             # the across leg's front face: behind the right foot brackets' screws (y 113, 148)


class StationStand(Part):
    """The control station's stand-in (variant only: the cabinet's fascia takes its place): an L of 10mm 6061, its
    foot on the base's top at the front right corner (two M4 down into it), its upright in front of the base's front
    edge with the station's four M4 tapped into it and a window its blocks pass through."""

    process = "cnc"
    material = "aluminium_6061"
    designation = "control station stand-in"

    def build(self):
        x0, x1 = STATION_AT[0] - STATION[0] / 2, STATION_AT[0] + STATION[0] / 2
        yf = STATION_AT[1] + STATION_T     # the upright's front face: the station's plate on it
        top = STATION_AT[2] + STATION[1] / 2
        self.upright = Box(x1 - x0, STAND_T, top).at((x0 + x1) / 2, yf + STAND_T / 2, 0 * mm)
        f0, f1 = STAND_FOOT
        self.foot = Box(f1 - f0, STAND_FOOT_Y - yf, STAND_T).at((f0 + f1) / 2, (yf + STAND_FOOT_Y) / 2, 0 * mm)
        self.front = Datum.frame(at=(0 * mm, yf, 0 * mm), normal="-y")
        cx, cz = STATION_AT[0], STATION_AT[2]
        # the window for the blocks: 34mm across, from under the start's to over the stop's (their bodies 30mm wide)
        self.window = Extrude(rounded(34 * mm, 118 * mm, 4 * mm).on(self.front, offset=xyz(x=cx, z=cz - 3 * mm)),
                              STAND_T, cut=True)
        self.station_taps = Holes(*tap(M4, STAND_T), at=[xyz(x=cx - x, z=cz + y) for x, y in STATION_SCREWS]
                                  ).through(self.front)
        self.foot_top = Datum.frame(at=(0 * mm, 0 * mm, STAND_T), normal="+z")
        self.screws = Holes(hole.clearance(M4), at=[xyz(x=x, y=-250 * mm) for x in (f0 + 6 * mm, f1 - 6 * mm)]
                            ).through(self.foot_top)


class InletStand(Part):
    """The inlet plate's stand-in (variant only: the cabinet's back panel takes its place): an L of 10mm 6061, one leg
    on the base's right edge face (two M4 into it, tapped 10mm), the other across behind the mains box with the
    plate's four M4 tapped into it and a window the inlet's body passes through."""

    process = "cnc"
    material = "aluminium_6061"
    designation = "inlet plate stand-in"

    def build(self):
        w, h = PLATE
        cx, cz = INLET_AT[0], INLET_AT[2]
        x1 = cx + w / 2
        top = cz + h / 2
        self.across = Box(x1 - 290 * mm, STAND_T, top + 12 * mm).at((290 * mm + x1) / 2, INLET_STAND_Y + STAND_T / 2,
                                                                      -12 * mm)
        # the leg no taller than the base's 12mm edge: the right foot brackets' M5 come in over it along -x
        self.leg = Box(STAND_T, 60 * mm, 12 * mm).at(290 * mm + STAND_T / 2, INLET_STAND_Y - 30 * mm, -12 * mm)
        self.back = Datum.frame(at=(0 * mm, INLET_STAND_Y + STAND_T, 0 * mm), normal="+y")
        self.window = Extrude(rounded(70 * mm, 31 * mm, 4 * mm).on(self.back, offset=xyz(x=cx, z=cz)), STAND_T,
                              cut=True)
        self.plate_taps = Holes(*tap(M4, STAND_T), at=[xyz(x=cx + x, z=cz + y) for x, y in PLATE_SCREWS]
                                ).through(self.back)
        self.outer = Datum.frame(at=(290 * mm + STAND_T, 0 * mm, 0 * mm), normal="+x")
        self.screws = Holes(hole.clearance(M4), at=[xyz(y=INLET_STAND_Y - y, z=-6 * mm) for y in (15 * mm, 45 * mm)]
                            ).through(self.outer)


class RemoteRouter(Router):
    """The router configured for its cabinet (see the module): the station and the plate on their stand-ins, the
    control cores and the inlet's cord its own."""

    controls_at = "remote"
    inlet_at = "remote"
    bays = "covered"

    def remote_parts(self):
        self.station_stand = StationStand()
        drill(self.base, "station_stand_taps", *tap(M4, 10 * mm), under=self.station_stand.screws)
        self.station = ControlStation().at(*STATION_AT, axis="-y")
        self.inlet_stand = InletStand()
        drill(self.base, "inlet_stand_taps", *tap(M4, 10 * mm), under=self.inlet_stand.screws)
        self.inlet_plate = InletPlate().at(*INLET_AT, axis="+y")
        control_cores(self, self.mains, self.station)
        inlet_cord(self, self.mains, self.inlet_plate)

    def checks(self):
        yield from super().checks()
        yield screw_fits(M4, 12 * mm, through=self.station.plate.screws, into=self.station_stand.station_taps)
        yield reach(self.station.plate.screws)
        yield screw_fits(M4, 20 * mm, through=self.station_stand.screws, into=self.base.station_stand_taps)
        yield reach(self.station_stand.screws, without=[self.station])
        yield screw_fits(M4, 16 * mm, through=self.inlet_plate.plate.screws, into=self.inlet_stand.plate_taps)
        yield reach(self.inlet_plate.plate.screws)
        yield screw_fits(M3, 10 * mm, through=self.inlet_plate.inlet.mount_holes,
                         into=self.inlet_plate.plate.inlet_taps)
        yield reach(self.inlet_plate.inlet.mount_holes)
        yield screw_fits(M4, 20 * mm, through=self.inlet_stand.screws, into=self.base.inlet_stand_taps)
        yield reach(self.inlet_stand.screws, without=[self.inlet_plate])
        yield buy("braided sleeve, 6 to 10mm, round the three control cores from the station to the box's gland", 0.3,
                  unit="m", why="the three cores run as one bundle (W5 lands one circuit a cable: lib/remote.py)")


__main_part__ = RemoteRouter
