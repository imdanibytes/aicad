"""Finding the threads (G2a Task 10, spec §4): aicad help threads equal over the CLI and MCP, its snippets built in a
worked file, its numbers what aicad.thread computes, and the threads-available hint on a hand-made thread."""
import anyio
import pytest

from aicad import build_file, skills
from aicad.cli import main
from aicad.thread import metric, nut_hex, threads_text, trapezoidal

SNIPPETS = ('thread.metric("M10")', "thread.nut_hex(M10)", "Thread(M10, 15*mm).on(self.knob.top)",
            "Holes(hole.tapped(M10)).through(self.body.end)", "threads_mate(self.screw.thread, self.nut.tapped)",
            'allow("potential-overhang", on=self.thread')

WORKED = '''"""A thumb screw in a printed nut (the snippets of aicad help threads)."""
from aicad import Assembly, Cylinder, Extrude, Holes, Part, Sketch, Thread, hole, mm, thread, threads_mate

M10 = thread.metric("M10")
NUT = thread.nut_hex(M10)


class ThumbScrew(Part):
    def build(self):
        self.knob = Cylinder(15*mm, 8*mm)
        self.thread = Thread(M10, 15*mm).on(self.knob.top)
        self.allow("potential-overhang", on=self.thread, reason="a 60deg thread's flank, as on any printed screw")


class Nut(Part):
    def build(self):
        self.body = Extrude(Sketch.polygon(6, across_flats=NUT.across_flats), NUT.thickness)
        self.tapped = Holes(hole.tapped(M10)).through(self.body.end)
        self.allow("potential-overhang", on=self.tapped, reason="an internal thread's flank, as in any printed nut")


class Clamp(Assembly):
    def build(self):
        self.screw = ThumbScrew().at(0*mm, 0*mm, -2*mm)
        self.nut = Nut().at(0*mm, 0*mm, 8*mm)

    def checks(self):
        yield threads_mate(self.screw.thread, self.nut.tapped)


__main_part__ = Clamp
'''


@pytest.fixture(autouse=True)
def package_skills(monkeypatch):
    monkeypatch.setattr(skills, "SKILL_DIRS", [skills.PACKAGE_DIR])
    monkeypatch.setattr(skills, "REGISTERED", [])
    monkeypatch.setenv(skills.ENV, str(skills.PACKAGE_DIR))
    monkeypatch.setenv(skills.ENV_ONLY, "1")


def _project(tmp_path, code):
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (tmp_path / "parts").mkdir(exist_ok=True)
    (tmp_path / "parts" / "p.py").write_text(code)
    return build_file("parts/p.py", root=tmp_path)


def test_help_threads_is_the_text_the_mcp_resource_serves(capsys):
    assert main(["help", "threads"], supervise=False) == 0
    assert capsys.readouterr().out.rstrip("\n") == threads_text()
    pytest.importorskip("mcp")
    from aicad.mcp_server import INSTRUCTIONS, THREADS_URI, create_server

    assert THREADS_URI == "aicad://reference/threads" and THREADS_URI in INSTRUCTIONS
    [served] = list(anyio.run(create_server().read_resource, THREADS_URI))
    assert served.content == threads_text()


def test_help_threads_covers_what_the_spec_names():
    text = threads_text()
    for words in ("ISO 68-1", "ISO 262", "trapezoidal", "Tr10x2", "nut_hex", "ISO 4032", "[fits] thread", "0.2mm",
                  "below M5", "hole.insert(...) or a pilot", "M6 and up print reliably", "Thread(", "bevel=True",
                  "side, flank, start, end", "hole.tapped", "modelled=True", "6g/6H", "threads_mate", "0.05mm",
                  "0.8·d", "20deg", "36", "threads-interfere", "bad-thread", "printed-thread-small", "HelicalSweep",
                  "OCCT-043", "not in aicad yet: UNF, the fire-hose NH sizes", "ISO 228-1", "ISO 7-1", "ASME B1.20.1",
                  "ASME B1.20.7", "3/4-11.5 NH-2A",
                  # the reviews' notes (G2a Tasks 4 and 5): what was built
                  "M8 and up", "M6 26%, M8 41%, M10 51%", "a quarter of the thread's depth", "threads-misfit",
                  "Tr10x2 about 30deg", "no [fits] hole", "modelled=False"):
        assert words in text, words
    assert not text.endswith("\n")


