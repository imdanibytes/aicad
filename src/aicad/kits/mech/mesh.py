"""`Mesh` (G1 spec §2.3): two meshing gears as one value. Pure Python.

A pair owns what no single gear knows: the centre distance (with profile
shift), the working pressure angle, the ratio, the contact ratio, the gap
between working flanks, where b goes so the teeth interlock (`pose_b`), and
the pair's checks. The formulas are KHK's ("Calculation of gear dimensions",
khkgears.net): external inv a_w = 2 tan a (x1 + x2)/(z1 + z2) + inv a;
internal (b the ring) inv a_w = 2 tan a (x_ring - x_pinion)/(z_ring -
z_pinion) + inv a; y = (n/2)(cos a / cos a_w - 1), centre distance (n/2 +
y) m, n = z1 + z2 or z_ring - z_pinion.

Phase (a tooth of an external gear, a space of a ring, on +u at turn 0):
external b at direction t from a, a turned p: b turns t + pi - pi/z_b +
(z_a/z_b)(t - p), a space of b facing a's tooth when p = t; internal, with
B = t + pi the direction from the ring's centre to a: B - (z_a/z_b)(B - p),
the ring's space round a's tooth when p = B.

A helical pair (G2a): equal normal modules and helix angles, opposite
hands; every number from the transverse equivalents (`GearSpec._t`).

A rack pair (G2a): b a RackSpec or a Rack (its spec), of the pinion's
normal module, pressure angle and helix angle, the opposite hand
(`RackSpec.of`). The
rack's own frame: the pitch line on +x, teeth toward +y, a space centred
at x = 0. `pose_b` turns it `at + 90deg`, its pitch line r + x·m_n from
the pinion's centre toward `at`, its origin moved r·(angle_a − at) along
its +x (r the transverse reference radius: the line rolls on that circle
whatever the shift): the space at x = 0 round the pinion's tooth 0 when
angle_a = at. Its motion is a travel, π·m_t·z per pinion turn."""
import math

from aicad.checks import declares
from aicad.core.part import Part
from aicad.core.placement import Pose
from aicad.core.units import Quantity, deg, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.rack import RackSpec
from aicad.checks import check_of
from aicad.kits.mech.spec import INV_MAX, GearError, GearSpec, inv, inv_inverse, printed, same
from aicad.kits.mech.tooth import fillet_for_start, flank_start

CONTACT_MIN = 1.2  # the least contact ratio accepted (KHK, Shigley: 1.2 at least)
CONTACT_TYPICAL = 1.3  # typical for smooth running
KHK_RING_TEETH = 34  # an unshifted 20deg ring needs more teeth than this (KHK, internal gear interference)
KHK_DIFFERENCE = 9  # ... and more teeth than its pinion by more than this
_TOL = 1e-6  # mm: the analytic radii's comparison slack


BASE_PITCH_SPREAD = 1e-5  # two base pitches this near are one: a module given to five decimals, as the refusal names it


