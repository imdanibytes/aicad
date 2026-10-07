"""Benchmark (G1 Task 1, spec §1): a spline-flank gear against the first
probe's polygon gear, for build and boolean time.

    uv run python tools/quiet.py tools/bench_gear_flanks.py

Both versions use the probe's own involute (its `gearmath.half_angle`): a
15-tooth planet and a 42-tooth ring's toothed hole, module 1.2, 25deg,
0.1mm thinning, addendum 0.9m (docs/superpowers/practice/g1-probe). The
polygon version is the probe's (`gear_points`, 8 points per flank); the
spline version draws each flank with one `spline_through` of 12 points and
the tip and root with arcs. It prints, per version, the median of 3 runs of:
the planet's build, the ring's build (its hole cut from a disc), and the
checks a gearbox runs on the meshed pair: `BRepAlgoAPI_Common` and
`BRepExtrema_DistShapeShape` between the planet at (16.2, 0)mm and the ring."""
import math
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "docs/superpowers/practice/g1-probe/project/parts"))
from gearmath import gear_points, half_angle  # noqa: E402  (the probe's maths)
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common  # noqa: E402
from OCP.BRepExtrema import BRepExtrema_DistShapeShape  # noqa: E402
from OCP.gp import gp_Trsf, gp_Vec  # noqa: E402
from OCP.TopLoc import TopLoc_Location  # noqa: E402

from aicad import Extrude, Part, Sketch, mm  # noqa: E402
from aicad.kernel.evaluate import evaluate  # noqa: E402

M, PA, ADD, CUT = 1.2, math.radians(25), 0.9 * 1.2, 0.1
DED = ADD + 0.25 * M
A = M * (42 - 15) / 2  # 16.2mm: the planet-ring centre distance (the sun-planet one too)


def spline_outline(z, ha, hf, t_cut):
    """The probe's outline as a path: per tooth a root arc, a radial line
    where the root is below the base circle, a 12-point spline per flank, a
    tip arc. Tooth 0 on angle 0, counterclockwise."""
    r0 = M * z / 2
    rb, ra, rf = r0 * math.cos(PA), r0 + ha, r0 - hf
    rs = max(rf, rb)
    q = lambda r, a: (r * math.cos(a) * mm, r * math.sin(a) * mm)  # noqa: E731
    hs = half_angle(rs, z, M, PA, t_cut)
    path = Sketch.path(start=q(rf, -2 * math.pi / z + hs))
    for j in range(z):
        c = 2 * math.pi * j / z
        path = path.arc_to(q(rf, c - hs), center=(0 * mm, 0 * mm))
        if rf < rb:
            path = path.line_to(q(rs, c - hs))
        radii = [rs + (ra - rs) * i / 11 for i in range(12)]
        path = path.spline_through([q(r, c - half_angle(r, z, M, PA, t_cut)) for r in radii[1:]])
        path = path.arc_to(q(ra, c + half_angle(ra, z, M, PA, t_cut)), center=(0 * mm, 0 * mm))
        path = path.spline_through([q(r, c + half_angle(r, z, M, PA, t_cut)) for r in reversed(radii[:-1])])
        if rf < rb:
            path = path.line_to(q(rf, c + hs))
    return path.close()


def polygon_outline(z, ha, hf, t_cut):
    return Sketch.polygon(points=[(x * mm, y * mm) for x, y in gear_points(z, M, PA, ha, hf, t_cut)])


def parts(outline):
    class Planet(Part):
        def build(self):
            self.teeth = Extrude(outline(15, ADD, DED, CUT / 2), 8 * mm)

    class Ring(Part):
        def build(self):
            self.body = Extrude(Sketch.circle((M * 21 + DED + 2.4) * mm), 8 * mm)
            self.teeth = Extrude(outline(42, DED, ADD, -CUT / 2).on(self.body.end), cut=True)

    return Planet, Ring


def timed(fn):
    runs = []
    for _ in range(3):
        start = time.perf_counter()
        out = fn()
        runs.append(time.perf_counter() - start)
    return statistics.median(runs), out


def main():
    print("| version | planet build s | ring build s | common s | distance s | distance mm |")
    print("|---|---|---|---|---|---|")
    for name, outline in (("polygon (probe, 8 pts/flank)", polygon_outline), ("spline (12 pts/flank)", spline_outline)):
        planet_cls, ring_cls = parts(outline)
        t_planet, planet = timed(lambda: evaluate(planet_cls()))
        t_ring, ring = timed(lambda: evaluate(ring_cls()))
        move = gp_Trsf()
        move.SetTranslation(gp_Vec(A, 0, 0))
        placed = planet.body.shape.Moved(TopLoc_Location(move))
        t_common, _ = timed(lambda: BRepAlgoAPI_Common(placed, ring.body.shape).Shape())
        t_dist, dist = timed(lambda: BRepExtrema_DistShapeShape(placed, ring.body.shape).Value())
        print(f"| {name} | {t_planet:.3f} | {t_ring:.3f} | {t_common:.3f} | {t_dist:.3f} | {dist:.4f} |")


if __name__ == "__main__":
    main()
