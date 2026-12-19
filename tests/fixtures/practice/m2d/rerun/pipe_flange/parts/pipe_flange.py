"""A DN25 PN16 pipe flange, EN 1092-1 type 11 (weld neck) with a type B1 raised
face, turned from steel bar, the bolt holes drilled after.

Intake (each marked given, from the task, or assumed, by the designer):
- purpose: join a DN25 steel pipe to a mating DN25 flange in a pipe run
  (given: "pipe flange, DN25"); PN16 (assumed: the common water and air rating);
- what it carries: line pressure up to 16 bar (assumed), clamped by four bolts
  through a gasket on the raised face; the bolts' load is along their axes;
- plain or fancy: plain, the standard's flange, turned (given: cnc, steel);
- constraints: process cnc, material steel (given); a lathe for the profile
  and a drill or mill for the four holes (assumed); pipe 33.7mm outside diameter
  (EN 10220 series 1), 3.2mm wall (assumed: typical for DN25).

The standard (working-to-a-standard): EN 1092-1, DN25 PN16, type 11 (weld
neck), raised face type B1. Each value is a named constant below with its
source on its line; D, K, the holes, C and the raised face come from the skill's
table (`resources/numbers.md`, "from the standard; C typical"). The hub's
sizes and the pipe's wall are not in that table: they are marked typical, from
a maker's drawing as I remember it, and are the numbers to check against EN 1092-1
before manufacture.

Type: weld neck. Its hub is long and tapers down to the pipe's outside diameter
(33.7mm) at the weld end, which is bevelled for the butt weld (37.5deg, a 1.6mm
root face), and it is bored to the pipe's inside diameter (33.7 - 2 x 3.2 =
27.3mm), so the pipe and the flange make one bore. A slip-on would have a short
straight hub bored to the pipe's outside diameter plus a clearance: not this.

Options considered:
1. a weld-neck flange, turned from Ø120 bar (chosen): the pressure rating wants
   it (the taper carries the pipe's stress into the disc), and the user did not
   say low-pressure water only;
2. a slip-on flange: a plain disc with a short straight hub, cheaper to turn and
   to fit, but welded inside and out and weaker under pressure and cycling;
3. a blind flange: no bore, which is not a pipe joint.
Options 1 and 2 are both plausible, so both are modelled and compared (`aicad compare
parts/pipe_flange.py parts/pipe_flange_slip_on.py --root <project>`): the weld neck is
115 x 115 x 48mm and 1519g, the slip-on 115 x 115 x 32mm and 1350g, 168g (11%) lighter and
16mm shorter, each with the same disc, bolt circle and raised face; the weld neck costs a
tapered hub (a second lathe setup and three chamfers) and buys a butt weld whose bore
is the pipe's, which is why it is chosen for a pressure joint.

Machining (machining-parts):
- stock: Ø120 x 52mm steel bar (the disc is 115mm: 2.5mm a side to turn off; the
  flange is 48mm long: 4mm of facing and parting); `checks()` keeps the part in it;
- setup 1 (lathe): the bar held in a three-jaw chuck by its outside diameter, 25mm
  in; face the raised face, bore to 27.3mm, turn the raised face's step and the
  rim, chamfer. Datum: the sealing (raised) face, z = 48mm in the model;
- setup 2 (lathe): turned round and held by the 115mm rim, soft jaws, on the
  raised-face side's rim; face the back of the disc, turn the taper and the neck and the
  weld end's bevel. The datum for every length is the sealing face;
- setup 3 (drill or mill): the flange held on its rim by a vice or screwed to a fixture on
  its raised face, the four 14mm holes drilled through from the face's side, on the
  bolt circle. Each setup's clamped faces are not a face cut in that setup;
- inside corners: it is a turned part, so no pocket corners; the hub's root has a
  6mm fillet (the standard's neck radius, typical);
- walls: the thinnest is the weld end's 1.6mm root face, over the 0.8mm minimum;
- holes: four 14mm, EN 1092-1's hole for an M12 bolt, a whole-mm drill, 18mm
  deep (1.3 diameters, under 4); no thread, no counterbore: the hex heads bear on the
  machined back face, 28mm in from the face;
- edges: the rim, the bore's mouth and the hole mouths are chamfered 0.5mm;
- tolerances: no fit. The bore's size is the pipe's, to the shop's default
  (about +-0.1mm); nothing here is a pressed or slid fit.

Bill of materials (not modelled): 4 x M12 bolts (hex, 8.8) with nuts and washers, one
spiral-wound or fibre gasket for a PN16 raised face (about 2mm); the pipe, welded on."""
from math import radians, tan

from aicad import Bolt, Chamfer, Datum, Holes, Length, Part, Revolve, Sketch, check, clearance, deg, min_wall, mm, polar

# EN 1092-1, DN25 PN16 (the skill's table, "from the standard; C typical": verify before manufacture)
DN25_D = 115 * mm  # the flange's outside diameter D
DN25_K = 85 * mm  # the bolt circle K
DN25_N = 4  # the number of bolt holes n
DN25_HOLE = 14 * mm  # each hole's diameter d (an M12 bolt)
DN25_C = 18 * mm  # the flange's thickness C, type 11 (typical)
DN25_RF_D = 68 * mm  # the raised face's diameter d1
DN25_RF_H = 2 * mm  # the raised face's height f1
# EN 10220 / ISO 4200 series 1 (the skill's table), the pipe's wall typical
# the flange's M12 bolt (EN 1092-1's hole for it is 14mm: the 'normal' clearance below)
M12 = Bolt(name="M12", d=12 * mm, head_d=18 * mm, head_h=7.5 * mm, nut_af=18 * mm, nut_h=10.8 * mm,
           clearances={"close": 13 * mm, "normal": 14 * mm, "loose": 15 * mm})
