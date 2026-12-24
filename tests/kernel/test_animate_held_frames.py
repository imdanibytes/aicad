"""An animation draws each frame's held bodies where a still at that pose draws them (issue #97): `render --animate
x.travel` on the router drew the cables through X's ports detached above the mast, and X's clip's sheath floating where
it is built, in every frame.

Two faults, both W2 T4's per-frame re-solve (`at_pose.HeldBodies`): the frames' scenes shared one mesh store keyed, for a
body with no cache key (a cable, a sheath), by its index in each frame's own map of shapes, which named the same index's
mesh in the first frame (a re-solved body is a new shape at each frame: drawn at another pose, or as another body); and
a sheath over the re-solved cables was left where it is built.

The rig: a `Stage` (a carriage on a slide, a catalogue clip on it, its travel, ends and clip exported), placed turned
90deg at the root like the router's X, and two cables from the carriage's ends through the clip they share (so a
sheath) down to a still plate's terminals, animated by the exported motion port `stage.travel`."""
import math

import numpy as np
import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, deg, mm, xyz
from aicad.kits import mech
from aicad.kits.wiring import FERRULE_05, FERRULE_15, GX16, JST_VH, Cable, Clip

D = 16.0  # the bundle's D (Glenair: 9.0 + 7.0)
AXIS = 4.7 + D / 2  # an HT_MB4A's bundle axis over its face
LO, HI = -40.0, 40.0  # the slide's range


