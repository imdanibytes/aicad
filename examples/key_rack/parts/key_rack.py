"""Somewhere to put a drawer's worth of loose Allen keys: a terraced rack for each set, metric and inch, and a gauge that
says what size a key is. All printed in resin, with no supports.

- A key goes long arm first through a slanted step and hangs by its bend, its short arm forward. Each step holds two
  sizes, one either side of the marks down the middle, with two or three holes a size for duplicates. The holes are
  staggered from step to step, for the fingers.
- The large keys are at the front. Steps lean by `LEAN` and each stands far enough out that a key of `long(size)` ends
  before the post's face; each drops far enough that its keys pass under the short arms of the step behind.
- The gauge is the one that must be right. A key's size is the narrowest slot it goes into, flat to flat. Sizes nearer
  than `APART` share a slot: a printed slot can't tell 5/32in (3.97mm) from 4mm. Calipers can, mostly. Only
  a slot's upper front part measures: the rest stands back, as the first one printed closed up there.
- The marks are sunk, to be filled with paint: one colour for metric, another for inch.
- A `Mount` bolts to a post of steel shelving with one M5x16, its washer and nut. Two lugs plug in beside the tongue in the
  post's opening, so it can't turn. A rack slides down onto the mount's dovetail and rests on its shelf. Any holder with
  `dovetail(SLACK)` cut down its back goes on the same mount.
- A rack prints tipped forward on its back's top edge, cut to stand flat: tipped halfway between them, its steps and the
  drops between them all climb at `TIP` from upright, so nothing needs a support. A notch lets a flat screwdriver under it, to twist.

    uv run aicad build examples/key_rack/parts/key_rack.py
"""
from math import cos, radians, sin, sqrt, tan

from aicad import (M5, Assembly, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, Spine, Sweep, check, hole,
                   mm, no_interference, polar)
from aicad.kits import resin, slicing

INCH = 25.4 * mm
METRIC = {"1.5": 1.5 * mm, "2": 2 * mm, "2.5": 2.5 * mm, "3": 3 * mm, "4": 4 * mm, "5": 5 * mm, "6": 6 * mm, "7": 7 * mm,
          "8": 8 * mm, "10": 10 * mm}
FRACTIONS = ("1/16", "5/64", "3/32", "7/64", "1/8", "9/64", "5/32", "3/16", "7/32", "1/4", "5/16", "3/8")
IMPERIAL = {".05": 0.05 * INCH} | {name: INCH * int(name.split("/")[0]) / int(name.split("/")[1]) for name in FRACTIONS}

LEAN = 15  # degrees a step slants down to the front, and its keys lean back
LONGEST = 8 * INCH  # the long arm of the longest key it is for
MIDDLE = 40 * mm  # the marks' width, and the post's: a key longer than expected passes beside it
SIDE = 36 * mm  # the holes', either side of the marks
TREAD = 5 * mm  # a step's thickness, square to it
RISER = 3 * mm  # between two steps
RIM = 3.2 * mm  # before and behind a hole
LOW = 9 * mm  # the least drop between steps: its face carries the marks
LEAST = 3.5 * mm  # the smallest hole: narrower holds on to its resin, which sets in it
EASY = 1 * mm  # how much wider a hole is than its key, corner to corner: it need not be a close fit, and resin left in it narrows it
CORNERS = 1.155  # a hexagon's width across its corners, by that across its flats
RIDE = 1.3  # how far over its step a hanging key's short arm runs, by its size: the bend rests on the hole's edge
WALL = 5 * mm  # a rack's back
TIP = (90 - LEAN) / 2  # degrees from upright that a rack's every wall climbs, as it prints
RIM_OUT = 4.5 * mm  # how far a rack's top edge stands forward of its back: the wider foot it prints on, or its steps could pull it off
NOTCH = (13.8 * mm, 3.9 * mm, 3.5 * mm)  # under a rack's edge, wide, deep and high: a big flat screwdriver, twisted, frees it
SUNK = 0.7 * mm
BEVEL = 0.8 * mm  # round what lies on the plate: the long light of the first layers, and the 8 that fade from it, swells 0.65mm of them
MOUTH, MOUTH_DEEP = 0.6 * mm, 1.5 * mm  # how much wider a groove is where it met the plate, and for how far: the first one jammed there

