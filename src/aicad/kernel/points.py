"""Resolving part-frame points (L1 spec §3): an `xyz` (`aicad.core.xyz.PartPoint`) on the frame of the face it is
used on, as the timeline reaches it, in the part's own coordinates: `(u, v) = ((P - o)·u, (P - o)·v)`. Every
resolution is recorded under its feature in `resolved_points` while a part is evaluated (`LocalBody.points`), so
`aicad inspect` shows it, cache hit or not."""

from aicad.core.xyz import PartPoint, PointError
from aicad.errors import ADDRESSING
from aicad.core.vec import dot as _dot
from aicad.run_context import resolved_points

POINT_TOL = 0.01  # mm (L1 spec §3): a given point this far off the face's plane is still on it
_ALONG = 1e-9  # a face's normal lies along an axis when its component is within this of ±1


def _direction(v) -> str:
    """`+z` for an axis, else `(0.5, 0.866, 0)`."""
    for i, axis in enumerate("xyz"):
        if abs(abs(v[i]) - 1) <= _ALONG:
            return f"{'+' if v[i] > 0 else '-'}{axis}"
    return "(" + ", ".join(f"{round(c, 3) + 0.0:g}" for c in v) + ")"


def uv_of(point: PartPoint, frame, face: str, path: str | None = None, owner=None,
          on_plane: bool = True) -> tuple[float, float]:
    """`point`'s (u, v) on `frame` (the face `face`'s, in the part's own coordinates), projected along its normal.
    `bad-point` when a coordinate left out lies in the plane, or the point lies more than `POINT_TOL` off it (not
    asked with `on_plane` False: a frame moved along its normal since the point was read)."""
    full = []
    for i, (c, axis) in enumerate(zip(point.coords, "xyz")):
        if c is None:
            if abs(abs(frame.n[i]) - 1) > _ALONG:
                raise PointError(
                    f"{point} on {face}: {axis} lies in the face's plane, so give it (the face's n is "
                    f"{_direction(frame.n)}, u {_direction(frame.u)}, v {_direction(frame.v)} in the part's axes; "
                    "only the coordinate along n may be left out)" + ADDRESSING, path=path, source=point.source)
            c = frame.origin[i]
        full.append(c)
    d = [p - o for p, o in zip(full, frame.origin)]
    off = _dot(d, frame.n)
    if on_plane and abs(off) > POINT_TOL + 1e-9:
        raise PointError(
            f"{point} is {round(abs(off), 4) + 0.0:g}mm off {face}'s plane along its normal ({_direction(frame.n)}); "
            "move it onto the plane, or leave out the coordinate along the normal" + ADDRESSING, path=path,
            source=point.source)
    uv = (_dot(d, frame.u), _dot(d, frame.v))
    sink = resolved_points.get()
    if sink is not None and owner is not None:
        sink.setdefault(owner, {})[point] = uv
    return uv


def hole_offsets(holes, frame, on_plane: bool = False) -> list[tuple[float, float]]:
    """Each of `holes.at` as (u, v) on `frame` (the face it was drilled on): an `xyz` resolved, a (u, v) as given.
    The cut asks once, `on_plane`, that each `xyz` lies on the plane it was given on; the frame may since have moved
    down its normal to the material (`holes.datum_start`), which changes no (u, v)."""
    return [uv_of(item, frame, str(holes.target), holes.path, holes, on_plane) if isinstance(item, PartPoint) else item
            for item in holes.at]
