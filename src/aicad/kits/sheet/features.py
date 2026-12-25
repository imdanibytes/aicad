"""The sheet kit's features (the PC case; `sheet.Flange`, ...): `Flange` bends a leg off an edge of a sheet,
`Louvres` press louvres into one of its faces. Round two (spec 2026-10-28): `Corner` closes the corner two flanges
leave, `Hem` folds an edge back flat, `Jog` steps a leg, `Flange(outline=)` draws a leg's outline, and the forming
tools `Embosses`, `ExtrudedHoles` and `Perforation`. A sheet is an ordinary body: a base `Extrude` (or `Box`) as thick
as the sheet, with flanges fused on and holes and cuts made through it as anywhere else. The kernel builds them
(`aicad.kits.sheet.kernel.sheet_features`, each class's `applied_by`); the flat pattern is unfolded from
the body (`aicad.kits.sheet.kernel.unfold`). Constructors only record intent and check units. Each class says how the
core reads the faces it makes (`aicad.core.graph.Feature`): `DERIVED_ROLES` (a pressed form's faces have no
nominal frame) and `KEEP_ENDS` (a flange's leg and bend, whose end edges a coplanar merge keeps).

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.features import refs_of_face, hole_offset
from aicad.core.graph import Feature, ModelError, Ref, SideRef
from aicad.core.units import Quantity, deg, mm, positive, require, to_mm, value_text
from aicad.errors import UnknownRoleError, caller_source

APPLY = "aicad.kits.sheet.kernel.sheet_features:apply"  # what builds each of them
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
    - `outline=sketch` (round two) in place of `length`/`height`: the leg's outline, a `Sketch` in the leg's own
      frame (its origin at the middle of the leg's root on its inner face, u along the edge, v along the leg away
      from the bend): a tapered tab, a notched leg. The leg is the sketch's prism through the sheet, kept within
      the root's span and past the bend; `end` is each face of its outline that is not a `side`.

    Faces: `inner` and `outer` (the leg's faces, `inner` on the bend's inside), `end` (the leg's far edge), `bend`
    (the bend's two curved faces) and `side` (each end's faces, `side["-u"]`, `side["+u"]`). `inner`, `outer`,
    `end` and the sides have nominal frames. A flange that runs into the body anywhere but at its edge is refused,
    naming where."""
    REFERENCE = ("sheet metal (process = \"sheet\", aicad help project's [sheet]): bends a leg off an edge face "
                 "(an Extrude's side[\"+u\"], a flange's end) toward a face of the sheet; height= the outside "
                 "height (up to 90deg), or length the leg past the bend, or outline= a Sketch of the leg in its "
                 "own frame (origin at the root's middle on its inner face, u along the edge, v along the leg: a "
                 "tapered tab, a notched leg); side[\"-u\"] and side[\"+u\"] are its ends; a flange that runs into "
                 "the sheet is feature-failed; on a bent sheet give a hole or cut depth= the thickness, or it goes "
                 "on through the far wall")

    applied_by = APPLY
    ROLES = ("inner", "outer", "end", "bend", "side")
    KEEP_ENDS = frozenset({"side", "bend"})  # its ends: the leg's strip, the bend's sector (`aicad.kernel.ops`)

    def __init__(self, edge: Ref, length: Quantity | None = None, *, toward: Ref, height: Quantity | None = None,
                 angle: Quantity = 90 * deg, radius: Quantity | None = None,
                 ends: tuple = (0 * mm, 0 * mm), relief: Quantity | None = None, outline=None):
        super().__init__()
        src = self._source
        self.edge = edge
        self.toward = toward
        refs_of_face(self, edge)
        refs_of_face(self, toward)
        bend = float(require(angle, "angle", "Flange angle", src).value)
        if not 0 < bend <= 180:
            raise ModelError(f"Flange angle must be more than 0deg and at most 180deg, got {bend:g}deg",
                             code="bad-feature-args", source=src)
        given = sum(x is not None for x in (length, height, outline))
        if given != 1:
            raise ModelError("Flange needs one of length= (the straight leg past the bend), height= (the flange's "
                             "outside height) or outline= (the leg's outline, a Sketch)", code="bad-feature-args",
                             source=src)
        if outline is not None:
            from aicad.core.sketch import Sketch

            if not isinstance(outline, Sketch) or outline.placement is not None:
                raise ModelError(f"Flange outline= takes a Sketch in the leg's own frame, not placed (.on()): got "
                                 f"{value_text(outline)}", code="bad-feature-args", source=src)
        self.outline = outline
        if height is not None and bend > 90:
            raise ModelError(f"Flange height= is the outside height of a flange bent up to 90deg; at {bend:g}deg give "
                             "length=, the straight leg past the bend", code="bad-feature-args", source=src)
        self.angle = bend  # degrees
        self.length = None if length is None else positive(length, "Flange length", src)
        self.height = None if height is None else positive(height, "Flange height", src)
        if radius is None:
            from aicad.profile import active_profile  # read while the part records: its cache key holds it

            given = active_profile().settings("sheet").radius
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
        return [*refs_of_face(self, self.edge), *refs_of_face(self, self.toward)]


