"""A folding camp chair: four welded steel tube frames pinned into a four-bar that folds flat, with a canvas seat and
back: aicad's linkage example.

Intake:
- Purpose: a folding chair for camping and the garden, for one adult (assumed: the user asked for "a folding camp
  chair" that tests "linkages that change shape": a four-bar that folds is the common one).
- Size: a 440mm seat height at its rear, 400mm deep and 450mm wide between the rails, the back 860mm off the floor;
  it folds to under 180mm thick across its frame (assumed; `mech.folds_ok` measures 174mm: the front frame's 28deg bend
  at the seat sets it, the folded bundle following the bend).
- Load: a 100kg sitter with margin, at EN 12520:2015's static loads for a chair whose back leans 70deg or more:
  1300N on the seat, the same with 450N on the back 100mm below its top, and 1300N on the seat's centre line 100mm
  in from its front edge (SGS's EN 12520 reports; EN 1728's methods, stops behind the rear legs). EN 581-2:2015's
  camping class asks less (1100N on the seat and on its front edge, no back test; CATAS's table). Read 2026-10-28:
  the front edge was 600N, 60mm in, recalled; the docstring had named EN 581-2's camping class 1300N. Each load
  bears through EN 1728's pad on the canvas, which hangs between its rails (`mech.Sling`); a fourth case, aicad's own,
  moves the front edge load 125mm toward one rail.
- Process: every frame is straight-gauge steel tube cut from a stockist's inch sizes and welded (assumed: TIG, mild
  steel; an aluminium chair is riveted, which aicad does not model); the pivot tabs (5mm) and the stop pads (10mm)
  are steel plate, laser cut (`process = "cut"`) and welded onto their tubes (`weld.tab`); the pivots are M8 hex
  bolts with nuts, bought; the seat and back are polyester canvas panels sewn into sleeves round their tubes
  (`aicad.kits.sewn`, `process = "sewn"`): the seat's round its front and back rails, the back's round the back's
  two uprights (a director's chair's), each sleeve's inside 1mm clear of its tube.
- Tubes (OD x wall): the front frame's and rear legs' 1 x .083in, the seat rails 7/8 x .083in, the seat's front and
  back rails 7/8 x .120in, the struts and the other cross rails 3/4 x .049in. `mech.stands_ok` sized them: 7/8 x .049in,
  the first pick, yields at the front frame's bend under the seat load; then 1 x .065in legs and 7/8 x .065in rails,
  until stands read the canvas's pull (241MPa in the seat rails at `d` under the seat and back load, the canvas then
  hung between them) and the load off the middle (264MPa in the front frame at `a`, 234MPa in the rear legs). With
  the canvas sleeved round the seat's front and back rails, its pull bends them across between their ends instead:
  3/4 x .049in reads 560MPa under the front edge load, 7/8 x .120in 208MPa (no wider than the seat rails they are
  coped onto). The walls grew, not the ODs of the frames, so the layers stand where they did.

Options considered:
1. A four-bar ("director's" side fold): the front legs and back are one bent tube a side (the ground link), the rear
   legs pivot on it where they cross, the seat pivots on its back, and a strut joins the rear legs to the seat.
   Chosen: one fold turns every link, so one drive angle names every pose; it folds flat in its own plane, and it is
   the planar linkage `mech.Linkage` solves.
2. An X-frame camp chair (the "quad" chair): legs scissored in two planes, folding sideways as well as front to back.
   Its links move in more than one plane, which `Linkage` does not solve (a spatial linkage: a later step).
3. A sling chair on two U-frames with a single pivot each side: one pin, so nothing to solve; it tests less.

The linkage (the side view, mm, x forward and z up, the open chair): the front frame (ground) runs from its front foot
up through the crossing pin `a` to a bend at the seat's back, then up to the top of the back; the rear legs run from
their foot up through `a` to the stop under the seat's front; the seat turns on `b`, a tab in front of the back; the
strut joins `c` (a tab on the rear legs, above `a`) to `d` on the seat rail. The strut's pins are synthesised in the
model (`mech.Linkage.synthesise`, at import: `STRUT`): as the rear legs turn 86.6deg on `a` to lie along the front
legs, the seat must turn on `b` to lie along the back. `d` is searched along the seat rail's axis and `c` along a
line 30mm off the rear legs' axis (the tab), `d` kept 50mm off the back and 30mm off the front and rear legs all the
way (its bolt passes their layers); the best keeps the strut's transmission angle at 34.6deg or more (the hand
script it replaces reached 30.5deg). Folded, the rear legs snap into a spring clip on each front leg (a bought tube
clip whose mouth is 88% of the tube: `FoldClip`), which holds it shut; open, the rear legs' tops bear under pads on
the seat rails, which hold it open under a sitter. Both are `mech.Catch`es.

Layers (y, centre outward, each side): the seat at 225, the front frame at 251.8, the rear legs at 280.2 (a 3mm gap
between each, an ISO 7089 washer in it), the struts outside at 305.4. Each pin is a `Pivot` a side (`aicad.parts`):
an ISO 4014 M8 bolt (its plain shank through the layers that turn on it), ISO 7089 washers under its head, in the
gaps and under the nut, and an ISO 7040 nyloc, the head inside but for `b`'s (its thread past the nut would reach into
the rear legs' layer, which sweeps past it);`b`, `c` and `d` span air between their layers inside a spacer sleeve
(12 x 1.5 tube) with a washer at each end. Washers are packed under each nut (two on `a`, three on `b` and `c`) so
the bolt's thread starts between its last layer and its nut: a stock length (5mm steps) then has its thread clear of
the layers that turn on it and under the nut. Each bolt's length is the stock one its grip takes (`grips`).

What aicad checks: the fold (every pair of links, and the pivots' hardware, kept apart over the whole range,
`mech.turns_ok`); each pivot bolt's grip against its length (`grips`); the open stop and the fold clip each seat at
their end of the fold, sweep clear over the rest of it and hold their way (`mech.catches_ok`); its folded thickness
(`mech.folds_ok`); the strut's transmission angle (`mech.transmission_ok`);
the open chair standing under four load cases with its own weight, held by its pins, the stop where the rear legs'
tops bear under the seat and the floor, each side on its own (`mech.stands_ok`: the stop pushes, both feet stay down,
the feet's grip, each frame's tubes in bending, the back canvas's pull bending the front legs out of their plane,
the cross rails, the seat's front and back under the seat canvas's pull, buckling, and each bolt in shear, in
bearing and tear-out on the tubes' walls and their shear beside it, and in bearing on the pivot tabs and as pin
plates, each tab read along its pin's force: EN 1993-1-8 Tables 3.3, 3.4 and 3.9; the tabs at `b`, their eyes Ø24
(the seat's 24mm wide, the front frame's 20mm), leave a = 7.8mm ahead of the 8.4mm hole against Table 3.9's 7.11mm
at pin b's 3.77kN, 0.911); the welds, the tabs' and pads' among them (`weld.checks`); the bolts in their holes.
What it does not: fatigue and the bolts' bending across the layers (Table 3.10's pin bending)."""
import math

