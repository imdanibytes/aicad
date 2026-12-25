"""M6c Task 4 (spec 2026-10-24-aicad-m6c-scale-design.md §4): `export --format step` of an assembly is the
instanced XCAF structure (a product per part class, an instance per placement), read back by OCCT's
`STEPCAFControl_Reader` and by the pure-Python counter (`aicad.fab.step_count`); a part's STEP stays flat, byte for
byte; the fixture's file is small and byte-stable."""
import hashlib
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader

from aicad import (
    Assembly,
    Box,
    Cut,
    Cylinder,
    Extrude,
    Holes,
    Length,
    Part,
    Pose,
    Sketch,
    Tool,
    build,
    build_file,
    deg,
    mm,
)
from aicad.fab.step_count import count, count_bytes, count_file
from aicad.kernel.export import _same_body, step_of, export
from aicad.kernel.faces import solids_of, volume
from aicad.kernel.xcaf import plain_step, process_colours, read_back, trsf_err, write_xcaf

REPO = Path(__file__).resolve().parents[1]
FIXTURE = REPO / "tests" / "fixtures" / "machine_scale"
KNOB = REPO / "examples" / "knob"
# sha256 of `aicad export parts/knob.py --root examples/knob --format step` before M6c Task 4 (5651570): a part's
# plain STEP is the flat `step_of`, unchanged. Refresh only if OCCT itself (uv.lock) changes what `step_of` writes.
KNOB_STEP = "e324af0a85f37b01b5f0b162710183183e4cc56aca9aa40a046ee69d9b9d3eab"
CLASSES = 12


@pytest.fixture(scope="module")
def fixture():
    r = build_file(str(FIXTURE / "parts" / "machine_scale.py"), root=str(FIXTURE))
    assert r.ok, str(r)
    return r


@pytest.fixture(scope="module")
def written(fixture, tmp_path_factory):
    out = tmp_path_factory.mktemp("m6c-step")
    reply = export(fixture, "step", out_dir=out)
    assert "error" not in reply, reply
    [f] = reply["files"]
    path = Path(f["path"])
    assert path == out / "machine_scale.step" and f["bytes"] == path.stat().st_size and f["format"] == "step"
    return path


def _leaves(b):
    """`b`'s leaf parts with a body (a Tool's subtree left out), in tree order."""
    for c in b.children.values():
        if c.part.kind == "tool":
            continue
        if c.children:
            yield from _leaves(c)
        elif c.local_body is not None:
            yield c


def _step_volume(path) -> float:
    reader = STEPControl_Reader()
    assert reader.ReadFile(str(path)) == IFSelect_RetDone
    reader.TransferRoots()
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(reader.OneShape(), props)
    return props.Mass()


# --- the fixture, read back by two readers ------------------------------------------------------------------------


def test_the_fixture_reads_back_through_occt_with_12_part_products_and_300_instances(written):
    tree = read_back(written)
    assert tree.product == "MachineScale machine_scale"
    parts = [n for n in tree.walk() if not n.assembly and n is not tree]
    assert len(parts) == 300
    assert len({n.product for n in parts}) == CLASSES
    assert sum("[" in n.name for n in parts) == 250  # in patterns (the carriages' blocks and screws too)
    by = {n.name: n for n in tree.walk()}
    assert by["machine_scale.base_screws[7]"].product == "Screw machine_scale.base_screws[0]"
    assert by["machine_scale.carriages[3].screws[2]"].product == "Screw machine_scale.base_screws[0]"
    carriage = by["machine_scale.carriages[3]"]
    assert carriage.product == "Carriage machine_scale.carriages[0]" and carriage.assembly  # one, shared by all 8
    assert {by[f"machine_scale.carriages[{i}]"].product for i in range(8)} == {carriage.product}
    assert [n.name for n in carriage.children] == ["machine_scale.carriages[3].block"] + [
        f"machine_scale.carriages[3].screws[{i}]" for i in range(4)]  # its relative names joined to its own
    assert by["machine_scale.motor_2"].product == "Motor machine_scale.motor_0"


