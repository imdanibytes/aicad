"""The `vesa` card: VESA's Flat Display Mounting Interface (FDMI), the hole patterns on the back of a display and the
bracket pad that bears on them. Five specs, the bracket's side first:

- `MIS_D(75)`, `MIS_D(100)`: FDMI Part D, four M4 holes on a 75 or 100mm square (displays 12 to 22.9in);
- `MIS_E(200, 100)`: Part E, six M4 holes on a 200 x 100mm rectangle (23 to 30.9in);
- `MIS_F(w, h)`: Part F, M6 holes on a 200 x 200mm pattern and up, in 100mm steps (31in and up);
- `MIS_D_TAPPED(100)`, `MIS_E_TAPPED(200, 100)`: the display's side of Parts D and E, tapped M4 holes the mount's
  screws thread into, on a face at least the display's flat area.

An adapter between two patterns (a 75 monitor on a 100 arm) follows both: its clearance side as the bracket,
`MIS_D(75)`, and its tapped side as the display's interface, `MIS_D_TAPPED(100)`:

    self.plate = Extrude(d100.flat_outline(), 8 * mm)                   # d100 = vesa.MIS_D_TAPPED(100)
    self.pad = Extrude(d75.pad_outline().on(self.plate.start), 2 * mm)  # d75 = vesa.MIS_D(75): bears on the monitor
    self.taps = Holes(d100.hole, at=d100.pattern()).through(self.plate.end)
    self.follows(d75, pad=self.pad.end, holes=..., screw_seat=...)      # the 75 screws' heads counterbored below
    self.follows(d100, pad=self.plate.end, holes=self.taps)             # the face the arm's bracket bears on

A bracket:

    from aicad.cards import vesa
    spec = vesa.MIS_D(100)
    self.pad = Extrude(spec.pad_outline(), spec.plate)
    self.holes = Holes(spec.hole, at=spec.pattern()).through(self.pad.start)
    self.follows(spec, pad=self.pad.start, holes=self.holes, screw_seat=self.pad.end)

Every value is sourced; where each comes from, and which values the research corrected, is in
`docs/superpowers/research/cards/vesa.md`. FDMI itself was not opened (a free VESA download behind a registration
form): its values come from Wikipedia's summary of FDMI v1r1 (2006) and makers' documents, so most rest on a
`public` source, named in `PUBLIC_ONLY`.

How the rules measure: the hole centres (`Measure.points`) are fitted to the pattern's rectangle
(`aicad.cards._geometry.fit_rectangle`: its corners are the smallest rectangle round the holes'), and every
comparison with the pad is made in the pad's plane, since a hole's centre lies on the face it was drilled through,
which may be the plate's far side; each hole must open on the pad (its centre, moved into the pad's plane, is not on
the pad), so holes drilled blind from the far face fail. The pad's middle is the middle of its bounding box, not its
area centroid, so a cut-out inside the pad does not move it. The allowance added to the holes is the build's own
(`[fits] clearance`, as `clearance()`).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards import (Card, CardError, Convention, Outcome, Role, Rule, Source, Sourced, Spec, register_card,
                         rule, sourced, within)
from aicad.cards._core import by_text, project_allowance, range_text, rounded_rect, whole
from aicad.cards._geometry import (RectangleFit, add, as_point, box_middle, fit_rectangle, in_plane_distance, mean,
                                   mm_text, onto_plane, perpendiculars, point_text, rectangle_corners, scale, xyz)
from aicad.catalog import M4, M6, Bolt
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, mm

register_card(Card(
    name="vesa",
    title="VESA display mounts (FDMI MIS-D, MIS-E, MIS-F)",
    summary="The hole patterns on a display's back and the bracket pad that bears on them: 75 and 100mm squares "
            "(M4), 200 x 100mm (M4), 200 x 200mm and up (M6); the pad's limit, the holes and the screws' reach. "
            "MIS_D_TAPPED and MIS_E_TAPPED are the display's side: tapped M4 holes on its flat area. An adapter (a 75 "
            "monitor on a 100 arm) follows both patterns: the clearance side as the bracket (MIS_D(75), its pad on "
            "the monitor), the tapped side as the display's interface (MIS_D_TAPPED(100), the face the arm bears "
            "on).",
    keywords=("VESA", "FDMI", "MIS-D", "MIS-E", "MIS-F", "VESA 75", "VESA 100", "VESA 200", "75x75", "100x100",
              "200x100", "200x200", "monitor mount"),
    specs=("MIS_D", "MIS_E", "MIS_F", "MIS_D_TAPPED", "MIS_E_TAPPED"),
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
E1 = Source("aicad 1e research, the VESA bracket reference", "must-have m4-screws", "typical",
            note="evals/tasks/fresh/vesa_bracket/reference.md, from FDMI's 7.4mm beyond a 2.6mm bracket")
FULLER_TAP = Source("Fuller Fasteners, Recommended Tapping Drill Size", "ISO metric coarse: M4 x 0.7, 3.3mm", "maker",
                    url="https://fullerfasteners.com/tech/recommended-tapping-drill-size/",
                    note="ISO 2306's drill for the coarse M4; Engineers Edge's ISO metric tapping drills (80% "
                         "engagement) and Bolt Depot's metric tap chart give the same")
OPTIMAS = Source("Optimas, ISO Metric Thread Dimensions", "coarse thread, M4 x 0.7: the female thread's minor diameter "
                 "D1 3.242mm", "maker", url="https://optimas.com/technical-resources/metric-thread-dimensions/",
                 note="D1 = D - 1.0825P (ISO 724), the least a 6H minor diameter may be; RoyMech's tolerance tables "
                      "the same")
ADAPTERS = Source("aicad's reading of FDMI for an adapter plate", "each side follows its own part of the standard: "
                  "the side bolted to the display as a bracket, the side a mount bolts to as a display's back",
                  "typical", note="no maker or standard states it; Ergomart's adaptor guide shows 75/100 plates "
                  "carrying both patterns, without saying how either side is drilled")
F_HOLE = Source("aicad, from FDMI's Part F tolerance", "M6 + 4 x 0.5mm, as B to E's 5mm is M4 + 4 x 0.25mm",
                "typical", note="the summary gives no Part F bracket hole; this is the same reasoning, inferred")

# the values whose only source is the public summary (the meta-test's `PUBLIC_ONLY`): fields, rule and convention ids
PUBLIC_ONLY = frozenset({
    "width", "height", "position_tol", "hole", "hole_max", "pad_margin", "pad_corner", "flat_margin", "flat_corner",
    "pad_w", "pad_h", "flat_w", "flat_h", "centring", "reach", "plate", "max_mass", "reach_min", "reach_max",
    "hole_depth_max", "strip_max", "contact_min", "grip_min", "step",
    "pattern", "centred", "pad-size", "hole", "pad-only", "flat-area", "strips", "screw-reach", "flat-face", "thread",
})

# --- values, one per line ----------------------------------------------------------------------------------------

M4_POSITION = sourced(0.25 * mm, W_NOTES)      # each hole within this of its nominal place
M4_HOLE = sourced(5 * mm, W_NOTES)             # the bracket's hole, sized for that tolerance in screen and bracket
M4_HOLE_MIN = sourced(4.5 * mm, ISO_273)       # ISO 273 medium clearance, M4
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
F_STEP = sourced(100 * mm, W_F)                # Part F patterns, and the holes along their edges, go in these steps
M4_TAP = sourced(3.3 * mm, FULLER_TAP)         # a tapped side's hole: the M4 tap drill
M4_MINOR = sourced(3.242 * mm, OPTIMAS)        # ... at least the female thread's minor diameter
CENTRING = sourced(FLAT_MARGIN - PAD_MARGIN, W_NOTES)  # the pad's centring: what the flat area leaves past the pad
F_HOLE_NOMINAL = sourced(M6.d + 4 * M6_POSITION, F_HOLE, typical=True)  # Part F's largest hole, before the allowance

_SAMPLES = range(10, 81, 10)  # degrees round each envelope corner where pad-size probes for material
_SIDE_STEPS = tuple(i / 4 for i in range(-4, 5))  # along each envelope side, -1 to 1 of its straight half-length
_ARC = range(0, 91, 10)  # degrees round each flat-area corner, its ends with it, where flat-face probes the face
_PROBE = 0.05  # mm beyond the envelope
_RING = 1.0  # mm beyond a bracket hole's wall where centred probes the pad round it (past a small mouth chamfer)
_RING_STEPS = 8  # directions round each hole where it probes


# --- every number a rule or convention states is formatted from the Sourced it rests on (`range_text`, `by_text`) --


# --- rules ---------------------------------------------------------------------------------------------------------

def _holes(m) -> list:
    return [xyz(p) for p in m.points("holes")]


def _shut(m, points) -> str | None:
    """The first hole that does not open on the pad, as a message, or None. A hole's centre, moved into the pad's
    plane, is never on the face it opens on (it is in the hole); on the pad, the hole never cuts it: drilled blind
    from the far face, no screw reaches it from the mount's side."""
    n, on = m.normal("pad"), xyz(m.center("pad"))
    for k, p in enumerate(points, start=1):
        if m.inside("pad", as_point(onto_plane(p, on, n))):
            return f"hole {k} at {point_text(p)} does not open on the pad: drilled from the far face?"
    return None


