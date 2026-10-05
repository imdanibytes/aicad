"""Option B for the tool tote, compared and not chosen: the same rebated corners, but the bottom is a 6mm plywood panel
floating in a groove in all four walls (the making-joints convention for a box bottom) and the walls run to the
floor. The grooves need a router or a table saw, which the user (saw, drill, clamps) does not have. (A finger joint
was tried for the corners: the kit refuses it, since the gabled end is taller than the side where they meet.)"""
from itertools import combinations

from aicad import Assembly, Box, Length, Part, check, deg, mm, no_interference
from aicad.kits import wood
from parts.tool_tote import End, Handle, Side, T


class SideB(Side):
    SCREWS = False
    height: Length = 128 * mm  # the walls run to the floor: the rim is as high as the chosen design's


class EndB(End):
    SCREWS = False
    shoulder: Length = 128 * mm
    peak: Length = 286 * mm
    hole_z: Length = 248 * mm


class Ply(Part):
    process = "none"
    material = "plywood"
    length: Length = 476 * mm
    width: Length = 176 * mm

    def build(self):
        self.sheet = Box(self.length, self.width, 6 * mm)


class ToolToteGrooved(Assembly):
    raised: Length = 10 * mm  # the groove's lower edge above the walls' bottom edge

    def build(self):
        L, W = 500 * mm, 200 * mm
        self.front = SideB().at(0 * mm, -(W / 2 - T / 2), 0 * mm)
        self.back = SideB().at(0 * mm, W / 2 - T / 2, 0 * mm, turn=180 * deg)
        self.left = EndB().at(-(L / 2 - T / 2), 0 * mm, 0 * mm)
        self.right = EndB().at(L / 2 - T / 2, 0 * mm, 0 * mm)
        self.handle = Handle().at(0 * mm, 0 * mm, 248 * mm)
        depth = wood.groove_depth(T)
        self.bottom = Ply(length=L - 2 * T + 2 * depth, width=W - 2 * T + 2 * depth).at(0 * mm, 0 * mm, self.raised)
        for s in ("front", "back"):
            for e in ("left", "right"):
                setattr(self, f"c_{s}_{e}", wood.rebate(getattr(self, s), getattr(self, e), reason="hand-saw rebate"))
        for w in ("front", "back", "left", "right"):
            setattr(self, f"g_{w}", wood.groove(getattr(self, w), self.bottom, clearance=0.2 * mm,
                                               reason="the plywood bottom floats in a groove, unglued"))

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom, self.handle]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        yield check("the groove's lower edge is 4mm or more above the walls' bottom edge (typical)", self.raised >= 4 * mm)


__main_part__ = ToolToteGrooved
