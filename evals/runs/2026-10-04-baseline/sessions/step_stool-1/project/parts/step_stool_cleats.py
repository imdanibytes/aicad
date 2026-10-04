"""Option 2 for the step stool, for `aicad compare`: the same sloping sides, but
each step rests on a pair of cleats screwed to the sides instead of in a dado,
and the back rail is a glued butt between the sides. No dado is cut, so the
sides stay uncut boards; the steps are the sides' inside width.

Compared with the chosen design (`parts/step_stool.py`, dados): see the report.
The screws through the side into each cleat are modelled as the same holes as
the chosen design's; the screws down through the steps into the cleats are
not modelled here (this is only the comparison's second option)."""
from aicad import Box, Datum, Length, Part, check, deg, mm, no_interference

from aicad.kits import wood
from parts.step_stool import Rail, Side, Stool


class Cleat(Part):
    process = "none"  # furniture: no printing or machining lints
    material = "pine"
    length: Length = 260 * mm
    section: Length = 20 * mm

    def build(self):
        self.strip = Box(self.section, self.length, self.section)


class Tread(Part):
    process = "none"  # furniture: no printing or machining lints
    material = "pine"
    width: Length = 310 * mm
    depth: Length = 305 * mm
    thickness: Length = 18 * mm

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.port("stand", self.board.top, load="down")


class Cleated(Stool):
    def build(self):
        w, t, s, c = self.width, self.step_t, self.side_t, 20 * mm
        span = w - 2 * s  # between the sides: nothing is housed
        rail_top = self.height - t - self.rail_gap
        self.rail_y = self.reach(rail_top) - s / 2
        zs = [self.lower - t, self.height - t]  # the steps' undersides
        kw = dict(base_half=self.base_half, top_half=self.top_half, rise=self.height, board=s,
                  z_low=zs[0] - c / 2, z_top=zs[1] - c / 2, z_rail=rail_top - self.rail_h / 2, y_rail=self.rail_y)
        self.left = Side(**kw).at(-w / 2, 0 * mm)
        self.right = Side(**kw).at(w / 2, 0 * mm, turn=180 * deg)
        self.levels = Datum.offsets(self.origin, zs)
        depth1, depth2 = 2 * self.reach(self.lower), 2 * self.reach(self.height)
        self.step1 = Tread(width=span, depth=depth1, thickness=t).on(self.levels[0])
        self.step2 = Tread(width=span, depth=depth2, thickness=t).on(self.levels[1])
        self.rail = Rail(width=span, height=self.rail_h, thickness=s).at(0 * mm, self.rail_y, rail_top - self.rail_h)
        x = span / 2 - c / 2  # a cleat's middle, against a side's inside face
        self.cleats = {}
        for name, z, depth in (("1", zs[0], depth1), ("2", zs[1], depth2)):
            for hand, sx in (("l", -x), ("r", x)):
                cleat = Cleat(length=depth - 40 * mm).at(sx, 0 * mm, z - c)
                setattr(self, f"cleat{name}{hand}", cleat)
                self.cleats[name + hand] = cleat
        for hand, side in (("l", self.left), ("r", self.right)):
            for name in ("1", "2"):
                setattr(self, f"cl{name}{hand}", wood.butt(side, self.cleats[name + hand],
                                                           reason="a cleat is glued and screwed to the side's face"))
            setattr(self, f"rail_{hand}", wood.butt(side, self.rail, reason="the rail is glued and screwed between the sides"))

    def checks(self):
        for a in (self.step1, self.step2, self.rail, *self.cleats.values()):
            for side in (self.left, self.right):
                yield no_interference(a, side)


__main_part__ = Cleated
