"""The brand kit, `from aicad.kits import brand` (the enclosure spec §2): a product's design language written down
as data (`Brand`), and a check that holds a product to it (`style_ok`). Registered as the `brand` kit (`KIT`).

    from aicad.kits import brand

    class Cabinet(Assembly):
        def checks(self):
            yield brand.style_ok(self, brand.GRAPHITE,
                                 reveals=[brand.reveal(self.door, self.shell)],
                                 windows=[brand.window(self.door.glass, self.door)])

- `Brand(name, palette={role: colour}, safety=(...), bend_radius=2, reveal=(3*mm, 0.75*mm), show=(...),
  service="back", window_share=0.5)`: the language. Colours are `aicad.colour`'s forms (`"graphite #2E3135"`);
  `bend_radius` is a multiple of the sheet's thickness; `show` the faces a customer sees (names, or outward
  directions in the product's own frame); `service` the face that may carry fasteners.
- `GRAPHITE`: aicad Works' own language (spec §2), the house style.
- `reveal(a, b, nominal=, tol=)` and `window(glass, door, share=)`: the pairs the check measures, given to
  `style_ok(reveals=, windows=)`.
- `style_ok(product, brand, reveals=, windows=, exterior=, exempt=, safety=)`: five rules, each failure naming the
  part and the fix (the kit's kernel side, `aicad.kits.brand.kernel.brand_style`).

Pure Python: never imports OCP or `aicad.kernel`."""
import sys
from dataclasses import dataclass, field

from aicad.analysis.kits import Code
from aicad.kit import Kit, register
from aicad.checks import Declaration, Measured, declares, short_name
from aicad.colour import ColourError, parse
from aicad.core.declaration import check_part
from aicad.core.graph import ModelError, Ref
from aicad.core.part import Assembly, Port
from aicad.core.units import Quantity, mm, value_text
from aicad.errors import caller_source

FACES = {"front": (0.0, -1.0, 0.0), "back": (0.0, 1.0, 0.0), "left": (-1.0, 0.0, 0.0), "right": (1.0, 0.0, 0.0),
         "top": (0.0, 0.0, 1.0), "bottom": (0.0, 0.0, -1.0)}  # each face's outward normal (aicad's render views)
BEND_TOL = 0.01  # mm: a bend this near the brand's radius is at it (the kernel's own radii are exact)


def _bad(message: str, source=None) -> ModelError:
    return ModelError(message, code="bad-check-args", source=source)


def _colour(value, what: str, source) -> str:
    """`value`'s sRGB value, "#RRGGBB" (`aicad.colour.parse`), refusing anything else."""
    try:
        return parse(value)[1]
    except ColourError as err:
        raise _bad(f"{what}: {err.message}", source) from None


def hex_of(colour) -> str | None:
    """A colour's "#RRGGBB" in upper case, whatever its spelling (`#abc`, `#AABBCC`, `"smoke #6b7682"`); None for
    none."""
    return None if colour is None else parse(colour)[1]


def in_band(value: float, nominal: float, tol: float) -> bool:
    """Whether a reading `value` (mm) lies in `nominal` ± `tol`, both edges in (a float's own rounding allowed)."""
    eps = 1e-9 * max(1.0, abs(nominal), abs(tol))
    return nominal - tol - eps <= value <= nominal + tol + eps


def _face(value, what: str, source) -> tuple:
    """`(its name, its unit outward normal)` of a show or service face: a name of `FACES` or a direction."""
    if isinstance(value, str):
        if value not in FACES:
            raise _bad(f"{what} is one of {', '.join(FACES)} or an outward direction (0, -1, 0), got "
                       f"{value_text(value)}", source)
        return value, FACES[value]
    if isinstance(value, (tuple, list)) and len(value) == 3 and all(
            isinstance(c, (int, float)) and not isinstance(c, bool) for c in value):
        n = sum(float(c) ** 2 for c in value) ** 0.5
        if n > 1e-9:
            d = tuple(float(c) / n for c in value)
            named = next((k for k, v in FACES.items() if sum(a * b for a, b in zip(v, d)) > 1 - 1e-9), None)
            return named or "({:g}, {:g}, {:g})".format(*d), d
    raise _bad(f"{what} is one of {', '.join(FACES)} or an outward direction (0, -1, 0), got {value_text(value)}",
               source)


def _length(value, what: str, source) -> float:
    if not isinstance(value, Quantity) or value.dim != "length" or not value.value >= 0:
        raise _bad(f"{what} is a length of 0 or more, like 3*mm, got {value_text(value)}", source)
    return float(value.value)


