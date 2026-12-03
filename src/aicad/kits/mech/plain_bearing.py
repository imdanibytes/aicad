"""Plain (hydrodynamic) bearings (the engine, 2026-11-22): split steel-backed half shells with a lining, the thrust
washers that set a shaft's end float, and the checks of a journal running in a pair of shells in a housing bore.

- `BearingShellSpec(d, width, wall, ...)` is a half shell as a value: the journal's nominal `d` (the shell's bore as
  modelled), its `width`, its `wall` with its deviations (`wall_tol`), its `crush` (ISO 6524's crush height: the
  peripheral length's excess over half the housing bore's circumference), its `lining` (a material with a
  `bearing_pressure`: `alsn20`, `cupb24sn4`, `snsb8cu4`), and its optional oil `groove`, `oil_hole` and locating
  `tang`. `BearingShell(spec)` is the shell as a bought part: half a ring of `wall` round the z axis, on +y, from
  z = 0 to `width`; a pair per journal, the other turned 180deg about z (`.at(0*mm, 0*mm, z, turn=180*deg)`).
- `PlainBearing(shells, journal=, housing=, load=, speed=, oil=)` ties a journal to its housing bore and shells, and
  `checks()` yields: the diametral oil clearance from the journal's and the bore's limits (an ISO 286 class, the
  class a part declares with `Part.fit`, or explicit deviations) and the shells' walls, against a band (`clearance=`,
  of d); the crush at the bore's limits against a band; the specific load F / (d b) against the lining's allowable;
  and the least oil film at the clearance's both ends (Sommerfeld's number, the short-bearing eccentricity) against
  the least film (`min_film=`, Trumpler's criterion unless given).
- `ThrustSpec(inner, outer, thickness, ...)` and `ThrustWasher(spec)` are a half-ring thrust washer; `EndFloat(space,
  stack)` the axial clearance of a shaft's thrust faces over the stack of the web and washers between them, worst
  case, against a band.

The film (`film`): Sommerfeld's number S = (R/c)^2 mu N / P (P = F / (L D), N rev/s, c the radial clearance), and
the short-bearing (Ocvirk) load relation in it, S = (D/L)^2 (1 - e^2)^2 / (pi e sqrt(pi^2 (1 - e^2) + 16 e^2)),
solved for the eccentricity ratio e; the least film h_min = c (1 - e). DuBois and Ocvirk (NACA Report 1157, 1953)
measured it good to L/D about 1; past that it overstates the load a film carries (the long bearing's lower), and the
check's note says so. Steady load at one speed: a crank's rotating load (a mobility or orbit analysis) is not
modelled; give the peak load and the speed it comes at.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, replace
from typing import ClassVar

from aicad.checks import _CHECKING, Declaration, Measured, declares
from aicad.core.datums import Datum
from aicad.core.features import Box, Extrude, Revolve
from aicad.core.graph import ModelError
from aicad.core.iso286 import (Tolerance, ToleranceError, grade_limits, grades_text, is_shaft, limits, num,
                                signed)
from aicad.core.part import Part, _recording
from aicad.core.placement import axis_frame
from aicad.core.sketch import Sketch
from aicad.core.sources import Source
from aicad.core.units import Quantity, deg, mm, require, value_text
from aicad.errors import AicadError, caller_source
from aicad.kits.mech.fits import declared, pair
from aicad.kits.mech.mech_materials import LINING_NAMES
from aicad.kits.mech.spec import check_of
from aicad.materials import given
from aicad.materials import value as material_value
from aicad.process import processes

OCVIRK = Source("DuBois, G. B. and Ocvirk, F. W., Analytical derivation and experimental evaluation of short-bearing "
                "approximation for full journal bearings, NACA Report 1157 (1953)", "the short bearing's load W = mu U "
                "L^3 e / (4 c^2 (1 - e^2)^2) sqrt(pi^2 (1 - e^2) + 16 e^2) (Guembel's half film), so S = (D/L)^2 "
                "(1 - e^2)^2 / (pi e sqrt(pi^2 (1 - e^2) + 16 e^2)); h_min = c (1 - e)", "typical",
                note="as Hamrock's Fundamentals of Fluid Film Lubrication (ch. 10) and Shigley's Mechanical Engineering "
                     "Design (ch. 12, Sommerfeld's number S = (r/c)^2 mu N / P) give it, from memory: at L/D 0.5 and "
                     "S 0.25 it reads e 0.60, h_min/c 0.40 (the hand check in tests/mech/test_plain_bearing.py); "
                     "Raimondi and Boyd's finite-bearing charts are not read")
TRUMPLER = Source("Trumpler, P. R., Design of Film Bearings (Macmillan, 1966), as Shigley's Mechanical Engineering "
                  "Design (ch. 12) quotes it", "the least film h0 >= 0.0002 + 0.00004 d in (d in inches), 0.00508mm + "
                  "0.00004 d", "typical", note="from memory; a steady-load criterion: an engine's shells run thinner "
                  "at their peak (give min_film=)")
CLEARANCE = Source("The plain bearing designers' rule of thumb", "a diametral oil clearance of 0.0005 to 0.001 d for "
                   "an automotive crankshaft bearing (0.001 d for an industrial one)", "typical",
                   note="from memory (Shigley ch. 12; the engine makers' manuals: about 0.02 to 0.06mm at d 50mm)")
CRUSH = Source("ISO 6524, plain bearings: thin-walled half bearings, checking of the peripheral length", "the crush "
               "height: the peripheral length's excess over half the checking bore's circumference; about 0.0004 to "
               "0.0015 D", "typical", note="from memory: the band is common practice, the shell maker's figure governs; "
               "a housing that grows more than the steel back (an aluminium block when hot) takes crush away, unread")
WALL = Source("ISO 3548-1 and -2, plain bearings: thin-walled half bearings, wall thickness", "a shell's wall held to "
              "about 0.005mm, made under its nominal so a bore and journal at nominal leave the oil clearance", "typical",
              note="from memory")
ASTM_D341 = Source("ASTM D341, viscosity-temperature charts for liquid petroleum products", "Walther's equation: lg lg "
                   "(nu + 0.7) = A - B lg T (nu in cSt, T in K), through the oil's nu at 40 and 100C", "standard",
                   note="the oils' nu40 and nu100 are typical of their grades (SAE J300's 100C bands, ISO 3448's 40C "
                        "midpoints), from memory; density 0.00063 g/cm3 less a kelvin")

STEEL_BACK = "steel"  # a shell's and a thrust washer's backing: its BOM material and its mass


class PlainBearingError(AicadError):
    """A plain bearing, shell, thrust washer or end float refused at its line, with the fix (`bad-plain-bearing`)."""

    code = "bad-plain-bearing"


# --- oil ---------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Oil:
    """A lubricating oil by its kinematic viscosity at 40 and 100C (`nu40`, `nu100`, cSt) and its density at 15C
    (g/cm3): `kinematic(at)` (cSt) by ASTM D341's Walther line, `viscosity(at)` its dynamic viscosity (Pa s) at `at`
    C. `mech.OILS["SAE 30"]`."""

    name: str
    nu40: float
    nu100: float
    density: float

    def kinematic(self, at: float) -> float:
        """The kinematic viscosity (cSt, mm2/s) at `at` C: Walther's line through nu40 and nu100 (`ASTM_D341`)."""
        _celsius(at, f"Oil {self.name!r} at")
        w = lambda nu: math.log10(math.log10(nu + 0.7))
        t40, t100 = math.log10(313.15), math.log10(373.15)
        b = (w(self.nu40) - w(self.nu100)) / (t100 - t40)
        a = w(self.nu40) + b * t40
        return 10 ** (10 ** (a - b * math.log10(at + 273.15))) - 0.7

    def viscosity(self, at: float) -> float:
        """The dynamic viscosity (Pa s) at `at` C: nu x rho, rho falling 0.00063 g/cm3 a kelvin from 15C."""
        rho = self.density - 0.00063 * (at - 15.0)
        return self.kinematic(at) * rho / 1000.0

    def __str__(self) -> str:
        return self.name


