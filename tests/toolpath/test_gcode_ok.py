"""`toolpath.gcode_ok` on a small tray: the checks held to G-code written here in place of FreeCAD's, right and then wrong in one
known way each; and FreeCAD itself, where it is installed."""
import shutil

import pytest

from aicad import M5, Box, Holes, N, Part, build, hole, kN, mm, rpm
from aicad.analysis.program import Answer, Settled
from aicad.core.units import minute
from aicad.kernel.export import export
from aicad.kits import making, toolpath
from aicad.kits.toolpath.kernel import gcode_run
from aicad.profile import Profile

HOLDER = ((40 * mm, 60 * mm),)
SLIM = ((14 * mm, 60 * mm),)
FACE = making.mill("30mm face mill", d=30 * mm, flute=8 * mm, out=50 * mm, holder=HOLDER, force=400 * N)
END = making.mill("8mm end mill", d=8 * mm, flute=20 * mm, out=30 * mm, holder=HOLDER, force=300 * N)
DRILL = making.twist_drill("4.2mm drill", d=4.2 * mm, flute=30 * mm, out=40 * mm, holder=SLIM, force=200 * N)
TAP = making.tap("M5 tap", d=5 * mm, flute=15 * mm, out=40 * mm, holder=SLIM, force=50 * N)
CUTS = (toolpath.cut(FACE, speed=5000 * rpm, feed=1500 * mm / minute, down=1 * mm, over=20 * mm, flutes=4),
        toolpath.cut(END, speed=10000 * rpm, feed=1200 * mm / minute, down=4 * mm, over=2 * mm, flutes=3),
        toolpath.cut(DRILL, speed=4000 * rpm, feed=200 * mm / minute),
        toolpath.cut(TAP, speed=400 * rpm, feed=None, pitch=0.8 * mm))
MILL = {"speeds": (100 * rpm, 12000 * rpm), "travel": (500 * mm, 400 * mm, 300 * mm)}
MAKES, CLEAR, FORCE = "the G-code makes the part", "op10's G-code runs clear", "op10's cuts stay within their tools' force"


class Tray(Part):
    """A 60 x 40 x 20mm plate, a bore 22mm across and 14mm deep, a tapped hole beside it, and 2mm to come off its top."""

    process = "cnc"
    material = "aluminium_6061"
    control = "linuxcnc"
    ask: dict = {}

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 20 * mm)
        self.bore = Holes(22 * mm, 14 * mm, at=[(-10 * mm, 0 * mm)]).through(self.body.top)
        self.screw = Holes(hole.tapped(M5, thread_length=8 * mm), 11 * mm, at=[(20 * mm, 0 * mm)]).through(self.body.top)

    def route(self):
        b = self.body
        return making.route(making.block(above=2 * mm), making.setup(
            "op10", up="+z", tools=(FACE, END, DRILL, TAP), hold=making.vise(
                b.front, b.back, rest=b.bottom, width=50 * mm, grip=8 * mm, height=40 * mm, force=5 * kN, friction=0.2)),
            fine=1 * mm)

    def checks(self):
        yield from toolpath.gcode_ok(self, self.route(), **({"machine": toolpath.machine(self.control, **MILL), "cuts": CUTS}
                                                            | self.ask))


def by_hand(z=6.0, r=7.0, tip=7.74) -> str:
    """The tray's file by hand: the top in two passes, the bore in rings, the hole drilled and tapped. The fixed jaw is
    at the back of the machine and closes on the part's front, so the part stands turned half round."""
    out = ["G17 G21 G90 G94 G64 P0.01", "M6 T1", "G43 H1", "M3 S5000", "G0 X-20 Y10 Z27"]
    for top in (21, 20):
        out += [f"G0 X-20 Y10 Z{top + 2}", f"G1 Z{top} F500", "G1 X80 F1500", "G1 Y30", "G1 X-20", "G0 Z27"]
    out += ["M5", "M6 T2", "G43 H2", "M3 S10000", "G0 X40 Y20 Z27", "G0 Z21"]
    for down in (17, 14, 11, 8, z):
        out += [f"G1 X40 Y20 Z{down} F200"]
        for ring in (1.5, 3, 4.5, 6, r):
            out += [f"G1 X{40 + ring} Y20 F1200", f"G3 X{40 + ring} Y20 I{-ring} J0"]
        out += ["G1 X40 Y20"]
    out += ["G0 Z27", "M5", "M6 T3", "G43 H3", "M3 S4000", "G0 X10 Y20 Z27", f"G98 G83 X10 Y20 Z{tip} R22 Q3 F200", "G80",
            "M5", "M6 T4", "G43 H4", "M3 S400", "G0 X10 Y20 Z27", "G98 G84 X10 Y20 Z12 R22 F320", "G80", "G0 Z27", "M5", "M2"]
    return "\n".join(out) + "\n"