# the shelving's post, as measured: a round opening, and set back in it a tongue with the bolt's hole
OPENING = 17 * mm
TONGUE = 10 * mm  # wide, down the middle; the opening is 4mm deep on either side of it
TONGUE_BACK = 1 * mm
PITCH = 200 * mm  # from one opening to the next
LUG = 2.5 * mm

# the dovetail between a mount and what hangs on it, from the mount's plate outward: a neck, then 45deg flanks
NECK, NECK_DEEP = 16 * mm, 2.2 * mm
FLARE = 3 * mm  # how far it widens, each side
TAIL_DEEP = 6 * mm
SLACK = 0.25 * mm  # all round it: 0.2 printed with no wobble, and a little too tight
PLATE = 4 * mm  # the mount's, which also holds a rack's ends clear of the bolt heads beside the post
SHELF = 4 * mm
TALL = 34 * mm  # the dovetail
BACK = 26 * mm  # how much of it a rack's back takes
PAD_WIDE = 32 * mm
PAD = 6.5 * mm  # how far a holder's back stands out to take the groove

APART = 0.15 * mm  # two sizes nearer than this share a slot in the gauge
EASE = 0.08 * mm  # how much wider a slot is than its key
CARD = 3 * mm  # the gauge's thickness
LAND = 5.5 * mm  # between its slots
REACH = 13 * mm  # how deep they are
WIDER = 0.6 * mm  # how far a slot stands back, each side, where the first printed one closed up into a V:
BLIND, UNDER = 4 * mm, 1.2 * mm  # in its closed end, which holds resin, and along the plate, where the long first light swells it


def bore(size: Length) -> Length:
    return max(LEAST, CORNERS * size + EASY)


def long(size: Length) -> Length:
    """About the long arm of a ball-end key, as the long sets have it."""
    return min(70 * mm + 18 * size, LONGEST)


def short(size: Length) -> Length:
    """The short arm: 0.6in on the smallest key, 2in on the largest."""
    return 11 * mm + 4 * size


def steps(sizes: dict) -> list:
    """The sizes two to a step, as [(name, size), ...]: smallest first, from the back."""
    named = sorted(sizes.items(), key=lambda one: one[1].value)
    return [named[i:i + 2] for i in range(0, len(named), 2)]


def terrace(sizes: dict) -> list:
    """Each step as (how far its hole's middle, then its front, is from a rack's back; how high it is there, at the front;
    how far the next one drops)."""
    slope, tall = tan(radians(LEAN)), cos(radians(LEAN))
    found, out, high, before = [], WALL, BACK - 11 * mm, None
    for step in steps(sizes):
        small, large = step[0][1], step[-1][1]
        half = bore(large) / 2 + RIM
        clear = sin(radians(LEAN)) * long(large) + 2 * mm - PLATE - PAD
        if before is not None:
            drop = max(LOW, ((RIDE + 0.5) * large - (RIDE - 0.5) * before + 1 * mm) / tall)
            found[-1] = (*found[-1][:3], drop)
            high -= drop
        middle = max(out + half, clear)
        front = middle + half
        high -= (front - out) * slope
        found.append((middle, front, high, LOW))
        out, before = front, small
    return found


def places(sizes: dict) -> list:
    """For each step, [(name, size, across for the mark, [across for each hole])]: a size to each side, or a lone last
    one to both. Every other step's holes lie half a space further out, so a key stands between two of the step behind."""
    found = []
    for i, step in enumerate(steps(sizes)):
        here = []
        for side, (name, size) in zip((-1, 1), step if len(step) == 2 else step * 2):
            count = 3 if size < 4.1 * mm else 2
            space = SIDE / (count + 0.5)
            here.append((name, size, side * MIDDLE / 4, [side * (MIDDLE / 2 + space * (j + (1 + i % 2) / 2)) for j in range(count)]))
        if len(step) == 1:
            here = [(*step[0], 0 * mm, here[0][3] + here[1][3])]
        found.append(here)
    return found


def marks(name: str, em: Length) -> list:
    """`name` as (sketch, how far up): a fraction is written one number over the other."""
    if "/" not in name:
        return [(Sketch.text(name, em), 0 * mm)]
    over, under = name.split("/")
    return [(Sketch.text(over, em), 0.56 * em), (Sketch.rect(em * 0.75 * len(under), 0.12 * em), 0 * mm),
            (Sketch.text(under, em), -0.56 * em)]


