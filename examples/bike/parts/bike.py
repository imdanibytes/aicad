"""A welded steel road bicycle: a frame and fork of 4130 chromoly tube, cut from stock, coped and TIG welded: aicad's
welding example.

Intake:
- Purpose: a road bicycle's frame and fork, for 700c wheels with 28mm tires and rim brakes (assumed: the user asked
  for "a bicycle frame" that tests "tube mitres and welds"; a plain road frame is the most common welded one).
- Size: a 56cm frame (assumed): stack 567mm and reach 385mm to the head tube's top, a 73deg head and a 73.5deg seat
  angle, a 70mm bottom bracket drop, 410mm chainstays, a 150mm head tube; a 370mm axle-to-crown fork with 45mm of
  rake. The stack is solved so both axles sit 70mm above the bottom bracket.
- Process: every tube is 4130 cut from a stockist's sizes, the main triangle's three butted (given: "welds"; assumed:
  TIG, chromoly); the dropouts are 5mm 4130 plate, laser cut (`process = "cut"`), and the fork crown a 4130 block,
  machined; the wheels are bought (envelopes only).
- Tubes (OD x wall): top tube 1-1/8in x 0.8/0.5/0.8mm, seat tube 1-1/8in x 1.2/0.7/1.2mm and down tube 1-3/8in x
  1.2/0.7/1.2mm (oversized), each double-butted (100mm butts, the seat tube's top one 150mm for the seat post's
  clamp, 40mm tapers: a 4130 road set's sizes, typical; the seat and down tubes' butts first 0.9mm, the down tube
  1-1/4in, which the pedalling fatigue check below read as short), head tube 1-1/2 x .083in (reamed
  for a 34mm external-cup headset, assumed), chainstays 7/8 x .035in ovalised to 16mm across at the shell, seat stays
  5/8 x .035in ovalised to 11mm across at the seat tube (so they sit side by side on it), steerer 1-1/8 x .065in,
  fork blades 7/8 x .049in, raked: straight from the crown and bent forward 30mm over their lower part. The bottom bracket shell is Ø40 x 2.6mm (a BSA shell, its threads not modelled), not a
  listed tube: the tube-stock lint says so.
- Spacing: 130mm at the rear, 100mm at the front (rim-brake road hubs, assumed).

Options considered:
1. A TIG-welded frame of straight round tubes, each end coped to the tube it meets, the stays slotted over plate
   dropouts, the fork's steerer and blades socketed in a machined crown. Chosen: every joint is one aicad can model and
   check (the weld kit), and it is how most steel frames are built now.
2. A lugged, brazed frame: tubes mitred into cast lugs. Lugs are castings with sockets; aicad has no brazing joint or
   lug catalogue, and a lug's shape is a freeform casting (the mouse's findings).
3. Bent, ovalised stays and raked blades (most steel frames), with `weld.tube(via=, bend=, oval=)`. Chosen in part:
   the chainstays and seat stays are ovalised at their front ends, as most are, and the fork blades are raked by a
   bend; the stays stay straight, since the chainstays leave the tire 4mm or more (`apart`) without an S-bend.

Pieces: the frame (head, top, seat and down tubes, the bottom bracket shell, two chainstays, two seat stays, two
rear dropouts); the fork (steerer, crown, two blades, two dropouts); two wheels (bought). Joints: 13 in the frame and
5 in the fork, each `weld.cope`, `weld.slot` or `weld.socket`.

How it is made: the tubes are cut to the cut list and coped to the templates in the fab pack (`welds.md`, `welds/`),
tacked in a jig and TIG welded; the down tube, seat tube and chainstays are vented into the bottom bracket shell, the
top tube and seat stays into the seat tube, and the fork's blades carry a 2mm vent each. What aicad checks: every
joint touches and leaves no stub, each cope's dihedral angle (the narrowest, 45deg, at the seat stays' toe), every
tube has a vent, the tires clear the stays, the fork crown and the down tube, and the fork turns in the head tube.
Each cope's weld bead is a body (`weld.Bead`, its leg the thinner wall there), counted in the frame's mass; the fork
blades' bend is read on a bender (`tube-bend`: 20 D, no mandrel) and its springback is in `welds.md`.

The frame's strength (`weld.frame_checks`): its tubes as a space frame of rigidly welded round beams, held at the
rear axle (both dropouts) and the head tube's foot (up and sideways: the test's fork on its roller), under ISO
4210-6's pedalling test (1100N on each pedal in turn, the chain taking the crank's torque; from memory, unread) and
1200N down on the seat tube's top (its vertical test). Each case's tubes against 4130's yield; the pedalling's
left-to-right stress range over 100,000 cycles and the saddle's over 50,000 against a fillet weld's FAT 71 (EN
1993-1-9, from memory) at each welded end and 4130's S-N line elsewhere; the bottom bracket's sideways stiffness
under a pedal, for information (rigid welds: a real frame is softer). A butted tube is read stretch by stretch, so
each welded end has its butt's wall. With 0.9mm butts on the seat tube and a 1-1/4in down tube the pedalling range
at the bottom bracket was 259MPa against the weld's 193MPa: their butts are 1.2mm, the down tube 1-3/8in, the range
189MPa (98%), and the frame 2.31kg with its weld beads (its limit 2.4kg; straight-gauge .049in seat and down tubes
made it 2.68kg, beads aside). Nominal stresses only: a joint's hot-spot stress and 4130's softer heat-affected zone
are not read.
What it does not check: the fork, the welds' own throat, the alignment after welding, the headset, bottom bracket
and seat post fits, and brake reach."""
import math

