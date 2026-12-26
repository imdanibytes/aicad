"""Somewhere to put a drawer's worth of loose Allen keys: a rack of labelled bins for each set, metric and inch, and a
gauge that says what size a key is. All printed in resin, flat on the plate, with no supports.

- A bin takes several keys of one size, long arm down, so duplicates have a place too. Nothing in a rack is a close fit:
  it works however the print's exposure comes out.
- The gauge is the one that must be right. A key's size is the narrowest slot it goes into, flat to flat. Sizes nearer
  than `APART` share a slot: a printed slot can't tell 5/32in (3.97mm) from 4mm. Calipers can, mostly.
- The marks are sunk, to be filled with paint: one colour for metric, another for inch.
- A `Mount` bolts to a post of steel shelving with one M5x16, its washer and nut. Two lugs plug in beside the tongue in the
  post's opening, so it can't turn. A rack slides down onto the mount's dovetail and rests on its shelf: lift it off to
  carry it to the bench, where it stands by itself. Any holder with `groove()` down its back goes on the same mount.
- A bin printed on its floor hangs open end down, a suction cup: the slit up its back lets it breathe, and drain.

    uv run aicad build examples/key_rack/parts/key_rack.py
"""
from math import sqrt

from aicad import (M5, Assembly, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, hole, mm,
                   no_interference, polar)
from aicad.kits import slicing

INCH = 25.4 * mm
METRIC = {"1.5": 1.5 * mm, "2": 2 * mm, "2.5": 2.5 * mm, "3": 3 * mm, "4": 4 * mm, "5": 5 * mm, "6": 6 * mm, "7": 7 * mm,
          "8": 8 * mm, "10": 10 * mm}
FRACTIONS = ("1/16", "5/64", "3/32", "7/64", "1/8", "9/64", "5/32", "3/16", "7/32", "1/4", "5/16", "3/8")
IMPERIAL = {".05": 0.05 * INCH} | {name: INCH * int(name.split("/")[0]) / int(name.split("/")[1]) for name in FRACTIONS}

HIGH = 36 * mm  # a rack: the shortest keys, 45mm long, still stand out of it
DEEP = 28 * mm  # a bin, front to back
FLOOR = 2.4 * mm
FRONT = 2.4 * mm  # thicker, for the marks sunk in it
WALL = 1.8 * mm
SUNK = 0.7 * mm
BEVEL = 0.5 * mm  # round what lies on the plate: the first layers swell, and a scraper needs a way in
SLIT = 2.4 * mm  # up a bin's back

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
SLACK = 0.2 * mm  # all round it
PLATE = 4 * mm  # the mount's, which also holds a rack's ends clear of the bolt heads beside the post
SHELF = 4 * mm
TALL = 34 * mm  # the dovetail, a little under a rack's height
PAD_WIDE = 32 * mm
PAD = 6.5 * mm  # how far a holder's back stands out to take the groove

APART = 0.15 * mm  # two sizes nearer than this share a slot in the gauge
EASE = 0.08 * mm  # how much wider a slot is than its key
CARD = 3 * mm  # the gauge's thickness
LAND = 5.5 * mm  # between its slots
REACH = 13 * mm  # how deep they are


def bin_width(size: Length) -> Length:
    """Room for two keys side by side up to 5mm, and for the mark."""
    return 12 * mm if size < 5.1 * mm else 13 * mm if size < 7.5 * mm else 15 * mm


def marks(name: str, em: Length) -> list:
    """`name` as (sketch, how far up): a fraction is written one number over the other."""
    if "/" not in name:
        return [(Sketch.text(name, em), 0 * mm)]
    over, under = name.split("/")
    return [(Sketch.text(over, em), 0.56 * em), (Sketch.rect(em * 0.75 * len(under), 0.12 * em), 0 * mm),
            (Sketch.text(under, em), -0.56 * em)]


