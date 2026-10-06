"""The `nema_wd6` card: US single-gang wall plates, the cover plates of ANSI/NEMA WD 6 (Wiring Devices, Dimensional
Specifications). One spec constructor, `single_gang(device, size)`:

- `device`: `"toggle"` (a toggle switch: a 0.406 x 0.938in slot, two screws 2.375in apart), `"duplex"` (a duplex
  receptacle: two round-and-flat openings, one screw in the middle) or `"decora"` (a Decora rocker or GFCI: a
  1.31 x 2.64in opening, two screws 3.8125in apart);
- `size`: `"standard"` (2.75 x 4.50in), `"midway"` (3.125 x 4.875in) or `"jumbo"` (3.50 x 5.25in, the makers'
  "oversize").

    from aicad.cards import nema_wd6
    spec = nema_wd6.single_gang("toggle")
    self.plate = Extrude(spec.outline_sketch(), 5.6 * mm)
    self.opening = Extrude(spec.opening_sketch().on(self.plate.start).at_each(spec.opening_points()), cut=True)
    self.screws = Holes(clearance(spec.screw), at=spec.screw_points()).through(self.plate.start)
    self.csk = Extrude(spec.countersink_sketch().on(self.plate.start).at_each(spec.screw_points()),
                       spec.countersink_depth(), taper=spec.countersink_taper, cut=True)
    self.follows(spec, outline=self.plate.start, screws=self.screws, opening=self.opening)

The plate's front is `outline` (the face you see; a printed plate lies on it), its height along the sketch's v.
`screws` are the plate's screw holes, `opening` the cut for the device, and the optional `back_rim` the skirt's
edge that seats on the wall.

Every value is sourced; where each comes from, and which values the research corrected, is in
`docs/superpowers/research/cards/nema_wd6.md`. WD 6 itself is sold, not read: its minimum sizes come from a public
summary (Archtoolbox), a few more from a retailer's reference (Kyle), all named in `PUBLIC_ONLY`; the rest from
makers' drawings (Leviton, Eaton Arrow Hart, Hubbell), where Decision 4 settles their differences.

How the rules measure: the plate's outline is its whole body seen square to the front face
(`Measure.silhouette`), so a bevelled or rounded front edge does not shrink it; the opening is its walls seen square
to the front (`Measure.extent(..., seen_from=)`); the countersinks are the cones the screw holes open into
(`Measure.countersinks`). The plate's middle is the middle of the front face's bounding box, which no cut-out moves.
The front face's long axis is exact (`Measure.extent_axes`); along it, directions are probed on the front face
(`Measure.inside`): the screws' line against the face's long edges, the opening's corners, so a feature drawn turned
fails even when its sizes are right.
The allowance added to the opening and the screw holes is the build's own (`[fits] clearance`, as `clearance()`).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards import (Card, CardError, Convention, Outcome, Role, Rule, Source, Sourced, Spec, register_card,
                         rule, sourced, within)
from aicad.cards._core import (as_length, countersink_depth, countersink_mouth, plain, project_allowance, range_text,
                               rounded_rect)
from aicad.cards._geometry import (add, as_point, box_middle, countersink_fault, countersinks_text, cross, dot,
                                   in_plane_distance, mean, mm_text, onto_plane, scale, sub, unit_vector, xyz)
from aicad.catalog import UNC6_32, Bolt
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, deg, inch, mm

register_card(Card(
    name="nema_wd6",
    title="US single-gang wall plates (NEMA WD 6: toggle, duplex, Decora; standard, midway, jumbo)",
    summary="Switch and outlet cover plates: the outline of each size, the screws' centres (2.375in toggle, "
            "3.8125in Decora, one in the middle of a duplex), the device opening, #6-32 clearance holes and the "
            "82deg countersink for the oval head; the skirt, printing face down and the NEC 404.9 caveat.",
    keywords=("wall plate", "wallplate", "switch plate", "switchplate", "outlet cover", "outlet plate", "WD 6",
              "WD-6", "decora", "duplex receptacle", "toggle plate", "cover plate", "faceplate", "single-gang",
              "NEMA", "single-gang wall plate", "single gang wall plate", "switch wall plate", "outlet wall plate",
              "toggle wall plate", "decora wall plate", "blank wall plate"),
    specs=("single_gang",),
    module="aicad.cards.nema_wd6",
))

# generic words: found by `aicad catalog`, never a `card-available` hint on their own ("NEMA" is also the motor card's;
# a "wall plate" is also carpentry's top plate of a framed wall): "switch plate", "outlet cover", "decora" and "WD 6"
# carry the card
WEAK_KEYWORDS = ("NEMA", "cover plate", "faceplate", "single-gang", "wall plate", "wallplate")

# --- sources (docs/superpowers/research/cards/nema_wd6.md, read 2026-10-06) ----------------------------------------

_HUB = "https://www.womackelectric.com/wp-content/uploads/2011/05/Hubbell-Wall-Plates-Catalog.pdf"
_AH = "https://www.elliottelectric.com/Media/68-EWD-1045-1-Other"
_NOT_READ = ("ANSI/NEMA WD 6 is sold by NEMA and its resellers; not bought, and no third-party copy read: its minimum "
             "sizes come from this summary, which cites it")

LEVITON = Source("Leviton, Wallplate Size Guide (Q-1289, 2021)", "single-gang standard, midway and oversize plates",
                 "maker", url="https://leviton.com/content/dam/leviton/commercial-industrial/product_documents/"
                 "solution_sheets/Wallplate%20Size%20Guide%20Q-1289.pdf")
LEVITON_84001 = Source("Leviton 84001-40 toggle wallplate, product data as Standard Electric Supply lists it",
                       "toggle switch cutout, 0.942in H x 0.406in W", "maker",
                       url="https://www.standardelectricsupply.com/LEVITON-84001-40-Wallplate")
AH_HOLES = Source("Eaton Arrow Hart, Wallplate Dimensional Information", "p. J-2, mounting holes", "maker", url=_AH)
AH_OPENINGS = Source("Eaton Arrow Hart, Wallplate Dimensional Information", "p. J-2, common opening configurations",
                     "maker", url=_AH)
AH_SIZES = Source("Eaton Arrow Hart, Wallplate Dimensional Information", "p. J-3, wallplate sizes", "maker", url=_AH)
HUB_SIZES = Source("Hubbell Wiring, Wall Plates (catalog section K)", "p. K-28, product dimensions; openings and "
                   "mounting dimensions", "maker", url=_HUB)
HUB_CONFIG = Source("Hubbell Wiring, Wall Plates (catalog section K)", "p. K-31, configuration selector (001 toggle, "
                    "008 duplex, 026 GFI/rectangular)", "maker", url=_HUB)
_RETAILER = ("a retailer's reference, not a maker's drawing; no maker found states these (Hubbell's duplex 1.34in is "
             "coarser than WD 6's least, 1.343in)")
KYLE = Source("Kyle Switch Plates, switch plate size reference", "opening sizes; screw hole spacing", "public",
              url="https://www.kyleswitchplates.com/switch-plate-size-reference-information/", note=_RETAILER)
KYLE_SCREWS = Source("Kyle Switch Plates, switch plate screw size and spacing", "standard screws; 6-32 oval heads",
                     "public", url="https://www.kyleswitchplates.com/switch-plate-screw-size-spacing-length-options/",
                     note="a retailer's reference; no maker found states the screws' lengths")
ARCHTOOLBOX = Source("Archtoolbox, Electrical Faceplate Types and Dimensions (citing ANSI/NEMA WD 6)",
                     "standard faceplates; device opening sizes", "public",
                     url="https://www.archtoolbox.com/electrical-faceplate-types-and-dimensions/", note=_NOT_READ)
TORQBOLT = Source("Torqbolt, ASME B18.6.3 slotted oval countersunk head machine screws", "nominal size 6 (0.1380)",
                  "maker", url="https://torqbolt.com/asme-b18-6-3-slotted-oval-countersunk-head-machine-screws-"
                  "dimensions-standards-specifications")
AMES = Source("AMESweb, Slotted Flat Countersunk Head Machine Screw Dimensions (ASME B18.6.3)", "head angle",
              "public", url="https://amesweb.info/Fasteners/Machine-Screws/Slotted-Flat-Countersunk-Head.aspx",
              note="ASME B18.6.3 itself is sold, not read; no maker states the head angle's tolerance")
CSK_RULE = Source("Eaton Arrow Hart, Wallplate Dimensional Information; AMESweb, Slotted Flat Countersunk Head "
                  "Machine Screw Dimensions (ASME B18.6.3); Torqbolt, ASME B18.6.3 oval countersunk heads",
                  "p. J-2, mounting holes (countersunk for the oval head); the head angle, 80 to 82deg; nominal size "
                  "6, the head's width", "public", url=_AH,
                  note="the countersink rule's three sources together: AH_HOLES for the countersink, AMES for the "
                       "angle band (public: ASME B18.6.3 is sold), TORQBOLT for the head's width")
ISO_273 = Source("ISO 273, as Engineering Hardware tables it", "M3.5 (the metric size nearest #6), fine and coarse "
                 "series", "standard", url="https://engineeringhardware.com/fastener/clearance-hole-sizes/")
NEC = Source("NFPA 70 (NEC) 404.9(C), as UpCodes publishes it", "faceplates of insulating material", "public",
             url="https://up.codes/s/faceplates-of-insulating-material",
             note="the NEC is read free only behind NFPA's sign-in; UpCodes reproduces the section")
E1 = Source("aicad 1e research, the switch plate reference", "must-haves standard-outline and screw-holes", "typical",
            note="evals/tasks/fresh/switch_plate/reference.md: WD 6's 2.740in minimum width, screws within 0.2mm")
DEPTHS = Source("makers' plate depths", "Leviton Q-1289 (plastic 0.22in, midway and oversize 0.26in), Kyle (5/32in)",
                "typical", note="the shallowest and deepest single-gang plates the makers above publish")
HEADROOM = Source("the makers' own spread above WD 6's least opening", "toggle height 0.925 to 0.942in (0.43mm); "
                  "Decora width 1.310 to 1.32in (0.25mm)", "typical",
                  note="rounded up to 0.5mm: room for an author's allowance a little over the project's, while the "
                       "plate still covers the box round the device")
FDM = Source("aicad designing-for-fdm and 1e's switch plate reference", "print orientation; must-have face-down",
             "typical", note="a cover plate prints face down for its finish (M2e spec, conventions)")

# the values whose only source is a public summary (the meta-test's `PUBLIC_ONLY`): fields, rule and convention ids
PUBLIC_ONLY = frozenset({
    "outline_minus", "opening_min_w", "opening_min_h", "head_angle", "head_angle_min", "head_angle_max",
    "face_min", "countersink_taper", "opening_w", "opening_h", "opening_max_w", "screw_length", "opening",
    "not-listed", "screws", "countersink",
})

# --- values, one per line ----------------------------------------------------------------------------------------

STANDARD_W = sourced(2.75 * inch, LEVITON)        # 69.8mm; Arrow Hart, Hubbell's catalog (and Kyle) the same
STANDARD_H = sourced(4.50 * inch, LEVITON)        # 114.3mm
MIDWAY_STEP = sourced(0.375 * inch, LEVITON)      # midway: "a full 0.375in" taller and wider than standard
JUMBO_STEP = sourced(0.75 * inch, LEVITON)        # oversize: "a full 0.75in" taller and wider (Hubbell's "jumbo")
OUTLINE_MINUS = sourced(0.010 * inch, ARCHTOOLBOX)  # WD 6: standard plates 4.490in high, 0.010in under 4.50
OUTLINE_PLUS = sourced(0.03 * inch, HUB_SIZES)    # Hubbell's 2.78in-wide standard plate, 0.03in over 2.75
POSITION = sourced(0.2 * mm, E1, typical=True)    # each screw hole, and the opening's middle, within this of its place
TOGGLE_CENTRES = sourced(2.375 * inch, LEVITON)   # 2-3/8in, "device or strap" mounting: 60.3mm
DECORA_CENTRES = sourced(3.8125 * inch, LEVITON)  # 3-13/16in, "decorator/GFCI": 96.8mm
BOX_CENTRES = sourced(3.28125 * inch, HUB_SIZES)  # 3-9/32in, a blank plate's box mounting: not a device plate's
HOLE_MIN = sourced(3.7 * mm, ISO_273)             # ISO 273 fine, M3.5: the catalog's clearance(UNC6_32, "close")
HOLE_MAX = sourced(4.2 * mm, ISO_273)             # ISO 273 coarse, M3.5
HEAD_D = sourced(0.279 * inch, TORQBOLT)          # the #6 oval head's largest (edge sharp): 7.09mm
HEAD_ANGLE = sourced(82 * deg, AMES)              # the oval head's cone, "approximately 82deg"
HEAD_ANGLE_MIN = sourced(80 * deg, AMES)          # an 82deg head is 80 to 82deg
HEAD_ANGLE_MAX = sourced(82 * deg, AMES)
TOGGLE_W = sourced(0.406 * inch, HUB_CONFIG)      # 13/32in: Hubbell and Leviton agree (Kyle too)
TOGGLE_H = sourced(0.938 * inch, KYLE, typical=True)  # 15/16in: the middle of the makers' 0.925 to 0.942in
TOGGLE_MIN_W = sourced(0.401 * inch, ARCHTOOLBOX)  # WD 6's least toggle opening
TOGGLE_MIN_H = sourced(0.925 * inch, ARCHTOOLBOX)
TOGGLE_MAX_W = sourced(0.406 * inch, LEVITON_84001)  # the makers' largest
TOGGLE_MAX_H = sourced(0.942 * inch, LEVITON_84001)
DECORA_W = sourced(1.31 * inch, AH_OPENINGS)      # Arrow Hart's 1.31 x 2.64in decorator opening
DECORA_H = sourced(2.64 * inch, AH_OPENINGS)
DECORA_CORNER = sourced(0.09 * inch, HUB_CONFIG)  # Hubbell's R .09 corners
DECORA_MIN_W = sourced(1.310 * inch, ARCHTOOLBOX)  # WD 6's least
DECORA_MIN_H = sourced(2.630 * inch, ARCHTOOLBOX)
DECORA_MAX_W = sourced(1.32 * inch, HUB_CONFIG)   # Hubbell's 1.32 x 2.64in
DECORA_MAX_H = sourced(2.64 * inch, HUB_CONFIG)
DUPLEX_D = sourced(1.344 * inch, KYLE)            # each opening a 1-11/32in circle (Hubbell 1.34in) ...
DUPLEX_FLATS = sourced(1.125 * inch, KYLE)        # ... cut by flats 1-1/8in apart (Hubbell 2 x 0.56in)
DUPLEX_PITCH = sourced(1.53 * inch, HUB_CONFIG)   # the two openings' centres (Arrow Hart: 0.76in each side)
DUPLEX_MIN_W = sourced(1.343 * inch, ARCHTOOLBOX)  # WD 6's least receptacle opening, 1.343 x 1.125in, ...
DUPLEX_MIN_FLATS = sourced(1.125 * inch, ARCHTOOLBOX)  # ... its flats 1.125in apart ...
DUPLEX_MIN_H = sourced(DUPLEX_PITCH + DUPLEX_MIN_FLATS, ARCHTOOLBOX)  # ... two of them at the makers' pitch
DUPLEX_MAX_W = sourced(1.344 * inch, KYLE)        # the makers' largest
DUPLEX_MAX_H = sourced(2.66 * inch, HUB_CONFIG)   # Hubbell's 2.66in overall
OPENING_MARGIN = sourced(0.5 * mm, HEADROOM, typical=True)  # an opening may exceed the makers' largest by this
DEPTH_MIN = sourced(3.97 * mm, DEPTHS, typical=True)  # 5/32in
DEPTH_MAX = sourced(6.6 * mm, DEPTHS, typical=True)    # 0.26in
FACE_MIN = sourced(0.100 * inch, NEC)             # an insulating faceplate at least 2.54mm thick, unless reinforced
SCREW_LENGTH = sourced(0.5 * inch, KYLE_SCREWS)   # toggle and duplex plates: 1/2in screws
DECORA_SCREW_LENGTH = sourced(5 / 16 * inch, KYLE_SCREWS)  # Decora: 5/16in, longer ones hit the wall behind
CSK_TAPER = sourced(HEAD_ANGLE / 2, AMES)         # the countersink cut's taper: half the head's angle

_FLUSH = 0.01  # mm: a countersink's mouth this close to the front face's plane opens on it
_EDGE = 0.5  # mm inside the front face's long edges, where screw-centres probes them (a turn shifts the edge past it)
_END = 10.0  # mm short of the front face's ends, clear of its corners' rounding, where those probes sit
_INSET = 0.5  # mm inside an opening's least size, where opening probes its corners (or a duplex plate's axis)
_BRIDGE = 2.0  # mm inside a duplex opening's width, where opening probes the bridge between its two openings
_SQUARE = 0.8  # deg: an opening turned less is square to the plate: every probe sits at least _INSET inside the least
#                opening and within 36mm of its middle (the Decora's corners), so a turn under asin(0.5 / 36) moves none


# --- text from the values: every number a rule or convention states is formatted from the Sourced it rests on ------

def _inches(x: float) -> str:
    """A length in mm as inches, for a message: `2.375in`."""
    return f"{round(x / 25.4, 3) + 0.0:g}in"


# --- probing the front face ---------------------------------------------------------------------------------------

def _on_face(m, p, on, n) -> bool:
    """Whether the point `p`, moved into the front face's plane, lies on the front face (in no cut-out)."""
    return m.inside("outline", as_point(onto_plane(p, on, n)))