def _fit(points, spec: "VesaMount") -> RectangleFit | None:
    """`points` fitted to `spec`'s rectangle, its other holes on the family's places (`_extra_places`)."""
    return fit_rectangle(points, spec.width.value, spec.height.value, spec.position_tol.value, spec._extra_places)


def _pattern(m, spec):
    points = _holes(m)
    want = f"{spec.pattern_text}, each within {spec.position_tol} of its place"
    fit = _fit(points, spec)
    if fit is None:
        return Outcome(False, f"{len(points)} holes, not on a rectangle", want)
    lu, lv = fit.sides
    measured = f"{len(points)} holes on {mm_text(lu)} x {mm_text(lv)}, the worst {mm_text(fit.worst)} from its place"
    if fit.stray:
        measured += f", {len(fit.stray)} more, up to {mm_text(fit.stray[0])} from any place"
    ok = spec._count_ok(len(points)) and not fit.stray and fit.worst <= spec.position_tol.value + 1e-9
    return Outcome(ok, measured, want)


pattern = rule("pattern", f"the holes are on the pattern, each within {M4_POSITION} of its place", source=W_NOTES,
               needs=("holes",))(_pattern)
pattern_f = rule("pattern", f"the holes are on the pattern, each within {M6_POSITION} of its place: the corners, and "
                 f"others only every {F_STEP} along the edges", source=W_F, needs=("holes",))(_pattern)


