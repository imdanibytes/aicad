"""The cylinder block: a grey-iron (EN-GJL-250) sand casting, closed deck, deep skirt, five main bulkheads, the water
jacket round four siamese barrels (a sand core, its prints closed by core plugs), the oil gallery cast in a boss along
the exhaust side's skirt.

Cast with the deck up (the pattern drawn along +z): the skirt drafted from the crank's axis down, the barrel's walls from
the shoulder up; the crankcase bays and the jacket are cores. Machined: the deck, the sump face, the front and rear
faces, the bores (bored and honed), the main bore line (line bored with the caps on), the cap registers; drilled: the
gallery from the front, its feeds from each main bore, the transfer holes, the core plug bores, the cap bolts' taps,
the switch's port, the dowel holes and the head bolts' taps (each in a boss cast up through the jacket)."""
import math

from aicad import M10, Cylinder, Datum, Extrude, Fillet, Holes, Part, Sketch, hole, mm, thread

from model.block.dims import (
    BARREL_R, BAY, BAYS, BORE_BOTTOM, CAP_BOLT_Y, CAP_SEAT_Y, CAP_TAP_DEPTH, CAP_TAP_THREAD, CORE_PLUG_D, CORE_PLUG_X, CORE_PLUG_Z,
    DOWEL_HOLE, DOWELS, END_BULKHEADS, FEED_D, GALLERY_BOSS, GALLERY_BOSS_FACE, GALLERY_BOSS_TOP, GALLERY_D, GALLERY_PLUG, GALLERY_Y, GALLERY_Z, JACKET_BOTTOM,
    JACKET_R, JACKET_TOP, OUTLINE, SWITCH_FACE, SWITCH_THREAD, SWITCH_X, TRANSFER, TRANSFER_Y, cap_width, cap_x,
)
from model.dims import (
    BLOCK_FRONT, BLOCK_REAR, BORE, BORE_PITCH, CYL_X, DECK_Z, HEAD_BOLTS, MAIN_BORE, MAIN_X, SUMP_Z,
)
from model.head.dims import HEAD_TAP_DEPTH, HEAD_TAP_THREAD

HEAD_BOSS_R = 8.0  # the head bolts' bosses through the jacket

LENGTH = BLOCK_REAR - BLOCK_FRONT
FILLET = 4.0  # the castings' inside corners (the [cast] line is 3mm)
JACKET_FILLET = 3.0  # in the 6.5mm jacket: two of these leave its floor 0.5mm flat


def mirrored(half, rounded=(), r=0.0):
    """A closed outline in (y, z) from its +y half (bottom to top), mirrored onto -y; the half's corners at the
    indices `rounded` (and their mirror images) rounded to `r`. Side i runs from point i to point i + 1."""
    pts = list(half) + [(-y, z) for y, z in reversed(half)]
    n = len(half)
    corners = set(rounded) | {2 * n - 1 - i for i in rounded}
    path = Sketch.path(start=(pts[0][0] * mm, pts[0][1] * mm))
    for i, (y, z) in enumerate(pts[1:], start=1):
        path = path.line_to((y * mm, z * mm))
        if i in corners:
            path = path.fillet(r * mm)
    return path.close()


def surface_y(z: float) -> float:
    """The outside's half width at height z (on the outline)."""
    for (y0, z0), (y1, z1) in zip(OUTLINE, OUTLINE[1:]):
        if z0 <= z <= z1:
            return y0 + (y1 - y0) * (z - z0) / (z1 - z0)
    raise ValueError(z)


def siamese():
    """The four barrels' outline, in (x, y): four circles of BARREL_R, each overlapping the next, the valleys between
    them rounded (JACKET_FILLET), drawn anticlockwise from the rear barrel's end."""
    r, half = BARREL_R, BORE_PITCH / 2
    dip = math.sqrt(r * r - half * half)  # where two barrels meet, either side of the middle
    ends = [x + half for x in CYL_X[:-1]]
    path = Sketch.path(start=((CYL_X[-1] + r) * mm, 0 * mm))
    for x, c in zip(reversed(ends), reversed(CYL_X[1:])):  # along +y, rear to front
        path = path.arc_to((x * mm, dip * mm), center=(c * mm, 0 * mm)).fillet(JACKET_FILLET * mm)
    path = path.arc_to((ends[0] * mm, -dip * mm), center=(CYL_X[0] * mm, 0 * mm)).fillet(JACKET_FILLET * mm)
    for x, c in zip(ends[1:], CYL_X[1:-1]):  # along -y, front to rear
        path = path.arc_to((x * mm, -dip * mm), center=(c * mm, 0 * mm)).fillet(JACKET_FILLET * mm)
    path = path.arc_to(((CYL_X[-1] + r) * mm, 0 * mm), center=(CYL_X[-1] * mm, 0 * mm))
    return path.close()


