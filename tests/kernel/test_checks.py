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
from aicad.core.part import Part
from aicad.core.part_joints import mate
from aicad.core.units import Length, Quantity, SignedLength, deg, mm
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
        "measured": {"value": 3.1, "unit": "mm"},
        "expected": ">= 4mm",
        "code": None,
        "location": None,
    }
    json.dumps(r.to_dict(), allow_nan=False)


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
    assert str(r.expected) == ">= 0.8mm"
    assert r.source.endswith(f"{HERE}:{Plate.checks.__code__.co_firstlineno + 1}")


def test_min_wall_fails_on_thin_plate():
    r = only(run(Plate(t=0.5 * mm)), "min_wall")
    assert r.status == "fail"
    assert r.measured.value == pytest.approx(0.5)
    assert str(r.expected) == ">= 0.8mm"
    assert "0.5mm" in r.message


def test_min_wall_uses_explicit_limit_over_profile():
    r = only(run(StrictPlate(t=2 * mm)), "min_wall")
    assert r.status == "fail" and str(r.expected) == ">= 3mm"
    assert r.measured.value == pytest.approx(2.0)


def test_min_wall_follows_profile():
    assert only(run(Plate(t=2 * mm), Profile(sections={"fdm": {"min_wall": 2.5 * mm}})), "min_wall").status == "fail"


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
    assert str(r.expected) == "<= 45deg"
    assert "90deg" in r.message


def test_max_overhang_passes_on_plate_resting_on_the_bed():
    r = only(run(FlatPlate()), "max_overhang")
    assert r.status == "pass"
    assert r.measured.value == pytest.approx(0.0) and r.measured.dim == "angle"
    assert str(r.expected) == "<= 30deg"


def test_max_overhang_follows_profile():
    assert only(run(TBridge(), Profile(sections={"fdm": {"max_overhang": 90 * deg}})), "max_overhang").status == "pass"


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
    assert r.measured.dim == "volume" and str(r.measured) == "1000mm³"
    assert r.expected == Quantity(0.0, "volume")


def test_no_interference_passes_for_flush_contact_on_placed_solids():
    r = only(run(Stack()), "no_interference(a, b)")
    assert r.status == "pass"
    assert r.measured == Quantity(0.0, "volume")


# --- fits ----------------------------------------------------------------------------


class Enclosure(Part):
    """40 x 30 x 20 box shelled 2mm, open at the top: the cavity is
    36 x 26 x 18 from z=2. Its own 10mm standoff stands on the cavity floor,
    1mm towards the back; the board sits on the standoff's `seat`."""

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 20 * mm)
        self.hollow = Shell(self.body.top, 2 * mm)
        self.standoff = Box(6 * mm, 6 * mm, 10 * mm).on(self.hollow.inner(self.body.bottom), offset=(0 * mm, 1 * mm))
        self.port("seat", self.standoff.top)
        self.port("back_wall", self.hollow.inner(self.body.back))


class Board(Part):
    width: Length = 20 * mm
    depth: Length = 14 * mm

    def build(self):
        self.body = Box(self.width, self.depth, 2 * mm)
        self.port("bottom", self.body.bottom)


class Device(Part):
    """The board rests on the enclosure's own standoff, touching it. Its
    clearance is to the faces it does not touch: 5mm to the back wall (8mm
    to the sides, 7mm to the front, 10mm down to the floor)."""

    width: Length = 20 * mm
    depth: Length = 14 * mm
    margin: SignedLength = 2 * mm

    def build(self):
        self.shell = Enclosure()
        self.pcb = Board(width=self.width, depth=self.depth)
        mate(self.shell.seat, self.pcb.bottom)

    def checks(self):
        yield fits(self.pcb, inside=self.shell, margin=self.margin)


def test_fits_ignores_the_faces_the_board_rests_on():
    r = only(run(Device()), "fits(pcb, shell)")
    assert r.status == "pass" and r.path == "device"
    assert r.measured.value == pytest.approx(5.0) and r.measured.dim == "length"
    assert str(r.expected) == ">= 2mm"
    assert r.message == (
        "device.pcb fits inside device.shell, 5mm clear of device.shell.hollow.inner[device.shell.body.back]"
    )
    # the closest point, on the back wall's inner face
    assert r.location[1] == pytest.approx(13.0)


