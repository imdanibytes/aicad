"""`slicing.prints_ok` read from a design: PrusaSlicer is stood in for by files written by hand (`by_hand`), right and then wrong in one
known way each. The real one: `test_prusaslicer`."""
import numpy as np
import pytest
import shapely

from aicad import Box, Part, build, mm
from aicad.analysis.program import Program, ProgramRun
from aicad.core.graph import ModelError
from aicad.core.units import hour, minute
from aicad.kernel.export import export
from aicad.kits import slicing
from aicad.kits.slicing import printer_profiles, slicer_ask
from aicad.kits.slicing.printer_profiles import Profiles
from aicad.kits.slicing.prints_ok import HOW
from aicad.profile import Profile
from tests.slicing.by_hand import gcode, stack

LEG, TOP = shapely.box(-5, -5, 5, 5), shapely.box(-20, -5, 20, 5)
PRINTER = """
[printer:Hand]
bed_shape = 0x0,200x0,200x200,0x200
max_print_height = 100
nozzle_diameter = 0.4
[print:usual]
perimeters = 2
[filament:any]
filament_type = PLA
"""
NAMED = Profile(sections={"slicing": {"printer": "Hand", "print_profile": "usual", "filament": "any"}})


class Tee(Part):
    """A leg 10mm high under a top 40mm long and 2mm thick."""

    process, material = "fdm", "pla"
    asked: dict = {}

    def build(self):
        self.leg = Box(10 * mm, 10 * mm, 10 * mm)
        self.top = Box(40 * mm, 10 * mm, 2 * mm).on(self.leg.top)

    def checks(self):
        yield slicing.prints_ok(self, **{k: v(self) if callable(v) else v for k, v in self.asked.items()})


def tee(z):
    return LEG if z < 10 else TOP


def upside_down(z):
    return TOP if z < 2 else LEG


@pytest.fixture
def slicer(monkeypatch, tmp_path):
    """The slicer stood in for: it lays what the part is, on supports where they are asked for; `slicer.lays`, another way."""
    class Hand:
        asks: list = []
        shift = 0.0

        @staticmethod
        def lays(z, turned, held):
            section = (upside_down if turned else tee)(z)
            prop = TOP.difference(LEG.buffer(1))
            return {"Solid infill": section} | ({"Support material": prop} if held and not turned and z < 9.8 else {})

        def run(self, run, ask, config, suffix):
            low = ask.mesh.reshape(-1, 3)[:, 2] < 1e-6
            turned = np.ptp(ask.mesh.reshape(-1, 3)[low][:, 0]) > 20
            self.asks.append(config)
            held = config.keys["support_material"] and not config.keys["dont_support_bridges"]
            x, y = config.middle
            layers = stack(lambda z: {k: shapely.affinity.translate(r, x + self.shift, y) for k, r in self.lays(z, turned, held).items()},
                           float(ask.size[2]))
            return gcode(layers).encode()
    hand = Hand()
    hand.asks = []
    (tmp_path / "Hand.ini").write_text(PRINTER)
    made = Profiles(tmp_path)
    monkeypatch.setattr(printer_profiles, "profiles_of", lambda program: made)
    monkeypatch.setattr(Program, "found", lambda self, command=None: "by hand")
    monkeypatch.setattr(Program, "version", property(lambda self: "2.7.2"))
    monkeypatch.setattr(slicer_ask, "_run", hand.run)
    return hand


def prints(profile=NAMED, part=Tee, **asked):
    [check] = build(type("Tee", (part,), {"asked": asked})(), profile=profile, level="heavy", only=["slicing.prints_ok(tee)"]).checks
    return check


def test_a_part_that_prints_passes_with_what_it_takes(slicer):
    check = prints()
    assert check.passed, check.message
    assert "1h 2min" in check.message and "of it supports" in check.message and "never printed" in check.message
    assert "tee.top.bottom" in check.message and check.measured.value == 3723
    assert [c.keys["dont_support_bridges"] for c in slicer.asks] == [1, 0]  # asked again, as 15mm is no bridge


def test_the_way_up_that_keeps_a_face_clean_is_named(slicer):
    check = prints(clean=lambda self: [self.top.bottom])
    assert check.code == "print-supports" and "supports touch tee.top.bottom over 276mm²" in check.message
    assert "None of this is so with print_direction = (0, 0, -1)" in check.message
    assert check.location[2] == pytest.approx(10, abs=0.01)
    turned = type("Turned", (Tee,), {"print_direction": (0, 0, -1)})
    assert prints(part=turned, clean=lambda self: [self.top.bottom]).passed


