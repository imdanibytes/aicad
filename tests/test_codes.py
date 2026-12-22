"""Specific error codes where `model-error` used to be the catch-all (spec
§4.2): every modelling mistake aicad raises names what went wrong, so an AI
can act on the code alone. `model-error` stays only as `ModelError`'s
default, which no raise site in aicad relies on."""
import ast
from pathlib import Path

import pytest

from aicad import checks as c
from aicad.core.features import Box, Fillet, Holes
from aicad.core.graph import Feature, ModelError
from aicad.core.part import Part
from aicad.core.part_joints import mate
from aicad.core.units import mm
from aicad.diagnostics import STOPPING
from aicad.kernel.evaluate import evaluate
from aicad.kernel.measure import run_checks
from aicad.profile import Profile

SRC = Path(__file__).parents[1] / "src" / "aicad"


class Plate(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 2 * mm)
        self.port("top", self.base.top)
        self.port("bottom", self.base.bottom)


def _code(make) -> str:
    with pytest.raises(ModelError) as exc:
        make()
    return exc.value.code


def _record(build):
    return lambda: type("Subject", (Part,), {"build": build})().record()


# --- features ------------------------------------------------------------------------------------


def test_holes_without_through_is_bad_feature_args():
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.hole = Holes(3 * mm)

    assert _code(_record(build)) == "bad-feature-args"


def test_fillet_needs_one_selection_is_bad_feature_args():
    assert _code(lambda: Fillet(1 * mm)) == "bad-feature-args"


def test_own_port_where_a_face_is_expected_is_bad_feature_args():
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 10 * mm)
        self.port("top", self.base.top)
        self.cap = Box(2 * mm, 2 * mm, 2 * mm).on(self.top)

    assert _code(_record(build)) == "bad-feature-args"


def test_a_non_reference_where_a_face_is_expected_is_bad_feature_args():
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 10 * mm)
        self.cap = Box(2 * mm, 2 * mm, 2 * mm).on(42)

    assert _code(_record(build)) == "bad-feature-args"


def test_a_feature_used_before_it_is_assigned_is_unassigned_feature():
    def build(self):
        loose = Box(10 * mm, 10 * mm, 10 * mm)
        self.cap = Box(2 * mm, 2 * mm, 2 * mm).on(loose.top)

    assert _code(_record(build)) == "unassigned-feature"


def test_an_input_later_in_the_timeline_is_timeline_order():
    def build(self):
        self.h = Holes(3 * mm)
        self.base = Box(20 * mm, 20 * mm, 5 * mm)
        self.h.through(self.base.top)

    assert _code(_record(build)) == "timeline-order"


def test_an_unknown_feature_type_is_unsupported_feature():
    class Mystery(Feature):
        ROLES = ("top",)

    def build(self):
        self.m = Mystery()

    assert _code(lambda: evaluate(_record(build)())) == "unsupported-feature"


def test_a_part_without_build_is_missing_build():
    class Empty(Part):
        pass

    assert _code(lambda: Empty().record()) == "missing-build"


# --- mates -----------------------------------------------------------------------------------------


def test_mate_outside_build_is_bad_joint():
    a = Plate()
    assert _code(lambda: mate(a.top, a.bottom)) == "bad-joint"


def test_mating_a_part_to_itself_is_bad_joint():
    def build(self):
        self.a = Plate()
        mate(self.a.top, self.a.bottom)

    assert _code(_record(build)) == "bad-joint"


def test_mating_a_placed_part_again_is_bad_joint():
    def build(self):
        self.a, self.b, self.c = Plate(), Plate(), Plate()
        mate(self.a.top, self.c.bottom)
        mate(self.b.top, self.c.bottom)

    assert _code(_record(build)) == "bad-joint"


def test_mating_a_non_port_is_bad_joint():
    def build(self):
        self.a, self.b = Plate(), Plate()
        mate(self.a.top, 42)

    assert _code(_record(build)) == "bad-joint"


def test_a_mate_cycle_is_joint_cycle():
    def build(self):
        self.a, self.b = Plate(), Plate()
        mate(self.a.top, self.b.bottom)
        mate(self.b.top, self.a.bottom)

    assert _code(lambda: evaluate(_record(build)())) == "joint-cycle"


# --- allow() ---------------------------------------------------------------------------------------


def test_allow_outside_build_is_bad_allow():
    part = Plate().record()
    assert _code(lambda: part.allow("thin-wall", reason="later")) == "bad-allow"


# --- evaluation and checks -------------------------------------------------------------------------


def test_resolving_a_reference_from_another_tree_is_foreign_reference():
    built = evaluate(Plate())
    other = Plate().record()
    assert _code(lambda: built.faces(other.base.top)) == "foreign-reference"


def test_a_check_argument_that_is_not_a_part_is_not_a_child():
    assert _code(lambda: c.no_interference(42, 43)) == "not-a-child"
    assert _code(lambda: c.fits(42, inside=43)) == "not-a-child"


def test_a_check_without_a_name_is_bad_check_args():
    assert _code(lambda: c.check("", True)) == "bad-check-args"


class _Yields(Plate):
    junk: object = None

    def checks(self):
        return type(self).junk


@pytest.mark.parametrize("junk", [42, [42]], ids=["not-iterable", "not-a-declaration"])
def test_checks_that_yield_junk_fail_with_not_a_check(junk):
    class Junk(_Yields):
        pass

    Junk.junk = junk
    part = Junk()
    results = run_checks(evaluate(part), Profile(), on_error=lambda err: (str(err), None, err.code))
    [r] = [r for r in results if r.name == "checks"]
    assert r.code == "not-a-check"


def test_measuring_a_part_with_no_body_is_needs_body():
    class Empty(Part):
        def build(self):
            pass

    class Holder(Part):
        def build(self):
            self.a, self.b = Empty(), Plate()

        def checks(self):
            yield c.fits(self.b, inside=self.a)

    [r] = run_checks(evaluate(Holder()), Profile())
    assert r.code == "needs-body"


# --- the source itself -----------------------------------------------------------------------------


def _model_error_calls():
    for path in sorted(SRC.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "ModelError":
                yield path, node


def test_every_model_error_raise_names_its_code():
    calls = list(_model_error_calls())
    assert len(calls) > 10  # the scan really finds them
    bare = [f"{path.relative_to(SRC)}:{node.lineno}" for path, node in calls
            if not any(k.arg == "code" for k in node.keywords)]
    assert bare == [], "pass code= explicitly: model-error is only the base default"
    codes = {c.value for _, node in calls for k in node.keywords if k.arg == "code"
             for c in ast.walk(k.value) if isinstance(c, ast.Constant)}
    assert "model-error" not in codes


@pytest.mark.parametrize("code", [
    "bad-joint", "joint-cycle", "not-a-child", "bad-feature-args", "needs-body", "missing-build", "bad-allow",
    "unassigned-feature", "timeline-order", "unsupported-feature", "foreign-reference", "bad-check-args",
    "not-a-check", "unsupported-check", "invalid-sketch",
])
def test_the_new_codes_stop_the_build(code):
    assert code in STOPPING


def test_the_mate_codes_are_gone_from_the_source():
    """`bad-mate` and `mate-cycle` were renamed `bad-joint` and `joint-cycle`
    with no alias (spec §3.7)."""
    for path in SRC.rglob("*.py"):
        text = path.read_text()
        assert "bad-mate" not in text and "mate-cycle" not in text, path
