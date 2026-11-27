"""Sweep speed (issue #29) fuzz: the mesh tier and the swept bounds never say more than OCCT's exact distance does.

- `triangles.tri_distance` is the least distance between two triangles: never more than between any two of their points,
  and within the points' spacing of the nearest two sampled;
- two units' triangles are as far apart as their faces are, within each mesh's `SLACK` (so the bound `triangles.apart`
  gives is one): random solids at random poses;
- `swept.apart_over` proves a pair apart over an interval only when it is, at every pose read in it: random solids
  on a turn, a slide, or both at once;
- a slide's shadows read in the plane lie within a distance as their distance read in space says, and `closest`
  finds the least distance and every pair within its band that reading every pair of triangles finds.

`ci` runs a few examples; the `fuzz` profile `FUZZ_EXAMPLES` (`AICAD_FUZZ_MESH_TIER` overrides it), e.g.

    uv run pytest -q -p no:randomly tests/kernel/test_fuzz_mesh_tier.py --hypothesis-profile=fuzz
"""
import os

import numpy as np
from hypothesis import Phase, given, settings
from hypothesis import strategies as st
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from aicad.kernel.common import compound
from aicad.kernel.faces import faces_of
from aicad.kernel.measure import triangles
from aicad.kernel.measure.swept import Kept, Relative, _flat_within, apart_over
from tests.kernel.test_fuzz_b_sweep_speed import axis, point, solids
from tests.kernel.test_mesh_tier import Unit

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_MESH_TIER", "300"))


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


coordinate = st.floats(-10, 10).map(lambda v: round(v, 3))
triangle = st.lists(st.tuples(coordinate, coordinate, coordinate), min_size=3, max_size=3)
GRID = 14
_UV = np.array([(i / GRID, j / GRID) for i in range(GRID + 1) for j in range(GRID + 1 - i)])


def _sampled(tri: np.ndarray) -> np.ndarray:
    return tri[0] + _UV[:, :1] * (tri[1] - tri[0]) + _UV[:, 1:] * (tri[2] - tri[0])


@given(triangle, triangle)
@examples(ci=60)
def test_two_triangles_distance_is_their_nearest_points(a, b):
    a, b = np.array(a), np.array(b)
    got = float(triangles.tri_distance(a[None], b[None])[0])
    pa, pb = _sampled(a), _sampled(b)
    least = float(np.linalg.norm(pa[:, None, :] - pb[None, :, :], axis=2).min())
    spacing = max(float(np.linalg.norm(np.roll(t, -1, axis=0) - t, axis=1).max()) for t in (a, b)) / GRID
    assert got <= least + 1e-9
    assert got >= least - 2 * spacing - 1e-9
    assert got == float(triangles.tri_distance(b[None], a[None])[0]) or abs(
        got - float(triangles.tri_distance(b[None], a[None])[0])) <= 1e-9


@st.composite
def moves(draw):
    """A rigid move: a turn about a line through a point near the origin, then a shift."""
    turn = gp_Trsf()
    turn.SetRotation(gp_Ax1(gp_Pnt(*draw(point)), gp_Dir(*draw(axis))), draw(st.floats(-3.1, 3.1)))
    shift = gp_Trsf()
    shift.SetTranslation(gp_Vec(*draw(point)))
    return shift.Multiplied(turn)


def _exact(ux, uy, tx, ty) -> float:
    """OCCT's distance between the two units' faces, each moved."""
    a = compound([f for f, _ in ux.faces]).Moved(TopLoc_Location(tx))
    b = compound([f for f, _ in uy.faces]).Moved(TopLoc_Location(ty))
    dist = BRepExtrema_DistShapeShape(a, b)
    assert dist.IsDone()
    return dist.Value()


@given(solids(), solids(), moves(), moves())
@examples(ci=25)
def test_two_meshes_are_as_far_apart_as_their_faces_within_the_slack(a, b, tx, ty):
    ux, uy = Unit(a), Unit(b)
    mx, my = triangles.mesh_of(ux), triangles.mesh_of(uy)
    assert mx is not None and my is not None
    found = triangles.closest(mx, my, *triangles._relative(tx, ty))
    exact = _exact(ux, uy, tx, ty)
    assert found is not None and abs(found[0] - exact) <= 2 * triangles.SLACK
    bound = triangles.apart(ux, uy, tx, ty, 0.0)
    assert bound is None or bound <= exact
    if exact > triangles.ENOUGH + 4 * triangles.SLACK:
        assert bound is not None  # far apart: proved


