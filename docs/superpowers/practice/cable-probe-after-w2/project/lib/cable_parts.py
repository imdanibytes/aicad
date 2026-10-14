"""The router's cable hardware (the probe's own): the tower on X's plate that carries the chain's moving end and the
junctions of Z's cables, the electronics tray with its terminal ports, the Y motor's junction post.

World numbers in this file are the router built mid-travel (x_pos = y_pos = z_pos = 0)."""
from dataclasses import replace

from aicad import *
from aicad import hole
from aicad.parts import JST_XH, MICROFIT_3, Terminal

from lib.router_parts import ControllerTray

MF4 = replace(MICROFIT_3, name="MICROFIT_4", pins=4)           # a 4-pin Micro-Fit 3.0 housing (the motors' junctions)
JST_XH3 = replace(JST_XH, name="JST_XH3", pins=3)             # a 3-pin XH housing (the limit switches' leads and boards)
XT60 = Terminal(name="XT60", allowance=10 * mm, rating=30.0, pins=2,
                source="Amass XT60 connector pair, 30A continuous (the maker's listing; the spindle runs 10.4A)")


class Tower(Part):
    """The tower: a bracket of three 8mm 6061 plates on the top end of X's plate, reaching back over the beam to carry
    the chain's moving end and the junctions of Z's cables. Local axes: the origin on the chain's moving end (x 0 at
    its end face, y and z on its axis; `seat`, n +x, joints to the chain's moving port). P1 the front plate on the X
    plate's top (its -y face, local y -51.5, flush with the plate's front, carries the A ports: Z's motor lead and
    the spindle's cable arrive there heading +y), P2 the bridge over the beam (z -43.15, the plate's top), P3 the
    end plate behind the chain's end (its +x face carries the B ports: each chain cable starts there, heading +x), the arm
    on P1's top over the Z motor (its underside carries the spindle's A port, 30mm in front of the motor)."""

    process = "cnc"
    material = "aluminium_6061"
    length: Length = 70 * mm
    pa = ()                        # ((name, x, z, hardware), ...) on P1's -y face, local
    pb = ()                        # ((name, y, z, hardware), ...) on P3's +x face, local
    pu = ()                        # ((name, x, y, z, hardware), ...) under the arm, n -z, local

    def build(self):
        t = 8 * mm
        self.p1 = Box(self.length + 80 * mm, t, 103 * mm).at(-self.length / 2 + 40 * mm, -51.5 * mm + t / 2, -43.15 * mm)
        self.p2 = Box(self.length, 72 * mm, t).at(-self.length / 2, -15.5 * mm, -43.15 * mm)
        self.p3 = Box(t, 40 * mm, 52.8 * mm).at(-t / 2, 0 * mm, -43.15 * mm)
        self.arm = Box(40 * mm, 92 * mm, t).at(0 * mm, -89.5 * mm, 59.85 * mm)   # the arm over the Z motor (y 25 to 117)
        self.seat_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+x")
        self.port("seat", self.seat_frame)
        for name, x, z, hw in self.pa:
            setattr(self, f"{name}_frame", Datum.frame(at=(x, -51.8 * mm, z), normal="-y"))
            self.port(name, getattr(self, f"{name}_frame"), hardware=hw)
        for name, x, y, z, hw in self.pu:
            setattr(self, f"{name}_frame", Datum.frame(at=(x, y, z), normal="-z"))
            self.port(name, getattr(self, f"{name}_frame"), hardware=hw)
        for name, y, z, hw in self.pb:
            setattr(self, f"{name}_frame", Datum.frame(at=(0 * mm, y, z), normal="+x"))
            self.port(name, getattr(self, f"{name}_frame"), hardware=hw)


