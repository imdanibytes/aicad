"""Generic invariants that must hold after any tagged op, for any inputs."""
import pytest

from aicad.kernel.faces import centroid, is_planar, plane_normal, solids_of, volume


def assert_single_solid(part):
    count = len(solids_of(part.shape))
    assert count == 1, f"body has {count} solids, expected exactly 1"


def assert_all_faces_tagged(part):
    for key, tags in part.table.faces.items():
        assert tags, f"face at {centroid(key.face)} has no tags"


def _planes(part, tag):
    """(normal, offset) of every planar face carrying `tag`."""
    planes = []
    for key in part.table.faces_with(tag):
        if is_planar(key.face):
            n = plane_normal(key.face)
            planes.append((n, sum(a * b for a, b in zip(n, centroid(key.face)))))
    return planes


def _same_plane(p, q, tol=1e-6):
    (n1, d1), (n2, d2) = p, q
    return all(abs(a - b) <= tol for a, b in zip(n1, n2)) and abs(d1 - d2) <= tol * max(1.0, abs(d1))


def assert_planes_preserved(before, after):
    """No surviving tag may jump to a different plane: a tagged planar face
    can shrink or split, but its plane (normal + offset) is fixed."""
    for tag in before.table.all_tags() & after.table.all_tags():
        old, new = _planes(before, tag), _planes(after, tag)
        if old:
            for plane in new:
                assert any(_same_plane(plane, o) for o in old), f"{tag} moved from {old} to {plane}"


def assert_nominal_frames_preserved(before, after):
    """Every surviving tag keeps exactly the nominal frame it had: ops never
    recompute or drop a primitive face's anchor frame (spec §5.2)."""
    for tag in before.frames.keys() & after.table.all_tags():
        assert after.frames.get(tag) == before.frames[tag], f"{tag} nominal frame changed"


def assert_volume(before, after, direction):
    """`direction` is "down", "up", or "changed" (either way, e.g. a fillet
    that rounds both convex and concave edges)."""
    change = volume(after.shape) - volume(before.shape)
    expected = {"down": change < 0, "up": change > 0, "changed": change != 0}[direction]
    assert expected, f"volume change {change}, expected {direction}"


def assert_frames_on_faces(part, tol=1e-6):
    """Every surviving nominal frame lies in its face's plane: each face still
    carrying the tag is planar, its outward normal is `frame.n`, and its
    centroid is on the frame's plane (`(centroid - origin) . n == 0`)."""
    for tag, frame in part.frames.items():
        for key in part.table.faces_with(tag):
            assert is_planar(key.face), f"{tag} has a nominal frame but a curved face"
            normal = plane_normal(key.face)
            assert all(abs(a - b) <= tol for a, b in zip(normal, frame.n)), f"{tag}: face normal {normal} != {frame.n}"
            offset = sum((c - o) * n for c, o, n in zip(centroid(key.face), frame.origin, frame.n))
            assert abs(offset) <= tol * max(1.0, *map(abs, frame.origin)), f"{tag}: face is {offset} off its frame plane"
