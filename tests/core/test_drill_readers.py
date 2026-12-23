"""Matched holes, the readers (spec 2026-10-29-aicad-matched-holes-design.md §3, §6; plan task C): `inspect` of a
drilled `Holes` says where it came from; a part an assembly of its file drills, built, inspected or drawn without that
assembly, says so in one info line (`drilled-in-assembly`); a hole-pattern port on drilled holes works, the drilled
face named by one tag or not; readers before evaluation (the tree, a hole's index) skip or say so."""
import textwrap

import pytest

from aicad import M4, Assembly, Box, Holes, Part, attach, deg, drill, hole, mm
from aicad.actions import ACTIONS, run, validate
from aicad.cli import main
from aicad.kernel.evaluate import evaluate, port_frame
from aicad.hole.kernel.hole_checks import hole_axes
from aicad.project import build_file
from aicad.replies import inspect_text

TOL = 1e-6

BAY = '''
    """A plate drilled under a tray's two screws (matched holes)."""
    from aicad import M4, Assembly, Box, Holes, Length, Part, deg, drill, hole, mm, screw_fits


    class Plate(Part):
        def build(self):
            self.slab = Box(300 * mm, 200 * mm, 10 * mm)


    class Tray(Part):
        def build(self):
            self.pan = Box(100 * mm, 60 * mm, 4 * mm)
            self.screws = Holes(hole.clearance(M4), at=[(-40 * mm, -20 * mm), (40 * mm, 20 * mm)]).through(
                self.pan.top)


    class Bay(Assembly):
        x: Length = 50 * mm

        def build(self):
            self.base = Plate()
            self.tray = Tray().at(self.x, 20 * mm, 10 * mm, turn=30 * deg)
            drill(self.base, "tray_taps", hole.tapped(M4), under=self.tray.screws)

        def checks(self):
            yield screw_fits(M4, 12 * mm, through=self.tray.screws, into=self.base.tray_taps)


    class Bigger(Bay):
        x: Length = 60 * mm


    __main_part__ = Bay
'''
DRILL_LINE = 24  # the drill() line in BAY as written to the file


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = tmp_path_factory.mktemp("bay")
    (root / "project.toml").write_text('[project]\nprocess = "cnc"\nmaterial = "aluminium_6061"\n')
    (root / "parts").mkdir()
    (root / "parts" / "bay.py").write_text(textwrap.dedent(BAY))
    assert "drill(self.base" in (root / "parts" / "bay.py").read_text().splitlines()[DRILL_LINE - 1]
    return root


@pytest.fixture(scope="module")
def bay(project):
    out = build_file("parts/bay.py", root=project, checks=False)
    assert out.ok, str(out)
    return out


@pytest.fixture(scope="module")
def plate(project):
    out = build_file("parts/bay.py:Plate", root=project, checks=False)
    assert out.ok, str(out)
    return out


def _inspect(result, path=None):
    out = run(ACTIONS["inspect"], result, {"path": path})
    assert "error" not in out, out
    return out


# --- inspect of drilled holes says where they came from ---------------------------------------------------------


def test_inspect_of_drilled_holes_names_the_mate_the_assembly_the_side_and_the_spec(bay, project):
    out = _inspect(bay, "bay.base.tray_taps")
    assert out["node"]["drilled"] == {"by": "bay", "under": ["bay.tray.screws"], "side": "near"}
    lines = inspect_text(out, project)
    assert lines[0].startswith("feature bay.base.tray_taps (Holes)  drilled under bay.tray.screws by bay  ")
    assert lines[0].endswith(f"parts/bay.py:{DRILL_LINE}")
    assert "  drilled  hole.tapped(M4) from the near side, by bay's build() (drill())" in lines


def test_the_part_listing_marks_drilled_holes_and_its_own_holes_stay_plain(bay, project):
    lines = inspect_text(_inspect(bay, "bay"), project)
    assert any(line.strip().startswith("feature bay.base.tray_taps (Holes)  drilled under bay.tray.screws by bay")
               for line in lines)
    assert any(line.strip().startswith("feature bay.tray.screws (Holes)  parts/bay.py") for line in lines)
    tray = _inspect(bay, "bay.tray.screws")["node"]
    assert "drilled" not in tray


# --- the part built, inspected or drawn without the assembly that drills it --------------------------------------


