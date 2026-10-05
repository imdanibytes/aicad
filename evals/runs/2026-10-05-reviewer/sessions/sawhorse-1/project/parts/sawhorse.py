"""A pair of sawhorses from ordinary 2x4 pine, 700mm high, for cutting sheets of plywood in a driveway.

Intake:
- purpose: support a sheet of plywood (a board across the two horses) while it is sawn, outdoors, in a driveway (given);
- what it carries: a person's weight leaning on a board across the pair; designed for 150kg on one beam, pressing
  straight down on the beam's top (assumed: a 100kg person, margin);
- stability: no wobble, no folding: fixed splayed legs, never hinged (given), so each horse is a rigid A-frame at
  each end, tied across by a stretcher, with the beam bolted flat to the legs (assumed structure);
- sizes: about 700mm high (given); a pair, two identical horses (given); 2x4 timber, pine (given), taken at its
  finished 38 x 89mm (assumed: metric, so the sizes are in mm);
- beam: 1000mm long, on edge (assumed); the pair stands 1000mm apart, middle to middle (assumed; a 1220mm sheet then
  bears on both beams with 100mm to spare each side);
- plain or fancy: plain, square-cut, no finish (assumed; an exterior-grade glue and a coat of paint are the owner's);
- tools: a hand saw or mitre saw, a drill and a spanner, no router (assumed); process none, material pine (given);
- fixings: M8 carriage bolts and exterior glue at the beam, wood screws and glue at the stretchers (assumed).

Options considered:
- A. Splayed A-frame ends, the beam bolted flat to the outside of each leg pair (chosen, 14deg splay, the usual
  1:4); B. straight legs bolted to the beam's sides (`-o splay=0deg`): a 114mm stance, so it wobbles; the stance
  check fails (`gap(leg_ep.foot, leg_en.foot)`), see `aicad compare parts/sawhorse.py --option "straight
  parts/sawhorse.py -o splay=0deg" --option "wide parts/sawhorse.py -o splay=20deg"`: A is 421mm across the feet
  and 7.7kg a horse; B is 114mm and 6.9kg and fails; C. 20deg splay is 563mm across and 8.1kg a horse, passes
  but sprawls (a bigger footprint to stumble on) and cuts the legs on a steeper bevel for no gain: A.
- The beam on edge, not flat: 38 x 89 on edge is 5.4 times stiffer in bending than flat, and a sheet on a
  38mm edge is the usual sawhorse top; its sag is a `check()` (1.0mm under 150kg).
- A folding horse (hinged legs on a stay) was ruled out by the user's words ("not fold under me").

Pieces (one `Part` each, a cutting list): per horse a beam (1000mm), four legs (a 700mm blank each, 14deg bevels),
two stretchers (a 255mm blank each), all pine, process none; the `SawhorsePair` places two `Horse` assemblies.
Joints (the kit's dado and butt refuse a tilted leg, which they read as 89mm thick, so both are written out as
`meeting` and `Cut`, as `making-joints` allows):
- leg to beam: the leg's inner face is cut plumb where it meets the beam, so it lies flat on the beam's side
  (4678mm² of lap), glued and held by two M8 x 130 carriage bolts through leg, beam and the other leg of the pair;
- stretcher to leg: the stretcher's end is housed 12mm (a third of the leg's thickness) in a dado across the leg's
  inner face, 250mm up, glued and held by two 5 x 70 wood screws from the leg's outer face, each in a clearance
  hole in the leg and a pilot in the stretcher.

Load path: a board's weight -> the beam's top (`load="down"`) -> bolts and glued lap into the legs (the beam's side,
`load="up"`, along the face; the legs' lap face, `load="down"`) -> the legs' feet on the driveway
(`load="up"`). The A-frame's stretcher stops the legs spreading; the legs stop 35mm below the beam's top.

Bill of materials (a pair): about 8.6m of 38 x 89mm pine (four 2.4m lengths); 8 x M8 x 130 carriage bolts (DIN 603)
with 16 x M8 washers (ISO 7089) and 8 x M8 nuts (ISO 4032); 16 x 5 x 70mm wood screws; exterior wood glue.

Departures: `making-joints` is about boxes and carcasses; none of its corner, bottom, shelf, back or lid items
applies to a sawhorse. The leg and stretcher joints are written out (above). The bolts' nuts and heads seat on a
leg face that leans 14deg: the washer beds on its high edge and bites in, which is usual. aicad does not check
racking along the beam, which rests on the glued lap and the bolts (a diagonal brace is the stiffer option, not
modelled), nor the strength of any joint; the numbers (150kg, E 8GPa, span/300) are typical, not a standard.

    uv run aicad build parts/sawhorse.py --root <project>"""
