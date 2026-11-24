"""Check filters (2026-10-13): `aicad build --only cables_ok,turns --skip reach`, `aicad test --only ...` and the MCP
`build` tool's `only` and `skip` run only the checks and card rules whose names start with one of `only` and none of
`skip` (`aicad.checks.CheckFilter`), once every part's `checks()` has declared. A design agent wiring cables waited 3 to
7 minutes a build for its cable rules; on the router `reach` alone is 57s of an 88s build.

A filtered build is partial and never reads as a pass: its counts line says `N of M checks run (--only x)`, its status
is `partial` (or `FAILED`), never `ok`; its JSON's `ok` is false with `"partial": {"only", "skip", "run", "of",
"passed"}`; `aicad build` and `aicad test` exit 3 when what ran passed (1 when it failed), and `aicad test` with a
filter is never ok. A prefix that starts no check's name is refused (`unknown-check`, no check run), listing the
prefixes the model's check names start with."""
import json
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import Assembly, Box, Part, build, check, gap, min_wall, mm
from aicad.actions import ACTIONS, run_tests, validate
from aicad.cache import BuildCache
from aicad.checks import CheckFilter, name_prefix
from aicad.cli import PARTIAL_EXIT, main
from aicad.client import WorkerError
from aicad.diagnostics import format_result
from aicad.errors import AicadError
from aicad.project import build_file
from aicad.replies import build_summary
from tests.cards.test_rules_run import PAD_NAME, PATTERN_NAME, plate

KIT = """from aicad import Box, Length, Part, check, min_wall, mm


class Kit(Part):
    slack: Length = 3 * mm

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)

    def checks(self):
        yield min_wall()
        yield check("cables_ok route", True)
        yield check("cables_ok slack", self.slack >= 2 * mm, measured=self.slack, expected=">= 2mm")
        yield check("reach board", True)
"""

PLATE = """from aicad import Box, Part, check, mm


class Plate(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 3 * mm)

    def checks(self):
        yield check("width at least 10mm", True)
"""


class Kit(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)

    def checks(self):
        yield min_wall()
        yield check("cables_ok route", True)
        yield check("cables_ok slack", False, measured=1 * mm, expected=">= 2mm")
        yield check("reach board", True)
        yield check("turns x", True)


NAMES = ["min_wall", "cables_ok route", "cables_ok slack", "reach board", "turns x"]


class Block(Part):
    def build(self):
        self.box = Box(10 * mm, 10 * mm, 10 * mm)
        self.port("right", self.box.right)
        self.port("left", self.box.left)


class Pair(Assembly):
    """Two blocks whose facing ports only a gap check uses."""

    def build(self):
        self.a = Block().at(0 * mm, 0 * mm)
        self.b = Block().at(14 * mm, 0 * mm)

    def checks(self):
        yield gap(self.a.right, self.b.left, at_least=2 * mm)
        yield check("reach nothing", True)


class Slab(Part):
    def build(self):
        self.plate = Box(20 * mm, 20 * mm, 4 * mm)
        self.port("top", self.plate.top)
        self.port("bottom", self.plate.bottom)


class Shelf(Assembly):
    """Two slabs 6mm apart, both exported: a check of the assembly placing it names them through it."""

    def build(self):
        self.low = Slab()
        self.high = Slab().at(0 * mm, 0 * mm, 10 * mm)
        self.port("low", self.low)
        self.port("high", self.high)


class Outer(Assembly):
    def build(self):
        self.shelf = Shelf().at(0 * mm, 0 * mm, 30 * mm)

    def checks(self):
        yield gap(self.shelf.low.top, self.shelf.high.bottom, at_least=5 * mm, at_most=7 * mm)
        yield check("reach nothing", True)


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "kit.py").write_text(KIT)
    (root / "parts" / "plate.py").write_text(PLATE)
    monkeypatch.chdir(root)
    return root


def _run(capsys, *argv) -> tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().out


def _names(result) -> list[str]:
    return [c.name for c in result.checks]


# --- the filter ---------------------------------------------------------------------------------------------------