from aicad import (
    Angle,
    Assembly,
    Box,
    Cut,
    Cylinder,
    Extrude,
    Length,
    N,
    Part,
    SignedLength, Sketch,
    Tool,
    check,
    deg,
    kg,
    mass,
    mm,
    no_interference,
)
from aicad.kits import mech, sewn, weld
from aicad.parts import Pivot, grips_ok

# steel tube (OD, wall), mm: a stockist's inch sizes
RAIL = (19.05, 1.245)  # 3/4 x .049: the struts and the cross rails
LEG = (25.4, 2.108)  # 1 x .083: the front frame and the rear legs (sized by `stands`: 7/8 x .049 yields; 1 x .065
# yields at `a` under the front edge load off the middle, 264MPa in the front frame and 234MPa in the rear legs)
SIDE = (22.225, 2.108)  # 7/8 x .083: the seat rails (.049, then .065, yield at `d` under the seat and back load,
# .065 once `stands` read the seat canvas's pull: 241MPa against 227MPa)
CROSS = (22.225, 3.048)  # 7/8 x .120: the seat's front and back rails, the canvas sleeved round them (3/4 x .049
# bends to 560MPa under the front edge load once `stands` read the canvas's pull across them, .083 to 266MPa, .095 to
# 242MPa; no wider than the seat rails they are coped onto)
PLATE = 5.0  # the pivot tabs
PAD = 10.0  # the stop pads' plate
SLEEVE_GAP = 1.0  # a canvas sleeve's inside clear of its tube
BEND = 60.0  # the front frame's bend, centreline radius (a bender's die, 2.7 x OD)
TAB_START = LEG[0] / 2 - LEG[1] / 2  # a tab's foot from a leg's axis, mid-wall
HOLE = 8.4  # an M8 bolt's clearance hole (ISO 273, medium)
BOLT = 8.0
MOUTH = 0.88  # the fold clip's mouth, a share of the tube's diameter: the snap
FOLDED = 180.0  # mm: the folded chair's thickness across its frame, at most (it measures 174)
CLIP_AT = 150.0  # mm: the fold clips' middles, from `a` down the front legs

# the layers, each side of the middle (world y), mm
GAP_Y = 3.0  # between layers: a washer's room
YS = 225.0
YF = YS + SIDE[0] / 2 + GAP_Y + LEG[0] / 2
YR = YF + LEG[0] + GAP_Y
YK = YR + LEG[0] / 2 + GAP_Y + RAIL[0] / 2


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def _along(a, b, t):
    """The point `t` of the way from `a` to `b`."""
    return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))


def _unit(v):
    n = math.hypot(*v)
    return (v[0] / n, v[1] / n)


def _at_z(a, b, z):
    """The point on line `a`-`b` at height `z`."""
    return _along(a, b, (z - a[1]) / (b[1] - a[1]))


def _floor_end(foot, top, r):
    """Where a leg along `foot`-`top` (its line meeting the floor at `foot`) ends, cut square, so its end's lowest
    edge stands on the floor: `(end, contact)`."""
    d = _unit(_sub(top, foot))
    end = _at_z(foot, top, r * abs(d[0]))
    side = (d[1], -d[0]) if d[0] > 0 else (-d[1], d[0])  # square to the leg, downward
    return end, (end[0] + r * side[0], 0.0)


