"""The two control boards on their four screws: the motor controllers below, the flight controller above."""
from aicad import Assembly, mm
from aicad.kits.wiring import Cable
from aicad.parts import Nut, Screw
from model.avionics.flight_controller import FlightController
from model.avionics.spacer import Spacer
from model.dims import ESC_UP, FC_UP, PCB, PLATE_T, STACK
from model.power.esc import MOTORS, Esc
from model.power.heat_pad import HeatPad
from model.power.leads import signal

CORNERS = tuple((u * STACK, v * STACK) for u in (-1, 1) for v in (-1, 1))


class Stack(Assembly):
    """Its z 0 is the top plate's top; the screws come up through the plate."""

    def build(self):
        self.esc = Esc().at(0 * mm, 0 * mm, ESC_UP * mm)
        self.heat_pad = HeatPad()
        self.fc = FlightController().at(0 * mm, 0 * mm, FC_UP * mm)
        for i, (x, y) in enumerate(CORNERS):
            setattr(self, f"low{i}", Spacer(long=ESC_UP * mm).at(x * mm, y * mm, 0 * mm))
            setattr(self, f"high{i}", Spacer(long=(FC_UP - ESC_UP - PCB) * mm).at(x * mm, y * mm, (ESC_UP + PCB) * mm))
            setattr(self, f"screw{i}", Screw("ISO 4762 M3", length=30 * mm).at(x * mm, y * mm, -PLATE_T * mm))
            setattr(self, f"nut{i}", Nut("ISO 7040 M3").at(x * mm, y * mm, (FC_UP + PCB) * mm))
        self.boards_lead = Cable(signal(8, 2.6), ends=(self.esc.signal, self.fc.esc))
        self.port("battery", self.esc.battery)
        for name in (*MOTORS, "video"):
            self.port(name, getattr(self.esc, name))
        for name in ("gps", "receiver"):
            self.port(name, getattr(self.fc, name))
        self.port("foot", self.low0.foot)