def _angle(a, b) -> float:
    """The angle (deg, 0 to 90) between two axes, their signs left out."""
    return math.degrees(math.acos(min(1.0, abs(dot(a, b)))))


# --- rules ---------------------------------------------------------------------------------------------------------

@rule("outline", f"the plate seen from its front is its size, from {OUTLINE_MINUS} under to {OUTLINE_PLUS} over",
      source=LEVITON, needs=("outline",))
def outline(m, spec):
    """The silhouette: the whole plate seen square to its front, so a bevelled front edge does not shrink it."""
    a, b = (q.value for q in m.silhouette("outline"))
    lo_h, hi_h = spec.height.value - spec.outline_minus.value, spec.height.value + spec.outline_plus.value
    lo_w, hi_w = spec.width.value - spec.outline_minus.value, spec.width.value + spec.outline_plus.value
    want = (f"{mm_text(lo_w)} to {mm_text(hi_w)} wide and {mm_text(lo_h)} to {mm_text(hi_h)} high (the {spec.size} "
            f"plate's {_inches(spec.width.value)} x {_inches(spec.height.value)})")
    ok = lo_h - 1e-9 <= a <= hi_h + 1e-9 and lo_w - 1e-9 <= b <= hi_w + 1e-9
    return Outcome(ok, f"{mm_text(b)} x {mm_text(a)}", want)


