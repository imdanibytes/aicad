"""The pottery kit's feature: `FootRing`, the ring a pot stands on, added under a planar face (its base) and applied by
`tests.kits_toy.pottery.kernel.apply_foot`. Pure Python: never imports OCP or
`aicad.kernel`."""
from aicad.core.graph import Feature, ModelError, Ref
from aicad.core.units import Quantity, positive


class FootRing(Feature):
    """A foot ring: an annulus `diameter` across its outside, `width` wide, standing `height` out of the planar face
    `face` (a pot's base) at its centre. Faces: `ring` (all of them: derived, no nominal frame)."""
    REFERENCE = "the ring a pot stands on, under its base: pottery.FootRing(self.pot.bottom, 60*mm, 6*mm, 4*mm)"

    ROLES = ("ring",)
    applied_by = "tests.kits_toy.pottery.kernel:apply_foot"
    DERIVED_ROLES = frozenset(ROLES)

    def __init__(self, face: Ref, diameter: Quantity, width: Quantity, height: Quantity):
        super().__init__()
        src = self._source
        if not isinstance(face, Ref):
            raise ModelError(f"FootRing stands on a face of the part (self.pot.bottom), got {face!r}",
                             code="bad-feature-args", source=src)
        self.face = face
        self.diameter = positive(diameter, "FootRing diameter", src)
        self.width = positive(width, "FootRing width", src)
        self.height = positive(height, "FootRing height", src)
        if 2 * self.width >= self.diameter:
            raise ModelError(f"FootRing width {self.width:g}mm leaves no ring inside {self.diameter:g}mm",
                             code="bad-feature-args", source=src)

    def inputs(self) -> list[Ref]:
        return self.face.refs()
