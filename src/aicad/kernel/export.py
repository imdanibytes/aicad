"""`export(result, fmt)` (plan 1d Task 5): write a build's solids to a
file a printer or another CAD tool reads.

- `stl`: binary STL, written by `StlAPI_Writer` after meshing.
- `3mf`: a 3MF package (core spec, units in mm) written by hand: a zip of
  `[Content_Types].xml`, `_rels/.rels` and `3D/3dmodel.model`, holding one
  `<object type="model">` per solid (named by its part's path; vertices
  deduplicated per object) and one build `<item>` per object.
- `step`: STEP AP214, units in mm. A part (no children but Tools) is flat
  (`STEPControl_Writer`): one product per solid named by its part's path. An
  assembly is structured (M6c spec §4, `kernel.xcaf.plain_step`): a product
  per part class and congruent body, named `<Class> <first instance path>`,
  an instance per placement named by its path, an assembly product per
  sub-assembly, so a pattern of 40 screws writes one screw's solid.

The file is `<out_dir>/<part path>.<ext>`: `out_dir` defaults to `out/`
under the project root (`BuildResult.root`, else the one `find_root` finds
from the working directory). `part` (a `Part` or its dotted path, full or
relative to the root) exports that subtree; the default is the whole tree.
Bodies are placed (as mated). The same build gives byte-identical files:
meshing is serial, the zip carries fixed timestamps and the STEP header a
fixed time stamp. The build's own shapes are never meshed: a copy is.

Meshing tolerance (`mesh_tolerance`): the linear deflection is a quarter of
the profile's layer height (0.05mm by default), finer than any printer
resolves; the angular deflection is a constant 0.2rad (about 11deg).

The reply is `{"format", "files": [{"path", "bytes", "format", "part"}],
"triangles"? (stl and 3mf), "warnings", "failed_checks", "note"?}`. Paths
are absolute. `warnings` counts unsuppressed warnings; `failed_checks`
names the failed checks (`part.check`), which do not block an export: the
`note` says so. Only an unsuppressed error diagnostic blocks it.

With `each` (M6a spec §5) every part with a body in the subtree is its
own file, `<out_dir>/print/<part path>.<ext>`, in its print pose
(`print_pose`: the part's own body, as the print lints judge it, turned so
its print direction (L1: its own `print_direction`, an ancestor's or the
profile's) is +z, its lowest point on z = 0, its footprint centred
on the origin); a part pattern whose instances are alike (congruent as
modelled: `_same_body`) is one file, and its reply entry says how many
(`count`); an unlike instance is its own file (`<pattern>[i]`). Tools and
bodiless parts are not written. A machined piece (a process with no print
pose, `Process.print_pose`: cnc; router probe) is no print: it is its STEP, whatever the format asked (the
file a CAM program reads; a mesh loses the exact faces and arcs), its body as
modelled in its own axes, at `<out_dir>/machine/<part path>.step`. The reply
gains `"each": true` and each file's `part`, `count` and (stl, 3mf)
`triangles`; a machined file's entry has its `"process"` (`"cnc"`) and format
`step`.

A user mistake is never raised: the reply is `{"format", "error": {"code",
"message", "errors"?}}` with code `export-blocked` (the build has errors,
listed as diagnostics in `errors`), `bad-export-args` (an unknown format, or
a `part` that is not a part), `unknown-path`, `needs-body` (nothing in the
subtree has a body) or `export-failed` (the kernel failed to write it, or
the file could not be written: `out_dir` unwritable, or under a file).
Only an aicad bug raises."""
import io
import math
import os
import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from xml.sax.saxutils import quoteattr

from OCP.APIHeaderSection import APIHeaderSection_MakeHeader
from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Tool
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy, BRepBuilderAPI_Transform
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Quaternion, gp_Trsf, gp_Vec
from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from aicad.kernel import pmi
from aicad.kernel.nondestructive import BooleanFailed, nd_cut
from aicad.kernel.occt_errors import OCCT_ERRORS
from aicad.kernel.step_body import unwritten, writable
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Controller, STEPControl_Writer
from OCP.StepBasic import StepBasic_Product
from OCP.StlAPI import StlAPI_Writer
from OCP.TCollection import TCollection_HAsciiString
from OCP.TopLoc import TopLoc_Location

