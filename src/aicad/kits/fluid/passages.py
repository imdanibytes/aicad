"""Fluid passages as declarations (the hose valve, 2026-10-28): the openings a device's fluid comes in and goes out
by, and two checks the kernel measures on the placed assembly (`aicad.kits.fluid.kernel.fluid_checks`).

`passages_ok(...)`: the space inside the assembly is the air box round it less every placed body, each opening closed by
a thin disc on its outward side; its connected pieces are the device's chambers. The openings named together in
`joined` must share one chamber (the fluid gets through), those in `apart` must not (a closed valve shuts), no
opening's chamber may be the outside air (it is sealed: every gap a seal closes is closed), and each of `vents` must
reach the outside. `moved` shifts parts first (a valve's piston onto its seat), so one build checks both states.

`walls_ok(...)`: every metal part those chambers wet, its thinnest wall between a wetted face and one in the outside
air, read as a thick cylinder (Lamé) under `pressure` and held against its material's yield over `safety`. With
`cycles=` the walls are also filled and emptied that many times (0 to `pressure`): each wall's stress times Kt (a
drilled port's, a thread root's) against its material's fatigue strength by Goodman's line (`aicad.kits.fluid.wall_notches`).

Pure Python: never imports OCP or aicad.kernel."""
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.checks import Declaration, Measured, check_part, declares
from aicad.core.graph import ModelError
from aicad.core.part import Port
from aicad.core.units import Quantity, bar, is_number, require, value_text  # noqa: F401 (bar re-exported)
from aicad.errors import caller_source
from aicad.kits.fluid.wall_notches import FATIGUE_SAFETY
from aicad.structure.fatigue import LOW, SURFACES, cycles_text

CAP = 0.5  # mm: the disc that closes an opening stands this far outside it
INSET = 0.5  # mm: and this far inside it (a mouth on a curved face is closed to a sagitta of this)
PROBE = 0.3  # mm: an opening's chamber is the one this far inside the disc


@dataclass(frozen=True)
class Opening:
    """Where fluid comes in or goes out: a frame or datum port `port` of a direct child, its origin at the opening's
    middle and its n out of the fluid, closed by a disc of diameter `d` (what the hose's washer or the tap's spout
    seals on) from `INSET` inside the mouth to `CAP` outside it; `name` names it in `joined` and `apart`."""

    port: Port
    d: Quantity
    name: str


def opening(port, d, name: str | None = None) -> Opening:
    """An opening at frame port `port` (its n pointing out of the fluid), closed by a disc of diameter `d`; named
    `name` (the port's own name by default)."""
    source = caller_source()
    if not isinstance(port, Port) or port.kind not in ("frame", "datum"):
        raise ModelError(f"an opening is at a frame port of a child (self.port(name, Datum.frame(...))), its n out of "
                         f"the fluid, got {value_text(port)}", code="bad-check-args", source=source)
    d = require(d, "length", "opening d", source)
    if not d.value > 0:
        raise ModelError(f"an opening's disc is more than 0mm across, got {d}", code="bad-check-args", source=source)
    return Opening(port, d, name if name is not None else port.name)


def _moved(moved, what: str, source) -> tuple:
    if moved is None:
        return ()
    if not isinstance(moved, dict):
        raise ModelError(f"{what} moved= is a dict of child part to (dx, dy, dz) lengths in this assembly's axes, got "
                         f"{value_text(moved)}", code="bad-check-args", source=source)
    out = []
    for part, vector in moved.items():
        check_part(part, f"{what} moved", source)
        if not (isinstance(vector, (tuple, list)) and len(vector) == 3):
            raise ModelError(f"{what} moved: a shift is three lengths (dx, dy, dz), got {value_text(vector)}",
                             code="bad-check-args", source=source)
        out.append((part, tuple(require(v, "length", f"{what} moved", source).value for v in vector)))
    from aicad.core.part import riders_on

    listed = {id(p) for p, _ in out}
    for part, shift in list(out):  # what rides on a moved part (`Assembly.ride`: its O-rings) moves with it
        for r in riders_on((part,)):
            if id(r) not in listed:
                listed.add(id(r))
                out.append((r, shift))
    return tuple(out)


