"""The `arca` card: the Arca-Swiss dovetail, the 38mm (1.5in) quick-release plate and rail most tripod heads and
clamps take. Arca-Swiss never published a standard; the card rests on Really Right Stuff's published dovetail drawing
(its "1.5in Dovetail Standard"), with Wimberley's plate instructions for the conventions. One spec constructor,
`dovetail()`.

    from aicad.cards import arca
    spec = arca.dovetail()
    self.section = Datum.frame(normal="+y")                        # the plate runs along y
    self.plate = Extrude(spec.profile().on(self.section), 90 * mm)  # its clamp face at z=0, facing down
    self.follows(spec, clamp_face=self.plate.side["clamp"], load_face=self.plate.side["load"],
                 bevel=self.plate.side["bevel"], other_bevel=self.plate.side["other_bevel"])

The plate's `clamp_face` is the face that sits on the clamp's base: the dovetail's wide side. Its bevels rise
inward from just above it at 45deg, so the clamp's jaws close over them and pull the plate down. `load_face` is the
face the camera or load sits on; `bevel` and `other_bevel` are the two bevels, one on each long side.
`profile(height)` is the section in the sketch's (u, v): u across the dovetail, v up from the clamp face (v=0) to the
load face (v=height); extrude it along the plate's length.

Every value is sourced; where each comes from, and which values the research corrected, is in
`docs/superpowers/research/cards/arca.md`. The dovetail is RRS's drawing: 1.500in wide from 0.075in above the clamp
face (its edges rounded R0.063in), 45deg bevels above, 1.446 to 1.452in across them 0.100in above the clamp face.
AFX's readers' measures across makers (`public`, in `PUBLIC_ONLY`) give the spread clamps take and the usual edge.

How the rules measure: each bevel is a plane (`Measure.normal`, and `Measure.center` on it). The dovetail's base is
the face its bevels face away from: the clamp face, or, on a plate drawn upside down, the load face. `widest-at-clamp`
asks that it be the clamp face (a plate upside down fails it alone); `width` is the distance between the bevel planes
at the gauge height above the base, in the section square to their line; `bevel-angle` is each bevel's angle to the
clamp face; `edge-height` how far the bevels reach from the base (`Measure.span`). The faces' widths decide nothing:
RRS's own plate has a 34.9mm clamp face under a body as wide as its dovetail.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards import (Card, CardError, Convention, Outcome, Role, Rule, Source, Sourced, Spec, register_card,
                         rule, sourced)
from aicad.cards._geometry import cross, dot, mm_text, norm, scale, sub, xyz
from aicad.catalog import M3, UNC1_4_20
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, deg, inch, mm

register_card(Card(
    name="arca",
    title="Arca-Swiss dovetail (the 38mm quick-release plate and rail)",
    summary="The dovetail most tripod heads and clamps take: wide at the clamp face, 45deg bevels rising inward, "
            "1.446 to 1.452in across them 0.100in up (RRS's drawing), reaching at least 0.190in; the section as a "
            "sketch; stop screws at both ends, a slot for the camera screw, an anti-twist lip or pin.",
    keywords=("Arca", "Arca-Swiss", "Arca Swiss", "arca-type", "arca type", "arca plate", "arca rail",
              "quick release plate", "quick-release plate", "QR plate", "dovetail plate", "dovetail"),
    specs=("dovetail",),
    module="aicad.cards.arca",
))

# generic words: found by `aicad catalog`, never a `card-available` hint on their own (a woodworker's dovetail)
WEAK_KEYWORDS = ("dovetail", "quick release plate", "quick-release plate", "QR plate")

# --- sources (docs/superpowers/research/cards/arca.md, read 2026-10-06) --------------------------------------------

_RRS = "https://kb.reallyrightstuff.com/knowledge/what-is-the-rrs-dovetail-standard-1"
RRS_DRAWING = Source("Really Right Stuff, What is the RRS-Dovetail Standard? (the RRS 1.5in Dovetail Standard "
                     "drawing)", "the dovetail section", "maker", url=_RRS)
WIMBERLEY = Source("Wimberley, P-35 Quick-release Lens Plate instructions", "installation steps 1 to 3; the additional "
                   "anti-twist feature; package contents and dimensions", "maker",
                   url="https://www.tripodhead.com/products/instructions-p-35.pdf")
AFX = Source("AFX, Arca Swiss style plates and clamp cross reference (2015-11-21)", "plate width lower / upper edge "
             "height, by vendor", "public", url="http://www.afximages.com/stuff/arca-plates-xref.html",
             note="readers' caliper measures across makers (to about 0.5mm, by its own account); no maker publishes a "
                  "spread across makers' plates and clamps")

# the values whose only source is a public summary (the meta-test's `PUBLIC_ONLY`): fields, rule and convention ids
PUBLIC_ONLY = frozenset({"spread", "edge_h"})

# --- values, one per line ----------------------------------------------------------------------------------------

WIDTH = sourced(1.500 * inch, RRS_DRAWING)         # 38.1mm: the dovetail's full width ...
FOOT = sourced(0.075 * inch, RRS_DRAWING)          # ... reached this far above the clamp face, where the bevels start
CORNER = sourced(0.063 * inch, RRS_DRAWING)        # the clamp face's two edges rounded: the face itself is 34.9mm
GAUGE_H = sourced(0.100 * inch, RRS_DRAWING)       # the gauge line, above the clamp face (basic) ...
GAUGE_MIN = sourced(1.446 * inch, RRS_DRAWING)     # ... the width across the bevels there, "post-finish"
GAUGE_MAX = sourced(1.452 * inch, RRS_DRAWING)
SPREAD = sourced(0.3 * mm, AFX, typical=True)      # makers' full widths 37.8 (PMG) to 38.1mm (Kirk), in each other's clamps
BEVEL_ANGLE = sourced(45 * deg, RRS_DRAWING)       # each bevel to the clamp face ...
BEVEL_TOL = sourced(0.5 * deg, RRS_DRAWING)        # ... +/- this
EDGE_MIN = sourced(0.190 * inch, RRS_DRAWING)      # the bevels reach at least this far above the clamp face
EDGE_H = sourced(5.0 * mm, AFX, typical=True)      # how far profile() draws them: RRS's and Benro's plates measure 5.0
PLATE_H = sourced(0.4 * inch, WIMBERLEY)           # profile()'s height: Wimberley's P-35, 1.5 x 0.4in
STOP_LENGTH = sourced(6 * mm, WIMBERLEY)           # the M3 stop screws' length
MOUNT_LENGTH = sourced(0.5 * inch, WIMBERLEY)      # the 1/4-20 mounting screws' length

_FACING = 1e-6  # a bevel whose normal is within this (as a cosine) of square to the clamp face faces neither way
_PARALLEL = 1e-6  # the bevels' line within this (as a cosine) of square to the base runs along it


def _mm(q: Quantity) -> str:
    """A length as a rule states it, to 0.01mm: `36.73mm`."""
    return mm_text(q.value)


def _plain(q: Quantity) -> Quantity:
    """A `Sourced` as the plain quantity geometry takes."""
    return Quantity(q.value, q.dim)


def _unit(v):
    return scale(v, 1 / norm(v))


# --- the dovetail as measured ------------------------------------------------------------------------------------

BEVELS = ("bevel", "other_bevel")


@dataclass(frozen=True)
class _Section:
    """The dovetail measured from its base face: `base` (the role), `on` a point on it, `up` the unit direction into
    the plate from it, `across` the unit direction across the bevels in the section square to their line, and each
    bevel's plane `(point, normal)`."""

    base: str
    on: tuple
    up: tuple
    across: tuple
    planes: tuple

    def width_at(self, h: float) -> float:
        """The distance between the two bevel planes `h` above the base, across the dovetail."""
        s = []
        for p, n in self.planes:
            s.append((dot(n, p) - dot(n, self.on) - h * dot(n, self.up)) / dot(n, self.across))
        return abs(s[0] - s[1])

    def reach(self, m) -> float:
        """How far the bevels reach from the base, into the plate."""
        return max(m.span(r, self.up)[1].value for r in BEVELS) - dot(self.on, self.up)