def _unringed(m, points) -> str | None:
    """The first hole the pad does not stand round, as a message, or None: of the points `_RING` beyond its wall, in
    `_RING_STEPS` directions in the pad's plane, at least one must lie on the pad. A hole whose centre is off the pad
    (`_shut` passes it) may lie beside the pad rather than in it: a pad smaller than the pattern. One, not all: a hole
    breaking the pad's edge (a pad off centre, or cut small) is the `centred` or `pad-size` fault, not this one."""
    n, on = m.normal("pad"), xyz(m.center("pad"))
    r = m.diameter("holes").value / 2 + _RING
    u, v = perpendiculars(n)
    for k, p in enumerate(points, start=1):
        ring = [add(p, add(scale(u, r * math.cos(t)), scale(v, r * math.sin(t))))
                for t in (2 * math.pi * i / _RING_STEPS for i in range(_RING_STEPS))]
        on_pad = sum(m.inside("pad", as_point(onto_plane(q, on, n))) for q in ring)
        if not on_pad:
            return (f"hole {k} at {point_text(p)}: the pad does not stand round it (a pad smaller than the "
                    "pattern?)")
    return None


def _centred(m, spec):
    points = _holes(m)
    want = f"<= {spec.centring} from the pad's middle"
    shut = _shut(m, points) or _unringed(m, points)
    if shut is not None:
        return Outcome(False, shut, f"each hole opening on the pad, {want}")
    corners = rectangle_corners(points)
    if corners is None:
        return Outcome(False, f"{len(points)} holes, no rectangle to centre", want)
    off = in_plane_distance(mean(corners), box_middle(m.bbox("pad")), m.normal("pad"))
    return Outcome(off <= spec.centring.value + 1e-9, Quantity(round(off, 6) + 0.0, "length"), want)


centred = rule("centred", "each hole opens on the pad (in it, not beside it), and the pattern is centred on it, "
               f"within {CENTRING} of the middle of its outline", source=W_NOTES, needs=("pad", "holes"))(_centred)


@rule("pad-size", f"the pad lies within the pattern plus {PAD_MARGIN} all round, its corners rounded at least "
      f"{PAD_CORNER}", source=W_NOTES, needs=("pad", "holes"))
def pad_size(m, spec):
    """The extent first; then the holes' rectangle, failing when they lie on none (the envelope is measured from
    it); then the envelope's straight sides, where material past one is the pad reaching beyond the
    pattern plus `pad_margin` (a full-size pad off centre); then the envelope's rounded corners."""
    a, b = (q.value for q in m.extent("pad"))
    big, small = sorted((spec.pad_w.value, spec.pad_h.value), reverse=True)
    size = f"{mm_text(a)} x {mm_text(b)}"
    want = (f"at most {mm_text(spec.pad_w.value)} x {mm_text(spec.pad_h.value)} (the pattern plus {spec.pad_margin} "
            f"all round), corners R >= {spec.pad_corner}")
    if a > big + 1e-9 or b > small + 1e-9:
        return Outcome(False, size, want)
    points = _holes(m)
    fit = _fit(points, spec)
    if fit is None:  # no envelope to measure against: a check that measured nothing proves nothing, so it fails
        return Outcome(False, f"{size}, but the {len(points)} holes lie on no rectangle: no envelope to check the "
                       "pad against", want)
    n, on_pad = m.normal("pad"), xyz(m.center("pad"))

    def on_the_pad(x: float, y: float) -> bool:
        p = onto_plane(fit.at(x, y), on_pad, n)
        return m.inside("pad", as_point(p))

    margin, corner = spec.pad_margin.value, spec.pad_corner.value
    inset = margin - corner  # the envelope's corner arcs' centres, past the holes
    out = margin + _PROBE
    for su, sv in ((1, 0), (-1, 0), (0, 1), (0, -1)):  # the straight sides, between the corner arcs
        for t in _SIDE_STEPS:
            x = su * (fit.w / 2 + out) if su else t * (fit.w / 2 + inset)
            y = sv * (fit.h / 2 + out) if sv else t * (fit.h / 2 + inset)
            if on_the_pad(x, y):
                ends = [fit.at(su * fit.w / 2 if su else k * fit.w / 2, sv * fit.h / 2 if sv else k * fit.h / 2)
                        for k in (-1, 1)]
                off = in_plane_distance(fit.centre, box_middle(m.bbox("pad")), n)
                return Outcome(False, f"{size}, reaching past the pattern plus {spec.pad_margin} beside the holes at "
                               f"{point_text(ends[0])} and {point_text(ends[1])}, its middle {mm_text(off)} from "
                               "the pattern's centre", want)
    radius = corner + _PROBE
    for su in (-1, 1):
        for sv in (-1, 1):
            for degrees in _SAMPLES:
                t = math.radians(degrees)
                x = su * (fit.w / 2 + inset + radius * math.cos(t))
                y = sv * (fit.h / 2 + inset + radius * math.sin(t))
                if on_the_pad(x, y):
                    return Outcome(False, f"{size}, a corner sharper than R{corner:g} by the hole at "
                                   f"{point_text(fit.at(su * fit.w / 2, sv * fit.h / 2))}", want)
    return Outcome(True, size, want)