def test_fits_fails_when_margin_not_met():
    r = only(run(Device(margin=6 * mm)), "fits(pcb, shell)")
    assert r.status == "fail"
    assert r.measured.value == pytest.approx(5.0)
    assert r.message == "device.pcb is 5mm from device.shell.hollow.inner[device.shell.body.back], expected >= 6mm"


def test_a_tight_board_fails_with_the_side_clearance_measured():
    # 23mm deep, 1mm towards the back: 0.5mm from the back wall, 2.5mm from the front
    r = only(run(Device(depth=23 * mm, margin=1 * mm)), "fits(pcb, shell)")
    assert r.status == "fail"
    assert r.measured.value == pytest.approx(0.5)
    assert r.message == "device.pcb is 0.5mm from device.shell.hollow.inner[device.shell.body.back], expected >= 1mm"
    assert r.location[1] == pytest.approx(13.0)


def test_fits_fails_when_board_pokes_through_the_walls():
    r = only(run(Device(width=50 * mm, margin=0 * mm)), "fits(pcb, shell)")
    assert r.status == "fail"
    assert "bounding box of device.shell" in r.message and "interferes with device.shell" in r.message
    assert r.location is not None  # the centroid of the overlap


class Tray(Part):
    """A tray whose own body is the enclosure: `fits(x, inside=self)`."""

    margin: SignedLength = 2 * mm

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 20 * mm)
        self.hollow = Shell(self.body.top, 2 * mm)
        self.standoff = Box(6 * mm, 6 * mm, 10 * mm).on(self.hollow.inner(self.body.bottom), offset=(0 * mm, 1 * mm))
        self.port("seat", self.standoff.top)
        self.pcb = Board()
        mate(self.seat, self.pcb.bottom)

    def checks(self):
        yield fits(self.pcb, inside=self, margin=self.margin)


def test_fits_inside_self_measures_the_checking_parts_own_body():
    r = only(run(Tray()), "fits(pcb, tray)")
    assert r.status == "pass"
    assert r.measured.value == pytest.approx(5.0)
    assert r.message == "tray.pcb fits inside tray, 5mm clear of tray.hollow.inner[tray.body.back]"
    r = only(run(Tray(margin=6 * mm)), "fits(pcb, tray)")
    assert r.status == "fail" and r.message == "tray.pcb is 5mm from tray.hollow.inner[tray.body.back], expected >= 6mm"


def test_clearance_is_none_when_every_face_is_a_mate_face():
    """The margin then holds vacuously (measured: None)."""
    from aicad.kernel.faces import faces_of

    block = evaluate(Block())
    faces = faces_of(block.body.shape)
    assert measure._clearance(block.body.shape, [(f, "block") for f in faces], faces) is None


# --- fits: only mated contact is excluded (controller refinement of item 1) ------------


def test_a_board_pressed_against_a_side_wall_fails_with_zero_clearance():
    # 36mm wide in a 36mm cavity: it touches both side walls, but is mated only to the standoff
    r = only(run(Device(width=36 * mm, margin=1 * mm)), "fits(pcb, shell)")
    assert r.status == "fail"
    assert r.measured.value == pytest.approx(0.0)
    assert r.message in (
        "device.pcb is 0mm from device.shell.hollow.inner[device.shell.body.left], expected >= 1mm",
        "device.pcb is 0mm from device.shell.hollow.inner[device.shell.body.right], expected >= 1mm",
    )
    assert abs(r.location[0]) == pytest.approx(18.0)


class WallMount(Part):
    """The board stands on the enclosure's back wall, mated to it: only that
    wall is excluded; the nearest other face is the floor, 1mm below."""

    def build(self):
        self.shell = Enclosure()
        self.pcb = Board()
        mate(self.shell.back_wall, self.pcb.bottom)

    def checks(self):
        yield fits(self.pcb, inside=self.shell, margin=1 * mm)