from aicad.core.units import value_text
from aicad.diagnostics import ERROR, INTERNAL, WARNING
from aicad.errors import AicadError
from aicad.kernel.faces import edges_of, faces_of, solids_of, surface_props, vertices_of, exact_volume
from aicad.kernel.query import part_node
from aicad.process import (EXPORT_FORMATS, export_hooks, named, print_direction_of, printer_settings, process_of,
                           processes)
from aicad.profile import Profile, find_root
from aicad.timing import timed
from aicad.kernel.common import compound as _compound, quiet

FORMATS = ("stl", "3mf", "step")  # the geometry formats
BAD_ARGS_CODE = "bad-export-args"
ANGULAR_DEFLECTION = 0.2  # rad
STEP_TIME_STAMP = "2000-01-01T00:00:00"  # fixed, so the file is byte-reproducible
ZIP_TIME = (1980, 1, 1, 0, 0, 0)

NS_3MF = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
    "</Types>\n"
)
RELS = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
    'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
    "</Relationships>\n"
)


class ExportBlocked(AicadError):
    """The build has unsuppressed errors; `errors` are their diagnostics."""

    code = "export-blocked"

    def __init__(self, errors):
        self.errors = list(errors)
        n = len(self.errors)
        listed = "; ".join(f"{d.path}: {d.code}" for d in self.errors)
        super().__init__(
            f"export refused: the build has {n} error{'s' if n != 1 else ''} to fix first ({listed})"
        )


class ExportFailed(AicadError):
    code = "export-failed"


def mesh_tolerance(profile: Profile) -> tuple[float, float]:
    """`(linear deflection mm, angular deflection rad)` for meshing under
    `profile`: a quarter of its layer height, and a constant angle."""
    return printer_settings(profile).layer_height.value / 4, ANGULAR_DEFLECTION


def needs_checks(fmt: str) -> str | None:
    """Why the format `fmt` cannot be written from a build that ran no checks, or None where it can."""
    if fmt in FORMATS:
        return None
    if fmt == "fab":
        from aicad.kernel.fab_export import NO_CHECKS

        return NO_CHECKS
    hook = export_hooks().get(fmt)
    return None if hook is None else getattr(named(hook), "needs_checks", None)


@timed("export")
def export(result, fmt: str, *, part=None, out_dir=None, profile: Profile | None = None, each: bool = False,
           suffix: str = "") -> dict:
    """Write `result`'s solids (a `BuildResult`) as `fmt`; see the module
    docstring. `profile` sets the mesh tolerance (default: the build's).
    With `each` (M6a), one file per part with a body, in its print pose. `suffix` ends
    the file's name (`replies.pose_suffix`: a `result` put at a pose).
    Never raises for a user mistake."""
    try:
        kit = export_hooks().get(fmt.lower()) if isinstance(fmt, str) and fmt.lower() not in EXPORT_FORMATS else None
        if kit is not None:  # a kit's own format (the sheet kit's flat patterns, the cables' cut list and harness)
            return named(kit)(result, part=part, out_dir=out_dir, profile=profile, each=each)
        if isinstance(fmt, str) and fmt.lower() == "fab":  # F1: the fab pack, from the checked build
            from aicad.kernel.fab_export import export_fab

            return export_fab(result, out_dir=out_dir, profile=profile, part=part, each=each)
        out = (_export_each(result, fmt, part, out_dir, profile) if each else
               _export(result, fmt, part, out_dir, profile, suffix))
    except AicadError as err:
        if err.code in INTERNAL:  # an aicad bug, not the user's mistake
            raise
        error = {"code": err.code, "message": str(err)}
        if isinstance(err, ExportBlocked):
            error["errors"] = [d.to_dict() for d in err.errors]
        return {"format": fmt, "error": error}
    return out