def _cross(p1, p2, p3, p4):
    """Where line p1-p2 meets line p3-p4."""
    d1, d2 = _sub(p2, p1), _sub(p4, p3)
    den = d1[0] * d2[1] - d1[1] * d2[0]
    t = ((p3[0] - p1[0]) * d2[1] - (p3[1] - p1[1]) * d2[0]) / den
    return _along(p1, p2, t)


# the side view, the open chair (x forward, z up), mm
F_FLOOR, F_BEND, F_TOP = (430.0, 0.0), (90.0, 430.0), (10.0, 860.0)  # the front frame's line: floor, bend, top
R_FLOOR, R_TOP = (-40.0, 0.0), (420.0, 410.0)  # the rear legs' line
S_BACK, S_FRONT = (70.0, 440.0), (470.0, 452.0)  # the seat rails' ends
UP = _unit(_sub(F_TOP, F_BEND))  # up the back
FWD = (UP[1], -UP[0])  # square to it, forward
A = _cross(F_FLOOR, F_BEND, R_FLOOR, R_TOP)  # the rear legs cross the front legs
B = (F_BEND[0] + 25 * UP[0] + 34 * FWD[0], F_BEND[1] + 25 * UP[1] + 34 * FWD[1])  # the seat's pivot, on a tab
FOLD = math.degrees(math.atan2(F_BEND[1] - F_FLOOR[1], F_BEND[0] - F_FLOOR[0])
                    - math.atan2(R_TOP[1] - R_FLOOR[1], R_TOP[0] - R_FLOOR[0]))  # the rear legs along the front's
SEAT_FOLD = math.degrees(math.atan2(F_TOP[1] - F_BEND[1], F_TOP[0] - F_BEND[0])
                         - math.atan2(S_FRONT[1] - S_BACK[1], S_FRONT[0] - S_BACK[0]))  # the seat along the back
F_END, F_FOOT = _floor_end(F_FLOOR, F_BEND, LEG[0] / 2)
R_END, R_FOOT = _floor_end(R_FLOOR, R_TOP, LEG[0] / 2)
R_UP = _unit(_sub(R_TOP, R_FLOOR))
R_OUT = (R_UP[1], -R_UP[0])  # square to the rear legs, below them (the side the strut's tab hangs)
R_STOP = (R_TOP[0] - LEG[0] / 2 * R_UP[1], R_TOP[1] + LEG[0] / 2 * R_UP[0])  # the rear legs' top edge: the stop
F_STRETCH = _at_z(F_FLOOR, F_BEND, 90.0)  # the front legs' stretcher
R_STRETCH = (R_END[0] + 30 * R_UP[0], R_END[1] + 30 * R_UP[1])  # the rear legs', by the feet: clear of the front's
BACK_RAIL = (F_TOP[0] - 30 * UP[0], F_TOP[1] - 30 * UP[1])
SEAT_TOP = (280.0, 458.0)  # the seat's middle, on the canvas's top
# the load cases' pads and canvases (`mech.Sling`): EN 1728:2012 5.5's small seat loading pad is Ø200mm and 5.6's back
# loading pad 200mm high by 250mm wide (read 2026-10-28, iteh's sample of SIST EN 1728:2012); its seat loading pad's
# outline is Figure 3's, not in that sample: taken as Ø360mm, from memory, unread
SEAT_PAD, EDGE_PAD, BACK_PAD = 360.0, 200.0, (200.0, 250.0)
# how far each canvas sags under its load (typical, from memory: a camp chair's sling seat sits about an eighth of its
# span below its rails under a sitter, 46mm of the seat's 370mm between its back and front rails; a back canvas is
# strung tauter, about 40mm across its 504mm). Less sag is more pull (H = M0 / sag), so these are what the rails are
# checked for, not fitted to pass
SEAT_SAG, BACK_SAG = 46.0, 40.0


def _rail_z(x):
    """The seat rails' axis's height at `x`."""
    return S_BACK[1] + (x - S_BACK[0]) * (S_FRONT[1] - S_BACK[1]) / (S_FRONT[0] - S_BACK[0])


def _off_rear(along, out):
    """A point `along` the rear legs' axis from `a` and `out` from it, toward the front foot."""
    return (A[0] + along * R_UP[0] + out * R_OUT[0], A[1] + along * R_UP[1] + out * R_OUT[1])


# the strut's pins, synthesised (a two-position function generation): as the rear legs turn FOLD on `a`, the seat
# must turn SEAT_FOLD on `b`, to lie along the back. `d` on the seat rail's axis, `c` on its tab 30mm off the rear
# legs' axis; `d`'s bolt passes the front frame's and rear legs' layers, so it keeps 50mm off the back and 30mm off
# the front and rear legs (their tubes and its sleeve, with room) all the way.
TAB_OUT = 30.0  # mm: the strut's tab, from the rear legs' axis to `c` (a longer tab moves better, but bends more)
STRUT = mech.Linkage.synthesise(
    turns=[(0 * deg, 0 * deg), (FOLD * deg, SEAT_FOLD * deg)], input=A, output=B,
    pin=mech.Along((110.0, _rail_z(110.0)), (330.0, _rail_z(330.0))),
    centre=mech.Along(_off_rear(40, TAB_OUT), _off_rear(170, TAB_OUT)),
    avoid=[mech.Avoid("ground", F_BEND, F_TOP, 50 * mm, of="b1"),
           mech.Avoid("ground", F_FLOOR, F_BEND, 30 * mm, of="b1"),
           mech.Avoid("input", R_FLOOR, R_TOP, 30 * mm, of="b1")])
