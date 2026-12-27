"""The resin kit's feature, `resin.PryNotch`: a notch in the edge a part prints on, for a flat screwdriver to get under it.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.features import refs_of_face
from aicad.core.graph import Feature, ModelError, Ref
from aicad.core.units import Quantity, mm, positive, to_mm, value_text
from aicad.kits.resin.resin_settings import notch_size


class PryNotch(Feature):
    """A notch cut into the edge between `plate`, the face that lies on the build plate, and `side`, a flat side of the
    part: twist a large flat screwdriver in it, and slide a scraper in where the part lifts.

    - They sit by the ends of `side`, near its corners, where a twist lifts most: `count` of them spread from one end to the
      other; by default two, or one in the middle where the side is too short for two. `shift` moves them along the edge
      (positive along `plate`'s normal crossed with `side`'s).
    - `size=(wide, deep, high)`; by default `[sla] pry_gap`, what the first layers' swelling takes off its sides and back, and what
      its roof fills in by (`[sla] roof_fill`), more under a taller part.

    Faces: `roof`, `back` and `end` (its two ends)."""
    REFERENCE = ("resin printing (process = \"sla\"): a notch in the edge a part prints on, for a flat screwdriver to get under it "
                 "(lint sla-way-under): resin.PryNotch(self.block.bottom, self.block.front); plate the face on the build "
                 "plate, side a flat side of the part; one by each end of the side (one alone where it is too short for two), or count= of them, shift= moves them along it; size=(wide, "
                 "deep, high), by default from [sla] pry_gap and roof_fill, higher under a taller part; cut it before a Chamfer of the plate's edges, which then "
                 "bevels its mouth too")

    applied_by = "aicad.kits.resin.kernel.notch_cut:apply"
    ROLES = ("roof", "back", "end")
    DERIVED_ROLES = frozenset(ROLES)  # no nominal frame (`aicad.kernel.feature_apply`)

    def __init__(self, plate: Ref, side: Ref, *, count: int | None = None, shift: Quantity = 0 * mm, size: tuple | None = None):
        super().__init__()
        src = self._source
        self.plate, self.side = plate, side
        refs_of_face(self, plate)
        refs_of_face(self, side)
        if count is not None and (not isinstance(count, int) or isinstance(count, bool) or count < 1):
            raise ModelError(f"PryNotch count= is how many notches, 1 or more, got {value_text(count)}", code="bad-feature-args",
                             source=src)
        self.notches = count
        self.shift = to_mm(shift, "PryNotch shift", src)
        if size is None:
            from aicad.profile import active_profile  # read while the part records: its cache key holds it

            sla = active_profile().settings("sla")
            self.size, self.fill = notch_size(sla), sla.roof_fill.value
        elif isinstance(size, (tuple, list)) and len(size) == 3:
            self.size, self.fill = tuple(positive(s, "PryNotch size", src) for s in size), 0.0
        else:
            raise ModelError(f"PryNotch size= takes (wide, deep, high), got {value_text(size)}", code="bad-feature-args",
                             source=src)

    def inputs(self) -> list[Ref]:
        return [*refs_of_face(self, self.plate), *refs_of_face(self, self.side)]


__all__ = ["PryNotch"]
