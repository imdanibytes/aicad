"""A flat seal's clamp, measured (`aicad.kits.fluid.washers.seated`): how far the placed model squeezes a washer, a
gasket or a diaphragm's rim.

Lines parallel to the seal's own z axis (its part's, as placed) at `RINGS` radii from the axis out to the seal's
outside and `TURNS` angles about the axis; along each, the seal's material is a span [a, b] (its free thickness there, drawn uncompressed), and
the other placed bodies' spans that overlap it are the parts that clamp it (another seal, a ring or a washer, never
clamps one). Where a part overlaps it from below and another from above, the free length left between them is the
seal's clamped height h, and 1 - h / t (t its free thickness, the declaration's) its compression there; where the
two meet through it, h is 0 (crushed through). Lines that meet a clamp on one side only, or none, are not clamped (a land that
stops short of the seal, a washer lying loose). The check holds the least and the most compression of the clamped
lines against the range, and the least one's seating stress."""
import itertools
import math

from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt, gp_Vec
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.TopAbs import TopAbs_IN

from aicad.checks import FAIL, PASS, CheckResult
from aicad.kernel.evaluate import Built
from aicad.kernel.measure.base import _local_text, _placed_bodies, _result
from aicad.kernel.units import resolve
from aicad.kits.fluid.washers import COMPRESSION, GASKET, GASKET_M
from aicad.traits import has

RINGS = 24  # radii from its axis out to its outside
TURNS = 4  # angles about its axis
EPS = 1e-4
TOUCH = 0.01  # mm: a face this near the seal's bears on it


class _Body:
    """A shape's line intersector and classifier, loaded once."""

    def __init__(self, shape):
        self.shape = shape
        self.rays = IntCurvesFace_ShapeIntersector()
        self.rays.Load(shape, 1e-6)
        self.classifier = BRepClass3d_SolidClassifier(shape)
        self.box = Bnd_Box()
        BRepBndLib.Add_s(shape, self.box)

    def spans(self, line: gp_Lin, lo: float, hi: float) -> list[tuple[float, float]]:
        """The intervals of `line`'s parameter in [lo, hi] inside the shape: its crossings, each interval kept when
        its middle classifies in."""
        self.rays.Perform(line, lo, hi)
        n = self.rays.NbPnt() if self.rays.IsDone() else 0
        edges = [lo, *sorted({self.rays.WParameter(k) for k in range(1, n + 1)}), hi]
        out = []
        for a, b in itertools.pairwise(edges):
            if b - a < 1e-6:
                continue
            self.classifier.Perform(_at(line, (a + b) / 2), 1e-7)
            if self.classifier.State() == TopAbs_IN:
                if out and abs(out[-1][1] - a) < 1e-6:
                    out[-1] = (out[-1][0], b)
                else:
                    out.append((a, b))
        return out


def _at(line: gp_Lin, t: float) -> gp_Pnt:
    return line.Location().Translated(gp_Vec(line.Direction()).Multiplied(t))


def _axis(built: Built):
    """The seal's z axis in the world: (origin, direction)."""
    o, z = gp_Pnt(0, 0, 0), gp_Vec(0, 0, 1)
    if built.placement is not None:
        o, z = o.Transformed(built.placement), z.Transformed(built.placement)
    return (o.X(), o.Y(), o.Z()), (z.X(), z.Y(), z.Z())


def _perp(d) -> tuple:
    """A unit vector square to `d`."""
    a = (1.0, 0.0, 0.0) if abs(d[0]) < 0.9 else (0.0, 1.0, 0.0)
    u = (d[1] * a[2] - d[2] * a[1], d[2] * a[0] - d[0] * a[2], d[0] * a[1] - d[1] * a[0])
    n = math.sqrt(sum(c * c for c in u))
    return tuple(c / n for c in u)


