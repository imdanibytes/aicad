"""Fuzzing R2's B-rep readers (`kernel.cnc_brep`) against closed forms (the feasibility study's random families and
its checker's two-island family, committed as properties):

- two round islands in a 100 x 100 pocket, any radii (1.5 to 10), gap (1 to 8) and angle: the width is the least of
  the islands' gap and each island's gap to each wall;
- a rectangular island anywhere in a rectangular pocket, every gap 1mm or more: the width is the least gap;
- a pocket a random distance from the plate's +x face: the thinnest wall is that distance (or the floor)."""
import math

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import Box, Cylinder, Extrude, Part, Sketch, mm
from aicad.kernel import cnc_brep as B
from aicad.kernel.evaluate import evaluate


class _Cnc(Part):
    process = "cnc"
    material = "aluminium_6061"


def _width(part) -> float | None:
    body = B.read(evaluate(part))
    found = [B.pocket_width(body, f, k, h, top) for f, k, h, top in B.floors(body) if k == 0]
    found = [g[0] for g in found if g is not None]
    return min(found) if found else None


@settings(deadline=None)
@given(st.floats(1.5, 10), st.floats(1.5, 10), st.floats(1, 8), st.floats(0, math.pi), st.floats(-1, 1),
       st.floats(-1, 1))
def test_two_islands_width_is_the_least_gap(r1, r2, gap, angle, sx, sy):
    ux, uy = math.cos(angle), math.sin(angle)
    room = 50 - 1 - max(r1, r2) - (r1 + r2 + gap)  # keep each island 1mm or more off every wall
    assume(room > 1)
    cx, cy = sx * room, sy * room
    a = (cx - ux * (r1 + gap / 2), cy - uy * (r1 + gap / 2))
    b = (cx + ux * (r2 + gap / 2), cy + uy * (r2 + gap / 2))
    walls = [50 - abs(a[0]) - r1, 50 - abs(a[1]) - r1, 50 - abs(b[0]) - r2, 50 - abs(b[1]) - r2]
    truth = min([gap, *walls])

    class Islands(_Cnc):
        def build(self):
            self.plate = Box(120 * mm, 120 * mm, 15 * mm)
            self.pocket = Extrude(Sketch.rect(100 * mm, 100 * mm).on(self.plate.top), 6 * mm, cut=True)
            self.isl_a = Cylinder(r1 * mm, 6 * mm).at(a[0] * mm, a[1] * mm, 9 * mm)
            self.isl_b = Cylinder(r2 * mm, 6 * mm).at(b[0] * mm, b[1] * mm, 9 * mm)

    got = _width(Islands())
    assert got is not None and abs(got - truth) < 0.01, (got, truth)


@settings(deadline=None)
@given(st.integers(30, 60), st.integers(20, 40), st.integers(4, 20), st.integers(4, 20), st.floats(-1, 1),
       st.floats(-1, 1))
def test_a_rectangular_islands_width_is_the_least_gap(w, h, iw, ih, sx, sy):
    assume(iw <= w - 2 and ih <= h - 2)
    cx, cy = sx * (w - iw - 2) / 2, sy * (h - ih - 2) / 2
    truth = min(w / 2 - (cx + iw / 2), (cx - iw / 2) + w / 2, h / 2 - (cy + ih / 2), (cy - ih / 2) + h / 2)

    class Island(_Cnc):
        def build(self):
            self.plate = Box((w + 20) * mm, (h + 20) * mm, 15 * mm)
            self.pocket = Extrude(Sketch.rect(w * mm, h * mm).on(self.plate.top), 6 * mm, cut=True)
            self.island = Box(iw * mm, ih * mm, 6 * mm).at(cx * mm, cy * mm, 9 * mm)

    got = _width(Island())
    assert got is not None and abs(got - truth) < 0.01, (got, truth)


@settings(deadline=None)
@given(st.floats(0.3, 6.0), st.floats(2.0, 12.0))
def test_a_wall_beside_a_pocket_is_its_distance_to_the_face(wall, depth):
    class Near(_Cnc):
        def build(self):
            self.plate = Box(60 * mm, 40 * mm, 15 * mm)
            self.pocket = Extrude(Sketch.rect(20 * mm, 16 * mm).on(self.plate.top, offset=((20 - wall) * mm,
                                                                                           0 * mm)),
                                  depth * mm, cut=True)

    walls = B.thin_walls(B.read(evaluate(Near())), 20.0)
    assert abs(min(t for t, *_ in walls) - min(wall, 15 - depth)) < 1e-3