from aicad import (
    Angle,
    Assembly,
    Box,
    Cylinder,
    Datum,
    Extrude,
    Holes,
    Length,
    N,
    Part,
    Revolve,
    Sketch,
    apart,
    check,
    deg,
    kg,
    mass,
    mm,
    no_interference,
)
from aicad.kits import weld

HA, SA = 73.0, 73.5  # head and seat angle, deg
DROP, CS = 70.0, 410.0  # bottom bracket drop, chainstay length
REACH, HT = 385.0, 150.0  # head tube top's reach, head tube length
AC, RAKE, LOWER = 370.0, 45.0, 13.0  # fork axle to crown, rake, the lower headset's stack
STACK = DROP + (HT + LOWER + AC) * math.sin(math.radians(HA)) - RAKE * math.cos(math.radians(HA))
REAR_OLD, FRONT_OLD, PLATE = 130.0, 100.0, 5.0  # hub spacings, dropout plate thickness
TT_DROP, DT_RISE = 25.0, 40.0  # the top tube below the head tube's top, the down tube above its bottom
SS_DROP, SS_OFF = 45.0, 6.2  # the seat stays below the top tube on the seat tube, and each side of its axis
CS_MINOR, SS_MINOR = 16.0, 11.0  # the chainstays' and seat stays' ovalised front ends, across (mm)
CROWN_OFF, BEND_UP, BLADE_BEND = 15.0, 170.0, 450.0  # the blades' offset at the crown, their bend's corner above the
# axle along the steering axis, and its centreline radius: the rest of the rake is the bend
CS_Y = 21.5  # the chainstays on the shell, each side of the middle
LEG = 2.0  # a TIG fillet's leg on the frame's copes (mm): laid about two to three times the thin wall it joins, a
# bead 4 to 5mm across (typical framebuilding practice; the weld kit's default, the thinner wall, is the least)
TAB = 28.0  # a stay's end, from the axle along its tab
TIRE_R, TIRE_W, RIM_R = 337.0, 28.0, 311.0  # a 700 x 28c tire's outside radius and width; ISO 622's bead seat

# 4130 tube (OD, wall), mm: the stockist's inch sizes; the main triangle's three tubes butted (OD, butts' wall, the
# middle's wall, butt lengths at the start and end, taper), a 4130 double-butted road set's sizes (typical: True
# Temper's and Reynolds 520's oversize road tubes fall in these, `tube_rules.BUTTED_TUBE`). The seat and down tubes'
# butts are the range's thickest, 1.2mm, the down tube oversized: the pedalling fatigue check (below) read 0.9mm
# butts on a 1-1/4in down tube as short at the bottom bracket (259MPa against the weld's 193MPa)
TT = (28.575, 0.8, 0.5, (100, 100), 40)  # 1-1/8in, 0.8/0.5/0.8mm
ST = (28.575, 1.2, 0.7, (100, 150), 40)  # 1-1/8in, 1.2/0.7/1.2mm, its top butt long for the seat post's clamp
DT = (34.925, 1.2, 0.7, (100, 100), 40)  # 1-3/8in, 1.2/0.7/1.2mm, oversized
HEAD = (38.1, 2.108)  # 1-1/2 x .083
CHAIN = (22.225, 0.889)  # 7/8 x .035
SEATSTAY = (15.875, 0.889)  # 5/8 x .035
STEERER = (28.575, 1.651)  # 1-1/8 x .065
BLADE = (22.225, 1.245)  # 7/8 x .049
SHELL = (40.0, 2.6)  # a BSA bottom bracket shell, 68mm wide


