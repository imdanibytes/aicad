"""A cover plate for one US toggle light switch, printed flat.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: cover an ordinary single toggle (not decorator) light switch in a US
  house, on the wall (given);
- what it carries: nothing but its own weight; the only load is the screws
  clamping it to the wall, about a hand-tight turn of a screwdriver (assumed);
- plain or fancy: plain, a flat plate, no visible fixings beyond the two screw
  heads (assumed);
- constraints: PETG on a 0.4mm printer (given: fdm, PETG); white filament
  (given: colour is not modelled); screwed on with the two screws from the old
  plate (given): the standard toggle plate's two #6-32 screws, 3.281in (83.3mm)
  apart, one above and one below the toggle (assumed: the NEMA WD 6 / UL 514
  single-gang layout); it must sit flat against the wall (given) and not crack
  when the screws are tightened (given);
- plate size: the standard single-gang plate, 2.75 x 4.5in (69.85 x 114.3mm),
  4mm thick, corners rounded 3mm (assumed; the "midway" and "jumbo" plates are
  larger);
- toggle opening: 10.5 x 23.8mm (about 0.41 x 0.94in), a toggle lever's slot
  with a little play, its corners rounded 1mm (assumed).

Bill of materials (bought in, not modelled):
- 2 x #6-32 screws, the old plate's (given: reused), assumed 1/2in (12.7mm)
  long with an oval or pan head about 7.6mm across. They thread into the
  switch's yoke (tapped #6-32 ears), not into the plate: a clearance hole.
  This plate is 4mm thick against the old plastic plate's roughly 2.5 to 3mm,
  so a screw reaches 1 to 1.5mm less far into the yoke: 12.7mm less the plate's
  4mm still leaves 8.7mm of screw past the plate, more than the yoke's ear
  needs (assumed); if the old screws are shorter than 1/2in, buy 6-32 x 1/2in.
The plate's two screw holes are sized from a custom Bolt below, because the
catalog has no #6-32.

Options considered:
1. a flat, solid plate with the two screw holes countersunk 90deg from the
   front, printed front face down (chosen): the countersink is a 45deg cone, so
   the print needs no support and no bridge, the screw head sits flush and
   bears on a cone, not on a thin ledge; the visible face is the smooth one on
   the bed;
2. the same plate with counterbored holes (a cylindrical pocket for the head,
   8mm across and 2.5mm deep): printed front down the pocket's floor is a flat
   8mm roof over the hole (a bridge: potential-overhang x2), it leaves only
   1.5mm of plate under the head where a screw load goes through (2mm wanted),
   and a square ledge under the head, where the plate cracks first; modelled
   in alt/switch_plate_counterbore.py and compared with `aicad compare
   parts/switch_plate.py --option "counterbore alt/switch_plate_counterbore.py"`:
   both 69.85 x 114.3 x 4mm, mass 38.99g (countersunk) against 38.84g, so no
   weight is gained; the countersunk plate passes 9/9 checks with no lint, the
   counterbored one fails its 2mm check (1/2) and warns potential-overhang x2;
3. a moulded-style plate with a raised rim and a hollow back: the usual plastic
   plate, but its rim's underside overhangs when printed front down and the
   thin hollow back cracks at the screws; a 4mm solid plate is stiffer and
   prints without support.
Chosen: 1.

How it carries the screws' clamp (designing-an-object loads):
- the wall holds the plate up against the screws: the back face is a port with
  load="up" (the wall's reaction on it, into the face);
- the screws are the hole-pattern port `screws`, whose hardware is the #6-32
  screw (the pattern takes no load=; the load is on the face port at the same
  interface, the back);
- to avoid cracking: 4mm of plate, each countersink leaves 2mm or more of
  full-diameter hole wall under the head (2mm where a screw load goes through
  the wall), the toggle opening's inside corners are rounded 1mm, the screw
  holes' centres sit 15.5mm from the plate's edge (11.5mm to the countersink's
  rim) and the countersinks' rims 25.8mm from the opening, and the
  countersink is a cone, so the screw head presses the plate through the cone
  rather than pinching a rim.

The design for FDM, rule by rule (designing-for-fdm):
- orientation: the front face (the visible one) lies on the bed, back face up,
  so [fdm] print_direction is [0, 0, -1]. Why: it is the largest flat face,
  it comes out smoothest on the bed, and the only load is the screws' clamp,
  a compression through the plate that points toward the bed: the layers are
  pressed together, not pulled apart (the load-across-layers lint stays
  silent). The plate does not bend or flex in use;
- bed face: the front, 70 x 114mm and flat; no feature reaches below it. The
  back face, which sits against the wall, is the top surface of the print:
  flat, with no feature standing out of it;
- overhangs: the countersink is a 45deg cone, the steepest face that prints
  without support (max 45deg), and the only face that faces down; the
  opening's and the holes' walls stand upright;
- round tops: the screw holes are 4.1mm across, under the 5mm a round top
  prints; the opening is a rounded rectangle whose walls are upright (it is
  cut straight through the layers), so its sides do not overhang;
- the wall is 4mm everywhere (uniform, over the 1.2mm minimum and the 2mm a
  screw load wants), with no pocket, rib or hollow;
- the bed face's outline and the opening's edge carry a 0.4mm chamfer against
  the first layer's flare. The countersinks' rims on the bed are left without
  one: a chamfer there would face down 67.5deg from vertical and overhang;
  the cone's own rim is the sharp 45deg edge the screw head seats in.

Departures from a skill's convention, and why: none known. The 4mm thickness
is above the skill's 2mm screw wall because the countersink consumes 2mm of
it."""
from aicad import Bolt, Chamfer, Extrude, Holes, Length, Part, Sketch, check, clearance, min_wall, mm

