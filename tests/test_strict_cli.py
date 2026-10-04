"""`aicad test --strict` (1e Task 9): each part rebuilt under ±10% of its
Length and Angle params, and `check-never-fails` for a check that passed
every time; the CLI, its JSON, the worker action's params, the MCP `test`
tool, and the code's place among the advisory ones. The projects are
written here, small, so the rebuilds stay fast."""
import json
from pathlib import Path

import pytest

import aicad
from aicad import Box, Part, mm
from aicad.actions import ACTIONS, on_test_file, run, run_tests, validate
from aicad.cli import main
from aicad.client import WorkerError
from aicad.diagnostics import ADVISORY, ALLOWABLE, STOPPING

PART = '''"""A plate with a good check, a constant one and one with margin."""
from aicad import Box, Length, Part, check, mm


class Plate(Part):
    width: Length = 40 * mm
    depth: Length = 30 * mm

    def build(self):
        self.base = Box(self.width, self.depth, 4 * mm)

    def checks(self):
        yield check("width is the user's 40mm", self.width == 40 * mm, measured=self.width, expected="40mm")
        yield check("width equals itself", self.width == self.width)
        yield check("depth under 100mm", self.depth < 100 * mm, measured=self.depth, expected="< 100mm")
'''

# depth 27mm (its -10%) makes the box -1mm deep: that rebuild fails (invalid-size) and judges nothing
SLAB = '''"""A slab whose depth leaves 2mm after the 28mm it loses."""
from aicad import Box, Length, Part, check, mm


class Slab(Part):
    depth: Length = 30 * mm

    def build(self):
        self.base = Box(10 * mm, self.depth - 28 * mm, 4 * mm)

    def checks(self):
        yield check("depth under 100mm", self.depth < 100 * mm, measured=self.depth, expected="< 100mm")
'''

# the slab's check reading its depth through a local name: it names no param, so its scope rules
SLAB_LOCAL = SLAB.replace(
    '        yield check("depth under 100mm", self.depth < 100 * mm, measured=self.depth, expected="< 100mm")',
    '        depth = self.depth\n'
    '        yield check("depth under 100mm", depth < 100 * mm, measured=depth, expected="< 100mm")')

# the slab with a width its check also names: under a cap of 1, depth is tried (and does not build), width never
SLAB_WIDE = '''"""A slab whose check names its depth, which does not build at -10%, and its width."""
from aicad import Box, Length, Part, check, mm


class Slab(Part):
    depth: Length = 30 * mm
    width: Length = 10 * mm

    def build(self):
        self.base = Box(self.width, self.depth - 28 * mm, 4 * mm)

    def checks(self):
        yield check("slab under 100mm", self.depth < 100 * mm and self.width < 100 * mm, measured=self.depth)
'''

BARE = '''"""A block with no checks."""
from aicad import Box, Length, Part, mm


class Bare(Part):
    size: Length = 10 * mm

    def build(self):
        self.base = Box(self.size, self.size, self.size)
'''

# all its checks fail: nothing to judge, so nothing is rebuilt
FAILING = '''"""A plate whose only check fails."""
from aicad import Box, Length, Part, check, mm


class Failing(Part):
    width: Length = 40 * mm

    def build(self):
        self.base = Box(self.width, 4 * mm, 4 * mm)

    def checks(self):
        yield check("width is 50mm", self.width == 50 * mm, measured=self.width, expected="50mm")
'''

# a check whose measured value is a number, never a param: constant under every rebuild
TAG = '''"""A tag with a check that compares a number with itself."""
from aicad import Box, Length, Part, check, mm


class Tag(Part):
    width: Length = 40 * mm

    def build(self):
        self.base = Box(self.width, 10 * mm, 2 * mm)

    def checks(self):
        yield check("the stop is 40mm", 40 * mm == 40 * mm, measured=40 * mm, expected="40mm")
'''

