"""Measure USB-C plug tools against three disjoint analytic cross-sections."""
from math import isclose
from random import Random

from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

from aicad import build, mm
from aicad.catalog import USB_C
from aicad.kits.electronics import Plug


def _area(width, height, point):
    # A rectangle capped by a 45 degree trapezoid, possibly a triangle.
    return width * height + (width - point) * point


def main(seed=6392, cases=24):
    rng = Random(seed)
    tip, back = USB_C.tip_length.value, USB_C.overmold_length.value
    for i in range(cases):
        c = rng.choice((0, 0.3, rng.uniform(0, 2)))
        tw, th = USB_C.tip_w.value + 2*c, USB_C.tip_h.value + 2*c
        bw, bh = USB_C.overmold_w.value + 2*c, USB_C.overmold_h.value + 2*c
        point = (0, tw / 2, rng.uniform(0.1, tw / 2))[i % 3]
        bore = (0, tip, rng.uniform(0.1, tip - 0.1))[(i // 3) % 3]
        case = f"{seed=} {i=} {c=} {point=} {bore=}"
        tool = Plug(connector=USB_C, clearance=c*mm, point=point*mm, counterbore=bore*mm)
        result = build(tool)
        assert result.ok, (case, str(result))
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(result.built.body.shape, props)
        # A pointed counterbore uses the full width of the larger overmold.
        expected = (_area(tw, th, point) * (tip - bore)
                    + _area(bw, bh, bw / 2 if point else 0) * bore
                    + _area(bw, bh, point) * back)
        assert isclose(props.Mass(), expected, rel_tol=1e-8), (case, props.Mass(), expected)


if __name__ == "__main__":
    main()
