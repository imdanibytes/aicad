"""Frames a part names as it makes them (aicad's datums are assigned before use: `unassigned-feature`)."""
from aicad import Datum, mm


def frame(part, name: str, x: float, y: float, z: float, normal):
    """A frame at (x, y, z) mm in `part`'s axes, its n `normal`, assigned to `part.<name>`."""
    f = Datum.frame(at=(x * mm, y * mm, z * mm), normal=normal)
    setattr(part, name, f)
    return f


def frames(part, name: str, points, normal) -> list:
    """Frames at each (x, y, z) of `points`, assigned to `part.<name>_1`, `part.<name>_2` ..."""
    return [frame(part, f"{name}_{i + 1}", x, y, z, normal) for i, (x, y, z) in enumerate(points)]


def auto(part, x: float, y: float, z: float, normal):
    """A frame as `frame`, assigned to the part's next free `frame_<k>` (a hole's or a sketch's plane, used once)."""
    k = 1
    while f"frame_{k}" in part.__dict__:
        k += 1
    return frame(part, f"frame_{k}", x, y, z, normal)


def axial(part, axis: str, x: float, y: float, z: float):
    """An axial datum (a turned groove's axis) along `axis` through (x, y, z) mm, assigned to the part's next free
    `axis_<k>`."""
    k = 1
    while f"axis_{k}" in part.__dict__:
        k += 1
    d = Datum.axial(axis, at=(x * mm, y * mm, z * mm))
    setattr(part, f"axis_{k}", d)
    return d


_BASIS = {  # aicad's face-frame rule: v is +z projected onto the plane (+y when n is along z), u = v x n
    "+x": ((0, 1, 0), (0, 0, 1)), "-x": ((0, -1, 0), (0, 0, 1)),
    "+y": ((-1, 0, 0), (0, 0, 1)), "-y": ((1, 0, 0), (0, 0, 1)),
    "+z": ((1, 0, 0), (0, 1, 0)), "-z": ((-1, 0, 0), (0, 1, 0)),
}


def offsets(normal: str, origin, points) -> list:
    """Each (x, y, z) of `points` as (u, v) offsets (lengths) in a frame at `origin` whose n is `normal`, for
    `Holes(..., at=offsets(...)).through(frame)`."""
    u, v = _BASIS[normal]
    out = []
    for p in points:
        d = [a - b for a, b in zip(p, origin)]
        out.append((sum(a * b for a, b in zip(d, u)) * mm, sum(a * b for a, b in zip(d, v)) * mm))
    return out


def pattern(part, name: str, origin, normal: str, points):
    """`(frame, offsets)`: one frame at `origin` (assigned to `part.<name>`) and `points` as offsets in it."""
    return frame(part, name, *origin, normal), offsets(normal, origin, points)