def _v(*c):
    return tuple(float(x) for x in c)


def _add(a, b, k=1.0):
    return tuple(x + k * y for x, y in zip(a, b))


def _unit(v):
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def _butt(t):
    """The `weld.Butt` of a butted tube's numbers (`TT`, `ST`, `DT`)."""
    return weld.Butt(t[2] * mm, length=tuple(v * mm for v in t[3]), taper=t[4] * mm)


def mm3(p):
    """A point (x, y, z) in mm as lengths."""
    return tuple(c * mm for c in p)


DOWN = _v(math.cos(math.radians(HA)), 0, -math.sin(math.radians(HA)))  # down the steering axis
FWD = _v(math.sin(math.radians(HA)), 0, math.cos(math.radians(HA)))  # square to it, forward: the rake's way
ST_UP = _v(-math.cos(math.radians(SA)), 0, math.sin(math.radians(SA)))  # up the seat tube
BB = _v(0, 0, 0)
REAR = _v(-math.sqrt(CS ** 2 - DROP ** 2), 0, DROP)  # the rear axle
HEAD_TOP = _v(REACH, 0, STACK)
HEAD_BOTTOM = _add(HEAD_TOP, DOWN, HT)
CROWN = _add(HEAD_BOTTOM, DOWN, LOWER)  # the crown race: the crown's top face
FRONT = _add(_add(CROWN, DOWN, AC), FWD, RAKE)  # the front axle
TT_HEAD = _add(HEAD_TOP, DOWN, TT_DROP)
TT_SEAT = _add(BB, ST_UP, TT_HEAD[2] / ST_UP[2])  # the top tube, level, meets the seat tube's axis here
ST_TOP = _add(TT_SEAT, ST_UP, 40)
DT_HEAD = _add(HEAD_BOTTOM, DOWN, -DT_RISE)
SS_TOP = _add(TT_SEAT, ST_UP, -SS_DROP)


def angle_to(frm, to) -> float:
    """The angle (deg) in the side view (x, z) from `frm` toward `to`."""
    return math.degrees(math.atan2(to[2] - frm[2], to[0] - frm[0]))


CS_ANGLE, SS_ANGLE = angle_to(REAR, BB), angle_to(REAR, SS_TOP)
BLADE_TOP = _add(_add(CROWN, DOWN, 8), FWD, CROWN_OFF)  # the blades' axis at the crown, in the side view
BLADE_KNEE = _add(BLADE_TOP, DOWN, AC - 8 - BEND_UP)  # the corner the bend rounds, on the blade's upper line
BLADE_ANGLE = angle_to(FRONT, BLADE_KNEE)  # the blade's lower leg, up from the axle, in the side view


def tab_end(axle, angle, y):
    """Where a stay or blade ends on its dropout's tab: `TAB` from the axle along `angle`, in the plate's mid-plane."""
    a = math.radians(angle)
    return _v(axle[0] + TAB * math.cos(a), y, axle[2] + TAB * math.sin(a))


class Dropout(Part):
    """A 5mm 4130 plate dropout, in its own axes with the axle's centre at its origin, the side view in its x and y
    (the world's x and z) and its thickness along its own +z (the world's -y): a boss round the axle, a slot open
    downward for the 9mm axle, and a tab along each stay (`a` and `b`, deg in the side view; equal for a fork's one
    blade), slotted into the stay's end. Laser cut from plate (`process = "cut"`: its profile in the fab pack's
    `cut/`); welded to the stays."""

    process = "cut"
    a: Angle = 0 * deg
    b: Angle = 0 * deg

    def build(self):
        self.boss = Cylinder(14 * mm, PLATE * mm)
        self.tab_a = self._tab(self.a, CHAIN[0] + 6)
        if abs(self.b.value - self.a.value) > 1e-9:
            self.tab_b = self._tab(self.b, SEATSTAY[0] + 6)
        self.slot = Extrude(Sketch.rect(10 * mm, 25 * mm).at(0 * mm, -7.5 * mm, PLATE * mm), PLATE * mm, cut=True)

    def _tab(self, angle, width):
        a = math.radians(angle.value)
        reach = TAB + 22
        return Box(reach * mm, width * mm, PLATE * mm).at(reach / 2 * math.cos(a) * mm, reach / 2 * math.sin(a) * mm,
                                                         0 * mm, turn=angle)


