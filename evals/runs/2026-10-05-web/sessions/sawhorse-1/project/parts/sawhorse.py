"""A pair of 2x4 pine sawhorses, 700mm high, for cutting sheets of plywood on a driveway.

Intake (the user's words: "A pair of sawhorses from ordinary 2x4 timber so I can cut sheets of plywood in the
driveway. They need to be about 700mm high, take my weight leaning on a board across them, and not wobble or fold
under me."):
- purpose: a pair of sawhorses to cut plywood sheets on, outdoors on a driveway (given);
- what they carry: a board laid across the pair, and the user leaning on it; taken as one person of 100kg, 1.0kN,
  all on one horse at its mid-span, the worst case (assumed; "my weight" was not a number);
- how high: about 700mm to the top of the beam (given); this model's top is exactly 700mm above the floor;
- how plain or fancy: plain; a working horse, nothing to look at (assumed);
- made of: "ordinary 2x4 timber" (given), pine (given by the task), a dressed 2x4 being 1-1/2 x 3-1/2in, 38.1 x
  88.9mm (PS 20); no plywood, no metal brackets: only the 2x4s, wood glue and wood screws (assumed);
- built with: a hand or circular saw, a drill and a screwdriver; legs cut with a mitre saw (assumed);
- fixed, not folding: "not wobble or fold" (given), so no hinges and no folding legs: each horse is rigid;
- how long: 1000mm, two beams from one 8ft 2x4, and the pair 1200mm apart, so a 2440mm sheet overhangs 620mm
  each end (assumed; sawhorse beams are 3 to 4ft, https://plankbuild.com/blog/how-to-build-sawhorses/);
- outdoors: it stands on concrete and gets wet, so exterior wood glue (type II or III) and exterior-rated
  screws (assumed).

The conventional design (a survey of 2x4 sawhorse plans: Fine Homebuilding "Building Sturdy Sawhorses", Family
Handyman "How To Make Sawhorses", the Instructables and the woodworking sites, the pages named beside the numbers
below): a top beam, four legs splayed in two directions (a compound angle, 15 to 17 degrees), the legs notched into
or screwed against the beam, and a spreader or gusset across each pair of legs, since a leg pair with nothing across
it spreads and the horse racks. This is that, in 2x4 only.

Options considered:
- A, a T beam: a 2x4 laid flat (the cap) over a 2x4 on edge (the web), the legs housed in the web's two faces and
  bearing up under the cap's overhang, a 2x4 spreader across each pair (chosen);
- B, a plain 2x4 on edge as the beam, the legs housed in its faces, nothing over them (the simplest; modelled in
  parts/sawhorse_edge_beam.py);
- C, a 2x6 beam with the legs notched in its edge (the classic, but not 2x4 stock; not modelled);
- D, a plywood gusset across each leg pair in place of a spreader (the user said 2x4, and plywood is the thing
  being cut; not modelled).
`aicad compare parts/sawhorse.py --option "edge parts/sawhorse_edge_beam.py"` of A and B: both build with no
lints. A is 17 parts (the floor counted), 88 of 88 checks, 9.61kg a horse; B is 15 parts, 66 of 66 checks, 8.12kg a
horse (1.49kg and the cap lighter). The differences: B has no cap and so no cap-to-web butt, the legs' heads at
700mm instead of 661.9mm, the spreaders 10mm longer; and the board across rests on B's 38.1mm edge, on A's 88.9mm
face. A's four `gap(leg.head, cap.underside)` checks (the legs bear flat up under the cap) have nothing to measure
in B: its legs' heads stand against nothing, carried by the housings' slope and the screws. So A, for 1.5kg, a
wider seat for the board and a leg that bears.

Pieces, per horse (all pine, process none; `Horse` places them; `Sawhorses` places two horses on a floor):
- cap: one 2x4 laid flat, 1000mm, the board across rests on it; glued and screwed down onto the web;
- web: one 2x4 on edge, 1000mm, under the cap; each leg's inner head edge is housed in its faces;
- four legs: 2x4s, each leaning outward 15 degrees across the beam and 10 degrees along it (a compound splay, the
  same cut at both ends, flat to the floor and flat up under the cap);
- two spreaders ("ties"): 2x4s laid flat across each pair of legs at 300mm, their ends bevelled to the legs and
  housed 12.7mm (a third of the leg's thickness, wood.dado_depth) in their inner faces.
Bill of materials per pair: 8 legs, 4 ties and 4 beam pieces: five 8ft 2x4s (2440mm) -- the plans agree on five
2x4x8 for a pair; exterior wood glue; #10 x 3in (4.8 x 76mm) exterior wood screws, 3 a leg through its housed head
into the web (24 a pair), #10 x 2-1/2in, 5 a cap down into the web (10 a pair), and 2 a tie end (8 a pair). Every shank (clearance) hole is modelled (5.0mm, through the leg or the cap); the 2.4mm
softwood pilot holes in the web and the tie ends are drilled when the horse is put together and are not modelled.

How it is joined (the joints are written out, since the kit's are for boards that meet square):
- cap to web: long grain on long grain, glued and screwed down (wood.butt, with its reason);
- leg to web: the leg's inner head edge is housed in the web, written out as `Cut(web, by=meeting(web, leg))`, so the
  notch is exactly the leg's slanted shape (the "notch at 15 degrees" of the plans), `housing` deep at the leg's head
  (12.7mm: wood.dado_depth(T), at most half the web, 19mm). The leg bears up under the cap (its head is cut flat to the
  cap's underside, load through the cap's 25.4mm overhang and the web's face), screwed through to the web, glued;
- tie to legs: the tie's bevelled ends sit in a housing in each leg, written out as `Cut(leg, by=meeting(leg, tie))`.
Wood movement and grain are not modelled: every board's grain runs along its length.

Orientation and load path: the board across rests on the cap's top (load "down"); the cap bears on the four legs'
heads and on the web; each leg carries its share down its axis to a foot flat on the floor (load "up"); the ties
stop the leg pairs spreading; the splay in both directions stops the horse tipping or racking.

Where this departs from a skill's convention: `making-joints` is for boards that meet square (box and carcass
corners); a sawhorse has no box, shelf, lid or back, so most of its items do not apply, and its splayed joints are
written out. The user's numbers (700mm, 2x4) are met as given.
"""
import math
from itertools import combinations

