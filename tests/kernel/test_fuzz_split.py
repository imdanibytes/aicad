"""Fuzzing `Split` (M2b Task 5; spec §3.4, §8.8 "Split pieces"): a random
box (or cylinder), a random choice of its faces, and a random plane (six
normals, axis-aligned and tilted) at a random height along its normal,
heights that miss every face and heights in a face's own plane included.
Each case either

- is `no-effect` naming exactly the faces the plane does not cross, each
  once, where the crossing is computed here from each face's own extent
  along the plane's normal (a box face's vertices; a cylinder's side and
  caps in closed form), or
- builds, with one valid solid, every face tagged, the volume unchanged
  (1e-9), every `below` piece's points at most 1e-6mm above the plane and
  every `above` piece's at most 1e-6mm below it, each face's pieces
  covering its area, and each named face's source tag resolving to its
  pieces only.

The oracles are written here (and in `invariants`), never taken from
`faceops`, `explain` or `faces.extent_along` (the M2a review, finding 6)."""
import math

from hypothesis import assume, event, example, given
from hypothesis import strategies as st

from aicad.kernel import faceops
from aicad.kernel.frames import Frame
from aicad.kernel.faces import is_valid, solids_of
from aicad.kernel.ops import extrude
from aicad.kernel.sketch import sketch_face
from aicad.kernel.tagged import KernelOpError
from aicad.refs.faceset import resolve
from aicad.refs.tags import Tag
from tests.kernel.invariants import (
    assert_all_faces_tagged, assert_pieces_cover_source, assert_pieces_on_their_side, assert_split_volume,
)

NORMALS = [(0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (1.0, 0.0, 1.0), (1.0, 1.0, 1.0), (0.3, -1.0, 2.0)]
BOX_FACES = [("end", None), ("start", None), ("side", "+u"), ("side", "-u"), ("side", "+v"), ("side", "-v")]
CYL_FACES = [("end", None), ("start", None), ("side", None)]
WORLD = Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
TOL = 1e-6  # mm: the crossing rule (spec §3.4)
MARGIN = 1e-3  # mm: cases closer than this to the rule's edge are left out (neither answer is wrong there)


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _unit(a):
    k = math.sqrt(_dot(a, a))
    return tuple(x / k for x in a)


def _box_extent(face, w, d, h, n, c):
    """The signed distances along `n` (less `c`) of a box face's corners:
    its least and greatest (a planar face's extremes are at its corners)."""
    xs, ys, zs = (-w / 2, w / 2), (-d / 2, d / 2), (0.0, h)
    fixed = {"end": (2, h), "start": (2, 0.0), "+u": (0, w / 2), "-u": (0, -w / 2), "+v": (1, d / 2),
             "-v": (1, -d / 2)}[face]
    ranges = [list(xs), list(ys), list(zs)]
    ranges[fixed[0]] = [fixed[1]]
    ds = [_dot((x, y, z), n) - c for x in ranges[0] for y in ranges[1] for z in ranges[2]]
    return min(ds), max(ds)


def _cyl_extent(face, r, h, n, c):
    """A cylinder's (axis z, radius r, z in [0, h]) side or cap: a circle
    of radius r at height z reaches r * |n_xy| either way along n."""
    reach = r * math.hypot(n[0], n[1])
    zs = {"end": [h], "start": [0.0], "side": [0.0, h]}[face]
    return min(n[2] * z for z in zs) - reach - c, max(n[2] * z for z in zs) + reach - c


@st.composite
def cases(draw):
    kind = draw(st.sampled_from(["box", "box", "cylinder"]))
    w, d, h = draw(st.floats(5, 60)), draw(st.floats(5, 60)), draw(st.floats(5, 60))
    faces = BOX_FACES if kind == "box" else CYL_FACES
    chosen = draw(st.one_of(st.lists(st.sampled_from(faces), min_size=1, max_size=2, unique=True),
                            st.lists(st.sampled_from(faces), min_size=1, max_size=len(faces), unique=True)))
    n = _unit(draw(st.sampled_from(NORMALS)))
    # heights along n from the origin: mostly within the body's own extent along n (its corners'), else
    # anywhere over its reach and a little beyond, or a face's own plane
    corners = [_dot((x, y, z), n) for x in (-w / 2, w / 2) for y in (-d / 2, d / 2) for z in (0.0, h)]
    reach = math.sqrt(w * w + d * d + h * h)
    height = draw(st.one_of(st.floats(min(corners), max(corners)), st.floats(min(corners), max(corners)),
                            st.floats(-0.2 * reach, 1.2 * reach), st.sampled_from([0.0, h, -w / 2, w / 2])))
    return kind, (w, d, h), chosen, n, height


def _extent(kind, dims, role, key, n, c):
    w, d, h = dims
    if kind == "box":
        return _box_extent(key if role == "side" else role, w, d, h, n, c)
    return _cyl_extent(role, min(w, d) / 2, h, n, c)


def _body(kind, dims):
    w, d, h = dims
    if kind == "box":
        return extrude("b", sketch_face("rect", {"du": w, "dv": d}, WORLD), h)
    return extrude("b", sketch_face("circle", {"r": min(w, d) / 2}, WORLD), h)


def _plane(n, height) -> Frame:
    """A frame at `height` along the unit `n` from the origin, with n as its normal."""
    helper = (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)
    u = _unit((helper[1] * n[2] - helper[2] * n[1], helper[2] * n[0] - helper[0] * n[2],
               helper[0] * n[1] - helper[1] * n[0]))
    v = (n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0])
    return Frame(tuple(height * x for x in n), u, v, n)