class Rack(Part):
    """The steps, their marks to the front (-y), and the mount's groove down its back, which is at y = 0."""

    print_direction = (0, -sin(radians(TIP)), -cos(radians(TIP)))
    word = "METRIC"
    sizes = METRIC

    def build(self):
        across = MIDDLE + 2 * SIDE
        self.end = Datum.frame(at=(-across / 2, 0 * mm, 0 * mm), normal="+x")
        self.steps = Extrude(zigzag(terrace(self.sizes)).on(self.end), across)
        self.near = Datum.frame(at=(-PAD_WIDE / 2, 0 * mm, 0 * mm), normal="+x")
        into = PAD + 1 * mm
        self.pad = Extrude(Sketch.path((0 * mm, 0 * mm)).line_to((0 * mm, BACK)).line_to((-into, brow(into))).line_to((-into, 0 * mm)).close()
                           .on(self.near), PAD_WIDE)
        self.foot = Chamfer(BEVEL, edges_of=self.steps.side[1])
        self.top = Datum.frame(at=(0 * mm, 0 * mm, BACK + 10 * mm), normal="+z")
        self.groove = Extrude(dovetail(SLACK).on(self.top), BACK + 10 * mm, cut=True)
        self.mouth = Extrude(dovetail(SLACK + MOUTH).on(self.top), 10 * mm + MOUTH_DEEP, cut=True)
        # by the corners, which lift first; not a `resin.PryNotch`, which needs a side square to the plate
        wide, deep, high_up = NOTCH
        down, near = tuple(-c for c in self.print_direction), across / 2 - BEVEL - 4 * mm - wide / 2
        for i, x in enumerate((-near, near)):
            on = self.add(f"under_{i}", Datum.frame(at=(x, -PAD, brow(PAD)), normal=down, up="+y"))
            self.add(f"notch_{i}", Extrude(Sketch.rect(wide, 2 * deep).on(on), high_up, cut=True))
        lean = radians(LEAN)
        for i, (step, (middle, front, high, _)) in enumerate(zip(places(self.sizes), terrace(self.sizes))):
            self.add(f"face_{i}", Datum.frame(at=(0 * mm, -PAD - front, high - LOW / 2), normal="-y"))
            for j, (name, size, mark, holes) in enumerate(step):
                sunk(self, f"mark_{i}_{j}", [Sketch.text(name, 5.5 * mm).on(getattr(self, f"face_{i}"), offset=(mark, 0 * mm))])
                for k, x in enumerate(holes):
                    at = self.add(f"at_{i}_{j}_{k}", Datum.frame(at=(x, -PAD - middle, high + (front - middle) * tan(lean)),
                                                                 normal=(0, -sin(lean), cos(lean)), up="+y"))
                    self.add(f"hole_{i}_{j}_{k}", Extrude(Sketch.circle(bore(size) / 2).on(at), TREAD + 1 * mm, cut=True))
        self.above = Datum.frame(at=(0 * mm, -PAD - WALL, BACK - 2 * mm), normal="-y")
        sunk(self, "title", [Sketch.text(self.word, 6 * mm).on(self.above)])
        self.allow("thin-wall", reason=MARKED)
        self.allow("sla-hard-to-wash", reason=WASHED)
        self.allow("hole-edge", reason="keys hang in them, under 2N each: nothing is bolted there")
        self.allow("sla-first-layers", reason="`mouth` widens the groove where it meets the plate, and nothing else there fits anything")

    def checks(self):
        yield slicing.prints_ok(self, supports="none")


def brow(out: Length) -> Length:
    """How high a rack's top edge is, `out` from the mount: the slope it stands on while it prints."""
    return BACK + out * tan(radians(TIP))


def zigzag(terrace: list) -> Sketch:
    """A rack from its end: the back, then the steps down and out to -y."""
    slope, thick = tan(radians(LEAN)), TREAD / cos(radians(LEAN))
    tip, up = WALL + RIM_OUT, 1.5 * mm
    over = [(tip, brow(PAD + tip)), (tip + up * sin(radians(TIP)), brow(PAD + tip) - up * cos(radians(TIP))), (WALL, brow(PAD + WALL) - 7 * mm)]
    under = []
    out = WALL
    for _, front, high, drop in terrace:
        behind = high + (front - out) * slope
        over += [(out, behind), (front, high)]
        under += [(max(out - RISER, WALL), behind + min(RISER, out - WALL) * slope - thick), (front - RISER, high + RISER * slope - thick)]
        out = front
    over += [(out, high - drop), (out - RISER, high - drop)]
    points = [(0 * mm, 0 * mm), (0 * mm, brow(PAD)), *over, *reversed(under), (WALL, 0 * mm)]
    (y, z), *rest = [(-PAD - a, b) for a, b in points]
    path = Sketch.path((y, z))
    for point in rest:
        path = path.line_to(point)
    return path.close()