def _section(m) -> _Section | str:
    """The dovetail measured from its base (the face its bevels face away from), or why there is none: the bevels
    facing different ways, square to the clamp face, parallel, not along the base, or facing each other."""
    nc = m.normal("clamp_face")
    planes = tuple((xyz(m.center(r)), m.normal(r)) for r in BEVELS)
    facing = [dot(n, nc) for _, n in planes]  # < 0: the bevel faces away from the clamp face
    if any(abs(f) <= _FACING for f in facing):
        return "a bevel stands square to the clamp face: no dovetail"
    if facing[0] * facing[1] < 0:
        return "the bevels face different ways, one toward the clamp face and one away: no dovetail"
    base = "clamp_face" if facing[0] < 0 else "load_face"
    up = scale(m.normal(base), -1.0)
    line = cross(planes[0][1], planes[1][1])
    if norm(line) < _PARALLEL:
        return "the two bevels are parallel faces: no dovetail"
    along = _unit(line)
    if abs(dot(along, up)) > _PARALLEL:
        return "the bevels' line is not parallel to the base face: they do not run along the plate"
    across = cross(along, up)
    section = _Section(base, xyz(m.center(base)), up, across, planes)
    h = 0.0
    s = [(dot(n, p) - dot(n, section.on) - h * dot(n, up)) / dot(n, across) for p, n in planes]
    if any(dot(n, across) * (si - sj) <= 0 for (_, n), si, sj in zip(planes, s, reversed(s))):
        return "the bevels face each other (a groove, not a dovetail)"
    return section


