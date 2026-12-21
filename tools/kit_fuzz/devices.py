"""Check DIN rail stock volume and the two independent M5 seats."""

from math import isclose
from random import Random

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

from aicad import build, mm
from aicad.kits.devices import DinRail


def main(seed=4119, cases=12):
    rng = Random(seed)
    removed = None
    for i in range(cases):
        length = rng.randint(70, 1900)
        pitch = rng.randint(20, length - 20)
        result = build(DinRail(length=length * mm, pitch=pitch * mm))
        ctx = (seed, i, length, pitch)
        assert result.ok, (ctx, str(result))
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(result.built.body.shape, props)
        cut = length * 35 * 7.5 - props.Mass()
        # Moving the two separated holes cannot change material removed.
        if removed is None:
            removed = cut
        assert cut > 0 and isclose(cut, removed, abs_tol=1e-6), (ctx, cut, removed)

    # Coincident seats cannot provide two independent mounts.
    result = build(DinRail(pitch=0 * mm))
    assert not result.ok, (seed, "coincident M5 seats", str(result))


if __name__ == "__main__":
    main()
