"""A printed wall hook for a coat or a bag: a back plate with two countersunk
screw holes, and a curved arm that ends in a lip, printed on its side.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: hang a coat or a bag by its loop or strap on a wall (assumed: the
  usual use of a wall hook);
- what it carries: up to about 3kg, pulling straight down on the arm's seat
  (assumed: a heavy winter coat);
- plain or fancy: plain, one printed piece, nothing but the screws visible
  (assumed);
- process and material: FDM, PETG (given), on a 0.4mm nozzle (assumed);
- fixings: the back plate has two countersunk screw holes (given: the
  conventional design); 4mm countersunk wood screws, with wall plugs in
  plasterboard or masonry, or straight into a stud (assumed);
- loop it takes: a strap or loop up to 25mm thick (assumed);
- where it goes: a vertical wall, hook at the bottom, the plate above it
  (assumed); the hook does not come apart (assumed).

Bill of materials (bought in, not modelled as parts):
- 2 x 4 x 40mm countersunk wood screws (head about 8mm across), into a stud;
  in plasterboard or masonry, 2 x 6mm wall plugs rated for 15kg each or more
  (assumed). The holes are sized from the catalog M4 (a 4mm wood screw fits
  its clearance hole) and countersunk to the screw's 8mm head.

Options considered:
1. a J hook: a back plate, and an arm that sweeps out and up from the plate's
   foot in one curve to a lip, printed on its side so the bend runs along
   the layers (chosen);
2. the same J with a straight arm and a square elbow (`options/wall_hook_straight.py`,
   out of parts/ so that `aicad test` builds only the chosen one): `aicad compare
   parts/wall_hook.py --option "straight options/wall_hook_straight.py"` gives both
   38 x 20 x 70mm, both 9/9 checks and no lints, and a mass of 20.2g for the curved
   arm against 23.4g for the straight one: the only difference is the mass, 3.1g
   (13%) less plastic in the curve. The curved arm is as thick as the straight one
   at the root, where the bending is greatest (15mm), and thins to 6.9mm at the
   lip's foot, as a hook is made; the straight one is 15mm thick all the way and
   has a square elbow under it to snag on;
3. a straight peg standing out of the plate, printed standing on the plate:
   less to print, but the peg's root is loaded across the layer lines and
   snaps there, so it is not modelled.
Chosen: 1, because the load decides the print orientation, and only a J can be
printed with its bend along the layers; the curved arm over the straight one
because it is the conventional hook (the user's words), as thick at the root and
13% lighter (compare).

Print orientation (designing-for-fdm orientation): on its side, the plate's
and arm's side face (the profile) on the bed, the layers stacking along y.
The 3kg pull bends the arm in the x-z plane, which is the bed's plane, so it
runs along the layers and the root is not loaded across them. The bed face is
the whole profile, a large flat face, and nothing reaches below it. Its edges
carry a 0.5mm chamfer against the first layer's flare. The screw holes lie
along x, across the layers, 4.8mm across (under the 5mm round-top limit), and
each is countersunk; the countersink's cone is 45deg, as steep as a face
may face down.

Pieces: one part, printed (fdm, PETG). Ports: the `seat`, where the loop rests
(`load="down"`: the loop pulls down on it); the `back`, the face the wall holds
it by (`load="up"`, the wall holds it up through its screws); the `fixings`,
the screw holes (they take no `load=`; the plate's back states it).

Sizes: the loop the arm takes, 25mm (assumed), is measured: `aicad measure
parts/wall_hook.py "distance(wall_hook.body.side[front], wall_hook.body.side[tip_inside])"`.

Departures from a skill's convention, and why:
- mounting-and-bracing: no brace below the arm and no 2/3-to-3/4 arm rule: those
  are a shelf bracket's; a hook carries a loop at its root, and the arm is as
  long as the loop needs. The root is thick (the arm sweeps down to the plate's
  foot), which does the bracing.
- mounting-and-bracing wall-fixing: its 'top screw within 15mm of the arm's top'
  is read for the screw nearest the arm (13mm above the seat, as low as the head
  and the fillet allow); the second screw goes high on the long plate, so the
  pair has a lever against the pull that tries to tip the plate off the wall."""
import math

from aicad import M4, Bolt, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, min_wall, mm