C, D = STRUT.best.a1, STRUT.best.b1  # the strut on the rear legs' tab, and on the seat rail


def P(p, y=0.0):
    """A side-view point `p` (x, z) at world `y`, in a link's own axes: its x and y the side view's, its +z the world's
    -y (every link is built open, in the plane `Linkage(normal="-y")` turns it in)."""
    return (p[0] * mm, p[1] * mm, -y * mm)


class Tab(Part):
    """A 5mm steel pivot tab, laser cut, in its link's plane at `z` (its own z the link's): a bar `width` wide from
    `x0, y0` (on its tube's axis) to the pin at `x1, y1`, round there (its eye `eye_d` across, the bar's width if 0),
    its foot fitted to the tube by `weld.tab` (a profile: the tube's outside seen square to the plate, so a laser cuts
    it) and its pin's hole by the pin's room.
    Welded down both sides to the tube's side."""

    process = "cut"
    x0: Length = 0 * mm
    y0: Length = 0 * mm
    x1: SignedLength = 30 * mm
    y1: Length = 0 * mm
    z: Length = 0 * mm
    width: Length = 24 * mm
    eye_d: Length = 0 * mm  # 0: the bar's width
    start: SignedLength = 10.5 * mm  # from the tube's axis: inside its wall, so the cut leaves it on the tube's round
    # (10.5 for a 7/8 x .083 tube's wall, 9.0 to 11.1; TAB_START for the legs')

    def build(self):
        dx, dy = (self.x1 - self.x0).value, (self.y1 - self.y0).value
        length = math.hypot(dx, dy)
        ux, uy = dx / length, dy / length
        s = self.start.value
        mid = (length + s) / 2
        z0 = self.z - PLATE / 2 * mm
        self.bar = Box((length - s) * mm, self.width, PLATE * mm).at(
            self.x0 + mid * ux * mm, self.y0 + mid * uy * mm, z0, turn=math.degrees(math.atan2(uy, ux)) * deg)
        eye = self.eye_d if self.eye_d.value > 0 else self.width
        self.eye = Cylinder(eye / 2, PLATE * mm).at(self.x1, self.y1, z0)


class PinRoom(Tool):
    """An M8 bolt's clearance hole, Ø8.4, along its link's own z from `z0` to `z1` at `(x, y)`: cut through each tube
    and tab the pin passes (`Cut(tube, by=room)`). A drill's room, not a bought cutter (`bought = False`)."""

    bought = False

    x: Length = 0 * mm
    y: Length = 0 * mm
    z0: Length = -10 * mm
    z1: SignedLength = 10 * mm

    def build(self):
        self.body = Cylinder(HOLE / 2 * mm, self.z1 - self.z0).at(self.x, self.y, self.z0)


class StopPad(Part):
    """A 10mm steel plate welded under a seat rail, square across it (its own x, the plate's normal, along the rail
    at `turn`), laser cut: the rear legs' tops bear on its flat underside when the chair is open (the stop that holds
    it open under a sitter). From the rail's layer out across the front frame's to the rear legs'; its top, just
    inside the rail's wall, notched to the rail's round by `weld.tab` (a profile, square through the plate)."""

    process = "cut"
    x: Length = 0 * mm
    top: Length = 0 * mm  # its top, just inside the rail's wall, at `x` (parallel to the rail)
    bottom: Length = 0 * mm  # its underside at `x`
    z0: Length = 0 * mm
    z1: Length = 0 * mm
    turn: Angle = 0 * deg

    def build(self):
        h = self.top - self.bottom
        self.plate = Box(PAD * mm, h, self.z1 - self.z0).at(self.x, (self.top + self.bottom) / 2, self.z0,
                                                             turn=self.turn)


class FoldClip(Part):
    """A spring steel tube clip for 1in tube, bought, riveted to the front leg: it holds the folded chair shut, the
    rear leg snapping into it as the fold ends. Modelled in its own frame: its z along the legs, its x square to them
    in the fold's plane (the side the rear leg comes from is -x), its y across the layers (+y toward the front leg).
    A ring 1.5mm thick round the rear leg (0.2mm clear), its jaws cut square where its mouth is `MOUTH` of the tube's
    diameter (the snap: the leg pushes them apart going in), and a web from its back across the layers to the front
    leg (0.2mm off it: the rivet is not modelled)."""

    process = "none"
    material = "steel"
    width: Length = 20 * mm  # along the leg (a size of the bought clip, not a length cut from stock)
    toward = 1  # the web's side: +y (the left clip's front leg), -1 for the right's

    def build(self):
        ri, ro = LEG[0] / 2 + 0.2, LEG[0] / 2 + 1.7
        xm = -math.sqrt(ri ** 2 - (MOUTH * LEG[0] / 2) ** 2)  # the jaws' ends
        yo, yi = math.sqrt(ro ** 2 - xm ** 2), math.sqrt(ri ** 2 - xm ** 2)
        ring = (Sketch.path(start=(xm * mm, yo * mm))
                .arc_to((xm * mm, -yo * mm), center=(0 * mm, 0 * mm), ccw=False)
                .line_to((xm * mm, -yi * mm))
                .arc_to((xm * mm, yi * mm), center=(0 * mm, 0 * mm), ccw=True)
                .close())
        self.ring = Extrude(ring, self.width)
        gap = YR - YF - LEG[0] / 2 - 0.2  # the web's reach across the layers to the front leg's side
        self.web = Extrude(Sketch.rect(1.5 * mm, gap * mm).at((ri + 0.75) * mm, self.toward * gap / 2 * mm),
                           self.width)


