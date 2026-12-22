"""The appliance set's parts (#31; rows in `aicad.kits.devices.appliance_catalogue`): a `VibrationPump`, a
`ReliefValve` (over-pressure or safety), a `Pressurestat`, a `Thermostat` (or thermal cut-out), a `HeatingElement` and
a `PressureGauge`. Each is a bought part (`process = "none"`), its body a simple envelope of its row's sizes, its
ports where water and wires meet it: `inlet`/`outlet`/`port` frames on its fluid connections (their thread in the
row), and for the electrical ones `line` (a load's `Power.into` at its row's volts and watts, or a switch's
pass-through `line` to `load`, rated its contact's amps, as `MainsButton`'s). Pure Python."""
from aicad.cards._core import Source
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder
from aicad.core.part import Part
from aicad.core.pins import Pin
from aicad.core.power import Power
from aicad.core.units import A, V, W, mm
from aicad.errors import caller_source
from aicad.parts.data import PartError, pin_source
from aicad.kits.devices.appliance_catalogue import (
    APPLIANCE_SOCKETS, TAB_63, GaugeSpec, HeaterSpec, PressurestatSpec, PumpSpec, ThermostatSpec, ValveSpec, gauge,
    heater, pressurestat, pump, thermostat, valve,
)
from aicad.kits.devices.mains import _place

LOOP = Source("an element's loop", "an envelope Ø0.6 of its flange's diameter", "typical",
              note="assumed: no source draws the loop; its envelope keeps clear of the boiler's walls")
ENVELOPE = "pcb_assembly"  # assumed: a bought electrical part weighed as a board's envelope (no masses published)


def _where(spec) -> str:
    return spec.origin.title if spec.origin is not None else (spec.source or f"your {type(spec).__name__}")


def _load(part, spec, at, n="-z"):
    """A load's two tabs on one `line` port: its row's volts and watts, AC."""
    part.line_frame = Datum.frame(at=at, normal=n)
    said = pin_source(TAB_63, spec.name)
    part.port("line", part.line_frame, hardware=APPLIANCE_SOCKETS["TAB_63"],
              pins=(Pin("L", "L", source=said), Pin("N", "N", source=said)),
              power=Power.into(spec.volts * V, watts=spec.watts * W, ac=True,
                               source=f"{_where(spec)}: {spec.watts:g}W at {spec.volts:g}V{_place()}"))


def _switch(part, spec, a, b, n="-z"):
    """A switch's contact as a pass-through, `line` to `load`, rated its row's amps (its volts the line's)."""
    if spec.volts <= 0:
        raise PartError(f"{type(part).__name__}(\"{spec.name}\"): no volts rating", source=caller_source())
    part.line_frame = Datum.frame(at=a, normal=n)
    part.load_frame = Datum.frame(at=b, normal=n)
    tab = APPLIANCE_SOCKETS["TAB_63"]
    said = pin_source(TAB_63, spec.name)
    part.port("line", part.line_frame, hardware=tab, pins=(Pin("1", "L", source=said),),
              power=Power.into(None, feeds=("load",), share=1.0, ac=True,
                               source=f"{_where(spec)}: its contact, carrying what it feeds{_place()}"))
    part.port("load", part.load_frame, hardware=tab, pins=(Pin("2", "L", source=said),),
              power=Power.out(None, spec.amps * A, ac=True, passes="line", ratings=((spec.amps * A, spec.volts * V),),
                              source=f"{_where(spec)}: {spec.amps:g}A at {spec.volts:g}VAC{_place()}"))