PIPE_OD = 33.7 * mm  # DN25's outside diameter
PIPE_WALL = 3.2 * mm  # typical for DN25 (not in the skill's table: the bore is the pipe's inside diameter)
# the weld neck's hub: typical, from a maker's drawing; not in the skill's table, to be checked
HUB_BASE = 52 * mm  # the hub's diameter where it meets the disc (typical)
HUB_H = 28 * mm  # the hub, weld end to the disc's back face (typical)
HUB_ROOT_R = 6 * mm  # the fillet where the hub meets the disc (typical)
NECK = 5 * mm  # a short straight neck at the weld end before the taper (typical)
BEVEL_DEG = 37.5  # a butt-weld preparation's angle from the end face, in degrees (EN ISO 9692-1)
ROOT_FACE = 1.6 * mm  # the weld end's root face (typical, the standard's 1.6mm)
EDGE = 0.5 * mm  # the outside edges' chamfer: broken edges (0.2 to 0.5mm, typical)
BAR_D = 120 * mm  # the stock: round bar
BAR_L = 52 * mm


class PipeFlange(Part):
    raised: Length = DN25_RF_H

    def build(self):
        bore = (PIPE_OD - 2 * PIPE_WALL) / 2  # the weld neck is bored to the pipe's inside diameter
        weld = PIPE_OD / 2
        z_bevel = (weld - bore - ROOT_FACE) * tan(radians(BEVEL_DEG))  # the bevel's rise, from the end face
        z_disc = HUB_H  # the disc's back face
        z_face = z_disc + DN25_C  # the flange's face, inside the raised face
        z_top = z_face + self.raised  # the sealing face
        self.axis = Datum.axial("+z")
        # one half-section (u: the radius, v: up): the weld end at z=0, the hub, the disc, the raised face on top
        section = (Sketch.path(start=(bore, 0 * mm))
                   .line_to((bore + ROOT_FACE, 0 * mm), key="root_face")
                   .line_to((weld, z_bevel), key="bevel")
                   .line_to((weld, NECK), key="neck")
                   .line_to((HUB_BASE / 2, z_disc), key="taper").fillet(HUB_ROOT_R)
                   .line_to((DN25_D / 2, z_disc), key="back")
                   .line_to((DN25_D / 2, z_face), key="rim")
                   .line_to((DN25_RF_D / 2, z_face), key="face")
                   .line_to((DN25_RF_D / 2, z_top), key="raised_edge")
                   .line_to((bore, z_top), key="seal")
                   .close(key="bore"))
        self.body = Revolve(section.on(self.axis), axis="v")
        self.rim_edges = Chamfer(EDGE, edges_of=self.body.side["rim"])
        self.bore_mouth = Chamfer(EDGE, edges_between=(self.body.side["seal"], self.body.side["bore"]))
        # four holes straddling the centre lines, drilled after turning, through from the face
        self.bolts = Holes(clearance(M12), at=polar(DN25_N, DN25_K / 2, start=180 * deg / DN25_N)).through(
            self.body.side["face"])
        self.hole_mouths = Chamfer(0.5 * mm, edges_between=(self.body.side["face"], self.bolts.wall))
        self.port("seal_face", self.body.side["seal"], load="down")  # the mating flange and gasket clamp onto it
        self.port("fixings", self.bolts, hardware=M12)

    def checks(self):
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("the part is cut from the stock: Ø120 x 52mm bar (the disc and the length inside it)",
                    DN25_D <= BAR_D and DN25_C + HUB_H + self.raised <= BAR_L)
        yield check("the bolt holes' edge clears the raised face and the rim: the circle is between "
                    "the face's radius and the rim, a hole's width either side",
                    DN25_RF_D / 2 < DN25_K / 2 - DN25_HOLE / 2 and DN25_K / 2 + DN25_HOLE / 2 < DN25_D / 2)
        yield check("the bolt holes are the standard's 14mm, nothing added on the drilled hole (clearance 0mm)",
                    clearance(M12) == DN25_HOLE)
        yield check("the bolt count is a multiple of 4 (straddling the centre lines, typical for a flange)",
                    DN25_N % 4 == 0)
        yield check("hole depth at most 4 diameters (typical: 18mm through, 14mm hole)",
                    DN25_C <= 4 * DN25_HOLE)
        yield check("the weld end's wall is the pipe's (3.2mm) and the root face is at least 0.8mm",
                    PIPE_WALL >= 0.8 * mm and ROOT_FACE >= 0.8 * mm)
        yield check("the hub tapers outward from the pipe's outside diameter to the disc: its base is wider",
                    HUB_BASE > PIPE_OD)
        yield check("the hub's taper is no steeper than 1:2 on the radius (typical weld-neck taper)",
                    (HUB_BASE - PIPE_OD) / 2 / (HUB_H - NECK) <= 0.5)
        yield check("the raised face sits inside the bolt circle (d1 less than K less the hole)",
                    DN25_RF_D < DN25_K - DN25_HOLE)


__main_part__ = PipeFlange
