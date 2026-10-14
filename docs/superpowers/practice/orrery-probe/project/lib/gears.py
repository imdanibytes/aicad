"""The orrery's printed gears: one gear class with an optional hub, keyed to a D-cut rod, on bearings, or pressed on a tube.

Each prints flat, its gear on the bed (its origin is on the axis at the gear's bottom face, a tooth on +x at turn 0,
as mech.SpurGear's is, so mech.Train and mech.meshes read it the same way). The hub stands on the gear's top face.
"""
from aicad import BEARING_608, Cylinder, Extrude, Holes, Length, Part, Shaft, Sketch, hole, mm
from aicad.kits import mech

from lib.dims import SHAFT, SHAFT_FLAT, W, X

LIP = ("the bearing seat's retaining step is the 0.95mm ring left round the maker's 20.2mm opening (Da max): it prints as a "
       "1mm overhang")
D8 = Shaft("D8", SHAFT, "stated: an 8mm rod filed to 7.5mm across the flat (as examples/slide's); typical",
           flat=SHAFT_FLAT)


class HubGear(Part):
    """A spur gear W wide with an optional hub on top. `pockets` presses 608s in from the bottom face (1) or from both
    faces (2: the hub's bore between them; a gear that turns on a pin); `press` bores it round for a tube pressed in;
    otherwise a D-bore keys it to a D-cut 8mm rod."""

    spec: mech.GearSpec = X
    hub_d: Length = 0 * mm
    hub_h: Length = 0 * mm
    pockets = 0  # a plain attribute (an int is no parameter): the subclasses below set it
    press: Length = 0 * mm

    def build(self):
        self.gear = Extrude(mech.gear_sketch(self.spec), W)
        top = self.gear.end
        if self.hub_h > 0 * mm:
            self.hub = Extrude(Sketch.circle(self.hub_d / 2).on(self.gear.end), self.hub_h)
            top = self.hub.end
        if self.pockets:
            self.seat = Holes(hole.bore(BEARING_608, fit="press", shoulder=True)).through(self.gear.start)
            self.allow("potential-overhang", on=self.seat, reason=LIP)
            if self.pockets == 2:
                self.seat_top = Holes(hole.bore(BEARING_608, fit="press", shoulder=True)).through(top)
        elif self.press > 0 * mm:
            self.seat = Holes(hole.bore(self.press, fit="press")).through(top)
        else:
            self.bore = Holes(hole.bore(D8, fit="snug")).through(top)


class Spacer(Part):
    """A printed sleeve on a rod between two gears or a gear and a bearing: it sets their height. Prints on its end."""

    od: Length = 12 * mm
    height: Length = 3 * mm

    def build(self):
        self.body = Cylinder(self.od / 2, self.height)
        self.bore = Holes(hole.bore(SHAFT, fit="slide")).through(self.body.top)


class IdlerGear(HubGear):
    """A gear that turns on a pin: one 608 pressed in from its bottom face, a hub over it for the lip."""

    pockets = 1


class PivotGear(HubGear):
    """A gear on a long hub that turns on a pin: a 608 pressed in from each face."""

    pockets = 2


class DRod(Part):
    """An 8mm steel rod with the D-cut filed along its length, bought in and finished by hand: not printed, modelled for
    the checks (aicad.parts has no D-cut rod; its flat faces +v of its own frame, as the gears' D-bores do). Origin at
    its bottom end."""

    process = "none"
    material = "steel"
    length: Length = 50 * mm

    def build(self):
        self.body = Extrude(Sketch.d_shape(SHAFT, SHAFT_FLAT), self.length)
