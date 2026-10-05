"""A printed cover plate for one US toggle light switch (a single-gang box).

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: cover the switch's box and the gap round the switch, in a house in
  the US (given); the standard toggle kind, one gang (given); the plate has
  the standard single-gang toggle opening and screw spacing (assumed: NEMA
  WD 6 sizes, below);
- what it carries: nothing but the two screws' clamping force (4 to 10 N.m of
  hand tightening is a few hundred N at the head, assumed); it takes no
  load from the switch (assumed: the toggle passes through the opening
  without touching it);
- plain or fancy: plain, flat, white; not a decorative plate (assumed);
- constraints: fdm in PETG on a 0.4mm printer (given: "printed"; PETG is the
  project's material); white filament, so no paint and no colour in the model
  (given); screwed on with the two screws from the old plate (given): the
  standard 6-32 machine screws, 1/2" long (assumed; the old screws are
  whatever the user has, and 6-32 is the NEMA WD 6 plate screw); sits flat on
  the wall, with no gap behind it (given); must not crack when the screws are
  tightened (given).

Sizes (US customary, from the public web; each constant below names its page):
- the standard-size single-gang plate is 2-3/4" x 4-1/2" (69.85 x 114.3mm);
  the midsize and jumbo plates are bigger, and hide more of a ragged hole in
  the drywall; standard is the conventional answer (assumed);
- the toggle opening is 13/32" x 15/16" (10.3 x 23.8mm);
- the two screws sit 2-3/8" (60.3mm) apart, centre to centre, on the long
  centre line, one above and one below the opening (device mount: they go into
  the switch's own yoke, not the box);
- the plate is 5/32" (about 4mm) deep on a commercial plate; this one is a flat
  4mm slab.

Options considered:
1. a flat slab with the screws in counterbores (chosen): the screw heads rest
   on a flat seat, the clamping load is spread over the head's ring, and the
   plastic is loaded in compression through the thickness, on the layers
   (the plate prints flat, so the screw's force is normal to the layers);
2. the same slab with a countersunk, tapered screw hole, as on commercial
   plates (a 5/16" top tapering to 3/16"): a cone is a wedge, and a printed
   plate (PETG, no yield like die-cast or injection-moulded ABS) splits from
   the hole when a screw is run down on it; the counterbore has no wedge;
3. a plate printed standing up on its edge: no gain, a plate has no bending
   load, and it would be loaded across the layers where the screws clamp it.

The design for FDM, rule by rule (designing-for-fdm):
- the back, the face that sits on the wall, is on the bed: one large flat face
  down, so the plate sits flat on the wall (the user's requirement: a flat
  back that prints from the first layer, no warp from a raised border);
- the screws clamp the plate along z, normal to the layers: the load is
  compression through the layers, and the hole's wall is a ring of
  concentric perimeters, which hoop-strengthens it;
- no overhang: the counterbore is open upward and its floor is a flat face
  looking up, the opening is a straight cut through; nothing faces down;
- the opening's corners and the screw holes are rounded so no sharp inside
  corner starts a crack; the plate's corners are R4mm;
- a 0.5mm chamfer round the bed face's outside edge against the first layer's
  flare (elephant's foot), which would otherwise lift the plate's edge off
  the wall and rock it;
- the front edge has a 1mm fillet (an upward edge, any fillet prints).

Bill of materials:
- 2 x #6-32 x 1/2" machine screws, pan or binder head (the old plate's), into
  the switch's tapped yoke holes.

Departures from a skill's convention, and why: designing-for-fdm asks for
2mm where a screw's load passes through a wall; the plate is 4mm, with 2.8mm
left under the head, which holds. A commercial plate has a tapered hole; this
has a counterbore (option 2 above)."""
from aicad import Bolt, Chamfer, Extrude, Fillet, Holes, Length, Part, Sketch, check, clearance, min_wall, mm

# A #6-32 machine screw: major diameter 0.138" (3.51mm); the pan head is 0.256" to 0.270" across
# (6.5 to 6.9mm) and 0.083" to 0.096" high; a plate screw is a 1/2" machine screw.
# https://screwsandbolts.com/products/phillips-pan-head-machine-screw-6-diameter
# https://shuntool.com/article/switch-plate-screw-size-spacing   (6-32, 5/16" or 1/2")
# clearances = the hole sizes we want from clearance(), which adds the project's [fits] clearance
# (0.3mm); a #6 normal clearance hole is about 3.7mm (0.1495" to 0.161"), so base 3.5mm here.
SCREW_6_32 = Bolt(name="6-32", d=3.51 * mm, head_d=6.9 * mm, head_h=2.4 * mm, nut_af=7.9 * mm, nut_h=2.4 * mm,
                  clearances={"close": 3.5 * mm, "normal": 3.6 * mm, "loose": 3.8 * mm})


def rounded_rect(w, h, r):
    """A w x h rectangle centred on the sketch origin, corners rounded to r."""
    x, y = w / 2, h / 2
    return (Sketch.path(start=(-x, -y)).line_to((x, -y)).fillet(r).line_to((x, y)).fillet(r)
            .line_to((-x, y)).fillet(r).close(fillet=r))


