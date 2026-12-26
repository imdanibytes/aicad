"""`GearSpec` (G1 spec §2.1): one gear as a value, no geometry. Pure Python.

The formulas are KHK's ("Calculation of gear dimensions", khkgears.net),
gathered in docs/sources/research_notes/Gears in CAD systems/
engineering_and_printing.md. Notation: z teeth, m module (mm), a pressure
angle, x profile shift (in modules), b backlash (mm, the tooth thinning at
the reference circle), h_a and h_f the addendum and dedendum (in modules)."""
import copy
import dataclasses
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.checks import check_of, declares
from aicad.core.units import Quantity, deg, is_number, mm, require, value_text
from aicad.errors import AicadError, caller_source
from aicad.process import process_of, processes
from aicad.profile import active_profile, gear_backlash_for

# A shift this far (in modules) below the undercut limit is a slight undercut, accepted: 16 teeth unshifted at 20deg,
# as KHK's own internal-pair example uses (Gear Solutions: "16 teeth or less can be usable").
UNDERCUT_SLACK = 0.07
ROOT_FILLET = 0.38  # of the module, the default root fillet (FreeCAD; Sovol 0.3 to 0.5m)
MIN_TEETH = 6
PRESSURE_ANGLES = (14.5, 30.0)  # deg, the range accepted (20deg is the standard)
INV_MAX = math.tan(math.radians(80)) - math.radians(80)  # inv(80deg), the largest involute value inv_inverse takes
HELIX_MAX = 45.0  # deg, the largest helix angle accepted
FDM_HELIX = 30.0  # deg: a steeper helical gear's teeth overhang on FDM (a warning)
FDM_HERRINGBONE = 45.0  # deg: a herringbone's halves each print from the middle out
HANDS = ("right", "left")
TOP_LAND_FIX = "fewer, larger teeth (a larger module), or less shift; the top land is the tip's width after the backlash"


class GearError(AicadError):
    """A GearSpec, Mesh or Planetary refused at its line, with the fix (`bad-gear`)."""

    code = "bad-gear"


def same(a: Quantity, b: Quantity) -> bool:
    """Whether two gears' modules or angles are one value: equal but for float roundoff (a module worked back from a
    pitch diameter)."""
    return math.isclose(a.value, b.value, rel_tol=1e-9)


def inv(a: float) -> float:
    """The involute function, tan a - a (radians)."""
    return math.tan(a) - a


def inv_inverse(v: float) -> float:
    """The angle a in [0deg, 80deg] with inv(a) = v, 0 <= v <= inv(80deg), by Newton's method. It starts at the
    lesser of (3v)^(1/3) and atan(v + pi/2), both at or above the root and the second below pi/2, so on the convex,
    rising tan a - a it closes in from above."""
    if not (isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= INV_MAX):
        raise GearError(f"inv_inverse takes an involute value from 0 to inv(80deg) = {INV_MAX:.4f}, got "
                        f"{value_text(v)}", source=caller_source())
    if v == 0:
        return 0.0
    a = min((3 * v) ** (1 / 3), math.atan(v + math.pi / 2))
    for _ in range(60):
        step = (math.tan(a) - a - v) / math.tan(a) ** 2
        a -= step
        if abs(step) < 1e-15:
            break
    return a


