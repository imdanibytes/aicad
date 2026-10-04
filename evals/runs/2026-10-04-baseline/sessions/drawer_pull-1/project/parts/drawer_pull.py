"""A machined aluminium drawer pull: a plain 12 x 12mm bar, 160mm long, on two
square feet. It is screwed on from inside the drawer, two M4 screws passing
through the 19mm drawer front into a tapped hole in each foot, 128mm apart.
The bar stands 38mm off the front, so there is 26mm of gap to hook the
fingers behind it.

Intake:
- purpose: a handle to open a kitchen drawer by hooking the fingers behind a
  bar (given: "get my fingers behind them easily");
- what it carries: a hand's pull on the drawer, a few kg of force along the
  drawer's axis, outward (assumed); it is carried by two screws in tension;
- plain or fancy: plain, a straight machined bar with square feet and broken
  edges, no ornament (given: "plain machined aluminium bars");
- constraints: CNC machined, aluminium (given); about 160mm long (given);
  fixing holes 128mm apart (given); screwed on from inside the drawer, so
  the holes in the pull are tapped, with no screw head showing (given);
  drawer front 19mm thick (given);
- assumed: 6061 aluminium; M4 machine screws (the usual size for 128mm
  pulls); the bar a 12 x 12mm section (a hand-sized plain bar); 38mm off the
  front, 26mm gap behind the bar; a natural (as machined, or anodised)
  finish; one pull per drawer, each with two screws.

Bill of materials, per pull (bought in, not modelled):
- 2 x M4 x 25mm ISO 4762 (socket head cap) or ISO 7380 button head screws,
  stainless or zinc steel; 19mm of drawer front, 6mm in the pull (1.5 times
  the screw's diameter, within the 1.5 to 2 times aluminium wants);
- the drawer front needs two 4.5mm holes 128mm apart (ISO 273 medium M4
  clearance; the maker of the drawer drills them, not this part).

Options considered:
1. a U-shaped bridge milled from 12 x 40mm 6061 flat bar, the bar and the two
   feet one piece, two setups (chosen);
2. the same bar on two separate posts (parts/drawer_pull_posts.py), each post
   joined to the bar by an M4 double-ended stud, each screwed to the drawer
   by the same M4 x 25 screw: modelled and compared with `aicad compare
   parts/drawer_pull.py --option "posts parts/drawer_pull_posts.py"`: the
   same 160 x 38 x 12mm envelope and about the same weight (82.1g against
   81.0g), but 1 part against 3, and 2 more fixings (the studs) and 4 more
   tapped holes; the studs are where it works loose under the hand's pull;
3. a sheet-metal or extruded handle: no tapped feet, so the screws would
   need nuts inside the handle, and the user asked for machined bars.
Option 1 carries the same pull with the fewest pieces and fixings, and its
feet's tapped holes sit in solid aluminium with no joint on the load path:
the load goes bar, feet, screws. The user named machined aluminium bars.

Axes: x is along the bar, y out of the drawer front (the feet's faces are at
y=0, facing the drawer, the bar's top at y=38), z across the bar's 12mm
thickness (the stock's thickness).

Stock: 12 x 40mm 6061 flat bar, cut 180mm long: 10mm of end margin beyond the
160mm part at each end, 1mm to spare on the 38mm projection (the profile
cut trims both 40mm edges), the 12mm thickness the stock's own.

Setups (machining-parts), two, one cutter direction each:
1. The bar lies flat on parallels, its underside (z=0, the stock's own face)
   the datum for every depth; two toe clamps hold the end margins (the 10mm
   beyond the part at each end, outside the profile). The cutter, a 6mm end
   mill, comes down on the bar's top face and profiles the outline through
   the 12mm thickness: both long edges, the 116mm slot between the feet and
   the two 10mm notches outside them; two 2mm tabs on the grip's top edge, at
   each end, keep the part in the margins until the setup is over. Nothing
   is cut under a clamp, and no feature is cut through a clamped face.
2. The pull stands on the grip's top edge (y=38) on parallels, gripped by its
   two 12mm faces in a vice; datum that top edge, the feet 38mm above it,
   facing the cutter. The cutter comes down on the feet: two 3.3mm tap drills
   (M4 less its 0.7mm pitch), 9mm deep, tapped to 7mm, each entry chamfered
   0.5mm. The vice holds the 12mm faces, which carry no feature, and the
   holes open in the feet's ends, which it does not touch. The tabs are
   filed off and the edges broken 0.5mm by hand.
The inside corners of the outline are 4mm round (1.3 times the cutter's 3mm
radius, and a third of the 12mm cut): no undercut anywhere, nothing needs a
special cutter.

Fits and tolerances: none. Every size is the shop's default, about +-0.1mm
(typical); the 128mm hole spacing is the drawer's to match, a pull's holes
are usually +-0.2mm and the 4.5mm drawer holes absorb that.

Finish: edges broken 0.5mm all round (hands); the faces left as machined or
anodised.
"""
from aicad import M4, Bolt, Chamfer, Extrude, Holes, Length, Part, Sketch, check, gap, min_wall, mm