from aicad import (Angle, Assembly, Bolt, Box, Cut, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, deg,
                   gap, inch, meeting, mm, no_interference)
from aicad.kits import wood

# --- the timber ------------------------------------------------------------------------------------------------
# A "2x4" is 1-1/2 x 3-1/2in dressed (38.1 x 88.9mm), US Voluntary Product Standard PS 20 (American Softwood Lumber
# Standard); 38 x 89mm in metric countries.  https://2x4actualsize.com/actual-size-of-2x4-1-5-in-x-3-5-in-38-mm-x-89-mm/
T = 1.5 * inch  # the 2x4's thickness (its narrow face)
W = 3.5 * inch  # the 2x4's width (its wide face)
# A 15 degree splay across the beam is the usual one (Instructables, plankbuild, woodworkingadvisor, circuitousroot
# "15 degrees: multiples of 5 are easy to set on a table saw"); Fine Homebuilding cuts 17 degrees mitre and bevel,
# Fine Woodworking has 10 degrees each way.  https://www.circuitousroot.com/dmm/posts-2020/post-2020-05-18-sawhorses/index.html
ACROSS = 15 * deg  # the splay seen from the end, across the beam
ALONG = 10 * deg  # the splay seen from the side, along the beam
# The spreader sits 12in (305mm) up the legs in Fine Homebuilding's horse.
# https://www.finehomebuilding.com/2011/03/10/building-sturdy-sawhorses
TIE_Z = 300 * mm  # the tie's centre above the floor
# A #10 wood screw is 4.83mm across; its shank (clearance) hole is 3/16in = 5.0mm, its softwood pilot 3/32in = 2.4mm.
# https://www.diydata.com/carpentry/screw-holes/wood-screw-holes.php  (not in the catalog, so a Bolt of its own)
SCREW_10 = Bolt(name="#10", d=4.83 * mm, head_d=9.5 * mm, head_h=3.5 * mm, nut_af=0 * mm, nut_h=0 * mm,
                clearances={"close": 5.0 * mm, "normal": 5.0 * mm, "loose": 5.2 * mm})