def _base_text(section: _Section) -> str:
    return "the clamp face" if section.base == "clamp_face" else "the load face (the plate is upside down)"


# --- rules ---------------------------------------------------------------------------------------------------------

@rule("widest-at-clamp", "the dovetail is widest at the clamp face: both bevels face away from it, toward the load "
      "face, so it narrows from the clamp face and the jaws pull the plate down onto the clamp", source=RRS_DRAWING,
      needs=("clamp_face", "load_face", "bevel", "other_bevel"))
def widest_at_clamp(m, spec):
    want = "the bevels facing the load side, the dovetail narrowing from the clamp face (the wide side on the clamp)"
    nc, nl = m.normal("clamp_face"), m.normal("load_face")
    if dot(nc, nl) > -1 + 1e-6 or dot(sub(xyz(m.center("load_face")), xyz(m.center("clamp_face"))), nc) >= 0:
        return Outcome(False, "the load face is not the clamp face's opposite: it must face away from it, on the "
                       "plate's far side", want)
    section = _section(m)
    if isinstance(section, str):
        return Outcome(False, section, want)
    up = scale(nc, -1.0)
    low = min(m.span(r, up)[0].value for r in BEVELS) - dot(xyz(m.center("clamp_face")), up)
    high = max(m.span(r, up)[1].value for r in BEVELS) - dot(xyz(m.center("clamp_face")), up)
    if section.base == "clamp_face":
        near, far = section.width_at(low), section.width_at(high)
    else:  # measured from the load face: turn the heights round
        depth = dot(sub(xyz(m.center("load_face")), xyz(m.center("clamp_face"))), up)
        near, far = section.width_at(depth - low), section.width_at(depth - high)
    if section.base == "clamp_face":
        return Outcome(True, f"narrowing from {mm_text(near)} near the clamp face to {mm_text(far)} toward the load "
                       "face", want)
    return Outcome(False, f"widening from {mm_text(near)} near the clamp face to {mm_text(far)} toward the load face: "
                   "the bevels face the clamp face, the plate is upside down", want)


@rule("width", f"{_mm(GAUGE_H)} above the dovetail's base, its width across the bevels is {_mm(GAUGE_MIN)} to "
      f"{_mm(GAUGE_MAX)} (RRS's), give or take {SPREAD} (the spread of makers' plates clamps take)",
      source=RRS_DRAWING, needs=("clamp_face", "load_face", "bevel", "other_bevel"))
def width(m, spec):
    lo, hi = spec.gauge_min.value - spec.spread.value, spec.gauge_max.value + spec.spread.value
    want = f"{mm_text(lo)} to {mm_text(hi)}, {_mm(spec.gauge_h)} above the clamp face"
    section = _section(m)
    if isinstance(section, str):
        return Outcome(False, section, want)
    g = section.width_at(spec.gauge_h.value)
    return Outcome(lo - 1e-9 <= g <= hi + 1e-9, f"{mm_text(g)}, {_mm(spec.gauge_h)} above {_base_text(section)}", want)


@rule("bevel-angle", f"each bevel is at {BEVEL_ANGLE} +/- {BEVEL_TOL} to the clamp face", source=RRS_DRAWING,
      needs=("clamp_face", "bevel", "other_bevel"))
def bevel_angle(m, spec):
    nc = m.normal("clamp_face")
    angles = [math.degrees(math.acos(min(1.0, abs(dot(m.normal(r), nc))))) for r in BEVELS]
    lo, hi = spec.bevel_angle.value - spec.bevel_tol.value, spec.bevel_angle.value + spec.bevel_tol.value
    ok = all(lo - 1e-9 <= a <= hi + 1e-9 for a in angles)
    return Outcome(ok, " and ".join(f"{round(a, 2) + 0.0:g}deg" for a in angles),
                   f"{spec.bevel_angle} +/- {spec.bevel_tol}")


@rule("edge-height", f"the bevels reach at least {_mm(EDGE_MIN)} from the dovetail's base, past the clamp's jaws",
      source=RRS_DRAWING, needs=("clamp_face", "load_face", "bevel", "other_bevel"))
def edge_height(m, spec):
    want = f">= {_mm(spec.edge_min)} from the clamp face"
    section = _section(m)
    if isinstance(section, str):
        return Outcome(False, section, want)
    reach = section.reach(m)
    return Outcome(reach >= spec.edge_min.value - 1e-9, f"{mm_text(reach)} from {_base_text(section)}", want)


# --- conventions ---------------------------------------------------------------------------------------------------