def test_a_filter_is_its_prefixes_from_a_comma_list_or_a_list():
    assert CheckFilter.of() is None and CheckFilter.of("", []) is None
    assert CheckFilter.of("cables_ok, turns") == CheckFilter(("cables_ok", "turns"))
    assert CheckFilter.of(["reach", " reach "], "turns") == CheckFilter(("reach",), ("turns",))
    assert CheckFilter.of(skip="reach").text() == "--skip reach"
    assert CheckFilter.of("a,b", "c").text() == "--only a,b --skip c"


@pytest.mark.parametrize("only", [[""], ["a", " "], "a,,b", [3], 3])
def test_an_empty_prefix_or_one_that_is_not_text_is_bad_check_args(only):
    with pytest.raises(AicadError) as info:
        CheckFilter.of(only)
    assert info.value.code == "bad-check-args"
    assert info.value.message.startswith('only= takes check-name prefixes, a comma-separated string or a list of '
                                         'non-empty strings, e.g. only="cables_ok,turns"; got ')
    assert "!r" not in info.value.message


def test_a_name_is_kept_when_it_starts_with_an_only_prefix_and_no_skip_prefix():
    f = CheckFilter(("cables_ok", "reach"), ("reach(tray",))
    assert [n for n in ["cables_ok route", "cables_okay", "reach(board)", "reach(tray.screws)", "Cables_ok x", "turns"]
            if f.wants(n)] == ["cables_ok route", "cables_okay", "reach(board)"]
    assert CheckFilter((), ("reach",)).wants("turns(plate)") and not CheckFilter((), ("reach",)).wants("reach(x)")


@pytest.mark.parametrize("name, prefix", [
    ("reach(tray.screws)", "reach"), ("holes: under seat", "holes"), ("drives(motor): speed", "drives"),
    ("toycard T 60: the pad is at most 60mm wide", "toycard"), ("min_wall on lid", "min_wall"),
    ("fits the printer bed", "fits"), ("feet_ok", "feet_ok"), ("(odd)", "(odd)"),
])
def test_the_prefix_a_refusal_lists_is_the_word_a_name_starts_with(name, prefix):
    assert name_prefix(name) == prefix


def test_a_refusal_names_each_unknown_prefix_and_the_prefixes_the_names_start_with():
    names = ["reach(a)", "reach(b)", "holes: under seat", "turns(plate)"]
    assert CheckFilter(("reach",), ("holes",)).refusal(names, "router") is None
    assert CheckFilter(("cables_ok",)).refusal(names, "router") == (
        "--only cables_ok matches no check of router, whose check names start with: holes (1), reach (2), turns (1); "
        "give one of those prefixes (a build's --checks, MCP checks=\"all\", lists every check's full name)")
    said = CheckFilter(("cables_ok", "reach", "x"), ("reahc",)).refusal(names, "router")
    assert said.startswith("--only cables_ok, --only x and --skip reahc match no check of router, whose ")
    assert CheckFilter(("x",)).refusal([], "kit") == (
        "--only x matches no check of kit: it has no checks or card rules; build without --only and --skip")


# --- the build ----------------------------------------------------------------------------------------------------


def test_only_runs_the_checks_it_names_and_says_the_build_is_partial():
    result = build(Kit(), only="reach,turns")
    assert _names(result) == ["reach board", "turns x"]
    assert (result.partial.run, result.partial.of) == (2, 5)
    assert result.passed and not result.ok  # what ran passed; a partial build is never ok
    assert format_result(result) == "partial — 2 of 5 checks run (--only reach,turns), 2 checks passed at fast"
    reply = result.to_dict()
    assert reply["ok"] is False and "checked" not in reply
    assert reply["partial"] == {"only": ["reach", "turns"], "skip": [], "run": 2, "of": 5, "passed": True}
    assert build_summary(reply) == {"ok": False, "errors": 0, "warnings": 0, "failed_checks": 0, "level": "fast",
                                    "partial": reply["partial"]}