from math import cos, radians, sin, tan

from aicad import (Angle, Assembly, Bolt, Box, Cut, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance,
                   deg, gap, meeting, mm, no_interference)

T, W = 38 * mm, 89 * mm  # a 2x4's finished section: 38 thick, 89 wide
M8 = Bolt(name="M8", d=8 * mm, head_d=20 * mm, head_h=5 * mm, nut_af=13 * mm, nut_h=6.5 * mm,
          clearances={"close": 8.4 * mm, "normal": 9 * mm, "loose": 10 * mm})  # DIN 603 carriage bolt, ISO 4032 nut
WS5 = Bolt(name="WS5", d=5 * mm, head_d=10 * mm, head_h=3 * mm, nut_af=8 * mm, nut_h=4 * mm,
           clearances={"close": 5.2 * mm, "normal": 5.5 * mm, "loose": 6 * mm})  # a 5mm wood screw (no nut)


SCREW_LIFT = 5.5  # mm: a stretcher screw enters this far above the stretcher's middle, so its slope ends as far below
BOLT_PITCH = 44.0  # mm between the two bolts of a leg pair
LOAD = 1500.0  # N: 150kg on one beam, a person leaning on a board plus margin (assumed)
E_PINE = 8000.0  # N/mm2, C16 softwood (EN 338 mean modulus, typical)


def rad(a: Angle) -> float:
    return a / deg * 3.141592653589793 / 180


class Beam(Part):
    material = "pine"
    length: Length = 1000 * mm
    bolt_z: Length = 27 * mm  # the bolts' axis above the beam's underside
    bolt_x: Length = 415.5 * mm  # a leg pair's middle from the beam's middle
    pitch: Length = BOLT_PITCH * mm  # between the two bolts of a pair

    def build(self):
        self.body = Box(self.length, T, W)  # on edge: 38 wide on top, 89 deep
        at = [(s * self.bolt_x + d * self.pitch / 2, self.bolt_z - W / 2) for s in (-1, 1) for d in (-1, 1)]
        self.bolts = Holes(clearance(M8), at=at).through(self.body.side["+v"])
        self.port("top", self.body.top, load="down")  # the board and the person's weight
        self.port("side_a", self.body.side["+v"], load="up")  # held up by the legs' bolts, along the face
        self.port("side_b", self.body.side["-v"], load="up")