class FoldClipRight(FoldClip):
    """The right side's fold clip: its web toward -y."""

    toward = -1


def _room(at, y0, y1):
    """A `PinRoom` at side-view point `at` through world y from `y0` to `y1` (in a link's own z, -y)."""
    return PinRoom(x=at[0] * mm, y=at[1] * mm, z0=-y1 * mm, z1=-y0 * mm)


class FrontFrame(Assembly):
    """The front legs and back, one bent 1in tube a side, with the back's top rail, the front legs' stretcher, the
    seat's pivot tabs and the back canvas: the linkage's ground."""

    def build(self):
        od, wall = LEG[0] * mm, LEG[1] * mm
        for side, y in (("l", YF), ("r", -YF)):
            setattr(self, f"leg_{side}", weld.tube(P(F_END, y), P(F_TOP, y), via=[P(F_BEND, y)], bend=BEND * mm,
                                                   od=od, wall=wall))
        self.back_rail = weld.tube(P(BACK_RAIL, -YF), P(BACK_RAIL, YF), od=RAIL[0] * mm, wall=RAIL[1] * mm)
        self.stretcher = weld.tube(P(F_STRETCH, -YF), P(F_STRETCH, YF), od=RAIL[0] * mm, wall=RAIL[1] * mm)
        self.bl = weld.cope(self.back_rail, onto=self.leg_l, vent=True)
        self.br = weld.cope(self.back_rail, onto=self.leg_r)
        self.sl = weld.cope(self.stretcher, onto=self.leg_l, vent=True)
        self.sr = weld.cope(self.stretcher, onto=self.leg_r)
        foot = (F_BEND[0] + 25 * UP[0], F_BEND[1] + 25 * UP[1])  # the tab's foot, on the back's axis
        for side, y in (("l", YF), ("r", -YF)):
            # 20mm wide: its foot (15 to 35mm up the back) stays on the straight past the bend's tangent (14.8mm
            # up), so its fit is the straight tube's profile; its eye Ø24, as the seat's tab, leaves a = 12 - 4.2 =
            # 7.8mm ahead of the hole as EN 1993-1-8 Table 3.9's pin plate (the bar's 20mm left 5.8mm against 7.1mm
            # at 3.76kN, and e1 10mm against Table 3.3's 1.2 d0 = 10.1mm)
            tab = Tab(x0=foot[0] * mm, y0=foot[1] * mm, x1=B[0] * mm, y1=B[1] * mm, z=-y * mm, start=TAB_START * mm,
                      width=20 * mm, eye_d=24 * mm)
            setattr(self, f"tab_{side}", tab)
            setattr(self, f"fit_{side}", weld.tab(tab, onto=getattr(self, f"leg_{side}")))
        self.room_a = _room(A, -YF - 15, YF + 15)
        self.room_b = _room(B, -YF - 5, YF + 5)
        for side in ("l", "r"):
            setattr(self, f"hole_a_{side}", Cut(getattr(self, f"leg_{side}"), by=self.room_a))
            setattr(self, f"hole_b_{side}", Cut(getattr(self, f"tab_{side}"), by=self.room_b))
        # the fold clips, on the front legs below `a`, in the rear legs' layer: the rear legs snap into them folded
        down = _unit(_sub(F_FLOOR, A))
        mid = (A[0] + CLIP_AT * down[0], A[1] + CLIP_AT * down[1])
        for side, clip, y in (("l", FoldClip, YR), ("r", FoldClipRight, -YR)):
            at = (mid[0] - 10 * down[0], mid[1] - 10 * down[1])
            setattr(self, f"clip_{side}", clip().at(at[0] * mm, at[1] * mm, -y * mm, axis=(down[0], down[1], 0)))
        # the back canvas: from 70mm up the back (clear of the tabs) to 25mm under its top rail, sewn into a sleeve
        # round each upright, behind them (its own x from the right upright to the left, its own y back, its own z up
        # the back); its underside the uprights' radius and the gap behind their axes
        lo = (F_BEND[0] + 70 * UP[0], F_BEND[1] + 70 * UP[1])
        hi = (BACK_RAIL[0] - 25 * UP[0], BACK_RAIL[1] - 25 * UP[1])
        mid = _along(lo, hi, 0.5)
        ri = LEG[0] / 2 + SLEEVE_GAP
        self.back = sewn.panel(2 * YF * mm, math.dist(lo, hi) * mm).at(
            (mid[0] - ri * FWD[0]) * mm, (mid[1] - ri * FWD[1]) * mm, YF * mm, turn=90 * deg, axis=(UP[0], UP[1], 0))
        sewn.sleeve(self.back, round=self.leg_r)
        sewn.sleeve(self.back, round=self.leg_l)

    def checks(self):
        yield from weld.checks(self)


