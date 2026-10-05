"""The shelf the bracket hangs from, 18mm plywood (given): a context part,
modelled to show where the bracket goes, not made here. It carries the
bracket's four M5 screws in clearance holes and takes the monitor's weight
through them. The 600 x 250mm size is assumed; any shelf 18mm thick and deep
enough for the bracket works."""
from aicad import M5, Bolt, Box, Holes, Length, Part, clearance, mm

from parts.bracket import FIX_X, FIX_Y


class Shelf(Part):
    process = "none"  # not made here: a context part
    material = "plywood"
    width: Length = 600 * mm
    depth: Length = 250 * mm
    thickness: Length = 18 * mm  # given
    setback: Length = 70 * mm  # the bracket's web, behind the shelf's front edge
    screw: Bolt = M5

    def build(self):
        self.body = Box(self.width, self.depth, self.thickness)
        # the underside's frame: n -z, u -x, v +y, at the middle; the holes mirror the bracket's, in x and y
        at = [(u, self.setback + y - self.depth / 2) for u in (-FIX_X, FIX_X) for y in FIX_Y]
        self.screw_holes = Holes(clearance(self.screw), at=at).through(self.body.bottom)
        self.port("underside", self.body.bottom, load="up")  # the flange presses up on it (the prying contact at its rear edge)
        self.port("screws", self.screw_holes, hardware=self.screw)


__main_part__ = Shelf
