"""A timber-framed garden shed, 3.0 x 2.4m with an apex roof: aicad's building-scale example.

Intake:
- Purpose: the frame of a garden shed for tools and a mower (given: "a garden shed frame", at building scale, in
  metres, with standard lumber and a cut list). Its size is assumed: 3.0m along the ridge by 2.4m across (10 x 8ft,
  the commonest bought size), walls 1.9m to the plates, a 25deg apex roof (about 2.8m to the ridge's top) and 150mm
  eaves; a single door 0.8m wide in the front gable.
- Stock: European structural softwood, strength class C16, at the EN 336 target sizes a UK merchant stocks (the
  `timber` card's `metric`, assumed over US 2x4s because the shed is designed in metres): 47 x 100 bearers, joists
  and rafters, 47 x 75 wall framing, a 47 x 150 ridge board and a 75 x 100 door header. Lengths as sold, 1.8 to 7.2m
  in 0.6m steps (the card's): the cut list lays the pieces out on them.
- Fixings: bright round wire nails (galvanised outdoors), 3.35 x 75 and 3.75 x 90mm, face-nailed where a member lies
  flat on another and skew-nailed where it doesn't (a rafter on its plate, a joist on its bearer), a skew nail into
  a 47mm member 3.35 x 75 (a 90mm one, started a third of its length from the joint at 30deg, runs out of it);
  members nailed near the end of the member they go through are pre-drilled (Eurocode 5's end distance). Framing
  anchors hold the roof down against the wind: a Simpson Strong-Tie H2.5A hurricane tie from each rafter to its
  wall plate (sold in the UK with a published safe working load, 2.3kN, and the commonest rafter tie on both sides
  of the Atlantic), and an SSP stud-plate tie from each side-wall stud to its top plate and its sole plate (the SSP fits a 47mm
  stud's narrow face, where the wider SP1 needs a 2x4's 89mm face; no UK-published stud tie value was found, so its
  US catalog figure), inside the walls but at the corners, where the gable walls abut the plates' insides. No screws
  or bolts.
- Loads (assumed, typical UK): the roof's dead load 0.3kPa (felt on 11mm OSB) and snow 0.6kPa on plan; the floor's
  0.25kPa dead and 1.5kPa imposed (EN 1991-1-1's domestic floor). Wind: 1.0kPa of net uplift on the roof
  (EN 1991-1-4 for an exposed inland UK site: a peak velocity pressure about 0.8kPa at 3m, times a net pressure
  coefficient about 1.2 over a 25deg roof's worst zone with internal pressure). The same 1.0kPa, as a pressure on
  the walls' and roof's faces, racks the walls.
- Sheet goods (plan rev 2 item 10): an 18mm OSB/3 floor deck, 12mm exterior plywood cladding on the walls (its
  face grain up the wall, `grain=True`: it is never turned on the sheet) and 11mm OSB/3 roof sheathing, the timber
  card's sheets, 2440 x 1220mm. Each sheet is nailed through its face to every member under it with 2.65 x 50mm
  nails (galvanised outdoors), at Eurocode 5's sheathing spacings: at most 150mm where its edge lands on a member,
  300mm on an intermediate one. Each sheet's edges land on a member: the deck's on the joists and on a trimmer joist
  inside each gable wall, the cladding's and sheathing's on studs and rafters. The cladding braces the walls
  against racking (EN 1995-1-1's method A): each side wall's from the sole to the top plate's top, the rafters
  notched over it; each gable's lower sheets to the top plate's middle, nailed to it. Chosen over diagonal braces: a
  face-nailed brace's end nails into the plates carry far too little.
- Not modelled: the door, windows, felt, a breather membrane, fascias and trims, fixings to the ground or a base,
  and the timber's preservative treatment.

Options considered:
1. Stick framing: a floor of joists on three ground bearers, four wall frames of studs between a sole and a top plate
   (the gable walls between the side walls), and a cut roof of rafter pairs birdsmouthed onto the side walls' top
   plates and trimmed to a ridge board, tied at plate level by ceiling ties beside the inner rafters; the gables
   framed by studs trimmed to the end rafters and a post under the ridge. Chosen: every joint is a nail, a notch or a
   trim the framing kit models and checks, and it is how a shed is framed on site.
2. Trussed rafters (a triangle of rafters and a tie, gusseted, made off site) on the walls with no ridge: lighter,
   but each truss is plates and gussets aicad has no part for (a nail plate is a bought, pressed connector).
3. A pent (mono-pitch) roof: one rafter per bay and no ridge, simpler, but a building-scale test wants the apex's
   angled cuts (a birdsmouth and a plumb cut on each rafter).

Layout: x along the ridge (the front gable, with the door, at x = 0), y across (the left wall at y = 0), z up from
the ground; the floor's top at 200mm. Every member is placed by its centreline and the way its depth faces
(`framing.member`); studs, joists and rafters sit over one another at about 590mm centres. The stud and rafter ties
sit inside the walls (the cladding covers their outsides). The sheets (`framing.sheet`) go on once the frame is up,
from the shed itself, not its wall panels (each wall framed flat, stood up, then clad): the deck between the walls
with a 10mm expansion gap at them (where the ties' sole legs sit); the side walls' cladding from 100mm below the
floor's top (over the joists' ends) to the top plates' tops, the rafters' heels notched over it; the gables' lower
sheets to their top plates' middle, past the side walls' cladding, a sheet each side of the door and one over it,
and a raked sheet each side of the ridge above (`outline=`); the rafters' tails cut plumb on a fascia's line
(`framing.end_cut`), `eaves` out from the walls on plan; the roof's sheets from the tails' plumb cuts to the
ridge's middle. Each run is broken on a member's line (`breaks`), so sheets are cut down from whole ones.

What aicad checks: each nail joint (its members touch, the nails reach 8d into the second member and fit the contact
at Eurocode 5's spacings; each skew nail a line, its length in each member read from the bodies, none running out of
the member it goes into), each birdsmouth (a third of the rafter's depth at most), trim (one piece, bearing on what
it is cut to) and tail cut (one piece); the rafters, a joist, the ridge and the door header as beams (bending,
shear, sag and an overhang's tip), the ridge under the end rafters' tops (on its short overhangs past the gables'
posts: the end rafters bear on it as on a beam) and the header under the ridge post's reaction, each read from the model
(`framing.reaction`), and each rafter's notches at its plate (the birdsmouth and the heel over the cladding, the
deeper governing) for notch shear (EN 1995-1-1 6.5.2); the ceiling ties' nails against the inner rafter pairs'
thrust (`framing.thrust`, `framing.nails_hold_ok`); each rafter's uplift under the wind, down through its hurricane tie,
the stud under it and that stud's ties to both plates; every sheet lies on the members it is nailed to, inside a
sheet sold, its nails at the sheathing spacings; each wall's racking under the wind (method A, its cladding the
sheathing), each clad run's ends held down to the sole by stud ties (two SSPs at each end of a gable's runs); no two
members share volume; every member is a stock section and length. What it does not check: the fixings below the
sole plate (to the floor and the base), the roof as a diaphragm, the sheets' spans between members.
    uv run aicad build parts/shed.py --root examples/shed
    uv run aicad export parts/shed.py --root examples/shed --format fab"""