class SwitchPlate(Part):
    width: Length = 2.75 * 25.4 * mm  # 2-3/4": NEMA WD 6 standard single-gang, 2.74" min. https://www.archtoolbox.com/electrical-faceplate-types-and-dimensions/
    height: Length = 4.5 * 25.4 * mm  # 4-1/2" (archtoolbox: 4.490"; kyleswitchplates.com/switch-plate-size-reference-information/: 4-1/2")
    t: Length = 4 * mm  # 5/32" (3.97mm) deep, kyleswitchplates.com/switch-plate-size-reference-information/
    corner: Length = 4 * mm  # the plate's corner radius (assumed: commercial plates are rounded about this much)
    open_w: Length = 13 / 32 * 25.4 * mm  # the toggle opening, 13/32" (10.3mm) wide; archtoolbox: 0.401" kyleswitchplates: 13/32"
    open_h: Length = 15 / 16 * 25.4 * mm  # and 15/16" (23.8mm) high; archtoolbox: 0.925", kyleswitchplates: 15/16"
    open_corner: Length = 1 * mm  # the opening's inside corners (designing-for-fdm: 1mm or more)
    screw_pitch: Length = 2.375 * 25.4 * mm  # 2-3/8" centre to centre: device-mount toggle plate screws; kyleswitchplates.com/how-to-measure-screw-spacing-on-wall-switchplates/ and shuntool.com/article/switch-plate-screw-size-spacing
    seat: Length = 1.2 * mm  # the counterbore's depth: the head sits 1.2mm into the plate, 2.8mm left under it
    seat_margin: Length = 0.6 * mm  # the counterbore's extra width over the head (0.3mm a side)
    screw: Bolt = SCREW_6_32

    def build(self):
        # The plate's back is on the bed (z = 0), its front up (z = t): drawn on the origin, extruded up.
        self.body = Extrude(rounded_rect(self.width, self.height, self.corner), self.t)
        # The opening, cut down through the plate from the front, u across (x), v up the plate (y).
        self.opening = Extrude(rounded_rect(self.open_w, self.open_h, self.open_corner).on(self.body.end),
                               self.t + 1 * mm, cut=True)
        pos = [(0 * mm, self.screw_pitch / 2), (0 * mm, -self.screw_pitch / 2)]
        # The screws' clearance holes, then each head's flat counterbore, drilled from the front.
        self.holes = Holes(clearance(self.screw), at=pos).through(self.body.end)
        self.seats = Holes(self.screw.head_d + self.seat_margin, depth=self.seat, at=pos).through(self.body.end)
        # The bed face's edge, against elephant's foot: the back's outer edge only.
        self.bed_edge = Chamfer(0.5 * mm, edges_between=(self.body.start, self.body.side))
        self.front_edge = Fillet(1 * mm, edges_between=(self.body.end, self.body.side))
        # Each screw head presses down on its counterbore's floor: the force the screws put on the plate, the
        # plate squeezed between head and wall, in compression through the layers. The wall's face (the plate's
        # back) is a seat, not a payload: it carries no load of its own beyond the plate's weight.
        self.port("head_seats", self.seats.bottom, load="down")
        self.port("wall", self.body.start)
        self.port("fixings", self.holes, hardware=self.screw)

    def checks(self):
        yield min_wall()
        yield check("the standard single-gang plate is 2-3/4 x 4-1/2 in (NEMA WD 6, typical)",
                    abs(self.width - 2.75 * 25.4 * mm) < 0.1 * mm and abs(self.height - 4.5 * 25.4 * mm) < 0.1 * mm)
        yield check("the screws are 2-3/8 in (60.3mm) apart, centre to centre (typical, device-mount toggle)",
                    abs(self.screw_pitch - 2.375 * 25.4 * mm) < 0.1 * mm)
        yield check("the screw heads' counterbores do not touch each other or the opening",
                    self.screw_pitch / 2 - (self.screw.head_d + self.seat_margin) / 2 > self.open_h / 2)
        yield check("2mm or more of plate is left under each screw head, where the clamping load goes",
                    self.t - self.seat >= 2 * mm)
        yield check("the counterbore is wider than a #6 pan head's 0.270 in (6.86mm) maximum, with 0.3mm a side",
                    self.screw.head_d + self.seat_margin >= 0.270 * 25.4 * mm + 0.6 * mm)
        seat_d = self.screw.head_d + self.seat_margin
        yield check("2mm or more of plate round each counterbore, sideways and to the plate's ends, so it does not split",
                    min(self.width / 2 - seat_d / 2, self.height / 2 - self.screw_pitch / 2 - seat_d / 2) >= 2 * mm)
        yield check("the toggle opening clears the counterbores by 2mm or more along the plate",
                    self.screw_pitch / 2 - seat_d / 2 - self.open_h / 2 >= 2 * mm)


__main_part__ = SwitchPlate