def _openings(openings, what: str, source) -> tuple:
    if not openings:
        raise ModelError(f"{what} needs at least one opening, fluid.opening(port, d)", code="bad-check-args",
                         source=source)
    for o in openings:
        if not isinstance(o, Opening):
            raise ModelError(f"{what} takes fluid.opening(port, d)s, got {value_text(o)}", code="bad-check-args",
                             source=source)
    names = [o.name for o in openings]
    if len(set(names)) != len(names):
        raise ModelError(f"{what}: two openings share a name ({', '.join(names)}); name them, opening(..., name=)",
                         code="bad-check-args", source=source)
    return tuple(openings)


CHAMBERS_SECONDS = 60.0  # s: a chambers check's cost before it is first measured: one boolean of every placed body


def chambers_key(openings, moved) -> tuple:
    """What one chambers model is made of (`fluid_checks.chambers`): the openings' discs and the parts moved first. The
    checks of one key read one model (`Declaration.shares`: measured in one process, it is made once)."""
    return (tuple((o.name, id(o.port), o.d.value) for o in openings), tuple((id(p), v) for p, v in moved))


@dataclass(frozen=True, eq=False)
class Passages(Declaration):
    """`passages_ok`'s declaration. Check levels: fast classifies each opening's probe (and vent) against the placed
    bodies (one in material is blocked: real at every level); medium makes the chambers (the module's check); heavy
    adds a leak's trail as waypoints, each with the part it lies on, as the result's `measured`."""

    measured_by = Measured("aicad.kits.fluid.kernel.fluid_checks:run_passages")
    scope = "assembly"
    levels = ("fast", "medium", "heavy")
    typical_seconds: ClassVar[float] = CHAMBERS_SECONDS

    openings: tuple = ()
    joined: tuple = ()
    apart: tuple = ()
    vents: tuple = ()
    moved: tuple = field(default=(), compare=False)

    def shares(self) -> tuple:
        return ("fluid.chambers", chambers_key(self.openings, self.moved))

    def default_name(self) -> str:
        shut = " shut" if self.apart else ""
        return f"passages({', '.join(o.name for o in self.openings)}){shut}"


@dataclass(frozen=True, eq=False)
class Walls(Declaration):
    """`walls_ok`'s declaration. Check levels: medium and up (it reads the chambers' wetted faces, medium's model of
    `passages_ok`, made once for both); a fast build lists it above its level."""

    measured_by = Measured("aicad.kits.fluid.kernel.fluid_checks:run_walls")
    levels = ("medium",)
    typical_seconds: ClassVar[float] = CHAMBERS_SECONDS

    openings: tuple = ()
    pressure: Quantity | None = None
    safety: float = 4.0
    moved: tuple = field(default=(), compare=False)
    cycles: float | None = None
    surface: str = "machined"
    fatigue_safety: float = FATIGUE_SAFETY

    def shares(self) -> tuple:
        return ("fluid.chambers", chambers_key(self.openings, self.moved))

    def default_name(self) -> str:
        cycled = f", {cycles_text(self.cycles)} cycles" if self.cycles is not None else ""
        return f"walls at {self.pressure.value * 10:g}bar{cycled}"

    def facet_reads(self) -> tuple:
        """The walls' parts' `strength` at their temperatures."""
        return (("strength", None),)