def test_a_board_mated_to_a_wall_excludes_only_that_wall():
    r = only(run(WallMount()), "fits(pcb, shell)")
    assert r.status == "pass"
    # The inner back wall's nominal frame is the outer back wall's, moved 2mm in: centred at z=10,
    # the outer wall's mid-height, not the cavity's (z=11). So 1mm down to the floor, 3mm up to the
    # rim; never the back wall it is mated to.
    assert r.measured.value == pytest.approx(1.0)
    assert r.message == (
        "wall_mount.pcb fits inside wall_mount.shell, 1mm clear of wall_mount.shell.hollow.inner[wall_mount.shell.body.bottom]"
    )


class Loose(Part):
    """Board and enclosure not joined by any mate: nothing is excluded, so
    the board resting where it happens to touch counts as 0mm."""

    def build(self):
        self.shell = Enclosure()
        self.pcb = Board(width=36 * mm)

    def checks(self):
        yield fits(self.pcb, inside=self.shell, margin=1 * mm)


def test_without_a_mate_nothing_is_excluded():
    r = only(run(Loose()), "fits(pcb, shell)")
    assert r.status == "fail" and r.measured is not None and r.measured.value == pytest.approx(0.0)


# --- fits: coplanar supports (re-review: several standoffs) ---------------------------


class Posts(Part):
    """An 80 x 60 x 30 case shelled 2mm, with a 20 x 20 x 6 standoff (the
    one the board is mated to) and, when `four`, three 6mm posts of the
    same height under the board's corners. `so_u` moves the main standoff."""

    four = False  # a class attribute, not a param: FourPosts sets it
    so_w: Length = 20 * mm
    so_u: Length = 0 * mm

    def build(self):
        self.base = Box(80 * mm, 60 * mm, 30 * mm)
        self.cavity = Shell(self.base.top, 2 * mm)
        floor = self.cavity.inner(self.base.bottom)
        self.so = Box(self.so_w, 20 * mm, 6 * mm).on(floor, offset=(self.so_u, 0 * mm))
        if self.four:
            self.so2 = Box(6 * mm, 6 * mm, 6 * mm).on(floor, offset=(-28 * mm, -10 * mm))
            self.so3 = Box(6 * mm, 6 * mm, 6 * mm).on(floor, offset=(28 * mm, -10 * mm))
            self.so4 = Box(6 * mm, 6 * mm, 6 * mm).on(floor, offset=(28 * mm, 10 * mm))
        self.port("seat", self.so.top)


class Wide(Part):
    w: Length = 40 * mm

    def build(self):
        self.pcb = Box(self.w, 30 * mm, 1.6 * mm)
        self.port("bottom", self.pcb.bottom)


class FourPosts(Posts):
    four = True


def posts(w=40 * mm, case_type=Posts, **case):
    class Asm(Part):
        def build(self):
            self.case = case_type(**case)
            self.board = Wide(w=w)
            mate(self.case.seat, self.board.bottom)

        def checks(self):
            yield fits(self.board, inside=self.case, margin=1 * mm)

    return only(run(Asm()), "fits(board, case)")


def test_a_board_on_four_standoffs_mated_to_one_passes():
    # 68mm board in a 76mm cavity: 4mm to the side walls; the other three posts are coplanar supports
    r = posts(w=68 * mm, case_type=FourPosts)
    assert r.status == "pass", r.message
    assert r.measured.value == pytest.approx(4.0)


def test_a_board_flush_with_a_standoff_against_the_wall_still_touches_the_wall():
    # the standoff is flush with the right wall; the board, flush with the standoff, touches the wall
    # above the mate plane too
    r = posts(w=20 * mm, so_u=28 * mm)
    assert r.status == "fail"
    assert r.measured.value == pytest.approx(0.0)
    assert r.message == "asm.board is 0mm from asm.case.cavity.inner[asm.case.base.right], expected >= 1mm"


