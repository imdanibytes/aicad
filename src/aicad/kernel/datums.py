"""Datum frames (spec §3.3, §5.2): what `aicad.core.datums` recorded, as
frames in the part's own coordinates. A datum is evaluated in timeline
order with the features, through `frame_of`, which resolves an origin, an
earlier datum or a face ref as the body is at that point; the result is
frozen, so a later feature never moves it."""
from collections.abc import Callable

from aicad.core.datums import Datum, DatumPattern, FrameRef
from aicad.errors import AicadError
from aicad.kernel.frames import WORLD, Frame, frame_from_normal


def datum_keys(datum: Datum) -> list[int | None]:
    """The index of each frame `datum_frames` returns: `[None]` for a single
    datum, `0 ... n-1` for a pattern."""
    return datum.indices() if isinstance(datum, DatumPattern) else [None]


def datum_frames(datum: Datum, frame_of: Callable[[FrameRef], Frame]) -> list[Frame]:
    """`datum`'s frames, one per `datum_keys(datum)`, in its part's own
    coordinates. `frame_of` resolves the frame references it is built from."""
    kind = datum.kind
    if kind == "origin":
        return [WORLD]
    if kind == "offset":
        return [frame_of(datum.plane).moved_along(datum.h)]
    if kind == "offsets":
        base = frame_of(datum.plane)
        return [base.moved_along(h) for h in datum.hs]
    if kind == "frame":
        base = frame_of(datum.ref if datum.ref is not None else datum.owner.origin)
        return [frame_from_normal(base.point(*datum.at), datum.normal, datum.turn, datum.up)]
    raise AicadError(f"unknown datum kind {kind!r}", path=datum.path)  # pragma: no cover - Datum() refuses it
