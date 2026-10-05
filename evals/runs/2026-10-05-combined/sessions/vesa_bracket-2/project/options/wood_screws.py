"""Option 3: wood screws up into the plywood's underside, no hole through the shelf
(aicad compare parts/vesa_bracket.py --option "wood options/wood_screws.py")."""
from aicad import Bolt, Chamfer, Holes, check, clearance, mm

from parts.vesa_bracket import FLANGE_DEPTH, FLANGE_SCREW_X, FLANGE_SCREW_Y, Bracket, Mounted, Shelf

# a 5mm wood screw (ISO 7050 countersunk, 25mm long), not in the catalog: its clearance hole is ISO 273's 5.5mm
WOOD5 = Bolt(name="WOOD5", d=5 * mm, head_d=10 * mm, head_h=3 * mm, nut_af=8 * mm, nut_h=4 * mm,
             clearances={"close": 5.3 * mm, "normal": 5.5 * mm, "loose": 5.8 * mm})
WOOD_L = 25 * mm


class WoodBracket(Bracket):
    def add_fixings(self):
        at = [(sx * FLANGE_SCREW_X, y - FLANGE_DEPTH / 2) for sx in (-1, 1) for y in FLANGE_SCREW_Y]
        self.screw_holes = Holes(clearance(WOOD5), at=at).through(self.profile.side["flange_top"])
        self.sink = Chamfer(2.25 * mm, edges_between=(self.profile.side["flange_under"], self.screw_holes.wall))
        self.port("fixings", self.screw_holes, hardware=WOOD5)


class UndrilledShelf(Shelf):
    through = False


class WoodMounted(Mounted):
    bracket_cls = WoodBracket
    shelf_cls = UndrilledShelf

    def fixing_checks(self):
        into_ply = WOOD_L - self.bracket.flange_t  # the screw's length in the plywood
        yield check("the wood screws stop 4mm or more short of the shelf's top face",
                    into_ply <= self.shelf.thickness - 4 * mm)


__main_part__ = WoodMounted
