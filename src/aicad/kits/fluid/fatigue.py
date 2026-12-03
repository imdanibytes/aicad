"""Pressure-cycled walls' fatigue by hand (loads and structural checks, 2026-10-28): what `fluid.walls_ok(...,
cycles=)` reads at each wetted wall, the kernel measuring the walls (`aicad.kits.fluid.kernel.fluid_checks`).

A wall filled and emptied `cycles` times sees its stress go from 0 to its peak sigma and back: an amplitude and a mean
of Kt sigma / 2 each. Kt is 1 on a plain wall, `PORT_KT` where a drilled hole pierces it (a cross-bore in a turned
bore, a hole through a flat wall: Peterson) and `thread_kt` at a thread's root (from the root radius). The amplitude
is held against the fatigue strength at `cycles`: the material's polished endurance figure (`ENDURANCE`) times
Marin's surface, size (a bending plate's; none in tension) and load factors, on Basquin's line from f Sut at 10^3
cycles (f 0.9 in bending, 0.75 in tension) down to it at its knee, and flat past it. A steel's knee is 10^6; brass and
aluminium have none, and are held flat past the cycles their figure is quoted at (10^8, 5 x 10^8). The mean is read by
Goodman's line to the ultimate. Kt stands for the fatigue notch factor too (notch sensitivity 1: on the safe side).

Pure Python: never imports OCP or aicad.kernel."""
import math

from aicad import materials as registry
from aicad.cards._core import Source

SHIGLEY = Source("Shigley's Mechanical Engineering Design (Budynas, Nisbett), ch. 6", "Se' = 0.5 Sut for steels; "
                 "Marin's ka = a Sut^b (ground 1.58, -0.085; machined or cold-drawn 4.51, -0.265; hot-rolled 57.7, "
                 "-0.718; as-forged 272, -0.995; MPa), kb = 1.24 d^-0.107 (2.79 to 51mm) and 1.51 d^-0.157 (51 to "
                 "254mm), d_e = 0.808 sqrt(h b) for a rectangle, kc 1 bending and 0.85 axial; f 0.9 at 10^3 cycles in "
                 "bending (Juvinall's 0.75 axially); "
                 "Goodman's 1/n = sigma_a / Se + sigma_m / Sut", "typical",
                 note="from memory, unread (the cloud network blocks the book's publishers). kb is held at 1 or under "
                      "(the formula credits a wire under 7.62mm: aicad does not)")
PETERSON = Source("Peterson's Stress Concentration Factors (Pilkey)", "a radial cross-bore in a thick cylinder under "
                  "internal pressure, Kt about 2.5 to 3 on the bore's hoop stress; a small round hole in a plate in "
                  "tension, 3; a single shallow notch of depth h and root radius rho, 1 + 2 sqrt(h/rho) (Inglis)",
                  "typical", note="from memory, unread. 3 is taken at every port, the top of the cross-bore's range "
                                  "and over a plate's bending figure; the single notch's Kt is an upper bound for a "
                                  "thread, whose neighbouring roots relieve each other (a bolt's thread runs about 3 "
                                  "to 4.5 in tension)")
THREAD_ROOTS = Source("thread root radii", "ISO 228-1 (Whitworth): r = 0.137329P; ISO 965-1/ISO 898-1: an external "
                      "metric thread's least root radius 0.125P; ISO 2904 (Tr): R1 = 0.5 a_c, a_c 0.15mm (P 1.5), "
                      "0.25 (2 to 5), 0.5 (6 to 12), 1 (14 and over)", "standard",
                      note="ISO 228-1's from aicad's pipe-thread source (Wikipedia, British Standard Pipe); the metric "
                           "and Tr radii from memory, unread")
COPPER = Source("Copper Development Association, C36000 free-cutting brass", "fatigue strength about 97 to 140MPa at "
                "10^8 cycles, reversed bending", "typical",
                url="https://makeitfrom.com/material-properties/UNS-C36000-CW603N-Free-Cutting-Brass",
                note="from memory, unread (copper.org's fatigue page gives only a cartridge brass's 24ksi, hard): its "
                     "low end, 97MPa, is taken, with the lowest Sut (the core's 330MPa); CW614N stands for C36000")