@declares
def passages_ok(*openings: Opening, joined=None, apart=(), vents=(), moved=None, name: str | None = None) -> Passages:
    """The assembly's chambers (see the module): `joined`, groups of opening names that must share a chamber (all
    the openings, by default; `()` for none); `apart`, pairs that must not; `vents`, frame ports of children (their
    origin in a chamber, or 0.3mm inside a vent hole's mouth along -n) that must reach the outside air; `moved`,
    {child: (dx, dy, dz)} shifted first, what rides on each (`self.ride(ring, on=piston)`) with it. Every
    opening's chamber must be sealed from the outside."""
    source = caller_source()
    openings = _openings(openings, "passages", source)
    names = {o.name for o in openings}
    groups = (tuple(o.name for o in openings),) if joined is None else tuple(tuple(g) for g in joined)
    pairs = tuple(tuple(p) for p in apart)
    for g in (*groups, *pairs):
        bad = [n for n in g if n not in names]
        if bad:
            raise ModelError(f"passages: no opening named {', '.join(map(repr, bad))} (openings: {', '.join(names)})",
                             code="bad-check-args", source=source)
    for p in pairs:
        if len(p) != 2:
            raise ModelError(f"passages apart= takes pairs of opening names, got {value_text(p)}",
                             code="bad-check-args", source=source)
    for v in vents:
        if not isinstance(v, Port) or v.kind not in ("frame", "datum"):
            raise ModelError(f"passages vents= are frame ports of children, got {value_text(v)}",
                             code="bad-check-args", source=source)
    return Passages(openings, groups, pairs, tuple(vents), _moved(moved, "passages", source), name=name,
                    source=source)


@declares
def walls_ok(*openings: Opening, pressure, safety: float = 4.0, cycles=None, surface: str = "machined",
          fatigue_safety: float = FATIGUE_SAFETY, moved=None, name: str | None = None) -> Walls:
    """Every metal part the openings' chambers wet holds `pressure` (a stress: `15*bar`) with `safety` on its
    material's yield: its thinnest wall between a wetted face and the outside air, as a thick cylinder (Lamé's hoop
    stress at the bore, the wetted face's radius where it is a cylinder, else the part's largest wetted one).

    `cycles` (10^3 or more): the pressure also comes and goes that many times. Every wall is then read for fatigue,
    the 0-to-peak cycle's amplitude and mean (Kt sigma / 2 each) by Goodman's line against the material's
    endurance figure corrected by Marin's factors (`surface`: "machined", "ground", "hot_rolled", "as_forged"; the
    wall's thickness; tension or bending), with `fatigue_safety` (1.5): Kt 3 where a drilled port pierces the wall,
    and at a thread's root (the wetted bore's, or the outside thread's the wall comes out on) the end load's axial
    stress times the root's Kt (`fluid.wall_notches.thread_kt`)."""
    source = caller_source()
    openings = _openings(openings, "walls", source)
    pressure = require(pressure, "stress", "walls pressure", source)
    if not pressure.value > 0:
        raise ModelError(f"walls pressure is more than 0, got {pressure}", code="bad-check-args", source=source)
    if not (isinstance(safety, (int, float)) and not isinstance(safety, bool) and safety >= 1):
        raise ModelError(f"walls safety is a number, at least 1, got {value_text(safety)}", code="bad-check-args",
                         source=source)
    if cycles is not None and not (is_number(cycles) and cycles >= LOW):
        raise ModelError(f"walls cycles= is the number of times the pressure comes and goes, 10^3 or more (fewer is "
                         f"a static load: leave it out), got {value_text(cycles)}", code="bad-check-args",
                         source=source)
    if surface not in SURFACES:
        raise ModelError(f"walls surface= is one of {', '.join(SURFACES)}, got {value_text(surface)}",
                         code="bad-check-args", source=source)
    if not (isinstance(fatigue_safety, (int, float)) and not isinstance(fatigue_safety, bool)
            and fatigue_safety >= 1):
        raise ModelError(f"walls fatigue_safety is a number, at least 1, got {value_text(fatigue_safety)}",
                         code="bad-check-args", source=source)
    return Walls(openings, pressure, float(safety), _moved(moved, "walls", source),
                 None if cycles is None else float(cycles), surface, float(fatigue_safety), name=name, source=source)


# `bar` is `aicad.core.units.bar` (1 bar = 0.1MPa), re-exported for `fluid.bar`
lpm = Quantity(1e6 / 60, "L3 M0 T-1 A0")  # a litre a minute, in mm³/s
