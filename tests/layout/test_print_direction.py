"""A part's own print direction (L1 spec §7): a class attribute like `process`, the nearest ancestor's applying
first, then the profile's [fdm] print_direction; the print lints, max_overhang(), the teardrop rule, the hole checks
and export --each's pose read it; it is in the part's cache key; render --print shows the part in its print pose."""
import inspect
import struct
from pathlib import Path

import pytest

from aicad import M3, Assembly, Box, Extrude, Holes, Part, Sketch, build, hole, max_overhang, mm
from aicad.cache import key_material
from aicad.cli import main
from aicad.process import print_direction_of
from aicad.profile import Profile

FDM = Profile(process="fdm")


class Tub(Part):
    """An open box, floor on the bed: nothing faces down but its floor."""

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(36 * mm, 26 * mm).on(self.body.top), 13 * mm, cut=True)


class Lid(Part):
    """Modelled as assembled, plate up and its lip hanging below; printed plate down."""

    print_direction = (0, 0, -1)

    def build(self):
        self.plate = Box(40 * mm, 30 * mm, 2 * mm)
        self.lip = Box(35 * mm, 25 * mm, 3 * mm).on(self.plate.bottom)

    def checks(self):
        yield max_overhang()


class PlainLid(Lid):
    print_direction = None  # the project's direction: +z, so the plate's underside ring overhangs


class Case(Assembly):
    def build(self):
        self.tub = Tub()
        self.lid = Lid().at(0 * mm, 0 * mm, 15 * mm)


def overhangs(result, path):
    return [d for d in result.diagnostics if d.code == "potential-overhang" and d.path == path]


def test_resolution_own_then_ancestor_then_profile():
    case = Case().record()
    assert print_direction_of(case.lid, FDM).value == (0.0, 0.0, -1.0)
    assert print_direction_of(case.lid, FDM).origin == "own"
    assert print_direction_of(case.tub, FDM).value == (0.0, 0.0, 1.0)
    assert print_direction_of(case.tub, FDM).origin == "project"

    class Sideways(Assembly):
        print_direction = (0, 1, 0)

        def build(self):
            self.tub = Tub()

    side = Sideways().record()
    assert print_direction_of(side.tub, FDM).value == (0.0, 1.0, 0.0)
    assert print_direction_of(side.tub, FDM).origin == "sideways"


def test_a_bad_direction_is_bad_profile_at_its_class_line():
    class Bad(Part):
        print_direction = (0, 0, 0)

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    [e] = [d for d in build(Bad(), FDM).diagnostics if d.level == "error"]
    assert e.code == "bad-profile" and "print_direction must be three numbers, not all zero" in e.message
    assert e.source == f"{__file__}:{inspect.getsourcelines(Bad)[1]}"  # the class line, as for process


def test_the_lid_prints_its_own_way_and_the_tub_the_projects():
    result = build(Case(), FDM)
    assert not overhangs(result, "case.lid") and not overhangs(result, "case.tub")
    assert all(c.passed for c in result.checks), str(result)

    class PlainCase(Case):
        def build(self):
            self.tub = Tub()
            self.lid = PlainLid().at(0 * mm, 0 * mm, 15 * mm)

    plain = build(PlainCase(), FDM)
    assert overhangs(plain, "plain_case.lid")
    assert not all(c.passed for c in plain.checks)  # max_overhang() reads the project's +z for it


def test_the_teardrop_rule_reads_the_parts_direction():
    class Upright(Part):
        """A plate drilled through its top, printed on its side: the hole's axis lies across the print."""

        print_direction = (0, 1, 0)

        def build(self):
            self.body = Box(20 * mm, 20 * mm, 6 * mm)
            self.h = Holes(hole.clearance(M3)).through(self.body.top)

    from aicad.kernel.faces import is_planar

    built = build(Upright(), FDM).built
    walls = [k.face for k, tags in built.body.table.faces.items() if any(t.feature is built.part.h for t in tags)]
    assert any(is_planar(f) for f in walls)  # a teardrop's flat sides; a round hole has none


def stl_points(path: Path) -> list[tuple[float, float, float]]:
    data = path.read_bytes()
    (n,) = struct.unpack_from("<I", data, 80)
    return [struct.unpack_from("<3f", data, 84 + 50 * i + 12 + 12 * k) for i in range(n) for k in range(3)]