def _fraction(value, what: str, source) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= 1:
        raise _bad(f"{what} is a share of the door's face over 0 and at most 1 (0.5: half), got "
                   f"{value_text(value)}", source)
    return float(value)


@dataclass(frozen=True)
class Brand:
    """A product's design language as data (spec §2): `name` (its brand, and its language: "aicad Works Graphite"),
    `palette` (role -> colour, as `((role, colour), ...)`; a dict is taken), `safety` (colours a safety standard
    sets, exempt from the palette: an emergency stop's red and yellow), `bend_radius` (every outer bend's inside
    radius, as a multiple of the sheet's thickness), `reveal` ((nominal, tol) mm: the even gap round a door),
    `show` (the faces a customer sees, each `(name, outward unit normal)` in the product's own frame: no fastener
    head on them), `service` (the face that may carry them), `window_share` (a window's least share of its door's
    face). Build one with `Brand(...)`: its values are checked as `style_ok`'s are."""

    name: str
    palette: tuple = ()
    safety: tuple = ()
    bend_radius: float = 2.0
    reveal: tuple = (3.0, 0.75)
    show: tuple = ("front", "top", "left", "right")
    service: tuple = "back"
    window_share: float = 0.5
    source: str | None = field(default=None, compare=False)

    def __post_init__(self):
        src = self.source or caller_source()
        put = object.__setattr__
        put(self, "source", src)
        if not isinstance(self.name, str) or not self.name.strip():
            raise _bad(f"Brand needs a name, the brand and its language (\"aicad Works Graphite\"), got "
                       f"{value_text(self.name)}", src)
        pal = self.palette.items() if isinstance(self.palette, dict) else self.palette
        rows = []
        for row in pal:
            if not (isinstance(row, (tuple, list)) and len(row) == 2 and isinstance(row[0], str) and row[0]):
                raise _bad(f"Brand palette maps a role to a colour, {{\"shell\": \"graphite #2E3135\"}}, got "
                           f"{value_text(row)}", src)
            _colour(row[1], f"Brand palette[{row[0]!r}]", src)
            rows.append((row[0], " ".join(str(row[1]).split())))
        if not rows:
            raise _bad("Brand palette is empty: give each role its colour, {\"shell\": \"graphite #2E3135\"}", src)
        put(self, "palette", tuple(rows))
        safety = (self.safety,) if isinstance(self.safety, str) else tuple(self.safety)
        for c in safety:
            _colour(c, "Brand safety", src)
        put(self, "safety", safety)
        if isinstance(self.bend_radius, bool) or not isinstance(self.bend_radius, (int, float)) \
                or not self.bend_radius > 0:
            raise _bad(f"Brand bend_radius is the inside radius as a multiple of the sheet's thickness (2: 2t), a "
                       f"number over 0, got {value_text(self.bend_radius)}", src)
        put(self, "bend_radius", float(self.bend_radius))
        rv = self.reveal
        if not (isinstance(rv, (tuple, list)) and len(rv) == 2):
            raise _bad(f"Brand reveal is (nominal, tol), like (3*mm, 0.75*mm), got {value_text(rv)}", src)
        nominal, tol = (x if isinstance(x, float) else _length(x, "Brand reveal", src) for x in rv)
        if not nominal > tol:
            raise _bad(f"Brand reveal's tol {tol:g}mm leaves no gap at its low end: under {nominal:g}mm", src)
        put(self, "reveal", (nominal, tol))
        shows = (self.show,) if isinstance(self.show, str) or (
            isinstance(self.show, tuple) and len(self.show) == 3 and not isinstance(self.show[0], (str, tuple))) \
            else tuple(self.show)
        faces = tuple(s if _is_face(s) else _face(s, "Brand show", src) for s in shows)
        put(self, "show", faces)
        service = self.service if _is_face(self.service) else _face(self.service, "Brand service", src)
        if any(sum(a * b for a, b in zip(service[1], f[1])) > 1 - 1e-9 for f in faces):
            raise _bad(f"Brand service face {service[0]} is also a show face: the service face is the one that may "
                       f"carry fasteners", src)
        put(self, "service", service)
        put(self, "window_share", _fraction(self.window_share, "Brand window_share", src))

    def colours(self) -> dict:
        """"#RRGGBB" -> the roles of the palette that use it (several roles may share one: door and fascia)."""
        out: dict = {}
        for role, c in self.palette:
            out.setdefault(hex_of(c), []).append(role)
        return out

    def safety_hex(self) -> frozenset:
        return frozenset(hex_of(c) for c in self.safety)

    def admits(self, colour) -> bool:
        """Whether `colour` (any `aicad.colour` spelling) is one of the palette's or a safety colour."""
        h = hex_of(colour)
        return h is not None and (h in self.colours() or h in self.safety_hex())

    def palette_text(self) -> str:
        return ", ".join(f"{c} ({role})" for role, c in self.palette)


