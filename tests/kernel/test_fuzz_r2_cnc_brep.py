"""Fuzzing R2's B-rep readers (`kernel.cnc_brep`) against closed forms (the feasibility study's random families and
its checker's two-island family, committed as properties):

- two round islands in a 100 x 100 pocket, any radii (1.5 to 10), gap (1 to 8) and angle: the width is the least of
  the islands' gap and each island's gap to each wall;
- a rectangular island anywhere in a rectangular pocket, every gap 1mm or more: the width is the least gap;
- a pocket a random distance from the plate's +x face: the thinnest wall is that distance (or the floor);
- (F2 I1) a slot of any width and depth across a plan-L's low leg, any distance from the tall leg rising from below
  it: its depth is its own wherever a Ø16 holder fits over its floor, else to the tall leg's top;
- (F2 I2) a bore of any radius split along its length by a slit of any width: never a corner, its turn the whole
  surface's, 2π less the slit's angle."""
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


@settings(deadline=None)
@given(st.floats(3, 10), st.floats(1, 6), st.floats(0.5, 40))
def test_a_slot_beside_a_leg_rising_from_below_reads_its_own_depth_where_a_holder_fits(w, d, gap):
    far = gap + 0.9 * w  # the floor's farthest sample (a 5 x 5 grid's) from the leg's inner face
    assume(abs(far - B.HOLDER / 2) > 0.05)

    class PlanL(_Cnc):
        def build(self):
            self.a = Box(80 * mm, 20 * mm, 10 * mm).at(40 * mm, 10 * mm, 0 * mm)
            self.b = Box(20 * mm, 80 * mm, 60 * mm).at(10 * mm, 40 * mm, 0 * mm)
            sketch = (Sketch.path(start=((gap - 20) * mm, -20 * mm)).line_to(((gap - 20 + w) * mm, -20 * mm))
                      .line_to(((gap - 20 + w) * mm, 20 * mm)).line_to(((gap - 20) * mm, 20 * mm)).close())
            self.slot = Extrude(sketch.on(self.a.top), d * mm, cut=True)

    body = B.read(evaluate(PlanL()))
    got = [g for g in (B.pocket_width(body, f, k, h, top) for f, k, h, top in B.floors(body) if k == 0)
           if g is not None and abs(g[0] - w) < 1e-3]
    truth = d if far >= B.HOLDER / 2 else 60 - (10 - d)
    assert got and abs(got[0][4] - truth) < 1e-3, (got, truth)


@settings(deadline=None)
@given(st.floats(2, 8), st.floats(0.2, 0.9), st.sampled_from([(0, 1), (0, -1), (1, 0), (-1, 0)]))
def test_a_bore_split_along_its_length_is_never_a_corner(r, share, way):
    s = share * r  # the slit's width, under the bore's radius
    ux, uy = way

    class Split(_Cnc):
        def build(self):
            self.p = Box(40 * mm, 40 * mm, 20 * mm)
            self.bore = Extrude(Sketch.circle(r * mm).on(self.p.top), 20 * mm, cut=True)
            w, h = (s, 20) if ux == 0 else (20, s)
            x0, y0 = ux * 10, uy * 10
            sketch = (Sketch.path(start=((x0 - w / 2) * mm, (y0 - h / 2) * mm)).line_to(((x0 + w / 2) * mm,
                                                                                          (y0 - h / 2) * mm))
                      .line_to(((x0 + w / 2) * mm, (y0 + h / 2) * mm)).line_to(((x0 - w / 2) * mm, (y0 + h / 2) * mm))
                      .close())
            self.slit = Extrude(sketch.on(self.p.top), 20 * mm, cut=True)

    body = B.read(evaluate(Split()))
    bore = [f for f in body.faces if f.kind == "cyl" and f.concave]
    truth = 2 * math.pi - 2 * math.asin(s / (2 * r))
    assert bore and all(abs(B._turn(body, f) - truth) < 1e-6 for f in bore), [B._turn(body, f) for f in bore]
    assert not [c for c in B.corners(body) if c[0] > 0], B.corners(body)