class Rack(Part):
    """A row of bins, its floor on the plate, its marks to the front (-y) and the mount's groove down its back."""

    print_direction = (0, 0, 1)
    word = "METRIC"
    sizes = METRIC

    def build(self):
        widths = [bin_width(s) for s in self.sizes.values()]
        long, deep = sum(widths, WALL * (len(widths) + 1)), FRONT + DEEP + WALL
        self.block = Extrude(rounded(long, deep, 3 * mm), HIGH)
        self.rim = Chamfer(0.6 * mm, edges_of=self.block.end)
        self.pad = Extrude(Sketch.rect(PAD_WIDE, PAD + 1 * mm).at(0 * mm, deep / 2 + (PAD - 1 * mm) / 2), HIGH)
        self.top = Datum.frame(at=(0 * mm, deep / 2 + PAD, HIGH), normal="+z")
        self.groove = Extrude(dovetail(SLACK).on(self.top), HIGH, cut=True)
        self.foot = Chamfer(BEVEL, edges_of=self.block.start)
        self.front = Datum.frame(at=(0 * mm, -deep / 2, 0 * mm), normal="-y")
        self.back = Datum.frame(at=(0 * mm, deep / 2 + 0.5 * mm, 0 * mm), normal="+y")  # inside the groove
        x = WALL - long / 2
        for i, (name, wide) in enumerate(zip(self.sizes, widths)):
            mid, x = x + wide / 2, x + wide + WALL
            place = (mid, (FRONT - WALL) / 2)
            self.add(f"bin_{i}", Extrude(Sketch.rect(wide, DEEP).on(self.block.end, offset=place), HIGH - FLOOR, cut=True))
            # behind the pad a slit opens into the groove, or beside the pad
            at = min((mid, mid - wide / 2 + 2 * mm, mid + wide / 2 - 2 * mm), key=lambda x: (not clear(x), abs((x - mid) / mm)))
            self.add(f"slit_{i}", Extrude(slit().on(self.back, offset=(-at, 0 * mm)), WALL + 1.5 * mm, cut=True))
            sunk(self, f"mark_{i}", [mark.on(self.front, offset=(mid, 27 * mm + up)) for mark, up in marks(name, 6.4 * mm)])
        self.allow("thin-wall", reason=MARKED)
        sunk(self, "title", [Sketch.text(self.word, 11 * mm).on(self.front, offset=(0 * mm, 11 * mm))])

    def checks(self):
        yield slicing.prints_ok(self, supports="none")


def clear(x: Length) -> bool:
    """Whether a slit at x opens past the pad's edges, or into the groove."""
    return abs(x / mm) > (PAD_WIDE + SLIT) / 2 / mm or abs(x / mm) < (NECK - SLIT) / 2 / mm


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


MARKED = "only between a mark's own strokes, where nothing bears: the walls are WALL or thicker"


def lugs(on) -> Extrude:
    """What plugs into the post's opening, either side of its tongue, and keeps the mount from turning on its one bolt."""
    x, y, r = TONGUE / 2 + 0.3 * mm, 5.5 * mm, OPENING / 2 - 0.3 * mm
    out = sqrt((r / mm) ** 2 - (y / mm) ** 2) * mm
    one = Sketch.path((x, -y)).line_to((out, -y)).arc_to((out, y), radius=r).line_to((x, y)).close()
    return Extrude(one.on(on).at_each(polar(2, 0 * mm)), LUG)


def slit() -> Sketch:
    """Up a bin's back from its floor, its roof at 45deg."""
    w, top = SLIT / 2, 20 * mm
    return (Sketch.path((-w, FLOOR)).line_to((w, FLOOR)).line_to((w, top)).line_to((0 * mm, top + w)).line_to((-w, top)).close())