def dovetail(slack: Length, corner: Length = 0.4 * mm) -> Sketch:
    """The dovetail seen from above, its root at y = 0 and pointing to -y, `slack` larger all round: 0 is the mount's own.
    `corner` takes off its front corners, which swell where the front lies on the plate."""
    neck, wide, front = NECK / 2 + slack, NECK / 2 + FLARE + slack, -TAIL_DEEP - slack
    # flanks at 45deg move out by the slack square to them
    turn, full = NECK_DEEP - 0.4 * slack, NECK_DEEP + FLARE - 0.4 * slack
    return (Sketch.path((-neck, 1 * mm)).line_to((-neck, -turn)).line_to((-wide, -full)).line_to((-wide, front + corner))
            .line_to((corner - wide, front)).line_to((wide - corner, front)).line_to((wide, front + corner))
            .line_to((wide, -full)).line_to((neck, -turn)).line_to((neck, 1 * mm)).close())


def rounded(long: Length, wide: Length, r: Length) -> Sketch:
    x, y = long / 2, wide / 2
    return (Sketch.path((-x, -y)).line_to((x, -y)).fillet(r).line_to((x, y)).fillet(r).line_to((-x, y)).fillet(r)
            .line_to((-x, -y)).close(fillet=r))


def sunk(part, name: str, sketches: list) -> None:
    for j, one in enumerate(sketches):
        part.add(f"{name}_{j}", Extrude(one, SUNK, cut=True))


MARKED = "only between a mark's own strokes, where nothing bears: RISER less SUNK is left behind them"
WASHED = "only the marks, which are filled with paint: the first gauge's came out sharp, and resin left in one harms nothing but its looks"


def lugs(on) -> Extrude:
    """What plugs into the post's opening, either side of its tongue, and keeps the mount from turning on its one bolt."""
    x, y, r = TONGUE / 2 + 0.3 * mm, 5.5 * mm, OPENING / 2 - 0.3 * mm
    out = sqrt((r / mm) ** 2 - (y / mm) ** 2) * mm
    one = Sketch.path((x, -y)).line_to((out, -y)).arc_to((out, y), radius=r).line_to((x, y)).close()
    return Extrude(one.on(on).at_each(polar(2, 0 * mm)), LUG)


class InchRack(Rack):
    word = "INCH"
    sizes = IMPERIAL


def gauge_slots() -> list:
    """[(the metric mark or None, the inch mark or None, the larger size)], smallest first."""
    found = []
    for size, name, metric in sorted([(s, n, True) for n, s in METRIC.items()] + [(s, n, False) for n, s in IMPERIAL.items()],
                                     key=lambda row: row[0].value):
        if found and size - found[-1][2] < APART:
            was = found[-1]
            found[-1] = (name, was[1], size) if metric else (was[0], name, size)
        else:
            found.append((name, None, size) if metric else (None, name, size))
    return found


