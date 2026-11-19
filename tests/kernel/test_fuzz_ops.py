"""Property-based fuzzing: random sequences of tagged ops on random sizes.

A step may legitimately fail with KernelOpError (e.g. a fillet too big for
its edge) — that step is skipped. It must never raise anything else, and
every successful step must keep the solid valid, every face tagged, every
surviving tag on its original plane, and move volume the right way."""
import functools
import math
import os
import re
import sys

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.kernel import faceops, sweeps
from aicad.kernel.faces import bounds, centroid, edges_of, edges_of_keys, exact_volume, faces_of, is_planar, is_valid, plane_normal
from aicad.kernel.frames import Frame, face_frame, mate_transform
from aicad.kernel.ops import cylinder, extrude, extrude_cut, fuse, moved
from aicad.kernel.blend_ops import chamfer, fillet, shell
from aicad.kernel.op_guards import box, cut
from aicad.kernel.sketch import sketch_face
from aicad.kernel.tagged import KernelOpError, drop_tilted_frames
from aicad.refs.tags import Tag
from tests.kernel import fuzz_isolation
from tests.kernel.fuzz_isolation import note
from tests.kernel.invariants import (
    assert_all_faces_tagged, assert_frames_on_faces, assert_keyed_sides_on_edge_planes, assert_no_tool_start,
    assert_nominal_frames_preserved, assert_planes_preserved, assert_single_solid, assert_start_end_on_sketch_planes,
    assert_loft_caps, assert_pieces_cover_source, assert_pieces_on_their_side, assert_revolved_sides,
    assert_tapered_sides, assert_volume, material_over_opening, assert_draft_volume_direction,
    assert_drafted_angles, assert_tight, assert_tilted_frames_dropped, max_tolerances, shell_wall_disagreements,
)

# A rigid motion that turns every axis (x -> z, y -> -y, z -> x) and shifts:
# frames must still lie on their faces after the part is moved.
_SPIN = mate_transform(
    Frame((7.0, -3.0, 11.0), (0.0, 0.0, -1.0), (0.0, -1.0, 0.0), (-1.0, 0.0, 0.0)),
    Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
)

size = st.floats(10, 60)
frac = st.floats(0.2, 0.8)
op_choice = st.sampled_from(
    ["hole", "boss", "fillet", "chamfer", "shell", "prism", "pocket", "taper", "revolve", "loft", "split", "draft"])
SKETCHES = ("rect", "circle", "slot", "hexagon", "d_shape", "points")


def planar_tags(part):
    """Tags whose faces are all planar, sorted for determinism."""
    tags = [t for t in part.table.all_tags() if all(is_planar(k.face) for k in part.table.faces_with(t))]
    return sorted(tags, key=str)


def consumed_tags(part):
    """Known tags that no longer have any face, sorted for determinism."""
    return sorted(set(part.table.last_change) - part.table.all_tags(), key=str)


@st.composite
def programs(draw):
    base = (draw(size), draw(size), draw(size))
    steps = draw(st.lists(st.tuples(op_choice, frac, frac, st.floats(0.5, 4), st.integers(-100, 1000)), max_size=5))
    return base, steps


def _sketch_dims(kind, amount):
    if kind == "rect":
        return "rect", {"du": 2 + amount, "dv": 1 + amount}
    if kind == "circle":
        return "circle", {"r": amount}
    if kind == "slot":
        return "slot", {"length": 2 * amount + 1, "width": amount}
    if kind == "d_shape":  # Sketch.d_shape: a circle cut by a flat facing +v
        return "d_shape", {"d": 2 * amount + 1, "across_flat": 1.5 * amount + 0.5}
    if kind == "points":  # Sketch.polygon(points=): an irregular, concave L, counterclockwise
        a = amount + 0.5
        return "polygon", {"points": [(-a, -a), (a, -a), (a, 0.2 * a), (0.1 * a, 0.2 * a), (0.1 * a, a), (-a, a)]}
    r = amount + 0.5  # a regular hexagon, edge 0 facing +u
    corners = [(r * math.cos(math.radians(-30 + 60 * k)), r * math.sin(math.radians(-30 + 60 * k))) for k in range(6)]
    return "polygon", {"points": corners}