@rule("screw-centres", "the screw holes are at the device's mounting centres (one in the middle of a duplex plate), "
      f"on the plate's long centre line and centred on it, each within {POSITION} of its place", source=HUB_SIZES,
      needs=("outline", "screws"))
def screw_centres(m, spec):
    points = [xyz(p) for p in m.points("screws")]
    n = m.normal("outline")
    middle = box_middle(m.bbox("outline"))
    tol = spec.position.value
    if spec.screw_centres is None:
        want = f"1 hole at the plate's middle, within {spec.position}"
        if len(points) != 1:
            return Outcome(False, f"{len(points)} holes", want)
        off = in_plane_distance(points[0], middle, n)
        return Outcome(off <= tol + 1e-9, f"1 hole {mm_text(off)} from the plate's middle", want)
    nominal = spec.screw_centres.value
    want = (f"2 holes {spec.screw_centres} ({_inches(nominal)}) apart on the plate's long centre line, their middle "
            f"at the plate's, each within {spec.position}")
    if len(points) != 2:
        return Outcome(False, f"{len(points)} holes, no pair to measure", want)
    a, b = points
    gap = in_plane_distance(a, b, n)
    off = in_plane_distance(mean(points), middle, n)
    measured = f"2 holes {mm_text(gap)} ({_inches(gap)}) apart, their middle {mm_text(off)} from the plate's"
    if abs(gap - nominal) > tol + 1e-9:
        if abs(gap - spec.box_centres.value) <= tol + 1e-9:
            measured += (f": {_inches(spec.box_centres.value)} is the box's mounting holes (a blank plate's), not "
                         "the device's")
        return Outcome(False, measured, want)
    if off > tol + 1e-9:
        return Outcome(False, measured, want)
    # their line is the plate's long axis: points just inside the front face's long edges, near its ends, measured
    # along and across that line from the middle, are on the face; a line turned by t moves them L sin t off it
    along = unit_vector(sub(sub(b, a), scale(n, dot(sub(b, a), n))))
    side = cross(n, along)
    long, short = (q.value for q in m.extent("outline"))
    reach, edge = long / 2 - _END, short / 2 - _EDGE
    on = xyz(m.center("outline"))
    for x, y in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        if not _on_face(m, add(middle, add(scale(along, x * reach), scale(side, y * edge))), on, n):
            turn = _angle(along, m.extent_axes("outline")[0])
            return Outcome(False, f"{measured}, but their line is {round(turn, 1) + 0.0:g}deg off the plate's "
                           f"long axis: the front face's long edge, {mm_text(edge)} from its middle, does not reach "
                           f"{mm_text(reach)} along their line", want)
    return Outcome(True, measured, want)