def test_a_board_one_mm_short_of_the_wall_measures_one_mm():
    r = posts(w=18 * mm, so_u=28 * mm)
    assert r.status == "pass" and r.measured.value == pytest.approx(1.0)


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
    assert r.to_dict()["measured"] == {"value": 3.1, "unit": "mm"}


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
    assert r.status == "fail" and r.name == "no_interference(a, inner.b)"  # A1: a grandchild named by its path
    assert "nosy.inner.b" in r.message and "inner, which does not export it" in r.message  # A1: names the export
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

    monkeypatch.setattr(measure.static, "_overlap", boom)  # L1: no_interference reads its overlap (and where) through _overlap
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


# --- printed as modelled (final review item 6) ---------------------------------------


class RibbedLid(Part):
    def build(self):
        self.plate = Box(40 * mm, 20 * mm, 3 * mm)
        self.rib = Box(40 * mm, 4 * mm, 4 * mm).on(self.plate.top)
        self.port("outer", self.rib.top)


class FlippedLid(Part):
    """The lid mated upside down onto a base: its plate's top faces down in
    the assembly, but the lid is printed as modelled."""

    def build(self):
        self.base = Block()
        self.lid = RibbedLid()
        mate(self.base.top, self.lid.outer)

    def checks(self):
        yield max_overhang()
        yield min_wall()


def test_print_checks_run_on_each_part_as_modelled():
    results = run(FlippedLid())
    r = only(results, "max_overhang")
    assert r.status == "pass" and r.measured.value == pytest.approx(0.0)
    assert only(results, "min_wall").status == "pass"


# --- code and location (final review item 7) ------------------------------------------


def test_check_result_to_dict_has_code_and_location():
    r = CheckResult("c", "p", "fail", "m", code="model-error", location=(1.0, 2.0, 3.0))
    assert r.to_dict()["code"] == "model-error"
    assert r.to_dict()["location"] == [1.0, 2.0, 3.0]
    assert CheckResult("c", "p", "pass", "m").to_dict()["code"] is None
    assert CheckResult("c", "p", "pass", "m").to_dict()["location"] is None


def test_min_wall_location_is_the_wall_midpoint():
    r = only(run(Plate(t=0.5 * mm)), "min_wall")
    assert r.location == pytest.approx((0.0, 0.0, 0.25))
    assert r.code is None


def test_max_overhang_location_is_on_the_overhanging_face():
    r = only(run(TBridge()), "max_overhang")
    assert r.location[2] == pytest.approx(10.0)


def test_no_interference_location_is_the_overlap_centroid_or_the_closest_point():
    assert only(run(Clash()), "no_interference(a, b)").location == pytest.approx((0.0, 0.0, 5.0))
    assert only(run(Stack()), "no_interference(a, b)").location[2] == pytest.approx(10.0)


def test_a_check_failed_by_an_aicad_error_carries_its_code():
    (r,) = [r for r in run(Nosy()) if r.path == "nosy"]
    assert r.code == "encapsulation"
    assert only(run(Broken()), "checks").code == "bad-check"
    assert only(run(Junk()), "checks").code == "not-a-check"
    assert only(run(Shelf()), "screw reach").code is None  # failed, but not by an error


# --- the path once (final review item 10) ---------------------------------------------