def test_a_part_built_alone_says_the_assembly_of_its_file_drills_it(plate):
    (info,) = [d for d in plate.diagnostics if d.code == "drilled-in-assembly"]
    assert info.level == "info" and info.path == "plate"
    assert info.message == (f"plate (Plate) is drilled by Bay's build() (tray_taps, bay.py:{DRILL_LINE}): built "
                            f"without it, it has none of those holes; build Bay to see them")
    assert not any(isinstance(f, Holes) for f in plate.built.part.features)


def test_the_assembly_and_a_variant_of_it_give_no_such_line(bay, project):
    assert not [d for d in bay.diagnostics if d.code == "drilled-in-assembly"]
    bigger = build_file("parts/bay.py:Bigger", root=project, checks=False)
    assert bigger.ok and not [d for d in bigger.diagnostics if d.code == "drilled-in-assembly"]
    tray = build_file("parts/bay.py:Tray", root=project, checks=False)  # the mate is not drilled: no line
    assert not [d for d in tray.diagnostics if d.code == "drilled-in-assembly"]


def test_inspect_of_the_part_alone_carries_the_line_as_a_note(plate, project):
    out = _inspect(plate)
    lines = inspect_text(out, project)
    assert lines[1] == f"  note: plate (Plate) is drilled by Bay's build() (tray_taps, bay.py:{DRILL_LINE}): built " \
                       f"without it, it has none of those holes; build Bay to see them"


def test_the_cli_build_of_the_part_alone_prints_the_info(project, capsys, monkeypatch):
    monkeypatch.chdir(project)
    assert main(["build", "parts/bay.py:Plate", "--no-skills"]) == 0
    out = capsys.readouterr().out
    assert "drilled-in-assembly  plate (Plate) is drilled by Bay's build()" in out


def test_a_drawing_of_the_part_alone_notes_it_and_one_from_the_assembly_calls_the_holes_out(project, plate, bay,
                                                                                             tmp_path):
    def draw(result, target, part):
        request = {"target": target, "part": part, "out_dir": str(tmp_path / target.replace(":", "-")),
                   "formats": ["svg"]}
        (row,) = run(ACTIONS["drawing"], result, validate("drawing", ACTIONS["drawing"], request))["drawings"]
        return row

    alone = draw(plate, "parts/bay.py:Plate", "plate")
    assert any("is drilled by Bay's build()" in n for n in alone["notes"])
    drilled = draw(bay, "parts/bay.py", "base")
    assert not any("drilled by" in n for n in drilled["notes"])
    svg = open(drilled["files"][0], encoding="utf-8").read()
    assert "M4×0.7 THRU" in svg and "M4×0.7" not in open(alone["files"][0], encoding="utf-8").read()


# --- before evaluation ------------------------------------------------------------------------------------------


class Off(Assembly):
    """The tray off the plate: the drill is refused at evaluation, so the holes are never placed."""

    def build(self):
        self.base = Plate()
        self.tray = Tray().at(900 * mm, 0 * mm, 10 * mm)
        drill(self.base, "tray_taps", hole.tapped(M4), under=self.tray.screws)
        self.base.port("taps", self.base.tray_taps)


class Plate(Part):
    def build(self):
        self.slab = Box(300 * mm, 200 * mm, 10 * mm)


class Tray(Part):
    def build(self):
        self.pan = Box(100 * mm, 60 * mm, 4 * mm)
        self.screws = Holes(hole.clearance(M4), at=[(-40 * mm, -20 * mm), (40 * mm, 20 * mm)]).through(self.pan.top)
        self.port("mount", self.screws)


def test_readers_before_the_drill_runs_skip_its_holes_or_say_so():
    from aicad import build
    from aicad.errors import AicadError
    from aicad.paths import resolve

    result = build(Off())
    assert not result.ok and [d.code for d in result.diagnostics if d.level == "error"] == ["bad-drill"]
    assert "count" not in _inspect(result, "off.base.taps")["node"]  # not drilled: no count to give
    assert _inspect(result, "off.base.tray_taps")["node"]["drilled"]["under"] == ["off.tray.screws"]
    part = Off()
    part.record()
    with pytest.raises(AicadError) as info:
        resolve(part, "off.base.tray_taps[1]")
    assert "drilled by off's drill(), which has not run" in info.value.message


# --- a hole-pattern port on drilled holes ------------------------------------------------------------------------


class Stepped(Part):
    """A plate whose top is two boxes' tops fused (no one tag names the face the drill starts on)."""

    def build(self):
        self.a = Box(300 * mm, 200 * mm, 10 * mm)
        self.b = Box(100 * mm, 100 * mm, 10 * mm).at(200 * mm, 0 * mm, 0 * mm)