# Allowable stresses for Spruce-Pine-Fir No.1/No.2, 2x4: bending 875psi, shear 135psi, compression across the grain
# 425psi, compression along it 1150psi (AWC NDS Supplement, Table 4A); 1psi = 6.895e-3 MPa.
# https://awc.org/wp-content/uploads/2021/10/AWC_NDS2018-Supplement_20200827_AWCWebsite_Chapter4.pdf
PSI = 6.895e-3
FB, FV, FC_PERP, FC = 875 * PSI, 135 * PSI, 425 * PSI, 1150 * PSI  # N/mm2
PERSON = 1000.0  # N: 100kg standing on the board (assumed), taken on one horse
# NDS 3.7.1.4: a solid column's slenderness le/d is at most 50.  https://help.risa.com/risahelp/risa2d/Content/Common_Design/Wood%20-%20Design.htm
MAX_SLENDERNESS = 50


def _unit(v):
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _mm(q):
    return float(q / mm)


def _rad(a):
    return float(a / deg) * math.pi / 180


def leg_geometry(sx, sy, head_z, x_top, web_half, housing, across, along):
    """Where a leg is: its direction up the leg `n`, its outer face's normal, the centre line's point at the head and
    the corners of its foot on the floor.  All in mm, in the horse's axes (x along the beam, z up)."""
    t, w, hz = _mm(T), _mm(W), _mm(head_z)
    d = _unit((sx * math.tan(_rad(along)), sy * math.tan(_rad(across)), -1.0))  # down the leg
    n = tuple(-c for c in d)  # up the leg
    outer = _unit(tuple(sy * y - sy * _dot((0, 1, 0), n) * c for y, c in zip((0, 1, 0), n)))  # the outer wide face
    wd = _unit(_cross(outer, n))  # along the wide face, across the leg
    # the head's centre line: the inner edge of the head lies `housing` inside the web's face
    y_in = sy * (_mm(web_half) - _mm(housing))
    px = sx * _mm(x_top)
    py = y_in + sy * t / (2 * abs(outer[1]))
    foot = []
    for a in (-1, 1):
        for b in (-1, 1):
            c = (px + a * w / 2 * wd[0] + b * t / 2 * outer[0], py + a * w / 2 * wd[1] + b * t / 2 * outer[1],
                 hz + a * w / 2 * wd[2] + b * t / 2 * outer[2])
            s = c[2] / -d[2]  # slide down the leg to the floor
            foot.append((c[0] + s * d[0], c[1] + s * d[1], 0.0))
    return dict(d=d, n=n, outer=outer, wd=wd, top=(px, py, hz), foot=foot)


