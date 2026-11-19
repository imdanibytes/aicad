"""M9b fuzz (spec §7, §16): declared distances between random parallel faces of a stepped block (steps of random
widths and heights along x, the part placed at a random turn): each is square across the two planes, its value the
planes' separation as `measure`'s own replies give it (and `measure`'s distance itself where the faces overlap seen
along their normal), its anchors that far apart along its direction in the shop frame, and its view one that shows
it true."""
import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Dim, Part, build, deg, mm
from aicad.drawing.kernel.drawing_dims import resolve_dims
from aicad.drawing.kernel.drawing_views import VIEWS
from aicad.kernel.measure_expr import measure
from aicad.kernel.shop_frame import shop_frame

steps = st.lists(st.tuples(st.integers(5, 40), st.integers(2, 30)), min_size=2, max_size=5)


def _faces(n):
    """Each step's top, the base's bottom, and the block's two x ends: (path, axis of its normal, kind)."""
    out = [(f"s{i}.top", "z") for i in range(n)] + [("base.bottom", "z"), ("base.left", "x"), ("base.right", "x")]
    return out


@settings(deadline=None)
@given(steps, st.integers(0, 359), st.data())
def test_parallel_faces_are_dimensioned_square_across(spec, turn, data):
    total = sum(w for w, _ in spec)

    class Stepped(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.base = Box(total * mm, 40 * mm, 5 * mm)
            x = -total / 2
            for i, (w, h) in enumerate(spec):
                setattr(self, f"s{i}", Box(w * mm, 40 * mm, h * mm).at((x + w / 2) * mm, 0 * mm, 5 * mm))
                x += w

    class Rig(Assembly):
        def build(self):
            self.p = Stepped().at(100 * mm, -50 * mm, 20 * mm, turn=turn * deg)

    r = build(Rig(), checks=False)
    node = r.built.children["p"]
    frame = shop_frame(node, r.profile)
    faces = _faces(len(spec))
    a, b = data.draw(st.sampled_from([(f, g) for f in faces for g in faces if f[1] == g[1] and f != g]))
    heights = {f"s{i}.top": 5 + h for i, (_, h) in enumerate(spec)} | {"base.bottom": 0}
    if a[1] == "z" and heights[a[0]] == heights[b[0]]:
        return  # two tops level: one plane, refused
    (rec,) = resolve_dims(r, node, frame, [Dim.distance(a[0], b[0])])
    assert rec["case"] == "planes"
    want = abs(heights[a[0]] - heights[b[0]]) if a[1] == "z" else total
    assert rec["value"] == pytest.approx(want, abs=1e-6)
    # the value read again from measure's replies: the nearest points' separation along the normal
    got = measure(r, rec["expr"])
    n = np.array(measure(r, f"rig.p.{a[0]}.normal")["value"])
    p, q = (np.array(x) for x in got["location"])
    assert rec["value"] == pytest.approx(abs(float(np.dot(q - p, n))), abs=1e-6)
    if np.linalg.norm(np.cross(q - p, n)) < 1e-6:  # square across already: measure's own value
        assert rec["value"] == pytest.approx(got["value"]["value"], abs=1e-6)
    span = float(np.dot(np.subtract(rec["b_pt"], rec["a_pt"]), rec["direction"]))
    assert span == pytest.approx(rec["value"], abs=1e-6)
    assert abs(float(np.dot(rec["direction"], VIEWS[rec["view"]][0]))) < 1e-6  # the view shows it true
