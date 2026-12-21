"""Seeded spur and ring mesh checks. Run with an optional integer seed."""
import math
import random
import sys

from aicad import deg, mm
from aicad.kits import mech


def main(seed=8147, cases=120):
    rng = random.Random(seed)
    failures = []
    for i in range(cases):
        a = rng.randint(21, 50)
        b = a + rng.randint(30, 70)
        module = rng.randint(5, 35) / 10
        ring = bool(i % 2)
        bearing, angle = (rng.uniform(-720, 720) for _ in range(2))
        context = (seed, i, a, b, module, ring, bearing, angle)
        pinion = mech.GearSpec(a, module * mm, shift=0)
        mate = mech.GearSpec(b, module * mm, shift=0, internal=ring)
        mesh = mech.Mesh(pinion, mate)
        pose = mesh.pose_b(angle * deg, bearing * deg)
        radius = (b - a if ring else b + a) * module / 2
        assert math.isclose(math.hypot(pose.u.value, pose.v.value), radius), context
        assert math.isclose(mesh.ratio, b / a), context
        after = mesh.pose_b((angle + 360 / a) * deg, bearing * deg)
        delta = after.turn.value - pose.turn.value
        assert abs(math.remainder(delta - (1 if ring else -1) * 360 / b, 360)) < 1e-8, context

        # A pitch diameter divided by its tooth count gives the same module.
        derived = pinion.pitch_d / a
        assert math.isclose(derived.value, module, rel_tol=1e-14), context
        try:
            alt = mech.Mesh(pinion, mech.GearSpec(b, derived, shift=0, internal=ring))
        except mech.GearError as exc:
            failures.append((context, derived.value, str(exc)))
        else:
            assert math.isclose(alt.centre_distance.value, radius), context
    assert not failures, f"{len(failures)}/{cases} round-trip failures, first: {failures[0]}"
    print(f"seed={seed}: {cases} gear pairs passed")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 8147)