class Leg(Part):
    material = "pine"
    top: Length = 665 * mm  # the leg's top above the floor
    beam_bottom: Length = 611 * mm
    splay: Angle = 14 * deg
    pitch: Length = BOLT_PITCH * mm  # between the two bolts
    screw_x: Length = 22 * mm  # each stretcher screw's offset from the leg's middle
    stretcher_z: Length = 250 * mm
    dado: Length = 12 * mm  # the stretcher's housing, measured square to the leg's inner face

    def build(self):
        a, c, s = tan(rad(self.splay)), cos(rad(self.splay)), sin(rad(self.splay))
        t, bb, zt, half = T / mm, self.beam_bottom / mm, self.top / mm, T / mm / 2
        y0 = half + bb * a  # the inner edge at the floor: it reaches the beam's side at the beam's underside
        # inner edge leans in to the beam's side, then runs plumb against it; the top is cut level
        pts = [(y0, 0), (y0 + t / c, 0), (y0 + t / c - zt * a, zt), (half, zt), (half, bb)]
        self.frame = Datum.frame(at=(-W / 2, 0 * mm, 0 * mm), normal="+x")
        self.body = Extrude(Sketch.polygon(points=[(u * mm, v * mm) for u, v in pts]).on(self.frame), W)
        self.bolts = Holes(clearance(M8), at=[(-self.pitch / 2, 0 * mm), (self.pitch / 2, 0 * mm)]).through(self.body.side[3])
        # two wood screws from the outer face, square to it, into the stretcher's end at the dado floor
        z_hit = self.stretcher_z / mm + SCREW_LIFT + (t - self.dado / mm) * s
        v = (z_hit - zt / 2) / c
        at = [(-self.screw_x, v * mm), (self.screw_x, v * mm)]
        self.screws = Holes(clearance(WS5), at=at).through(self.body.side[1])
        self.port("foot", self.body.side[0], load="up")  # the floor holds it up
        self.port("beam", self.body.side[3], load="down")  # the beam hangs on it, along the face, by the bolts
        self.port("tip", self.body.side[2])  # the level top, for the saw's clearance


class Stretcher(Part):
    material = "pine"
    z: Length = 250 * mm  # its middle above the floor
    splay: Angle = 14 * deg
    beam_bottom: Length = 611 * mm
    depth: Length = 12 * mm  # how far each end reaches into the leg, square to its face
    screw_x: Length = 22 * mm

    def build(self):
        a, c = tan(rad(self.splay)), cos(rad(self.splay))
        y0 = T / mm / 2 + (self.beam_bottom / mm) * a

        def end(z):
            return y0 - z * a + (self.depth / mm) / c  # the end square to the leg's face, depth into it

        z0, z1 = self.z / mm - T / mm / 2, self.z / mm + T / mm / 2
        pts = [(-end(z0), z0), (end(z0), z0), (end(z1), z1), (-end(z1), z1)]
        self.frame = Datum.frame(at=(-W / 2, 0 * mm, 0 * mm), normal="+x")
        self.body = Extrude(Sketch.polygon(points=[(u * mm, v * mm) for u, v in pts]).on(self.frame), W)
        pilot = WS5.d * 0.6  # a pilot hole for a softwood screw: about 0.6 of its diameter
        at = [(-self.screw_x, SCREW_LIFT / c * mm), (self.screw_x, SCREW_LIFT / c * mm)]
        self.pilots_p = Holes(pilot, 45 * mm, at=at).through(self.body.side[1])
        self.pilots_n = Holes(pilot, 45 * mm, at=at).through(self.body.side[3])