@rule("screw-hole", f"the screw holes clear the {UNC6_32} screw: at least ISO 273's fine clearance for M3.5, "
      f"{HOLE_MIN}, at most its coarse, {HOLE_MAX}, plus the project's clearance allowance", source=ISO_273,
      needs=("screws",))
def screw_hole(m, spec):
    return within(m.diameter("screws"), plain(spec.hole_min), plain(spec.hole_max) + project_allowance())


@rule("opening", "the device opening, seen from the front, is at least NEMA WD 6's least opening plus the project's "
      f"clearance allowance, at most the makers' largest plus it and {OPENING_MARGIN}, its long side along the "
      f"plate's (a duplex plate's two openings bridged in the middle), its middle within {POSITION} of the plate's",
      source=ARCHTOOLBOX, needs=("outline", "opening"))
def opening(m, spec):
    """The opening's walls seen square to the front: its shorter side is its width, its longer its height (a
    duplex plate's two openings together); then its middle, the middle of its walls' box, against the plate's; then
    its direction, probed on the front face along the plate's long axis (`Measure.extent_axes("outline")`): the
    four corners of its least size, inset (by more where its corners are rounded), lie in the opening; a duplex
    plate's points along the axis lie in its openings and its points across the middle, just inside its width, on
    the bridge between the two."""
    a = project_allowance().value
    high, wide = (q.value for q in m.extent("opening", seen_from="outline"))
    lo_w, lo_h = spec.opening_min_w.value + a, spec.opening_min_h.value + a
    extra = a + spec.opening_margin.value
    hi_w, hi_h = spec.opening_max_w.value + extra, spec.opening_max_h.value + extra
    want = (f"{mm_text(lo_w)} to {mm_text(hi_w)} wide and {mm_text(lo_h)} to {mm_text(hi_h)} high (the {spec.device} "
            f"opening, {mm_text(a)} allowance included), its long side along the plate's, its middle within "
            f"{spec.position} of the plate's")
    n, on = m.normal("outline"), xyz(m.center("outline"))
    middle, hole = box_middle(m.bbox("outline")), box_middle(m.bbox("opening"))
    off = in_plane_distance(hole, middle, n)
    measured = f"{mm_text(wide)} x {mm_text(high)}, its middle {mm_text(off)} from the plate's"
    ok = (lo_w - 1e-9 <= wide <= hi_w + 1e-9 and lo_h - 1e-9 <= high <= hi_h + 1e-9
          and off <= spec.position.value + 1e-9)
    if not ok:
        return Outcome(False, measured, want)
    along = m.extent_axes("outline")[0]
    side = cross(n, along)
    if spec.opening_pitch is None:  # a slot or rectangle: its corners, inset past any rounding
        inset = _INSET + (spec.opening_corner.value * (1 - math.sqrt(0.5)) if spec.opening_corner else 0.0)
        reach, across = spec.opening_min_h.value / 2 - inset, spec.opening_min_w.value / 2 - inset
        probes = [add(hole, add(scale(along, x * reach), scale(side, y * across))) for x in (1, -1) for y in (1, -1)]
    else:  # a duplex plate's two openings: along the axis
        reach = spec.opening_min_h.value / 2 - _INSET
        probes = [add(hole, scale(along, x * reach)) for x in (1, -1)]
    if any(_on_face(m, p, on, n) for p in probes):
        turn = _angle(m.extent_axes("opening", seen_from="outline")[0], along)
        if turn < _SQUARE:  # square to the plate: its own corners, not a turn, leave the probes solid
            return Outcome(False, f"{measured}, but its corners are rounder than the least opening's: the front face "
                           "is solid at its corners, inside its least size", want)
        return Outcome(False, f"{measured}, but turned {round(turn, 1) + 0.0:g}deg from the plate's long axis: the "
                       "front face is solid inside its least size", want)
    if spec.opening_pitch is not None:
        side, bridge = cross(n, along), wide / 2 - _BRIDGE
        if not all(_on_face(m, add(hole, scale(side, sign * bridge)), on, n) for sign in (1, -1)):
            return Outcome(False, f"{measured}, but no bridge between the two openings: the front face is open "
                           f"{mm_text(bridge)} from the middle across the plate", want)
    return Outcome(True, measured, want)


