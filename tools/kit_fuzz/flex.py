"""Measure resting flexure volume including the four concave root fillets."""

from math import isclose, pi
from random import Random

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

from aicad import Part, Sketch, build, mm
from aicad.kits import flex


def main(seed=2812, cases=12):
    rng = Random(seed)
    for i in range(cases):
        depth = rng.randint(5, 15)
        span = rng.randint(30, 70)
        t = rng.uniform(0.9, 2)
        r = rng.choice([0, 1, rng.uniform(0.5, 3)])
        x = rng.randint(-10, 10)
        case = (seed, i, depth, span, t, r, x)

        class Finger(Part):
            process = "fdm"
            material = "petg"

            def build(self):
                m = flex.Mechanism(depth=depth * mm)
                m.body("base", Sketch.rect(40 * mm, 10 * mm).at(0 * mm, -5 * mm), ground=True)
                m.body("arm", Sketch.rect(12 * mm, 20 * mm).at(x * mm, (span + 10) * mm))
                m.leaf("hinge", "base", "arm", start=(x * mm, 0 * mm),
                       end=(x * mm, span * mm), t=t * mm, root=r * mm)
                m.drive("arm", at=(x * mm, (span + 10) * mm), along=(1, 0), travel=(-1 * mm, 1 * mm))
                flex.make(self, m, pose=0 * mm)

        result = build(Finger())
        assert result.ok, (case, str(result))
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(result.built.body.shape, props)
        expected = (40 * 10 + 12 * 20 + span * t + (4 - pi) * r**2) * depth
        assert isclose(props.Mass(), expected, rel_tol=1e-8), (case, props.Mass(), expected)


if __name__ == "__main__":
    main()