class VibrationPump(Part):
    """A vibration pump (`VibrationPump("ULKA_EP5")`; `aicad catalog vibration pump`): origin at its inlet on its
    axis, +z along it to its outlet `length` away; its coil body Ø`body_d` (assumed, `EP5_BODY`). Ports `inlet` (n
    -z), `outlet` (n +z, its row's `thread`), `mount` (its feet's face, -x, centred between them), `line` (its two
    tabs: `Power.into` its volts and watts, AC). Its flow at a pressure: `spec.flow_at(bar)`."""

    process = "none"
    material = ENVELOPE
    class_ii = True  # the E family's insulation class II (ULKA_E)
    spec: PumpSpec = pump("ULKA_EP5")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = pump(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        r = s.body_d / 2
        self.body = Cylinder(r * mm, s.length * mm)
        self.inlet_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.outlet_frame = Datum.frame(at=(0 * mm, 0 * mm, s.length * mm), normal="+z")
        self.mount_frame = Datum.frame(at=(-r * mm, 0 * mm, s.length / 2 * mm), normal="-x")
        self.port("inlet", self.inlet_frame)
        self.port("outlet", self.outlet_frame)
        self.port("mount", self.mount_frame)
        _load(self, s, (r * mm, 0 * mm, s.length / 2 * mm), "+x")


class ReliefValve(Part):
    """A relief valve (`ReliefValve("GAGGIA_OPV_9")`, `ReliefValve("SAFETY_1_8")`; `aicad catalog relief valve`):
    origin at its inlet's face on its axis, +z up through its body to its vent. Ports `inlet` (n -z, its row's
    `thread`: screwed onto a pump's outlet or a boiler's boss) and `vent` (n +z: an OPV's return to its tank, a safety
    valve's to air). It opens at `spec.opens` bar."""

    process = "none"
    material = "brass"
    spec: ValveSpec = valve("GAGGIA_OPV_9")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = valve(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        self.body = Cylinder(s.body_d / 2 * mm, s.height * mm)
        self.inlet_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.vent_frame = Datum.frame(at=(0 * mm, 0 * mm, s.height * mm), normal="+z")
        self.port("inlet", self.inlet_frame)
        self.port("vent", self.vent_frame)


class Pressurestat(Part):
    """A pressurestat (`Pressurestat("XP110_1_2.5")`; `aicad catalog pressurestat`): origin at its port's face on its
    axis, +z up through its body. Ports `inlet` (n -z, its row's `thread`, onto the boiler's steam side) and its
    contact `line` to `load` (a pass-through rated its row's amps: it switches the element's line), on its top."""

    process = "none"
    material = ENVELOPE
    spec: PressurestatSpec = pressurestat("XP110_1_2.5")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = pressurestat(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        self.body = Cylinder(s.body_d / 2 * mm, s.height * mm)
        self.inlet_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("inlet", self.inlet_frame)
        q = s.body_d / 4
        _switch(self, s, (-q * mm, 0 * mm, s.height * mm), (q * mm, 0 * mm, s.height * mm), "+z")


class Thermostat(Part):
    """A disc thermostat or thermal cut-out (`Thermostat("GAGGIA_107")`, `Thermostat("KSD301_50")`; `aicad catalog
    thermostat`): origin at its cap's face on its axis, +z up to its tabs. Ports `sense` (n -z: its cap, on the
    boiler's face), `mount` (its flange's underside, its two holes `hole_pitch` apart) and its contact `line` to
    `load` (a pass-through rated its row's amps). It opens at `spec.opens` °C."""

    process = "none"
    material = ENVELOPE
    spec: ThermostatSpec = thermostat("KSD301_50")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = thermostat(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        self.cap = Cylinder(s.cap_d / 2 * mm, s.height * mm)
        self.flange = Box(s.flange * mm, s.cap_d * 0.6 * mm, 1 * mm).at(0 * mm, 0 * mm, 2 * mm)
        self.sense_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.mount_frame = Datum.frame(at=(0 * mm, 0 * mm, 2 * mm), normal="-z")
        self.port("sense", self.sense_frame)
        self.port("mount", self.mount_frame)
        q = s.cap_d / 4
        _switch(self, s, (-q * mm, 0 * mm, s.height * mm), (q * mm, 0 * mm, s.height * mm), "+z")


class HeatingElement(Part):
    """A flanged immersion element (`HeatingElement("ELEMENT_1000W")`; `aicad catalog heating element`): origin at
    its flange's face on its axis, its loop down -z `immersed` into the boiler (an envelope, `LOOP`, assumed), its
    flange above. Ports `mount` (the flange's underside, n -z: onto the boiler) and `line` (its two tabs on top:
    `Power.into` its volts and watts, AC)."""

    process = "none"
    material = ENVELOPE
    spec: HeaterSpec = heater("ELEMENT_1000W")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = heater(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        self.flange = Cylinder(s.flange_d / 2 * mm, s.flange_t * mm)
        self.loop = Cylinder(s.flange_d * 0.3 * mm, s.immersed * mm).at(0 * mm, 0 * mm, -s.immersed * mm)
        self.mount_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("mount", self.mount_frame)
        _load(self, s, (0 * mm, 0 * mm, s.flange_t * mm), "+z")


class PressureGauge(Part):
    """A pressure gauge (`PressureGauge("GAUGE_16BAR")`; `aicad catalog pressure gauge`): origin at its dial's face
    on its axis, its case back -z `depth`, its rim in front. Ports `port` (its back entry, n -z, its row's `thread`)
    and `face` (n +z). Read it to `spec.reads_to` bar under steady pressure."""

    process = "none"
    material = ENVELOPE
    spec: GaugeSpec = gauge("GAUGE_16BAR")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = gauge(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        self.case = Cylinder(s.body_d / 2 * mm, s.depth * mm).at(0 * mm, 0 * mm, -s.depth * mm)
        self.rim = Cylinder(s.rim_d / 2 * mm, 3 * mm)
        self.inlet_frame = Datum.frame(at=(0 * mm, 0 * mm, -s.depth * mm), normal="-z")
        self.face_frame = Datum.frame(at=(0 * mm, 0 * mm, 3 * mm), normal="+z")
        self.port("inlet", self.inlet_frame)
        self.port("face", self.face_frame)