def _band(spec) -> tuple[float, float, str]:
    """`(least, most, expected)` of a hole (mm): `hole_min` to `hole_max` plus the project's allowance."""
    a = project_allowance()
    hi = spec.hole_max.value + a.value
    return spec.hole_min.value, hi, (f"{spec.hole_min} to {mm_text(hi)} ({spec._largest} plus the project's {a} "
                                     "allowance)")


def _hole(m, spec):
    d = m.diameter("holes")
    lo, hi, want = _band(spec)
    return Outcome(lo - 1e-9 <= d.value <= hi + 1e-9, d, want)


hole = rule("hole", f"the holes clear the screw: at least ISO 273's clearance, at most the standard's {M4_HOLE} plus "
            "the project's clearance allowance", source=W_NOTES, needs=("holes",))(_hole)
hole_f = rule("hole", f"the holes clear the {M6} screw: at least ISO 273's clearance, at most {F_HOLE_NOMINAL} ({M6} "
              f"and twice the {M6_POSITION} tolerance each side) plus the project's clearance allowance",
              source=F_HOLE, needs=("holes",))(_hole)


@rule("reach", f"the plate is {range_text(M4_SCREW_LENGTH - M4_REACH_MAX, M4_SCREW_LENGTH - M4_REACH_MIN)} thick at "
      f"the holes, so the {M4} x {M4_SCREW_LENGTH} screw reaches {range_text(M4_REACH_MIN, M4_REACH_MAX)} into the "
      "display", source=W_PARTS, needs=("pad", "screw_seat"))
def reach(m, spec):
    t = m.distance("screw_seat", "pad")
    lo, hi = spec.screw_length - spec.reach_max, spec.screw_length - spec.reach_min
    outcome = within(t, lo, hi)
    return Outcome(outcome.ok, t, f"{outcome.expected} (the {spec.screw} x {spec.screw_length} screw reaching "
                   f"{spec.reach_min} to {spec.reach_max} past it)")


# --- rules: a tapped side (the display's interface) ----------------------------------------------------------------

@rule("tapped", f"the holes are tapped for the {M4} the mount's screws thread into: drilled from its thread's least "
      f"minor diameter, {M4_MINOR}, to the tap drill, {M4_TAP}, plus the project's clearance allowance",
      source=FULLER_TAP, needs=("holes",))
def tapped_hole(m, spec):
    d = m.diameter("holes")
    lo, hi, want = _band(spec)
    measured = d
    if d.value > hi + 1e-9 and d.value >= M4_HOLE_MIN.value - 1e-9:
        measured = f"{d}: a clearance hole, nothing for the screw to thread: the bracket side follows {spec.bracket}"
    elif d.value < lo - 1e-9:
        measured = f"{d}: under the thread's minor diameter, the tap binds"
    return Outcome(lo - 1e-9 <= d.value <= hi + 1e-9, measured, want)


@rule("flat-face", f"the face the mount's bracket bears on is flat at least the pattern plus {FLAT_MARGIN} all round, "
      f"its corners rounded at most {FLAT_CORNER}: the display's flat area, which takes the largest pad (the pattern "
      f"plus {PAD_MARGIN}) and its centring", source=W_NOTES, needs=("pad", "holes"))
def flat_face(m, spec):
    """The holes' rectangle first (the flat area is measured from it); then points just inside the flat area's
    straight sides, then round its corners (an arc of `flat_corner`), each on the face (`Measure.inside`)."""
    a, b = (q.value for q in m.extent("pad"))
    size = f"{mm_text(a)} x {mm_text(b)}"
    want = (f"at least {mm_text(spec.flat_w.value)} x {mm_text(spec.flat_h.value)} flat (the pattern plus "
            f"{spec.flat_margin} all round), corners R <= {spec.flat_corner}")
    points = _holes(m)
    fit = _fit(points, spec)
    if fit is None:
        return Outcome(False, f"{size}, but the {len(points)} holes lie on no rectangle: no flat area to check the "
                       "face against", want)
    n, on_face = m.normal("pad"), xyz(m.center("pad"))

    def on_the_face(x: float, y: float) -> bool:
        p = onto_plane(fit.at(x, y), on_face, n)
        return m.inside("pad", as_point(p))

    margin, corner = spec.flat_margin.value, spec.flat_corner.value
    inset = margin - corner  # the flat area's corner arcs' centres, past the holes
    inside = margin - _PROBE
    for su, sv in ((1, 0), (-1, 0), (0, 1), (0, -1)):  # the straight sides, between the corner arcs (their ends
        for t in _SIDE_STEPS[1:-1]:                     # are the arcs', probed with them)
            x = su * (fit.w / 2 + inside) if su else t * (fit.w / 2 + inset)
            y = sv * (fit.h / 2 + inside) if sv else t * (fit.h / 2 + inset)
            if not on_the_face(x, y):
                ends = [fit.at(su * fit.w / 2 if su else k * fit.w / 2, sv * fit.h / 2 if sv else k * fit.h / 2)
                        for k in (-1, 1)]
                return Outcome(False, f"{size}, short of the pattern plus {spec.flat_margin} beside the holes at "
                               f"{point_text(ends[0])} and {point_text(ends[1])}", want)
    radius = corner - _PROBE
    for su in (-1, 1):
        for sv in (-1, 1):
            for degrees in _ARC:
                t = math.radians(degrees)
                x = su * (fit.w / 2 + inset + radius * math.cos(t))
                y = sv * (fit.h / 2 + inset + radius * math.sin(t))
                if not on_the_face(x, y):
                    return Outcome(False, f"{size}, a corner rounder than R{corner:g} by the hole at "
                                   f"{point_text(fit.at(su * fit.w / 2, sv * fit.h / 2))}", want)
    return Outcome(True, size, want)