class Carriage(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(200 * mm, 60 * mm, 10 * mm)
        for name, y, hardware in (("j1", 15, GX16), ("j2", -15, JST_VH)):
            setattr(self, f"{name}_frame", Datum.frame(at=(100 * mm, y * mm, (10 + AXIS) * mm), normal="-x"))
            self.port(name, getattr(self, f"{name}_frame"), hardware=hardware)


class Stage(Assembly):
    """The carriage at `pos` on its slide, an HT_MB4A on its top; its travel, ends and clip exported."""

    pos: Length = 0 * mm

    def build(self):
        self.carriage = Carriage().at(self.pos, 0 * mm, 0 * mm)
        self.clip = Clip("HT_MB4A", on=self.carriage, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")
        self.slide = mech.Slide(self.carriage, along="+x", range=(LO * mm, HI * mm), at=self.pos)
        self.port("travel", self.slide)
        self.port("j1", self.carriage.j1)
        self.port("j2", self.carriage.j2)
        self.port("clip", self.clip)


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(400 * mm, 800 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        for name, x, z, hardware in (("t1", -30, 4.5, FERRULE_15), ("t2", 30, 3.5, FERRULE_05)):
            setattr(self, f"{name}_frame", Datum.frame(at=(x * mm, -300 * mm, z * mm), normal="+y"))
            self.port(name, getattr(self, f"{name}_frame"), hardware=hardware)


class Rig(Assembly):
    """The stage turned 90deg (its travel along the root's +y), 50mm over the plate; a 9mm and a 7mm cable from its
    ends through its clip to the plate's terminals."""

    pos: Length = 0 * mm

    def build(self):
        self.plate = Plate()
        self.stage = Stage(pos=self.pos).at(0 * mm, 0 * mm, 50 * mm, turn=90 * deg)
        self.sp = Cable("CF10_4G15C", ends=(self.stage.j1, self.plate.t1), via=[self.stage.clip])
        self.z = Cable("CF10_4X05C", ends=(self.stage.j2, self.plate.t2), via=[self.stage.clip])


TS = (0.0, 0.5, 1.0)


def _built(pos: float = 0.0):
    result = build(Rig(pos=pos * mm))
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return result.built


@pytest.fixture(scope="module")
def rig():
    from aicad.kernel.animate import frame_bodies
    from aicad.kernel.measure.at_pose import HeldBodies
    from aicad.kernel.render import _bodies
    from aicad.mechanism import motion_named

    node = _built()
    motion = motion_named(node.part, "stage.travel", what="animate", code="bad-render-args")
    held, bodies = HeldBodies(node), _bodies(node)
    frames = [frame_bodies(node, [motion], t, held) for t in TS]
    stills = {t: _built(LO + t * (HI - LO)) for t in TS}
    return node, motion, held, bodies, frames, stills


def _box(shape) -> np.ndarray:
    from aicad.kernel.common import bnd_box

    b = bnd_box(shape)
    return np.array([b.CornerMin().X(), b.CornerMin().Y(), b.CornerMin().Z(),
                     b.CornerMax().X(), b.CornerMax().Y(), b.CornerMax().Z()])


def _by_path(node, bodies) -> dict:
    from aicad.kernel.units import rel

    return {rel(node, n.part): b for n, b in bodies}


def test_the_rig_has_a_sheath_over_the_cables_at_the_moving_clip(rig):
    node, *_ = rig
    assert set(_by_path(node, node.bodies())) >= {"sp", "z", "stage_clip_sheath", "stage.clip"}


def test_each_frames_cable_ends_are_at_their_ports_at_its_pose(rig):
    """The cables' re-solved spans start at the carriage's ports where the frame puts them (as the still at that pose
    has them) and end at the plate's, still; every span's ends, the clip's straight's among them, are the still's."""
    from aicad.kits.wiring.kernel.solve import solve_cable
    from aicad.kernel.animate import _frame_moves
    from aicad.kernel.evaluate import port_frame

    node, motion, held, _, _, stills = rig
    for t in TS:
        _, moves = _frame_moves(node, [motion], t, held.decl)
        still = stills[t]
        for name in ("sp", "z"):
            solved = held.bands.solved(name, moves, ("t", t))
            cable = getattr(still.part, name)
            start, end = (port_frame(still, p).origin for p in cable.ends)
            assert solved.free[0].way_a.point == pytest.approx(start, abs=1e-6), (t, name)
            assert solved.free[-1].way_b.point == pytest.approx(end, abs=1e-6), (t, name)
            want = solve_cable(still, cable)
            assert len(solved.free) == len(want.free) == 2 and len(solved.held) == len(want.held) == 1, (t, name)
            for a, b in zip(solved.free, want.free):
                for got, then in ((a.way_a, b.way_a), (a.way_b, b.way_b)):
                    assert got.point == pytest.approx(then.point, abs=1e-6), (t, name, a.index)


def test_each_frame_draws_every_body_where_the_still_at_its_pose_does(rig):
    """Every body of each frame (the carriage and clip moved, the cables re-solved, the sheath laid again on them) is
    where the still at that pose draws it, and the frame draws the build's bodies and nothing more."""
    node, _, _, bodies, frames, stills = rig
    for t, frame in zip(TS, frames):
        drawn, still = _by_path(node, frame), _by_path(stills[t], stills[t].bodies())
        assert len(frame) == len(bodies) and set(drawn) == set(still), t
        for path, body in drawn.items():
            assert _box(body.shape) == pytest.approx(_box(still[path].shape), abs=1e-3), (t, path)


def tight(shape) -> np.ndarray:
    """The shape's box, tight (`BRepBndLib.AddOptimal`: `bnd_box`'s is loose by mm round a pipe)."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    b = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, b, False, False)
    lo, hi = b.CornerMin(), b.CornerMax()
    return np.array([lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()])


def drawn_boxes(scene, count: int) -> list:
    """Each body's box as the scene draws it (its triangles' vertices), None for one it draws nothing of."""
    out = [None] * count
    bodies = np.array([scene.faces[f].body for f in scene.tri_face])
    for b in range(count):
        idx = np.unique(scene.triangles[bodies == b])
        if len(idx):
            v = scene.vertices[idx]
            out[b] = np.concatenate([v.min(axis=0), v.max(axis=0)])
    return out


def test_the_animations_scenes_draw_each_frames_own_shapes(rig):
    """The frames' scenes, made as `animate` makes them (one mesh store for all), draw each body at its own frame's
    shape: a re-solved cable and sheath are new shapes at each frame, never the first frame's mesh (issue #97)."""
    from aicad.kernel.render_scene import _scene

    node, _, _, bodies, frames, _ = rig
    meshes: dict = {}
    scenes = [_scene(f, set(), None, False, meshes=meshes) for f in frames]
    for t, frame, scene in zip(TS, frames, scenes):
        for (n, body), got in zip(frame, drawn_boxes(scene, len(frame))):
            assert got is not None
            assert got == pytest.approx(tight(body.shape), abs=1.0), (t, n.part.path)  # within the mesh's deflection
        alone = _scene(frame, set(), None, False)
        assert np.allclose(scene.vertices, alone.vertices), t


def test_the_animation_runs_and_says_its_pose():
    from aicad.kernel.animate import animate

    [anim] = animate(build(Rig()), "stage.travel", views=("iso",), size=(240, 180), frames=3)
    assert anim.frames == 4 and anim.motions == (("stage.travel", LO, HI, "mm"),)
    assert math.isclose(anim.width, 240) and anim.data[:3] == b"GIF"