def test_the_fixture_reads_back_through_the_pure_python_counter(written):
    c = count_file(written)
    assert len(c.parts) == CLASSES and len(set(c.parts)) == CLASSES
    assert len(c.part_instances) == 300
    assert c.entities["MANIFOLD_SOLID_BREP"] == CLASSES  # each class's solid written once
    assert c.entities["PRODUCT"] == CLASSES + 1 + 1  # the root and one carriage: the alike-class bound
    assert c.entities["NEXT_ASSEMBLY_USAGE_OCCURRENCE"] == 300 - 8 * 5 + 5 + 8  # a carriage's five written once
    assert c.instances_of["Screw machine_scale.base_screws[0]"] == 40 + 20 + 32 + 12 + 16 + 32
    assert c.instances_of["Carriage machine_scale.carriages[0]"] == 8
    assert c.assemblies == ("MachineScale machine_scale", "Carriage machine_scale.carriages[0]")
    assert c.instances.count(".screws[2]") == 1  # in the carriage product, named relative to it


def test_the_two_readers_agree_on_every_instance(written):
    tree = read_back(written)
    assert count_file(written).part_instances == tuple(n.name for n in tree.walk() if not n.assembly and n is not tree)


def test_every_instance_is_where_the_build_put_it(fixture, written):
    by = {n.name: n for n in read_back(written).walk()}
    leaves = list(_leaves(fixture.built))
    assert len(leaves) == 300
    for b in leaves:  # those under the shared carriage too, by their relative names
        assert trsf_err(by[b.part.path].world, b.placement) < 1e-6, b.part.path


def test_the_solids_read_back_at_the_builds_faces_and_volume(fixture, written):
    built = sum(volume(s.shape) for s in fixture.built.solids())
    assert _step_volume(written) == pytest.approx(built, rel=1e-6)
    assert _read_faces(written) == sum(_faces(body.shape) for _, body in fixture.built.bodies())


def test_it_is_at_most_1_3_times_a_step_per_class(fixture, written):
    firsts = {}
    for b in _leaves(fixture.built):
        firsts.setdefault(type(b.part), b)
    assert len(firsts) == CLASSES
    per_class = sum(len(step_of([(b, b.local_body)], b.part.path)) for b in firsts.values())
    assert written.stat().st_size <= 1.3 * per_class, (written.stat().st_size, per_class)


# --- byte stability (the spike: stable, so no parsed fingerprint) --------------------------------------------------

SCRIPT = textwrap.dedent("""
    import sys
    from pathlib import Path
    from aicad import build_file
    from aicad.cache import BuildCache
    from aicad.kernel.xcaf import plain_step
    cache = BuildCache(Path(sys.argv[3]))
    r = build_file(sys.argv[1] + "/parts/machine_scale.py", root=sys.argv[1], cache=cache)
    Path(sys.argv[2]).write_bytes(plain_step(r.built, r.profile)[0])
""")


def test_two_writes_in_one_process_are_the_same_bytes(fixture, written):
    a, _ = plain_step(fixture.built, fixture.profile)
    b, _ = plain_step(fixture.built, fixture.profile)
    assert a == b == written.read_bytes()


def test_two_processes_write_the_same_bytes_from_a_cache_miss_and_hit(written, tmp_path):
    """The spike (spec §4): byte-stable, so no parsed fingerprint. A process on an empty build cache, then one that
    reads every body back from it: a body read back from the cache has some coordinates `0.` where the computed one
    has `-0.` (the flat STEP of an assembly differed so too), which `share_values` writes alike."""
    outs = []
    for k in range(2):
        p = tmp_path / f"{k}.step"
        subprocess.run([sys.executable, "-c", SCRIPT, str(FIXTURE), str(p), str(tmp_path / "store")], check=True,
                       capture_output=True, cwd=REPO)
        outs.append(p.read_bytes())
    assert any((tmp_path / "store").rglob("*")), "the first process stored nothing: the second read no hits"
    assert outs[0] == outs[1] == written.read_bytes()  # `written`: built with no cache


