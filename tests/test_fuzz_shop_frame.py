"""F1 Task 3: the shop frame over boxes of any proportion drawn in any of the part's axis orders."""
import itertools

import numpy as np
import pytest
from hypothesis import given, settings, strategies as st

from aicad import Assembly, Box, Part, build, mm
from aicad.kernel.shop_frame import _box_corners, shop_frame

sides = st.floats(2.0, 200.0, allow_nan=False)
orders = st.sampled_from(list(itertools.permutations(range(3))))


@settings(deadline=None)
@given(sides, sides, sides, orders)
def test_x_is_longest_z_is_least_and_the_box_lands_at_the_origin(a, b, c, order):
    dims = [(a, b, c)[i] for i in order]

    class P(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(dims[0] * mm, dims[1] * mm, dims[2] * mm)

    class A(Assembly):
        def build(self):
            self.p = P()

    r = build(A(), checks=False)
    node = r.built.children["p"]
    f = shop_frame(node, r.profile)
    x, y, z = f.size
    assert x >= y - 1e-6 and z <= y + 1e-6 and sorted(f.size) == pytest.approx(sorted(dims), abs=1e-6)
    pts = np.array([f.apply(p) for p in _box_corners(node.local_body.shape)])
    assert pts.min(axis=0) == pytest.approx((0, 0, 0), abs=1e-6)
    assert pts.max(axis=0) == pytest.approx(f.size, abs=1e-6)
    assert np.linalg.det(np.array(f.rotation)) == pytest.approx(1.0)
