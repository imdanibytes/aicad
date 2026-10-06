"""The `iso_1222` card: the camera tripod screw of ISO 1222 (Photography, Tripod connections), the 1/4-20 or 3/8-16
UNC screw that holds a camera on a tripod head, a quick-release plate or any accessory. One spec constructor,
`camera_screw(size)`, `size` `"1/4-20"` (the common camera socket) or `"3/8-16"` (heavy cameras, tripod heads).

    from aicad.cards import iso_1222
    spec = iso_1222.camera_screw("1/4-20")
    self.plate = Extrude(Sketch.rect(40 * mm, 60 * mm), 10 * mm)        # the camera sits on plate.end
    self.seat = Holes(spec.screw.head_d + 1 * mm, 4 * mm).through(self.plate.start)
    self.hole = Holes(clearance(spec.screw)).through(self.plate.start)
    self.follows(spec, bearing_face=self.plate.end, screw_seat=self.seat.bottom)

The plate's `bearing_face` is the face the camera's base sits on; `screw_seat` the face round the screw that its
head bears on (a counterbore's floor, a slot's floor), centred on the screw: its middle is taken as the screw's
axis. The optional `screw` is a modelled screw, a part (an assembly binds it: the plate's faces then through its
ports); with it the build checks the screw's protrusion. The optional `pin` is the round side of an anti-twist pin
(ISO 1222's stabilizing lock).

Every value is sourced; where each comes from is in `docs/superpowers/research/cards/iso_1222.md`: ISO 1222:2010's
figures and clause 4, as iTeh Standards' free sample shows them (an ISO distributor's; not a third party's copy),
and Wimberley's plate instructions for the conventions.

How the rules measure: the screw's axis is the middle of the seat's bounding box, moved into the bearing face's
plane; the screw's tip is how far its body reaches past the bearing face's plane (`Measure.span` along the face's
normal), once its head touches the seat (`Measure.distance`). The opening round the screw is probed on the bearing
face (`Measure.inside`) at half the recess limit from the axis, in directions round it from the face's own axes
(`Measure.extent_axes`): a slot, narrow across, passes; a counterbore wider than the limit, wide every way, fails.
Without a modelled screw, `protrusion` is skipped: the plate alone does not say how long the screw is
(`spec.screw_length(t)` gives the length to buy).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards import (Card, CardError, Convention, Outcome, Role, Rule, Source, Sourced, Spec, register_card,
                         rule, sourced, within)
from aicad.cards._core import plain
from aicad.cards._geometry import add, box_middle, dot, in_plane_distance, mm_text, onto_plane, scale, xyz
from aicad.catalog import UNC1_4_20, UNC3_8_16, Bolt
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, mm

register_card(Card(
    name="iso_1222",
    title="Camera tripod screws (ISO 1222: 1/4-20 and 3/8-16)",
    summary="The screw that holds a camera on a tripod, plate or accessory: 4.5mm of protrusion over the bearing "
            "face, a flat bearing face with any recess round the screw at most 12mm (1/4-20) or 20mm (3/8-16) "
            "across, the anti-twist pin's size and its 14mm offset; a captive screw and a slot to place it.",
    keywords=("ISO 1222", "tripod screw", "tripod mount", "tripod socket", "tripod thread", "camera screw",
              "camera mount", "1/4-20", "3/8-16", "1/4in-20", "anti-twist pin"),
    specs=("camera_screw",),
    module="aicad.cards.iso_1222",
))

# generic words: found by `aicad catalog`, never a `card-available` hint on their own (a 1/4-20 bolt is no camera's)
WEAK_KEYWORDS = ("1/4-20", "3/8-16", "1/4in-20", "camera mount")

# --- sources (docs/superpowers/research/cards/iso_1222.md, read 2026-10-06) ----------------------------------------

_ISO = "ISO 1222:2010, Photography: Tripod connections (iTeh Standards' free sample, an ISO distributor)"
_PREVIEW = "https://cdn.standards.iteh.ai/samples/55918/c73a7958dcef45ada49bf2fdcc959786/ISO-1222-2010.pdf"

ISO_BOLT = Source(_ISO, "figure 1 b), the bolt", "standard", url=_PREVIEW)
ISO_NUT = Source(_ISO, "figure 1 a), the nut (the camera's socket)", "standard", url=_PREVIEW)
ISO_BEARING = Source(_ISO, "clause 4, the bearing face", "standard", url=_PREVIEW)
ISO_LOCK = Source(_ISO, "3.2, the stabilizing lock: figure 2 (the camera's hole), figures 3 to 5 (pin types A, B "
                  "and C)", "standard", url=_PREVIEW)
ISO_LOCK_A = Source(_ISO, "figure 3, the bolt with a type A stabilizing lock", "standard", url=_PREVIEW)
WIMBERLEY = Source("Wimberley, P-35 Quick-release Lens Plate instructions", "installation steps 2 and 5; the "
                   "elongated centre slot; package contents", "maker",
                   url="https://www.tripodhead.com/products/instructions-p-35.pdf")

# --- values, one per line ----------------------------------------------------------------------------------------

PROTRUSION = sourced(4.5 * mm, ISO_BOLT)          # the screw over the bearing face ...
PROTRUSION_TOL = sourced(0.2 * mm, ISO_BOLT)      # ... +/- this (the one place its tolerance is kept)
SCREW_THREAD = sourced(3.5 * mm, ISO_BOLT)        # at least this much full thread in the protrusion
TIP_CHAMFER = sourced(1.3 * mm, ISO_BOLT)         # the screw's tip chamfered at most this
SOCKET_DEPTH = sourced(5.5 * mm, ISO_NUT)         # the camera's socket at least this deep ...
SOCKET_THREAD = sourced(4 * mm, ISO_NUT)          # ... threaded at least this far
SOCKET_CHAMFER = sourced(1 * mm, ISO_NUT)         # its mouth chamfered at most this deep
RECESS_1_4 = sourced(12 * mm, ISO_BEARING)        # any recess round a 1/4in screw at most this across
RECESS_3_8 = sourced(20 * mm, ISO_BEARING)        # ... round a 3/8in screw
PIN_OFFSET = sourced(14 * mm, ISO_LOCK)           # the pin's centre from the screw's
PIN_OFFSET_TOL = sourced(0.4 * mm, ISO_LOCK_A)    # type A's (B 0.2, C 0.1mm): the widest
PIN_D = sourced(4 * mm, ISO_LOCK_A)               # types A and B: 4 +/- 0.1mm; C 4.55 +/- 0.05mm
PIN_D_MIN = sourced(3.9 * mm, ISO_LOCK)           # the least of the three types
PIN_D_MAX = sourced(4.6 * mm, ISO_LOCK)           # the most (type C)
PIN_H = sourced(4.5 * mm, ISO_LOCK_A)             # type A over the bearing face (4.5 +/- 0.5mm)
PIN_H_MIN = sourced(3.5 * mm, ISO_LOCK)           # type C's least (3.75 - 0.25mm)
PIN_H_MAX = sourced(5 * mm, ISO_LOCK)             # type A's most
PIN_HOLE_D = sourced(4.8 * mm, ISO_LOCK)          # the camera's hole for it, at least this across ...
PIN_HOLE_DEPTH = sourced(4.5 * mm, ISO_LOCK)      # ... and this deep

_SEATED = 0.01  # mm: a screw this close to its seat bears on it
_PROBE = 0.05  # mm beyond half the recess limit, where bearing-face probes the face round the screw
_TURNS = 36  # directions round the screw's axis (5deg apart over a half turn) where bearing-face probes


# --- text from the values ----------------------------------------------------------------------------------------

def _q(x: float) -> Quantity:
    return Quantity(round(x, 6) + 0.0, "length")



# --- measuring ---------------------------------------------------------------------------------------------------

def _axis(m):
    """`(the screw's axis point in the bearing face's plane, the bearing face's outward unit normal, a point on the
    face)`: the middle of the seat's box (a counterbore's floor, a slot's floor), moved into the face's plane."""
    n = m.normal("bearing_face")
    on = xyz(m.center("bearing_face"))
    return onto_plane(box_middle(m.bbox("screw_seat")), on, n), n, on


def _on_face(m, p) -> bool:
    return m.inside("bearing_face", tuple(Quantity(c, "length") for c in p))


# --- rules ---------------------------------------------------------------------------------------------------------

@rule("protrusion", f"the screw, its head on its seat, protrudes {PROTRUSION} +/- {PROTRUSION_TOL} over the bearing "
      f"face, short of the camera's socket ({SOCKET_DEPTH} deep at least)", source=ISO_BOLT,
      needs=("bearing_face", "screw_seat", "screw"))
def protrusion(m, spec):
    """The screw's tip past the bearing face's plane, once the screw touches its seat. "Seated" is contact only
    (`Measure.distance` at most 0.01mm): a screw drawn sunk into its seat, overlapping the plate, reads as seated."""
    want = (f"{spec.protrusion} +/- {spec.protrusion_tol} over the bearing face, the screw's head on its seat (the "
            f"{spec.size} screw x {mm_text(spec.screw_length(0 * mm).value)} plus the seat's depth under the face)")
    off = m.distance("screw", "screw_seat").value
    if off > _SEATED:
        return Outcome(False, f"the screw does not touch its seat ({mm_text(off)} from it): its protrusion depends on "
                       "where it is drawn, not on the plate", want)
    n, on = m.normal("bearing_face"), xyz(m.center("bearing_face"))
    tip = m.span("screw", n)[1].value - dot(on, n)
    lo, hi = spec.protrusion.value - spec.protrusion_tol.value, spec.protrusion.value + spec.protrusion_tol.value
    ok = lo - 1e-9 <= tip <= hi + 1e-9
    measured = f"{mm_text(tip)} over the bearing face"
    if tip > spec.socket_depth.value:
        measured += f", deeper than the camera's {spec.socket_depth} socket"
    return Outcome(ok, measured, want)


@rule("bearing-face", "the bearing face is one plane, and any recess round the screw is at most "
      f"{RECESS_1_4} across for a 1/4-20 screw, {RECESS_3_8} for a 3/8-16", source=ISO_BEARING,
      needs=("bearing_face", "screw_seat"))
def bearing_face(m, spec):
    """One plane (its extent measures); then the screw's axis lies in an opening of the face (else the seat does
    not mark the screw); then, in some direction round the axis, the face is solid at half the limit (plus a probe's
    margin) on both sides: the opening round the screw is no wider than the limit across. A slot passes across its
    width; a counterbore or recess wider than the limit has no such direction."""
    limit = spec.recess_max.value
    want = f"one plane, the opening round the {spec.size} screw at most {spec.recess_max} across"
    try:
        m.extent("bearing_face")
    except CardError as err:
        if err.code != "not-measurable":
            raise
        return Outcome(False, f"not one planar face set: {err.message}", want)
    p, n, _ = _axis(m)
    if _on_face(m, p):
        return Outcome(False, "no opening in the bearing face at the screw's axis (the middle of the seat): bind "
                       "screw_seat to the face the screw's head bears on, round the screw", want)
    e1, e2 = m.extent_axes("bearing_face")
    r = limit / 2 + _PROBE
    for k in range(_TURNS):
        t = math.pi * k / _TURNS
        d = add(scale(e1, math.cos(t)), scale(e2, math.sin(t)))
        if _on_face(m, add(p, scale(d, r))) and _on_face(m, add(p, scale(d, -r))):
            return Outcome(True, f"one plane, the face solid {mm_text(r)} either side of the screw's axis across "
                           "the opening", want)
    return Outcome(False, f"one plane, but open {mm_text(r)} from the screw's axis in every direction round it: a "
                   f"recess or counterbore over {spec.recess_max} across on the bearing side", want)


@rule("pin-offset", f"the anti-twist pin's centre is {PIN_OFFSET} +/- {PIN_OFFSET_TOL} from the screw's axis",
      source=ISO_LOCK, needs=("bearing_face", "screw_seat", "pin"))
def pin_offset(m, spec):
    p, n, _ = _axis(m)
    off = in_plane_distance(xyz(m.center("pin")), p, n)
    lo, hi = spec.pin_offset.value - spec.pin_offset_tol.value, spec.pin_offset.value + spec.pin_offset_tol.value
    return Outcome(lo - 1e-9 <= off <= hi + 1e-9, _q(off), f"{spec.pin_offset} +/- {spec.pin_offset_tol}")


@rule("pin-size", f"the anti-twist pin is {PIN_D_MIN.value:g} to {PIN_D_MAX} across and stands {PIN_H_MIN.value:g} "
      f"to {PIN_H_MAX} over the bearing face, to enter the camera's hole ({PIN_HOLE_D} across, {PIN_HOLE_DEPTH} "
      "deep at least)", source=ISO_LOCK, needs=("bearing_face", "pin"))
def pin_size(m, spec):
    d = m.diameter("pin").value
    n, on = m.normal("bearing_face"), xyz(m.center("bearing_face"))
    h = m.span("pin", n)[1].value - dot(on, n)
    ok = (spec.pin_d_min.value - 1e-9 <= d <= spec.pin_d_max.value + 1e-9
          and spec.pin_h_min.value - 1e-9 <= h <= spec.pin_h_max.value + 1e-9)
    return Outcome(ok, f"{mm_text(d)} across, {mm_text(h)} tall",
                   f"{spec.pin_d_min.value:g} to {spec.pin_d_max} across, {spec.pin_h_min.value:g} to "
                   f"{spec.pin_h_max} tall")


# --- conventions ---------------------------------------------------------------------------------------------------

CAPTIVE = Convention("captive", "The screw is captive: a threaded stretch at the end of its hole or slot (as "
                     "Wimberley's plates have), an O-ring or a retainer keeps it in the plate off the camera, and its "
                     "head sits wholly below the plate's far face.", WIMBERLEY)
SLOT = Convention("slot", "A slot along the plate, the screw's clearance wide, lets the screw be placed under the "
                  "camera's socket and the plate slid to balance; a round hole fixes it, and suits a plate with an "
                  "anti-twist pin.", WIMBERLEY)
NO_PROTRUSIONS = Convention("no-protrusions", "Nothing stands above the bearing face under the camera (a screw head, "
                            "a rib, a raised edge): an anti-twist lip stands outside the camera's footprint, a pin in "
                            "its hole; a recess round the screw stays as shallow as it can be (ISO 1222 clause 4).",
                            ISO_BEARING)
SCREW = Convention("screw", f"The screw is named with its length: the seat's depth under the bearing face plus "
                   f"{PROTRUSION} (spec.screw_length(t)), its thread at least {SCREW_THREAD} long in that protrusion, "
                   f"its tip chamfered at most {TIP_CHAMFER}, so it never bottoms in the camera's {SOCKET_DEPTH} "
                   "socket.", ISO_BOLT)
PIN = Convention("pin", f"An anti-twist pin goes where the camera has the hole for it ({PIN_HOLE_D} across, "
                 f"{PIN_OFFSET} from the socket): sprung (it sinks) or removable, as ISO 1222's types are, so a "
                 "camera without the hole still sits flat; say which way round it points.", ISO_LOCK)


# --- the spec ------------------------------------------------------------------------------------------------------

SIZES = {"1/4-20": (UNC1_4_20, RECESS_1_4), "3/8-16": (UNC3_8_16, RECESS_3_8)}


@dataclass(frozen=True)
class CameraScrew(Spec):
    """An ISO 1222 tripod connection on the bolt side (a plate, a head, an accessory): the `size` screw protruding
    `protrusion` +/- `protrusion_tol` over the bearing face (the camera's socket at least `socket_depth` deep), any
    recess round it at most `recess_max` across, and the optional anti-twist pin `pin_d` across (`pin_d_min` to
    `pin_d_max`), `pin_h_min` to `pin_h_max` tall, `pin_offset` +/- `pin_offset_tol` from the screw."""

    card: ClassVar[str] = "iso_1222"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("bearing_face", "face", "the face the camera's base sits on"),
        Role("screw_seat", "face", "the face round the screw its head bears on (a counterbore's or a slot's floor), "
                                   "centred on the screw: its middle is the screw's axis (with a slotted seat, "
                                   "pin-offset measures from the slot's middle)"),
        Role("screw", "part", "a modelled screw, its head on the seat (an assembly's child): binding it turns on the "
                              "protrusion check", optional=True),
        Role("pin", "face", "the round side of the anti-twist pin: its height is read to the top of that side",
             optional=True),
    )
    rules: ClassVar[tuple[Rule, ...]] = (protrusion, bearing_face, pin_offset, pin_size)
    conventions: ClassVar[tuple[Convention, ...]] = (CAPTIVE, SLOT, NO_PROTRUSIONS, SCREW, PIN)

    size: str
    protrusion: Sourced
    protrusion_tol: Sourced
    screw_thread: Sourced
    tip_chamfer: Sourced
    socket_depth: Sourced
    socket_thread: Sourced
    socket_chamfer: Sourced
    recess_max: Sourced
    pin_offset: Sourced
    pin_offset_tol: Sourced
    pin_d: Sourced
    pin_d_min: Sourced
    pin_d_max: Sourced
    pin_h: Sourced
    pin_h_min: Sourced
    pin_h_max: Sourced
    pin_hole_d: Sourced
    pin_hole_depth: Sourced

    @property
    def screw(self) -> Bolt:
        """The catalog screw: `UNC1_4_20` or `UNC3_8_16` (`clearance(spec.screw)` for its hole)."""
        return SIZES[self.size][0]

    def screw_length(self, seat_depth: Quantity) -> Quantity:
        """The screw's length under its head that protrudes `protrusion`, with its seat `seat_depth` under the
        bearing face: the length to buy (or the nearest shorter, within `protrusion_tol`)."""
        return seat_depth + plain(self.protrusion)

    def pin_point(self, screw_at: tuple[Quantity, Quantity] = (0 * mm, 0 * mm)) -> tuple[Quantity, Quantity]:
        """The anti-twist pin's centre, `pin_offset` along v from the screw at `screw_at` (u, v) on the bearing
        face (place it the other way round when the camera's hole is on the other side)."""
        return screw_at[0], screw_at[1] + plain(self.pin_offset)

    def pin_sketch(self) -> Sketch:
        """The pin's section, `pin_d` across: `Extrude(spec.pin_sketch().on(face, offset=spec.pin_point()),
        spec.pin_h)`."""
        return Sketch.circle(plain(self.pin_d) / 2)


def camera_screw(size: str = "1/4-20") -> CameraScrew:
    """ISO 1222's camera screw: `size` "1/4-20" (most cameras) or "3/8-16" (heavy cameras, tripod heads)."""
    if size not in SIZES:
        raise CardError(f"iso_1222.camera_screw({size!r}): ISO 1222 has two screws, \"1/4-20\" (1/4in UNC, most "
                        "cameras) and \"3/8-16\" (3/8in UNC)", code="unknown-spec")
    return CameraScrew(size, size=size, protrusion=PROTRUSION, protrusion_tol=PROTRUSION_TOL,
                       screw_thread=SCREW_THREAD, tip_chamfer=TIP_CHAMFER, socket_depth=SOCKET_DEPTH,
                       socket_thread=SOCKET_THREAD, socket_chamfer=SOCKET_CHAMFER, recess_max=SIZES[size][1],
                       pin_offset=PIN_OFFSET, pin_offset_tol=PIN_OFFSET_TOL, pin_d=PIN_D, pin_d_min=PIN_D_MIN,
                       pin_d_max=PIN_D_MAX, pin_h=PIN_H, pin_h_min=PIN_H_MIN, pin_h_max=PIN_H_MAX,
                       pin_hole_d=PIN_HOLE_D, pin_hole_depth=PIN_HOLE_DEPTH)


EXAMPLES = (camera_screw("1/4-20"), camera_screw("3/8-16"))