class RearLegs(Assembly):
    """The rear legs, a straight 1in tube a side, their stretcher by the feet and the struts' tabs above the
    crossing pin."""

    def build(self):
        od, wall = LEG[0] * mm, LEG[1] * mm
        for side, y in (("l", YR), ("r", -YR)):
            setattr(self, f"leg_{side}", weld.tube(P(R_END, y), P(R_TOP, y), od=od, wall=wall))
        self.stretcher = weld.tube(P(R_STRETCH, -YR), P(R_STRETCH, YR), od=RAIL[0] * mm, wall=RAIL[1] * mm)
        self.sl = weld.cope(self.stretcher, onto=self.leg_l, vent=True)
        self.sr = weld.cope(self.stretcher, onto=self.leg_r)
        # the tab's foot: C's foot on the legs' axis
        t = (C[0] - R_FLOOR[0]) * R_UP[0] + (C[1] - R_FLOOR[1]) * R_UP[1]
        foot = (R_FLOOR[0] + t * R_UP[0], R_FLOOR[1] + t * R_UP[1])
        for side, y in (("l", YR), ("r", -YR)):
            tab = Tab(x0=foot[0] * mm, y0=foot[1] * mm, x1=C[0] * mm, y1=C[1] * mm, z=-y * mm, start=TAB_START * mm)
            setattr(self, f"tab_{side}", tab)
            setattr(self, f"fit_{side}", weld.tab(tab, onto=getattr(self, f"leg_{side}")))
        self.room_a = _room(A, -YR - 15, YR + 15)
        self.room_c = _room(C, -YR - 5, YR + 5)
        for side in ("l", "r"):
            setattr(self, f"hole_a_{side}", Cut(getattr(self, f"leg_{side}"), by=self.room_a))
            setattr(self, f"hole_c_{side}", Cut(getattr(self, f"tab_{side}"), by=self.room_c))

    def checks(self):
        yield from weld.checks(self)


class Seat(Assembly):
    """The seat rails, a 7/8 x .083in tube a side, the front and back rails (7/8 x .120in), the pivot tabs at `b`, the
    stop pads under the rails' fronts and the seat canvas."""

    def build(self):
        od, wall = SIDE[0] * mm, SIDE[1] * mm
        for side, y in (("l", YS), ("r", -YS)):
            setattr(self, f"rail_{side}", weld.tube(P(S_BACK, y), P(S_FRONT, y), od=od, wall=wall))
        front, back = (455.0, _rail_z(455.0)), (85.0, _rail_z(85.0))
        self.front = weld.tube(P(front, -YS), P(front, YS), od=CROSS[0] * mm, wall=CROSS[1] * mm)
        self.back = weld.tube(P(back, -YS), P(back, YS), od=CROSS[0] * mm, wall=CROSS[1] * mm)
        self.fl = weld.cope(self.front, onto=self.rail_l, vent=True)
        self.fr = weld.cope(self.front, onto=self.rail_r)
        self.bl = weld.cope(self.back, onto=self.rail_l, vent=True)
        self.br = weld.cope(self.back, onto=self.rail_r)
        foot = (B[0], _rail_z(B[0]))  # the tab rises from the rail's axis to `b`
        r = SIDE[0] / 2
        slope = math.atan2(S_FRONT[1] - S_BACK[1], S_FRONT[0] - S_BACK[0])
        for side, y in (("l", YS), ("r", -YS)):
            # 24mm wide, its eye as the front frame's: `stands`' pins read it as EN 1993-1-8 Table 3.9's pin plate,
            # a = 12 -
            # 4.2 = 7.8mm ahead of the hole against F / (2 t f_y) + 2 d0 / 3 = 7.11mm at 3.78kN (16mm wide it left
            # 8mm round the hole, under Table 3.3's 10.08mm; 20.4mm, a = 6.0mm, fell short of Table 3.9). Its eye
            # dips 12mm below b, 19.3mm over the rail's axis, into the rail: `weld.tab`'s fit (the rail's outside seen
            # square to the plate, along the whole leg) cuts it, so it sits on the rail's top, none of it in the bore;
            # the eye turns about b with the seat, so it sweeps nothing new
            tab = Tab(x0=foot[0] * mm, y0=foot[1] * mm, x1=B[0] * mm, y1=B[1] * mm, z=-y * mm, width=24 * mm)
            setattr(self, f"tab_{side}", tab)
            setattr(self, f"fit_{side}", weld.tab(tab, onto=getattr(self, f"rail_{side}")))
            # the stop pad: its top inside the rail's wall (10mm under its axis, the wall 9.5 to 11.1), its underside
            # 0.2mm over the rear legs' top edge; from 6mm inside the rail's middle, so its notch takes the rail's
            # round across the whole chord it cuts (9.7mm) and the weld runs both sides of it
            sign = 1 if y > 0 else -1
            z0, z1 = sorted((-sign * (YS - 6), -sign * (YR + r + 1.5)))
            pad = StopPad(x=R_STOP[0] * mm, top=(_rail_z(R_STOP[0]) - 10) * mm, bottom=(R_STOP[1] + 0.2) * mm,
                          z0=z0 * mm, z1=z1 * mm, turn=math.degrees(slope) * deg)
            setattr(self, f"pad_{side}", pad)
            # its plate normal (the plate's x, turned by the slope) along the rail: a fit square across it, its round
            setattr(self, f"seat_{side}", weld.tab(pad, onto=getattr(self, f"rail_{side}"),
                                                   normal=(math.cos(slope), math.sin(slope), 0)))
        self.room_b = _room(B, -YS - 5, YS + 5)
        self.room_d = _room(D, -YS - 15, YS + 15)
        for side in ("l", "r"):
            setattr(self, f"hole_b_{side}", Cut(getattr(self, f"tab_{side}"), by=self.room_b))
            setattr(self, f"hole_d_{side}", Cut(getattr(self, f"rail_{side}"), by=self.room_d))
            # the lint reads the tab alone: its least edge, 8.3mm below the hole, is its foot's fishmouth, welded
            # to the rail; `stands`' pins read it along each load's force (e1, e2 12mm; Tables 3.3, 3.9)
            self.allow("hole-edge", on=getattr(self, f"hole_b_{side}"),
                       reason="the 8.3mm below the pin is the tab's welded foot on the rail, not a free edge; "
                              "stands' pins check the tab along the pin's force")
        # the seat canvas: over the back and front rails' tops, sewn into a sleeve round each, its underside the
        # rails' radius and the gap over their axes; 400mm wide, short of the bolts' heads inside the seat rails
        ri = CROSS[0] / 2 + SLEEVE_GAP
        self.canvas = sewn.panel(math.dist(back, front) * mm, 400 * mm).at(
            (back[0] - ri * math.sin(slope)) * mm, (back[1] + ri * math.cos(slope)) * mm, 0 * mm,
            turn=math.degrees(slope) * deg)
        sewn.sleeve(self.canvas, round=self.back)
        sewn.sleeve(self.canvas, round=self.front)

    def checks(self):
        yield from weld.checks(self)


