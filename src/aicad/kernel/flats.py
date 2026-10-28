"""`WrenchFlats`' geometry (`aicad.core.flats`): the flats cut across the body's round about the frame's n, from its
origin `length` along +n.

The tool is the band round the axis that the flats remove: a cylinder past the body's farthest reach from the axis,
`length` long, less the prism the flats leave (a slab `af` thick for two flats, a hexagon `af` across its flats for
six), whose faces are tagged by where they lie: a plane square to the axis a `shoulder`, every other face a `flat`
(the cylinder's own faces lie outside the body, so none survives). Before it cuts, the material's diameter in the
band (its common with the cylinder, read about the axis) is checked: flats as wide as it cut nothing, and flats
narrower than `LEAST_FLAT` of their width across give a spanner only corners to bear on; each is refused with the
sizes that fit."""
import math

import numpy as np
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_Transform
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.Bnd import Bnd_Box
from OCP.gp import gp_Ax2, gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from aicad.core.flats import LEAST_FLAT, nearest
from aicad.kernel.faces import FaceKey, faces_of, is_planar, plane_normal, volume
from aicad.kernel.frames import Frame
from aicad.kernel.nondestructive import nd_common, nd_cut
from aicad.kernel.ops import _note_tool, cut
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag, TagTable

SQUARE = 1 - 1e-6  # |cos| of a face's normal with the axis this close: square to it (a shoulder)
MARGIN = 1.0  # mm the tool reaches past the body, and its keep prism past the band's ends
EMPTY = 1e-6  # mm³: a common this small is no material


def _unit(v) -> np.ndarray:
    v = np.asarray(v, float)
    return v / float(np.linalg.norm(v))


def axes(frame: Frame, angle: float) -> tuple:
    """`(origin, m, t, n)`: the axis' origin and direction `n`, `m` the first flat's outward normal (the frame's u
    turned `angle` deg about n) and `t = n x m`."""
    n, u, v = _unit(frame.n), _unit(frame.u), _unit(frame.v)
    a = math.radians(angle)
    m = math.cos(a) * u + math.sin(a) * v
    return np.asarray(frame.origin, float), m, np.cross(n, m), n


def keep_section(af: float, flats: int, reach: float) -> list[tuple[float, float]]:
    """The section (m, t) the flats leave: a slab `af` across for two flats, `reach` long; a hexagon `af` across its
    flats for six, its first flat facing +m."""
    a = af / 2
    if flats == 2:
        return [(-a, -reach), (a, -reach), (a, reach), (-a, reach)]
    r = a / math.cos(math.pi / 6)  # the corner's radius
    return [(r * math.cos(math.radians(30 + 60 * k)), r * math.sin(math.radians(30 + 60 * k))) for k in range(6)]


def _prism(loc, section, z0: float, z1: float):
    o, m, t, n = loc
    poly = BRepBuilderAPI_MakePolygon()
    for pm, pt in section:
        poly.Add(gp_Pnt(*map(float, o + pm * m + pt * t + z0 * n)))
    poly.Close()
    face = BRepBuilderAPI_MakeFace(poly.Wire(), True).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(*map(float, (z1 - z0) * n))).Shape()


def _local(shape, loc):
    """`shape` moved into the axes `loc` (the axis along z, the first flat's normal along x)."""
    o, m, t, n = loc
    trsf = gp_Trsf()
    trsf.SetTransformation(gp_Ax3(gp_Pnt(*map(float, o)), gp_Dir(*map(float, n)), gp_Dir(*map(float, m))))
    return BRepBuilderAPI_Transform(shape, trsf, True).Shape()