@pytest.fixture
def freecad(monkeypatch):
    """What FreeCAD is to answer: a text for its one file."""
    given = {}

    def ask(programs, tools, stock, safe, control, blend):
        given["programs"] = programs
        return Answer({p.name: given["text"] for p in programs}, (Settled("operations with no path:", 0, 0),))

    monkeypatch.setattr("aicad.kits.toolpath.kernel.gcode_run.ask_freecad", ask)
    given["text"] = by_hand()
    return given


def checked(part=Tray, **ask):
    result = build(type("Asked", (part,), {"ask": ask})(), level="heavy")
    assert result.built is not None, result.diagnostics
    return {c.name: c for c in result.checks}


def failed(got) -> set:
    return {name for name, c in got.items() if not c.passed}


def test_right_gcode_passes_every_check(freecad):
    got = checked()
    assert set(got) == {MAKES, CLEAR, FORCE} and not failed(got), [c.message for c in got.values()]
    assert "never cut on a machine" in got[MAKES].message


@pytest.mark.parametrize("change, face, words", [
    ({"r": 7.1}, "bore", "cut into"),
    ({"r": 6.9}, "bore", "metal left"),
    ({"z": 5.9}, "bore", "cut into"),
    ({"z": 6.1}, "bore", "metal left"),
    ({"tip": 9.0}, "screw", "metal left"),
    ({"tip": -1.0}, "body.bottom", "cut into"),
])
def test_a_tenth_of_a_millimetre_out_is_seen(freecad, change, face, words):
    freecad["text"] = by_hand(**change)
    got = checked()
    assert MAKES in failed(got) and got[MAKES].code == "gcode-off"
    assert face in got[MAKES].message and words in got[MAKES].message


@pytest.mark.parametrize("old, new, words", [
    ("G1 X80 F1500", "G0 X80\nG1 F1500", "a rapid move runs"),
    ("G0 X40 Y20 Z27\nG0 Z21", "G0 X40 Y20 Z27\nG0 Z15", "a rapid move runs"),
    ("G0 X10 Y20 Z27\nG98 G83", "G0 X10 Y20 Z18\nG98 G83", "before its way across is known"),
    ("G0 X-20 Y10 Z23", "G0 X30 Y70 Z27\nG1 Z5 F900\nG1 Y58\nG0 Z27\nG0 X-20 Y10 Z23", "into a clamp"),
    ("G64 P0.01", "G64", "round corners"),
    ("G1 Z21 F500\nG1 X80 F1500", "G1 X80 Z21 F0", "no feed"),
    ("M3 S4000", "M3 S40000", "turns at 40000rpm"),
    ("R22 F320", "R22 F300", "mm a turn and its thread"),
    ("G1 X80 F1500", "G1 X600 F1500", "past the machine's 500mm"),
])
def test_what_would_break_a_tool_is_seen(freecad, old, new, words):
    assert old in freecad["text"]
    freecad["text"] = freecad["text"].replace(old, new, 1)
    got = checked()
    assert CLEAR in failed(got) and got[CLEAR].code == "gcode-unsafe"
    assert words in got[CLEAR].message