@st.composite
def motions(draw):
    """`pose(t)` of a sweep's pair over [0, 1]: the first unit turned about a line, slid along one, or both; the
    second still or carried on a turn of its own (which carries the first too)."""
    kind = draw(st.sampled_from(("turn", "slide", "both")))
    about, along = gp_Ax1(gp_Pnt(*draw(point)), gp_Dir(*draw(axis))), draw(axis)
    angle = draw(st.floats(0.2, 6.2)) if kind != "slide" else 0.0
    travel = draw(st.floats(5, 60)) if kind != "turn" else 0.0
    start = draw(point)
    carried = draw(st.booleans())
    carrier = gp_Ax1(gp_Pnt(*draw(point)), gp_Dir(*draw(axis)))
    norm = float(np.linalg.norm(along))

    def pose(t: float):
        turn = gp_Trsf()
        turn.SetRotation(about, angle * t)
        shift = gp_Trsf()
        shift.SetTranslation(gp_Vec(*(start[i] + along[i] / norm * travel * t for i in range(3))))
        mine = shift.Multiplied(turn)
        if not carried:
            return mine, None
        ride = gp_Trsf()
        ride.SetRotation(carrier, 1.5 * t)
        return ride.Multiplied(mine), ride

    return kind, pose


TS = [k / 8 for k in range(9)]


@given(solids(), solids(), motions(), st.floats(0, 1), st.floats(0.01, 0.4))
@examples(ci=25)
def test_a_pair_proved_apart_over_an_interval_is_apart_at_every_pose_in_it(a, b, motion, t0, width):
    kind, pose = motion
    ux, uy = Unit(a), Unit(b)
    relative = Relative(pose, TS)
    assert relative.kind == {"turn": "turn", "slide": "slide", "both": "free"}[kind]
    envelope = Kept(triangles.mesh_of(ux), triangles.mesh_of(uy), relative, 2 * triangles.SLACK)
    t1 = min(1.0, t0 + width)
    spans = [(t0, t1), (0.0, 1.0)] if envelope.clear else [(t0, t1)]
    for lo, hi in spans:
        if not apart_over(envelope, lo, hi):
            continue
        for k in range(9):
            t = lo + (hi - lo) * k / 8
            tx, ty = pose(t)
            assert _exact(ux, uy, tx, gp_Trsf() if ty is None else ty) > 0.0, (kind, lo, hi, t)


flat = st.floats(-6, 6).map(lambda v: round(v, 2))  # rounded: shared vertices, edges in line, points and slivers
flat_triangle = st.lists(st.tuples(flat, flat), min_size=3, max_size=3)


@given(st.lists(st.tuples(flat_triangle, flat_triangle), min_size=1, max_size=40), st.floats(0.01, 3.0))
@examples(ci=60)
def test_two_flat_triangles_lie_within_need_as_their_distance_says(pairs, need):
    """A slide's shadows read in the plane (`swept._flat_within`) agree with their distance read in space."""
    a = np.array([p for p, _ in pairs], dtype=float)
    b = np.array([q for _, q in pairs], dtype=float)
    d = triangles.tri_distance(*(np.concatenate([t, np.zeros((*t.shape[:2], 1))], axis=2) for t in (a, b)))
    got = _flat_within(a, b, need)
    sure = np.abs(d - need) > 1e-9  # a pair at need itself may fall either way
    assert (got[sure] == (d[sure] <= need)).all(), (d[sure][got[sure] != (d[sure] <= need)], need)


def _cloud(draw, count: int, centre) -> np.ndarray:
    """`count` small triangles about `centre`, some long and thin."""
    pts = draw(st.lists(st.tuples(*(st.floats(-4, 4) for _ in range(3))), min_size=3 * count, max_size=3 * count))
    return np.array(pts, dtype=float).reshape(count, 3, 3) + np.asarray(centre, dtype=float)


@st.composite
def clouds(draw):
    a = _cloud(draw, draw(st.integers(1, 70)), (0, 0, 0))
    b = _cloud(draw, draw(st.integers(1, 70)), draw(st.tuples(*(st.floats(-8, 8) for _ in range(3)))))
    return a, b


@given(clouds(), moves(), st.floats(0, 3))
@examples(ci=40)
def test_the_walk_finds_the_least_distance_and_every_pair_within_its_band(cloud, move, band):
    """`closest` agrees with every pair of triangles read: the least distance, and the pairs within `band` of it (the
    leaves' own spheres and the triangles' cheap bounds never drop one)."""
    a, b = cloud
    tx, ty = triangles._Tree(a, np.zeros(len(a), dtype=np.int64)), triangles._Tree(b, np.zeros(len(b), dtype=np.int64))
    rotation, shift = triangles.matrix(move)
    found = triangles.closest(tx, ty, rotation, shift, band=band)
    moved = a @ rotation.T + shift
    d = triangles.tri_distance(np.repeat(moved, len(b), axis=0), np.tile(b, (len(a), 1, 1))).reshape(len(a), len(b))
    least = float(d.min())
    assert found is not None and abs(found[0] - least) <= 1e-9
    # by the triangles themselves: the tree holds them reordered, its padding a copy of the last
    want = {(a[i].tobytes(), b[j].tobytes()) for i, j in zip(*np.nonzero(d <= least + band - 1e-9))}
    got = {(tx.tris[i].tobytes(), ty.tris[j].tobytes()) for i, j in zip(found[1].tolist(), found[2].tolist())}
    assert want <= got
    assert (found[3] <= found[0] + band + 1e-12).all()