_STEP = 0.25  # mm between probes down a tapped hole
_WALL = 0.1  # mm outside a tapped hole's wall where its thread's material is probed
_BISECT = 12  # halvings of a step where a thread starts or ends: to about 0.06 micrometres


def _thread_run(m, centre, axis, r: float, need: float, deep: float = 0.0) -> float | None:
    """How far (mm) the hole whose axis pierces its face at `centre` is threaded: the run, from where it first is
    down the hole away from that face, over which its axis is open (no floor: a blind hole's ends there) and the
    body stands just outside its wall all round (it ends where the hole leaves the body). Mouth relief (a lead chamfer,
    a counterbore) starts the run below it, and the run is measured from there. Probed every `_STEP`, its ends
    bisected: the start looked for within `need` and two steps of the face, the run followed from its start until it
    ends, at most the more of `need` and `deep` (the holes' own span along the axis) and two steps. None when no
    material stands round the hole either way along it: the hole is not in the body of the pad's part."""
    a = axis
    u, v = perpendiculars(a)
    walls = (u, v, scale(u, -1.0), scale(v, -1.0))

    def threaded(d: float, down) -> bool:
        c = add(centre, scale(down, d))
        if m.in_body("pad", as_point(c)):
            return False
        return all(m.in_body("pad", as_point(add(c, scale(w, r + _WALL)))) for w in walls)

    samples = [k * _STEP for k in range(int((need + 2 * _STEP) / _STEP) + 1)]

    def walled(d: float, way) -> bool:
        c = add(centre, scale(way, d))
        return any(m.in_body("pad", as_point(add(c, scale(w, r + _WALL)))) for w in walls)

    # down the hole is the way the body stands round it, over the whole run looked at (a lead chamfer leaves the
    # first probes empty either way)
    hits = {sign: sum(walled(d, scale(a, sign)) for d in samples[1::2]) for sign in (1.0, -1.0)}
    if not any(hits.values()):
        return None
    down = scale(a, 1.0 if hits[1.0] >= hits[-1.0] else -1.0)
    flags = [threaded(d, down) for d in samples]
    if True not in flags:
        return 0.0
    i = flags.index(True)
    # follow the run from where it starts, past any mouth relief, until it ends: as far past its start as `need` or the
    # holes' own span, whichever is the more, and two steps
    while flags[-1] and samples[-1] < samples[i] + max(need, deep) + 2 * _STEP - 1e-9:
        samples.append(len(samples) * _STEP)
        flags.append(threaded(samples[-1], down))
    j = next((k for k in range(i, len(flags)) if not flags[k]), None)
    if j is None:
        return samples[-1] - samples[i]

    def edge(good: float, bad: float) -> float:
        for _ in range(_BISECT):
            mid = (good + bad) / 2
            good, bad = (mid, bad) if threaded(mid, down) else (good, mid)
        return good

    start = samples[i] if i == 0 else edge(samples[i], samples[i - 1])
    return edge(samples[j - 1], samples[j]) - start


@rule("thread", f"each tapped hole opens on the pad and is threaded at least {M4_REACH_MAX} deep, so the {M4} x "
      f"{M4_SCREW_LENGTH} screw "
      f"through a bracket {range_text(M4_SCREW_LENGTH - M4_REACH_MAX, M4_SCREW_LENGTH - M4_REACH_MIN)} thick, reaching "
      f"{range_text(M4_REACH_MIN, M4_REACH_MAX)}, neither bottoms out nor comes through", source=W_PARTS,
      needs=("holes", "pad"))
def thread(m, spec):
    """Each hole on its own (`_thread_run`), probed in the body of the part the face belongs to: a strip under some
    holes, or one blind hole among through holes, leaves the others short. Each must open on the pad (`_shut`): a
    hole drilled blind from the far face is threaded where no screw from the mount reaches."""
    need = spec.thread_min.value
    want = (f">= {spec.thread_min} each (the {spec.screw} x {spec.screw_length} screw reaching {spec.reach_min} to "
            f"{spec.reach_max} past its bracket)")
    axis = m.axis("holes")
    r = m.diameter("holes").value / 2
    points = _holes(m)
    lo, hi = m.span("holes", axis)
    runs = [_thread_run(m, p, axis, r, need, hi.value - lo.value) for p in points]
    lost = [k for k, run in enumerate(runs, start=1) if run is None]
    if lost:
        return Outcome(False, f"hole {lost[0]} at {point_text(points[lost[0] - 1])}: no material round it in the "
                       "pad's part (the holes in another part? bind the face of the part they are drilled in)", want)
    shut = _shut(m, points)  # threaded, but from the far face: the mount's screws never reach the thread
    if shut is not None:
        return Outcome(False, shut, want)
    short = [(k, run) for k, run in enumerate(runs, start=1) if run < need - 1e-6]
    if short:
        k, run = min(short, key=lambda s: s[1])
        return Outcome(False, f"hole {k} at {point_text(points[k - 1])}: threaded {mm_text(run)} deep", want)
    return Outcome(True, f"{len(runs)} holes, each threaded at least {spec.thread_min}", want)