class BlockCasting(Part):
    process = "cast"
    material = "grey_iron"

    def build(self):
        # the outside: one section along x, from the front face to the rear
        self.front_at = Datum.frame(at=(BLOCK_FRONT * mm, 0 * mm, 0 * mm), normal="+x")
        self.body = Extrude(mirrored(OUTLINE, rounded=(3,), r=FILLET).on(self.front_at), LENGTH * mm)
        # the oil gallery's boss along the exhaust side
        self.gallery_boss = Extrude(Sketch.polygon(points=[(y * mm, z * mm) for y, z in GALLERY_BOSS]).on(self.front_at),
                                    LENGTH * mm)
        self.boss_root = Fillet(FILLET * mm, edges_between=(self.gallery_boss.side[GALLERY_BOSS_TOP], self.body.side[5]))
        # the crankcase bays between the bulkheads (cored)
        for i, (x0, x1) in enumerate(BAYS):
            at = Datum.frame(at=(x1 * mm, 0 * mm, 0 * mm), normal="+x")
            setattr(self, f"bay_at_{i + 1}", at)
            setattr(self, f"bay_{i + 1}", Extrude(mirrored(BAY, rounded=(1, 2, 3), r=FILLET).on(at), (x1 - x0) * mm,
                                                       cut=True))
            bay = getattr(self, f"bay_{i + 1}")
            setattr(self, f"bay_round_{i + 1}", Fillet(FILLET * mm, edges_between=(bay.side, bay.start)))
            setattr(self, f"bay_round_back_{i + 1}", Fillet(FILLET * mm, edges_between=(bay.side, bay.end)))
        # the water jacket (cored): the stadium round the four barrels, then the barrels back in it
        self.jacket_at = Datum.frame(at=(0 * mm, 0 * mm, JACKET_TOP * mm), normal="+z")
        span = 3 * BORE_PITCH + 2 * JACKET_R
        self.jacket = Extrude(Sketch.slot(span * mm, 2 * JACKET_R * mm).on(self.jacket_at),
                              (JACKET_TOP - JACKET_BOTTOM) * mm, cut=True)
        self.barrels_at = Datum.frame(at=(0 * mm, 0 * mm, JACKET_BOTTOM * mm), normal="+z")
        self.barrels = Extrude(siamese().on(self.barrels_at), (JACKET_TOP - JACKET_BOTTOM) * mm)
        self.jacket_floor = Fillet(JACKET_FILLET * mm, edges_of=self.jacket.end)  # round the barrels and the wall
        self.jacket_roof = Fillet(JACKET_FILLET * mm, edges_of=self.jacket.start)
        # the head bolts' bosses, up through the jacket under the deck (the jacket core's holes)
        for i, (x, y) in enumerate(HEAD_BOLTS):
            setattr(self, f"bolt_boss_{i + 1}", Extrude(Sketch.circle(HEAD_BOSS_R * mm).on(
                self.barrels_at, offset=(x * mm, y * mm)), (JACKET_TOP - JACKET_BOTTOM) * mm))
        # a scoped allow can't name a corner between two features (every flag must be inside `on`), and rounding
        # the bosses where they meet the barrels' fillets fails on sliver edges: the casting's own allow
        self.allow("cast-inside-corner", reason="the head bolts' bosses stand in the water jacket's core against "
                   "its barrels and floor; the core box rounds them (a fillet there fails on sliver edges)")
        # the cap registers: each bulkhead open under the crank's axis between its bolt bosses
        for i in range(len(MAIN_X)):
            w = cap_width(i)
            at = Datum.frame(at=(cap_x(i) * mm, 0 * mm, SUMP_Z * mm), normal="-z")
            setattr(self, f"register_at_{i + 1}", at)
            setattr(self, f"register_{i + 1}", Extrude(Sketch.rect(w * mm, 2 * CAP_SEAT_Y * mm).on(at), -SUMP_Z * mm,
                                                       cut=True))
        # the main bore line, through every bulkhead
        self.main_at = Datum.frame(at=(BLOCK_REAR * mm, 0 * mm, 0 * mm), normal="+x")
        self.main_bore = Extrude(Sketch.circle(MAIN_BORE / 2 * mm).on(self.main_at), until="all", cut=True)
        # the bores, from the deck into the bays
        self.deck_at = Datum.frame(at=(0 * mm, 0 * mm, DECK_Z * mm), normal="+z")
        for i, x in enumerate(CYL_X):
            at = Datum.frame(at=(x * mm, 0 * mm, DECK_Z * mm), normal="+z")
            setattr(self, f"bore_at_{i + 1}", at)
            setattr(self, f"bore_{i + 1}", Extrude(Sketch.circle(BORE / 2 * mm).on(at), (DECK_Z - BORE_BOTTOM) * mm,
                                                   cut=True))
        # the head bolts' taps, down from the deck into their bosses
        self.head_taps = Holes(hole.tapped(M10, thread_length=HEAD_TAP_THREAD * mm), depth=HEAD_TAP_DEPTH * mm,
                               at=[(x * mm, y * mm) for x, y in HEAD_BOLTS]).through(self.deck_at)
        # the coolant transfer holes through the deck, either side of each bore
        self.transfer = Holes(TRANSFER * mm, at=[(x * mm, s * TRANSFER_Y * mm) for x in CYL_X for s in (1, -1)]
                              ).through(self.deck_at)
        # the core plug bores, square to x (not to the drafted wall)
        y = surface_y(CORE_PLUG_Z)
        for i, x in enumerate(CORE_PLUG_X):
            at = Datum.frame(at=(x * mm, -y * mm, CORE_PLUG_Z * mm), normal="-y")
            setattr(self, f"plug_at_{i + 1}", at)
            setattr(self, f"plug_{i + 1}", Holes(hole.bore(CORE_PLUG_D * mm, fit="press")).through(at))
        # the cap bolts' taps, up into each bulkhead from its register's roof
        for i in range(len(MAIN_X)):
            at = Datum.frame(at=(cap_x(i) * mm, 0 * mm, 0 * mm), normal="-z")
            setattr(self, f"cap_tap_at_{i + 1}", at)
            setattr(self, f"cap_taps_{i + 1}", Holes(hole.tapped(M10, thread_length=CAP_TAP_THREAD * mm),
                                                     depth=CAP_TAP_DEPTH * mm,
                                                     at=[(0 * mm, CAP_BOLT_Y * mm), (0 * mm, -CAP_BOLT_Y * mm)]).through(at))
        # the gallery: drilled from the front through to the rear, tapped for a plug at each end
        self.gallery_at = Datum.frame(at=(BLOCK_FRONT * mm, GALLERY_Y * mm, GALLERY_Z * mm), normal="-x")
        self.gallery = Holes(GALLERY_D * mm, until="all").through(self.gallery_at)
        plug = thread.metric(GALLERY_PLUG.split()[-1])
        self.gallery_front_tap = Holes(hole.tapped(plug), depth=14 * mm).through(self.gallery_at)
        self.gallery_rear_at = Datum.frame(at=(BLOCK_REAR * mm, GALLERY_Y * mm, GALLERY_Z * mm), normal="+x")
        self.gallery_rear_tap = Holes(hole.tapped(plug), depth=14 * mm).through(self.gallery_rear_at)
        # the feeds: from each main bore toward the gallery's axis (radial where they leave the bore)
        r = math.hypot(GALLERY_Y, GALLERY_Z)
        ny, nz = -GALLERY_Y / r, -GALLERY_Z / r  # out of the material at the bore: toward the main's axis
        for i, x in enumerate(MAIN_X):
            at = Datum.frame(at=(x * mm, -ny * MAIN_BORE / 2 * mm, -nz * MAIN_BORE / 2 * mm), normal=(0, ny, nz))
            setattr(self, f"feed_at_{i + 1}", at)
            setattr(self, f"feed_{i + 1}", Holes(FEED_D * mm).through(at))
        # the oil pressure switch's port, into the gallery
        self.switch_at = Datum.frame(at=(SWITCH_X * mm, SWITCH_FACE * mm, GALLERY_Z * mm), normal="-y")
        self.switch_port = Holes(hole.tapped(thread.metric(SWITCH_THREAD), thread_length=8 * mm), depth=14 * mm).through(
            self.switch_at)  # into the gallery, no further
        # the head's dowels
        self.dowel_holes = Holes(hole.dowel("ISO 2338 10 m6"), depth=DOWEL_HOLE * mm,
                                 at=[(x * mm, y * mm) for x, y in DOWELS]).through(self.deck_at)
        self.fit(self.dowel_holes, "H7")  # drilled and reamed: the pin's light press
        # what is machined after casting, and what the cores form
        deck, sump = self.body.side[len(OUTLINE) - 1], self.body.side[2 * len(OUTLINE) - 1]
        self.machined(self.body.start, self.body.end, deck, sump, self.main_bore, self.gallery_boss.side[GALLERY_BOSS_FACE],
                      *(getattr(self, f"bore_{i + 1}") for i in range(len(CYL_X))),
                      *(getattr(self, f"register_{i + 1}") for i in range(len(MAIN_X))),
                      self.gallery_boss.start, self.gallery_boss.end)
        self.cored(self.jacket, self.barrels, *(getattr(self, f"bolt_boss{r}_{i + 1}") for r in ("",)
                                                for i in range(len(HEAD_BOLTS))),
                   self.jacket_floor, self.jacket_roof, core="water jacket core")
        self.port("deck", deck)
        self.allow("hole-edge", on=self.transfer, reason="the transfer holes open into the water jacket by design")
        for i in range(len(CORE_PLUG_X)):
            self.allow("hole-edge", on=getattr(self, f"plug_{i + 1}"), reason="a core print's bore opens into the "
                       "water jacket by design")
        self.allow("hole-edge", on=self.gallery, reason="the gallery is met by its feeds and the switch's port by design")
        self.cored(*(getattr(self, f"{name}_{i + 1}") for name in ("bay", "bay_round", "bay_round_back") for i in range(len(BAYS))),
                   core="crankcase core")