# --- a part stays flat; a sub-assembly is placed in the world -----------------------------------------------------


def test_a_parts_plain_step_is_unchanged(tmp_path):
    r = build_file(str(KNOB / "parts" / "knob.py"), root=str(KNOB))
    [f] = export(r, "step", out_dir=tmp_path)["files"]
    data = Path(f["path"]).read_bytes()
    assert hashlib.sha256(data).hexdigest() == KNOB_STEP


def test_one_part_of_an_assembly_is_written_flat(fixture, tmp_path):
    [f] = export(fixture, "step", part="machine_scale.base_screws[3]", out_dir=tmp_path)["files"]
    c = count_file(f["path"])
    assert c.products == ("machine_scale.base_screws[3]",) and not c.instances  # the flat writer's naming


class Brick(Part):
    def build(self):
        self.body = Box(10 * mm, 6 * mm, 4 * mm)


class Pair(Assembly):
    def build(self):
        self.bricks = Brick().at_each([Pose(0 * mm, 0 * mm, 0 * mm), Pose(20 * mm, 0 * mm, 0 * mm, 30 * deg)])


class Yard(Assembly):
    def build(self):
        self.pairs = Pair().at_each([Pose(0 * mm, 50 * mm, 5 * mm, 90 * deg), Pose(-40 * mm, 0 * mm, 0 * mm)])
        self.loose = Brick().at(5 * mm, 5 * mm, 20 * mm)


def test_a_sub_assembly_is_written_where_it_stands_in_the_world(tmp_path):
    r = build(Yard(), checks=False)
    reply = export(r, "step", part="pairs[0]", out_dir=tmp_path)
    [f] = reply["files"]
    assert Path(f["path"]).name == "yard.pairs[0].step"
    tree = read_back(f["path"])
    assert tree.product == "Pair yard.pairs[0]"  # the root named by its full path, as `MachineScale machine_scale`
    by = {n.name: n for n in tree.walk()}
    sub = next(c for c in r.built.children.values() if c.part.path == "yard.pairs[0]")
    for b in _leaves(sub):
        assert trsf_err(by[b.part.path].world, b.placement) < 1e-6, b.part.path
    assert trsf_err(by["yard.pairs[0].bricks[1]"].world, None) > 10  # placed, not at the origin