class Struts(Assembly):
    """The struts, a straight 3/4in tube a side from the rear legs' tab `c` to the seat rail's `d`, 15mm past each
    pin."""

    def build(self):
        u = _unit(_sub(D, C))
        a = (C[0] - 15 * u[0], C[1] - 15 * u[1])
        b = (D[0] + 15 * u[0], D[1] + 15 * u[1])
        for side, y in (("l", YK), ("r", -YK)):
            setattr(self, f"strut_{side}", weld.tube(P(a, y), P(b, y), od=RAIL[0] * mm, wall=RAIL[1] * mm))
        self.room_c = _room(C, -YK - 12, YK + 12)
        self.room_d = _room(D, -YK - 12, YK + 12)
        for side in ("l", "r"):
            setattr(self, f"hole_c_{side}", Cut(getattr(self, f"strut_{side}"), by=self.room_c))
            setattr(self, f"hole_d_{side}", Cut(getattr(self, f"strut_{side}"), by=self.room_d))


# each pin's pivot, the left side's (+y): the layers it passes (their world y spans, head side first), the gaps a
# sleeve fills, the washers under its nut (packed so its thread starts between the last layer and the nut) and its
# bolt's length (ISO 4014 M8, the stock length its grip takes: `grips` checks it)
PIVOTS = {
    "a": ([(YF - LEG[0] / 2, YF + LEG[0] / 2), (YR - LEG[0] / 2, YR + LEG[0] / 2)], (), 2, 80),
    "b": ([(YS - PLATE / 2, YS + PLATE / 2), (YF - PLATE / 2, YF + PLATE / 2)], (1,), 3, 60),  # head out
    "c": ([(YR - PLATE / 2, YR + PLATE / 2), (YK - RAIL[0] / 2, YK + RAIL[0] / 2)], (1,), 3, 65),
    "d": ([(YS - SIDE[0] / 2, YS + SIDE[0] / 2), (YK - RAIL[0] / 2, YK + RAIL[0] / 2)], (1,), 1, 125),
}
# the pins put in from outside, the head out and the nut in: `b`'s thread past its nut would reach into the rear legs'
# layer, which sweeps past it as the chair folds
HEAD_OUT = {"b"}


def _pivot(name: str) -> Pivot:
    """Pin `name`'s pivot, its own z the world's y outward (the left side's; the right side's is the same, mirrored),
    or inward for a pin in `HEAD_OUT`."""
    layers, sleeves, nut_washers, length = PIVOTS[name]
    if name in HEAD_OUT:  # the layers in its own z (the world's -y), the outside one first
        layers = [(-b, -a) for a, b in reversed(layers)]
        sleeves = tuple(len(layers) - g for g in sleeves)
    return Pivot("ISO 4014 M8", layers=[(a * mm, b * mm) for a, b in layers], sleeves=sleeves,
                 nut_washers=nut_washers, length=length * mm)


