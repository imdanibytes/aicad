"""The `vesa` card: VESA's Flat Display Mounting Interface (FDMI), the hole patterns on the back of a display and the
bracket pad that bears on them. Three specs:

- `MIS_D(75)`, `MIS_D(100)`: FDMI Part D, four M4 holes on a 75 or 100mm square (displays 12 to 22.9in);
- `MIS_E(200, 100)`: Part E, six M4 holes on a 200 x 100mm rectangle (23 to 30.9in);
- `MIS_F(w, h)`: Part F, M6 holes on a 200 x 200mm pattern and up, in 100mm steps (31in and up).

    from aicad.cards import vesa
    spec = vesa.MIS_D(100)
    self.pad = Extrude(spec.pad_outline(), spec.plate)
    self.holes = Holes(spec.hole, at=spec.pattern()).through(self.pad.start)
    self.follows(spec, pad=self.pad.start, holes=self.holes, screw_seat=self.pad.end)

Every value is sourced; where each comes from, and which values the research corrected, is in
`docs/superpowers/research/cards/vesa.md`. FDMI itself was not opened (a free VESA download behind a registration
form): its values come from Wikipedia's summary of FDMI v1r1 (2006) and makers' documents, so most rest on a
`public` source, named in `PUBLIC_ONLY`.

How the rules measure: the hole centres (`Measure.points`) are fitted to the pattern's rectangle (`_fit`), and every
comparison with the pad is made in the pad's plane, since a hole's centre lies on the face it was drilled through,
which may be the plate's far side. The pad's middle is the middle of its bounding box, not its area centroid, so a
cut-out inside the pad does not move it.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards import (Card, CardError, Convention, Outcome, Role, Rule, Source, Sourced, Spec, register_card,
                         rule, sourced, within)
from aicad.catalog import M4, M6, Bolt
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, mm

register_card(Card(
    name="vesa",
    title="VESA display mounts (FDMI MIS-D, MIS-E, MIS-F)",
    summary="The hole patterns on a display's back and the bracket pad that bears on them: 75 and 100mm squares "
            "(M4), 200 x 100mm (M4), 200 x 200mm and up (M6); the pad's limit, the holes and the screws' reach.",
    keywords=("VESA", "FDMI", "MIS-D", "MIS-E", "MIS-F", "VESA 75", "VESA 100", "VESA 200", "75x75", "100x100",
              "200x100", "200x200", "monitor mount"),
    specs=("MIS_D", "MIS_E", "MIS_F"),
    module="aicad.cards.vesa",
))

# generic words: found by `aicad catalog`, never a `card-available` hint on their own (a 100 x 100 box is no display)
WEAK_KEYWORDS = ("75x75", "100x100", "200x100", "200x200", "monitor mount")

# --- sources (docs/superpowers/research/cards/vesa.md, read 2026-10-06) --------------------------------------------

_WIKI = "https://en.wikipedia.org/wiki/VESA_mount"
_WIKI_TITLE = "VESA FDMI (2006), per Wikipedia 'VESA mount'"
_NOT_OPENED = ("FDMI itself is a free VESA download behind a registration form, not opened; Wikipedia cites FDMI "
               "v1r1 for each figure")

OVERVIEW = Source("VESA FDMI Overview (2010)", "Scope, Parts D to F", "standard",
                  url="https://www.vesa.org/wp-content/uploads/2010/12/FDMI-Overview.pdf")
W_PARTS = Source(_WIKI_TITLE, "table 1, the parts", "public",
                 url=_WIKI, note=_NOT_OPENED)
W_CENTRE = Source(_WIKI_TITLE, "table 2, Parts B to E centre mounts", "public",
                  url=_WIKI, note=_NOT_OPENED)
W_NOTES = Source(_WIKI_TITLE, "notes on Parts B to E", "public",
                 url=_WIKI, note=_NOT_OPENED)
W_F = Source(_WIKI_TITLE, "table 4 and notes on Part F", "public", url=_WIKI, note=_NOT_OPENED)
W_F_DEV = Source(_WIKI_TITLE, "deviations from Part F", "public", url=_WIKI, note=_NOT_OPENED)
DELL = Source("Dell E2214H User's Guide", "Wall Mounting (Optional)", "maker",
              url="https://www.manualslib.com/manual/682909/Dell-E2214h.html?page=27")
ISO_273 = Source("ISO 273", "medium series (aicad's catalog, normal fit)", "standard")
PRINT_ALLOWANCE = Source("aicad Profile", "fits.clearance, the printing allowance", "typical",
                         note="aicad's default 0.3mm; a printed 5mm hole is drawn about 5.3mm")
E1 = Source("aicad 1e research, the VESA bracket reference", "must-have m4-screws", "typical",
            note="evals/tasks/fresh/vesa_bracket/reference.md, from FDMI's 7.4mm beyond a 2.6mm bracket")
F_HOLE = Source("aicad, from FDMI's Part F tolerance", "M6 + 4 x 0.5mm, as B to E's 5mm is M4 + 4 x 0.25mm",
                "typical", note="the summary gives no Part F bracket hole; this is the same reasoning, inferred")

# the values whose only source is the public summary (the meta-test's `PUBLIC_ONLY`): fields, rule and convention ids
PUBLIC_ONLY = frozenset({
    "width", "height", "position_tol", "hole", "pad_margin", "pad_corner", "flat_margin", "flat_corner", "pad_w",
    "pad_h", "flat_w", "flat_h", "centring", "reach", "plate", "max_mass", "reach_min", "reach_max", "hole_depth_max",
    "strip_max", "contact_min", "grip_min",
    "pattern", "centred", "pad-size", "hole", "pad-only", "flat-area", "strips", "screw-reach",
})

# --- values, one per line ----------------------------------------------------------------------------------------

M4_POSITION = sourced(0.25 * mm, W_NOTES)      # each hole within this of its nominal place
M4_HOLE = sourced(5 * mm, W_NOTES)             # the bracket's hole, sized for that tolerance in screen and bracket
M4_HOLE_MIN = sourced(4.5 * mm, ISO_273)       # ISO 273 medium clearance, M4
ALLOWANCE = sourced(0.3 * mm, PRINT_ALLOWANCE, typical=True)
PAD_MARGIN = sourced(7.5 * mm, W_NOTES)        # the bracket within this beyond the hole centres...
PAD_CORNER = sourced(6 * mm, W_NOTES)          # ...its corners rounded at least this
FLAT_MARGIN = sourced(8.5 * mm, W_NOTES)       # the display's flat clearance area at least this beyond the holes...
FLAT_CORNER = sourced(7 * mm, W_NOTES)         # ...its corners rounded at most this
M4_SCREW_LENGTH = sourced(10 * mm, DELL)       # M4 x 10: the standard's 2.6mm bracket plus 7.4mm
M4_REACH = sourced(7.4 * mm, W_PARTS)          # the screw's length beyond the bracket
M4_REACH_MIN = sourced(7 * mm, E1, typical=True)
M4_REACH_MAX = sourced(8 * mm, E1, typical=True)
PLATE = sourced(2.6 * mm, W_CENTRE, typical=True)  # the standard's bracket, steel
D75_MASS = sourced(Quantity(8000, "mass"), W_PARTS)  # MIS-D 75: displays up to 8kg
D100_MASS = sourced(Quantity(14000, "mass"), OVERVIEW)  # Part D: up to 14kg
E_MASS = sourced(Quantity(22700, "mass"), OVERVIEW)  # Part E: up to 22.7kg
M6_POSITION = sourced(0.5 * mm, W_F)
M6_HOLE_MIN = sourced(6.6 * mm, ISO_273)       # ISO 273 medium clearance, M6
M6_REACH_MIN = sourced(9 * mm, W_F)            # an M6 goes at least this far into the display...
M6_REACH_MAX = sourced(10 * mm, W_F)           # ...and at most this
M6_HOLE_DEPTH = sourced(12 * mm, W_PARTS)      # the display's hole is at most this deep
F_STRIP = sourced(100 * mm, W_F)               # each of the bracket's two strips at most this wide
F_CONTACT = sourced(35 * mm, W_F)              # the display's mounting area under them at least this wide
F_GRIP = sourced(10 * mm, W_F)                 # a gripping area round each M6 hole at least this
F_MASS = sourced(Quantity(50000, "mass"), W_PARTS)  # Part F with M6: up to 50kg
F_STEP = 100                                   # Part F patterns and holes go in 100mm steps (W_F)

_SAMPLES = range(10, 81, 10)  # degrees round each envelope corner where pad-size probes for material
_PROBE = 0.05  # mm beyond the envelope's rounding


# --- geometry over Measure's values (plain floats, mm) -----------------------------------------------------------

def _xyz(point) -> tuple[float, float, float]:
    return tuple(q.value for q in point)


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def _mul(a, k):
    return tuple(x * k for x in a)


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _len(a):
    return math.sqrt(_dot(a, a))


def _mean(points):
    return tuple(sum(p[i] for p in points) / len(points) for i in range(3))


def _mm(x: float) -> str:
    return f"{round(x, 2) + 0.0:g}mm"


def _in_plane(a, b, n) -> float:
    """The distance from `a` to `b` in the plane with normal `n` (their offset along `n` left out)."""
    d = _sub(a, b)
    return _len(_sub(d, _mul(n, _dot(d, n))))


@dataclass(frozen=True)
class _Fit:
    """The holes fitted to a w x h rectangle: `centre`, unit axes `u` and `v` in the holes' plane, the nominal sizes
    `w` along `u` and `h` along `v`, the measured sides (the spec's width first), the worst distance of a hole on a
    place from it, and the distances of the holes on no place the family allows (`stray`, the furthest first)."""

    centre: tuple
    u: tuple
    v: tuple
    w: float
    h: float
    sides: tuple[float, float]
    worst: float
    stray: tuple[float, ...]


def _corners(points):
    """The four holes furthest from the holes' mean: the pattern's corners."""
    middle = _mean(points)
    return sorted(points, key=lambda p: -_len(_sub(p, middle)))[:4]


def _fit(points, spec: "VesaMount") -> _Fit | None:
    """`points` fitted to `spec`'s rectangle, or None when there are fewer than four or the corners are not a
    rectangle's (collinear, or coincident)."""
    if len(points) < 4:
        return None
    corners = _corners(points)
    c = _mean(corners)
    a = _sub(corners[0], c)
    normal = max((_cross(a, _sub(k, c)) for k in corners[1:]), key=_len)
    if _len(a) < 1e-9 or _len(normal) < 1e-9:
        return None
    a, normal = _mul(a, 1 / _len(a)), _mul(normal, 1 / _len(normal))
    b = _cross(normal, a)
    k0, k1, k2, k3 = sorted(corners, key=lambda k: math.atan2(_dot(_sub(k, c), b), _dot(_sub(k, c), a)))
    along, across = _add(_sub(k1, k0), _sub(k2, k3)), _add(_sub(k3, k0), _sub(k2, k1))
    if _len(along) < 1e-9:
        return None
    u = _mul(along, 1 / _len(along))
    across = _sub(across, _mul(u, _dot(across, u)))
    if _len(across) < 1e-9:
        return None
    v = _mul(across, 1 / _len(across))
    lu = (_len(_sub(k1, k0)) + _len(_sub(k2, k3))) / 2
    lv = (_len(_sub(k3, k0)) + _len(_sub(k2, k1))) / 2
    w, h = spec.width.value, spec.height.value
    sides = (lu, lv)
    if abs(lu - h) + abs(lv - w) < abs(lu - w) + abs(lv - h):
        w, h, sides = h, w, (lv, lu)  # the pattern lies turned: its width along v
    worst = 0.0
    for k in corners:
        d = _sub(k, c)
        place = _add(c, _add(_mul(u, math.copysign(w / 2, _dot(d, u))), _mul(v, math.copysign(h / 2, _dot(d, v)))))
        worst = max(worst, _len(_sub(k, place)))
    nominal = [(x * w / 2, y * h / 2) for x in (-1, 1) for y in (-1, 1)] + spec._extra_places(w, h)
    places = [_add(c, _add(_mul(u, x), _mul(v, y))) for x, y in nominal]
    stray = []  # two holes on one place would overlap, which the kernel refuses (not-measurable)
    for p in points:
        if any(p is k for k in corners):
            continue
        off = min(_len(_sub(p, q)) for q in places)
        if off > spec.position_tol.value:
            stray.append(off)
        else:
            worst = max(worst, off)
    return _Fit(c, u, v, w, h, sides, worst, tuple(sorted(stray, reverse=True)))


def _pad_middle(m) -> tuple:
    """The middle of the pad's bounding box: the centre of a centrally symmetric outline at any turn, and moved by
    no cut-out inside it."""
    box = m.bbox("pad")
    return tuple((lo.value + hi.value) / 2 for lo, hi in zip(box["min"], box["max"]))


# --- rules ---------------------------------------------------------------------------------------------------------

def _pattern(m, spec):
    points = [_xyz(p) for p in m.points("holes")]
    want = f"{spec.pattern_text}, each within {spec.position_tol} of its place"
    fit = _fit(points, spec)
    if fit is None:
        return Outcome(False, f"{len(points)} holes, not on a rectangle", want)
    lu, lv = fit.sides
    measured = f"{len(points)} holes on {_mm(lu)} x {_mm(lv)}, the worst {_mm(fit.worst)} from its place"
    if fit.stray:
        measured += f", {len(fit.stray)} more, up to {_mm(fit.stray[0])} from any place"
    ok = spec._count_ok(len(points)) and not fit.stray and fit.worst <= spec.position_tol.value + 1e-9
    return Outcome(ok, measured, want)


pattern = rule("pattern", "the holes are on the pattern, each within 0.25mm of its place", source=W_NOTES,
               needs=("holes",))(_pattern)
pattern_f = rule("pattern", "the holes are on the pattern, each within 0.5mm of its place: the corners, and others "
                 "only every 100mm along the edges", source=W_F, needs=("holes",))(_pattern)


def _centred(m, spec):
    points = [_xyz(p) for p in m.points("holes")]
    if len(points) < 4:
        return Outcome(False, f"{len(points)} holes, no pattern to centre", f"the pattern within {spec.centring} "
                       "of the pad's middle")
    off = _in_plane(_mean(_corners(points)), _pad_middle(m), m.normal("pad"))
    return Outcome(off <= spec.centring.value + 1e-9, Quantity(round(off, 6) + 0.0, "length"),
                   f"<= {spec.centring} from the pad's middle")


centred = rule("centred", "the pattern is centred on the pad, within 1mm of the middle of its outline", source=W_NOTES,
               needs=("pad", "holes"))(_centred)


@rule("pad-size", "the pad lies within the pattern plus 7.5mm all round, its corners rounded at least 6mm",
      source=W_NOTES, needs=("pad", "holes"))
def pad_size(m, spec):
    a, b = (q.value for q in m.extent("pad"))
    big, small = sorted((spec.pad_w.value, spec.pad_h.value), reverse=True)
    want = f"at most {_mm(spec.pad_w.value)} x {_mm(spec.pad_h.value)}, corners R >= {spec.pad_corner}"
    if a > big + 1e-9 or b > small + 1e-9:
        return Outcome(False, f"{_mm(a)} x {_mm(b)}", want)
    fit = _fit([_xyz(p) for p in m.points("holes")], spec)
    if fit is None:  # no pattern to measure the corners from: `pattern` fails
        return Outcome(True, f"{_mm(a)} x {_mm(b)}", want)
    n, on_pad = m.normal("pad"), _xyz(m.center("pad"))
    inset = spec.pad_margin.value - spec.pad_corner.value  # the envelope's corner arcs' centres, past the holes
    radius = spec.pad_corner.value + _PROBE
    for su in (-1, 1):
        for sv in (-1, 1):
            for degrees in _SAMPLES:
                t = math.radians(degrees)
                x = su * (fit.w / 2 + inset + radius * math.cos(t))
                y = sv * (fit.h / 2 + inset + radius * math.sin(t))
                p = _add(fit.centre, _add(_mul(fit.u, x), _mul(fit.v, y)))
                p = _sub(p, _mul(n, _dot(_sub(p, on_pad), n)))  # into the pad's plane
                if m.inside("pad", tuple(Quantity(c, "length") for c in p)):
                    corner = _add(fit.centre, _add(_mul(fit.u, su * fit.w / 2), _mul(fit.v, sv * fit.h / 2)))
                    return Outcome(False, f"{_mm(a)} x {_mm(b)}, a corner sharper than R{spec.pad_corner.value:g} "
                                   f"by the hole at ({', '.join(f'{c:.1f}' for c in corner)})mm", want)
    return Outcome(True, f"{_mm(a)} x {_mm(b)}", want)


def _hole(m, spec):
    return within(m.diameter("holes"), spec.hole_min, spec.hole_max)


hole = rule("hole", "the holes clear the screw: at least ISO 273's clearance, at most the standard's 5mm plus the "
            "printing allowance", source=W_NOTES, needs=("holes",))(_hole)
hole_f = rule("hole", "the holes clear the M6 screw: at least ISO 273's clearance, at most 8mm (M6 and twice the "
              "0.5mm tolerance each side) plus the printing allowance", source=F_HOLE, needs=("holes",))(_hole)


@rule("reach", "the plate is 2 to 3mm thick at the holes, so the M4 x 10mm screw reaches 7 to 8mm into the display",
      source=W_PARTS, needs=("pad", "screw_seat"))
def reach(m, spec):
    t = m.distance("screw_seat", "pad")
    lo, hi = spec.screw_length - spec.reach_max, spec.screw_length - spec.reach_min
    outcome = within(t, lo, hi)
    return Outcome(outcome.ok, t, f"{outcome.expected} (the {spec.screw} x {spec.screw_length} screw reaching "
                   f"{spec.reach_min} to {spec.reach_max} past it)")


# --- conventions ---------------------------------------------------------------------------------------------------

PAD_ONLY = Convention("pad-only", "The bracket touches the display only on the pad: nothing else of it (a rib, a "
                      "head, a hook) reaches the display's back.", W_NOTES)
FLAT_AREA = Convention("flat-area", "The display's flat area round the pattern (the pattern plus 8.5mm all round, "
                       "corners R <= 7mm; 117 x 117mm for MIS-D 100) is taken as all the display offers: the pad "
                       "sits inside it, and anything beyond it clears the display's back.", W_NOTES)
INSTALL = Convention("install-order", "The install order is stated (the pad screwed to the display first, on a "
                     "table, then the display hung or the arm fixed), and each screw is reached with a driver in "
                     "that order.", DELL)
SCREWS = Convention("screws", "The screws are named, one in each hole: M4 x 10mm through a 2.6mm pad, or as long as "
                    "the pad is thick at its holes plus 7 to 8mm; the display maker's own, when it supplies them.",
                    DELL)
STRIPS = Convention("strips", "A Part F bracket is two strips on the left and right (or top and bottom) rows of "
                    "holes, each at most 100mm wide, bearing on the display's mounting area (at least 35mm wide) "
                    "with at least 10mm of grip round each M6 hole.", W_F)
SCREW_REACH = Convention("screw-reach", "The M6 screws are as long as the bracket is thick at the holes plus 9 to "
                         "10mm (the display's holes are at most 12mm deep), named with the install order.", W_F)


# --- specs ---------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class VesaMount(Spec):
    """A VESA FDMI mounting interface: the hole pattern (`width` across, `height` up, as seen from the display's
    back), each hole within `position_tol` of its place, the bracket's holes `hole_min` to `hole_max` across, and
    the most the display may weigh. `screw` is the catalog bolt. `pattern()` gives the holes for `Holes(at=)`."""

    card: ClassVar[str] = "vesa"
    screw: ClassVar[Bolt] = M4
    family: ClassVar[str] = ""

    width: Sourced
    height: Sourced
    position_tol: Sourced
    hole_min: Sourced
    hole_max: Sourced
    max_mass: Sourced

    @property
    def count(self) -> int:
        """How many holes the pattern has."""
        return 4 + len(self._extra_places(self.width.value, self.height.value))

    @property
    def pattern_text(self) -> str:
        """The pattern in words, for a rule's expected value."""
        return f"{self.count} holes on a {self.width.value:g} x {self.height.value:g}mm {self.family}"

    def _count_ok(self, n: int) -> bool:
        """Whether a bracket may have `n` holes (each on a place of the pattern): all of them."""
        return n == self.count

    def _extra_places(self, w: float, h: float) -> list[tuple[float, float]]:
        """The holes besides the corners, `(along w, along h)` from the centre (mm)."""
        return []

    def pattern(self) -> list[tuple[Quantity, Quantity]]:
        """The holes' centres about the pattern's centre, `(u, v)` with `width` along u, for `Holes(at=)`: the
        corners counter-clockwise from (-u, -v), then any others."""
        w, h = self.width.value / 2, self.height.value / 2
        places = [(-w, -h), (w, -h), (w, h), (-w, h)] + self._extra_places(self.width.value, self.height.value)
        return [(x * mm, y * mm) for x, y in places]


@dataclass(frozen=True)
class _CentreMount(VesaMount):
    """FDMI Parts B to E: one pad, at most `pad_w` x `pad_h` (the pattern plus `pad_margin` all round, corners at
    least `pad_corner`), on the display's flat area (`flat_w` x `flat_h`, corners at most `flat_corner`); the pattern
    centred on the pad within `centring`; an M4 x `screw_length` through a `plate`-thick pad reaching `reach` past it
    (`reach_min` to `reach_max` passes)."""

    roles: ClassVar[tuple[Role, ...]] = (
        Role("pad", "face", "the bracket's face that bears on the display"),
        Role("holes", "pattern", "the bracket's holes for the display's screws"),
        Role("screw_seat", "face", "where the screw heads bear: the plate's far side, or the counterbores' floors",
             optional=True),
    )
    rules: ClassVar[tuple[Rule, ...]] = (pattern, centred, pad_size, hole, reach)
    conventions: ClassVar[tuple[Convention, ...]] = (PAD_ONLY, FLAT_AREA, INSTALL, SCREWS)

    hole: Sourced
    pad_margin: Sourced
    pad_corner: Sourced
    pad_w: Sourced
    pad_h: Sourced
    flat_margin: Sourced
    flat_corner: Sourced
    flat_w: Sourced
    flat_h: Sourced
    centring: Sourced
    plate: Sourced
    screw_length: Sourced
    reach: Sourced
    reach_min: Sourced
    reach_max: Sourced

    def pad_outline(self) -> Sketch:
        """The largest pad, `pad_w` x `pad_h` about the pattern's centre with its corners rounded `pad_corner`,
        `width` along u: `Extrude(spec.pad_outline(), spec.plate)`."""
        u, v, r = self.pad_w / 2, self.pad_h / 2, self.pad_corner + 0 * mm
        return (Sketch.path(start=(-u, -v)).line_to((u, -v)).fillet(r).line_to((u, v)).fillet(r)
                .line_to((-u, v)).fillet(r).close(fillet=r))


def _centre_values(width: int, height: int, max_mass: Sourced) -> dict:
    """The values of a Parts B to E centre mount of `width` x `height` (mm)."""
    return dict(
        width=sourced(width * mm, W_CENTRE), height=sourced(height * mm, W_CENTRE), position_tol=M4_POSITION,
        hole_min=M4_HOLE_MIN, hole_max=sourced(M4_HOLE + ALLOWANCE, PRINT_ALLOWANCE, typical=True),
        max_mass=max_mass, hole=M4_HOLE, pad_margin=PAD_MARGIN, pad_corner=PAD_CORNER,
        pad_w=sourced((width * mm) + 2 * PAD_MARGIN, W_NOTES), pad_h=sourced((height * mm) + 2 * PAD_MARGIN, W_NOTES),
        flat_margin=FLAT_MARGIN, flat_corner=FLAT_CORNER,
        flat_w=sourced((width * mm) + 2 * FLAT_MARGIN, W_NOTES),
        flat_h=sourced((height * mm) + 2 * FLAT_MARGIN, W_NOTES),
        centring=sourced(FLAT_MARGIN - PAD_MARGIN, W_NOTES), plate=PLATE, screw_length=M4_SCREW_LENGTH,
        reach=M4_REACH, reach_min=M4_REACH_MIN, reach_max=M4_REACH_MAX,
    )


@dataclass(frozen=True)
class MisD(_CentreMount):
    """FDMI Part D: four M4 holes on a 75 or 100mm square."""

    family: ClassVar[str] = "square"

    @property
    def pitch(self) -> Sourced:
        """The square's side."""
        return self.width

    @property
    def pad_max(self) -> Sourced:
        """The largest pad's side."""
        return self.pad_w


@dataclass(frozen=True)
class MisE(_CentreMount):
    """FDMI Part E: six M4 holes, the corners of a 200 x 100mm rectangle and the middle of each 200mm side."""

    family: ClassVar[str] = "rectangle"

    def _extra_places(self, w, h):
        return [(0.0, -h / 2), (0.0, h / 2)] if w >= h else [(-w / 2, 0.0), (w / 2, 0.0)]


@dataclass(frozen=True)
class MisF(VesaMount):
    """FDMI Part F (M6): the corners of a `width` x `height` pattern, and any other holes only every 100mm along its
    edges; the bracket is two strips on opposite rows (a convention); M6 screws reaching `reach_min` to `reach_max`
    into the display, whose holes are at most `hole_depth_max` deep. Its rules are the pattern and the holes: the
    strips' size and the screws' length are conventions (no one pad, no one screw length)."""

    screw: ClassVar[Bolt] = M6
    family: ClassVar[str] = "rectangle"
    roles: ClassVar[tuple[Role, ...]] = (Role("holes", "pattern", "the bracket's holes for the display's screws"),)
    rules: ClassVar[tuple[Rule, ...]] = (pattern_f, hole_f)
    conventions: ClassVar[tuple[Convention, ...]] = (PAD_ONLY, STRIPS, SCREW_REACH, INSTALL)

    reach_min: Sourced
    reach_max: Sourced
    hole_depth_max: Sourced
    strip_max: Sourced
    contact_min: Sourced
    grip_min: Sourced

    @property
    def pattern_text(self) -> str:
        return (f"the 4 corners of a {self.width.value:g} x {self.height.value:g}mm rectangle, any other holes "
                f"every {F_STEP}mm along its edges")

    def _count_ok(self, n: int) -> bool:
        """The corners at least: a display may omit the holes between them (W_F)."""
        return n >= 4

    def _extra_places(self, w, h):
        along_w = [(-w / 2 + F_STEP * i, y) for i in range(1, round(w / F_STEP)) for y in (-h / 2, h / 2)]
        along_h = [(x, -h / 2 + F_STEP * i) for i in range(1, round(h / F_STEP)) for x in (-w / 2, w / 2)]
        return along_w + along_h

    def pattern(self) -> list[tuple[Quantity, Quantity]]:
        """The four corners, counter-clockwise from (-u, -v), for `Holes(at=)`: the holes every display has."""
        return super().pattern()[:4]


# --- the spec constructors ---------------------------------------------------------------------------------------

D_SIZES = (75, 100)
E_SIZES = ((200, 100), (100, 200))
F_SIZES = tuple(range(200, 1001, F_STEP))


def MIS_D(pitch: int = 100) -> MisD:
    """VESA MIS-D 75 or 100: four M4 holes on the square, the pad, screws and holes (FDMI Part D).

    Displays 12 to 22.9in. A plate drilled for both squares is a MIS-D 100 bracket: follow MIS_D(100)."""
    if pitch not in D_SIZES:
        raise CardError(f"vesa.MIS_D({pitch!r}): MIS-D is a 75 or 100mm square: MIS_D(75) or MIS_D(100); 200 x 100 "
                        "is MIS_E(200, 100), 200 x 200 and up MIS_F(w, h)", code="unknown-spec")
    return MisD(f"MIS-D {pitch}", **_centre_values(pitch, pitch, D75_MASS if pitch == 75 else D100_MASS))


def MIS_E(w: int = 200, h: int = 100) -> MisE:
    """VESA MIS-E 200 x 100: six M4 holes, the pad, screws and holes (FDMI Part E).

    Displays 23 to 30.9in. MIS_E(100, 200) is the same pattern turned."""
    if (w, h) not in E_SIZES:
        raise CardError(f"vesa.MIS_E({w!r}, {h!r}): MIS-E is 200 x 100mm: MIS_E(200, 100), or MIS_E(100, 200) "
                        "turned; 75 and 100 squares are MIS_D, 200 x 200 and up MIS_F(w, h)", code="unknown-spec")
    return MisE(f"MIS-E {w} x {h}", **_centre_values(w, h, E_MASS))


def MIS_F(w: int = 200, h: int = 200) -> MisF:
    """VESA MIS-F w x h with M6: the corners, 200 to 1000mm in 100mm steps, and the holes (FDMI Part F).

    Displays 31in and up. The 2006 standard's patterns are square; non-square ones (400 x 200) are makers' common
    practice."""
    if w not in F_SIZES or h not in F_SIZES:
        raise CardError(f"vesa.MIS_F({w!r}, {h!r}): MIS-F sides are 200 to 1000mm in 100mm steps "
                        f"({', '.join(map(str, F_SIZES))}), e.g. MIS_F(200, 200) or MIS_F(400, 200)",
                        code="unknown-spec")
    source = W_F if w == h else W_F_DEV
    return MisF(f"MIS-F {w} x {h}", width=sourced(w * mm, source), height=sourced(h * mm, source),
                position_tol=M6_POSITION, hole_min=M6_HOLE_MIN,
                hole_max=sourced(M6.d + 4 * M6_POSITION + ALLOWANCE, F_HOLE, typical=True), max_mass=F_MASS,
                reach_min=M6_REACH_MIN, reach_max=M6_REACH_MAX, hole_depth_max=M6_HOLE_DEPTH, strip_max=F_STRIP,
                contact_min=F_CONTACT, grip_min=F_GRIP)


EXAMPLES = (MIS_D(100), MIS_D(75), MIS_E(200, 100), MIS_F(200, 200))
