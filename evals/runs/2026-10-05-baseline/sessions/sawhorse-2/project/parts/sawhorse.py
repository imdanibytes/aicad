"""A pair of sawhorses from ordinary 2x4 pine, to cut sheets of plywood on in the driveway: two identical
fixed (non-folding) trestles, each a 2x4 beam on edge, 700mm high, on four splayed legs.

Intake (the user's words: "A pair of sawhorses from ordinary 2x4 timber so I can cut sheets of plywood in the
driveway. They need to be about 700mm high, take my weight leaning on a board across them, and not wobble or
fold under me."):
- purpose: cut sheets of plywood on, outdoors in a driveway, two horses a board or sheet rests across (given);
- what it carries: the user's weight leaning on a board across them; taken as a 100kg person and a load factor
  of 1.5 for leaning and shifting, all of it on one horse, at the middle of its beam (assumed);
- height: about 700mm, the top of the beam (given); the horses stand 900mm apart, so a 1220mm sheet or a
  board rests across both (assumed);
- timber: ordinary 2x4, finished 38 x 89mm, pine, every piece (given); softwood strength values below are
  typical, not graded (assumed);
- must not wobble or fold: so a fixed frame, not hinged: four legs splayed 15deg across and 8deg along, each
  end tied by a rung, the beam housed in its caps (given as the aim, the structure assumed);
- plain or fancy: plain, the conventional trestle; hand tools and a circular saw, no machinery (assumed);
- outdoors: exterior (D3) PVA glue on every housing, exterior-grade screws, and a coat of paint or oil
  (assumed; the finish is not modelled);
- process: none (carpentry), material pine, each part saying so (given, assumed).

Options considered (`aicad compare --option "capped parts/sawhorse.py:Sawhorse" --option "flat
options/sawhorse_flat.py"`, sheet in out/compare/compare.md):
- A. capped, chosen: the beam on edge, standing in a dado across two flat caps (the kit's `wood.dado`), each cap
  carried by two legs housed in its underside; a rung housed in each pair of legs. 9 pieces, 9.56kg, all 19
  checks pass, feet 721 x 958mm. The beam on edge is 5.5 times as stiff as one laid
  flat and 2.3 times as strong (section modulus 50.2 against 21.4 cm3), which the bending checks read.
- B. flat: the beam laid flat on the four leg tops, no caps. 7 pieces, 7.67kg, but the bending check fails (the
  same load at midspan is 12 MPa against the 7 MPa limit) and the feet stand 439mm across, 63% of the height.
  Fewer pieces, not enough beam: rejected.
- C. a folding trestle (a hinged pair of A-frames, the usual lightweight kind): rejected, the user asked for a
  horse that does not fold under him. D. legs notched round a beam on edge (a birdsmouth): the legs' tilted
  inside faces meet the beam's vertical face along a line, and two legs cannot both bear under a 38mm beam, so a
  cap is what carries it. Neither is modelled.

The structure, from the load: the person's weight goes down through the board into the beam's top (the port
`work`, load down); the beam, a simple beam between the two caps, passes it into each cap's dado floor, the caps
into the legs' tops (end grain bearing on the housing's roof, not on the screws), and the legs into the floor
(each foot's port, load up). The legs splay 15deg across and lean 8deg along so the horse resists a push either
way; each end's rung ties the legs' feet so they cannot spread. The beam's 900mm length stays inside the feet's
footprint along it, so leaning on an end does not tip the horse.

Pieces, per horse (a cutting list from 2x4; every piece pine, process none):
- beam: 900mm, on edge (38mm wide, 89mm deep), top 700mm above the floor, a standing dado 12.7mm (a third of the
  cap) deep in each cap;
- caps, 2: 400mm, laid flat across the top of an end frame, 350mm each side of the middle;
- legs, 4: about 625mm along the leg, 2x4 with its 89mm face along the beam; the top and the foot are cut
  horizontal (compound-angled cuts), the top housed 12.7mm up into the cap's underside, its outer face flush with
  the cap's end;
- rungs, 2: 533mm, laid flat, square ends housed 12.7mm (17.8mm at the lower edge, where the leg's tilted inside
  face is furthest out) into the legs' inside faces, 250mm above the floor.

Joints (all housings, glued and screwed; glue on end grain is not relied on, the housings and screws bear it):
- beam in cap: `wood.dado` (kit), a third of the cap deep, the beam stands in it on edge;
- leg in cap: a pocket in the cap's underside the shape of the leg's top, written out as `Cut(cap, by=leg)`, as
  the kit's joints cut only square boards (`wood.butt` and `wood.dado` read a leg as its bounding box, 10% bearing);
- rung in leg: a housing in the leg's inside face, written out as `Cut(leg, by=rung)`.
The grain runs along every piece; glue and wood movement are not modelled.

Bill of materials, per horse (make two):
- 3 x 2.4m lengths of 38 x 89mm (2x4) pine, planed (about 5.3m cut: 900 + 2 x 400 + 4 x 625 + 2 x 533);
- 20 x 5mm exterior wood screws, countersunk heads: 8 x 5 x 80mm cap to leg (down through the cap), 4 x 5 x 60mm
  cap to beam (up through the cap's underside), 8 x 5 x 70mm rung to leg (through the leg's outer face into the
  rung's end); each modelled as its holes, a 5.5mm clearance hole (ISO 273 normal, `clearance(WOOD5)`) in the
  first board and a 3.5mm pilot (70% of the screw) in the second; the countersinks are not modelled;
- exterior (D3) PVA wood glue, about 100ml, on every housing and the dado;
- paint or exterior wood oil, two coats (not modelled).

Departures from the skills' conventions:
- `making-joints` is for boxes, carcasses, frames and tables, with square joints; it has no trestle, splayed leg
  or compound angle. The leg and rung housings are written out (`Cut`) and checked by hand (the rungs' depth);
  the beam in the cap is the kit's dado. A plain `wood.butt` of a leg to a cap is refused (bad-joinery).
- the legs are a ruled `Loft` of two rectangles, the foot's offset from the top's: a part can only turn about z,
  so a board leaning two ways is a sheared prism, its horizontal section 38/cos(15deg) by 89/cos(8deg) so its
  true section is the 2x4's 38 x 89mm.
- the bending, sag and stance checks use typical softwood values (7 MPa, E 8000 MPa); aicad has no strength
  check and the skills give no timber strength, so they are mine, labelled typical.
"""
from itertools import combinations
from math import atan, cos, radians, tan
from types import SimpleNamespace