import math

from aicad import Angle, Assembly, Length, SignedLength, build_order, deg, kPa, m, mm, step_note
from aicad.cards import timber
from aicad.kits import framing
from aicad.kits.framing import framing_rules

BEARER = JOIST = RAFTER = timber.metric(47, 100)
STUD = timber.metric(47, 75)
RIDGE = timber.metric(47, 150)
HEADER = timber.metric(75, 100)
T, W = 47.0, 75.0  # the wall framing's thickness and depth (mm)
D = 100.0  # the joists' and rafters' depth (mm)
BEARING = 65.0  # a rafter's seat on its plate, from its outside face: the seat's inner end 10mm short of the plate's
# inside face, so that with the side walls' cladding (`CLADDING`) the birdsmouth stays within a third of the rafter's
# depth; its heel (plumb cut) is the cladding's outside face
WIND = 1.0  # kPa: the wind's net horizontal pressure on a wall or gable, windward and leeward (EN 1991-1-4 for an
# exposed inland UK site: a peak velocity pressure about 0.8kPa at 3m, times about 0.8 + 0.5, with the 0.85 lack of
# correlation), and the net uplift on the roof
CENTRES = 600.0  # the most a stud, joist or rafter's centre lies from the next (mm)
SMALL, LARGE = "3.35x75", "3.75x90"  # the nails
DECK, ROOF = timber.osb(18), timber.osb(11)  # OSB/3: the floor deck and the roof sheathing
CLADDING = timber.plywood(12)  # exterior (WBP) plywood, its face grain up the walls
CLAD_T = CLADDING.thickness.value
SHEET_NAIL = "2.65x50"  # the sheets' nails: 8d (21mm) into the member through an 18mm sheet
LAP = 100.0  # the walls' cladding runs this far below their soles, over the floor's edge (mm)
SHY = 1.0  # the side walls' cladding's top under the top plates' top (mm): the hurricane ties' rafter legs pass over it
GAP = 10.0  # the deck's expansion gap at the walls (mm; OSB's makers ask about 10mm at a wall, typical)


def at(*c):
    """A point (x, y, z) in mm as lengths."""
    return tuple(v * mm for v in c)


def _anchors(side: str, j: int, ends: tuple) -> tuple:
    """`(face, stud's face, rafter's face, (rafter tie's shift, stud top tie's shift, stud sole tie's shift))` at
    centre `j` of side wall `side`: the face of its plates the anchors' plate legs go on (always the inside: the
    outside is clad), the faces of the stud and the rafter their other legs go on (None: the stud's inside face), and
    how far along the plate (mm) each plate leg moves from the stud's centre. Inside the wall the top plate's two legs
    sit either side of the centre (a ceiling tie is on the rafter's +x side, so the rafter's leg and the hurricane
    tie's plate leg go -x); at a corner (`ends`), where the gable wall abuts the plates' inside over the end stud, the
    stud's legs go on its face toward the shed's middle, the end rafter's on its inner side, and the plate legs past
    the gable wall's depth, the stud tie's beyond the hurricane tie's."""
    h25a, ssp = framing_rules.ANCHORS["H2.5A"], framing_rules.ANCHORS["SSP"]
    inside = 1 if side == "l" else -1
    plate = (0, inside, 0)
    if j not in ends:
        return plate, None, (-1, 0, 0), (-(h25a.legs[1][0] / 2 + 1), ssp.legs[1][0] / 2 + 1, 0.0)
    toward = 1 if j == ends[0] else -1
    clear = W - T / 2 + 1 + ssp.t  # from the end stud's centre past the gable wall's depth and its hold-down's leg
    first = clear + h25a.legs[1][0] / 2
    return plate, (toward, 0, 0), (toward, 0, 0), (toward * first, toward * (first + h25a.legs[1][0] / 2 + 1 +
                                                                              ssp.legs[1][0] / 2),
                                                   toward * (clear + ssp.legs[1][0] / 2))


