"""Small rigs for the tied sweep's tests (`test_w2s_tied_sweep.py`, one motion state, W2 spec §2.3):

- `SlideOnSwing`: an arm swung about a post (`Swing`, 0 to 90deg) and a block slid along +x (`Slide`, 0 to 40mm) tied to
  it at 40/90 mm per degree; a wall `wall_x` along +x that the block's face (x 105 as built) meets once it has slid
  `wall_x - 105`mm, which a sweep of the swing alone never moves it to. `pin`: a pin in the arm's path at 45deg (clear
  of it at both ends of the swing) for a sweep of one step, whose touch only the bisection between its ends finds.
- `CamAcross`: a slider-crank (normal +x, `cam_rig`'s) and a one-lobe camshaft whose axis runs along +y (square to the
  crank's), tied to the crank at half its turn; its valve lifts along -z over a stop `stop_z` (the disc reaches z -48 at
  full lift, so a stop at -45 meets it, one at -52 is clear)."""
from aicad import Angle, Assembly, Box, Cylinder, Datum, Part, deg, mm
from aicad.kits import mech
from tests.mech import cam_rig as R


class Post(Part):
    """A post along z, its top (the swing's axis) at z 10."""

    def build(self):
        self.rod = Cylinder(5 * mm, 10 * mm)
        self.axis_frame = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.port("axis", self.axis_frame)


class Arm(Part):
    """A bar from its frame's origin along +x, 60mm long, 8 wide, z 12 to 16."""

    def build(self):
        self.bar = Box(60 * mm, 8 * mm, 4 * mm).at(30 * mm, 0 * mm, 12 * mm)


class Block(Part):
    def build(self):
        self.cube = Box(10 * mm, 10 * mm, 10 * mm).at(0 * mm, 0 * mm, -5 * mm)


class Wall(Part):
    def build(self):
        self.plate = Box(5 * mm, 30 * mm, 30 * mm).at(2.5 * mm, 0 * mm, -15 * mm)


class Stop(Part):
    def build(self):
        self.plate = Box(30 * mm, 30 * mm, 4 * mm).at(0 * mm, 0 * mm, -4 * mm)


class Pin(Part):
    """A pin standing in the arm's layer (z 0 to 30)."""

    def build(self):
        self.rod = Cylinder(2 * mm, 30 * mm)


class SlideOnSwing(Assembly):
    wall_x = 150.0
    pin = False
    hi: Angle = 90 * deg

    def build(self):
        self.post = Post()
        self.arm = Arm()
        self.block = Block().at(100 * mm, 0 * mm, 0 * mm)
        self.wall = Wall().at(self.wall_x * mm, 0 * mm, 0 * mm)
        if self.pin:  # on the arm's 45deg line, 40mm out
            self.stud = Pin().at(28.28 * mm, 28.28 * mm, 0 * mm)
        self.swing = mech.Swing(self.arm, about=self.post.axis, range=(0 * deg, self.hi), rides=[self.post])
        self.slide = mech.Slide(self.block, "+x", (0 * mm, 40 * mm))
        mech.tie(self.slide, to=self.swing, ratio=40 / self.hi.value)  # mm per deg

    def checks(self):
        yield mech.turns_ok(self, self.swing)


class CamAcross(Assembly):
    angle: Angle = 0 * deg
    stop_z = -52.0
    timing = 90.0

    def build(self):
        self.ground = R.Ground()
        self.crank = R.Crank()
        self.rod = R.Rod()
        self.piston = R.Piston()
        self.cycle = mech.Linkage(
            self.ground, [mech.LinkPin("main", self.ground, (0, 0), self.crank, (0, 0)),
                          mech.LinkPin("big end", self.rod, (0, 0), self.crank, (0, R.CRANK_R)),
                          mech.LinkPin("gudgeon", self.piston, (0, 0), self.rod, (0, R.ROD_L))],
            slides=[mech.LinkSlide("bore", self.piston, (0, 0), self.ground, (0, 0), along=(0, 1))],
            drive="main", range=(0 * deg, 720 * deg), at=self.angle, normal="+x", origin=(27, 0, -135),
            guess={self.rod: (0, R.CRANK_R, 0 * deg), self.piston: (0, R.CRANK_R + R.ROD_L, 0 * deg)},
            name="cycle")
        self.cycle.place()
        self.camshaft = mech.Camshaft(R.ONE_LOBE, d=20 * mm, length=45 * mm)
        self.valve = R.ValveSet()
        self.stop = Stop().at(150 * mm, 27 * mm, self.stop_z * mm)
        self.cams = mech.CamDrive(self.camshaft, [
            mech.CamFollower(self.valve, 0, along="-z", lash=R.LASH * mm, face=30 * mm, spring=R.SPRING,
                             installed=37 * mm)], axis="+y", origin=(150, 0, R.AXIS_Z), name="cams")
        mech.tie(self.cams, to=self.cycle, ratio=0.5, phase=self.timing * deg)
        self.cams.place()
        self.port("cycle", self.cycle)

    def checks(self):
        yield mech.turns_ok(self, self.cams)