ALUMINIUM = Source("Aluminum Association / ASM, 6061-T6", "fatigue strength 96.5MPa at 5 x 10^8 cycles (R. R. Moore)",
                   "typical", note="from memory, unread")
STEELS = Source("Shigley's Mechanical Engineering Design, ch. 6", "a steel's Se' = 0.5 Sut (Sut to 1400MPa)", "typical",
                note="from memory, unread: half the core's ultimate strength of each steel (`aicad.materials`)")

# material -> (Se' MPa: the polished specimen's endurance or fatigue strength, the cycles it is at (a steel's knee,
# 10^6; a non-ferrous metal's figure's own: it has no knee), Source). Sut is the material's own `ultimate_strength`
# (`ultimate`: the core's, or a project's [materials.<name>]), so the two cannot disagree
ENDURANCE = {
    "steel": (200.0, 1e6, STEELS),
    "steel_4130": (335.0, 1e6, STEELS),
    "stainless_316": (257.5, 1e6, STEELS),
    "aluminium_6061": (96.5, 5e8, ALUMINIUM),
    "brass": (97.0, 1e8, COPPER),
}
SURFACES = {"ground": (1.58, -0.085), "machined": (4.51, -0.265), "hot_rolled": (57.7, -0.718),
            "as_forged": (272.0, -0.995)}  # Marin's ka = a Sut^b (MPa), Shigley
LOW = 1e3  # cycles: Basquin's line starts here, at F_LOW x Sut; fewer are low-cycle fatigue, a static check's
F_LOW = {"bending": 0.9, "tension": 0.75}  # f at 10^3 cycles: 0.9 is a bending figure (Shigley), 0.75 axial
PORT_KT = 3.0  # a drilled port in a pressure wall (Peterson, typical)
FATIGUE_SAFETY = 1.5  # Goodman's safety a cycled wall needs: aicad's judgement, over the figures' scatter
KC = {"tension": 0.85, "bending": 1.0}  # Marin's load factor: a hoop or an end load is tension, a plate bends


def ultimate(material: str) -> float:
    """`material`'s ultimate tensile strength Sut (MPa): its `ultimate_strength` in `aicad.materials`, the one every
    kit reads (roadmap 4.0); a metal of `ENDURANCE` always has one."""
    found = registry.value(material, "ultimate_strength")
    if found is None or found.number is None:
        raise KeyError(f"no ultimate_strength for {material!r}")  # builtin-ok: ENDURANCE's metals all have one
    return float(found.number)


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
    """The fully reversed fatigue strength (MPa) of `material` at `cycles`: its endurance figure times ka kb kc
    (`surface`; kb for a wall `t` thick when its `load` is "bending", 1 in "tension", which has no stress gradient
    for a size to act on (Shigley); kc), on Basquin's line (log-log) from f Sut at 10^3 cycles (`F_LOW`: 0.9
    bending, 0.75 tension) to it at the figure's knee, flat past it (brass and aluminium, which have no knee, past
    the cycles their figure is quoted at)."""
    sut = ultimate(material)
    se0, knee, _ = ENDURANCE[material]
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


def root_radius(spec) -> float:
    """A thread's root radius (mm): `THREAD_ROOTS`; a family it has none for is `bad-thread`."""
    p = spec.pitch.value
    if spec.family == "pipe":
        return 0.137329 * p
    if spec.family == "metric":
        return 0.125 * p
    if spec.family != "trapezoidal":
        from aicad.thread.spec import ThreadError

        raise ThreadError(f"no root radius for {spec.label}, a thread of family {spec.family!r}: fluid.walls_ok' "
                          f"fatigue reads pipe (ISO 228-1), metric and trapezoidal threads")
    a_c = 0.15 if p <= 1.5 else 0.25 if p <= 5 else 0.5 if p <= 12 else 1.0
    return 0.5 * a_c


def thread_kt(spec) -> float:
    """Kt at a thread's root: a single shallow notch of the thread's depth and root radius, 1 + 2 sqrt(h/rho)
    (`PETERSON`, an upper bound)."""
    return 1 + 2 * math.sqrt(spec.depth.value / root_radius(spec))


def cycles_text(cycles: float) -> str:
    """`10^6` for a power of ten, else the number to three figures."""
    e = math.log10(cycles)
    return f"10^{round(e)}" if abs(e - round(e)) < 1e-9 else f"{cycles:.3g}"