def _prepared(result, fmt, part, out_dir, profile):
    """`(format, node, profile, out_dir)` after the refusals both paths
    share: an unknown format, a build with errors or no geometry, a Tool."""
    name = fmt.lower() if isinstance(fmt, str) else fmt
    if name not in FORMATS:
        raise AicadError(f"unknown export format {value_text(fmt)}; use one of {', '.join(FORMATS)}, cables, or fab",
                         code=BAD_ARGS_CODE)
    blocked(result)
    node = result.built if part is None else part_node(result.built, part)
    if node.part.kind == "tool":
        raise AicadError(f"{node.part.path}: nothing to export: it is a Tool, which only cuts and carries no "
                         "material; export the part it cuts", code="needs-body")
    profile = profile or getattr(result, "profile", None) or Profile()
    return name, node, profile, out_root(result, out_dir)


def out_root(result, out_dir) -> Path:
    """Where an export writes: `out_dir`, else `out/` under the project root (W1: `--format cables` shares it)."""
    if out_dir is None:
        root = Path(result.root) if getattr(result, "root", None) is not None else find_root(Path.cwd())
        out_dir = root / "out"
    return Path(out_dir).resolve()


def blocked(result) -> None:
    """Refuse a build with unsuppressed errors (`export-blocked`) or no geometry (`needs-body`): every format's."""
    errors = [d for d in result.diagnostics if d.level == ERROR and d.suppressed_reason is None]
    if errors:
        raise ExportBlocked(errors)
    if result.built is None:
        raise AicadError("nothing to export: the build made no geometry", code="needs-body")


def file_tail(result, out: dict) -> dict:
    """The warnings, failed checks and their note, which never block an export."""
    out["warnings"] = sum(1 for d in result.diagnostics if d.level == WARNING and d.suppressed_reason is None)
    failed = [f"{c.path}.{c.name}" for c in result.checks if not c.passed]
    out["failed_checks"] = failed
    if failed:
        n = len(failed)
        out["note"] = (f"exported with {n} failed check{'s' if n != 1 else ''} ({', '.join(failed)}): "
                       "failed checks do not block export")
    elif getattr(result, "checked", True) is False:  # W1: --no-checks: none failed because none ran
        out["note"] = "checks not run (--no-checks): no check failed because none ran"
    return out


def _write_format(name: str, bodies, profile: Profile, path_name: str, marks: tuple = ()) -> tuple[bytes, int | None]:
    """`(data, triangles)` of `bodies` written as `name` (`triangles` None for STEP, which alone carries `marks`,
    `kernel.pmi`), a kernel failure `export-failed` naming `path_name`."""
    try:
        if name == "stl":
            return _stl(bodies, profile)
        if name == "3mf":
            return _3mf(bodies, profile)
        return step_of(bodies, path_name, marks), None
    except OCCT_ERRORS as err:
        raise ExportFailed(f"{path_name}: the kernel failed to write {name} ({err})") from None


def safe_path(base: Path, *parts: str) -> Path:
    """Join `parts` under `base` as single path segments, refusing separators, null bytes or escapes."""
    if not parts:
        raise ExportFailed("empty export path")
    root = base.resolve()
    target = root
    for seg in parts:
        if not seg or "/" in seg or "\\" in seg or "\x00" in seg or seg in (".", ".."):
            raise ExportFailed(f"unsafe export path segment {seg!r}: path must stay inside {root}")
        target = target / seg
    resolved = target.resolve()
    if not resolved.is_relative_to(root):
        raise ExportFailed(f"export path {resolved} escapes output directory {root}")
    return target


def _export(result, fmt, part, out_dir, profile, suffix="") -> dict:
    name, node, profile, out_dir = _prepared(result, fmt, part, out_dir, profile)
    bodies = node.bodies()
    if not bodies:
        raise AicadError(f"{node.part.path}: nothing to export: no part in it has a body", code="needs-body")
    path = safe_path(out_dir, f"{node.part.path}{suffix}.{name}")
    structure = {}
    if name == "step" and _structured(node):
        from aicad.kernel.xcaf import plain_step

        data, stats = plain_step(node, profile)
        triangles = None
        # what the reply states (M6c): every product the file holds, and the part instances of its tree
        structure = {"products": stats.products + stats.assemblies, "instances": stats.placed}
    else:
        marks = pmi.marks_of(node) if name == "step" and len(bodies) == 1 else ()
        data, triangles = _write_format(name, bodies, profile, node.part.path, marks)
    write_file(path, data)

    out: dict = {"format": name, "files": [{"path": str(path), "bytes": len(data), "format": name,
                                            "part": node.part.path, **structure}]}
    if triangles is not None:
        out["triangles"] = triangles
    return file_tail(result, out)


