"""`cast-look` (info): what makes a casting read as sharp boxes, counted once for the part, on the faces it casts. None of
it stops a foundry; each is also where a casting is weak or costly.

- **sharp outside edges**: a convex edge two cast faces one half of the mould forms make, or a round under `[cast]
  corner`; the parting line's own edge stays sharp (`aicad.kits.formed.kernel.formed.outside_corners`).
- **flat slabs**: a flat wall whose two sides both hold a circle wider than `[cast] slab` times its thickness with
  nothing standing in it: it rings, warps and shows every sink; a rib or a crown breaks it up.
- **sudden sections**: a flat cast face with metal behind it of two thicknesses, the thicker over `SECTION` times the
  thinner, meeting in a step: the thick side cools last and tears (a wedge between them is not parallel, so not read)."""
import math
from functools import lru_cache

import numpy as np
import shapely
from OCP.BRepAdaptor import BRepAdaptor_Curve

from aicad.kernel.common import xyz_array
from aicad.diagnostics import INFO, Diagnostic
from aicad.kits.formed.kernel.formed import Formed, outside_corners, walls
from aicad.kernel import cnc_brep as brep
from aicad.kernel.faces import edges_of, plane_normal
from aicad.kernel.lint_common import unique_faces
from aicad.kits.cast.cast_rules import AICAD_LOOK, ENGINEERS_EDGE, SECTION

CHORDS = 12  # straight lines a curved edge is read as


def look(formed: Formed) -> list[Diagnostic]:
    """The part's `cast-look` finding, or none."""
    s = formed.settings
    corner, slab = float(s.corner.value), float(s.slab)
    sharp = [(r, faces, at) for r, faces, at in
             outside_corners(formed.body, formed.shaped, {f.index for f in formed.shaped}, formed.mould, brep, corner)
             if r < corner - 1e-6] if formed.mould.kind == "two_plate" else []
    flat = [f for f in formed.faces if f.kind == "plane"]
    pairs = walls(formed.body, flat, {f.index for f in flat}, math.inf, brep)
    spans = lru_cache(maxsize=None)(_open_span)  # by face record: a face is in several walls
    slabs = [(span / t, t, span, a, b) for t, a, b, _ in pairs
             if (span := min(spans(a), spans(b))) > slab * t]
    steps = _steps(pairs)
    said, faces = [], []
    if sharp:
        named = unique_faces(f for _, fs, _ in sharp for f in fs)
        said.append(f"{len(sharp)} outside edges sharp or under [cast] corner {corner:g}mm ({_few(formed, named)})")
        faces += named
    if slabs:
        ratio, t, span, a, b = max(slabs, key=lambda w: w[0])
        said.append(f"{len(slabs)} flat slab{'s' if len(slabs) != 1 else ''} with no rib, the worst "
                    f"{formed.text([a.face, b.face])}, {span:.0f}mm clear on a {t:.3g}mm wall, {ratio:.0f} times it "
                    f"([cast] slab {slab:g})")
        faces += [a.face, b.face]
    if steps:
        ratio, thin, thick, f = max(steps, key=lambda w: w[0])
        said.append(f"{len(steps)} sudden section change{'s' if len(steps) != 1 else ''}, the worst behind "
                    f"{formed.text([f.face])}, {thin:.3g}mm to {thick:.3g}mm (over {SECTION:g} times: a wedge no steeper "
                    f"than 1 in 4, {ENGINEERS_EDGE.title})")
        faces.append(f.face)
    if not said:
        return []
    return [formed.diag("cast-look", f"{formed.part.path} reads as a casting of boxes: {'; '.join(said)}; {AICAD_LOOK.title}: "
                                     f"round what the mould forms, crown or rib the slabs, taper the sections, and look at "
                                     f"it (aicad skill designing-castings)", unique_faces(faces), level=INFO,
                        measured=f"{len(sharp)} edges, {len(slabs)} slabs, {len(steps)} steps", expected="none")]


def _few(formed: Formed, faces, most: int = 3) -> str:
    names = list(dict.fromkeys(formed.text([f]) for f in faces))
    return ", ".join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


def _steps(pairs) -> list:
    """`[(ratio, thin, thick, face)]`: each face with parallel faces behind it at two thicknesses over `SECTION` apart."""
    behind: dict = {}
    for t, a, b, _ in pairs:
        if abs(float(np.dot(plane_normal(a.face), plane_normal(b.face)))) > 1 - 1e-6:
            for f in (a, b):
                behind.setdefault(f.index, (f, []))[1].append(t)
    return [(max(ts) / min(ts), min(ts), max(ts), f) for f, ts in behind.values() if max(ts) > SECTION * min(ts)]


def _open_span(f) -> float:
    """The diameter (mm) of the widest circle in the flat face `f` with nothing standing in it."""
    n = np.array(plane_normal(f.face), float)
    u = brep._unit(np.cross(n, (1.0, 0, 0) if abs(n[0]) < 0.9 else (0, 1.0, 0)))
    v = np.cross(n, u)
    lines = []
    for e in edges_of(f.face):
        c = BRepAdaptor_Curve(e)
        pts = [xyz_array(c.Value(float(t))) for t in np.linspace(c.FirstParameter(), c.LastParameter(), CHORDS + 1)]
        lines.append([(round(float(p @ u), 4), round(float(p @ v), 4)) for p in pts])
    # the outline's region less its holes: the piece the face's own samples lie in
    pieces = list(shapely.polygonize([shapely.node(shapely.MultiLineString(lines))]).geoms)
    inside = [shapely.Point(float(p @ u), float(p @ v)) for p, _ in brep.samples(f.face)]
    own = [piece for piece in pieces if any(piece.contains(p) for p in inside)]
    return max((2 * shapely.maximum_inscribed_circle(piece, 0.05).length for piece in own), default=0.0)