def clamps(seal_built: Built, seal: "_Body", others: list, thickness: float | None = None) -> tuple[list, int]:
    """Each clamped line's (compression share, free thickness, clamped height, point), and the count of lines through
    the seal that nothing clamps from both sides, as `(rows, loose)`. `thickness` the seal's free thickness (mm;
    default its span along each line, as drawn)."""
    origin, d = _axis(seal_built)
    u = _perp(d)
    v = (d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0])
    lo_c, hi_c = seal.box.CornerMin(), seal.box.CornerMax()
    corners = [(x, y, z) for x in (lo_c.X(), hi_c.X()) for y in (lo_c.Y(), hi_c.Y()) for z in (lo_c.Z(), hi_c.Z())]
    reach = max(math.dist(c, origin) for c in corners) + 1.0
    radius = max(math.sqrt(max(math.dist(c, origin) ** 2 - sum((a - o) * k for a, o, k in zip(c, origin, d)) ** 2,
                               0.0)) for c in corners)
    near = []
    for body in others:
        if not body.box.IsOut(seal.box):
            near.append(body)
    rows, loose = [], 0
    for i in range(RINGS):
        r = radius * (i + 0.5) / RINGS
        for k in range(TURNS):
            ang = 2 * math.pi * k / TURNS
            w = tuple(math.cos(ang) * a + math.sin(ang) * b for a, b in zip(u, v))
            start = tuple(o + r * c - reach * e for o, c, e in zip(origin, w, d))
            line = gp_Lin(gp_Pnt(*start), gp_Dir(*d))
            for a, b in seal.spans(line, 0.0, 2 * reach):
                below = above = None
                for body in near:
                    for c0, c1 in body.spans(line, a - 0.5, b + 0.5):
                        if c0 < a + EPS and c1 > a - TOUCH:  # it bears on the seal from below
                            below = max(c1, a) if below is None else max(below, c1)
                        if c1 > b - EPS and c0 < b + TOUCH:  # from above
                            above = min(c0, b) if above is None else min(above, c0)
                if below is None or above is None:
                    loose += 1
                    continue
                h, t = max(above - below, 0.0), thickness or (b - a)
                p = _at(line, (a + b) / 2)
                rows.append((1 - h / t, t, h, (p.X(), p.Y(), p.Z())))
    return rows, loose


def run_seated(node: Built, decl, call) -> CheckResult:
    targets = list(_all(resolve(node, decl.seal, None, named=False)))
    ids = {id(b) for b in targets}
    bodies = list(_placed_bodies(node))
    seal = [(b, _Body(body.shape)) for b, body in bodies if id(b) in ids]
    others = [_Body(body.shape) for b, body in bodies if id(b) not in ids and not has(b.part, "seal")]
    t = decl.thickness.value if decl.thickness is not None else None
    rows, loose = [], 0
    for built, shape in seal:
        got, n = clamps(built, shape, others, t)
        rows += got
        loose += n
    p = decl.pressure.value
    if not rows:
        return _result(node, decl, FAIL, f"{decl.label}: nothing clamps it: no part overlaps it from both sides "
                                         f"along its axis (a land that misses it, or a gap the joint leaves)")
    lo, hi = COMPRESSION
    least, most = min(rows), max(rows)
    stress, need = decl.modulus * max(least[0], 0.0), GASKET_M * p
    share = len(rows) / (len(rows) + loose)
    text = (f"compressed {least[0]:.0%} to {most[0]:.0%} where clamped ({least[2]:.2f} to {most[2]:.2f}mm of its "
            f"{least[1]:.2f}mm), over {share:.0%} of its land; seating {stress:.2f}MPa against m {GASKET_M:g} x "
            f"{p * 10:g}bar = {need:.2f}MPa ({GASKET.title}, typical)")
    faults = []
    if least[0] < lo - 1e-9:
        faults.append(f"it is compressed only {least[0]:.0%} at {_local_text(node, least[3])}, under {lo:.0%}: "
                      f"a closer clamp")
    if most[0] > hi + 1e-9:
        faults.append(f"it is compressed {most[0]:.0%} at {_local_text(node, most[3])}, over {hi:.0%}: a stop "
                      f"that leaves it more room")
    if stress < need - 1e-12:
        faults.append(f"its seating stress {stress:.2f}MPa is under {need:.2f}MPa")
    if faults:
        worst = least if least[0] < lo else most
        return _result(node, decl, FAIL, f"{decl.label}: {'; '.join(faults)}. {text}", location=worst[3])
    return _result(node, decl, PASS, f"{decl.label}: {text}", f"{least[0]:.0%} to {most[0]:.0%}",
                   f"{lo:.0%} to {hi:.0%}", location=least[3])


def _all(node: Built):
    yield node
    for c in node.children.values():
        yield from _all(c)
