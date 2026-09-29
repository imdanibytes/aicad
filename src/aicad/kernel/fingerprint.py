"""Geometry fingerprint and determinism check (spec §5.4).

`fingerprint(built)` is a sha256 over `describe(built)`, a canonical,
JSON-ready description of every solid in `built`'s tree, in tree order. It
is stable across two builds of the same deterministic part, across
processes, and changes whenever the built geometry does.

`describe()` is exposed on its own so a mismatch (`aicad.determinism`) can
say exactly what differs, entry by entry."""
import hashlib
import json

from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.TopoDS import TopoDS_Face

from aicad.kernel.evaluate import Built
from aicad.kernel.faces import area, bounds, centroid, is_planar, plane_normal, volume
from aicad.kernel.tagged import TaggedShape


def _round(x: float) -> float:
    """`round(x, 6)`, with `-0.0` normalised to `0.0` (spec §5.4)."""
    r = round(float(x), 6)
    return 0.0 if r == 0.0 else r


def _round_all(xs) -> list[float]:
    return [_round(x) for x in xs]


def _face_description(face: TopoDS_Face, tags) -> dict:
    surface = BRepAdaptor_Surface(face).GetType().name
    normal = _round_all(plane_normal(face)) if is_planar(face) else None
    return {
        "surface": surface,
        "area": _round(area(face)),
        "centroid": _round_all(centroid(face)),
        "normal": normal,
        "tags": sorted(tag.canonical() for tag in tags),
    }


def _sort_key(face: dict):
    return (face["surface"], face["area"], face["centroid"], face["tags"])


def _solid_description(path: str, tagged: TaggedShape) -> dict:
    faces = [_face_description(key.face, tags) for key, tags in tagged.table.faces.items()]
    faces.sort(key=_sort_key)
    return {
        "path": path,
        "volume": _round(volume(tagged.shape)),
        "bounds": _round_all(bounds(tagged.shape)),
        "faces": faces,
    }


def _walk(built: Built):
    """`(part path, TaggedShape)` for every solid in `built`'s tree, in tree
    order (this part's own body, then each child in build order)."""
    if built.body is not None:
        yield built.part.path, built.body
    for child in built.children.values():
        yield from _walk(child)


def describe(built: Built) -> list[dict]:
    """The canonical, pre-hash description of every solid in `built`, in
    tree order: for each, its part path, volume and bounding box, and its
    faces (sorted by surface type, area, centroid, tags), each with its
    surface type, area, centroid, planar normal (`None` for a curved face)
    and sorted tag paths, by canonical role names (`base.end`, not the
    alias `base.top`), so a `Box` and the `Extrude` it stands for describe
    alike. Every float is rounded to 1e-6."""
    return [_solid_description(path, tagged) for path, tagged in _walk(built)]


def fingerprint(built: Built) -> str:
    """A sha256 hex digest over `describe(built)`: stable across two builds
    of the same deterministic part and across processes; changes whenever
    the built geometry does."""
    data = json.dumps(describe(built), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()