class Leg(Part):
    """One leg: a 2x4 leaning outward across the beam and along it (a compound splay), its two ends cut flat, the foot
    to the floor and the head to the cap's underside.  It is modelled in the horse's own axes (so it is placed at the
    horse's origin): the Extrude stands on a tilted datum, and two cuts trim its ends to horizontal planes."""

    process = "none"
    material = "pine"
    SX = 1  # +1: the leg at the +x end of the beam; -1: at the -x end
    SY = 1  # +1: on the +y face of the beam; -1: on the -y face
    SCREWS = [(-20, 18), (20, 18), (0, 36)]  # (along the face, down from the head), mm: three screws near the head
    head_z: Length = 661.9 * mm  # the cap's underside above the floor (set by the horse)
    x_top: Length = 400 * mm  # the leg's centre line, at its head, from the beam's middle
    web_half: Length = 19.05 * mm  # half the beam web's thickness
    housing: Length = 12.7 * mm  # how deep the head's inner edge is housed in the web
    across: Angle = ACROSS
    along: Angle = ALONG

    def build(self):
        g = leg_geometry(self.SX, self.SY, self.head_z, self.x_top, self.web_half, self.housing, self.across,
                         self.along)
        n, d, top = g["n"], g["d"], g["top"]
        below = (top[2] + 150) / -d[2]  # start the stock 150mm under the floor, so the floor cut trims it square
        start = tuple((c + below * k) * mm for c, k in zip(top, d))
        # a nearly vertical normal takes v along +y, so u is the wide face's own direction: no turn needed
        self.axis = Datum.frame(at=start, normal=n)
        self.stock = Extrude(Sketch.rect(W, T).on(self.axis), (below + (150 + 100) / n[2]) * mm)
        self.floor = Datum.frame(at=(0 * mm, 0 * mm, -1000 * mm), normal="-z")
        self.to_floor = Extrude(Sketch.rect(3000 * mm, 3000 * mm).on(self.floor), 1000 * mm, cut=True)
        self.ceiling = Datum.frame(at=(0 * mm, 0 * mm, self.head_z + 1000 * mm), normal="+z")
        self.to_cap = Extrude(Sketch.rect(3000 * mm, 3000 * mm).on(self.ceiling), 1000 * mm, cut=True)
        # three #10 screws through the leg, from its outer face, in the part of its inner face that is housed in the
        # web (the first 50mm below the head); the two legs of a pair are staggered 10mm along the leg so their
        # screws do not meet in the web.  Each hole is a cylinder cut straight into the face from a datum on it.
        stagger = 0 if self.SY > 0 else 10
        # and two more at the spreader's height (TIE_Z), through the leg into the end of the tie housed in it
        to_tie = (_mm(self.head_z) - _mm(TIE_Z)) / -d[2]
        spots = [(f"screw_{i}", u, s + stagger) for i, (u, s) in enumerate(self.SCREWS)]
        spots += [(f"tie_screw_{i}", u, to_tie) for i, u in enumerate((-20, 20))]
        for name, u, s in spots:
            at = tuple((top[k] + g["outer"][k] * _mm(T) / 2 + s * d[k] + u * g["wd"][k]) * mm for k in range(3))
            setattr(self, f"{name}_at", Datum.frame(at=at, normal=g["outer"]))
            setattr(self, name, Extrude(Sketch.circle(clearance(SCREW_10) / 2).on(getattr(self, f"{name}_at")),
                                        T + 5 * mm, cut=True))
        self.port("foot", self.to_floor.end, load="up")  # the floor pushes up into the foot
        self.port("head", self.to_cap.end, load="down")  # the cap pushes down into the head


class LegPP(Leg):
    SX, SY = 1, 1


class LegPN(Leg):
    SX, SY = 1, -1


class LegNP(Leg):
    SX, SY = -1, 1


class LegNN(Leg):
    SX, SY = -1, -1


class Tie(Part):
    """The spreader across one end's pair of legs: a 2x4 laid flat, its ends bevelled to the legs' inner faces and
    reaching `housing` into them.  Modelled in the horse's z (so placed at z = 0), centred on its own x."""

    process = "none"
    material = "pine"
    z_lo: Length = 281 * mm
    z_hi: Length = 319 * mm
    half_lo: Length = 200 * mm  # half its length at the lower edge, to the bevelled end's tip
    half_hi: Length = 190 * mm

    def build(self):
        self.plane = Datum.frame(at=(-W / 2, 0 * mm, 0 * mm), normal="+x")  # u +y, v +z
        outline = Sketch.polygon(points=[(-self.half_lo, self.z_lo), (self.half_lo, self.z_lo),
                                         (self.half_hi, self.z_hi), (-self.half_hi, self.z_hi)])
        self.board = Extrude(outline.on(self.plane), W)


class Cap(Part):
    """The 2x4 laid flat on top: the board across rests on its 3.5in face."""

    process = "none"
    material = "pine"
    length: Length = 1000 * mm

    def build(self):
        self.board = Box(self.length, W, T)
        # five #10 screws down through the cap into the web, one every 200mm
        self.screws = Holes(clearance(SCREW_10), at=[(u * mm, 0 * mm) for u in (-400, -200, 0, 200, 400)]).through(
            self.board.top)
        self.port("top", self.board.top, load="down")  # the board across presses down
        self.port("underside", self.board.bottom, load="up")  # the web and the legs push up


class Web(Part):
    """The 2x4 on edge under the cap."""

    process = "none"
    material = "pine"
    length: Length = 1000 * mm

    def build(self):
        self.board = Box(self.length, T, W)


class BareWeb(Web):
    """Option B's beam: the 2x4 on edge with nothing over it, so the board across rests on its narrow top."""

    def build(self):
        super().build()
        self.port("top", self.board.top, load="down")


