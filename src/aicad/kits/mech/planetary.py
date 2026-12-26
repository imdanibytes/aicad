"""`Planetary` (G1 spec §2.4): a planetary gear set as one value, the agent's
entry point for a gearbox. Pure Python.

The ring is fixed, the sun is the input and the carrier is the output; the
planets are equally spaced. The rules (KHK; the research notes'
engineering_and_printing.md):

- coaxial: z_r = z_s + 2 z_p, and x_r = x_s + 2 x_p, so both meshes share
  the working pressure angle and the centre distance;
- assembly: (z_s + z_r) / N whole, so N planets can be equally spaced;
- neighbour: a planet's tip diameter under 2 a sin(pi/N), the distance
  between neighbouring planets' centres;
- ratio (Willis, ring fixed): 1 + z_r / z_s turns of the sun per turn of
  the carrier.

The ring's addendum is cut below 1.0 when the ring's tip would run inside
the planet's interference point (KHK's involute interference): to the
largest of at most 1.0 that clears it with a small margin, never under 0.6
(FreeCAD's internal addendum; below it the contact ratio falls under 1.2).
More ring shift would break x_r = x_s + 2 x_p (g1-carry, the controller's
decision after Task 4).

    opts = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, process="fdm")   # ranked, each explaining itself
    gb = mech.Planetary(sun=15, planet=18, ring=51, module=1 * mm, planets=3)
    self.sun = Sun().at(gb.sun_pose(self.crank))
    self.planets = Planet().at_each(gb.planet_poses(self.crank))
    yield from gb.checks(parts=(self.sun, self.planets, self.ring))"""
import dataclasses
import math
from dataclasses import dataclass

from aicad.checks import declares
from aicad.core.placement import Pose
from aicad.core.units import Quantity, deg, is_number, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.mesh import CONTACT_MIN, KHK_DIFFERENCE, KHK_RING_TEETH, Mesh
from aicad.checks import check_of
from aicad.kits.mech.rating import PlanetaryRating
from aicad.kits.mech.spec import MIN_TEETH, GearError, GearSpec, inv, printed
from aicad.profile import active_profile

MODULES = tuple(m * mm for m in (1.0, 1.25, 1.5, 1.75, 2.0))  # options() tries each, larger teeth print better
REPAIR = 2  # teeth: a ring or sun this near a valid set is repaired, and the repair said
SUN_FIRST = 9  # options() tries suns from here up
SUN_LAST = 40  # ... to here without fits_in (a refusal's nearest sets reach past it, round the given sun)
RING_ADDENDUM_FLOOR = 0.6  # FreeCAD's internal addendum; below it the contact ratio falls under 1.2
RING_ADDENDUM_MARGIN = 0.005  # modules the cut ring tip keeps beyond the interference point (the spline is ~0.002m)
NEAREST = 3  # sets a refusal names


def _whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _mm(value: float) -> str:
    return f"{round(value, 2):g}mm"


@dataclass(frozen=True)
class Rejected:
    """A tooth set `options()` tried and refused, with the first reason (`planet` None when the sun and ring differ
    by an odd count). `str()`: "sun 12, planet 15, ring 42 at module 1mm: 4.5:1, <reason>"."""

    sun: int
    planet: int | None
    ring: int
    module: Quantity
    ratio: float
    reason: str

    def __str__(self) -> str:
        planet = "" if self.planet is None else f", planet {self.planet}"
        return f"sun {self.sun}{planet}, ring {self.ring} at module {self.module}: {self.ratio:.3g}:1, {self.reason}"


class Options(list):
    """`Planetary.options()`'s result: the valid sets, best first, and with `explain=True` the `rejected` sets near
    the target, each with its reason. `str()` numbers the options, one summary per line, then the rejected."""

    def __init__(self, items=(), rejected=()):
        super().__init__(items)
        self.rejected: tuple[Rejected, ...] = tuple(rejected)

    def __str__(self) -> str:
        lines = [f"{i}. {gb.summary}" for i, gb in enumerate(self, 1)]
        if self.rejected:
            lines.append("rejected:")
            lines += [f"  {r}" for r in self.rejected]
        return "\n".join(lines)


COAXIAL = 0.01  # mm: `Planetary.of`'s two centre distances agree within it (a tenth of the usual backlash)


