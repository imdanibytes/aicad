"""The exhaust manifold: a grey iron sand casting (SiMo ductile iron in practice; aicad's grey iron stands in), cored:
its flange on the head's exhaust face through the gasket, on five studs; four port blocks, each a chamber the width of
its cylinder's two port mouths; four primaries out of them, down and in, ending side by side in the collector (4 into
1); the collector's outlet down through the downpipe's flange; four bosses on the blocks' tops for the heat shield. In
the engine's axes.

Machined: the flange's face and its nuts' face, the outlet flange's face, the bosses' tops; drilled: the studs'
holes, the shield's and the downpipe's taps. Cored: the chambers, the primaries and the collector (one core); and outside,
round the primaries."""
from aicad import (
    M6,
    M8,
    M10,
    Draft,
    Extrude,
    Holes,
    Part,
    Sketch,
    Spine,
    Sweep,
    deg,
    hole,
    mm,
)
from model.dims import CYL_X
from model.exhaust.dims import (
    BLOCK_END,
    BLOCK_WALL,
    BOSS_D,
    BOSS_X,
    BOSS_Y,
    COLLECTOR,
    COLLECTOR_WALL,
    FLANGE_BACK,
    FLANGE_FRONT,
    FLANGE_X,
    FLANGE_Z,
    MOUTH_Z,
    OUTLET_D,
    OUTLET_FLANGE,
    OUTLET_STUDS,
    OUTLET_Z,
    PRIMARY_BEND,
    PRIMARY_D,
    PRIMARY_END_X,
    PRIMARY_END_Z,
    PRIMARY_START,
    PRIMARY_WALL,
    PRIMARY_Y,
    SHIELD_Z,
    WINDOW,
)
from model.frames import frame, pattern
from model.head.dims import manifold_bolts

DRAFT = 1.5
FILLET = 3.0


def spine(i: int, end_z: float) -> Spine:
    x = CYL_X[i]
    return Spine.lines([(x * mm, PRIMARY_START * mm, MOUTH_Z * mm), (x * mm, PRIMARY_Y * mm, MOUTH_Z * mm),
                        (PRIMARY_END_X[i] * mm, PRIMARY_Y * mm, end_z * mm)], bend=PRIMARY_BEND * mm)


