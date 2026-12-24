"""F1 Task 5 (spec §2.2): the XCAF assembly STEP: its tree, product per definition and instance per placement,
names, colours by process, placements against the build, and identical bytes from two processes."""
import subprocess
import sys
import textwrap

import pytest

from aicad import Assembly, Box, Part, Pose, build, deg, mm
from aicad.kernel import xcaf
from aicad.kernel.export import ExportFailed
from aicad.kernel.xcaf import process_colours, read_back, write_xcaf


class Block(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(20 * mm, 10 * mm, 5 * mm)


class Bought(Part):
    process = "none"
    material = "steel"

    def build(self):
        self.body = Box(8 * mm, 8 * mm, 8 * mm)


class Sub(Assembly):
    def build(self):
        self.blocks = Block().at_each([Pose(x * mm, 0 * mm, 0 * mm) for x in (0, 30, 60)])
        self.cube = Bought().at(0 * mm, 20 * mm, 0 * mm)


class Top(Assembly):
    def build(self):
        self.a = Sub()
        self.b = Sub().at(0 * mm, 100 * mm, 0 * mm, 90 * deg)  # a turned sub-assembly
        self.plate = Block().at(0 * mm, 0 * mm, -10 * mm)


@pytest.fixture(scope="module")
def top():
    r = build(Top(), checks=False)
    assert r.ok
    return r


def _names(r):
    return {path: ("B01 CUBE8" if path.endswith("cube") else "P01 Block") for path in _leaves(r.built)}


def test_one_product_per_definition_one_instance_per_placement(top, tmp_path):
    stats = write_xcaf(top.built, _names(top), tmp_path / "top.step", top.profile)
    assert (stats.products, stats.assemblies) == (2, 3)  # Block (7 alike), the cube; top, a, b (Sub twice: two)
    assert stats.instances == 2 + 1 + 2 * (3 + 1)
    assert dict(stats.shared) == {"P01 Block": 7, "B01 CUBE8": 2}


def test_it_reads_back_with_its_tree_names_and_placements(top, tmp_path):
    path = tmp_path / "top.step"
    write_xcaf(top.built, _names(top), path, top.profile)
    tree = read_back(path)
    assert tree.name.startswith("Top")
    paths = {n.name: n for n in tree.walk()}
    assert {"top.a", "top.b", "top.plate", "top.a.blocks[0]", "top.b.cube"} <= set(paths)
    assert paths["top.b"].product == "Sub b"
    for node in _leaf_nodes(top.built):
        got = paths[node.part.path].world
        assert _err(got, node.placement) < 1e-9, node.part.path  # the study: 7e-28mm
    assert _err(paths["top.b.blocks[2]"].world, None) > 50  # turned and moved, not left at the origin
    assert paths["top.a.blocks[1]"].product == "P01 Block" and paths["top.a.cube"].product == "B01 CUBE8"


def test_colours_by_process_read_back_in_srgb(top, tmp_path):
    path = tmp_path / "top.step"
    write_xcaf(top.built, _names(top), path, top.profile)
    by = {n.product: n.colour for n in read_back(path).walk() if n.colour is not None}
    assert by["P01 Block"] == process_colours()["cnc"] and by["B01 CUBE8"] == process_colours()["none"], by


def test_a_compounds_colour_is_read_from_its_solids(tmp_path):
    """OCCT-067 (aicad-level): a cable's body is a compound, whose colour reads back on its solids only."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt
    from OCP.OCP.collections import Sequence_TDF_Label
    from OCP.Quantity import Quantity_Color, Quantity_TOC_sRGB
    from OCP.STEPCAFControl import STEPCAFControl_Reader
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TDF import TDF_Label
    from OCP.TDocStd import TDocStd_Document
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS_Compound
    from OCP.XCAFApp import XCAFApp_Application
    from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_DocumentTool

    from aicad.kernel import xcaf

    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    XCAFApp_Application.GetApplication_s().InitDocument(doc)
    shapes, colours = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    compound, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(compound)
    builder.Add(compound, BRepPrimAPI_MakeBox(10, 10, 10).Shape())
    builder.Add(compound, BRepPrimAPI_MakeBox(gp_Pnt(20, 0, 0), 5, 5, 5).Shape())
    top, product = shapes.NewShape(), shapes.AddShape(compound, False, False)
    colours.SetColor(product, Quantity_Color(*xcaf._rgb(xcaf.process_colours()["cable"]), Quantity_TOC_sRGB), XCAFDoc_ColorGen)
    shapes.AddComponent(top, product, TopLoc_Location())
    shapes.UpdateAssemblies()
    path = tmp_path / "c.step"
    path.write_text(xcaf._write_doc(doc, "c.step"), encoding="latin-1")
    back = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    XCAFApp_Application.GetApplication_s().InitDocument(back)
    reader = STEPCAFControl_Reader()
    reader.SetColorMode(True)
    assert reader.ReadFile(str(path)) == 1 and reader.Transfer(back)
    shapes2, colours2 = XCAFDoc_DocumentTool.ShapeTool_s(back.Main()), XCAFDoc_DocumentTool.ColorTool_s(back.Main())
    free, components, ref = Sequence_TDF_Label(), Sequence_TDF_Label(), TDF_Label()
    shapes2.GetFreeShapes(free)
    shapes2.GetComponents_s(free.Value(1), components, False)
    shapes2.GetReferredShape_s(components.Value(1), ref)
    shape = shapes2.GetShape_s(ref)
    assert xcaf._colour_of(colours2, shape) is None  # OCCT-067: not on the compound
    assert xcaf._colour_leaves(colours2, shape) == xcaf.process_colours()["cable"]
    assert read_back(path).children[0].colour == xcaf.process_colours()["cable"]


SCRIPT = textwrap.dedent("""
    import sys
    from tests.test_xcaf import Top, _names
    from aicad import build
    from aicad.kernel.xcaf import write_xcaf
    r = build(Top(), checks=False)
    write_xcaf(r.built, _names(r), sys.argv[1], r.profile)
""")


def test_two_processes_write_identical_bytes(tmp_path):
    outs = []
    for k in range(2):
        p = tmp_path / f"{k}.step"
        subprocess.run([sys.executable, "-c", SCRIPT, str(p)], check=True, capture_output=True)
        outs.append(p.read_bytes())
    assert outs[0] == outs[1]


def test_two_writes_in_one_process_are_identical(top, tmp_path):
    a, b = tmp_path / "a.step", tmp_path / "b.step"
    write_xcaf(top.built, _names(top), a, top.profile)
    write_xcaf(top.built, _names(top), b, top.profile)
    assert a.read_bytes() == b.read_bytes()  # OCCT-065: the NAUO counter, renumbered


def test_nothing_on_stdout(top, tmp_path, capfd):
    write_xcaf(top.built, _names(top), tmp_path / "q.step", top.profile)
    assert capfd.readouterr().out == ""  # the messenger's banner, muted (pitfall 6)


def test_a_kernel_failure_is_export_failed_naming_the_file(top, tmp_path, monkeypatch):
    from OCP.gp import gp_Dir

    from aicad.kernel import xcaf

    try:
        gp_Dir(0.0, 0.0, 0.0)
    except Exception as err:  # noqa: BLE001 - the real OCCT error, whatever its class on this platform
        real = err

    class Failing(xcaf.STEPCAFControl_Writer):
        def Transfer(self, *args):
            raise real

    monkeypatch.setattr(xcaf, "STEPCAFControl_Writer", Failing)
    with pytest.raises(ExportFailed, match=r"^top\.step: the kernel failed to write the assembly STEP "
                                           r"\(gp_Dir\(\) - input vector has zero norm\)"):
        write_xcaf(top.built, _names(top), tmp_path / "f.step", top.profile)
    assert not (tmp_path / "f.step").exists()


def _leaves(b):
    for c in b.children.values():
        if c.children:
            yield from _leaves(c)
        elif c.local_body is not None:
            yield c.part.path


def _leaf_nodes(b):
    for c in b.children.values():
        if c.children:
            yield from _leaf_nodes(c)
        elif c.local_body is not None:
            yield c


def _err(a, b) -> float:
    from aicad.kernel.xcaf import trsf_err
    return trsf_err(a, b)


def test_two_cables_of_one_spec_on_different_routes_are_two_products(tmp_path):
    """F1 Task 11 (the router's and the plotter's packs): with a build cache, a cable's (or a belt's) key is its
    declaration's, the same for two cables of one spec, so `_same_body` called them alike and the assembly STEP drew
    Y's cable with X's body (both 23840.8mm³ read back). Each is now its own product, read back at its own volume."""
    from aicad.cache import BuildCache
    from aicad.kernel.export import _same_body
    from aicad.kernel.faces import exact_volume
    from aicad.kits.wiring import Cable
    from tests.mech.test_body import Stub

    back = type("Back", (Stub,), {"n": "-x"})

    class Two(Assembly):
        def build(self):
            self.a, self.b = Stub(), back().at(100 * mm, 0 * mm, 0 * mm)
            self.c, self.d = Stub().at(0 * mm, 50 * mm, 0 * mm), back().at(250 * mm, 50 * mm, 0 * mm)
            self.one = Cable("CF9_4X05", ends=(self.a.end, self.b.end))
            self.two = Cable("CF9_4X05", ends=(self.c.end, self.d.end))

    r = build(Two(), checks=False, cache=BuildCache.for_root(tmp_path))
    one, two = r.built.children["one"], r.built.children["two"]
    assert one.key is not None and one.key == two.key  # the declaration's key, the same for both
    assert not _same_body(one, two)
    stats = write_xcaf(r.built, {"two.one": "C01 CF9_4X05 cable", "two.two": "C01 CF9_4X05 cable"},
                       tmp_path / "two.step", r.profile)
    assert ("C01 CF9_4X05 cable", 2) not in stats.shared, stats
    vols = {n: round(exact_volume(c.local_body.shape), 1) for n, c in (("one", one), ("two", two))}
    assert vols["one"] != vols["two"], vols


def test_every_export_failed_names_a_fix():
    """Messages name a fix that works (Global Constraints): each of xcaf's `ExportFailed` says what to do."""
    import ast
    import inspect

    tree = ast.parse(inspect.getsource(xcaf))
    raised = [n for n in ast.walk(tree) if isinstance(n, ast.Raise) and isinstance(n.exc, ast.Call)
              and getattr(n.exc.func, "id", None) == "ExportFailed"]
    assert len(raised) == 7, len(raised)
    for n in raised:
        text = ast.unparse(n.exc.args[0])
        assert "_FIX_WRITE" in text or "_FIX_READ" in text, text
    for fix in (xcaf._FIX_WRITE, xcaf._FIX_READ):
        assert fix.startswith("fix: ") and "report it as an OCCT issue with this" in fix, fix


def test_an_unreadable_step_says_how_to_report_it(tmp_path):
    bad = tmp_path / "bad.step"
    bad.write_text("not a step file")
    with pytest.raises(ExportFailed, match=r"bad\.step: .*fix: .*report it as an OCCT issue with this file"):
        xcaf.read_back(bad)
