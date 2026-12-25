"""The cylinder block: a grey-iron (EN-GJL-250) sand casting, closed deck, deep skirt, five main bulkheads, the water
jacket round four siamese barrels (a sand core, its prints closed by core plugs), the oil gallery cast in a boss along
the exhaust side's skirt.

Cast with the deck up (the pattern drawn along +z): the skirt drafted from the crank's axis down, the barrel's walls from
the shoulder up; the crankcase bays and the jacket are cores. Machined: the deck, the sump face, the front and rear
faces, the bores (bored and honed), the main bore line (line bored with the caps on), the cap registers; drilled: the
gallery from the front, its feeds down through it to each main bore, the transfer holes, the core plug bores, the cap bolts' taps,
the switch's port, the dowel holes and the head bolts' taps (each in a boss cast up through the jacket)."""
import math

from aicad import (
    M6,
    M8,
    M10,
    Datum,
    Draft,
    Extrude,
    Fillet,
    Holes,
    Part,
    Sketch,
    deg,
    hole,
    mm,
    thread,
    xyz,
)
from aicad.kits import mech
from model.block.dims import (
    BARREL_R,
    BAY,
    BAYS,
    BORE_BOTTOM,
    CAP_BOLT_Y,
    CAP_SEAT_Y,
    CAP_TAP_DEPTH,
    CAP_TAP_THREAD,
    CORE_PLUG_D,
    CORE_PLUG_X,
    CORE_PLUG_Z,
    DECK_T,
    DOWEL_HOLE,
    DOWELS,
    FEED_D,
    FEED_PLUG,
    FEED_SEAT_D,
    GALLERY_BOSS,
    GALLERY_BOSS_FACE,
    GALLERY_BOSS_TOP,
    GALLERY_D,
    GALLERY_PLUG,
    GALLERY_Y,
    GALLERY_Z,
    JACKET_BOTTOM,
    JACKET_INLET,
    JACKET_R,
    JACKET_TOP,
    MOUNT_BOLT_Z,
    MOUNT_BOSS_DRAFT,
    MOUNT_BOSS_TOP,
    MOUNT_BOSS_W,
    MOUNT_BOSS_Y,
    MOUNT_BOSS_Z,
    MOUNT_FACE_Y,
    MOUNT_TAP_DEPTH,
    MOUNT_TAP_THREAD,
    MOUNT_X,
    OUTLINE,
    PUMP_LUG,
    PUMP_LUG_DRAFT,
    PUMP_LUG_FILLET,
    PUMP_LUG_L,
    RISER_D,
    RISER_PLUG,
    RISER_Z,
    RISERS,
    SWITCH_FACE,
    SWITCH_THREAD,
    SWITCH_X,
    TRANSFER,
    TRANSFER_Y,
    UPPER,
    cap_width,
    cap_x,
    feed_line,
)
from model.cooling.dims import PUMP_BOLTS
from model.dims import (
    BLOCK_FRONT,
    BLOCK_REAR,
    BORE,
    BORE_FIT,
    BORE_PITCH,
    CYL_X,
    DECK_Z,
    GRADES,
    HEAD_BOLTS,
    MAIN_BORE,
    MAIN_SHELL_W,
    MAIN_X,
    SUMP_Z,
)
from model.frames import frame, pattern
from model.head.dims import HEAD_TAP_DEPTH, HEAD_TAP_THREAD
from model.lubrication.dims import HOUSING_BOLTS, SUMP_BOLT_Y, SUMP_BOLTS_X
from model.timing.cover import LOWER_POSTS
from model.timing.dims import IDLER, STUD_TAP, TENSIONER, spring_post, stud_at

