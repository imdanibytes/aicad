"""A 30m steel truss footbridge: two Warren trusses of round hollow sections, welded, with cross girders, top struts
and plan bracing between them, a timber deck on the cross girders, and four bearings: aicad's scale example (a large
object of many repeated members, 566 parts).

    uv run aicad build examples/bridge
    uv run aicad build examples/bridge -o span=6m          # two panels: a quick loop

Intake:
- Purpose: a footbridge for people and bicycles over a 30m gap (assumed: the user asked for "a truss bridge" to test
  scale; a footbridge is the truss bridge most often built in steel tube, and 30m is a common span for one).
- Size: a 30m span between bearings (`span`, rounded to whole 3m panels), 3m deep and 3m wide between the trusses'
  centres (assumed: depth about a tenth of the span; the width leaves a 2.5m deck and 2.5m headroom under the top
  struts); a 2.5m wide deck.
- Loads: EN 1991-2 5.3.2.1's crowd on a footbridge, 2.0 + 120 / (L + 30) = 4.0kN/m² (from memory, unread); the
  steel's and the deck's own weight; EN 1990 A2's partial factors, 1.35 on both (from memory). No wind, no
  vehicle, no fatigue, no dynamic crowd (see what it does not check).
- Process and material: every steel member an S355J2H hot finished circular hollow section (EN 10210-2's sizes,
  `tube_rules.STRUCTURAL_CHS`), cut and coped (`weld.cope`) and fillet welded all round; the deck sawn C16 (the
  timber card's EN 336 sizes) nailed together; the bearings bought.

Options considered:
1. A Warren through truss (box truss) of round hollow sections, top and bottom chords braced in plan. Chosen: every
   node is held both ways (the top chords by the top struts and plan bracing, so no U-frame reading is needed), a
   Warren has a third fewer web members than a Pratt with verticals, and round tube is what the weld kit copes and
   `weld.frame_checks` reads.
2. A Pratt truss of rolled sections (verticals in compression, diagonals in tension), bolted gussets. Rolled I, angle
   and channel sections and bolted gusset plates are not in aicad (the weld kit's members are round), so it could
   not be checked.
3. A half-through (pony) truss, no top bracing. Lighter, but its top chords' stability rests on U-frames (EN 1993-2
   6.3.4.2) which aicad does not read; the box truss's buckling lengths are plain node-to-node.

Pieces: the steelwork (`Truss`: 4 chords, 40 diagonals, 11 cross girders, 10 top struts, 19 plan braces: 84 tubes,
160 copes, each a welded joint, a 2mm vent drilled into every closed tube); the deck (`Deck`: 50 stringers 75 x
225mm on the girders, 192 boards 47 x 150mm across them, 960 nailings of 2 nails); four elastomeric bearings.

How it is laid out: the bottom nodes every 3m from the bearings, the top nodes half a panel on; each pair of
diagonals meets a chord as a gap K-joint with a 20mm gap between their toes (EN 1993-1-8 7.4: at least the two walls),
their axes meeting `E` (about 31mm) beyond the chord's axis (within EN 1993-1-8 5.1.5's 0.25 d0, from memory); the
cross girders sit on the chords' sides at the bottom nodes and the top struts at the top nodes; one plan brace a bay,
alternating, coped onto the girders (and the struts) 400mm in from the chords, clear of the diagonals' welds.

What aicad checks (`Bridge.checks`): every cope touches its chord and leaves no stub, its weld's length and its
dihedrals (the narrowest about 63deg at a diagonal's toe); every tube vented; the steelwork as a space frame of
rigidly welded tubes (`weld.frame_checks`) pinned at one bearing, sliding at the others: each case's tubes within
yield (the worst 140MPa, a diagonal's end bending at its eccentric node, of 355MPa), the struts against EN 1993-1-1
6.3.1 buckling (curve a, gamma_M1 1.1 as EN 1993-2 asks; the worst a diagonal at 111kN of 320kN), the mid-span sag
under the crowd (15mm against span/360, 83mm), the first vertical frequency over 5Hz (7.7Hz: EN 1990 A2.4.3.2 asks
a comfort check under 5Hz); each nailing (EC5 spacings, edge and end distances, penetration); the middle stringer's bending, shear and sag
(`framing.span_ok`, EN 1995-1-1); the steel's mass
(8.4t, 281kg a metre, under 350: the two-panel bridge, all ends, reads 300). The members are the lightest of the listed sizes the checks and the joints' geometry allow: the chords stay
219.1mm so the girders (139.7mm) and the diagonals fit side by side round them; 219.1 x 10 chords, 114.3 x 6.3
diagonals and 139.7 x 8 end diagonals read 120MPa and 115kN of 393kN (9.9t).

What it does not check: the joints' own resistance (EN 1993-1-8 7.4's chord face failure and punching shear of a
CHS K-joint), the welds' throats, fatigue, wind and the lateral frequency, a crowd's dynamic response, the boards in
bending and the stringers other than the middle one, the bearings' capacity and seating (a round chord on a flat
pad: a real chord has a welded bearing plate) and the abutments; the parapets (a footbridge needs a 1.15m to 1.4m infill parapet) are not modelled. The chords are one
30.5m length each: a real one is spliced (a butt weld or a bolted flange) to ship in halves. The fillet welds are
not bodies (`BEADS`: each bead costs a boolean of about 1.2s on these tubes, two minutes on the bridge)."""
import math

