"""The milestone 0 exit scenarios (`tests/kernel/scenarios.py`) on the faces
of an `extrude` (spec §8.8, "start / end / side[key]"): survive a cut,
split, delete, merge, fillet and shell, each run on one role of a rect or
circle prism in place of M0's `base.top`.

A planar role's scenarios are written once, in the role's own frame: the
tools are placed along its nominal frame's u, v and n, so the same code
exercises `end` (n +z) and `side[+u]` (n +x). Each asserts the tag
resolution *and* the geometry it must point at (plane, normal, area,
radius), so a silently retargeted reference fails loudly. The curved
`side` of a circle has its own versions of the six."""
import math
from dataclasses import dataclass

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cylinder

from aicad.kernel.faces import area, centroid, edges_of_keys, is_planar, is_valid, plane_normal, solids_of, volume
from aicad.kernel.frames import Frame
from aicad.kernel.ops import cylinder, extrude, fuse
from aicad.kernel.blend_ops import fillet, shell
from aicad.kernel.op_guards import box, cut
from aicad.kernel.sketch import sketch_face
from aicad.refs.faceset import ReferenceCardinalityError
from aicad.refs.tags import Tag
from tests.kernel.scenarios import Dims

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


def _neg(a):
    return tuple(-c for c in a)


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


# --- bodies ------------------------------------------------------------------------------------


def rect_body(feature: str, d: Dims, shift=(0.0, 0.0, 0.0)):
    """The M0 box (w x d x h, min corner at `shift`) as a rect extrude."""
    origin = (shift[0] + d.w / 2, shift[1] + d.d / 2, shift[2])
    return extrude(feature, sketch_face("rect", {"du": d.w, "dv": d.d}, Frame(origin, X, Y, Z)), d.h)


def radius(d: Dims) -> float:
    return min(d.w, d.d) / 2


def circle_body(feature: str, d: Dims, shift=(0.0, 0.0, 0.0)):
    """A cylinder of radius min(w, d)/2 and height h, its axis on `shift`."""
    return extrude(feature, sketch_face("circle", {"r": radius(d)}, Frame(tuple(shift), X, Y, Z)), d.h)


@dataclass(frozen=True)
class Case:
    """One role of one body under test. `extent(d)` is the role face's size
    along its frame's (u, v) and the body's thickness behind it (along −n);
    `disc` says the face is a circle of diameter u (else a u x v rectangle);
    `opposite` is the role on the far side."""

    body: str  # "rect" | "circle"
    role: str
    key: str | None
    opposite: tuple[str, str | None]

    @property
    def name(self) -> str:
        return f"{self.body}.{self.role}" + (f"[{self.key}]" if self.key else "")

    def make(self, feature: str, d: Dims, shift=(0.0, 0.0, 0.0)):
        return (rect_body if self.body == "rect" else circle_body)(feature, d, shift)

    def extent(self, d: Dims) -> tuple[float, float, float]:
        if self.body == "circle":
            return 2 * radius(d), 2 * radius(d), d.h
        if self.role in ("start", "end"):
            return d.w, d.d, d.h
        return d.d, d.h, d.w  # side[±u]: u along ±y, v along z, thickness along x

    def face_area(self, u: float, v: float) -> float:
        return math.pi * u * u / 4 if self.body == "circle" else u * v


CASES = {
    c.name: c for c in (
        Case("rect", "end", None, ("start", None)),
        Case("rect", "side", "+u", ("side", "-u")),
        Case("circle", "start", None, ("end", None)),
        Case("circle", "end", None, ("start", None)),
    )
}
CURVED = "circle.side"


def _tag(feature, role_key):
    role, key = role_key
    return Tag(feature, role, key=key)


def _one(part, tag):
    return part.ref(tag.feature, tag.role, tag.source, key=tag.key, index=tag.index).one().face


def _assert_all_faces_tagged(part):
    for key, tags in part.table.faces.items():
        assert tags, f"face at {centroid(key.face)} has no tags"


def _assert_on(face, frame: Frame, dn: float = 0.0, normal=None):
    """`face` is planar, faces `normal` (default `frame.n`), and lies on
    the plane of `frame` moved `dn` along n."""
    assert is_planar(face)
    assert plane_normal(face) == pytest.approx(normal or frame.n, abs=1e-9)
    offset = _dot(tuple(c - o for c, o in zip(centroid(face), frame.origin)), frame.n)
    assert offset == pytest.approx(dn, abs=1e-7)


def _setup(case: Case, d: Dims):
    body = case.make("base", d)
    target = Tag("base", case.role, key=case.key)
    frame = body.frames[target]
    return body, target, frame


def _valid(part):
    assert is_valid(part.shape)
    assert len(solids_of(part.shape)) == 1
    _assert_all_faces_tagged(part)


# --- planar roles ------------------------------------------------------------------------------


