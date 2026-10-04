"""A machined aluminium bar pull for a kitchen drawer: a straight bar on two
legs, one piece milled from flat bar, screwed on from inside the drawer.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: a handle for a kitchen drawer; the fingers reach behind the bar to
  pull the drawer open (given);
- what it carries: a hand pulling the drawer open and pushing it shut, say
  150N straight out from the drawer front, shared by two legs (assumed: a
  heavy drawer of pans); the pull hangs from its two screws when it opens the
  drawer (assumed);
- plain or fancy: plain machined bars (given): a square-section bar, edges
  broken, no finish modelled (anodising is the maker's choice, assumed);
- length: about 160mm overall (given), taken as 160mm (assumed);
- hole spacing: the usual 128mm between the two screws, centre to centre
  (given);
- fixing: screwed on from inside the drawer, so the screws come through the
  drawer front and thread into the pull's feet; M4 machine screws, the usual
  size for a 128mm pull (assumed); the drawer front's own two 4.5mm holes
  are the cabinet maker's, not part of this part (assumed);
- drawer front: 19mm thick (given);
- fingers: a gap of 28mm between the bar and the drawer front, so a hand's
  fingers (about 20mm thick, assumed) go behind the bar with room to spare
  (the user's "easily"; assumed: a bar pull's usual gap is 25 to 30mm);
- process and material: CNC machined (given), 6061 aluminium (given: "plain
  machined aluminium"), a small CNC mill with a 6mm end mill (assumed).

Options considered:
1. a one-piece U of flat bar: the profile (bar, two legs, the bar's ends
   overhanging the legs, rounded inside corners) milled from the top of
   12mm plate, the two tapped holes drilled into the feet in a second setup
   (chosen: parts/drawer_pull.py);
2. a one-piece pull cut from a 40mm wide bar, the gap between the legs a
   slot milled from the foot side in one setup, both holes in that setup
   (parts/drawer_pull_slotted.py, a subclass; modelled and compared). The
   slot is open through the bar's full height, so its root corners (leg to
   bar) stay square as a flat end mill leaves them, and the legs are the
   bar's 24mm ends, no overhang;
3. a round bar with two turned posts: three pieces and two more joints, for
   a look the user did not ask for ("plain machined bars"); not modelled.
`aicad compare parts/drawer_pull.py --option "slotted parts/drawer_pull_slotted.py"`
gives, for 1 against 2: the same 40 x 160 x 12mm envelope, mass 90.8g
against 105.3g (14g, 14% lighter), eight chamfers (the holes' entries, the
feet's edges, the top and bottom edges) against one, one Extrude against two
(a profile against a bar and a slot), and every check passing in both (both
allow load-on-brace, below). Chosen: 1, because its leg roots are 4mm round,
a corner the cutter makes and one that spares the root where the pull is
loaded from a sharp corner's stress raiser (option 2's are square); it is lighter
and plainer (the bar's ends overhang the legs, as a 160mm pull on a 128mm
spacing is usually drawn), and it is one piece with no joints. What it costs
is a second setup, for the holes in the feet (option 2 needs one); the user
asked for neither the cheapest nor the lightest, so the conventional
design (round roots) wins, and 2 is the fallback if the shop wants one setup.

Pieces: one part, CNC machined (cnc, 6061 aluminium). Ports: `grip` is the
bar's inside face where the fingers pull (the hand's force on it points into
it, +x, out from the drawer); `drawer_a` and `drawer_b` are the feet's mating
faces (the drawer front's reaction, -x: the pull hangs from its screws when it
opens the drawer), each with its tapped hole, ports `screws_a` and `screws_b`
(M4, tapped).

Bill of materials (bought in, not modelled):
- 2 x M4 x 25 screws, pan or cap head, in the drawer, through the drawer
  front's two 4.5mm holes (128mm apart), into the pull: 19mm of drawer front
  and 6mm of thread in the pull (1.5 times the diameter);
- optionally a washer under each head; and a dab of thread-locking compound.

Stock: 12mm 6061 flat bar, 50mm wide, cut 170mm long: the 12mm thickness is
the stock's own, so it is not machined; the profile (160 x 40mm) lies in it
with 5mm of margin each side in width and 5mm at each end.

Setups (machining-parts):
1. the flat bar lies on parallels, gripped by its two long sides in the vice
   (5mm margin each side, outside the profile); datum the bar's underside
   (the stock's own face, z=0); the cutter comes down from the top face:
   the whole profile (outline, the gap between the legs, the rounded
   corners) is cut right through, leaving small tabs that are cut off last,
   and the top's edges broken with a 0.5mm chamfer. No feature is cut
   through a clamped face: the jaws hold the margin the profile leaves out.
2. the pull stands on the bar's back face (the 160 x 12mm flat face, on
   parallels), gripped by the two flat faces of the legs and bar (the
   stock's own top and underside, 12mm apart) in soft jaws; datum the bar's
   back face; the drill comes down from above into each foot: the 3.3mm tap
   drill 10mm deep, the 0.5mm entry chamfer, then the M4 tap, 8mm of thread.
   The holes open on the feet faces, not on the faces the jaws grip.
No cutter ever works under an overhang: every face is reached from above
in one of the two setups.

Machining (machining-parts), rule by rule:
- inside corners: the four vertical inside corners (where the legs meet the
  bar and the bar's overhang) are 4mm round: 1.3 times the 6mm cutter's
  3mm radius, and a third of the 12mm depth; the outside corners are 2mm
  round at the bar's ends (kinder to hands) and 0.5mm at the feet;
- pocket depth: the gap between the legs is 12mm deep and 28mm across; the
  tapped holes are 10mm deep in a 3.3mm hole (about 3 times);
- walls: the thinnest wall is a leg's 6.35mm beside its hole (min_wall 0.8mm,
  metal);
- holes: M4 tapped at the 3.3mm tap drill (4mm less the 0.7mm ISO 261 pitch),
  8mm of thread, 2 times the diameter (aluminium: 1.5 to 2), drilled 10mm
  deep; the thread is named on the ports (hardware=M4) and here: aicad has no
  threads; each hole's entry is chamfered 0.5mm;
- heads: the screw heads are in the drawer, not the pull: no counterbore;
- tolerances: none tighter than the shop's default, about +-0.1mm: no fit
  here, the screws locate the pull;
- edges: 0.5mm chamfer on the top and bottom edges, 0.5mm round on the
  feet's vertical edges, 2mm round on the bar's four outside corners.

Departures from a skill's convention, and why:
- designing-an-object / mounting-and-bracing ask for a load pressing square
  into its face; a drawer pull hangs from its screws when it pulls the drawer
  open, so `drawer_a` and `drawer_b` state the drawer front's reaction (-x,
  away from the face) and `load-on-brace` is allowed on those two ports
  alone, with that reason (the lint's case, a bracket upside down with its
  brace above, does not apply: the screws carry a pull, not a bearing face);
- mounting-and-bracing's arm, brace, shelf and cleat items are about
  brackets and cabinets, not a pull: marked not applicable;
- machining-parts' "heads" item: the screw heads sit on the drawer's inside,
  not in the pull, so no counterbore;
- the thread engagement is 6mm (1.5 times the diameter) of the 8mm tapped
  depth, the low end of 1.5 to 2: the M4 x 25 screw is the stock length that
  suits a 19mm front."""