def test_the_numbers_in_the_text_are_aicads():
    """Each number help threads states is what aicad.thread computes (FDM, the default 0.2mm)."""
    text = threads_text()
    m10 = metric("M10")
    assert m10.designation == "M10x1.5" and "M10x1.5" in text and 'thread.metric("M10x1.25")' in text
    assert metric("M10x1.25").pitch.value == 1.25 and metric("M10", hand="left").label == "M10x1.5 LH"
    tr = trapezoidal("Tr10x2")
    assert 'thread.trapezoidal("Tr10x2")   ISO 2904: 30deg, depth P/2' in text
    assert tr.thread_angle.value == 30 and tr.depth.value == 1.0
    assert f"M10.depth {m10.depth.value:.3f}mm" in text and m10.flank_angle.value == 30
    assert f"M10.pitch_d {m10.pitch_d.value:.3f}mm" in text and f"M10.minor_d {m10.minor_d.value:.3f}mm" in text
    nut = nut_hex(m10)
    assert f"{nut.across_flats.value:g}mm across flats, {nut.thickness.value:g}mm thick" in text
    for name, share in (("M6", 26), ("M8", 41), ("M10", 51)):
        t = metric(name)
        engaged = t.form(True, process="fdm").crest_r - t.form(False, process="fdm").root_r
        assert round(100 * engaged / t.depth.value) == share, name
    m5 = metric("M5")
    assert round(100 * (m5.form(True, process="fdm").crest_r - m5.form(False, process="fdm").root_r) / m5.depth.value) == 8 and "M5 8%" in text
    from aicad.thread.kernel.thread_checks import (
        RADIAL,  # threads_mate's floor: crest over bore by RADIAL of the depth
    )

    for name in ("M5", "M6", "M8", "M10"):  # the most [fits] thread a side that keeps that overlap
        most = (1 - RADIAL) * metric(name).depth.value / 2
        assert f"{name} {most:.2f}mm" in text, (name, most)


def test_every_snippet_is_in_the_text_and_the_worked_file_builds(tmp_path):
    text = threads_text()
    for snippet in SNIPPETS:
        assert snippet in text and snippet in WORKED, snippet
    result = _project(tmp_path, WORKED)
    assert result.ok and all(c.passed for c in result.checks), str(result)
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], str(result)


HAND_MADE = '''"""An M10 thumb screw. Threads: hand lofted, one section per turn."""
from aicad import Loft, Part, Sketch, mm


class Screw(Part):
    def build(self):
        self.turn_0 = Loft([Sketch.circle(5*mm), Sketch.circle(5*mm).at(0*mm, 0*mm, 1.5*mm)])
'''


def test_a_hand_made_thread_gets_the_hint(tmp_path):
    result = _project(tmp_path, HAND_MADE)
    [hint] = [d for d in result.diagnostics if d.code == "threads-available"]
    assert hint.level == "info" and hint.source.endswith("p.py:7")
    assert hint.message.endswith("draws a Loft in a file that names M10: aicad has modelled threads (aicad help "
                                 "threads, aicad://reference/threads): thread.metric(\"M10\"), Thread(t, length)"
                                 ".on(face), Holes(hole.tapped(t)), threads_mate(screw.thread, nut.tapped)")


PATH_MADE = '''"""A Tr10x2 lead screw: its thread's tooth drawn by hand."""
from aicad import Extrude, Part, Sketch, mm


class LeadScrew(Part):
    def build(self):
        self.tooth = Extrude(Sketch.path(start=(0*mm, 0*mm)).line_to((2*mm, 0*mm)).line_to((0*mm, 2*mm)).close(), 1*mm)
'''


def test_a_path_drawn_thread_gets_the_hint_naming_sketch_path(tmp_path):
    result = _project(tmp_path, PATH_MADE)
    [hint] = [d for d in result.diagnostics if d.code == "threads-available"]
    assert hint.source.endswith("p.py:7"), hint.source
    assert "draws a Sketch.path in a file that names Tr10x2: " in hint.message
    assert 'thread.trapezoidal("Tr10x2")' in hint.message and "thread.metric" not in hint.message


