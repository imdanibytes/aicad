"""`aicad.build()` (plan Task 7): record, evaluate, lint and check a part in
one call, returning a `BuildResult` with diagnostics, check results, a text
form (spec §4.3) and `to_dict()`. `Part.allow()` suppresses a diagnostic
code with a reason."""
import json
import os
from pathlib import Path

import pytest

import aicad
from aicad import (
    BuildResult,
    CheckResult,
    Diagnostic,
    build,
    check,
    fits,
    format_result,
    max_overhang,
    min_wall,
    no_interference,
)
from aicad.core.features import Box, Fillet
from aicad.core.part import Part
from aicad.core.units import Length, SignedLength, mm
from aicad.errors import AicadError
from aicad.kernel import lint as lint_module
from aicad.kernel import measure as measure_module
from aicad.profile import Profile
from tests.helpers import without_deprecated

HERE = __file__


def line_of(marker: str) -> int:
    """The line number in this file that contains `marker`."""
    for number, text in enumerate(Path(HERE).read_text().splitlines(), start=1):
        if marker in text and "line_of(" not in text:
            return number
    raise LookupError(marker)


def of(items, code):
    return [d for d in items if d.code == code]


# --- fixtures --------------------------------------------------------------------------


class Block(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)


class Plate(Part):
    process = "fdm"  # the thin-wall lint is an FDM one
    t: Length = 0.5 * mm

    def build(self):
        self.body = Box(20 * mm, 20 * mm, self.t)


class AllowedPlate(Part):
    process = "fdm"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 0.5 * mm)
        self.allow("thin-wall", reason="printed on its side")


class BadFillet(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 10 * mm)
        self.round = Fillet(30 * mm, edges_of=self.base.top)  # marker: bad-fillet


class Failing(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)

    def checks(self):
        yield check("screw reach", False, measured=3.1 * mm, expected=">= 4mm")


class Passing(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)

    def checks(self):
        yield check("screw reach", True, measured=5 * mm, expected=">= 4mm")


# --- build(): the happy path -------------------------------------------------------------


def test_clean_part_is_ok_with_a_summary_line():
    result = build(Block())
    assert isinstance(result, BuildResult)
    assert result.ok
    assert result.diagnostics == []
    assert result.checks == []
    assert result.built is not None and result.built.part.path == "block"
    assert format_result(result) == "ok — 0 checks passed at fast"
    assert str(result) == "ok — 0 checks passed at fast"


def test_passing_checks_are_ok_and_kept():
    result = build(Passing())
    assert result.ok
    assert [c.name for c in result.checks] == ["screw reach"]
    assert result.checks[0].passed
    assert format_result(result).splitlines()[0] == "ok — 1 check passed at fast"


def test_a_passing_checks_measured_and_expected_show_under_checks():
    """Probe FINDINGS quick fix 15 (the SCARA): check(name, ok, detail)'s detail was not shown on a pass, so the agent put
    its numbers into the check names. A pass reads them, as a failure does; --checks lists it."""
    result = build(Passing())
    assert result.checks[0].message == "passed: measured 5mm, expected >= 4mm"
    assert "screw reach  passed: measured 5mm, expected >= 4mm" in format_result(result, passed=True)

    class Detailed(Passing):
        def checks(self):
            yield check("pen reaches the sheet", True, "1617 of 1617 points")
            yield check("bare", True)

    by_name = {c.name: c.message for c in build(Detailed()).checks}
    assert by_name == {"pen reaches the sheet": "passed: measured 1617 of 1617 points", "bare": "passed"}


def test_warnings_do_not_fail_the_build():
    result = build(Plate())
    assert of(result.diagnostics, "thin-wall")
    assert result.ok
    assert format_result(result).splitlines()[0] == "ok — 0 checks passed at fast, 1 warning"


def test_profile_defaults_and_is_used():
    assert of(build(Plate()).diagnostics, "thin-wall")
    assert not of(build(Plate(), Profile(sections={"fdm": {"min_wall": 0.4 * mm}})).diagnostics, "thin-wall")


def test_failed_checks_make_ok_false():
    result = build(Failing())
    assert not result.ok
    assert [c.status for c in result.checks] == ["fail"]
    assert format_result(result).splitlines()[0] == "FAILED — 0 checks passed at fast, 1 failed"


# --- build(): modelling errors never raise ------------------------------------------------


