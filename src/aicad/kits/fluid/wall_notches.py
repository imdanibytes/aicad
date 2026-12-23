"""Pressure-cycled walls' fatigue by hand (loads and structural checks, 2026-10-28): what `fluid.walls_ok(...,
cycles=)` reads at each wetted wall, the kernel measuring the walls (`aicad.kits.fluid.kernel.fluid_checks`).

A wall filled and emptied `cycles` times sees its stress go from 0 to its peak sigma and back: an amplitude and a mean
of Kt sigma / 2 each. Kt is 1 on a plain wall, `PORT_KT` where a drilled hole pierces it (a cross-bore in a turned
bore, a hole through a flat wall: Peterson) and `thread_kt` at a thread's root (from the root radius). The amplitude
is held against the metal's fatigue strength at `cycles`, the mean read by Goodman's line to its ultimate
(`aicad.structure.fatigue`, which every kit reads). Kt stands for the fatigue notch factor too (notch sensitivity 1: on
the safe side).

Pure Python: never imports OCP or aicad.kernel."""
import math

from aicad.cards._core import Source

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
PORT_KT = 3.0  # a drilled port in a pressure wall (Peterson, typical)
FATIGUE_SAFETY = 1.5  # Goodman's safety a cycled wall needs: aicad's judgement, over the figures' scatter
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