@rule("countersink", "each screw hole is countersunk from the front for the oval head: a cone of "
      f"{range_text(HEAD_ANGLE_MIN, HEAD_ANGLE_MAX)} (the head's), at least the head's {HEAD_D} across, not a flat "
      "counterbore", source=CSK_RULE, needs=("outline", "screws"))
def countersink(m, spec):
    want = (f"a {range_text(spec.head_angle_min, spec.head_angle_max)} cone at each hole, opening on the front face, "
            f"at least {mm_text(spec.head_d.value)} across")
    seats = m.countersinks("screws")
    if not seats:
        return Outcome(False, "no screw holes", want)
    n, on = m.normal("outline"), xyz(m.center("outline"))
    fault = countersink_fault(seats, n, on, (spec.head_angle_min.value, spec.head_angle_max.value),
                              (spec.head_d.value, None), _FLUSH)
    if fault is None:
        return Outcome(True, countersinks_text(seats), want)
    i, why, angle, x = fault
    if why == "none":
        return Outcome(False, f"hole {i} has no cone: a flat seat (a counterbore or a plain hole)", want)
    if why == "angle":
        hint = " (a Chamfer cuts 90deg: use countersink_sketch() with countersink_taper)" if abs(
            angle - 90) < 1e-6 else ""
        return Outcome(False, f"hole {i}: a {angle:g}deg cone{hint}", want)
    if why == "off":
        return Outcome(False, f"hole {i}: its cone opens {mm_text(x)} off the front face (countersunk from the "
                       "back?)", want)
    return Outcome(False, f"hole {i}: the cone is {mm_text(x)} across, the head sits proud", want)


