"""Part tests (spec §4.2, "Part tests" column): `Part.checks()` yields
declarations from `aicad.checks`; `aicad.kernel.measure.run_checks` measures
them on the evaluated, placed tree and returns `CheckResult`s (§4.3)."""
import ast
import inspect
import json
from pathlib import Path

import pytest

from aicad.checks import CheckResult, check, fits, max_overhang, min_wall, no_interference
from aicad.core.features import Box, Shell
from aicad.core.graph import EncapsulationError
from aicad.core.part import Part, mate
from aicad.core.units import Length, deg, mm
from aicad.errors import AicadError
from aicad.kernel import measure
from aicad.kernel.evaluate import evaluate
from aicad.kernel.measure import run_checks
from aicad.profile import Profile

HERE = Path(__file__).name


def run(part, profile=None):
    return run_checks(evaluate(part), profile or Profile())


def only(results, name):
    matching = [r for r in results if r.name == name]
    assert len(matching) == 1, results
    return matching[0]


# --- declarations and results are plain data ----------------------------------------


def test_checks_module_is_pure_python():
    src = Path(__file__).parents[2] / "src" / "aicad" / "checks.py"
    imported = set()
    for node in ast.walk(ast.parse(src.read_text())):
        if isinstance(node, ast.Import):
            imported |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    assert not any(m == "OCP" or m.startswith(("OCP.", "aicad.kernel")) for m in imported), imported


def test_declarations_record_their_source():
    line = inspect.currentframe().f_lineno + 1
    decls = [min_wall(), max_overhang(), check("x", True)]
    assert all(d.source == f"{__file__}:{line}" for d in decls)


def test_declarations_validate_units():
    with pytest.raises(AicadError):
        min_wall(2)
    with pytest.raises(AicadError):
        max_overhang(45 * mm)
    with pytest.raises(AicadError):
        fits(Plate(), Plate(), margin=1)


def test_part_helpers_need_parts():
    with pytest.raises(AicadError, match="Part"):
        no_interference("lid", Plate())


def test_check_result_to_dict():
    r = CheckResult("screw reach", "shelf", "fail", "measured 3.1mm, expected >= 4mm",
                    measured=3.1 * mm, expected=">= 4mm", source="parts/shelf.py:9")
    assert r.to_dict() == {
        "status": "fail",
        "name": "screw reach",
        "path": "shelf",
        "source": "parts/shelf.py:9",
        "message": "measured 3.1mm, expected >= 4mm",
        "measured": "3.1mm",
        "expected": ">= 4mm",
    }
    json.dumps(r.to_dict())


def test_check_result_rejects_unknown_status():
    with pytest.raises(AicadError):
        CheckResult("x", "p", "maybe", "?")