from aicad import Assembly, Box, Hz, Length, Part, check, kg, kN, kPa, mass, mm
from aicad.cards import timber
from aicad.kits import framing, weld

PANEL, DEPTH, WIDTH = 3000.0, 3000.0, 3000.0  # a panel's length, the trusses' depth and their spacing (centres)
OVER = 250.0  # the bottom chords past the end nodes, over the bearings
BEADS = False  # each cope's fillet as a body
GAP = 20.0  # the least gap between two braces' toes on a chord (EN 1993-1-8: at least t1 + t2)

# S355 hot finished circular hollow sections, EN 10210-2 (OD, wall), mm
CHORD = (219.1, 8.0)
END_DIAGONAL = (139.7, 6.3)
DIAGONAL = (114.3, 5.0)
GIRDER = (139.7, 8.0)
STRUT = (114.3, 5.0)
PLAN = (76.1, 4.0)

# the deck: C16 stringers on the cross girders, boards across them, nailed (75 x 225 stringers: 75 x 200 read 103% in
# bending under a short span's 5kPa crowd)
STRINGER, BOARD = timber.metric(75, 225), timber.metric(47, 150)
LINES = (-1125.0, -562.5, 0.0, 562.5, 1125.0)  # the stringers across the deck (y)
DECK_WIDTH, BOARD_GAP = 2500.0, 6.0  # the boards' length across, the gap between boards (drainage)
NAIL = "3.75x90"
BEARING = (300.0, 200.0, 41.0)  # an elastomeric bearing's plan, along and across the chord, and height (typical)


def eccentricity(r0: float, r1: float, r2: float) -> float:
    """The noding eccentricity e (mm, beyond the chord's axis away from its braces) that leaves `GAP` between the
    toes of two braces of radii `r1` and `r2` on a chord of radius `r0` (a gap K-joint)."""
    e = 0.0
    for _ in range(60):
        tan = (DEPTH + 2 * e) / (PANEL / 2)
        sin = tan / math.hypot(1, tan)
        gap = 2 * (r0 + e) / tan - (r1 + r2) / sin
        if gap >= GAP:
            return e
        e += 1.0
    raise ValueError("no eccentricity up to 60mm leaves the gap")


E = eccentricity(CHORD[0] / 2, END_DIAGONAL[0] / 2, DIAGONAL[0] / 2)
SHIFT = E / ((DEPTH + 2 * E) / (PANEL / 2))  # how far along a chord a brace's axis crosses it from the node


GAMMA_G, GAMMA_Q = 1.35, 1.35  # EN 1990 Table A2.4(B): permanent, and pedestrian traffic on a bridge


def crowd_load(span_m: float) -> float:
    """EN 1991-2 5.3.2.1's crowd on a footbridge (kN/m^2): 2.0 + 120 / (L + 30), at least 2.5 and at most 5.0."""
    return min(5.0, max(2.5, 2.0 + 120 / (span_m + 30)))


def p(x, y, z):
    return (x * mm, y * mm, z * mm)


def tube(a, b, size, **kw):
    return weld.tube(p(*a), p(*b), od=size[0] * mm, wall=size[1] * mm, **kw)