@rule("depth", f"the skirt's rim lies {range_text(DEPTH_MIN, DEPTH_MAX)} behind the front face, as the makers' plates",
      source=DEPTHS, needs=("outline", "back_rim"))
def depth(m, spec):
    n = m.normal("outline")
    if dot(m.normal("back_rim"), n) > -1 + 1e-6:
        return Outcome(False, "the rim is not parallel to the front face", f"{spec.depth_min} to {spec.depth_max}")
    behind = -dot(sub(xyz(m.center("back_rim")), xyz(m.center("outline"))), n)
    return within(as_length(behind), plain(spec.depth_min), plain(spec.depth_max))


# --- conventions ---------------------------------------------------------------------------------------------------

SKIRT = Convention("skirt", "The back is a skirt round the whole edge whose rim, and a solid pad round each screw, "
                   "lie in one plane: the rim seats on the wall and the pads on the device's yoke, so tightening "
                   "draws the plate flat instead of bowing it; nothing behind the face reaches past that plane, and "
                   "the inside clears the device.", E1)
FACE_DOWN = Convention("face-down", "The plate prints face down, its front on the bed and the skirt and pads building "
                       f"up from it with no support; the countersinks' {HEAD_ANGLE} cones lean "
                       f"{90 * deg - CSK_TAPER} from the bed, inside the overhang limit.", FDM)
