"""A twisted, fluted vase, 180mm tall, printed in PA12 (SLS): aicad's formula-shape example. Its whole form is one
radius formula, r(t, s), a Fourier series in the angle t whose terms change up the height s.

Intake:
- Purpose: a flower vase for a table, 180mm tall, about 120mm across at its belly, with a 70mm mouth (assumed: a
  common small vase). It holds water, so its wall is closed all round below the mouth.
- Process: SLS nylon (PA12), sealed after printing (assumed: SLS prints any overhang, so the form is free).
- The wall is 2.5mm (assumed: well over SLS's 0.8mm least wall, stiff enough for a vase of water).

Options considered:
1. One radius formula r(t, s) skinned through rings (`Skin.radial`), hollowed by `wall=`: the whole form is a few
   numbers, every flute and the twist one term. Chosen.
2. A revolved profile with the flutes cut as eight swept grooves: a lathe-and-mill vase, its flutes' edges sharp
   where they meet the body unless each is filleted, and the twist a helical sweep each.
3. A loft through a few hand-drawn fluted outlines (`Loft` of `Sketch.fourier` sections): fewer numbers per
   outline, but the twist and the belly's swell only where the sections are.

How it is made:
- The outer form is `Skin.radial` of r(t, s) = profile(s) + flute(s) * cos(8 (t + twist * s)): a belly that swells
  from a 40mm foot to 60mm at s 0.35 and narrows to a 35mm neck (a sum of two sines), and eight flutes, deepest at
  the belly, that twist a quarter turn up the height. A few numbers make the whole surface.
- It is hollow, a 2.5mm wall open at the mouth (`wall=`, `open="end"`): the inner skin runs through the rings moved
  in along the surface's normal, sewn to the outer one at a flat rim. OCCT's own offset (`Shell(self.body.end,
  ...)`) ran past 10 minutes on this skin until the rings shared their parameters (OCCT-350); now it fails at once
  (OCCT-160: its join offset, then the smooth one, which needs the foot's edge rounded).
"""
import math

from aicad import Part, Skin, mm

HEIGHT = 180.0
FLUTES = 8
TWIST = 0.25  # turns of the flutes from the foot to the mouth
WALL = 2.5


def profile(s: float) -> float:
    """The mean radius (mm) at fraction `s` up: a 40mm foot, a 60mm belly at s 0.35, a 35mm neck, a flared lip."""
    return 40 + 22 * math.sin(math.pi * min(s / 0.7, 1.0)) ** 1.5 - 8 * s + 5 * (max(s - 0.85, 0) / 0.15) ** 2


def flute(s: float) -> float:
    """The flutes' depth (mm): none at the foot and the lip, 3.5mm at the belly."""
    return 3.5 * math.sin(math.pi * s) ** 2


def radius(t: float, s: float):
    return (profile(s) + flute(s) * math.cos(FLUTES * (t + 2 * math.pi * TWIST * s))) * mm


class Vase(Part):
    """The vase: the fluted skin, hollowed from the mouth."""

    def build(self):
        self.body = Skin.radial(radius, HEIGHT * mm, around=128, along=36, wall=WALL * mm, open="end")