def test_default_checks_are_empty():
    class Bare(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    assert list(Bare().checks()) == []
    assert run(Bare()) == []


# --- min_wall ------------------------------------------------------------------------


class Plate(Part):
    t: Length = 2 * mm

    def build(self):
        self.body = Box(20 * mm, 20 * mm, self.t)

    def checks(self):
        yield min_wall()


class StrictPlate(Plate):
    def checks(self):
        yield min_wall(3 * mm)


def test_min_wall_passes_with_thinnest_wall_measured():
    r = only(run(Plate(t=2 * mm)), "min_wall")
    assert r.status == "pass" and r.path == "plate"
    assert r.measured.value == pytest.approx(2.0) and r.measured.dim == "length"
    assert r.expected == ">= 0.8mm"
    assert r.source.endswith(f"{HERE}:{Plate.checks.__code__.co_firstlineno + 1}")


def test_min_wall_fails_on_thin_plate():
    r = only(run(Plate(t=0.5 * mm)), "min_wall")
    assert r.status == "fail"
    assert r.measured.value == pytest.approx(0.5)
    assert r.expected == ">= 0.8mm"
    assert "0.5mm" in r.message


def test_min_wall_uses_explicit_limit_over_profile():
    r = only(run(StrictPlate(t=2 * mm)), "min_wall")
    assert r.status == "fail" and r.expected == ">= 3mm"
    assert r.measured.value == pytest.approx(2.0)


def test_min_wall_follows_profile():
    assert only(run(Plate(t=2 * mm), Profile(min_wall=2.5 * mm)), "min_wall").status == "fail"


# --- max_overhang ---------------------------------------------------------------------


class TBridge(Part):
    """A 30mm deck on a 10mm post: the deck underside overhangs at 90deg."""

    def build(self):
        self.post = Box(10 * mm, 10 * mm, 10 * mm)
        self.deck = Box(30 * mm, 10 * mm, 4 * mm).on(self.post.top)

    def checks(self):
        yield max_overhang()


class FlatPlate(Plate):
    def checks(self):
        yield max_overhang(30 * deg)


def test_max_overhang_fails_on_bridge():
    r = only(run(TBridge()), "max_overhang")
    assert r.status == "fail" and r.path == "t_bridge"
    assert r.measured.value == pytest.approx(90.0) and r.measured.dim == "angle"
    assert r.expected == "<= 45deg"
    assert "90deg" in r.message


def test_max_overhang_passes_on_plate_resting_on_the_bed():
    r = only(run(FlatPlate()), "max_overhang")
    assert r.status == "pass"
    assert r.measured.value == pytest.approx(0.0) and r.measured.dim == "angle"
    assert r.expected == "<= 30deg"


def test_max_overhang_follows_profile():
    assert only(run(TBridge(), Profile(max_overhang=90 * deg)), "max_overhang").status == "pass"


# --- no_interference -----------------------------------------------------------------


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.port("top", self.body.top)
        self.port("bottom", self.body.bottom)


class Long(Part):
    def build(self):
        self.body = Box(20 * mm, 10 * mm, 10 * mm)
        self.port("bottom", self.body.bottom)


class Clash(Part):
    """Two unmated children, both centred on the origin: they overlap in a
    10 x 10 x 10 block."""

    def build(self):
        self.a = Block()
        self.b = Long()

    def checks(self):
        yield no_interference(self.a, self.b)


class Stack(Part):
    """`b` sits flush on `a`'s top: touching, not overlapping."""

    def build(self):
        self.a = Block()
        self.b = Long()
        mate(self.a.top, self.b.bottom)

    def checks(self):
        yield no_interference(self.a, self.b)


def test_no_interference_fails_with_overlap_volume():
    r = only(run(Clash()), "no_interference(a, b)")
    assert r.status == "fail" and r.path == "clash"
    assert r.measured == "1000mm³"
    assert r.expected == "0mm³"


def test_no_interference_passes_for_flush_contact_on_placed_solids():
    r = only(run(Stack()), "no_interference(a, b)")
    assert r.status == "pass"
    assert r.measured == "0mm³"


# --- fits ----------------------------------------------------------------------------


class Enclosure(Part):
    """40 x 30 x 20 box shelled 2mm, open at the top: the cavity is
    36 x 26 x 18 from z=2."""

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 20 * mm)
        self.hollow = Shell(self.body.top, 2 * mm)
        self.port("floor", self.hollow.inner(self.body.bottom))


class Board(Part):
    width: Length = 20 * mm

    def build(self):
        self.body = Box(self.width, 10 * mm, 2 * mm)
        self.port("bottom", self.body.bottom)


class Standoff(Part):
    def build(self):
        self.body = Box(4 * mm, 4 * mm, 3 * mm)
        self.port("top", self.body.top)
        self.port("bottom", self.body.bottom)


class Device(Part):
    """The board rests on a 3mm standoff on the enclosure floor, so its
    nearest approach to the enclosure is 3mm (the side walls are 8mm away)."""

    width: Length = 20 * mm
    margin: Length = 2 * mm

    def build(self):
        self.shell = Enclosure()
        self.standoff = Standoff()
        self.pcb = Board(width=self.width)
        mate(self.shell.floor, self.standoff.bottom)
        mate(self.standoff.top, self.pcb.bottom)

    def checks(self):
        yield fits(self.pcb, inside=self.shell, margin=self.margin)