def _structured(node) -> bool:
    """Whether `node`'s plain STEP is an assembly's (M6c spec §4): it has a child that is not a Tool."""
    return any(child.part.kind != "tool" for child in node.children.values())


# --- per-piece print files (M6a) ----------------------------------------------------------------------

PRINT_DIR = "print"  # `--each` writes under <out>/print/ (M6a spec §5)
MACHINE_DIR = "machine"  # and a machined piece's STEP (no print pose: cnc) under <out>/machine/ (router probe)


def _box(shape) -> tuple[gp_Pnt, gp_Pnt]:
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    return box.CornerMin(), box.CornerMax()


def print_trsf(shape, direction) -> gp_Trsf:
    """The move `print_pose` makes (L1: `render --print` applies it to a tagged body): turn `direction` (in the
    part's own axes) to +z, then put the lowest point on z = 0 and centre the footprint on the origin."""
    n = math.sqrt(sum(float(c) ** 2 for c in direction))
    d = tuple(float(c) / n for c in direction)
    turn = gp_Trsf()
    if d[2] < -1 + 1e-12:  # straight down: half a turn about x
        turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(1, 0, 0)), math.pi)
    elif d[2] < 1 - 1e-12:
        turn.SetRotation(gp_Quaternion(gp_Vec(*d), gp_Vec(0, 0, 1)))
    lo, hi = _box(BRepBuilderAPI_Transform(shape, turn, True).Shape())
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(-(lo.X() + hi.X()) / 2, -(lo.Y() + hi.Y()) / 2, -lo.Z()))
    return move.Multiplied(turn)


def print_pose(shape, direction):
    """`shape` (a part's body as modelled) turned so `direction` (its print direction, in its own axes, as the
    print lints judge: L1, the part's own, `print_direction_of`) is +z, its lowest point on z = 0 and its
    footprint centred (M6a spec §5). A copy: the build's shape is never moved."""
    return BRepBuilderAPI_Transform(shape, print_trsf(shape, direction), True).Shape()


def with_bodies(node):
    """Every node in `node`'s subtree with a body of its own, in tree
    order; a Tool's subtree left out."""
    if node.part.kind == "tool":
        return
    if node.local_body is not None:
        yield node
    for child in node.children.values():
        yield from with_bodies(child)


SAME_BODY_TOLERANCE = 1e-6  # relative, on volume: `_same_body`'s cheap first test
SAME_BODY_GAP = 1e-7  # mm (Precision::Confusion): how thick, over a body's surface, its two-way cut may be
SAME_BODY_MIN = 1e-6  # mm³: the least two-way cut ever allowed


def _topology(shape) -> tuple[int, int, int]:
    return len(faces_of(shape)), len(edges_of(shape)), len(vertices_of(shape))


def _same_body(a, b) -> bool:
    """Whether two pattern instances' bodies are congruent in their own
    frames, so one file prints both: the same effective cache key (an
    instance no Cut changed keeps its prototype's), else the same face, edge
    and vertex counts and volume, and a two-way cut (a - b, b - a) that
    leaves no volume beyond `SAME_BODY_MIN` mm³, or `SAME_BODY_GAP` mm over
    the body's surface (instances cut alike by their own Cuts). The counts
    come first and are cheap. In doubt (a cut fails), not alike: the
    instance gets its own file. Volume and box alone are not enough: a notch
    on +x and one on -x match both; nor is a volume within a relative
    tolerance and a Common covering it (a 1mm pilot hole in one
    of three 300 x 300 x 10mm plates passed both, and the STEP lost its
    faces). A part whose body its assembly solves after placing it (a cable,
    a belt: `solved_by_owner`) is compared by its body alone: its cache key
    is its declaration's, the same for two cables of one spec on different
    routes (the pack's assembly STEP drew Y's cable with X's
    body)."""
    if a.key is not None and a.key == b.key and not getattr(type(a.part), "solved_by_owner", False):
        return True
    sa, sb = a.local_body.shape, b.local_body.shape
    if _topology(sa) != _topology(sb):
        return False
    va, vb = exact_volume(sa), exact_volume(sb)
    if abs(va - vb) > SAME_BODY_TOLERANCE * max(1.0, abs(va)):
        return False
    allowed = max(SAME_BODY_MIN, SAME_BODY_GAP * surface_props(sa).Mass())
    try:
        return all(exact_volume(nd_cut(x, y).Shape()) <= allowed for x, y in ((sa, sb), (sb, sa)))
    except (BooleanFailed, *OCCT_ERRORS):
        return False