def sweep_of(part, op, u, v, amount, pick):
    """The sketch and depth a "prism" or "pocket" step sweeps, or None: a
    rect, circle, slot, hexagon, D shape or irregular points polygon (by `pick`) on a planar tag's face (by
    `pick`), at an offset (by `u`, `v`) from its nominal frame (else its
    centroid frame). A pocket is blind `amount` deep, or through (by `pick`)."""
    tags = planar_tags(part)
    if not tags:
        return None
    tag = tags[abs(pick) % len(tags)]
    frame = part.frames.get(tag) or face_frame(part.table.faces_with(tag)[0].face)
    at = Frame(frame.point(10 * (u - 0.5), 10 * (v - 0.5)), frame.u, frame.v, frame.n)
    sf = sketch_face(*_sketch_dims(SKETCHES[(abs(pick) // 7) % len(SKETCHES)], amount), at)
    if op == "prism":
        return sf, 1 + amount
    return sf, (None if (abs(pick) // 3) % 2 else amount)


TAPERED = ("rect", "circle", "slot", "hexagon")


def _inradius(kind, dims):
    """The half-width at which an inward taper closes the section, from its
    sizes: a rect's half short side, a circle's radius, a slot's half
    width, a hexagon's apothem (its corner radius times cos 30deg)."""
    if kind == "rect":
        return min(dims["du"], dims["dv"]) / 2
    if kind == "circle":
        return dims["r"]
    if kind == "slot":
        return dims["width"] / 2
    return math.hypot(*dims["points"][0]) * math.cos(math.pi / 6)


def taper_of(part, u, v, amount, pick):
    """What a "taper" step sweeps, or None: a rect, circle, slot or hexagon
    (by `pick`) placed as a "prism" step's is, a taper in [-15deg, 15deg]
    (by `pick`), an add or a cut (by `pick`; a cut blind or through), and a
    depth of `amount` kept below where the taper closes the section."""
    tags = planar_tags(part)
    if not tags:
        return None
    tag = tags[abs(pick) % len(tags)]
    frame = part.frames.get(tag) or face_frame(part.table.faces_with(tag)[0].face)
    at = Frame(frame.point(10 * (u - 0.5), 10 * (v - 0.5)), frame.u, frame.v, frame.n)
    kind = TAPERED[(abs(pick) // 7) % len(TAPERED)]
    dims = _sketch_dims(kind, amount)
    taper = float((abs(pick) % 31) - 15)
    is_cut = (abs(pick) // 31) % 2 == 1
    depth = amount
    if taper > 0:
        depth = min(depth, 0.9 * _inradius(kind, dims[1]) / math.tan(math.radians(taper)))
    if is_cut and (abs(pick) // 62) % 2:
        depth = None
    return sketch_face(*dims, at), depth, taper, is_cut


REVOLVE_ANGLES = (360.0, 90.0, 180.0, 45.0, 270.0, 330.0)


def revolve_of(part, u, v, amount, pick):
    """What a "revolve" step turns, or None: on a planar tag's face frame
    (by `pick`, offset by `u`, `v`, as a "prism" step's sketch), about its
    u or v line (by `pick`) and by an angle (by `pick`), either a 3-5 point
    profile touching the axis (sizes from `amount`) or a rect moved to one
    side of the axis by `offset` (touching, or 0.5 or 1mm clear, on either
    side; a profile likewise on either side). Returns `(sketch face, axis,
    offset, angle)`."""
    tags = planar_tags(part)
    if not tags:
        return None
    k = abs(pick)
    tag = tags[k % len(tags)]
    frame = part.frames.get(tag) or face_frame(part.table.faces_with(tag)[0].face)
    at = Frame(frame.point(10 * (u - 0.5), 10 * (v - 0.5)), frame.u, frame.v, frame.n)
    axis = "uv"[(k // 7) % 2]
    angle = REVOLVE_ANGLES[(k // 14) % len(REVOLVE_ANGLES)]
    a, b = 1 + amount, 0.5 + amount  # radial and axial sizes
    if (k // 84) % 2:
        du, dv = (a, b) if axis == "v" else (b, a)
        half = (du if axis == "v" else dv) / 2
        gap = 0.5 * ((k // 168) % 3)
        offset = (half + gap) * (1 if (k // 504) % 2 else -1)
        return sketch_face("rect", {"du": du, "dv": dv}, at), axis, offset, angle
    n = 3 + (k // 168) % 3
    radial_axial = {3: [(0, 0), (a, 0), (0, b)], 4: [(0, 0), (a, 0), (0.6 * a, b), (0, b)],
                    5: [(0, 0), (a, 0), (a, 0.5 * b), (0.5 * a, b), (0, b)]}[n]
    if (k // 504) % 2:  # on the other side of the axis: mirrored, so reversed to stay counterclockwise
        radial_axial = [(-p, q) for p, q in reversed(radial_axial)]
    if axis == "v":  # radial along u
        points = radial_axial
    else:  # radial along v: swapping the coordinates reverses the turning sense, so reverse the list
        points = [(q, p) for p, q in reversed(radial_axial)]
    return sketch_face("polygon", {"points": points}, at), axis, 0.0, angle


def loft_of(part, u, v, amount, pick):
    """What a "loft" step joins, or None: from a planar tag's face frame
    (by `pick`, offset by `u`, `v`, as a "prism" step's sketch), a rect
    (sizes from `amount`) to, `1 + amount` out along the face's n, a rect
    scaled 0.5 to 1.5 and turned 0, 20, 40 or 60deg, or a circle (all by
    `pick`). Returns `(sections, keyed)`."""
    tags = planar_tags(part)
    if not tags:
        return None
    k = abs(pick)
    tag = tags[k % len(tags)]
    frame = part.frames.get(tag) or face_frame(part.table.faces_with(tag)[0].face)
    at = Frame(frame.point(10 * (u - 0.5), 10 * (v - 0.5)), frame.u, frame.v, frame.n)
    du, dv = 2 + amount, 1.5 + amount
    first = sketch_face("rect", {"du": du, "dv": dv}, at)
    top = at.moved_along(1 + amount)
    if (k // 7) % 5 == 4:
        return [first, sketch_face("circle", {"r": min(du, dv) / 2}, top)], False
    scale = 0.5 + 0.25 * ((k // 35) % 5)
    turned = top.turned(20.0 * ((k // 7) % 4))
    return [first, sketch_face("rect", {"du": du * scale, "dv": dv * scale}, turned)], True


def split_of(part, u, v, pick):
    """What a "split" step splits, or None: every face of a tag (by `pick`,
    planar or curved), by a plane through a point inside one of those faces
    (at `u`, `v` across its UV box; None when that point is off the face)
    and perpendicular to it there: n is the face's normal crossed with an
    axis (by `pick`). The plane crosses that face; a face of the same tag it
    misses makes the step `no-effect` (skipped). Returns `(tag, plane)`."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.BRepGProp import BRepGProp_Face
    from OCP.BRepTools import BRepTools
    from OCP.gp import gp_Pnt, gp_Pnt2d, gp_Vec
    from OCP.TopAbs import TopAbs_IN

    tags = sorted(part.table.all_tags(), key=str)
    if not tags:
        return None
    k = abs(pick)
    tag = tags[k % len(tags)]
    keys = part.table.faces_with(tag)
    face = keys[(k // 7) % len(keys)].face
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    uv = (u0 + u * (u1 - u0), v0 + v * (v1 - v0))
    if BRepClass_FaceClassifier(face, gp_Pnt2d(*uv), 1e-9).State() != TopAbs_IN:
        return None
    p, nv = gp_Pnt(), gp_Vec()
    BRepGProp_Face(face).Normal(*uv, p, nv)
    normal = (nv.X(), nv.Y(), nv.Z())
    axes = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]
    for j in range(3):
        axis = axes[(k // 11 + j) % 3]
        n = (normal[1] * axis[2] - normal[2] * axis[1], normal[2] * axis[0] - normal[0] * axis[2],
             normal[0] * axis[1] - normal[1] * axis[0])
        length = math.sqrt(sum(c * c for c in n))
        if length > 0.3 * math.sqrt(sum(c * c for c in normal)):
            break
    n = tuple(c / length for c in n)
    a = (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)
    pu = (a[1] * n[2] - a[2] * n[1], a[2] * n[0] - a[0] * n[2], a[0] * n[1] - a[1] * n[0])
    pu = tuple(c / math.sqrt(sum(x * x for x in pu)) for c in pu)
    pv = (n[1] * pu[2] - n[2] * pu[1], n[2] * pu[0] - n[0] * pu[2], n[0] * pu[1] - n[1] * pu[0])
    return tag, Frame((p.X(), p.Y(), p.Z()), pu, pv, n)


def draft_of(part, u, v, amount, pick):
    """What a "draft" step drafts, or None: one planar face (a side, a
    split piece, any planar face, by `pick`), about a neutral plane
    through one of its straight edges (by `pick`), square to the face
    (so the face stands at 0deg draft before), by an angle in
    +-[0.5deg, 10deg] (`amount` in [0.5, 4] scaled, its sign from `pick`).
    Returns `(tag, face_key, plane, angle)`."""
    from aicad.kernel.faces import FaceKey, edges_of

    tags = planar_tags(part)
    if not tags:
        return None
    k = abs(pick)
    tag = tags[k % len(tags)]
    keys = part.table.faces_with(tag)
    key = keys[(k // 7) % len(keys)]
    face = key.face
    lines = []
    for edge in edges_of(face):
        from OCP.BRepAdaptor import BRepAdaptor_Curve
        from OCP.GeomAbs import GeomAbs_Line

        curve = BRepAdaptor_Curve(edge)
        if curve.GetType() == GeomAbs_Line:
            p0 = curve.Value(curve.FirstParameter())
            d = curve.Line().Direction()
            lines.append(((p0.X(), p0.Y(), p0.Z()), (d.X(), d.Y(), d.Z())))
    if not lines:
        return None
    point, d = lines[(k // 11) % len(lines)]
    normal = plane_normal(face)
    n = (d[1] * normal[2] - d[2] * normal[1], d[2] * normal[0] - d[0] * normal[2], d[0] * normal[1] - d[1] * normal[0])
    length = math.sqrt(sum(c * c for c in n))
    n = tuple(c / length for c in n)
    a = (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)
    pu = (a[1] * n[2] - a[2] * n[1], a[2] * n[0] - a[0] * n[2], a[0] * n[1] - a[1] * n[0])
    pu = tuple(c / math.sqrt(sum(x * x for x in pu)) for c in pu)
    pv = (n[1] * pu[2] - n[2] * pu[1], n[2] * pu[0] - n[0] * pu[2], n[0] * pu[1] - n[1] * pu[0])
    angle = (0.5 + (amount - 0.5) / 3.5 * 9.5) * (1 if pick % 2 == 0 else -1)
    return tag, FaceKey(face), Frame(point, pu, pv, n), angle


def apply(part, i, op, u, v, amount, pick):
    x0, y0, z0, x1, y1, z1 = bounds(part.shape)
    # Step names are `<op><index>` (`draft3`), and invariants.py relies on it: `_step` reads a step's
    # index from its name, so `assert_tilted_frames_dropped` can tell a draft that ran after a frame's
    # feature from one before it. Renaming the steps breaks that invariant, not just the messages.
    name = f"{op}{i}"
    if op in ("prism", "pocket"):
        sweep = sweep_of(part, op, u, v, amount, pick)
        if sweep is None:
            return None, None
        sf, depth = sweep
        if op == "prism":
            return fuse(part, extrude(name, sf, depth), name), "up"
        return extrude_cut(part, sf, depth, name), "down"
    if op == "taper":
        step = taper_of(part, u, v, amount, pick)
        if step is None:
            return None, None
        sf, depth, taper, is_cut = step
        if is_cut:
            return extrude_cut(part, sf, depth, name, taper=taper), "down"
        return fuse(part, extrude(name, sf, depth, taper=taper), name), "up"
    if op == "revolve":
        step = revolve_of(part, u, v, amount, pick)
        if step is None:
            return None, None
        sf, axis, offset, angle = step
        return fuse(part, sweeps.revolve(name, sf, axis, angle, offset=offset), name), "up"
    if op == "loft":
        step = loft_of(part, u, v, amount, pick)
        if step is None:
            return None, None
        sections, keyed = step
        return fuse(part, sweeps.loft(name, sections, False, keyed=keyed), name), "up"
    if op == "split":
        step = split_of(part, u, v, pick)
        if step is None:
            return None, None
        tag, plane = step
        faces = part.ref(tag.feature, tag.role, tag.source, key=tag.key, index=tag.index)
        return faceops.split_faces(part, [(str(tag), faces)], plane, name), "same"
    if op == "draft":
        step = draft_of(part, u, v, amount, pick)
        if step is None:
            return None, None
        tag, key, plane, angle = step
        from aicad.refs.faceset import FaceSet

        faces = FaceSet(Tag(tag.feature, tag.role, tag.source, key=tag.key, index=tag.index), (key,), None)
        return faceops.draft(part, [(str(tag), faces)], angle, plane, name,
                             drafted_before=_is_draft), "draft"
    if op == "hole":
        at = (x0 + u * (x1 - x0), y0 + v * (y1 - y0), z0 - 1)
        return cut(part, cylinder(name, amount, z1 - z0 + 2, at=at), name), "down"
    if op == "boss":
        at = (x0 + u * (x1 - x0), y0 + v * (y1 - y0), z1)
        return fuse(part, box(name, 5 + amount * 2, 5 + amount * 2, 5 + amount, at=at), name), "up"
    # A negative pick names a consumed tag (an empty face set) when there is
    # one: fillet and shell must reject empty inputs with KernelOpError.
    tags = (pick < 0 and consumed_tags(part)) or planar_tags(part)
    if not tags:
        return None, None
    tag = tags[pick % len(tags)]
    faces = part.ref(tag.feature, tag.role, tag.source)
    if op == "fillet":
        return fillet(part, edges_of_keys(faces), amount / 2, name), "changed"  # concave edges add material
    if op == "chamfer":
        return chamfer(part, edges_of_keys(faces), amount / 2, name), "changed"  # as a fillet: concave edges add
    return shell(part, faces, amount / 2, name), "down"


def _is_draft(tag) -> bool:
    return tag.role == "faces" and str(tag.feature).startswith("draft")


def run_program(program) -> int:
    """Apply a fuzz program step by step, checking invariants after each
    step. Returns how many steps completed (were not skipped)."""
    (w, d, h), steps = program
    part = box("base", w, d, h)
    assert_frames_on_faces(part)
    assert_frames_on_faces(moved(part, _SPIN))
    completed = 0
    for i, (op, u, v, amount, pick) in enumerate(steps):
        note(op, i)  # a native crash from here is in `op` (fuzz_isolation.KNOWN_CRASHES)
        try:
            after, direction = apply(part, i, op, u, v, amount, pick)
        except KernelOpError:
            continue
        if after is None:
            continue
        # as evaluation does after every feature: a frame whose faces were all drafted is dropped
        after = drop_tilted_frames(after, _is_draft)
        note(f"{op} checks", i)  # a crash in an invariant check is never a known one
        assert is_valid(after.shape), f"step {i} {op} produced an invalid solid"
        assert_single_solid(after)
        assert_all_faces_tagged(after)
        drafted = f"{op}{i}" if op == "draft" else None
        assert_planes_preserved(part, after, draft=drafted)
        assert_nominal_frames_preserved(part, after, draft=drafted)
        assert_frames_on_faces(after)
        assert_frames_on_faces(moved(after, _SPIN))
        if op == "draft":
            _, _, plane, angle = draft_of(part, u, v, amount, pick)
            assert_draft_volume_direction(part, after, angle)
            assert_tilted_frames_dropped(part, after, drafted)
            assert_drafted_angles(after, drafted, plane.n, angle)
        else:
            assert_volume(part, after, direction)
        if op in ("prism", "pocket"):
            sf, depth = sweep_of(part, op, u, v, amount, pick)
            name = f"{op}{i}"
            assert_keyed_sides_on_edge_planes(after, sf, name)
            if op == "prism":
                assert_start_end_on_sketch_planes(after, name, sf.frame, 0.0, depth)
            else:
                assert_start_end_on_sketch_planes(after, name, sf.frame, None, None if depth is None else -depth)
                assert_no_tool_start(part, after, sf, name)
        if op == "taper":
            sf, depth, taper, is_cut = taper_of(part, u, v, amount, pick)
            name = f"{op}{i}"
            assert_tapered_sides(after, sf, name, taper, cut=is_cut)
            if is_cut:
                assert_start_end_on_sketch_planes(after, name, sf.frame, None, None if depth is None else -depth)
                assert_no_tool_start(part, after, sf, name)
            else:
                assert_start_end_on_sketch_planes(after, name, sf.frame, 0.0, depth)
        if op == "shell":
            assert_tight(part, after, f"{op}{i}")
        if op == "revolve":
            sf, axis, offset, angle = revolve_of(part, u, v, amount, pick)
            assert_revolved_sides(after, sf, f"{op}{i}", axis, offset, angle)
        if op == "loft":
            sections, _ = loft_of(part, u, v, amount, pick)
            assert_loft_caps(after, f"{op}{i}", sections[0].frame, sections[-1].frame)
        if op == "split":
            _, plane = split_of(part, u, v, pick)
            assert_pieces_on_their_side(after, f"{op}{i}", (plane.origin, plane.n))
            assert_pieces_cover_source(part, after, f"{op}{i}")
        part = after
        completed += 1
    return completed


# Minimal programs the fuzzer found; each once broke an invariant.
REGRESSIONS = {
    "shell_returns_invalid_solid": ((10.0, 10.0, 10.0), [("hole", 0.5, 0.75, 1.0, 0), ("shell", 0.5, 0.5, 2.0, 1)]),
    "second_hole_is_a_no_op": ((10.0, 10.0, 10.0), [("hole", 0.5, 0.5, 1.0, 0), ("hole", 0.5, 0.5, 1.0, 0)]),
    "fillet_into_fillet_untagged": (
        (10.0, 10.0, 10.0),
        [("hole", 0.5, 0.5, 1.0, 0), ("fillet", 0.5, 0.5, 1.0, 0), ("fillet", 0.5, 0.5, 0.5, 27)],
    ),
    "concave_fillet_adds_volume": (
        (10.0, 10.0, 10.0),
        [("hole", 0.5, 0.5, 1.0, 0), ("shell", 0.5, 0.5, 1.0, 0), ("fillet", 0.5, 0.5, 0.5, 27)],
    ),
    "second_shell_inside_out": (
        (10.0, 10.0, 10.0),
        [("shell", 0.5, 0.5, 2.0, 0), ("shell", 0.5, 0.5, 0.5, 533), ("hole", 0.5, 0.5, 1.0, 0)],
    ),
    "raw_occt_error_from_shell_history": (
        (10.0, 33.0, 10.0),
        [("hole", 0.5, 0.5, 1.0, 0), ("boss", 0.5, 0.25, 1.0, 0), ("fillet", 0.5, 0.5, 2.0, 117), ("shell", 0.5, 0.5, 1.0, 0)],
    ),
    "hole_splits_thin_body": ((10.0, 3.0, 10.0), [("hole", 0.5, 0.5, 2.0, 0)]),  # left 2 solids
    "fillet_and_shell_of_consumed_tag": (  # negative pick: the shell's consumed opening
        (10.0, 10.0, 10.0),
        [("shell", 0.5, 0.5, 2.0, 0), ("fillet", 0.5, 0.5, 1.0, -1), ("shell", 0.5, 0.5, 1.0, -1)],
    ),
    # A fillet that fails, whose error then asked OCCT for each faulty
    # contour's StripeStatus: that query segfaults (fuzz, 2026-09-28).
    "stripe_status_of_failed_fillet_segfaults": (
        (10.0, 28.885298228932417, 56.22998292069901),
        [("boss", 0.6943043788311377, 0.21762029644497025, 3.410418081217063, 451),
         ("boss", 0.6943043788311377, 0.21762029644497025, 3.410418081217063, 451),
         ("fillet", 0.40227316618424863, 0.290151713351659, 0.99999, 231),
         ("fillet", 0.6231198598639267, 0.261845585306662, 0.8589519105255565, 115)],
    ),
    # A pocket reaching under a boss on the same face: its tool, then lifted
    # 1mm above the sketch plane (as a hole tool was), also cut the boss, and
    # the tool's `start` survived 1mm up inside it (fuzz, M2a Task 1). Tools
    # now start on the sketch plane; `test_pocket_under_a_boss_keeps_tool_start`.
    "pocket_under_a_boss_keeps_tool_start": (
        (10.0, 10.0, 10.0),
        [("hole", 0.5, 0.5, 1.0, 0), ("prism", 0.5, 0.5, 1.0, 0), ("pocket", 0.75, 0.5, 1.0, 0)],
    ),
    # A through pocket on a hexagon prism's slanted side, where a circle
    # prism pokes out through that side and the base box lies beyond it:
    # its tool's `start` survives as a genuine ceiling (on the sketch plane,
    # facing −n, under both). The invariant's 1e-3mm slab probe missed that
    # material: OCCT's Common of the thin circular slab with this body comes
    # back empty (fuzz profile, seed 1, M2a); the invariant now probes each
    # surviving face; `test_ceiling_on_a_slanted_side_is_under_material`.
    "ceiling_on_a_slanted_side_slab_probe_misses": (
        (10.0, 10.0, 10.0),
        [("hole", 0.5, 0.5, 1.0, 0), ("prism", 0.5, 0.5, 2.0, 990), ("pocket", 0.625, 0.515625, 3.0, 513),
         ("prism", 0.5, 0.25, 1.0, 260), ("pocket", 0.5, 0.5, 2.0, 513)],
    ),
    # A hexagon fused onto a chamfer face after a fillet: the "up" invariant read the fuse as a
    # loss (tapered 7deg: -0.137mm3; straight: -0.047mm3) (fuzz profile, M2b Task 2 fix round 1).
    # A false alarm: OCCT's default-accuracy volume is off by 1.6mm3 on this body (its fillet is
    # a BSpline); to 1e-10 the fuse adds the tool's 1.209mm3 exactly (fix round 2). It completes.
    "fuse_onto_a_filleted_chamfer_misread_as_a_loss": (
        (22.0, 10.0, 14.0),
        [("taper", 0.5, 0.5, 2.0, 99), ("chamfer", 0.5, 0.5, 2.0, 1), ("hole", 0.5, 0.5, 1.0, 0),
         ("fillet", 0.5, 0.5, 2.0, 0), ("taper", 0.5, 0.5, 0.5, 22)],
    ),
    # A through D-shape pocket from inside a shell, into its front wall: the D's flat edge lies
    # 0.03125mm above where the concave fillet between the inner front wall and the inner top
    # starts, so the cut leaves a feather of that fillet over the band between, 0 to 0.49um
    # thick, and its tool's `start` keeps the band as a genuine ceiling under it. The
    # invariant probed 1e-3mm above the face, beyond that material (fuzz profile, M2b Task 2
    # follow-up); `test_a_ceiling_under_a_sub_micron_feather_is_under_material`.
    "ceiling_under_a_sub_micron_fillet_feather": (
        (10.0, 10.0, 12.5),
        [("shell", 0.5, 0.5, 3.4375, 0), ("fillet", 0.5, 0.5, 2.0, 17), ("chamfer", 0.5, 0.5, 1.0, 0),
         ("pocket", 0.5, 0.78125, 1.5, 155)],
    ),
    # Not bugs: baselines that must complete (see test_some_regressions_complete).
    # M2b tapers (pick 20: a +5deg slot add on base.front; 51: a +5deg hexagon blind cut into its
    # end; 93: a -15deg circle through cut, widening to the back; 21: a +6deg hexagon add on the
    # slot's tilted side[+v]).
    "taper_add_cut_through_baseline": (
        (30.0, 30.0, 20.0),
        [("taper", 0.5, 0.5, 2.0, 20), ("taper", 0.3, 0.5, 1.0, 51), ("taper", 0.6, 0.4, 1.0, 93),
         ("taper", 0.5, 0.5, 1.0, 21)],
    ),
    # M2b revolves (pick 0: a full 3-point profile about u; 100: a quarter rect ring about u, touching;
    # 525: a quarter profile about v on the -u side, turning out of the face; 539: a half profile about v;
    # 610: a full 4-point profile about u), each on the base's faces and fused.
    "revolve_profiles_and_rings_baseline": (
        (30.0, 30.0, 20.0),
        [("revolve", 0.5, 0.5, 1.5, 0), ("revolve", 0.5, 0.5, 1.5, 100), ("revolve", 0.5, 0.5, 1.5, 525),
         ("revolve", 0.5, 0.5, 1.5, 539), ("revolve", 0.5, 0.5, 1.5, 610)],
    ),
    # Two like quarter revolves side by side (fuzz profile, seed 3, M2b Task 3): the second's side[+u]
    # merges with the first's on one cone, so its face reaches past its own sweep.
    "revolve_merged_with_a_twin": (
        (10.0, 10.0, 10.0), [("revolve", 0.25, 0.21875, 1.0, 126), ("revolve", 0.25, 0.25, 1.0, 126)],
    ),
    # M2b lofts (pick 0: a rect to a half rect on base.back; 7: to a rect turned 20deg; 28: to a circle;
    # 45: to a rect 0.75 as big turned 20deg; 106: 1.25 times as big turned 60deg), each from a planar
    # face outward, fused.
    "loft_rects_and_circles_baseline": (
        (30.0, 30.0, 20.0),
        [("loft", 0.5, 0.5, 1.5, 0), ("loft", 0.5, 0.5, 1.5, 7), ("loft", 0.5, 0.5, 1.5, 28),
         ("loft", 0.5, 0.5, 1.5, 45), ("loft", 0.5, 0.5, 1.5, 106)],
    ),
    # M2b splits (pick 0: base.back by a horizontal plane, then a boss fused on the top, whose coplanar
    # merge must keep the pieces; 6: the boss's back; 11: the hole's wall, curved, by a horizontal plane).
    "split_planar_and_curved_baseline": (
        (30.0, 30.0, 20.0),
        [("split", 0.5, 0.5, 1.0, 0), ("boss", 0.5, 0.5, 1.0, 0), ("split", 0.3, 0.6, 1.0, 6),
         ("hole", 0.25, 0.25, 1.0, 0), ("split", 0.5, 0.4, 1.0, 11)],
    ),
    # A split of a loft's twisted (B-spline) side: its pieces' areas summed read 8e-8 short of the
    # side's at OCCT's default accuracy; the cover invariant integrates exactly (fuzz profile, seed 1,
    # M2b Task 5).
    "split_of_a_twisted_loft_side": ((10.0, 10.0, 10.0), [("loft", 0.5, 0.5, 1.0, 8), ("split", 0.5, 0.5, 1.0, 513)]),
    # A split of a fillet face: its pieces' areas sum to 3e-9 of it apart (an oblique section of its
    # cylinder is an approximated edge); the cover invariant allows 1e-7 on curved faces (fuzz profile,
    # seed 2, M2b Task 5).
    "split_of_a_fillet_face": (
        (10.0, 10.0, 10.0),
        [("hole", 0.5, 0.5, 1.0, 0), ("hole", 0.5, 0.5, 1.0, 0), ("fillet", 0.5, 0.5, 1.0, 0),
         ("fillet", 0.5, 0.5, 1.0, 98), ("split", 0.5, 0.5, 1.0, 232)],
    ),
    "boss_hole_chamfer_baseline": (
        (20.0, 20.0, 20.0),
        [("boss", 0.5, 0.5, 1.0, 0), ("hole", 0.25, 0.25, 1.0, 0), ("chamfer", 0.5, 0.5, 1.0, 0)],
    ),
    "boss_hole_fillet_baseline": (
        (20.0, 20.0, 20.0),
        [("boss", 0.5, 0.5, 1.0, 0), ("hole", 0.25, 0.25, 1.0, 0), ("fillet", 0.5, 0.5, 1.0, 0)],
    ),
    # A shell of a cone-sided revolve (fuzz profile, seed 3): OCCT's thick solid left the line edge
    # between the cone's inner offset and the rolled face along its foot 0.31mm loose (its curve stops
    # short of its vertices), so the full revolve's fuse later snapped its side[1] disc's vertex onto
    # that loose vertex, 0.25mm off the disc's plane. The shell was refused (`ops._require_tight`); the
    # edge is now extended to its vertices (`tighten`, M2 decision 2026-10-01) and every step builds.
    "shell_leaves_a_loose_edge": (
        (10.0, 10.0, 10.0),
        [("hole", 0.75, 0.5, 1.0, 0), ("revolve", 0.5, 0.5, 3.0, 43), ("shell", 0.5, 0.5, 1.0, 0),
         ("hole", 0.5, 0.5, 1.0, 0), ("revolve", 0.75, 0.5, 1.0, 0)],
    ),
    # Two revolves and a hole, shelled 0.25mm (a hunt of revolve-then-shell programs, M2 decision
    # 2026-10-01): OCCT's thick solid leaves a line edge 0.21mm loose next to a sphere's corner blend
    # whose own edge ends 0.2mm from its vertex. That is not a range stopping short: it cannot be
    # tightened, and the shell is refused, saying so.
    "shell_loose_beyond_tightening": (
        (13.658588888060255, 26.300121375360813, 16.201704200837046),
        [("revolve", 0.6864334165083863, 0.6547806519836759, 1.4775628083711263, 77),
         ("revolve", 0.7529009947625582, 0.5869120350296734, 1.9160941707190988, 492), ("hole", 0.2, 0.2, 0.5, 0),
         ("shell", 0.2, 0.2, 0.5, 0)],
    ),
    # A fillet on a loft side's edge, then split across: the blend face's wire leaves a 1.24e-5mm gap its
    # vertex tolerance bridges. Within the build tolerance, so the cover allows for it (fuzz profile,
    # seed 7, M2b hardening review: a 1e-5mm limit had refused it). One earlier step is skipped.
    "split_of_a_fillet_blend_with_a_micron_gap": (
        (60.0, 46.22354010343772, 51.0),
        [("loft", 0.5, 0.5, 1.0, 120), ("chamfer", 0.5, 0.5, 1.0, 0), ("boss", 0.5, 0.5, 1.0, 1),
         ("fillet", 0.5, 0.5, 0.5, 0), ("split", 0.5, 0.5, 1.0, 16)],
    ),
    # Shells OCCT leaves with a mis-ranged loose edge that tightening repairs, each program completing
    # every step (review M8: a hunt of 800 programs of 1-3 holes and revolves then 2 shells,
    # random.Random("m2b-hardfix-hunt"), found 6 such shells, none refused as loose). The first
    # tightens its second shell, on a body already shelled; the others their first (the hunt's
    # second shell after it, refused for another reason, is left off).
    "shell_tightened_after_a_shell": (
        (45.28729827315105, 45.586897683312536, 23.971495699163192),
        [("hole", 0.32763004488948, 0.2981890134779851, 3.1769466333106378, 901),
         ("revolve", 0.5386259422311437, 0.5261428630226672, 3.1512638886028883, 553),
         ("shell", 0.7795728412979122, 0.7310584871636556, 3.2690493488818344, 428),
         ("shell", 0.637448525186622, 0.6902247475102568, 0.9922082961389368, 884)],
    ),
    "shell_tightened_after_two_revolves": (
        (33.15304317025564, 50.85337738771422, 21.35320865455708),
        [("revolve", 0.5491423240001685, 0.5741666227917266, 2.32879771633643, 83),
         ("revolve", 0.20479800535866538, 0.7607849315706869, 2.317102571784372, 164),
         ("shell", 0.5747874096194864, 0.5614472335051067, 1.2423937754896297, 992)],
    ),
    "shell_tightened_after_a_hole_and_a_revolve": (
        (44.83780095788555, 29.326062322028626, 33.26469443570467),
        [("hole", 0.5373557262872879, 0.40096004552316233, 0.8089085058465513, 21),
         ("revolve", 0.29197711912991653, 0.3368673812559265, 2.9802234683834063, 45),
         ("shell", 0.583273281107011, 0.437812517391689, 1.488802452976786, 977)],
    ),
    # M2b drafts (pick 0: base.back tilted about its bottom edge; then split across; then its below
    # piece drafted again about the crease, the split's own edge; a hole; base.right about its edge)
    "draft_planar_and_piece_baseline": (
        (20.0, 20.0, 20.0),
        [("draft", 0.5, 0.5, 2.0, 0), ("split", 0.5, 0.5, 1.0, 0), ("draft", 0.5, 0.5, 2.0, 37),
         ("hole", 0.25, 0.25, 1.0, 0), ("draft", 0.5, 0.5, 3.0, 4)],
    ),
    # Two bosses stacked on the top, 3e-7mm apart in z and 5e-8mm in x (each placed from the body's
    # bounds, which carry tolerance): the fuse merges their backs into one face whose wire does not
    # close exactly (its edges end 3e-7mm apart, inside the vertex tolerance). A face's area is only
    # defined to that gap times its size: split across, the pieces sum to 84.0000024 against the
    # source's 84.0000021. Not a lost sliver; the cover invariant allows the boundary's gaps (fuzz
    # profile, seed 6, M2b hardening).
    "split_of_a_face_with_tolerance_gaps": (
        (10.0, 10.0, 10.0),
        [("boss", 0.5, 0.75, 1.0, 0), ("boss", 0.25, 0.5, 1.0, 0), ("boss", 0.25, 0.5, 1.0, 0),
         ("hole", 0.5, 0.5, 1.0, 0), ("split", 0.5, 0.5, 1.0, 40)],
    ),
    # base.bottom drafted (draft1), then a revolve sketched on the drafted face: its `start` cap lies on
    # that tilted plane and the fuse merges it into the bottom, so the face carries draft1's tag and
    # revolve2.start, whose frame lies on it. draft3 then tilts base.back only. The frame is made after
    # draft1 and still lies on its face: kept, rightly. The invariant had counted draft1's tag as
    # tilting revolve2.start; only a draft after a frame was made can tilt it (fuzz profile, seed 7,
    # M2b hardening).
    # A hexagonal tapered pocket 3mm up into the bottom, a small pocket in its side, then the body
    # shelled 1.5mm open at the pocket's floor: OCCT's thick solid offset only the box's six faces
    # inward (a sealed void, z 1.5..8.5) and left the pocket's walls (z 0..3) running through that
    # void, a valid-reading solid whose two shells cross. A taper cut into the pocket's side then left
    # its tool, inside the void, as an INTERNAL shell tagged taper3.* (its `start` facing out of the
    # material). The shell is now refused (`ops._require_apart_shells`; fuzz profile, seed 4, M2b
    # hardening).
    "shell_whose_void_crosses_the_pocket": (
        (47.304397862545216, 28.056935769873608, 10.0),
        [("taper", 0.25, 0.625, 3.0, 49), ("pocket", 0.6835192861639181, 0.6879353561297628, 1.9, 193),
         ("shell", 0.5, 0.5, 3.0, 392), ("taper", 0.25, 0.625, 3.0, 49)],
    ),
    "frame_made_on_a_drafted_face_outlives_a_later_draft": (
        (10.0, 10.0, 10.0),
        [("boss", 0.5, 0.5, 1.0, 0), ("draft", 0.5, 0.5, 1.0, 1), ("revolve", 0.5, 0.5, 1.0, 77),
         ("draft", 0.5, 0.5, 1.0, 0)],
    ),
}

# Programs whose every step must succeed: if an op started failing always,
# every other program would still pass by skipping it.
COMPLETE = ["fillet_into_fillet_untagged", "concave_fillet_adds_volume", "boss_hole_fillet_baseline",
            "boss_hole_chamfer_baseline", "pocket_under_a_boss_keeps_tool_start",
            "ceiling_on_a_slanted_side_slab_probe_misses", "taper_add_cut_through_baseline",
            "fuse_onto_a_filleted_chamfer_misread_as_a_loss", "ceiling_under_a_sub_micron_fillet_feather",
            "revolve_profiles_and_rings_baseline", "revolve_merged_with_a_twin", "loft_rects_and_circles_baseline",
            "split_planar_and_curved_baseline", "split_of_a_twisted_loft_side", "draft_planar_and_piece_baseline",
            "shell_leaves_a_loose_edge", "split_of_a_face_with_tolerance_gaps", "shell_tightened_after_a_shell",
            "shell_tightened_after_two_revolves", "shell_tightened_after_a_hole_and_a_revolve",
            "frame_made_on_a_drafted_face_outlives_a_later_draft"]


@pytest.mark.parametrize("name", REGRESSIONS)
def test_fuzz_regression(name):
    run_program(REGRESSIONS[name])


@pytest.mark.parametrize("name", COMPLETE)
def test_some_regressions_complete_every_step(name):
    program = REGRESSIONS[name]
    assert run_program(program) == len(program[1])


def test_a_shell_leaving_a_mis_ranged_edge_is_tightened():
    """The shell of `shell_leaves_a_loose_edge`: OCCT's thick solid comes
    back valid but with a line edge 0.31mm loose, its curve stopping short
    of both vertices. `ops.shell` extends it to them (`tighten`): the result
    is tight by flag and by measure, keeps its tags from the op's own
    history (the cone's inner face and the rolled face along its foot), and
    is the shell its definition gives, point by point."""
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
    from OCP.collections import List_TopoDS_Shape

    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_BSplineSurface, GeomAbs_Cone

    from aicad.kernel import tighten
    from aicad.refs.tags import between

    part = box("base", 10, 10, 10)
    for i, step in enumerate([("hole", 0.75, 0.5, 1.0, 0), ("revolve", 0.5, 0.5, 3.0, 43)]):
        part, _ = apply(part, i, *step)
    opening = planar_tags(part)[0]
    openings = [k.face for k in part.table.faces_with(opening)]
    # OCCT's own result: loose by flag and by measure
    raw = BRepOffsetAPI_MakeThickSolid()
    removed = List_TopoDS_Shape()
    for face in openings:
        removed.Append(face)
    raw.MakeThickSolidByJoin(part.shape, removed, -0.5, 1e-3)
    raw.Build()
    assert max_tolerances(raw.Shape())[0] == pytest.approx(0.307, abs=1e-3)
    assert max(tighten.edge_gap(raw.Shape(), e) for e in edges_of(raw.Shape())) == pytest.approx(0.292, abs=1e-3)

    hollow, _ = apply(part, 2, "shell", 0.5, 0.5, 1.0, 0)
    assert_tight(part, hollow, "shell2")
    assert max(max_tolerances(hollow.shape)) <= 1.001e-3  # the thick solid's own 1e-3
    side = Tag("revolve1", "side", key=0)
    cone = hollow.table.faces_with(Tag("shell2", "inner", side))
    rolled = hollow.table.faces_with(Tag("shell2", "inner", between(Tag("base", "bottom"), side)))
    assert [BRepAdaptor_Surface(k.face).GetType() for k in cone] == [GeomAbs_Cone]
    assert [BRepAdaptor_Surface(k.face).GetType() for k in rolled] == [GeomAbs_BSplineSurface]
    checked, wrong = shell_wall_disagreements(part.shape, openings, 0.5, hollow.shape, n=2000)
    assert checked > 1000 and wrong == 0


def test_a_shell_loose_beyond_tightening_is_refused():
    """`shell_loose_beyond_tightening`: the shell is refused, `feature-failed`,
    saying how loose, where, and that it cannot be tightened."""
    (w, d, h), steps = REGRESSIONS["shell_loose_beyond_tightening"]
    part = box("base", w, d, h)
    for i, step in enumerate(steps[:-1]):
        part, _ = apply(part, i, *step)
    with pytest.raises(KernelOpError, match=r"shell thickness=0.25mm failed: OCCT left an edge near \(7\.58, 15\.5, "
                                            r"16\.2\) 0\.21mm loose .* and it cannot be tightened \(") as exc:
        apply(part, len(steps) - 1, *steps[-1])
    assert exc.value.code == "feature-failed"


def test_a_shell_whose_inner_wall_crosses_the_outer_is_refused():
    """`shell_whose_void_crosses_the_pocket`: OCCT's thick solid comes back
    valid, but its sealed inner shell crosses the pocket walls of the outer
    one. The shell is refused, `feature-failed`, saying where the walls
    meet."""
    (w, d, h), steps = REGRESSIONS["shell_whose_void_crosses_the_pocket"]
    part = box("base", w, d, h)
    for i, step in enumerate(steps[:2]):
        part, _ = apply(part, i, *step)
    with pytest.raises(KernelOpError, match=r"shell thickness=1.5mm failed: OCCT left the hollow's wall crossing the "
                                            r"body's own surface near \(") as exc:
        apply(part, 2, *steps[2])
    assert exc.value.code == "feature-failed"


def _dumbbell():
    """Two 10mm cubes joined by a 2mm-square neck, 2mm long, along x."""
    body = fuse(box("a", 10, 10, 10), box("neck", 2, 2, 2, at=(10, 4, 4)), "neck")
    return fuse(body, box("b", 10, 10, 10, at=(12, 0, 0)), "b")


def test_a_shell_that_seals_off_a_void_is_refused():
    """A dumbbell shelled 1.5mm open at one end: the 2mm neck is no wider
    than twice the wall, so it stays solid and the far lobe's hollow is a
    sealed void no opening reaches. OCCT returns it as a valid solid of two
    shells, apart from each other; the shell is refused, naming the void.
    A 0.5mm wall leaves the neck open, and builds."""
    from aicad.kernel.faces import solids_of
    from aicad.kernel.blend_ops import _shells

    body = _dumbbell()
    with pytest.raises(KernelOpError, match=r"shell thickness=1.5mm failed: OCCT left a sealed void near \(16\.\d+, 5, 5\) "
                                            r"that no opening reaches \(the solid has 2 shells, it had 1\)") as exc:
        shell(body, body.ref("a", "left", None), 1.5, "shell1")
    assert exc.value.code == "feature-failed"
    thin = shell(body, body.ref("a", "left", None), 0.5, "shell1")
    assert [len(_shells(s)) for s in solids_of(thin.shape)] == [1]


def test_shells_whose_distance_cannot_be_measured_are_refused(monkeypatch):
    """`_require_apart_shells` fails closed: when OCCT cannot measure how
    far two shells are apart, the shell is refused, not passed."""
    import OCP.BRepExtrema

    class Unmeasured:
        def __init__(self, a, b):
            pass

        def IsDone(self):  # noqa: N802 - OCCT's name
            return False

    body = _dumbbell()
    monkeypatch.setattr(OCP.BRepExtrema, "BRepExtrema_DistShapeShape", Unmeasured)
    with pytest.raises(KernelOpError, match=r"distance from the body's own surface cannot be measured"):
        shell(body, body.ref("a", "left", None), 1.5, "shell1")


@pytest.mark.parametrize("name", ["shell_tightened_after_a_shell", "shell_tightened_after_two_revolves",
                                  "shell_tightened_after_a_hole_and_a_revolve"])
def test_hunted_shells_are_tightened_not_refused(name, monkeypatch):
    """Each of these programs has a shell whose raw result is loose
    (an edge above `LOOSE_EDGE`) and that `_require_tight` tightens and
    keeps; `run_program` then checks it (`assert_tight`, the invariants)."""
    from aicad.kernel import blend_ops, ops, tighten

    outcomes, require_tight = [], blend_ops._require_tight

    def watched(before, after, feature, head):
        loose = bool(tighten.loose_edges(after, blend_ops.LOOSE_EDGE))
        require_tight(before, after, feature, head)
        outcomes.append((feature, loose))

    monkeypatch.setattr(blend_ops, "_require_tight", watched)
    program = REGRESSIONS[name]
    assert run_program(program) == len(program[1])
    assert any(loose for _, loose in outcomes), outcomes


@pytest.mark.parametrize("name", ["shell_leaves_a_loose_edge", "shell_tightened_after_a_shell",
                                  "shell_tightened_after_two_revolves", "shell_tightened_after_a_hole_and_a_revolve"])
def test_a_hunted_shell_does_not_depend_on_where_its_input_lives(name):
    """OCCT's thick solid keys its internal maps by the address of each
    sub-shape, so the same geometry held in other objects can come back
    different (docs/superpowers/research/2026-10-01-shell-investigation.md:
    seen only between two refusals). These shells' raw results, which the
    hunted regressions assert are loose, are the same on fresh copies of
    their input (new addresses each), so those tests do not hang on what
    ran before them."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
    from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
    from OCP.collections import List_TopoDS_Shape
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp
    from OCP.TopoDS import TopoDS

    from aicad.kernel.faces import volume

    (w, d, h), steps = REGRESSIONS[name]
    part = box("base", w, d, h)
    k = max(i for i, step in enumerate(steps) if step[0] == "shell")
    for i, step in enumerate(steps[:k]):
        part = apply(part, i, *step)[0]
    _, _, _, amount, pick = steps[k]
    tags = planar_tags(part)
    tag = tags[pick % len(tags)]
    faces = ShapeMap()
    TopExp.MapShapes_s(part.shape, TopAbs_FACE, faces)
    opened = [faces.FindIndex(key.face) for key in part.ref(tag.feature, tag.role, tag.source)]

    def raw(shape):
        mine = ShapeMap()
        TopExp.MapShapes_s(shape, TopAbs_FACE, mine)
        removed = List_TopoDS_Shape()
        for i in opened:
            removed.Append(TopoDS.Face(mine.FindKey(i)))
        op = BRepOffsetAPI_MakeThickSolid()
        op.MakeThickSolidByJoin(shape, removed, -amount / 2, 1e-3)
        result = op.Shape()
        return round(volume(result), 6), len(faces_of(result)), max(BRep_Tool.Tolerance_s(e) for e in edges_of(result))

    first = raw(part.shape)
    assert first[2] > 1e-2  # loose, as the hunted regressions need
    assert all(raw(BRepBuilderAPI_Copy(part.shape).Shape()) == first for _ in range(6))


def test_a_loose_edge_that_is_not_mis_ranged_is_refused():
    """An edge that is loose for any reason but a range stopping short (here
    a vertex moved 0.2mm off the edge's line) is not tightened: the shell is
    refused, saying how loose, where, and why it could not be tightened."""
    from OCP.BRep import BRep_Builder, BRep_Tool
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
    from OCP.collections import List_TopoDS_Shape
    from OCP.gp import gp_Vec
    from OCP.TopExp import TopExp

    from aicad.kernel import ops, tighten
    from aicad.kernel import blend_ops

    part = box("base", 10, 10, 10)
    for i, step in enumerate([("hole", 0.75, 0.5, 1.0, 0), ("revolve", 0.5, 0.5, 3.0, 43)]):
        part, _ = apply(part, i, *step)
    raw = BRepOffsetAPI_MakeThickSolid()
    removed = List_TopoDS_Shape()
    for key in part.table.faces_with(planar_tags(part)[0]):
        removed.Append(key.face)
    raw.MakeThickSolidByJoin(part.shape, removed, -0.5, 1e-3)
    raw.Build()
    shape = raw.Shape()
    (edge,) = tighten.loose_edges(shape, blend_ops.LOOSE_EDGE)
    vertex = TopExp.LastVertex_s(edge)
    moved_to = BRep_Tool.Pnt_s(vertex).Translated(gp_Vec(0, 0, 0.2))
    BRep_Builder().UpdateVertex(vertex, moved_to, BRep_Tool.Tolerance_s(vertex))
    with pytest.raises(KernelOpError, match=r"shell failed: OCCT left an edge near \(3\.52, 6\.55, 0\) 0\.307mm loose "
                                            r".*cannot be tightened \(a vertex is 0\.2mm off its curve\)") as exc:
        blend_ops._require_tight(part.shape, shape, "shell2", "shell failed")
    assert exc.value.code == "feature-failed"


def test_a_loose_edge_whose_vertex_lies_past_its_tolerance_is_not_stretched_to_it():
    """Tightening moves an edge's ends only across the gap its tolerance
    covers (review M6): with the last vertex slid 1mm further along the
    edge's own line (still on the curve, so not caught as off it), the
    edge would be stretched over geometry nobody built. Refused, saying so."""
    from OCP.BRep import BRep_Builder, BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
    from OCP.collections import List_TopoDS_Shape
    from OCP.gp import gp_Vec
    from OCP.TopExp import TopExp

    from aicad.kernel import ops, tighten
    from aicad.kernel import blend_ops

    part = box("base", 10, 10, 10)
    for i, step in enumerate([("hole", 0.75, 0.5, 1.0, 0), ("revolve", 0.5, 0.5, 3.0, 43)]):
        part, _ = apply(part, i, *step)
    raw = BRepOffsetAPI_MakeThickSolid()
    removed = List_TopoDS_Shape()
    for key in part.table.faces_with(planar_tags(part)[0]):
        removed.Append(key.face)
    raw.MakeThickSolidByJoin(part.shape, removed, -0.5, 1e-3)
    raw.Build()
    shape = raw.Shape()
    (edge,) = tighten.loose_edges(shape, blend_ops.LOOSE_EDGE)
    curve = BRepAdaptor_Curve(edge)
    d = curve.DN(curve.LastParameter(), 1)
    d.Normalize()
    vertex = TopExp.LastVertex_s(edge)
    BRep_Builder().UpdateVertex(vertex, BRep_Tool.Pnt_s(vertex).Translated(d.Multiplied(1.0)),
                                BRep_Tool.Tolerance_s(vertex))
    why = tighten.tighten_loose_edges(part.shape, shape, blend_ops.LOOSE_EDGE)
    assert why is not None and re.fullmatch(
        r"its end vertex lies 1\.\d+mm along its curve from the curve's end, more than its 0\.3\d+mm tolerance covers",
        why), why


def test_tightening_never_loosens_what_the_input_already_had(monkeypatch):
    """The tolerances updated after tightening are those of the faces
    around the repaired edge, which can share edges and vertices with the
    solid being shelled (review M7). If the update raised one of those, it
    is put back and the edge refused: the input stays as it was."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepLib import BRepLib
    from OCP.TopExp import TopExp
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
    from OCP.collections import List_TopoDS_Shape
    from OCP.ShapeFix import ShapeFix_ShapeTolerance
    from OCP.TopAbs import TopAbs_EDGE

    from aicad.kernel import ops, tighten
    from aicad.kernel import blend_ops

    part = box("base", 10, 10, 10)
    for i, step in enumerate([("hole", 0.75, 0.5, 1.0, 0), ("revolve", 0.5, 0.5, 3.0, 43)]):
        part, _ = apply(part, i, *step)
    raw = BRepOffsetAPI_MakeThickSolid()
    removed = List_TopoDS_Shape()
    for key in part.table.faces_with(planar_tags(part)[0]):
        removed.Append(key.face)
    raw.MakeThickSolidByJoin(part.shape, removed, -0.5, 1e-3)
    raw.Build()
    shape = raw.Shape()
    # this shell's faces around the loose edge are all new; to stand for an input that shares one of
    # their edges, `before` is such an edge (one not on the loose edge's vertices)
    (loose,) = tighten.loose_edges(shape, blend_ops.LOOSE_EDGE)
    ends = [TopExp.FirstVertex_s(loose), TopExp.LastVertex_s(loose)]
    around = tighten.faces_of_edges(shape).FindFromKey(loose)
    edge = next(e for f in around for e in edges_of(f)
                if not any(TopExp.FirstVertex_s(e).IsSame(v) or TopExp.LastVertex_s(e).IsSame(v) for v in ends))
    was = BRep_Tool.Tolerance_s(edge)

    class Loosening:
        SameRange_s = staticmethod(BRepLib.SameRange_s)
        SameParameter_s = staticmethod(BRepLib.SameParameter_s)

        @staticmethod
        def UpdateTolerances_s(around, flag):  # noqa: N802 - OCCT's name
            BRepLib.UpdateTolerances_s(around, flag)
            ShapeFix_ShapeTolerance().SetTolerance(around, 0.05, TopAbs_EDGE)  # every edge, the input's too

    monkeypatch.setattr(tighten, "BRepLib", Loosening)
    assert tighten.tighten_loose_edges(edge, shape, blend_ops.LOOSE_EDGE) == (
        "tightening it would loosen an edge or vertex the solid being shelled already had")
    assert BRep_Tool.Tolerance_s(edge) == was


def test_consumed_tag_reaches_fillet_and_shell_as_an_empty_set():
    base = box("base", 10, 10, 10)
    hollow = shell(base, base.ref("base", "top"), 1, "s0")
    assert [str(t) for t in consumed_tags(hollow)] == ["base.top"]
    for op, problem in [("fillet", "needs at least one edge"), ("chamfer", "needs at least one edge"),
                        ("shell", "needs at least one opening")]:
        with pytest.raises(KernelOpError, match=problem) as exc:
            apply(hollow, 1, op, 0.5, 0.5, 1.0, -1)
        assert exc.value.code == "feature-failed"


@given(programs())
def test_random_op_sequences_keep_invariants(program):
    """Each program runs in a worker process: a native crash in a known
    OCCT crash class (fillet, shell, draft) is logged to `fuzz_crashes.jsonl` and
    passes; any other fails (`fuzz_isolation`)."""
    if os.environ.get("AICAD_FUZZ_TRACE"):  # with AICAD_FUZZ_ISOLATE=0 a segfault can't be shrunk: log each program
        print("PROGRAM", repr(program), file=sys.stderr, flush=True)
    fuzz_isolation.run(run_program, program)


def test_pocket_under_a_boss_keeps_tool_start():
    """The pocket's sketch reaches under a boss standing on the same face.
    The cut removes exactly the pocket below the sketch plane, so the boss
    keeps all its material (the old 1mm lift took a slab of it). The only
    `start` face left is the covered part of the opening: on the sketch
    plane, facing −n, under the boss. A pocket with nothing over its
    opening keeps no `start` at all."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common

    from aicad.kernel.faces import volume

    (w, d, h), steps = REGRESSIONS["pocket_under_a_boss_keeps_tool_start"]
    part = box("base", w, d, h)
    for i, step in enumerate(steps[:2]):
        part, _ = apply(part, i, *step)
    sf, depth = sweep_of(part, "pocket", 0.75, 0.5, 1.0, 0)
    assert material_over_opening(part, sf)
    after, _ = apply(part, 2, *steps[2])
    below = extrude("below", sf.moved(_shift(sf.frame.n, -depth)), depth)  # the pocket's own volume
    removed = volume(BRepAlgoAPI_Common(part.shape, below.shape).Shape())
    assert volume(part.shape) - volume(after.shape) == pytest.approx(removed, rel=1e-9)
    [start] = after.ref("pocket2", "start")
    assert plane_normal(start.face) == pytest.approx(tuple(-c for c in sf.frame.n), abs=1e-9)  # a ceiling
    assert centroid(start.face)[1] == pytest.approx(sf.frame.origin[1])  # on the sketch plane, not 1mm up
    base = box("base", w, d, h)
    clear = sweep_of(base, "pocket", 0.75, 0.5, 1.0, 0)[0]
    assert not material_over_opening(base, clear)
    assert not extrude_cut(base, clear, 1.0, "p").table.is_known(Tag("p", "start"))


def test_ceiling_on_a_slanted_side_is_under_material():
    """A through circle pocket on a hexagon prism's slanted side, where a
    circle prism pokes out through that side and the base box lies beyond
    it. The pocket's tool `start` survives only as the ceiling: on the
    sketch plane, facing −n, with the old body's material just above it.
    OCCT's Common of this body with the 1e-3mm circular slab over the
    opening comes back empty, so the probe must not rely on that boolean:
    `material_over` judges each face by points just above it."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common

    from aicad.kernel.faces import volume
    from tests.kernel.invariants import material_over

    (w, d, h), steps = REGRESSIONS["ceiling_on_a_slanted_side_slab_probe_misses"]
    part = box("base", w, d, h)
    for i, step in enumerate(steps[:4]):
        part, _ = apply(part, i, *step)
    sf, depth = sweep_of(part, *steps[4])
    assert depth is None  # through
    slab = extrude("probe", sf, 1e-3)
    assert volume(BRepAlgoAPI_Common(part.shape, slab.shape).Shape()) == 0  # the OCCT miss this guards against
    after, _ = apply(part, 4, *steps[4])
    [start] = after.ref("pocket4", "start")
    n = sf.frame.n
    assert plane_normal(start.face) == pytest.approx(tuple(-c for c in n), abs=1e-9)  # a ceiling
    offset = sum((c - o) * k for c, o, k in zip(centroid(start.face), sf.frame.origin, n))
    assert offset == pytest.approx(0, abs=1e-9)  # on the sketch plane
    assert material_over(part, start.face, n)  # the old body stands over it
    assert material_over(after, start.face, n)  # and still does
    assert not material_over(after, start.face, tuple(-c for c in n))  # the pocket is below it
    top = box("t", 10, 10, 10)
    [face] = top.ref("t", "top")
    assert not material_over(top, face.face, (0.0, 0.0, 1.0))  # air above a box's top
    assert material_over(top, face.face, (0.0, 0.0, -1.0))  # material below it


def _shift(direction, distance):
    from OCP.gp import gp_Trsf, gp_Vec

    trsf = gp_Trsf()
    trsf.SetTranslation(gp_Vec(*(distance * c for c in direction)))
    return trsf


@functools.cache
def _filleted_chamfer():
    """The regression's body before its last step, and that step's tool
    (built once: about 3s)."""
    (w, d, h), steps = REGRESSIONS["fuse_onto_a_filleted_chamfer_misread_as_a_loss"]
    part = box("base", w, d, h)
    for i, step in enumerate(steps[:-1]):
        part, _ = apply(part, i, *step)
    sf, depth, taper, _ = taper_of(part, *steps[-1][1:])
    return part, extrude(f"s{len(steps) - 1}", sf, depth, taper=taper), steps


def test_a_fuse_onto_a_filleted_chamfer_adds_its_tool():
    """Fix round 1 refused this fuse as losing material; measured to 1e-10
    it adds the tool (which does not overlap the body) exactly."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common

    part, tool, steps = _filleted_chamfer()
    assert exact_volume(BRepAlgoAPI_Common(part.shape, tool.shape).Shape()) == 0
    after, _ = apply(part, len(steps) - 1, *steps[-1])
    gain = exact_volume(after.shape) - exact_volume(part.shape)
    assert gain == pytest.approx(exact_volume(tool.shape), abs=1e-5)  # 1.209mm3


def test_a_tool_inside_a_freeform_body_has_no_effect_whatever_the_default_volume_says():
    """A 0.5mm cube wholly inside the filleted chamfer's body: the
    default-accuracy volume reads the fuse as a 0.007mm3 gain; measured to
    1e-10 it is 2e-7mm3, noise, so it had no effect."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common

    part, _, _ = _filleted_chamfer()
    inner = box("inner", 0.5, 0.5, 0.5, at=(12, 5, 10))
    assert exact_volume(BRepAlgoAPI_Common(part.shape, inner.shape).Shape()) == pytest.approx(0.125, abs=1e-9)
    with pytest.raises(KernelOpError) as exc:
        fuse(part, inner, "inner")
    assert exc.value.code == "no-effect"


def test_a_ceiling_under_a_sub_micron_feather_is_under_material():
    """The pocket's surviving `start` is the band 3.13..6.87 x 9.78125..9.8125
    on the inner front wall's plane (y = 1.71875), facing -y, under the
    concave fillet (axis x through y = 2.71875, z = 9.78125, r = 1) that is
    tangent to that wall at z = 9.78125: over the band the fillet's material
    stands 1 - sqrt(1 - (z - 9.78125)^2) thick, 0.49um at most. Points just
    above the band are inside the body as far as that formula says, and
    `material_over` finds them."""
    import math

    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.gp import gp_Pnt
    from OCP.TopAbs import TopAbs_IN, TopAbs_OUT

    from tests.kernel.invariants import material_over

    (w, d, h), steps = REGRESSIONS["ceiling_under_a_sub_micron_fillet_feather"]
    part = box("base", w, d, h)
    for i, step in enumerate(steps[:-1]):
        part, _ = apply(part, i, *step)
    sf, _ = sweep_of(part, *steps[-1])
    after, _ = apply(part, len(steps) - 1, *steps[-1])
    (key,) = after.table.faces_with(Tag(f"pocket{len(steps) - 1}", "start"))
    x0, y0, z0, x1, y1, z1 = bounds(key.face)
    assert (y0 + y1) / 2 == pytest.approx(1.71875, abs=1e-6)
    assert (z0, z1) == (pytest.approx(9.78125, abs=1e-6), pytest.approx(9.8125, abs=1e-6))
    for z in (9.79, 9.8, 9.81):
        thick = 1 - math.sqrt(1 - (z - 9.78125) ** 2)
        inside = BRepClass3d_SolidClassifier(part.shape, gp_Pnt(5, 1.71875 + thick / 2, z), 1e-9).State()
        beyond = BRepClass3d_SolidClassifier(part.shape, gp_Pnt(5, 1.71875 + 2 * thick, z), 1e-9).State()
        assert (inside, beyond) == (TopAbs_IN, TopAbs_OUT)
    assert material_over(part, key.face, sf.frame.n)


# --- the cover invariant's slack (review of the M2b hardening, I1) ------------------------------------


def _square_short_of_its_vertex(short: float):
    """A 10mm square face in z=0 whose first edge's line stops `short` mm
    before the vertex it ends on (its vertices' tolerance bridges the gap),
    as OCCT's loose shells leave them."""
    from OCP.BRep import BRep_Builder
    from OCP.Geom import Geom_Line, Geom_Plane
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    from OCP.TopAbs import TopAbs_FORWARD, TopAbs_REVERSED
    from OCP.TopoDS import TopoDS_Edge, TopoDS_Face, TopoDS_Vertex, TopoDS_Wire

    builder, tol = BRep_Builder(), max(2 * short, 1e-7)
    corners = [(0, 0), (10, 0), (10, 10), (0, 10)]
    vertices = []
    for x, y in corners:
        v = TopoDS_Vertex()
        builder.MakeVertex(v, gp_Pnt(x, y, 0), tol)
        vertices.append(v)
    wire = TopoDS_Wire()
    builder.MakeWire(wire)
    for i, (x, y) in enumerate(corners):
        nx, ny = corners[(i + 1) % 4]
        edge = TopoDS_Edge()
        builder.MakeEdge(edge, Geom_Line(gp_Pnt(x, y, 0), gp_Dir(nx - x, ny - y, 0)), tol)
        builder.Add(edge, vertices[i].Oriented(TopAbs_FORWARD))
        builder.Add(edge, vertices[(i + 1) % 4].Oriented(TopAbs_REVERSED))
        builder.Range(edge, 0.0, 10.0 - (short if i == 0 else 0.0))
        builder.Add(wire, edge)
    face = TopoDS_Face()
    builder.MakeFace(face, Geom_Plane(gp_Pln(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))), tol)
    builder.Add(face, wire)
    return face


def _split_record(face, source):
    from types import SimpleNamespace

    from aicad.kernel.faces import FaceKey

    return SimpleNamespace(table=SimpleNamespace(faces={FaceKey(face): frozenset({source})}))


def test_the_cover_slack_counts_only_gaps_within_modelling_tolerance():
    """A face whose wire leaves a 0.369mm gap (the raw loose shell's) once
    read as 2.6mm2 (0.369 x 14.14/2) of slack here, enough to hide a lost sliver of 1.8mm2:
    now it fails outright, naming the gap. A gap within modelling
    tolerance (seed 6's 3e-7mm) still allows for its measurement noise.
    The limit is the build tolerance, `ops.SHELL_TOL`."""
    from aicad.kernel.blend_ops import SHELL_TOL
    from tests.kernel.invariants import GAP_SLACK_LIMIT, wire_gaps

    source = Tag("base", "top")
    whole = _square_short_of_its_vertex(0.0)
    loose = _square_short_of_its_vertex(0.369)
    assert GAP_SLACK_LIMIT == SHELL_TOL
    assert max(wire_gaps(loose)) == pytest.approx(0.369)
    piece = _split_record(loose, Tag("split1", "below", source))
    with pytest.raises(AssertionError, match=r"an edge ending 0\.369mm from the next, beyond the 0\.001mm"):
        assert_pieces_cover_source(_split_record(whole, source), piece, "split1")

    fine = _square_short_of_its_vertex(3e-7)  # its area reads 1.5e-6mm2 under the whole's: measurement
    assert 0 < max(wire_gaps(fine)) <= GAP_SLACK_LIMIT
    assert_pieces_cover_source(_split_record(whole, source), _split_record(fine, Tag("split1", "below", source)),
                               "split1")
