"""The cam cover: an aluminium (A356) sand casting on the head's top face: a drafted shell over the camshafts, its
foot grooved round for the NBR cord gasket; four chimneys down its inside onto the spark plug towers (each foot an
O-ring face gland on its tower's top, each bore the plug well's Ø24 out through the roof for the coil); a boss under
the roof by each chimney for its coil's ear bolt; eight lugs outside the foot over the head's, an M6 through each; the
oil filler's boss and bore on the roof over the exhaust cam. In the engine's axes, drawn along +z from the head's top
face (the parting).

Machined: the foot, the chimneys' feet and their glands, the filler's top; drilled: the chimneys' bores, the filler's
bore, the bolt holes and the coils' taps."""

from aicad import M6, Extrude, Fillet, Holes, Part, Revolve, Sketch, deg, hole, mm
from model.dims import CYL_X
from model.frames import axial, frame, pattern
from model.head.dims import COVER_LUG_R, COVER_LUG_X, COVER_LUG_Y, TOP_Z
from model.head.head_casting import rounded_rect
from model.top.dims import (
    CAVITY,
    CAVITY_CORNER,
    CHIMNEY_BORE,
    CHIMNEY_R,
    COIL_BOSS_H,
    COIL_BOSS_R,
    COIL_EAR_Y,
    COIL_TAP_DEPTH,
    COIL_TAP_THREAD,
    COVER_H,
    COVER_TOP,
    COVER_WALL,
    COVER_X,
    COVER_Y,
    FILLER,
    FILLER_BORE,
    FILLER_BOSS_H,
    FILLER_BOSS_R,
    GROOVE_DEPTH,
    GROOVE_W,
    GROOVE_X,
    GROOVE_Y,
    LUG_T,
    TOWER_GLAND,
)

DRAFT = 1.5
FILLET = 3.0