OILS = {o.name: o for o in (
    Oil("SAE 30", 100.0, 11.0, 0.885),
    Oil("SAE 40", 150.0, 14.5, 0.890),
    Oil("SAE 5W-30", 62.0, 10.3, 0.855),
    Oil("SAE 10W-30", 70.0, 10.5, 0.865),
    Oil("SAE 15W-40", 105.0, 14.5, 0.880),
    Oil("ISO VG 32", 32.0, 5.4, 0.860),
    Oil("ISO VG 46", 46.0, 6.8, 0.865),
    Oil("ISO VG 68", 68.0, 8.7, 0.875),
)}


def _celsius(at, what: str) -> float:
    if not (isinstance(at, (int, float)) and not isinstance(at, bool) and math.isfinite(at) and -40 <= at <= 200):
        raise PlainBearingError(f"{what} is a temperature in C, a plain number from -40 to 200 (80 for an engine's "
                                f"sump), got {value_text(at)}", source=caller_source())
    return float(at)


# --- the film ----------------------------------------------------------------------------------------------------

def sommerfeld_number(r_over_c: float, viscosity: float, rev_per_s: float, pressure: float) -> float:
    """Sommerfeld's S = (R/c)^2 mu N / P: `r_over_c` the journal's radius over the radial clearance, `viscosity`
    Pa s, `rev_per_s` the journal's speed (rev/s), `pressure` the projected load F / (L D), Pa."""
    return r_over_c ** 2 * viscosity * rev_per_s / pressure


def short_bearing_s(e: float, l_over_d: float) -> float:
    """S at eccentricity ratio `e` (0 < e < 1) of a short bearing `l_over_d` long (`OCVIRK`)."""
    return (1 - e * e) ** 2 / (math.pi * e * math.sqrt(math.pi ** 2 * (1 - e * e) + 16 * e * e)) / l_over_d ** 2


def eccentricity(s: float, l_over_d: float) -> float:
    """The eccentricity ratio e in (0, 1) at which a short bearing `l_over_d` long carries Sommerfeld's number `s`
    (`OCVIRK`; S falls from infinity at e 0 to 0 at e 1, so one e answers each S)."""
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if mid in (lo, hi):
            break
        if short_bearing_s(mid, l_over_d) > s:
            lo = mid
        else:
            hi = mid
    return min(max((lo + hi) / 2, 1e-12), 1 - 1e-12)


@dataclass(frozen=True)
class Film:
    """A film's state at one clearance: the diametral `clearance` (mm), Sommerfeld's `s`, the eccentricity ratio `e`
    and the least film `h_min` (mm)."""

    clearance: float
    s: float
    e: float
    h_min: float


def film(d: float, width: float, clearance: float, viscosity: float, rpm: float, load: float) -> Film:
    """The film of a journal `d` mm across in a bearing `width` mm long with a diametral `clearance` (mm), oil of
    `viscosity` (Pa s), at `rpm` under `load` (N): Sommerfeld's number, the short bearing's eccentricity, h_min =
    c (1 - e) with c the radial clearance (`OCVIRK`)."""
    c = clearance / 2
    s = sommerfeld_number(d / 2 / c, viscosity, rpm / 60, load / (d * width) * 1e6)
    e = eccentricity(s, width / d)
    return Film(clearance, s, e, c * (1 - e))


def trumpler(d: float) -> float:
    """Trumpler's least film (mm) for a journal `d` mm across: 0.00508 + 0.00004 d (`TRUMPLER`)."""
    return 0.00508 + 0.00004 * d


# --- deviations --------------------------------------------------------------------------------------------------

def _tolerance(value, what: str, source, example: str = "Tolerance(0*mm, -0.05*mm)") -> Tolerance:
    """`value` as a `Tolerance`, refused unless it is one (the `(upper, lower)` tuple it once was names the fix)."""
    if isinstance(value, Tolerance):
        return value
    raise PlainBearingError(f"{what} is a Tolerance, {example} (upper first), got {value_text(value)}", source=source)


@dataclass(frozen=True)
class FitBand:
    """A diameter's tolerance as a bearing reads it: its `(upper, lower)` deviations (mm), its `text`, and its
    `grades` (None: made to the band; a count: graded, `Part.fit(grades=)`)."""

    upper: float
    lower: float
    text: str
    grades: int | None = None

    @property
    def dev(self) -> tuple[float, float]:
        return self.upper, self.lower

    def graded(self) -> list[tuple[float, float]]:
        """Each grade's (upper, lower), smallest first; the whole band alone when not graded."""
        if self.grades is None:
            return [self.dev]
        return grade_limits(Tolerance(self.upper, self.lower), 0, self.grades)


def deviations(value, nominal: float, what: str, *, shaft: bool, source=None) -> FitBand:
    """The `FitBand` of a diameter of `nominal` mm given as an ISO 286 class (`"g5"`, `"H6"`), a `Tolerance`
    (`Tolerance.shaft(0*mm, -0.007*mm)`; a bare one taken as this side's), or `(part, feature)` whose class or
    Tolerance the part declares (`self.fit(self.main, "g5", grades=3)`, read by `fits.declared` with its grades)."""
    source = source or caller_source()
    grades = None
    case = "a shaft's" if shaft else "a hole's"
    if isinstance(value, tuple) and len(value) == 2 and isinstance(value[0], Part):
        part, feature = value
        made = declared(part, feature, shaft=shaft)
        if made is None:
            raise PlainBearingError(f"{what}: {part.path} declares no {case} fit on "
                                    f"{feature.path if hasattr(feature, 'path') else feature}: declare it in its build() "
                                    f"(self.fit(..., \"{'g5' if shaft else 'H6'}\")), or give the class or the "
                                    f"Tolerance here", source=source)
        value, grades = made.cls, made.grades
    if isinstance(value, Tolerance):
        if value.side is not None and (value.side == "shaft") != shaft:
            raise PlainBearingError(f"{what} is {case} tolerance, got Tolerance.{value.side}(...)", source=source)
        g = f", {grades} grades" if grades else ""
        return FitBand(value.upper, value.lower, f"{value}{g}", grades)
    if isinstance(value, str):
        if is_shaft(value) != shaft:
            raise PlainBearingError(f"{what} is {'a shaft' if shaft else 'a hole'}'s class "
                                    f"({'lower' if shaft else 'upper'} case, like {'g5' if shaft else 'H6'}), got "
                                    f"{value_text(value)}", source=source)
        try:
            up, lo = limits(value, nominal)
        except ToleranceError as err:
            raise PlainBearingError(f"{what}: {err.message}", source=source) from None
        g = f", {grades} grades" if grades else ""
        return FitBand(up, lo, f"{value} ({signed(up)}/{signed(lo)}){g}", grades)
    raise PlainBearingError(f"{what} is an ISO 286 class (\"{'g5' if shaft else 'H6'}\"), a Tolerance "
                            f"(Tolerance.{'shaft' if shaft else 'hole'}(...)), or (part, feature) with a declared fit, "
                            f"got {value_text(value)}", source=source)


def _band(value, what: str, source) -> tuple[float, float]:
    if not (isinstance(value, tuple) and len(value) == 2
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in value)
            and 0 <= value[0] < value[1]):
        raise PlainBearingError(f"{what} is a band (least, most) of plain numbers, least first, got "
                                f"{value_text(value)}", source=source)
    return float(value[0]), float(value[1])


def _lining_allowable(lining: str):
    """The lining's `bearing_pressure` Value, None where it has none."""
    return material_value(lining, "bearing_pressure")


def _is_lining(lining) -> bool:
    """Whether `lining` names a material with a `bearing_pressure` (the kit's own answered without the registry, so
    the module's sample specs are made while the kit registers)."""
    return isinstance(lining, str) and (lining in LINING_NAMES or _lining_allowable(lining) is not None)