def breaks(start: float, end: float, joints: list, most: float) -> list:
    """`start`, then the joints a run of sheets from `start` to `end` breaks on, each the farthest of `joints` (the
    members' centres, mm) within `most` (a sheet's width) of the last, then `end`: each sheet's edges land on a
    member."""
    out = [start]
    while end - out[-1] > most + 1e-6:
        out.append(max(j for j in joints if out[-1] + 1e-6 < j <= out[-1] + most))
    return out + [end]


def centres(start: float, end: float, most: float = CENTRES) -> list:
    """Evenly spaced centres from `start` to `end` (mm), at most `most` apart."""
    n = max(1, math.ceil((end - start) / most - 1e-9))
    return [start + (end - start) * i / n for i in range(n + 1)]


class Floor(Assembly):
    """The floor: three bearers on the ground and the joists skew-nailed across them. Its joists are exported for the
    walls' soles to be nailed into."""

    length: Length = 3 * m
    width: Length = 2.4 * m

    def build(self):
        L, B = self.length.value, self.width.value
        # 1. three bearers on the ground, along the shed
        self.bearers = [framing.member(at(0, y, D / 2), at(L, y, D / 2), spec=BEARER, up=(0, 0, 1))
                        for y in (200.0, B / 2, B - 200.0)]
        # 2. the joists across them at the walls' centres, each skew-nailed to every bearer
        self.joists = [framing.member(at(x, 0, 1.5 * D), at(x, B, 1.5 * D), spec=JOIST, up=(0, 0, 1))
                       for x in centres(T / 2, L - T / 2)]
        self.port("joists", self.joists)
        self.on_bearers = [framing.nail(joist, bearer, size=LARGE, skew=True, reason="a joist on its bearer")
                           for joist in self.joists for bearer in self.bearers]
        # 3. the deck is laid between the walls (they stand on the joists), so a trimmer joist inside each gable wall
        #    carries its edge there
        self.trimmers = [framing.member(at(x, 0, 1.5 * D), at(x, B, 1.5 * D), spec=JOIST, up=(0, 0, 1))
                         for x in (W + T / 2, L - W - T / 2)]
        self.port("trimmers", self.trimmers)
        self.trimmers_on = [framing.nail(trimmer, bearer, size=LARGE, skew=True)
                            for trimmer in self.trimmers for bearer in self.bearers]

    def checks(self):
        yield from framing.checks(self)
        xs = centres(T / 2, self.length.value - T / 2)
        yield framing.span_ok(self.joists[len(xs) // 2], supports=self.bearers,
                           dead=0.25 * kPa, imposed=1.5 * kPa, spacing=(xs[1] - xs[0]) * mm, on_plan=False)
        yield build_order(self)


class SideWall(Assembly):
    """A side wall panel, framed flat on the floor deck and stood up: a sole and a top plate `length` long, studs
    between them at the joists' centres, each nailed through both plates and tied to them (SSP). Its own axes: x along
    the wall, the wall's depth across y about y = 0, z up from the sole's underside. `side` ("l" or "r": `LeftWall`,
    `RightWall`) sets which face the ties go on. Exports its plates and studs (the rafters bear on its top plate; the gables nail to its end
    studs; the uplift runs down its studs)."""

    length: Length = 3 * m
    height: Length = 1.9 * m
    side = "l"

    def build(self):
        L, H = self.length.value, self.height.value
        # 1. the sole and top plates, the wall's length
        self.sole = framing.member(at(0, 0, T / 2), at(L, 0, T / 2), spec=STUD, up=(0, 1, 0))
        self.top = framing.member(at(0, 0, H - T / 2), at(L, 0, H - T / 2), spec=STUD, up=(0, 1, 0))
        self.port("sole", self.sole)
        self.port("top", self.top)
        # 2. a stud at each of the joists' centres, nailed through both plates (pre-drilled at the plates' ends)
        xs = centres(T / 2, L - T / 2)
        ends = (0, len(xs) - 1)
        self.studs = [framing.member(at(x, 0, T), at(x, 0, H - T), spec=STUD, up=(0, 1, 0)) for x in xs]
        self.port("studs", self.studs)
        self.soled = [framing.nail(self.sole, stud, size=LARGE, predrill=j in ends) for j, stud in enumerate(self.studs)]
        self.topped = [framing.nail(self.top, stud, size=LARGE, predrill=j in ends) for j, stud in enumerate(self.studs)]
        # 3. each stud tied to both plates (SSP): inside the wall, the plate's leg beside the rafter's hurricane tie's
        #    (`Shed._roof`); a corner stud's outside (the gable wall abuts its inside), past the end rafter's tail and
        #    its tie
        anchors = [_anchors(self.side, j, ends) for j in range(len(xs))]
        self.top_ties = [framing.tie(stud, self.top, anchor="SSP", face=face, a_face=stud_face,
                                     offset=(0 * mm, shift[1] * mm))
                         for stud, (face, stud_face, _, shift) in zip(self.studs, anchors)]
        self.sole_ties = [framing.tie(stud, self.sole, anchor="SSP", face=face, a_face=stud_face,
                                      offset=(0 * mm, shift[2] * mm))
                          for stud, (face, stud_face, _, shift) in zip(self.studs, anchors)]

    def checks(self):
        yield from framing.checks(self)
        yield step_note(self.sole, "frame the wall flat on the floor deck, then stand it up")
        yield build_order(self)


class LeftWall(SideWall):
    side = "l"


class RightWall(SideWall):
    side = "r"


class GableWall(Assembly):
    """A gable wall panel, between the side walls, framed flat and stood up: a sole and a top plate `length` long and
    studs between them; with `door`, an opening of that width in its middle (king and jack studs each side, a header
    under the top plate). Its own axes: x along the wall, its depth across y about y = 0, z up from the sole's
    underside. Exports its plates and end studs (`stud_0`, `stud_end`: nailed to the side walls' at the corners)."""

    length: Length = 2.25 * m
    height: Length = 1.9 * m
    door: Length = 0 * mm  # 0: no door
    outside = 1  # the side of its own y the shed's cladding goes on (`FrontGable`, `BackGable`): its ties go inside

    def build(self):
        Lg, H, door = self.length.value, self.height.value, self.door.value
        self.sole = framing.member(at(0, 0, T / 2), at(Lg, 0, T / 2), spec=STUD, up=(0, 1, 0))
        self.top = framing.member(at(0, 0, H - T / 2), at(Lg, 0, H - T / 2), spec=STUD, up=(0, 1, 0))
        self.port("sole", self.sole)
        self.port("top", self.top)
        if door:  # king and jack studs each side, a header under the top plate
            mid, half = Lg / 2, door / 2
            head = H - T - D  # the header's underside
            xs = [T / 2, mid - half - 1.5 * T, mid + half + 1.5 * T, Lg - T / 2]
            self.jack_l = framing.member(at(mid - half - T / 2, 0, T), at(mid - half - T / 2, 0, head), spec=STUD,
                                         up=(0, 1, 0))
            self.jack_r = framing.member(at(mid + half + T / 2, 0, T), at(mid + half + T / 2, 0, head), spec=STUD,
                                         up=(0, 1, 0))
            self.header = framing.member(at(mid - half - T, 0, head + D / 2), at(mid + half + T, 0, head + D / 2),
                                         spec=HEADER, up=(0, 0, 1))
        else:
            xs = centres(T / 2, Lg - T / 2)
        # the studs (with a door, the kings), nailed through both plates (pre-drilled at the plates' ends)
        ends = (0, len(xs) - 1)
        self.studs = [framing.member(at(x, 0, T), at(x, 0, H - T), spec=STUD, up=(0, 1, 0)) for x in xs]
        studs = self.studs
        self.soled = [framing.nail(self.sole, stud, size=LARGE, predrill=k in ends) for k, stud in enumerate(studs)]
        self.topped = [framing.nail(self.top, stud, size=LARGE, predrill=k in ends) for k, stud in enumerate(studs)]
        if door:
            self.jl = framing.nail(self.jack_l, studs[1], nails=4, size=SMALL, reason="the jack to its king")
            self.jr = framing.nail(self.jack_r, studs[2], nails=4, size=SMALL)
            self.sjl = framing.nail(self.sole, self.jack_l, size=LARGE)
            self.sjr = framing.nail(self.sole, self.jack_r, size=LARGE)
            self.hl = framing.nail(studs[1], self.header, nails=3, size=SMALL, reason="the king into the header's "
                                                                                     "end")
            self.hr = framing.nail(studs[2], self.header, nails=3, size=SMALL)
        self.port("studs", self.studs)  # the shed's cladding is nailed to every member, its corners to the end studs
        if door:
            for name in ("jack_l", "jack_r", "header"):  # the cladding's, and the header's span check on its jacks
                self.port(name, getattr(self, name))
        # hold-downs: each clad run's ends tied down to the sole against the racking's uplift (`Shed.checks`), on the
        # inside (the outside is clad): two SSPs at a corner stud, on its inside face and on its face toward the
        # middle (that one's plate leg beyond the first's), and one on the inside of each king and jack stud beside
        # the door
        ssp = framing_rules.ANCHORS["SSP"].legs[1][0]
        inside = (0, -self.outside, 0)
        # the first's plate leg runs from the sole's end (it can't overhang it); the second's starts 1mm past it
        beyond = ssp + 1 + ssp / 2 - T / 2
        holds = [(studs[0], ((None, 0.0), ((1, 0, 0), beyond))), (studs[-1], ((None, 0.0), ((-1, 0, 0), -beyond)))]
        if door:  # a king's and its jack's plate legs (60mm along the sole) set apart either side of their 47mm faces
            apart = ssp / 2 - T / 2 + 1
            holds += [(studs[1], ((None, -apart),)), (self.jack_l, ((None, apart),)),
                      (studs[2], ((None, apart),)), (self.jack_r, ((None, -apart),))]
        self.hold_downs = [framing.tie(stud, self.sole, anchor="SSP", face=inside, a_face=a_face,
                                       offset=(0 * mm, shift * mm), reason="holds the clad run's end down")
                           for stud, legs in holds for a_face, shift in legs]

    def checks(self):
        yield from framing.checks(self)
        yield step_note(self.sole, "frame the wall flat on the floor deck, then stand it up")
        yield build_order(self)


class FrontGable(GableWall):
    outside = 1  # its own +y is the shed's -x: the front


class BackGable(GableWall):
    outside = -1


class Shed(Assembly):
    """The shed's frame: a floor, four wall panels framed flat and stood up on it, and the roof, every member a
    `framing.member` of C16. The walls are nailed down through their soles into the joists and to each other at the
    corners; the rafters sit on the side walls' top plates."""

    length: Length = 3 * m  # along the ridge, x
    width: Length = 2.4 * m  # across, y
    wall: Length = 1.9 * m  # the walls' height, sole plate's underside to top plate's top
    door: Length = 0.8 * m  # the door opening's width, in the front gable
    eaves: SignedLength = 150 * mm  # the rafters' tails past the walls, on plan
    pitch: Angle = 25 * deg

    def _xs(self) -> list:
        """The joists', side-wall studs' and rafters' centres along x (mm)."""
        return centres(T / 2, self.length.value - T / 2)

    def build(self):
        L, B, H = self.length.value, self.width.value, self.wall.value
        floor = 2 * D  # bearers then joists, both on edge
        top = floor + H  # the wall plates' top
        self.floor = Floor(length=self.length, width=self.width)
        self._walls(L, B, floor)
        self._deck(L, B, floor)
        self._cladding(L, B, floor)
        self._roof(L, B, top)

    # --- the walls: panels on the floor, nailed down and to each other ----------------------------------------------

    def _walls(self, L, B, floor):
        joists, last = self.floor.joists, len(self._xs()) - 1
        # 1. the side walls stood up on the floor's edges, nailed down through their soles into every joist
        self.l_wall = LeftWall(length=self.length, height=self.wall).at(0 * mm, W / 2 * mm, floor * mm)
        self.l_down = [framing.nail(self.l_wall.sole, joist, size=LARGE, predrill=j in (0, last))
                       for j, joist in enumerate(joists)]
        self.r_wall = RightWall(length=self.length, height=self.wall).at(0 * mm, (B - W / 2) * mm, floor * mm)
        self.r_down = [framing.nail(self.r_wall.sole, joist, size=LARGE, predrill=j in (0, last))
                       for j, joist in enumerate(joists)]
        # 2. the gable walls between them (their own x along the shed's y), the front one with the door, each nailed
        #    down into its end joist and its end studs to the side walls' at the corners
        span = (B - 2 * W) * mm
        self.f_wall = FrontGable(length=span, height=self.wall, door=self.door).at(W / 2 * mm, W * mm, floor * mm,
                                                                                    turn=90 * deg)
        self.k_wall = BackGable(length=span, height=self.wall, door=0 * mm).at((L - W / 2) * mm, W * mm, floor * mm,
                                                                               turn=90 * deg)
        for g, j in (("f", 0), ("k", last)):
            wall = getattr(self, f"{g}_wall")
            self.add(f"{g}_sj", framing.nail(wall.sole, joists[j], nails=6, size=LARGE))
            self.add(f"{g}_cl", framing.nail(wall.studs[0], self.l_wall.studs[j], nails=4, size=SMALL))
            self.add(f"{g}_cr", framing.nail(wall.studs[-1], self.r_wall.studs[j], nails=4, size=SMALL))

    # --- the sheets: the deck between the walls, the walls' cladding ---------------------------------------------

    def _deck(self, L, B, floor):
        """18mm OSB/3 on the joists between the walls (they stand on the joists), laid once the walls are up: its
        sheets their long way along the joists so every edge lands on one (a trimmer joist inside each gable wall
        under the deck's ends), a 10mm expansion gap at the walls (where the stud ties' legs on the soles sit)."""
        joists = [*self.floor.joists, *self.floor.trimmers]
        xs = sorted(self._xs() + [W + T / 2, L - W - T / 2])
        cuts = breaks(W + GAP, L - W - GAP, xs, DECK.sheet[0].value)
        self.deck = [framing.sheet(at((x0 + x1) / 2, W + GAP, floor), at((x0 + x1) / 2, B - W - GAP, floor),
                                   width=(x1 - x0) * mm, out=(0, 0, 1), spec=DECK) for x0, x1 in zip(cuts, cuts[1:])]
        self.deck_nails = [framing.nail(sheet, member, size=SHEET_NAIL)
                           for sheet in self.deck for member in framing.under(sheet, joists)]

    def _cladding(self, L, B, floor):
        """12mm exterior plywood on the walls' outsides, its face grain up the wall, each sheet's edges on studs: the
        side walls' from below the floor's edge (over the joists' ends) to 1mm under the top plates' tops, nailed to both
        plates (the racking's sheathing), the rafters notched over it; the gables' to their top plates' middle (the
        gables' raked sheets go on from there, `_gable_cladding`), past the side walls over their ends and cladding,
        a sheet each side of the door (its edges on the jack studs) and one over it on the header."""
        H = self.wall.value
        n = len(self._xs())
        for side, y, out in (("l", 0.0, -1), ("r", B, 1)):
            wall = getattr(self, f"{side}_wall")
            members = [wall.sole, wall.top, *wall.studs[:n]]
            cuts = breaks(0.0, L, self._xs(), CLADDING.sheet[0].value)
            self._side_cuts = list(zip(cuts, cuts[1:]))
            self._clad(f"{side}_clad", members, [(x0, x1, floor - LAP) for x0, x1 in self._side_cuts],
                       lambda u, z, y=y: at(u, y, z), (0, out, 0), floor + H - SHY)
        span, door = B - 2 * W, self.door.value
        for g, x, out in (("f", 0.0, -1), ("k", L, 1)):
            wall = getattr(self, f"{g}_wall")
            # the gable panel's own x runs along the shed's y from the side wall's inside face (y = W)
            count = 4 if g == "f" and door else len(centres(T / 2, span - T / 2))  # its studs (`GableWall`)
            studs = [*wall.studs[:count - 1], wall.studs[-1]]
            members = [wall.sole, wall.top, *studs, *([wall.jack_l, wall.jack_r, wall.header] if g == "f" and door
                                                      else [])]
            lo, hi = -CLAD_T, B + CLAD_T
            if g == "f" and door:
                d0, d1 = W + span / 2 - door / 2, W + span / 2 + door / 2
                runs = [(lo, d0, floor - LAP), (d1, hi, floor - LAP), (d0, d1, floor + H - T - D)]
            else:
                xs = [W + c for c in centres(T / 2, span - T / 2)]
                cuts = breaks(lo, hi, xs, CLADDING.sheet[0].value)
                runs = [(y0, y1, floor - LAP) for y0, y1 in zip(cuts, cuts[1:])]
            self._clad(f"{g}_clad", members, runs, lambda u, z, x=x: at(x, u, z), (out, 0, 0), floor + H - T / 2)

    def _clad(self, name, members, runs, point, out, top):
        """Cladding sheets `name[k]`, one per `(start, end, bottom)` of `runs` (mm along the wall, from
        `point(u, z)`'s u), each up to `top` and nailed to the `members` under it (`name_nails`)."""
        sheets = self.add(name, [framing.sheet(point((u0 + u1) / 2, z0), point((u0 + u1) / 2, top),
                                               width=(u1 - u0) * mm, out=out, spec=CLADDING, grain=True)
                                 for u0, u1, z0 in runs])
        self.add(f"{name}_nails", [framing.nail(sheet, member, size=SHEET_NAIL)
                                   for sheet in sheets for member in framing.under(sheet, members)])

    # --- the roof ---------------------------------------------------------------------------------------------------

    def _roof(self, L, B, top):
        a = math.radians(self.pitch.value)
        tan, cos = math.tan(a), math.cos(a)
        mid = B / 2

        def bottom(y):  # the rafters' underside over the left half: at the plate's top `BEARING` in from its outside
            return top + (y - BEARING) * tan

        rise = D / 2 / cos  # the centreline above the underside, plumb
        ridge_top = bottom(mid - T / 2) + D / cos  # flush with the rafters' tops at its faces
        self.ridge = framing.member(at(0, mid, ridge_top - RIDGE.width.value / 2),
                                    at(L, mid, ridge_top - RIDGE.width.value / 2), spec=RIDGE, up=(0, 0, 1))
        # each tail cut plumb on the fascia's line, `eaves` out from the walls on plan: the rafter's line runs on to
        # where its square end's lower corner (the plumb cut's long point) is on that line
        tail = -self.eaves.value - D / 2 * math.sin(a)
        xs = self._xs()
        ends = (0, len(xs) - 1)
        for side, sign, wall in (("l", 1, self.l_wall), ("r", -1, self.r_wall)):
            ys = (tail, mid) if sign > 0 else (B - tail, mid)
            plate, clad = wall.top, getattr(self, f"{side}_clad")
            # 1. the rafters, a pair at each joist's centre, from the eaves to the ridge
            rafters = self.add(f"{side}_rafters", [
                framing.member(at(x, ys[0], bottom(tail) + rise), at(x, ys[1], bottom(mid) + rise), spec=RAFTER,
                               up=(0, 0, 1)) for x in xs])
            # 2. each notched over its wall plate (a birdsmouth) and, at the heel, over each sheet of cladding its tail
            #    crosses; cut to the ridge; its tail cut plumb on the fascia's line
            self.add(f"{side}_seats", [framing.notch(r, onto=plate, reason="a birdsmouth on the wall plate")
                                       for r in rafters])
            self.add(f"{side}_heels", [framing.notch(r, onto=clad[k], reason="its heel over the cladding")
                                       for x, r in zip(xs, rafters) for k, (x0, x1) in enumerate(self._side_cuts)
                                       if x0 < x + T / 2 and x1 > x - T / 2])
            self.add(f"{side}_trims", [framing.trim(r, to=self.ridge) for r in rafters])
            self.add(f"{side}_tails", [framing.end_cut(r, end="a", cut="plumb", reason="the tail on the fascia's line")
                                       for r in rafters])
            # 3. each skew-nailed to its plate (a 75mm nail: a 90mm one, started a third of its length up and driven
            #    at 30deg, runs out of the 47mm plate's underside), and held down by a hurricane tie on its -x side (a
            #    ceiling tie sits on its +x side; the end rafters', their inner side), its leg on the plate's inside
            self.add(f"{side}_nailed", [framing.nail(r, plate, size=SMALL, skew=True) for r in rafters])
            self.add(f"{side}_ties", [
                framing.tie(r, plate, anchor="H2.5A", face=face, a_face=rafter_face, reason="holds the roof down",
                            offset=(0 * mm, shift[0] * mm))
                for j, r in enumerate(rafters) for face, _, rafter_face, shift in [_anchors(side, j, ends)]])
        # 4. the pairs nailed together through the ridge
        self.ridge_l = [framing.nail(self.ridge, r, size=LARGE, predrill=j in ends,
                                     reason="through the ridge into the rafter's plumb cut")
                        for j, r in enumerate(self.l_rafters)]
        self.ridge_r = [framing.nail(r, self.ridge, size=SMALL, skew=True,
                                     reason="its pair's nails come through the ridge (75mm: a 90mm skew nail runs out "
                                            "of the 47mm ridge)") for r in self.r_rafters]
        # 5. ceiling ties at plate level beside the inner rafters, nailed to both of a pair
        inner = range(1, len(xs) - 1)
        self.ceiling_ties = [framing.member(at(xs[j] + T, 10, top + W / 2), at(xs[j] + T, B - 10, top + W / 2),
                                            spec=STUD, up=(0, 0, 1)) for j in inner]
        self.tl = [framing.nail(tie, self.l_rafters[j], nails=3, size=SMALL) for tie, j in zip(self.ceiling_ties, inner)]
        self.tr = [framing.nail(tie, self.r_rafters[j], nails=3, size=SMALL) for tie, j in zip(self.ceiling_ties, inner)]
        # 6. the gables: studs from each gable's top plate up to the end rafters, and a post under the ridge
        for g, j in (("f", 0), ("k", len(xs) - 1)):
            x = W / 2 if g == "f" else L - W / 2
            plate = getattr(self, f"{g}_wall").top
            overs = (self.l_rafters[j], self.ridge, self.r_rafters[j])
            studs = self.add(f"{g}_gable", [framing.member(at(x, y, top), at(x, y, ridge_top + 100), spec=STUD,
                                                           up=(1, 0, 0)) for y in (mid / 2 + T, mid, B - mid / 2 - T)])
            self.add(f"{g}_gt", [framing.trim(stud, to=over) for stud, over in zip(studs, overs)])
            self.add(f"{g}_gb", [framing.nail(stud, plate, size=SMALL, skew=True) for stud in studs])  # a 47mm plate
            self.add(f"{g}_gr", [framing.nail(stud, over, size=LARGE, skew=True) for stud, over in zip(studs, overs)])
        self._sheathing(L, B, top, ridge_top, bottom, rise)
        self._gable_cladding(L, B, top, ridge_top, bottom)

    # --- the sheets on the roof and the gables' tops ------------------------------------------------------------------

    def _sheathing(self, L, B, top, ridge_top, bottom, rise):
        """11mm OSB/3 on the rafters, each slope's sheets from the rafters' tails up to the ridge's middle (where the
        two slopes' sheets meet), their long way down the slope, each edge along the shed on a rafter."""
        a = math.radians(self.pitch.value)
        sin, cos, tan = math.sin(a), math.cos(a), math.tan(a)
        mid, eaves = B / 2, self.eaves.value
        cuts = breaks(0.0, L, self._xs(), ROOF.sheet[0].value)
        for side, sign in (("l", 1), ("r", -1)):
            rafters = getattr(self, f"{side}_rafters")
            # the back face's line starts at the rafters' top at their tails' plumb cuts, on the fascia's line
            y0 = -eaves if sign > 0 else B + eaves
            z0 = bottom(-eaves) + D / cos
            z1 = z0 + abs(mid - y0) * tan
            sheets = self.add(f"{side}_roof", [
                framing.sheet(at((x0 + x1) / 2, y0, z0), at((x0 + x1) / 2, mid, z1), width=(x1 - x0) * mm,
                              out=(0, -sign * sin, cos), spec=ROOF) for x0, x1 in zip(cuts, cuts[1:])])
            self.add(f"{side}_roof_nails", [framing.nail(sheet, member, size=SHEET_NAIL)
                                            for sheet in sheets for member in framing.under(sheet, rafters)])

    def _gable_cladding(self, L, B, top, ridge_top, bottom):
        """Each gable's top, clad on from its wall panel's sheets (they stop at the top plate's middle): two raked
        plywood sheets meeting on the post under the ridge, their tops along the end rafters' tops (where the roof's
        sheets start) and over the ridge's end."""
        a = math.radians(self.pitch.value)
        mid, base = B / 2, top - T / 2
        lap = CLAD_T

        def roof(y):  # the end rafters' top at y (the left half), the ridge's over its thickness
            return min(bottom(y) + D / math.cos(a), ridge_top)

        for g, j, x, out in (("f", 0, 0.0, -1), ("k", len(self._xs()) - 1, L, 1)):  # x: the gable frame's outside
            members = [getattr(self, f"{g}_wall").top, *getattr(self, f"{g}_gable"), self.l_rafters[j],
                       self.r_rafters[j]]
            sheets = []
            for k, (y0, y1) in enumerate(((-lap, mid), (mid, B + lap))):
                # the sheet's outline in its face: (up from its base, across), across along +y facing -x, -y facing +x
                ym = (y0 + y1) / 2
                across = -out  # the sheet's own +x along the shed's y: +1 on the front gable, -1 on the back
                if k == 0:
                    pts = [(-lap, 0.0), (mid, 0.0), (mid, ridge_top - base), (mid - T / 2, ridge_top - base),
                           (-lap, roof(-lap) - base)]
                else:  # the right half, the left's mirror about the ridge
                    pts = [(B - y, h) for y, h in ((-lap, 0.0), (mid, 0.0), (mid, ridge_top - base),
                                                   (mid - T / 2, ridge_top - base), (-lap, roof(-lap) - base))]
                outline = [(h * mm, across * (y - ym) * mm) for y, h in pts]
                height = max(h for _, h in pts)
                sheets.append(framing.sheet(at(x, ym, base), at(x, ym, base + height), width=(y1 - y0) * mm,
                                            out=(out, 0, 0), spec=CLADDING, grain=True, outline=outline))
            self.add(f"{g}_rake", sheets)
            self.add(f"{g}_rake_nails", [framing.nail(sheet, member, size=SHEET_NAIL)
                                         for sheet in sheets for member in framing.under(sheet, members)])

    def checks(self):
        yield from framing.checks(self)
        n = len(self._xs()) // 2
        spacing = self._xs()[1] - self._xs()[0]
        last = len(self._xs()) - 1
        roof = dict(dead=0.3 * kPa, imposed=0.6 * kPa)
        middle = framing.span_ok(self.l_rafters[n], supports=[self.l_wall.top, self.ridge],
                              spacing=spacing * mm, **roof)
        yield middle
        # an inner rafter pair is tied at plate level: the ceiling tie's nails carry its thrust (every inner rafter
        # is alike, so the middle one's)
        for left, right in zip(self.tl, self.tr):
            yield framing.nails_hold_ok(left, shear=framing.thrust(middle))
            yield framing.nails_hold_ok(right, shear=framing.thrust(middle))
        # an end rafter (half a bay of roof, to the gable's face) has no ceiling tie, but its top bears on the ridge
        # right over the gable's post: the ridge carries it as a beam would (ridge="beam"), so it pushes out no
        # thrust and its top's reaction goes down the post
        share = spacing / 2 + T / 2
        ends = {}
        for j in (0, last):
            for side in ("l", "r"):
                rafter = getattr(self, f"{side}_rafters")[j]
                top = getattr(self, f"{side}_wall").top
                e = framing.span_ok(rafter, supports=[top, self.ridge], spacing=share * mm, ridge="beam", **roof)
                ends[side, j] = e
                yield e
        # the ridge board on the gables' posts: its own weight over the 2.9m between them, and the end rafter pairs'
        # tops, which land just outside the posts, on its short overhangs (the inner pairs lean on each other and put
        # no vertical load on it)
        ridge = framing.span_ok(self.ridge, supports=[self.f_gable[1], self.k_gable[1]], dead=0 * kPa, imposed=0 * kPa,
                             spacing=T * mm, point=[
                                 (framing.reaction(ends["l", j], at=self.ridge)
                                  + framing.reaction(ends["r", j], at=self.ridge), self.l_rafters[j])
                                 for j in (0, last)])
        yield ridge
        # the door's header carries the ridge's post, through the gable's top plate
        gable = self.f_wall
        yield framing.span_ok(gable.header, supports=[gable.jack_l, gable.jack_r], dead=0 * kPa, imposed=0 * kPa,
                           spacing=T * mm, point=[(framing.reaction(ridge, at=self.f_gable[1]), self.f_gable[1])])
        for j in range(len(self._xs())):  # every rafter, down to the floor through the stud under it
            for side in ("l", "r"):
                wall = getattr(self, f"{side}_wall")
                top, stud, sole = wall.top, wall.studs[j], wall.sole
                yield framing.uplift_ok(getattr(self, f"{side}_rafters")[j], supports=[top, self.ridge],
                                     wind=WIND * kPa, dead=0.3 * kPa, spacing=spacing * mm,
                                     path=[(top, stud), (stud, sole)])
        # racking: the wind on a gable end carried by the two side walls, on a side by the two gables, each braced by
        # the cladding nailed to it (`framing.racking_ok` finds it)
        end_face = [self.f_wall, self.l_wall, self.r_wall, *self.f_gable, self.l_rafters[0], self.r_rafters[0],
                    self.ridge, *self.f_rake, *self.f_clad]  # with the cladding the wind meets
        side_face = [self.l_wall, *self.l_rafters, self.ridge, *self.l_clad, *self.l_roof]
        for wall in (self.l_wall, self.r_wall):
            yield framing.racking_ok(wall, wind=WIND * kPa, face=end_face, shared=2)
        for wall in (self.f_wall, self.k_wall):
            yield framing.racking_ok(wall, wind=WIND * kPa, face=side_face, shared=2)
        # the erection order (planned: each part goes on after what it stands on): the floor, the walls stood up on
        # it, then the roof
        yield build_order(self)


__main_part__ = Shed