class DownTube(weld.Tube):
    """The down tube with two bottle-boss holes on its top (its 0deg line, toward the sky), 64mm apart: they vent it
    too."""

    def build(self):
        super().build()
        r = self.od.value / 2
        self.boss_at = Datum.frame(at=(r * mm, 0 * mm, 0.45 * self.length), normal="+x")
        self.bosses = Holes(6.5 * mm, depth=2 * mm, at=[(0 * mm, 0 * mm), (0 * mm, 64 * mm)]).through(self.boss_at)


class SeatTube(weld.Tube):
    """The seat tube with two bottle-boss holes on its front (its 0deg line)."""

    def build(self):
        super().build()
        r = self.od.value / 2
        self.boss_at = Datum.frame(at=(r * mm, 0 * mm, 0.3 * self.length), normal="+x")
        self.bosses = Holes(6.5 * mm, depth=2 * mm, at=[(0 * mm, 0 * mm), (0 * mm, 64 * mm)]).through(self.boss_at)


class Blade(weld.Tube):
    """A raked fork blade with a 2mm vent near its crown end, on its 0deg line, 30mm from the end of its upper leg
    (`weld.tube_ends`: the leg past its bend)."""

    def build(self):
        super().build()
        end = weld.tube_ends(self)[1]
        at = end.own(end.length - 30, x=end.a)
        self.vent_at = Datum.frame(at=tuple(c * mm for c in at), normal=end.x)
        self.vent = Holes(2 * mm, depth=2 * mm).through(self.vent_at)


