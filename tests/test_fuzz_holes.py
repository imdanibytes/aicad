"""F1 Task 6: over plates with 1 to 6 hole patterns at random positions on the +z, +x and -y faces, the hole table has
one row per hole, each row's mouth mapped back through the shop frame's inverse is the hole's own mouth on the
plate (within 1e-6mm), and `unlisted-hole` never fires (`ci`: 25 examples, one plate build each; `fuzz`: 1000)."""
import numpy as np
from hypothesis import given, settings, strategies as st

from aicad import Assembly, Box, Holes, Part, build, mm, xyz
from aicad.hole.kernel.fab_holes import hole_rows
from aicad.kernel.shop_frame import shop_frame

# 80 x 60 x 20, x and y centred, z 0 to 20; blind Ø3 x 5 holes on a 10mm grid per face, so none touch
GRIDS = {
    "top": [(x, y) for x in (-28.0, 0.0, 28.0) for y in (-15.0, -5.0, 5.0, 15.0)],
    "right": [(y, z) for y in (-15.0, -5.0, 5.0, 15.0) for z in (6.0, 14.0)],
    "front": [(x, z) for x in (-20.0, 0.0, 20.0) for z in (6.0, 14.0)],
}
jitter = st.floats(-1.5, 1.5, allow_nan=False)


@st.composite
def patterns(draw):
    """`[(face, [(a, b), ...])]`: up to six patterns, each some unused grid points of one face, jittered."""
    used, out = set(), []
    for _ in range(draw(st.integers(1, 6))):
        face = draw(st.sampled_from(sorted(GRIDS)))
        free = [p for p in GRIDS[face] if (face, p) not in used]
        if not free:
            continue
        chosen = draw(st.lists(st.sampled_from(free), min_size=1, max_size=3, unique=True))
        used.update((face, p) for p in chosen)
        out.append((face, [(a + draw(jitter), b + draw(jitter)) for a, b in chosen]))
    return out


def _plate(spec):
    class Plate(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            body = self.body = Box(80 * mm, 60 * mm, 20 * mm)
            for k, (face, pts) in enumerate(spec):
                if face == "top":
                    at, wall = [xyz(x=a * mm, y=b * mm) for a, b in pts], body.top
                elif face == "right":
                    at, wall = [xyz(y=a * mm, z=b * mm) for a, b in pts], body.right
                else:
                    at, wall = [xyz(x=a * mm, z=b * mm) for a, b in pts], body.front
                setattr(self, f"h{k}", Holes(3 * mm, 5 * mm, at=at).through(wall))

    class A(Assembly):
        def build(self):
            self.plate = Plate()

    return A()


def _mouths(spec):
    out = []
    for face, pts in spec:
        for a, b in pts:
            out.append({"top": (a, b, 20.0), "right": (40.0, a, b), "front": (a, -30.0, b)}[face])
    return out


@settings(deadline=None)
@given(patterns())
def test_every_hole_is_one_row_at_its_mouth_and_none_is_unlisted(spec):
    r = build(_plate(spec), checks=False)
    node = r.built.children["plate"]
    frame = shop_frame(node, r.profile)
    rows, diags = hole_rows(node, frame, r.profile, {})
    want = _mouths(spec)
    assert len(rows) == len(want) and not diags, diags
    rot, shift = np.array(frame.rotation), np.array(frame.shift)
    back = [tuple(rot.T @ (np.array([w.x, w.y, w.z]) - shift)) for w in rows]
    for mouth in want:  # each hole of the plate is one row's mouth
        assert min(np.linalg.norm(np.array(b) - np.array(mouth)) for b in back) < 1e-6, (mouth, back)
    assert len({w.hole for w in rows}) == len(rows)  # A1, A2, B1, ...: no id twice
    assert {w.hole.rstrip("0123456789") for w in rows} == {chr(65 + k) for k in range(len(spec))}