class InchRack(Rack):
    word = "INCH"
    sizes = IMPERIAL

    def build(self):
        super().build()
        self.allow("sla-large-layer", reason="only the floor's 2.4mm: about a fifth of the Saturn 2's plate")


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
                for what, name, at in (("mm", metric, 16.5 * mm), ("in", inch, 24.5 * mm)):
                    if name:
                        sunk(self, f"{what}_{r}_{i}", [mark.on(self.card.end, offset=(mid, side * (self.deep / 2 - at) + up))
                                                       for mark, up in marks(name, 4.8 * mm)])
        self.foot = Chamfer(BEVEL, edges_of=self.card.start)
        self.allow("thin-wall", reason=MARKED)
        self.allow("sla-large-layer", reason="60 layers, over a quarter of the Saturn 2's plate")

    def checks(self):
        yield slicing.prints_ok(self, supports="none")
        sizes = [s for _, _, s in gauge_slots()]
        for size, larger in zip(sizes, sizes[1:]):
            yield check(f"a {larger} key stays out of the {size} slot", larger - (size + EASE) > 0.08 * mm)


class Mount(Part):
    """What bolts to the post: the bolt's line is x = z = 0 and the post's face y = 0. Printed front down, its lugs up."""

    print_direction = (0, 1, 0)

    def build(self):
        low, front = -20 * mm, -PLATE - TAIL_DEEP
        self.foot_plane = Datum.frame(at=(0 * mm, 0 * mm, low), normal="+z")
        self.rest = Datum.frame(at=(0 * mm, 0 * mm, low + SHELF), normal="+z")
        self.face = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+y")
        self.nose = Datum.frame(at=(0 * mm, front, 0 * mm), normal="-y")
        self.plate = Extrude(Sketch.rect(PAD_WIDE, PLATE).on(self.foot_plane, offset=(0 * mm, -PLATE / 2)), SHELF + TALL)
        self.shelf = Extrude(Sketch.rect(PAD_WIDE, PLATE + TAIL_DEEP).on(self.foot_plane, offset=(0 * mm, front / 2)), SHELF)
        self.tail = Extrude(dovetail(0 * mm).on(self.rest, offset=(0 * mm, -PLATE)), TALL)
        self.allow("sla-first-layers", reason="the dovetail's corners are bevelled, and nothing else at the front fits anything")
        self.lead = Chamfer(1 * mm, edges_between=(self.tail.end, self.tail.side[4]))  # finds its way into the groove
        self.bolt = Holes(hole.clearance(M5), at=[(0 * mm, 0 * mm)]).through(self.plate.side["+v"])
        self.head = Extrude(Sketch.circle(5.4 * mm).on(self.nose), TAIL_DEEP + 0.2 * mm, cut=True)
        self.lugs = lugs(self.face)

    def checks(self):
        yield slicing.prints_ok(self, supports="none")


class GrooveTest(Part):
    """A slice of a rack's groove, to try on the mount before a rack is printed."""

    print_direction = (0, 0, 1)

    def build(self):
        self.pad = Extrude(Sketch.rect(PAD_WIDE, PAD + WALL).at(0 * mm, -(PAD + WALL) / 2), 8 * mm)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 8 * mm), normal="+z")
        self.groove = Extrude(dovetail(SLACK).on(self.top), 8 * mm, cut=True)
        self.foot = Chamfer(BEVEL, edges_of=self.pad.start)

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


class KeyRacks(Assembly):
    """Both racks on their mounts, one over the other, on two of the post's holes."""

    def build(self):
        rack = (0 * mm, -PLATE - PAD - 0.2 * mm - (FRONT + DEEP + WALL) / 2, SHELF - 20 * mm)
        self.metric = Rack().at(rack[0], rack[1], rack[2] + PITCH)
        self.inch = InchRack().at(*rack)
        holes = [(0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, PITCH)]
        self.mounts = Mount().at_each(holes)
        self.posts = Post().at_each(holes)
        self.gauge = Gauge().at(0 * mm, -130 * mm, 0 * mm)
        self.groove_test = GrooveTest().at(100 * mm, -130 * mm, 0 * mm)

    def checks(self):
        yield no_interference(self.metric, self.inch, self.mounts[0], self.mounts[1], self.posts[0], self.posts[1])


__main_part__ = KeyRacks