def pieces(node) -> list[tuple[str, int, object]]:
    """`(path, count, node)` of each part with a body in `node`'s subtree
    (M6a spec §5): a part pattern's alike instances are one piece named by
    the pattern (`kit.posts`), counted; an instance unlike the first is its
    own (`kit.posts[1]`), as is an instance exported on its own (`node`).
    A pattern of assemblies is not folded: each instance's parts are their
    own pieces."""
    out, firsts = [], {}
    for b in with_bodies(node):
        made = b.part.__dict__.get("_pattern")
        if made is None or b is node:
            out.append([b.part.path, 1, b])
            continue
        pattern = made[0]
        first = firsts.get(id(pattern))
        if first is None:
            firsts[id(pattern)] = entry = [pattern.path, 1, b]
            out.append(entry)
        elif _same_body(first[2], b):
            first[1] += 1
        else:
            out.append([b.part.path, 1, b])
    return [tuple(e) for e in out]


def _made(found: list, profile) -> tuple[list, list[dict]]:
    """`found` (`pieces`) less its bought-in parts, and those skipped: when any piece has a
    making process (fdm, sls, cnc), a piece of effective process `"none"` (a board, a motor: bought in) is not a
    print file and is left out, `{"part", "process", "why"}`; when none has one (a project with no process), every
    piece is written, as before."""
    kinds = [process_of(built.part, profile).value for _, _, built in found]
    if all(kind == "none" for kind in kinds):
        return found, []
    kept = [piece for piece, kind in zip(found, kinds) if kind != "none"]
    skipped = [{"part": path, "process": "none", "why": "bought in"}
               for (path, _, _), kind in zip(found, kinds) if kind == "none"]
    return kept, skipped


def _machined(path: str, count: int, built, kind: str, profile, out_dir: Path) -> dict:
    """A machined piece's file (a `kind` with no print pose, `Process.print_pose`: cnc; router probe): its STEP, the file a CAM program reads, whatever `fmt` the
    export asked for (a mesh loses the exact faces and arcs), its body as modelled in its own axes (no print pose: a
    machinist sets the work's zero), at `<out_dir>/machine/<path>.step`."""
    bodies = [(SimpleNamespace(part=SimpleNamespace(path=path)), SimpleNamespace(shape=built.local_body.shape))]
    data, _ = _write_format("step", bodies, profile, path, pmi.marks_of(built))
    target = safe_path(out_dir, MACHINE_DIR, f"{path}.step")
    write_file(target, data)
    return {"path": str(target), "bytes": len(data), "format": "step", "part": path, "count": count,
            "process": kind}


def _export_each(result, fmt, part, out_dir, profile) -> dict:
    """`export(..., each=True)`: a file per piece (`pieces`), its body in
    its print pose (`print_pose`), at `<out_dir>/print/<path>.<ext>`; a
    machined piece (no print pose: cnc) as its STEP in its own axes at `<out_dir>/machine/<path>.step` (`_machined`); a
    bought-in piece beside made ones skipped (`_made`). Each piece is posed along its own print direction
    (L1: `print_direction_of`)."""
    name, node, profile, out_dir = _prepared(result, fmt, part, out_dir, profile)
    found = pieces(node)
    if not found:
        raise AicadError(f"{node.part.path}: nothing to export: no part in it has a body", code="needs-body")
    found, skipped = _made(found, profile)
    files, total = [], 0
    for path, count, built in found:
        kind = process_of(built.part, profile).value
        if not processes()[kind].print_pose:
            files.append(_machined(path, count, built, kind, profile, out_dir))
            continue
        posed = print_pose(built.local_body.shape, print_direction_of(built.part, profile).value)
        # the writers read `node.part.path` and `body.shape`: this piece, named by its path, as posed
        bodies = [(SimpleNamespace(part=SimpleNamespace(path=path)), SimpleNamespace(shape=posed))]
        data, triangles = _write_format(name, bodies, profile, path)
        target = safe_path(out_dir, PRINT_DIR, f"{path}.{name}")
        write_file(target, data)
        entry = {"path": str(target), "bytes": len(data), "format": name, "part": path, "count": count}
        if triangles is not None:
            entry["triangles"] = triangles
            total += triangles
        files.append(entry)
    out: dict = {"format": name, "each": True, "files": files}
    if skipped:
        out["skipped"] = skipped
    if name != "step":
        out["triangles"] = total
    return file_tail(result, out)