# an assembly: the root's check's scope is the case and its lid; the lid's is the lid
CASE = '''"""A case and its lid, each with a check that has margin and names no param in its call."""
from aicad import Assembly, Box, Length, Part, check, mm


class Lid(Part):
    thickness: Length = 3 * mm

    def build(self):
        self.plate = Box(20 * mm, 20 * mm, self.thickness)

    def checks(self):
        thickness = self.thickness
        yield check("lid under 10mm", thickness < 10 * mm, measured=thickness, expected="< 10mm")


class Case(Assembly):
    wall: Length = 2 * mm

    def build(self):
        self.lid = Lid().at(0 * mm, 0 * mm)

    def checks(self):
        wall = self.wall
        yield check("wall under 10mm", wall < 10 * mm, measured=wall, expected="< 10mm")


__main_part__ = Case
'''

# ten params; the checks read late ones
WIDE = '''"""A block with ten params, two checks reading the last two."""
from aicad import Box, Length, Part, check, mm


class Wide(Part):
    p1: Length = 20 * mm
    p2: Length = 20 * mm
    p3: Length = 20 * mm
    p4: Length = 20 * mm
    p5: Length = 20 * mm
    p6: Length = 20 * mm
    p7: Length = 20 * mm
    p8: Length = 20 * mm
    p9: Length = 20 * mm
    p10: Length = 20 * mm

    def build(self):
        self.base = Box(self.p1, self.p2, self.p3)

    def checks(self):
        yield check("p10 under 100mm", self.p10 < 100 * mm, measured=self.p10, expected="< 100mm")
        yield check("p9 under 100mm", self.p9 < 100 * mm, measured=self.p9, expected="< 100mm")
'''

# a check on a part with no param, under a root whose param moves
BOARD = '''"""A board with a peg that has no param."""
from aicad import Assembly, Box, Length, Part, check, mm


class Peg(Part):
    def build(self):
        self.body = Box(4 * mm, 4 * mm, 4 * mm)

    def checks(self):
        yield check("peg under 10mm", 4 * mm < 10 * mm, measured=4 * mm, expected="< 10mm")


class Board(Assembly):
    width: Length = 20 * mm

    def build(self):
        self.peg = Peg().at(0 * mm, 0 * mm)


__main_part__ = Board
'''

# the kit's guards (min_wall, no_interference) and a hand-written check
PAIR = '''"""Two blocks well apart, with the kit's guards and a check of the spacing."""
from aicad import Assembly, Box, Length, Part, check, min_wall, mm, no_interference


class Block(Part):
    size: Length = 10 * mm

    def build(self):
        self.box = Box(self.size, self.size, self.size)

    def checks(self):
        yield min_wall()


class Pair(Assembly):
    spacing: Length = 30 * mm

    def build(self):
        self.a = Block().at(0 * mm, 0 * mm)
        self.b = Block().at(self.spacing, 0 * mm)

    def checks(self):
        yield no_interference(self.a, self.b)
        yield check("spacing is 30mm", self.spacing == 30 * mm, measured=self.spacing, expected="30mm")


__main_part__ = Pair
'''

GUARDED = '''"""A block with only the kit's guard."""
from aicad import Box, Length, Part, min_wall, mm


class Guarded(Part):
    size: Length = 10 * mm

    def build(self):
        self.box = Box(self.size, self.size, self.size)

    def checks(self):
        yield min_wall()
'''

# a part pattern's param (one key for its instances) and an Angle param
RACK = '''"""Two posts on a tilted rack."""
from aicad import Angle, Assembly, Box, Length, Part, check, deg, mm


class Post(Part):
    height: Length = 20 * mm

    def build(self):
        self.body = Box(4 * mm, 4 * mm, self.height)

    def checks(self):
        yield check("post is 20mm", self.height == 20 * mm, measured=self.height, expected="20mm")


class Rack(Assembly):
    tilt: Angle = 30 * deg

    def build(self):
        self.posts = Post().at_each([(0 * mm, 0 * mm), (10 * mm, 0 * mm)])

    def checks(self):
        yield check("tilt is 30deg", self.tilt == 30 * deg, measured=self.tilt, expected="30deg")


__main_part__ = Rack
'''