class Louvres(Feature):
    """Louvres pressed out of a planar face of a sheet (spec 2026-10-27 §2), one at each `at` offset (u, v) from
    the face's centre, as `Holes` takes them: each a slit lanced across the sheet and a hood formed out of it,
    `length` long, `width` across and rising to `height` above the face at its open edge, which faces `opening`
    ("+u", "-u", "+v" or "-v" in the face's frame; "+v" by default, so a louvre on a side panel opens up or down
    as its face's v runs). The hood is the sheet's thickness, closed at its two ends; the sheet under it is open.

    Faces: `hood` (every hood's faces) and `slot` (the opening's walls). A louvre is a form: the flat pattern
    (`aicad.kits.sheet.kernel.unfold`) leaves it out of the blank and marks its lance line and outline instead."""
    REFERENCE = ("lanced louvres pressed out of a planar face of the sheet, at= positions as Holes, the hood open "
                 "toward opening (+u, -u, +v, -v in the face's frame)")

    applied_by = APPLY
    ROLES = ("hood", "slot")
    DERIVED_ROLES = frozenset(ROLES)  # no nominal frame (`aicad.kernel.feature_apply`)

    def __init__(self, face: Ref, length: Quantity, width: Quantity, height: Quantity, at: list | None = None, *,
                 opening: str = "+v"):
        super().__init__()
        src = self._source
        self.face = face
        refs_of_face(self, face)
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
        self.at = [hole_offset(item, src) for item in at]
        if any(not isinstance(p, tuple) for p in self.at):
            raise ModelError("Louvres at= takes (u, v) offsets or poses, not xyz points", code="bad-feature-args",
                             source=src)

    def inputs(self) -> list[Ref]:
        return refs_of_face(self, self.face)


# --- round two (spec 2026-10-28) ----------------------------------------------------------------------------------

CORNER_KINDS = ("overlap", "mitre")
PATTERNS = ("staggered", "square")


