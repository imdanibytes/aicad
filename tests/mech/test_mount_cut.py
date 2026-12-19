"""W2 Task 1 (spec §2's "unsure", §10 task 1): an assembly's `Cut` reaches its target as exported and as linted, so a
clip's mount can be a `Cut` of its host, as `wood.butt_hinge`'s mortises are. Measured while planning: a machined
plate's STEP and a printed plate's STL, each written by `aicad export --each`, carry the cut, and the body lints read
it (a printed plate's back pocket is a 90deg overhang, its roof a bridge). Pinned here, so a change that cut only the
placed body, not the exported or linted one, fails before W2's mounts rest on it."""
import math
import struct
from pathlib import Path

import pytest

from aicad.kernel.export import export
from aicad.project import build_file

RIG = '''from aicad import *


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(100 * mm, 60 * mm, 12 * mm)


class PrintedPlate(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 6 * mm)


class Mount(Tool):
    """A push mount's hole and back pocket, its origin on the host's top face: a 6.5mm hole through, and a 10.9mm
    pocket from 12mm under the face up to a 3.5mm web (the fir tree's thickest panel)."""

    def build(self):
        self.hole = Cylinder(3.25 * mm, 20 * mm).at(0 * mm, 0 * mm, -19 * mm)
        self.pocket = Cylinder(5.45 * mm, 8.5 * mm).at(0 * mm, 0 * mm, -12 * mm)


class Rig(Assembly):
    def build(self):
        self.plate = Plate()
        self.mount = Mount().at(20 * mm, 0 * mm, 12 * mm)
        self.cut = Cut(self.plate, by=self.mount)
        self.pplate = PrintedPlate().at(0 * mm, 100 * mm, 0 * mm)
        self.pmount = Mount().at(0 * mm, 100 * mm, 6 * mm)
        self.pcut = Cut(self.pplate, by=self.pmount)


__main_part__ = Rig
'''
HOLE, POCKET = math.pi * 3.25 ** 2, math.pi * 5.45 ** 2  # mm²


@pytest.fixture(scope="module")
def rig(tmp_path_factory):
    root = tmp_path_factory.mktemp("w2cut")
    (root / "project.toml").write_text('[project]\nprocess = "cnc"\nmaterial = "aluminium_6061"\n')
    (root / "parts").mkdir()
    (root / "parts" / "rig.py").write_text(RIG)
    return root, build_file("parts/rig.py", root=root)


def _step_volume(path) -> float:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.STEPControl import STEPControl_Reader

    reader = STEPControl_Reader()
    reader.ReadFile(str(path))
    reader.TransferRoots()
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(reader.OneShape(), props)
    return props.Mass()


def _stl_volume(path) -> float:
    data = path.read_bytes()
    count = struct.unpack("<I", data[80:84])[0]
    total = 0.0
    for i in range(count):
        a, b, c = (struct.unpack("<3f", data[84 + i * 50 + 12 * k:96 + i * 50 + 12 * k]) for k in (1, 2, 3))
        total += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
                  + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
    return total


def test_a_machined_hosts_step_carries_its_cut(rig, tmp_path):
    """The 12mm plate: the hole through its 3.5mm web, the pocket the 8.5mm under it."""
    root, result = rig
    out = export(result, "stl", out_dir=tmp_path, each=True)
    [step] = [f for f in out["files"] if f["part"] == "rig.plate"]
    assert step["format"] == "step" and step["process"] == "cnc"
    removed = HOLE * 3.5 + POCKET * 8.5
    assert _step_volume(step["path"]) == pytest.approx(100 * 60 * 12 - removed, abs=0.01)


def test_a_printed_hosts_stl_carries_its_cut(rig, tmp_path):
    """The 6mm plate: the hole through its 3.5mm web, the pocket the 2.5mm under it (a mesh: within its chords)."""
    root, result = rig
    out = export(result, "stl", out_dir=tmp_path, each=True)
    [stl] = [f for f in out["files"] if f["part"] == "rig.pplate"]
    whole, removed = 60 * 40 * 6, HOLE * 3.5 + POCKET * 2.5
    got = _stl_volume(Path(stl["path"]))
    assert got == pytest.approx(whole - removed, abs=0.05 * removed), (got, whole - removed)


def test_the_hosts_lints_read_the_cut(rig):
    """A printed plate's back pocket, printed from its back, is a 90deg overhang: the lint reads the cut body."""
    _, result = rig
    [d] = [d for d in result.diagnostics if d.code == "potential-overhang"]
    assert d.path == "rig.pplate" and "rig.pcut.cut_by[pmount]" in d.message, d.message
