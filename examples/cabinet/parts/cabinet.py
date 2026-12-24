"""A small electronics cabinet, 400 x 300 x 350mm, from the cabinet kit (`aicad.kits.cabinet`): its worked example.

Intake:
- Purpose: house a 24V supply and a small controller on a workshop bench, closed against chips and dust, the
  controller watched through a window (assumed: a box for a hobby machine's electronics).
- Size: 400 wide, 300 deep, 350 high outside (given).
- Process: the body, its door frame and the door are bent from 1.5mm DC01 steel (`process = "sheet"`, aicad's
  steel), every outer bend at 3mm inside (2t: one radius on every outer edge); the gaskets, the gland, the brush
  plate, the fan and its outlet, the pane and the handle are bought.
- The door: on the front, hinged on the left, a 3mm reveal all round, an EPDM sponge D gasket on its frame, a
  200 x 150mm window of 6mm polycarbonate (grey), a handle on its latch side.
- Entries (the back, the service face): an M16 gland for the supply's mains cord, a brush plate for the
  controller's two cables to the machine.
- Air: a 120mm 24V filter fan in the right wall blowing in, a 120mm outlet filter high in the left wall.
- Fixings: no screw heads on the outside (assumed: the brand's rule for show faces): the body's corners and the
  door frame welded, the devices on the floor (their fixings not modelled).

Options considered:
1. A one-piece body (the back with the walls bent forward, the corners welded, the front edges returned as lips)
   and a flanged door frame welded in behind the lips, the door inset flush. Chosen: one blank, no seam on a show
   face, and the door frame gives the gasket a flat face to bear on.
2. A body of a U wrap (the top and both sides) over a chassis (the floor, the back and a front frame), screwed
   along the sides: two blanks and screws, and the screws' heads on the sides.

Checks: the kit's three (`sealed_ok`, `entries_ok`, `vents_ok`), the devices clear of the shell and of each other,
and the door clear at its pose (the shell's own). The door swung open: `-o door_angle=95deg`.

    uv run aicad build parts/cabinet.py --root examples/cabinet
    uv run aicad render parts/cabinet.py --root examples/cabinet -o door_angle=95deg
"""
from aicad import Angle, Assembly, Box, Datum, Part, deg, mm, no_interference
from aicad.kits import cabinet
from aicad.kits.wiring import Cable

W, D, H = 400.0, 300.0, 350.0
SPEC = cabinet.shell(
    (W * mm, D * mm, H * mm),
    door=cabinet.door(hinge="left", window=cabinet.window((200 * mm, 150 * mm), at=(0 * mm, 30 * mm))),
    openings=[
        # the back (u runs -x seen from behind, v up from the back's middle, z 175)
        cabinet.entry("back", (100 * mm, -80 * mm), cabinet.GLAND_M16, name="feed"),
        cabinet.entry("back", (-80 * mm, -80 * mm), cabinet.BRUSH_100, name="bundle", lanes=2),
        # the right wall (u runs +y) and the left (u runs -y)
        cabinet.vent("right", (40 * mm, 0 * mm), cabinet.FAN_120, name="fan"),
        cabinet.vent("left", (-40 * mm, 60 * mm), cabinet.GRILLE_120, name="outlet"),
    ])
FLOOR = SPEC.t  # the floor's inside face, z
GLAND_X, BRUSH_X, ENTRY_Z = -100.0, 80.0, H / 2 - 80.0  # the entries in the shell's axes
LANE = 25.0  # the brush plate's two lanes, either side of its middle (100mm slot, 2 lanes)
PORT_Z = 40.0  # the devices' cable ports' height
WALL_Y = D / 2 + 150.0  # the wall the cords run to, behind the cabinet