class Corner(Feature):
    """The corner two flanges leave closed (spec 2026-10-28 §1): `a` and `b`, bent off the two edges of a sheet that
    meet at a corner, each have their straight leg run on past their end toward the other.

    - `kind="overlap"`: `a`'s leg runs on to `b`'s outside face, covering `b`'s end; `b`'s leg runs on to `gap` short
      of `a`'s inside face (swap them for the other way round). `kind="mitre"`: both run on and are cut on the plane
      halfway between their outer faces, `gap` apart.
    - The bends stop at their edges, so the corner under the legs stays open: the square corner relief the flat
      shows. `relief=d` also cuts a round relief `d` across at the corner, through the sheet and the bends' ends.

    Faces: `faces`, the two legs' run-ons. A corner whose flanges do not meet is refused, naming both."""
    REFERENCE = ("closes the corner two flanges leave: sheet.Corner(self.front, self.left, kind=\"overlap\", "
                 "gap=0.2*mm) runs the first's leg on to the second's outside face and the second's to gap short "
                 "of the first's inside (kind=\"mitre\": both cut on the plane between their outer faces); the "
                 "bends stop at their edges, so the square corner relief stays open; relief=d also cuts a round "
                 "relief at the corner")

    applied_by = APPLY
    ROLES = ("faces", "relief")
    DERIVED_ROLES = frozenset(ROLES)  # no nominal frame (`aicad.kernel.feature_apply`)

    def __init__(self, a: "Flange", b: "Flange", *, kind: str = "overlap", gap: Quantity = 0.2 * mm,
                 relief: Quantity | None = None):
        super().__init__()
        src = self._source
        for name, f in (("a", a), ("b", b)):
            if not isinstance(f, Flange):
                raise ModelError(f"Corner {name}= takes a Flange of this part, got {value_text(f)}",
                                 code="bad-feature-args", source=src)
        if a is b:
            raise ModelError("Corner a= and b= are one flange: a corner is where two flanges meet",
                             code="bad-feature-args", source=src)
        if kind not in CORNER_KINDS:
            raise ModelError(f"Corner kind= is one of {', '.join(CORNER_KINDS)}, got {value_text(kind)}",
                             code="bad-feature-args", source=src)
        self.a, self.b, self.kind = a, b, kind
        self.gap = _length(gap, "Corner gap", src, zero=True)
        self.relief = None if relief is None else positive(relief, "Corner relief", src)

    def inputs(self) -> list[Ref]:
        return [Ref(self.a, "side"), Ref(self.b, "side")]


class Hem(Flange):
    """A hem (spec 2026-10-28 §2): the sheet's edge folded flat back onto it, 180deg, its leg `length` long past the
    fold. `gap` is an open hem's inside gap (its inside radius `gap / 2`); `gap=0` a closed, flattened hem, modelled
    with an inside radius of 0.05 x the thickness (`sheet_rules.HEM_CLOSED`). Its faces are a flange's; the `sheet-hem` lint reads
    its leg and gap."""
    REFERENCE = ("a 180deg flange folded flat onto the sheet: sheet.Hem(self.base.side[\"+u\"], 6*mm, "
                 "toward=self.base.end) is closed (flattened), gap= opens it; the sheet-hem lint reads its leg and "
                 "gap")

    def __init__(self, edge: Ref, length: Quantity, *, toward: Ref, gap: Quantity = 0 * mm):
        src = caller_source()
        g = _length(gap, "Hem gap", src, zero=True)
        super().__init__(edge, length, toward=toward, angle=180 * deg, radius=(g / 2) * mm if g > 0 else 1 * mm)
        self.gap = g
        if g == 0:
            self.radius = None  # the kernel's: `sheet_rules.HEM_CLOSED` x the thickness

    @property
    def closed(self) -> bool:
        return self.gap == 0


class Jog(Flange):
    """A jog (spec 2026-10-28 §2): a step in a leg off an edge of the sheet: a bend `angle` toward `toward`, a short
    rise, a bend back, and the leg on, `length` past the second bend, parallel to the sheet and `offset` from it (face
    to face). The rise is `(offset - (2r + t)(1 - cos a)) / sin a`; a smaller offset than the two bends take is
    refused. Faces: a flange's (`inner`, `outer`, `end` the jogged leg's; `bend` both bends; `side`), and `rise`."""
    REFERENCE = ("a step in a leg: sheet.Jog(edge, 20*mm, toward=..., offset=5*mm) bends toward toward, rises, bends "
                 "back, and runs on 20mm parallel to the sheet and 5mm from it (face to face); its rise faces are "
                 "rise")

    ROLES = ("inner", "outer", "end", "bend", "side", "rise")

    def __init__(self, edge: Ref, length: Quantity, *, toward: Ref, offset: Quantity, angle: Quantity = 90 * deg,
                 radius: Quantity | None = None, ends: tuple = (0 * mm, 0 * mm), relief: Quantity | None = None):
        super().__init__(edge, length, toward=toward, angle=angle, radius=radius, ends=ends, relief=relief)
        src = self._source
        if self.angle >= 180:
            raise ModelError("Jog angle must be under 180deg", code="bad-feature-args", source=src)
        self.offset = positive(offset, "Jog offset", src)

    def role_names(self) -> list[str]:
        return [*super().role_names(), "rise"]