class WallHook(Part):
    process = "fdm"
    material = "petg"
    width: Length = 20 * mm  # across, along y: the height it prints
    plate: Length = 5 * mm  # the back plate's thickness, along x
    height: Length = 70 * mm  # the back plate, up the wall
    arm: Length = 15 * mm  # the seat's height above the plate's foot: the arm's thickness at its root
    seat_len: Length = 27 * mm  # plate's front to the lip's inside: a 25mm loop and 2mm to spare
    tip: Length = 6 * mm  # the lip's thickness
    tip_rise: Length = 14 * mm  # how far the lip stands above the seat
    sweep: Length = 24 * mm  # the radius of the arm's curved underside
    corner: Length = 4 * mm  # the root's fillet, where the bending is greatest
    lip_corner: Length = 3 * mm  # the fillet where the lip meets the seat
    screw: Bolt = M4  # a 4mm countersunk wood screw: its clearance hole
    head: Length = 8 * mm  # the countersunk screw's head, across
    bed_chamfer: Length = 0.5 * mm  # round the face on the bed

    def build(self):
        # drawn on a plane square to y (n -y, u +x, v +z), half the width to +y, so the extrude along -y is centred
        self.side_plane = Datum.frame(at=(0 * mm, self.width / 2, 0 * mm), normal="-y")
        self.body = Extrude(self.outline().on(self.side_plane), self.width)
        # the plate's front, side[front]: n +x, u +y, v +z, at its centre (it runs from the root's fillet to the top)
        mid = (self.arm + self.corner + self.height) / 2
        self.screws = Holes(clearance(self.screw), at=[
            (0 * mm, self.low_screw() - mid), (0 * mm, self.high_screw() - mid)]).through(self.body.side["front"])
        # the countersink: a 45deg chamfer on each hole's rim, to the head's width and a little more
        self.sink = Chamfer(self.sink_size(), edges_between=(self.body.side["front"], self.screws.wall))
        # the face on the bed: its outline's edges, against the first layer's flare
        self.flare = Chamfer(self.bed_chamfer, edges_of=self.body.end)
        self.port("seat", self.body.side["seat"], load="down")  # the loop pulls straight down on the seat
        self.port("back", self.body.side["back"], load="up")  # the wall holds it up, through the screws
        self.port("fixings", self.screws, hardware=self.screw)

    def outline(self):
        """The hook's side view (x out of the wall, z up), each edge keyed: the J, its underside a quarter circle."""
        reach = self.plate + self.seat_len + self.tip  # the lip's outer face, from the wall
        run = reach - self.sweep  # where the underside's curve starts
        top = self.arm + self.tip_rise
        return (
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((run, 0 * mm), key="foot")
            .arc_to((reach, self.sweep), center=(run, self.sweep), key="underside")
            .line_to((reach, top), key="tip_outer").fillet(1.5 * mm)
            .line_to((reach - self.tip, top), key="tip_top").fillet(1.5 * mm)
            .line_to((reach - self.tip, self.arm), key="tip_inside").fillet(self.lip_corner)
            .line_to((self.plate, self.arm), key="seat").fillet(self.corner)
            .line_to((self.plate, self.height), key="front")
            .line_to((0 * mm, self.height), key="head")
            .close(key="back"))

    def low_screw(self):
        """The lower screw's height: its head clear of the root's fillet, with a millimetre to spare."""
        return self.arm + self.corner + self.head / 2 + 1 * mm

    def high_screw(self):
        """The upper screw's height: 12mm, three screw diameters, below the plate's top."""
        return self.height - 3 * self.screw.d

    def sink_size(self):
        """The countersink's size, on each side of the hole: to the head's width and 0.4mm more."""
        return (self.head + 0.4 * mm - clearance(self.screw)) / 2

    def tip_thick(self):
        """The arm's thickness where the lip's inside meets the seat: the seat less the underside's height there."""
        r = self.sweep / mm
        x = r - self.tip / mm  # along from the curve's start to the lip's inside
        return self.arm - (r - math.sqrt(r * r - x * x)) * mm

    def checks(self):
        yield min_wall()
        yield check("the gap between the plate and the lip takes a 25mm-thick loop (assumed)",
                    self.seat_len >= 25 * mm)
        yield check("the lip stands 10mm or more above the seat, so the loop stays on (typical)",
                    self.tip_rise >= 10 * mm)
        yield check("the lower screw's head clears the root's fillet",
                    self.low_screw() - self.head / 2 > self.arm + self.corner)
        yield check("the lower screw is within 15mm of the seat (typical, as low as the head allows)",
                    self.low_screw() - self.arm <= 15 * mm)
        yield check("the countersink reaches the head's width, and leaves 2mm or more of plate below it (typical)",
                    clearance(self.screw) + 2 * self.sink_size() >= self.head
                    and self.plate - self.sink_size() >= 2 * mm)
        yield check("the upper screw is three screw diameters or more from the plate's top (typical)",
                    self.height - self.high_screw() >= 3 * self.screw.d)
        yield check("the two screws are 25mm or more apart, so the pair resists the tipping (typical)",
                    self.high_screw() - self.low_screw() >= 25 * mm)
        yield check("the arm is 5mm or more thick everywhere, at the lip's foot too (assumed, for a 3kg pull)",
                    self.tip_thick() >= 5 * mm)


__main_part__ = WallHook