class Hanger(Part):
    """The hanger: a 6mm 6061 plate on the beam's top that reaches past its back edge, so a cable leaving the chain
    along the beam's top can be clipped beyond the edge and drop behind the beam. Local: x along the beam, y across
    it from the plate's front end, z up from the beam's top."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.plate = Box(60 * mm, 72 * mm, 6 * mm).at(0 * mm, 36 * mm, 0 * mm)


def tray_local(wx, wy, centre, turn=90):
    """A tray turned `turn` (90deg: its x along the world's +y, its y along -x), placed at `centre`: the tray's own
    (x, y) of the world point (wx, wy)."""
    dx, dy = wx - centre[0], wy - centre[1]
    return (dy, -dx) if turn == 90 else (dx, dy)


class ElecTray(ControllerTray):
    """The controller's tray with the board's terminals as ports (n +z: each cable arrives heading down onto them):
    `terminals` is ((name, x, y, hardware), ...) in the tray's own axes, each 2mm over the board's components."""

    terminals = ()
    top: Length = 35.6 * mm

    def build(self):
        super().build()
        for name, x, y, z, n, hw in self.terminals:
            setattr(self, f"{name}_frame", Datum.frame(at=(x, y, z), normal=n))
            self.port(name, getattr(self, f"{name}_frame"), hardware=hw)


class DriverTray(Part):
    """The spindle speed controller's tray (PETG, printed flat, standoffs up): 90 x 75 x 6 plate, four 6mm standoffs
    under the 70 x 55 board (holes 62 x 47 apart), four M4 counterbored in its corners; its `terminals` as the
    board's ports (n +z, or the way given), in the tray's own axes."""

    process = "fdm"
    material = "petg"
    terminals = ()

    def build(self):
        self.plate = Box(90 * mm, 75 * mm, 6 * mm)
        self.posts = Cylinder(4 * mm, 6 * mm).on(self.plate.top).at_each(
            [xyz(x=sx * 31 * mm, y=sy * 23.5 * mm) for sx in (-1, 1) for sy in (-1, 1)])
        self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.posts.top)
        self.screws = Holes(hole.clearance(M4, seat="counterbore"),
                            at=[xyz(x=sx * 40 * mm, y=sy * 32 * mm) for sx in (-1, 1) for sy in (-1, 1)]
                            ).through(self.plate.top)
        self.port("standoffs", self.inserts)
        for name, x, y, z, n, hw in self.terminals:
            setattr(self, f"{name}_frame", Datum.frame(at=(x, y, z), normal=n))
            self.port(name, getattr(self, f"{name}_frame"), hardware=hw)

    def checks(self):
        yield min_wall()


class Switch(Part):
    """A mechanical limit switch (a micro switch on a 6.4mm body with a short roller lever, bought: the endstop module
    with its 3-wire lead, modelled as a body and a lever box), in its parent's axes: body centred at (cx, cy, cz) of
    size (sx, sy, sz), the lever's tip box at (lx, ly, lz) of size (tx, ty, tz); `lead` the lead's port at
    (px, py, pz), n `lead_n` (the way the lead leaves). No maker publishes the actuation point: stated."""

    process = "none"
    material = "abs"
    cx: Length = 0 * mm
    cy: Length = 0 * mm
    cz: Length = 0 * mm
    sx: Length = 6.4 * mm
    sy: Length = 20 * mm
    sz: Length = 10 * mm
    lx: Length = 0 * mm
    ly: Length = 0 * mm
    lz: Length = 0 * mm
    tx: Length = 6.4 * mm
    ty: Length = 8 * mm
    tz: Length = 4 * mm
    px: Length = 0 * mm
    py: Length = 0 * mm
    pz: Length = 0 * mm
    lead_n = "+y"

    def build(self):
        self.body = Box(self.sx, self.sy, self.sz).at(self.cx, self.cy, self.cz - self.sz / 2)
        self.lever = Box(self.tx, self.ty, self.tz).at(self.lx, self.ly, self.lz - self.tz / 2)
        self.lead_frame = Datum.frame(at=(self.px, self.py, self.pz), normal=self.lead_n)
        self.port("lead", self.lead_frame, hardware=JST_XH3)


class Post(Part):
    """A switch post: a 12 x 20 x 44 block of 6061 on the base (the Y limit switch's seat)."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(12 * mm, 20 * mm, 44 * mm)


class Dog(Part):
    """The Y limit switch's dog: a 12 x 16 x 28 block of 6061 under the table's edge (its top on the table's underside),
    on the table's side of the switch."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(12 * mm, 16 * mm, 28 * mm)