def run_survive_cut(case: Case, d: Dims):
    body, target, f = _setup(case, d)
    _, _, t = case.extent(d)
    part = cut(body, cylinder("hole", d.r, t + 2, at=f.point(dn=1.0), axis=_neg(f.n)), "hole")
    _valid(part)
    face = _one(part, target)
    _assert_on(face, f)
    u, v, _ = case.extent(d)
    assert area(face) == pytest.approx(case.face_area(u, v) - math.pi * d.r**2, rel=1e-6)
    wall = _one(part, Tag("hole", "side"))
    assert not is_planar(wall)
    along = tuple(c - o for c, o in zip(centroid(wall), f.origin))
    assert (_dot(along, f.u), _dot(along, f.v)) == pytest.approx((0, 0), abs=1e-7)


def _frame_box(feature, f: Frame, u0, v0, n0, du, dv, dn):
    """A box spanning [u0, u0+du] x [v0, v0+dv] x [n0, n0+dn] in frame `f`."""
    return box(feature, du, dv, dn, frame=f.ax2(u0, v0, n0))


def run_split(case: Case, d: Dims):
    body, target, f = _setup(case, d)
    u, v, t = case.extent(d)
    part = cut(body, _frame_box("slot_tool", f, -u / 2 - 1, -d.t / 2, -t / 2, u + 2, d.t, t), "slot")
    _valid(part)
    faces = part.ref("base", case.role, key=case.key)
    assert len(faces) == 2
    for key in faces:
        _assert_on(key.face, f)
    with pytest.raises(ReferenceCardinalityError, match=r"split by 'slot'"):
        faces.one()


def run_delete(case: Case, d: Dims):
    body, target, f = _setup(case, d)
    u, v, t = case.extent(d)
    part = cut(body, _frame_box("slab_tool", f, -u / 2 - 1, -v / 2 - 1, -t / 2, u + 2, v + 2, t), "slab")
    _valid(part)
    assert len(part.ref("base", case.role, key=case.key)) == 0
    with pytest.raises(ReferenceCardinalityError, match=r"consumed by 'slab'"):
        part.ref("base", case.role, key=case.key).one()
    # the slab's bottom (its -n face) is now the body's face there, reversed: outward is +n
    _assert_on(_one(part, Tag("slab_tool", "bottom")), f, -t / 2)


def _lens(r, dist):
    return 2 * r * r * math.acos(dist / (2 * r)) - (dist / 2) * math.sqrt(4 * r * r - dist * dist)


def run_merge(case: Case, d: Dims):
    body, target, f = _setup(case, d)
    u, v, _ = case.extent(d)
    # a second body shifted along the face's u: flush for a rect, overlapping by half for a circle
    step = u if case.body == "rect" else u / 2
    shift = tuple(step * c for c in f.u)
    part = fuse(body, case.make("b", d, shift), "join")
    _valid(part)
    a, b = _one(part, target), _one(part, Tag("b", case.role, key=case.key))
    assert a.IsSame(b)
    _assert_on(a, f)
    merged = 2 * u * v if case.body == "rect" else 2 * math.pi * radius(d) ** 2 - _lens(radius(d), step)
    assert area(a) == pytest.approx(merged, rel=1e-6)


def run_fillet(case: Case, d: Dims):
    body, target, f = _setup(case, d)
    part = fillet(body, edges_of_keys(body.ref("base", case.role, key=case.key)), d.r, "round")
    _valid(part)
    face = _one(part, target)
    _assert_on(face, f)
    u, v, _ = case.extent(d)
    assert area(face) == pytest.approx(case.face_area(u - 2 * d.r, v - 2 * d.r), rel=1e-6)
    rounds = part.ref("round", "faces")
    assert len(rounds) == (4 if case.body == "rect" else 1)
    assert not any(is_planar(k.face) for k in rounds)
    for tag, frame in body.frames.items():  # every other planar role keeps its plane
        if tag != target:
            for key in part.table.faces_with(tag):
                _assert_on(key.face, frame)


def run_shell(case: Case, d: Dims):
    body, target, f = _setup(case, d)
    part = shell(body, body.ref("base", case.role, key=case.key), d.t, "shell")
    _valid(part)
    with pytest.raises(ReferenceCardinalityError, match=r"consumed by 'shell'"):
        part.ref("base", case.role, key=case.key).one()
    _, _, t = case.extent(d)
    opposite = _tag("base", case.opposite)
    _assert_on(_one(part, Tag("shell", "inner", opposite)), f, -(t - d.t))
    rim = _one(part, Tag("shell", "rim"))
    _assert_on(rim, f)
    u, v, _ = case.extent(d)
    assert area(rim) == pytest.approx(case.face_area(u, v) - case.face_area(u - 2 * d.t, v - 2 * d.t), rel=1e-6)
    for tag, frame in body.frames.items():  # outer faces keep their plane; inner ones face back
        if tag != target:
            _assert_on(_one(part, tag), frame)
            inner = part.ref("shell", "inner", tag)
            assert len(inner) == 1 and plane_normal(inner.one().face) == pytest.approx(_neg(frame.n), abs=1e-9)


SCENARIOS = {
    "survive_cut": run_survive_cut,
    "split": run_split,
    "delete": run_delete,
    "merge": run_merge,
    "fillet": run_fillet,
    "shell": run_shell,
}