def _is_face(value) -> bool:
    return isinstance(value, tuple) and len(value) == 2 and isinstance(value[0], str) and isinstance(value[1], tuple)


def _here() -> str:
    """`file.py:LINE` of the caller: a brand declared in aicad itself is its own line, whichever module imports it
    first (`caller_source` would name that importer: a test file, or importlib)."""
    frame = sys._getframe(1)
    return f"{frame.f_code.co_filename}:{frame.f_lineno}"


GRAPHITE = Brand(
    "aicad Works Graphite",
    palette={"shell": "graphite #2E3135", "door": "chalk #E8E6E1", "fascia": "chalk #E8E6E1",
             "accent": "signal orange #F05A1A", "glazing": "smoke #6B7682", "seal": "black #111111"},
    # IEC 60204-1 §10.7 and ISO 13850 set red on yellow for an emergency stop; these values are typical (Pantone 186 C,
    # 109 C), not the standards' own: neither gives an sRGB value
    safety=("safety red #C8102E", "safety yellow #FFD100"),
    bend_radius=2.0, reveal=(3 * mm, 0.75 * mm), show=("front", "top", "left", "right"), service="back",
    window_share=0.5, source=_here(),
)


@dataclass(frozen=True, eq=False)
class Reveal:
    """`brand.reveal(a, b)`: the shadow gap between `a` (a door: a part or a face) and `b` (the frame or panel round
    it), held to `nominal` ± `tol` mm (None: the brand's). `label` names it in the check's line."""

    a: object = None
    b: object = None
    nominal: float | None = None
    tol: float | None = None
    label: str = ""
    source: str | None = None


@dataclass(frozen=True, eq=False)
class WindowShare:
    """`brand.window(glass, door)`: `glass`'s face is at least `share` of `door`'s (None: the brand's)."""

    glass: object = None
    door: object = None
    share: float | None = None
    source: str | None = None


def _end(value, what: str, source):
    """A reveal's end: a part (an assembly too: all its bodies) or a face (a face port, a face ref)."""
    if isinstance(value, Port) and value.kind == "face":
        return value
    if isinstance(value, Ref):
        return value
    return check_part(value, what, source)


def end_name(value) -> str:
    """A reveal's end as its check names it: a part's short name, a face port's `owner.port`."""
    if isinstance(value, Port):
        return f"{short_name(value.owner)}.{value.name}"
    if isinstance(value, Ref):
        return str(value)
    return short_name(value)


def reveal(a, b, *, nominal: Quantity | None = None, tol: Quantity | None = None) -> Reveal:
    """The reveal between `a` (a door, a lid: a part, an assembly, or one face of it) and `b` (the frame, the panel
    or the opening's face round it), for `style_ok(reveals=[...])`. Two parts: the door's outer edge faces on each
    side, each to the faces of `b` that face it across the gap (the four sides of a rectangular door, each its own
    reading). Two faces: the gap between them (`gap()`'s). `nominal` and `tol` default to the brand's."""
    src = caller_source()
    a, b = _end(a, "brand.reveal a", src), _end(b, "brand.reveal b", src)
    if isinstance(a, (Port, Ref)) != isinstance(b, (Port, Ref)):
        raise _bad(f"brand.reveal({end_name(a)}, {end_name(b)}) takes two parts (the door and its frame) or two "
                   f"faces (the door's edge and the opening's), not one of each", src)
    n = None if nominal is None else _length(nominal, "brand.reveal nominal", src)
    t = None if tol is None else _length(tol, "brand.reveal tol", src)
    return Reveal(a, b, n, t, f"{end_name(a)}–{end_name(b)}", src)


def window(glass, door, *, share: float | None = None) -> WindowShare:
    """A door's window for `style_ok(windows=[...])`: the glass seen through the door (`glass`'s largest face square
    to the door's thinnest axis, less what the door covers along that axis: a pane clamped behind its opening shows
    only the opening) is at least `share` (default the brand's `window_share`) of `door`'s face (its outline: its
    bounding box across that axis)."""
    src = caller_source()
    g, d = check_part(glass, "brand.window glass", src), check_part(door, "brand.window door", src)
    return WindowShare(g, d, None if share is None else _fraction(share, "brand.window share", src), src)