PROJECT = '''from aicad import Assembly, Box, Extrude, Part, Sketch, mm


class Tub(Part):
    def build(self):
        self.body = Box(40 * mm, 30 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(36 * mm, 26 * mm).on(self.body.top), 13 * mm, cut=True)


class Lid(Part):
    print_direction = (0, 0, -1)  # printed plate down

    def build(self):
        self.plate = Box(40 * mm, 30 * mm, 2 * mm)
        self.lip = Box(35 * mm, 25 * mm, 3 * mm).on(self.plate.bottom)


class Case(Assembly):
    def build(self):
        self.tub = Tub()
        self.lid = Lid().at(0 * mm, 0 * mm, 15 * mm)


__main_part__ = Case
'''


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "case"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (root / "parts" / "case.py").write_text(PROJECT)
    monkeypatch.chdir(root)
    return root


def test_export_each_poses_the_lid_plate_down_and_the_tub_floor_down(project):
    assert main(["export", "parts/case.py", "--format", "stl", "--each"]) == 0
    lid = stl_points(project / "out" / "print" / "case.lid.stl")
    low = [p for p in lid if abs(p[2]) < 1e-4]
    assert min(p[2] for p in lid) == pytest.approx(0, abs=1e-4)
    assert max(p[0] for p in low) - min(p[0] for p in low) == pytest.approx(40, abs=1e-3)  # the plate, not the lip
    tub = stl_points(project / "out" / "print" / "case.tub.stl")
    low = [p for p in tub if abs(p[2]) < 1e-4]
    assert max(p[0] for p in low) - min(p[0] for p in low) == pytest.approx(40, abs=1e-3)


def test_render_print_draws_the_part_in_its_pose(project):
    assert main(["render", "parts/case.py", "--part", "case.lid", "--print", "--views", "front"]) == 0
    assert (project / "out" / "case.lid-print-front.png").is_file()
    assert main(["render", "parts/case.py", "--print"]) != 0  # it needs --part


def test_render_print_poses_the_body_as_export_does(project):
    from aicad.kernel.render_scene import _print_bodies
    from aicad.project import build_file

    result = build_file("parts/case.py")
    [(_, body)] = _print_bodies(result, result.built.children["lid"])
    from aicad.kernel.faces import bounds

    b = bounds(body.shape)
    assert b[2] == pytest.approx(0, abs=1e-6) and b[5] == pytest.approx(5, abs=1e-6)


def test_the_effective_direction_is_in_the_cache_key():
    class Plate(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 4 * mm)
            self.h = Holes(hole.clearance(M3)).through(self.body.top)

    class Down(Assembly):
        print_direction = (0, 0, -1)

        def build(self):
            self.p = Plate()

    class Up(Assembly):
        def build(self):
            self.p = Plate()

    down = dict(key_material(Down().record().p, Profile())["profile"])
    up = dict(key_material(Up().record().p, Profile())["profile"])
    assert down["part.print_direction"] != up["part.print_direction"]  # the assembly's, and none
    assert down["fdm.print_direction"] == up["fdm.print_direction"] == "(0, 0, 1)"  # the project's


def test_the_hole_checks_read_the_parts_direction(monkeypatch):
    """An insert in a plate printed on its side (+y up): the insert wall check reads the hole as `kernel.holes` cut
    it, a teardrop pointing +y (a round hole, `toward` None, under the project's +z)."""
    import aicad.hole.kernel.hole_checks as hole_checks
    from aicad import M3_HEATSET

    class Edge(Part):
        process = "fdm"
        print_direction = (0, 1, 0)

        def build(self):
            self.plate = Box(30 * mm, 30 * mm, 10 * mm)
            self.inserts = Holes(hole.insert(M3_HEATSET), at=[(0 * mm, 11 * mm)]).through(self.plate.top)

    class FlatEdge(Edge):
        print_direction = None

    read = []
    real = hole_checks.hole_outline
    monkeypatch.setattr(hole_checks, "hole_outline", lambda *args: read.append(real(*args)) or read[-1])

    def outlines(part):
        read.clear()
        assert [c for c in build(part).checks if c.name.endswith(": insert wall")]
        return list(read)

    assert outlines(FlatEdge()) and all(o.toward is None for o in read)
    assert outlines(Edge()) and all(o.toward is not None for o in read)
