"""The flight controller, a bought board."""
from aicad import A, Box, Datum, Extrude, Holes, Part, Power, Sketch, V, g, mm, xyz
from aicad.kits import circuit
from model.dims import PCB, STACK
from model.power.leads import JST_GH

SIDE = 35.0


class FlightController(Part):
    """Holybro's Kakute H7: it runs PX4, ArduPilot or Betaflight, and feeds everything small from its own two regulators.
    The board's underside at z 0, forward +x."""

    process, material = "none", "populated_board"
    weighs = 8 * g
    designation = "Holybro Kakute H7 flight controller"
    source = "docs.px4.io/main/en/flight_controller/kakuteh7.html: 35 x 35mm, 8g, 30.5mm square, 2S to 8S, 5V 2A and 9V 1.5A"

    def build(self):
        self.board = Extrude(Sketch.rect(SIDE * mm, SIDE * mm).on(self.origin), PCB * mm)
        self.parts_on = Box(24 * mm, 24 * mm, 7 * mm).at(0 * mm, 0 * mm, -2.7 * mm)
        self.holes = Holes(3.4 * mm, at=[xyz(x=u * STACK * mm, y=v * STACK * mm) for u in (-1, 1) for v in (-1, 1)]).through(self.board.end)
        self.port("under", self.board.start)
        self.port("over", self.board.end)
        maker = "Holybro's page for the board"
        for name, y, power in (
                ("esc", 0, Power.into((7 * V, 36 * V), feeds=("gps", "receiver"), efficiency=0.85, basis="assumed")),
                ("gps", 5, Power.out(5 * V, 2 * A, source=maker)), ("receiver", -5, Power.out(5 * V, 2 * A, source=maker))):
            at = Datum.frame(at=(SIDE / 2 * mm, y * mm, PCB / 2 * mm), normal="+x")
            setattr(self, f"{name}_at", at)
            self.port(name, at, hardware=JST_GH, power=power)
        self.own = circuit.CurrentDraw(amps=0.08 * A)  # itself, off the battery (assumed)
