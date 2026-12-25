"""The cover over the control boards, the GPS and the radio receiver on its roof."""
from aicad import M3_FLAT, Datum, Extrude, Fillet, Holes, Part, Sketch, hole, min_wall, mm, xyz
from model.airframe.plates import CANOPY_SCREWS, TIE_X, tie_slots
from model.dims import PLATE_TOP

LONG, WIDE, HIGH, WALL = 64.0, 58.0, 33.0, 2.0
DOOR, DOOR_H = 48.0, 15.0  # the openings low in its long sides, for the motors' leads
BACK_DOOR = 13.0         # and in its back, for the battery's
LEADS_X, LEADS_Y = 19.0, 5.0          # the hole in its roof for the leads of what stands there


class Canopy(Part):
    """A sintered nylon box, open below, on two countersunk screws through tabs at its front and back. In the drone's axes."""

    def build(self):
        self.deck = Datum.offset(self.origin, PLATE_TOP * mm)
        self.shell = Extrude(Sketch.rect(LONG * mm, WIDE * mm).on(self.deck), HIGH * mm)
        self.under_roof = Datum.offset(self.deck, (HIGH - WALL) * mm)
        self.inside = Extrude(Sketch.rect((LONG - 2 * WALL) * mm, (WIDE - 2 * WALL) * mm).on(self.under_roof), (HIGH - WALL) * mm, cut=True)
        self.edges = Fillet(4 * mm, edges_of=self.shell.end)
        middle = PLATE_TOP + DOOR_H / 2
        self.beside = Datum.frame(at=(0 * mm, WIDE / 2 * mm, middle * mm), normal="+y")
        self.doors = Extrude(Sketch.rect(DOOR * mm, DOOR_H * mm).on(self.beside), until="all", cut=True)
        self.behind = Datum.frame(at=(-LONG / 2 * mm, 0 * mm, middle * mm), normal="-x")
        self.back_door = Extrude(Sketch.rect(BACK_DOOR * mm, DOOR_H * mm).on(self.behind), WALL * mm, cut=True)
        self.lead_hole = Extrude(Sketch.rect(14 * mm, 6 * mm).on(self.shell.end, offset=(LEADS_X * mm, LEADS_Y * mm)), WALL * mm, cut=True)
        self.front_tab = Extrude(Sketch.rect(14 * mm, 16 * mm).on(self.deck, offset=(36 * mm, 0 * mm)), 3 * mm)
        self.back_tab = Extrude(Sketch.rect(23 * mm, 20 * mm).on(self.deck, offset=(-40.5 * mm, 0 * mm)), 3 * mm)
        self.tab_top = Datum.offset(self.deck, 3 * mm)
        self.screws = Holes(hole.clearance(M3_FLAT, seat="countersink"), at=[xyz(x=x * mm, y=y * mm) for x, y in CANOPY_SCREWS]).through(self.tab_top)
        self.tie_slots = Extrude(tie_slots(self.tab_top), 3 * mm, cut=True)
        self.lead_tie = Datum.frame(at=((TIE_X - 3.5) * mm, 0 * mm, (PLATE_TOP + 3 + 3.25) * mm), normal="-x")
        self.port("tie", self.lead_tie)  # the battery's lead lies on the back tab
        self.port("roof", self.shell.end)

    def checks(self):
        yield min_wall(1 * mm)