def test_the_cli_writes_the_structured_step(tmp_path, capsys):
    import json

    from aicad.cli import main

    out = tmp_path / "out"
    assert main(["export", "parts/machine_scale.py", "--root", str(FIXTURE), "--format", "step", "--out", str(out),
                 "--no-checks", "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    c = count_file(out / "machine_scale.step")
    assert reply["files"][0]["bytes"] == (out / "machine_scale.step").stat().st_size
    assert len(c.parts) == CLASSES and len(c.part_instances) == 300
    assert (reply["files"][0]["products"], reply["files"][0]["instances"]) == (len(c.products), 300) == (14, 300)
    assert main(["export", "parts/machine_scale.py", "--root", str(FIXTURE), "--format", "step", "--out", str(out),
                 "--no-checks"]) == 0
    size = (out / "machine_scale.step").stat().st_size
    first = capsys.readouterr().out.splitlines()[0]
    assert first == f"wrote {out / 'machine_scale.step'}: 14 products, 300 instances, {size / 1000:,.0f} KB"


def test_a_parts_export_reply_is_as_before(tmp_path, capsys):
    from aicad.cli import main

    assert main(["export", "parts/knob.py", "--root", str(KNOB), "--format", "step", "--out", str(tmp_path)]) == 0
    path = tmp_path / "knob.step"
    assert capsys.readouterr().out.splitlines()[0] == f"wrote {path}  {path.stat().st_size} bytes"


# --- the counter itself --------------------------------------------------------------------------------------------


def test_the_counter_imports_no_ocp():
    code = "import sys, aicad.fab.step_count; assert not [m for m in sys.modules if m.startswith('OCP')], 'OCP'"
    subprocess.run([sys.executable, "-c", code], check=True, cwd=REPO)


def test_the_counter_reads_quotes_semicolons_and_wrapped_entities():
    text = textwrap.dedent("""\
        ISO-10303-21;
        HEADER;
        FILE_NAME('a;b.step','',(''),(''),'','','');
        ENDSEC;
        DATA;
        #1 =PRODUCT('top','Top it''s; here','',(#9));
        #2 =PRODUCT_DEFINITION_FORMATION('','',#1);
        #3 =PRODUCT_DEFINITION('design','',#2,#9);
        #4 =PRODUCT('p','Leaf \\X2\\00E9\\X0\\',
          '',(#9));
        #5 =PRODUCT_DEFINITION_FORMATION_WITH_SPECIFIED_SOURCE('','',#4,.MADE.);
        #6 =PRODUCT_DEFINITION('design','',#5,#9);
        #7 =NEXT_ASSEMBLY_USAGE_OCCURRENCE('1','top.a;1','',#3,#6,$);
        #8 =NEXT_ASSEMBLY_USAGE_OCCURRENCE('2','top.b','',
          #3,#6,$);
        #10 =MANIFOLD_SOLID_BREP('',#11);
        ENDSEC;
        END-ISO-10303-21;
        """)
    c = count(text)
    assert c.entities == {"PRODUCT": 2, "NEXT_ASSEMBLY_USAGE_OCCURRENCE": 2, "MANIFOLD_SOLID_BREP": 1}
    assert c.products == ("Top it's; here", "Leaf é")
    assert c.parts == ("Leaf é",) and c.assemblies == ("Top it's; here",)
    assert c.instances == ("top.a;1", "top.b") == c.part_instances
    assert c.instances_of == {"Leaf é": 2}


def test_the_counter_reads_a_flat_file(fixture, tmp_path):
    leaves = list(_leaves(fixture.built))[:3]
    c = count_bytes(step_of([(b, b.local_body) for b in leaves], "three"))
    assert c.products == tuple(b.part.path for b in leaves) == c.parts and not c.instances
    assert count("not a step file").entities == {"PRODUCT": 0, "NEXT_ASSEMBLY_USAGE_OCCURRENCE": 0,
                                                 "MANIFOLD_SOLID_BREP": 0}


# --- the review's cases (M6c Task 4 fix batch) ---------------------------------------------------------------------


def _faces(shape) -> int:
    from aicad.kernel.faces import faces_of

    return len(faces_of(shape))


def _read_faces(path) -> int:
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer

    reader = STEPControl_Reader()
    assert reader.ReadFile(str(path)) == IFSelect_RetDone
    reader.TransferRoots()
    explorer, n = TopExp_Explorer(reader.OneShape(), TopAbs_FACE), 0
    while explorer.More():
        n += 1
        explorer.Next()
    return n


class Sheet(Part):
    def build(self):
        self.body = Box(300 * mm, 300 * mm, 10 * mm)


class Pilot(Tool):
    approach = "+z"

    def build(self):
        self.base = Cylinder(0.5 * mm, 5 * mm)


class Sheets(Assembly):
    def build(self):
        self.sheets = Sheet().at_each([Pose(i * 400 * mm, 0 * mm, 0 * mm) for i in range(3)])
        self.pilot = Pilot().at(400 * mm, 0 * mm, 9.5 * mm)
        self.mark = Cut(self.sheets[1], by=self.pilot)


def test_a_small_cut_on_one_instance_is_its_own_product(tmp_path):
    """A 1mm pilot, 0.5mm deep, in one of three 300 x 300 x 10mm sheets: its volume is within 1e-6 of the others'
    and a Common covers it, so `_same_body` called it alike and the STEP lost its two faces. The counts tell it now."""
    r = build(Sheets(), checks=False)
    assert r.ok, str(r)
    a, b, c = (r.built.children[f"sheets[{i}]"] for i in range(3))
    assert not _same_body(a, b) and not _same_body(b, a) and _same_body(a, c)
    [f] = export(r, "step", out_dir=tmp_path)["files"]
    assert count_file(f["path"]).parts == ("Sheet sheets.sheets[0]", "Sheet sheets.sheets[1]")
    assert _read_faces(f["path"]) == sum(_faces(body.shape) for _, body in r.built.bodies()) == 6 + 8 + 6
    assert _step_volume(f["path"]) == pytest.approx(sum(volume(s.shape) for s in r.built.solids()), rel=1e-9)


class Slab(Part):
    hole: Length = 0 * mm

    def build(self):
        self.body = Box(200 * mm, 200 * mm, 20 * mm)
        if self.hole > 0 * mm:
            self.h = Holes(self.hole, at=[(50 * mm, 50 * mm)]).through(self.body.top)


class Slabs(Assembly):
    def build(self):
        self.a = Slab()
        self.b = Slab(hole=0.2 * mm).at(300 * mm, 0 * mm, 0 * mm)


def test_a_tiny_hole_makes_another_body():
    r = build(Slabs(), checks=False)
    a, b = r.built.children["a"], r.built.children["b"]
    assert not _same_body(a, b)
    assert count_bytes(plain_step(r.built, r.profile)[0]).parts == ("Slab slabs.a", "Slab slabs.b")


class Notched(Assembly):
    """Two instances cut alike by their own Cuts (other cache keys, congruent bodies) and one cut elsewhere."""

    def build(self):
        self.blocks = Sheet().at_each([Pose(i * 400 * mm, 0 * mm, 0 * mm) for i in range(3)])
        self.p0 = Pilot().at(0 * mm, 0 * mm, 9.5 * mm)
        self.p1 = Pilot().at(400 * mm, 0 * mm, 9.5 * mm)
        self.p2 = Pilot().at(850 * mm, 50 * mm, 9.5 * mm)
        self.c0 = Cut(self.blocks[0], by=self.p0)
        self.c1 = Cut(self.blocks[1], by=self.p1)
        self.c2 = Cut(self.blocks[2], by=self.p2)


def test_instances_cut_alike_are_still_one_body():
    r = build(Notched(), checks=False)
    a, b, c = (r.built.children[f"blocks[{i}]"] for i in range(3))
    assert _same_body(a, b) and not _same_body(a, c)  # the same faces, edges and vertices: the cut tells c apart


class Lid(Part):
    def build(self):
        self.body = Box(10 * mm, 6 * mm, 4 * mm)


class Housing(Part):
    def build(self):
        self.body = Box(100 * mm, 60 * mm, 10 * mm)
        self.lid = Lid().at(0 * mm, 0 * mm, 20 * mm)


class Rack(Assembly):
    def build(self):
        self.hs = Housing().at_each([Pose(0 * mm, i * 100 * mm, 0 * mm, i * 30 * deg) for i in range(2)])


def test_a_pattern_of_parts_with_children_names_each_own_body(tmp_path):
    """OCCT-081: each own body at the empty location was one shape to the writer: `rack.hs[1] (own body)` was
    written under `rack.hs[0]` and the NAUO under `rack.hs[1]` was unnamed. In the fab pack's mode too."""
    r = build(Rack(), checks=False)
    for names in (None, {"rack.hs[0]": "P01 Housing", "rack.hs[1]": "P01 Housing", "rack.hs[0].lid": "P02 Lid",
                         "rack.hs[1].lid": "P02 Lid"}):
        path = tmp_path / f"rack-{names is None}.step"
        write_xcaf(r.built, names, path, r.profile)
        tree = read_back(path)
        for i in range(2):
            [h] = [n for n in tree.children if n.name == f"rack.hs[{i}]"]
            assert [n.name for n in h.children] == [f"rack.hs[{i}] (own body)", f"rack.hs[{i}].lid"], names
            assert trsf_err(h.children[0].world, r.built.children[f"hs[{i}]"].placement) < 1e-6
        if names is None:
            own = {n.product for n in tree.walk() if n.name.endswith("(own body)")}
            assert own == {"Housing rack.hs[0] (own body)"}
            assert {n.product for n in tree.walk() if n.assembly} == {"Rack rack", "Housing rack.hs[0]"}  # shared


def test_a_root_part_with_children_names_its_own_body_apart():
    r = build(Housing(), checks=False)
    c = count_bytes(plain_step(r.built, r.profile)[0])
    assert c.assemblies == ("Housing housing",)
    assert c.parts == ("Housing housing (own body)", "Lid housing.lid")
    assert c.instances == ("housing (own body)", "housing.lid")


class Printed(Assembly):
    process = "fdm"

    def build(self):
        self.lid = Lid()


class Mixed(Assembly):
    process = "cnc"

    def build(self):
        self.lid = Lid()
        self.sub = Printed().at(50 * mm, 0 * mm, 0 * mm)


def test_one_class_in_two_processes_is_two_products_in_two_colours(tmp_path):
    r = build(Mixed(), checks=False)
    path = tmp_path / "mixed.step"
    path.write_bytes(plain_step(r.built, r.profile)[0])
    by = {n.name: n for n in read_back(path).walk()}
    assert by["mixed.lid"].product == "Lid mixed.lid" and by["mixed.lid"].colour == process_colours()["cnc"]
    assert by["mixed.sub.lid"].product == "Lid mixed.sub.lid" and by["mixed.sub.lid"].colour == process_colours()["fdm"]


class Schraubé(Part):
    def build(self):
        self.body = Cylinder(2 * mm, 10 * mm)


class Gerät(Assembly):
    def build(self):
        self.schrauben_ä = Schraubé().at_each([Pose(i * 10 * mm, 0 * mm, 0 * mm) for i in range(2)])


def test_non_ascii_names_are_written_as_utf_8_once(tmp_path):
    """`TCollection_ExtendedString(text)` took each UTF-8 byte for a character, so the file held `GerÃ¤t`."""
    r = build(Gerät(), checks=False)
    data = plain_step(r.built, r.profile)[0]
    assert "Gerät gerät".encode() in data and "Ã".encode() not in data
    c = count_bytes(data)
    assert c.parts == ("Schraubé gerät.schrauben_ä[0]",) and c.assemblies == ("Gerät gerät",)
    path = tmp_path / "g.step"
    path.write_bytes(data)
    assert {n.name for n in read_back(path).walk()} == {"Gerät gerät", "gerät.schrauben_ä[0]", "gerät.schrauben_ä[1]"}
    with pytest.raises(UnicodeDecodeError):
        count_bytes("PRODUCT('Ger\xe4t')".encode("latin-1"))  # not UTF-8: strict, never read past


class Cart(Assembly):
    notch: Length = 0 * mm

    def build(self):
        self.sheets = Sheet().at_each([Pose(i * 400 * mm, 0 * mm, 0 * mm) for i in range(2)])
        if self.notch > 0 * mm:
            self.pilot = Pilot().at(400 * mm, 0 * mm, 9.5 * mm)
            self.mark = Cut(self.sheets[1], by=self.pilot)


class Carts(Assembly):
    def build(self):
        for i in range(3):
            setattr(self, f"cart_{i}", Cart(notch=(1 if i == 1 else 0) * mm).at(0 * mm, i * 500 * mm, 0 * mm,
                                                                                    i * 30 * deg))
        self.more = Cart().at_each([Pose(2000 * mm, 0 * mm, 0 * mm), Pose(2000 * mm, 500 * mm, 7 * mm, 45 * deg)])


def test_alike_sub_assemblies_share_a_product_and_one_with_a_cut_inside_does_not(tmp_path):
    """Spec §4: a sub-assembly of one class whose components are the same products at the same places is one
    product; `cart_1`'s second sheet has a pilot cut in it, so `cart_1` is its own. Read back, every leaf is where
    the build put it, by its path, and the faces and volume are the build's."""
    r = build(Carts(), checks=False)
    assert r.ok, str(r)
    data, stats = plain_step(r.built, r.profile)
    c = count_bytes(data)
    assert c.assemblies == ("Carts carts", "Cart carts.cart_0", "Cart carts.cart_1")
    assert c.parts == ("Sheet carts.cart_0.sheets[0]", "Sheet carts.cart_1.sheets[1]")
    assert c.instances_of == {"Cart carts.cart_0": 4, "Cart carts.cart_1": 1, "Sheet carts.cart_0.sheets[0]": 9,
                              "Sheet carts.cart_1.sheets[1]": 1}
    assert (stats.products, stats.assemblies, stats.instances, stats.placed) == (2, 3, 5 + 4, 10)
    path = tmp_path / "carts.step"
    path.write_bytes(data)
    tree = read_back(path)
    leaves = list(_leaves(r.built))
    assert c.part_instances == tuple(n.name for n in tree.walk() if not n.assembly and n is not tree) == tuple(
        b.part.path for b in leaves)
    by = {n.name: n for n in tree.walk()}
    for b in leaves:
        assert trsf_err(by[b.part.path].world, b.placement) < 1e-6, b.part.path
    assert _read_faces(path) == sum(_faces(body.shape) for _, body in r.built.bodies()) == 9 * 6 + 8
    assert _step_volume(path) == pytest.approx(sum(volume(s.shape) for s in r.built.solids()), rel=1e-9)
    assert plain_step(r.built, r.profile)[0] == data


def test_a_sub_assembly_moved_inside_is_not_alike():
    """The same class and products, one component placed elsewhere: not alike (a relative placement differs)."""

    class Wide(Assembly):
        gap: Length = 400 * mm

        def build(self):
            self.a = Sheet()
            self.b = Sheet().at(self.gap, 0 * mm, 0 * mm)

    class Two(Assembly):
        def build(self):
            self.w0 = Wide()
            self.w1 = Wide(gap=401 * mm).at(0 * mm, 500 * mm, 0 * mm)
            self.w2 = Wide().at(0 * mm, 1000 * mm, 0 * mm)

    r = build(Two(), checks=False)
    c = count_bytes(plain_step(r.built, r.profile)[0])
    assert c.assemblies == ("Two two", "Wide two.w0", "Wide two.w1")
    assert c.instances_of["Wide two.w0"] == 2


class DraftedLug(Part):
    process = "cnc"

    def build(self):
        self.lug = Extrude(Sketch.ellipse(30 * mm, 18 * mm), 20 * mm, taper=2 * deg)


class LugOnAPlate(Assembly):
    def build(self):
        self.lug = DraftedLug()
        self.other = DraftedLug().at(40 * mm, 0 * mm, 0 * mm)


@pytest.fixture
def unfitted(monkeypatch):
    """A taper's far edge left the offset curve it is where no spline fits it (`ruled_draft.offset_edge`)."""
    monkeypatch.setattr("aicad.kernel.ruled_draft.FIT", 1e-15)


@pytest.mark.parametrize("design", [DraftedLug, LugOnAPlate])
def test_a_drafted_ellipse_is_written_whole(design, unfitted, tmp_path):
    """Its far edge is an offset curve, which the writer drops with both its faces (OCCT-1083)."""
    r = build(design(), checks=False)
    out = export(r, "step", out_dir=str(tmp_path))
    assert "error" not in out, out
    bodies = [b for b in (r.built, *r.built.children.values()) if b.body is not None]
    assert _read_volume(out["files"][0]["path"]) == pytest.approx(sum(volume(b.body.shape) for b in bodies), rel=1e-6)


def _read_volume(path) -> float:
    reader = STEPControl_Reader()
    assert reader.ReadFile(path) == IFSelect_RetDone
    reader.TransferRoots()
    return sum(map(volume, solids_of(reader.OneShape())))


def test_a_step_file_short_of_a_face_is_refused(monkeypatch, unfitted, tmp_path):
    from aicad.kernel import step_body

    monkeypatch.setattr(step_body, "UNSAID", ())
    out = export(build(DraftedLug(), checks=False), "step", out_dir=str(tmp_path))
    assert out["error"]["code"] == "export-failed" and "1 of its 3 faces" in out["error"]["message"]
    assert not list(tmp_path.iterdir())