@pytest.mark.parametrize("code", [
    HAND_MADE.replace("M10", "M3"),  # a screw, not a thread to model
    HAND_MADE.replace("Threads: hand lofted", "Hand lofted"),  # no thread in its prose
    HAND_MADE.replace("from aicad import Loft", "from aicad import thread, Loft"),  # already uses aicad.thread
    HAND_MADE.replace("Threads: hand lofted", "M6 thread-forming screws and a threaded insert; hand lofted"),
])
def test_no_hint_otherwise(tmp_path, code):
    result = _project(tmp_path, code)
    assert not [d for d in result.diagnostics if d.code == "threads-available"]


def test_help_threads_says_where_to_build_the_screw():
    """G2a final fixes P2: threads_mate's pass names the turn to build at; no_interference names it too."""
    text = threads_text()
    assert "Thread(...).on(face, turn=" in text and "the clear window's middle" in text
    assert "no_interference(self.screw, self.nut)" in text and "fails naming that turn" in text


def test_the_pipe_thread_numbers_in_the_text_are_aicads():
    """Fluids, round two: the sealing and hose threads' numbers help threads states."""
    from aicad.thread.kernel.thread_checks import class_clearance
    from aicad.thread import nh, npt, pipe

    text = threads_text()
    r = pipe("R3/4")
    assert f"R34.gauge_length {r.gauge_length.value:g}mm, R34.useful_length {r.useful_length.value:g}mm" in text
    assert f"(taper, tap drill {pipe('Rc3/4').tap_drill.value:g}mm)" in text
    assert f"(parallel, {pipe('Rp3/4').tap_drill.value:g}mm)" in text
    n = npt("3/4")
    assert n.label == "3/4-14 NPT" and f'"{n.label}"' in text
    assert f"NPT34.gauge_length {n.gauge_length.value:.3f}mm (L1" in text
    assert f"NPT34.useful_length {n.useful_length.value:.3f}mm (L2)" in text
    assert f"tap drill 59/64in {n.tap_drill.value:.3f}mm" in text and n.tap_drill.value == pytest.approx(59 / 64 * 25.4)
    h = nh("3/4")
    assert h.label == "3/4-11.5 NH" and f"2A's allowance {class_clearance(h)[2]:.3f}mm" in text
    assert f'"Rc3/4 THRU, tap drill ⌀{pipe("Rc3/4").tap_drill.value:g} THRU"' in text


TAPER_WORKED = '''"""A pipe nipple into a tapped port (the snippets of aicad help threads)."""
from aicad import Assembly, Cylinder, Extrude, Holes, Part, Sketch, Thread, hole, mm, thread, threads_mate

R34 = thread.pipe("R3/4")


class Nipple(Part):
    process = "cnc"

    def build(self):
        self.collar = Cylinder(20*mm, 8*mm)
        self.thread = Thread(R34, 15*mm).on(self.collar.top)


class Port(Part):
    process = "cnc"

    def build(self):
        self.body = Extrude(Sketch.rect(60*mm, 60*mm), 18*mm)
        self.tapped = Holes(hole.tapped(thread.pipe("Rc3/4"))).through(self.body.start)


class Joint(Assembly):
    def build(self):
        self.nipple = Nipple()
        self.socket = Port().at(0*mm, 0*mm, 11*mm)

    def checks(self):
        yield threads_mate(self.nipple.thread, self.socket.tapped)


__main_part__ = Joint
'''


def test_the_taper_snippets_build(tmp_path):
    text = threads_text()
    for snippet in ('thread.pipe("R3/4")', "Thread(R34, 15*mm).on(self.collar.top)",
                    'hole.tapped(thread.pipe("Rc3/4"))'):
        assert snippet in text and snippet in TAPER_WORKED, snippet
    (tmp_path / "project.toml").write_text('[project]\nprocess = "cnc"\n')
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "p.py").write_text(TAPER_WORKED)
    result = build_file("parts/p.py", root=tmp_path)
    assert result.ok and [c.passed for c in result.checks] == [True], str(result)
