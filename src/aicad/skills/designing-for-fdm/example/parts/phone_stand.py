"""A printed desk stand for a phone, with a hole for its charging cable.

Intake:
- purpose: hold one phone, in its case, leaning back at a readable angle on a
  desk, and let a charging cable run out behind it (given);
- what it carries: the phone, about 0.25kg, sitting on the seat and leaning
  on the rest (assumed: any phone up to about 0.5kg);
- plain or fancy: plain, one printed part (given);
- constraints: PETG on a 0.4mm printer (given); a phone and case up to 12mm
  thick (given); a USB-C cable with a right-angle plug, whose overmold is
  about 12 x 7mm (assumed).

Options considered:
1. one profile (lip, seat, rest, foot) printed on its side (chosen): the
   profile lies in every layer, so the phone's weight bends the rest along
   the layers, and no face overhangs;
2. the same profile printed standing on its foot: the phone's lean would
   bend the rest's root across the layers, where a print splits, and the
   cable hole's roof would overhang (potential-overhang warns on it).
   load-across-layers stays silent there: the lean is 65deg from the print
   direction, and the lint reads a load's direction, not the bending it
   causes, so the orientation is decided here, by the rule;
3. two printed sides joined by a crossbar: more parts and fixings for nothing.

The design for FDM, rule by rule (designing-for-fdm):
- on its side, the face at y = -35mm on the bed (print_direction +y): one
  large flat face down, the loads along the layers;
- every wall 5mm, about uniform: no thick block to warp;
- the cable hole is horizontal in the print, 14mm across, so its top is a
  teardrop (45deg sides) pointing up the print direction (+y): sideways in
  use, where nobody sees it; no allow() needed;
- 2 to 3mm fillets in the inside corners the phone's weight bends;
- a 0.5mm chamfer round the bed face against the first layer's flare."""
import math

from aicad import (Angle, Chamfer, Datum, Extrude, Length, Part, Sketch, check, deg, min_wall, mm)


def teardrop(d):
    """A round hole d across with a 45deg pointed top along +y: it prints in an
    upright wall without support (a round top wider than 5mm does not)."""
    r = d / 2
    c = r * math.sqrt(0.5)  # where the 45deg sides touch the circle
    return (Sketch.path(start=(-c, c)).arc_to((c, c), through=(0 * mm, -r))
            .line_to((0 * mm, r * math.sqrt(2))).close())


class Stand(Part):
    width: Length = 70 * mm  # across, along y: the height it prints
    t: Length = 5 * mm  # every wall
    foot: Length = 95 * mm  # front to back, along x
    lip: Length = 20 * mm  # the lip's top above the desk
    channel: Length = 12 * mm  # the phone and its case, lip to rest
    rest: Length = 100 * mm  # the rest's front face, seat to top
    lean: Angle = 65 * deg  # the rest from the desk
    corner: Length = 2 * mm  # inside fillets on the load path (typical: 1mm or more)
    cable: Length = 14 * mm  # the cable hole: a right-angle USB-C overmold, 12 x 7mm, passes
    cable_up: Length = 15 * mm  # its centre up the rest's face from the seat

    def build(self):
        a = math.radians(self.lean / deg)
        up, back = (math.cos(a), math.sin(a)), (math.sin(a), -math.cos(a))  # along the rest; out of its back
        x0 = self.t + self.channel  # where the rest's front face meets the seat
        top_front = (x0 + self.rest * up[0], self.t + self.rest * up[1])
        top_back = (top_front[0] + self.t * back[0], top_front[1] + self.t * back[1])
        foot_back = top_back[0] - (top_back[1] - self.t) / up[1] * up[0]  # the rest's back face down to the foot
        # drawn on a plane square to y (n -y, u +x, v +z: `aicad help frames`), moved half the width to +y, so
        # the extrude along -y is centred
        self.side_plane = Datum.frame(at=(0 * mm, self.width / 2, 0 * mm), normal="-y")
        self.body = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((self.foot, 0 * mm), key="underside")
            .line_to((self.foot, self.t), key="heel")
            .line_to((foot_back, self.t), key="foot_top").fillet(3 * mm)
            .line_to(top_back, key="rest_back")
            .line_to(top_front, key="rest_top")
            .line_to((x0, self.t), key="rest_front").fillet(self.corner)
            .line_to((self.t, self.t), key="seat").fillet(self.corner)
            .line_to((self.t, self.lip), key="lip_back")
            .line_to((0 * mm, self.lip), key="lip_top")
            .close(key="front")
            .on(self.side_plane),
            self.width)
        # the rest's front face: u -y, v up its slope (+z projected onto it), centred; turn=90deg lays the
        # teardrop's point (its +y) on -u, so it points +y, up the print
        face_len = self.rest - self.corner  # the fillet shortens the face; its centre is half way up what is left
        self.cable_hole = Extrude(
            teardrop(self.cable).on(self.body.side["rest_front"],
                                    offset=(0 * mm, self.cable_up - self.corner - face_len / 2), turn=90 * deg),
            self.t + 2 * mm, cut=True)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.end)  # the face on the bed: against elephant's foot
        # the phone sits on the seat and leans on the rest: each load points into its face
        self.port("seat", self.body.side["seat"], load="down")
        self.port("rest_face", self.body.side["rest_front"], load=(math.sin(a), 0.0, -math.cos(a)))

    def checks(self):
        yield min_wall()
        yield check("the channel takes a phone in its case, 12mm (given)", self.channel >= 12 * mm)
        yield check("the cable hole passes a 12 x 7mm right-angle USB-C overmold (typical)", self.cable >= 13 * mm)
        yield check("the cable hole stays on the rest's face, clear of the seat and the top",
                    self.corner < self.cable_up - self.cable / 2 and self.cable_up + self.cable / 2 < self.rest / 2)
        # the phone leans on the rest: its centre is about half way up it, so it must fall inside the foot
        a = math.radians(self.lean / deg)
        yield check("the phone's weight falls over the foot, not behind it (it does not tip)",
                    self.t + self.channel + self.rest / 2 * math.cos(a) < self.foot)


__main_part__ = Stand