class Truss(Assembly):
    """The steelwork: two trusses (each a top and a bottom chord and its diagonals), the cross girders at the bottom
    nodes, the top struts at the top nodes and the plan bracing between them, every joint a cope, welded."""

    span: Length = 30000 * mm  # rounded to whole panels

    def build(self):
        n = round(self.span.value / PANEL)
        span = n * PANEL
        sides = (WIDTH / 2, -WIDTH / 2)
        bottom = [i * PANEL for i in range(n + 1)]  # the bottom nodes, the bearings under the first and last
        top = [i * PANEL + PANEL / 2 for i in range(n)]
        # 1. the chords, left and right
        self.bottom_chords = [tube((-OVER, y, 0), (span + OVER, y, 0), CHORD) for y in sides]
        self.top_chords = [tube((top[0] - PANEL / 2 + 200, y, DEPTH), (top[-1] + PANEL / 2 - 200, y, DEPTH), CHORD)
                           for y in sides]
        # 2. the diagonals of each truss, up from each bottom node and down to the next, each coped onto both chords
        diagonals = []
        for side, y in enumerate(sides):
            for i in range(n):
                for up in (True, False):
                    lo = bottom[i] + SHIFT if up else bottom[i + 1] - SHIFT
                    hi = top[i] - SHIFT if up else top[i] + SHIFT
                    size = END_DIAGONAL if (i == 0 and up) or (i == n - 1 and not up) else DIAGONAL
                    diagonals.append(tube((lo, y, 0), (hi, y, DEPTH), size))
        self.diagonals = diagonals
        self.diagonal_feet = [weld.cope(d, onto=self.bottom_chords[k // (2 * n)], vent=True, beads=BEADS)
                              for k, d in enumerate(self.diagonals)]
        self.diagonal_heads = [weld.cope(d, onto=self.top_chords[k // (2 * n)], beads=BEADS)
                               for k, d in enumerate(self.diagonals)]
        # 3. the cross girders at the bottom nodes and the top struts at the top nodes, coped onto the chords
        self.girders = [tube((x, sides[0], 0), (x, sides[1], 0), GIRDER) for x in bottom]
        self.girder_ends = [weld.cope(g, onto=c, vent=c is self.bottom_chords[0], beads=BEADS)
                            for g in self.girders for c in self.bottom_chords]
        self.struts = [tube((x, sides[0], DEPTH), (x, sides[1], DEPTH), STRUT) for x in top]
        self.strut_ends = [weld.cope(s, onto=c, vent=c is self.top_chords[0], beads=BEADS)
                           for s in self.struts for c in self.top_chords]
        # 4. the plan bracing: one diagonal a bay, between the girders (and the struts), alternating
        inset = WIDTH / 2 - 400
        self.bottom_braces = [tube((bottom[i], inset * (-1) ** i, 0), (bottom[i + 1], -inset * (-1) ** i, 0), PLAN)
                              for i in range(n)]
        self.bottom_brace_ends = [weld.cope(b, onto=g, vent=g is self.girders[i], beads=BEADS)
                                  for i, b in enumerate(self.bottom_braces)
                                  for g in (self.girders[i], self.girders[i + 1])]
        self.top_braces = [tube((top[i], inset * (-1) ** i, DEPTH), (top[i + 1], -inset * (-1) ** i, DEPTH), PLAN)
                           for i in range(n - 1)]
        self.top_brace_ends = [weld.cope(b, onto=s, vent=s is self.struts[i], beads=BEADS)
                               for i, b in enumerate(self.top_braces) for s in (self.struts[i], self.struts[i + 1])]
        # the deck's middle stringer's two girders, for its span check
        self.port("seat_a", self.girders[n // 2])
        self.port("seat_b", self.girders[n // 2 + 1])

    def checks(self):
        yield from weld.checks(self)


class Deck(Assembly):
    """The deck: a C16 stringer on each line, panel by panel, standing on the cross girders; boards across them,
    each nailed to every stringer."""

    span: Length = 30000 * mm

    def build(self):
        n = round(self.span.value / PANEL)
        seat = GIRDER[0] / 2  # the stringers stand on the girders' tops
        z = seat + STRINGER.width.value / 2
        # 1. the stringers, one a panel on each line
        self.stringers = [framing.member(p(i * PANEL, y, z), p((i + 1) * PANEL, y, z), spec=STRINGER, up=(0, 0, 1))
                          for i in range(n) for y in LINES]
        # 2. the boards across them, laid flat, a gap between
        top = seat + STRINGER.width.value + BOARD.thickness.value / 2
        pitch = BOARD.width.value + BOARD_GAP
        count = int((n * PANEL - BOARD_GAP) // pitch)
        first = (n * PANEL - (count * pitch - BOARD_GAP)) / 2 + BOARD.width.value / 2
        self.boards = [framing.member(p(first + k * pitch, -DECK_WIDTH / 2, top),
                                      p(first + k * pitch, DECK_WIDTH / 2, top), spec=BOARD, up=(1, 0, 0))
                       for k in range(count)]
        # 3. each board nailed to each stringer under it (those of the panel its middle is over)
        xs = [first + k * pitch for k in range(count)]
        lines = len(LINES)
        self.port("middle", self.stringers[(n // 2) * lines + lines // 2])  # the span check's stringer
        self.nailed = [framing.nail(b, self.stringers[min(int(x // PANEL), n - 1) * lines + j], nails=2, size=NAIL)
                       for b, x in zip(self.boards, xs) for j in range(lines)]

    def checks(self):
        yield from framing.checks(self)


class Bearing(Part):
    """A bought laminated elastomeric bearing (EN 1337-3 type B: rubber layers vulcanised to steel plates), as an
    envelope: 300 x 200mm on plan, 41mm high; the chord sits on its top."""

    process = "none"
    material = "rubber"

    def build(self):
        self.pad = Box(BEARING[0] * mm, BEARING[1] * mm, BEARING[2] * mm)


class Bridge(Assembly):
    """The steelwork, the deck on it, and the four bearings under the bottom chords' ends."""

    span: Length = 30000 * mm

    def build(self):
        self.truss = Truss(span=self.span)
        self.deck = Deck(span=self.span)
        span = round(self.span.value / PANEL) * PANEL
        under = -CHORD[0] / 2 - BEARING[2]  # the pad's underside: the chord's bottom on its top
        self.bearings = [Bearing().at(x * mm, y * mm, under * mm) for x in (0.0, span)
                         for y in (WIDTH / 2, -WIDTH / 2)]

    def checks(self):
        yield from self.strength()
        n = round(self.span.value / PANEL)
        yield framing.span_ok(self.deck.middle, supports=[self.truss.seat_a, self.truss.seat_b],
                           dead=0.4 * kPa, imposed=crowd_load(n * PANEL / 1000) * kPa,
                           spacing=(LINES[1] - LINES[0]) * mm, on_plan=False)
        steel = mass(self.truss)
        per_m = 350 * kg * (round(self.span.value / PANEL) * PANEL / 1000)  # 281kg/m: 8.4t over 30m
        yield check("the steelwork under 350kg a metre of span", steel < per_m, measured=steel,
                    expected=f"< {per_m.value / 1e6:.3g}t")

    def strength(self):
        """The steelwork as a space frame of welded round tubes (`weld.frame_checks`) on its four bearings: the
        ultimate case (1.35 x its own weight, the deck's and the crowd), the crowd alone for the sag, the dead load
        for the first vertical frequency."""
        n = round(self.span.value / PANEL)
        span = n * PANEL
        y0, y1 = WIDTH / 2, -WIDTH / 2
        # pinned at one end; the other end slides along the span; one side of each end slides across
        holds = [weld.Hold(p(0, y0, 0), fix="xyz"), weld.Hold(p(0, y1, 0), fix="xz"),
                 weld.Hold(p(span, y0, 0), fix="yz"), weld.Hold(p(span, y1, 0), fix="z")]
        crowd = crowd_load(span / 1000)
        area = span * DECK_WIDTH / 1e6  # m^2
        deck = mass(self.deck).value / 1000 * 9.80665 / 1000  # kN (mass in g)
        # each stringer line bears on each girder: its share of the deck, the girders at the ends half
        shares = [(i * PANEL, y, (0.5 if i in (0, n) else 1.0) / (n * len(LINES))) for i in range(n + 1)
                  for y in LINES]

        def on_girders(total_kn, factor=1.0):
            return [weld.FrameLoad(p(x, y, 0), (0 * kN, 0 * kN, -total_kn * share * factor * kN)) for x, y, share in
                    shares]

        cases = {"ultimate": [weld.Weight(GAMMA_G), *on_girders(deck, GAMMA_G), *on_girders(crowd * area, GAMMA_Q)],
                 "crowd": on_girders(crowd * area),
                 "dead": [weld.Weight(), *on_girders(deck)]}
        mid = p(span / 2, y0, 0)
        yield from weld.frame_checks(self.truss, holds=holds, cases=cases,
                                     buckling=weld.Buckling(curve="a", gamma_m1=1.1),
                                     deflection=[weld.Deflection("crowd", at=mid, limit=span / 360 * mm)],
                                     frequency=[weld.Frequency("dead", floor=5 * Hz)])


__main_part__ = Bridge
