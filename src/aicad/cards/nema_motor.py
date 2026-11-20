"""The `nema_motor` card: the mounting face of a NEMA 17 or NEMA 23 hybrid stepper motor (NEMA ICS 16's flange
sizes), and the plate that carries it. One spec constructor, `face(size)`:

- `face(17)`: a 42.3mm flange, its 22.0mm pilot boss 2.0mm proud, four tapped holes on a 31.0mm square (M3 on
  metric motors, #4-40 UNC on inch ones), a 5mm shaft;
- `face(23)`: a 56.4mm flange, its 38.1mm pilot boss 1.6mm proud, four 5mm through holes on a 47.14mm square (M4
  screws: the holes' 5.0 +/-0.25mm clears no M5; #10 near nominal), a 6.35mm (1/4in) shaft.

    from aicad.cards import nema_motor
    spec = nema_motor.face(17)
    self.plate = Box(60 * mm, 60 * mm, 5 * mm)
    self.pilot = Holes(spec.pilot_hole()).through(self.plate.top)
    self.holes = Holes(clearance(spec.screw), at=spec.pattern()).through(self.plate.top)
    self.follows(spec, pilot=self.pilot, holes=self.holes)

`pilot` is the plate's hole for the pilot boss (a `Holes`, or a cut feature with a round wall: a through hole or a
recess), `holes` the plate's holes for the motor's screws. The pattern's places are about the pilot's centre.

Every value is sourced; where each comes from, and which values the research corrected, is in
`docs/superpowers/research/cards/nema_motor.md`. NEMA ICS 16 itself is sold, not read: its sizes come from motor
makers' drawings (Novanta IMS, Applied Motion as Omega sells it, Trinamic), where Decision 4 settles their differences.

How the rules measure: the pilot's diameter is its round wall's span square to its own axis (`Measure.axis`,
`Measure.span`), measured both ways across, so a pilot drawn as a `Holes` or as a cut circle, through or blind,
measures alike; its centre is the middle of those spans. A pilot whose walls are one round part
(`Measure.round_wall`) is measured by it and centred on its axis (D1: a teardrop, the hole an upright FDM wall wants,
has two spans that differ). The hole must also hold the boss's circle every way, tested on the wall's extent in 18
directions: a slot, or a D-hole whose flat cuts into the boss, is "not round". The screw holes' centres
(`Measure.points`) are fitted to the square (`aicad.cards._geometry.fit_rectangle`), and the square's centre is
compared with the pilot's square to the pilot's axis. The allowance added to the pilot's hole is the build's own
(`[fits] clearance`, as `fit(d, "clearance")` adds).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards import (Card, CardError, Convention, Outcome, Role, Rule, Source, Sourced, Spec, register_card,
                         rule, sourced)
from aicad.cards._core import plain, project_allowance, whole
from aicad.cards._geometry import dot, fit_rectangle, mm_text, perpendiculars, xyz
from aicad.catalog import M3, M4, Bolt
from aicad.core.units import Quantity, inch, mm
from aicad.process import processes

register_card(Card(
    name="nema_motor",
    title="NEMA 17 and 23 stepper motor faces (NEMA ICS 16 flange sizes)",
    summary="A stepper's mounting face and the plate that carries it: the pilot boss (22.0mm on NEMA 17, 38.1mm on "
            "NEMA 23) and the plate's hole for it, the screws' square (31.0mm, M3 or #4-40; 47.14mm, M4 or #10) "
            "centred on the pilot; the pilot recess's depth, the screws' length and the flange seating flat.",
    keywords=("NEMA 17", "NEMA17", "NEMA 23", "NEMA23", "ICS 16", "stepper", "stepper motor", "NEMA", "motor mount",
              "motor plate"),
    specs=("face",),
    module="aicad.cards.nema_motor",
))

# generic words: found by `aicad catalog`, never a `card-available` hint on their own ("NEMA" is also the wall plate
# card's, nema_wd6; a stepper may be no NEMA frame, a 28BYJ-48; a motor mount may be any motor's)
WEAK_KEYWORDS = ("NEMA", "stepper", "stepper motor", "motor mount", "motor plate")

# --- sources (docs/superpowers/research/cards/nema_motor.md, read 2026-10-06) --------------------------------------

_NOT_READ = ("NEMA ICS 16 is sold by NEMA and its resellers; not bought, and no third-party copy read: its flange "
             "sizes come from motor makers' drawings, which follow it")
NOVANTA_17 = Source("Novanta IMS, NEMA size 17 1.8deg 2-phase stepper motor, Quick Reference (R060210)",
                    "mechanical specifications, front view", "maker",
                    url="https://novantaims.com/downloads/quickreference/NEMA17.pdf", note=_NOT_READ)
NOVANTA_23 = Source("Novanta IMS, NEMA size 23 1.8deg 2-phase stepper motor, Quick Reference (R052710)",
                    "mechanical specifications, front view", "maker",
                    url="https://novantaims.com/downloads/quickreference/NEMA23.pdf", note=_NOT_READ)
OMEGA = Source("Omega Engineering, OMHT series stepper motors, NEMA 11 to 34", "p. D-2, OMHT17 and OMHT23 drawings",
               "maker", url="https://assets.omega.com/pdf/motion-control/motors/stepper-motors/OMHT_Series.pdf",
               note=_NOT_READ)
TRINAMIC = Source("Trinamic, QSH4218 Manual (V1.03, 2007)", "figure 3.2, dimensions", "maker",
                  url="https://cdn-reichelt.de/documents/datenblatt/C300/QSH4218_manual.pdf", note=_NOT_READ)
PILOT_PLAY = Source("aicad, from ISO 273's fine clearance for M3", "3.2mm less the screw's 3mm: 0.2mm of play across",
                    "typical", note="a pilot hole looser than the screws' close clearance holes no longer locates the "
                                    "motor before the screws do")
SQUARE_TOL = Source("the makers' tolerance on the screws' square", "Trinamic QSH4218 31 +/- 0.2mm; Omega OMHT23 "
                    "47.14 +/- 0.20mm", "typical", note="each hole within the side's tolerance of its place")
CENTRE_PLAY = Source("aicad, from ISO 273's fine clearance for M3", "(3.2mm - 3mm) / 2: the play each way a close "
                     "clearance hole leaves the screw", "typical",
                     note="the pilot places the motor, so its screws' holes must be centred on it within that play")
M4_TYPICAL = Source("the bolt a NEMA 23 flange's Ø5.0 +/-0.25mm through holes take", "M4 (4mm) at any tolerance; "
                    "#10 (4.83mm) near nominal; not M5 (5mm)", "typical",
                    url="https://novanta.com/robotics-automation/wp-content/uploads/sites/3/2026/01/"
                        "Nema23_motors_2022.pdf",
                    note="assumed: no maker drawing read names the bolt; R1's research: the hole equals M5's nominal "
                         "diameter rather than clearing it (Omega's 5.1 or 5.2 is the looser maker)")
E_PLATE = Source("aicad working-to-a-standard, the motor plate example", "the plate thicker than the boss is tall",
                 "typical", note="a printed plate's pilot as a recess or through hole; nothing proud under the flange")
_MOONS_URL = "https://shop.mev-elektronik.com/wp-content/uploads/MOONS_Hybrid_Stepper_Motors.pdf"
MOONS_17 = Source("MOONS' hybrid stepper motors catalog", "p. 37, MS17HD dimensional drawing", "maker",
                  url=_MOONS_URL, note="the shaft from the boss face, the D-cut from its tip (D1 research)")
MOONS_23 = Source("MOONS' hybrid stepper motors catalog", "p. 43, ML23HS dimensional drawing", "maker",
                  url=_MOONS_URL)

# --- values, one per line ----------------------------------------------------------------------------------------

FLANGE_17 = sourced(42.3 * mm, TRINAMIC)        # "flange max. 42.3mm"; Novanta 1.67in (42.3)
BOLTS_17 = sourced(31.0 * mm, TRINAMIC)         # 31 +/- 0.2; Novanta 1.22in (30.99), Omega 31 (1.220)
PILOT_17 = sourced(22.0 * mm, NOVANTA_17)       # 0.866in +0/-0.002 (22.0 +0/-0.052); Omega -0.03, Trinamic -0.05
PILOT_H_17 = sourced(2.0 * mm, OMEGA)           # 2 +/- 0.5 (0.08in); Novanta 0.08in (2.03), Trinamic 2
SHAFT_17 = sourced(5.0 * mm, NOVANTA_17)        # 0.197in (5.0); Omega 5.000, Trinamic 5
TAPPED_17 = sourced(4.5 * mm, NOVANTA_17)       # the M3 threads 4.5mm deep at least; Trinamic 4.5, Omega's #4-40 4.3
FLANGE_23 = sourced(56.4 * mm, OMEGA)           # 2 x 56.4 (2.22in); Novanta 2.22in (56.39)
BOLTS_23 = sourced(47.14 * mm, OMEGA)           # 47.14 (1.856in); Novanta 2.625in (66.67) diagonal, 1.85in (47.1)
PILOT_23 = sourced(38.1 * mm, OMEGA)            # 38.1 +/- 0.03 (1.50in); Novanta 1.500in +/- 0.002 (38.10)
PILOT_H_23 = sourced(1.6 * mm, OMEGA)           # 1.6 +/- 0.2 (0.063in); Novanta 0.063in (1.60)
SHAFT_23 = sourced(0.25 * inch, OMEGA)          # 6.35mm, 1/4in; Novanta the same
FLANGE_HOLE_23 = sourced(5.0 * mm, NOVANTA_23)  # 4 x 0.197in +/- 0.010 (5.0 +/- 0.25) through; Omega 5.2 or 5.1
SHAFT_L_17 = sourced(24.0 * mm, MOONS_17)       # from the boss face, +/- 0.5; Leison/Hanpose 24 too
FLAT_L_17 = sourced(15.0 * mm, MOONS_17)        # the D-cut, from the shaft's tip: 15mm, not the 20mm often assumed
FLAT_17 = sourced(4.5 * mm, MOONS_17)           # across the flat, +/- 0.1 (the flat 0.5 deep)
SHAFT_L_23 = sourced(20.6 * mm, MOONS_23)       # +/- 0.5
FLAT_L_23 = sourced(15.0 * mm, MOONS_23)
FLAT_23 = sourced(5.8 * mm, MOONS_23)           # +/- 0.1, on the 6.35mm shaft
POSITION = sourced(0.2 * mm, SQUARE_TOL, typical=True)        # each screw hole within this of its place
CENTRING = sourced(0.1 * mm, CENTRE_PLAY, typical=True)       # the square's centre within this of the pilot's
PILOT_HEADROOM = sourced(0.2 * mm, PILOT_PLAY, typical=True)  # the pilot's hole at most this over boss + allowance

_ROUND = 1e-3  # mm: a pilot whose two spans across differ by more is not round


# --- text from the values ------------------------------------------------------------------------------------------

# --- measuring the pilot -------------------------------------------------------------------------------------------

_DIRECTIONS = 18  # the wall's extent is read along this many lines, 10deg apart: 36 directions with both ways
_HOLDS = 1e-4  # mm: the circle's radius may exceed the wall's distance by this much (a hole the boss's own size)


@dataclass(frozen=True)
class _Pilot:
    """The pilot as measured: its spans `d1` and `d2` square to its axis along `perps`, the `centre` (positions along
    them) the rules compare with, the diameter `round_d` of its one round part (None: its walls are not one, a slot's
    two arcs), and `reach`, the wall's extent `(cos, sin, lo, hi)` along each of `_DIRECTIONS` lines in the
    perpendiculars' plane."""

    d1: float
    d2: float
    perps: tuple
    centre: tuple
    round_d: float | None
    reach: tuple

    @property
    def spans_differ(self) -> bool:
        return abs(self.d1 - self.d2) > _ROUND

    def nearest_wall(self) -> float:
        """The least distance, from the centre, to the wall's extent in any of the directions."""
        c1, c2 = self.centre
        return min(min(c1 * cos + c2 * sin - lo, hi - c1 * cos - c2 * sin) for cos, sin, lo, hi in self.reach)