class Planetary:
    """A planetary set: sun, N equal planets, a fixed ring, one module (`Planetary.of` takes three gears of your own,
    with the planets at uneven places or a ring of other teeth, module or angle).

        gb = mech.Planetary(sun=12, planet=15, ring=42, module=1.2 * mm, planets=3)
        gb.sun, gb.planet, gb.ring                # GearSpecs: sun and planet auto-shifted, x_r = x_s + 2 x_p
        gb.sun_planet, gb.planet_ring             # Meshes
        gb.ratio, gb.centre_distance, gb.rim_d    # 4.5, 16.66mm, ...
        gb.planet_poses(self.crank)               # where the planets go at a carrier turn

    Explicit counts are validated in order: whole counts (at least 6 teeth, at
    least 1 planet); coaxial, a ring within 2 teeth of sun + 2·planet repaired
    to it; assembly, the sun moved by up to 2 teeth (the ring following) so
    (sun + ring)/N is whole; neighbour, refused when the planets clash. Each
    repair is said in `changes`; a refusal (`bad-gear`) names the nearest
    valid sets."""

    _ring_addendum_needed: float | None = None  # a set from counts: the ring addendum its planets clear

    def __init__(self, sun, planet, ring, module, planets, *, pressure_angle=20 * deg, backlash=None,
                 ring_wall=2.4 * mm):
        source = caller_source()
        for name, count, least in (("sun", sun, MIN_TEETH), ("planet", planet, MIN_TEETH), ("ring", ring, MIN_TEETH),
                                   ("planets", planets, 1)):
            if not _whole(count) or count < least:
                what = "a whole number of planets, at least 1" if name == "planets" else (
                    f"a whole number of teeth, at least {MIN_TEETH}")
                raise GearError(f"Planetary {name} must be {what}, got {value_text(count)}", source=source)
        _check_lengths(module, ring_wall, source)
        given = (sun, planet, ring)
        changes = []

        def refuse(message: str, at: int = planets):  # after a repair, the refusal says which counts it judged
            done = f"after {'; '.join(changes)}: " if changes else ""
            raise GearError(f"{done}{message}; {_nearest(given, module, at, pressure_angle, backlash, ring_wall)}",
                            source=source)

        want = sun + 2 * planet
        if ring != want:
            if abs(ring - want) > REPAIR:
                refuse(f"ring {ring} is {abs(ring - want)} teeth off sun + 2·planet = {want}: the planets must reach "
                       f"both the sun and the ring, so give ring={want}")
            changes.append(f"ring {ring} -> {want} so ring = sun + 2·planet (the planets reach both)")
            ring = want
        if (sun + ring) % planets:
            original = 1 + given[2] / given[0]
            moves = [d for d in range(-REPAIR, REPAIR + 1)
                     if sun + d >= MIN_TEETH and (2 * (sun + d) + 2 * planet) % planets == 0]
            if not moves:
                refuse(f"(sun + ring)/{planets} = ({sun} + {ring})/{planets} is not whole, so {planets} planets "
                       f"cannot be equally spaced, and no sun within {REPAIR} teeth makes it whole")
            d = min(moves, key=lambda d: (abs(d), abs(1 + (sun + d + 2 * planet) / (sun + d) - original)))
            changes.append(f"sun {sun} -> {sun + d} and ring {ring} -> {ring + d} so (sun + ring)/{planets} is whole")
            sun, ring = sun + d, ring + d
        self._setup(sun, planet, ring, module, planets, pressure_angle, backlash, ring_wall, None)
        clash, fewer = self._clash_and_fewer()
        if clash is not None:
            refuse(clash, fewer or planets)  # the nearest sets at the planet count it suggests
        self.changes = tuple(changes)

    @classmethod
    def of(cls, sun: GearSpec, planet: GearSpec, ring: GearSpec, *, planets=None, steps=None, ring_wall=2.4 * mm
           ) -> "Planetary":
        """A set from three spur gears of your own, nothing repaired: the ring may have more or fewer teeth than
        sun + 2·planet, its shift (and its own module and angle, at one base pitch) making up the difference. `planets`
        evenly spaced, or `steps`, the tooth steps of 360deg/(sun + ring) from each planet to the next, all round:

            mech.Planetary.of(sun, planet, ring, steps=(31, 32, 31, 32))

        `bad-gear` where the ring's shift does not put the planets at the sun's centre distance (it names the shift that
        does), the steps do not go once round, or neighbours clash."""
        source = caller_source()
        for name, spec, inside in (("sun", sun, False), ("planet", planet, False), ("ring", ring, True)):
            if not isinstance(spec, GearSpec) or spec.internal != inside or spec.helical:
                raise GearError(f"Planetary.of {name} is a spur {'internal' if inside else 'external'} GearSpec, got "
                                f"{value_text(spec)}", source=source)
        _check_lengths(sun.module, ring_wall, source)
        whole = sun.teeth + ring.teeth
        if (planets is None) == (steps is None):
            raise GearError("Planetary.of takes planets= (evenly spaced) or steps= (the tooth steps between them), one "
                            "of them", source=source)
        if steps is None:
            if not _whole(planets) or planets < 1:
                raise GearError(f"Planetary.of planets is a whole number, at least 1, got {value_text(planets)}",
                                source=source)
            if whole % planets:
                at = [i * whole // planets for i in range(planets + 1)]
                near = tuple(q - p for p, q in zip(at, at[1:]))
                raise GearError(f"{planets} planets cannot be evenly spaced: (sun + ring)/{planets} = {whole}/{planets} "
                                f"is not whole. The nearest places that assemble: steps={near}", source=source)
            steps = (whole // planets,) * planets
        elif not (isinstance(steps, (tuple, list)) and steps and all(_whole(k) and k > 0 for k in steps)
                  and sum(steps) == whole):
            raise GearError(f"Planetary.of steps are whole numbers over 0 that add up to sun + ring = {whole}, got "
                            f"{value_text(steps)}", source=source)
        gb = cls.__new__(cls)
        try:
            gb._hold(sun, planet, ring, tuple(steps), ring_wall, None)
        except GearError as exc:
            raise GearError(exc.message, source=source) from None
        apart = gb.planet_ring.centre_distance.value - gb.sun_planet.centre_distance.value
        if abs(apart) > COAXIAL:
            raise GearError(f"the ring holds the planets {gb.planet_ring.centre_distance} from its centre and the sun "
                            f"{gb.sun_planet.centre_distance}: {gb._ring_shift_fix()}", source=source)
        clash = gb._clash()
        if clash is not None:
            raise GearError(clash, source=source)
        gb.changes = ()
        return gb

    def _ring_shift_fix(self) -> str:
        """The ring shift that puts its planets at the sun's centre distance."""
        planet, ring = self.planet, self.ring
        cos = (ring.radii()[1] - planet.radii()[1]) / self.sun_planet.centre_distance.value
        if not 0 < cos < 1:
            return "no shift of this ring meets it: more or fewer ring teeth"
        a = math.radians(ring.pressure_angle.value)
        shift = planet.shift_at(ring.pressure_angle) + (inv(math.acos(cos)) - inv(a)) * (
            ring.teeth - planet.teeth) / (2 * math.tan(a))
        return f"give the ring shift={shift:.4f}"

    @classmethod
    def _make(cls, z_s: int, z_p: int, z_r: int, module: Quantity, planets: int, pressure_angle, backlash,
              ring_wall: Quantity, target: float | None) -> "Planetary":
        """A set from counts already coaxial and assembled, no repair (`options()`); `GearError` from a spec."""
        gb = cls.__new__(cls)
        gb._setup(z_s, z_p, z_r, module, planets, pressure_angle, backlash, ring_wall, target)
        gb.changes = ()
        return gb

    def _setup(self, z_s, z_p, z_r, module, planets, pressure_angle, backlash, ring_wall, target) -> None:
        sun = GearSpec(z_s, module, pressure_angle, backlash=backlash)
        self.module, self.planet = module, GearSpec(z_p, module, pressure_angle, backlash=backlash)
        x_r = sun.shift + 2 * self.planet.shift
        self._ring_addendum_needed = self._ring_addendum(z_r, x_r, pressure_angle, backlash)
        addendum = min(1.0, max(RING_ADDENDUM_FLOOR, self._ring_addendum_needed))
        ring = GearSpec(z_r, module, pressure_angle, shift=x_r, backlash=backlash, internal=True, addendum=addendum)
        self._hold(sun, self.planet, ring, ((z_s + z_r) // planets,) * planets, ring_wall, target)

    def _hold(self, sun, planet, ring, steps: tuple[int, ...], ring_wall, target) -> None:
        """The set's own: its three specs, their meshes and the tooth steps between its planets."""
        self.sun, self.planet, self.ring, self.steps, self.planets = sun, planet, ring, steps, len(steps)
        self.module, self.ring_wall, self.target = sun.module, ring_wall, target
        self.sun_planet, self.planet_ring = Mesh(sun, planet), Mesh(planet, ring)

    def _ring_addendum(self, z_r: int, x_r: float, pressure_angle, backlash) -> float:
        """The largest ring addendum, in 0.01 steps and at most 1.0, whose tip clears the planet's interference
        point (where the line of action touches the planet's base circle) by `RING_ADDENDUM_MARGIN` modules: from
        `Mesh.addendum_for_tip()` of a trial ring. The point does not move with the addendum, so the trial is made
        at `RING_ADDENDUM_FLOOR`, which any ring this set can take also passes the spec's refusals at. Under the
        floor when the floor does not clear it."""
        trial = GearSpec(z_r, self.module, pressure_angle, shift=x_r, backlash=backlash, internal=True,
                         addendum=RING_ADDENDUM_FLOOR)
        reach = Mesh(self.planet, trial).addendum_for_tip()
        return min(1.0, math.floor((reach - RING_ADDENDUM_MARGIN) * 100 + 1e-9) / 100)

    # --- the set's numbers ----------------------------------------------------------------

    @property
    def ratio(self) -> float:
        """Turns of the sun per turn of the carrier, the ring fixed: 1 + z_r / z_s."""
        return 1 + self.ring.teeth / self.sun.teeth

    @property
    def _even(self) -> bool:
        return len(set(self.steps)) == 1

    @property
    def mesh_period(self) -> Quantity:
        """The carrier's turn after which every tooth is where it was: 360deg / z_r."""
        return 360 / self.ring.teeth * deg

    @property
    def centre_distance(self) -> Quantity:
        """The sun's centre to each planet's (both meshes share it)."""
        return self.sun_planet.centre_distance

    @property
    def rim_d(self) -> Quantity:
        """The ring's outside: its root diameter and a `ring_wall` each side."""
        return self.ring.root_d + 2 * self.ring_wall

    def _top_lands(self) -> list[tuple[str, float]]:
        return [(name, spec.top_land.value) for name, spec in (("sun", self.sun), ("planet", self.planet),
                                                                ("ring", self.ring))]

    @property
    def summary(self) -> str:
        """One line: the counts, the ratio (and its error against `options()`'s target), the rim, both contact
        ratios, the smallest top land, and the ring's addendum when cut."""
        ratio = f"{self.ratio:.3g}:1"
        if self.target is not None:
            ratio += f" ({(self.ratio - self.target) / self.target * 100:+.1f}% of {self.target:g})"
        land = min(v for _, v in self._top_lands())
        text = (f"sun {self.sun.teeth}, planet {self.planet.teeth} ×{self.planets}, ring {self.ring.teeth}, module "
                f"{self.module}: {ratio}, rim {_mm(self.rim_d.value)}, contact {self.sun_planet.contact_ratio:.3g} "
                f"sun-planet / {self.planet_ring.contact_ratio:.3g} planet-ring, smallest top land {_mm(land)}")
        if not self._even:
            text += f", tooth steps {'/'.join(map(str, self.steps))}"
        if self.ring.addendum < 1.0 and self._ring_addendum_needed is not None:
            text += f", ring addendum {self.ring.addendum:.2f} (internal interference)"
        return text

    def __str__(self) -> str:
        return self.summary

    def __repr__(self) -> str:
        return f"Planetary({self.summary})"

    # --- poses (Willis, the ring fixed) ---------------------------------------------------

    def _crank(self, crank, n, what: str) -> tuple[float, Quantity]:
        source = caller_source()
        c = math.radians(require(crank, "angle", f"Planetary.{what} crank", source).value)
        return c, require(n, "length", f"Planetary.{what} n", source)

    def sun_pose(self, crank=0 * deg, n=0 * mm) -> Pose:
        """The sun at the centre, turned pi(z_p - 1)/z_s + c(1 + z_r/z_s) at carrier turn c: its tooth meets
        planet 0's space."""
        c, n = self._crank(crank, n, "sun_pose")
        zs, zp, zr = self.sun.teeth, self.planet.teeth, self.ring.teeth
        turn = math.pi * (zp - 1) / zs + c * (1 + zr / zs)
        return Pose(0 * mm, 0 * mm, n, (math.degrees(turn) % 360) * deg)

    def planet_poses(self, crank=0 * deg, n=0 * mm) -> list[Pose]:
        """Planet i at the centre distance in its direction (`steps` of 2 pi / (z_s + z_r) from planet 0's: 2 pi i / N
        when even) + c, turned that direction times (1 - z_r/z_p)."""
        c, n = self._crank(crank, n, "planet_poses")
        a, zp, zr = self.centre_distance.value, self.planet.teeth, self.ring.teeth
        out = []
        for i in range(self.planets):
            if self._even:
                theta = 2 * math.pi * i / self.planets + c
            else:
                theta = 2 * math.pi * sum(self.steps[:i]) / sum(self.steps) + c
            out.append(Pose(a * math.cos(theta) * mm, a * math.sin(theta) * mm, n,
                            (math.degrees(theta * (1 - zr / zp)) % 360) * deg))
        return out

    def ring_pose(self, n=0 * mm) -> Pose:
        """The ring, fixed: turn 0 (a space on +u)."""
        _, n = self._crank(0 * deg, n, "ring_pose")
        return Pose(0 * mm, 0 * mm, n, 0 * deg)

    def carrier_pose(self, crank=0 * deg, n=0 * mm) -> Pose:
        """The carrier, turned c: planet 0's centre on its +u."""
        c, n = self._crank(crank, n, "carrier_pose")
        return Pose(0 * mm, 0 * mm, n, (math.degrees(c) % 360) * deg)

    # --- strength -------------------------------------------------------------------------

    def rating(self, *, torque, speed, width, **options) -> PlanetaryRating:
        """The set's strength (ISO 6336), the ring held and the sun driven with `torque` at `speed` over a face `width`:
        a `PlanetaryRating`, the ring's rim its `ring_wall`. `options` are `PlanetaryRating`'s: `material`,
        `load_sharing`, `planet_rim`, `application`, `accuracy`, ..."""
        return PlanetaryRating(self.sun_planet, self.planet_ring, planets=self.planets, torque=torque, speed=speed,
                               width=width, **{"ring_rim": self.ring_wall, **options})

    # --- checks ---------------------------------------------------------------------------

    def _span(self) -> tuple[float, float]:
        """(a planet's tip diameter, the distance between the nearest two planets' centres) in mm."""
        share = 1 / self.planets if self._even else min(self.steps) / sum(self.steps)
        gap = math.inf if self.planets == 1 else 2 * self.centre_distance.value * math.sin(math.pi * share)
        return self.planet.tip_d.value, gap

    def _clash(self) -> str | None:
        """The neighbour rule's refusal, naming the most planets that fit (and assemble), or None."""
        return self._clash_and_fewer()[0]

    def _clash_and_fewer(self) -> tuple[str | None, int | None]:
        """(the neighbour rule's refusal, the most planets under `planets` that fit and assemble), or (None, None)
        when the planets clear each other."""
        tips, gap = self._span()
        if tips < gap:
            return None, None
        zs, zr = self.sun.teeth, self.ring.teeth
        fits = [k for k in range(self.planets - 1, 1, -1)
                if tips < 2 * self.centre_distance.value * math.sin(math.pi / k) and (zs + zr) % k == 0]
        fewer = f"use {fits[0]} planets" if fits else "use fewer planets"
        return (f"planets clash: each planet's tips span {_mm(tips)}, but neighbours' centres are {_mm(gap)} apart; "
                f"{fewer}, a larger sun or smaller planets"), (fits[0] if fits else None)

    @declares(many=True)  # a refusal fails these checks only, as every check function's does
    def checks(self, name: str | None = None, *, parts=None, process=None):
        """Every spec's checks (sun, planet, ring), each by the process its gear is made by, both meshes' pair checks,
        then the set's: coaxial, assembly, neighbour, and the repairs made (a passing check whose note lists them, only
        when there are some). `parts=` the sun's, a planet's and the ring's parts (each its own process), or
        `process=`, a kind for all three or one each; one of them is required (`spec.printed`)."""
        yield from self._checks(name, printed("Planetary.checks", ("sun", "planet", "ring"), None, parts, process))

    def _checks(self, name: str | None, fdm: tuple[bool, bool, bool]):
        """`checks()` with whether the sun, the planets and the ring are extruded prints (`fdm`) known."""
        base = name or "planetary"
        cut_ring = self.ring.addendum < 1.0 and self._ring_addendum_needed is not None
        yield from self.sun._checks(f"{base} sun", fdm[0])
        yield from self.planet._checks(f"{base} planet", fdm[1])
        yield from self.ring._checks(f"{base} ring", fdm[2])
        yield from self.sun_planet._pair_checks(f"{base} sun-planet", fdm[:2])
        for check in self.planet_ring._pair_checks(f"{base} planet-ring", fdm[1:]):
            if cut_ring and "involute interference" in check.label:
                # an agent reading only the checks learns the ring's tooth was shortened
                cut = f"ring addendum cut to {self.ring.addendum:.2f} (internal interference)"
                check = dataclasses.replace(check, note=f"{cut}; {check.note}" if check.note else cut)
            yield check
        zs, zp, zr, k = self.sun.teeth, self.planet.teeth, self.ring.teeth, self.planets
        if zr == zs + 2 * zp:
            yield check_of(f"{base}: coaxial (ring = sun + 2·planet)", True, measured=zr,
                           expected=f"{zs} + 2·{zp} = {zs + 2 * zp}")
        else:  # `of()` refused a ring that does not meet it
            yield check_of(f"{base}: coaxial (one centre distance)", True, measured=self.planet_ring.centre_distance,
                           expected=f"{self.centre_distance}, the sun's: the ring's shift makes up "
                                    f"{zr - zs - 2 * zp:+d} teeth")
        if self._even:
            yield check_of(f"{base}: assembly ((sun + ring)/{k} whole)", True,
                           measured=f"({zs} + {zr})/{k} = {(zs + zr) / k:g}", expected="a whole number")
        else:
            yield check_of(f"{base}: assembly (whole tooth steps round)", True, measured=str(self.steps),
                           expected=f"whole steps, {zs + zr} in all")
        tips, gap = self._span()
        yield check_of(f"{base}: neighbour (planets clear each other)", tips < gap, measured=round(tips, 3) * mm,
                       expected="any" if k == 1 else f"< {gap:.3f}mm (neighbouring planets' centres)",
                       fix=self._clash())
        if self.changes:
            yield check_of(f"{base}: repairs", True, note="; ".join(self.changes))

    # --- options --------------------------------------------------------------------------

    def _fault(self, fits_in: Quantity | None, min_land: Quantity, from_profile: bool,
               fdm: tuple[bool, bool, bool]) -> str | None:
        """The first rejection reason after the counts' own rules (parity, planet size, assembly) and the specs'
        refusals: neighbour, the ring's addendum, top land, KHK's unshifted ring, the envelope, the contact ratio,
        then any failing check, each gear's by whether it is an extruded print (`fdm`: sun, planet, ring)."""
        clash = self._clash()
        if clash is not None:
            return clash
        if self._ring_addendum_needed < RING_ADDENDUM_FLOOR:
            return (f"the ring's tips sit inside the planet's interference point (involute interference): they "
                    f"clear it only at addendum {self._ring_addendum_needed:.2f}, under {RING_ADDENDUM_FLOOR}")
        name, land = min(self._top_lands(), key=lambda t: t[1])
        if land <= 0:
            spec = getattr(self, name)
            return f"the {name}'s teeth are pointed after the {spec.backlash} backlash (no top land)"
        if land < min_land.value:
            why = " (one extrusion width, typical)" if from_profile else ""
            return f"the {name}'s top land {_mm(land)} is under {min_land}{why}"
        zp, zr = self.planet.teeth, self.ring.teeth
        if self.sun.pressure_angle.value == 20 and self.sun.shift == 0 and self.planet.shift == 0 and (
                zr <= KHK_RING_TEETH or zr - zp <= KHK_DIFFERENCE):
            return (f"an unshifted 20deg ring needs more than {KHK_RING_TEETH} teeth and more than {KHK_DIFFERENCE} "
                    f"over its planet (KHK)")
        if fits_in is not None and self.rim_d.value > fits_in.value:
            return f"rim {_mm(self.rim_d.value)} is wider than fits_in {fits_in}"
        # planet-ring first: the one the ring's addendum cut lowers
        for pair, mesh in (("planet-ring", self.planet_ring), ("sun-planet", self.sun_planet)):
            eps = mesh.contact_ratio
            if eps < CONTACT_MIN:
                cut = (f" (ring addendum {self.ring.addendum:.2f}, cut for internal interference)"
                       if pair == "planet-ring" and self.ring.addendum < 1.0 else "")
                return f"{pair} contact ratio {eps:.3g} is under {CONTACT_MIN}{cut}"
        failed = next((c for c in self._checks(None, fdm) if not c.ok), None)
        if failed is not None:
            return f"fails {failed.label}" + (f": {failed.fix}" if failed.fix else "")
        return None

    def _rank(self) -> tuple:
        """Ratio error, then module (larger first: bigger teeth print better), then rim (smaller first: without
        fits_in the largest set would otherwise win on contact ratio), then the smaller contact ratio and the
        smallest top land (larger first)."""
        error = 0.0 if self.target is None else abs(self.ratio - self.target) / self.target
        return (round(error, 9), -self.module.value, round(self.rim_d.value, 6),
                -min(self.sun_planet.contact_ratio, self.planet_ring.contact_ratio),
                -min(v for _, v in self._top_lands()))

    @classmethod
    def options(cls, ratio, planets, fits_in=None, *, ring_wall=2.4 * mm, ratio_tol=0.05, modules=MODULES,
                pressure_angle=20 * deg, backlash=None, min_top_land=None, explain=False, process) -> Options:
        """The valid tooth sets for `ratio` (within `ratio_tol`, a share) with `planets` planets, each module in
        `modules`, suns from 9 teeth (to 40 without `fits_in`), the rim (`rim_d`) inside `fits_in` when given;
        ranked by ratio error, then module (larger first), then rim (smaller first), then the smaller contact
        ratio (larger first), then the smallest top land (larger first). Each explains itself (`summary`);
        `explain=True` also fills `rejected`. None valid is `bad-gear`, naming the nearest failures. `min_top_land`
        None is the active profile's nozzle (one extrusion width, typical); the backlash None is the project's
        `[fits] gear_backlash`, as the specs read it. `process` (required: a search has no part to read it from) is
        the process the gears will be made by, a kind for all three or one each (sun, planet, ring), as `checks()`
        takes it: an FDM gear is held to the nozzle (its top land, `min_top_land` no lower)."""
        source = caller_source()
        fdm = printed("Planetary.options", ("sun", "planet", "ring"), None, None, process)
        if not (is_number(ratio) and ratio > 2):
            raise GearError(f"Planetary.options ratio must be a number above 2 (the ring is larger than the sun, so "
                            f"1 + ring/sun > 2), got {value_text(ratio)}", source=source)
        if not _whole(planets) or planets < 1:
            raise GearError(f"Planetary.options planets must be a whole number, at least 1, got "
                            f"{value_text(planets)}", source=source)
        if not (isinstance(ratio_tol, (int, float)) and not isinstance(ratio_tol, bool) and 0 <= ratio_tol < 1):
            raise GearError(f"Planetary.options ratio_tol must be a share from 0 to under 1, like 0.05 (5%), got "
                            f"{value_text(ratio_tol)}", source=source)
        modules = tuple(modules) if isinstance(modules, (list, tuple)) else None
        if not modules:
            raise GearError("Planetary.options modules must be a non-empty list of lengths like (1*mm, 1.5*mm)",
                            source=source)
        for m in modules:
            require(m, "length", "Planetary.options module", source)
            if m.value <= 0:
                raise GearError(f"Planetary.options modules must be more than 0mm, got {m}", source=source)
        _check_lengths(modules[0], ring_wall, source)
        if fits_in is not None:
            require(fits_in, "length", "Planetary.options fits_in", source)
        from_profile = min_top_land is None
        profile = active_profile()
        nozzle = profile.settings("fdm").nozzle
        if from_profile:
            min_top_land = nozzle
        require(min_top_land, "length", "Planetary.options min_top_land", source)
        if any(fdm) and min_top_land.value < nozzle.value:
            # GearSpec's top land check holds an FDM land to the nozzle: a lower floor here would be overridden
            raise GearError(f"min_top_land {min_top_land} is under the FDM nozzle {nozzle}, which sets the "
                            f"floor for printed teeth; set a smaller [fdm] nozzle in project.toml to go lower",
                            source=source)
        GearSpec(20, modules[0], pressure_angle, backlash=backlash)  # the pressure angle and backlash, refused here
        good, rejected, smallest = cls._search(ratio, planets, fits_in, ring_wall, ratio_tol, modules, pressure_angle,
                                               backlash, min_top_land, from_profile, SUN_LAST, fdm)
        if not good:
            raise GearError(_none_message(ratio, ratio_tol, planets, fits_in, rejected, smallest, from_profile),
                            source=source)
        return Options(good, rejected if explain else ())

    @classmethod
    def _search(cls, ratio, planets, fits_in, ring_wall, ratio_tol, modules, pressure_angle, backlash, min_top_land,
                from_profile, sun_last, fdm) -> tuple[list, list, tuple | None]:
        """(the valid sets ranked, the rejected sorted by ratio error, the smallest bound when even the first sun
        is too wide) for arguments `options()` has checked; suns to `sun_last` without `fits_in`."""
        lo, hi = ratio * (1 - ratio_tol), ratio * (1 + ratio_tol)
        good, rejected, smallest = [], [], None
        for m in modules:
            for zs in range(SUN_FIRST, sun_last + 1 if fits_in is None else 10 ** 6):
                first = math.ceil(zs * (lo - 1) - 1e-9)
                bound = (first + 2.5) * m.value + 2 * ring_wall.value
                if fits_in is not None and bound > fits_in.value:
                    if zs == SUN_FIRST and (smallest is None or bound < smallest[0]):
                        smallest = (bound, zs, first, m)
                    break
                for zr in range(first, math.floor(zs * (hi - 1) + 1e-9) + 1):
                    r = 1 + zr / zs
                    reason, gb = cls._try(zs, zr, m, planets, pressure_angle, backlash, ring_wall, ratio, fits_in,
                                          min_top_land, from_profile, fdm)
                    if reason is None:
                        good.append(gb)
                    else:
                        zp = (zr - zs) // 2 if (zr - zs) % 2 == 0 else None
                        rejected.append(Rejected(zs, zp, zr, m, r, reason))
        rejected.sort(key=lambda j: (round(abs(j.ratio - ratio) / ratio, 9), j.module.value))
        good.sort(key=cls._rank)
        return good, rejected, smallest

    @classmethod
    def _try(cls, zs, zr, m, planets, pressure_angle, backlash, ring_wall, target, fits_in, min_land,
             from_profile, fdm) -> tuple[str | None, "Planetary | None"]:
        """(None, the set) when sun zs and ring zr make a valid set, else (the first reason, None)."""
        if (zr - zs) % 2:
            return "sun and ring differ by an odd count: no whole planet", None
        zp = (zr - zs) // 2
        if zp < MIN_TEETH:
            return f"a planet of {zp} teeth is under {MIN_TEETH}", None
        if (zs + zr) % planets:
            return (f"(sun + ring)/{planets} is not whole: the planets cannot be equally spaced"), None
        try:
            gb = cls._make(zs, zp, zr, m, planets, pressure_angle, backlash, ring_wall, target)
        except GearError as exc:
            return exc.message, None
        reason = gb._fault(fits_in, min_land, from_profile, fdm)
        return (reason, None) if reason is not None else (None, gb)


def _check_lengths(module, ring_wall, source) -> None:
    require(module, "length", "Planetary module", source)
    if module.value <= 0:
        raise GearError(f"Planetary module must be more than 0mm, got {module}: give a module like 1.5*mm",
                        source=source)
    require(ring_wall, "length", "Planetary ring_wall", source)
    if ring_wall.value < 0:
        raise GearError(f"Planetary ring_wall must be 0mm or more, got {ring_wall}", source=source)


def _nearest(given: tuple[int, int, int], module, planets, pressure_angle, backlash, ring_wall) -> str:
    """A refusal's tail: up to `NEAREST` valid sets at this module within 10% of the ratio the given sun and planet
    imply, nearest the given counts first (|d sun| + |d planet|, then |d ring|, then the ratio error)."""
    sun, planet, ring = given
    target = 1 + (sun + 2 * planet) / sun
    nozzle = active_profile().settings("fdm").nozzle  # options()' own floor: one extrusion width
    # searched as printed gears, at the nozzle's floor: a set it holds to the nozzle passes every gear's checks made any
    # way (the top land is the one check a process changes, and min_land holds it first), so the sets are the same
    found, _, _ = Planetary._search(target, planets, None, ring_wall, 0.1, (module,), pressure_angle, backlash, nozzle,
                                    True, max(SUN_LAST, sun + 2 * REPAIR), (True, True, True))
    if not found:
        return f"none within 10% at module {module}"
    found = sorted(found, key=lambda gb: (abs(gb.sun.teeth - sun) + abs(gb.planet.teeth - planet),
                                          abs(gb.ring.teeth - ring), abs(gb.ratio - target)))
    return "nearest valid: " + "; ".join(gb.summary for gb in found[:NEAREST])


def _none_message(ratio, tol, planets, fits_in, rejected, smallest, from_profile=True) -> str:
    inside = f" inside fits_in {fits_in}" if fits_in is not None else ""
    head = f"no tooth set gives {ratio:g}:1 ±{tol * 100:g}% with {planets} planet{'s' if planets != 1 else ''}{inside}"
    # the nearest that fail on design (a whole, assembling set), else any
    real = [r for r in rejected if r.planet is not None and r.planet >= MIN_TEETH and "is not whole" not in r.reason]
    near = (real or rejected)[:NEAREST]
    if near:
        tail = "; ".join(str(r) for r in near)
    elif smallest is not None:
        bound, zs, zr, m = smallest
        tail = f"the smallest, sun {zs} and ring {zr} at module {m}, needs a rim of about {_mm(bound)}"
    else:
        tail = "none"
    return f"{head}; the nearest fail: {tail}; {_none_fix(near, smallest, fits_in, from_profile)}"


def _none_fix(near: list, smallest, fits_in, from_profile: bool) -> str:
    """The no-survivor refusal's fix, by why the nearest sets fail: a top land (a smaller module would shrink it
    further: room for a larger module, less backlash, a smaller nozzle or min_top_land), the envelope (a wider
    fits_in, or a smaller module), else the ratio's tolerance or other modules."""
    land = any("top land" in r.reason or "pointed" in r.reason for r in near)
    envelope = any("wider than fits_in" in r.reason for r in near) or (not near and smallest is not None)
    fixes = []
    if land:
        larger = "a wider fits_in, for a larger module" if fits_in is not None else "a larger module (modules=)"
        floor = "a smaller [fdm] nozzle" if from_profile else "a smaller min_top_land"
        fixes.append(f"{'for the top land: ' if envelope else ''}{larger} (bigger teeth keep wider top lands), less "
                     f"backlash ([fits] gear_backlash, or backlash=), or {floor}")
    if envelope:
        fixes.append(f"{'for the rim: ' if land else ''}widen fits_in or ratio_tol, or allow a smaller module")
    if not fixes:
        fixes.append("widen fits_in or ratio_tol, or try other modules" if fits_in is not None else
                     "widen ratio_tol, or try other modules")
    return "; ".join(fixes)