def test_with_no_supports_the_arms_hang_in_the_air(slicer):
    check = prints(supports="none")
    assert check.code == "print-in-air" and "15" in check.message and "(at most 5mm" in check.message


def test_the_least_supports_are_the_first_that_hold(slicer, monkeypatch):
    """The two thinnest trees leave the arms in the air here; what holds them is what is told."""
    asked = []

    def run(run, ask, config, suffix):
        asked.append(config.keys.get("support_tree_top_rate"))
        return slicer.run(run, ask, config if asked[-1] == "15%" else config.but(support_material=0), suffix)
    monkeypatch.setattr(slicer_ask, "_run", run)
    check = prints(supports="least")
    assert check.passed and list(dict.fromkeys(asked)) == ["5%", "10%", "15%", None], check.message
    assert next(i.value for i in check.inputs if i.name == "held by") == "trees, their tips over 15%"
    assert set(HOW) == set(slicer_ask.SUPPORTS)


def test_a_part_left_out_is_a_failure_whatever_the_slicer_says(slicer):
    whole = slicer.lays
    slicer.lays = lambda z, turned, held: {k: r.difference(shapely.box(4, -9, 9, 9)) if z < 5 and k[1] == "o" else r
                                           for k, r in whole(z, turned, held).items()}
    check = prints()
    assert check.code == "print-misses", check.message


def test_a_part_off_the_bed_is_a_failure_whatever_the_slicer_says(slicer):
    slicer.shift = 90.0
    check = prints()
    assert not check.passed  # it lies beside where it was asked for: missing here, laid there, and past the bed
    slicer.shift = 0.0
    small = Profile(sections={"fdm": {"build_volume": [30 * mm, 30 * mm, 30 * mm]}})
    check = prints(profile=small)
    assert check.code == "print-off-bed" and "runs 2.68mm past" in check.message  # at 45 degrees; 5 as it was


def test_a_part_that_fits_no_way_up_is_never_sliced(slicer):
    check = prints(profile=Profile(sections={"fdm": {"build_volume": [9 * mm, 30 * mm, 11 * mm]}}))
    assert check.code == "print-off-bed" and "runs 5mm past" in check.message
    assert check.measured is None and not slicer.asks


def test_a_slicer_that_writes_no_file_is_a_failed_check_in_its_words(monkeypatch):
    monkeypatch.setattr(Program, "found", lambda self, command=None: "by hand")
    monkeypatch.setattr(Program, "version", property(lambda self: "2.9.4"))
    monkeypatch.setattr(ProgramRun, "do", lambda self, command, *args: "Nothing to print.\n")
    check = prints(profile=Profile())
    assert check.code == "program-failed" and "wrote no file: Nothing to print." in check.message


def test_a_print_over_its_time_is_a_failure(slicer):
    assert prints(within=2 * hour).passed
    check = prints(within=30 * minute)
    assert check.code == "print-slow" and "over 30min" in check.message and "print_direction" not in check.message


def test_a_process_with_no_need_of_supports_is_told_so(slicer):
    check = prints(part=type("Sintered", (Tee,), {"process": "sls", "material": "nylon"}))
    assert check.code == "bad-check-args" and "loose powder holds" in check.message


def test_the_file_is_written_only_where_it_passes_and_for_a_printer(slicer, tmp_path):
    out = export(build(Tee(), profile=NAMED, level="heavy"), "sliced", out_dir=tmp_path)
    assert [f["path"].rsplit("/", 1)[1] for f in out["files"]] == ["tee.gcode", "PRINTS.md"]
    assert "never printed" in (tmp_path / "sliced/PRINTS.md").read_text()
    plain = export(build(Tee(), level="heavy"), "sliced", out_dir=tmp_path / "plain")
    assert "no printer is named" in plain["error"]["message"]
    hanging = type("Tee", (Tee,), {"asked": {"supports": "none"}})
    bad = export(build(hanging(), profile=NAMED, level="heavy"), "sliced", out_dir=tmp_path / "bad")
    assert "over nothing" in bad["error"]["message"]
    assert not (tmp_path / "bad").exists() and not (tmp_path / "plain").exists()


def test_without_the_program_the_check_fails_and_says_how_to_get_it(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda name: None)
    check = prints()
    assert check.code == "program-missing" and "apt install prusa-slicer" in check.message


@pytest.mark.parametrize("asked, words", [({"supports": "lots"}, "one of 'auto', 'tree', 'least', 'none'"), ({"clean": 3}, "faces no support"),
                                          ({"within": 0 * hour}, "a time over 0")])
def test_what_it_is_told_is_checked(asked, words):
    with pytest.raises(ModelError, match=words):
        slicing.prints_ok(Tee(), **asked)