def printed(what: str, gears: tuple[str, ...], part=None, parts=None, process=None) -> tuple[bool, ...]:
    """Whether each of `gears` (their names, in order) is an extruded print (`aicad.process.Process.extruded`: FDM's
    top land at least the nozzle, its module 1mm or more, its helix and lead notes), read from the process each is
    made by: `part=` (one gear: its `Part`) or `parts=` (a `Part` per gear, in `gears`' order; a pattern of
    them, `at_each`'s planets, as its prototype), each part's own process
    (`process_of`: its own, an owner's or the project's), or `process=`, a kind for every gear or one per gear. A spec
    is a value, not a part: `what` (`"Mesh.checks"`) refuses a call naming neither (`bad-gear`), never assuming the
    project's process."""
    from aicad.core.part import Part, PartPattern

    source = _user_source()
    one = len(gears) == 1
    given = [k for k, v in (("part", part), ("parts", parts), ("process", process)) if v is not None]
    if len(given) != 1:
        how = ("part= (the gear's Part) or process= (a kind, \"fdm\")" if one else
               f"parts= (a Part per gear: {', '.join(gears)}) or process= (a kind, \"fdm\", or one per gear)")
        raise GearError(f"{what} reads the process the gear{'' if one else 's'} {'is' if one else 'are'} made by: "
                        f"give {how}" + (f", not both {' and '.join(given)}" if given else ""), source=source)
    profile = active_profile()
    every = processes()
    if process is not None:
        kinds = (process,) * len(gears) if isinstance(process, str) else \
            tuple(process) if isinstance(process, (tuple, list)) else None
        if kinds is None or len(kinds) != len(gears) or not all(isinstance(k, str) and k in every for k in kinds):
            raise GearError(f"{what} process= is a process kind ({', '.join(every)})"
                            + ("" if one else f", or one per gear ({', '.join(gears)})")
                            + f", got {value_text(process)}", source=source)
        return tuple(every[k].extruded for k in kinds)
    owners = (part,) if part is not None else tuple(parts) if isinstance(parts, (tuple, list)) else None
    if owners is not None:  # a patterned gear (`at_each`: the planets) is its prototype's process
        owners = tuple(o.prototype if isinstance(o, PartPattern) else o for o in owners)
    if owners is None or len(owners) != len(gears) or not all(isinstance(o, Part) for o in owners):
        raise GearError(f"{what} {'part=' if one else 'parts='} is "
                        + ("the gear's Part" if one else f"a Part per gear ({', '.join(gears)})")
                        + f", got {value_text(part if one else parts)}", source=source)
    return tuple(every[process_of(o, profile).value].extruded for o in owners)


# Frames that remake a spec on the user's behalf (`dataclasses.replace`, `copy.replace`): a refusal names the line
# that called them.
_REMAKERS = frozenset({dataclasses.__file__, copy.__file__})


def _user_source() -> str | None:
    """`caller_source()`, skipping `dataclasses.replace` and `copy.replace` as well as aicad's own frames."""
    return caller_source(skip=_REMAKERS)


def _top_land_mm(teeth: int, m: float, a: float, x: float, b: float, internal: bool, addendum: float) -> float:
    """The top land in mm of a gear of `teeth` at module `m` mm, pressure angle `a` (radians), shift `x`, backlash
    `b` mm and `addendum`: 2 r_a times the tooth's half-angle at its tip (at the base circle when the tip is inside
    it). 0 or less is a pointed tooth. `GearSpec.top_land` reads it; the constructor and its messages call it on
    specs not yet made."""
    r = teeth * m / 2
    rb = r * math.cos(a)
    if internal:
        ra = r - (addendum - x) * m
        space = math.pi * m / 2 + 2 * x * m * math.tan(a) + b
        at = max(ra, rb)
        half = math.pi / teeth - (space / (2 * r) + inv(a) - inv(math.acos(min(1.0, rb / at))))
    else:
        ra = r + (addendum + x) * m
        thick = math.pi * m / 2 + 2 * x * m * math.tan(a) - b
        at = max(ra, rb)
        half = thick / (2 * r) + inv(a) - inv(math.acos(min(1.0, rb / at)))
    return 2 * ra * half


def _transverse(m: float, a: float, beta: float, x: float, ha: float, hf: float
                ) -> tuple[float, float, float, float, float]:
    """(m_t, alpha_t, x_t, h_a,t, h_f,t) of a gear of normal module `m` mm, normal pressure angle `a` and helix angle
    `beta` (radians), shift `x` and tooth depths in normal modules (KHK's helical normal system): the transverse
    module and pressure angle, and the shift and depths in transverse modules (x_t·m_t = x·m_n). At helix 0 the
    values given, untouched (no trigonometry: G1's numbers bit for bit)."""
    if not beta:
        return m, a, x, ha, hf
    c = math.cos(beta)
    return m / c, math.atan(math.tan(a) / c), x * c, ha * c, hf * c