# A #6-32 machine screw (ASME B18.6.3): 0.138in (3.5mm) major diameter; heads
# about 7.6mm across (assumed, an oval/pan head). The clearance hole is
# the #6 drill series (0.1495in, 3.8mm, normal fit); clearance() adds the
# printer allowance.
SCREW_6_32 = Bolt(name="#6-32", d=3.5 * mm, head_d=7.6 * mm, head_h=2.3 * mm, nut_af=8 * mm, nut_h=2.4 * mm,
                  clearances={"close": 3.6 * mm, "normal": 3.8 * mm, "loose": 4.3 * mm})


def rounded(width, height, r):
    """A width x height rectangle about the origin, its corners rounded to r."""
    u, v = width / 2, height / 2
    return (Sketch.path(start=(-u, -v)).line_to((u, -v)).fillet(r).line_to((u, v)).fillet(r)
            .line_to((-u, v)).fillet(r).close(fillet=r))


class SwitchPlate(Part):
    width: Length = 69.85 * mm  # 2.75in, across (x)
    height: Length = 114.3 * mm  # 4.5in, up the wall (y)
    t: Length = 4 * mm  # the plate's thickness, wall to front
    corner: Length = 3 * mm  # the outline's corner radius
    open_w: Length = 10.5 * mm  # the toggle opening, across
    open_h: Length = 23.8 * mm  # the toggle opening, up the wall
    open_r: Length = 1 * mm  # its inside corners (typical: 1mm or more on the load path)
    pitch: Length = 83.34 * mm  # 3.281in between the two screw holes
    head_play: Length = 0.4 * mm  # the countersink's play round the screw head (typical, fitting-parts)
    bed_edge: Length = 0.4 * mm  # the bed face's chamfer against the first layer's flare
    screw: Bolt = SCREW_6_32

    def build(self):
        self.plate = Extrude(rounded(self.width, self.height, self.corner), self.t)
        # the opening, cut through the plate from the front face: centred
        self.opening = Extrude(rounded(self.open_w, self.open_h, self.open_r).on(self.plate.end),
                               self.t, cut=True)
        # the two screw holes, one above and one below the opening, on the front face's centre line
        self.fixings = Holes(clearance(self.screw), at=[(0 * mm, self.pitch / 2), (0 * mm, -self.pitch / 2)]).through(
            self.plate.end)
        # a 90deg countersink: a 45deg cone, so it prints without support with the front up; it reaches
        # the screw head's size plus its play across at the front face
        seat = self.screw.head_d + self.head_play
        sink = (seat - clearance(self.screw)) / 2
        self.countersink = Chamfer(sink, edges_between=(self.plate.end, self.fixings.wall))
        # the bed face's edges: a 0.4mm chamfer against elephant's foot
        self.bed = Chamfer(self.bed_edge, edges_between=(self.plate.end, self.plate.side))
        # the opening's edge on the bed face too, so the first layer's flare does not close the toggle's slot
        self.bed_opening = Chamfer(self.bed_edge, edges_between=(self.plate.end, self.opening.side))
        # the wall holds the plate up against the screws' clamp; the screws are a hole pattern
        self.port("wall", self.plate.start, load="up")
        self.port("screws", self.fixings, hardware=self.screw)

    def checks(self):
        yield min_wall()
        yield check("the plate is the standard single-gang 2.75 x 4.5in (NEMA WD 6, typical)",
                    abs(self.width - 69.85 * mm) < 0.5 * mm and abs(self.height - 114.3 * mm) < 0.5 * mm)
        yield check("the screw holes are 3.281in (83.3mm) apart, the toggle yoke's pitch (typical)",
                    abs(self.pitch - 83.34 * mm) < 0.1 * mm)
        yield check("the toggle opening is at least a 0.4 x 0.9in lever's slot (typical)",
                    self.open_w >= 10.2 * mm and self.open_h >= 23 * mm)
        d = clearance(self.screw)
        seat = self.screw.head_d + self.head_play  # across the countersink at the front face
        sink = (seat - d) / 2
        yield check("the countersink takes the screw head with its play (head 7.6mm, assumed)",
                    seat >= self.screw.head_d + 0.2 * mm)
        yield check("2mm or more of full-diameter hole wall is left under the countersink, so the head does "
                    "not crack through (designing-for-fdm: 2mm where a screw load goes through)",
                    self.t - sink >= 2 * mm)
        yield check("the screw hole leaves 5mm or more of plate to the nearest edge, so it does not split out "
                    "(typical: more than the hole's diameter plus the countersink's rim)",
                    (self.height - self.pitch) / 2 - seat / 2 >= 5 * mm)
        yield check("the toggle opening stays 10mm or more clear of each screw hole's countersink (typical)",
                    (self.pitch - self.open_h) / 2 - seat / 2 >= 10 * mm)
        yield check("the toggle opening's inside corners are rounded 1mm or more (designing-for-fdm corners)",
                    self.open_r >= 1 * mm)


__main_part__ = SwitchPlate