def _length_band(value, what: str, source) -> tuple[float, float]:
    if not (isinstance(value, tuple) and len(value) == 2):
        raise PlainBearingError(f"{what} is a band (least, most) of lengths, like (0.05*mm, 0.25*mm), got "
                                f"{value_text(value)}", source=source)
    lo, hi = (require(v, "length", what, source).value for v in value)
    if not 0 <= lo < hi:
        raise PlainBearingError(f"{what} is (least, most), 0 <= least < most, got ({num(lo)}, {num(hi)})mm",
                                source=source)
    return lo, hi


# --- the half shell ----------------------------------------------------------------------------------------------

@dataclass(frozen=True, init=False)
class BearingShellSpec:
    """A split steel-backed half shell (a thin-walled half bearing, ISO 3548) as a value: the journal's nominal `d`
    (the shell's bore as modelled), its `width`, its `wall` with its `wall_tol` (a `Tolerance`: made under nominal,
    the oil clearance comes from it, `WALL`) and its `wall_grades` (None, or the count of wall grades it is made in,
    colour-coded: `mech.PlainBearing` picks the grade for each journal and bore grade), its `crush` (ISO 6524's crush
    height, the peripheral length's excess over half the housing bore's circumference at the bore's nominal), its
    `lining` (a material with a `bearing_pressure`), and its optional oil `groove` (a circumferential groove `groove`
    wide in the bore, mid width), `oil_hole` (a radial hole that across, at the crown, +y, turned `oil_hole_at` from
    it about the shell's axis toward +x, to meet a feed that leaves the bore off the crown) and locating `tang` (a lug
    out of its back at the +x parting line, at z = 0: `tang_size`, the notch `mech.tang_notch` cuts for it). `outside`
    is the housing bore's nominal, d + 2 wall."""

    kind: ClassVar[str] = "bearing_shell"  # a Part param type, as catalog items are (`core.part` reads `kind`)

    d: Quantity
    width: Quantity
    wall: Quantity
    wall_tol: Tolerance
    crush: Quantity
    lining: str
    groove: Quantity | None
    oil_hole: Quantity | None
    tang: bool
    wall_grades: int | None
    oil_hole_at: Quantity

    def __init__(self, d, width, wall, *, wall_tol=Tolerance(-0.010 * mm, -0.015 * mm), crush=0.04 * mm,
                 lining="alsn20", groove=None, oil_hole=None, tang=False, wall_grades=None, oil_hole_at=0 * deg):
        source = caller_source()
        d = require(d, "length", "BearingShellSpec d", source)
        width = require(width, "length", "BearingShellSpec width", source)
        wall = require(wall, "length", "BearingShellSpec wall", source)
        crush = require(crush, "length", "BearingShellSpec crush", source)
        if not (d.value > 0 and width.value > 0 and wall.value > 0):
            raise PlainBearingError(f"a shell's d, width and wall are over 0, got {d}, {width}, {wall}", source=source)
        if not wall.value < d.value / 4:
            raise PlainBearingError(f"a thin-walled shell's wall ({wall}) is under a quarter of its bore ({d}): a "
                                    f"thicker one is a bush", source=source)
        tol = _tolerance(wall_tol, "BearingShellSpec wall_tol", source, "Tolerance(-0.010*mm, -0.015*mm)")
        if not tol.lower > -wall.value / 2:
            raise PlainBearingError(f"BearingShellSpec wall_tol {signed(tol.lower)}mm takes over half of the {wall} "
                                    f"wall", source=source)
        if crush.value < 0:
            raise PlainBearingError(f"a shell's crush is 0 or more (its peripheral length's excess), got {crush}",
                                    source=source)
        if not _is_lining(lining):
            raise PlainBearingError(f"a shell's lining is a material with a bearing_pressure "
                                    f"({', '.join(sorted({m for m, _ in given('bearing_pressure')}))}), got {value_text(lining)}",
                                    source=source)
        if groove is not None:
            groove = require(groove, "length", "BearingShellSpec groove", source)
            if not 0 < groove.value < width.value / 2:
                raise PlainBearingError(f"a shell's oil groove ({groove}) is under half its width ({width})",
                                        source=source)
        at = require(oil_hole_at, "angle", "BearingShellSpec oil_hole_at", source)
        if oil_hole is not None:
            oil_hole = require(oil_hole, "length", "BearingShellSpec oil_hole", source)
            if not 0 < oil_hole.value < width.value * 0.8:
                raise PlainBearingError(f"a shell's oil hole ({oil_hole}) is under 0.8 of its width ({width})",
                                        source=source)
            half = math.degrees(oil_hole.value / 2 / (d.value / 2 + wall.value))  # the hole's half angle at the back
            if not abs(at.value) + half < 85:
                raise PlainBearingError(f"a shell's oil hole at {num(at.value, 2)}deg from the crown runs past its "
                                        f"half (within 85deg of the crown, less its own {num(half, 1)}deg)",
                                        source=source)
        elif at.value != 0:
            raise PlainBearingError("BearingShellSpec oil_hole_at turns its oil hole: give oil_hole= too",
                                    source=source)
        if not isinstance(tang, bool):
            raise PlainBearingError(f"BearingShellSpec tang is True or False, got {value_text(tang)}", source=source)
        if wall_grades is not None and (isinstance(wall_grades, bool) or not isinstance(wall_grades, int)
                                        or not 2 <= wall_grades <= 9):
            raise PlainBearingError(f"BearingShellSpec wall_grades is how many wall grades it is made in, a whole "
                                    f"number 2 to 9, got {value_text(wall_grades)}", source=source)
        for k, v in (("d", d), ("width", width), ("wall", wall), ("wall_tol", Tolerance(tol.upper, tol.lower)),
                     ("crush", crush), ("lining", lining), ("groove", groove), ("oil_hole", oil_hole), ("tang", tang),
                     ("wall_grades", wall_grades), ("oil_hole_at", at)):
            object.__setattr__(self, k, v)

    @property
    def tang_size(self) -> tuple[float, float, float]:
        """The tang's `(h, length, w)` mm: how far it stands out of the back, its length along the parting line
        (from the split, +y) and its width along the shell's axis (from z = 0)."""
        t = self.wall.value
        return min(0.6 * t, 1.5), max(2.0, 0.08 * self.d.value), max(1.5, 0.2 * self.width.value)

    def wall_graded(self) -> list[tuple[float, float]]:
        """The wall's (upper, lower) by grade, thinnest first; its whole tolerance alone when not graded."""
        if self.wall_grades is None:
            return [(self.wall_tol.upper, self.wall_tol.lower)]
        return grade_limits(self.wall_tol, 0, self.wall_grades)

    @property
    def outside(self) -> Quantity:
        """The housing bore's nominal: d + 2 wall."""
        return self.d + 2 * self.wall

    def plain(self) -> "BearingShellSpec":
        """This shell with no groove, oil hole or tang: an engine's lower (loaded) main shell."""
        return replace(self, groove=None, oil_hole=None, tang=False, oil_hole_at=0 * deg)

    @property
    def name(self) -> str:
        extras = [w for w, on in (("grooved", self.groove), ("oil hole", self.oil_hole), ("tang", self.tang),
                                  (f"walls in {self.wall_grades} grades", self.wall_grades)) if on]
        return (f"half shell {num(self.d.value, 3)} x {num(self.width.value, 3)} x {num(self.wall.value, 3)}, "
                f"{self.lining} lining" + (f", {', '.join(extras)}" if extras else ""))

    def __str__(self) -> str:
        return self.name


_SHELL = BearingShellSpec(50 * mm, 20 * mm, 2 * mm)


