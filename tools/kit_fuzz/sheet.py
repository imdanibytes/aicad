"""Check single-flange solid volume against the exact annular bend section."""
from math import isclose, radians
from random import Random

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

from aicad import Box, Part, build, deg, mm
from aicad.kits import sheet


def main(seed=3841, cases=16):
    rng = Random(seed)
    for i in range(cases):
        width, depth = rng.randint(40, 80), rng.randint(40, 80)
        t = rng.choice((0.8, 1, 1.5, 2))
        radius = rng.uniform(t, 3 * t)
        leg = rng.randint(16, 36)
        angle = rng.choice((90, 180, rng.randint(15, 165)))
        edge = rng.choice(("right", "left", "front", "back"))
        toward = rng.choice(("top", "bottom"))
        span = depth if edge in ("right", "left") else width
        case = f"{seed=} {i=} {width=} {depth=} {t=} {radius=} {leg=} {angle=} {edge=} {toward=}"

        class BentSheet(Part):
            process = "sheet"

            def build(self):
                self.base = Box(width * mm, depth * mm, t * mm)
                self.flange = sheet.Flange(
                    getattr(self.base, edge), leg * mm, toward=getattr(self.base, toward),
                    radius=radius * mm, angle=angle * deg,
                )

        result = build(BentSheet())
        assert result.ok, (case, str(result))
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(result.built.body.shape, props)
        # Exact material volume, independent of the K-factor used for unfolding.
        bend_area = radians(angle) * t * (radius + t / 2)
        expected = width * depth * t + span * (leg * t + bend_area)
        assert isclose(props.Mass(), expected, rel_tol=1e-8), (case, props.Mass(), expected)


if __name__ == "__main__":
    main()