@dataclass(frozen=True, eq=False)
class StyleOk(Declaration):
    """`brand.style_ok(...)`'s declaration: the `product` (the assembly whose checks() yields it), its `brand`, the
    `reveals` and `windows` it measures, the parts held `exterior` whatever the sight lines say, those `exempt`
    from the palette, and the `safety` devices that may wear the brand's safety colours."""

    measured_by = Measured("aicad.kits.brand.kernel.brand_style:measure_style")
    scope = "assembly"

    product: object = None
    brand: Brand | None = None
    reveals: tuple = ()
    windows: tuple = ()
    exterior: tuple = ()
    exempt: tuple = ()
    safety: tuple = ()

    def default_name(self) -> str:
        return f"brand.style_ok({short_name(self.product)}, {self.brand.name})"


def _parts(values, what: str, src) -> tuple:
    values = (values,) if not isinstance(values, (list, tuple)) else values
    return tuple(check_part(v, what, src) for v in values)


@declares
def style_ok(product, brand: Brand, *, reveals=(), windows=(), exterior=(), exempt=(), safety=(),
             name: str | None = None) -> StyleOk:
    """`product` held to `brand` (yield it from the product's own checks(): `brand.style_ok(self, brand.GRAPHITE)`):

    1. every visible part's colour is one of the palette's, or one of the brand's safety colours on a part of
       `safety=` (the safety devices: an emergency stop's head, its legend disc; a part below one counts). Visible:
       the first body a sight line meets, on a grid over the product's box along each of its six faces' normals,
       where no neighbouring line meets a body more than two grid steps nearer (a line that slips through a reveal
       or a slot sees nothing); a part inside the shell is never met. `exterior=` holds parts visible whatever the lines say, `exempt=` takes
       parts out of the palette rule (a bought gland seen from outside);
    2. no fastener head on a show face: each screw the connection graph finds (its head where `fab_screws.head_at`
       puts it) and each bolt or rivet part, whose head faces within 45deg of a show face's normal and is open to
       the outside along its axis;
    3. each of `reveals` (`brand.reveal`) within its nominal ± tol, each side;
    4. every bend of each visible sheet part (`process = "sheet"`) at the brand's inside radius, `bend_radius` x its
       thickness (a hem's fold is its own);
    5. each of `windows` (`brand.window`): the glass seen through its door at least its share of the door's face.

    A failure lists each rule's faults, each naming the part and the fix; its code is the first failing rule's."""
    src = caller_source()
    if not isinstance(product, Assembly):
        raise _bad(f"brand.style_ok takes the product it holds to the brand, brand.style_ok(self, brand.GRAPHITE) in "
                   f"its checks(), got {value_text(product)}", src)
    if not isinstance(brand, Brand):
        raise _bad(f"brand.style_ok takes a Brand (brand.GRAPHITE, or your own brand.Brand(...)), got "
                   f"{value_text(brand)}", src)
    reveals = tuple(reveals) if isinstance(reveals, (list, tuple)) else (reveals,)
    windows = tuple(windows) if isinstance(windows, (list, tuple)) else (windows,)
    if not all(isinstance(r, Reveal) for r in reveals):
        raise _bad(f"brand.style_ok reveals= takes brand.reveal(door, frame) pairs, got {value_text(reveals)}", src)
    if not all(isinstance(w, WindowShare) for w in windows):
        raise _bad(f"brand.style_ok windows= takes brand.window(glass, door) pairs, got {value_text(windows)}", src)
    return StyleOk(product, brand, reveals, windows, _parts(exterior, "brand.style_ok exterior", src),
                   _parts(exempt, "brand.style_ok exempt", src), _parts(safety, "brand.style_ok safety", src),
                   name=name, source=src)


CODES = (
    Code("brand-colour", "brand.style_ok: a visible part's colour is not in the brand's palette", analysis_only=False),
    Code("brand-fastener", "brand.style_ok: a fastener's head on a show face", analysis_only=False),
    Code("brand-reveal", "brand.style_ok: a reveal outside its band", analysis_only=False),
    Code("brand-bend", "brand.style_ok: a sheet part's bend off the brand's radius", analysis_only=False),
    Code("brand-window", "brand.style_ok: a window under its share of its door", analysis_only=False),
)

KIT = register(Kit(
    name="brand", module=__name__, requires=("sheet",),
    summary="a product's design language as data (palette, bends, reveals, show faces, windows) and a check of it",
    codes=CODES,
))

__all__ = [
    "BEND_TOL",
    "CODES",
    "FACES",
    "GRAPHITE",
    "KIT",
    "Brand",
    "Reveal",
    "StyleOk",
    "WindowShare",
    "end_name",
    "hex_of",
    "in_band",
    "reveal",
    "style_ok",
    "window",
]