class Frame(Assembly):
    """The main triangle, the rear triangle and the dropouts, welded."""

    def build(self):
        self.head = weld.tube(mm3(HEAD_TOP), mm3(HEAD_BOTTOM), od=HEAD[0] * mm, wall=HEAD[1] * mm)
        self.shell = weld.tube(mm3(_v(0, -34, 0)), mm3(_v(0, 34, 0)), od=SHELL[0] * mm, wall=SHELL[1] * mm)
        self.seat = weld.tube(mm3(BB), mm3(ST_TOP), od=ST[0] * mm, wall=ST[1] * mm, butt=_butt(ST), cls=SeatTube)
        self.top = weld.tube(mm3(TT_SEAT), mm3(TT_HEAD), od=TT[0] * mm, wall=TT[1] * mm, butt=_butt(TT))
        self.down = weld.tube(mm3(BB), mm3(DT_HEAD), od=DT[0] * mm, wall=DT[1] * mm, butt=_butt(DT), cls=DownTube)
        self.drop_l = Dropout(a=CS_ANGLE * deg, b=SS_ANGLE * deg).at(REAR[0] * mm, (REAR_OLD / 2 + PLATE) * mm,
                                                                   REAR[2] * mm, axis="-y")
        self.drop_r = Dropout(a=CS_ANGLE * deg, b=SS_ANGLE * deg).at(REAR[0] * mm, -REAR_OLD / 2 * mm, REAR[2] * mm,
                                                                   axis="-y")
        mid = REAR_OLD / 2 + PLATE / 2
        # ovalised at the front: tall at the shell (its major axis on the 0deg line, toward the sky), narrow at the
        # seat tube, so the two seat stays sit side by side on it
        cs_oval = weld.Oval(CS_MINOR * mm, length=30 * mm, blend=60 * mm, end="start")
        ss_oval = weld.Oval(SS_MINOR * mm, length=25 * mm, blend=50 * mm, end="start")
        self.chain_l = weld.tube(mm3(_v(0, CS_Y, 0)), mm3(tab_end(REAR, CS_ANGLE, mid)), od=CHAIN[0] * mm,
                                 wall=CHAIN[1] * mm, oval=cs_oval)
        self.chain_r = weld.tube(mm3(_v(0, -CS_Y, 0)), mm3(tab_end(REAR, CS_ANGLE, -mid)), od=CHAIN[0] * mm,
                                 wall=CHAIN[1] * mm, oval=cs_oval)
        self.stay_l = weld.tube(mm3(_v(SS_TOP[0], SS_OFF, SS_TOP[2])), mm3(tab_end(REAR, SS_ANGLE, mid)),
                                od=SEATSTAY[0] * mm, wall=SEATSTAY[1] * mm, oval=ss_oval)
        self.stay_r = weld.tube(mm3(_v(SS_TOP[0], -SS_OFF, SS_TOP[2])), mm3(tab_end(REAR, SS_ANGLE, -mid)),
                                od=SEATSTAY[0] * mm, wall=SEATSTAY[1] * mm, oval=ss_oval)
        # the main triangle
        self.st = weld.cope(self.seat, onto=self.shell, vent=True, leg=LEG * mm, reason="vented into the shell")
        self.dt = weld.cope(self.down, onto=[self.shell, self.seat], vent=True, leg=LEG * mm)
        self.dh = weld.cope(self.down, onto=self.head, leg=LEG * mm)
        self.tt = weld.cope(self.top, onto=self.head, leg=LEG * mm)
        self.ts = weld.cope(self.top, onto=self.seat, vent=True, leg=LEG * mm)
        # the rear triangle
        self.cl = weld.cope(self.chain_l, onto=self.shell, vent=True, leg=LEG * mm)
        self.cr = weld.cope(self.chain_r, onto=self.shell, vent=True, leg=LEG * mm)
        self.sl = weld.cope(self.stay_l, onto=self.seat, vent=True, leg=LEG * mm)
        self.sr = weld.cope(self.stay_r, onto=self.seat, vent=True, leg=LEG * mm)
        self.cld = weld.slot(self.chain_l, onto=self.drop_l)
        self.crd = weld.slot(self.chain_r, onto=self.drop_r)
        self.sld = weld.slot(self.stay_l, onto=self.drop_l)
        self.srd = weld.slot(self.stay_r, onto=self.drop_r)

    def checks(self):
        yield from weld.checks(self)
        yield from self.strength()
        yield no_interference(self.chain_l, self.seat)
        yield no_interference(self.chain_r, self.seat)
        yield no_interference(self.stay_l, self.stay_r)
        yield no_interference(self.stay_l, self.top)


    def strength(self):
        """ISO 4210-6's pedalling and vertical tests on the frame (from memory: `weld.pedalling`'s source)."""
        mid = REAR_OLD / 2 + PLATE / 2  # the dropouts' mid-planes, where the axle bears
        holds = [weld.Hold(mm3(_v(REAR[0], mid, REAR[2])), on=self.drop_l),
                 weld.Hold(mm3(_v(REAR[0], -mid, REAR[2])), on=self.drop_r),
                 weld.Hold(mm3(HEAD_BOTTOM), fix="yz")]
        cases = {**weld.pedalling(mm3(BB), mm3(REAR)),
                 "saddle": [weld.FrameLoad(mm3(ST_TOP), (0 * N, 0 * N, -1200 * N))]}
        yield from weld.frame_checks(self, holds=holds, cases=cases,
                                     fatigue=[weld.Cycles(("pedal left", "pedal right"), 100_000),
                                              weld.Cycles(("saddle",), 50_000)],
                                     stiffness=[weld.Stiffness("pedal right", at=mm3(BB), along=(0, 1, 0))])


class Crown(Part):
    """The fork crown: a 4130 block on the steering axis, in its own axes with its top face's centre on the axis at
    its origin, +z up the steerer and +x forward (the rake's way); bored for the steerer and the blades by the weld
    kit's sockets."""

    process = "cnc"

    def build(self):
        self.block = Box(80 * mm, 96 * mm, 22 * mm).at(22 * mm, 0 * mm, -22 * mm)
        self.allow("cnc-undercut", reason="the blades' sockets splay 3.4deg out of the block's axes: bored with the "
                                          "crown on a tilted fixture")
        self.allow("unlisted-hole", reason="its sockets are bored by weld.socket for the steerer and the blades: "
                                           "welds.md lists them")


