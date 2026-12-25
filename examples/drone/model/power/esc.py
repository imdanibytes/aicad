"""The four motor controllers, on one bought board."""
from aicad import A, Box, Datum, Extrude, Holes, Part, Power, Sketch, V, g, mm, xyz
from aicad.kits import circuit
from model.dims import PCB, STACK
from model.power.heat_pad import UNDER
from model.power.leads import BATTERY_PADS, JST_GH, PADS
from model.propulsion.specs import AMPS_LIMIT, HOVER_AMPS

LONG, WIDE = 45.0, 37.0
MOTORS = {"front_left": (14.0, 1), "back_left": (-14.0, 1), "back_right": (-14.0, -1), "front_right": (14.0, -1)}


class Esc(Part):
    """Holybro's Tekko32 F4 4-in-1 50A. The board's underside at z 0; the battery's pads at its back, two motors each side."""

    process, material = "none", "populated_board"
    weighs = 13.8 * g
    designation = "Holybro Tekko32 F4 4-in-1 50A motor controller"
    source = "Holybro's sheet: 45 x 37 x 6mm, 13.8g, 30.5mm square, 50A a motor, no regulator of its own"

    def build(self):
        self.board = Extrude(Sketch.rect(LONG * mm, WIDE * mm).on(self.origin), PCB * mm)
        self.parts_on = Box(43 * mm, 23 * mm, 6 * mm).at(0 * mm, 0 * mm, -UNDER * mm)
        self.holes = Holes(3.4 * mm, at=[xyz(x=u * STACK * mm, y=v * STACK * mm) for u in (-1, 1) for v in (-1, 1)]).through(self.board.end)
        self.port("under", self.board.start)
        self.port("over", self.board.end)
        z = PCB / 2 * mm
        self.battery_at = Datum.frame(at=(-LONG / 2 * mm, 0 * mm, z), normal="-x")
        self.port("battery", self.battery_at, hardware=BATTERY_PADS,
                  power=Power.into((7 * V, 25.2 * V), amps=4 * HOVER_AMPS + 0.4 * A, peak=4 * AMPS_LIMIT + 0.4 * A, basis="assumed"))
        for name, (x, side) in MOTORS.items():
            at = Datum.frame(at=(x * mm, side * WIDE / 2 * mm, z), normal="+y" if side > 0 else "-y")
            setattr(self, f"{name}_at", at)
            self.port(name, at, hardware=PADS)
        self.signal_at = Datum.frame(at=(LONG / 2 * mm, 0 * mm, z), normal="+x")
        self.video_at = Datum.frame(at=(LONG / 2 * mm, 10.8 * mm, z), normal="+x")
        self.port("video", self.video_at, hardware=PADS, power=Power.out(14.8 * V, 3 * A, source="the battery's volts, passed on"))
        self.port("signal", self.signal_at, hardware=JST_GH, power=Power.out(14.8 * V, 2 * A, source="the battery's volts, passed on"))
        # what each motor's current passes on its way (assumed: two switches of about 1mΩ and the board's copper), and what
        # the board takes itself (assumed)
        for name in MOTORS:
            setattr(self, f"{name}_path", circuit.Resistor(ohms=0.005))
        self.own = circuit.CurrentDraw(amps=0.1 * A)
