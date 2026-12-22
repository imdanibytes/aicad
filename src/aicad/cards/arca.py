"""The `arca` card: the Arca-Swiss dovetail, the 38mm (1.5in) quick-release plate and rail most tripod heads and
clamps take. Arca-Swiss never published a standard; the card rests on makers' pages (Really Right Stuff's dovetail
drawing, its "1.5in Dovetail Standard", for the bevels and the gauge line; Ulanzi's and others' 38mm and 45deg),
AFX's cross reference of makers' plates and clamps for the range clamps take, and Wimberley's plate instructions for
the conventions. One spec constructor, `dovetail()`.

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
`docs/sources/cards/arca.md`. `profile()` draws the makers' common shape: 38mm full width, 45deg bevels
rising inward to a 32.8mm neck at a 5mm edge (2.4mm up from the clamp face), the clamp face's edges rounded R0.063in
(RRS's). The `width` rule measures across the bevels' line at RRS's gauge line, 0.100in above the base, and passes
what clamps take: at least the most any listed clamp's jaws close to (34.6mm; the jaws close higher up, so
this rejects only a clearly narrow plate, FLM's), no wider than the widest plate the clamps take
(39.0mm), both from AFX's readers' measures (`public`, in `PUBLIC_ONLY`). RRS's own drawing, the reference geometry
(1.500in wide from 0.075in up, 1.446 to 1.452in at the gauge line), lies inside that range too.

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
from aicad.cards._core import plain
from aicad.cards._geometry import cross, dot, mm_text, norm, scale, sub, unit_vector, xyz
from aicad.catalog import M3, UNC1_4_20
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, deg, inch, mm

register_card(Card(
    name="arca",
    title="Arca-Swiss dovetail (the 38mm quick-release plate and rail)",
    summary="The dovetail most tripod heads and clamps take: 38mm, wide at the clamp face, 45deg bevels rising "
            "inward to a 32.8mm neck about 5mm up, within the range clamps take at RRS's gauge line; the section as "
            "a sketch; stop screws at both ends, a slot for the camera screw, an anti-twist lip or pin.",
    keywords=("Arca", "Arca-Swiss", "Arca Swiss", "arca-type", "arca type", "arca plate", "arca rail",
              "quick release plate", "quick-release plate", "QR plate", "dovetail plate", "dovetail"),
    specs=("dovetail",),
    module="aicad.cards.arca",
))

# generic words: found by `aicad catalog`, never a `card-available` hint on their own (a woodworker's dovetail)
WEAK_KEYWORDS = ("dovetail", "quick release plate", "quick-release plate", "QR plate")

# --- sources (docs/sources/cards/arca.md, read 2026-10-06) --------------------------------------------

_RRS = "https://kb.reallyrightstuff.com/knowledge/what-is-the-rrs-dovetail-standard-1"
RRS_DRAWING = Source("Really Right Stuff, What is the RRS-Dovetail Standard? (the RRS 1.5in Dovetail Standard "
                     "drawing)", "the dovetail section", "maker", url=_RRS)
WIMBERLEY = Source("Wimberley, P-35 Quick-release Lens Plate instructions", "installation steps 1 to 3; the additional "
                   "anti-twist feature; package contents and dimensions", "maker",
                   url="https://www.tripodhead.com/products/instructions-p-35.pdf")
ULANZI = Source("Ulanzi, Using FALCAM plates on Arca-Swiss heads: a guide", "the Arca-Swiss dovetail", "maker",
                url="https://www.ulanzi.com/blogs/knowledges/using-falcam-plates-on-arca-swiss-heads-guide")
_AFX_URL = "http://www.afximages.com/stuff/arca-plates-xref.html"
_AFX_NOTE = ("readers' caliper measures across makers (to about 0.5mm, by its own account); no maker publishes the "
             "range of plates its clamps take, or other makers' plates' sizes")
AFX = Source("AFX, Arca Swiss style plates and clamp cross reference (2015-11-21)", "plate width lower / upper, edge "
             "height, by vendor", "public", url=_AFX_URL, note=_AFX_NOTE)
AFX_CLAMPS = Source("AFX, Arca Swiss style plates and clamp cross reference (2015-11-21)", "clamp opening top / "
                    "bottom / height, by vendor; the works / too narrow table", "public", url=_AFX_URL, note=_AFX_NOTE)

# the values whose only source is a public summary (the meta-test's `PUBLIC_ONLY`): fields, rule and convention ids
PUBLIC_ONLY = frozenset({"neck", "edge_h", "gauge_lo", "gauge_hi", "width"})

# --- values, one per line ----------------------------------------------------------------------------------------

FULL_W = sourced(38 * mm, ULANZI)                 # the dovetail's full width (RRS 1.5in, Leofoto, Arca-Swiss: 38)
NECK = sourced(32.8 * mm, AFX, typical=True)       # its width at the top of the bevels: RRS, Kirk, PMG, Benro measure 32.8
CORNER = sourced(0.063 * inch, RRS_DRAWING)        # the clamp face's two edges rounded R1.6mm (RRS's drawing)
GAUGE_H = sourced(0.100 * inch, RRS_DRAWING)       # RRS's gauge line: the width across the bevels' line, this far up
GAUGE_LO = sourced(34.6 * mm, AFX_CLAMPS)          # the most any listed clamp's jaws close to (Giottos'): wider passes
GAUGE_HI = sourced(39.0 * mm, AFX)                 # the widest plate listed working in others' clamps (Giottos')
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

    def offset(self, p, n, h: float) -> float:
        """Where the bevel plane `(p, n)` crosses height `h` above the base, along `across`."""
        return (dot(n, p) - dot(n, self.on) - h * dot(n, self.up)) / dot(n, self.across)

    def width_at(self, h: float) -> float:
        """The distance between the two bevel planes `h` above the base, across the dovetail."""
        s = [self.offset(p, n, h) for p, n in self.planes]
        return abs(s[0] - s[1])

    def foot(self, m) -> float:
        """How far above the base the bevels start."""
        return min(m.span(r, self.up)[0].value for r in BEVELS) - dot(self.on, self.up)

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
    along = unit_vector(line)
    if abs(dot(along, up)) > _PARALLEL:
        return "the bevels' line is not parallel to the base face: they do not run along the plate"
    across = cross(along, up)
    if any(abs(dot(n, across)) <= _FACING for _, n in planes):
        return "a bevel is parallel to the base face: no dovetail"
    section = _Section(base, xyz(m.center(base)), up, across, planes)
    h = sum(dot(sub(p, section.on), up) for p, _ in planes) / 2  # at the bevels' own height: two planes past their
    s = [section.offset(p, n, h) for p, n in planes]  # apex look alike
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


@rule("width", f"across the bevels' line, {_mm(GAUGE_H)} above the dovetail's base (RRS's gauge line), it is "
      f"{_mm(GAUGE_LO)} to {_mm(GAUGE_HI)}: at least the most any listed clamp's jaws close to (read at the "
      "gauge line, so it rejects only a clearly narrow plate), no wider than the widest plate the clamps take "
      "(AFX's measures of makers' clamps and plates)", source=AFX_CLAMPS,
      needs=("clamp_face", "load_face", "bevel", "other_bevel"))
def width(m, spec):
    """The distance between the bevel planes at the gauge line. On a failure, the cause: where the bevels start
    above the base and the full width there, against the makers' (a plate bevelled from its clamp face is too
    narrow, one whose bevels start high on a thick block too wide)."""
    lo, hi = spec.gauge_lo.value, spec.gauge_hi.value
    want = f"{mm_text(lo)} to {mm_text(hi)}, {_mm(spec.gauge_h)} above its base"
    section = _section(m)
    if isinstance(section, str):
        return Outcome(False, section, want)
    g = section.width_at(spec.gauge_h.value)
    measured = f"{mm_text(g)}, {_mm(spec.gauge_h)} above {_base_text(section)}"
    if lo - 1e-9 <= g <= hi + 1e-9:
        return Outcome(True, measured, want)
    foot = section.foot(m)
    return Outcome(False, f"{measured}: its bevels start {mm_text(foot)} above it, from a full width of "
                   f"{mm_text(section.width_at(foot))}, where the makers' start {mm_text(spec.foot.value)} up from "
                   f"{spec.full_w} (draw the section with arca.dovetail().profile())", want)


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
    want = f">= {_mm(spec.edge_min)} from its base"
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
    """The Arca-Swiss dovetail: bevels at `bevel_angle` +/- `bevel_tol` to the clamp face, rising inward to at
    least `edge_min`, `gauge_lo` to `gauge_hi` across their line `gauge_h` above the clamp face (the range clamps
    take). `profile(height)` draws the makers' shape: `full_w` wide, its bevels from `foot` up to a `neck` at
    `edge_h`, the clamp face's edges rounded `corner`."""

    card: ClassVar[str] = "arca"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("clamp_face", "face", "the face that sits on the clamp's base: the dovetail's wide side"),
        Role("load_face", "face", "the face the camera or load sits on, opposite the clamp face"),
        Role("bevel", "face", "one of the dovetail's two bevels"),
        Role("other_bevel", "face", "the bevel on the other long side"),
    )
    rules: ClassVar[tuple[Rule, ...]] = (widest_at_clamp, width, bevel_angle, edge_height)
    conventions: ClassVar[tuple[Convention, ...]] = (STOPS, SLOT, ANTI_TWIST, JAWS)

    full_w: Sourced
    neck: Sourced
    corner: Sourced
    gauge_h: Sourced
    gauge_lo: Sourced
    gauge_hi: Sourced
    bevel_angle: Sourced
    bevel_tol: Sourced
    edge_min: Sourced
    edge_h: Sourced
    plate_h: Sourced

    @property
    def foot(self) -> Quantity:
        """How far above the clamp face the makers' bevels start: `edge_h` less the bevels' rise from `full_w` in
        to `neck` (2.4mm)."""
        rise = (self.full_w.value - self.neck.value) / 2 * math.tan(math.radians(self.bevel_angle.value))
        return Quantity(round(self.edge_h.value - rise, 9) + 0.0, "length")

    def profile(self, height: Quantity | None = None) -> Sketch:
        """The plate's section, the right way up: u across, v up from the clamp face (v=0, keyed `clamp`, its edges
        rounded `corner`) to the load face (v=`height`, keyed `load`, default `plate_h`). Each side is `full_w`/2
        out from `foot` down to the clamp face (`edge`, `other_edge`), then a 45deg bevel (`bevel`, `other_bevel`)
        rising inward to the `neck` at `edge_h`, then straight up (`side`, `other_side`). Extrude it along the plate's length:
        `Extrude(spec.profile().on(Datum.frame(normal="+y")), 90 * mm)` (the datum assigned first)."""
        h = plain(self.plate_h) if height is None else height
        if not isinstance(h, Quantity) or h.dim != "length" or h.value <= self.edge_h.value:
            raise CardError(f"arca.dovetail().profile({h}): the height is a length over the bevels' {self.edge_h}",
                            code="unknown-spec")
        w, foot, edge, top = self.full_w.value / 2, self.foot.value, self.edge_h.value, self.neck.value / 2

        def p(u, v):
            return (u * mm, v * mm)

        r = plain(self.corner)
        return (Sketch.path(start=p(-w, 0)).line_to(p(w, 0), key="clamp").fillet(r)
                .line_to(p(w, foot), key="edge").line_to(p(top, edge), key="bevel")
                .line_to((top * mm, h), key="side").line_to((-top * mm, h), key="load")
                .line_to(p(-top, edge), key="other_side").line_to(p(-w, foot), key="other_bevel")
                .line_to(p(-w, 0), key="other_edge").close(fillet=r))


def dovetail() -> Dovetail:
    """The Arca-Swiss dovetail: 38mm wide, 45deg bevels to a 32.8mm neck, as the makers' plates are."""
    return Dovetail("dovetail", full_w=FULL_W, neck=NECK, corner=CORNER, gauge_h=GAUGE_H, gauge_lo=GAUGE_LO,
                    gauge_hi=GAUGE_HI, bevel_angle=BEVEL_ANGLE, bevel_tol=BEVEL_TOL, edge_min=EDGE_MIN,
                    edge_h=EDGE_H, plate_h=PLATE_H)


EXAMPLES = (dovetail(),)
