"""Sheet-metal features (the PC case): `Flange` bends a leg off an edge of a sheet, `Louvres` press louvres into
one of its faces. A sheet is an ordinary body: a base `Extrude` (or `Box`) as thick as the sheet, with flanges fused
on and holes and cuts made through it as anywhere else. The kernel builds them (`aicad.kernel.sheet`); the flat
pattern is unfolded from the body (`aicad.kernel.unfold`). Constructors only record intent and check units.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.features import _face_refs, _hole_offset
from aicad.core.graph import Feature, ModelError, Ref, SideRef
from aicad.core.units import Quantity, deg, mm, positive, require, to_mm, value_text
from aicad.errors import UnknownRoleError, caller_source

ENDS = ("-u", "+u")  # a flange's two ends along its edge (its `side` keys, `ends=` in this order)
OPENINGS = ("+u", "-u", "+v", "-v")  # the way a louvre's open edge faces, in its face's frame


def _length(value, what: str, src, *, zero: bool = False) -> float:
    """`value` in mm: more than 0 (0 too with `zero`)."""
    got = to_mm(value, what, src)
    if not got > 0 and not (zero and got == 0):
        raise ModelError(f"{what} must be {'0mm or more' if zero else 'more than 0mm'}, got {value_text(value)}",
                         code="bad-feature-args", source=src)
    return got


class Flange(Feature):
    """A flange bent off an edge of a sheet (spec 2026-10-27 §1): a bend of inside radius `radius` and a straight leg
    past it, `angle` from the sheet's plane, toward the side of the sheet `toward` names.

    `edge` is a planar edge face of the sheet, a strip the sheet's thickness wide (a base `Extrude`'s
    `side["+u"]`, a `Box`'s `right`, another flange's `end`: so flanges chain into a return flange or a hem);
    `toward` is the face of the sheet next to it on the side the flange bends to (`self.base.top`). The bend grows
    out of the edge: the sheet the edge belongs to keeps its size, and the bend and the leg are new material.

    - `length`: the straight leg past the bend. Or `height` (for an angle up to 90deg): the flange's outside
      height, from the far face of the sheet it bends from to the leg's farthest point, the size a drawing gives
      (`t + r·(1 - cos(angle)) + length·sin(angle)`).
    - `angle`: from more than 0 to 180deg (a hem is 180deg with a small radius); 90deg by default.
    - `radius`: the bend's inside radius; by default `[sheet] radius`, else the sheet's thickness.
    - `ends=(a, b)`: the flange inset `a` from the edge's `-u` end and `b` from its `+u` end, u running along the
      edge in the edge face's own frame (its u, or its v when the edge runs along v).
    - `relief=w`: a bend relief `w` wide and `radius + thickness` deep cut into the sheet at each inset end (the
      `sheet-bend-relief` lint warns of an inset end without one).

    Faces: `inner` and `outer` (the leg's faces, `inner` on the bend's inside), `end` (the leg's far edge), `bend`
    (the bend's two curved faces) and `side` (each end's faces, `side["-u"]`, `side["+u"]`). `inner`, `outer`,
    `end` and the sides have nominal frames. A flange that runs into the body anywhere but at its edge is refused,
    naming where."""

    ROLES = ("inner", "outer", "end", "bend", "side")

    def __init__(self, edge: Ref, length: Quantity | None = None, *, toward: Ref, height: Quantity | None = None,
                 angle: Quantity = 90 * deg, radius: Quantity | None = None,
                 ends: tuple = (0 * mm, 0 * mm), relief: Quantity | None = None):
        super().__init__()
        src = self._source
        self.edge = edge
        self.toward = toward
        _face_refs(self, edge)
        _face_refs(self, toward)
        bend = float(require(angle, "angle", "Flange angle", src).value)
        if not 0 < bend <= 180:
            raise ModelError(f"Flange angle must be more than 0deg and at most 180deg, got {bend:g}deg",
                             code="bad-feature-args", source=src)
        if (length is None) == (height is None):
            raise ModelError("Flange needs one of length= (the straight leg past the bend) or height= (the flange's "
                             "outside height)", code="bad-feature-args", source=src)
        if height is not None and bend > 90:
            raise ModelError(f"Flange height= is the outside height of a flange bent up to 90deg; at {bend:g}deg give "
                             "length=, the straight leg past the bend", code="bad-feature-args", source=src)
        self.angle = bend  # degrees
        self.length = None if length is None else positive(length, "Flange length", src)
        self.height = None if height is None else positive(height, "Flange height", src)
        if radius is None:
            from aicad.profile import active_profile  # read while the part records: its cache key holds it

            given = active_profile().sheet_radius
            self.radius = None if given is None else float(given.value)
        else:
            self.radius = positive(radius, "Flange radius", src)
        if not isinstance(ends, (tuple, list)) or len(ends) != 2:
            raise ModelError(f"Flange ends= takes two insets, (a, b): from the edge's -u end and its +u end, got "
                             f"{value_text(ends)}", code="bad-feature-args", source=src)
        self.ends = tuple(_length(e, "Flange ends", src, zero=True) for e in ends)
        self.relief = None if relief is None else positive(relief, "Flange relief", src)

    def __getattr__(self, name: str):
        if name == "side":
            return SideRef(self, "side")
        return super().__getattr__(name)

    def _side(self, key, index: int | None) -> Ref:
        if key not in ENDS:
            raise UnknownRoleError(f"{self.path}.side has no key {value_text(key)} (keys: {', '.join(ENDS)})",
                                   source=caller_source())
        return Ref(self, "side", key=key, index=index)

    def role_names(self) -> list[str]:
        return ["inner", "outer", "end", "bend", *(f"side[{k}]" for k in ENDS)]

    def inputs(self) -> list[Ref]:
        return [*_face_refs(self, self.edge), *_face_refs(self, self.toward)]


class Louvres(Feature):
    """Louvres pressed out of a planar face of a sheet (spec 2026-10-27 §2), one at each `at` offset (u, v) from
    the face's centre, as `Holes` takes them: each a slit lanced across the sheet and a hood formed out of it,
    `length` long, `width` across and rising to `height` above the face at its open edge, which faces `opening`
    ("+u", "-u", "+v" or "-v" in the face's frame; "+v" by default, so a louvre on a side panel opens up or down
    as its face's v runs). The hood is the sheet's thickness, closed at its two ends; the sheet under it is open.

    Faces: `hood` (every hood's faces) and `slot` (the opening's walls). A louvre is a form: the flat pattern
    (`aicad.kernel.unfold`) leaves it out of the blank and marks its lance line and outline instead."""

    ROLES = ("hood", "slot")

    def __init__(self, face: Ref, length: Quantity, width: Quantity, height: Quantity, at: list | None = None, *,
                 opening: str = "+v"):
        super().__init__()
        src = self._source
        self.face = face
        _face_refs(self, face)
        self.length = positive(length, "Louvres length", src)
        self.width = positive(width, "Louvres width", src)
        self.height = positive(height, "Louvres height", src)
        if opening not in OPENINGS:
            raise ModelError(f"Louvres opening= is one of {', '.join(OPENINGS)}, got {value_text(opening)}",
                             code="bad-feature-args", source=src)
        self.opening = opening
        if at is None:
            at = [(0 * mm, 0 * mm)]
        if not isinstance(at, (list, tuple)) or not at:
            raise ModelError(f"Louvres at= takes a list of (u, v) offsets, got {value_text(at)}",
                             code="bad-feature-args", source=src)
        self.at = [_hole_offset(item, src) for item in at]
        if any(not isinstance(p, tuple) for p in self.at):
            raise ModelError("Louvres at= takes (u, v) offsets or poses, not xyz points", code="bad-feature-args",
                             source=src)

    def inputs(self) -> list[Ref]:
        return _face_refs(self, self.face)