class Fork(Assembly):
    """The steerer, the crown, the blades and their dropouts, welded."""

    def build(self):
        up = tuple(-c for c in DOWN)
        bottom = _add(CROWN, DOWN, 22)
        self.crown = Crown().at(CROWN[0] * mm, 0 * mm, CROWN[2] * mm, axis=up)
        self.steerer = weld.tube(mm3(bottom), mm3(_add(HEAD_TOP, up, 65)), od=STEERER[0] * mm, wall=STEERER[1] * mm)
        mid = FRONT_OLD / 2 + PLATE / 2
        self.drop_l = Dropout(a=BLADE_ANGLE * deg, b=BLADE_ANGLE * deg).at(
            FRONT[0] * mm, (FRONT_OLD / 2 + PLATE) * mm, FRONT[2] * mm, axis="-y")
        self.drop_r = Dropout(a=BLADE_ANGLE * deg, b=BLADE_ANGLE * deg).at(
            FRONT[0] * mm, -FRONT_OLD / 2 * mm, FRONT[2] * mm, axis="-y")
        # raked: up from the dropout, bent at the knee, then straight up the steering axis's line into the crown
        for name, side in (("blade_l", 1), ("blade_r", -1)):
            low = tab_end(FRONT, BLADE_ANGLE, side * mid)
            knee = _v(BLADE_KNEE[0], side * (32 + (mid - 32) * BEND_UP / (AC - 8)), BLADE_KNEE[2])
            setattr(self, name, weld.tube(mm3(low), mm3(_v(BLADE_TOP[0], side * 32, BLADE_TOP[2])), via=[mm3(knee)],
                                          bend=BLADE_BEND * mm, od=BLADE[0] * mm, wall=BLADE[1] * mm, cls=Blade))
        self.sc = weld.socket(self.steerer, into=self.crown)
        self.bl = weld.socket(self.blade_l, into=self.crown)
        self.br = weld.socket(self.blade_r, into=self.crown)
        self.bld = weld.slot(self.blade_l, onto=self.drop_l)
        self.brd = weld.slot(self.blade_r, onto=self.drop_r)

    def checks(self):
        yield from weld.checks(self)


def _ring(sketch, r):
    """`sketch` turned about the part's own y, its centre `r` out from the axis (a solid of revolution when `sketch`
    reaches the axis)."""
    return Revolve(sketch.at(r * mm, 0 * mm), offset=-r * mm)


class Tire(Part):
    """A bought 700 x 28c tire on its rim, as an envelope about its own y: the tire a torus `TIRE_W` wide and
    `TIRE_R` to its tread, the rim (ISO 622, 22mm deep) inside it. The spokes are not modelled."""

    process = "none"
    material = "rubber"

    def build(self):
        self.tire = _ring(Sketch.circle(TIRE_W / 2 * mm), TIRE_R - TIRE_W / 2)
        self.rim = _ring(Sketch.rect(22 * mm, 20 * mm), RIM_R - 11)


class Wheel(Part):
    """A bought wheel's hub as an envelope about its own y: the hub between the dropouts (`old` its locknut spacing)
    and a 9mm axle through them."""

    process = "none"
    material = "aluminium_6061"
    old: Length = 130 * mm

    def build(self):
        self.hub = _ring(Sketch.rect(20 * mm, self.old), 10)
        self.axle = _ring(Sketch.rect(4.5 * mm, self.old + 2 * (PLATE + 1) * mm), 2.25)


class Bike(Assembly):
    """The frame, the fork in its head tube, and the wheels in their dropouts."""

    def build(self):
        self.frame = Frame()
        self.fork = Fork()
        self.rear = Wheel(old=REAR_OLD * mm).at(REAR[0] * mm, 0 * mm, REAR[2] * mm)
        self.rear_tire = Tire().at(REAR[0] * mm, 0 * mm, REAR[2] * mm)
        self.front = Wheel(old=FRONT_OLD * mm).at(FRONT[0] * mm, 0 * mm, FRONT[2] * mm)
        self.front_tire = Tire().at(FRONT[0] * mm, 0 * mm, FRONT[2] * mm)

    def checks(self):
        yield apart(self.rear_tire, self.frame, 4 * mm)  # inside the stays and behind the seat tube
        yield apart(self.front_tire, self.fork, 4 * mm)  # under the crown, between the blades
        yield apart(self.front_tire, self.frame, 4 * mm)  # in front of the down tube
        yield no_interference(self.fork, self.frame)  # the steerer turns in the head tube
        yield no_interference(self.rear, self.frame)  # the axle in the dropouts' slots
        yield no_interference(self.front, self.fork)
        m = mass(self.frame)
        # 2.31kg: the seat and down tubes' butts at 1.2mm and the down tube 1-3/8in, which the pedalling fatigue
        # check asks for (0.9mm butts on a 1-1/4in down tube made 2.12kg)
        yield check("frame mass under 2.4kg (a butted 4130 road frame, its weld beads in)", m < 2.4 * kg,
                    measured=m, expected="< 2.4kg")


__main_part__ = Bike