# --- conventions ---------------------------------------------------------------------------------------------------

PAD_ONLY = Convention("pad-only", "The bracket touches the display only on the pad: nothing else of it (a rib, a "
                      "head, a hook) reaches the display's back.", W_NOTES)
_D100_FLAT = 100 * mm + 2 * FLAT_MARGIN
FLAT_AREA = Convention("flat-area", f"The display's flat area round the pattern (the pattern plus {FLAT_MARGIN} all "
                       f"round, corners R <= {FLAT_CORNER}; {by_text(_D100_FLAT, _D100_FLAT)} for MIS-D 100) is "
                       "taken as all the display offers: the pad sits inside it, and anything beyond it clears the "
                       "display's back.", W_NOTES)
INSTALL = Convention("install-order", "The install order is stated (the pad screwed to the display first, on a "
                     "table, then the display hung or the arm fixed), and each screw is reached with a driver in "
                     "that order.", DELL)
SCREWS = Convention("screws", f"The screws are named, one in each hole: {M4} x {M4_SCREW_LENGTH} through a {PLATE} "
                    f"pad, or as long as the pad is thick at its holes plus {range_text(M4_REACH_MIN, M4_REACH_MAX)}; "
                    "the display maker's own, when it supplies them.", DELL)
ADAPTER = Convention("adapter", "An adapter between two patterns follows both: the side bolted to the display as the "
                     "bracket (its clearance holes, its pad on the display), the side the mount bolts to as the "
                     "display's interface (MIS_D_TAPPED, MIS_E_TAPPED); the first side's screw heads sit below the "
                     "face the mount bears on (counterbored or countersunk), so nothing stands in its flat area.",
                     ADAPTERS)
TAPPED_SCREWS = Convention("tapped-screws", f"The mount's screws are named: {M4} x {M4_SCREW_LENGTH} through the "
                           f"standard's {PLATE} bracket, or the bracket's thickness plus at most the holes' thread; "
                           f"the holes tapped {M4} (6H) after the {M4_TAP} drill.", FULLER_TAP)
STRIPS = Convention("strips", f"A Part F bracket is two strips on the left and right (or top and bottom) rows of "
                    f"holes, each at most {F_STRIP} wide, bearing on the display's mounting area (at least "
                    f"{F_CONTACT} wide) with at least {F_GRIP} of grip round each {M6} hole.", W_F)
SCREW_REACH = Convention("screw-reach", f"The {M6} screws are as long as the bracket is thick at the holes plus "
                         f"{range_text(M6_REACH_MIN, M6_REACH_MAX)} (the display's holes are at most {M6_HOLE_DEPTH} "
                         "deep), named with the install order.", W_F)


# --- specs ---------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class VesaMount(Spec):
    """A VESA FDMI mounting interface: the hole pattern (`width` across, `height` up, as seen from the display's
    back), each hole within `position_tol` of its place, the bracket's holes `hole_min` to `hole_max` across (and the
    project's clearance allowance over it), and the most the display may weigh. `screw` is the catalog bolt.
    `pattern()` gives the holes for `Holes(at=)`."""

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

    @property
    def _largest(self) -> str:
        """`hole_max` in words, for the hole rule's expected value."""
        return f"the standard's {self.hole_max}"

    def _extra_places(self, w: float, h: float) -> list[tuple[float, float]]:
        """The holes besides the corners, `(along width, along height)` from the centre (mm), for this spec's own
        `w` = `width` and `h` = `height`: `fit_rectangle` maps them when the holes lie turned."""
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

    def flat_outline(self) -> Sketch:
        """The display's least flat area round the pattern, the face the pad bears on."""
        # `flat_w` x `flat_h` about the pattern's centre, its corners rounded `flat_corner`
        return rounded_rect(self.flat_w, self.flat_h, self.flat_corner)

    def pad_outline(self) -> Sketch:
        """The largest pad, `pad_w` x `pad_h` about the pattern's centre with its corners rounded `pad_corner`,
        `width` along u: `Extrude(spec.pad_outline(), spec.plate)`."""
        return rounded_rect(self.pad_w, self.pad_h, self.pad_corner)


