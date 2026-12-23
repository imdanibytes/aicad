"""What a metal bears of a stress that comes and goes, by hand: its fatigue strength at a number of cycles and Goodman's
line, for every check that reads one (a pressure-cycled wall, a stress solved over a mesh).

A metal's own figures are its material's (`aicad.materials`): `endurance_strength`, what a polished specimen bears fully
reversed, `endurance_cycles`, the cycles that is at, and `ultimate_strength`; a project gives its own in
[materials.<name>]. Marin's surface, size (in bending; none in tension) and load factors lower it, on Basquin's line from
f Sut at 10^3 cycles (f 0.9 in bending, 0.75 in tension) down to it at its knee, and flat past it. A steel's knee is 10^6;
brass and aluminium have none, and are held flat past the cycles their figure is quoted at (10^8, 5 x 10^8).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad import materials as registry
from aicad.core.sources import Source
from aicad.process import active_project

SHIGLEY = Source("Shigley's Mechanical Engineering Design (Budynas, Nisbett), ch. 6", "Se' = 0.5 Sut for steels; "
                 "Marin's ka = a Sut^b (ground 1.58, -0.085; machined or cold-drawn 4.51, -0.265; hot-rolled 57.7, "
                 "-0.718; as-forged 272, -0.995; MPa), kb = 1.24 d^-0.107 (2.79 to 51mm) and 1.51 d^-0.157 (51 to "
                 "254mm), d_e = 0.808 sqrt(h b) for a rectangle, kc 1 bending and 0.85 axial; f 0.9 at 10^3 cycles in "
                 "bending (Juvinall's 0.75 axially); "
                 "Goodman's 1/n = sigma_a / Se + sigma_m / Sut", "typical",
                 note="from memory, unread (the cloud network blocks the book's publishers). kb is held at 1 or under "
                      "(the formula credits a wire under 7.62mm: aicad does not)")
SURFACES = {"ground": (1.58, -0.085), "machined": (4.51, -0.265), "hot_rolled": (57.7, -0.718),
            "as_forged": (272.0, -0.995)}  # Marin's ka = a Sut^b (MPa), Shigley
LOW = 1e3  # cycles: Basquin's line starts here, at F_LOW x Sut; fewer are low-cycle fatigue, a static check's
F_LOW = {"bending": 0.9, "tension": 0.75}  # f at 10^3 cycles: 0.9 is a bending figure (Shigley), 0.75 axial
KC = {"tension": 0.85, "bending": 1.0}  # Marin's load factor: a hoop or an end load is tension, a plate bends


@dataclass(frozen=True)
class FatigueFigures:
    """A metal's: `endurance` (MPa), polished and fully reversed, at `knee` cycles, and its `ultimate` strength (MPa)."""

    endurance: float
    knee: float
    ultimate: float


def metal(material: str) -> FatigueFigures | None:
    """`material`'s own figures, the active project's first; None where any is lacking."""
    got = [registry.value(material, name, project=active_project())
           for name in ("endurance_strength", "endurance_cycles", "ultimate_strength")]
    return None if any(v is None or v.number is None for v in got) else FatigueFigures(*(float(v.number) for v in got))


def surface_factor(surface: str, sut: float) -> float:
    """Marin's ka for a `surface` ("ground", "machined", "hot_rolled", "as_forged") of a metal of ultimate `sut`
    (MPa), at most 1."""
    a, b = SURFACES[surface]
    return min(a * sut ** b, 1.0)


def size_factor(t: float) -> float:
    """Marin's kb for a wall `t` (mm) thick: Shigley's for the equivalent diameter of a t x t section, 0.808 t; at
    most 1 (no credit for a thin wall)."""
    d = 0.808 * t
    if d <= 51:
        kb = 1.24 * d ** -0.107 if d > 0 else 1.0
    else:
        kb = 1.51 * d ** -0.157
    return min(kb, 1.0)


def fatigue_strength(material: str, cycles: float, *, surface: str = "machined", t: float = 1.0,
                     load: str = "tension") -> float:
    """The fully reversed fatigue strength (MPa) of `material` at `cycles`: its endurance figure
    (`metal`) times ka kb kc
    (`surface`; kb for a wall `t` thick when its `load` is "bending", 1 in "tension", which has no stress gradient
    for a size to act on (Shigley); kc), on Basquin's line (log-log) from f Sut at 10^3 cycles (`F_LOW`: 0.9
    bending, 0.75 tension) to it at the figure's knee, flat past it (brass and aluminium, which have no knee, past
    the cycles their figure is quoted at)."""
    found = metal(material)
    if found is None:
        raise KeyError(f"no endurance_strength for {material!r}")  # builtin-ok: its caller asked `metal` first
    se0, knee, sut = found.endurance, found.knee, found.ultimate
    se = se0 * surface_factor(surface, sut) * (size_factor(t) if load == "bending" else 1.0) * KC[load]
    if cycles >= knee:
        return se
    hi = F_LOW[load] * sut
    share = (math.log10(max(cycles, LOW)) - math.log10(LOW)) / (math.log10(knee) - math.log10(LOW))
    return 10 ** (math.log10(hi) + share * (math.log10(se) - math.log10(hi)))


def goodman_safety(amplitude: float, mean: float, strength: float, ultimate: float) -> float:
    """Goodman's safety n: 1/n = amplitude / strength + mean / ultimate (MPa); infinite with no stress."""
    load = amplitude / strength + mean / ultimate
    return math.inf if load <= 0 else 1 / load


def cycles_text(cycles: float) -> str:
    """`10^6` for a power of ten, else the number to three figures."""
    e = math.log10(cycles)
    return f"10^{round(e)}" if abs(e - round(e)) < 1e-9 else f"{cycles:.3g}"
