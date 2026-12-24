"""The router's animation draws each frame's cables, sheath and drag chain where a still at that pose draws them (issue
#97): `render --animate x.travel` drew the cables through X's ports detached above the mast and X's clip's sheath
floating where it is built. Frames of `x.travel` and `y.travel` at two poses each, against the router built there
(`-o x_pos=`, `-o y_pos=`): the cables' re-solved spans end where the still's do, every other body's box is the
still's, and the scenes made as `animate` makes them (one mesh store for every frame) draw each body where its frame
puts it. The rig's own case: `tests/kernel/test_animate_held_frames.py`."""
import math
import shutil
from pathlib import Path

import numpy as np
import pytest

from aicad import build_file

pytestmark = pytest.mark.slow

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
LANE = 20.0  # mm: a re-solved span's end and the still's apart at most this in a clip they share (its bundle's D)
POSES = {"x.travel": ("x_pos", (0.25, 1.0)), "y.travel": ("y_pos", (0.0, 0.75))}  # t: the range's -150mm to 150mm


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))


def _build(root, **overrides):
    result = build_file("parts/router.py", root=root, checks=False, overrides=overrides or None)
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return result.built


@pytest.fixture(scope="module")
def router(root):
    return _build(root)


def _box(shape) -> np.ndarray:
    from aicad.kernel.common import bnd_box

    b = bnd_box(shape)
    return np.array([b.CornerMin().X(), b.CornerMin().Y(), b.CornerMin().Z(),
                     b.CornerMax().X(), b.CornerMax().Y(), b.CornerMax().Z()])


@pytest.mark.parametrize("motion", list(POSES))
def test_each_frame_draws_the_held_bodies_where_the_still_does(root, router, motion):
    from aicad.kits.wiring.kernel.solve import solve_cable
    from aicad.kernel.animate import _frame_moves, frame_bodies
    from aicad.kernel.measure.at_pose import HeldBodies
    from aicad.kernel.render import _bodies
    from aicad.kernel.render_scene import _scene
    from aicad.kernel.units import rel
    from aicad.mechanism import motion_named
    from tests.kernel.test_animate_held_frames import drawn_boxes, tight

    param, ts = POSES[motion]
    found = motion_named(router.part, motion, what="animate", code="bad-render-args")
    held = HeldBodies(router)
    frames = [frame_bodies(router, [found], t, held) for t in ts]
    meshes: dict = {}
    scenes = [_scene(f, set(), None, False, meshes=meshes) for f in frames]
    for t, frame, scene in zip(ts, frames, scenes):
        still = _build(root, **{param: f"{-150 + 300 * t}mm"})
        _, moves = _frame_moves(router, [found], t, held.decl)
        solved = held.shapes(moves, "", t)  # the bodies the frame re-solves, lays again or rolls
        cables = [k for k in solved if k in held.bands.belts]
        assert cables or motion == "y.travel"
        for name in cables:  # its ends at its ports, the still's; each span's ends the still's but for a lane
            got, want = held.bands.solved(name, moves, ("t", t)), solve_cable(still, getattr(still.part, name))
            shift = held.bands.shift(name, moves)  # a solve before at these moves up to a translation, moved by it

            def at(way):
                return tuple(c + d for c, d in zip(way.point, shift))

            assert held.bands.carried(name, moves) is None, (t, name)  # a travel turns no holder
            assert len(got.free) == len(want.free), (t, name)
            assert at(got.free[0].way_a) == pytest.approx(want.free[0].way_a.point, abs=1e-3), (t, name)
            assert at(got.free[-1].way_b) == pytest.approx(want.free[-1].way_b.point, abs=1e-3), (t, name)
            for a, b in zip(got.free, want.free):  # a re-solve keeps its plan as built (`cable_plan`), so the lane
                for p, q in ((a.way_a, b.way_a), (a.way_b, b.way_b)):  # it takes in a shared clip (a bundle's D)
                    assert math.dist(at(p), q.point) < LANE, (t, name, a.a, a.b)
        theirs = {rel(still, n.part): b for n, b in _bodies(still)}
        drawn = {rel(router, n.part): b for n, b in frame}
        assert set(drawn) == set(theirs), t
        for path, body in drawn.items():  # a frame draws a cable's free spans, a still all it holds less any sheath's
            if path not in held.bands.belts:
                assert _box(body.shape) == pytest.approx(_box(theirs[path].shape), abs=1e-2), (t, path)
        for (n, body), box in zip(frame, drawn_boxes(scene, len(frame))):
            if box is not None:  # within the mesh's deflection (1e-3 of the scene's ~1m diagonal)
                assert box == pytest.approx(tight(body.shape), abs=2.0), (t, n.part.path)