class Tray3(Part):
    """Three screws, no two-fold symmetry: a hole-pattern joint on them takes one turn."""

    def build(self):
        self.pan = Box(100 * mm, 60 * mm, 4 * mm)
        self.screws = Holes(hole.clearance(M4), at=[(-40 * mm, -20 * mm), (40 * mm, 20 * mm), (40 * mm, -20 * mm)]
                            ).through(self.pan.top)
        self.port("seat", self.screws, face=self.pan.bottom)


def _ported(plate_cls):
    class Ported(Assembly):
        def build(self):
            self.base = plate_cls()
            self.tray = Tray3().at(50 * mm, 20 * mm, 10 * mm, turn=30 * deg)
            self.under = plate_cls().at(0 * mm, 0 * mm, -10 * mm)
            drill(self.base, "tray_taps", hole.tapped(M4), under=self.tray.screws)
            self.base.port("taps", self.base.tray_taps)
            drill(self.under, "clear", hole.clearance(M4), under=self.base.taps)
            self.lid = Tray3()
            attach(self.lid.seat, to=self.base.taps)

    return Ported()


@pytest.mark.parametrize("plate_cls, named", [(Plate, True), (Stepped, False)])
def test_a_hole_pattern_port_on_drilled_holes_frames_them_and_is_drilled_under_and_attached_to(plate_cls, named):
    part = _ported(plate_cls)
    built = evaluate(part)
    assert bool(part.base.tray_taps.faces) is named
    frame = port_frame(built, part.base.taps)
    mate = [built.children["tray"].to_world(a.point) for a in hole_axes(built.children["tray"], part.tray.screws)]
    got = [frame.point(u, v) for u, v in frame.points]
    assert sorted((round(p[0], 6), round(p[1], 6)) for p in got) == sorted(
        (round(p[0], 6), round(p[1], 6)) for p in mate)
    node = built.children["under"]
    under = sorted((round(p[0], 6), round(p[1], 6)) for p in (node.to_world(a.point)
                                                                for a in hole_axes(node, part.under.clear)))
    assert under == sorted((round(p[0], 6), round(p[1], 6)) for p in mate)
    lid = built.children["lid"]
    assert sorted((round(p[0], 6), round(p[1], 6)) for p in (lid.to_world(a.point)
                                                              for a in hole_axes(lid, part.lid.screws))) == pytest.approx(
        sorted((round(p[0], 6), round(p[1], 6)) for p in mate), abs=1e-5)


def test_a_drill_under_drilled_holes_runs_after_them_whatever_the_order_of_the_steps():
    class Reversed(Assembly):
        def build(self):
            self.base = Plate()
            self.tray = Tray().at(50 * mm, 20 * mm, 10 * mm, turn=30 * deg)
            self.under = Plate().at(0 * mm, 0 * mm, -10 * mm)
            self.base.port("taps", drill(self.base, "tray_taps", hole.tapped(M4), under=self.tray.screws))
            drill(self.under, "clear", hole.clearance(M4), under=self.base.taps)
            self._drills.reverse()  # the drill under the port is visited first: it waits for the drill it reads

    part = Reversed()
    built = evaluate(part)
    assert len(list(hole_axes(built.children["under"], part.under.clear))) == 2


def test_the_routers_base_built_alone_says_the_router_drills_it():
    from pathlib import Path

    root = Path(__file__).parents[2] / "examples" / "router"
    out = build_file("parts/router.py:Base", root=root, checks=False)
    (info,) = [d for d in out.diagnostics if d.code == "drilled-in-assembly"]
    assert info.path == "base" and info.message.startswith("base (Base) is drilled by Router's build() (foot_taps, "
                                                           "y_taps, bracket_taps_{tag}{i} and ")


def test_a_build_never_imports_a_module_by_the_name_of_one_its_part_came_from(tmp_path, monkeypatch):
    """A part outlives its module (another project's `lib.shelf`, dropped since): what answers to that name now is
    another file, and importing it would leave it in the way of the next project's own."""
    import sys

    from aicad import build

    (tmp_path / "gone_shelf.py").write_text("")
    monkeypatch.syspath_prepend(tmp_path)

    def shelf(self):
        self.board = Box(20 * mm, 20 * mm, 4 * mm)

    assert build(type("Shelf", (Part,), {"build": shelf, "__module__": "gone_shelf"})(), checks=False).ok
    assert "gone_shelf" not in sys.modules
