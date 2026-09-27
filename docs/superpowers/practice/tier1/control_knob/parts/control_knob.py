"""A control knob: 30mm diameter, grip ribs around the side, a 6mm D-shaft
bore (flat at 4.5mm) as a press fit, and a pointer mark on top.

Two honest approximations, both from the same root cause: aicad's public
API (Box, Cylinder, Fillet, Shell, Holes) has no boolean subtract for
arbitrary shapes and `.on()` only attaches new features to a *flat* face
(confirmed by triggering the kernel's own error: attaching to a
Cylinder's curved `.side` face raises "is curved; this needs a flat
face"). So:

1. Grip ribs that run down the whole barrel were not achievable at all:
   `.on(face, offset=...)` always grows a *new* volume outward from that
   face -- attaching a rib to body.top makes it start at the top and
   stick up above the knob, not run down the side, and the curved side
   itself refuses attachment outright. With no absolute XYZ placement
   for a feature (every example in the docs places new features via
   `.on()`, off some existing flat face) there is no way to plant a
   rib flush against the existing barrel between z=0 and z=height. So
   the ribs here are a ring of small round bumps standing proud of the
   *top* rim -- a fluted-cap look, not the finned barrel the brief
   describes. This is recorded as missing, not silently reinterpreted.
2. The D-shaft bore is a plain round 6mm hole. There is no way to cut the
   flat -- that needs a non-circular (D-shaped) subtraction, which Holes
   does not support and there is no other subtractive primitive to fake
   it with (unlike the earlier parts, even the overlapping-round-holes
   trick doesn't apply: a flat needs a straight cut, not another circle).
   The bore is round only; it will not resist rotation like a real D-bore
   press fit.

The pointer mark is a small raised pip on the top face (no text/engrave
feature either), rather than a printed or engraved line."""
import math

from aicad import Cylinder, Holes, Length, Part, build, check, min_wall, mm


class ControlKnob(Part):
    diameter: Length = 30 * mm
    height: Length = 16 * mm
    bore_d: Length = 6 * mm  # D-shaft bore (round only -- see docstring)
    bore_depth: Length = 10 * mm

    rib_count: int = 16
    rib_d: Length = 2 * mm  # rib bump diameter
    rib_reach: Length = 0.8 * mm  # how far each rib protrudes past the body radius
    rib_height: Length = 3 * mm  # ribs are a rim detail, not full barrel-height (see docstring)

    pointer_d: Length = 2.5 * mm
    pointer_height: Length = 1 * mm  # how far the pointer pip stands proud of the top

    def build(self):
        r = self.diameter / 2
        self.body = Cylinder(r, self.height)

        rib_r = r + self.rib_reach - self.rib_d / 2
        for i in range(self.rib_count):
            theta = 2 * math.pi * i / self.rib_count
            x = rib_r * math.cos(theta)
            y = rib_r * math.sin(theta)
            setattr(self, f"rib{i}", Cylinder(self.rib_d / 2, self.rib_height).on(self.body.top, offset=(x, y)))

        self.bore = Holes(self.bore_d, self.bore_depth, at=[(0 * mm, 0 * mm)]).through(self.body.bottom)

        pointer_r = r - self.pointer_d
        self.pointer = Cylinder(self.pointer_d / 2, self.pointer_height).on(
            self.body.top, offset=(pointer_r, 0 * mm)
        )

    def checks(self):
        yield min_wall()
        yield check("bore stays blind (a press-fit shaft, not through)", self.bore_depth < self.height)


if __name__ == "__main__":
    print(build(ControlKnob()))