from aicad import (Angle, Assembly, Bolt, Box, Cut, Cylinder, Datum, Length, Loft, Part, Sketch, Tool, check,
                   clearance, deg, mm, no_interference)
from aicad.kits import wood

T = 38 * mm  # 2x4 timber, finished: 38 x 89mm
W = 89 * mm
# a 5mm wood screw (the catalog has none): ISO 273 clearance 5.5mm; a wood screw has no nut (nut_* unused)
WOOD5 = Bolt(name="WOOD5", d=5 * mm, head_d=9.5 * mm, head_h=3 * mm, nut_af=8 * mm, nut_h=4 * mm,
             clearances={"close": 5.3 * mm, "normal": 5.5 * mm, "loose": 5.8 * mm})
BODY_KG = 100  # the user's weight (assumed)
DYNAMIC = 1.5  # leaning and shifting: a load factor on the static weight (typical)
FB_PINE = 7.0  # design bending stress of sawn softwood, MPa (typical, C16-like)
E_PINE = 8000.0  # modulus of elasticity, MPa (typical)
PILOT = 0.7 * WOOD5.d  # a softwood pilot hole: about 70% of the screw's diameter (typical)


class Beam(Part):
    """The top beam, a 2x4 on edge: its 89mm deep face stands up, its 38mm face carries the work."""

    process = "none"
    material = "pine"
    length: Length = 900 * mm

    def build(self):
        self.board = Box(T, self.length, W)
        self.port("work", self.board.top, load="down")  # the plywood and the person rest here