def write_file(path: Path, data: bytes) -> None:
    """Write `data` to `path` atomically (a temporary file, then a rename);
    a directory that cannot be made or written is `export-failed` naming
    it, and no temporary file is left behind."""
    tmp = path.with_name(path.name + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_bytes(data)
        os.replace(tmp, path)
    except OSError as err:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        where = err.filename or path
        raise ExportFailed(f"cannot write {path}: {err.strerror or err} ({where})") from None


# --- meshing ------------------------------------------------------------------------------------------


@timed("export.mesh")
def _meshed_copy(shape, profile: Profile):
    copy = BRepBuilderAPI_Copy(shape).Shape()
    linear, angular = mesh_tolerance(profile)
    mesh = BRepMesh_IncrementalMesh(copy, linear, False, angular, False)
    if not mesh.IsDone():
        raise ExportFailed("meshing failed")
    return copy


def _face_triangles(shape):
    """`(vertices, triangles)` of each meshed face of `shape`, outward wound.
    The renderer (numpy, Pillow) is imported only here: an STL or STEP export
    never loads it."""
    from aicad.kernel.render_scene import _triangles

    return [t for t in (_triangles(f) for f in faces_of(shape)) if t is not None]


def _triangle_count(shape) -> int:
    """How many triangles the faces of the meshed `shape` hold."""
    count = 0
    for face in faces_of(shape):
        mesh = BRep_Tool.Triangulation_s(face, TopLoc_Location())
        count += 0 if mesh is None else mesh.NbTriangles()
    return count


# --- formats ------------------------------------------------------------------------------------------


def _scratch(suffix: str):
    """A private temporary file path for a kernel writer that only writes files."""
    fd, name = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    return name


@timed("export.stl")
def _stl(bodies, profile: Profile) -> tuple[bytes, int]:
    shape = _meshed_copy(_compound(body.shape for _, body in bodies), profile)
    triangles = _triangle_count(shape)
    writer = StlAPI_Writer()
    writer.ASCIIMode = False
    name = _scratch(".stl")
    try:
        if not writer.Write(shape, name):
            raise ExportFailed("StlAPI_Writer failed")
        return Path(name).read_bytes(), triangles
    finally:
        os.unlink(name)


def _number(v: float) -> str:
    text = f"{v:.6f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


@timed("export.3mf")
def _3mf(bodies, profile: Profile) -> tuple[bytes, int]:
    objects, items, total = [], [], 0
    for node, body in bodies:
        for solid in solids_of(body.shape):
            index: dict[tuple[str, str, str], int] = {}
            tris: list[tuple[int, int, int]] = []
            for verts, faces in _face_triangles(_meshed_copy(solid, profile)):
                ids = [index.setdefault(tuple(_number(c) for c in v), len(index)) for v in verts]
                for a, b, c in faces:
                    t = (ids[a], ids[b], ids[c])
                    if len(set(t)) == 3:  # a sliver whose corners merged is dropped
                        tris.append(t)
            total += len(tris)
            oid = len(objects) + 1
            vertices = "".join(f'<vertex x="{x}" y="{y}" z="{z}"/>' for x, y, z in index)
            triangles = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in tris)
            objects.append(f'<object id="{oid}" name={quoteattr(node.part.path)} type="model"><mesh>'
                           f"<vertices>{vertices}</vertices><triangles>{triangles}</triangles></mesh></object>")
            items.append(f'<item objectid="{oid}"/>')
    model = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<model unit="millimeter" xml:lang="en-US" xmlns="{NS_3MF}">'
        f"<resources>{''.join(objects)}</resources><build>{''.join(items)}</build></model>\n"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in (("[Content_Types].xml", CONTENT_TYPES), ("_rels/.rels", RELS), ("3D/3dmodel.model", model)):
            info = zipfile.ZipInfo(name, date_time=ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, text.encode("utf-8"))
    return buf.getvalue(), total