class DrawerPull(Part):
    length: Length = 160 * mm  # overall, along the bar (given: about 160)
    spacing: Length = 128 * mm  # the fixing holes, centre to centre (given)
    drawer_t: Length = 19 * mm  # the drawer front's thickness (given)
    projection: Length = 38 * mm  # the bar's top, off the drawer front (assumed)
    bar: Length = 12 * mm  # the grip's depth, out from the front (assumed)
    foot: Length = 12 * mm  # the feet's width along the bar (assumed)
    thick: Length = 12 * mm  # across the bar: the stock's thickness, not machined
    stock_w: Length = 40 * mm  # flat bar 12 x 40mm: a stock size
    stock_l: Length = 180 * mm  # cut to length from the bar: 10mm of margin each end for the toe clamps
    cutter: Length = 6 * mm  # the end mill for the outline
    corner: Length = 4 * mm  # inside corners: 1.3 times the cutter's radius, a third of the depth (typical)
    screw: Bolt = M4  # the fixings, tapped into the feet
    screw_len: Length = 25 * mm  # M4 x 25, a standard length
    pitch: Length = 0.7 * mm  # M4's coarse pitch (ISO 261)
    thread: Length = 7 * mm  # tapped depth, 1.75 times the diameter (1.5 to 2 times in aluminium)
    drill_extra: Length = 2 * mm  # the drill goes deeper than the thread
    edge: Length = 0.5 * mm  # the edge break

    def build(self):
        gap_top = self.projection - self.bar  # the bar's underside, off the front
        half = self.length / 2
        post_in = self.spacing / 2 - self.foot / 2  # the feet's inner sides, off the centre
        post_out = self.spacing / 2 + self.foot / 2
        self.profile = Extrude(
            Sketch.path(start=(-post_out, 0 * mm))
            .line_to((-post_in, 0 * mm), key="foot_l")
            .line_to((-post_in, gap_top), key="post_l_in").fillet(self.corner)
            .line_to((post_in, gap_top), key="under")
            .fillet(self.corner)
            .line_to((post_in, 0 * mm), key="post_r_in")
            .line_to((post_out, 0 * mm), key="foot_r")
            .line_to((post_out, gap_top), key="post_r_out").fillet(self.corner)
            .line_to((half, gap_top), key="end_under_r")
            .line_to((half, self.projection), key="end_r")
            .line_to((-half, self.projection), key="top")
            .line_to((-half, gap_top), key="end_l")
            .line_to((-post_out, gap_top), key="end_under_l").fillet(self.corner)
            .close(key="post_l_out"),
            self.thick)
        feet = [self.profile.side["foot_l"], self.profile.side["foot_r"]]
        self.tapped_holes = Holes(self.screw.d - self.pitch, self.thread + self.drill_extra).through(feet)
        self.entry = Chamfer(0.5 * mm, edges_between=(feet[0], self.tapped_holes.wall))
        self.entry_r = Chamfer(0.5 * mm, edges_between=(feet[1], self.tapped_holes.wall))
        # break the outside edges: the outline's vertical corners (each between two keyed sides), then both flat faces
        corners = [("post_l_out", "foot_l"), ("foot_l", "post_l_in"), ("post_r_in", "foot_r"), ("foot_r", "post_r_out"),
                   ("end_under_r", "end_r"), ("end_r", "top"), ("top", "end_l"), ("end_l", "end_under_l")]
        for i, (a, b) in enumerate(corners):
            self.add(f"corner_break_{i}", Chamfer(self.edge, edges_between=(self.profile.side[a], self.profile.side[b])))
        self.edges_back = Chamfer(self.edge, edges_of=self.profile.start)
        self.edges_front = Chamfer(self.edge, edges_of=self.profile.end)
        self.port("grip", self.profile.side["under"], load="+y")  # fingers hook behind the bar and pull
        self.port("front_l", feet[0], load="+y")  # the drawer front bears on the feet
        self.port("front_r", feet[1], load="+y")
        self.port("fixings", self.tapped_holes, hardware=self.screw)

    def checks(self):
        d = self.screw.d
        engaged = self.screw_len - self.drawer_t  # the screw's length in the pull, past the drawer front
        notch = self.length / 2 - (self.spacing / 2 + self.foot / 2)  # the narrowest cut: each end notch
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("every hole wall is at least 0.8mm of metal: the foot's side beside the tap drill (typical)",
                    (self.foot - (d - self.pitch)) / 2 >= 0.8 * mm)
        # stock: 12 x 40mm 6061 flat bar, 180mm long
        yield check("stock: 12 x 40 x 180mm flat bar: the pull's thickness is the stock's (12mm, not machined)",
                    self.thick == 12 * mm)
        yield check("stock: the projection fits the bar's 40mm with 1mm or more to machine",
                    self.projection + 1 * mm <= self.stock_w)
        yield check("stock: 10mm or more of end margin each end for the clamps (typical)",
                    self.stock_l - self.length >= 20 * mm)
        yield check("inside corners: 4mm round, 1.3 times the 6mm cutter's radius and a third of the 12mm cut (typical)",
                    self.corner >= 1.3 * self.cutter / 2 and self.corner >= self.thick / 3)
        yield check("the end notches clear the 6mm cutter (10mm wide)", notch >= self.cutter)
        yield check("outline cut: 12mm deep, at most 4 times the narrowest notch's width (typical)",
                    self.thick <= 4 * notch)
        yield check("tapped hole: drilled depth at most 4 times its diameter (typical)",
                    self.thread + self.drill_extra <= 4 * (d - self.pitch))
        yield check("holes: the tap drill is the screw's diameter less its pitch (M4: 3.3mm, ISO 261)",
                    abs((d - self.pitch) - 3.3 * mm) < 0.001 * mm)
        yield check("holes: thread is 1.5 to 2 times the screw's diameter (aluminium, typical)",
                    1.5 * d <= self.thread <= 2 * d)
        yield check("the screw through the 19mm drawer front engages 1.5 to 2 times its diameter and stops short of the thread's end",
                    1.5 * d <= engaged <= self.thread)
        yield check("the hole is drilled deeper than the thread, so the screw cannot bottom (typical)",
                    self.thread + self.drill_extra > engaged)
        yield check("the fixings are the user's 128mm apart",
                    self.spacing == 128 * mm and self.spacing + self.foot <= self.length)
        yield check("fingers get in behind the bar: at least 25mm between the bar and the drawer front (typical)",
                    self.projection - self.bar >= 25 * mm)
        yield check("the edge break is 0.2 to 0.5mm (typical)", 0.2 * mm <= self.edge <= 0.5 * mm)
        yield gap(self.grip, self.front_l, at_least=25 * mm)  # measured: the bar's underside to the feet's faces
