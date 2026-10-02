"""`export(result, fmt)` (plan 1d Task 5): write a build's solids to a
file a printer or another CAD tool reads.

- `stl`: binary STL, written by `StlAPI_Writer` after meshing.
- `3mf`: a 3MF package (core spec, units in mm) written by hand: a zip of
  `[Content_Types].xml`, `_rels/.rels` and `3D/3dmodel.model`, holding one
  `<object type="model">` per solid (named by its part's path; vertices
  deduplicated per object) and one build `<item>` per object.
- `step`: STEP AP214 (`STEPControl_Writer`), units in mm, one product per
  solid named by its part's path.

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

A user mistake is never raised: the reply is `{"format", "error": {"code",
"message", "errors"?}}` with code `export-blocked` (the build has errors,
listed as diagnostics in `errors`), `bad-export-args` (an unknown format, or
a `part` that is not a part), `unknown-path`, `needs-body` (nothing in the
subtree has a body) or `export-failed` (the kernel failed to write it, or
the file could not be written: `out_dir` unwritable, or under a file).
Only an aicad bug raises."""
import io
import os
import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import Path
from xml.sax.saxutils import quoteattr

from OCP.APIHeaderSection import APIHeaderSection_MakeHeader
from OCP.BRep import BRep_Builder
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.Message import Message, Message_Gravity
from OCP.Standard import Standard_Failure
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Controller, STEPControl_Writer
from OCP.StepBasic import StepBasic_Product
from OCP.StlAPI import StlAPI_Writer
from OCP.TCollection import TCollection_HAsciiString
from OCP.TopoDS import TopoDS_Compound

from aicad.diagnostics import ERROR, INTERNAL, WARNING
from aicad.errors import AicadError
from aicad.kernel.faces import faces_of, solids_of
from aicad.kernel.query import part_node
from aicad.kernel.render import _bodies, _triangles
from aicad.profile import Profile, find_root

FORMATS = ("stl", "3mf", "step")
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
    return profile.layer_height.value / 4, ANGULAR_DEFLECTION


def export(result, fmt: str, *, part=None, out_dir=None, profile: Profile | None = None) -> dict:
    """Write `result`'s solids (a `BuildResult`) as `fmt`; see the module
    docstring. `profile` sets the mesh tolerance (default: the build's).
    Never raises for a user mistake."""
    try:
        out = _export(result, fmt, part, out_dir, profile)
    except AicadError as err:
        if err.code in INTERNAL:  # an aicad bug, not the user's mistake
            raise
        error = {"code": err.code, "message": str(err)}
        if isinstance(err, ExportBlocked):
            error["errors"] = [d.to_dict() for d in err.errors]
        return {"format": fmt, "error": error}
    return out


def _export(result, fmt, part, out_dir, profile) -> dict:
    name = fmt.lower() if isinstance(fmt, str) else fmt
    if name not in FORMATS:
        raise AicadError(f"unknown export format {fmt!r}; use one of {', '.join(FORMATS)}", code=BAD_ARGS_CODE)
    errors = [d for d in result.diagnostics if d.level == ERROR and d.suppressed_reason is None]
    if errors:
        raise ExportBlocked(errors)
    if result.built is None:
        raise AicadError("nothing to export: the build made no geometry", code="needs-body")
    node = result.built if part is None else part_node(result.built, part)
    if node.part.kind == "tool":
        raise AicadError(f"{node.part.path}: nothing to export: it is a Tool, which only cuts and carries no "
                         "material; export the part it cuts", code="needs-body")
    bodies = _bodies(node)
    if not bodies:
        raise AicadError(f"{node.part.path}: nothing to export: no part in it has a body", code="needs-body")
    profile = profile or getattr(result, "profile", None) or Profile()
    if out_dir is None:
        root = Path(result.root) if getattr(result, "root", None) is not None else find_root(Path.cwd())
        out_dir = root / "out"
    path = Path(out_dir).resolve() / f"{node.part.path}.{name}"

    try:
        if name == "stl":
            data, triangles = _stl(bodies, profile)
        elif name == "3mf":
            data, triangles = _3mf(bodies, profile)
        else:
            data, triangles = _step(bodies, node.part.path), None
    except Standard_Failure as err:
        raise ExportFailed(f"{node.part.path}: the kernel failed to write {name} ({err})") from None
    _write(path, data)

    out: dict = {"format": name, "files": [{"path": str(path), "bytes": len(data), "format": name,
                                            "part": node.part.path}]}
    if triangles is not None:
        out["triangles"] = triangles
    out["warnings"] = sum(1 for d in result.diagnostics if d.level == WARNING and d.suppressed_reason is None)
    failed = [f"{c.path}.{c.name}" for c in result.checks if not c.passed]
    out["failed_checks"] = failed
    if failed:
        n = len(failed)
        out["note"] = (f"exported with {n} failed check{'s' if n != 1 else ''} ({', '.join(failed)}): "
                       "failed checks do not block export")
    return out