def test_fits_passes_with_minimum_distance_measured():
    r = only(run(Device()), "fits(pcb, shell)")
    assert r.status == "pass" and r.path == "device"
    assert r.measured.value == pytest.approx(3.0) and r.measured.dim == "length"
    assert r.expected == ">= 2mm"


def test_fits_fails_when_margin_not_met():
    r = only(run(Device(margin=4 * mm)), "fits(pcb, shell)")
    assert r.status == "fail"
    assert r.measured.value == pytest.approx(3.0)
    assert r.message == "device.pcb is 3mm from device.shell, expected >= 4mm"


def test_fits_fails_when_board_pokes_through_the_walls():
    r = only(run(Device(width=50 * mm, margin=0 * mm)), "fits(pcb, shell)")
    assert r.status == "fail"
    assert "bounding box of device.shell" in r.message and "interferes with device.shell" in r.message


# --- check ---------------------------------------------------------------------------


class Shelf(Part):
    reach: Length = 3.1 * mm

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 4 * mm)

    def checks(self):
        yield check("screw reach", self.reach >= 4 * mm, measured=self.reach, expected=">= 4mm")


def test_check_passes():
    r = only(run(Shelf(reach=5 * mm)), "screw reach")
    assert r.status == "pass" and r.path == "shelf"
    assert r.measured == 5 * mm and r.expected == ">= 4mm"


def test_check_fails_with_measured_and_expected():
    r = only(run(Shelf()), "screw reach")
    assert r.status == "fail"
    assert r.measured == 3.1 * mm
    assert r.message == "measured 3.1mm, expected >= 4mm"
    assert r.to_dict()["measured"] == "3.1mm"


# --- recursion, encapsulation, errors ------------------------------------------------


class Rack(Part):
    def build(self):
        self.body = Box(30 * mm, 30 * mm, 5 * mm)
        self.shelf = Shelf()
        self.plate = Plate(t=0.5 * mm)

    def checks(self):
        yield check("rack ok", True)


def test_checks_run_recursively_with_child_paths():
    results = run(Rack())
    assert [(r.path, r.name, r.status) for r in results] == [
        ("rack", "rack ok", "pass"),
        ("rack.shelf", "screw reach", "fail"),
        ("rack.plate", "min_wall", "fail"),
    ]


class Nosy(Part):
    def build(self):
        self.a = Block()
        self.inner = Stack()

    def checks(self):
        yield no_interference(self.a, self.inner.b)  # a grandchild

    checks_source = None  # set below


def test_non_child_part_is_a_failed_check_naming_it():
    (r,) = [r for r in run(Nosy()) if r.path == "nosy"]
    assert r.status == "fail" and r.name == "no_interference(a, b)"
    assert "nosy.inner.b" in r.message and "not a direct child" in r.message
    assert r.source == Nosy.checks_source


Nosy.checks_source = f"{__file__}:{Nosy.checks.__code__.co_firstlineno + 1}"


class Stranger(Part):
    def build(self):
        self.a = Block()

    def checks(self):
        yield fits(self.a, inside=Plate())  # not in the tree at all


def test_unattached_part_is_a_failed_check():
    r = only(run(Stranger()), "fits(a, plate)")
    assert r.status == "fail" and "plate" in r.message


