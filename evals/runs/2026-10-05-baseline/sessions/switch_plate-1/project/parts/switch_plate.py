"""A cover plate for a US single-gang toggle light switch, printed in white PETG.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: cover the switch's mounting strap and the hole in the wall round an
  ordinary single toggle switch in a US house (given);
- what it holds or carries: nothing but its own weight; the only load is the
  two screws clamping it to the wall, square into its back face (assumed);
- plain or fancy: plain, a flat rectangular plate with a toggle opening (assumed);
- sizes: the standard US 1-gang plate, 2-3/4 x 4-1/2 in, the toggle opening and
  the screw centres of an ordinary toggle switch (assumed: the user gave no
  sizes, they said "ordinary", "standard toggle"; typical values below);
- fixings: the two screws from the old plate, 6-32 (#6-32 x 1/2 in, the
  usual wall plate screw), into the switch's strap (given: "the two screws from
  the old plate"; the thread and length are assumed);
- process, material: FDM, PETG (given: "printed"; the project's), white
  filament (given: "printed in white"; colour is not a model property);
- sits flat against the wall (given): the back is one flat face, nothing
  stands proud of it, no feature reaches behind it;
- must not crack when tightened (given): see "Not cracking" below.

Standard (working-to-a-standard): NEMA WD 6 / ANSI wall plate sizes as sold:
1-gang "standard" size, toggle opening, 3.281 in screw centres. The document is
not among aicad's sources: every value is marked typical (common wall plate
datasheets), and the user can check the opening and the screw spacing against
their old plate before printing.

Bill of materials (bought in, not modelled):
- 2 x #6-32 x 1/2 in wall plate screws, reused from the old plate (given).

Options considered (aicad compare of both, see below):
1. a flat plate, screws sitting proud on a flat seat round each hole: the way a
   plastic or metal wall plate is conventionally made, the most plastic under
   the screw head;
2. a plate with the holes countersunk 90deg to the head, the heads flush
   (options/switch_plate_csk.py, a subclass): tidier, but on a 3mm plate a
   cone for the 6.9mm head leaves 1.65mm under the head, less than the 2mm a
   screw load wants, and the cone wedges the plate open as the screw is
   tightened, the split the user fears.
Chosen: 1, a flat seat takes the screw's load square, with no wedge. The
comparison, `aicad compare parts/switch_plate.py options/switch_plate_csk.py`:
both 69.85 x 114.3 x 3mm, 29.25g against 29.21g (the cones remove little), but
the countersunk one fails its own check (1.65mm left under the head, 2mm
wanted) and warns potential-overhang x2 (the bed chamfer on the cone's rim
faces down 67.5deg), where the flat one has 7/7 checks and no lint. The
countersunk option stays in options/, not parts/, since it does not build clean.

Not cracking: a plate cracks from a wedging head, a hole too tight on the
screw, a sharp corner where the stress gathers, or a plate too thin to take the
wall's unevenness. So: a flat seat (no cone); the holes clearance holes
sized from the screw (ISO 273 normal plus the printer's 0.3mm, so the screw is
never gripped), the head 6.9mm over a 4.2mm hole
bears on a ring of plastic 1.35mm wide all round; every inside corner of the
toggle opening rounded 1.5mm; the plate 3mm thick (2mm or more where a screw
load goes through, designing-for-fdm); PETG, tougher than PLA; and the
load stated on the back face. Tighten until snug.

Orientation (designing-for-fdm): the front face lies on the bed, because it is
the plate's largest flat face and the visible one (the bed's face is the
smoothest), and nothing needs support: the opening and the holes are upright
walls. The screws' clamping load is square into the layers (compression), not
a bend across them. The back, facing up in the print, is the face against the
wall, one flat face. The bed face's edges, the outline, the opening and the
holes, are chamfered 0.4mm against the first layer's flare; the back's
outline edge is left sharp: it mates flat with the wall.

Departures from a skill's convention, and why: working-to-a-standard asks for
every value from the standard's document or the user; the document is not
available, so the values are typical, said so above. fitting-parts asks every
hole sized from its mating part: the opening is the commercial opening for a
toggle, which is itself the mating size, plus the printer's allowance
(fit(), the printed opening comes out 0.2 to 0.3mm under); the screws are
clearance() of a #6-32 Bolt of our own, since the catalog's smallest is M2."""
from aicad import (Bolt, Chamfer, Extrude, Holes, Length, Part, Sketch, check, clearance, fit, inch, min_wall, mm)