def _pilot(m) -> _Pilot:
    """The pilot of `m`, measured once: its wall's extent along `_DIRECTIONS` lines (the first two the
    perpendiculars `p1` and `p2`), and its round part (`Measure.round_wall`) when its walls are one. A hole whose
    spans agree and whose walls are no one round part keeps the spans' middles as its centre and its span as its
    diameter; one whose spans differ, the round part's axis and diameter (D1: a teardrop on FDM), or no centre and no
    diameter (a slot)."""
    n = m.axis("pilot")
    p1, p2 = perpendiculars(n)
    reach = []
    for k in range(_DIRECTIONS):
        angle = math.pi * k / _DIRECTIONS
        cos, sin = math.cos(angle), math.sin(angle)
        direction = tuple(cos * a + sin * b for a, b in zip(p1, p2))
        lo, hi = (q.value for q in m.span("pilot", direction))
        reach.append((cos, sin, lo, hi))
    (_, _, a1, b1), (_, _, a2, b2) = reach[0], reach[_DIRECTIONS // 2]
    d1, d2, middle = b1 - a1, b2 - a2, ((a1 + b1) / 2, (a2 + b2) / 2)
    try:
        d, point = m.round_wall("pilot")
    except CardError as err:
        if err.code != "not-measurable":
            raise
        return _Pilot(d1, d2, (p1, p2), middle, None if abs(d1 - d2) > _ROUND else d1, tuple(reach))
    c = xyz(point)
    return _Pilot(d1, d2, (p1, p2), (dot(c, p1), dot(c, p2)), d.value, tuple(reach))


# --- rules ---------------------------------------------------------------------------------------------------------

@rule("pilot-fit", "the plate's hole for the pilot boss is round, at least the boss's diameter plus the project's "
      f"clearance allowance and at most {PILOT_HEADROOM} more (a teardrop is measured by its round part, and must "
      "hold the boss's circle every way)", source=OMEGA, needs=("pilot",))
def pilot_fit(m, spec):
    a = project_allowance()
    lo = plain(spec.pilot) + a
    hi = lo + plain(spec.pilot_headroom)
    want = f"{lo} to {hi} (the {spec.pilot} boss plus the {a} allowance, at most {spec.pilot_headroom} more)"
    if processes()[m.process("pilot")].holes.teardrop:
        want += (": in an upright wall `Holes(hole.bore(spec.pilot, fit=\"slide\"))` is cut a teardrop that fits "
                 "(`teardrop=False` keeps it round)")
    p = _pilot(m)
    if p.round_d is None:
        return Outcome(False, f"{mm_text(p.d1)} by {mm_text(p.d2)} across: not round", want)
    if p.nearest_wall() < min(plain(spec.pilot).value, p.round_d) / 2 - _HOLDS:
        how = "a flat cutting into the boss's circle" if not p.spans_differ else "its wall inside the boss's circle"
        return Outcome(False, f"{mm_text(p.d1)} by {mm_text(p.d2)} across, {how}: not round", want)
    d = Quantity(round(p.round_d, 6) + 0.0, "length")
    ok = lo.value - 1e-9 <= d.value <= hi.value + 1e-9
    measured = f"{d} (a teardrop's round part, its point outside the boss)" if p.spans_differ else d
    if not ok and abs(d.value - spec.pilot.value) <= 1e-6:
        measured = f"{d}: the boss's own size, with no allowance (fit(spec.pilot, \"clearance\") or spec.pilot_hole())"
    return Outcome(ok, measured, want)


@rule("bolt-square", f"the four screw holes are on the motor's square, each within {POSITION} of its place, the "
      f"square centred on the pilot within {CENTRING}", source=OMEGA, needs=("pilot", "holes"))
def bolt_square(m, spec):
    points = [xyz(p) for p in m.points("holes")]
    side = spec.bolts.value
    want = (f"4 holes on a {side:g} x {side:g}mm square, each within {spec.position} of its place, its centre "
            f"within {spec.centring} of the pilot's")
    fit = fit_rectangle(points, side, side, spec.position.value)
    if fit is None:  # nothing to measure: a check that measured nothing proves nothing
        return Outcome(False, f"{len(points)} holes, lying on no rectangle", want)
    lu, lv = fit.sides
    measured = f"{len(points)} holes on {mm_text(lu)} x {mm_text(lv)}, the worst {mm_text(fit.worst)} from its place"
    if fit.stray:
        measured += f", {len(fit.stray)} more, up to {mm_text(fit.stray[0])} from any place"
    if len(points) != 4 or fit.stray or fit.worst > spec.position.value + 1e-9:
        if len(points) == 4 and abs(lu - lv) < 1e-6 and abs(lu - spec._other_bolts.value) <= spec.position.value:
            measured += f": the NEMA {spec.other} square"
        return Outcome(False, measured, want)
    pilot = _pilot(m)
    (p1, p2), (c1, c2) = pilot.perps, pilot.centre
    off = math.hypot(dot(fit.centre, p1) - c1, dot(fit.centre, p2) - c2)
    measured += f", its centre {mm_text(off)} from the pilot's"
    return Outcome(off <= spec.centring.value + 1e-9, measured, want)


# --- conventions ---------------------------------------------------------------------------------------------------

PILOT_DEPTH = Convention("pilot-depth", "The pilot's hole goes through the plate, or is a recess at least as deep as "
                         f"the boss stands proud ({PILOT_H_17} on NEMA 17, {PILOT_H_23} on NEMA 23), so the flange "
                         "seats flat on the plate.", OMEGA)
FLANGE_SEAT = Convention("flange-seat", "Nothing on the plate's motor side stands proud under the flange (a "
                         f"{FLANGE_17} square on NEMA 17, {FLANGE_23} on NEMA 23): no screw head, rib or boss; the "
                         "shaft and its pulley or coupling clear the plate.", E_PLATE)
SCREWS_17 = Convention("screws", f"The screws are named: {M3} on a metric motor (most printer and hobby motors), "
                       "#4-40 UNC on an inch one, from the plate side into the motor's tapped holes, as long as the "
                       f"plate is thick at the holes plus at most {TAPPED_17} (the threads' depth), so they clamp "
                       "before they bottom out.", NOVANTA_17)
SCREWS_23 = Convention("flange-bolts", f"The bolts are named: {M4} (or #10 on an inch build; no maker drawing "
                       f"names the bolt, and an M5 does not clear the hole at its tolerance) through the flange's "
                       f"{FLANGE_HOLE_23} holes, into a tapped plate or through the plate's clearance holes to nuts, "
                       "each reachable with a driver with the motor in place.", M4_TYPICAL)


# --- the spec ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class NemaFace(Spec):
    """A NEMA stepper motor's mounting face: the `flange` square (at most), the `pilot` boss `pilot_h` proud, the
    four screws on a `bolts` square centred on it (each within `position` of its place, the square within
    `centring` of the pilot), the `shaft` (`shaft_length` from the boss face, a D-flat `flat` across over its last
    `flat_length`; MOONS); `screw` the catalog bolt a metric motor takes. The plate's hole for the
    pilot is the boss plus the project's allowance, at most `pilot_headroom` more. `pattern()` gives the screws'
    places for `Holes(at=)`, `pilot_hole()` the pilot's hole."""

    card: ClassVar[str] = "nema_motor"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("pilot", "feature", "the plate's hole for the motor's pilot boss: a Holes, or a cut with a round wall"),
        Role("holes", "pattern", "the plate's holes for the motor's four screws"),
    )
    rules: ClassVar[tuple[Rule, ...]] = (pilot_fit, bolt_square)

    size: int
    screw: Bolt
    flange: Sourced
    bolts: Sourced
    pilot: Sourced
    pilot_h: Sourced
    shaft: Sourced
    shaft_length: Sourced
    flat_length: Sourced
    flat: Sourced
    position: Sourced
    centring: Sourced
    pilot_headroom: Sourced

    @property
    def other(self) -> int:
        """The other carded size: a NEMA 23 square on a NEMA 17 plate is named in the failure."""
        return 23 if self.size == 17 else 17

    @property
    def _other_bolts(self) -> Sourced:
        return BOLTS_23 if self.size == 17 else BOLTS_17

    def pattern(self) -> list[tuple[Quantity, Quantity]]:
        """The four screws' centres about the pilot's centre, counter-clockwise from (-u, -v), for `Holes(at=)`."""
        h = plain(self.bolts) / 2
        return [(-h, -h), (h, -h), (h, h), (-h, h)]

    def pilot_hole(self, allowance: Quantity | None = None) -> Quantity:
        """The pilot's hole: the boss plus `allowance`, by default the build's `[fits] clearance` (the same as
        `fit(spec.pilot, "clearance")`): `Holes(spec.pilot_hole())`. Give a larger allowance only for a printer that
        needs it: the `pilot-fit` rule allows the project's allowance plus `pilot_headroom`."""
        return plain(self.pilot) + (project_allowance() if allowance is None else allowance)


