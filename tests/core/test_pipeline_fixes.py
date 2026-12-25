"""W10, the pipeline papercuts (GitHub #36, #45, #56, #60, #66, #67, #71, #72, #74): each fix's behaviour."""
import math
import os
import re

import pytest

import aicad
from aicad import Angle, Assembly, Box, Datum, Holes, Length, Part, check, deg, measure, mm
from aicad.core.graph import ModelError


# --- #36: an AttributeError in build() is reported as itself --------------------------------------------------------


class _Typo(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        ring = "ring"
        ring.s  # noqa: B018: the user's own AttributeError


class _HoldsTypo(Assembly):
    def build(self):
        self.rods = _Typo().at_each([(0 * mm, 0 * mm, 0 * mm), (20 * mm, 0 * mm, 0 * mm)])
        self.inner = _Typo()
        self.inner.body  # noqa: B018: records it, as a parent's mate or port read does


def test_an_attribute_error_in_build_is_a_user_code_error_at_its_line():
    """A property read that records the part (`children`) no longer falls back to `__getattr__`, which recorded it
    again and reported what that second run found (a duplicate name) in place of the typo."""
    with pytest.raises(ModelError) as err:
        _HoldsTypo().children  # noqa: B018
    assert err.value.code == "user-code-error"
    assert "'str' object has no attribute 's'" in err.value.message
    assert err.value.source.endswith(f"{os.path.basename(__file__)}:{_Typo.build.__code__.co_firstlineno + 3}")


def test_a_build_with_the_typo_reports_it_once():
    result = aicad.build(_HoldsTypo())
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert [d.code for d in errors] == ["user-code-error"]
    assert "has no attribute 's'" in errors[0].message


def test_a_missing_role_is_still_an_attribute_error():
    class Plate(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 2 * mm)

    assert not hasattr(Plate().body, "nope")


# --- #56.3: check(fix=, note=) ---------------------------------------------------------------------------------------


class _Checked(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 2 * mm)

    def checks(self):
        yield check("thick", False, 2 * mm, 3 * mm, fix="make the plate 3mm")
        yield check("wide", True, 10 * mm, note="wide enough for the M3 heads")
        yield check("plain", True, 10 * mm, 8 * mm)


def test_check_takes_a_fix_and_a_note():
    by = {c.name: c for c in aicad.build(_Checked()).checks}
    assert by["thick"].message.endswith(": make the plate 3mm")
    assert by["wide"].message == "wide enough for the M3 heads"
    assert by["plain"].message == "passed: measured 10mm, expected 8mm"


def test_check_refuses_an_empty_fix():
    with pytest.raises(ModelError, match="fix= takes a sentence"):
        check("x", True, fix="  ")


# --- #45: measure() inside checks() ---------------------------------------------------------------------------------


class _Block(Part):
    def build(self):
        self.body = Box(40 * mm, 40 * mm, 20 * mm)
        self.bores = Holes(8 * mm, at=[(0 * mm, 0 * mm), (10 * mm, 10 * mm)]).through(self.body.top)


class _Engine(Assembly):
    seen: dict = {}

    def build(self):
        self.block = _Block()

    def checks(self):
        b = self.block
        _Engine.seen = {"bore": measure(b.bores, "diameter"), "volume": measure(b, "volume"),
                        "area": measure(b.body.top, "area"), "box": measure(b, "bbox"),
                        "by path": measure("block.bores", "radius")}
        with pytest.raises(ModelError, match="no diameter") as err:
            measure(b.body.top, "diameter")
        _Engine.seen["refusal"] = err.value.code
        yield check("bore", _Engine.seen["bore"] == 8 * mm, _Engine.seen["bore"], 8 * mm)


def test_measure_reads_the_built_model_inside_checks():
    result = aicad.build(_Engine())
    assert result.ok, aicad.format_result(result)
    seen = _Engine.seen
    assert seen["bore"] == 8 * mm and seen["by path"] == 4 * mm
    assert seen["volume"].dim == "volume"
    assert seen["volume"].value == pytest.approx(40 * 40 * 20 - 2 * math.pi * 16 * 20, rel=1e-6)
    assert seen["area"].value == pytest.approx(40 * 40 - 2 * math.pi * 16, rel=1e-6)
    assert [q.value for q in seen["box"]["size"]] == pytest.approx([40, 40, 20])
    assert seen["refusal"] == "bad-check-args"


def test_measure_outside_a_build_names_aicad_measure():
    with pytest.raises(ModelError, match="aicad measure") as err:
        measure(_Block(), "volume")
    assert err.value.code == "bad-check-args"


def test_measure_refuses_an_unknown_measure():
    with pytest.raises(ModelError, match="measures one of") as err:
        measure(_Block(), "girth")
    assert err.value.code == "bad-check-args"


# --- #66: class-level param overrides, BuildResult.part, the time limit ----------------------------------------------


class _Pair(Part):
    angle: Angle = 30 * deg
    size: Length = 10 * mm

    def build(self):
        self.body = Box(self.size, self.size, self.size)


class _Flat(_Pair):
    angle = 0 * deg


class _Flatter(_Flat):
    pass


def test_a_subclass_overrides_an_inherited_param_by_plain_assignment():
    assert _Pair().angle == 30 * deg
    assert _Flat().angle == 0 * deg and _Flatter().angle == 0 * deg
    assert _Flat(angle=5 * deg).angle == 5 * deg


def test_a_class_override_of_the_wrong_kind_is_refused_when_made():
    class Bad(_Pair):
        size = 3

    with pytest.raises(aicad.core.units.UnitError, match="Bad.size: expected a length"):
        Bad()


def test_a_build_result_has_its_part():
    part = _Pair()
    result = aicad.build(part)
    assert result.part is result.built.part


def test_the_default_time_limit_scales_with_the_last_checks(monkeypatch, tmp_path):
    from aicad import check_index
    from aicad.supervise import DEFAULT_TIMEOUT, SCALE, resolve_timeout

    monkeypatch.delenv("AICAD_TIMEOUT", raising=False)
    assert resolve_timeout(None) == DEFAULT_TIMEOUT
    assert resolve_timeout(None, 1000.0) == SCALE * 1000.0
    assert resolve_timeout(30.0, 1000.0) == 30.0  # a given limit stands
    monkeypatch.setenv("AICAD_TIMEOUT", "45")
    assert resolve_timeout(None, 1000.0) == 45.0
    part = tmp_path / "engine.py"
    part.write_text("")
    index = tmp_path / check_index.FILE
    check_index.write(index, f"{part}:Engine", [("engine", "sweep", "fast", "k1", "pass", 900.0),
                                                ("engine", "sweep", "heavy", "k2", "pass", 1200.0),
                                                ("engine.head", "fits", "fast", "k3", "pass", 30.0)])
    check_index.write(index, f"{tmp_path / 'other.py'}:Other", [("other", "x", "fast", "k", "pass", 5000.0)])
    assert check_index.checks_seconds(index, part) == pytest.approx(1230.0)
    assert check_index.checks_seconds(tmp_path / "none.json", part) == 0.0


# --- #67: progress, and drawings of parts the usual sheets cannot hold ----------------------------------------------


def test_a_fab_step_is_said_in_progress_words():
    from aicad.client import _activity

    assert _activity({"stage": "export:hole tables", "part": "engine"}, "x") == \
        ("export", "writing the fab pack's hole tables")


def test_progress_names_the_analysis_being_solved_then_what_it_was_read_in():
    """#342: ten minutes of `solid.modes` said `running checks() of` the part before it."""
    from aicad.analysis.backbone import Backbone
    from aicad.core.part import _stage
    from aicad.run_context import on_stage

    told = []
    token = on_stage.set(lambda stage, part, check=None, board=None: told.append((stage, part, check)))
    try:
        _stage("checks", "arm.nut")
        backbone = Backbone({})
        backbone.provide("solid.modes:arm", lambda: ({}, {}))
        backbone.attribute("solid.modes:arm")
        backbone.attribute("solid.modes:arm")  # read again, not solved again
    finally:
        on_stage.reset(token)
    assert told == [("checks", "arm.nut", None), ("checks", "arm.nut", "solid.modes:arm (solving)"),
                    ("checks", "arm.nut", None)]


def test_progress_names_the_checks_being_measured_and_for_how_long(tmp_path):
    """#259: a long check said only `running checks() of fan.head.fan_unit`, the part whose checks came last."""
    from aicad.board import WorkBoard
    from aicad.client import _activity

    alone = {"stage": "checks", "part": "fan", "check": "turns(oscillate)"}
    assert _activity(alone, "x") == ("checks", "measuring turns(oscillate)")
    board = WorkBoard(str(tmp_path), [[0], [1]], ["fan: turns(oscillate)", "fan.head: build_order"])
    other = WorkBoard(str(tmp_path), board.units, board.labels)
    mine, theirs = board.tasks(), other.tasks()
    assert (next(mine), next(theirs)) == (0, 1)
    spread = {**alone, "board": str(tmp_path)}
    said = _activity(spread, "x")[1]
    assert re.fullmatch(r"measuring fan: turns\(oscillate\) \(0:0\d\), fan.head: build_order \(0:0\d\)", said), said
    assert next(theirs, None) is None
    assert "build_order" not in _activity(spread, "x")[1]  # done: no longer running


def test_a_part_too_big_for_a2_goes_on_a1_or_a0():
    from aicad.drawing.sheet import choose

    assert choose(lambda k: (30000 * k, 20000 * k)) == ("A1", False, (1, 50))
    assert choose(lambda k: (45000 * k, 30000 * k)) == ("A0", False, (1, 50))
    assert choose(lambda k: (300 * k, 200 * k))[0] in ("A4", "A3")  # the usual sheets as before
    with pytest.raises(aicad.errors.AicadError, match="do not fit A0"):
        choose(lambda k: (90000 * k, 60000 * k))
    with pytest.raises(aicad.errors.AicadError, match="do not fit A2"):
        choose(lambda k: (30000 * k, 20000 * k), sheet="A2")  # a named sheet is kept


def test_a_drawing_not_drawn_says_so():
    from aicad.replies import drawing_text

    out = {"drawings": [{"id": "P01", "designation": "casting", "sheet": None, "scale": None, "files": [],
                         "notes": ["drawing refused (bad-drawing-args): the views do not fit A0; no sheet drawn"]}]}
    assert drawing_text(out) == ["P01 casting  not drawn",
                                 "  note: drawing refused (bad-drawing-args): the views do not fit A0; no sheet drawn"]


# --- #60: inline datums, several datum frames --------------------------------------------------------------------


class _Datums(Part):
    def build(self):
        self.body = Box(40 * mm, 40 * mm, 20 * mm)
        self.one = Holes(4 * mm, 6 * mm, at=[(0 * mm, 0 * mm)]).through(Datum.offset(self.body.top, 0 * mm))
        self.two = Holes(3 * mm, 5 * mm, at=[(10 * mm, 10 * mm)]).through(
            [Datum.offset(self.body.top, 0 * mm), Datum.offset(self.body.bottom, 0 * mm)])
        self.levels = Datum.offsets(self.body.top, [0 * mm, -10 * mm])
        self.three = Holes(2 * mm, 4 * mm, at=[(-10 * mm, -10 * mm)]).through(self.levels)


def test_a_datum_made_inline_is_recorded_with_its_holes():
    part = _Datums()
    names = [f.path[len(part.path) + 1:] for f in part.features]
    assert names.index("one_frame") < names.index("one")
    assert {"two_frame_0", "two_frame_1"} <= set(names)
    assert part.two.pattern_count == 2 and part.three.pattern_count == 2


def test_holes_through_several_datum_frames_drill_each():
    result = aicad.build(_Datums())
    assert not [d for d in result.diagnostics if d.level == "error"], aicad.format_result(result)
    from aicad.kernel.evaluate import drilled_frames

    node = result.built
    two = [f.n for f in drilled_frames(node, node.part.two)]
    assert two[0] == pytest.approx((0, 0, 1)) and two[1] == pytest.approx((0, 0, -1))  # each drilled along its -n
    three = [f.origin[2] for f in drilled_frames(node, node.part.three)]
    assert three == pytest.approx([20.0, 10.0])
    removed = 4 * math.pi * 6 + 2 * 2.25 * math.pi * 5 + 2 * math.pi * 4
    assert result.built.part.body  # built
    assert aicad.build(_Datums()).built is not None
    from aicad.kernel.faces import volume

    assert volume(result.built.body.shape) == pytest.approx(40 * 40 * 20 - removed, rel=1e-6)


def test_a_list_mixing_faces_and_datums_is_refused():
    class Mixed(Part):
        def build(self):
            self.body = Box(40 * mm, 40 * mm, 20 * mm)
            self.level = Datum.offset(self.body.top, 0 * mm)
            self.h = Holes(3 * mm, 5 * mm, at=[(0 * mm, 0 * mm)]).through([self.level, self.body.bottom])

    with pytest.raises(ModelError, match="not both in one list"):
        Mixed().features  # noqa: B018


# --- #72: a slanted way is said as a tilt ---------------------------------------------------------------------------


def test_a_slanted_way_is_a_tilt_off_its_nearest_axis():
    from aicad.kernel.states import way_text

    tilt = math.radians(20)
    assert way_text((0.0, 0.0, 1.0)) == "+z"
    assert way_text((math.sin(math.radians(0.5)), 0.0, math.cos(math.radians(0.5)))) == "+z"
    assert way_text((math.sin(tilt), 0.0, math.cos(tilt))) == "+z tilted 20° toward +x"
    assert way_text((0.0, -math.cos(tilt), -math.sin(tilt))) == "-y tilted 20° toward -z"
    k = math.sin(tilt) / math.sqrt(2)
    assert way_text((k, k, math.cos(tilt))) == "+z tilted 20° toward (0.71, 0.71, 0)"


# --- #74: build-order meshes shared between a pattern's instances ---------------------------------------------------


def test_one_shape_placed_twice_shares_one_mesh():
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.TopLoc import TopLoc_Location
    from OCP.gp import gp_Trsf, gp_Vec

    from aicad.kernel.measure import pulled

    class Owner:
        pass

    shape = BRepPrimAPI_MakeBox(10, 20, 30).Shape()
    trsf = gp_Trsf()
    trsf.SetTranslation(gp_Vec(100, 0, 0))
    moved = shape.Moved(TopLoc_Location(trsf))
    first, at_first = pulled.mesh(Owner(), shape)
    second, at_second = pulled.mesh(Owner(), moved)
    assert first is second
    assert at_first is None
    assert at_second.TranslationPart().X() == pytest.approx(100.0)
    other, _ = pulled.mesh(Owner(), BRepPrimAPI_MakeBox(10, 20, 31).Shape())
    assert other is not first


# --- #71: the isolation guard and a checkout in the temp dir --------------------------------------------------------


def test_the_isolation_guard_judges_a_checkout_in_the_temp_dir_as_the_checkout(monkeypatch, tmp_path):
    import types

    from aicad import project
    from tests import isolation

    monkeypatch.setattr(project, "_loaded", set())  # a module of that name an earlier test loaded through aicad is not stray
    repo = os.path.join(str(tmp_path / "base"), "")
    monkeypatch.setattr(isolation, "_REPO", repo)
    monkeypatch.setattr(isolation, "_TEMP", os.path.join(str(tmp_path), ""))
    monkeypatch.setattr(isolation, "_TESTS", os.path.join(repo, "tests", ""))
    module = types.ModuleType("tests.helpers")
    module.__file__ = os.path.join(repo, "tests", "helpers.py")
    assert not isolation._stray("tests.helpers", module)  # the checkout's own test helper
    stray = types.ModuleType("parts.router")
    stray.__file__ = str(tmp_path / "copy" / "parts" / "router.py")  # a project a test copied there
    assert isolation._stray("parts.router", stray)
