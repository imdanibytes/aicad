"""The intake manifold: an aluminium (EN AC-42100, AlSi7Mg0.3) sand casting, cored. Its flange on the head's intake
face (through its gasket), four port blocks out from the flange, each a chamber the width of its cylinder's two
ports' mouths, a runner from each block out and down into the plenum's top, the plenum along x with the throttle
body's pad on its front wall, each block's injector boss in its roof over the sprays' tunnel down into the chamber,
and the fuel rail's two posts standing on the plenum. In the engine's axes.

Machined: the flange's face and its bolts' spot faces, the pad's face, the injector bosses' bores and faces, the
posts' tops; drilled and tapped: the flange's bolt holes, the pad's and the posts' taps. Cored: the plenum, the
runners, the chambers and the tunnels (one core, printed through the pad's bore and the flange's windows)."""
from aicad import (
    M6,
    M8,
    Draft,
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
)
from model.dims import CYL_X
from model.frames import auto, frame, pattern
from model.head.dims import manifold_bolts
from model.intake.dims import (
    BLOCK_END,
    BLOCK_WALL,
    BOSS_D,
    BOSS_FACE,
    FLANGE_BACK,
    FLANGE_FRONT,
    FLANGE_X,
    FLANGE_Z,
    INJECTOR_BORE,
    PAD_T,
    PLENUM,
    PLENUM_FILLET,
    PLENUM_WALL,
    PLENUM_Y,
    POST_D,
    POST_X,
    RUNNER_BEND,
    RUNNER_D,
    RUNNER_START,
    RUNNER_WALL,
    RUNNER_Y,
    THROTTLE_BOLTS,
    THROTTLE_BORE,
    THROTTLE_Z,
    TUNNEL,
    TUNNEL_L,
    TUNNEL_WALL,
    WINDOW,
    WINDOW_Z,
    along,
    injector_axis,
    rail_axis_yz,
    tip,
)

DRAFT = 1.5         # deg, the pattern's draft
FILLET = 3.0        # the inside corners
ALLOWANCE = 2.0     # the machined faces' stock
RUNNER_END = PLENUM[5] - PLENUM_WALL - 8.0   # the runners' bores end 8mm into the plenum, under its roof
LUG_DROP = 4.0      # the rail's lugs' tops under its axis (model/intake/fuel_rail.py)
LUG_T = 8.0
POST_DY = 34.0      # the posts (and the lugs' bolts) out from the rail's axis (y): past the bolts' sockets' reach
SPOT_D = 15.0       # the flange bolts' spot faces between the blocks: an M8 hex head's 14.4 across corners, inside
SPOT_UP = 4.0       # the 15.5 between two blocks' sides; milled from over the blocks' rolled roots (3mm) to the face


def post_top() -> float:
    return rail_axis_yz()[1] - LUG_DROP - LUG_T


def post_y() -> float:
    return rail_axis_yz()[0] + POST_DY


