"""`export(result, fmt)` (plan 1d Task 5): STL, 3MF and STEP files under
`out/`, refused while an error diagnostic stands. Each file is read back:
STL by its binary layout, 3MF by its XML, STEP by `STEPControl_Reader`."""
import math
import struct
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepGProp import BRepGProp
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader

from aicad import Box, Cylinder, Holes, Part, build, mate, mm
from aicad.checks import CheckResult
from aicad.diagnostics import Diagnostic
from aicad.kernel.export import FORMATS, export, mesh_tolerance
from aicad.kernel.faces import faces_of, solids_of, volume
from aicad.kernel.render_scene import _triangles
from aicad.profile import Profile

NS = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"


class Block(Part):
    def build(self):
        self.base = Box(20 * mm, 10 * mm, 5 * mm)


class Plate(Part):
    def build(self):
        self.base = Box(40 * mm, 20 * mm, 10 * mm)
        self.holes = Holes(4 * mm, at=[(-12 * mm, 0 * mm), (12 * mm, 0 * mm)]).through(self.base.top)
        self.pad = Box(12 * mm, 12 * mm, 2 * mm).on(self.base.top)
        self.port("deck", self.pad.top)


class Post(Part):
    def build(self):
        self.rod = Cylinder(5 * mm, 20 * mm)
        self.port("foot", self.rod.bottom)


class Rig(Part):
    def build(self):
        self.plate = Plate()
        self.post = Post()
        mate(self.plate.deck, self.post.foot)


class Floating(Part):
    """A hole cut into empty space: a `no-effect` error."""

    def build(self):
        self.base = Box(10 * mm, 10 * mm, 10 * mm)
        self.holes = Holes(2 * mm, at=[(40 * mm, 40 * mm)]).through(self.base.top)


@pytest.fixture(scope="module")
def rig():
    out = build(Rig())
    assert out.ok, str(out)
    return out


@pytest.fixture(scope="module")
def block():
    out = build(Block())
    assert out.ok, str(out)
    return out


def ok(reply):
    assert "error" not in reply, reply
    return reply


def _mesh_count(shape, profile: Profile) -> int:
    """Triangles of `shape` meshed at the export tolerance (on a copy)."""
    copy = BRepBuilderAPI_Copy(shape).Shape()
    linear, angular = mesh_tolerance(profile)
    BRepMesh_IncrementalMesh(copy, linear, False, angular, False)
    return sum(len(t[1]) for t in (_triangles(f) for f in faces_of(copy)) if t is not None)


def _read_stl(path: Path) -> list[tuple]:
    data = path.read_bytes()
    (count,) = struct.unpack_from("<I", data, 80)
    assert len(data) == 84 + 50 * count
    tris = []
    for i in range(count):
        values = struct.unpack_from("<12f", data, 84 + 50 * i)
        tris.append((values[3:6], values[6:9], values[9:12]))
    return tris


def _signed_volume(tris) -> float:
    total = 0.0
    for a, b, c in tris:
        total += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
                  + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
    return total