def test_an_error_on_the_checking_part_itself_is_not_prefixed_with_its_path():
    class Own(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

        def checks(self):
            raise AicadError("the lid is off", path="own")

    assert only(run(Own()), "checks").message == "the lid is off"
    (r,) = [r for r in run(Nosy()) if r.path == "nosy"]
    assert r.message.startswith('nosy.inner.b is inside inner, which does not export it: add self.port("b", '
                                'self.b) in Stack.build()')  # A1: names the export


@pytest.mark.parametrize(
    "path, message, want",
    [
        ("holder.a", "holder.a has no body", "holder.a has no body"),
        ("holder.a", "holder.ab has no body", "holder.a: holder.ab has no body"),
        ("holder.a", "xholder.a has no body", "holder.a: xholder.a has no body"),
        ("holder.a", "holder.a.b has no body", "holder.a: holder.a.b has no body"),
        ("holder.a", "see holder.a.", "see holder.a."),
        ("holder", "the lid is off", "the lid is off"),
        ("other", "the lid is off", "other: the lid is off"),
        (None, "the lid is off", "the lid is off"),
    ],
)
def test_own_message_matches_whole_path_components(path, message, want):
    assert measure._own_message(AicadError(message, path=path), "holder") == want


# --- part patterns and assemblies (M2a Task 8) ---------------------------------------------


class Post8(Part):
    def build(self):
        self.stock = Box(10 * mm, 10 * mm, 50 * mm)


class Panel8(Part):
    def build(self):
        self.board = Box(100 * mm, 4 * mm, 40 * mm)


class PostRack(Part):
    """Four posts along x at 0, 30, 60, 90; `back` at y=20 clears them all
    unless `hit` moves it onto post 2 (x=60)."""

    hit = False

    def build(self):
        self.posts = Post8().at_each([(x * mm, 0 * mm) for x in (0, 30, 60, 90)])
        self.back = Panel8().at(45 * mm, 0 * mm if self.hit else 20 * mm)

    def checks(self):
        yield no_interference(self.back, self.posts)


class HitPostRack(PostRack):
    hit = True


def test_no_interference_with_a_pattern_checks_every_instance():
    r = only(run(PostRack()), "no_interference(back, posts)")
    assert r.status == "pass", r.message
    assert r.message == "post_rack.back and post_rack.posts do not overlap"
    r = only(run(HitPostRack()), "no_interference(back, posts)")
    assert r.status == "fail"
    # the panel (x -5..95, y -2..2, z 0..40) overlaps each post (10 x 10 x 50) by 10 x 4 x 40
    assert "hit_post_rack.posts[0]" in r.message and "hit_post_rack.posts[3]" in r.message
    assert r.measured.dim == "volume" and r.measured.value == pytest.approx(4 * 10 * 4 * 40.0)


class PegTray(Part):
    def build(self):
        self.box = Enclosure()
        self.pegs = Peg8().at_each([(-12 * mm, 0 * mm, 4 * mm), (12 * mm, 0 * mm, 4 * mm)])

    def checks(self):
        yield fits(self.pegs, inside=self.box, margin=1 * mm)


class Peg8(Part):
    def build(self):
        self.shank = Box(4 * mm, 4 * mm, 4 * mm)


class WidePegTray(PegTray):
    def build(self):
        self.box = Enclosure()
        self.pegs = Peg8().at_each([(-12 * mm, 0 * mm, 4 * mm), (17 * mm, 0 * mm, 4 * mm)])


def test_fits_with_a_pattern_checks_each_instance():
    r = only(run(PegTray()), "fits(pegs, box)")
    assert r.status == "pass", r.message
    r = only(run(WidePegTray()), "fits(pegs, box)")
    assert r.status == "fail"
    assert "wide_peg_tray.pegs[1]" in r.message and "wide_peg_tray.pegs[0]" not in r.message


def test_an_assembly_is_checked_by_all_its_bodies():
    from aicad import Assembly

    class Pair(Assembly):
        def build(self):
            self.a = Block()
            self.b = Block().at(20 * mm, 0 * mm)

    class Outer(Assembly):
        def build(self):
            self.pair = Pair()
            self.bar = Long().at(20 * mm, 0 * mm, 20 * mm)
            self.hit = Long().at(20 * mm, 0 * mm)

        def checks(self):
            yield no_interference(self.pair, self.bar, name="clear")
            yield no_interference(self.pair, self.hit, name="hits b")

    results = run(Outer())
    assert only(results, "clear").status == "pass"
    hit = only(results, "hits b")
    assert hit.status == "fail" and hit.measured.value == pytest.approx(1000.0)


def test_a_pattern_helper_rejects_other_values():
    with pytest.raises(AicadError) as info:
        fits([Plate()], Plate())
    assert info.value.code == "not-a-child"
