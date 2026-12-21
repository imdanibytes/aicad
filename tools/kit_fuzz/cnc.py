"""Check cutting-force scaling, tooth engagement and constant-torque caps."""

from math import isclose, isfinite
from random import Random

from aicad import mm
from aicad.kits import cnc


def main(seed=5678, cases=96):
    rng = Random(seed)
    for i in range(cases):
        bit = rng.choice(sorted(cnc.END_MILLS))
        motor = rng.choice(sorted(cnc.SPINDLES))
        material = rng.choice(sorted(cnc.CUT_MATERIALS))
        tool, head = cnc.END_MILLS[bit], cnc.SPINDLES[motor]
        ap = tool.flute_l * rng.uniform(0.01, 1)
        ae = tool.d * rng.choice([1, 0.5, rng.uniform(0.001, 1)])
        fz = rng.uniform(0.01, 0.2) * mm
        runout = fz * rng.choice([0, 0.49, 0.5, 0.51])
        ctx = (seed, i, bit, motor, material, ap, ae, fz, runout)
        args = dict(spindle=head, fz=fz, ae=ae, runout=runout)
        full = cnc.cutting_force(material, tool, ap=ap, rpm=head.rpm_max, **args)
        half = cnc.cutting_force(material, tool, ap=ap / 2, rpm=head.rpm_min, **args)
        # At constant spindle torque, changing rpm does not change the force ceiling.
        assert isclose(full.cap.value, half.cap.value), ctx
        assert full.teeth == (1 if fz < 2 * runout else tool.flutes), ctx
        for field in ("ft", "peak", "feed", "across", "axial"):
            force = getattr(full, field).value
            assert isfinite(force) and force > 0, (ctx, field)
            assert isclose(force, 2 * getattr(half, field).value), (ctx, field)


if __name__ == "__main__":
    main()