class IntakeManifold(Part):
    process = "cast"
    material = "aluminium_a356"

    def build(self):
        a = injector_axis()
        down = tuple(-c for c in a)
        z0, z1 = FLANGE_Z
        # --- the solid: flange, port blocks, runners, plenum and its pad, the bosses, the tunnels, the posts -------
        self.flange = Extrude(Sketch.rect(2 * FLANGE_X * mm, (z1 - z0) * mm).on(
            frame(self, "flange_at", 0, FLANGE_BACK, 0, "+y"), offset=(0 * mm, (z0 + z1) / 2 * mm)),
            (FLANGE_FRONT - FLANGE_BACK) * mm)
        w, h = WINDOW
        out = BLOCK_END + BLOCK_WALL + 2.0  # the end wall 2mm over the rest (its draft takes it)
        for i, x in enumerate(CYL_X):
            n = i + 1
            setattr(self, f"block_{n}", Extrude(Sketch.slot((w + 2 * BLOCK_WALL) * mm, (h + 2 * BLOCK_WALL) * mm).on(
                self.flange_at, offset=(-x * mm, WINDOW_Z * mm)), (out - FLANGE_BACK) * mm))
            spine = Spine.lines([(x * mm, RUNNER_START * mm, WINDOW_Z * mm), (x * mm, RUNNER_Y * mm, WINDOW_Z * mm),
                                 (x * mm, RUNNER_Y * mm, RUNNER_END * mm)], bend=RUNNER_BEND * mm)
            setattr(self, f"runner_{n}", Sweep(Sketch.circle((RUNNER_D / 2 + RUNNER_WALL) * mm), spine))
            t = tip(i)
            setattr(self, f"tunnel_wall_{n}", Extrude(
                Sketch.slot((TUNNEL[0] + 2 * TUNNEL_WALL) * mm, (TUNNEL[1] + 2 * TUNNEL_WALL) * mm).on(
                    frame(self, f"tunnel_wall_at_{n}", *t, down)), (TUNNEL_L - 6.0) * mm))
            setattr(self, f"boss_{n}", Extrude(Sketch.circle(BOSS_D / 2 * mm).on(
                frame(self, f"boss_at_{n}", *along(t, a, -6.0), a)), (BOSS_FACE + 6.0) * mm))
        x0, x1, y0, y1, pz0, pz1 = PLENUM
        self.plenum = Extrude(Sketch.rect((x1 - x0 + ALLOWANCE) * mm, (y1 - y0) * mm).on(
            frame(self, "plenum_at", 0, 0, pz0, "+z"), offset=((x0 - ALLOWANCE + x1) / 2 * mm, (y0 + y1) / 2 * mm)),
            (pz1 - pz0) * mm, taper=DRAFT * deg)
        for k, x in enumerate(POST_X):
            setattr(self, f"post_{k + 1}", Extrude(Sketch.circle(POST_D / 2 * mm).on(
                frame(self, f"post_at_{k + 1}", x, post_y(), pz1, "+z")), (post_top() - pz1) * mm,
                taper=DRAFT * deg))
        # the pattern's drafts and its inside corners' fillets
        self.flange_draft = Draft([self.flange.side["-u"], self.flange.side["+u"]], DRAFT * deg,
                                  neutral=self.flange.side["-v"])
        self.block_draft = Draft([getattr(self, f"block_{i + 1}").end for i in range(len(CYL_X))], DRAFT * deg,
                                 neutral=self.flange.side["-v"])
        rounds = []
        for i in range(len(CYL_X)):
            n = i + 1
            block, runner, wall, boss = (getattr(self, f"{k}_{n}") for k in ("block", "runner", "tunnel_wall", "boss"))
            for name, pair in (("runner_root", (runner.side, self.plenum.end)), ("runner_neck", (runner.side, block.end)),
                               ("boss_root", (boss.side, wall.side["+u"])), ("boss_heel", (boss.side, wall.side["-u"]))):
                setattr(self, f"{name}_{n}", Fillet(FILLET * mm, edges_between=pair))
                rounds.append(getattr(self, f"{name}_{n}"))
        for i in range(len(CYL_X)):  # each block's root 0.4mm short of the flange's sides: rolled (W4, #78)
            setattr(self, f"block_root_{i + 1}", Fillet(FILLET * mm, edges_between=(
                getattr(self, f"block_{i + 1}").side, self.flange.end)))
        for k in range(len(POST_X)):
            setattr(self, f"post_root_{k + 1}", Fillet(FILLET * mm, edges_between=(
                getattr(self, f"post_{k + 1}").side, self.plenum.end)))
        # --- the cores: the plenum, the runners' bores, the chambers, the tunnels ---------------------------------
        cx0 = x0 + PAD_T
        core_w = 2 * (PLENUM_Y - y0 - PLENUM_WALL) - 4  # about the throttle's axis, the outer wall the thicker
        self.plenum_core = Extrude(Sketch.rect((x1 - cx0 - PLENUM_WALL) * mm, core_w * mm).on(
            frame(self, "plenum_core_at", 0, 0, pz1 - PLENUM_WALL, "+z"),
            offset=((cx0 + x1 - PLENUM_WALL) / 2 * mm, PLENUM_Y * mm)), (pz1 - pz0 - 2 * PLENUM_WALL) * mm, cut=True)
        c = self.plenum_core
        for u in ("-u", "+u"):
            for v in ("-v", "+v"):
                setattr(self, f"plenum_core_upright{u[0]}{v[0]}".replace("-", "m").replace("+", "p"),
                        Fillet(PLENUM_FILLET * mm, edges_between=(c.side[u], c.side[v])))
        self.plenum_core_floor = Fillet(FILLET * mm, edges_of=c.end)
        self.plenum_core_roof = Fillet(FILLET * mm, edges_of=c.start)
        cores = [self.plenum_core, self.plenum_core_floor, self.plenum_core_roof,
                 *(getattr(self, f"plenum_core_upright{u}{v}") for u in "mp" for v in "mp")]
        for i, x in enumerate(CYL_X):
            n = i + 1
            spine = Spine.lines([(x * mm, RUNNER_START * mm, WINDOW_Z * mm), (x * mm, RUNNER_Y * mm, WINDOW_Z * mm),
                                 (x * mm, RUNNER_Y * mm, (RUNNER_END - 0.0) * mm)], bend=RUNNER_BEND * mm)
            setattr(self, f"bore_{n}", Sweep(Sketch.circle(RUNNER_D / 2 * mm), spine, cut=True))
            setattr(self, f"chamber_{n}", Extrude(Sketch.slot(w * mm, h * mm).on(
                frame(self, f"chamber_at_{n}", 0, BLOCK_END, 0, "+y"), offset=(-x * mm, WINDOW_Z * mm)),
                (BLOCK_END - FLANGE_BACK) * mm, cut=True))
            setattr(self, f"tunnel_{n}", Extrude(Sketch.slot(TUNNEL[0] * mm, TUNNEL[1] * mm).on(
                frame(self, f"tunnel_at_{n}", *tip(i), a)), TUNNEL_L * mm, cut=True))
            cores += [getattr(self, f"{k}_{n}") for k in ("bore", "chamber", "tunnel")]
        # --- machined: the pad's face milled flat, the injectors' bores, the throttle's bore, the flange's bolt holes, the taps ----------------
        for i in range(len(CYL_X)):
            n = i + 1
            setattr(self, f"injector_bore_{n}", Holes(INJECTOR_BORE * mm, depth=(BOSS_FACE + 4.0) * mm).through(
                frame(self, f"injector_at_{n}", *along(tip(i), a, BOSS_FACE), a)))
        self.pad = Extrude(Sketch.rect(120 * mm, 120 * mm).on(frame(self, "pad_at", x0, 0, 0, "+x"),
                                                               offset=(PLENUM_Y * mm, THROTTLE_Z * mm)),
                           (2 * ALLOWANCE) * mm, cut=True)
        self.throttle_bore = Holes(THROTTLE_BORE * mm, depth=(PAD_T + 2) * mm).through(
            frame(self, "throttle_at", x0, PLENUM_Y, THROTTLE_Z, "-x"))
        f, o = pattern(self, "throttle_taps_at", (x0, 0, 0), "-x", [(x0, y, z) for y, z in THROTTLE_BOLTS])
        self.throttle_taps = Holes(hole.tapped(M6, thread_length=13 * mm), depth=15 * mm, at=o).through(f)
        f, o = pattern(self, "bolt_holes_at", (0, FLANGE_FRONT, 0), "+y",
                       [(x, FLANGE_FRONT, z) for x, z in manifold_bolts(1)])
        self.bolt_holes = Holes(hole.clearance(M8), at=o).through(f)
        # the three bolts between the blocks seat 7.75mm off two blocks' sides: their heads would sit on the blocks'
        # rolled roots, so each is spot faced down to the flange's face
        f, o = pattern(self, "spots_at", (0, FLANGE_FRONT + SPOT_UP, 0), "+y",
                       [(x, FLANGE_FRONT + SPOT_UP, z) for x, z in manifold_bolts(1)[:3]])
        self.spots = Holes(SPOT_D * mm, depth=SPOT_UP * mm, at=o).through(f)
        f, o = pattern(self, "post_taps_at", (0, 0, post_top()), "+z", [(x, post_y(), post_top()) for x in POST_X])
        self.post_taps = Holes(hole.tapped(M6, thread_length=12 * mm), depth=15 * mm, at=o).through(f)
        self.cored(*cores, core="the air's core (plenum, runners, chambers, tunnels)")
        self.machined(self.flange.start, self.flange.end, self.pad, self.spots, *(getattr(self, f"boss_{i + 1}").end for i in range(4)),
                      *(getattr(self, f"post_{k + 1}").end for k in range(len(POST_X))))
        n = range(1, len(CYL_X) + 1)
        self.allow("cast-inside-corner", on=[getattr(self, f"tunnel_wall_{i}") for i in n],
                   with_=[self.flange, *(getattr(self, f"{k}_{i}") for k in ("block", "block_root", "boss") for i in n)],
                   reason="the tunnels' walls where they meet their blocks' tops (at a shallow angle) and the blocks' "
                   "rolled roots on the flange, the flange's "
                   "top and the bosses' feet: blended by the pattern maker; aicad's Fillet fails on these edges (3mm: "
                   "1.29mm and 0.49mm work, issue I4)")
        self.allow("cast-inside-corner", on=[getattr(self, f"{k}_{i}") for k in ("chamber", "tunnel") for i in n],
                   reason="the cores' slot ends (the chambers' and the tunnels'), rounded by the core box maker")
        self.allow("cast-undercut", reason="the runners, their blocks' sides under them, the tunnels and the "
                   "injector bosses are moulded on a parting that follows the runners' centrelines, the tunnels and "
                   "bosses in loose pieces drawn along the injectors' axes: aicad's two-part reading has no parting "
                   "surface (issue I3)")
        self.allow("cast-draft", reason="the four runners' tubes are drawn from a parting along their centrelines "
                   "(issue I3); every other face is drafted (the plenum tapered, the flange's ends and the blocks' "
                   "ends Draft) or machined")
        self.port("face", self.flange.start)
        for i in range(len(CYL_X)):
            self.port(f"injector_{i + 1}", auto(self, *along(tip(i), a, BOSS_FACE), a))

    @property
    def designation(self) -> str:
        return "intake manifold, EN AC-42100 sand cast"