FRONT_EDGE = Convention("front-edge", "The front edge is bevelled or rounded, as a bought plate's is (on the bed, the "
                        "bevel also takes up elephant's foot).", LEVITON)
SCREWS = Convention("screws", f"The screws are named: {UNC6_32} oval heads, {SCREW_LENGTH} long for toggle and duplex "
                    f"plates and {DECORA_SCREW_LENGTH} for Decora (longer ones hit the wall behind it), usually the "
                    "old plate's; tighten them snug, not hard, for a printed plate cracks at the screws.", KYLE_SCREWS)
NOT_LISTED = Convention("not-listed", "A printed plate is not a listed faceplate: the NEC (404.9(C)) wants a "
                        f"faceplate of insulating material noncombustible and at least {FACE_MIN} thick unless "
                        "formed or reinforced. Say so, as an assumption the user accepts, and keep the face at least "
                        "that thick.", NEC)


# --- the spec ------------------------------------------------------------------------------------------------------

DEVICES = ("toggle", "duplex", "decora")
SIZES = ("standard", "midway", "jumbo")


@dataclass(frozen=True)
class SingleGang(Spec):
    """A single-gang wall plate for one device: the plate `width` x `height` (from `outline_minus` under to
    `outline_plus` over), the screw holes `screw_centres` apart on its long centre line (None: one screw in the
    middle, a duplex plate), the `opening` (`opening_w` x `opening_h`, two of them `opening_pitch` apart for a
    duplex) at least `opening_min_*` and at most `opening_max_*` across all its openings, the screws `UNC6_32`
    oval heads in a `head_angle` countersink at least `head_d` across. Heights run along the sketch's v."""

    card: ClassVar[str] = "nema_wd6"
    screw: ClassVar[Bolt] = UNC6_32
    roles: ClassVar[tuple[Role, ...]] = (
        Role("outline", "face", "the plate's front face, the one you see (a printed plate lies on it)"),
        Role("screws", "pattern", "the plate's screw holes"),
        Role("opening", "feature", "the cut for the device: one opening, or a duplex plate's two as one pattern"),
        Role("back_rim", "face", "the skirt's edge that seats on the wall", optional=True),
    )
    rules: ClassVar[tuple[Rule, ...]] = (outline, screw_centres, screw_hole, opening, countersink, depth)
    conventions: ClassVar[tuple[Convention, ...]] = (SKIRT, FACE_DOWN, FRONT_EDGE, SCREWS, NOT_LISTED)

    device: str
    size: str
    width: Sourced
    height: Sourced
    outline_minus: Sourced
    outline_plus: Sourced
    screw_centres: Sourced | None
    box_centres: Sourced
    position: Sourced
    hole_min: Sourced
    hole_max: Sourced
    head_d: Sourced
    head_angle: Sourced
    head_angle_min: Sourced
    head_angle_max: Sourced
    countersink_taper: Sourced
    opening_w: Sourced
    opening_h: Sourced
    opening_corner: Sourced | None
    opening_pitch: Sourced | None
    opening_min_w: Sourced
    opening_min_h: Sourced
    opening_max_w: Sourced
    opening_max_h: Sourced
    opening_margin: Sourced
    depth_min: Sourced
    depth_max: Sourced
    face_min: Sourced
    screw_length: Sourced

    def outline_sketch(self, corner: Quantity | None = None) -> Sketch:
        """The plate's outline, `width` x `height` about the middle (height along v), its corners rounded `corner`
        when given (no source fixes a plate's corner radius): `Extrude(spec.outline_sketch(), depth)`."""
        w, h = plain(self.width), plain(self.height)
        return Sketch.rect(w, h) if corner is None else rounded_rect(w, h, corner)

    def screw_points(self) -> list[tuple[Quantity, Quantity]]:
        """The screw holes' centres about the plate's middle, `(u, v)` with the height along v, for `Holes(at=)`
        and the countersinks' `at_each`: two on the centre line, or a duplex plate's one in the middle."""
        if self.screw_centres is None:
            return [(0 * mm, 0 * mm)]
        half = plain(self.screw_centres) / 2
        return [(0 * mm, -half), (0 * mm, half)]

    def opening_points(self) -> list[tuple[Quantity, Quantity]]:
        """Where `opening_sketch()` goes, for `at_each`: the middle, or a duplex plate's two openings."""
        if self.opening_pitch is None:
            return [(0 * mm, 0 * mm)]
        half = plain(self.opening_pitch) / 2
        return [(0 * mm, -half), (0 * mm, half)]

    def opening_sketch(self, allowance: Quantity | None = None) -> Sketch:
        """One device opening, `opening_w` x `opening_h` plus `allowance`, its long side along v: a toggle's
        square-cornered slot, a Decora's rectangle with `opening_corner` corners, a duplex receptacle's
        round-and-flat opening (place it at each of `opening_points()`).

        `allowance` should normally be the project's, the default: the build's `[fits] clearance`, as
        `clearance()` adds. Give another only for a printer that needs a little more: the `opening` rule allows
        the project's allowance plus `opening_margin` over the makers' largest opening."""
        a = project_allowance() if allowance is None else allowance
        w, h = plain(self.opening_w) + a, plain(self.opening_h) + a
        if self.opening_pitch is not None:  # a circle `w` across, flats `h` apart
            r = w / 2
            x = Quantity(math.sqrt(r.value ** 2 - (h.value / 2) ** 2), "length")
            y = h / 2
            return (Sketch.path(start=(-x, -y)).line_to((x, -y)).arc_to((x, y), center=(0 * mm, 0 * mm))
                    .line_to((-x, y)).arc_to((-x, -y), center=(0 * mm, 0 * mm)).close())
        if self.opening_corner is None:
            return Sketch.rect(w, h)
        return rounded_rect(w, h, self.opening_corner)

    def countersink_sketch(self, allowance: Quantity | None = None) -> Sketch:
        """The countersink's mouth on the front face, the head's `head_d` plus `allowance` (default: the build's
        `[fits] clearance`): cut it `countersink_depth()` deep with `taper=spec.countersink_taper`."""
        return countersink_mouth(self.head_d, project_allowance() if allowance is None else allowance)

    def countersink_depth(self, allowance: Quantity | None = None) -> Quantity:
        """How deep the countersink cut goes: until its cone narrows to the screw's own diameter, inside the hole,
        so the cone meets the hole's wall."""
        return countersink_depth(self.head_d, project_allowance() if allowance is None else allowance, self.screw.d,
                                 self.countersink_taper)