class ExhaustManifold(Part):
    process = "cast"
    material = "grey_iron"

    def build(self):
        z0, z1 = FLANGE_Z
        w, h = WINDOW
        self.flange = Extrude(Sketch.rect(2 * FLANGE_X * mm, (z1 - z0) * mm).on(
            frame(self, "flange_at", 0, FLANGE_BACK, 0, "-y"), offset=(0 * mm, (z0 + z1) / 2 * mm)),
            (FLANGE_BACK - FLANGE_FRONT) * mm)
        out = -BLOCK_END + BLOCK_WALL + 2.0
        x0, x1, y0, y1, c0, c1 = COLLECTOR
        for i, x in enumerate(CYL_X):
            n = i + 1
            setattr(self, f"block_{n}", Extrude(Sketch.slot((w + 2 * BLOCK_WALL) * mm, (h + 2 * BLOCK_WALL) * mm).on(
                self.flange_at, offset=(x * mm, MOUTH_Z * mm)), (out + FLANGE_BACK) * mm))
            top = MOUTH_Z + h / 2 + BLOCK_WALL
            setattr(self, f"boss_{n}", Extrude(Sketch.circle(BOSS_D / 2 * mm).on(
                frame(self, f"boss_at_{n}", BOSS_X[i], BOSS_Y, top - 1.0, "+z")), (SHIELD_Z - top + 1.0) * mm,
                taper=DRAFT * deg))
        self.flange_draft = Draft([self.flange.side["-u"], self.flange.side["+u"]], DRAFT * deg,
                                  neutral=self.flange.side["-v"])
        self.block_draft = Draft([getattr(self, f"block_{i + 1}").end for i in range(len(CYL_X))], DRAFT * deg,
                                 neutral=self.flange.side["-v"])
        for i in range(len(CYL_X)):
            setattr(self, f"primary_{i + 1}", Sweep(Sketch.circle((PRIMARY_D / 2 + PRIMARY_WALL) * mm),
                                                    spine(i, PRIMARY_END_Z)))
        self.collector = Extrude(Sketch.rect((x1 - x0) * mm, (y1 - y0) * mm).on(
            frame(self, "collector_at", 0, 0, c0, "+z"), offset=((x0 + x1) / 2 * mm, (y0 + y1) / 2 * mm)),
            (c1 - c0) * mm, taper=DRAFT * deg)
        ox, oy, ot = OUTLET_FLANGE
        self.outlet_flange = Extrude(Sketch.rect(ox * mm, oy * mm).on(
            frame(self, "outlet_flange_at", 0, 0, c0 + 0.5, "-z"), offset=(0 * mm, (y0 + y1) / 2 * mm)),
            (ot + 0.5 + 2.0) * mm, taper=DRAFT * deg)
        # the cores
        cores = []
        for i, x in enumerate(CYL_X):
            n = i + 1
            setattr(self, f"chamber_{n}", Extrude(Sketch.slot(w * mm, h * mm).on(
                frame(self, f"chamber_at_{n}", 0, BLOCK_END, 0, "-y"), offset=(x * mm, MOUTH_Z * mm)),
                (FLANGE_BACK - BLOCK_END) * mm, cut=True))
            setattr(self, f"bore_{n}", Sweep(Sketch.circle(PRIMARY_D / 2 * mm), spine(i, PRIMARY_END_Z - 0.0), cut=True))
            cores += [getattr(self, f"chamber_{n}"), getattr(self, f"bore_{n}")]
        self.collector_core = Extrude(Sketch.rect((x1 - x0 - 2 * COLLECTOR_WALL) * mm, (y1 - y0 - 2 * COLLECTOR_WALL) * mm)
                                      .on(frame(self, "collector_core_at", 0, 0, c1 - COLLECTOR_WALL, "+z"),
                                          offset=((x0 + x1) / 2 * mm, (y0 + y1) / 2 * mm)),
                                      (c1 - c0 - 2 * COLLECTOR_WALL) * mm, cut=True)
        cores.append(self.collector_core)
        # machined: the outlet's face (2mm off), its bore, the studs' holes, the taps
        self.outlet_face = Extrude(Sketch.rect((ox + 20) * mm, (oy + 20) * mm).on(
            frame(self, "outlet_face_at", 0, 0, OUTLET_Z, "+z"), offset=(0 * mm, (y0 + y1) / 2 * mm)), 3 * mm,
            cut=True)
        self.outlet_bore = Holes(OUTLET_D * mm, depth=(c0 + COLLECTOR_WALL - OUTLET_Z + 1) * mm).through(
            frame(self, "outlet_at", 0, (y0 + y1) / 2, OUTLET_Z, "-z"))
        f, o = pattern(self, "downpipe_taps_at", (0, 0, OUTLET_Z), "-z",
                       [(x, (y0 + y1) / 2, OUTLET_Z) for x in OUTLET_STUDS])
        self.downpipe_taps = Holes(hole.tapped(M10, thread_length=14 * mm), depth=16 * mm, at=o).through(f)
        f, o = pattern(self, "stud_holes_at", (0, FLANGE_FRONT, 0), "-y",
                       [(x, FLANGE_FRONT, z) for x, z in manifold_bolts(-1)])
        self.stud_holes = Holes(hole.clearance(M8), at=o).through(f)
        f, o = pattern(self, "shield_taps_at", (0, 0, SHIELD_Z), "+z", [(x, BOSS_Y, SHIELD_Z) for x in BOSS_X])
        self.shield_taps = Holes(hole.tapped(M6, thread_length=11 * mm), depth=13 * mm, at=o).through(f)
        self.cored(*cores, core="the gas's core (chambers, primaries, collector)")
        self.machined(self.flange.start, self.flange.end, self.outlet_face,
                      *(getattr(self, f"boss_{i + 1}").end for i in range(len(CYL_X))))
        n = range(1, len(CYL_X) + 1)
        primaries = [getattr(self, f"primary_{i}") for i in n]
        # outside, round the primaries: no pattern draws out from between them, the collector and the blocks beside it
        self.cored(*primaries, self.block_draft, self.collector.side, self.collector.end, self.outlet_flange.start,
                   self.block_2.side["+u"], self.block_3.side["-u"], *(getattr(self, f"block_{i}").side["-v"] for i in (2, 3)),
                   *(getattr(self, f"boss_{i}").start for i in n),
                   core="the outside core (round the primaries, down to the outlet's flange)")
        self.allow("cast-inside-corner", on=primaries, with_=self.collector,
                   reason="the primaries' roots on the collector, blended by the pattern maker: aicad's Fillet fails "
                   "on these edges (issue I4)")
        for left, right in zip(primaries, primaries[1:]):
            self.allow("cast-inside-corner", on=left, with_=right,
                       reason="neighbouring primaries where they merge side by side into the collector, blended by "
                       "the pattern maker: aicad's Fillet fails on these edges (issue I4)")
        self.allow("cast-inside-corner", on=primaries, with_=[self.block_draft, *(getattr(self, f"block_{i}")
                                                                               for i in n)],
                   reason="the primaries' roots on their port blocks: a Fillet works on the blocks' sides but fails "
                   "where the drafted block ends meet the tubes (issue I4), so the pattern maker blends them all")
        self.allow("cast-inside-corner", on=[getattr(self, f"boss_{i}") for i in n],
                   with_=[getattr(self, f"block_{i}") for i in n],
                   reason="the heat shield's bosses' feet on the port blocks, blended by the pattern maker: a Fillet "
                   "fails on them (the boss stands across the block's edge; issue I4)")
        self.allow("cast-inside-corner", on=self.collector, with_=self.outlet_flange,
                   reason="the outlet flange's top where it meets the collector's sides, blended by the pattern "
                   "maker: a Fillet rounds only one side of it and opens an undercut (issue I4)")
        self.allow("cast-inside-corner", on=[self.collector_core, *(getattr(self, f"{k}_{i}") for k in ("chamber", "bore")
                                                                   for i in n)],
                   reason="the cores' own corners (the chambers' slot ends, the primaries' bores' ends, the collector "
                   "core's box), rounded by the core box maker")
        self.port("face", self.flange.start)
        self.port("outlet", self.outlet_at)

    @property
    def designation(self) -> str:
        return "exhaust manifold, 4 into 1, grey iron sand cast"