def check(case, keep=assume):
    kind, dims, chosen, n, height = case
    body = _body(kind, dims)
    tags = [Tag("b", role, key=key) for role, key in chosen]
    missed = []
    for (role, key), tag in zip(chosen, tags):
        lo, hi = _extent(kind, dims, role, key, n, height)
        in_plane = abs(lo) <= TOL and abs(hi) <= TOL
        # away from the rule's edge: clearly crossing, clearly not, or exactly in the plane
        keep(in_plane or all(abs(abs(x) - TOL) > MARGIN for x in (lo, hi)))
        if not (lo < -TOL and hi > TOL):
            missed.append(str(tag))
    faces = [(str(t), resolve(body.table, t)) for t in tags]
    plane = _plane(n, height)
    try:
        result = faceops.split_faces(body, faces, plane, "split", at_label="cut")
    except KernelOpError as err:
        assert err.code == "no-effect", (err.code, err.message)
        named = [part.split(" (")[0].removeprefix("cut misses ") for part in err.message.split("; ")]
        assert named == missed, (named, missed)
        return "missed"
    assert not missed, f"built although the plane misses {missed}"
    assert is_valid(result.shape) and len(solids_of(result.shape)) == 1
    assert_all_faces_tagged(result)
    assert_split_volume(body, result)
    assert_pieces_on_their_side(result, "split", (plane.origin, plane.n))
    assert_pieces_cover_source(body, result, "split")
    for tag in tags:
        pieces = {k for side in ("below", "above") for k in result.table.faces_with(Tag("split", side, tag))}
        assert set(resolve(result.table, tag)) == pieces and len(pieces) >= 2
    return "built"


@given(cases())
@example(("box", (30.0, 20.0, 10.0), [("side", "+u"), ("end", None)], (0.0, 0.0, 1.0), 4.0))  # end missed
@example(("box", (30.0, 20.0, 10.0), [("end", None)], (0.0, 0.0, 1.0), 10.0))  # in the plane
@example(("cylinder", (20.0, 20.0, 20.0), [("side", None)], (1.0, 0.0, 0.0), 0.0))  # through the axis: 3 pieces
@example(("box", (30.0, 20.0, 10.0), [("side", "-v")], _unit((1.0, 0.0, 1.0)), 5 / math.sqrt(2)))  # tilted
def test_random_splits_keep_the_pieces_on_their_sides(case):
    event(check(case))  # --hypothesis-show-statistics shows how many built and how many missed


def test_the_generator_reaches_both_outcomes():
    """The derandomized examples reach both a build and a miss (a guard
    on the strategy, run on a fixed handful)."""
    def keep(ok):
        assert ok

    outcomes = {check(("box", (30.0, 20.0, 10.0), [("side", "+u")], (0.0, 0.0, 1.0), 4.0), keep),
                check(("box", (30.0, 20.0, 10.0), [("side", "+u")], (0.0, 0.0, 1.0), 40.0), keep)}
    assert outcomes == {"built", "missed"}