class Cap(Part):
    """A 2x4 laid flat across the top of an end frame: the beam sits in a dado in it, the legs hang from it."""

    process = "none"
    material = "pine"
    length: Length = 400 * mm

    def build(self):
        self.board = Box(self.length, W, T)


class Leg(Part):
    """A 2x4 leg, cut square at the top and the foot (a horizontal cut), leaning outward across and along the
    horse: the foot's centre is foot_dx, foot_dy from the top's. w_x, w_y are the horizontal section."""

    process = "none"
    material = "pine"
    height: Length = 600 * mm
    foot_dx: Length = 160 * mm
    foot_dy: Length = 84 * mm
    w_x: Length = 39.3 * mm
    w_y: Length = 89.9 * mm

    def build(self):
        self.levels = Datum.offsets(self.origin, [0 * mm, self.height])
        foot = Sketch.rect(self.w_x, self.w_y).on(self.levels[0], offset=(self.foot_dx, self.foot_dy))
        top = Sketch.rect(self.w_x, self.w_y).on(self.levels[1])
        self.stock = Loft([foot, top], ruled=True)
        self.port("foot", self.stock.start, load="up")  # the floor pushes up on the foot


class Rung(Part):
    """A 2x4 laid flat between two legs, its ends housed in them."""

    process = "none"
    material = "pine"
    length: Length = 520 * mm

    def build(self):
        self.board = Box(self.length, W, T)


class Screw(Tool):
    """The holes of a 5mm wood screw: a clearance hole through the first board (`through` deep, from the head),
    then a pilot hole in the second, to the screw's `length`. Placed on a datum whose normal is the drive."""

    length: Length = 80 * mm
    through: Length = 25 * mm

    def build(self):
        self.clear = Cylinder(clearance(WOOD5) / 2, self.through)
        self.pilot = Cylinder(PILOT / 2, self.length - self.through).on(self.clear.top)


