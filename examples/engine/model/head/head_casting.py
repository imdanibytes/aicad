"""The cylinder head: an aluminium (EN AC-42100, AlSi7Mg0.3, T6) sand casting with cored ports and water galleries,
four pent-roof chambers, sixteen valves' seats and guides (pressed-in parts: `model/head/assembly.py`), the buckets'
bores, the two camshafts' bearings (plain bores in the aluminium, line bored with the caps on), the spark plugs'
wells and the head bolts' pockets.

Cast face down with the pattern drawn up along +z, the parting at the cam cover's face: the outside drafted, the
valley drafted, the spark plug towers tapered; the ports and the water galleries are cores. Machined: the face, the
cam cover's face, the ends, the manifolds' faces, the chambers (milled for a measured volume), the cam saddles and
their bores (line bored), the seat inserts' and guides' bores, the buckets' bores, the spring pockets; drilled: the
plug wells and their threads, the head bolts' pockets and holes, the dowel holes, the transfer holes, the cap bolts'
taps and the oil risers, galleries and feeds.

The chamber (`pent_roof`): the face cut in a circle CHAMBER_R round the bore's axis up to the ridge, and the material
above the roof's two planes put back, each plane through the ridge (ROOF_H over the face, along x) and the circle's
edge in the face, square to its side's valves."""
import math

from aicad import (
    M6,
    M8,
    M10,
    Datum,
    Extrude,
    Fillet,
    Holes,
    Part,
    Sketch,
    Spine,
    Sweep,
    deg,
    hole,
    mm,
    thread,
    xyz,
)
from model.block.block_casting import mirrored
from model.block.dims import DOWEL, DOWELS
from model.cooling.dims import STAT_BOLTS
from model.dims import (
    CAM_Z,
    CHAMBER_R,
    CYL_X,
    EXHAUST_HEAD_D,
    HEAD_BOLTS,
    HEAD_Z,
    INTAKE_HEAD_D,
    ROOF_H,
    cam_y,
    valve_line,
    valve_point,
    valves,
)
from model.frames import frame as named_frame
from model.frames import pattern
from model.head.dims import (
    CAP_BOLT_DY,
    CAP_TAP_DEPTH,
    CAP_TAP_THREAD,
    COVER_LUG_H,
    COVER_LUG_R,
    COVER_LUG_X,
    COVER_LUG_Y,
    COVER_TAP_DEPTH,
    COVER_TAP_THREAD,
    FEED_D,
    FILLET,
    FLOOR_Z,
    HEAD_BOLT_POCKET,
    HEAD_BOLT_SEAT,
    HEAD_FRONT,
    HEAD_REAR,
    MANIFOLD_TAP_DEPTH,
    MANIFOLD_TAP_THREAD,
    MANIFOLD_Y,
    OIL_D,
    OIL_DY,
    OIL_END,
    OIL_PLUG,
    OIL_RISER,
    OIL_Z,
    OUTLINE,
    PLUG_BOSS,
    PLUG_SEAT_Z,
    PLUG_THREAD,
    PLUG_TOWER_R,
    PLUG_WELL,
    PORT_BEND,
    PORT_D,
    PORT_S,
    RUNNER_RISE,
    SADDLE_HALF,
    SADDLES,
    TOP_Z,
    TRANSFER,
    TRANSFER_Y,
    VALLEY_CORNER,
    VALLEY_DRAFT,
    VALLEY_X,
    VALLEY_Y,
    WATER_D,
    WATER_END,
    WATER_Y,
    WATER_Z,
    manifold_bolts,
    oil_side_y,
)
from model.timing.cover import UPPER_POSTS
from model.valvetrain.dims import (
    BUCKET_D,
    BUCKET_FIT,
    BUCKET_H,
    GUIDE_D,
    GUIDE_FIT,
    JOURNAL_D,
    JOURNAL_FIT,
    SEAT_FIT,
    SEAT_INSERT_H,
    face_s,
    spring_seat_s,
)