class BearingShell(Part):
    """A thin-walled half bearing shell (`mech.BearingShell(spec)`, a `BearingShellSpec`): half a ring round the part's z
    axis on +y, its bore `d` and its back `d + 2 wall` across, from z = 0 to `width`; its oil groove, hole and tang
    where the spec has them. A pair per journal: the other turned 180deg about z. Bought (steel-backed, its lining
    named in its designation). Ports `bore` (its running face), `back`, `bottom` (z = 0, n -z), `top` (n +z) and the
    two parting faces `split_a` (+x) and `split_b` (-x)."""

    process = "none"
    material = STEEL_BACK
    spec: BearingShellSpec = _SHELL

    def __init__(self, spec=None, **params):
        if spec is not None:
            params["spec"] = spec
        super().__init__(**params)

    @property
    def designation(self) -> str:
        return f"{self.spec.name}, steel-backed (ISO 3548)"

    def graded_note(self) -> str:
        """The BOM's note: the wall grades it is bought in, each grade's wall deviations (colour-coded by the maker)."""
        s = self.spec
        if not s.wall_grades:
            return ""
        return f"graded: walls in {s.wall_grades} grades: {grades_text(s.wall_tol, 0, s.wall_grades)}"

    def build(self):
        s = self.spec
        r, t, b = s.d.value / 2, s.wall.value, s.width.value
        self.section = plane = _xz_plane()
        # each section centred off the axis, the axis moved back onto the part's z (`Revolve(offset=)`)
        self.shell = Revolve(Sketch.rect(t * mm, b * mm).on(plane, offset=((r + t / 2) * mm, b / 2 * mm)),
                             180 * deg, offset=-(r + t / 2) * mm)
        if s.groove is not None:
            depth = 0.4 * t
            at = r + depth / 2 - 0.25  # from 0.5mm inside the bore (no face on face) out to the groove's floor
            ring = Sketch.rect((depth + 0.5) * mm, s.groove).on(plane, offset=(at * mm, b / 2 * mm))
            self.groove = Revolve(ring, 360 * deg, offset=-at * mm, cut=True)
        if s.oil_hole is not None:
            a = math.radians(s.oil_hole_at.value)  # from the crown (+y) toward +x
            out = (math.sin(a), math.cos(a), 0.0)
            self.crown = crown = Datum.frame(at=(out[0] * (r + t) * mm, out[1] * (r + t) * mm, b / 2 * mm),
                                             normal=out)
            self.oil_hole = Extrude(Sketch.circle(s.oil_hole / 2).on(crown), (t + 0.5) * mm, cut=True)
        if s.tang:
            h, length, w = s.tang_size
            # pressed out of the wall: from its middle out past the back by h
            self.tang = Box((h + t / 2) * mm, length * mm, w * mm).at((r + t / 2 + (h + t / 2) / 2) * mm,
                                                                      length / 2 * mm, 0 * mm)
        self.port("bore", self.shell.side["-u"])
        self.port("back", self.shell.side["+u"])
        self.port("bottom", self.shell.side["-v"])
        self.port("top", self.shell.side["+v"])
        self.port("split_a", self.shell.start)
        self.port("split_b", self.shell.end)


TANG_CLEAR = 0.2  # mm: a tang notch's clearance round the tang (and 0.5mm into the bore, no face on face)
TANG_RUN_OUT = 1.0  # mm: the notch's cutter runs out this far past the shell's edge (out through a housing's face)


def tang_notch(part, name: str, shell, *, at=(0 * mm, 0 * mm, 0 * mm), turn=0 * deg, axis=None):
    """Inside a housing part's `build()`: the notch a shell's locating tang sits in (#33), cut where the shell is
    placed by the same `at`, `turn` and `axis` its `mech.BearingShell(spec).at(x, y, z, turn=, axis=)` takes in the
    assembly (the housing's axes): the tang's box (`BearingShellSpec.tang_size`) at the shell's +x parting line,
    `TANG_CLEAR` larger round it and run out `TANG_RUN_OUT` past the shell's edge, from 0.5mm inside the bore out
    past its back (machined, in a cast or moulded housing). Sets `<name>` (the cut) and returns it, and its frame as
    `<name>_at`. A tang with no notch is a clash the overlap check finds; this cuts the notch for it."""
    source = caller_source()
    if not isinstance(part, Part) or _recording.get() is not part:
        raise ModelError("mech.tang_notch(self, \"notch\", spec, at=..., turn=..., axis=...) goes in the build() of "
                         "the housing it is cut in", code="bad-feature-args", source=source)
    if not isinstance(name, str) or not name.isidentifier():
        raise ModelError(f"mech.tang_notch name is a feature name like \"notch\", got {value_text(name)}",
                         path=part.path, code="bad-feature-args", source=source)
    spec = shell.spec if isinstance(shell, BearingShell) else shell
    if not isinstance(spec, BearingShellSpec):
        raise ModelError(f"mech.tang_notch takes the shell's BearingShellSpec, got {value_text(shell)}",
                         path=part.path, code="bad-feature-args", source=source)
    if not (isinstance(at, tuple) and len(at) == 3):
        raise ModelError(f"mech.tang_notch at= is the shell's (x, y, z) in this part's axes, got {value_text(at)}",
                         path=part.path, code="bad-feature-args", source=source)
    t = [require(v, "length", "mech.tang_notch at", source).value for v in at]
    turned = math.radians(require(turn, "angle", "mech.tang_notch turn", source).value)
    u, v, n = axis_frame("+z" if axis is None else axis, source)
    c, s_ = math.cos(turned), math.sin(turned)
    u, v = (tuple(c * a + s_ * b for a, b in zip(u, v)), tuple(-s_ * a + c * b for a, b in zip(u, v)))
    h, length, w = spec.tang_size
    r, wall = spec.d.value / 2, spec.wall.value
    x0, x1 = r + wall - 0.5, r + wall + h + TANG_CLEAR
    y0, y1 = -0.5, length + TANG_CLEAR
    local = ((x0 + x1) / 2, (y0 + y1) / 2, -TANG_CLEAR - TANG_RUN_OUT)
    where = [t[k] + local[0] * u[k] + local[1] * v[k] + local[2] * n[k] for k in range(3)]
    # the cut's frame faces -n (a cut runs along -normal: up the shell's axis), its u turned onto the shell's x
    m = tuple(-c for c in n)
    v0 = (0.0, 1.0, 0.0) if abs(m[2]) > 1 - 1e-9 else tuple(z - m[2] * c for z, c in zip((0.0, 0.0, 1.0), m))
    size = math.sqrt(sum(c * c for c in v0))
    v0 = tuple(c / size for c in v0)
    u0 = (v0[1] * m[2] - v0[2] * m[1], v0[2] * m[0] - v0[0] * m[2], v0[0] * m[1] - v0[1] * m[0])
    spin = math.degrees(math.atan2(sum(a * b for a, b in zip(u, v0)), sum(a * b for a, b in zip(u, u0))))
    frame = Datum.frame(at=tuple(c * mm for c in where), normal=m, turn=spin * deg)
    setattr(part, f"{name}_at", frame)
    cut = Extrude(Sketch.rect((x1 - x0) * mm, (y1 - y0) * mm).on(frame), (w + 2 * TANG_CLEAR + TANG_RUN_OUT) * mm, cut=True)
    setattr(part, name, cut)
    process = part.process  # a machined housing: the notch's square corners are the slot cutter's
    made = None if process is None else processes().get(process)
    if made is None or "cnc-inside-corner" in made.lints:
        part.allow("cnc-inside-corner", on=cut, reason="a tang notch is cut by a side-and-face cutter across the "
                                                       "split face: its square corners are the cutter's")
    if made is not None and any(lint.startswith(("cast-", "mould-")) for lint in made.lints):
        part.machined(cut)  # a cast or moulded housing's notch is machined after, with its bore
    return cut


@dataclass(frozen=True, eq=False)
class OilHolesOk(Declaration):
    """`oil_holes_ok(self)`'s declaration: each shell with an oil hole among the checking assembly's parts, its hole
    read against the housing's feed (`aicad.kits.mech.kernel.oil_holes_measured`)."""

    measured_by = Measured("aicad.kits.mech.kernel.oil_holes_measured:run_oil_holes_ok")

    def default_name(self) -> str:
        return "oil_holes_ok"


