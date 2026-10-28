"""A three-blade boat propeller, 160mm across, printed in PA12 (SLS): aicad's loft-through-curves example. Each blade
is a skin through closed airfoil rings, one per radius, each a NACA four-digit section written as a formula, turned
to the blade's pitch angle there.

Intake:
- Purpose: a propeller for a radio-controlled boat of about 1.2m, 160mm across, a 180mm pitch, turning right-hand
  (assumed: the usual ratio for a fast model hull, pitch about 1.1 times the diameter).
- Process: SLS nylon (PA12) (assumed: a printed prop for a model; a real one would be cast in bronze).
- The hub is 32mm across with an 8mm bore for the shaft, its nose a smooth cone.

Options considered:
1. Each blade a `Skin` through airfoil rings computed from the NACA formula, one per radius, pitched and skewed:
   the blade is exactly its sections. Chosen.
2. A flat blade outline extruded and twisted (`Extrude(twist=)`): a twisted plate, no airfoil, the pitch linear
   in height instead of atan(pitch / 2 pi r).
3. A blade surface written as one point(u, v) formula (`Skin.surface`): the same rings, but the root ring inside
   the hub and the tip's point are harder to say in one formula.

How it is made:
- At each radius r the section is a NACA 4-digit airfoil (`naca`): 4% camber at 40% of the chord, 12% thick at the
  root thinning to 6% at the tip, its trailing edge 0.6% thick. Its chord follows an elliptical outline, widest
  (52mm) at 0.55 of the radius; it is turned to the pitch angle atan(pitch / (2 pi r)), about its quarter chord,
  and skewed back along the turn as it rises. Each section lies in the plane square to the blade's radial axis.
- `Skin` skins the rings, from inside the hub (a flat root ring) out to the tip, which closes to a point. The three
  blades are the same rings turned 120deg apart.
- The hub is `Skin.radial`: a cylinder whose nose closes to a point. The bore is cut through it.
"""
import math

from aicad import Extrude, Part, Sketch, Skin, mm

D, PITCH, BLADES = 160.0, 180.0, 3
HUB_R, HUB_L, BORE = 16.0, 40.0, 4.0
CHORD_MAX, CHORD_AT = 52.0, 0.55  # mm, fraction of the radius where the blade is widest
SKEW = 0.35  # rad the tip lags the root, round the shaft
AROUND = 24  # points per airfoil ring, each surface half


def naca(m: float, p: float, t: float, n: int = AROUND) -> list[tuple[float, float]]:
    """A NACA 4-digit airfoil of camber `m` at `p` of the chord and thickness `t`, chord 1 from x 0 (leading edge)
    to 1: `2n` points round it, from the trailing edge along the upper surface, round the nose and back under it
    (x cosine spaced, so the nose is followed closely). The trailing edge is left open 0.6% of the chord."""
    def half(x):
        yt = 5 * t * (0.2969 * math.sqrt(x) - 0.1260 * x - 0.3516 * x ** 2 + 0.2843 * x ** 3 - 0.1015 * x ** 4)
        if x < p:
            yc, dy = m / p ** 2 * (2 * p * x - x ** 2), 2 * m / p ** 2 * (p - x)
        else:
            yc, dy = m / (1 - p) ** 2 * (1 - 2 * p + 2 * p * x - x ** 2), 2 * m / (1 - p) ** 2 * (p - x)
        a = math.atan(dy)
        return (x - yt * math.sin(a), yc + yt * math.cos(a)), (x + yt * math.sin(a), yc - yt * math.cos(a))

    xs = [(1 - math.cos(math.pi * (1 - i / n))) / 2 for i in range(n)]  # 1 (trailing edge) down to near 0
    upper = [half(x)[0] for x in xs]
    lower = [half(x)[1] for x in reversed(xs)]
    return upper + lower


def blade_rings(turn: float, n: int = 12) -> list:
    """The rings of one blade, its radial axis at angle `turn` (rad) round +z: a root ring inside the hub, then
    `n` rings out to the tip (closer together toward it, where the chord closes), the last one point."""
    R = D / 2
    rings = []
    for k in range(-1, n + 1):
        f = math.sin(math.pi / 2 * k / n) if k >= 0 else 0.0  # 0 at the hub, 1 at the tip
        r = HUB_R + (R - HUB_R) * f if k >= 0 else HUB_R - 4  # the root ring sits 4mm inside the hub
        if f <= CHORD_AT:  # the outline: rising from the root, widest at CHORD_AT, elliptical to the tip
            chord = CHORD_MAX * (0.62 + 0.38 * math.sin(math.pi / 2 * f / CHORD_AT))
        else:
            chord = CHORD_MAX * math.sqrt(max(1 - ((f - CHORD_AT) / (1 - CHORD_AT)) ** 2, 0.0))
        beta = math.atan(PITCH / (2 * math.pi * r))  # the pitch angle, from the plane of rotation
        thick = 0.12 - 0.06 * f
        at = turn - SKEW * f ** 2  # the section's radial axis, skewed back along the turn
        er, et = (math.cos(at), math.sin(at)), (-math.sin(at), math.cos(at))
        ring = []
        for x, y in naca(0.04, 0.4, thick):
            c, a = (x - 0.25) * chord, y * chord  # from the quarter chord, chordwise and across
            tang = c * math.cos(beta) - a * math.sin(beta)  # along the turn
            axial = -c * math.sin(beta) - a * math.cos(beta)  # the pressure face toward -z: thrust along +z
            ring.append(((r * er[0] + tang * et[0]) * mm, (r * er[1] + tang * et[1]) * mm,
                         (HUB_L * 0.6 + axial) * mm))
        rings.append(ring)
    return rings


def nose(t: float, s: float):
    """The hub's radius: a cylinder to s 0.7, then an elliptical nose closing to a point at the top."""
    return (HUB_R * (1.0 if s <= 0.7 else math.sqrt(max(0.0, 1 - ((s - 0.7) / 0.3) ** 2)))) * mm


class Propeller(Part):
    """The propeller: the hub and its nose, three blades, the shaft's bore."""

    def build(self):
        self.hub = Skin.radial(nose, (HUB_L + 14) * mm, around=32, along=12)
        for i in range(BLADES):
            setattr(self, f"blade{i}", Skin(blade_rings(2 * math.pi * i / BLADES)))
        self.bore = Extrude(Sketch.circle(BORE * mm).on(self.hub.start), HUB_L * mm, cut=True)
