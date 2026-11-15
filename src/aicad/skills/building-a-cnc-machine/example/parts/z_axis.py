"""A router's Z: a DC52 spindle clamped to a machined saddle, an end mill in its collet, the saddle lowered 40mm
over an MDF spoilboard (the slide alone: its rails, screw and motor are building-mechanisms' and left out).

Intake (assumed: this is an example): a desktop router's Z cutting wood; the DC52_500W spindle (the nose measured:
45mm) and a 1/4in single-flute end mill (C3D_201) in an ERM11 collet; the saddle machined from 15mm 6061 plate.
Options: the cutter in its own collet, jointed to the spindle's nut (chosen: its tip follows the stickout) or a tip
placed by hand (a guess that moves every Z check).

building-a-cnc-machine:
- axes: one Z, its slide carrying the saddle, the spindle and the cutter.
- travel: mech.turns_ok(self, z, allow=[(self.cutter, self.spoil, 2 * mm)]): the cutter may cut 2mm into the
  spoilboard at the bottom of the stroke, nothing else meets.
- cut: not applicable: no axis is driven here; the machine states its cut (cutting_force) and drives each
  axis against it.
- tool: the spindle's nose= is measured (45mm, the maker publishes none); the cutter is an aicad.parts EndMill in its
  collet, jointed to the nut, its tip from the stickout.
- drives, tip, pen-lift, feet, switches, controller: not applicable: one axis, no motor, no frame, no board.
machining-parts: the saddle is cut from 15mm plate in one setup, its faces as the plate gives them; the example
shows the machine, not the part's drawing."""
from aicad import Assembly, Box, Datum, Part, joint, mm, xyz
from aicad.kits import mech
from aicad.parts import EndMill, Spindle

NOSE = 45 * mm  # measured: DC52 listings give no nose length


class Saddle(Part):
    """A 15mm plate the spindle's band clamps to; `saddle` the band's seat, on its front face."""

    def build(self):
        self.plate = Box(80 * mm, 15 * mm, 100 * mm)
        self.seat = Datum.frame(at=(0 * mm, -7.5 * mm - 26 * mm, -50 * mm), normal="-z")
        self.port("saddle", self.seat)


class Spoil(Part):
    """An MDF spoilboard, 18mm, its top at z = 0."""

    material = "mdf"

    def build(self):
        self.board = Box(200 * mm, 200 * mm, 18 * mm).at(0 * mm, 0 * mm, -18 * mm)


class ZAxis(Assembly):
    def build(self):
        self.spoil = Spoil()
        self.saddle = Saddle().at(0 * mm, 60 * mm, 180 * mm)
        self.spindle = Spindle("DC52_500W", nose=NOSE)
        joint(self.saddle.saddle, self.spindle.clamp)
        self.cutter = EndMill("C3D_201", collet="ERM11")
        joint(self.spindle.nut, self.cutter.nut)

    def checks(self):
        z = mech.Slide(self.saddle, along="-z", range=(0 * mm, 40 * mm), at=0 * mm,
                       carried=[self.spindle, self.cutter])
        yield mech.turns_ok(self, z, allow=[(self.cutter, self.spoil, 2 * mm)])


__main_part__ = ZAxis