def _form_at(at, what: str, src) -> list:
    if at is None:
        at = [(0 * mm, 0 * mm)]
    if not isinstance(at, (list, tuple)) or not at:
        raise ModelError(f"{what} at= takes a list of (u, v) offsets or xyz points, got {value_text(at)}",
                         code="bad-feature-args", source=src)
    return [hole_offset(item, src) for item in at]


class Embosses(Feature):
    """Bosses pressed out of a planar face of a sheet (spec 2026-10-28 §3), one at each `at` (as `Holes` takes them):
    round (`d`, the base's diameter) or rectangular (`size=(l, w)`, l along the face's u), rising `height` from the
    face (negative: pressed into it), their walls at `angle` to the face (90deg: upright), the sheet's thickness all round;
    `radius` rounds a rectangle's corners in plan. Faces: `top` and `wall`. A form: the flat pattern leaves it out of the blank
    and marks its base's outline."""
    REFERENCE = ("bosses pressed out of a planar face (a form, left out of the blank): d= round or size=(l, w), "
                 "height out of the face (negative: into it), walls at angle (60deg), at= as Holes; faces top, wall")

    applied_by = APPLY
    ROLES = ("top", "wall")
    DERIVED_ROLES = frozenset(ROLES)  # no nominal frame (`aicad.kernel.feature_apply`)

    def __init__(self, face: Ref, height: Quantity, *, d: Quantity | None = None, size: tuple | None = None,
                 at: list | None = None, angle: Quantity = 60 * deg, radius: Quantity | None = None):
        super().__init__()
        src = self._source
        self.face = face
        refs_of_face(self, face)
        h = to_mm(height, "Embosses height", src)
        if h == 0:
            raise ModelError("Embosses height must not be 0mm", code="bad-feature-args", source=src)
        self.height = h
        if (d is None) == (size is None):
            raise ModelError("Embosses needs one of d= (a round boss's base) or size=(l, w) (a rectangle's)",
                             code="bad-feature-args", source=src)
        self.d = None if d is None else positive(d, "Embosses d", src)
        if size is not None:
            if not isinstance(size, (tuple, list)) or len(size) != 2:
                raise ModelError(f"Embosses size= takes (l, w), got {value_text(size)}", code="bad-feature-args",
                                 source=src)
            size = tuple(positive(s, "Embosses size", src) for s in size)
        self.size = size
        a = float(require(angle, "angle", "Embosses angle", src).value)
        if not 10 <= a <= 90:
            raise ModelError(f"Embosses angle must be from 10deg to 90deg, got {a:g}deg", code="bad-feature-args",
                             source=src)
        self.angle = a
        self.radius = None if radius is None else positive(radius, "Embosses radius", src)
        self.at = _form_at(at, "Embosses", src)

    def inputs(self) -> list[Ref]:
        return refs_of_face(self, self.face)


class ExtrudedHoles(Feature):
    """Collars drawn out of a planar face of a sheet round holes of inside diameter `d` (spec 2026-10-28 §3), standing
    `height` from the face, one at each `at`: a thread formed or tapped into thin sheet. The blank's pre-pierced hole
    (`sheet_rules.pre_pierce`) is cut on the flat; the collar is formed after. Faces: `collar` (its outside and its
    end) and `wall` (its bore)."""
    REFERENCE = ("collars drawn out of a planar face round holes of inside diameter d, height from the face: a "
                 "thread formed in thin sheet; the blank's pre-pierced hole is cut on the flat (sheet-form reads "
                 "its flanging ratio); faces collar, wall")

    applied_by = APPLY
    ROLES = ("collar", "wall")
    DERIVED_ROLES = frozenset(ROLES)  # no nominal frame (`aicad.kernel.feature_apply`)

    def __init__(self, face: Ref, d: Quantity, height: Quantity, *, at: list | None = None):
        super().__init__()
        src = self._source
        self.face = face
        refs_of_face(self, face)
        self.d = positive(d, "ExtrudedHoles d", src)
        self.height = positive(height, "ExtrudedHoles height", src)
        self.at = _form_at(at, "ExtrudedHoles", src)

    def inputs(self) -> list[Ref]:
        return refs_of_face(self, self.face)


