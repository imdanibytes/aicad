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

from aicad import Assembly, Box, Part, Pose, build, build_file, deg, mm
from aicad.fab.step_count import count
from aicad.kernel.export import _step, export
from aicad.kernel.faces import volume
from aicad.kernel.xcaf import plain_step, read_back, trsf_err

REPO = Path(__file__).resolve().parents[1]
FIXTURE = REPO / "examples" / "machine_scale"
KNOB = REPO / "examples" / "knob"
# sha256 of `aicad export parts/knob.py --root examples/knob --format step` before M6c Task 4 (5651570): a part's
# plain STEP is the flat `_step`, unchanged. Refresh only if OCCT itself (uv.lock) changes what `_step` writes.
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
    assert by["machine_scale.base_screws[7]"].product == "CapScrew machine_scale.base_screws[0]"
    assert by["machine_scale.carriages[3].screws[2]"].product == "CapScrew machine_scale.base_screws[0]"
    assert by["machine_scale.carriages[3]"].product == "Carriage carriages[3]" and by["machine_scale.carriages[3]"].assembly
    assert by["machine_scale.motor_2"].product == "Motor machine_scale.motor_0"


def test_the_fixture_reads_back_through_the_pure_python_counter(written):
    c = count(written.read_text(encoding="latin-1"))
    assert len(c.parts) == CLASSES and len(set(c.parts)) == CLASSES
    assert len(c.part_instances) == 300
    assert c.entities["MANIFOLD_SOLID_BREP"] == CLASSES  # each class's solid written once
    assert c.entities["PRODUCT"] == CLASSES + 1 + 8  # the root and the eight carriages
    assert c.entities["NEXT_ASSEMBLY_USAGE_OCCURRENCE"] == 300 + 8
    assert c.instances_of["CapScrew machine_scale.base_screws[0]"] == 40 + 20 + 32 + 12 + 16 + 32
    assert "Carriage carriages[0]" in c.assemblies


def test_sampled_instances_are_where_the_build_put_them(fixture, written):
    by = {n.name: n for n in read_back(written).walk()}
    leaves = list(_leaves(fixture.built))
    sample = leaves[::15]
    assert len(sample) == 20
    for b in sample:
        assert trsf_err(by[b.part.path].world, b.placement) < 1e-6, b.part.path


def test_the_solids_read_back_at_the_builds_volume(fixture, written):
    built = sum(volume(s.shape) for s in fixture.built.solids())
    assert _step_volume(written) == pytest.approx(built, rel=1e-6)


def test_it_is_at_most_1_3_times_a_step_per_class(fixture, written):
    firsts = {}
    for b in _leaves(fixture.built):
        firsts.setdefault(type(b.part), b)
    assert len(firsts) == CLASSES
    per_class = sum(len(_step([(b, b.local_body)], b.part.path)) for b in firsts.values())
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
    c = count(Path(f["path"]).read_text(encoding="latin-1"))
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
    c = count((out / "machine_scale.step").read_text(encoding="latin-1"))
    assert reply["files"][0]["bytes"] == (out / "machine_scale.step").stat().st_size
    assert len(c.parts) == CLASSES and len(c.part_instances) == 300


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
    c = count(_step([(b, b.local_body) for b in leaves], "three").decode("latin-1"))
    assert c.products == tuple(b.part.path for b in leaves) == c.parts and not c.instances
    assert count("not a step file").entities == {"PRODUCT": 0, "NEXT_ASSEMBLY_USAGE_OCCURRENCE": 0,
                                                 "MANIFOLD_SOLID_BREP": 0}