# the standard US 1-gang wall plate (NEMA WD 6, typical: common wall plate datasheets)
PLATE_WIDTH = 2.75 * inch  # across, along x, typical
PLATE_HEIGHT = 4.5 * inch  # up the wall, along y, typical
SCREW_PITCH = 3.281 * inch  # the two screws' centres, up the wall (the switch strap's holes), typical
OPENING_W = 0.406 * inch  # the toggle opening across, typical
OPENING_H = 0.937 * inch  # the toggle opening up the wall, typical (15/16 in)
# a #6-32 wall plate screw: major diameter 0.138 in; the head, a 6.9mm pan or oval head, typical
SCREW_6_32 = Bolt(name="6-32", d=0.138 * inch, head_d=6.9 * mm, head_h=2.0 * mm, nut_af=8 * mm, nut_h=2.4 * mm,
                  clearances={"close": 3.7 * mm, "normal": 3.9 * mm, "loose": 4.1 * mm})  # ISO 273 for 3.5mm, as M3.5


class SwitchPlate(Part):
    thickness: Length = 3 * mm  # 2mm or more where a screw load goes through; 3mm for the wall's unevenness
    corner: Length = 4 * mm  # the outline's corner radius
    opening_corner: Length = 1.5 * mm  # the opening's inside corners: the stress there
    bed_chamfer: Length = 0.4 * mm  # the bed face's edges, against elephant's foot
    screw: Bolt = SCREW_6_32

    def build(self):
        w, h = PLATE_WIDTH, PLATE_HEIGHT
        outline = (Sketch.path(start=(-w / 2, -h / 2)).line_to((w / 2, -h / 2)).fillet(self.corner)
                   .line_to((w / 2, h / 2)).fillet(self.corner).line_to((-w / 2, h / 2)).fillet(self.corner)
                   .close(fillet=self.corner))
        self.body = Extrude(outline, self.thickness)
        ow, oh = fit(OPENING_W, "clearance"), fit(OPENING_H, "clearance")
        a, b = ow / 2, oh / 2
        opening = (Sketch.path(start=(-a, -b)).line_to((a, -b)).fillet(self.opening_corner)
                   .line_to((a, b)).fillet(self.opening_corner).line_to((-a, b)).fillet(self.opening_corner)
                   .close(fillet=self.opening_corner))
        self.opening = Extrude(opening.on(self.body.end), self.thickness, cut=True)
        # the back face (body.end): n +z, u +x, v +y; the screws up and down the wall, on the centre line
        self.screws = Holes(clearance(self.screw), at=[(0 * mm, -SCREW_PITCH / 2), (0 * mm, SCREW_PITCH / 2)]).through(
            self.body.end)
        self.seat()
        self.edge = Chamfer(self.bed_chamfer, edges_of=self.body.start)
        # the wall holds the plate against its screws' clamp: a force into the back face; the screws carry no load=
        self.port("wall", self.body.end, load="down")
        self.port("fixings", self.screws, hardware=self.screw)

    def seat(self):
        """The screw heads' seat: flat, the plate's own front face (the option in switch_plate_csk.py sinks it)."""

    def checks(self):
        yield min_wall()
        hole = clearance(self.screw)
        yield check("the screw head bears on a ring of plastic 1mm or more wide round its hole (flat seat)",
                    (self.screw.head_d - hole) / 2 >= 1 * mm)
        yield check("the plate is 2mm or more thick where a screw load goes through (designing-for-fdm, typical)",
                    self.thickness >= 2 * mm)
        web = SCREW_PITCH / 2 - hole / 2 - fit(OPENING_H, "clearance") / 2
        yield check("the web between a screw hole and the toggle opening is 2mm or more, so it does not split",
                    web >= 2 * mm)
        yield check("every inside corner of the toggle opening is rounded 1mm or more (a crack starts at a sharp one)",
                    self.opening_corner >= 1 * mm)
        yield check("the screw head clears the plate's end by 3mm or more",
                    PLATE_HEIGHT / 2 - SCREW_PITCH / 2 - self.screw.head_d / 2 >= 3 * mm)
        yield check("the bed chamfer is 0.4 to 0.5mm (designing-for-fdm, typical)",
                    0.4 * mm <= self.bed_chamfer <= 0.5 * mm)


__main_part__ = SwitchPlate