class Gauge(Part):
    """A card with a slot for each size: the small ones along one edge, the large along the other."""

    print_direction = (0, 0, 1)

    def build(self):
        slots = gauge_slots()
        half = len(slots) // 2
        rows = [slots[:half], slots[half:]]
        pitches = [[max(s + LAND, 10 * mm) for _, _, s in row] for row in rows]
        self.long = max(sum(p, 24 * mm) for p in pitches)
        self.deep = 64 * mm
        self.card = Extrude(rounded(self.long, self.deep, 3 * mm), CARD)
        self.low = Datum.frame(at=(0 * mm, 0 * mm, UNDER), normal="+z")
        for r, (row, pitch) in enumerate(zip(rows, pitches)):
            side = 1 if r == 0 else -1  # the small sizes along the back edge
            x = -sum(pitch, 0 * mm) / 2
            for what, at in (("mm", 16.5 * mm), ("in", 24.5 * mm)):
                place = (7 * mm - self.long / 2, side * (self.deep / 2 - at))
                sunk(self, f"{what}_{r}", [Sketch.text(what, 5 * mm).on(self.card.end, offset=place)])
            for i, ((metric, inch, size), p) in enumerate(zip(row, pitch)):
                mid, x = x + p / 2, x + p
                y = side * (self.deep / 2 - REACH / 2 + 1 * mm)
                self.add(f"slot_{r}_{i}", Extrude(Sketch.rect(size + EASE, REACH + 2 * mm).on(self.card.end, offset=(mid, y)), CARD, cut=True))
                back = side * (self.deep / 2 - REACH + BLIND / 2)
                self.add(f"blind_{r}_{i}", Extrude(Sketch.rect(size + 2 * WIDER, BLIND).on(self.card.end, offset=(mid, back)), CARD, cut=True))
                self.add(f"under_{r}_{i}", Extrude(Sketch.rect(size + 2 * WIDER, REACH + 2 * mm).on(self.low, offset=(mid, y)), UNDER, cut=True))
                for what, name, at in (("mm", metric, 16.5 * mm), ("in", inch, 24.5 * mm)):
                    if name:
                        sunk(self, f"{what}_{r}_{i}", [mark.on(self.card.end, offset=(mid, side * (self.deep / 2 - at) + up))
                                                       for mark, up in marks(name, 4.8 * mm)])
        self.notches = resin.PryNotch(self.card.start, self.card.side[1])  # the end with no marks over them
        self.foot = Chamfer(BEVEL, edges_of=self.card.start)
        self.allow("thin-wall", reason=f"{MARKED}; and 1.2mm over the notches, by the card's thickness")
        self.allow("sla-hard-to-wash", reason=WASHED)
        self.allow("sla-large-layer", reason="60 layers, over a quarter of the Saturn 2's plate")

    def checks(self):
        yield slicing.prints_ok(self, supports="none")
        sizes = [s for _, _, s in gauge_slots()]
        for size, larger in zip(sizes, sizes[1:]):
            yield check(f"a {larger} key stays out of the {size} slot", larger - (size + EASE) > 0.08 * mm)


class Mount(Part):
    """What bolts to the post: the bolt's line is x = z = 0 and the post's face y = 0. Printed standing on its shelf: front down,
    its plate would start as two 8mm ledges over nothing."""

    print_direction = (0, 0, 1)

    def build(self):
        low, front = -20 * mm, -PLATE - TAIL_DEEP
        self.foot_plane = Datum.frame(at=(0 * mm, 0 * mm, low), normal="+z")
        self.rest = Datum.frame(at=(0 * mm, 0 * mm, low + SHELF), normal="+z")
        self.face = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+y")
        self.nose = Datum.frame(at=(0 * mm, front, 0 * mm), normal="-y")
        self.plate = Extrude(Sketch.rect(PAD_WIDE, PLATE).on(self.foot_plane, offset=(0 * mm, -PLATE / 2)), SHELF + TALL)
        self.shelf = Extrude(Sketch.rect(PAD_WIDE, PLATE + TAIL_DEEP).on(self.foot_plane, offset=(0 * mm, front / 2)), SHELF)
        self.tail = Extrude(dovetail(0 * mm).on(self.rest, offset=(0 * mm, -PLATE)), TALL)
        self.foot = Chamfer(0.5 * mm, edges_of=self.shelf.start)
        self.allow("sla-first-layers", reason="printed so, it fits the post: nothing at its foot mates")
        self.lead = Chamfer(1 * mm, edges_between=(self.tail.end, self.tail.side[4]))  # finds its way into the groove
        self.bolt = Holes(hole.clearance(M5), at=[(0 * mm, 0 * mm)]).through(self.plate.side["+v"])
        self.head = Extrude(Sketch.circle(5.4 * mm).on(self.nose), TAIL_DEEP + 0.2 * mm, cut=True)
        side = 5.4 * mm / sqrt(2)  # its roof at 45deg, to hold itself up as it prints
        self.roof = Extrude(Sketch.path((-side, side)).line_to((side, side)).line_to((0 * mm, 2 * side)).close().on(self.nose),
                            TAIL_DEEP + 0.2 * mm, cut=True)
        self.lugs = lugs(self.face)

    def checks(self):
        yield slicing.prints_ok(self, supports="none")