class Device(Part):
    """A bought device as its envelope, standing on its underside: `size` (x, y, z) mm, its back face at y 0 (the
    cables leave it there, toward +y)."""

    process = "none"
    material = "abs"
    size = (100.0, 60.0, 50.0)

    def build(self):
        x, y, z = self.size
        self.body = Box(x * mm, y * mm, z * mm).at(0 * mm, -y / 2 * mm, 0 * mm)


class Supply(Device):
    """A 24V 150W supply (a Mean Well LRS-150-24's size class, 159 x 97 x 30mm: assumed, as its envelope stood on
    its side), its mains inlet on its back face."""

    designation = "24V supply"
    size = (100.0, 60.0, 50.0)

    def build(self):
        super().build()
        self.inlet_at = Datum.frame(at=(0 * mm, 0 * mm, PORT_Z * mm), normal="+y")
        self.port("inlet", self.inlet_at)


class Controller(Device):
    """A small motion controller in its case (assumed: 120 x 80 x 60mm), two cables out of its back face."""

    designation = "controller"
    size = (120.0, 80.0, 60.0)

    def build(self):
        super().build()
        for i, dx in enumerate((LANE, -LANE)):  # lane 0 at the brush plate's u -25 (x +25 from its middle)
            setattr(self, f"out_{i}_at", Datum.frame(at=(dx * mm, 0 * mm, PORT_Z * mm), normal="+y"))
            self.port(f"out_{i}", getattr(self, f"out_{i}_at"))


class WallBox(Part):
    """Where the cords go behind the cabinet (the wall's socket box and the machine's junction box), as a box whose
    front faces the cabinet (-y): its ports there, each a cable's far end."""

    process = "none"
    material = "abs"
    ports_x: tuple = (0.0,)

    def build(self):
        self.body = Box(140 * mm, 40 * mm, 80 * mm).at(0 * mm, 20 * mm, -40 * mm)
        for i, x in enumerate(self.ports_x):
            setattr(self, f"p{i}_at", Datum.frame(at=(x * mm, 0 * mm, 0 * mm), normal="-y"))
            self.port(f"p{i}", getattr(self, f"p{i}_at"))


class MachineBox(WallBox):
    ports_x = (-LANE, LANE)


class ElectronicsCabinet(Assembly):
    """The cabinet: the shell (`cabinet.Cabinet`), the supply and the controller on its floor, the supply's mains
    cord out through the gland to the wall's socket box, the controller's two cables out through the brush plate
    to the machine's junction box."""

    door_angle: Angle = 0 * deg

    def build(self):
        self.shell = cabinet.Cabinet(spec=SPEC, door_angle=self.door_angle)
        back = D / 2 - 80.0
        self.supply = Supply().at(GLAND_X * mm, back * mm, FLOOR * mm)
        self.controller = Controller().at(BRUSH_X * mm, back * mm, FLOOR * mm)
        self.socket = WallBox().at(GLAND_X * mm, WALL_Y * mm, ENTRY_Z * mm)
        self.junction = MachineBox().at(BRUSH_X * mm, WALL_Y * mm, ENTRY_Z * mm)
        self.cord = Cable("H05VV_F_3G1", ends=(self.supply.inlet, self.socket.p0),
                          via=[self.shell.feed_in, self.shell.feed_out])
        # the brush plate's lane 0 at its u -25 (x +25 seen from the front), lane 1 at x -25
        self.motor_a = Cable("CF9_4X05", ends=(self.controller.out_0, self.junction.p1),
                             via=[self.shell.bundle_in_0, self.shell.bundle_out_0])
        self.motor_b = Cable("CF9_4X05", ends=(self.controller.out_1, self.junction.p0),
                             via=[self.shell.bundle_in_1, self.shell.bundle_out_1])

    def checks(self):
        yield cabinet.sealed_ok(self.shell)
        yield cabinet.entries_ok(self.shell)
        yield cabinet.vents_ok(self.shell)
        for part in (self.supply, self.controller):
            yield no_interference(self.shell, part)
        yield no_interference(self.supply, self.controller)


__main_part__ = ElectronicsCabinet