class Mesh:
    """Two meshing gears (spec §2.3): a and b, b a ring for an internal
    pair. It owns the pair's centre distance (shift-aware), working pressure
    angle, ratio, contact ratio, flank gap, b's pose and the pair's checks.

        mesh = mech.Mesh(sun, planet)
        mesh.centre_distance                      # Quantity, mm
        self.b = Planet().at(mesh.pose_b(angle_a=self.crank, at=30 * deg))  # a Part extruding gear_sketch(planet)
        yield from mesh.checks(parts=(self.a, self.b))  # each gear's checks by its part's process, the pair's

    A pair that cannot mesh is refused at its line (`bad-gear`), naming
    different modules or pressure angles (two spur gears of one base pitch,
    module x cos(angle), do mesh, however each is written), a ring as a, two rings,
    a ring no larger than its mate, shifts that leave no working angle;
    helical gears of different helix angles, of one hand, or a herringbone
    with a plain helical gear."""

    def __init__(self, a: GearSpec, b: "GearSpec | RackSpec"):
        source = caller_source()
        rack = b.spec if isinstance(b, Part) and isinstance(getattr(b, "spec", None), RackSpec) else b
        if isinstance(rack, RackSpec):
            self._init_rack(a, rack, source)
            return
        self.rack = False
        if isinstance(a, RackSpec) or isinstance(getattr(a, "spec", None), RackSpec):
            raise GearError("a is a rack: put the rack as b, Mesh(<pinion GearSpec>, <rack>)", source=source)
        for name, spec in (("a", a), ("b", b)):
            if not isinstance(spec, GearSpec):
                raise GearError(f"Mesh {name} takes a GearSpec, like mech.GearSpec(20, 1.5*mm), got "
                                f"{value_text(spec)}", source=source)
        written_alike = same(a.module, b.module) and same(a.pressure_angle, b.pressure_angle)
        if not written_alike:
            pitches = [g.module.value * math.cos(math.radians(g.pressure_angle.value)) for g in (a, b)]
            if a.helical or b.helical or abs(pitches[0] / pitches[1] - 1) > BASE_PITCH_SPREAD:
                what = "modules" if not same(a.module, b.module) else "pressure angles"
                other = ("" if a.helical or b.helical or same(a.pressure_angle, b.pressure_angle) else
                         f"; or, at one base pitch (module x cos(angle)), {b.label} at module "
                         f"{b.module.value * pitches[0] / pitches[1]:.5f}mm")
                raise GearError(f"{a.label} and {b.label} have different {what} ({a.module} at {a.pressure_angle} and "
                                f"{b.module} at {b.pressure_angle}): give both {a.module} at {a.pressure_angle}{other}",
                                source=source)
        if not same(a.helix_angle, b.helix_angle):
            raise GearError(f"{a.label} and {b.label} have different helix angles ({a.helix_angle} and "
                            f"{b.helix_angle}): helical gears on parallel shafts share one: give both "
                            f"helix_angle={a.helix_angle}", source=source)
        if a.helical and a.hand == b.hand:
            other = "left" if a.hand == "right" else "right"
            raise GearError(f"{a.label} and {b.label} are both {a.hand}-handed: on parallel shafts their hands are "
                            f"opposite: b needs hand='{other}'", source=source)
        if a.herringbone != b.herringbone:
            raise GearError(f"{a.label} and {b.label}: a herringbone meshes only with a herringbone: give both "
                            f"herringbone=True, or neither", source=source)
        if a.internal and b.internal:
            raise GearError(f"{a.label} and {b.label}: two internal gears do not mesh; mesh each ring with an "
                            f"external gear", source=source)
        if a.internal:
            raise GearError(f"a is a ring ({a.label}): put the ring as b, Mesh(a=<pinion>, b=<ring>)", source=source)
        if b.internal and b.teeth <= a.teeth:
            raise GearError(f"the ring {b.label} needs more teeth than {a.label}: at least "
                            f"{a.teeth + KHK_DIFFERENCE + 1} (a difference above {KHK_DIFFERENCE}, KHK)",
                            source=source)
        self.a, self.b, self.internal = a, b, b.internal
        m, alpha, xb, _, _ = b._t()  # the transverse module, pressure angle and shift (a spur gear's own)
        self._xa = xa = a._t()[2] if written_alike else a.shift_at(b.pressure_angle)  # a's shift, written as b is
        z1, z2 = a.teeth, b.teeth
        if self.internal:
            n, inv_w = z2 - z1, 2 * math.tan(alpha) * (xb - xa) / (z2 - z1) + inv(alpha)
        else:
            n, inv_w = z1 + z2, 2 * math.tan(alpha) * (xa + xb) / (z1 + z2) + inv(alpha)
        if inv_w <= 0:
            raise GearError(f"{a.label} and {b.label}: their shifts ({a.shift:g} and {b.shift:g}) leave no working "
                            f"pressure angle; raise the {'ring' if self.internal else 'smaller gear'}'s shift",
                            source=source)
        if inv_w > INV_MAX:
            raise GearError(f"{a.label} and {b.label}: their shifts ({a.shift:g} and {b.shift:g}) give a working "
                            f"pressure angle above 80deg; less shift", source=source)
        self._aw = inv_inverse(inv_w)
        self._a = (n / 2 + n / 2 * (math.cos(alpha) / math.cos(self._aw) - 1)) * m

    def _init_rack(self, a: GearSpec, rack: RackSpec, source) -> None:
        """A pinion and a rack (G2a spec §3.3): the same normal module, pressure angle and helix angle, the rack
        of the opposite hand (as an external pair); the pinion's centre r + x·m_n from the pitch line."""
        if not isinstance(a, GearSpec) or a.internal:
            raise GearError(f"a rack's pinion is an external gear's GearSpec, like mech.GearSpec(24, 1.5*mm), got "
                            f"{value_text(a)}", source=source)
        if not same(a.module, rack.module):
            raise GearError(f"{a.label} and {rack.label} have different modules ({a.module} and {rack.module}): give "
                            f"the rack {a.module}, or RackSpec.of(pinion)", source=source)
        if not same(a.pressure_angle, rack.pressure_angle) or not same(a.helix_angle, rack.helix_angle):
            raise GearError(f"{a.label} and {rack.label} have different angles (pressure {a.pressure_angle} and "
                            f"{rack.pressure_angle}, helix {a.helix_angle} and {rack.helix_angle}): "
                            f"RackSpec.of(pinion) makes its rack", source=source)
        if a.helical and a.hand == rack.hand:  # opposite hands mesh, as an external pair's (rack.py)
            other = "left" if a.hand == "right" else "right"
            raise GearError(f"the rack is for a {other}-hand pinion: a {a.hand}-hand pinion meshes with a {other}-hand "
                            f"rack: give it hand='{other}', or RackSpec.of(pinion)", source=source)
        if a.herringbone:
            raise GearError(f"{a.label}: a herringbone rack is not supported yet: give the pinion herringbone=False "
                            f"(a helical rack meshes with a helical pinion)", source=source)
        self.a, self.b, self.internal, self.rack = a, rack, False, True
        m, alpha, _, _, _ = a._t()
        self._aw = alpha
        self._r = a.teeth * m / 2
        self._a = self._r + a.shift * a.module.value

    def __repr__(self) -> str:
        return f"Mesh({self.a.label} / {self.b.label})"

    # --- the pair's numbers -------------------------------------------------------------

    @property
    def centre_distance(self) -> Quantity:
        """The distance between the two centres: (n/2 + y) m, with the shifts (KHK); a helical pair's at m_t; a rack
        pair's from the pinion's centre to the rack's pitch line, r + x·m_n."""
        return self._a * mm

    @property
    def working_pressure_angle(self) -> Quantity:
        """The pressure angle at which the pair runs (a_w): the line of action's angle to the pitch-point tangent."""
        return math.degrees(self._aw) * deg

    @property
    def ratio(self) -> float:
        """z_b / z_a: turns of a per turn of b. A rack pair's motion is a travel (`travel_per_turn`): `bad-gear`."""
        if self.rack:
            raise GearError("a rack pair's motion is a travel: mesh.travel_per_turn (π·m·z) or mesh.travel(angle)",
                            source=caller_source())
        return self.b.teeth / self.a.teeth

    @property
    def travel_per_turn(self) -> Quantity:
        """A rack pair: how far the rack moves per turn of the pinion, 2π·r = π·m_t·z. `bad-gear` on a gear
        pair."""
        if not self.rack:
            raise GearError(f"{self!r} is a gear pair: its motion is a ratio (mesh.ratio); travel_per_turn is a "
                            f"rack pair's, Mesh(pinion, mech.RackSpec.of(pinion))", source=caller_source())
        return 2 * math.pi * self._r * mm

    def travel(self, angle) -> Quantity:
        """A rack pair: how far the rack moves (along its +x) as the pinion turns `angle`: r·angle (radians), + for
        a counterclockwise turn. `bad-gear` on a gear pair."""
        source = caller_source()
        if not self.rack:
            raise GearError(f"{self!r} is a gear pair: its motion is a ratio (mesh.ratio); travel is a rack pair's, "
                            f"Mesh(pinion, mech.RackSpec.of(pinion))", source=source)
        return self._r * math.radians(require(angle, "angle", "Mesh.travel angle", source).value) * mm

    @property
    def contact_ratio(self) -> float:
        """The teeth in contact on average: the line of action's working length over the base pitch, pi m cos a
        (external: s1 + s2 - a sin a_w; internal: s1 - s2 + a sin a_w; s = sqrt(r_a^2 - r_b^2), each gear's own
        tip); a helical pair's is the transverse ratio, over pi m_t cos a_t (no overlap ratio added). A tip that
        passes a mate's interference point (where the line of action touches its base circle) is clipped there: no involute takes contact past it (the ring tip and flank checks fail those pairs).
        A rack pair's: [sqrt(r_a^2 - r_b^2) - r sin a_t + (h_a,rack - x) m_n / sin a_t] / (pi m_t cos a_t), its
        start clipped at the pinion's base tangency as a gear pair's is (the flank check fails such a pair)."""
        m, alpha = self.a._t()[:2]
        start, end = self._path()
        return (end - start) / (math.pi * m * math.cos(alpha))

    def _path(self) -> tuple[float, float]:
        """Where contact starts and ends on the line of action (mm from a's base tangency): from the mate's tip to
        a's own, clipped at the base tangencies."""
        _, rb1, ra1, _ = self.a.radii()
        s1 = math.sqrt(max(ra1 ** 2 - rb1 ** 2, 0))
        if self.rack:  # from the rack's tip line, (h_a - x)m/sin a before P (at most to the pinion's base tangency)
            return max(self._rack_contact()[0], 0.0), s1
        _, rb2, ra2, _ = self.b.radii()
        s2, line = math.sqrt(max(ra2 ** 2 - rb2 ** 2, 0)), self._line()
        if self.internal:  # the ring's tip at s2 - line, a's tip at s1
            return max(s2 - line, 0.0), s1
        return max(line - s2, 0.0), min(s1, line)  # b's tip at line - s2, a's at s1; b's base tangency at line

    @property
    def flank_gap(self) -> Quantity:
        """(b_a + b_b)/2 · cos α_t · cos β_b: rotating an involute by d moves it rb*d along its normal, and thinning a
        tooth by b at the reference circle turns each flank b/(2r), so each flank moves (b/2) cos α_t across the
        transverse plane; a helical flank's normal leans β_b out of it (G2a). Read now from both specs' backlash in
        force."""
        lean = math.radians(self.a.base_helix_angle.value)
        at = self.a if self.rack else self.b  # a rack's flanks are at the pinion's a_t and lean by its b_b
        return (self.a.backlash * math.cos(self.a._t()[1]) + self.b.backlash * math.cos(at._t()[1])) / 2 * math.cos(lean)

    def pose_b(self, angle_a=0 * deg, at=0 * deg) -> Pose:
        """Where b goes, a at the origin turned `angle_a`: its centre at `centre_distance` in direction `at`, turned
        so the teeth interlock (the phase formula, reduced mod 360deg), n = 0mm. `.at(mesh.pose_b(...))` places it.
        A rack: its origin, turned at + 90deg, on its pitch line (r + x·m_n toward `at`) moved r·(angle_a − at)
        along its +x, so its space at x = 0 is round the pinion's tooth 0 when angle_a = at (exact)."""
        source = caller_source()
        phi_a = math.radians(require(angle_a, "angle", "Mesh.pose_b angle_a", source).value)
        theta = math.radians(require(at, "angle", "Mesh.pose_b at", source).value)
        if self.rack:  # G2a: the rack turned at + 90deg, its origin at the contact moved r·(angle_a − at) along it
            s = self._r * (phi_a - theta)
            x = self._a * math.cos(theta) - s * math.sin(theta)
            y = self._a * math.sin(theta) + s * math.cos(theta)
            return Pose(x * mm, y * mm, 0 * mm, ((math.degrees(theta) + 90) % 360) * deg)
        za, zb = self.a.teeth, self.b.teeth
        if self.internal:
            back = theta + math.pi  # the direction from the ring's centre to a
            phi_b = back - za / zb * (back - phi_a)
        else:
            phi_b = theta + math.pi - math.pi / zb + za / zb * (theta - phi_a)
        return Pose(self._a * math.cos(theta) * mm, self._a * math.sin(theta) * mm, 0 * mm,
                    (math.degrees(phi_b) % 360) * deg)

    # --- checks -------------------------------------------------------------------------

    @declares(many=True)  # a refusal fails these checks only, as every check function's does
    def checks(self, name: str | None = None, *, parts=None, process=None):
        """Both gears' own checks (`GearSpec.checks`), each by the process it is made by, then the pair's
        (`pair_checks`), at the user's line: `yield from mesh.checks(parts=(self.sun, self.planet))` in a part's
        `checks()`. `parts=` the two gears' parts (a, b: each its own process), or `process=`, a kind for both or one
        each; one of them is required (`spec.printed`)."""
        fdm = printed("Mesh.checks", ("a", "b"), None, parts, process)
        yield from self.a._checks(None, fdm[0])
        yield from self.b._checks(None, fdm[1])
        yield from self._pair_checks(name, fdm)

    @declares(many=True)  # a refusal fails these checks only, as every check function's does
    def pair_checks(self, name: str | None = None, *, parts=None, process=None):
        """The pair's own checks (`checks()` without each gear's): `parts=` or `process=` as `checks()` takes them,
        read by a fix that suggests a shift (each shifted gear must pass its own checks, by its process)."""
        yield from self._pair_checks(name, printed("Mesh.pair_checks", ("a", "b"), None, parts, process))

    def _pair_checks(self, name: str | None, fdm: tuple[bool, bool]):
        """The pair's analytic checks, each labelled `"<name or 'mesh a / b'>: ..."`: the same module and pressure
        angle, or base pitch; for a ring, more teeth than its mate, a shift at least the mate's, KHK's unshifted 20deg rules (above
        34 teeth, a difference above 9) and its tip clear of the pinion's interference point; each gear's involute
        reaching the mate's contact (its flank start against the start of the active profile); the contact ratio at
        least 1.2 (a warning under 1.3)."""
        label = name or f"mesh {self.a.label} / {self.b.label}"
        a, b = self.a, self.b
        if self.rack:
            yield from self._rack_checks(label, fdm)
            return
        if same(a.module, b.module):
            yield check_of(f"{label}: same module and pressure angle", True, measured=f"m{a.module}, {a.pressure_angle}",
                           expected="one module and one pressure angle")
        else:
            yield check_of(f"{label}: same base pitch", True, expected="one module x cos(pressure angle)",
                           measured=f"m{a.module} at {a.pressure_angle}, m{b.module} at {b.pressure_angle}")
        if self.internal:
            yield check_of(f"{label}: ring has more teeth than its mate", True, measured=f"{b.teeth} and {a.teeth}",
                           expected=f"ring > {a.teeth}")
            if same(a.pressure_angle, b.pressure_angle):  # shifts compare only at one reference angle; written at two,
                low = b.shift < a.shift - 1e-9  # the tip and involute checks below judge the pair
                yield check_of(f"{label}: ring shift at least the mate's", not low, measured=b.shift,
                               expected=f">= {a.shift:.3f}",
                               fix=f"give the ring shift >= {math.ceil(a.shift * 1000 - 1e-6) / 1000:.3f}" if low else None)
            if a.shift == 0 and b.shift == 0 and a.pressure_angle.value == 20:
                yield check_of(f"{label}: ring above {KHK_RING_TEETH} teeth (KHK, 20deg unshifted)",
                               b.teeth > KHK_RING_TEETH, measured=b.teeth, expected=f"> {KHK_RING_TEETH}",
                               fix=f"{KHK_RING_TEETH + 1}+ ring teeth, or shift the ring")
                yield check_of(f"{label}: tooth difference above {KHK_DIFFERENCE} (KHK, 20deg unshifted)",
                               b.teeth - a.teeth > KHK_DIFFERENCE, measured=b.teeth - a.teeth,
                               expected=f"> {KHK_DIFFERENCE}",
                               fix=f"a ring at least {KHK_DIFFERENCE + 1} teeth larger than its mate")
            yield self._ring_tip_check(label)
        yield from self._flank_checks(label, fdm)
        eps = self.contact_ratio
        note = None
        if CONTACT_MIN <= eps < CONTACT_TYPICAL:
            note = (f"warning: contact ratio {eps:.3g} is under {CONTACT_TYPICAL}, typical for smooth running "
                    f"(backlash and print error lower it further); more teeth at a smaller module raise it")
        yield check_of(f"{label}: contact ratio at least {CONTACT_MIN}", eps >= CONTACT_MIN, measured=round(eps, 3),
                       expected=f">= {CONTACT_MIN} ({CONTACT_TYPICAL} typical for smooth running)",
                       fix="more teeth at a smaller module, or 20deg with automatic shift", note=note)

    # --- the line of action -------------------------------------------------------------

    def _line(self) -> float:
        """a sin a_w: between the two base circles' tangency points along the line of action (mm)."""
        return self._a * math.sin(self._aw)

    def _interference_radius(self) -> float:
        """An internal pair: the distance from the ring's centre to the pinion's interference point, where the line
        of action touches the pinion's base circle (mm)."""
        return math.hypot(self.b.radii()[1], self._line())

    def addendum_for_tip(self) -> float:
        """An internal pair: the ring addendum (in modules) whose tip circle, r - (h_a - x) m, passes through the
        pinion's interference point, where the line of action touches the pinion's base circle; a larger one puts
        the ring's tip inside it (KHK's involute interference). The point does not move with the ring's own
        addendum, only with the centre distance and working angle. `Planetary` cuts its ring's addendum from it,
        and the ring tip check's fix names it. `bad-gear` for an external pair."""
        if not self.internal:
            raise GearError(f"{self.a.label} / {self.b.label} is an external pair: addendum_for_tip is a ring's, "
                            f"Mesh(<pinion>, <ring>)", source=caller_source())
        return self.b.shift + (self.b.radii()[0] - self._interference_radius()) / self.b.module.value

    def _ring_tip_check(self, label: str):
        """KHK's involute interference: the ring's tip circle must reach the pinion's interference point, where the
        line of action touches the pinion's base circle (z1/z2 >= 1 - tan a_a2 / tan a_w). Inside it, the ring's tip
        meets the pinion below its base circle, where the pinion has no involute."""
        a, b = self.a, self.b
        _, _, ra, _ = b.radii()
        need = self._interference_radius()
        ok = ra >= need - _TOL
        fix = None
        if not ok:
            addendum = self.addendum_for_tip()
            shift = self._ring_shift_for_tip()
            more = f"ring shift >= {math.ceil(shift * 1000) / 1000:.3f}" if shift is not None else "more ring shift"
            fix = (f"a smaller ring addendum (addendum <= {math.floor(addendum * 1000) / 1000:.3f}, the centre "
                   f"distance kept), or {more}: the ring's tip circle must reach where the line of action touches "
                   f"{a.label}'s base circle")
        return check_of(f"{label}: no involute interference (ring tip outside the pinion's interference point)", ok,
                        measured=round(ra, 3) * mm,
                        expected=f">= {need:.3f}mm (the ring centre to where the line of action touches {a.label}'s "
                                 f"base circle)", fix=fix)

    def _ring_shift_for_tip(self) -> float | None:
        """The least ring shift whose tip reaches the pinion's interference point (the centre distance and working
        angle follow the shift), by bisection; None when none within 2 modules more."""
        a, b = self.a, self.b
        alpha = math.radians(b.pressure_angle.value)
        m, n = b.module.value, b.teeth - a.teeth
        r2, rb2 = b.radii()[0], b.radii()[1]

        def margin(x: float) -> float:
            inv_w = 2 * math.tan(alpha) * (x - self._xa) / n + inv(alpha)
            if not 0 < inv_w <= INV_MAX:
                return -1.0
            aw = inv_inverse(inv_w)
            centre = n / 2 * math.cos(alpha) / math.cos(aw) * m
            return r2 - (b.addendum - x) * m - math.hypot(rb2, centre * math.sin(aw))

        lo, hi = b.shift, b.shift + 2.0
        if margin(hi) < 0:
            return None
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if margin(mid) < 0 else (lo, mid)
        return hi

    def _contact(self, gear: GearSpec) -> tuple[float, float]:
        """Where the mate's tip meets `gear`'s flank along the line of action, from `gear`'s base-circle tangency
        (mm, negative past it), and that point's radius on `gear`: the start of its active profile (an external gear,
        the ring's pinion), or the deepest contact (the ring)."""
        line = self._line()
        (_, rb1, ra1, _), (_, rb2, ra2, _) = self.a.radii(), self.b.radii()
        s1, s2 = math.sqrt(max(ra1 ** 2 - rb1 ** 2, 0)), math.sqrt(max(ra2 ** 2 - rb2 ** 2, 0))
        if self.internal:
            # the pinion's lowest contact is the ring's tip, s2 - line from its base tangency (the ring tip check
            # judges a negative one); the ring's deepest is the pinion's tip, line + s1 from the ring's own
            along = max(s2 - line, 0.0) if gear is self.a else line + s1
        else:
            along = line - s2 if gear is self.a else line - s1
        return along, math.hypot(gear.radii()[1], max(along, 0.0))

    def _flank_checks(self, label: str, fdm: tuple[bool, bool]):
        """Each gear's involute must reach the mate's contact: an external gear's flank start (`flank_start`, where
        the involute begins above the root fillet) at most the radius where the mate's tip first touches it (the
        start of the active profile); a ring's at least the radius the pinion's tip reaches in it."""
        yield self._flank_check(label, self.a, self.b, fdm)
        yield self._flank_check(label, self.b, self.a, fdm)

    def _flank_ok(self, gear: GearSpec) -> bool:
        """`gear`'s involute reaches its mate's contact (`gear` is this pair's a or b); False for a mate's tip past
        `gear`'s interference point or a fillet too big to draw."""
        try:
            start = flank_start(gear).value
        except GearError:
            return False
        along, contact = self._rack_contact() if self.rack else self._contact(gear)
        if along < 0:
            return False
        return start >= contact - _TOL if gear.internal else start <= contact + _TOL

    def _flank_check(self, label: str, gear: GearSpec, mate: GearSpec, fdm: tuple[bool, bool]):
        what = f"{label}: {gear.label}'s involute reaches {mate.label}'s contact"
        try:
            start = flank_start(gear).value
        except GearError as exc:  # a given fillet too big for the space: the sketch refuses it too
            return check_of(what, False, fix=exc.message)
        along, contact = self._contact(gear)
        if along < 0:
            return check_of(what, False, measured=round(along, 4) * mm,
                            expected=f">= 0mm ({mate.label}'s tip, along the line of action from where it touches "
                                     f"{gear.label}'s base circle)", fix=self._interference_fix(gear, mate, fdm))
        if gear.internal:
            ok = start >= contact - _TOL
            expected = f">= {contact:.4f}mm (the deepest {mate.label}'s tip reaches in the ring)"
        else:
            ok = start <= contact + _TOL
            expected = f"<= {contact:.4f}mm (where {mate.label}'s tip first touches it)"
        return check_of(what, ok, measured=round(start, 4) * mm, expected=expected,
                        fix=None if ok else self._flank_fix(gear, mate, contact, fdm))

    def _shifted(self, gear: GearSpec, spec: GearSpec, sign: int, fdm: tuple[bool, bool]) -> float | None:
        """The least change of `spec`'s shift (one of this pair's gears), in steps of 0.01 up to 1.00 in the
        direction `sign`, after which `gear`'s involute reaches its mate's contact; each shifted spec must pass its
        own checks first, and the search stops at the first that does not (or that cannot be made or meshed). The
        new shift, or None. `fdm`: whether gear a and gear b are extruded prints (the checks each shifted spec
        must pass)."""
        first = gear is self.a
        for step in range(1, 101):
            try:
                moved = spec.with_shift(spec.shift + sign * step / 100)
                if not all(c.ok for c in moved._checks(None, fdm[0] if spec is self.a else fdm[1])):
                    return None
                pair = Mesh(moved, self.b) if spec is self.a else Mesh(self.a, moved)
            except GearError:
                return None
            if pair._flank_ok(pair.a if first else pair.b):
                return moved.shift
        return None

    def _flank_fix(self, gear: GearSpec, mate: GearSpec, contact: float, fdm: tuple[bool, bool]) -> str:
        """A smaller fillet on `gear` (the largest whose involute reaches the contact), or more shift on the mate
        (the least that passes, its own checks passing too); each computed."""
        rho = math.floor(fillet_for_start(gear, contact) * 1000) / 1000
        fix = f"root_fillet <= {rho:.3f}mm on {gear.label}"
        shift = self._shifted(gear, mate, +1, fdm)
        return fix if shift is None else f"{fix}, or more shift on {mate.label} (shift >= {shift:.2f})"

    def _interference_fix(self, gear: GearSpec, mate: GearSpec, fdm: tuple[bool, bool]) -> str:
        """The mate's tip passes `gear`'s interference point (no fillet helps): the least raise of `gear`'s shift, or
        of the mate's (it lowers the contact's start: the centre distance grows faster than the mate's tip), that
        passes, their own checks passing too."""
        options = []
        up = self._shifted(gear, gear, +1, fdm)
        if up is not None:
            options.append(f"shift >= {up:.2f} on {gear.label}")
        mate_up = self._shifted(gear, mate, +1, fdm)
        if mate_up is not None:
            options.append(f"shift >= {mate_up:.2f} on {mate.label}")
        head = f"{mate.label}'s tip passes where the line of action touches {gear.label}'s base circle"
        if not options:
            return f"{head}: no shift within 1.00 clears it; more teeth on {gear.label}, or fewer on {mate.label}"
        return f"{head}: {' or '.join(options)}"

    # --- a rack pair ----------------------------------------------------------------------

    def _rack_depth(self) -> float:
        """(h_a,rack − x)·m_n: how far the rack's tip line lies inside the pinion's reference circle (mm)."""
        return (self.b.addendum - self.a.shift) * self.a.module.value

    def _rack_contact(self) -> tuple[float, float]:
        """Where the rack's tip line meets the line of action, from the pinion's base tangency (mm, negative past
        it: interference; 0 at the auto shift, x = h_a - z sin^2 a / 2, read within _TOL), and that point's radius
        on the pinion: the start of its active profile."""
        r, rb, _, _ = self.a.radii()
        along = r * math.sin(self._aw) - self._rack_depth() / math.sin(self._aw)
        along = 0.0 if abs(along) <= _TOL else along
        return along, math.hypot(rb, max(along, 0.0))

    def _rack_checks(self, label: str, fdm: tuple[bool, bool]):
        """A rack pair's analytic checks: the same module, the pinion's involute reaching the rack tip's contact
        (a smaller root fillet, or more shift on the pinion), each tip clear of the other's root, the contact
        ratio (at least 1.2, a note under 1.3)."""
        a = self.a
        yield check_of(f"{label}: same module and pressure angle", True, measured=f"m{a.module}, {a.pressure_angle}",
                       expected="one module and one pressure angle")
        yield self._rack_flank_check(label, fdm)
        yield self._rack_clearance_check(label, fdm)
        eps = self.contact_ratio
        note = None
        if CONTACT_MIN <= eps < CONTACT_TYPICAL:
            note = (f"warning: contact ratio {eps:.3g} is under {CONTACT_TYPICAL}, typical for smooth running "
                    f"(backlash and print error lower it further); more teeth at a smaller module raise it")
        yield check_of(f"{label}: contact ratio at least {CONTACT_MIN}", eps >= CONTACT_MIN, measured=round(eps, 3),
                       expected=f">= {CONTACT_MIN} ({CONTACT_TYPICAL} typical for smooth running)",
                       fix="more teeth on the pinion at a smaller module", note=note)

    def _rack_clearance_check(self, label: str, fdm: tuple[bool, bool]):
        """Each tip clear of the other's root: the rack's tip line outside the pinion's root circle by (h_f,pinion −
        h_a,rack)·m_n, the pinion's tip inside the rack's root line by (h_f,rack − h_a,pinion)·m_n (the shift moves
        both together)."""
        a, b = self.a, self.b
        m = a.module.value
        pinion_root = (a.dedendum - b.addendum) * m
        rack_root = (b.dedendum - a.addendum) * m
        least = min(pinion_root, rack_root)
        ok = least > _TOL
        fix = None
        if not ok:
            fix = (f"RackSpec.of(pinion) (its addendum {a.addendum:g} and dedendum {a.dedendum:g}): a rack's addendum "
                   f"below the pinion's dedendum and its dedendum above the pinion's addendum")
        return check_of(f"{label}: tips clear the roots", ok, measured=round(least, 4) * mm,
                        expected=f"> 0mm (the rack's tip to {a.label}'s root {pinion_root:.4g}mm, {a.label}'s tip to "
                                 f"the rack's root {rack_root:.4g}mm; 0.25·m standard)", fix=fix)

    def _rack_flank_check(self, label: str, fdm: tuple[bool, bool]):
        a, b = self.a, self.b
        what = f"{label}: {a.label}'s involute reaches {b.label}'s contact"
        try:
            start = flank_start(a).value
        except GearError as exc:  # a given fillet too big for the space: the sketch refuses it too
            return check_of(what, False, fix=exc.message)
        along, contact = self._rack_contact()
        if along < 0:
            shift = self._shifted(a, a, +1, fdm)
            more = (f"shift >= {shift:.2f} on {a.label}" if shift is not None else
                    f"no shift within 1.00 clears it; more teeth on {a.label}")
            return check_of(what, False, measured=round(along, 4) * mm,
                            expected=f">= 0mm ({b.label}'s tip line, along the line of action from where it touches "
                                     f"{a.label}'s base circle)",
                            fix=f"{b.label}'s tip line passes where the line of action touches {a.label}'s base "
                                f"circle: {more}")
        ok = start <= contact + _TOL
        fix = None
        if not ok:
            rho = math.floor(fillet_for_start(a, contact) * 1000) / 1000
            fix = f"root_fillet <= {rho:.3f}mm on {a.label}"
            shift = self._shifted(a, a, +1, fdm)
            if shift is not None:
                fix += f", or more shift on {a.label} (shift >= {shift:.2f})"
        return check_of(what, ok, measured=round(start, 4) * mm,
                        expected=f"<= {contact:.4f}mm (where {b.label}'s tip line first touches it)", fix=fix)


def planar_motion(p0: Pose, p1: Pose) -> tuple[float, float, float]:
    """(turn deg, du mm, dv mm): turn about the frame's origin, then shift, taking pose p0 to p1. `turns` of a
    planetary moves the sun and each planet by it from one crank angle to the next. It moves nothing itself and
    solves no linkage: a part goes where its pose puts it (`.at(GB.planet_poses(crank)[0])`)."""
    t = p1.turn.value - p0.turn.value
    c, s = math.cos(math.radians(t)), math.sin(math.radians(t))
    u0, v0 = p0.u.value, p0.v.value
    return t, p1.u.value - (c * u0 - s * v0), p1.v.value - (s * u0 + c * v0)