class GrooveTest(Part):
    """A slice of a rack's groove, to try on the mount before a rack is printed. Its groove widens where it met the plate, as a rack's does."""

    print_direction = (0, 0, 1)

    def build(self):
        deep = PAD + 6 * mm
        self.pad = Extrude(Sketch.rect(PAD_WIDE, deep).at(0 * mm, -deep / 2), 8 * mm)
        self.notch = resin.PryNotch(self.pad.start, self.pad.side["-v"])
        self.foot = Chamfer(BEVEL, edges_of=self.pad.start)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 8 * mm), normal="+z")
        self.groove = Extrude(dovetail(SLACK).on(self.top), 8 * mm, cut=True)
        self.bottom = Datum.frame(at=(0 * mm, 0 * mm, MOUTH_DEEP), normal="+z")
        self.mouth = Extrude(dovetail(SLACK + MOUTH).on(self.bottom), MOUTH_DEEP, cut=True)
        self.allow("sla-first-layers", reason="`mouth` widens the groove where it meets the plate, and nothing else there fits anything")

    def checks(self):
        yield slicing.prints_ok(self, supports="none")


class Post(Part):
    """The shelving's post round one of its holes, as measured: its face at y = 0, the hole's middle at z = 0. The sheet's own
    thickness is a guess, and nothing here rests on it."""

    reference = True
    process = "none"
    material = "steel"

    def build(self):
        sheet = 1.2 * mm
        self.front = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-y")
        self.behind = Datum.frame(at=(0 * mm, TONGUE_BACK + sheet, 0 * mm), normal="+y")
        self.face = Extrude(Sketch.rect(40 * mm, 60 * mm).on(self.front, lift=-sheet), sheet)
        self.opening = Holes(OPENING, at=[(0 * mm, 0 * mm)]).through(self.front)
        self.tongue = Extrude(Sketch.rect(TONGUE, OPENING + 2 * mm).on(self.behind, lift=-sheet), sheet)
        self.bolt = Holes(5.5 * mm, at=[(0 * mm, 0 * mm)]).through(self.behind)


class Key(Part):
    """An Allen key, its bend's corner at the origin, its long arm down and its short one forward."""

    reference = True
    process = "none"
    material = "steel"
    size: Length = 5 * mm

    def build(self):
        self.body = Sweep(Sketch.polygon(6, across_flats=self.size), Spine.lines(
            [(0 * mm, 0 * mm, -long(self.size)), (0 * mm, 0 * mm, 0 * mm), (0 * mm, -short(self.size), 0 * mm)], bend=1.5 * self.size))


class KeyRacks(Assembly):
    """Both racks full of keys on their mounts, one over the other, a hole of the post left free between them for
    the upper one's long keys to hang past."""

    def build(self):
        holes = [(0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, 2 * PITCH)]
        self.mounts = Mount().at_each(holes)
        self.posts = Post().at_each(holes)
        full = self.full = []
        for word, rack, up in (("inch", InchRack, 0 * mm), ("metric", Rack, 2 * PITCH)):
            y, z = -PLATE - 0.2 * mm, up + SHELF - 20 * mm
            hung = [self.add(word, rack().at(0 * mm, y, z))]
            for i, (step, (middle, front, high, _)) in enumerate(zip(places(rack.sizes), terrace(rack.sizes))):
                for j, (_, size, _, across) in enumerate(step):
                    rise, lean = RIDE * size, radians(LEAN)
                    at = (y - PAD - middle - rise * sin(lean), z + high + (front - middle) * tan(lean) + rise * cos(lean))
                    for k, x in enumerate(across):
                        hung.append(self.add(f"{word}_key_{i}_{j}_{k}", Key(size=size).at(x, *at, axis=(0, -sin(lean), cos(lean)))))
            full.append(hung)
        self.gauge = Gauge().at(0 * mm, -190 * mm, 0 * mm)
        self.groove_test = GrooveTest().at(100 * mm, -190 * mm, 0 * mm)

    def checks(self):
        for hung, mount, post in zip(self.full, self.mounts, self.posts):
            yield no_interference(*hung, mount, post)
        yield no_interference(self.mounts[0], self.posts[0], *self.full[1][-4:])  # the upper rack's longest keys


__main_part__ = KeyRacks