@dataclass(frozen=True)
class Nema17(NemaFace):
    """NEMA 17: M3 (or #4-40) screws into the motor's tapped holes, at most `tapped` deep."""

    conventions: ClassVar[tuple[Convention, ...]] = (PILOT_DEPTH, FLANGE_SEAT, SCREWS_17)

    tapped: Sourced


@dataclass(frozen=True)
class Nema23(NemaFace):
    """NEMA 23: M4 (or #10) bolts through the flange's `flange_hole` through holes (R1: M5 does not clear them)."""

    conventions: ClassVar[tuple[Convention, ...]] = (PILOT_DEPTH, FLANGE_SEAT, SCREWS_23)

    flange_hole: Sourced


# --- the spec constructor ------------------------------------------------------------------------------------------

SIZES = (17, 23)


def face(size: int = 17) -> NemaFace:
    """A NEMA stepper motor's mounting face: `size` 17 or 23 (the frame's flange, 1.7 or 2.3in).

    The pilot boss, the screws' square centred on it, the screws and the shaft (NEMA ICS 16, as makers draw it)."""
    n = whole(size)
    common = dict(position=POSITION, centring=CENTRING, pilot_headroom=PILOT_HEADROOM)
    if n == 17:
        return Nema17("NEMA 17", size=17, screw=M3, flange=FLANGE_17, bolts=BOLTS_17, pilot=PILOT_17,
                      pilot_h=PILOT_H_17, shaft=SHAFT_17, shaft_length=SHAFT_L_17, flat_length=FLAT_L_17,
                      flat=FLAT_17, tapped=TAPPED_17, **common)
    if n == 23:
        return Nema23("NEMA 23", size=23, screw=M4, flange=FLANGE_23, bolts=BOLTS_23, pilot=PILOT_23,
                      pilot_h=PILOT_H_23, shaft=SHAFT_23, shaft_length=SHAFT_L_23, flat_length=FLAT_L_23,
                      flat=FLAT_23, flange_hole=FLANGE_HOLE_23, **common)
    raise CardError(f"nema_motor.face({size!r}): the card has NEMA 17 and NEMA 23 faces: face(17) or face(23)",
                    code="unknown-spec")


EXAMPLES = (face(17), face(23))