def _box(shape, loc) -> tuple[float, ...]:
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(_local(shape, loc), box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()


def reach_of(shape, loc) -> float:
    """How far `shape` reaches from the axis (mm) across its box about it, the larger half-width: exact for a round
    turned about it (the diameter the flats are cut across)."""
    x0, y0, _, x1, y1, _ = _box(shape, loc)
    return max(abs(x0), abs(x1), abs(y0), abs(y1))


def flat_width(af: float, flats: int, d: float) -> float:
    """The width of each flat `af` across cut on a round `d` across: the chord at `af / 2`, at most a hexagon's
    side."""
    chord = 2 * math.sqrt(max((d / 2) ** 2 - (af / 2) ** 2, 0.0))
    return chord if flats == 2 else min(chord, af / math.sqrt(3))


def flats(body: TaggedShape | None, frame: Frame, feature) -> TaggedShape:
    """`body` with `feature`'s flats cut (the module's docstring)."""
    from aicad.core.graph import ModelError

    if body is None:
        raise ModelError(f"needs an existing round to cut the wrench flats {feature.path} across: a Revolve or a "
                         f"Cylinder before it", path=feature.path, code="needs-body", source=feature._source)
    af, length, n_flats = feature.af, feature.length, feature.flats
    loc = axes(frame, feature.angle)
    o, m, t, n = loc
    x0, y0, _, x1, y1, _ = _box(body.shape, loc)
    outer = max(abs(x0), abs(x1)) + max(abs(y0), abs(y1)) + MARGIN  # past every corner of the box about the axis
    band = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*map(float, o)), gp_Dir(*map(float, n)), gp_Dir(*map(float, m))),
                                    outer, length).Shape()
    common = nd_common(body.shape, band).Shape()
    z0, z1 = feature_span(frame, feature)
    if volume(common) <= EMPTY:
        raise KernelOpError(feature, f"WrenchFlats {feature.text} finds no material from {z0} to {z1} along its "
                                     f"axis: place it on the round it is cut across (.on(face) or .at(x, y, z))",
                            code="no-effect")
    d = 2 * reach_of(common, loc)
    if af >= d - 1e-6:
        raise KernelOpError(feature, f"WrenchFlats {feature.text} is not smaller than the diameter it is cut across "
                                     f"(Ø{d:.4g}mm, {z0} to {z1} along its axis): it leaves no flat; fix: "
                                     f"{_fits(af, d)}a larger diameter", code="no-effect")
    width = flat_width(af, n_flats, d)
    if width < LEAST_FLAT * af - 1e-9:
        raise KernelOpError(feature, f"WrenchFlats {feature.text} on Ø{d:.4g}mm leaves flats {width:.3g}mm wide, "
                                     f"under a quarter of their width across ({LEAST_FLAT * af:.3g}mm): a spanner "
                                     f"would bear on their corners; fix: {_fits(af, d)}a larger diameter",
                            code="feature-failed")
    keep = _prism(loc, keep_section(af, n_flats, outer + MARGIN), -MARGIN, length + MARGIN)
    tool = nd_cut(band, keep).Shape()
    table = {}
    for f in faces_of(tool):
        square = is_planar(f) and abs(float(np.asarray(plane_normal(f)) @ n)) > SQUARE
        table[FaceKey(f)] = frozenset({Tag(feature, "shoulder" if square else "flat")})
    _note_tool(feature, None, tool)
    return cut(body, TaggedShape(tool, TagTable(table)), feature)


def _fits(af: float, d: float) -> str:
    """The fix's sizes: the standard widths across flats nearest `af` that leave flats a spanner bears on, on a round
    `d` across (at most `d / sqrt(1 + LEAST_FLAT²)`), or none."""
    most = d / math.sqrt(1 + LEAST_FLAT ** 2)
    fits = nearest(af, below=most)
    if not fits:
        return f"no standard width across flats fits Ø{d:.4g}mm; "
    return f"af={' or '.join(f'{s:g}' for s in fits)}*mm (at most {most:.3g}mm on Ø{d:.4g}mm), or "


def feature_span(frame: Frame, feature) -> tuple[str, str]:
    """The band's two ends in the part's own coordinates, as a message names them."""
    o = np.asarray(frame.origin, float)
    e = o + feature.length * _unit(frame.n)
    return tuple("(" + ", ".join(f"{c:.4g}" for c in p) + ")mm" for p in (o, e))