@declares
def oil_holes_ok(self, *, name: str | None = None) -> OilHolesOk:
    """Each plain bearing shell with an oil hole among this assembly's parts (at any depth): its hole's opening at
    the shell's back meets a feed in the housing round it, at least half its disc open 0.5mm past the back and its
    centre open (#46). In `checks()`: `yield mech.oil_holes_ok(self)`. A feed that leaves the bore off the crown asks
    the shell's hole turned to it, `BearingShellSpec(oil_hole_at=45*deg)`."""
    source = caller_source()
    if _CHECKING.get() is not self:
        raise ModelError("oil_holes_ok(self) reads the checking assembly's own parts: yield "
                         "mech.oil_holes_ok(self) in its checks()", code="bad-check-args", source=source)
    return OilHolesOk(name=name, source=source)


def _xz_plane():
    """The part's xz plane as a sketch frame: u along +x, v along +z (a Revolve's axis `v` is the part's z)."""
    return Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-y")


# --- the bearing -------------------------------------------------------------------------------------------------

def _shell_specs(shells, source) -> tuple[BearingShellSpec, float | None]:
    """The one BearingShellSpec a bearing's shells share (a BearingShell, a BearingShellSpec, or a pair of either): their d, width,
    wall, deviations, crush and lining alike (a pair may differ in groove, hole and tang); and the groove (mm) that
    runs all the way round when every shell has one (the widest), else None."""
    items = list(shells) if isinstance(shells, (tuple, list)) else [shells]
    specs = [s.spec if isinstance(s, BearingShell) else s for s in items]
    if not (1 <= len(specs) <= 2 and all(isinstance(s, BearingShellSpec) for s in specs)):
        raise PlainBearingError(f"PlainBearing shells is a mech.BearingShell or a BearingShellSpec, or the pair of them, got "
                                f"{value_text(shells)}", source=source)
    if len(specs) == 2 and specs[0].plain() != specs[1].plain():
        raise PlainBearingError(f"a bearing's two shells differ past their groove, hole and tang: {specs[0]} "
                                f"(wall {specs[0].wall} {specs[0].wall_tol}, crush {specs[0].crush}) and {specs[1]} (wall "
                                f"{specs[1].wall} {specs[1].wall_tol}, crush {specs[1].crush})", source=source)
    grooves = [s.groove.value if s.groove is not None else None for s in specs]
    full = None if len(specs) < 2 or None in grooves else max(grooves)
    return specs[0], full


HOT_REF = 20.0  # C: the temperature crush and the limits are stated at


@dataclass(frozen=True)
class GradeCell:
    """One cell of a bearing's selection: the journal's and the bore's grade (1-based; 0 where that side is not
    graded), the wall grade chosen (0: not graded), and the diametral clearance (least, most) mm it gives."""

    journal: int
    bore: int
    wall: int
    clearance: tuple[float, float]


SHIGLEY_SIDE_FLOW = Source("Shigley's Mechanical Engineering Design, 9th ed., section 12-10", "a pressure-fed journal "
                           "bearing's side flow, Qs = pi ps r c^3 (1 + 1.5 e^2) / (3 mu l'), l' the land from the feed "
                           "to the end", "standard", note="eq. 12-22 for a full circumferential groove: the upper bound "
                           "for a half groove or a single hole, which feed less")


def side_flow(r: float, c: float, land: float, feed: float, mu: float, e: float) -> float:
    """Shigley's side flow (L/min) out of both ends of a journal bearing fed by a groove at its middle
    (`SHIGLEY_SIDE_FLOW`, eq. 12-22): radius `r`, radial clearance `c`, `land` from the feed to either end (mm), feed
    `feed` (bar, gauge), viscosity `mu` (Pa s), eccentricity ratio `e`."""
    q = math.pi * (feed * 1e5) * (r / 1000) * (c / 1000) ** 3 * (1 + 1.5 * e * e) / (3 * mu * land / 1000)
    return q * 60000.0