class Horse(Assembly):
    """One sawhorse: a cap over a web, four splayed legs housed in the web, a spreader across each pair."""

    height: Length = 700 * mm  # given: about 700mm, to the top of the cap
    beam: Length = 1000 * mm  # assumed: 1m, two beams from one 8ft 2x4
    x_top: Length = 400 * mm  # where each leg's centre line meets the cap's underside, from the beam's middle
    housing: Length = 12.7 * mm  # how deep the leg's head is housed in the web: wood.dado_depth(T)
    across: Angle = ACROSS
    along: Angle = ALONG
    CAPPED = True  # False: the option B, no cap (parts/sawhorse_edge_beam.py)

    def head_z(self):
        return self.height - (T if self.CAPPED else 0 * mm)

    def geometry(self, sx, sy):
        return leg_geometry(sx, sy, self.head_z(), self.x_top, T / 2, self.housing, self.across, self.along)

    def build(self):
        hz = self.head_z()
        if self.CAPPED:
            self.cap = Cap(length=self.beam).at(0 * mm, 0 * mm, hz)
        self.web = (Web if self.CAPPED else BareWeb)(length=self.beam).at(0 * mm, 0 * mm, hz - W)
        kw = dict(head_z=hz, x_top=self.x_top, housing=self.housing, across=self.across, along=self.along,
                  web_half=T / 2)
        self.leg_pp = LegPP(**kw)
        self.leg_pn = LegPN(**kw)
        self.leg_np = LegNP(**kw)
        self.leg_nn = LegNN(**kw)
        legs = {"pp": self.leg_pp, "pn": self.leg_pn, "np": self.leg_np, "nn": self.leg_nn}
        if self.CAPPED:
            self.cap_web = wood.butt(self.cap, self.web, reason="long grain on long grain: glued, and screwed "
                                                                 "down through the cap into the web")
        # the web is housed round each leg's head: the notch is the leg's own slanted shape
        for name, leg in legs.items():
            setattr(self, f"m_{name}", meeting(self.web, leg))
            setattr(self, f"notch_{name}", Cut(self.web, by=getattr(self, f"m_{name}")))
        # a spreader across each end's pair of legs, 300mm up, its bevelled ends housed in the legs
        tan_a, tan_b = math.tan(_rad(self.across)), math.tan(_rad(self.along))
        zc, hzf, t = _mm(TIE_Z), _mm(hz), _mm(T)
        for sx, name in ((1, "tie_p"), (-1, "tie_n")):
            x_c = sx * (_mm(self.x_top) + (hzf - zc) * tan_b)
            lo, hi = zc - t / 2, zc + t / 2

            def face(z):  # the legs' inner faces, on the centre line: |y| at height z
                return t / 2 - _mm(self.housing) + (hzf - z) * tan_a

            setattr(self, name, Tie(z_lo=lo * mm, z_hi=hi * mm, half_lo=(face(lo) + _mm(self.housing)) * mm,
                                    half_hi=(face(hi) + _mm(self.housing)) * mm).at(x_c * mm, 0 * mm, 0 * mm))
        for name, leg, tie in (("pp", self.leg_pp, self.tie_p), ("pn", self.leg_pn, self.tie_p),
                               ("np", self.leg_np, self.tie_n), ("nn", self.leg_nn, self.tie_n)):
            setattr(self, f"mt_{name}", meeting(leg, tie))
            setattr(self, f"housing_{name}", Cut(leg, by=getattr(self, f"mt_{name}")))

        # what the pair's checks and loads name: the top the board across rests on, and the four feet on the floor
        self.port("top", self.cap.top if self.CAPPED else self.web.top, load="down")
        for name, leg in legs.items():
            self.port(f"foot_{name}", leg.foot, load="up")

    def timber(self):
        parts = [self.web, self.leg_pp, self.leg_pn, self.leg_np, self.leg_nn, self.tie_p, self.tie_n]
        return ([self.cap] if self.CAPPED else []) + parts

    def checks(self):
        for a, b in combinations(self.timber(), 2):
            yield no_interference(a, b)
        # each leg's head is flat under the cap (it bears there), and each housing is within the kit's depth
        if self.CAPPED:
            for leg in (self.leg_pp, self.leg_pn, self.leg_np, self.leg_nn):
                yield gap(leg.head, self.cap.underside, at_most=0.01 * mm)
        yield check("each housing is a third to a half of the thickness it is cut in (typical)",
                    T / 3 - 0.01 * mm <= self.housing <= T / 2)
        # bending of the beam: the web alone (the cap glued on adds to it), a person at mid-span between the leg pairs
        span = 2 * _mm(self.x_top)
        z_web = _mm(T) * _mm(W) ** 2 / 6  # mm3, the web on edge
        sigma = PERSON * span / 4 / z_web  # N/mm2
        yield check(f"beam bending: {PERSON:.0f}N at mid-span of the {span:.0f}mm between legs is "
                    f"{sigma:.1f}N/mm2, within the web's allowable {FB:.1f}N/mm2 (SPF No.2 Fb 875psi)", sigma <= FB)
        # the cap rests on the legs' heads: compression across the grain of the cap's underside
        head = leg_geometry(1, 1, self.head_z(), self.x_top, T / 2, self.housing, self.across, self.along)
        bearing = PERSON / 4 / (_mm(T) * _mm(W))  # N/mm2 on one head, the load shared by four
        yield check(f"cap bearing on a leg head: {bearing:.2f}N/mm2 within the allowable {FC_PERP:.1f}N/mm2 "
                    "across the grain (Fc-perp 425psi)", bearing <= FC_PERP)
        # a leg is a column: slenderness le/d on its thin side, pinned both ends
        length = _mm(self.head_z()) / head["n"][2]
        yield check(f"leg slenderness {length:.0f}mm / {_mm(T):.1f}mm = {length / _mm(T):.0f}, within {MAX_SLENDERNESS} "
                    "(NDS 3.7.1.4)", length / _mm(T) <= MAX_SLENDERNESS)
        # the cut list: the leg's longest point to point (its edge, plus what the slanted ends add), three to an 8ft 2x4
        d, o, wd = head["d"], head["outer"], head["wd"]
        edge = _mm(self.head_z()) / -d[2]
        stock = edge + 2 * (abs(wd[2]) * _mm(W) / 2 + abs(o[2]) * _mm(T) / 2) / -d[2]
        kerf = 3.0  # a saw cut
        yield check(f"cut list: a leg is {stock:.0f}mm of 2x4 at its longest, so three come out of one 8ft (2440mm) "
                    f"2x4 ({3 * (stock + kerf):.0f}mm with kerfs)", 3 * (stock + kerf) <= 2440)
        # tipping: the cap's whole top lies inside the feet, and the splay is the usual 15 degrees or more
        half = max(abs(p[1]) for sx in (1, -1) for sy in (1, -1) for p in self.geometry(sx, sy)["foot"])
        yield check(f"stance: the feet stand {half:.0f}mm each side of the beam's middle, at least H tan15 = "
                    f"{_mm(self.height) * math.tan(math.radians(15)):.0f}mm (typical splay), so the horse does not "
                    "tip across the beam", half >= _mm(self.height) * math.tan(math.radians(15)))
        half_x = max(abs(p[0]) for sx in (1, -1) for sy in (1, -1) for p in self.geometry(sx, sy)["foot"])
        yield check(f"stance: the feet reach {half_x:.0f}mm along the beam, past the beam's end "
                    f"({_mm(self.beam) / 2:.0f}mm), so the horse does not tip along the beam",
                    half_x >= _mm(self.beam) / 2)


class Floor(Part):
    """The driveway: context only, to measure the horse's height and feet against; it is not made."""

    process = "none"
    material = "concrete"

    def build(self):
        self.slab = Box(3000 * mm, 3000 * mm, 100 * mm)
        self.port("top", self.slab.top, load="down")  # the feet press down on it


class Sawhorses(Assembly):
    """The pair on the floor, 1200mm apart: a board across them rests on both caps."""

    apart: Length = 1200 * mm  # centre to centre, along y (assumed)
    HORSE = Horse

    def build(self):
        self.floor = Floor().at(0 * mm, 0 * mm, -100 * mm)
        self.near = self.HORSE().at(0 * mm, -self.apart / 2, 0 * mm)
        self.far = self.HORSE().at(0 * mm, self.apart / 2, 0 * mm)

    def checks(self):
        for horse in (self.near, self.far):
            yield gap(self.floor.top, horse.top, at_least=699.9 * mm, at_most=700.1 * mm)
            for foot in (horse.foot_pp, horse.foot_pn, horse.foot_np, horse.foot_nn):
                yield gap(foot, self.floor.top, at_most=0.01 * mm)


__main_part__ = Sawhorses
