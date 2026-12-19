"""A printed wall hook: a back plate with two countersunk screw holes, and a
curved arm with a lip, printed on its side.

Intake (given = from the task, assumed = my choice):
- purpose: hang a coat, a bag or a towel by its loop or strap on a wall (given:
  "a wall hook"; the use is assumed);
- what it carries: up to about 3kg pulling straight down on the seat (assumed:
  a heavy winter coat; no weight was given);
- plain or fancy: plain, one printed part, screws countersunk so they do not
  catch the cloth (given: countersunk screw holes);
- constraints: FDM, PETG (given), 0.4mm nozzle (assumed); two 4mm screws into
  a timber wall or door, listed below (assumed); straps up to about 20mm thick
  (assumed).

Bill of materials (bought in, named, not modelled):
- 2 x M4 countersunk (90deg, flat head) wood screws, about 8mm across the head,
  40mm long, into a stud or timber (assumed); a masonry wall takes plugs.

Options considered:
1. a J hook: a back plate screwed to the wall, an arm out from it that curves
   up through a quarter circle into a lip, printed on its side so that the
   arm's bending runs along the layers (chosen);
2. a straight peg with a knob, printed standing on its plate: less to print,
   but the peg's root is loaded across the layers and snaps there;
3. the same J printed standing on the plate's back: the load runs across the
   layers at the arm's root, where a print splits.
Chosen: 1, because the load decides the orientation and only the J can lie
with its bend in the layers' plane. Not modelled twice with `aicad compare`:
the structures differ in orientation only, and option 3 is the same profile
printed another way up, which a project's print_direction already says.

Printing (designing-for-fdm): the face at y = -width/2 (the back of the
extrusion, `body.end`) lies on the bed and the layers stack along +y, so the
profile lies in every layer: the weight bends the arm and the root fillet
along the layers. One large flat face down, a 0.5mm chamfer round it against
the first layer's flare. The two countersinks are 90deg cones with their axes
across the print, so their sides are at 45deg (no support); the screw holes
are under 5mm across (clearance(M4)).

Mounting (mounting-and-bracing): the seat is the arm's flat top, the loaded
port (`load="down"`). The plate's back, held against the wall, is the other
(`load="up"`: the wall holds the hook up through the screws). A plate screw
sits below the arm and one above it. The top one is as high as the lip lets a
driver reach (the driver comes in along x over the lip's top), 28mm above the
arm, so the typical "within 15mm of the arm's top" is departed from, and
checked here against the lip instead. A hook has no shelf, so no brace: the
fillet at the arm's root, 3mm, does the bracing.

The sizes are all mine (the task gave none): the loop gap, the reach and the
lip are in params, and checked below."""
from aicad import (M4, Bolt, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, min_wall, mm)