class PlainBearing:
    """A journal running in a pair of half shells in a housing bore: `shells` (a `BearingShell` or `BearingShellSpec`, or
    the pair; None: a bare bore, the journal running in the housing itself, its `d=`, `width=` and running material
    `lining=` given), `journal` and `housing` (each an ISO 286 class, a `Tolerance`, or `(part, feature)` whose class
    the part declares with `Part.fit`, graded where it says `grades=`) at the shells' d and outside, the peak `load`
    (a force) at `speed` (an angular speed), and the `oil` (a `mech.Oil`, or a name in `mech.OILS`) at `oil_temp` C,
    or a plain `viscosity` (Pa s) instead. The bands: `clearance` (least, most) of d (the diametral oil clearance,
    `CLEARANCE`), `crush` (least, most) of the housing bore (`CRUSH`); `min_film` the least film (a length; Trumpler's
    unless given) and `allowable` the lining's specific load (a stress; its `bearing_pressure` unless given).

    Graded parts (selective assembly): where the journal, the bore or the shells' walls are graded, the bearing
    reads every journal and bore grade, picks for each the wall grade that puts the clearance's middle nearest the
    band's (`cells`), and checks the worst. `hot` (C) reads the crush again hot: the housing (`housing_material`, else
    the declaring part's material) grows past the steel back by its expansion, taking crush (`hot_crush`, the least
    crush hot as a fraction of the bore, 0 unless given: the shell may not go loose).

    `clearance_range` and `crush_range` (mm), `specific_load` (MPa), `film(clearance)` (a `Film`); `checks()` yields
    the checks (in an assembly's `checks()`: `yield from bearing.checks()`)."""

    def __init__(self, shells, *, journal, housing, load, speed, oil=None, oil_temp=None, viscosity=None,
                 clearance=(0.0005, 0.001), crush=(0.0004, 0.0015), min_film=None, allowable=None,
                 name: str | None = None, d=None, width=None, lining=None, hot=None, housing_material=None,
                 hot_crush=0.0):
        source = caller_source()
        self.source = source
        if shells is None:
            if d is None or width is None:
                raise PlainBearingError("a bare bore's PlainBearing(None, ...) takes d= and width= (the journal's "
                                        "nominal and the bore's running width)", source=source)
            self.spec, self.groove = None, None
            self.d = require(d, "length", "PlainBearing d", source).value
            self.width = require(width, "length", "PlainBearing width", source).value
            if not (self.d > 0 and self.width > 0):
                raise PlainBearingError(f"PlainBearing d and width are over 0, got {d}, {width}", source=source)
            self.bore = self.d
            if hot is not None:
                raise PlainBearingError("PlainBearing hot= reads the shells' crush hot: a bare bore has none",
                                        source=source)
        else:
            if d is not None or width is not None:
                raise PlainBearingError("PlainBearing d= and width= are a bare bore's (shells=None): the shells' spec "
                                        "gives them", source=source)
            self.spec, self.groove = _shell_specs(shells, source)
            s = self.spec
            self.d, self.width, self.bore = s.d.value, s.width.value, s.outside.value
        # a groove all the way round splits the bearing into two lands, each carrying half the load (a groove in one
        # shell only leaves the other, loaded, shell's full width)
        self.lands = 1 if self.groove is None else 2
        self.land = self.width if self.groove is None else (self.width - self.groove) / 2
        self.journal_band = deviations(journal, self.d, "PlainBearing journal", shaft=True, source=source)
        self.housing_band = deviations(housing, self.bore, "PlainBearing housing", shaft=False, source=source)
        self.journal, self.journal_text = self.journal_band.dev, self.journal_band.text
        self.housing, self.housing_text = self.housing_band.dev, self.housing_band.text
        self.load = require(load, "force", "PlainBearing load", source).value
        self.rpm = require(speed, "angular speed", "PlainBearing speed", source).value
        if not (self.load > 0 and self.rpm > 0):
            raise PlainBearingError(f"a plain bearing's load and speed are over 0 (a hydrodynamic film needs both), "
                                    f"got {load} at {speed}", source=source)
        if (oil is None) == (viscosity is None):
            raise PlainBearingError("PlainBearing takes oil= (a mech.Oil or a name in mech.OILS, with oil_temp=) or "
                                    "viscosity= (Pa s), one of them", source=source)
        if oil is not None:
            if isinstance(oil, str) and oil in OILS:
                oil = OILS[oil]
            if not isinstance(oil, Oil):
                raise PlainBearingError(f"PlainBearing oil is a mech.Oil or one of {', '.join(OILS)}, got "
                                        f"{value_text(oil)}", source=source)
            if oil_temp is None:
                raise PlainBearingError(f"PlainBearing oil {oil.name!r} needs oil_temp= (C, the film's: about 80 to "
                                        f"120 in an engine)", source=source)
            self.temp = _celsius(oil_temp, "PlainBearing oil_temp")
            self.viscosity = oil.viscosity(self.temp)
            self.oil_text = f"{oil.name} at {num(self.temp, 1)}C, {num(self.viscosity * 1000, 2)}mPa s"
        else:
            if oil_temp is not None:
                raise PlainBearingError("PlainBearing oil_temp= goes with oil=: a viscosity= is the film's already",
                                        source=source)
            if not (isinstance(viscosity, (int, float)) and not isinstance(viscosity, bool)
                    and math.isfinite(viscosity) and 0 < viscosity < 10):
                raise PlainBearingError(f"PlainBearing viscosity is the oil's dynamic viscosity in Pa s, a plain "
                                        f"number like 0.02, got {value_text(viscosity)}", source=source)
            self.viscosity = float(viscosity)
            self.oil_text = f"{num(self.viscosity * 1000, 2)}mPa s"
        self.clearance_band = _band(clearance, "PlainBearing clearance", source)
        self.crush_band = _band(crush, "PlainBearing crush", source)
        if min_film is None:
            self.min_film, self.min_film_text = trumpler(self.d), "Trumpler's 0.00508 + 0.00004 d"
        else:
            self.min_film = require(min_film, "length", "PlainBearing min_film", source).value
            self.min_film_text = "given"
            if not self.min_film > 0:
                raise PlainBearingError(f"PlainBearing min_film is over 0, got {min_film}", source=source)
        self.lining = self._lining(lining, housing, allowable, source)
        if allowable is None:
            found = _lining_allowable(self.lining)
            self.allowable, self.allowable_text = found.number, f"{self.lining}'s bearing_pressure"
        else:
            self.allowable = require(allowable, "stress", "PlainBearing allowable", source).value
            self.allowable_text = "given"
        self.hot = None if hot is None else _celsius(hot, "PlainBearing hot")
        self.hot_crush = _fraction(hot_crush, "PlainBearing hot_crush", source)
        self.housing_material = None
        if self.hot is not None:
            self.housing_material = self._housing_material(housing_material, housing, source)
        elif housing_material is not None:
            raise PlainBearingError("PlainBearing housing_material= goes with hot= (the crush read hot)",
                                    source=source)
        self.name = name or f"bearing {num(self.d, 3)} x {num(self.width, 3)}"

    def _lining(self, lining, housing, allowable, source) -> str | None:
        """The running material: the shells' lining; a bare bore's `lining=`, else its housing part's material where
        that has a `bearing_pressure`; None with `allowable=` given."""
        if self.spec is not None:
            if lining is not None:
                raise PlainBearingError("PlainBearing lining= is a bare bore's: a shell's lining is its spec's",
                                        source=source)
            return self.spec.lining
        if lining is None and isinstance(housing, tuple) and housing and isinstance(housing[0], Part):
            own = housing[0].material
            if isinstance(own, str) and _is_lining(own):
                lining = own
        if lining is None:
            if allowable is None:
                raise PlainBearingError("a bare bore's PlainBearing takes lining= (its running material, a material "
                                        "with a bearing_pressure) or allowable= (a stress)", source=source)
            return None
        if not _is_lining(lining):
            raise PlainBearingError(f"PlainBearing lining is a material with a bearing_pressure "
                                    f"({', '.join(sorted({m for m, _ in given('bearing_pressure')}))}), got "
                                    f"{value_text(lining)}", source=source)
        return lining

    def _housing_material(self, given_material, housing, source) -> tuple[str, float]:
        """`(name, expansion 1/K)` of the housing: `housing_material=`, else the declaring part's material."""
        name = given_material
        if name is None and isinstance(housing, tuple) and housing and isinstance(housing[0], Part):
            name = housing[0].material
        if not isinstance(name, str):
            raise PlainBearingError("PlainBearing hot= reads the housing's expansion: give housing_material= (a "
                                    "material name), or housing=(part, feature) of a part with a material",
                                    source=source)
        alpha = material_value(name, "expansion")
        steel = material_value(STEEL_BACK, "expansion")
        if alpha is None or steel is None:
            raise PlainBearingError(f"PlainBearing hot=: no expansion for {name!r} (or the steel back): give the "
                                    f"material one ([materials.{name}] expansion)", source=source)
        return name, float(alpha.number)

    # --- the selection ----------------------------------------------------------------------------------------

    def _clearance(self, journal: tuple[float, float], bore: tuple[float, float],
                   wall: tuple[float, float] | None) -> tuple[float, float]:
        """The diametral clearance (least, most) mm of a journal and a bore at those deviations, with walls at
        `wall` (None: a bare bore)."""
        if wall is None:
            p = pair(bore, journal)
        else:
            wu, wl = wall
            offset = self.bore - 2 * self.spec.wall.value - self.d  # the lined bore's nominal over the journal's
            p = pair((offset + bore[0] - 2 * wl, offset + bore[1] - 2 * wu), journal)
        return round(-p.max_interference, 6), round(p.max_clearance, 6)

    @property
    def cells(self) -> list[GradeCell]:
        """Each journal grade with each bore grade (one cell when neither is graded; grade for grade where a bare
        bore and its journal are graded alike), the wall grade picked for it (the one whose clearance's middle is
        nearest the band's) and the clearance it gives."""
        js, bs = self.journal_band.graded(), self.housing_band.graded()
        target = sum(self.clearance_band) / 2 * self.d
        if self.spec is None and len(js) == len(bs) > 1:
            combos = [(k, k) for k in range(len(js))]
        else:
            combos = [(j, b) for j in range(len(js)) for b in range(len(bs))]
        walls = [None] if self.spec is None else self.spec.wall_graded()
        out = []
        for j, b in combos:
            got = [(abs(sum(c) / 2 - target), w, c) for w, c in
                   ((w, self._clearance(js[j], bs[b], walls[w])) for w in range(len(walls)))]
            _, w, c = min(got, key=lambda g: (g[0], g[1]))
            out.append(GradeCell(j + 1 if self.journal_band.grades else 0, b + 1 if self.housing_band.grades else 0,
                            w + 1 if self.spec is not None and self.spec.wall_grades else 0, c))
        return out

    @property
    def graded(self) -> bool:
        return bool(self.journal_band.grades or self.housing_band.grades
                    or (self.spec is not None and self.spec.wall_grades))

    @property
    def clearance_range(self) -> tuple[float, float]:
        """The diametral oil clearance (least, most), mm, worst across the selection's cells: the lined bore (the
        housing bore less two walls, each at its limits) on the journal, `fits.pair`'s arithmetic."""
        cells = self.cells
        return min(c.clearance[0] for c in cells), max(c.clearance[1] for c in cells)

    @property
    def crush_range(self) -> tuple[float, float]:
        """The crush height (least, most), mm, at the housing bore's limits: the shell's crush less half the bore's
        circumference grown by its deviation (pi/2 x the deviation)."""
        hu, hl = self.housing
        c = self.spec.crush.value
        return round(c - math.pi / 2 * hu, 6), round(c - math.pi / 2 * hl, 6)

    @property
    def hot_loss(self) -> float:
        """The crush (mm) the housing takes hot: pi/2 x (alpha_housing - alpha_steel) x (hot - 20C) x the bore."""
        steel = float(material_value(STEEL_BACK, "expansion").number)
        return round(math.pi / 2 * (self.housing_material[1] - steel) * (self.hot - HOT_REF) * self.bore, 6)

    @property
    def specific_load(self) -> float:
        """p = F / (d b), MPa, b the lands' width (less a groove all the way round)."""
        return self.load / (self.d * self.land * self.lands)

    def film(self, clearance: float | None = None) -> Film:
        """The film (`film`) at a diametral `clearance` (mm; the middle of `clearance_range` unless given): of one land
        carrying its share of the load."""
        if clearance is None:
            clearance = sum(self.clearance_range) / 2
        if not clearance > 0:
            raise PlainBearingError(f"{self.name}: no film at a diametral clearance of {num(clearance)}mm: the "
                                    f"journal does not clear its shells", source=self.source)
        return film(self.d, self.land, clearance, self.viscosity, self.rpm, self.load / self.lands)

    def _selection_text(self) -> str:
        """The selection's table in words: each cell's grades, the wall picked and its clearance."""
        cells = self.cells
        parts = []
        for c in cells:
            who = []
            if c.journal:
                who.append(f"journal {c.journal}")
            if c.bore:
                who.append(f"bore {c.bore}")
            pick = f" -> wall {c.wall}" if c.wall else ""
            parts.append(f"{' '.join(who) or 'all'}{pick} {num(c.clearance[0], 4)} to {num(c.clearance[1], 4)}")
        return "; selection: " + ", ".join(parts)

    def side_flow(self, pressure, clearance: float | None = None) -> float:
        """#59.4: the oil this bearing passes out of its sides when fed at `pressure` (a stress, `3*bar`: the feed's
        gauge pressure), in L/min: Shigley's pressure-fed side flow (`side_flow`, eq. 12-22) on each land, at a
        diametral `clearance` (mm; the most of `clearance_range` unless given: the most flow, what a pump must
        supply) and the film's eccentricity there at the peak load (`film`). Fed at its middle: a groove all the way
        round splits it into two lands, each `land` from the feed to an end; a half groove or a single hole is taken as
        the full groove of no width (`width / 2` each side), the upper bound, since they feed less."""
        feed = require(pressure, "stress", "PlainBearing.side_flow pressure", caller_source()).value  # MPa
        if not feed > 0:
            raise PlainBearingError(f"{self.name}: a side flow needs a feed pressure over 0, got {pressure}",
                                    source=caller_source())
        c = self.clearance_range[1] if clearance is None else clearance
        e = self.film(c).e
        land = self.land if self.groove is not None else self.width / 2
        return side_flow(self.d / 2, c / 2, land, feed * 10, self.viscosity, e)

    def checks(self):
        """The oil clearance, the crush (and hot crush), the specific load and the least film, one check each (a bare
        bore has no crush)."""
        label, d = self.name, self.d
        lo, hi = self.clearance_range
        band = tuple(round(f * d, 6) for f in self.clearance_band)
        ok = band[0] - 1e-9 <= lo and hi <= band[1] + 1e-9
        if lo < band[0] - 1e-9 and hi > band[1] + 1e-9:
            fix = ("tighter tolerance classes on the journal, the bore or the walls, or grade them (Part.fit(grades=), "
                   "wall_grades=): the spread is wider than the band")
        elif lo < band[0] - 1e-9:
            fix = "a looser journal or bore class, or thinner walls"
        else:
            fix = "a tighter journal or bore class, or thicker walls"
        walls = ("" if self.spec is None else
                 f", walls {num(self.spec.wall.value, 3)} {self.spec.wall_tol}"
                 + (f" in {self.spec.wall_grades} grades" if self.spec.wall_grades else ""))
        what = "a bare bore" if self.spec is None else "housing"
        yield check_of(f"{label}: oil clearance", ok, measured=f"{num(lo, 4)} to {num(hi, 4)}mm",
                       expected=f"{num(band[0], 4)} to {num(band[1], 4)}mm ({num(self.clearance_band[0], 5)} to "
                                f"{num(self.clearance_band[1], 5)} d)",
                       fix=None if ok else fix,
                       note=f"journal ⌀{num(d, 3)} {self.journal_text}, {what} ⌀{num(self.bore, 3)} "
                            f"{self.housing_text}{walls}"
                            + (self._selection_text() if self.graded else "") + f"; {CLEARANCE.title} (typical)")
        if self.spec is not None:
            yield from self._crush_checks()
        p = self.specific_load
        yield check_of(f"{label}: specific load", p <= self.allowable + 1e-9, measured=f"{num(p, 2)}MPa",
                       expected=f"<= {num(self.allowable, 2)}MPa ({self.allowable_text})",
                       fix=None if p <= self.allowable + 1e-9 else "a wider or larger bearing, or a stronger lining",
                       note=f"F {num(self.load, 1)}N / (d {num(d, 3)} x b {num(self.land * self.lands, 3)}mm"
                            + ("" if self.groove is None else
                               f", two {num(self.land, 3)}mm lands either side of a {num(self.groove, 3)}mm groove")
                            + ")")
        if lo <= 0:
            yield check_of(f"{label}: oil film", False, measured="no film: the journal does not clear its shells",
                           expected=f">= {num(self.min_film * 1000, 2)}µm",
                           fix="a looser fit: the oil clearance above")
            return
        films = (self.film(lo), self.film(hi))
        worst = min(films, key=lambda f: f.h_min)
        ok = worst.h_min >= self.min_film - 1e-12
        ld = self.land / d
        valid = "" if ld <= 1 + 1e-9 else f"; L/D {num(ld, 2)} is past the short bearing's 1: it overstates the film"
        yield check_of(f"{label}: oil film", ok, measured=f"{num(worst.h_min * 1000, 2)}µm",
                       expected=f">= {num(self.min_film * 1000, 2)}µm ({self.min_film_text})",
                       fix=None if ok else "a more viscous oil, a cooler film, a wider bearing or less clearance",
                       note=f"at the least clearance {num(lo, 4)}mm: S {num(films[0].s, 4)}, e {num(films[0].e, 3)}, "
                            f"h_min {num(films[0].h_min * 1000, 2)}µm; at the most {num(hi, 4)}mm: S "
                            f"{num(films[1].s, 4)}, e {num(films[1].e, 3)}, h_min {num(films[1].h_min * 1000, 2)}µm; "
                            f"{num(self.load, 1)}N at {num(self.rpm, 1)}rpm"
                            + ("" if self.lands == 1 else f" on two {num(self.land, 3)}mm lands, half each")
                            + f", {self.oil_text}; Sommerfeld's number and the short bearing (Ocvirk, NACA Report 1157){valid}")

    def _crush_checks(self):
        label = self.name
        clo, chi = self.crush_range
        cband = tuple(round(f * self.bore, 6) for f in self.crush_band)
        ok = cband[0] - 1e-9 <= clo and chi <= cband[1] + 1e-9
        yield check_of(f"{label}: crush", ok, measured=f"{num(clo, 4)} to {num(chi, 4)}mm",
                       expected=f"{num(cband[0], 4)} to {num(cband[1], 4)}mm ({num(self.crush_band[0], 5)} to "
                                f"{num(self.crush_band[1], 5)} D)",
                       fix=None if ok else ("a shell with more crush, or a tighter bore class" if clo < cband[0]
                                            else "a shell with less crush, or a tighter bore class"),
                       note=f"the shell's crush {num(self.spec.crush.value, 4)}mm at the bore's nominal "
                            f"⌀{num(self.bore, 3)}, the bore {self.housing_text}: a loose shell spins, too much "
                            f"crush buckles it at the split ({CRUSH.title}, typical)")
        if self.hot is None:
            return
        loss = self.hot_loss
        least = round(clo - loss, 6)
        need = round(self.hot_crush * self.bore, 6)
        ok = least >= need - 1e-9
        name, alpha = self.housing_material
        steel = float(material_value(STEEL_BACK, "expansion").number)
        yield check_of(f"{label}: crush hot", ok, measured=f"{num(least, 4)}mm at {num(self.hot, 1)}C",
                       expected=f">= {num(need, 4)}mm" + (" (the shell stays tight in its bore)" if need == 0 else
                                                          f" ({num(self.hot_crush, 5)} D)"),
                       fix=None if ok else (f"more crush, a housing nearer steel's expansion (a cast iron cap or "
                                            f"insert), or a tighter bore class: the {name} bore takes "
                                            f"{num(loss, 4)}mm hot"),
                       note=f"the least crush cold {num(clo, 4)}mm less pi/2 x ({name} {alpha:.3g} - steel "
                            f"{steel:.3g} /K) x ({num(self.hot, 1)} - {HOT_REF:g}C) x ⌀{num(self.bore, 3)} = "
                            f"{num(loss, 4)}mm (the housing grows past the steel back; the expansions from the "
                            f"materials registry)")