LENGTH = HEAD_REAR - HEAD_FRONT
END_BOLT_X = 150.0  # the head bolts at the end mains (|x| 172) are past this
SPRING_POCKET = 27.0    # the spring pocket's bore (the spring's 24.9 outside)
FULL_LIFT = 8.5         # the most a valve opens: the buckets' bores run 1.5mm past their skirts there


def insert_d(side: int) -> float:
    """A seat insert's outside: 1mm over its valve's head."""
    return (INTAKE_HEAD_D if side > 0 else EXHAUST_HEAD_D) + 1.0


def rounded_rect(w: float, h: float, r: float):
    """A w x h rectangle about its middle, its corners rounded to r."""
    path = Sketch.path(start=(-w / 2 * mm, -h / 2 * mm))
    for p in ((w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        path = path.line_to((p[0] * mm, p[1] * mm)).fillet(r * mm)
    return path.close(fillet=r * mm)


def wedge(side: int, r: float, h: float):
    """The material over a roof's plane, in (y, z) from the head's face at the chamber's axis: up to 1mm over the
    ridge and 1mm out past the circle's edge (both in the casting's material), counterclockwise."""
    if side > 0:
        pts = [(0, h), (r, 0), (r + 1, 0), (r + 1, h + 1), (0, h + 1)]
    else:
        pts = [(0, h), (0, h + 1), (-r - 1, h + 1), (-r - 1, 0), (-r, 0)]
    return Sketch.polygon(points=[(y * mm, z * mm) for y, z in pts])


def pent_roof(part, name: str, x: float, z0: float, cut: bool) -> None:
    """A pent-roof chamber at x on a face at z0: in a casting (`cut`), the circle cut up to the ridge and the roofs'
    wedges put back; in the chamber's own solid (`not cut`, `ChamberSpace`), the circle's cylinder with the wedges cut
    away. Its features `<name>`, `<name>_roof_in`, `<name>_roof_ex`."""
    face = Datum.frame(at=(x * mm, 0 * mm, z0 * mm), normal="-z" if cut else "+z")
    setattr(part, f"{name}_at", face)
    setattr(part, name, Extrude(Sketch.circle(CHAMBER_R * mm).on(face), ROOF_H * mm, cut=cut))
    # the wedges run along +x from the circle's front (an add) or along -x from its rear (a cut runs against n)
    end = x - CHAMBER_R - 1 if cut else x + CHAMBER_R + 1
    side_at = Datum.frame(at=(end * mm, 0 * mm, z0 * mm), normal="+x")
    setattr(part, f"{name}_side_at", side_at)
    for side, key in ((1, "in"), (-1, "ex")):
        setattr(part, f"{name}_roof_{key}", Extrude(wedge(side, CHAMBER_R, ROOF_H).on(side_at),
                                                    (2 * CHAMBER_R + 2) * mm, cut=not cut))


PROBE_S = 12.0          # the ports' probes: up the valve's axis from its seat (over the insert's 6), and off the stem
PROBE_DX = 6.5          # along x, inside the exhaust's Ø23 port


class HeadCasting(Part):
    process = "cast"
    material = "aluminium_a356"

    def build(self):
        # the outside: one section along x, front face to rear
        self.front_at = Datum.frame(at=(HEAD_FRONT * mm, 0 * mm, 0 * mm), normal="+x")
        self.body = Extrude(mirrored(OUTLINE).on(self.front_at), LENGTH * mm)
        # the cam cover's lugs on the outside under the top face (drafted, wider at the top)
        for side, key, wall in ((1, "in", 2), (-1, "ex", 2 * len(OUTLINE) - 4)):
            for i, x in enumerate(COVER_LUG_X):
                lug = Extrude(Sketch.circle(COVER_LUG_R * mm).on(named_frame(
                    self, f"cover_lug_at_{key}_{i + 1}", x, side * COVER_LUG_Y, TOP_Z, "-z")), COVER_LUG_H * mm,
                    taper=VALLEY_DRAFT * deg)
                setattr(self, f"cover_lug_{key}_{i + 1}", lug)
                setattr(self, f"cover_lug_root_{key}_{i + 1}", Fillet(FILLET * mm, edges_between=(lug.side,
                                                                                               self.body.side[wall])))
        self.allow("cast-inside-corner", on=[getattr(self, f"cover_lug_{key}_{i + 1}") for key in ("in", "ex")
                                             for i in range(len(COVER_LUG_X))], with_=self.body,
                   reason="the cam cover's lugs' feet under the side walls, blended by the pattern maker: aicad's "
                   "Fillet fails on them once the lugs' roots are filleted, and the reverse (issue I4)")
        # the valley over the floor, drafted; the cam saddles and the spark plugs' towers stand in it
        self.top_at = Datum.frame(at=(0 * mm, 0 * mm, TOP_Z * mm), normal="+z")
        self.valley = Extrude(rounded_rect(2 * VALLEY_X, 2 * VALLEY_Y, VALLEY_CORNER).on(self.top_at),
                              (TOP_Z - FLOOR_Z) * mm, taper=VALLEY_DRAFT * deg, cut=True)
        self.valley_floor = Fillet(FILLET * mm, edges_of=self.valley.end)
        self.floor_at = Datum.frame(at=(0 * mm, 0 * mm, FLOOR_Z * mm), normal="+z")
        saddles, bores = [], []
        for side, key in ((1, "in"), (-1, "ex")):
            for i, (x, w) in enumerate(SADDLES):
                if abs(x) > VALLEY_X - w:  # an end saddle runs on into its end wall
                    x, w = x + (1.0 if x > 0 else -1.0), w + 2.0
                box = Extrude(Sketch.rect(w * mm, 2 * SADDLE_HALF * mm).on(
                    self.floor_at, offset=(x * mm, cam_y(side) * mm)), (CAM_Z - FLOOR_Z) * mm)
                setattr(self, f"saddle_{key}_{i + 1}", box)
                saddles.append(box)
        for i, x in enumerate(CYL_X):
            setattr(self, f"tower_{i + 1}", Extrude(Sketch.circle(PLUG_TOWER_R * mm).on(
                self.floor_at, offset=(x * mm, 0 * mm)), (TOP_Z - FLOOR_Z) * mm, taper=VALLEY_DRAFT * deg))
            tower = getattr(self, f"tower_{i + 1}")
            setattr(self, f"tower_root_{i + 1}", Fillet(FILLET * mm, edges_between=(tower.side, self.valley.end)))
        # the chambers
        for i, x in enumerate(CYL_X):
            pent_roof(self, f"chamber_{i + 1}", x, HEAD_Z, cut=True)
        # each valve: its seat insert's bore, the port over it (cored), the guide's bore, the spring's pocket and the
        # bucket's bore, along its axis
        ports, bored = [], []
        for side, key in ((1, "in"), (-1, "ex")):
            _, (uy, uz) = valve_line(side)
            name = "intake" if side > 0 else "exhaust"
            a = math.radians(RUNNER_RISE)
            d = (0.0, side * math.cos(a), math.sin(a))
            s_floor = (FLOOR_Z - valve_line(side)[0][1]) / uz
            for j, (cyl, k) in enumerate(valves()):
                tag = f"{key}_{j + 1}"

                def frame(s, out, what):
                    at = Datum.frame(at=tuple(c * mm for c in valve_point(cyl, k, side, s)),
                                     normal=(0.0, out * uy, out * uz))
                    setattr(self, f"{what}_at_{tag}", at)
                    return at

                seat = frame(0.0, -1, "seat")
                setattr(self, f"seat_{tag}", Holes(insert_d(side) * mm, depth=SEAT_INSERT_H * mm).through(seat))
                self.fit(getattr(self, f"seat_{tag}"), SEAT_FIT[1])
                corner = valve_point(cyl, k, side, PORT_S)
                reach = 60.0
                end = (corner[0], corner[1] + reach * d[1], corner[2] + reach * d[2])
                spine = Spine.lines([tuple(c * mm for c in p) for p in (valve_point(cyl, k, side, 0.0), corner, end)],
                                    bend=PORT_BEND * mm)
                setattr(self, f"port_{tag}", Sweep(Sketch.circle(PORT_D[name] / 2 * mm), spine, cut=True))
                ports.append(getattr(self, f"port_{tag}"))
                # a probe in the port over the seat, off the stem toward the cylinder's middle: the passages'
                # checks find each valve's port from here (`model/breathing.py`)
                px, py, pz = valve_point(cyl, k, side, PROBE_S)
                probe = Datum.frame(at=((px - (2 * k - 1) * PROBE_DX) * mm, py * mm, pz * mm), normal=(0.0, -uy, -uz))
                setattr(self, f"probe_at_{tag}", probe)
                self.port(f"{name}_valve_{j + 1}", probe)
                s_seat = spring_seat_s(side)
                bore_floor = face_s(side) - BUCKET_H - FULL_LIFT - 1.5
                guide = frame(s_seat, 1, "guide")
                self.port(f"{name}_spring_{j + 1}", guide)  # the pocket's floor: its valve spring's seat
                setattr(self, f"guide_{tag}", Holes(GUIDE_D * mm, depth=(s_seat - PORT_S - 4) * mm).through(guide))
                self.fit(getattr(self, f"guide_{tag}"), GUIDE_FIT[1])
                pocket = frame(bore_floor, 1, "pocket")
                setattr(self, f"pocket_{tag}", Holes(SPRING_POCKET * mm, depth=(bore_floor - s_seat) * mm)
                        .through(pocket))
                top = frame(s_floor + 6.0, 1, "bucket")
                setattr(self, f"bucket_{tag}", Holes(BUCKET_D * mm, depth=(s_floor + 6.0 - bore_floor) * mm)
                        .through(top))
                self.fit(getattr(self, f"bucket_{tag}"), BUCKET_FIT[1])
                bored += [getattr(self, f"{w}_{tag}") for w in ("seat", "guide", "pocket", "bucket")]
        # the spark plugs: each well from the cover's face down to the plug's seat, the thread on into the chamber
        self.plug_well_at = Datum.frame(at=(0 * mm, 0 * mm, TOP_Z * mm), normal="+z")
        self.plug_wells = Holes(PLUG_WELL * mm, depth=(TOP_Z - PLUG_SEAT_Z) * mm,
                                at=[(x * mm, 0 * mm) for x in CYL_X]).through(self.plug_well_at)
        self.plug_seat_at = Datum.frame(at=(0 * mm, 0 * mm, PLUG_SEAT_Z * mm), normal="+z")
        self.plug_threads = Holes(hole.tapped(thread.metric(PLUG_THREAD), thread_length=PLUG_BOSS * mm),
                                  depth=(PLUG_BOSS + 3) * mm, at=[(x * mm, 0 * mm) for x in CYL_X]
                                  ).through(self.plug_seat_at)
        # the camshafts' bores, line bored through each saddle (the front one's through the front wall); the caps' taps
        for side, key in ((1, "in"), (-1, "ex")):
            for i, (x, w) in enumerate(SADDLES):
                x0, x1 = (HEAD_FRONT, x + w / 2) if i == 0 else (x - w / 2, x + w / 2)
                at = Datum.frame(at=(x0 * mm, cam_y(side) * mm, CAM_Z * mm), normal="-x")
                setattr(self, f"cam_bore_at_{key}_{i + 1}", at)
                bore = Extrude(Sketch.circle(JOURNAL_D / 2 * mm).on(at), (x1 - x0) * mm, cut=True)
                setattr(self, f"cam_bore_{key}_{i + 1}", bore)
                self.fit(bore, JOURNAL_FIT[1])
                bores.append(bore)
                if i == 0:  # the front wall's slot over the shaft, the front cap's nose in it (`CamCap`)
                    slot_at = Datum.frame(at=(HEAD_FRONT * mm, cam_y(side) * mm, CAM_Z * mm), normal="-x")
                    setattr(self, f"cam_slot_at_{key}", slot_at)
                    setattr(self, f"cam_slot_{key}", Extrude(
                        Sketch.rect(2 * SADDLE_HALF * mm, (TOP_Z - CAM_Z) * mm).on(
                            slot_at, offset=(0 * mm, (TOP_Z - CAM_Z) / 2 * mm)),
                        (x - w / 2 - HEAD_FRONT) * mm, cut=True))
                cap = Datum.frame(at=(x * mm, cam_y(side) * mm, CAM_Z * mm), normal="+z")
                setattr(self, f"cap_tap_at_{key}_{i + 1}", cap)
                setattr(self, f"cap_taps_{key}_{i + 1}", Holes(hole.tapped(M6, thread_length=CAP_TAP_THREAD * mm),
                                                               depth=CAP_TAP_DEPTH * mm,
                                                               at=[(0 * mm, CAP_BOLT_DY * mm),
                                                                   (0 * mm, -CAP_BOLT_DY * mm)]).through(cap))
        # the manifolds' studs' and bolts' taps in the side faces; the cam cover's in its lugs
        for side, key in ((1, "in"), (-1, "ex")):
            n = "+y" if side > 0 else "-y"
            f, o = pattern(self, f"manifold_taps_at_{key}", (0, side * MANIFOLD_Y, 0), n,
                           [(x, side * MANIFOLD_Y, z) for x, z in manifold_bolts(side)])
            setattr(self, f"manifold_taps_{key}", Holes(hole.tapped(M8, thread_length=MANIFOLD_TAP_THREAD * mm),
                                                        depth=MANIFOLD_TAP_DEPTH * mm, at=o).through(f))
            f, o = pattern(self, f"cover_taps_at_{key}", (0, 0, TOP_Z), "+z",
                           [(x, side * COVER_LUG_Y, TOP_Z) for x in COVER_LUG_X])
            setattr(self, f"cover_taps_{key}", Holes(hole.tapped(M6, thread_length=COVER_TAP_THREAD * mm),
                                                     depth=COVER_TAP_DEPTH * mm, at=o).through(f))
        # the head bolts: a pocket from the floor for each head, the clearance hole on down through the face. The
        # four end bolts' pockets (at the front and rear mains) stand under the valley's end walls' floor fillet and
        # draft: each is milled on up through them to the cover's face, a straight Ø20 column, so the bolt lifts out
        # (and goes in) square to the floor, its head clear (the end walls stay 6mm thick there)
        self.bolt_pockets = Holes(HEAD_BOLT_POCKET * mm, depth=(FLOOR_Z - HEAD_BOLT_SEAT) * mm,
                                  at=[(x * mm, y * mm) for x, y in HEAD_BOLTS]).through(self.floor_at)
        for i, (x, y) in enumerate((x, y) for x, y in HEAD_BOLTS if abs(x) > END_BOLT_X):
            setattr(self, f"bolt_relief_{i + 1}", Extrude(Sketch.circle(HEAD_BOLT_POCKET / 2 * mm).on(
                self.top_at, offset=(x * mm, y * mm)), (TOP_Z - FLOOR_Z) * mm, cut=True))
        self.bolt_seat_at = Datum.frame(at=(0 * mm, 0 * mm, HEAD_BOLT_SEAT * mm), normal="+z")
        self.bolt_holes = Holes(hole.clearance(M10), at=[(x * mm, y * mm) for x, y in HEAD_BOLTS]
                                ).through(self.bolt_seat_at)
        # the face: the block's dowels, the transfer holes up into the water galleries
        self.face_at = Datum.frame(at=(0 * mm, 0 * mm, HEAD_Z * mm), normal="-z")
        self.dowel_holes = Holes(hole.dowel(DOWEL), depth=10 * mm,
                                 at=[xyz(x=x * mm, y=y * mm) for x, y in DOWELS]).through(self.face_at)
        self.fit(self.dowel_holes, "H7")
        for side, key, x0, n in ((1, "in", HEAD_FRONT, "-x"), (-1, "ex", HEAD_REAR, "+x")):
            at = Datum.frame(at=(x0 * mm, side * WATER_Y * mm, WATER_Z * mm), normal=n)
            setattr(self, f"water_at_{key}", at)
            setattr(self, f"water_{key}", Holes(WATER_D * mm, depth=(abs(x0) + WATER_END) * mm).through(at))
        # (blind: up to 2mm over the galleries' axes, not on through to the valley's floor)
        self.transfer = Holes(TRANSFER * mm, depth=(WATER_Z - HEAD_Z + 2.0) * mm,
                              at=[xyz(x=x * mm, y=s * TRANSFER_Y * mm) for x in CYL_X for s in (1, -1)]).through(self.face_at)
        # the intake gallery's front mouth tapped for its plug; the thermostat housing's bolts in the rear face over
        # the exhaust gallery's mouth; the upper timing cover's posts in the front face
        self.water_plug_tap = Holes(hole.tapped(thread.metric("M14x1.5")), depth=14 * mm).through(self.water_at_in)
        stat_taps_at_f, stat_taps_at_o = pattern(self, "stat_taps_at", (HEAD_REAR, 0, 0), "+x",
            [(HEAD_REAR, y, z) for y, z in STAT_BOLTS])
        self.stat_taps = Holes(hole.tapped(M6, thread_length=12 * mm), depth=15 * mm, at=stat_taps_at_o).through(stat_taps_at_f)
        cover_taps_at_f, cover_taps_at_o = pattern(self, "cover_taps_at", (HEAD_FRONT, 0, 0), "-x",
            [(HEAD_FRONT, y, z) for y, z in UPPER_POSTS])
        self.cover_taps = Holes(hole.tapped(M6, thread_length=12 * mm), depth=15 * mm, at=cover_taps_at_o).through(cover_taps_at_f)
        # the oil: each side's riser from the face to its gallery, the gallery along under the journals (drilled from
        # its end, plugged), a feed from it up into each journal's bore
        seats = []
        for side, key, (rx, ry) in ((1, "in", OIL_RISER[0]), (-1, "ex", OIL_RISER[1])):
            gy = cam_y(side) + side * OIL_DY
            x0, n = (HEAD_REAR, "+x") if rx > 0 else (HEAD_FRONT, "-x")
            at = Datum.frame(at=(x0 * mm, gy * mm, OIL_Z * mm), normal=n)
            setattr(self, f"oil_gallery_at_{key}", at)
            setattr(self, f"oil_gallery_{key}", Holes(OIL_D * mm, depth=(abs(x0) + OIL_END) * mm).through(at))
            at = Datum.frame(at=(rx * mm, ry * mm, HEAD_Z * mm), normal="-z")
            setattr(self, f"oil_riser_at_{key}", at)
            setattr(self, f"oil_riser_{key}", Holes(OIL_D * mm, depth=(OIL_Z - HEAD_Z) * mm).through(at))
            edge = side * (OUTLINE[3][0] + 5.0)  # outside the side's face, clear of its widest, the top
            at = Datum.frame(at=(rx * mm, edge * mm, OIL_Z * mm), normal="+y" if side > 0 else "-y")
            setattr(self, f"oil_cross_at_{key}", at)
            # until="all": from the side's plugged mouth to its depth through the gallery on to the riser, as meant
            setattr(self, f"oil_cross_{key}", Holes(OIL_D * mm, depth=abs(edge - ry) * mm, until="all").through(at))
            # the gallery's end mouth and the cross drilling's side mouth, each tapped for its plug
            plug = thread.metric(OIL_PLUG.split()[-1])
            setattr(self, f"oil_gallery_tap_{key}", Holes(hole.tapped(plug), depth=12 * mm).through(
                getattr(self, f"oil_gallery_at_{key}")))
            setattr(self, f"oil_cross_tap_{key}", Holes(hole.tapped(plug), depth=9 * mm).through(
                named_frame(self, f"oil_cross_tap_at_{key}", rx, side * oil_side_y(), OIL_Z, "+y" if side > 0 else "-y")))
            # a seat milled round the cross drilling's mouth for the plug's sealing ring (`oil_side_y`)
            spot = OUTLINE[3][0] + 0.1
            seats.append(Extrude(Sketch.circle(9 * mm).on(named_frame(
                self, f"oil_spot_at_{key}", rx, side * spot, OIL_Z, "+y" if side > 0 else "-y")),
                (spot - oil_side_y()) * mm, cut=True))
            setattr(self, f"oil_spot_{key}", seats[-1])
            self.allow("hole-edge", on=getattr(self, f"oil_spot_{key}"), with_=self.body, reason="a milled seat, open "
                       "at the head's end and under the side face's lower edge; the ring bears inside both")
            self.allow("hole-edge", on=[getattr(self, f"oil_gallery_tap_{key}"), getattr(self, f"oil_cross_tap_{key}")],
                       with_=[getattr(self, f"oil_gallery_{key}"), getattr(self, f"oil_cross_{key}")],
                       reason="a plug's tapped mouth is the drilling's own end, where the other drilling meets it by "
                       "design")

            fy, fz = gy - cam_y(side), OIL_Z - CAM_Z
            reach = math.hypot(fy, fz)
            ny, nz = fy / reach, fz / reach
            for i, (x, _) in enumerate(SADDLES):
                at = Datum.frame(at=(x * mm, (cam_y(side) + JOURNAL_D / 2 * ny) * mm, (CAM_Z + JOURNAL_D / 2 * nz) * mm),
                                 normal=(0.0, -ny, -nz))
                setattr(self, f"oil_feed_at_{key}_{i + 1}", at)
                self.port(f"cam_feed_{key}_{i + 1}", at)
                setattr(self, f"oil_feed_{key}_{i + 1}", Holes(FEED_D * mm, depth=(reach - JOURNAL_D / 2) * mm)
                        .through(at))
        # what is machined after casting, and what the cores form
        n = len(OUTLINE)
        face, top = self.body.side[2 * n - 1], self.body.side[n - 1]
        self.machined(self.body.start, self.body.end, face, top, self.body.side[0], self.body.side[2 * n - 2],
                      *saddles, *bores, *seats, self.cam_slot_in, self.cam_slot_ex,
                      *(getattr(self, f"bolt_relief_{i + 1}") for i in range(4)),
                      *(getattr(self, f"chamber_{i + 1}{r}") for i in range(len(CYL_X)) for r in ("", "_roof_in",
                                                                                               "_roof_ex")))
        self.cored(*ports, core="port cores")
        self.port("face", face)
        self.port("top", top)
        self.allow("hole-edge", on=self.transfer, with_=[self.water_in, self.water_ex],
                   reason="the transfer holes open into the water galleries by design")
        for key in ("in", "ex"):
            self.allow("cnc-hole-depth", on=getattr(self, f"oil_gallery_{key}"), reason="gun-drilled from the head's "
                       "end, as an oil gallery the length of a head is; its far end is blind and holds no size")
            self.allow("hole-edge", on=getattr(self, f"oil_gallery_{key}"),
                       with_=[getattr(self, f"oil_feed_{key}_{i + 1}") for i in range(len(SADDLES))],
                       reason="the cam journals' feeds drop from the oil gallery by design")