STOPS = Convention("stops", f"A removable stop at each end of the plate catches the jaws if the clamp loosens: {M3} x "
                   f"{STOP_LENGTH} socket head screws in tapped holes in the clamp face near the ends (Wimberley's), "
                   "removable so the plate still slides into a clamp from the side.", WIMBERLEY)
SLOT = Convention("slot", f"The camera screw ({UNC1_4_20} x {MOUNT_LENGTH}, iso_1222) runs in a slot along the "
                  "plate's centre line, its head below the clamp face, so the plate slides to balance the camera "
                  "and the screw is placed under its socket.", WIMBERLEY)
ANTI_TWIST = Convention("anti-twist", "Something besides the screw's friction stops the camera turning on the plate: "
                        "a lip across one end of the load face against the camera's body, a pin in the camera's "
                        "anti-twist hole (iso_1222), or stop screws turned up as nubs against a lens foot "
                        "(Wimberley's).", WIMBERLEY)
JAWS = Convention("jaws", f"Nothing beside the dovetail, up to {_mm(EDGE_MIN)} above the clamp face, stands in the "
                  "jaws' path along the plate's length (a stop screw's head, a lip, a rib): the plate slides "
                  "through an open clamp from either end.", RRS_DRAWING)


# --- the spec ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Dovetail(Spec):
    """The Arca-Swiss dovetail: `width` across from `foot` above the clamp face (its edges rounded `corner`), bevels
    at `bevel_angle` +/- `bevel_tol` rising inward to at least `edge_min`, `gauge_min` to `gauge_max` across them
    `gauge_h` above the clamp face (give or take `spread`). `profile(height)` draws the section, the bevels to
    `edge_h`."""

    card: ClassVar[str] = "arca"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("clamp_face", "face", "the face that sits on the clamp's base: the dovetail's wide side"),
        Role("load_face", "face", "the face the camera or load sits on, opposite the clamp face"),
        Role("bevel", "face", "one of the dovetail's two bevels"),
        Role("other_bevel", "face", "the bevel on the other long side"),
    )
    rules: ClassVar[tuple[Rule, ...]] = (widest_at_clamp, width, bevel_angle, edge_height)
    conventions: ClassVar[tuple[Convention, ...]] = (STOPS, SLOT, ANTI_TWIST, JAWS)

    width: Sourced
    foot: Sourced
    corner: Sourced
    gauge_h: Sourced
    gauge_min: Sourced
    gauge_max: Sourced
    spread: Sourced
    bevel_angle: Sourced
    bevel_tol: Sourced
    edge_min: Sourced
    edge_h: Sourced
    plate_h: Sourced

    def profile(self, height: Quantity | None = None) -> Sketch:
        """The plate's section, the right way up: u across, v up from the clamp face (v=0, keyed `clamp`, its edges
        rounded `corner`) to the load face (v=`height`, keyed `load`, default `plate_h`). Each side is `width`/2
        out from `foot` down to the clamp face (`edge`, `other_edge`), then a 45deg bevel (`bevel`, `other_bevel`)
        rising inward to `edge_h`, then straight up (`side`, `other_side`). Extrude it along the plate's length:
        `Extrude(spec.profile().on(Datum.frame(normal="+y")), 90 * mm)` (the datum assigned first)."""
        h = _plain(self.plate_h) if height is None else height
        if not isinstance(h, Quantity) or h.dim != "length" or h.value <= self.edge_h.value:
            raise CardError(f"arca.dovetail().profile({h}): the height is a length over the bevels' {self.edge_h}",
                            code="unknown-spec")
        w, foot, edge = self.width.value / 2, self.foot.value, self.edge_h.value
        top = w - (edge - foot) / math.tan(math.radians(self.bevel_angle.value))

        def p(u, v):
            return (u * mm, v * mm)

        r = _plain(self.corner)
        return (Sketch.path(start=p(-w, 0)).line_to(p(w, 0), key="clamp").fillet(r)
                .line_to(p(w, foot), key="edge").line_to(p(top, edge), key="bevel")
                .line_to((top * mm, h), key="side").line_to((-top * mm, h), key="load")
                .line_to(p(-top, edge), key="other_side").line_to(p(-w, foot), key="other_bevel")
                .line_to(p(-w, 0), key="other_edge").close(fillet=r))


def dovetail() -> Dovetail:
    """The Arca-Swiss dovetail, as RRS draws it: 38.1mm (1.500in) wide, 45deg bevels."""
    return Dovetail("dovetail", width=WIDTH, foot=FOOT, corner=CORNER, gauge_h=GAUGE_H, gauge_min=GAUGE_MIN,
                    gauge_max=GAUGE_MAX, spread=SPREAD, bevel_angle=BEVEL_ANGLE, bevel_tol=BEVEL_TOL,
                    edge_min=EDGE_MIN, edge_h=EDGE_H, plate_h=PLATE_H)


EXAMPLES = (dovetail(),)