def _read_3mf(path: Path):
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        assert {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"} <= names
        ET.fromstring(z.read("[Content_Types].xml"))
        rels = ET.fromstring(z.read("_rels/.rels"))
        assert any(r.get("Target") == "/3D/3dmodel.model" for r in rels)
        return ET.fromstring(z.read("3D/3dmodel.model"))


def _objects(model):
    out = []
    for obj in model.iter(f"{NS}object"):
        verts = [tuple(float(v.get(k)) for k in "xyz") for v in obj.iter(f"{NS}vertex")]
        tris = [tuple(int(t.get(k)) for k in ("v1", "v2", "v3")) for t in obj.iter(f"{NS}triangle")]
        out.append((obj, verts, tris))
    return out


# --- STL ------------------------------------------------------------------------------------------------


def test_stl_is_binary_with_the_mesh_triangle_count(rig, tmp_path):
    reply = ok(export(rig, "stl", out_dir=tmp_path))
    [f] = reply["files"]
    path = Path(f["path"])
    assert path == tmp_path / "rig.stl" and path.is_absolute()
    assert f == {"path": str(path), "bytes": path.stat().st_size, "format": "stl", "part": "rig"}
    tris = _read_stl(path)
    expected = sum(_mesh_count(s.shape, Profile()) for s in rig.built.solids())
    assert len(tris) == reply["triangles"] == expected > 0
    # outward winding, placed bodies: the mesh encloses the solids' volume
    solid = sum(volume(s.shape) for s in rig.built.solids())
    assert _signed_volume(tris) == pytest.approx(solid, rel=2e-2)


def test_stl_of_a_box_is_its_exact_volume(block, tmp_path):
    reply = ok(export(block, "stl", out_dir=tmp_path))
    tris = _read_stl(Path(reply["files"][0]["path"]))
    assert reply["triangles"] == len(tris) == 12
    assert _signed_volume(tris) == pytest.approx(20 * 10 * 5, rel=1e-6)


def test_mesh_tolerance_comes_from_the_profile():
    fine = mesh_tolerance(Profile(sections={"fdm": {"layer_height": 0.1 * mm}}))
    coarse = mesh_tolerance(Profile(sections={"fdm": {"layer_height": 0.3 * mm}}))
    assert fine[0] < coarse[0]
    assert mesh_tolerance(Profile())[0] == pytest.approx(0.05)


def test_export_does_not_mesh_the_builds_own_shapes(rig, tmp_path):
    ok(export(rig, "stl", out_dir=tmp_path))
    for solid in rig.built.solids():
        assert all(_triangles(f) is None for f in faces_of(solid.shape))


# --- 3MF ------------------------------------------------------------------------------------------------


def test_3mf_box_is_one_object_of_8_shared_vertices(block, tmp_path):
    reply = ok(export(block, "3mf", out_dir=tmp_path))
    [f] = reply["files"]
    assert Path(f["path"]) == tmp_path / "block.3mf" and f["format"] == "3mf"
    model = _read_3mf(Path(f["path"]))
    assert model.get("unit") == "millimeter"
    [(obj, verts, tris)] = _objects(model)
    assert obj.get("type") == "model"
    assert len(verts) == 8 and len(set(verts)) == 8
    assert len(tris) == reply["triangles"] == 12
    items = list(model.iter(f"{NS}item"))
    assert [i.get("objectid") for i in items] == [obj.get("id")]


def test_3mf_holds_one_closed_object_per_solid(rig, tmp_path):
    reply = ok(export(rig, "3mf", out_dir=tmp_path))
    model = _read_3mf(Path(reply["files"][0]["path"]))
    objects = _objects(model)
    solids = [s for body in rig.built.solids() for s in solids_of(body.shape)]
    assert len(objects) == len(solids) == 2
    assert [o.get("name") for o, _, _ in objects] == ["rig.plate", "rig.post"]
    assert sum(len(t) for _, _, t in objects) == reply["triangles"]
    for (_, verts, tris), genus in zip(objects, (2, 0)):  # the plate has two through holes
        assert len(set(verts)) == len(verts)  # deduplicated
        # closed and consistently wound: every directed edge once, its reverse once
        directed = [(t[i], t[(i + 1) % 3]) for t in tris for i in range(3)]
        assert len(set(directed)) == len(directed)
        assert {(b, a) for a, b in directed} == set(directed)
        # Euler: V - E + F = 2 - 2 * genus
        assert len(verts) - len(directed) // 2 + len(tris) == 2 - 2 * genus
    # placed: the post sits on the pad (z 12..32)
    post = objects[1][1]
    assert min(v[2] for v in post) == pytest.approx(12) and max(v[2] for v in post) == pytest.approx(32)


# --- STEP -----------------------------------------------------------------------------------------------


def _read_step_volume(path: Path) -> float:
    reader = STEPControl_Reader()
    assert reader.ReadFile(str(path)) == IFSelect_RetDone
    reader.TransferRoots()
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(reader.OneShape(), props)
    return props.Mass()


def test_step_reads_back_with_the_same_volume(rig, tmp_path):
    reply = ok(export(rig, "step", out_dir=tmp_path))
    [f] = reply["files"]
    path = Path(f["path"])
    assert path == tmp_path / "rig.step" and f["format"] == "step"
    assert "triangles" not in reply
    text = path.read_text()
    assert "AUTOMOTIVE_DESIGN" in text  # AP214
    assert "SI_UNIT(.MILLI.,.METRE.)" in text
    solid = sum(volume(s.shape) for s in rig.built.solids())
    assert _read_step_volume(path) == pytest.approx(solid, rel=1e-3)


def test_step_export_restores_the_global_step_settings(rig, tmp_path):
    """`Interface_Static` is process-wide: a STEP export sets AP214 and mm
    for itself and puts back what was there, as `_quiet` does for the
    messenger."""
    from OCP.Interface import Interface_Static
    from OCP.STEPControl import STEPControl_Controller

    STEPControl_Controller.Init_s()
    saved = {key: Interface_Static.CVal_s(key) for key in ("write.step.schema", "write.step.unit")}
    try:
        Interface_Static.SetCVal_s("write.step.schema", "AP203")
        Interface_Static.SetCVal_s("write.step.unit", "INCH")
        [f] = ok(export(rig, "step", out_dir=tmp_path))["files"]
        text = Path(f["path"]).read_text()
        assert "AUTOMOTIVE_DESIGN" in text and "SI_UNIT(.MILLI.,.METRE.)" in text
        assert Interface_Static.CVal_s("write.step.schema") == "AP203"
        assert Interface_Static.CVal_s("write.step.unit") == "INCH"
    finally:
        for key, value in saved.items():
            Interface_Static.SetCVal_s(key, value)


# --- all formats ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("fmt", FORMATS)
def test_export_is_byte_reproducible(rig, tmp_path, fmt):
    a = ok(export(rig, fmt, out_dir=tmp_path / "a"))
    b = ok(export(rig, fmt, out_dir=tmp_path / "b"))
    assert Path(a["files"][0]["path"]).read_bytes() == Path(b["files"][0]["path"]).read_bytes()


def test_part_selects_a_subtree(rig, tmp_path):
    reply = ok(export(rig, "step", part="rig.post", out_dir=tmp_path))
    [f] = reply["files"]
    assert Path(f["path"]) == tmp_path / "rig.post.step" and f["part"] == "rig.post"
    assert _read_step_volume(Path(f["path"])) == pytest.approx(math.pi * 25 * 20, rel=1e-3)
    # relative to the root, too
    assert ok(export(rig, "stl", part="post", out_dir=tmp_path))["files"][0]["part"] == "rig.post"


def test_output_defaults_to_out_under_the_project_root(rig, tmp_path):
    reply = ok(export(replace(rig, root=tmp_path), "stl"))
    assert Path(reply["files"][0]["path"]) == tmp_path / "out" / "rig.stl"


def test_format_is_case_insensitive(block, tmp_path):
    assert ok(export(block, "STL", out_dir=tmp_path))["files"][0]["format"] == "stl"


# --- refusals -------------------------------------------------------------------------------------------


def test_export_is_blocked_by_an_error(tmp_path):
    result = build(Floating())
    assert not result.ok
    reply = export(result, "stl", out_dir=tmp_path)
    assert "files" not in reply
    err = reply["error"]
    assert err["code"] == "export-blocked"
    assert "no-effect" in err["message"]
    assert [e["code"] for e in err["errors"]] == ["no-effect"]
    assert not list(tmp_path.iterdir())


def test_a_suppressed_error_does_not_block(block, tmp_path):
    suppressed = Diagnostic("error", "thin-wall", "block", "block: thin", suppressed_reason="ok")
    ok(export(replace(block, diagnostics=[suppressed]), "stl", out_dir=tmp_path))


def test_failed_checks_and_warnings_do_not_block_but_are_reported(block, tmp_path):
    warning = Diagnostic("warning", "thin-wall", "block", "block: a 0.5mm wall")
    failed = CheckResult("wide", "block", "fail", "block: too narrow")
    reply = ok(export(replace(block, diagnostics=[warning], checks=[failed]), "3mf", out_dir=tmp_path))
    assert reply["warnings"] == 1
    assert reply["failed_checks"] == ["block.wide"]
    assert "1 failed check" in reply["note"]
    clean = ok(export(block, "3mf", out_dir=tmp_path))
    assert clean["warnings"] == 0 and clean["failed_checks"] == [] and "note" not in clean


@pytest.mark.parametrize("kwargs, code", [
    ({"fmt": "obj"}, "bad-export-args"),
    ({"fmt": "stl", "part": "rig.nope"}, "unknown-path"),
    ({"fmt": "stl", "part": "rig.plate.base"}, "bad-export-args"),
])
def test_bad_arguments_are_replies_not_raised(rig, tmp_path, kwargs, code):
    reply = export(rig, out_dir=tmp_path, **kwargs)
    assert reply["error"]["code"] == code, reply
    assert not list(tmp_path.iterdir())
