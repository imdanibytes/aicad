"""The carriage, its M10 thumb screw and the rail, printed in PETG.

The carriage is an inverted U that rides the rail: a 14mm web above the rail (the M10 thumb screw is tapped through
it and pushes down on the rail's top to clamp), a skirt each side. Its +y skirt is the face the rack's back is
fixed to. It prints web down (print_direction -z), the tapped hole vertical, the channel open upward.
The rail is a 14 x 10mm bar with a 6mm flange at its housing end, bolted to the housing's ear by two M4 bolts
(their nuts in hex pockets in the flange). It prints lying on its 14mm face, the flange standing."""
from aicad import (M4, Chamfer, Datum, Cylinder, Extrude, Holes, Length, Part, Sketch, Thread, check, clearance, deg, hole,
                   min_wall, mm, thread, xyz)
from parts.housing import RAIL_BOLT_Y, RAIL_BOLT_Z
from parts.layout import RACK_H

M10 = thread.metric("M10")
CAR_LEN = 32*mm  # along the rack
SKIRT = 4*mm
RAIL_W, RAIL_H = 14*mm, 10*mm
SLIDE_CLEAR = 0.4*mm  # a side, the carriage on its rail
WEB = 14*mm  # M10 thread engages at least 0.8·d = 8mm
CHANNEL_W = RAIL_W + 2 * SLIDE_CLEAR
RAIL_Y = -37.9*mm  # the rail's centre line, in the world
RAIL_X0 = -226*mm  # the rail's free end
FLANGE_X = (-36*mm, -30*mm)  # the flange sits on the housing's ear (x = -30)


class Carriage(Part):
    """The carriage, in its own frame: origin on the rack's back at the carriage's -x end and the rack's bottom
    edge (so z = 0 is the rack's bottom, y = 0 its back, y < 0 away from the rack), x along the rack. The rail runs
    in the channel, its top 0.3mm under the web."""

    process = "fdm"
    print_direction = (0, 0, -1)  # web down on the bed, the channel opening upward

    def build(self):
        z0, z_web = -4*mm, 4.3*mm  # the skirts' feet; the channel's roof (rail top at 4.0mm, rail bottom at -6mm)
        top = z_web + WEB
        width = 2 * SKIRT + CHANNEL_W
        self.body = Extrude(Sketch.rect(CAR_LEN, width).at(CAR_LEN / 2, -width / 2, z0), top - z0)
        # an end plate 3mm past the rack's end, over the rack's whole section (y to +10): the rack pulls the carriage by it
        # when it runs out; the other way the rack is bonded to the skirt
        self.stop = Extrude(Sketch.rect(3*mm, width + RACK_H).at(-1.5*mm, (RACK_H - width) / 2, z0), top - z0)
        # the channel, cut through along x from the -x end: y from -SKIRT to -SKIRT - CHANNEL_W
        chan_h = z_web - z0
        # (the stop's face is the carriage's -x end now: u runs -y, v +z from the face's middle, y = -6.4mm, z = 7.15mm)
        self.channel = Extrude(Sketch.rect(CHANNEL_W, chan_h).on(self.stop.side["-u"], offset=(
            -(-SKIRT - CHANNEL_W / 2 - (RACK_H - width) / 2), (z0 + chan_h / 2) - (z0 + top) / 2)), None, cut=True)
        mid_y = -SKIRT - CHANNEL_W / 2
        self.tapped = Holes(hole.tapped(M10), at=[xyz(x=CAR_LEN / 2, y=mid_y)]).through(self.body.end)
        self.allow("potential-overhang", on=self.tapped, reason="an internal thread's flank, as in any printed nut")
        self.rack_face = Datum.frame(normal="+y")
        self.port("mount", self.rack_face)  # the skirt's face the rack's back is fixed to
        self.mouth = Datum.frame(at=(CAR_LEN / 2, mid_y, top), normal="+z")
        self.port("lock", self.mouth)  # the tapped hole's mouth

    def checks(self):
        yield min_wall()
        yield check("the web is thick enough for 0.8·d of M10 thread", WEB >= 0.8 * 10*mm)


class ThumbScrew(Part):
    """An M10 thumb screw: a 20mm knob and 15mm of thread under it, tip down. It prints knob down on the bed (thread
    up, vertical), print_direction -z in its assembled pose."""

    print_direction = (0, 0, -1)

    def build(self):
        self.knob = Cylinder(10*mm, 8*mm)
        self.thread = Thread(M10, 15*mm).on(self.knob.bottom, turn=170*deg)  # phase: a window clear of the carriage's thread (140 to 220deg)
        self.allow("potential-overhang", on=self.thread, reason="a 60deg thread's flank, as on any printed screw")
        self.under = Datum.frame(normal="-z")
        self.port("seat", self.under)  # the knob's underside, on the web's top


class Rail(Part):
    """The rail, modelled in the world: 14 x 10mm along -x from the flange at the housing, centred on y = RAIL_Y,
    z 0 to 10. The flange (6mm, 24mm tall... ) takes two M4 bolts, their nuts in hex pockets."""

    def build(self):
        w = RAIL_Y
        self.bar = Extrude(Sketch.rect(FLANGE_X[0] - RAIL_X0, RAIL_W).at((FLANGE_X[0] + RAIL_X0) / 2, RAIL_Y, 0*mm), RAIL_H)
        self.flange = Extrude(Sketch.rect(FLANGE_X[1] - FLANGE_X[0], 28*mm).at((FLANGE_X[0] + FLANGE_X[1]) / 2, -42*mm, 0*mm), 18*mm)
        bolts = [xyz(y=RAIL_BOLT_Y, z=RAIL_BOLT_Z[0]), xyz(y=RAIL_BOLT_Y, z=RAIL_BOLT_Z[1])]
        self.bolt_holes = Holes(hole.clearance(M4), at=bolts).through(self.flange.side["-u"])
        nut = Sketch.polygon(6, across_flats=M4.nut_af + 0.4*mm).on(self.flange.side["-u"], turn=30*deg).at_each(bolts)
        self.nut_pockets = Extrude(nut, M4.nut_h + 0.4*mm, cut=True)
        self.allow("potential-overhang", on=self.nut_pockets, reason="a flat-roofed hex pocket: a 7.4mm bridge, under 10mm")
        self.bed_edge = Chamfer(0.5*mm, edges_of=self.bar.start)
        self.port("mount", self.bolt_holes, hardware=M4)

    def checks(self):
        yield min_wall()


__main_part__ = Rail