def test_modelling_error_becomes_one_error_diagnostic():
    result = build(BadFillet())
    assert not result.ok
    assert result.built is None
    assert result.checks == []
    [d] = result.diagnostics
    assert d.level == "error"
    assert d.code == "feature-failed"
    assert d.path == "bad_fillet.round"
    assert d.source == f"{HERE}:{line_of('marker: bad-fillet')}"
    assert format_result(result).splitlines()[0] == "FAILED — 1 error (feature-failed), 0 checks passed"


def test_error_in_record_becomes_a_diagnostic_with_its_source():
    class Twice(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.body = Box(20 * mm, 20 * mm, 10 * mm)  # marker: twice

    result = build(Twice())
    [d] = result.diagnostics
    assert (d.level, d.code, d.path) == ("error", "duplicate-name", "twice")
    assert d.source == f"{HERE}:{line_of('marker: twice')}"


def test_error_without_a_path_takes_the_part_being_built():
    class Holder(Part):
        def build(self):
            self.plate = Plate(bogus=1 * mm)  # marker: bogus

    class Outer(Part):
        def build(self):
            self.holder = Holder()

    [d] = without_deprecated(build(Outer()).diagnostics)
    assert d.code == "unknown-param"
    assert d.path == "outer.holder"
    assert d.source is not None


def test_encapsulation_error_from_checks_becomes_a_failed_check():
    class Inner(Part):
        def build(self):
            self.a = Block()
            self.b = Block()

    class Outer(Part):
        def build(self):
            self.inner = Inner()

        def checks(self):
            yield no_interference(self.inner.a, self.inner.b)

    result = build(Outer())
    assert not result.ok
    assert [d for d in result.diagnostics if d.level == "error"] == []
    [r] = result.checks
    assert (r.name, r.path, r.status) == ("no_interference(inner.a, inner.b)", "outer", "fail")  # A1: by path
    assert "outer.inner.a" in r.message


def test_an_assembly_against_itself_checks_each_pair_of_its_parts():
    """The Lego example: `no_interference(x, x)` of an assembly read it as one unit and passed with no pair read."""
    from aicad import Assembly

    class Row(Assembly):
        gap: SignedLength = 5 * mm

        def build(self):
            self.a = Block()
            self.b = Block().at(self.gap + 20 * mm, 0 * mm)
            self.blocks = Block().at_each([(0 * mm, 40 * mm), (self.gap + 20 * mm, 40 * mm)])

    class Outer(Assembly):
        gap: SignedLength = 5 * mm

        def build(self):
            self.row = Row(gap=self.gap)

        def checks(self):
            yield no_interference(self.row, self.row)

    [ok] = build(Outer()).checks
    assert ok.passed and ok.message == "outer.row and outer.row do not overlap"
    [bad] = build(Outer(gap=-5 * mm)).checks
    assert not bad.passed
    assert "outer.row.a and outer.row.b overlap by 1000mm³" in bad.message
    assert "outer.row.blocks[0] and outer.row.blocks[1] overlap by 1000mm³" in bad.message


def test_result_is_the_same_on_a_second_build():
    part = BadFillet()
    first, second = build(part), build(part)
    assert [d.to_dict() for d in first.diagnostics] == [d.to_dict() for d in second.diagnostics]


# --- build(): exceptions from user code vs aicad bugs --------------------------------------


def test_exception_in_user_build_becomes_user_code_error():
    class Divides(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            1 / 0  # marker: divides

    result = build(Divides())
    assert not result.ok
    [d] = result.diagnostics
    assert (d.level, d.code, d.path) == ("error", "user-code-error", "divides")
    assert d.message == "ZeroDivisionError: division by zero"
    assert d.source == f"{HERE}:{line_of('marker: divides')}"


def test_exception_in_user_checks_is_a_failed_check_keeping_earlier_results():
    class Lookup(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)

        def checks(self):
            yield check("fine", True)
            {}["missing"]  # marker: lookup

    result = build(Lookup())
    assert not result.ok
    assert not of(result.diagnostics, "user-code-error")
    assert [(c.name, c.status) for c in result.checks] == [("fine", "pass"), ("checks", "fail")]
    failed = result.checks[1]
    assert failed.path == "lookup"
    assert failed.message == "KeyError: 'missing'"
    assert failed.source == f"{HERE}:{line_of('marker: lookup')}"


def test_assert_in_checks_is_a_failed_check_at_its_line():
    class Asserts(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)

        def checks(self):
            assert False, "msg"  # marker: asserts
            yield check("never", True)

    [r] = build(Asserts()).checks
    assert (r.name, r.status) == ("checks", "fail")
    # pytest's assertion rewriting appends "\nassert False" in test files; plain user code gives just "msg"
    assert r.message.splitlines()[0] == "AssertionError: msg"
    assert r.source == f"{HERE}:{line_of('marker: asserts')}"


def test_exception_with_no_message_shows_just_its_type():
    class Bare(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)

        def checks(self):
            raise ValueError()
            yield

    [r] = build(Bare()).checks
    assert r.message == "ValueError"


def test_a_raising_child_does_not_hide_its_siblings_or_parent():
    class Raises(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)

        def checks(self):
            yield check("early", True)
            raise KeyError("lid")

    class Holder(Part):
        def build(self):
            self.base = Box(60 * mm, 60 * mm, 5 * mm)
            self.a = Raises()
            self.b = Failing()

        def checks(self):
            yield check("parent", True)

    results = build(Holder()).checks
    assert [(r.path, r.name, r.status) for r in results] == [
        ("holder", "parent", "pass"),
        ("holder.a", "early", "pass"),
        ("holder.a", "checks", "fail"),
        ("holder.b", "screw reach", "fail"),
    ]
    assert results[2].message == "KeyError: 'lid'"


def test_a_failing_declaration_does_not_hide_the_others():
    class Inner(Part):
        def build(self):
            self.a = Block()
            self.b = Block()

    class Outer(Part):
        def build(self):
            self.inner = Inner()
            self.other = Block()

        def checks(self):
            yield check("before", True)
            yield no_interference(self.inner.a, self.other)
            yield check("after", False)

    results = build(Outer()).checks
    assert [(r.name, r.status) for r in results] == [
        ("before", "pass"), ("no_interference(inner.a, other)", "fail"), ("after", "fail"),  # A1: by path
    ]


def test_aicad_bug_while_checking_propagates(monkeypatch):
    monkeypatch.setattr(measure_module.run, "_check", None)  # _run_one now fails inside aicad: a bug
    with pytest.raises(TypeError):
        build(Passing())


def test_exception_in_a_child_build_points_at_the_child():
    class Broken(Part):
        def build(self):
            raise RuntimeError("nope")  # marker: broken-child

    class Holder(Part):
        def build(self):
            self.child = Broken()

    [d] = without_deprecated(build(Holder()).diagnostics)
    assert (d.code, d.path, d.message) == ("user-code-error", "holder.child", "RuntimeError: nope")
    assert d.source == f"{HERE}:{line_of('marker: broken-child')}"


def test_library_error_called_from_user_code_points_at_the_user_line():
    class Parses(Part):
        def build(self):
            json.loads("{")  # marker: parses

    [d] = build(Parses()).diagnostics
    assert d.code == "user-code-error"
    assert d.message.startswith("JSONDecodeError: ")
    assert d.source == f"{HERE}:{line_of('marker: parses')}"


def test_exception_inside_aicad_propagates(monkeypatch):
    monkeypatch.setattr(lint_module, "_walk", None)  # lint() now fails inside aicad: a bug
    with pytest.raises(TypeError):
        build(Block())


# --- allow() ------------------------------------------------------------------------------------


def test_allow_suppresses_a_warning_with_its_reason():
    result = build(AllowedPlate())
    walls = of(result.diagnostics, "thin-wall")
    assert walls
    assert all(d.level == "warning" and d.suppressed_reason == "printed on its side" for d in walls)
    assert result.ok
    text = format_result(result)
    assert "[allowed: printed on its side]" in text
    assert text.splitlines()[0] == "ok — 0 checks passed at fast"


def test_allowed_warnings_do_not_count_in_the_summary():
    class Mixed(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 0.5 * mm)
            self.allow("thin-wall", reason="printed on its side")

        def checks(self):
            yield check("never", False)

    assert format_result(build(Mixed())).splitlines()[0] == "FAILED — 0 checks passed at fast, 1 failed, 1 info"


def test_allow_covers_descendants_but_not_siblings_or_parents():
    class Pair(Part):
        def build(self):
            self.base = Box(60 * mm, 60 * mm, 5 * mm)
            self.inner = AllowedPlate()
            self.other = Plate()

    result = build(Pair())
    walls = of(result.diagnostics, "thin-wall")
    by_path = {d.path: d.suppressed_reason for d in walls}
    assert by_path["pair.inner"] == "printed on its side"
    assert by_path["pair.other"] is None


def test_allow_on_a_parent_covers_children():
    class Rack(Part):
        def build(self):
            self.base = Box(60 * mm, 60 * mm, 5 * mm)
            self.plate = Plate()
            self.allow("thin-wall", reason="the rack is a jig")

    walls = of(build(Rack()).diagnostics, "thin-wall")
    assert walls and all(d.suppressed_reason == "the rack is a jig" for d in walls)


def test_the_innermost_allow_wins():
    class Rack(Part):
        def build(self):
            self.base = Box(60 * mm, 60 * mm, 5 * mm)
            self.plate = AllowedPlate()
            self.allow("thin-wall", reason="the rack is a jig")

    walls = of(build(Rack()).diagnostics, "thin-wall")
    assert {d.suppressed_reason for d in walls if d.path == "rack.plate"} == {"printed on its side"}


def test_allow_scope_is_by_path_component_not_prefix():
    class Tray(Part):
        process = "fdm"

        def build(self):
            self.body = Box(20 * mm, 20 * mm, 0.5 * mm)

    class QuietTray(Part):
        process = "fdm"

        def build(self):
            self.body = Box(20 * mm, 20 * mm, 0.5 * mm)
            self.allow("thin-wall", reason="fine")

    class Rack(Part):
        def build(self):
            self.base = Box(60 * mm, 60 * mm, 5 * mm)
            self.tray = QuietTray()
            self.tray2 = Tray()

    walls = of(build(Rack()).diagnostics, "thin-wall")
    assert {d.path: d.suppressed_reason for d in walls} == {"rack.tray": "fine", "rack.tray2": None}


def test_allow_covers_a_port_path():
    class Tray(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.port("tip", self.body.top)
            self.allow("unused-port", reason="for a later lid")

    class Rack(Part):
        def build(self):
            self.base = Box(60 * mm, 60 * mm, 5 * mm)
            self.tray = Tray()

    [d] = of(build(Rack()).diagnostics, "unused-port")
    assert d.path == "rack.tray.tip"
    assert d.level == "info"
    assert d.suppressed_reason == "for a later lid"


@pytest.mark.parametrize("reason", [None, "", "   "])
def test_allow_needs_a_reason(reason):
    class NoReason(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 0.5 * mm)
            self.allow("thin-wall", reason=reason)

    [d] = build(NoReason()).diagnostics
    assert (d.level, d.code, d.path) == ("error", "allow-needs-reason", "no_reason")


def test_allow_needs_a_reason_keyword():
    class Positional(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.allow("thin-wall")

    [d] = build(Positional()).diagnostics
    assert d.code == "allow-needs-reason"


def test_allow_raises_model_error_directly():
    part = Block()
    part.record()
    with pytest.raises(AicadError) as exc:
        part.allow("thin-wall", reason="later")
    assert exc.value.code == "bad-allow"
    assert "inside build()" in str(exc.value)


@pytest.mark.parametrize("code", ["invalid-solid", "feature-failed", "encapsulation", "reference-cardinality"])
def test_allow_refuses_codes_that_stop_the_build(code):
    class Stubborn(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.allow(code, reason="please")

    [d] = build(Stubborn()).diagnostics
    assert (d.level, d.code) == ("error", "cannot-allow")
    assert code in d.message


def test_allow_refuses_unknown_codes_listing_the_allowable_ones():
    class Typo(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.allow("thin-walls", reason="typo")

    [d] = build(Typo()).diagnostics
    assert d.code == "cannot-allow"
    assert "thin-walls" in d.message and "thin-wall," in d.message


def test_allow_does_not_suppress_failed_checks():
    class Stubborn(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 0.5 * mm)
            self.allow("thin-wall", reason="printed on its side")

        def checks(self):
            yield min_wall()

    result = build(Stubborn())
    assert not result.ok
    assert [c.status for c in result.checks] == ["fail"]



# --- unused-allow -------------------------------------------------------------------------------


def test_an_allow_that_suppressed_nothing_is_an_unused_allow_info():
    class Quiet(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.allow("thin-wall", reason="just in case")  # marker: unused allow

    result = build(Quiet())
    [d] = result.diagnostics
    assert (d.level, d.code, d.path) == ("info", "unused-allow", "quiet")
    assert d.source == f"{HERE}:{line_of('# marker: unused allow')}"
    assert d.message == (
        "quiet: allow('thin-wall') suppressed nothing: no thin-wall diagnostic on quiet or its descendants; "
        "remove it"
    )
    assert d.suppressed_reason is None
    assert result.ok
    assert format_result(result).splitlines()[0] == "ok — 0 checks passed at fast, 1 info"


def test_a_used_allow_is_not_reported():
    assert of(build(AllowedPlate()).diagnostics, "unused-allow") == []


def test_an_allow_that_only_covers_a_child_is_used():
    class Rack(Part):
        def build(self):
            self.base = Box(60 * mm, 60 * mm, 5 * mm)
            self.plate = Plate()
            self.allow("thin-wall", reason="the rack is a jig")

    assert of(build(Rack()).diagnostics, "unused-allow") == []


def test_an_outer_allow_shadowed_by_an_inner_one_is_unused():
    class Rack(Part):
        def build(self):
            self.base = Box(60 * mm, 60 * mm, 5 * mm)
            self.plate = AllowedPlate()
            self.allow("thin-wall", reason="the rack is a jig")

    [d] = of(build(Rack()).diagnostics, "unused-allow")
    assert d.path == "rack" and "allow('thin-wall')" in d.message


def test_each_unused_code_is_reported_on_its_own():
    class Quiet(Part):
        process = "fdm"

        def build(self):
            self.body = Box(20 * mm, 20 * mm, 0.5 * mm)
            self.allow("thin-wall", reason="printed on its side")
            self.allow("potential-overhang", reason="none here")
            self.allow("exceeds-build-volume", reason="small")

    unused = of(build(Quiet()).diagnostics, "unused-allow")
    assert sorted(d.message.split("'")[1] for d in unused) == ["exceeds-build-volume", "potential-overhang"]


def test_a_failed_build_reports_no_unused_allow():
    class Broken(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 10 * mm)
            self.allow("thin-wall", reason="later")
            self.round = Fillet(30 * mm, edges_of=self.base.top)

    assert of(build(Broken()).diagnostics, "unused-allow") == []


def test_unused_allow_cannot_itself_be_allowed():
    class Meta(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.allow("unused-allow", reason="shh")

    [d] = build(Meta()).diagnostics
    assert (d.level, d.code) == ("error", "cannot-allow")
    assert "'unused-allow': it reports on allow() itself" in d.message


# --- the text form (spec §4.3) --------------------------------------------------------------------


def fixture_result() -> BuildResult:
    inside = os.path.join(os.getcwd(), "parts", "box.py")
    return BuildResult(
        built=None,
        diagnostics=[
            Diagnostic("info", "unused-port", "rack.tray.tip", "port 'tip' is not used by any mate",
                       source="/elsewhere/tray.py:7"),
            Diagnostic("warning", "thin-wall", "box", "wall is 0.5mm thick", source=f"{inside}:3",
                       suppressed_reason="printed on its side"),
            Diagnostic("warning", "potential-overhang", "box.lid", "lid.bottom overhangs 90deg from vertical",
                       source=None),
            Diagnostic("error", "feature-failed", "bracket.upright", "fillet r=3mm failed",
                       source="parts/bracket.py:14"),
        ],
        checks=[
            CheckResult("fits(pcb, body)", "shelf", "pass", "pcb fits inside body", source="parts/shelf.py:8"),
            CheckResult("screw reach", "shelf", "fail", "measured 3.1mm, expected >= 4mm",
                        source="parts/shelf.py:9"),
        ],
    )


def test_text_form_exact_layout():
    assert format_result(fixture_result()) == "\n".join([
        "FAILED — 1 error (feature-failed), 1 check passed, 1 failed, 1 warning, 1 info",
        "parts/bracket.py:14   bracket.upright  error    feature-failed      fillet r=3mm failed",
        "parts/shelf.py:9      shelf            FAIL     screw reach         measured 3.1mm, expected >= 4mm",
        "parts/box.py:3        box              warning  thin-wall           wall is 0.5mm thick"
        " [allowed: printed on its side]",
        "-                     box.lid          warning  potential-overhang  lid.bottom overhangs 90deg from vertical",
        "/elsewhere/tray.py:7  rack.tray.tip    info     unused-port         port 'tip' is not used by any mate",
    ])


def test_text_form_summary_pluralises():
    result = BuildResult(
        built=None,
        diagnostics=[Diagnostic("error", "no-effect", "a", "x"), Diagnostic("error", "no-effect", "b", "y"),
                     Diagnostic("warning", "thin-wall", "a", "t"), Diagnostic("warning", "thin-wall", "b", "u")],
        checks=[CheckResult("c1", "a", "fail", "m"), CheckResult("c2", "a", "fail", "n")],
    )
    assert format_result(result).splitlines()[0] == "FAILED — 2 errors (no-effect, +1), 0 checks passed, 2 failed, 2 warnings"


def test_the_counts_line_names_the_first_errors_code():
    # a reader of the counts line alone (a grep for it) learns why the build failed: the first error's code
    one = BuildResult(built=None, diagnostics=[Diagnostic("error", "bad-override", "a", "x")], checks=[])
    assert format_result(one).splitlines()[0] == "FAILED — 1 error (bad-override), 0 checks passed"

    # several: the first (tree order) code, then how many more errors follow, whatever their codes
    three = BuildResult(
        built=None,
        diagnostics=[Diagnostic("warning", "thin-wall", "a", "w"),
                     Diagnostic("error", "bad-override", "a", "x"), Diagnostic("error", "unknown-param", "b", "y"),
                     Diagnostic("error", "bad-override", "c", "z")],
        checks=[],
    )
    assert format_result(three).splitlines()[0] == "FAILED — 3 errors (bad-override, +2), 0 checks passed, 1 warning"

    # an allowed error is not counted, so it is neither the named one nor in the +N
    allowed = BuildResult(
        built=None,
        diagnostics=[Diagnostic("error", "feature-failed", "a", "x", suppressed_reason="known"),
                     Diagnostic("error", "unit-mismatch", "b", "y")],
        checks=[],
    )
    assert format_result(allowed).splitlines()[0] == "FAILED — 1 error (unit-mismatch), 0 checks passed"


def test_ok_summary_counts_passed_checks_warnings_and_info_but_not_allowed():
    result = BuildResult(
        built=None,
        diagnostics=[Diagnostic("warning", "thin-wall", "a", "t"), Diagnostic("warning", "thin-wall", "b", "u"),
                     Diagnostic("warning", "thin-wall", "c", "v"),
                     Diagnostic("warning", "thin-wall", "d", "w", suppressed_reason="fine"),
                     Diagnostic("info", "unused-port", "a.p", "x")],
        checks=[CheckResult("c1", "a", "pass", "passed"), CheckResult("c2", "a", "pass", "passed")],
    )
    assert format_result(result).splitlines()[0] == "ok — 2 checks passed, 3 warnings, 1 info"


def test_text_form_collapses_newlines():
    result = BuildResult(built=None, diagnostics=[
        Diagnostic("warning", "thin-wall", "a", "first line\nsecond line\r\nthird", source="a.py:1"),
    ], checks=[CheckResult("multi\nline", "a", "fail", "one\ntwo", source="a.py:2")])
    lines = format_result(result).splitlines()
    assert len(lines) == 3
    assert lines[1].endswith("FAIL     multi ⏎ line  one ⏎ two")
    assert lines[2].endswith("first line ⏎ second line ⏎ third")


def test_text_form_merges_identical_rows_but_to_dict_keeps_them():
    same = Diagnostic("warning", "potential-overhang", "bridge", "deck.bottom overhangs 90deg", source="b.py:3")
    other = Diagnostic("warning", "potential-overhang", "bridge", "deck.bottom overhangs 90deg", source="b.py:4")
    allowed = Diagnostic("warning", "thin-wall", "bridge", "thin", source="b.py:3", suppressed_reason="ok")
    result = BuildResult(built=None, diagnostics=[same, other, same, allowed, allowed], checks=[])
    assert format_result(result).splitlines() == [
        "ok — 0 checks passed, 3 warnings",
        "b.py:3  bridge  warning  potential-overhang  deck.bottom overhangs 90deg (×2)",
        "b.py:4  bridge  warning  potential-overhang  deck.bottom overhangs 90deg",
        "b.py:3  bridge  warning  thin-wall           thin [allowed: ok] (×2)",
    ]
    assert len(result.to_dict()["diagnostics"]) == 5


def test_text_form_sources_relative_to_a_given_root(tmp_path):
    inside = tmp_path / "parts" / "box.py"
    result = BuildResult(built=None, diagnostics=[
        Diagnostic("warning", "thin-wall", "box", "t", source=f"{inside}:3"),
        Diagnostic("warning", "thin-wall", "lid", "u", source="/elsewhere/lid.py:4"),
    ], checks=[])
    lines = format_result(result, root=tmp_path).splitlines()
    assert lines[1].startswith("parts/box.py:3  ")
    assert lines[2].startswith("/elsewhere/lid.py:4  ")
    assert format_result(result).splitlines()[1].startswith(f"{inside}:3")  # tmp_path is outside the cwd


def test_text_form_renders_values_like_to_dict():
    class Sized(Part):
        def build(self):
            self.body = Box(10 * mm, 20 * mm, 5 * mm)

        def checks(self):
            yield check("size", False, measured=(10 * mm, 20 * mm), expected=self.body)

    result = build(Sized())
    [r] = result.checks
    assert r.message == "measured (10mm, 20mm), expected sized.body"
    out = json.loads(json.dumps(result.to_dict()))
    assert out["checks"][0]["measured"] == [{"value": 10.0, "unit": "mm"}, {"value": 20.0, "unit": "mm"}]
    assert out["checks"][0]["expected"] == "sized.body"


def test_text_form_of_a_real_build_uses_relative_sources():
    text = format_result(build(BadFillet()))
    rel = os.path.relpath(HERE)
    assert text.splitlines()[1].startswith(f"{rel}:{line_of('marker: bad-fillet')}  bad_fillet.round  error  ")


def test_ok_reflects_the_items():
    assert fixture_result().ok is False
    clean = BuildResult(built=None, diagnostics=[
        Diagnostic("warning", "thin-wall", "a", "t"), Diagnostic("info", "unused-port", "a.p", "u"),
    ], checks=[CheckResult("c", "a", "pass", "passed")])
    assert clean.ok is True


# --- to_dict() --------------------------------------------------------------------------------------


def test_to_dict_is_json_serialisable():
    for result in (fixture_result(), build(AllowedPlate()), build(BadFillet()), build(Failing())):
        out = result.to_dict()
        json.loads(json.dumps(out, allow_nan=False))
        assert set(out) == {"schema", "ok", "diagnostics", "checks", "cache", "tree", "profile", "skills",
                            "cards"} | ({"level", "above"} if result.level is not None else set())
        assert out["profile"] == (None if result.profile is None else {"process": "none", "material": None})
        assert out["ok"] is result.ok


def test_to_dict_is_json_safe_for_any_measured_value():
    part = Block()
    part.record()
    values = [(10 * mm, 20 * mm), [1, 2.5, None, True], {"a": 1 * mm, 3: (2 * mm,)}, part.body, object()]
    for value in values:
        d = Diagnostic("warning", "thin-wall", "block", "m", measured=value, expected=value)
        c = CheckResult("c", "block", "fail", "m", measured=value, expected=value)
        for out in (d.to_dict(), c.to_dict()):
            json.dumps(out)
    d = Diagnostic("warning", "thin-wall", "block", "m", measured=values[0], expected=values[2])
    assert d.to_dict()["measured"] == [{"value": 10.0, "unit": "mm"}, {"value": 20.0, "unit": "mm"}]
    assert d.to_dict()["expected"] == {"a": {"value": 1.0, "unit": "mm"}, "3": [{"value": 2.0, "unit": "mm"}]}
    assert Diagnostic("info", "x", "b", "m", measured=part.body).to_dict()["measured"] == "block.body"
    assert Diagnostic("info", "x", "b", "m", measured=[1, 2.5, None, True]).to_dict()["measured"] == [1, 2.5, None, True]


def test_to_dict_keeps_raw_sources_and_uses_path():
    out = fixture_result().to_dict()
    inside = os.path.join(os.getcwd(), "parts", "box.py")
    thin = [d for d in out["diagnostics"] if d["code"] == "thin-wall"][0]
    assert thin["source"] == f"{inside}:3"
    assert thin["path"] == "box"
    assert thin["suppressed_reason"] == "printed on its side"
    assert out["checks"][1] == {
        "status": "fail", "name": "screw reach", "path": "shelf", "source": "parts/shelf.py:9",
        "message": "measured 3.1mm, expected >= 4mm", "measured": None, "expected": None,
        "code": None, "location": None,
    }


def test_to_dict_sorts_like_the_text_form():
    out = fixture_result().to_dict()
    assert [d["level"] for d in out["diagnostics"]] == ["error", "warning", "warning", "info"]


# --- exports ------------------------------------------------------------------------------------------


def test_build_is_only_the_function():
    assert callable(aicad.build) and aicad.build.__name__ == "build"
    assert BuildResult.__module__ == "aicad"


def test_exports():
    for name in ("build", "BuildResult", "Diagnostic", "CheckResult", "format_result",
                 "min_wall", "max_overhang", "no_interference", "fits", "check"):
        assert hasattr(aicad, name), name
        assert name in aicad.__all__, name
    assert aicad.fits is fits and aicad.max_overhang is max_overhang



def test_quantity_division_by_zero_in_build_is_a_structured_error():
    class Zero(Part):
        def build(self):
            self.body = Box(10 * mm / 0, 10 * mm, 10 * mm)  # marker: zero-division

    result = build(Zero())
    [d] = result.diagnostics
    assert (d.level, d.code, d.path) == ("error", "bad-arithmetic", "zero")
    assert d.message == "cannot divide 10mm by 0"
    assert d.source == f"{HERE}:{line_of('marker: zero-division')}"


def test_nan_and_inf_render_as_null():
    nan, inf = float("nan"), float("inf")
    d = Diagnostic("warning", "thin-wall", "a", "m", measured=nan, expected=[inf, -inf], location=(nan, 0.0, inf))
    c = CheckResult("c", "a", "fail", "m", measured={"x": nan}, expected=inf)
    assert d.to_dict()["measured"] is None and d.to_dict()["expected"] == [None, None]
    assert d.to_dict()["location"] == [None, 0.0, None]
    assert c.to_dict()["measured"] == {"x": None} and c.to_dict()["expected"] is None
    json.dumps(d.to_dict(), allow_nan=False)
    json.dumps(c.to_dict(), allow_nan=False)


def test_a_lint_error_does_not_drop_the_checks(monkeypatch):
    def broken_lint(built, profile, kept):
        raise AicadError("lint blew up", code="bad-profile")

    monkeypatch.setattr("aicad._build.lint", broken_lint)
    result = build(Failing())
    assert [c.name for c in result.checks] == ["screw reach"]
    assert [(d.code, d.message) for d in result.diagnostics] == [("bad-profile", "lint blew up")]


def test_a_checks_error_does_not_drop_the_lints(monkeypatch):
    def broken_checks(built, profile, on_error=None, select=None, store=None, **run):
        raise AicadError("checks blew up", code="bad-check")

    monkeypatch.setattr("aicad._build.run_checks", broken_checks)
    result = build(Plate())
    assert [d.code for d in result.diagnostics] == ["thin-wall", "bad-check"]


def test_a_user_error_in_checks_carries_the_user_code_error_code():
    class Oops(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

        def checks(self):
            raise KeyError("lid")

    (r,) = build(Oops()).checks
    assert (r.name, r.code, r.message) == ("checks", "user-code-error", "KeyError: 'lid'")


def test_rebuilding_with_another_profile_rerecords_the_part():
    from aicad import M3, Holes, clearance

    class Drilled(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 5 * mm)
            self.hole = Holes(clearance(M3)).through(self.body.top)

    def hole_d(result):
        from aicad.kernel.faces import bounds

        (wall,) = result.built.faces(result.built.part.hole.wall)
        x0, _, _, x1, _, _ = bounds(wall.face)
        return x1 - x0

    part = Drilled()
    tight = Profile(fits={"clearance": 0 * mm, "close": 0 * mm, "press": 0 * mm})
    loose = Profile(fits={"clearance": 1 * mm, "close": 0 * mm, "press": 0 * mm})
    assert hole_d(build(part, tight)) == pytest.approx(3.4)
    assert hole_d(build(part, loose)) == pytest.approx(4.4)
    assert hole_d(build(part, loose)) == pytest.approx(4.4)  # same profile: kept