HEAD_BOSS_R = 8.0  # the head bolts' bosses through the jacket
END_BOSS_BOTTOM = DECK_Z - HEAD_TAP_DEPTH - 8.3  # 162: 5mm of metal and more under the tap's drilled point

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
        self.pump_lug = Extrude(Sketch.polygon(points=[(y * mm, z * mm) for y, z in PUMP_LUG]).on(self.front_at),
                                PUMP_LUG_L * mm)
        self.pump_lug_foot = Datum.frame(at=(BLOCK_FRONT * mm, 0 * mm, PUMP_LUG[0][1] * mm), normal="+z")
        self.pump_lug_draft = Draft(self.pump_lug.end, PUMP_LUG_DRAFT * deg, neutral=self.pump_lug_foot)
        self.pump_lug_root = Fillet(FILLET * mm, edges_between=(self.pump_lug.side[1], self.body.side[5]))
        # behind the lug, down in the boss's own root (boss_root): the smaller radius lies inside that one
        self.pump_lug_heel = Fillet(PUMP_LUG_FILLET * mm,
                                    edges_between=(self.pump_lug.end, self.gallery_boss.side[GALLERY_BOSS_TOP]))
        # the engine mounts' bosses on the skirt, each side at main 2 (model/mounts): drafted down from the crank's axis
        # with the skirt's half of the mould, their tops up from it with the barrel's; each face milled flat and tapped for its bracket's two M10s
        mounts = []
        for side, key in ((1, "in"), (-1, "ex")):
            y0, y1 = MOUNT_BOSS_Y
            top = MOUNT_BOSS_Z[1] + MOUNT_BOSS_TOP
            halves = []  # each side of the crank's axis, where the skirt's outside turns: narrower away from it, as the
            # skirt is (drafted one way right through, its top's sides leaned against the wall's)
            for part, n, reach in (("boss", "-z", MOUNT_BOSS_Z[1] - MOUNT_BOSS_Z[0]), ("crown", "+z", MOUNT_BOSS_TOP)):
                at = Datum.frame(at=(MOUNT_X * mm, side * (y0 + y1) / 2 * mm, MOUNT_BOSS_Z[1] * mm), normal=n)
                setattr(self, f"mount_{part}_at_{key}", at)
                halves.append(Extrude(Sketch.rect(MOUNT_BOSS_W * mm, (y1 - y0) * mm).on(at), reach * mm,
                                      taper=MOUNT_BOSS_DRAFT * deg))
                setattr(self, f"mount_{part}_{key}", halves[-1])
            boss, crown = halves
            setattr(self, f"mount_root_{key}", Fillet(FILLET * mm, edges_between=([boss.side, crown.side],
                                                                                 self.body.side)))
            setattr(self, f"mount_foot_{key}", Fillet(FILLET * mm, edges_between=(boss.end, self.body.side)))
            setattr(self, f"mount_head_{key}", Fillet(FILLET * mm, edges_between=(crown.end, self.body.side)))
            mid = (MOUNT_BOSS_Z[0] + MOUNT_BOSS_Z[1]) / 2
            out = "+y" if side > 0 else "-y"
            # the face milled over the whole boss (5mm past it all round)
            milled = Datum.frame(at=(MOUNT_X * mm, side * (y1 + 1) * mm, (MOUNT_BOSS_Z[0] + top) / 2 * mm), normal=out)
            setattr(self, f"mount_mill_at_{key}", milled)
            face = Extrude(Sketch.rect((MOUNT_BOSS_W + 10) * mm, (top - MOUNT_BOSS_Z[0] + 10) * mm
                                       ).on(milled), (y1 + 1 - MOUNT_FACE_Y) * mm, cut=True)
            setattr(self, f"mount_face_{key}", face)
            tap_at = Datum.frame(at=(MOUNT_X * mm, side * MOUNT_FACE_Y * mm, mid * mm), normal=out)
            setattr(self, f"mount_tap_at_{key}", tap_at)
            setattr(self, f"mount_taps_{key}", Holes(hole.tapped(M10, thread_length=MOUNT_TAP_THREAD * mm),
                                                     depth=MOUNT_TAP_DEPTH * mm,
                                                     at=[xyz(MOUNT_X * mm, side * MOUNT_FACE_Y * mm, z * mm)
                                                         for z in MOUNT_BOLT_Z]).through(tap_at))
            mounts.append(face)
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
        # the head bolts' bosses, up through the jacket under the deck (the jacket core's holes). The end mains' reach
        # from the end barrel to the jacket's wall: they hang from the deck only as deep as their taps need, so the
        # core runs on under them round the barrel's end (from the floor they shut a pocket off there: issue #322)
        self.end_bosses_at = Datum.frame(at=(0 * mm, 0 * mm, END_BOSS_BOTTOM * mm), normal="+z")
        for i, (x, y) in enumerate(HEAD_BOLTS):
            at, z = ((self.end_bosses_at, END_BOSS_BOTTOM) if x in (MAIN_X[0], MAIN_X[-1])
                     else (self.barrels_at, JACKET_BOTTOM))
            setattr(self, f"bolt_boss_{i + 1}", Extrude(Sketch.circle(HEAD_BOSS_R * mm).on(
                at, offset=(x * mm, y * mm)), (JACKET_TOP - z) * mm))
        # rounding the bosses where they meet the barrels' fillets fails on sliver edges: each boss's corners with
        # the jacket core's walls, barrels, floor and roof, allowed as pairs
        self.allow("cast-inside-corner", on=[getattr(self, f"bolt_boss_{i + 1}") for i in range(len(HEAD_BOLTS))],
                   with_=[self.jacket, self.barrels, self.jacket_floor, self.jacket_roof],
                   reason="the head bolts' bosses stand in the water jacket's core against its walls, barrels, floor "
                   "and roof; the core box rounds them (a fillet there fails on sliver edges)")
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
        self.fit(self.main_bore, BORE_FIT, grades=GRADES)  # line bored, each saddle's bore measured and graded
        for i, m in enumerate(MAIN_X):  # each upper shell's tang in a notch at its saddle's split face
            mech.tang_notch(self, f"tang_notch_{i + 1}", UPPER, at=((m - MAIN_SHELL_W / 2) * mm, 0 * mm, 0 * mm),
                            axis="+x")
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
        # the coolant transfer holes through the deck, either side of each bore: down into the jacket only
        self.transfer = Holes(TRANSFER * mm, depth=(DECK_T + 2.0) * mm,
                              at=[(x * mm, s * TRANSFER_Y * mm) for x in CYL_X for s in (1, -1)]).through(self.deck_at)
        # the core plug bores, square to x (not to the drafted wall)
        y = surface_y(CORE_PLUG_Z)
        for i, x in enumerate(CORE_PLUG_X):
            at = Datum.frame(at=(x * mm, -y * mm, CORE_PLUG_Z * mm), normal="-y")
            setattr(self, f"plug_at_{i + 1}", at)
            # into the jacket only: through the wall, 1mm past its inside (not on through the barrels' webs)
            setattr(self, f"plug_{i + 1}", Holes(hole.bore(CORE_PLUG_D * mm, fit="press"),
                                                 depth=(y - JACKET_R + 1.0) * mm).through(at))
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
        plug = thread.metric(GALLERY_PLUG.split()[-1])  # the front's mouth opens on the oil pump's plate (its gland)
        self.gallery_rear_at = Datum.frame(at=(BLOCK_REAR * mm, GALLERY_Y * mm, GALLERY_Z * mm), normal="+x")
        self.gallery_rear_tap = Holes(hole.tapped(plug), depth=14 * mm).through(self.gallery_rear_at)
        # the feeds: each drilled from outside, down through the boss and the gallery to its main bore's crown (the upper
        # shell's oil hole), a seat milled square to it for its plug, its mouth tapped (`feed_line`)
        seats = []
        for i in range(len(MAIN_X)):
            seat, out, length = feed_line(i)
            at = Datum.frame(at=tuple(c * mm for c in seat), normal=out)
            setattr(self, f"feed_at_{i + 1}", at)
            clear = Datum.frame(at=tuple((c + FEED_SEAT_D * o) * mm for c, o in zip(seat, out)), normal=out)
            setattr(self, f"feed_seat_at_{i + 1}", clear)
            seats.append(Extrude(Sketch.circle(FEED_SEAT_D / 2 * mm).on(clear), FEED_SEAT_D * mm, cut=True))
            setattr(self, f"feed_seat_{i + 1}", seats[-1])
            # on past the crown until its whole round is through into the bore, which it meets leaning
            past = FEED_D / 2 * math.hypot(out[0], out[1]) / out[2] + 0.5
            setattr(self, f"feed_{i + 1}", Holes(FEED_D * mm, depth=(length + past) * mm, until="all").through(at))
            setattr(self, f"feed_tap_{i + 1}", Holes(hole.tapped(thread.metric(FEED_PLUG.split()[-1])),
                                                     depth=9 * mm).through(at))
        self.allow("cnc-undercut", on=seats, reason="each milled square to its feed, in the leaning set-up that drills it")
        # the head's oil: at each end a cross drilling from the boss's face through the gallery to the riser, plugged
        # at its mouth (until="all": to its depth through the gallery on to the riser, as meant); the riser up from it
        # through the deck
        for i, (x, y) in enumerate(RISERS):
            at = Datum.frame(at=(x * mm, SWITCH_FACE * mm, RISER_Z * mm), normal="-y")
            setattr(self, f"riser_cross_at_{i + 1}", at)
            setattr(self, f"riser_cross_{i + 1}", Holes(RISER_D * mm, depth=(y - SWITCH_FACE + RISER_D / 2) * mm,
                                                        until="all").through(at))
            setattr(self, f"riser_tap_{i + 1}", Holes(hole.tapped(thread.metric(RISER_PLUG.split()[-1])),
                                                      depth=12 * mm).through(at))
            setattr(self, f"riser_{i + 1}", Holes(RISER_D * mm, depth=(DECK_Z - RISER_Z) * mm).through(
                frame(self, f"riser_at_{i + 1}", x, y, DECK_Z, "+z")))
        self.allow("hole-edge", on=[getattr(self, f"riser_cross_{i + 1}") for i in range(len(RISERS))],
                   with_=[getattr(self, f"riser_{i + 1}") for i in range(len(RISERS))],
                   reason="each riser's cross drilling ends in its riser, which rises from it to the deck, by design")
        rear = max(range(len(RISERS)), key=lambda i: RISERS[i][0]) + 1  # the riser by the gallery's rear mouth
        self.allow("hole-edge", on=self.gallery_rear_tap,
                   with_=[getattr(self, f"riser_cross_{rear}"), getattr(self, f"riser_tap_{rear}")],
                   reason="the rear riser's cross drilling and its plug's tap meet the gallery's plugged rear mouth "
                   "(its tap's bore is the gallery's) by design")
        # the water pump's outlet into the jacket, from the front face
        jy, jz, jd, jdepth = JACKET_INLET
        self.jacket_inlet = Holes(jd * mm, depth=jdepth * mm).through(
            frame(self, "jacket_inlet_at", BLOCK_FRONT, jy, jz, "-x"))
        self.allow("hole-edge", on=self.jacket_inlet, with_=self.jacket, reason="the pump's outlet opens into the jacket "
                   "through its round end by design")
        # the front face's taps: the oil pump's and the water pump's bolts, the timing rollers' bolts, the tensioner
        # spring's post, a timing cover's post
        front = [(y, z) for y, z in HOUSING_BOLTS]
        oil_pump_taps_at_f, oil_pump_taps_at_o = pattern(self, "oil_pump_taps_at", (BLOCK_FRONT, 0, 0), "-x",
            [(BLOCK_FRONT, y, z) for y, z in front])
        self.oil_pump_taps = Holes(hole.tapped(M8, thread_length=16 * mm), depth=20 * mm, at=oil_pump_taps_at_o).through(oil_pump_taps_at_f)
        water_pump_taps_at_f, water_pump_taps_at_o = pattern(self, "water_pump_taps_at", (BLOCK_FRONT, 0, 0), "-x",
            [(BLOCK_FRONT, y, z) for y, z in PUMP_BOLTS])
        self.water_pump_taps = Holes(hole.tapped(M6, thread_length=12 * mm), depth=15 * mm, at=water_pump_taps_at_o).through(water_pump_taps_at_f)
        # the timing cover's centre post, over cylinder 1's jacket: the front wall is 7.75mm thick there, so its tap
        # goes through it (threaded the whole wall) into the jacket, the post's M6 x 12 stud sealed in it, its tip
        # 2.25mm clear of the barrel (a 15mm blind tap, as the water pump's, ran 0.75mm into the barrel's side:
        # cut-second-wall, once the block's part-wide allow of it went)
        post_y, post_z = LOWER_POSTS[0]
        self.cover_post_tap = Holes(hole.tapped(M6)).through(
            frame(self, "cover_post_tap_at", BLOCK_FRONT, post_y, post_z, "-x"))
        roller_taps_at_f, roller_taps_at_o = pattern(self, "roller_taps_at", (BLOCK_FRONT, 0, 0), "-x",
            [(BLOCK_FRONT, y, z) for y, z in (stud_at(TENSIONER), IDLER)])
        self.roller_taps = Holes(hole.tapped(M10, thread_length=20 * mm), depth=STUD_TAP * mm, at=roller_taps_at_o).through(roller_taps_at_f)
        py, pz = spring_post()  # its tap 4mm short of cylinder 1's bore
        self.spring_post_tap = Holes(hole.tapped(M8, thread_length=17 * mm), depth=19 * mm).through(
            frame(self, "spring_post_at", BLOCK_FRONT, py, pz, "-x"))
        # the sump's bolts, up into the skirt under the bulkheads, 1mm short of the exhaust mount's lower tap
        sump_taps_at_f, sump_taps_at_o = pattern(self, "sump_taps_at", (0, 0, SUMP_Z), "-z",
            [(x, s * SUMP_BOLT_Y, SUMP_Z) for x in SUMP_BOLTS_X[1:] for s in (1, -1)])
        self.sump_taps = Holes(hole.tapped(M6, thread_length=11 * mm), depth=14 * mm, at=sump_taps_at_o).through(sump_taps_at_f)
        # the oil pressure switch's port, into the gallery
        self.switch_at = Datum.frame(at=(SWITCH_X * mm, SWITCH_FACE * mm, GALLERY_Z * mm), normal="-y")
        self.switch_port = Holes(hole.tapped(thread.metric(SWITCH_THREAD), thread_length=10 * mm), depth=14 * mm).through(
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
                      self.gallery_boss.start, self.gallery_boss.end, *(m.end for m in mounts), *seats)
        # the jacket core's prints come out through the wall where its plugs go: cast, then bored to the plugs' press
        plugs = [getattr(self, f"plug_{i + 1}") for i in range(len(CORE_PLUG_X))]
        self.machined(*plugs)
        self.cored(self.jacket, self.barrels, *plugs, *(getattr(self, f"bolt_boss{r}_{i + 1}") for r in ("",)
                                                        for i in range(len(HEAD_BOLTS))),
                   core="water jacket core")
        self.port("deck", deck)
        self.allow("hole-edge", on=self.gallery, with_=[self.switch_port, *(getattr(self, f"feed{w}_{i + 1}")
                                                                          for i in range(len(MAIN_X)) for w in ("", "_tap")),
                                                       *(getattr(self, f"riser_cross_{i + 1}") for i in range(len(RISERS)))],
                   reason="the gallery is met by its feeds, the switch's port and the risers' cross drillings by design")
        self.cored(*(getattr(self, f"{name}_{i + 1}") for name in ("bay",) for i in range(len(BAYS))),
                   core="crankcase core")