STEP_SETTINGS = {"write.step.schema": "AP214IS", "write.step.unit": "MM"}


@contextmanager
def _step_settings(marks=()):
    """OCCT's STEP settings (`Interface_Static`) are process-wide: set ours
    (`STEP_SETTINGS`) for the block, then put back what was there, as
    `quiet` does for the messenger."""
    STEPControl_Controller.Init_s()  # defines the write.step.* settings
    saved = {key: Interface_Static.CVal_s(key) for key in STEP_SETTINGS}
    for key, value in (STEP_SETTINGS | ({"write.step.schema": pmi.SCHEMA} if marks else {})).items():
        Interface_Static.SetCVal_s(key, value)
    try:
        yield
    finally:
        for key, value in saved.items():
            Interface_Static.SetCVal_s(key, value)


_REPORT = "report it as an OCCT issue with this model (docs/occt-issues.md)"


def _with_marks(name: str, text: str, marks) -> str:
    """The STEP `text` with `marks` as they were meant (`pmi.finished`), read back to prove it."""
    if not marks:
        return text
    text, file = pmi.finished(text, marks), _scratch(".step")
    try:
        Path(file).write_text(text, encoding="latin-1", newline="")
        wrong = pmi.lost(file, marks)
    finally:
        os.unlink(file)
    if wrong:
        raise ExportFailed(f"{name}: the STEP file's tolerances are not those of the model: {wrong}; "
                           f"{_REPORT}")
    return text


@timed("export.step")
def step_of(bodies, name: str, marks: tuple = ()) -> bytes:
    return step_bytes([(body.shape, node.part.path) for node, body in bodies], name, marks)


def step_bytes(shapes, name: str, marks: tuple = ()) -> bytes:
    """The STEP file `name` of `shapes`, `(shape, its products' name)` each: a product for each solid of one, or for
    each face or shell of one with none (a parting surface); `marks` (`kernel.pmi`) are those of the one body there is."""
    def called(product_name: str, since: int) -> int:
        """OCCT names each product "Open CASCADE STEP translator 8.0 <counter>", with a process-wide counter: names those
        made after entity `since` as asked instead."""
        for i in range(since + 1, model.NbEntities() + 1):
            if isinstance(product := model.Value(i), StepBasic_Product):
                product.SetId(TCollection_HAsciiString(product_name))
                product.SetName(TCollection_HAsciiString(product_name))
        return model.NbEntities()

    with quiet(), _step_settings(marks):
        if marks:
            (shape, product_name), = shapes
            written = [writable(shape)]
            writer = pmi.one_part(written[0], marks).ChangeWriter()
            model = writer.Model()
            called(product_name, 0)
        else:
            writer, written, named = STEPControl_Writer(), [], 0
            model = writer.Model()
            for shape, product_name in shapes:
                for piece in solids_of(shape) or [shape]:
                    written.append(writable(piece))
                    if writer.Transfer(written[-1], STEPControl_AsIs) != IFSelect_RetDone:
                        raise ExportFailed(f"{product_name}: STEP transfer failed")
                named = called(product_name, named)
        header = APIHeaderSection_MakeHeader(model)
        header.SetName(TCollection_HAsciiString(f"{name}.step"))
        header.SetTimeStamp(TCollection_HAsciiString(STEP_TIME_STAMP))
        file = _scratch(".step")
        try:
            if writer.Write(file) != IFSelect_RetDone:
                raise ExportFailed(f"{name}: STEPControl_Writer failed")
            text = Path(file).read_bytes().decode("latin-1")
        finally:
            os.unlink(file)
    if wrong := unwritten(text, written):
        raise ExportFailed(f"{name}: {wrong}; {_REPORT}")
    return _with_marks(name, text, marks).encode("latin-1")
