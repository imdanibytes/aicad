"""The cable probe's parts: aicad has no cable, so a cable is a chain of round cylinders along a polyline (square
corners: the bend radius is checked in lib/cables.py, not here), the speed controller is a box, a limit switch a body
and a lever. Points are in the frame of the part's parent (the machine's, or a stage's)."""
import math

from aicad import *


class CablePath(Part):
    """A cable as cylinders along `pts` (mm, in the parent's frame), `d` mm across. Each segment is one cylinder; at
    a corner the cylinders overlap by a radius so the cable is one solid. `join_start` / `join_end` extend the
    first / last segment by a radius too (False where the cable ends against a chain's end or a plug)."""

    process = "none"
    material = "rubber"
    pts = ()
    d = 5.0
    join_start = False
    join_end = False

    def build(self):
        r = self.d / 2
        n = len(self.pts) - 1
        for i in range(n):
            a, b = self.pts[i], self.pts[i + 1]
            dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            length = math.sqrt(dx * dx + dy * dy + dz * dz)
            ux, uy, uz = dx / length, dy / length, dz / length
            back = r if (i > 0 or self.join_start) else 0.0
            fwd = r if (i < n - 1 or self.join_end) else 0.0
            seg = Cylinder(r * mm, (length + back + fwd) * mm).at(
                (a[0] - ux * back) * mm, (a[1] - uy * back) * mm, (a[2] - uz * back) * mm, axis=(ux, uy, uz))
            self.add(f"seg{i}", seg)


def cable_class(name, pts, d):
    """A CablePath subclass for one cable (the points are class data: aicad parts take their numbers as class
    attributes or annotated params)."""
    return type(name, (CablePath,), dict(pts=[tuple(map(float, p)) for p in pts], d=float(d)))


class SpeedController(Part):
    """The spindle's PWM speed controller, a box (ASSUMED 52 x 90 x 40: a typical 48V DC PWM controller with its
    heat sink; replace with the one bought). Its terminals are on its +x face."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(52 * mm, 90 * mm, 40 * mm)


class LimitSwitch(Part):
    """A roller-lever micro switch: body 12 x 10 x 10 (ASSUMED, an Omron SS-5GL class, turned thin side to the lever
    for the +x kind: 6 x 12 x 10) and a lever the moving part presses: along +x (`down` False) or along -z (`down`
    True: a lever that hangs under the body).
    The body is centred on the placement point in x and y, its bottom at z."""

    process = "none"
    material = "abs"
    down = False

    def build(self):
        if self.down:
            self.body = Box(12 * mm, 10 * mm, 10 * mm)
            self.lever = Box(2 * mm, 2 * mm, 6 * mm).at(0 * mm, 0 * mm, -6 * mm)
            self.tip_frame = Datum.frame(at=(0 * mm, 0 * mm, -6 * mm), normal="-z")
        else:
            self.body = Box(6 * mm, 12 * mm, 10 * mm)        # thin side along x, the lever 3.5 mm past it
            self.lever = Box(3.5 * mm, 2 * mm, 6 * mm).at(4.75 * mm, 0 * mm, 2 * mm)
            self.tip_frame = Datum.frame(at=(6.5 * mm, 0 * mm, 5 * mm), normal="+x")
        self.port("tip", self.tip_frame)


class Dog(Part):
    """The flag on the moving part that presses a limit switch's lever: a small tab (ASSUMED 12 x 8 x 8 mm; its 8 mm proud of the table's face
    in the Y stage's y)."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(12 * mm, 8 * mm, 8 * mm)


class LimitSwitchDown(LimitSwitch):
    """The same switch with its lever hanging under the body (a plain attribute is not a parameter: a subclass)."""

    down = True