from aicad import (
    M4, Bolt, Chamfer, Extrude, Holes, Length, Part, Sketch, check, min_wall, mm)

EDGE = 0.5 * mm  # the edge break (machine-shop practice, typical)


class DrawerPull(Part):
    process = "cnc"
    material = "aluminium_6061"

    length: Length = 160 * mm  # overall, along the bar (given: about 160mm)
    spacing: Length = 128 * mm  # the two screws, centre to centre (given)
    leg_w: Length = 16 * mm  # a leg's width along the bar
    gap: Length = 28 * mm  # the bar's inside face to the drawer front: the finger room
    bar_t: Length = 12 * mm  # the bar's thickness, out from the drawer
    stock: Length = 12 * mm  # the flat bar's thickness: the pull's height, not machined
    stock_w: Length = 50 * mm  # the flat bar's width
    stock_len: Length = 170 * mm  # the piece cut from it
    margin: Length = 5 * mm  # the vice's grip on the bar, outside the profile (typical)
    cutter: Length = 6 * mm  # the end mill that cuts the profile
    corner: Length = 4 * mm  # inside corners: about 1.3 times the cutter's radius (typical)
    end_round: Length = 2 * mm  # the bar's outside corners
    drawer_t: Length = 19 * mm  # the drawer front's thickness (given)
    screw_len: Length = 25 * mm  # M4 x 25 (bought in): a stock screw length
    pitch: Length = 0.7 * mm  # M4's coarse pitch (ISO 261)
    thread: Length = 8 * mm  # tapped length: 2 times the diameter (aluminium, typical)
    drill_depth: Length = 10 * mm  # the tap drill goes deeper than the thread
    screw: Bolt = M4

    def build(self):
        a = self.spacing / 2  # the screws' y
        lo, hi = a - self.leg_w / 2, a + self.leg_w / 2  # a leg's inner and outer y
        e = self.length / 2  # the bar's end y
        top = self.gap + self.bar_t  # the bar's back, x
        r, ro, eb = self.corner, self.end_round, EDGE
        # the profile in the horizontal plane (u +x out from the drawer, v +y along the bar), z up from the underside
        outline = (Sketch.path(start=(0 * mm, -hi))
                   .line_to((0 * mm, -lo), key="foot_a")
                   .line_to((self.gap, -lo), key="leg_in_a").fillet(r)
                   .line_to((self.gap, lo), key="grip").fillet(r)
                   .line_to((0 * mm, lo), key="leg_in_b")
                   .line_to((0 * mm, hi), key="foot_b")
                   .line_to((self.gap, hi), key="leg_out_b").fillet(r)
                   .line_to((self.gap, e), key="under_b").fillet(ro)
                   .line_to((top, e), key="end_b").fillet(ro)
                   .line_to((top, -e), key="back").fillet(ro)
                   .line_to((self.gap, -e), key="end_a").fillet(ro)
                   .line_to((self.gap, -hi), key="under_a").fillet(r)
                   .close(key="leg_out_a"))
        self.body = Extrude(outline, self.stock)
        # the tapped holes: the tap drill, into each foot, along +x (a foot's n is -x; into it)
        tap = self.screw.d - self.pitch
        self.holes_a = Holes(tap, self.drill_depth).through(self.body.side["foot_a"])
        self.holes_b = Holes(tap, self.drill_depth).through(self.body.side["foot_b"])
        self.entry_a = Chamfer(0.5 * mm, edges_between=(self.body.side["foot_a"], self.holes_a.wall))
        self.entry_b = Chamfer(0.5 * mm, edges_between=(self.body.side["foot_b"], self.holes_b.wall))
        s = self.body.side
        self.foot_a_edges = Chamfer(EDGE, edges_between=(s["foot_a"], s["leg_in_a"]))
        self.foot_a_outer = Chamfer(EDGE, edges_between=(s["foot_a"], s["leg_out_a"]))
        self.foot_b_edges = Chamfer(EDGE, edges_between=(s["foot_b"], s["leg_in_b"]))
        self.foot_b_outer = Chamfer(EDGE, edges_between=(s["foot_b"], s["leg_out_b"]))
        self.edges_top = Chamfer(EDGE, edges_of=self.body.end)
        self.edges_bottom = Chamfer(EDGE, edges_of=self.body.start)
        self.port("grip", self.body.side["grip"], load="+x")  # the fingers pull out from the drawer
        # the drawer front's reaction on each foot when the drawer is pulled open: back toward the drawer, away
        # from the foot's face, because the pull hangs from its screws (the screws are in tension)
        self.port("drawer_a", self.body.side["foot_a"], load="-x")
        self.port("drawer_b", self.body.side["foot_b"], load="-x")
        self.port("screws_a", self.holes_a, hardware=self.screw)  # M4 x 0.7, tapped
        self.port("screws_b", self.holes_b, hardware=self.screw)
        for port in (self.drawer_a, self.drawer_b):
            self.allow("load-on-brace", on=port, reason=(
                "a drawer pull hangs from its screws when it opens the drawer: the load pulls it off the foot's face "
                "by design, and the screws (tapped 8mm into 6061, 6mm engaged) carry it; the lint's case, a bracket "
                "upside down with its brace above, does not apply"))

    def checks(self):
        d = self.screw.d
        tap = d - self.pitch
        engaged = self.screw_len - self.drawer_t  # the screw's length in the pull, past the drawer front
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("stock: 12mm flat bar is a stock thickness, so the height is not machined (6, 8, 10, 12, 15, 20mm, typical)",
                    any(self.stock == t * mm for t in (6, 8, 10, 12, 15, 20)))
        yield check("stock: the profile fits the 50 x 170mm piece with 5mm of margin for the vice each side and end",
                    self.gap + self.bar_t + 2 * self.margin <= self.stock_w
                    and self.length + 2 * self.margin <= self.stock_len)
        yield check("inside corners: at least 1.3 times the cutter's radius and a third of the 12mm depth (typical)",
                    self.corner >= 1.3 * self.cutter / 2 and self.corner >= self.stock / 3)
        yield check("pocket depth: the gap between the legs is 12mm deep, at most 4 times its 28mm width (typical)",
                    self.stock <= 4 * self.gap)
        yield check("drilled hole depth: at most 4 times the tap drill's diameter (typical)",
                    self.drill_depth <= 4 * tap)
        yield check("tapped hole: the tap drill is the screw's diameter less its ISO 261 pitch, 3.3mm for M4 (typical)",
                    abs(tap - 3.3 * mm) < 0.01 * mm)
        yield check("tapped hole: 1.5 to 2 times the diameter of thread in aluminium (typical)",
                    1.5 * d <= self.thread <= 2 * d)
        yield check("tapped hole: the drill goes deeper than the thread, and the thread is no deeper than the leg is long",
                    self.drill_depth > self.thread and self.drill_depth <= self.gap)
        yield check("screw: M4 x 25 through the 19mm (given) drawer front leaves 1.5 to 2 times its diameter engaged, "
                    "inside the thread, and its tip clear of the hole's bottom",
                    1.5 * d <= engaged <= self.thread and engaged < self.drill_depth)
        yield check("screws: 128mm apart, centre to centre (given), each leg's centre line inside the bar's ends",
                    abs(self.spacing - 128 * mm) < 0.01 * mm and self.spacing / 2 + self.leg_w / 2 <= self.length / 2)
        yield check("walls: a leg keeps at least 6mm of metal either side of the tap drill (typical, well over 0.8mm)",
                    (self.leg_w - tap) / 2 >= 6 * mm and (self.stock - tap) / 2 >= 4 * mm)
        yield check("fingers: the gap between the bar and the drawer front is 25mm or more (assumed: a finger is 20mm thick)",
                    self.gap >= 25 * mm)
        yield check("bar: bending stress under a 150N hand pull at the bar's middle is under a quarter of 6061-T6's "
                    "240MPa yield (assumed load, typical yield)",
                    self._bar_stress_mpa(150.0) < 240.0 / 4)

    def _bar_stress_mpa(self, newtons):
        """The bar's peak bending stress, MPa: a simply supported beam between the legs' centres, the hand's
        load at the middle, section stock x bar_t (bending about the stock's height axis)."""
        span = float(self.spacing / mm)  # mm, between the legs' centre lines
        z = float(self.stock / mm) * float(self.bar_t / mm) ** 2 / 6  # section modulus, mm^3
        return newtons * span / 4 / z  # N.mm / mm^3 = MPa