class WallHook(Part):
    width: Length = 20 * mm  # across, along y: the height it prints
    plate: Length = 5 * mm  # the back plate's thickness, along x
    height: Length = 60 * mm  # the back plate, up the wall
    under: Length = 16 * mm  # the arm's underside above the plate's foot
    arm: Length = 6 * mm  # the arm's thickness, everywhere along its curve
    run: Length = 14 * mm  # the flat seat's length, from the plate's front to the curve
    outer: Length = 13 * mm  # the curve's outer radius (the inner is this less the arm)
    lip_rise: Length = 7 * mm  # how far the lip stands up beyond the curve
    corner: Length = 3 * mm  # the root's fillets: where the bending is greatest
    tip_round: Length = 1.5 * mm  # the lip's top corners
    low_screw: Length = 8 * mm  # the lower screw's centre above the foot
    high_screw: Length = 50 * mm  # the upper screw's centre above the foot
    countersink: Length = 1.6 * mm  # the chamfer on each hole: 4.9mm + 2 x 1.6 = 8.1mm across
    screw: Bolt = M4

    def build(self):
        t, r_out = self.arm, self.outer
        r_in = r_out - t
        cx = self.plate + self.run  # the centre of the curve, along x
        cz = self.under + r_out  # and up
        seat = self.under + t
        tip = cz + self.lip_rise
        # drawn on a plane square to y (n -y, u +x, v +z), moved half the width to +y, so the extrude along -y is
        # centred and `end` is the face at y = -width/2, on the bed
        self.side_plane = Datum.frame(at=(0 * mm, self.width / 2, 0 * mm), normal="-y")
        self.body = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((self.plate, 0 * mm), key="foot")
            .line_to((self.plate, self.under), key="front_low").fillet(self.corner)
            .line_to((cx, self.under), key="underside")
            .arc_to((cx + r_out, cz), center=(cx, cz), key="outer")
            .line_to((cx + r_out, tip), key="tip_front").fillet(self.tip_round)
            .line_to((cx + r_in, tip), key="tip_top").fillet(self.tip_round)
            .line_to((cx + r_in, cz), key="lip_inside")
            .arc_to((cx, seat), center=(cx, cz), ccw=False, key="curve")
            .line_to((self.plate, seat), key="seat").fillet(self.corner)
            .line_to((self.plate, self.height), key="front_high")
            .line_to((0 * mm, self.height), key="head")
            .close(key="back").on(self.side_plane),
            self.width)
        # the plate's front faces: n +x, u +y, v +z, at the centre of what the fillets leave
        low_mid = (0 * mm + self.under - self.corner) / 2
        high_mid = (seat + self.corner + self.height) / 2
        self.low_holes = Holes(clearance(self.screw), at=[(0 * mm, self.low_screw - low_mid)]).through(
            self.body.side["front_low"])
        self.high_holes = Holes(clearance(self.screw), at=[(0 * mm, self.high_screw - high_mid)]).through(
            self.body.side["front_high"])
        # countersinks: a 45deg chamfer on each hole's rim, on the front face (the head's side)
        self.low_sink = Chamfer(self.countersink, edges_between=(self.body.side["front_low"], self.low_holes.wall))
        self.high_sink = Chamfer(self.countersink, edges_between=(self.body.side["front_high"], self.high_holes.wall))
        # the face on the bed: a chamfer against the first layer's flare
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.end)
        self.port("seat", self.body.side["seat"], load="down")  # the loop's weight pulls straight down on the seat
        self.port("back", self.body.side["back"], load="up")  # the wall holds it up, through the screws
        self.port("fixings_low", self.low_holes, hardware=self.screw)
        self.port("fixings_high", self.high_holes, hardware=self.screw)

    def checks(self):
        r_in = self.outer - self.arm
        hole = clearance(self.screw)
        yield min_wall()
        yield check("the loop gap, plate to lip, takes a 20mm strap (assumed) with room to spare",
                    self.run + r_in >= 20 * mm)
        yield check("the lip stands 7mm or more above the curve's top, so the loop stays on (typical)",
                    self.lip_rise >= 7 * mm)
        yield check("the countersink is as wide as the screw's head (7mm, catalog) or wider",
                    hole + 2 * self.countersink >= self.screw.head_d)
        yield check("3mm or more of plate is left under each countersink (typical)",
                    self.plate - self.countersink >= 3 * mm)
        yield check("the screw holes stay round-top: under the 5mm [fdm] max_round_top",
                    hole <= 5 * mm)
        yield check("the lower screw's countersink clears the arm's root fillet",
                    self.low_screw + (hole + 2 * self.countersink) / 2 < self.under - self.corner)
        yield check("the upper screw's countersink clears the seat's root fillet",
                    self.high_screw - (hole + 2 * self.countersink) / 2 > self.under + self.arm + self.corner)
        lip_top = self.under + self.outer + self.lip_rise
        yield check("the upper screw's driver (about 5mm radius, typical) clears the lip's top, "
                    "which stands out of the plate",
                    self.high_screw - 5 * mm > lip_top)
        yield check("the upper screw is 3mm or more under the plate's top",
                    self.height - self.high_screw - (hole + 2 * self.countersink) / 2 >= 3 * mm)
        yield check("the screws are 20mm or more apart, so the plate does not rock (typical)",
                    self.high_screw - self.low_screw >= 20 * mm)


__main_part__ = WallHook
