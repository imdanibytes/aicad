"""The electrics: the mains inlet in the back panel, the power switch and the pressure gauge in the front fascia, the
thermostat under the boiler, the earth stud on the chassis. The wires between them and the hydraulics' loads are laid in
the machine's assembly (a wire joins two ports of two sub-assemblies). Parts are placed in the machine's axes.

Dimensions shared by the electrics' parts (mm)."""
from aicad import A, Assembly, Box, Cylinder, Datum, Part, Power, V, deg, mm
from aicad.kits.devices import EarthStud as _EarthStud
from aicad.kits.devices import IecInlet
from aicad.parts import Cable as _Cable

from lib.case import (BASE_TOP, FASCIA_Y, GAUGE_HOLE, GAUGE_X, GAUGE_Z, HALF_D, MAINS_INLET_X, MAINS_INLET_Z, SHEET,
                      STUD_X, STUD_Y, SWITCH_HOLE, SWITCH_X, SWITCH_Z)
from lib.hydraulics import BOILER_BOTTOM, BOILER_Y, MAINS_V, THERMOSTAT_X

PANEL_T = SHEET                 # the fascia the switch and the gauge stand in
SWITCH_NECK = SWITCH_HOLE - 1.0 # a neck through its hole, a half millimetre each side
GAUGE_NECK = GAUGE_HOLE - 2.0
FUSE = "LF218_T8A"              # the inlet's fuse: 8A time-lag, 5x20 (the machine draws about 5.4A; 75% of 8A is 6A)

LIVE = "H07V_K_1"
EARTH = "H07V_K_25_GNYE"

BODY = (28.0, 28.0, 30.0)
SWITCH_RATING = 16.0

HEIGHT = 30.0
THERMOSTAT_RATING = 10.0
SET_POINT = 125.0    # deg C: the brew temperature with the steam's, a cut-out for an overheated boiler (assumed)


class Cable(_Cable):
    """A wire of the machine: one 1mm² (live) or 2.5mm² green-yellow (earth) PVC core between two ports. The same part at
    every run of the wiring."""
    def __init__(self, ends, *, earth=False, **kw):
        super().__init__(EARTH if earth else LIVE, ends=ends, **kw)


class EarthStud(_EarthStud):
    """The earth stud: an M5 stud in the chassis base that every protective conductor lands on, each on its own ring lug."""
    pass


class MainsInlet(IecInlet):
    """The mains inlet: a Schurter KD IEC C14 inlet with its 8A time-lag fuse, in the back panel; the machine's mains
    source behind its fuse (the cord's plug carries the UK 13A fuse as well)."""
    def __init__(self, **params):
        super().__init__("SCHURTER_KD", fuse=FUSE, mains=MAINS_V * V, **params)


class PowerSwitch(Part):
    """The power switch: a 22mm illuminated rocker switch, 16A, in the front fascia; line and load tabs behind it. Drawn
    with its origin on the panel's face, +z out of the panel; it is double insulated (plastic body)."""
    process = "none"      # bought
    class_ii = True       # a plastic body: double insulated, so no earth lug
    material = "abs"

    def build(self):
        self.bezel = Cylinder(16 * mm, 4 * mm)
        self.neck = Cylinder(SWITCH_NECK / 2 * mm, PANEL_T * mm).at(0 * mm, 0 * mm, -PANEL_T * mm)
        self.body = Box(BODY[0] * mm, BODY[1] * mm, BODY[2] * mm).at(0 * mm, 0 * mm, -(PANEL_T + BODY[2]) * mm)
        back = -(PANEL_T + BODY[2])
        self.line_frame = Datum.frame(at=(-7 * mm, 0 * mm, back * mm), normal="-z")
        self.load_frame = Datum.frame(at=(7 * mm, 0 * mm, back * mm), normal="-z")
        self.port("line", self.line_frame, power=Power.into(None, feeds=("load",), share=1.0, ac=True,
                                                            source="a pass-through: its contacts carry the load"))
        self.port("load", self.load_frame, power=Power.out(None, SWITCH_RATING * A, passes="line", ac=True,
                                                           source="the switch's rating, 16A at 250V"))


class PressureGauge(Part):
    """The pressure gauge: a 50mm dial in the front fascia, bourdon tube behind it; it reads the pump's pressure at the
    group. Drawn with its origin on the panel's face, +z out of the panel."""
    process = "none"      # bought
    material = "brass"

    def build(self):
        self.bezel = Cylinder(28 * mm, 4 * mm)
        self.neck = Cylinder(GAUGE_NECK / 2 * mm, PANEL_T * mm).at(0 * mm, 0 * mm, -PANEL_T * mm)
        self.case = Cylinder(GAUGE_NECK / 2 * mm, 28 * mm).at(0 * mm, 0 * mm, -(PANEL_T + 28) * mm)


class Thermostat(Part):
    """The thermostat: a bimetal thermal cut-out clamped under the boiler's shell; it opens the element's circuit at
    its setting (the brew temperature's upper limit). Drawn with its origin on the top of the disc (the boiler's side),
    z up; the assembly puts it under the shell."""
    process = "none"      # bought
    class_ii = True       # a plastic body: double insulated, so no earth lug
    material = "pa66"

    def build(self):
        self.disc = Cylinder(12 * mm, HEIGHT * mm).at(0 * mm, 0 * mm, -HEIGHT * mm)
        self.line_frame = Datum.frame(at=(-4 * mm, 0 * mm, -HEIGHT * mm), normal="-z")
        self.load_frame = Datum.frame(at=(4 * mm, 0 * mm, -HEIGHT * mm), normal="-z")
        self.port("line", self.line_frame, power=Power.into(None, feeds=("load",), share=1.0, ac=True,
                                                            source="a pass-through: its contacts carry the load"))
        self.port("load", self.load_frame, power=Power.out(None, THERMOSTAT_RATING * A, passes="line", ac=True,
                                                           source="a thermal cut-out's contacts, 10A at 250V"))


class Electrics(Assembly):
    """The electrics: the mains inlet in the back panel, the power switch and the pressure gauge in the front fascia, the
    thermostat under the boiler, the earth stud on the chassis. The wires between them and the hydraulics' loads are laid in
    the machine's assembly (a wire joins two ports of two sub-assemblies). Parts are placed in the machine's axes."""
    def build(self):
        self.mains_inlet = MainsInlet().at(MAINS_INLET_X * mm, HALF_D * mm, MAINS_INLET_Z * mm, turn=90 * deg, axis="+y")
        self.power_switch = PowerSwitch().at(SWITCH_X * mm, FASCIA_Y * mm, SWITCH_Z * mm, axis="-y")
        self.thermostat = Thermostat().at(THERMOSTAT_X * mm, BOILER_Y * mm, BOILER_BOTTOM * mm)
        self.pressure_gauge = PressureGauge().at(GAUGE_X * mm, FASCIA_Y * mm, GAUGE_Z * mm, axis="-y")
        self.earth_stud = EarthStud().at(STUD_X * mm, STUD_Y * mm, BASE_TOP * mm)
        self.port("line", self.mains_inlet.line)
        self.port("inlet_pe", self.mains_inlet.pe)
        self.port("switch_line", self.power_switch.line)
        self.port("switch_load", self.power_switch.load)
        self.port("thermostat_line", self.thermostat.line)
        self.port("thermostat_load", self.thermostat.load)
        self.port("stud", self.earth_stud.pe)