class Horse(Assembly):
    height: Length = 700 * mm
    beam_length: Length = 1000 * mm
    splay: Angle = 14 * deg
    stretcher_z: Length = 250 * mm
    leg_drop: Length = 35 * mm  # the legs stop this far below the beam's top, out of a blade's way
    dado: Length = 12 * mm  # the stretcher's housing in each leg, square to the leg's face

    def build(self):
        bb = self.height - W
        xe = self.beam_length / 2 - 40 * mm - W / 2  # a leg pair's middle: 40mm of beam beyond the leg
        self.beam = Beam(length=self.beam_length, bolt_x=xe, bolt_z=(W - self.leg_drop) / 2).at(0 * mm, 0 * mm, bb)
        legs = dict(top=self.height - self.leg_drop, beam_bottom=bb, splay=self.splay, stretcher_z=self.stretcher_z,
                    dado=self.dado)
        for e, sx in (("e", 1), ("w", -1)):
            for s, turn in (("p", 0 * deg), ("n", 180 * deg)):
                setattr(self, f"leg_{e}{s}", Leg(**legs).at(sx * xe, 0 * mm, 0 * mm, turn=turn))
            st = Stretcher(z=self.stretcher_z, splay=self.splay, beam_bottom=bb, depth=self.dado)
            setattr(self, f"stretcher_{e}", st.at(sx * xe, 0 * mm, 0 * mm))
            for s in ("p", "n"):
                leg, st = getattr(self, f"leg_{e}{s}"), getattr(self, f"stretcher_{e}")
                # the stretcher's end housed in a dado across the leg's inner face (the kit's dado reads a tilted
                # leg's thickness wrongly, so the joint is written out: meeting + Cut)
                setattr(self, f"housing_{e}{s}", meeting(leg, st))
                setattr(self, f"dado_{e}{s}", Cut(leg, by=getattr(self, f"housing_{e}{s}")))
                # the leg's plumb face lies flat on the beam's side: glued and bolted, nothing cut
                setattr(self, f"lap_{e}{s}", meeting(self.beam, leg))
        self.port("top", self.beam.top, load="down")
        self.port("side_a", self.beam.side_a)
        self.port("side_b", self.beam.side_b)

    def checks(self):
        parts = [self.beam, self.leg_ep, self.leg_en, self.leg_wp, self.leg_wn, self.stretcher_e, self.stretcher_w]
        for i, a in enumerate(parts):
            for b in parts[i + 1:]:
                yield no_interference(a, b)
        yield gap(self.leg_ep.foot, self.leg_en.foot, at_least=self.height / 3)  # feet a third of the height apart
        for leg in (self.leg_ep, self.leg_en, self.leg_wp, self.leg_wn):
            yield gap(self.beam.top, leg.tip, at_least=25 * mm, at_most=50 * mm)  # a blade through the sheet misses the legs
        t, w = T / mm, W / mm
        span = (self.beam_length - 2 * (40 * mm + W / 2)) / mm  # between the leg pairs' middles
        sag = LOAD * span ** 3 / (48 * E_PINE * t * w ** 3 / 12)  # mid-span, simply supported
        yield check(f"the beam, 38 x 89 on edge, sags under 150kg at mid-span by less than span/300 "
                    f"(C16, E 8GPa; typical): {sag:.1f}mm of {span / 300:.1f}mm", sag <= span / 300)
        hole = clearance(M8) / mm
        band = (W - self.leg_drop) / mm  # the leg's plumb face on the beam, from the beam's underside to the leg's top
        near = min(band / 2, w / 2 - BOLT_PITCH / 2)  # the bolt to the beam's underside, the leg's top, its side edge
        yield check(f"each bolt is 2 hole diameters ({2 * hole:.0f}mm) or more from the beam's underside, the leg's "
                    f"top and the leg's side edge (typical): nearest {near:.1f}mm", near >= 2 * hole)
        yield check("each stretcher is housed a third of the leg's thickness or less (typical dado depth)",
                    self.dado <= T / 3)


class SawhorsePair(Assembly):
    height: Length = 700 * mm
    beam_length: Length = 1000 * mm
    splay: Angle = 14 * deg
    spacing: Length = 1000 * mm  # between the two horses' middles
    leg_drop: Length = 35 * mm
    stretcher_z: Length = 250 * mm
    dado: Length = 12 * mm

    def build(self):
        kw = dict(height=self.height, beam_length=self.beam_length, splay=self.splay, leg_drop=self.leg_drop,
                  stretcher_z=self.stretcher_z, dado=self.dado)
        self.a = Horse(**kw).at(0 * mm, -self.spacing / 2, 0 * mm)
        self.b = Horse(**kw).at(0 * mm, self.spacing / 2, 0 * mm)

    def checks(self):
        yield gap(self.a.side_a, self.b.side_b, at_least=300 * mm, at_most=1000 * mm)


__main_part__ = SawhorsePair