class CamCover(Part):
    process = "cast"
    material = "aluminium_a356"
    pull_direction = (0, 0, 1)

    def build(self):
        x0, x1 = COVER_X
        roof = COVER_TOP - COVER_WALL
        self.shell = Extrude(Sketch.rect((x1 - x0) * mm, 2 * COVER_Y * mm).on(
            frame(self, "foot_at", (x0 + x1) / 2, 0, TOP_Z, "+z")), COVER_H * mm, taper=DRAFT * deg)
        for side, key in ((1, "in"), (-1, "ex")):
            for i, x in enumerate(COVER_LUG_X):
                setattr(self, f"lug_{key}_{i + 1}", Extrude(Sketch.circle(COVER_LUG_R * mm).on(
                    frame(self, f"lug_at_{key}_{i + 1}", x, side * COVER_LUG_Y, TOP_Z, "+z")), LUG_T * mm,
                    taper=DRAFT * deg))
                lug = getattr(self, f"lug_{key}_{i + 1}")
                wall = self.shell.side["+v" if side > 0 else "-v"]
                setattr(self, f"lug_root_{key}_{i + 1}", Fillet(FILLET * mm, edges_between=(lug.side, wall)))
        fx, fy = FILLER
        self.filler_boss = Extrude(Sketch.circle(FILLER_BOSS_R * mm).on(
            frame(self, "filler_boss_at", fx, fy, COVER_TOP - 1.0, "+z")), (FILLER_BOSS_H + 1.0) * mm,
            taper=DRAFT * deg)
        self.filler_root = Fillet(FILLET * mm, edges_between=(self.filler_boss.side, self.shell.end))
        # the inside (the core): drafted narrower toward the roof
        cx, cy = CAVITY
        self.cavity = Extrude(rounded_rect(2 * cx, 2 * cy, CAVITY_CORNER).on(frame(self, "cavity_at", 0, 0, TOP_Z, "-z")),
                              (COVER_H - COVER_WALL) * mm, taper=DRAFT * deg, cut=True)
        self.cavity_roof = Fillet(FILLET * mm, edges_of=self.cavity.end)
        # the chimneys and the coils' bosses down from the roof, drafted narrower toward their feet
        for i, x in enumerate(CYL_X):
            n = i + 1
            setattr(self, f"chimney_{n}", Extrude(Sketch.circle(CHIMNEY_R * mm).on(
                frame(self, f"chimney_at_{n}", x, 0, roof + 1.0, "-z")), (roof + 1.0 - TOP_Z) * mm,
                taper=DRAFT * deg))
            setattr(self, f"coil_boss_{n}", Extrude(Sketch.circle(COIL_BOSS_R * mm).on(
                frame(self, f"coil_boss_at_{n}", x, COIL_EAR_Y, roof + 1.0, "-z")), (COIL_BOSS_H - COVER_WALL + 1.0) * mm,
                taper=DRAFT * deg))
        for i in range(len(CYL_X)):
            n = i + 1
            setattr(self, f"chimney_root_{n}", Fillet(FILLET * mm, edges_between=(
                getattr(self, f"chimney_{n}").side, self.cavity.end)))
            setattr(self, f"coil_boss_root_{n}", Fillet(FILLET * mm, edges_between=(
                getattr(self, f"coil_boss_{n}").side, self.cavity.end)))
        # the gasket's groove round the foot: two sides along x, two ends along y
        x_len = 2 * GROOVE_X + GROOVE_W
        y_len = 2 * GROOVE_Y + GROOVE_W
        for side, key in ((1, "in"), (-1, "ex")):
            setattr(self, f"groove_{key}", Extrude(Sketch.rect(x_len * mm, GROOVE_W * mm).on(
                frame(self, f"groove_at_{key}", 0, side * GROOVE_Y, TOP_Z, "-z")), GROOVE_DEPTH * mm, cut=True))
        for end, key in ((-1, "front"), (1, "rear")):
            setattr(self, f"groove_{key}", Extrude(Sketch.rect(GROOVE_W * mm, y_len * mm).on(
                frame(self, f"groove_at_{key}", end * GROOVE_X, 0, TOP_Z, "-z")), GROOVE_DEPTH * mm, cut=True))
        # the chimneys' bores and their feet's glands; the coils' taps; the filler's bore; the bolts' holes
        f, o = pattern(self, "chimney_bores_at", (0, 0, COVER_TOP), "+z", [(x, 0, COVER_TOP) for x in CYL_X])
        self.chimney_bores = Holes(CHIMNEY_BORE * mm, depth=(COVER_H + 1) * mm, at=o).through(f)
        for i, x in enumerate(CYL_X):
            setattr(self, f"tower_gland_{i + 1}", Revolve(TOWER_GLAND.section(0 * mm).on(
                axial(self, "-z", x, 0, TOP_Z)), cut=True))
        for i, x in enumerate(CYL_X):  # one each: each coil's bolt is its own joint
            setattr(self, f"coil_tap_{i + 1}", Holes(hole.tapped(M6, thread_length=COIL_TAP_THREAD * mm),
                                                     depth=COIL_TAP_DEPTH * mm).through(
                frame(self, f"coil_tap_at_{i + 1}", x, COIL_EAR_Y, COVER_TOP, "+z")))
        frame(self, "filler_at", fx, fy, COVER_TOP + FILLER_BOSS_H, "+z")
        self.filler_bore = Holes(FILLER_BORE * mm, depth=(FILLER_BOSS_H + COVER_WALL + 1) * mm).through(self.filler_at)
        pts = [(x, side * COVER_LUG_Y, TOP_Z + LUG_T) for side in (1, -1) for x in COVER_LUG_X]
        f, o = pattern(self, "bolt_holes_at", (0, 0, TOP_Z + LUG_T), "+z", pts)
        self.bolt_holes = Holes(hole.clearance(M6), at=o).through(f)
        n = range(1, len(CYL_X) + 1)
        self.machined(self.shell.start, self.filler_boss.end, self.groove_in, self.groove_ex, self.groove_front,
                      self.groove_rear, *(getattr(self, f"chimney_{i}").end for i in n),
                      *(getattr(self, f"tower_gland_{i}") for i in n))
        self.allow("cast-inside-corner", on=[getattr(self, f"lug_{key}_{i + 1}") for key in ("in", "ex")
                                             for i in range(len(COVER_LUG_X))], with_=self.shell,
                   reason="the bolt lugs' tops where they meet the shell's sides, blended by the pattern maker: "
                   "aicad's Fillet fails on those edges either side of the lugs' roots' fillets (issue I4)")
        self.port("filler", self.filler_at)

    @property
    def designation(self) -> str:
        return "cam cover, A356 sand cast"