def _centre_values(width: int, height: int, max_mass: Sourced) -> dict:
    """The values of a Parts B to E centre mount of `width` x `height` (mm)."""
    return dict(
        width=sourced(width * mm, W_CENTRE), height=sourced(height * mm, W_CENTRE), position_tol=M4_POSITION,
        hole_min=M4_HOLE_MIN, hole_max=M4_HOLE, max_mass=max_mass, hole=M4_HOLE, pad_margin=PAD_MARGIN,
        pad_corner=PAD_CORNER,
        pad_w=sourced((width * mm) + 2 * PAD_MARGIN, W_NOTES), pad_h=sourced((height * mm) + 2 * PAD_MARGIN, W_NOTES),
        flat_margin=FLAT_MARGIN, flat_corner=FLAT_CORNER,
        flat_w=sourced((width * mm) + 2 * FLAT_MARGIN, W_NOTES),
        flat_h=sourced((height * mm) + 2 * FLAT_MARGIN, W_NOTES),
        centring=CENTRING, plate=PLATE, screw_length=M4_SCREW_LENGTH,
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
        """The middle of each long side: `MIS_E(100, 200)` is the spec itself turned, its long sides its height."""
        return _e_places(w, h)


def _e_places(w: float, h: float) -> list[tuple[float, float]]:
    """Part E's holes besides the corners: the middle of each long side."""
    return [(0.0, -h / 2), (0.0, h / 2)] if w >= h else [(-w / 2, 0.0), (w / 2, 0.0)]


@dataclass(frozen=True)
class _Tapped(VesaMount):
    """The display's side of a Parts B to E interface: tapped holes (`hole` the tap drill, `hole_min` to `hole_max`
    and the project's clearance allowance)
    the mount's M4 x `screw_length` screws thread into, reaching `reach_min` to `reach_max` past the bracket, each
    hole threaded at least `thread_min`, on a face at least the display's flat area (`flat_w` x `flat_h`, the pattern
    plus `flat_margin` all round, corners at most `flat_corner`)."""

    roles: ClassVar[tuple[Role, ...]] = (
        Role("pad", "face", "the face the mount's bracket bears on: the display's back, or an adapter's tapped side"),
        Role("holes", "pattern", "the tapped holes the mount's screws thread into"),
    )
    rules: ClassVar[tuple[Rule, ...]] = (pattern, tapped_hole, flat_face, thread)
    conventions: ClassVar[tuple[Convention, ...]] = (ADAPTER, TAPPED_SCREWS, INSTALL)

    hole: Sourced
    flat_margin: Sourced
    flat_corner: Sourced
    flat_w: Sourced
    flat_h: Sourced
    screw_length: Sourced
    reach_min: Sourced
    reach_max: Sourced
    thread_min: Sourced

    def flat_outline(self) -> Sketch:
        """The display's least flat area round the pattern, the tapped side's face."""
        # `flat_w` x `flat_h` about the pattern's centre, its corners rounded `flat_corner`: `Extrude(..., t)`
        return rounded_rect(self.flat_w, self.flat_h, self.flat_corner)

    @property
    def _largest(self) -> str:
        return f"the {self.hole_max} tap drill"

    @property
    def bracket(self) -> str:
        """The constructor call of the bracket's side of the same pattern."""
        # MIS_D(100) for MIS_D_TAPPED(100), MIS_E(200, 100) for MIS_E_TAPPED(200, 100)
        size = ", ".join(f"{v:g}" for v in dict.fromkeys((self.width.value, self.height.value)))
        return f"MIS_{type(self).__name__[3]}({size})"


@dataclass(frozen=True)
class MisDTapped(_Tapped):
    """FDMI Part D's display side: four tapped M4 holes on a 75 or 100mm square."""

    family: ClassVar[str] = "square"


@dataclass(frozen=True)
class MisETapped(_Tapped):
    """FDMI Part E's display side: six tapped M4 holes on 200 x 100mm."""

    family: ClassVar[str] = "rectangle"

    def _extra_places(self, w, h):
        """The middle of each long side, as `MisE`'s."""
        return _e_places(w, h)


@dataclass(frozen=True)
class MisF(VesaMount):
    """FDMI Part F (M6): the corners of a `width` x `height` pattern, and any other holes only every `step` along
    its edges; the bracket is two strips on opposite rows (a convention); M6 screws reaching `reach_min` to `reach_max`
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
    step: Sourced

    @property
    def pattern_text(self) -> str:
        return (f"the 4 corners of a {self.width.value:g} x {self.height.value:g}mm rectangle, any other holes "
                f"every {self.step} along its edges")

    def _count_ok(self, n: int) -> bool:
        """The corners at least: a display may omit the holes between them (W_F)."""
        return n >= 4

    @property
    def _largest(self) -> str:
        return str(self.hole_max)

    def _extra_places(self, w, h):
        """Every `step` along each edge, between the corners."""
        step = self.step.value
        along_w = [(-w / 2 + step * i, y) for i in range(1, round(w / step)) for y in (-h / 2, h / 2)]
        along_h = [(x, -h / 2 + step * i) for i in range(1, round(h / step)) for x in (-w / 2, w / 2)]
        return along_w + along_h

    def pattern(self) -> list[tuple[Quantity, Quantity]]:
        """The four corners, counter-clockwise from (-u, -v), for `Holes(at=)`: the holes every display has."""
        return super().pattern()[:4]


# --- the spec constructors ---------------------------------------------------------------------------------------

D_SIZES = (75, 100)
E_SIZES = ((200, 100), (100, 200))
F_SIZES = tuple(range(200, 1001, round(F_STEP.value)))


def _tapped_values(width: int, height: int, max_mass: Sourced) -> dict:
    """The values of a Parts B to E display side of `width` x `height` (mm): the pattern, the M4 tap drill, the
    display's flat area and the screw's reach, each thread at least `thread_min`."""
    return dict(
        width=sourced(width * mm, W_CENTRE), height=sourced(height * mm, W_CENTRE), position_tol=M4_POSITION,
        hole_min=M4_MINOR, hole_max=M4_TAP, max_mass=max_mass, hole=M4_TAP,
        flat_margin=FLAT_MARGIN, flat_corner=FLAT_CORNER, flat_w=sourced((width * mm) + 2 * FLAT_MARGIN, W_NOTES),
        flat_h=sourced((height * mm) + 2 * FLAT_MARGIN, W_NOTES), screw_length=M4_SCREW_LENGTH,
        reach_min=M4_REACH_MIN, reach_max=M4_REACH_MAX, thread_min=M4_REACH_MAX,
    )


def MIS_D(pitch: int = 100) -> MisD:
    """VESA MIS-D 75 or 100: four M4 holes on the square, the pad, screws and holes (FDMI Part D).

    Displays 12 to 22.9in. A plate drilled for both squares is a MIS-D 100 bracket: follow MIS_D(100). The display's
    side, tapped (an adapter's tapped side), is MIS_D_TAPPED(pitch)."""
    size = whole(pitch)
    if size not in D_SIZES:
        raise CardError(f"vesa.MIS_D({pitch!r}): MIS-D is a 75 or 100mm square: MIS_D(75) or MIS_D(100); 200 x 100 "
                        "is MIS_E(200, 100), 200 x 200 and up MIS_F(w, h)", code="unknown-spec")
    return MisD(f"MIS-D {size}", **_centre_values(size, size, D75_MASS if size == 75 else D100_MASS))


def MIS_E(w: int = 200, h: int = 100) -> MisE:
    """VESA MIS-E 200 x 100: six M4 holes, the pad, screws and holes (FDMI Part E).

    Displays 23 to 30.9in. MIS_E(100, 200) is the same pattern turned. The display's side is MIS_E_TAPPED(w, h)."""
    size = (whole(w), whole(h))
    if size not in E_SIZES:
        raise CardError(f"vesa.MIS_E({w!r}, {h!r}): MIS-E is 200 x 100mm: MIS_E(200, 100), or MIS_E(100, 200) "
                        "turned; 75 and 100 squares are MIS_D, 200 x 200 and up MIS_F(w, h)", code="unknown-spec")
    return MisE(f"MIS-E {size[0]} x {size[1]}", **_centre_values(*size, E_MASS))


def MIS_D_TAPPED(pitch: int = 100) -> MisDTapped:
    """VESA MIS-D 75 or 100, the display's side: four tapped M4 holes on the display's flat area.

    An adapter's tapped side, the face a mount's MIS_D bracket bolts to, follows it."""
    size = whole(pitch)
    if size not in D_SIZES:
        raise CardError(f"vesa.MIS_D_TAPPED({pitch!r}): MIS-D is a 75 or 100mm square: MIS_D_TAPPED(75) or "
                        "MIS_D_TAPPED(100); 200 x 100 is MIS_E_TAPPED(200, 100)", code="unknown-spec")
    return MisDTapped(f"MIS-D {size} tapped", **_tapped_values(size, size, D75_MASS if size == 75 else D100_MASS))


def MIS_E_TAPPED(w: int = 200, h: int = 100) -> MisETapped:
    """VESA MIS-E 200 x 100, the display's side: six tapped M4 holes on the display's flat area.

    MIS_E_TAPPED(100, 200) is the same pattern turned. Part F's tapped M6 side is not carded."""
    size = (whole(w), whole(h))
    if size not in E_SIZES:
        raise CardError(f"vesa.MIS_E_TAPPED({w!r}, {h!r}): MIS-E is 200 x 100mm: MIS_E_TAPPED(200, 100), or "
                        "MIS_E_TAPPED(100, 200) turned; 75 and 100 squares are MIS_D_TAPPED", code="unknown-spec")
    return MisETapped(f"MIS-E {size[0]} x {size[1]} tapped", **_tapped_values(*size, E_MASS))


def MIS_F(w: int = 200, h: int = 200) -> MisF:
    """VESA MIS-F w x h with M6: the corners, 200 to 1000mm in 100mm steps, and the holes (FDMI Part F).

    Displays 31in and up. The 2006 standard's patterns are square; non-square ones (400 x 200) are makers' common
    practice. Only the bracket's side is carded."""
    sw, sh = whole(w), whole(h)
    if sw not in F_SIZES or sh not in F_SIZES:
        raise CardError(f"vesa.MIS_F({w!r}, {h!r}): MIS-F sides are 200 to 1000mm in {F_STEP} steps "
                        f"({', '.join(map(str, F_SIZES))}), e.g. MIS_F(200, 200) or MIS_F(400, 200)",
                        code="unknown-spec")
    source = W_F if sw == sh else W_F_DEV
    return MisF(f"MIS-F {sw} x {sh}", width=sourced(sw * mm, source), height=sourced(sh * mm, source),
                position_tol=M6_POSITION, hole_min=M6_HOLE_MIN,
                hole_max=F_HOLE_NOMINAL, max_mass=F_MASS,
                reach_min=M6_REACH_MIN, reach_max=M6_REACH_MAX, hole_depth_max=M6_HOLE_DEPTH, strip_max=F_STRIP,
                contact_min=F_CONTACT, grip_min=F_GRIP, step=F_STEP)


EXAMPLES = (MIS_D(100), MIS_D(75), MIS_E(200, 100), MIS_F(200, 200), MIS_D_TAPPED(100), MIS_E_TAPPED(200, 100))