def test_a_failure_among_the_checks_run_fails_the_partial_build():
    result = build(Kit(), only=["cables_ok"])
    assert _names(result) == ["cables_ok route", "cables_ok slack"]
    assert not result.passed and not result.ok
    assert format_result(result).splitlines()[0] == ("FAILED — 2 of 5 checks run (--only cables_ok), 1 check passed at "
                                                     "fast, 1 failed")
    assert result.to_dict()["partial"]["passed"] is False


def test_skip_runs_all_but_the_checks_it_names_and_narrows_only():
    assert _names(build(Kit(), skip="cables_ok,min")) == ["reach board", "turns x"]
    result = build(Kit(), only="cables_ok,reach", skip="cables_ok slack")
    assert _names(result) == ["cables_ok route", "reach board"]
    assert format_result(result) == ("partial — 2 of 5 checks run (--only cables_ok,reach --skip cables_ok slack), "
                                     "2 checks passed at fast")


def test_a_check_run_in_a_partial_build_is_the_same_as_in_the_full_build():
    full = {c.name: c for c in build(Kit()).checks}
    assert [full[c.name] for c in build(Kit(), only="cables_ok,min_wall").checks] == [
        full["min_wall"], full["cables_ok route"], full["cables_ok slack"]]


def test_an_unknown_prefix_refuses_the_checks_and_lists_the_prefixes():
    result = build(Kit(), only="cables_ok,typo", skip="zz")
    assert result.checks == [] and not result.checked and result.partial is None and not result.ok
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert (error.code, error.path) == ("unknown-check", "kit")
    assert error.message == (
        "--only typo and --skip zz match no check of kit, whose check names start with: cables_ok (2), min_wall (1), "
        "reach (1), turns (1); give one of those prefixes (a build's --checks, MCP checks=\"all\", lists every "
        "check's full name)")
    assert format_result(result).splitlines()[0] == "FAILED — 1 error (unknown-check), checks not run"


def test_refuse_unknown_false_keeps_a_prefix_that_starts_no_name():
    result = build(Kit(), only="typo", refuse_unknown=False)
    assert result.checks == [] and result.checked and (result.partial.run, result.partial.of) == (0, 5)
    assert result.partial.names == tuple(NAMES)
    assert format_result(result) == "partial — 0 of 5 checks run (--only typo), 0 checks passed at fast"


def test_card_rules_are_kept_or_skipped_by_their_names_too():
    result = build(plate(), only="toycard T 60: the pad,toycard T 60: four")
    assert _names(result) == [PAD_NAME, PATTERN_NAME] and (result.partial.run, result.partial.of) == (2, 3)
    assert build(plate(), skip="toycard").checks == []
    refused = build(plate(), only="pad")
    assert "whose check names start with: toycard (3);" in refused.diagnostics[-1].message


def test_a_check_of_an_exported_part_is_chosen_by_the_name_its_row_shows():
    """A1 names a part below a direct child by its path from the checking part (`short_name`): the filter reads
    the names as the build's rows show them, so they are made where the checks run (review: they were made after,
    `gap(low.top, high.bottom)`, and `only="gap(shelf"` was refused)."""
    [shown] = [c.name for c in build(Outer()).checks if c.name.startswith("gap")]
    assert shown == "gap(shelf.low.top, shelf.high.bottom)"
    result = build(Outer(), only="gap(shelf")
    assert _names(result) == [shown] and (result.partial.run, result.partial.of) == (1, 2)
    assert shown in result.partial.names
    skipped = build(Outer(), skip="gap(shelf.low")
    assert _names(skipped) == ["reach nothing"] and (skipped.partial.run, skipped.partial.of) == (1, 2)
    refused = build(Outer(), only="gap(low")
    assert "whose check names start with: build_order (1), gap (1), reach (1);" in refused.diagnostics[-1].message