def _fraction(value, what: str, source) -> float:
    if not (isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
            and 0 <= value < 0.01):
        raise PlainBearingError(f"{what} is a fraction of the bore, a plain number from 0 to 0.01 (0.0002 D), got "
                                f"{value_text(value)}", source=source)
    return float(value)


# --- thrust washers and end float --------------------------------------------------------------------------------

@dataclass(frozen=True, init=False)
class ThrustSpec:
    """A half-ring thrust washer as a value: `inner` and `outer` diameters, `thickness` with its `thickness_tol`
    (upper, lower) deviations, its `lining` (on its running face, +z)."""

    kind: ClassVar[str] = "thrust_washer"

    inner: Quantity
    outer: Quantity
    thickness: Quantity
    thickness_tol: Tolerance
    lining: str

    def __init__(self, inner, outer, thickness, *, thickness_tol=Tolerance(0 * mm, -0.05 * mm), lining="alsn20"):
        source = caller_source()
        inner = require(inner, "length", "ThrustSpec inner", source)
        outer = require(outer, "length", "ThrustSpec outer", source)
        thickness = require(thickness, "length", "ThrustSpec thickness", source)
        if not 0 < inner.value < outer.value:
            raise PlainBearingError(f"a thrust washer's inner diameter ({inner}) is under its outer ({outer})",
                                    source=source)
        if not 0 < thickness.value < (outer.value - inner.value) / 2:
            raise PlainBearingError(f"a thrust washer's thickness ({thickness}) is over 0 and under its ring's width "
                                    f"({num((outer.value - inner.value) / 2, 3)}mm)", source=source)
        tol = _tolerance(thickness_tol, "ThrustSpec thickness_tol", source)
        if not tol.lower > -thickness.value:
            raise PlainBearingError(f"ThrustSpec thickness_tol {signed(tol.lower)}mm takes the whole {thickness}",
                                    source=source)
        if not _is_lining(lining):
            raise PlainBearingError(f"a thrust washer's lining is a material with a bearing_pressure, got "
                                    f"{value_text(lining)}", source=source)
        for k, v in (("inner", inner), ("outer", outer), ("thickness", thickness),
                     ("thickness_tol", Tolerance(tol.upper, tol.lower)), ("lining", lining)):
            object.__setattr__(self, k, v)

    @property
    def name(self) -> str:
        return (f"thrust washer {num(self.inner.value, 3)}/{num(self.outer.value, 3)} x "
                f"{num(self.thickness.value, 3)}, {self.lining} lining")

    def __str__(self) -> str:
        return self.name