def test_a_short_tool_whose_holder_meets_the_part(freecad, monkeypatch):
    short = making.mill("8mm end mill", d=8 * mm, flute=9 * mm, out=10 * mm, holder=HOLDER, force=300 * N)

    class Short(Tray):
        def route(self):
            r = Tray.route(self)
            s = r.setups[0]
            return making.route(r.blank, making.setup("op10", up="+z", tools=(FACE, short, DRILL, TAP), hold=s.hold), fine=1 * mm)

    cut = toolpath.cut(short, speed=10000 * rpm, feed=1200 * mm / minute, down=4 * mm, over=2 * mm, flutes=3)
    plan = gcode_run.plan_setup

    def sent(run, *a):  # planned by hand: the route's own reading would not send this tool there at all
        out = plan(run, *a)
        out.numbers.update({1: a[3][id(FACE)], 2: cut})
        return out

    monkeypatch.setattr(gcode_run, "plan_setup", sent)
    got = checked(Short, cuts=(CUTS[0], cut, *CUTS[2:]))
    assert "holder runs" in got[CLEAR].message


def test_a_cut_too_heavy_for_the_hold(freecad):
    freecad["text"] = freecad["text"].replace("G1 X80 F1500", "G1 X80 F30000")
    got = checked()
    assert failed(got) == {FORCE} and got[FORCE].code == "gcode-force"
    assert "30mm face mill pushes about" in got[FORCE].message


def test_a_metal_with_no_known_force(freecad):
    class Steel(Tray):
        material = "steel"

    assert "give gcode_ok kc=" in checked(Steel)[FORCE].message
    assert "30mm face mill 296N" in checked(Steel, kc=2500 * N / mm ** 2)[FORCE].message


def test_the_metal_a_project_says_is_the_parts(freecad):
    class Unsaid(Tray):
        material = None

    got = {c.name: c for c in build(Unsaid(), level="heavy", profile=Profile(material="aluminium_6061")).checks}
    assert not failed(got), got


def test_a_slope_gets_no_toolpath_and_no_pass(freecad):
    from aicad import Chamfer

    class Sloped(Tray):
        def build(self):
            Tray.build(self)
            self.edge = Chamfer(2 * mm, edges_between=(self.body.top, self.body.left))

    got = checked(Sloped)
    assert "neither level nor upright" in got[MAKES].message and not got[MAKES].passed


def test_only_passing_gcode_is_exported(freecad, tmp_path):
    out = export(build(Tray(), level="heavy"), "gcode", out_dir=tmp_path)
    assert "error" not in out, out
    names = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file())
    assert [n.split("gcode/")[1] for n in names] == ["asked/SETUPS.md", "asked/op10.nc"] or len(names) == 2
    sheet = next(tmp_path.rglob("SETUPS.md")).read_text()
    assert "never cut metal" in sheet and "Held in a vise, 8mm of it between the jaws" in sheet
    freecad["text"] = by_hand(r=7.1)
    assert "error" in export(build(Tray(), level="heavy"), "gcode", out_dir=tmp_path / "b")
    assert not list((tmp_path / "b").rglob("*.nc"))


def test_no_freecad_is_a_failure_that_says_how_to_get_it(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda name: None)
    got = checked()
    assert failed(got) == {MAKES, CLEAR, FORCE}
    assert "conda" in got[MAKES].message


@pytest.mark.parametrize("ask, words", [
    ({"cuts": CUTS[:3]}, "no toolpath.cut for 'M5 tap'"),
    ({"machine": None}, "machine="),
    ({"within": 0.001 * mm}, "within="),
    ({"zero": {"op99": "centre"}}, "zero="),
])
def test_what_is_refused(ask, words):
    result = build(type("Asked", (Tray,), {"ask": ask})(), level="heavy")
    said = " ".join([d.message for d in result.diagnostics] + [c.message for c in result.checks])
    assert words in said and not result.ok


needs_freecad = pytest.mark.skipif(shutil.which("freecadcmd") is None, reason="needs FreeCAD")


@needs_freecad
@pytest.mark.parametrize("zero", ["corner", "centre"])
def test_freecads_own_file_for_linuxcnc(zero):
    got = checked(zero={"op10": zero})
    assert not failed(got), [c.message for c in got.values()]


@needs_freecad
def test_freecads_files_for_grbl():
    """It cuts the same; the tap is what grbl can't do."""
    class Grbl(Tray):
        control = "grbl"

    got = checked(Grbl)
    assert got[MAKES].passed and got[FORCE].passed
    assert "grbl 1.1 has no G84" in got[CLEAR].message