def _write(path: Path, data: bytes) -> None:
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


def _compound(shapes) -> TopoDS_Compound:
    builder, out = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(out)
    for shape in shapes:
        builder.Add(out, shape)
    return out


def _meshed_copy(shape, profile: Profile):
    copy = BRepBuilderAPI_Copy(shape).Shape()
    linear, angular = mesh_tolerance(profile)
    mesh = BRepMesh_IncrementalMesh(copy, linear, False, angular, False)
    if not mesh.IsDone():
        raise ExportFailed("meshing failed")
    return copy


def _face_triangles(shape):
    """`(vertices, triangles)` of each meshed face of `shape`, outward wound."""
    return [t for t in (_triangles(f) for f in faces_of(shape)) if t is not None]


# --- formats ------------------------------------------------------------------------------------------


def _scratch(suffix: str):
    """A private temporary file path for a kernel writer that only writes files."""
    fd, name = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    return name


def _stl(bodies, profile: Profile) -> tuple[bytes, int]:
    shape = _meshed_copy(_compound(body.shape for _, body in bodies), profile)
    triangles = sum(len(t) for _, t in _face_triangles(shape))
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


@contextmanager
def _quiet():
    """OCCT's default messenger prints transfer statistics to stdout; mute it."""
    printers = Message.DefaultMessenger_s().Printers()
    saved = [(p, p.GetTraceLevel()) for p in printers]
    for p, _ in saved:
        p.SetTraceLevel(Message_Gravity.Message_Fail)
    try:
        yield
    finally:
        for p, level in saved:
            p.SetTraceLevel(level)


STEP_SETTINGS = {"write.step.schema": "AP214IS", "write.step.unit": "MM"}


@contextmanager
def _step_settings():
    """OCCT's STEP settings (`Interface_Static`) are process-wide: set ours
    (`STEP_SETTINGS`) for the block, then put back what was there, as
    `_quiet` does for the messenger."""
    STEPControl_Controller.Init_s()  # defines the write.step.* settings
    saved = {key: Interface_Static.CVal_s(key) for key in STEP_SETTINGS}
    for key, value in STEP_SETTINGS.items():
        Interface_Static.SetCVal_s(key, value)
    try:
        yield
    finally:
        for key, value in saved.items():
            Interface_Static.SetCVal_s(key, value)


def _step(bodies, name: str) -> bytes:
    with _quiet(), _step_settings():
        writer = STEPControl_Writer()
        for node, body in bodies:
            for solid in solids_of(body.shape):
                if writer.Transfer(BRepBuilderAPI_Copy(solid).Shape(), STEPControl_AsIs) != IFSelect_RetDone:
                    raise ExportFailed(f"{node.part.path}: STEP transfer failed")
        # OCCT names each product "Open CASCADE STEP translator 8.0 <counter>", with a process-wide
        # counter: name them by part path instead, in transfer order.
        model = writer.Model()
        products = [model.Value(i) for i in range(1, model.NbEntities() + 1)]
        products = [e for e in products if isinstance(e, StepBasic_Product)]
        paths = [node.part.path for node, body in bodies for _ in solids_of(body.shape)]
        for product, path in zip(products, paths):
            product.SetId(TCollection_HAsciiString(path))
            product.SetName(TCollection_HAsciiString(path))
        header = APIHeaderSection_MakeHeader(model)
        header.SetName(TCollection_HAsciiString(f"{name}.step"))
        header.SetTimeStamp(TCollection_HAsciiString(STEP_TIME_STAMP))
        file = _scratch(".step")
        try:
            if writer.Write(file) != IFSelect_RetDone:
                raise ExportFailed(f"{name}: STEPControl_Writer failed")
            return Path(file).read_bytes()
        finally:
            os.unlink(file)