PROJECT_TOML = '[project]\nprocess = "fdm"\nmaterial = "pla"\n'

def margin(path: str, name: str, n: int, keys: str) -> str:
    return (f"{path}: check '{name}' passed under all {n} perturbations (±10% of {keys}): it cannot fail as written; "
            "tighten it to the limit that matters, or say why it has that margin")


def constant(path: str, name: str, n: int) -> str:
    return (f"{path}: check '{name}' passed under all {n} perturbations and its measured value never changed: it "
            "reads no param (does it compare a param with itself?); compare the model with a number the user gave, "
            "or with a measure")


# 'width equals itself' has no measured value, so it is never constant: it gets the margin message
SAME = margin("plate", "width equals itself", 4, "plate.width, plate.depth")
MARGIN = margin("plate", "depth under 100mm", 4, "plate.width, plate.depth")
KEYS = {"rebuilds", "limit", "perturbed", "not_perturbed", "unbuilt", "not_judged", "checks", "diagnostics"}
CHECK_KEYS = {"name", "path", "source", "status", "constant", "uncovered", "reason", "failed_under"}


def write_project(root: Path, files: dict[str, str]) -> Path:
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text(PROJECT_TOML)
    for name, text in files.items():
        (root / "parts" / name).write_text(text)
    return root


@pytest.fixture
def plate(tmp_path, monkeypatch) -> Path:
    monkeypatch.delenv("AICAD_TRACE", raising=False)
    return write_project(tmp_path / "plate", {"plate.py": PART})


def cli(capsys, *argv) -> tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().out


def cli_json(capsys, *argv) -> tuple[int, dict]:
    code, out = cli(capsys, *argv, "--json")
    return code, json.loads(out)


def by_name(strict: dict) -> dict:
    return {c["name"]: c for c in strict["checks"]}


# --- the judgement ---------------------------------------------------------------------------------------


def test_strict_rebuilds_each_param_and_warns_the_checks_that_never_fail(plate, capsys):
    code, out = cli(capsys, "test", str(plate), "--strict")
    assert code == 0
    assert out.splitlines() == [
        "parts/plate.py  ok — 3 checks passed",
        "  strict: 2 of 3 checks never fail (4 rebuilds)",
        f"  parts/plate.py:14  plate  warning  check-never-fails  {SAME}",
        f"  parts/plate.py:15  plate  warning  check-never-fails  {MARGIN}",
        "ok — 1 part passed",
    ]


def test_strict_json_holds_every_key_and_each_check_s_status(plate, capsys):
    code, reply = cli_json(capsys, "test", str(plate), "--strict")
    assert code == 0 and reply["ok"] is True and reply["schema"] == 1
    (entry,) = reply["parts"]
    assert entry["ok"] is True
    strict = entry["strict"]
    assert set(strict) == KEYS
    assert (strict["rebuilds"], strict["limit"]) == (4, 24)
    assert strict["perturbed"] == ["plate.width=36mm", "plate.width=44mm", "plate.depth=27mm", "plate.depth=33mm"]
    assert (strict["not_perturbed"], strict["unbuilt"], strict["not_judged"]) == ([], [], 0)
    checks = by_name(strict)
    assert list(checks) == ["width is the user's 40mm", "width equals itself", "depth under 100mm"]
    for check in checks.values():
        assert set(check) == CHECK_KEYS
        assert (check["uncovered"], check["reason"]) == ([], None)
        assert check["path"] == "plate" and check["source"].startswith(str(plate / "parts" / "plate.py") + ":")
    good = checks["width is the user's 40mm"]
    assert (good["status"], good["constant"], good["failed_under"]) == (
        "fails-sometimes", False, ["plate.width=36mm", "plate.width=44mm"])
    same = checks["width equals itself"]
    assert (same["status"], same["constant"], same["failed_under"]) == ("never-fails", False, [])
    margin = checks["depth under 100mm"]
    assert (margin["status"], margin["constant"], margin["failed_under"]) == ("never-fails", False, [])
    warnings = strict["diagnostics"]
    assert [(d["level"], d["code"], d["path"]) for d in warnings] == [("warning", "check-never-fails", "plate")] * 2
    assert [d["message"] for d in warnings] == [SAME, MARGIN]
    assert [d["source"] for d in warnings] == [same["source"], margin["source"]]
    assert entry["result"]["ok"] is True  # the build itself is untouched