class Chair(Assembly):
    """The four frames pinned into the fold (`fold` 0 is open, 86.6deg folded flat), and the pivots (`Pivot`: an M8
    bolt, its washers, sleeve and nyloc a side)."""

    fold: Angle = 0 * deg

    def build(self):
        self.front = FrontFrame()
        self.rear = RearLegs()
        self.seat = Seat()
        self.struts = Struts()
        bolts = {}
        for name in PIVOTS:
            for side in ("l", "r"):
                pivot = _pivot(name)
                setattr(self, f"bolt_{name}_{side}", pivot)
                bolts.setdefault(name, []).append(pivot)
        d = BOLT * mm
        self.lk = mech.Linkage(self.front, [
            mech.LinkPin("a", self.front, A, self.rear, A, d=d, bolt=bolts["a"]),
            mech.LinkPin("b", self.front, B, self.seat, B, d=d, bolt=bolts["b"]),
            mech.LinkPin("c", self.rear, C, self.struts, C, d=d, bolt=bolts["c"]),
            mech.LinkPin("d", self.struts, D, self.seat, D, d=d, bolt=bolts["d"]),
        ], drive="a", range=(0 * deg, FOLD * deg), at=self.fold, normal="-y", name="fold", catches=[
            # open: the rear legs' tops bear up under the seat's pads (the stop `stands` loads)
            mech.Catch("open stop", self.rear, R_STOP, self.seat, at=0 * deg, normal=(0, 1),
                       parts=[(self.rear.leg_l, self.seat.pad_l), (self.rear.leg_r, self.seat.pad_r)]),
            # folded: the rear legs snap into the clips on the front legs; their jaws ride over the tube in the
            # last 6deg
            mech.Catch("fold clip", self.front, (A[0] + CLIP_AT * (F_FLOOR[0] - A[0]) / math.dist(F_FLOOR, A),
                                                 A[1] + CLIP_AT * (F_FLOOR[1] - A[1]) / math.dist(F_FLOOR, A)),
                       self.rear, at=FOLD * deg, engage=6 * deg,
                       parts=[(self.front.clip_l, self.rear.leg_l), (self.front.clip_r, self.rear.leg_r)])])
        self.lk.place()
        for name in PIVOTS:
            u, v = self.lk.pin_point(name)
            x, _, z = self.lk.world(u, v)
            left, right = bolts[name]
            out = name in HEAD_OUT  # its z the world's y outward (the head inside, the nut out), or the other way
            left.at(x * mm, 0 * mm, z * mm, axis="-y" if out else "+y")
            right.at(x * mm, 0 * mm, z * mm, axis="+y" if out else "-y")
        self.port("folding", self.lk)

    def checks(self):
        yield mech.turns_ok(self, self.lk)
        yield from mech.catches_ok(self, self.lk)
        yield mech.folds_ok(self, self.lk, at=FOLD * deg, thickness=FOLDED * mm)
        yield mech.transmission_ok(self.lk, "d", between=("c", "b"), least=30 * deg)
        feet = [(self.front, F_FOOT), (self.rear, R_FOOT)]
        stop = [mech.Stop(self.rear, R_STOP, self.seat, (0, 1), name="rear legs under the seat")]
        if abs(self.fold.value) < 1e-9:  # the load cases are the open chair's, each with the chair's own weight
            seat = self.seat

            def canvas(at, pad, z=None):  # sewn round the seat's back and front rails
                return mech.Sling(seat, seat.back, seat, seat.front, load=1300 * N, sag=SEAT_SAG * mm, at=at,
                                  pad=pad * mm, z=z, name="seat canvas")

            yield from mech.stands_ok(self.lk, loads=[canvas(SEAT_TOP, SEAT_PAD)], feet=feet, stops=stop,
                                   name="seat 1300N")
            back = _at_z(F_BEND, F_TOP, 760.0)
            back_canvas = mech.Sling(self.front, self.front.leg_l, self.front, self.front.leg_r, load=(-450 * N, 0 * N),
                                     sag=BACK_SAG * mm, at=back, pad=(BACK_PAD[0] * mm, BACK_PAD[1] * mm),
                                     name="back canvas")
            yield from mech.stands_ok(self.lk, loads=[canvas(SEAT_TOP, SEAT_PAD), back_canvas],
                                   feet=feet, stops=stop, friction=None,  # EN 1728's rig blocks the feet for it
                                   name="seat 1300N and back 450N")
            edge = (455.0 + CROSS[0] / 2 - 100, _rail_z(400.0))  # EN 12520: 100mm in from the front edge
            yield from mech.stands_ok(self.lk, loads=[canvas(edge, EDGE_PAD)], feet=feet, stops=stop,
                                   name="front edge 1300N")
            # not a standard's case: the front edge load 125mm toward the left rail (a sitter getting up off one
            # corner), so the sides are read apart; the pad's edge then reaches the rail
            yield from mech.stands_ok(self.lk, loads=[canvas(edge, EDGE_PAD, z=-125 * mm)], feet=feet, stops=stop,
                                   name="front edge 1300N off the middle")
        # the frames, grown by `stands`' checks, weigh 7.55kg and the pivots' catalogue hardware (bolts, 40 washers,
        # nylocs, sleeves) 0.51kg: 8.06kg, a heavy-duty steel director's chair's
        m = mass(self)
        yield check("chair mass under 8.5kg (a heavy-duty steel camp chair's)", m < 8.5 * kg, measured=m,
                    expected="< 8.5kg")
        yield from grips_ok(self)
        for name in PIVOTS:
            pin = next(p for p in self.lk.pins if p.name == name)
            for bolt in pin.bolts:
                yield no_interference(bolt, pin.a)
                yield no_interference(bolt, pin.b)


__main_part__ = Chair