def test_a_failed_checks_is_reported_whatever_the_filter_keeps():
    class Oops(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

        def checks(self):
            yield check("reach a", True)
            raise KeyError("lid")

    result = build(Oops(), only="reach")
    assert [(c.name, c.status) for c in result.checks] == [("reach a", "pass"), ("checks", "fail")]
    assert (result.partial.run, result.partial.of) == (2, 2)
    assert format_result(result).splitlines()[0] == ("FAILED — 2 of 2 checks run (--only reach), 1 check passed at fast, "
                                                     "1 failed")


def test_a_partial_build_calls_no_port_or_allow_unused():
    """A skipped gap check would use its ends, and a skipped check's warning an allow: neither is known."""
    def unused(result) -> set[str]:
        return {d.path for d in result.diagnostics if d.code in ("unused-port", "unused-allow")}

    assert unused(build(Pair())) == {"pair.a.left", "pair.b.right"}
    assert unused(build(Pair(), skip="gap")) == set() and unused(build(Pair(), only="gap")) == set()


def test_the_checks_stage_is_reported_as_each_part_declares_and_again_as_its_kept_checks_run():
    """A crash or a timeout is worded by the last stage reported: `checks()` declaring is the `checks` stage too."""
    from aicad.core.part import on_stage

    def stages(**kwargs) -> list[tuple[str, str]]:
        seen = []
        token = on_stage.set(lambda stage, part: seen.append((stage, part.path)))
        try:
            build(Pair(), **kwargs)
        finally:
            on_stage.reset(token)
        return [s for s in seen if s[0] == "checks"]

    each = [("checks", "pair"), ("checks", "pair.a"), ("checks", "pair.b")]
    assert stages() == each
    assert stages(only="reach") == each + each


def test_without_checks_the_filter_is_ignored():
    result = build(Kit(), checks=False, only="typo")
    assert result.checks == [] and not result.checked and result.partial is None and result.ok


def test_a_partial_build_neither_replays_nor_stores_the_verdicts(project):
    cache = BuildCache.for_root(project)
    full = build_file("parts/kit.py", root=project, cache=cache)
    entries = cache.memory_entries
    partial = build_file("parts/kit.py", root=project, cache=cache, only="reach")
    assert _names(partial) == ["reach board"] and partial.cache["misses"] == []  # the geometry is cached
    assert cache.memory_entries == entries  # nothing stored for the partial build
    again = build_file("parts/kit.py", root=project, cache=cache)
    assert _names(again) == _names(full) and again.ok and again.partial is None


# --- fuzz: what a filter runs ---------------------------------------------------------------------------------------

PREFIXES = st.lists(st.sampled_from(["c", "cables_ok", "cables_ok s", "Cables", "min", "min_wall", "reach", "r",
                                     "turns x", "t", "zz", "x", "gap", "gap(shelf", "gap(shelf.low", "gap(low"]),
                    max_size=3)
FULL = {}  # each model's full build, built once


@given(model=st.sampled_from([Kit, Outer]), only=PREFIXES, skip=PREFIXES)
def test_fuzz_a_filtered_build_runs_exactly_the_kept_checks_as_the_full_build_does(model, only, skip):
    """Of a part's own checks (Kit) and of an exported part's (Outer, A1 naming): the names the filter reads are the
    names the full build's rows show."""
    whole = FULL.setdefault(model, build(model()))
    full = whole.checks
    chosen = CheckFilter.of(only, skip)
    result = build(model(), only=only, skip=skip, refuse_unknown=False)
    if chosen is None:
        assert result.partial is None and result.checks == full
        return
    kept = [c for c in full if chosen.wants(c.name)]
    assert result.checks == kept
    assert (result.partial.run, result.partial.of) == (len(kept), len(full))
    # every declared check's name, so `aicad test --only` knows one heavier than the level (check levels): the full
    # build's rows, and the checks it lists above its level (an assembly's default build_order, heavy alone)
    heavier = {a.name for a in whole.above}
    assert tuple(n for n in result.partial.names if n not in heavier) == tuple(c.name for c in full)
    assert set(result.partial.names) - {c.name for c in full} == heavier
    assert not result.ok and not format_result(result).startswith("ok")  # never reads as a pass
    strict = build(model(), only=only, skip=skip)
    unknown = chosen.unknown([c.name for c in full])
    assert (strict.checks == [] and not strict.checked) if unknown else strict.checks == kept
    assert any(d.code == "unknown-check" for d in strict.diagnostics) == bool(unknown)


# --- the CLI ------------------------------------------------------------------------------------------------------


def test_aicad_build_only_is_partial_and_exits_3_when_what_ran_passed(project, capsys):
    code, out = _run(capsys, "build", "parts/kit.py", "--only", "reach", "--only", "min_wall", "--no-skills")
    assert code == PARTIAL_EXIT == 3
    assert out.splitlines()[1] == "partial — 2 of 4 checks run (--only reach,min_wall), 2 checks passed at fast"
    code, out = _run(capsys, "build", "parts/kit.py", "--skip", "min", "--checks", "--no-skills")
    assert code == 3
    assert [row.split("  pass  ")[1].split("  ")[0] for row in out.splitlines()[2:]] == [
        "cables_ok route", "cables_ok slack", "reach board"]


def test_aicad_build_only_exits_1_when_what_ran_failed(project, capsys):
    code, out = _run(capsys, "build", "parts/kit.py", "--only", "cables_ok", "-o", "slack=1mm", "--no-skills")
    assert code == 1
    assert out.splitlines()[1] == "FAILED — 2 of 4 checks run (--only cables_ok), 1 check passed at fast, 1 failed"


def test_aicad_build_json_says_partial_and_not_ok(project, capsys):
    code, out = _run(capsys, "build", "parts/kit.py", "--only", "cables_ok", "--json")
    reply = json.loads(out)
    assert code == 3 and reply["ok"] is False
    assert reply["partial"] == {"only": ["cables_ok"], "skip": [], "run": 2, "of": 4, "passed": True}


def test_aicad_build_refuses_an_unknown_prefix(project, capsys):
    code, out = _run(capsys, "build", "parts/kit.py", "--only", "cable_ok", "--no-skills")
    assert code == 1
    lines = out.splitlines()
    assert lines[1] == "FAILED — 1 error (unknown-check), checks not run"
    assert lines[2].endswith("kit  error  unknown-check  --only cable_ok matches no check of kit, whose check names "
                             "start with: cables_ok (2), min_wall (1), reach (1); give one of those prefixes (a "
                             "build's --checks, MCP checks=\"all\", lists every check's full name)")


@pytest.mark.parametrize("argv", [["--only", ",reach"], ["--skip", ""], ["--only", "reach,"]])
def test_an_empty_prefix_is_a_usage_error(project, capsys, argv):
    with pytest.raises(SystemExit) as info:
        main(["build", "parts/kit.py", *argv])
    assert info.value.code == 2
    assert "expected check-name prefixes separated by commas, e.g. cables_ok,turns" in capsys.readouterr().err


def test_aicad_test_with_a_filter_is_never_ok(project, capsys):
    code, out = _run(capsys, "test", "--only", "cables_ok")
    assert code == 3
    assert out.splitlines() == [
        "parts/kit.py  partial — 2 of 4 checks run (--only cables_ok), 2 checks passed at fast",
        "parts/plate.py  partial — 0 of 1 check run (--only cables_ok), 0 checks passed at fast",
        "partial — 2 of 5 checks run (--only cables_ok) in 2 parts, all passed: not a pass of the project (aicad "
        "test without --only and --skip runs every check)",
    ]
    reply = json.loads(_run(capsys, "test", "--only", "cables_ok", "--json")[1])
    assert reply["ok"] is False and not any(p["ok"] for p in reply["parts"])
    assert reply["partial"] == {"only": ["cables_ok"], "skip": [], "run": 2, "of": 5, "passed": True}
    assert _run(capsys, "test")[0] == 0  # without a filter, unchanged


def test_aicad_test_with_a_filter_fails_on_a_failed_check(project, capsys):
    (project / "parts" / "kit.py").write_text(KIT.replace("slack: Length = 3 * mm", "slack: Length = 1 * mm"))
    code, out = _run(capsys, "test", "--skip", "min_wall")
    assert code == 1
    assert out.splitlines()[-1] == "FAILED — 1 of 2 parts failed, 4 of 5 checks run (--skip min_wall)"
    assert "  parts/kit.py:13  kit  FAIL  cables_ok slack  measured 1mm, expected >= 2mm" in out.splitlines()


def test_aicad_test_refuses_a_prefix_no_part_file_has(project, capsys):
    code, out = _run(capsys, "test", "--only", "width,nothere")
    assert code == 1
    assert out.strip() == (
        "error: unknown-check: --only nothere matches no check of the part files in parts/, whose check names start "
        "with: cables_ok (2), min_wall (1), reach (1), width (1); give one of those prefixes (a build's --checks, MCP "
        "checks=\"all\", lists every check's full name)")


def test_run_tests_sums_the_files_partial_builds(project):
    out = run_tests(project, only=["width"])
    assert [p["result"]["partial"]["run"] for p in out["parts"]] == [0, 1]
    assert out["partial"] == {"only": ["width"], "skip": [], "run": 1, "of": 5, "passed": True} and not out["ok"]


# --- the actions, the trace and the MCP server ---------------------------------------------------------------------


@pytest.mark.parametrize("value", ["reach", [""], [" "], [3]])
def test_the_build_and_test_actions_take_a_list_of_prefixes(value):
    for name, request in (("build", {"target": "parts/kit.py"}), ("test", {"dir": "."})):
        with pytest.raises(WorkerError, match="only must be a list of check-name prefixes"):
            validate(name, ACTIONS[name], {**request, "only": value})
        assert validate(name, ACTIONS[name], {**request, "skip": ["reach"]})["skip"] == ["reach"]


def test_the_trace_reads_a_partial_build_as_the_cli_exits(project, tmp_path, monkeypatch):
    from aicad import trace

    log = tmp_path / "trace.jsonl"
    monkeypatch.setenv(trace.ENV, str(log))
    assert main(["build", "parts/kit.py", "--only", "reach"]) == 3
    assert main(["test", "--only", "reach"]) == 3
    build_record, test_record = [json.loads(line) for line in log.read_text().splitlines()]
    assert (build_record["ok"], build_record["exit"]) == (False, 3)
    assert build_record["partial"] == {"only": ["reach"], "skip": [], "run": 1, "of": 4, "passed": True}
    assert (test_record["exit"], test_record["partial"]["of"]) == (3, 5)
    assert trace.exit_code("build", {"ok": False, "partial": {"passed": False}}, {}) == 1
    assert trace.exit_code("test", None, {"ok": False, "partial": {"passed": True}}) == 3


def test_a_partial_build_counts_only_what_it_ran_as_a_regression():
    from evals.metrics import regressions

    def rec(digest, ok, partial=None, passed=(), failed=()):
        return {"command": "build", "target": "parts/kit.py", "source_hash": digest, "ok": ok, "partial": partial,
                "checks": {"passed": list(passed), "failed": list(failed)}}

    assert regressions([rec("a", True), rec("b", False, {"passed": True})]) == (0, 1)
    assert regressions([rec("a", True), rec("b", False, {"passed": False})]) == (1, 1)
    # a partial pass never makes a failing target ok, so the next failure is no regression (review)
    assert regressions([rec("a", False), rec("b", False, {"passed": True}), rec("c", False)]) == (0, 2)
    # the checks it left out keep having passed (the target failing on another): one of them failing later regressed
    assert regressions([rec("a", False, passed=["k: x", "k: y"], failed=["k: z"]),
                        rec("b", False, {"passed": True}, passed=["k: x"]),
                        rec("c", False, passed=["k: x"], failed=["k: y", "k: z"])]) == (1, 2)


@pytest.fixture(scope="module")
def tools():
    pytest.importorskip("mcp")
    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    client = WorkerClient(timeout=120)
    yield AicadTools(client)
    client.close()


def _call(tool, **params):
    import anyio

    return anyio.run(lambda: tool(**params))


def test_the_mcp_build_takes_only_and_skip(tools, project, capsys):
    result = _call(tools.build, file="parts/kit.py", only="cables_ok, reach", skip=["cables_ok slack"], skills=False)
    assert not result.is_error
    reply = result.structured_content
    assert reply["ok"] is False and reply["build"]["partial"] == reply["partial"] == {
        "only": ["cables_ok", "reach"], "skip": ["cables_ok slack"], "run": 2, "of": 4, "passed": True}
    text = result.content[0].text.splitlines()
    assert text[0] == ("build partial — 2 of 4 checks run (--only cables_ok,reach --skip cables_ok slack), 2 checks passed "
                       "at fast")
    expected = json.loads(_run(capsys, "build", "parts/kit.py", "--only", "cables_ok,reach", "--skip", "cables_ok slack",
                               "--json")[1])
    assert [c["name"] for c in reply["checks"]] == [c["name"] for c in expected["checks"]]


def test_the_mcp_build_flags_an_unknown_prefix_or_an_empty_one_as_the_requests(tools, project):
    result = _call(tools.build, file="parts/kit.py", only="typo")
    assert result.is_error and result.structured_content["diagnostics"][0]["code"] == "unknown-check"
    result = _call(tools.build, file="parts/kit.py", skip="reach,")
    assert result.is_error and result.structured_content["error"]["code"] == "bad-request"


# --- probe FINDINGS quick fix 2: a slow build names its slowest check groups and the prefix to skip -----------------------


def _timed_result(seconds, timings):
    from aicad._build import BuildResult
    from aicad.checks import CheckResult

    checks = [CheckResult(name, "m", "pass", "passed", seconds=s) for name, s in timings]
    return BuildResult(None, [], checks, seconds=seconds)


SLOW = [("turns(a, b)", 100.0), ("turns(c)", 20.4), ("cables_ok(x)", 25.2), ("reach(y)", 1.4), ("gap(p, q)", 0.2)]


def test_a_build_over_a_minute_names_its_slowest_check_groups_and_the_prefix_to_skip():
    """Five probes built their own way to run some checks; --only and --skip landed after them. A build over 60s says,
    on the line after its counts, which groups took the time and the --skip that iterates without them."""
    result = _timed_result(150.0, SLOW)
    lines = format_result(result).splitlines()
    assert lines[1] == "slowest: turns 120s, cables_ok 25s, reach 1s: aicad build --skip turns to iterate", lines
    assert result.to_dict()["slowest"] == {
        "seconds": 150.0, "groups": [{"prefix": "turns", "seconds": 120.4}, {"prefix": "cables_ok", "seconds": 25.2},
                                     {"prefix": "reach", "seconds": 1.4}],
        "hint": "slowest: turns 120s, cables_ok 25s, reach 1s: aicad build --skip turns to iterate"}


def test_a_fast_build_names_its_slowest_check_over_a_minute_with_runs_at():
    """Check levels §3: the hint names the slowest check over 60s at fast, not the first in tree order."""
    from dataclasses import replace

    result = replace(_timed_result(300.0, [("cables_ok(x)", 70.0), ("turns(a, b)", 130.0), ("gap(p, q)", 0.2)]),
                     level="fast")
    assert result.slowest["hint"].endswith("; turns(a, b) took 130s at fast: runs_at=\"heavy\" on its declaration "
                                           "runs it only at --level heavy"), result.slowest["hint"]


def test_a_quick_build_says_nothing_of_its_timings():
    result = _timed_result(59.0, SLOW)
    assert "slowest" not in format_result(result) and "slowest" not in result.to_dict()


class Timed(Part):
    def build(self):
        self.body = Box(5 * mm, 5 * mm, 5 * mm)

    def checks(self):
        yield check("fine", True)


def test_a_build_times_itself_and_each_check():
    result = build(Timed())
    assert result.seconds is not None and result.seconds > 0
    assert result.checks[0].seconds is not None and result.checks[0].seconds >= 0
    assert "seconds" not in result.checks[0].to_dict()