@dataclass(frozen=True, init=False)
class GearSpec:
    """One involute spur gear: teeth, module, pressure angle, profile shift,
    backlash, internal or not, and the tooth-depth coefficients. KHK's
    dimensions (spec §2.1); every geometry, placement and check reads it.

    `shift="auto"` applies the least shift that avoids undercut on an
    external gear (x = h_a - z sin^2(a) / 2, at least 0) and none on an
    internal one. `backlash=None` uses the project's `[fits] gear_backlash`,
    read when used (`backlash`), so the same spec follows the project.
    `root_fillet=None` is 0.38 x module, cut to fit by the profile.

    `helix_angle` (0 to 45deg) makes a helical gear, `module` then the
    **normal** module (BOSL2's, FreeCAD's and hobbing's): its pitch diameter
    is z·m_n/cosβ and every dimension is the transverse one
    (`transverse_module`, `transverse_pressure_angle`); `hand` `"right"` or
    `"left"`; `herringbone=True` two halves of opposite hand (`SpurGear`).
    A helical gear's backlash thins its tooth in the transverse plane, so
    the flanks part by cos a_t cos b_b of it, not a spur gear's cos a: a
    little less clearance from the same `[fits] gear_backlash` (6% less at
    20deg, 13% at 30deg; `Mesh.flank_gap`)."""

    kind: ClassVar[str] = "gear"  # a Part param type, as catalog items are (`core.part` reads `kind`)

    teeth: int
    module: Quantity
    pressure_angle: Quantity
    shift: float
    given_backlash: Quantity | None
    internal: bool
    addendum: float
    dedendum: float
    root_fillet: Quantity | None
    helix_angle: Quantity
    hand: str
    herringbone: bool

    def __init__(self, teeth, module, pressure_angle=20 * deg, shift="auto", backlash=None, internal=False,
                 addendum=1.0, dedendum=1.25, root_fillet=None, helix_angle=0 * deg, hand="right", herringbone=False,
                 *, given_backlash=None):
        # `given_backlash` is the field's name, which `dataclasses.replace` and `copy.replace` pass: so they remake
        # the spec through every refusal below. `backlash`, when given, wins (`replace(spec, backlash=0.2*mm)`).
        source = _user_source()
        if backlash is None:
            backlash = given_backlash
        if isinstance(teeth, bool) or not isinstance(teeth, int):
            raise GearError(f"teeth must be a whole number like 12, got {value_text(teeth)}", source=source)
        if teeth < MIN_TEETH:
            raise GearError(f"a gear has at least {MIN_TEETH} teeth, got {teeth}: give teeth={MIN_TEETH} or more",
                            source=source)
        require(module, "length", "GearSpec module", source)
        if module.value <= 0:
            raise GearError(f"module must be more than 0mm, got {module}: give a module like 1.5*mm", source=source)
        require(pressure_angle, "angle", "GearSpec pressure_angle", source)
        low, high = PRESSURE_ANGLES
        if not low <= pressure_angle.value <= high:
            raise GearError(f"pressure_angle must be {low:g}deg to {high:g}deg, got {pressure_angle}: "
                            f"20deg is the standard", source=source)
        if backlash is not None:
            require(backlash, "length", "GearSpec backlash", source)
            if backlash.value < 0:
                raise GearError(f"backlash must be 0mm or more, got {backlash}: leave it out for the project's "
                                f"[fits] gear_backlash", source=source)
        if not is_number(addendum) or addendum <= 0:
            raise GearError(f"addendum must be a number of modules more than 0, got {value_text(addendum)}: "
                            f"1.0 is the standard", source=source)
        if not is_number(dedendum) or dedendum <= addendum:
            raise GearError(f"dedendum must be a number of modules more than the addendum ({addendum:g}), so the "
                            f"mating tip clears the root, got {value_text(dedendum)}: 1.25 is the standard",
                            source=source)
        if root_fillet is not None:
            require(root_fillet, "length", "GearSpec root_fillet", source)
            if root_fillet.value < 0:
                raise GearError(f"root_fillet must be 0mm or more, got {root_fillet}: leave it out for "
                                f"{ROOT_FILLET:g} x module", source=source)
        require(helix_angle, "angle", "GearSpec helix_angle", source)
        if not 0 <= helix_angle.value <= HELIX_MAX:
            raise GearError(f"helix_angle must be 0deg to {HELIX_MAX:g}deg, got {helix_angle}: 15 to 30deg suits a "
                            f"printed helical gear", source=source)
        if hand not in HANDS:
            raise GearError(f'hand is "right" or "left", got {value_text(hand)}', source=source)
        if not isinstance(herringbone, bool):
            raise GearError(f"herringbone must be True or False, got {value_text(herringbone)}", source=source)
        if herringbone and helix_angle.value == 0:
            raise GearError("a herringbone needs a helix angle: give helix_angle=30*deg (up to 45deg prints)",
                            source=source)
        if internal and helix_angle.value:
            raise GearError("a helical ring is not supported yet: give helix_angle=0deg (G2a has helical external "
                            "gears and racks)", source=source)
        if shift == "auto":
            x = 0.0 if internal else self._min_shift(teeth, float(addendum), pressure_angle, helix_angle)
        elif is_number(shift):
            x = float(shift)
        else:
            raise GearError(f'shift must be "auto" or a number of modules like 0.3, got {value_text(shift)}',
                            source=source)
        for name, value in (("teeth", teeth), ("module", module), ("pressure_angle", pressure_angle), ("shift", x),
                            ("given_backlash", backlash), ("internal", bool(internal)),
                            ("addendum", float(addendum)), ("dedendum", float(dedendum)),
                            ("root_fillet", root_fillet), ("helix_angle", helix_angle), ("hand", hand),
                            ("herringbone", herringbone)):
            object.__setattr__(self, name, value)
        _, rb, ra, rf = self.radii()
        if not internal and rf <= 0:
            raise GearError(f"{self.label}'s root circle is at or below its centre (dedendum {self.dedendum:g}, "
                            f"shift {self.shift:g}): a smaller dedendum (1.25 is the standard), or more teeth",
                            source=source)
        if internal and ra < rb - 1e-9:
            raise GearError(self._ring_tip_message(), source=source)
        if self.undercut:
            raise GearError(self._undercut_message(), source=source)
        # Pointed on its geometry alone: the backlash given, else none. The project's backlash, read when used,
        # is the `top land` check's (a module-level spec is made before any project is in force).
        land = self._top_land(backlash.value if backlash is not None else 0.0)
        if land <= 0:
            raise GearError(self._pointed_message(land, auto=shift == "auto"), source=source)

    @staticmethod
    def _undercut_limit(teeth: int, addendum: float, pressure_angle: Quantity, helix_angle: Quantity = 0 * deg
                        ) -> float:
        """The shift at which an external gear's undercut starts, h_a - z sin^2(a) / 2 (negative for many teeth:
        a negative shift is then fine down to it); a helical gear's, in normal modules, h_a - z sin^2(a_t) / (2 cos b)
        (KHK)."""
        a = math.radians(pressure_angle.value)
        if not helix_angle.value:
            return addendum - teeth * math.sin(a) ** 2 / 2
        b = math.radians(helix_angle.value)
        a_t = _transverse(1.0, a, b, 0.0, addendum, 0.0)[1]
        return addendum - teeth * math.sin(a_t) ** 2 / (2 * math.cos(b))

    @classmethod
    def _min_shift(cls, teeth: int, addendum: float, pressure_angle: Quantity, helix_angle: Quantity = 0 * deg
                   ) -> float:
        return max(0.0, cls._undercut_limit(teeth, addendum, pressure_angle, helix_angle))

    # --- the transverse equivalents (a helical gear, G2a) --------------------------------

    def _t(self) -> tuple[float, float, float, float, float]:
        """(m_t mm, alpha_t radians, x_t, h_a,t, h_f,t): the transverse module and pressure angle and the shift and
        tooth depths in transverse modules (x_t·m_t = x·m_n), KHK's helical (normal system) formulas through G1's
        spur ones. At helix 0 they are the spec's own values, untouched (no trigonometry: G1's numbers bit for
        bit)."""
        return _transverse(self.module.value, math.radians(self.pressure_angle.value),
                           math.radians(self.helix_angle.value), self.shift, self.addendum, self.dedendum)

    @property
    def helical(self) -> bool:
        """A helix angle above 0deg."""
        return self.helix_angle.value != 0

    @property
    def transverse_module(self) -> Quantity:
        """m_n / cosβ: the module in the plane across the axis (the pitch diameter is z times it)."""
        return self._t()[0] * mm

    @property
    def transverse_pressure_angle(self) -> Quantity:
        """atan(tan α_n / cosβ)."""
        return math.degrees(self._t()[1]) * deg

    @property
    def base_helix_angle(self) -> Quantity:
        """atan(tanβ·cos α_t): the helix angle at the base circle (a flank's normal leans by it)."""
        b = math.radians(self.helix_angle.value)
        return math.degrees(math.atan(math.tan(b) * math.cos(self._t()[1]))) * deg

    @property
    def thrust_ratio(self) -> float:
        """The axial force on the gear a newton of tangential force makes: tanβ; 0 for a spur gear, and for a
        herringbone, whose halves push against each other."""
        return 0.0 if self.herringbone else math.tan(math.radians(self.helix_angle.value))

    def helix_width(self, width: float) -> float:
        """The width of one helix on a face `width` wide: the face, or half of it for a herringbone."""
        return width / 2 if self.herringbone else width

    def twist(self, width) -> Quantity:
        """How far the teeth turn over `width` (deg): width·tanβ/r (r the pitch radius), + for a right hand."""
        w = require(width, "length", "GearSpec.twist width", caller_source()).value
        turn = math.degrees(w * math.tan(math.radians(self.helix_angle.value)) / self.radii()[0])
        return (turn if self.hand == "right" else -turn) * deg

    # --- dimensions ---------------------------------------------------------------------

    def radii(self) -> tuple[float, float, float, float]:
        """(reference, base, tip, root) radii in mm (a helical gear's in its transverse plane)."""
        m, a, x, ha, hf = self._t()
        r = self.teeth * m / 2
        if self.internal:
            return r, r * math.cos(a), r - (ha - x) * m, r + (hf + x) * m
        return r, r * math.cos(a), r + (ha + x) * m, r - (hf - x) * m

    @property
    def pitch_d(self) -> Quantity:
        """The reference (pitch) diameter, z m (a helical gear's z m_n / cosβ)."""
        return 2 * self.radii()[0] * mm

    @property
    def base_d(self) -> Quantity:
        return 2 * self.radii()[1] * mm

    @property
    def tip_d(self) -> Quantity:
        """The tip diameter: external d + 2(h_a + x)m; internal d - 2(h_a - x)m (this gear's own, not a pair's
        shortened tip)."""
        return 2 * self.radii()[2] * mm

    @property
    def root_d(self) -> Quantity:
        """The root diameter: external d - 2(h_f - x)m; internal d + 2(h_f + x)m."""
        return 2 * self.radii()[3] * mm

    @property
    def backlash(self) -> Quantity:
        """The tooth thinning in force: the one given, else the project's `[fits] gear_backlash` (read now); a
        helical gear's in its transverse plane (its flanks part a little less than a spur gear's: `Mesh.flank_gap`)."""
        return self.given_backlash if self.given_backlash is not None else gear_backlash_for()

    @property
    def tooth_thickness(self) -> Quantity:
        """The tooth's arc thickness at the reference circle: pi m / 2 + 2 x m tan a - b (a ring's tooth:
        pi m / 2 - 2 x m tan a - b); a helical gear's in its transverse plane, at m_t, alpha_t and x_t."""
        m, a, x, _, _ = self._t()
        sign = -1 if self.internal else 1
        return (math.pi * m / 2 + sign * 2 * x * m * math.tan(a) - self.backlash.value) * mm

    @property
    def space_width(self) -> Quantity:
        """The space's arc width at the reference circle: the pitch, pi m (pi m_t), less the tooth."""
        return math.pi * self._t()[0] * mm - self.tooth_thickness

    def tooth_half_angle(self, r: float) -> float:
        """Half the angle a tooth spans at radius r mm (radians); r at least the base radius."""
        if self.internal:
            return math.pi / self.teeth - self.space_half_angle(r)
        ref, rb, _, _ = self.radii()
        a = self._t()[1]
        return self.tooth_thickness.value / (2 * ref) + inv(a) - inv(math.acos(min(1.0, rb / r)))

    def space_half_angle(self, r: float) -> float:
        """Half the angle a space spans at radius r mm (radians); r at least the base radius."""
        if not self.internal:
            return math.pi / self.teeth - self.tooth_half_angle(r)
        ref, rb, _, _ = self.radii()
        a = self._t()[1]
        return self.space_width.value / (2 * ref) + inv(a) - inv(math.acos(min(1.0, rb / r)))

    @property
    def top_land(self) -> Quantity:
        """The tooth's width across its tip (a chord's arc, after the backlash in force); 0 or less is a pointed
        tooth."""
        return self._top_land(self.backlash.value) * mm

    def _top_land(self, b: float) -> float:
        m, a, x, ha, _ = self._t()
        return _top_land_mm(self.teeth, m, a, x, b, self.internal, ha)

    def _pointed_message(self, land: float, auto: bool) -> str:
        """Pointed teeth, and the fix (`_pointed_fix`)."""
        head = f"{self.label} has pointed teeth: its top land is {land:.3g}mm at shift {self.shift:.2f}"
        undercut, fix = self._pointed_fix(auto)
        return f"{head} (less would undercut): {fix}" if undercut else f"{head}; {fix}"

    def _pointed_fix(self, auto: bool) -> tuple[bool, str]:
        """(whether less shift would undercut) for pointed teeth. When the shift is the auto one (or below
        it), less shift would undercut: name the fewest teeth whose auto shift keeps a tip after the backlash in
        force, a higher pressure angle or a smaller addendum; otherwise less shift, a smaller addendum or more
        teeth."""
        if self.internal or not (auto or self.shift <= self.min_shift):
            return False, "less shift, a smaller addendum, or more teeth"
        # the advice keeps a tip after the backlash in force (the given one, else the project's), so it builds
        a, b = math.radians(self.pressure_angle.value), self.backlash
        beta = math.radians(self.helix_angle.value)

        def land(z: int) -> float:  # z teeth at their auto shift, through the transverse equivalents (`_transverse`)
            x = self._min_shift(z, self.addendum, self.pressure_angle, self.helix_angle)
            m_t, a_t, x_t, ha_t, _ = _transverse(self.module.value, a, beta, x, self.addendum, self.dedendum)
            return _top_land_mm(z, m_t, a_t, x_t, b.value, False, ha_t)

        enough = next((z for z in range(self.teeth + 1, self.teeth + 200) if land(z) > 0), None)
        teeth = (f"{enough}+ teeth (the fewest whose auto shift keeps a tip after the {b} backlash), "
                 if enough else "")
        angle = "a higher pressure_angle (25deg)" if self.pressure_angle.value < 25 else (
            f"a higher pressure_angle (up to {PRESSURE_ANGLES[1]:g}deg)")
        return True, f"use {teeth}{angle}, or a smaller addendum"

    def _ring_tip_message(self) -> str:
        """A ring's tip inside its base circle, where its tooth has no involute: the shift that clears it,
        x >= h_a - z(1 - cos a)/2, or the fewest teeth that clear at this shift."""
        _, rb, ra, _ = self.radii()
        one_less_cos = 1 - math.cos(math.radians(self.pressure_angle.value))
        need = self.addendum - self.teeth * one_less_cos / 2
        teeth = math.ceil(2 * (self.addendum - self.shift) / one_less_cos - 1e-9)
        return (f"{self.label}'s tip circle (d {2 * ra:.3f}mm) is inside its base circle (d {2 * rb:.3f}mm), where "
                f"its teeth have no involute: give shift >= {math.ceil(need * 1000) / 1000:.3f}, or use {teeth}+ "
                f"teeth at shift {self.shift:g}")

    # --- undercut -----------------------------------------------------------------------

    @property
    def min_shift(self) -> float:
        """The least shift without undercut: h_a - z sin^2(a) / 2, at least 0; 0 for an internal gear."""
        return 0.0 if self.internal else self._min_shift(self.teeth, self.addendum, self.pressure_angle,
                                                         self.helix_angle)

    @property
    def undercut(self) -> bool:
        """An external gear shifted more than `UNDERCUT_SLACK` below its undercut limit, h_a - z sin^2(a) / 2
        (`min_shift` for any shift of 0 or more; unclamped, so a large gear's negative shift is not undercut)."""
        return not self.internal and self.shift < self._shift_floor()

    def _limit(self) -> float:
        """The undercut limit, unclamped: the floor the messages and the `no undercut` check name."""
        return self._undercut_limit(self.teeth, self.addendum, self.pressure_angle, self.helix_angle)

    def _shift_floor(self) -> float:
        return self._limit() - UNDERCUT_SLACK

    def _undercut_message(self) -> str:
        sin2 = math.sin(math.radians(self.pressure_angle.value)) ** 2
        if self.helical:  # KHK's helical limit, h_a - z sin^2(a_t) / (2 cos b)
            sin2 = math.sin(self._t()[1]) ** 2 / math.cos(math.radians(self.helix_angle.value))
        # the teeth that do not undercut at this shift (any shift >= 0 for a positive one)
        enough = max(MIN_TEETH, math.ceil(2 * (self.addendum - UNDERCUT_SLACK - min(self.shift, 0.0)) / sin2))
        return (f'a {self.teeth}-tooth gear at module {self.module} undercuts at shift {self.shift:g}: '
                f'shift="auto" applies {self.min_shift:.2f} (or give shift >= {self._limit():.2f}), or use '
                f'{enough}+ teeth')

    # --- naming, copies, the tree -------------------------------------------------------

    @property
    def label(self) -> str:
        """`"12T m1.5mm"`, `" internal"` appended for a ring; a helical gear's helix angle and hand, `"20T m1.5mm
        20deg right"`, and `" herringbone"`."""
        text = f"{self.teeth}T m{self.module}" + (" internal" if self.internal else "")
        if self.helical:
            text += f" {self.helix_angle.value:g}deg {self.hand}" + (" herringbone" if self.herringbone else "")
        return text

    def with_shift(self, x) -> "GearSpec":
        """This gear with shift `x` (a number, or `"auto"`)."""
        return GearSpec(self.teeth, self.module, self.pressure_angle, x, self.given_backlash, self.internal,
                        self.addendum, self.dedendum, self.root_fillet, self.helix_angle, self.hand, self.herringbone)

    def shift_at(self, pressure_angle) -> float:
        """The shift that writes this spur gear's teeth at another pressure angle, and the module of the same base pitch
        (m cos a): the same involutes, as thick. A ring's mate is compared with it at the ring's own angle (`Mesh`)."""
        a, b = (math.radians(q.value) for q in (self.pressure_angle, require(pressure_angle, "angle", "GearSpec.shift_at",
                                                                             caller_source())))
        return (self.shift * math.tan(a) + self.teeth / 2 * (inv(a) - inv(b))) / math.tan(b)

    def to_plain(self) -> dict:
        """The spec as the tree shows it: the backlash in force and where it came from (`"given"`, or
        `"project"`: `[fits] gear_backlash` or the process's default), the root fillet in force; a helical gear's
        helix angle, hand and herringbone (a spur gear's keys are G1's)."""
        fillet = self.root_fillet if self.root_fillet is not None else ROOT_FILLET * self.module
        plain = {
            "teeth": self.teeth,
            "module": self.module.to_plain(),
            "pressure_angle": self.pressure_angle.to_plain(),
            "shift": self.shift,
            "backlash": self.backlash.to_plain(),
            "backlash_from": "given" if self.given_backlash is not None else "project",
            "internal": self.internal,
            "addendum": self.addendum,
            "dedendum": self.dedendum,
            "root_fillet": fillet.to_plain(),
        }
        if self.helical:
            plain.update(helix_angle=self.helix_angle.to_plain(), hand=self.hand, herringbone=self.herringbone)
        return plain

    # --- checks -------------------------------------------------------------------------

    @declares(many=True)  # a refusal fails these checks only, as every check function's does
    def checks(self, name: str | None = None, *, part=None, process=None):
        """The spec's own checks, at the user's line (`yield from spec.checks(part=self.gear)` in a part's
        `checks()`): no undercut; the top land (at least the nozzle on an FDM gear, else more than 0mm); on FDM, the
        module at least 1mm (a warning note only: it always passes); on FDM, a helical gear's helix angle at most 30deg
        (45deg for a herringbone; a warning note only). FDM is the process the gear is made by: its `part=`'s, or
        `process=` (`printed`); one of them is required."""
        yield from self._checks(name, *printed("GearSpec.checks", ("gear",), part, None, process))

    def _checks(self, name: str | None, fdm: bool):
        """`checks()` with whether the gear is an extruded print (`fdm`) known."""
        label = name or self.label
        profile = active_profile()
        expected = None if self.internal else (f">= {self._limit():.2f} (down to {UNDERCUT_SLACK} below it is a slight "
                                               f"undercut, accepted)")
        yield check_of(f"{label}: no undercut", not self.undercut, measured=None if self.internal else self.shift,
                       expected=expected,
                       fix=self._undercut_message() if self.undercut else None)
        land = self.top_land
        if fdm:
            nozzle = profile.settings("fdm").nozzle
            yield check_of(f"{label}: top land", land.value >= nozzle.value, measured=land,
                           expected=f">= {nozzle} (one extrusion width, typical)", fix=TOP_LAND_FIX)
        else:
            yield check_of(f"{label}: top land", land.value > 0, measured=land, expected="> 0mm", fix=TOP_LAND_FIX)
        if fdm:
            note = None
            if self.module.value < 1:
                note = (f"warning: module {self.module} is under 1mm, the FDM floor for a well-calibrated printer "
                        f"(Sovol); 1.5 to 2mm suits a 0.4mm nozzle")
            yield check_of(f"{label}: module at least 1mm", True, measured=self.module, expected=">= 1mm", note=note)
        if fdm and self.helical:
            limit = FDM_HERRINGBONE if self.herringbone else FDM_HELIX
            beta = self.helix_angle.value
            note = None
            if beta > limit:
                note = (f"warning: a {beta:g}deg helix overhangs its teeth by about that much on FDM (up to "
                        f"{FDM_HELIX:g}deg prints; {FDM_HERRINGBONE:g}deg as a herringbone, each half printing from "
                        f"the middle out)")
            yield check_of(f"{label}: helix angle on FDM", True, measured=self.helix_angle,
                           expected=f"<= {limit:g}deg", note=note)
