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
  near the end of the member they go through are pre-drilled (Eurocode 5's end distance). Assumed: no screws, bolts
  or framing anchors.
- Loads (assumed, typical UK): the roof's dead load 0.3kPa (felt on 11mm OSB) and snow 0.6kPa on plan; the floor's
  0.25kPa dead and 1.5kPa imposed (EN 1991-1-1's domestic floor).
- Not modelled: the floor deck, the cladding and roof sheathing, the door, windows, felt, fixings to the ground or a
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
what it is cut to); a rafter and a joist as beams (bending against C16's design strength, sag against
span/300); no two members share volume; every member is a stock section and length. What it does not check: racking
(the cladding or sheathing braces the walls), uplift (fixings to the base), the nails' capacity under the loads, the
notched rafter's shear at its seat.

    uv run aicad build parts/shed.py --root examples/shed
    uv run aicad export parts/shed.py --root examples/shed --format fab"""
import math

from aicad import Angle, Assembly, Length, deg, kPa, m, mm
from aicad.cards import timber
from aicad.kits import framing

BEARER = JOIST = RAFTER = timber.metric(47, 100)
STUD = timber.metric(47, 75)
RIDGE = timber.metric(47, 150)
HEADER = timber.metric(75, 100)
T, W = 47.0, 75.0  # the wall framing's thickness and depth (mm)
D = 100.0  # the joists' and rafters' depth (mm)
BEARING = 75.0  # a rafter's seat on its plate: the birdsmouth's heel at the plate's inside face
CENTRES = 600.0  # the most a stud, joist or rafter's centre lies from the next (mm)
SMALL, LARGE = "3.35x75", "3.75x90"  # the nails


def at(*c):
    """A point (x, y, z) in mm as lengths."""
    return tuple(v * mm for v in c)


def centres(start: float, end: float, most: float = CENTRES) -> list:
    """Evenly spaced centres from `start` to `end` (mm), at most `most` apart."""
    n = max(1, math.ceil((end - start) / most - 1e-9))
    return [start + (end - start) * i / n for i in range(n + 1)]


class Shed(Assembly):
    """The shed's frame: floor, four walls and the roof, every member a `framing.member` of C16."""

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
        self._floor(L, B)
        self._sides(L, B, floor, top)
        self._gables(L, B, floor, top)
        self._roof(L, B, top)

    # --- the floor ------------------------------------------------------------------------------------------------

    def _floor(self, L, B):
        for i, y in enumerate((200.0, B / 2, B - 200.0)):
            setattr(self, f"bearer_{i}", framing.member(at(0, y, D / 2), at(L, y, D / 2), spec=BEARER, up=(0, 0, 1)))
        for j, x in enumerate(self._xs()):
            setattr(self, f"joist_{j}", framing.member(at(x, 0, 1.5 * D), at(x, B, 1.5 * D), spec=JOIST,
                                                       up=(0, 0, 1)))
            for i in range(3):
                setattr(self, f"jb_{j}_{i}", framing.nail(getattr(self, f"joist_{j}"), getattr(self, f"bearer_{i}"),
                                                          size=LARGE, skew=True, reason="a joist on its bearer"))

    # --- the side walls (along x, the rafters' bearing) ------------------------------------------------------------

    def _sides(self, L, B, floor, top):
        for side, y in (("l", W / 2), ("r", B - W / 2)):
            sole = framing.member(at(0, y, floor + T / 2), at(L, y, floor + T / 2), spec=STUD, up=(0, 1, 0))
            plate = framing.member(at(0, y, top - T / 2), at(L, y, top - T / 2), spec=STUD, up=(0, 1, 0))
            setattr(self, f"{side}_sole", sole)
            setattr(self, f"{side}_top", plate)
            ends = (0, len(self._xs()) - 1)
            for j, x in enumerate(self._xs()):
                stud = framing.member(at(x, y, floor + T), at(x, y, top - T), spec=STUD, up=(0, 1, 0))
                setattr(self, f"{side}_stud_{j}", stud)
                end = j in ends  # 10d from the plates' ends: pre-drilled
                setattr(self, f"{side}_ss_{j}", framing.nail(sole, stud, size=LARGE, predrill=end))
                setattr(self, f"{side}_ts_{j}", framing.nail(plate, stud, size=LARGE, predrill=end))
                setattr(self, f"{side}_sj_{j}", framing.nail(sole, getattr(self, f"joist_{j}"), size=LARGE,
                                                             predrill=end))

    # --- the gable walls (along y, between the side walls) ---------------------------------------------------------

    def _gables(self, L, B, floor, top):
        y0, y1 = W, B - W
        for g, x in (("f", W / 2), ("k", L - W / 2)):
            sole = framing.member(at(x, y0, floor + T / 2), at(x, y1, floor + T / 2), spec=STUD, up=(1, 0, 0))
            plate = framing.member(at(x, y0, top - T / 2), at(x, y1, top - T / 2), spec=STUD, up=(1, 0, 0))
            setattr(self, f"{g}_sole", sole)
            setattr(self, f"{g}_top", plate)
            joist = getattr(self, f"joist_{0 if g == 'f' else len(self._xs()) - 1}")
            setattr(self, f"{g}_sj", framing.nail(sole, joist, nails=6, size=LARGE))
            if g == "f":  # the door: king and jack studs each side, a header under the top plate
                mid, half = B / 2, self.door.value / 2
                head = top - T - D  # the header's underside
                ys = [y0 + T / 2, mid - half - 1.5 * T, mid + half + 1.5 * T, y1 - T / 2]
                self.f_jack_l = framing.member(at(x, mid - half - T / 2, floor + T), at(x, mid - half - T / 2, head),
                                               spec=STUD, up=(1, 0, 0))
                self.f_jack_r = framing.member(at(x, mid + half + T / 2, floor + T), at(x, mid + half + T / 2, head),
                                               spec=STUD, up=(1, 0, 0))
                self.f_header = framing.member(at(x, mid - half - T, head + D / 2), at(x, mid + half + T, head + D / 2),
                                               spec=HEADER, up=(0, 0, 1))
            else:
                ys = centres(y0 + T / 2, y1 - T / 2)
            studs = []
            for k, y in enumerate(ys):
                stud = framing.member(at(x, y, floor + T), at(x, y, top - T), spec=STUD, up=(1, 0, 0))
                setattr(self, f"{g}_stud_{k}", stud)
                studs.append(stud)
                end = k in (0, len(ys) - 1)
                setattr(self, f"{g}_ss_{k}", framing.nail(sole, stud, size=LARGE, predrill=end))
                setattr(self, f"{g}_ts_{k}", framing.nail(plate, stud, size=LARGE, predrill=end))
            # the corners: the gable's end studs nailed to the side walls' end studs
            j = 0 if g == "f" else len(self._xs()) - 1
            setattr(self, f"{g}_cl", framing.nail(studs[0], getattr(self, f"l_stud_{j}"), nails=4, size=SMALL))
            setattr(self, f"{g}_cr", framing.nail(studs[-1], getattr(self, f"r_stud_{j}"), nails=4, size=SMALL))
            if g == "f":
                self.f_jl = framing.nail(self.f_jack_l, studs[1], nails=4, size=SMALL, reason="the jack to its king")
                self.f_jr = framing.nail(self.f_jack_r, studs[2], nails=4, size=SMALL)
                self.f_sjl = framing.nail(sole, self.f_jack_l, size=LARGE)
                self.f_sjr = framing.nail(sole, self.f_jack_r, size=LARGE)
                self.f_hl = framing.nail(studs[1], self.f_header, nails=3, size=SMALL, reason="the king into the "
                                                                                              "header's end")
                self.f_hr = framing.nail(studs[2], self.f_header, nails=3, size=SMALL)

    # --- the roof ---------------------------------------------------------------------------------------------------

    def _roof(self, L, B, top):
        a = math.radians(self.pitch.value)
        tan, cos = math.tan(a), math.cos(a)
        mid = B / 2

        def bottom(y):  # the rafters' underside over the left half: its heel at the plate's inside face
            return top + (y - BEARING) * tan

        rise = D / 2 / cos  # the centreline above the underside, plumb
        ridge_top = bottom(mid - T / 2) + D / cos  # flush with the rafters' tops at its faces
        self.ridge = framing.member(at(0, mid, ridge_top - RIDGE.width.value / 2),
                                    at(L, mid, ridge_top - RIDGE.width.value / 2), spec=RIDGE, up=(0, 0, 1))
        tail = -self.eaves.value
        for j, x in enumerate(self._xs()):
            for side, sign, plate in (("l", 1, self.l_top), ("r", -1, self.r_top)):
                ys = (tail, mid) if sign > 0 else (B - tail, mid)
                a = at(x, ys[0], bottom(tail) + rise)
                b = at(x, ys[1], bottom(mid) + rise)
                rafter = framing.member(a, b, spec=RAFTER, up=(0, 0, 1))
                name = f"{side}_rafter_{j}"
                setattr(self, name, rafter)
                setattr(self, f"{side}_bm_{j}", framing.notch(rafter, onto=plate, reason="a birdsmouth on the "
                                                                                       "wall plate"))
                setattr(self, f"{side}_rr_{j}", framing.trim(rafter, to=self.ridge))
                setattr(self, f"{side}_rp_{j}", framing.nail(rafter, plate, size=LARGE, skew=True))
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
            plate = getattr(self, f"{g}_top")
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
        yield framing.span(getattr(self, f"l_rafter_{n}"), supports=[self.l_top, self.ridge], dead=0.3 * kPa,
                           imposed=0.6 * kPa, spacing=spacing * mm)
        yield framing.span(getattr(self, f"joist_{n}"), supports=[self.bearer_0, self.bearer_1, self.bearer_2],
                           dead=0.25 * kPa, imposed=1.5 * kPa, spacing=spacing * mm, on_plan=False)


__main_part__ = Shed