def test_the_cap_stops_the_rebuilds_and_names_the_params_not_reached(plate, capsys):
    """Under the cap only width moved. The plate had one of its params moved, so its checks are covered: one
    with no measured value is never constant; one that names `depth`, which never moved, is untested."""
    code, reply = cli_json(capsys, "test", str(plate), "--strict", "--strict-rebuilds", "2")
    strict = reply["parts"][0]["strict"]
    assert code == 0
    assert (strict["rebuilds"], strict["limit"]) == (2, 2)
    assert strict["perturbed"] == ["plate.width=36mm", "plate.width=44mm"]
    assert strict["not_perturbed"] == ["plate.depth"]
    checks = by_name(strict)
    assert checks["width is the user's 40mm"]["status"] == "fails-sometimes"
    same, depth = checks["width equals itself"], checks["depth under 100mm"]
    assert (same["status"], same["constant"], same["uncovered"]) == ("never-fails", False, [])
    assert (depth["status"], depth["constant"], depth["reason"]) == ("untested", False, "not perturbed: plate.depth")
    assert [d["message"] for d in strict["diagnostics"]] == [margin("plate", "width equals itself", 2, "plate.width")]
    code, out = cli(capsys, "test", str(plate), "--strict", "--strict-rebuilds", "2")
    assert out.splitlines()[1] == "  strict: 1 of 3 checks never fail (2 rebuilds; not perturbed: plate.depth)"


def test_a_check_no_rebuild_that_built_held_is_untested(tmp_path, monkeypatch):
    monkeypatch.delenv("AICAD_TRACE", raising=False)
    root = write_project(tmp_path / "p", {"slab.py": SLAB})
    strict = run_tests(root, strict=True, strict_rebuilds=1)["parts"][0]["strict"]
    assert (strict["rebuilds"], strict["unbuilt"]) == (1, ["slab.depth=27mm"])  # a box -1mm deep
    check = by_name(strict)["depth under 100mm"]
    assert (check["status"], check["constant"], check["failed_under"]) == ("untested", False, [])
    assert (check["uncovered"], check["reason"]) == ([], "no rebuild that built held it: slab.depth")  # tried
    assert strict["diagnostics"] == []


def test_a_check_naming_no_param_that_no_rebuild_held_is_untested_by_its_scope(tmp_path, monkeypatch):
    monkeypatch.delenv("AICAD_TRACE", raising=False)
    root = write_project(tmp_path / "p", {"slab.py": SLAB_LOCAL})
    strict = run_tests(root, strict=True, strict_rebuilds=1)["parts"][0]["strict"]
    assert strict["unbuilt"] == ["slab.depth=27mm"]
    check = by_name(strict)["depth under 100mm"]
    assert (check["status"], check["uncovered"], check["reason"]) == (
        "untested", ["slab"], "no rebuild that built held it")


def test_a_named_param_tried_but_never_held_and_one_never_tried_are_both_said(tmp_path, monkeypatch):
    monkeypatch.delenv("AICAD_TRACE", raising=False)
    root = write_project(tmp_path / "p", {"slab.py": SLAB_WIDE})
    strict = run_tests(root, strict=True, strict_rebuilds=1)["parts"][0]["strict"]
    assert (strict["perturbed"], strict["unbuilt"]) == (["slab.depth=27mm"], ["slab.depth=27mm"])
    check = by_name(strict)["slab under 100mm"]
    assert (check["status"], check["reason"]) == (
        "untested", "no rebuild that built held it: slab.depth; not perturbed: slab.width")


