"""A moulding's rib (mould tooling, 2026-10-28): `mould.Rib`, an `Extrude` of a `Sketch.stroke` that the moulding lints
(`mould-rib`, `aicad.kits.mould.kernel.mould_lints`) read against the wall it stands on. It is built as the Extrude it
is (`aicad.kernel.feature_apply`), so the kit declares no feature hook for it.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.features import Extrude
from aicad.core.graph import ModelError, Ref
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, deg, mm
from aicad.errors import caller_source


class Rib(Extrude):
    """A rib (a moulding's stiffener): an `Extrude` of a `Sketch.stroke`, an open polyline drawn `thickness` wide,
    `depth` long along its frame's n or `until=` the faces it meets (a wall's inside, `until="next"`), `offset` as
    an Extrude's. Its `taper` drafts its sides: positive narrows it toward `end` (a rib's top), as a mould wants.
    An add only. `thickness` (mm) is the stroke's width, the rib's thickness at its root, which the moulding lints
    read against the wall it stands on. Faces as an Extrude's: `start`, `end`, `side[key]` (`right0`, `left0`,
    `cap0`, `cap1`: `Sketch.stroke`)."""
    REFERENCE = ("a moulding's stiffener: an Extrude (an add) of a Sketch.stroke, an open polyline drawn its "
                 "thickness wide, to depth or until= the faces it meets (until=\"next\": the wall above it); taper "
                 "> 0 drafts its sides narrower toward end; thickness is the stroke's width, which the moulding "
                 "lints read against the wall it stands on: mould.Rib(Sketch.stroke([(0*mm, 0*mm), (40*mm, 0*mm)], "
                 "1.5*mm).on(floor), until=wall, taper=1*deg)")

    def __init__(self, sketch: Sketch, depth: Quantity | None = None, taper: Quantity = 0 * deg, *,
                 until: Ref | str | None = None, offset: Quantity = 0 * mm):
        source = caller_source()
        if not isinstance(sketch, Sketch) or sketch.kind != "stroke":
            what = sketch.kind if isinstance(sketch, Sketch) else type(sketch).__name__
            raise ModelError(f"Rib needs a Sketch.stroke (an open polyline drawn its thickness wide), like "
                             f"Rib(Sketch.stroke([(0*mm, 0*mm), (40*mm, 0*mm)], 1.5*mm).on(floor), until=wall), got "
                             f"a {what}", code="bad-feature-args", source=source)
        super().__init__(sketch, depth, taper, until=until, offset=offset)
        self.thickness = float(sketch.dims["width"])