# --- the curved side of a circle ---------------------------------------------------------------


def _cylinder_of(face):
    surface = BRepAdaptor_Surface(face)
    assert surface.GetType() == GeomAbs_Cylinder
    c = surface.Cylinder()
    loc, axis = c.Location(), c.Axis().Direction()
    return (loc.X(), loc.Y()), (axis.X(), axis.Y(), axis.Z()), c.Radius()


def _assert_round(face, r, centre=(0.0, 0.0)):
    at, axis, radius_ = _cylinder_of(face)
    assert radius_ == pytest.approx(r)
    assert at == pytest.approx(centre, abs=1e-7)
    assert abs(axis[2]) == pytest.approx(1.0)


SIDE = Tag("base", "side")


def curved_survive_cut(d: Dims):
    body, R = circle_body("base", d), radius(d)
    part = cut(body, cylinder("hole", d.r, 2 * R + 2, at=(0, -R - 1, d.h / 2), axis=Y), "hole")
    _valid(part)
    side = _one(part, SIDE)
    _assert_round(side, R)
    assert area(side) < 2 * math.pi * R * d.h
    wall = _one(part, Tag("hole", "side"))
    at, axis, r = _cylinder_of(wall)
    assert r == pytest.approx(d.r) and axis == pytest.approx(Y, abs=1e-9)


def _ring(feature, r_out, r_in, z0, h):
    """A tube (the region r_in < r < r_out, z0 < z < z0 + h) as a tool."""
    return cut(cylinder(feature, r_out, h, at=(0, 0, z0)), cylinder(f"{feature}_bore", r_in, h, at=(0, 0, z0)),
               f"{feature}_cut")


def curved_split(d: Dims):
    body, R = circle_body("base", d), radius(d)
    part = cut(body, _ring("groove", R + 1, R / 2, (d.h - d.t) / 2, d.t), "groove")
    _valid(part)
    sides = part.ref("base", "side")
    assert len(sides) == 2
    for key in sides:
        _assert_round(key.face, R)
    assert sum(area(k.face) for k in sides) == pytest.approx(2 * math.pi * R * (d.h - d.t), rel=1e-6)
    with pytest.raises(ReferenceCardinalityError, match=r"split by 'groove'"):
        sides.one()


def curved_delete(d: Dims):
    body, R = circle_body("base", d), radius(d)
    part = cut(body, _ring("trim", R + 1, R / 2, -1, d.h + 2), "trim")
    _valid(part)
    assert len(part.ref("base", "side")) == 0
    with pytest.raises(ReferenceCardinalityError, match=r"consumed by 'trim'"):
        part.ref("base", "side").one()
    _assert_round(_one(part, Tag("trim_bore", "side")), R / 2)  # the tool's bore is the new side


def curved_merge(d: Dims):
    body, R = circle_body("base", d), radius(d)
    part = fuse(body, circle_body("b", d, (0.0, 0.0, d.h)), "join")  # stacked: one taller cylinder
    _valid(part)
    a, b = _one(part, SIDE), _one(part, Tag("b", "side"))
    assert a.IsSame(b)
    _assert_round(a, R)
    assert area(a) == pytest.approx(2 * math.pi * R * 2 * d.h, rel=1e-6)
    assert len(part.ref("base", "end")) == 0 and len(part.ref("b", "start")) == 0


def curved_fillet(d: Dims):
    body, R = circle_body("base", d), radius(d)
    part = fillet(body, edges_of_keys(body.ref("base", "side")), d.r, "round")
    _valid(part)
    side = _one(part, SIDE)
    _assert_round(side, R)
    assert area(side) == pytest.approx(2 * math.pi * R * (d.h - 2 * d.r), rel=1e-6)
    assert len(part.ref("round", "faces")) == 2
    for role in ("start", "end"):
        face = _one(part, Tag("base", role))
        assert area(face) == pytest.approx(math.pi * (R - d.r) ** 2, rel=1e-6)


def curved_shell(d: Dims):
    """Opening the curved side would leave two loose discs, so the side's
    shell scenario opens `end` and follows the side: it survives as one
    face, and the inner face offset from it is round at R - t."""
    body, R = circle_body("base", d), radius(d)
    part = shell(body, body.ref("base", "end"), d.t, "shell")
    _valid(part)
    _assert_round(_one(part, SIDE), R)
    _assert_round(_one(part, Tag("shell", "inner", SIDE)), R - d.t)
    with pytest.raises(ReferenceCardinalityError, match=r"consumed by 'shell'"):
        part.ref("base", "end").one()


CURVED_SCENARIOS = {
    "survive_cut": curved_survive_cut,
    "split": curved_split,
    "delete": curved_delete,
    "merge": curved_merge,
    "fillet": curved_fillet,
    "shell": curved_shell,
}


def run(case_name: str, scenario: str, d: Dims):
    if case_name == CURVED:
        CURVED_SCENARIOS[scenario](d)
    else:
        SCENARIOS[scenario](CASES[case_name], d)