def test_a_check_with_no_measured_value_that_reads_a_covered_param_is_never_fails_not_constant(plate):
    strict = run_tests(plate, strict=True)["parts"][0]["strict"]
    same = by_name(strict)["width equals itself"]
    assert (same["status"], same["constant"], same["uncovered"]) == ("never-fails", False, [])
    assert SAME in [d["message"] for d in strict["diagnostics"]]


def test_a_measured_value_that_never_changes_over_full_coverage_is_constant(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("AICAD_TRACE", raising=False)
    root = write_project(tmp_path / "p", {"tag.py": TAG})
    code, reply = cli_json(capsys, "test", str(root), "--strict")
    strict = reply["parts"][0]["strict"]
    stop = by_name(strict)["the stop is 40mm"]
    assert code == 0
    assert (stop["status"], stop["constant"], stop["uncovered"]) == ("never-fails", True, [])
    assert [d["message"] for d in strict["diagnostics"]] == [constant("tag", "the stop is 40mm", 2)]


def test_a_check_whose_scope_has_a_part_no_rebuild_reached_is_untested(tmp_path, monkeypatch, capsys):
    """Neither check names a param, so their scopes rule: the case's is the case and its lid, the lid's the lid.
    The cap of 2 moves only the case's wall, so the lid is not covered, and both checks are untested and name
    it (the case's check only because its scope holds the part under it)."""
    monkeypatch.delenv("AICAD_TRACE", raising=False)
    root = write_project(tmp_path / "p", {"case.py": CASE})
    code, reply = cli_json(capsys, "test", str(root), "--strict", "--strict-rebuilds", "2")
    strict = reply["parts"][0]["strict"]
    assert code == 0
    assert strict["perturbed"] == ["case.wall=1.8mm", "case.wall=2.2mm"]
    assert strict["not_perturbed"] == ["case.lid.thickness"]
    checks = by_name(strict)
    for name, path in (("wall under 10mm", "case"), ("lid under 10mm", "case.lid")):
        assert (checks[name]["path"], checks[name]["status"], checks[name]["constant"]) == (path, "untested", False)
        assert (checks[name]["uncovered"], checks[name]["reason"]) == (["case.lid"], "not covered: case.lid")
    assert strict["diagnostics"] == []
    reply = cli_json(capsys, "test", str(root), "--strict")[1]  # every part reached: both are covered
    strict = reply["parts"][0]["strict"]
    assert [(c["status"], c["uncovered"]) for c in strict["checks"]] == [("never-fails", [])] * 2
    assert [d["message"] for d in strict["diagnostics"]] == [
        margin("case", "wall under 10mm", 4, "case.wall, case.lid.thickness"),
        margin("case.lid", "lid under 10mm", 4, "case.wall, case.lid.thickness")]


def test_a_param_a_check_names_is_perturbed_first_and_judges_it(tmp_path, monkeypatch, capsys):
    """Ten params and a cap of 2: the first check's `p10`, ten params down the part, is perturbed first, so
    that check is judged; the second check's `p9` is not reached, so it is untested, naming it."""
    monkeypatch.delenv("AICAD_TRACE", raising=False)
    root = write_project(tmp_path / "p", {"wide.py": WIDE})
    code, reply = cli_json(capsys, "test", str(root), "--strict", "--strict-rebuilds", "2")
    strict = reply["parts"][0]["strict"]
    assert code == 0
    assert strict["perturbed"] == ["wide.p10=18mm", "wide.p10=22mm"]
    assert strict["not_perturbed"] == ["wide.p9"] + [f"wide.p{i}" for i in range(1, 9)]
    p10, p9 = by_name(strict)["p10 under 100mm"], by_name(strict)["p9 under 100mm"]
    assert (p10["status"], p10["constant"], p10["reason"]) == ("never-fails", False, None)
    assert (p9["status"], p9["constant"], p9["reason"]) == ("untested", False, "not perturbed: wide.p9")
    assert [d["message"] for d in strict["diagnostics"]] == [margin("wide", "p10 under 100mm", 2, "wide.p10")]
    strict = cli_json(capsys, "test", str(root), "--strict", "--strict-rebuilds", "4")[1]["parts"][0]["strict"]
    assert strict["perturbed"][2:] == ["wide.p9=18mm", "wide.p9=22mm"]  # then the second check's
    assert [c["status"] for c in strict["checks"]] == ["never-fails"] * 2


def test_a_check_whose_call_names_no_param_falls_back_to_its_scope(tmp_path, monkeypatch):
    """The case's check reads its wall through a local name: it names no param, so its scope rules (rulings 1
    and 7), and the case is covered once its wall moves."""
    monkeypatch.delenv("AICAD_TRACE", raising=False)
    root = write_project(tmp_path / "p", {"case.py": CASE})
    strict = run_tests(root, strict=True)["parts"][0]["strict"]
    wall = by_name(strict)["wall under 10mm"]
    assert (wall["status"], wall["uncovered"], wall["reason"]) == ("never-fails", [], None)


def test_a_source_that_cannot_be_parsed_falls_back_to_the_scope_rule(plate, monkeypatch):
    """Under the cap of 2 only width moves. With the source unreadable as Python, `depth under 100mm` names no
    param, so the plate's coverage (through width) judges it never-fails rather than untested."""
    import aicad.strict

    monkeypatch.setattr(aicad.strict, "_parsed", lambda path: None)  # strict's own reading: unparseable
    strict = run_tests(plate, strict=True, strict_rebuilds=2)["parts"][0]["strict"]
    depth = by_name(strict)["depth under 100mm"]
    assert (depth["status"], depth["constant"], depth["reason"]) == ("never-fails", False, None)


def test_a_check_whose_scope_has_no_param_is_untested(tmp_path, monkeypatch, capsys):
    """The peg has no param: the board's width moves under every rebuild, yet nothing in the peg's check's
    scope does, so it is untested, never never-fails."""
    monkeypatch.delenv("AICAD_TRACE", raising=False)
    root = write_project(tmp_path / "p", {"board.py": BOARD})
    code, reply = cli_json(capsys, "test", str(root), "--strict")
    strict = reply["parts"][0]["strict"]
    assert code == 0
    assert strict["perturbed"] == ["board.width=18mm", "board.width=22mm"]
    (peg,) = strict["checks"]
    assert peg["path"] == "board.peg"
    assert (peg["status"], peg["constant"], peg["uncovered"], peg["reason"]) == (
        "untested", False, [], "no param in its scope")
    assert strict["diagnostics"] == []


def test_the_kit_s_guards_are_counted_not_judged(tmp_path, monkeypatch, capsys):
    """A 10mm block over a 1.2mm floor at ±10%, or two blocks well apart, is not a defect: min_wall and
    no_interference are counted as not judged and never warned; the hand-written check is judged."""
    monkeypatch.delenv("AICAD_TRACE", raising=False)
    root = write_project(tmp_path / "p", {"pair.py": PAIR, "guarded.py": GUARDED})
    code, out = cli(capsys, "test", str(root), "--strict")
    assert code == 0
    assert out.splitlines() == [
        "parts/guarded.py  ok — 1 check passed",
        "  strict: no checks to judge (not judged: 1 kit guard)",
        "parts/pair.py  ok — 4 checks passed",
        "  strict: 0 of 1 checks never fail (6 rebuilds; not judged: 3 kit guards)",
        "ok — 2 parts passed",
    ]
    guarded, pair = cli_json(capsys, "test", str(root), "--strict")[1]["parts"]
    assert (guarded["strict"]["not_judged"], guarded["strict"]["checks"], guarded["strict"]["rebuilds"]) == (1, [], 0)
    strict = pair["strict"]
    assert strict["not_judged"] == 3 and strict["diagnostics"] == []
    assert [(c["name"], c["status"]) for c in strict["checks"]] == [("spacing is 30mm", "fails-sometimes")]


def test_a_part_whose_checks_all_failed_has_no_passing_checks(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("AICAD_TRACE", raising=False)
    root = write_project(tmp_path / "p", {"failing.py": FAILING})
    code, out = cli(capsys, "test", str(root), "--strict")
    lines = out.splitlines()
    assert code == 1
    assert lines[0].startswith("parts/failing.py  FAILED")
    assert "  strict: no passing checks" in lines
    assert not any("0 of 0" in line for line in lines)
    strict = cli_json(capsys, "test", str(root), "--strict")[1]["parts"][0]["strict"]
    assert (strict["rebuilds"], strict["checks"], strict["not_judged"]) == (0, [], 0)


def test_a_pattern_param_and_an_angle_param_are_rebuilt(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("AICAD_TRACE", raising=False)
    root = write_project(tmp_path / "p", {"rack.py": RACK})
    code, reply = cli_json(capsys, "test", str(root), "--strict")
    strict = reply["parts"][0]["strict"]
    assert code == 0
    assert strict["perturbed"] == ["rack.tilt=27deg", "rack.tilt=33deg", "rack.tilt=-30deg",
                                   "rack.posts.height=18mm", "rack.posts.height=22mm"]
    assert (strict["unbuilt"], strict["not_perturbed"], strict["diagnostics"]) == ([], [], [])
    assert [(c["path"], c["status"], c["failed_under"]) for c in strict["checks"]] == [
        ("rack", "fails-sometimes", ["rack.tilt=27deg", "rack.tilt=33deg", "rack.tilt=-30deg"]),
        ("rack.posts[0]", "fails-sometimes", ["rack.posts.height=18mm", "rack.posts.height=22mm"]),
        ("rack.posts[1]", "fails-sometimes", ["rack.posts.height=18mm", "rack.posts.height=22mm"])]


def test_without_strict_nothing_changes(plate, capsys):
    code, reply = cli_json(capsys, "test", str(plate))
    assert code == 0 and "strict" not in reply["parts"][0]
    code, plain = cli(capsys, "test", str(plate))
    assert plain.splitlines() == ["parts/plate.py  ok — 3 checks passed", "ok — 1 part passed"]
    code, out = cli(capsys, "test", str(plate), "--strict-rebuilds", "2")  # ignored without --strict
    assert out == plain


def test_a_part_with_no_checks_and_a_rebuild_that_does_not_build(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("AICAD_TRACE", raising=False)
    root = write_project(tmp_path / "p", {"bare.py": BARE, "slab.py": SLAB})
    code, out = cli(capsys, "test", str(root), "--strict")
    lines = out.splitlines()
    assert code == 0
    assert lines[:2] == ["parts/bare.py  ok — 0 checks passed", "  strict: no checks"]
    assert lines[2:4] == ["parts/slab.py  ok — 1 check passed", "  strict: 1 of 1 checks never fail (2 rebuilds)"]
    assert "passed under all 1 perturbations (±10% of slab.depth)" in lines[4]
    reply = json.loads(cli(capsys, "test", str(root), "--strict", "--json")[1])
    bare, slab = reply["parts"]
    assert bare["strict"]["checks"] == [] and bare["strict"]["rebuilds"] == 0
    assert slab["strict"]["unbuilt"] == ["slab.depth=27mm"]
    assert slab["strict"]["perturbed"] == ["slab.depth=27mm", "slab.depth=33mm"]


def test_a_failed_build_gets_no_strict_entry_and_still_fails(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("AICAD_TRACE", raising=False)
    root = write_project(tmp_path / "p", {"slab.py": SLAB.replace("30 * mm", "20 * mm")})
    code, reply = cli_json(capsys, "test", str(root), "--strict")
    assert code == 1 and "strict" not in reply["parts"][0]


def test_a_build_with_an_unallowed_error_gets_no_strict_run(plate, monkeypatch):
    """Geometry is not enough: a build under test with an error it did not allow is not rebuilt."""
    import aicad.project
    from aicad.diagnostics import ERROR, Diagnostic

    real, calls = aicad.project.build_file, []

    def build_file(target, **kwargs):
        calls.append(kwargs.get("overrides"))
        result = real(target, **kwargs)
        result.diagnostics.append(Diagnostic(ERROR, "kernel-timeout", "plate", "took too long"))
        return result

    monkeypatch.setattr(aicad.project, "build_file", build_file)
    (entry,) = run_tests(plate, strict=True)["parts"]
    assert "strict" not in entry and not entry["ok"]
    assert calls == [None]  # the build under test only: no rebuild


def test_each_rebuild_restarts_the_clock(plate):
    seen = []
    token = on_test_file.set(seen.append)
    try:
        run_tests(plate, strict=True)
    finally:
        on_test_file.reset(token)
    assert seen == ["parts/plate.py"] * 5  # the build, then each of 4 rebuilds


# --- the parameters --------------------------------------------------------------------------------------


def test_the_action_takes_strict_and_a_cap_of_at_least_one():
    action = ACTIONS["test"]
    assert set(action.params) == {"dir", "debug", "determinism", "strict", "strict_rebuilds"}
    params = validate("test", action, {"dir": "."})
    assert (params["strict"], params["strict_rebuilds"]) == (False, 24)
    for bad in (0, -1, 1.5, True, "3"):
        with pytest.raises(WorkerError, match="strict_rebuilds"):
            validate("test", action, {"dir": ".", "strict_rebuilds": bad})


def test_the_cli_refuses_a_cap_under_one(plate, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["test", str(plate), "--strict", "--strict-rebuilds", "0"])
    assert exc.value.code == 2
    assert "--strict-rebuilds" in capsys.readouterr().err


def test_the_action_runs_strict(plate):
    out = run(ACTIONS["test"], {"dir": str(plate), "debug": False, "determinism": False, "strict": True,
                                "strict_rebuilds": 3}, None)
    assert out["parts"][0]["strict"]["rebuilds"] == 3


def test_the_mcp_test_tool_gives_the_cli_s_text(plate, capsys):
    pytest.importorskip("mcp")
    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    client = WorkerClient(timeout=120)
    try:
        tools = AicadTools(client)
        result = anyio.run(lambda: tools.test(dir=str(plate), strict=True))
        cached = anyio.run(lambda: tools.test(dir=str(plate), strict=True, strict_rebuilds=2))
    finally:
        client.close()
    assert not result.is_error
    assert result.content[0].text == cli(capsys, "test", str(plate), "--strict")[1].rstrip("\n")
    assert result.structured_content["parts"][0]["strict"]["rebuilds"] == 4
    assert cached.structured_content["parts"][0]["strict"]["not_perturbed"] == ["plate.depth"]


# --- the code --------------------------------------------------------------------------------------------


def test_check_never_fails_is_advisory_and_cannot_be_allowed():
    assert "check-never-fails" in ADVISORY
    assert "check-never-fails" not in ALLOWABLE and "check-never-fails" not in STOPPING

    class Hush(Part):
        def build(self):
            self.body = Box(5 * mm, 5 * mm, 5 * mm)
            self.allow("check-never-fails", reason="shh")

    result = aicad.build(Hush())
    (refused,) = [d for d in result.diagnostics if d.code == "cannot-allow"]
    assert "'check-never-fails': it is advice that never fails the build" in refused.message
