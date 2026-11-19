"""Milestone 0 exit scenarios. Each `run_*` builds the model for given dims and
asserts both the tag resolution and the geometry it must point at, so a
silently retargeted reference fails loudly. Shared by the fixed-size tests and
the randomized sweep."""
import math
from dataclasses import dataclass

import pytest

from aicad.kernel.faces import area, centroid, edges_of_keys, is_planar, is_valid, plane_normal
from aicad.kernel.ops import cylinder, fuse
from aicad.kernel.blend_ops import fillet, shell
from aicad.kernel.op_guards import box, cut
from aicad.refs.faceset import ReferenceCardinalityError
from aicad.refs.tags import Tag, between

UP = (0, 0, 1)
SIDES = {"front": (0, -1, 0), "back": (0, 1, 0), "left": (-1, 0, 0), "right": (1, 0, 0)}


@dataclass(frozen=True)
class Dims:
    w: float  # x
    d: float  # y
    h: float  # z
    r: float  # hole / fillet radius
    t: float  # slot width / shell thickness


def _one(ts, feature, role):
    return ts.ref(feature, role).one().face


def _assert_up_at(face, z):
    assert plane_normal(face) == pytest.approx(UP, abs=1e-9)
    assert centroid(face)[2] == pytest.approx(z)


def _assert_all_faces_tagged(part):
    """Every face in the result must carry at least one tag: an untagged face
    is a reference silently dropped somewhere in the op that made it."""
    for key, tags in part.table.faces.items():
        assert tags, f"face {key} has no tags"


def run_survive_cut(d: Dims):
    base = box("base", d.w, d.d, d.h)
    part = cut(base, cylinder("hole", d.r, d.h + 2, at=(d.w / 2, d.d / 2, -1)), "hole")
    assert is_valid(part.shape)
    _assert_all_faces_tagged(part)
    top = _one(part, "base", "top")
    _assert_up_at(top, d.h)
    assert area(top) == pytest.approx(d.w * d.d - math.pi * d.r**2, rel=1e-6)
    wall = _one(part, "hole", "side")
    assert not is_planar(wall)
    assert centroid(wall)[:2] == pytest.approx((d.w / 2, d.d / 2))


def run_split(d: Dims):
    base = box("base", d.w, d.d, d.h)
    slot = box("slot_tool", d.w + 2, d.t, d.h, at=(-1, (d.d - d.t) / 2, d.h / 2))
    part = cut(base, slot, "slot")
    assert is_valid(part.shape)
    _assert_all_faces_tagged(part)
    tops = part.ref("base", "top")
    assert len(tops) == 2
    for key in tops:
        _assert_up_at(key.face, d.h)
    with pytest.raises(ReferenceCardinalityError, match=r"split by 'slot'"):
        tops.one()


def run_delete(d: Dims):
    base = box("base", d.w, d.d, d.h)
    slab = box("slab_tool", d.w + 2, d.d + 2, d.h, at=(-1, -1, d.h / 2))
    part = cut(base, slab, "slab")
    assert is_valid(part.shape)
    _assert_all_faces_tagged(part)
    assert len(part.ref("base", "top")) == 0
    with pytest.raises(ReferenceCardinalityError, match=r"consumed by 'slab'"):
        part.ref("base", "top").one()
    # The cutter's bottom face is now the part's top: reversed, so outward is +Z.
    _assert_up_at(_one(part, "slab_tool", "bottom"), d.h / 2)


def run_merge(d: Dims):
    part = fuse(box("a", d.w, d.d, d.h), box("b", d.w, d.d, d.h, at=(d.w, 0, 0)), "join")
    assert is_valid(part.shape)
    _assert_all_faces_tagged(part)
    top_a, top_b = _one(part, "a", "top"), _one(part, "b", "top")
    assert top_a.IsSame(top_b)
    _assert_up_at(top_a, d.h)
    assert area(top_a) == pytest.approx(2 * d.w * d.d)


def run_fillet(d: Dims):
    base = box("base", d.w, d.d, d.h)
    edges = edges_of_keys(base.ref("base", "top"))
    part = fillet(base, edges, d.r, "round")
    assert is_valid(part.shape)
    _assert_all_faces_tagged(part)
    top = _one(part, "base", "top")
    _assert_up_at(top, d.h)
    assert area(top) == pytest.approx((d.w - 2 * d.r) * (d.d - 2 * d.r), rel=1e-6)
    rounds = part.ref("round", "faces")
    assert len(rounds) == 4
    assert not any(is_planar(k.face) for k in rounds)
    for role, normal in SIDES.items():
        assert plane_normal(_one(part, "base", role)) == pytest.approx(normal, abs=1e-9)


def run_shell(d: Dims):
    base = box("base", d.w, d.d, d.h)
    part = shell(base, base.ref("base", "top"), d.t, "shell")
    assert is_valid(part.shape)
    _assert_all_faces_tagged(part)
    with pytest.raises(ReferenceCardinalityError, match=r"consumed by 'shell'"):
        part.ref("base", "top").one()
    _assert_up_at(part.ref("shell", "inner", Tag("base", "bottom")).one().face, d.t)
    rim = _one(part, "shell", "rim")
    _assert_up_at(rim, d.h)
    assert area(rim) == pytest.approx(d.w * d.d - (d.w - 2 * d.t) * (d.d - 2 * d.t), rel=1e-6)
    for role, normal in SIDES.items():
        assert plane_normal(_one(part, "base", role)) == pytest.approx(normal, abs=1e-9)
        inner = plane_normal(part.ref("shell", "inner", Tag("base", role)).one().face)
        assert inner == pytest.approx(tuple(-n for n in normal), abs=1e-9)


SCENARIOS = {
    "survive_cut": run_survive_cut,
    "split": run_split,
    "delete": run_delete,
    "merge": run_merge,
    "fillet": run_fillet,
    "shell": run_shell,
}
