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

from aicad.core.datums import Datum
from aicad.core.features import Box, Extrude, Revolve
from aicad.core.iso286 import ToleranceError, limits, num, signed
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.sources import Source
from aicad.core.units import Quantity, deg, mm, require, value_text
from aicad.errors import AicadError, caller_source
from aicad.kits.mech.fits import declared_fit, pair
from aicad.kits.mech.mech_materials import LINING_NAMES
from aicad.kits.mech.spec import check_of
from aicad.materials import given
from aicad.materials import value as material_value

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

def _pair_mm(value, what: str, source) -> tuple[float, float]:
    """`(upper, lower)` mm of a pair of length Quantities, refused unless upper >= lower."""
    up, lo = (require(v, "length", what, source).value for v in value)
    if up < lo:
        raise PlainBearingError(f"{what} is (upper, lower), the upper deviation first: got ({signed(up)}, "
                                f"{signed(lo)})mm", source=source)
    return up, lo


def deviations(value, nominal: float, what: str, *, shaft: bool, source=None) -> tuple[tuple[float, float], str]:
    """`((upper, lower) mm, its text)` of a diameter of `nominal` mm given as an ISO 286 class (`"g5"`, `"H6"`),
    explicit deviations `(upper, lower)` (length Quantities), or `(part, feature)` whose class the part declares
    (`self.fit(self.main, "g5")`, read by `fits.declared_fit`)."""
    source = source or caller_source()
    if isinstance(value, tuple) and len(value) == 2 and isinstance(value[0], Part):
        part, feature = value
        cls = declared_fit(part, feature, shaft=shaft)
        if cls is None:
            case = "a shaft's (lower case)" if shaft else "a hole's (upper case)"
            raise PlainBearingError(f"{what}: {part.path} declares no {case} class on {feature.path if hasattr(feature, 'path') else feature}"
                                    f": declare it in its build() (self.fit(..., \"{'g5' if shaft else 'H6'}\")), or "
                                    f"give the class or the deviations here", source=source)
        value = cls
    if isinstance(value, str):
        if value[:1].islower() != shaft:
            raise PlainBearingError(f"{what} is {'a shaft' if shaft else 'a hole'}'s class "
                                    f"({'lower' if shaft else 'upper'} case, like {'g5' if shaft else 'H6'}), got "
                                    f"{value_text(value)}", source=source)
        try:
            up, lo = limits(value, nominal)
        except ToleranceError as err:
            raise PlainBearingError(f"{what}: {err.message}", source=source) from None
        return (up, lo), f"{value} ({signed(up)}/{signed(lo)})"
    if isinstance(value, tuple) and len(value) == 2 and all(isinstance(v, Quantity) for v in value):
        up, lo = _pair_mm(value, what, source)
        return (up, lo), f"{signed(up)}/{signed(lo)}"
    raise PlainBearingError(f"{what} is an ISO 286 class (\"{'g5' if shaft else 'H6'}\"), deviations (upper, lower) "
                            f"like (-0.01*mm, -0.02*mm), or (part, feature) with a declared fit, got "
                            f"{value_text(value)}", source=source)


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
    (the shell's bore as modelled), its `width`, its `wall` with its `wall_tol` (upper, lower) deviations (made under
    nominal: the oil clearance comes from them, `WALL`), its `crush` (ISO 6524's crush height, the peripheral length's
    excess over half the housing bore's circumference at the bore's nominal), its `lining` (a material with a
    `bearing_pressure`), and its optional oil `groove` (a circumferential groove `groove` wide in the bore, mid
    width), `oil_hole` (a radial hole that across at the crown, +y) and locating `tang` (a lug out of its back at the
    +x parting line, at z = 0). `outside` is the housing bore's nominal, d + 2 wall."""

    kind: ClassVar[str] = "bearing_shell"  # a Part param type, as catalog items are (`core.part` reads `kind`)

    d: Quantity
    width: Quantity
    wall: Quantity
    wall_tol: tuple
    crush: Quantity
    lining: str
    groove: Quantity | None
    oil_hole: Quantity | None
    tang: bool

    def __init__(self, d, width, wall, *, wall_tol=(-0.010 * mm, -0.015 * mm), crush=0.04 * mm, lining="alsn20",
                 groove=None, oil_hole=None, tang=False):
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
        if not (isinstance(wall_tol, tuple) and len(wall_tol) == 2):
            raise PlainBearingError(f"BearingShellSpec wall_tol is (upper, lower) deviations like (-0.010*mm, -0.015*mm), "
                                    f"got {value_text(wall_tol)}", source=source)
        up, lo = _pair_mm(wall_tol, "BearingShellSpec wall_tol", source)
        if not lo > -wall.value / 2:
            raise PlainBearingError(f"BearingShellSpec wall_tol {signed(lo)}mm takes over half of the {wall} wall",
                                    source=source)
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
        if oil_hole is not None:
            oil_hole = require(oil_hole, "length", "BearingShellSpec oil_hole", source)
            if not 0 < oil_hole.value < width.value * 0.8:
                raise PlainBearingError(f"a shell's oil hole ({oil_hole}) is under 0.8 of its width ({width})",
                                        source=source)
        if not isinstance(tang, bool):
            raise PlainBearingError(f"BearingShellSpec tang is True or False, got {value_text(tang)}", source=source)
        for k, v in (("d", d), ("width", width), ("wall", wall), ("wall_tol", (up * mm, lo * mm)), ("crush", crush),
                     ("lining", lining), ("groove", groove), ("oil_hole", oil_hole), ("tang", tang)):
            object.__setattr__(self, k, v)

    @property
    def outside(self) -> Quantity:
        """The housing bore's nominal: d + 2 wall."""
        return self.d + 2 * self.wall

    def plain(self) -> "BearingShellSpec":
        """This shell with no groove, oil hole or tang: an engine's lower (loaded) main shell."""
        return replace(self, groove=None, oil_hole=None, tang=False)

    @property
    def name(self) -> str:
        extras = [w for w, on in (("grooved", self.groove), ("oil hole", self.oil_hole), ("tang", self.tang)) if on]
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
            self.crown = crown = Datum.frame(at=(0 * mm, (r + t) * mm, b / 2 * mm), normal="+y")
            self.oil_hole = Extrude(Sketch.circle(s.oil_hole / 2).on(crown), (t + 0.5) * mm, cut=True)
        if s.tang:
            h, length, w = min(0.6 * t, 1.5), max(2.0, 0.08 * s.d.value), max(1.5, 0.2 * b)
            # pressed out of the wall: from its middle out past the back by h
            self.tang = Box((h + t / 2) * mm, length * mm, w * mm).at((r + t / 2 + (h + t / 2) / 2) * mm,
                                                                      length / 2 * mm, 0 * mm)
        self.port("bore", self.shell.side["-u"])
        self.port("back", self.shell.side["+u"])
        self.port("bottom", self.shell.side["-v"])
        self.port("top", self.shell.side["+v"])
        self.port("split_a", self.shell.start)
        self.port("split_b", self.shell.end)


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
                                f"(wall {specs[0].wall}, {signed(specs[0].wall_tol[0].value)}/"
                                f"{signed(specs[0].wall_tol[1].value)}, crush {specs[0].crush}) and {specs[1]} (wall "
                                f"{specs[1].wall}, {signed(specs[1].wall_tol[0].value)}/"
                                f"{signed(specs[1].wall_tol[1].value)}, crush {specs[1].crush})", source=source)
    grooves = [s.groove.value if s.groove is not None else None for s in specs]
    full = None if len(specs) < 2 or None in grooves else max(grooves)
    return specs[0], full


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
    the pair), `journal` and `housing` (each an ISO 286 class, `(upper, lower)` length deviations, or `(part,
    feature)` whose class the part declares with `Part.fit`) at the shells' d and outside, the peak `load` (a force)
    at `speed` (an angular speed), and the `oil` (a `mech.Oil`, or a name in `mech.OILS`) at `oil_temp` C, or a
    plain `viscosity` (Pa s) instead. The bands: `clearance` (least, most) of d (the diametral oil clearance,
    `CLEARANCE`), `crush` (least, most) of the housing bore (`CRUSH`); `min_film` the least film (a length; Trumpler's
    unless given) and `allowable` the lining's specific load (a stress; its `bearing_pressure` unless given).

    `clearance_range` and `crush_range` (mm), `specific_load` (MPa), `film(clearance)` (a `Film`); `checks()` yields
    the four checks (in an assembly's `checks()`: `yield from bearing.checks()`)."""

    def __init__(self, shells, *, journal, housing, load, speed, oil=None, oil_temp=None, viscosity=None,
                 clearance=(0.0005, 0.001), crush=(0.0004, 0.0015), min_film=None, allowable=None,
                 name: str | None = None):
        source = caller_source()
        self.source = source
        self.spec, self.groove = _shell_specs(shells, source)
        s = self.spec
        self.d, self.width, self.bore = s.d.value, s.width.value, s.outside.value
        # a groove all the way round splits the bearing into two lands, each carrying half the load (a groove in one
        # shell only leaves the other, loaded, shell's full width)
        self.lands = 1 if self.groove is None else 2
        self.land = self.width if self.groove is None else (self.width - self.groove) / 2
        self.journal, self.journal_text = deviations(journal, self.d, "PlainBearing journal", shaft=True,
                                                     source=source)
        self.housing, self.housing_text = deviations(housing, self.bore, "PlainBearing housing", shaft=False,
                                                     source=source)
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
        if allowable is None:
            found = _lining_allowable(s.lining)
            self.allowable, self.allowable_text = found.number, f"{s.lining}'s bearing_pressure"
        else:
            self.allowable = require(allowable, "stress", "PlainBearing allowable", source).value
            self.allowable_text = "given"
        self.name = name or f"bearing {num(self.d, 3)} x {num(self.width, 3)}"

    @property
    def clearance_range(self) -> tuple[float, float]:
        """The diametral oil clearance (least, most), mm: the lined bore (the housing bore less two walls, each at
        its limits) on the journal, `fits.pair`'s arithmetic."""
        (wu, wl) = (v.value for v in self.spec.wall_tol)
        hu, hl = self.housing
        offset = self.bore - 2 * self.spec.wall.value - self.d  # the lined bore's nominal over the journal's
        lined = (offset + hu - 2 * wl, offset + hl - 2 * wu)
        p = pair(lined, self.journal)
        return round(-p.max_interference, 6), round(p.max_clearance, 6)

    @property
    def crush_range(self) -> tuple[float, float]:
        """The crush height (least, most), mm, at the housing bore's limits: the shell's crush less half the bore's
        circumference grown by its deviation (pi/2 x the deviation)."""
        hu, hl = self.housing
        c = self.spec.crush.value
        return round(c - math.pi / 2 * hu, 6), round(c - math.pi / 2 * hl, 6)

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
        """The oil clearance, the crush, the specific load and the least film, one check each."""
        label, d = self.name, self.d
        lo, hi = self.clearance_range
        band = tuple(round(f * d, 6) for f in self.clearance_band)
        ok = band[0] - 1e-9 <= lo and hi <= band[1] + 1e-9
        if lo < band[0] - 1e-9 and hi > band[1] + 1e-9:
            fix = "tighter tolerance classes on the journal, the bore or the walls: the spread is wider than the band"
        elif lo < band[0] - 1e-9:
            fix = "a looser journal or bore class, or thinner walls"
        else:
            fix = "a tighter journal or bore class, or thicker walls"
        yield check_of(f"{label}: oil clearance", ok, measured=f"{num(lo, 4)} to {num(hi, 4)}mm",
                       expected=f"{num(band[0], 4)} to {num(band[1], 4)}mm ({num(self.clearance_band[0], 5)} to "
                                f"{num(self.clearance_band[1], 5)} d)",
                       fix=None if ok else fix,
                       note=f"journal ⌀{num(d, 3)} {self.journal_text}, housing ⌀{num(self.bore, 3)} "
                            f"{self.housing_text}, walls {num(self.spec.wall.value, 3)} "
                            f"{signed(self.spec.wall_tol[0].value)}/{signed(self.spec.wall_tol[1].value)}; "
                            f"{CLEARANCE.title} (typical)")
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


# --- thrust washers and end float --------------------------------------------------------------------------------

@dataclass(frozen=True, init=False)
class ThrustSpec:
    """A half-ring thrust washer as a value: `inner` and `outer` diameters, `thickness` with its `thickness_tol`
    (upper, lower) deviations, its `lining` (on its running face, +z)."""

    kind: ClassVar[str] = "thrust_washer"

    inner: Quantity
    outer: Quantity
    thickness: Quantity
    thickness_tol: tuple
    lining: str

    def __init__(self, inner, outer, thickness, *, thickness_tol=(0 * mm, -0.05 * mm), lining="alsn20"):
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
        if not (isinstance(thickness_tol, tuple) and len(thickness_tol) == 2):
            raise PlainBearingError(f"ThrustSpec thickness_tol is (upper, lower) deviations like (0*mm, -0.05*mm), "
                                    f"got {value_text(thickness_tol)}", source=source)
        up, lo = _pair_mm(thickness_tol, "ThrustSpec thickness_tol", source)
        if not lo > -thickness.value:
            raise PlainBearingError(f"ThrustSpec thickness_tol {signed(lo)}mm takes the whole {thickness}",
                                    source=source)
        if not _is_lining(lining):
            raise PlainBearingError(f"a thrust washer's lining is a material with a bearing_pressure, got "
                                    f"{value_text(lining)}", source=source)
        for k, v in (("inner", inner), ("outer", outer), ("thickness", thickness),
                     ("thickness_tol", (up * mm, lo * mm)), ("lining", lining)):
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
    an ISO 286 class (of a width, read at the nominal), `(upper, lower)` deviations, or a `+-` length."""
    if isinstance(item, ThrustWasher):
        item = item.spec
    if isinstance(item, ThrustSpec):
        t = item.thickness.value
        up, lo = (v.value for v in item.thickness_tol)
        return t, up, lo, f"washer {num(t, 3)} {signed(up)}/{signed(lo)}"
    if isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], Quantity):
        nominal = require(item[0], "length", what, source).value
        tol = item[1]
        if isinstance(tol, Quantity):
            pm = abs(require(tol, "length", what, source).value)
            return nominal, pm, -pm, f"{num(nominal, 3)} ±{num(pm)}"
        if isinstance(tol, str):
            shaft = tol[:1].islower()
            (up, lo), text = deviations(tol, nominal, what, shaft=shaft, source=source)
            return nominal, up, lo, f"{num(nominal, 3)} {text}"
        if isinstance(tol, tuple) and len(tol) == 2:
            up, lo = _pair_mm(tol, what, source)
            return nominal, up, lo, f"{num(nominal, 3)} {signed(up)}/{signed(lo)}"
    raise PlainBearingError(f"{what} is a mech.ThrustWasher, a ThrustSpec, or (length, tolerance) with the tolerance "
                            f"an ISO 286 class, (upper, lower) deviations or a ± length, got {value_text(item)}",
                            source=source)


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
