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
  flat on another and skew-nailed where it doesn't (a rafter on its plate, a joist on its bearer); members nailed
  near the end of the member they go through are pre-drilled (Eurocode 5's end distance). Framing anchors hold the
  roof down against the wind: a Simpson Strong-Tie H2.5A hurricane tie from each rafter to its wall plate (sold in
  the UK with a published safe working load, 2.3kN, and the commonest rafter tie on both sides of the Atlantic),
  and an SSP stud-plate tie from each side-wall stud to its top plate and its sole plate (the SSP fits a 47mm
  stud's narrow face, where the wider SP1 needs a 2x4's 89mm face; no UK-published stud tie value was found, so its
  US catalog figure), inside the walls but at the corners, where the gable walls abut the plates' insides. No screws
  or bolts.
- Loads (assumed, typical UK): the roof's dead load 0.3kPa (felt on 11mm OSB) and snow 0.6kPa on plan; the floor's
  0.25kPa dead and 1.5kPa imposed (EN 1991-1-1's domestic floor). Wind: 1.0kPa of net uplift on the roof
  (EN 1991-1-4 for an exposed inland UK site: a peak velocity pressure about 0.8kPa at 3m, times a net pressure
  coefficient about 1.2 over a 25deg roof's worst zone with internal pressure). The same 1.0kPa, as a pressure on
  the walls' and roof's faces, racks the walls.
- Sheathing: 9mm OSB/3 on each wall's outside, nailed with 2.65 x 50mm nails at 150mm round each sheet's edges
  (100mm on the door wall's two narrow sheets), its joints on studs; the rafters are notched over it at the side
  walls. Chosen over diagonal braces: a face-nailed brace's end nails into the plates carry far too little.
- Not modelled: the floor deck, the cladding over the sheathing, the roof's sheathing, the door, windows, felt, fixings to the ground or a
  base, and the timber's preservative treatment.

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
(`framing.member`); studs, joists and rafters sit over one another at about 590mm centres.

What aicad checks: each nail joint (its members touch, the nails reach 8d into the second member and fit the contact
at Eurocode 5's spacings), each birdsmouth (a third of the rafter's depth at most) and trim (one piece, bearing on
what it is cut to); the rafters, a joist, the ridge and the door header as beams (bending, shear, sag and an
overhang's tip), the ridge under the end rafters' tops (on its short overhangs past the gables' posts: the end rafters
bear on it as on a beam) and the header under the ridge post's reaction, each read from the model
(`framing.reaction`), and each rafter's notches at its plate (the birdsmouth and the heel over the sheathing, the
deeper governing) for notch shear (EN 1995-1-1 6.5.2); the ceiling ties' nails against the inner rafter pairs'
thrust (`framing.thrust`, `framing.nails_hold`); each rafter's uplift under the wind, down through its hurricane tie,
the stud under it and that stud's ties to both plates; each sheet's nails landing in the framing, and each wall's
racking under the wind (method A), each sheathed run's ends held down to the sole by stud ties (two SSPs at each end
of a gable's runs); no two members share volume; every member is a stock section and length. What it does not check:
the fixings below the sole plate (to the floor and the base), the roof as a diaphragm.

    uv run aicad build parts/shed.py --root examples/shed
    uv run aicad export parts/shed.py --root examples/shed --format fab"""
import math

from aicad import Angle, Assembly, Length, build_order, deg, framing_rules, kPa, m, mm, step_note
from aicad.cards import timber
from aicad.kits import framing

BEARER = JOIST = RAFTER = timber.metric(47, 100)
STUD = timber.metric(47, 75)
RIDGE = timber.metric(47, 150)
HEADER = timber.metric(75, 100)
T, W = 47.0, 75.0  # the wall framing's thickness and depth (mm)
D = 100.0  # the joists' and rafters' depth (mm)
BEARING = 65.0  # a rafter's seat on its plate, from its outside face: the seat's inner end 10mm short of the plate's
# inside face, so that with the wall's sheathing (`SHEATHING`) the birdsmouth stays within a third of the rafter's
# depth; its heel (plumb cut) is the sheathing's outside face
SHEATHING = "OSB/3 9"  # the walls' sheathing: 9mm OSB/3, nailed with 2.65 x 50mm nails
SHEET_NAILS = "2.65x50"
EDGE_NAILS = 150.0  # the sheets' perimeter nail spacing (mm), the usual; the door gable's at 100 (`GableWall`)
WIND = 1.0  # kPa: the wind's net horizontal pressure on a wall or gable, windward and leeward (EN 1991-1-4 for an
# exposed inland UK site: a peak velocity pressure about 0.8kPa at 3m, times about 0.8 + 0.5, with the 0.85 lack of
# correlation), and the net uplift on the roof
CENTRES = 600.0  # the most a stud, joist or rafter's centre lies from the next (mm)
SMALL, LARGE = "3.35x75", "3.75x90"  # the nails


def at(*c):
    """A point (x, y, z) in mm as lengths."""
    return tuple(v * mm for v in c)


def _anchors(side: str, j: int, ends: tuple) -> tuple:
    """`(face, (rafter tie's shift, stud tie's shift))`: the face of side wall `side`'s top plate the anchors at
    centre `j` go on and how far along it (mm) each one's plate leg moves from the rafter's and stud's centre. Inside
    the wall the two legs sit either side of the centre (a ceiling tie is on the rafter's +x side, so the hurricane
    tie's plate leg goes -x); at a corner (`ends`), where the gable wall abuts the plate's inside, on the outside,
    both toward the shed's middle past the end rafter's tail, the stud tie's beyond the hurricane tie's."""
    h25a, ssp = framing_rules.ANCHORS["H2.5A"], framing_rules.ANCHORS["SSP"]
    inside = 1 if side == "l" else -1
    if j not in ends:
        return (0, inside, 0), (-(h25a.legs[1][0] / 2 + 1), ssp.legs[1][0] / 2 + 1)
    toward = 1 if j == ends[0] else -1
    first = T / 2 + h25a.legs[1][0] / 2 + 1
    return (0, -inside, 0), (toward * first, toward * (first + h25a.legs[1][0] / 2 + 1 + ssp.legs[1][0] / 2))


def centres(start: float, end: float, most: float = CENTRES) -> list:
    """Evenly spaced centres from `start` to `end` (mm), at most `most` apart."""
    n = max(1, math.ceil((end - start) / most - 1e-9))
    return [start + (end - start) * i / n for i in range(n + 1)]


def sheets_along(lo: float, hi: float, studs: list) -> list:
    """`[(x0, x1)]`: sheathing from `lo` to `hi` (mm along a wall) cut into sheets no wider than an OSB sheet's
    1220mm, each joint on a stud's centre (`studs`)."""
    widest = framing_rules.SHEETS[SHEATHING].size[0]
    out, at = [], lo
    while hi - at > 1e-6:
        if hi - at <= widest:
            out.append((at, hi))
            break
        joint = max(x for x in studs if at < x <= at + widest)
        out.append((at, joint))
        at = joint
    return out


def _framed_first(wall) -> list:
    """A wall panel's build order (`build_order(order=)`): its members from the bottom up (the sole, the studs, the
    top plate), its anchors, then its sheets, nailed on over the frame while it lies flat."""
    kids = list(wall.__dict__.get("_children", {}).values())
    members = sorted((c for c in kids if isinstance(c, framing.Member)),
                     key=lambda c: min(c.__dict__["_framing"][0][2], c.__dict__["_framing"][1][2]))
    return (members + [c for c in kids if isinstance(c, framing.Anchor)]
            + [c for c in kids if isinstance(c, framing.Sheet)])


def _sheathe(wall, ranges: list, side: int, height: float, spacing: float) -> None:
    """Nail sheets over `ranges` of `wall`'s outside face (its own y = `side` x W/2, out along `side`), sole to top
    plate, and export each (`sheet_<k>`: the rafters are notched around the side walls')."""
    y = side * W / 2
    for k, (x0, x1) in enumerate(ranges):
        sheet = framing.sheet(at(x0, y, 0), at(x1, y, height), out=(0, side, 0), spec=SHEATHING, nails=SHEET_NAILS,
                              spacing=spacing * mm)
        setattr(wall, f"sheet_{k}", sheet)
        wall.port(f"sheet_{k}", sheet)


class Floor(Assembly):
    """The floor: three bearers on the ground and the joists skew-nailed across them. Its joists are exported for the
    walls' soles to be nailed into."""

    length: Length = 3 * m
    width: Length = 2.4 * m

    def build(self):
        L, B = self.length.value, self.width.value
        for i, y in enumerate((200.0, B / 2, B - 200.0)):
            setattr(self, f"bearer_{i}", framing.member(at(0, y, D / 2), at(L, y, D / 2), spec=BEARER, up=(0, 0, 1)))
        for j, x in enumerate(centres(T / 2, L - T / 2)):
            joist = framing.member(at(x, 0, 1.5 * D), at(x, B, 1.5 * D), spec=JOIST, up=(0, 0, 1))
            setattr(self, f"joist_{j}", joist)
            self.port(f"joist_{j}", joist)
            for i in range(3):
                setattr(self, f"jb_{j}_{i}", framing.nail(joist, getattr(self, f"bearer_{i}"), size=LARGE, skew=True,
                                                          reason="a joist on its bearer"))

    def checks(self):
        yield from framing.checks(self)
        xs = centres(T / 2, self.length.value - T / 2)
        yield framing.span(getattr(self, f"joist_{len(xs) // 2}"), supports=[self.bearer_0, self.bearer_1,
                                                                             self.bearer_2],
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
        self.sole = framing.member(at(0, 0, T / 2), at(L, 0, T / 2), spec=STUD, up=(0, 1, 0))
        self.top = framing.member(at(0, 0, H - T / 2), at(L, 0, H - T / 2), spec=STUD, up=(0, 1, 0))
        self.port("sole", self.sole)
        self.port("top", self.top)
        xs = centres(T / 2, L - T / 2)
        ends = (0, len(xs) - 1)
        for j, x in enumerate(xs):
            stud = framing.member(at(x, 0, T), at(x, 0, H - T), spec=STUD, up=(0, 1, 0))
            setattr(self, f"stud_{j}", stud)
            self.port(f"stud_{j}", stud)
            end = j in ends  # 10d from the plates' ends: pre-drilled
            setattr(self, f"ss_{j}", framing.nail(self.sole, stud, size=LARGE, predrill=end))
            setattr(self, f"ts_{j}", framing.nail(self.top, stud, size=LARGE, predrill=end))
            # inside the wall, the plate's leg beside the rafter's hurricane tie's (`Shed._roof`); a corner stud's
            # outside (the gable wall abuts its inside), past the end rafter's tail and its tie
            face, shift = _anchors(self.side, j, ends)
            setattr(self, f"st_{j}", framing.tie(stud, self.top, anchor="SSP", face=face,
                                                 offset=(0 * mm, shift[1] * mm)))
            setattr(self, f"sb_{j}", framing.tie(stud, self.sole, anchor="SSP", face=face))
        # sheathed on its outside face, sole to top plate: what resists racking (`Shed.checks`)
        out = -1 if self.side == "l" else 1
        _sheathe(self, sheets_along(0.0, L, xs), out, H, EDGE_NAILS)
        for j in ends:  # a corner stud's ties are on the outside face, under the sheathing
            for tie in (f"st_{j}", f"sb_{j}"):
                for leg in ("anchor", "leg"):
                    self.allow("parts-overlap", on=getattr(self, f"{tie}_{leg}"),
                               reason="the sheathing is nailed on over the stud tie's 1.2mm leg")

    def checks(self):
        yield from framing.checks(self)
        yield step_note(self.sole, "frame the wall flat on the floor deck, sheathe it, then stand it up")
        yield step_note(self.sheet_0, "nail the sheets on round their edges while the frame lies flat, square to it")
        yield build_order(self, order=_framed_first(self))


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
    outside = 1  # the side of its own y its sheathing goes on (`FrontGable`, `BackGable`)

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
        studs = []
        for k, x in enumerate(xs):
            stud = framing.member(at(x, 0, T), at(x, 0, H - T), spec=STUD, up=(0, 1, 0))
            setattr(self, f"stud_{k}", stud)
            studs.append(stud)
            end = k in (0, len(xs) - 1)
            setattr(self, f"ss_{k}", framing.nail(self.sole, stud, size=LARGE, predrill=end))
            setattr(self, f"ts_{k}", framing.nail(self.top, stud, size=LARGE, predrill=end))
        self.port("stud_0", studs[0])
        self.port("stud_end", studs[-1])
        if door:
            self.jl = framing.nail(self.jack_l, studs[1], nails=4, size=SMALL, reason="the jack to its king")
            self.jr = framing.nail(self.jack_r, studs[2], nails=4, size=SMALL)
            self.sjl = framing.nail(self.sole, self.jack_l, size=LARGE)
            self.sjr = framing.nail(self.sole, self.jack_r, size=LARGE)
            self.hl = framing.nail(studs[1], self.header, nails=3, size=SMALL, reason="the king into the header's "
                                                                                     "end")
            self.hr = framing.nail(studs[2], self.header, nails=3, size=SMALL)
            for name in ("header", "jack_l", "jack_r"):  # the header's span check reads it on its jacks
                self.port(name, getattr(self, name))
            # sheathed either side of the door, its edge nails closer: two narrow panels resist the racking
            ranges, spacing = [(0.0, mid - half), (mid + half, Lg)], 100.0
        else:
            ranges, spacing = sheets_along(0.0, Lg, xs), EDGE_NAILS
        _sheathe(self, ranges, self.outside, H, spacing)
        # hold-downs: each sheathed run's ends tied down to the sole against the racking's uplift (`Shed.checks`): an
        # SSP on each face of a corner stud (the outside one under the sheathing), and one on the inside of each king
        # and jack stud beside the door
        inside, outside = (0, -self.outside, 0), (0, self.outside, 0)
        holds = [(studs[0], (inside, outside), 0.0), (studs[-1], (inside, outside), 0.0)]
        if door:  # a king's and its jack's plate legs (60mm along the sole) set apart either side of their 47mm faces
            apart = framing_rules.ANCHORS["SSP"].legs[1][0] / 2 - T / 2 + 1
            holds += [(studs[1], (inside,), -apart), (self.jack_l, (inside,), apart),
                      (studs[2], (inside,), apart), (self.jack_r, (inside,), -apart)]
        for k, (stud, faces, shift) in enumerate(holds):
            for i, face in enumerate(faces):
                setattr(self, f"hd_{k}_{i}", framing.tie(stud, self.sole, anchor="SSP", face=face,
                                                         offset=(0 * mm, shift * mm),
                                                         reason="holds the sheathed run's end down"))
                if face == outside:
                    for leg in ("anchor", "leg"):
                        self.allow("parts-overlap", on=getattr(self, f"hd_{k}_{i}_{leg}"),
                                   reason="the sheathing is nailed on over the stud tie's 1.2mm leg")

    def checks(self):
        yield from framing.checks(self)
        yield step_note(self.sole, "frame the wall flat on the floor deck, sheathe it, then stand it up")
        yield step_note(self.sheet_0, "nail the sheets on round their edges while the frame lies flat, square to it")
        yield build_order(self, order=_framed_first(self))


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
    eaves: Length = 150 * mm  # the rafters' tails past the walls, on plan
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
        self._roof(L, B, top)

    # --- the walls: panels on the floor, nailed down and to each other ----------------------------------------------

    def _walls(self, L, B, floor):
        last = len(self._xs()) - 1
        for side, y in (("l", W / 2), ("r", B - W / 2)):
            kind = LeftWall if side == "l" else RightWall
            wall = kind(length=self.length, height=self.wall).at(0 * mm, y * mm, floor * mm)
            setattr(self, f"{side}_wall", wall)
            for j in range(len(self._xs())):
                setattr(self, f"{side}_sj_{j}", framing.nail(wall.sole, getattr(self.floor, f"joist_{j}"),
                                                             size=LARGE, predrill=j in (0, last)))
        span = (B - 2 * W) * mm  # the gable walls between the side walls: their own x along the shed's y
        for g, x in (("f", W / 2), ("k", L - W / 2)):
            kind = FrontGable if g == "f" else BackGable
            wall = kind(length=span, height=self.wall, door=self.door if g == "f" else 0 * mm).at(
                x * mm, W * mm, floor * mm, turn=90 * deg)
            setattr(self, f"{g}_wall", wall)
            j = 0 if g == "f" else last
            setattr(self, f"{g}_sj", framing.nail(wall.sole, getattr(self.floor, f"joist_{j}"), nails=6, size=LARGE))
            # the corners: the gable's end studs nailed to the side walls' end studs
            setattr(self, f"{g}_cl", framing.nail(wall.stud_0, getattr(self.l_wall, f"stud_{j}"), nails=4,
                                                  size=SMALL))
            setattr(self, f"{g}_cr", framing.nail(wall.stud_end, getattr(self.r_wall, f"stud_{j}"), nails=4,
                                                  size=SMALL))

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
        tail = -self.eaves.value
        for j, x in enumerate(self._xs()):
            for side, sign, plate in (("l", 1, self.l_wall.top), ("r", -1, self.r_wall.top)):
                ys = (tail, mid) if sign > 0 else (B - tail, mid)
                a = at(x, ys[0], bottom(tail) + rise)
                b = at(x, ys[1], bottom(mid) + rise)
                rafter = framing.member(a, b, spec=RAFTER, up=(0, 0, 1))
                name = f"{side}_rafter_{j}"
                setattr(self, name, rafter)
                setattr(self, f"{side}_bm_{j}", framing.notch(rafter, onto=plate, reason="a birdsmouth on the "
                                                                                       "wall plate"))
                # the heel at the sheathing's face: the rafter notched around each sheet its tail crosses
                wall = getattr(self, f"{side}_wall")
                for k, (x0, x1) in enumerate(sheets_along(0.0, L, self._xs())):
                    if x0 < x + T / 2 and x1 > x - T / 2:
                        setattr(self, f"{side}_bs_{j}_{k}", framing.notch(rafter, onto=getattr(wall, f"sheet_{k}"),
                                                                          reason="its heel over the sheathing"))
                setattr(self, f"{side}_rr_{j}", framing.trim(rafter, to=self.ridge))
                setattr(self, f"{side}_rp_{j}", framing.nail(rafter, plate, size=LARGE, skew=True))
                # a hurricane tie on the rafter's -x side (a ceiling tie sits on its +x side), its leg on the plate's
                # inside face
                face, shift = _anchors(side, j, (0, len(self._xs()) - 1))
                setattr(self, f"{side}_ht_{j}", framing.tie(rafter, plate, anchor="H2.5A", face=face,
                                                            a_face=(-1, 0, 0), reason="holds the roof down",
                                                            offset=(0 * mm, shift[0] * mm)))
                if j in (0, len(self._xs()) - 1):  # at a corner its plate leg is on the outside, under the sheathing
                    self.allow("parts-overlap", on=getattr(self, f"{side}_ht_{j}_leg"),
                               reason="the sheathing is nailed on over the hurricane tie's 1.2mm leg")
            setattr(self, f"rl_{j}", framing.nail(self.ridge, getattr(self, f"l_rafter_{j}"), size=LARGE,
                                                  predrill=j in (0, len(self._xs()) - 1),
                                                  reason="through the ridge into the rafter's plumb cut"))
            setattr(self, f"rr_{j}", framing.nail(getattr(self, f"r_rafter_{j}"), self.ridge, size=LARGE, skew=True,
                                                  reason="its pair's nails come through the ridge"))
        # ceiling ties at plate level beside the inner rafters, nailed to both of a pair
        for j, x in enumerate(self._xs()[1:-1], start=1):
            tie = framing.member(at(x + T, 10, top + W / 2), at(x + T, B - 10, top + W / 2), spec=STUD, up=(0, 0, 1))
            setattr(self, f"tie_{j}", tie)
            setattr(self, f"tl_{j}", framing.nail(tie, getattr(self, f"l_rafter_{j}"), nails=3, size=SMALL))
            setattr(self, f"tr_{j}", framing.nail(tie, getattr(self, f"r_rafter_{j}"), nails=3, size=SMALL))
        # the gables: studs from each gable's top plate up to the end rafters, and a post under the ridge
        for g, j in (("f", 0), ("k", len(self._xs()) - 1)):
            x = W / 2 if g == "f" else L - W / 2
            plate = getattr(self, f"{g}_wall").top
            for k, (y, under) in enumerate(((mid / 2 + T, f"l_rafter_{j}"), (mid, "ridge"),
                                            (B - mid / 2 - T, f"r_rafter_{j}"))):
                stud = framing.member(at(x, y, top), at(x, y, ridge_top + 100), spec=STUD, up=(1, 0, 0))
                setattr(self, f"{g}_gable_{k}", stud)
                over = getattr(self, under)
                setattr(self, f"{g}_gt_{k}", framing.trim(stud, to=over))
                setattr(self, f"{g}_gb_{k}", framing.nail(stud, plate, size=LARGE, skew=True))
                setattr(self, f"{g}_gr_{k}", framing.nail(stud, over, size=LARGE, skew=True))

    def checks(self):
        yield from framing.checks(self)
        n = len(self._xs()) // 2
        spacing = self._xs()[1] - self._xs()[0]
        last = len(self._xs()) - 1
        roof = dict(dead=0.3 * kPa, imposed=0.6 * kPa)
        middle = framing.span(getattr(self, f"l_rafter_{n}"), supports=[self.l_wall.top, self.ridge],
                              spacing=spacing * mm, **roof)
        yield middle
        # an inner rafter pair is tied at plate level: the ceiling tie's nails carry its thrust (every inner rafter
        # is alike, so the middle one's)
        for j in range(1, last):
            for side in ("l", "r"):
                yield framing.nails_hold(getattr(self, f"t{side}_{j}"), shear=framing.thrust(middle))
        # an end rafter (half a bay of roof, to the gable's face) has no ceiling tie, but its top bears on the ridge
        # right over the gable's post: the ridge carries it as a beam would (ridge="beam"), so it pushes out no
        # thrust and its top's reaction goes down the post
        share = spacing / 2 + T / 2
        ends = {}
        for j in (0, last):
            for side in ("l", "r"):
                rafter = getattr(self, f"{side}_rafter_{j}")
                top = getattr(self, f"{side}_wall").top
                e = framing.span(rafter, supports=[top, self.ridge], spacing=share * mm, ridge="beam", **roof)
                ends[side, j] = e
                yield e
        # the ridge board on the gables' posts: its own weight over the 2.9m between them, and the end rafter pairs'
        # tops, which land just outside the posts, on its short overhangs (the inner pairs lean on each other and put
        # no vertical load on it)
        ridge = framing.span(self.ridge, supports=[self.f_gable_1, self.k_gable_1], dead=0 * kPa, imposed=0 * kPa,
                             spacing=T * mm, point=[
                                 (framing.reaction(ends["l", j], at=self.ridge)
                                  + framing.reaction(ends["r", j], at=self.ridge), getattr(self, f"l_rafter_{j}"))
                                 for j in (0, last)])
        yield ridge
        # the door's header carries the ridge's post, through the gable's top plate
        gable = self.f_wall
        yield framing.span(gable.header, supports=[gable.jack_l, gable.jack_r], dead=0 * kPa, imposed=0 * kPa,
                           spacing=T * mm, point=[(framing.reaction(ridge, at=self.f_gable_1), self.f_gable_1)])
        for j in range(len(self._xs())):  # every rafter, down to the floor through the stud under it
            for side in ("l", "r"):
                wall = getattr(self, f"{side}_wall")
                top, stud, sole = wall.top, getattr(wall, f"stud_{j}"), wall.sole
                yield framing.uplift(getattr(self, f"{side}_rafter_{j}"), supports=[top, self.ridge],
                                     wind=WIND * kPa, dead=0.3 * kPa, spacing=spacing * mm,
                                     path=[(top, stud), (stud, sole)])
        # racking: the wind on a gable end carried by the two side walls, on a side by the two gables
        rafters = [getattr(self, f"{s}_rafter_{j}") for s in ("l", "r") for j in range(len(self._xs()))]
        end_face = [self.f_wall, self.l_wall, self.r_wall, self.f_gable_0, self.f_gable_1, self.f_gable_2,
                    self.l_rafter_0, self.r_rafter_0, self.ridge]
        side_face = [self.l_wall, *rafters[:len(self._xs())], self.ridge]
        for wall in (self.l_wall, self.r_wall):
            yield framing.racking(wall, wind=WIND * kPa, face=end_face, shared=2)
        for wall in (self.f_wall, self.k_wall):
            yield framing.racking(wall, wind=WIND * kPa, face=side_face, shared=2)
        # the erection order (planned: each part goes on after what it stands on): the floor, the walls stood up on
        # it, then the roof
        yield build_order(self)


__main_part__ = Shed