class Mixed(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.good = Shelf(reach=5 * mm)

    def checks(self):
        yield check("before", True)
        raise KeyError("lid")


def test_non_aicad_error_in_checks_propagates_without_on_error():
    with pytest.raises(KeyError):
        run(Mixed())


def test_on_error_turns_any_checks_error_into_a_failed_result():
    seen = []

    def on_error(err):
        seen.append(err)
        return f"{type(err).__name__}!", "user.py:1"

    results = run_checks(evaluate(Mixed()), Profile(), on_error=on_error)
    assert [(r.path, r.name, r.status) for r in results] == [
        ("mixed", "before", "pass"),
        ("mixed", "checks", "fail"),
        ("mixed.good", "screw reach", "pass"),
    ]
    assert (results[1].message, results[1].source) == ("KeyError!", "user.py:1")
    assert [type(e) for e in seen] == [KeyError]


def test_on_error_returning_none_propagates():
    with pytest.raises(KeyError):
        run_checks(evaluate(Mixed()), Profile(), on_error=lambda err: None)
    with pytest.raises(EncapsulationError):
        run_checks(evaluate(Nosy()), Profile(), on_error=lambda err: None)


class Broken(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.good = Shelf(reach=5 * mm)

    def checks(self):
        yield check("before", True)
        raise AicadError("the lid path is unknown", code="bad-check")


def test_raising_checks_gives_an_error_result_and_others_still_run():
    results = run(Broken())
    assert [(r.path, r.name, r.status) for r in results] == [
        ("broken", "before", "pass"),
        ("broken", "checks", "fail"),
        ("broken.good", "screw reach", "pass"),
    ]
    err = results[1]
    assert err.message == "the lid path is unknown"


def test_kernel_failure_becomes_a_failed_result_naming_the_check(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("Standard_Failure: BOPAlgo")  # stands in for a raw OCCT exception

    monkeypatch.setattr(measure, "_common_volume", boom)
    r = only(run(Clash()), "no_interference(a, b)")
    assert r.status == "fail"
    assert "no_interference(a, b)" in r.message and "kernel" in r.message


class Named(Part):
    def build(self):
        self.a = Block()
        self.b = Long()
        mate(self.a.top, self.b.bottom)

    def checks(self):
        yield no_interference(self.a, self.b, name="lid clears body")


def test_helpers_take_an_explicit_name():
    assert only(run(Named()), "lid clears body").status == "pass"


class Single(Plate):
    def checks(self):
        return min_wall()  # one declaration, returned instead of yielded


class Junk(Plate):
    def checks(self):
        return 42


def test_checks_may_return_one_declaration():
    assert only(run(Single()), "min_wall").status == "pass"


def test_checks_returning_junk_is_an_error_result():
    r = only(run(Junk()), "checks")
    assert r.status == "fail" and "42" in r.message


# --- messages and subtrees -----------------------------------------------------------


def test_check_failure_message_names_the_path_once():
    class Empty(Part):
        def build(self):
            pass

    class Holder(Part):
        def build(self):
            self.a, self.b = Empty(), Board()

        def checks(self):
            yield fits(self.b, inside=self.a)

    r = only(run(Holder()), "fits(b, a)")
    assert r.status == "fail"
    assert r.message == "fits(b, a): holder.a has no body to measure"


class Sheet(Part):
    """A 0.3mm sheet with no checks of its own."""

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 0.3 * mm)


class Bridge(TBridge):
    def checks(self):
        return ()


class Stand(Part):
    """A sturdy 5mm plate whose own body passes both checks; the child does not."""

    child: object = None

    def build(self):
        self.body = Box(30 * mm, 30 * mm, 5 * mm)
        self.part = type(self).child()

    def checks(self):
        yield min_wall()
        yield max_overhang()


def test_min_wall_measures_the_thinnest_body_in_the_subtree():
    class SheetStand(Stand):
        child = Sheet

    r = only(run(SheetStand()), "min_wall")
    assert r.status == "fail" and r.path == "sheet_stand"
    assert r.measured.value == pytest.approx(0.3) and r.measured.dim == "length"
    assert r.message == "thinnest wall is 0.3mm (in sheet_stand.part), expected >= 0.8mm"
    assert only(run(SheetStand()), "max_overhang").status == "pass"


def test_max_overhang_measures_the_steepest_face_in_the_subtree():
    class BridgeStand(Stand):
        child = Bridge

    results = run(BridgeStand())
    r = only(results, "max_overhang")
    assert r.status == "fail" and r.path == "bridge_stand"
    assert r.measured.value == pytest.approx(90.0) and r.measured.dim == "angle"
    assert r.message == (
        "a face in bridge_stand.part overhangs 90deg from vertical, expected <= 45deg "
        "(heuristic: ignores bridges/supports)"
    )
    assert only(results, "min_wall").status == "pass"