def single_gang(device: str = "toggle", size: str = "standard") -> SingleGang:
    """A single-gang wall plate: `device` "toggle", "duplex" or "decora", `size` "standard", "midway" or "jumbo".

    Standard 2.75 x 4.50in, midway 3.125 x 4.875in, jumbo (the makers' oversize) 3.50 x 5.25in."""
    if device not in DEVICES or size not in SIZES:
        raise CardError(f"nema_wd6.single_gang({device!r}, {size!r}): device is one of {', '.join(DEVICES)} (a "
                        f"Decora rocker or a GFCI is \"decora\"), size one of {', '.join(SIZES)} (the makers' "
                        "oversize is \"jumbo\")", code="unknown-spec")
    step = {"standard": None, "midway": MIDWAY_STEP, "jumbo": JUMBO_STEP}[size]
    width = STANDARD_W if step is None else sourced(STANDARD_W + step, LEVITON)
    height = STANDARD_H if step is None else sourced(STANDARD_H + step, LEVITON)
    opening = {
        "toggle": dict(screw_centres=TOGGLE_CENTRES, opening_w=TOGGLE_W, opening_h=TOGGLE_H, opening_corner=None,
                       opening_pitch=None, opening_min_w=TOGGLE_MIN_W, opening_min_h=TOGGLE_MIN_H,
                       opening_max_w=TOGGLE_MAX_W, opening_max_h=TOGGLE_MAX_H, screw_length=SCREW_LENGTH),
        "decora": dict(screw_centres=DECORA_CENTRES, opening_w=DECORA_W, opening_h=DECORA_H,
                       opening_corner=DECORA_CORNER, opening_pitch=None, opening_min_w=DECORA_MIN_W,
                       opening_min_h=DECORA_MIN_H, opening_max_w=DECORA_MAX_W, opening_max_h=DECORA_MAX_H,
                       screw_length=DECORA_SCREW_LENGTH),
        "duplex": dict(screw_centres=None, opening_w=DUPLEX_D, opening_h=DUPLEX_FLATS, opening_corner=None,
                       opening_pitch=DUPLEX_PITCH, opening_min_w=DUPLEX_MIN_W, opening_min_h=DUPLEX_MIN_H,
                       opening_max_w=DUPLEX_MAX_W, opening_max_h=DUPLEX_MAX_H, screw_length=SCREW_LENGTH),
    }[device]
    return SingleGang(f"1-gang {device} ({size})", device=device, size=size, width=width, height=height,
                      outline_minus=OUTLINE_MINUS, outline_plus=OUTLINE_PLUS, box_centres=BOX_CENTRES,
                      position=POSITION, hole_min=HOLE_MIN, hole_max=HOLE_MAX, head_d=HEAD_D, head_angle=HEAD_ANGLE,
                      head_angle_min=HEAD_ANGLE_MIN, head_angle_max=HEAD_ANGLE_MAX, countersink_taper=CSK_TAPER,
                      opening_margin=OPENING_MARGIN, depth_min=DEPTH_MIN, depth_max=DEPTH_MAX, face_min=FACE_MIN,
                      **opening)


EXAMPLES = (single_gang("toggle"), single_gang("duplex"), single_gang("decora"), single_gang("toggle", "midway"),
            single_gang("decora", "jumbo"))