_WASHER = ThrustSpec(52 * mm, 72 * mm, 2.5 * mm)


class ThrustWasher(Part):
    """A half-ring thrust washer (`mech.ThrustWasher(spec)`, a `ThrustSpec`): half a flat ring on +y round the
    part's z axis, from z = 0 to `thickness`, its running face +z. Bought (steel-backed). Ports `bottom` (n -z, its
    back, on the housing's web) and `face` (n +z, the shaft's thrust face runs on it)."""

    process = "none"
    material = STEEL_BACK
    spec: ThrustSpec = _WASHER

    def __init__(self, spec=None, **params):
        if spec is not None:
            params["spec"] = spec
        super().__init__(**params)

    @property
    def designation(self) -> str:
        return f"{self.spec.name}, steel-backed"

    def build(self):
        s = self.spec
        ri, ro, t = s.inner.value / 2, s.outer.value / 2, s.thickness.value
        self.section = plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-y")
        mid = (ri + ro) / 2
        self.ring = Revolve(Sketch.rect((ro - ri) * mm, t * mm).on(plane, offset=(mid * mm, t / 2 * mm)), 180 * deg,
                            offset=-mid * mm)
        self.port("bottom", self.ring.side["-v"])
        self.port("face", self.ring.side["+v"])


def _stack_item(item, what: str, source) -> tuple[float, float, float, str]:
    """`(nominal, upper, lower, text)` mm of a stack item: a ThrustWasher, a ThrustSpec, or `(length, tol)` with tol
    an ISO 286 class (of a width, read at the nominal), a `Tolerance`, or a `+-` length."""
    if isinstance(item, ThrustWasher):
        item = item.spec
    if isinstance(item, ThrustSpec):
        t = item.thickness.value
        up, lo = item.thickness_tol.upper, item.thickness_tol.lower
        return t, up, lo, f"washer {num(t, 3)} {signed(up)}/{signed(lo)}"
    if isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], Quantity):
        nominal = require(item[0], "length", what, source).value
        tol = item[1]
        if isinstance(tol, Quantity):
            pm = abs(require(tol, "length", what, source).value)
            return nominal, pm, -pm, f"{num(nominal, 3)} ±{num(pm)}"
        if isinstance(tol, str):
            got = deviations(tol, nominal, what, shaft=is_shaft(tol), source=source)
            return nominal, got.upper, got.lower, f"{num(nominal, 3)} {got.text}"
        if isinstance(tol, Tolerance):
            return nominal, tol.upper, tol.lower, f"{num(nominal, 3)} {tol}"
    raise PlainBearingError(f"{what} is a mech.ThrustWasher, a ThrustSpec, or (length, tolerance) with the tolerance "
                            f"an ISO 286 class, a Tolerance (Tolerance(0.03*mm, 0*mm)) or a ± length, got "
                            f"{value_text(item)}", source=source)


class EndFloat:
    """A shaft's end float: the `space` between its two thrust faces (`(length, tolerance)`, as a stack item takes
    it) over the `stack` that sits between them (the housing's web and the thrust washers: `ThrustWasher`s,
    `ThrustSpec`s or `(length, tolerance)`s), worst case, against `band` (least, most) lengths (about 0.05 to 0.25mm
    for a car's crank, from memory of the makers' manuals; a parameter). `range` (least, most) mm; `checks()` one
    check."""

    def __init__(self, space, stack, *, band=(0.05 * mm, 0.25 * mm), name: str | None = None):
        source = caller_source()
        self.source = source
        self.space = _stack_item(space, "EndFloat space", source)
        if not (isinstance(stack, (list, tuple)) and stack):
            raise PlainBearingError(f"EndFloat stack is a list of what sits between the thrust faces (the web, the "
                                    f"washers), got {value_text(stack)}", source=source)
        self.stack = [_stack_item(s, "EndFloat stack item", source) for s in stack]
        self.band = _length_band(band, "EndFloat band", source)
        self.name = name or "end float"

    @property
    def range(self) -> tuple[float, float]:
        """(least, most) mm: the space at its least less the stack at its most, and the reverse."""
        n, su, sl, _ = self.space
        most = sum(i[0] + i[1] for i in self.stack)
        least = sum(i[0] + i[2] for i in self.stack)
        return round(n + sl - most, 6), round(n + su - least, 6)

    def checks(self):
        lo, hi = self.range
        blo, bhi = self.band
        ok = blo - 1e-9 <= lo and hi <= bhi + 1e-9
        fix = ("thinner washers or a longer space between the thrust faces" if lo < blo - 1e-9
               else "thicker washers (an oversize set) or tighter tolerances")
        yield check_of(f"{self.name}", ok, measured=f"{num(lo, 4)} to {num(hi, 4)}mm",
                       expected=f"{num(blo, 4)} to {num(bhi, 4)}mm", fix=None if ok else fix,
                       note=f"space {self.space[3]} over {' + '.join(i[3] for i in self.stack)}, worst case")