class Sawhorse(Assembly):
    """One sawhorse."""

    height: Length = 700 * mm  # the top of the beam above the floor
    beam_length: Length = 900 * mm
    frame_y: Length = 350 * mm  # each end frame's distance from the middle, along the beam
    cap_length: Length = 400 * mm
    splay: Angle = 15 * deg  # the legs' lean across the horse, from vertical
    lean: Angle = 8 * deg  # and along it
    rung_z: Length = 250 * mm  # the rungs' centre above the floor
    screw_head_edge: Length = 8 * mm

    def dims(self):
        """The model's own numbers, for build() and checks()."""
        sp, ln = radians(self.splay / deg), radians(self.lean / deg)
        dado = wood.dado_depth(T)  # 12.7mm: the beam into the cap, the legs into the cap, the rungs into the legs
        beam_bottom = self.height - W
        cap_top = beam_bottom + dado
        cap_bottom = cap_top - T
        leg_h = cap_bottom + dado  # a leg's top is housed in the cap's underside
        wx, wy = T / cos(sp), W / cos(ln)  # the horizontal section of a 38 x 89 leg cut at the lean
        up = leg_h - self.rung_z  # the rung's centre below the leg's top
        xt = self.cap_length / 2 - wx / 2  # a leg's top centre, from the middle: its outer face flush with the cap end
        return SimpleNamespace(sp=sp, ln=ln, dado=dado, beam_bottom=beam_bottom, cap_top=cap_top, cap_bottom=cap_bottom,
                               leg_h=leg_h, dx=leg_h * tan(sp), dy=leg_h * tan(ln), wx=wx, wy=wy, up=up, xt=xt,
                               cx=xt + up * tan(sp))  # cx: a leg's centre at the rung's height

    def build(self):
        d = self.dims()
        sp, ln, dado, beam_bottom, cap_top, cap_bottom, leg_h = d.sp, d.ln, d.dado, d.beam_bottom, d.cap_top, d.cap_bottom, d.leg_h
        dx, dy, wx, wy, up, xt, cx = d.dx, d.dy, d.wx, d.wy, d.up, d.xt, d.cx
        fy = self.frame_y

        self.beam = Beam(length=self.beam_length).at(0 * mm, 0 * mm, beam_bottom)
        self.cap_f = Cap(length=self.cap_length).at(0 * mm, -fy, cap_bottom)
        self.cap_b = Cap(length=self.cap_length).at(0 * mm, fy, cap_bottom)
        self.d_f = wood.dado(self.cap_f, self.beam, reason="the beam stands on edge in a dado across each cap: the cap carries it")
        self.d_b = wood.dado(self.cap_b, self.beam, reason="the beam stands on edge in a dado across each cap: the cap carries it")

        legs = (("fl", -1, -1), ("fr", 1, -1), ("bl", -1, 1), ("br", 1, 1))
        for name, sx, sy in legs:
            leg = Leg(height=leg_h, foot_dx=sx * dx, foot_dy=sy * dy, w_x=wx, w_y=wy).at(sx * xt, sy * fy, 0 * mm)
            setattr(self, "leg_" + name, leg)
        for name, sx, sy in legs:  # written out: a leg's top is housed in a pocket in the cap's underside
            cap = self.cap_f if sy < 0 else self.cap_b
            setattr(self, "seat_" + name, Cut(cap, by=getattr(self, "leg_" + name)))

        # the rungs: housed a dado deep in each leg's inside face, at the leg's centre at that height
        self.rung_f = Rung(length=2 * (cx - wx / 2 + dado)).at(0 * mm, -(fy + up * tan(ln)), self.rung_z - T / 2)
        self.rung_b = Rung(length=2 * (cx - wx / 2 + dado)).at(0 * mm, fy + up * tan(ln), self.rung_z - T / 2)
        for name, sx, sy in legs:
            rung = self.rung_f if sy < 0 else self.rung_b
            setattr(self, "housing_" + name, Cut(getattr(self, "leg_" + name), by=rung))

        # fixings: 5mm wood screws, glued and screwed, each as its clearance and pilot holes
        # cap -> leg: two 5 x 80 down through the cap's top into each leg, on its outer side so they stay inside it
        self.frames = {}
        for name, sx, sy in legs:
            cap = self.cap_f if sy < 0 else self.cap_b
            for k, off in enumerate((-22 * mm, 22 * mm)):
                tag = f"{name}{k}"
                at = (sx * (xt + self.screw_head_edge), sy * fy + off, cap_top)
                setattr(self, "dl_" + tag, Datum.frame(at=at, normal="-z"))
                screw = Screw(length=80 * mm, through=cap_top - (cap_bottom + dado)).on(getattr(self, "dl_" + tag))
                setattr(self, "ls_" + tag, screw)
                setattr(self, "lc_" + tag, Cut(cap, by=screw))
                setattr(self, "lp_" + tag, Cut(getattr(self, "leg_" + name), by=screw))
        # cap -> beam: two 5 x 60 up through the cap's underside, between the legs, into the beam
        for cname, cap, sy in (("f", self.cap_f, -1), ("b", self.cap_b, 1)):
            for k, off in enumerate((-25 * mm, 25 * mm)):
                tag = f"{cname}{k}"
                setattr(self, "db_" + tag, Datum.frame(at=(0 * mm, sy * fy + off, cap_bottom), normal="+z"))
                screw = Screw(length=60 * mm, through=T - dado).on(getattr(self, "db_" + tag))
                setattr(self, "bs_" + tag, screw)
                setattr(self, "bc_" + tag, Cut(cap, by=screw))
                setattr(self, "bp_" + tag, Cut(self.beam, by=screw))
        # rung -> leg: two 5 x 70 horizontal through the leg's outer face into the rung's end
        for name, sx, sy in legs:
            rung = self.rung_f if sy < 0 else self.rung_b
            ry = sy * (fy + up * tan(ln))
            for k, off in enumerate((-20 * mm, 20 * mm)):
                tag = f"{name}{k}"
                normal = "+x" if sx < 0 else "-x"
                at = (sx * (cx + wx / 2), ry + off, self.rung_z)
                setattr(self, "dr_" + tag, Datum.frame(at=at, normal=normal))
                screw = Screw(length=70 * mm, through=wx - dado).on(getattr(self, "dr_" + tag))
                setattr(self, "rs_" + tag, screw)
                setattr(self, "rl_" + tag, Cut(getattr(self, "leg_" + name), by=screw))
                setattr(self, "rp_" + tag, Cut(rung, by=screw))

    def checks(self):
        for cap in (self.cap_f, self.cap_b):
            yield no_interference(self.beam, cap)
        for name in ("fl", "fr", "bl", "br"):
            cap = self.cap_f if name[0] == "f" else self.cap_b
            rung = self.rung_f if name[0] == "f" else self.rung_b
            yield no_interference(cap, getattr(self, "leg_" + name))
            yield no_interference(rung, getattr(self, "leg_" + name))

        d = self.dims()
        # the beam as a simply supported beam between the caps, a person's weight at midspan (typical values)
        span = 2 * self.frame_y / mm
        load = BODY_KG * 9.81 * DYNAMIC  # N, all of it on this one horse
        z_beam = (T / mm) * (W / mm) ** 2 / 6  # section modulus of the 38 x 89 beam on edge, mm3
        i_beam = (T / mm) * (W / mm) ** 3 / 12  # mm4
        stress = load * span / 4 / z_beam  # N/mm2
        sag = load * span**3 / (48 * E_PINE * i_beam)
        yield check(f"beam on edge: bending stress under {BODY_KG}kg x {DYNAMIC} at midspan at most {FB_PINE} MPa (typical softwood)",
                    stress <= FB_PINE)
        yield check("beam on edge: midspan sag at most span/300 (typical)", sag <= span / 300)
        yield check("the beam's ends stay inside the feet along its length, so leaning on its end does not tip the horse",
                    self.beam_length / 2 / mm <= (self.frame_y + d.dy + d.wy / 2) / mm)
        splay = atan(d.dx / d.leg_h) / radians(1)
        lean = atan(d.dy / d.leg_h) / radians(1)
        yield check("legs splay 10 to 20deg across the horse (typical)", 10 <= splay <= 20)
        yield check("legs lean 5 to 10deg along the horse (typical)", 5 <= lean <= 10)
        across = 2 * (d.xt + d.dx) + d.wx  # the feet's outer faces, across
        along = 2 * (self.frame_y + d.dy) + d.wy
        yield check("the feet stand at least 0.8 x the beam's height apart, across and along (rule of thumb)",
                    min(across, along) >= 0.8 * self.height)
        # a dado's depth is held to half the board by the kit; the rungs' housings are written out, so check them
        deepest = d.dado + (T / 2) * tan(d.sp)  # at the rung's lower edge, where the leg's inside face is furthest out
        yield check("the rungs' housings are at most half a leg's thickness deep, at their deepest edge (the kit's dado limit)",
                    deepest <= T / 2)
        # the screws: each stays inside its board, at least 2 diameters (10mm) from a face, and bites 6 diameters (30mm)
        edge = WOOD5.d * 2
        bite_leg = 80 * mm - (d.cap_top - (d.cap_bottom + d.dado))
        drift = bite_leg * tan(d.sp)  # how far the leg's centre moves outward over the screw's depth
        yield check("the cap's leg screws stay 2 diameters inside the leg's faces to their tip (typical)",
                    min(d.wx / 2 - self.screw_head_edge, d.wx / 2 - abs(self.screw_head_edge - drift)) >= edge)
        yield check("each screw bites 6 diameters or more into the second board (typical): leg 80mm, beam 60mm, rung 70mm",
                    min(bite_leg, 60 * mm - (T - d.dado), 70 * mm - (d.wx - d.dado)) >= 6 * WOOD5.d)


class Pair(Assembly):
    """A pair of sawhorses, side by side."""

    spacing: Length = 900 * mm

    def build(self):
        self.a = Sawhorse().at(-self.spacing / 2, 0 * mm, 0 * mm)
        self.b = Sawhorse().at(self.spacing / 2, 0 * mm, 0 * mm)

    def checks(self):
        yield no_interference(self.a, self.b)


__main_part__ = Pair