class Perforation(Feature):
    """A field of round holes through a planar face of a sheet (spec 2026-10-28 §3): `d` across at `pitch`, in a
    `size=(l, w)` rectangle (l along the face's u) centred at `at`, staggered at 60deg (`pattern="staggered"`) or in
    a square grid, every hole whole inside the rectangle less `margin` (default 0). Built at scale: one face with
    each hole an inner wire, put in place of the sheet under it. Faces: `wall` (every hole's)."""
    REFERENCE = ("a field of round holes, d at pitch, staggered (60deg) or square, over size=(l, w) centred at at= "
                 "on a planar face, every hole whole inside it; built at scale (thousands of holes); faces wall")

    applied_by = APPLY
    ROLES = ("wall",)
    DERIVED_ROLES = frozenset(ROLES)  # no nominal frame (`aicad.kernel.feature_apply`)

    def __init__(self, face: Ref, d: Quantity, pitch: Quantity, *, size: tuple, at=(0 * mm, 0 * mm),
                 pattern: str = "staggered", margin: Quantity = 0 * mm):
        super().__init__()
        src = self._source
        self.face = face
        refs_of_face(self, face)
        self.d = positive(d, "Perforation d", src)
        self.pitch = positive(pitch, "Perforation pitch", src)
        if self.pitch <= self.d:
            raise ModelError(f"Perforation pitch {self.pitch:g}mm leaves no web between {self.d:g}mm holes",
                             code="bad-feature-args", source=src)
        if not isinstance(size, (tuple, list)) or len(size) != 2:
            raise ModelError(f"Perforation size= takes (l, w), got {value_text(size)}", code="bad-feature-args",
                             source=src)
        self.size = tuple(positive(s, "Perforation size", src) for s in size)
        if pattern not in PATTERNS:
            raise ModelError(f"Perforation pattern= is one of {', '.join(PATTERNS)}, got {value_text(pattern)}",
                             code="bad-feature-args", source=src)
        self.pattern = pattern
        self.margin = _length(margin, "Perforation margin", src, zero=True)
        self.at = hole_offset(at, src)
        if not self.centres():
            raise ModelError(f"Perforation of {self.d:g}mm holes leaves none in {self.size[0]:g} x {self.size[1]:g}mm",
                             code="bad-feature-args", source=src)

    def centres(self) -> list[tuple[float, float]]:
        """Each hole's (u, v) from the field's centre: rows `pitch` apart (staggered: 0.866 x pitch, every other row
        shifted half a pitch), the field centred in its rectangle."""
        import math

        r = self.d / 2
        lu, lv = self.size[0] / 2 - self.margin - r, self.size[1] / 2 - self.margin - r
        if lu < 0 or lv < 0:
            return []
        row = self.pitch * (math.sqrt(3) / 2 if self.pattern == "staggered" else 1.0)
        rows = int(math.floor(2 * lv / row + 1e-9)) + 1
        out = []
        v0 = -(rows - 1) * row / 2
        for j in range(rows):
            shift = self.pitch / 2 if self.pattern == "staggered" and j % 2 else 0.0
            n = int(math.floor((2 * lu - shift) / self.pitch + 1e-9)) + 1 if 2 * lu >= shift else 0
            u0 = -(n - 1) * self.pitch / 2
            out += [(u0 + i * self.pitch, v0 + j * row) for i in range(n)]
        return out

    def inputs(self) -> list[Ref]:
        return refs_of_face(self, self.face)
