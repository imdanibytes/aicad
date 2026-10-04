"""The `[match]` keys `assemblies` and `checked` (1e Task 10, Decision 28),
which list the `reviewing-a-design` skill for an Assembly and for any build
with `checks()`: on hand-made trees, in words, and on real builds; and the
skill's files, which never name another 1e feature (Decision 29)."""
import contextlib
import io
import json
import re
import shutil
from pathlib import Path

import pytest

from aicad import skills
from aicad.cli import main
from aicad.skills import Match, matches_text, matching

NAME = "reviewing-a-design"


def write_skill(root: Path, name: str, toml: str) -> None:
    (root / name).mkdir()
    (root / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Use when testing.\n---\n\n"
                                          "## Check\n\n- [ ] one: An item.\n")
    (root / name / "aicad.toml").write_text(toml)


@pytest.fixture
def made(tmp_path, monkeypatch):
    """Three skills only: `asm` (assemblies), `chk` (checked) and `both`."""
    write_skill(tmp_path, "asm", "[match]\nassemblies = true\n")
    write_skill(tmp_path, "chk", "[match]\nchecked = true\n")
    write_skill(tmp_path, "both", "[match]\nassemblies = true\nchecked = true\n")
    monkeypatch.setattr(skills, "SKILL_DIRS", [tmp_path])
    monkeypatch.setattr(skills, "REGISTERED", [])
    monkeypatch.setenv(skills.ENV, str(tmp_path))
    monkeypatch.setenv(skills.ENV_ONLY, "1")
    return tmp_path


def node(path: str, kind: str = "part", *children) -> dict:
    return {"path": path, "kind": kind, "process": {"value": "fdm"}, "material": {"value": "petg"},
            "ports": [], "children": list(children)}


def found(tree, checked=()) -> dict[str, tuple[str, ...]]:
    return {m.skill.name: m.why for m in matching(tree, [], checked=list(checked))}


ASSEMBLY = node("tray_set", "assembly", node("tray_set.tray"), node("tray_set.lid", "assembly", node("tray_set.lid.a")))


# --- hand-made trees ----------------------------------------------------------------------------------


def test_the_keys_default_to_false_and_parse(made):
    assert Match().assemblies is False and Match().checked is False
    loaded = skills.check_skills()
    assert loaded["asm"].match == Match(assemblies=True)
    assert loaded["chk"].match == Match(checked=True)
    assert loaded["both"].match == Match(assemblies=True, checked=True)


def test_a_key_that_is_not_a_bool_is_a_fault(made):
    (made / "asm" / "aicad.toml").write_text('[match]\nassemblies = "yes"\n')
    with pytest.raises(skills.SkillError, match="assemblies must be true or false"):
        skills.check_skills()


def test_assemblies_matches_an_assembly_with_its_path(made):
    assert found(ASSEMBLY)["asm"] == ("assembly tray_set",)  # the first in tree order
    nested = node("desk", "part", node("desk.set", "assembly", node("desk.set.a")))
    assert found(nested)["asm"] == ("assembly desk.set",)


def test_assemblies_does_not_match_a_single_part_or_no_tree(made):
    assert "asm" not in found(node("plate"))
    assert "asm" not in found(None)


def test_checked_matches_when_checks_are_given_with_the_first_path(made):
    assert found(node("plate"), ["plate"])["chk"] == ("checks() in plate",)
    # the first in tree order, whatever order the results came in
    assert found(ASSEMBLY, ["tray_set.lid.a", "tray_set.tray", "tray_set.tray"])["chk"] == (
        "checks() in tray_set.tray",)
    assert found(None, ["plate"])["chk"] == ("checks() in plate",)  # a path the tree does not have still counts


def test_checked_does_not_match_without_checks(made):
    assert "chk" not in found(node("plate"))
    assert "chk" not in found(ASSEMBLY, [])
    assert "chk" not in {m.skill.name for m in matching(node("plate"), [])}  # checked defaults to none


def test_both_together_give_two_reasons(made):
    assert found(ASSEMBLY, ["tray_set"])["both"] == ("assembly tray_set", "checks() in tray_set")
    assert found(node("plate"), ["plate"])["both"] == ("checks() in plate",)
    assert found(ASSEMBLY)["both"] == ("assembly tray_set",)


def test_pointers_takes_checked_too(made):
    listed, problems = skills.pointers(node("plate"), [], checked=["plate"])
    assert [m.skill.name for m in listed] == ["both", "chk"] and problems == []


def test_matches_text_of_each():
    assert matches_text(Match(assemblies=True)) == "an assembly"
    assert matches_text(Match(checked=True)) == "a part with checks()"
    assert matches_text(Match(assemblies=True, checked=True)) == "an assembly; a part with checks()"


# --- real builds, the package's skills ----------------------------------------------------------------


@pytest.fixture
def package_skills(monkeypatch):
    monkeypatch.setattr(skills, "SKILL_DIRS", [skills.PACKAGE_DIR])
    monkeypatch.setattr(skills, "REGISTERED", [])
    monkeypatch.setenv(skills.ENV, str(skills.PACKAGE_DIR))
    monkeypatch.setenv(skills.ENV_ONLY, "1")


PLATE = '''from aicad import Box, Part, check, mm


class Plate(Part):
    def build(self):
        self.body = Box(40 * mm, 30 * mm, 4 * mm)
CHECKS
'''

WITH_CHECKS = """
    def checks(self):
        yield check("the plate is 4mm thick", True)
"""

PAIR = '''from aicad import Assembly, Box, Part, mm


class Plate(Part):
    def build(self):
        self.body = Box(40 * mm, 30 * mm, 4 * mm)


class Pair(Assembly):
    def build(self):
        self.a = Plate()
        self.b = Plate().at(50 * mm, 0 * mm)


__main_part__ = Pair
'''


def build_json(tmp_path: Path, source: str) -> tuple[int, dict]:
    (tmp_path / "parts").mkdir(exist_ok=True)
    (tmp_path / "project.toml").write_text('[project]\nprocess = "none"\nmaterial = "oak"\n')
    (tmp_path / "parts" / "x.py").write_text(source)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(["build", "parts/x.py", "--root", str(tmp_path), "--json"])
    return code, json.loads(buf.getvalue())


def why_of(reply: dict) -> dict[str, list[str]]:
    return {s["name"]: s["why"] for s in reply["skills"]}


def test_a_part_with_checks_lists_the_skill(tmp_path, package_skills):
    code, reply = build_json(tmp_path, PLATE.replace("CHECKS", WITH_CHECKS))
    assert code == 0
    assert why_of(reply)[NAME] == ["checks() in plate"]


def test_a_part_without_checks_does_not(tmp_path, package_skills):
    code, reply = build_json(tmp_path, PLATE.replace("CHECKS", ""))
    assert code == 0
    assert NAME not in why_of(reply)


def test_an_assembly_without_checks_lists_it_by_its_path(tmp_path, package_skills):
    code, reply = build_json(tmp_path, PAIR)
    assert code == 0 and reply["checks"] == []
    assert why_of(reply)[NAME] == ["assembly pair"]


def test_a_raising_checks_lists_it(tmp_path, package_skills):
    raising = WITH_CHECKS.replace('yield check("the plate is 4mm thick", True)', 'raise ValueError("no")')
    _, reply = build_json(tmp_path, PLATE.replace("CHECKS", raising))
    assert reply["checks"] and why_of(reply)[NAME] == ["checks() in plate"]


def test_a_result_made_by_hand_matches_its_checks(package_skills):
    from aicad import BuildResult
    from aicad.checks import CheckResult

    result = BuildResult(None, [], [CheckResult("x", "plate", "pass", "ok")], tree=node("plate"))
    assert {s["name"]: s["why"] for s in result.to_dict()["skills"]}[NAME] == ["checks() in plate"]


# --- the skill names no other 1e feature (Decision 29) ------------------------------------------------


def test_the_skill_never_names_the_review_command_or_strict():
    folder = skills.PACKAGE_DIR / NAME
    skip = {"__pycache__", "out", ".aicad"}  # a build's output and caches, as the example's text leaves out
    files = [p for p in folder.rglob("*") if p.is_file() and not skip & set(p.relative_to(folder).parts)]
    assert files
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert "aicad review" not in text, path
        assert "--strict" not in text, path
        assert not re.search(r"`review[ `]", text), path  # the MCP tool, or the command bare
        assert not re.search(r"\breview\s+\S+\.py", text), path  # `review parts/x.py`
        assert "[review." not in text, path  # no machine forms either
        assert "corner post" not in text and "same height" not in text, path  # the far-end example is generic


# --- the example: its review, and checks that fail when their param is broken -------------------------


@pytest.fixture
def example(tmp_path, package_skills) -> Path:
    return Path(shutil.copytree(skills.PACKAGE_DIR / NAME / "example", tmp_path / "example",
                                ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__")))


def build_example(root: Path, *overrides: str) -> tuple[int, dict]:
    argv = ["build", "parts/tray.py", "--root", str(root), "--json"]
    for o in overrides:
        argv += ["-o", o]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(argv)
    return code, json.loads(buf.getvalue())


def statuses(reply: dict) -> dict[str, str]:
    return {c["name"].split(" (")[0]: c["status"] for c in reply["checks"]}


# each check names the faces it measures: both sides, both ends, both webs
SIDES = {"the divider 0.2 to 0.5mm clear of the back groove's -x wall",
         "the divider 0.2 to 0.5mm clear of the back groove's +x wall"}
ENDS = {"the divider's front end 0.2 to 0.5mm short of the front groove's back",
        "the divider's back end 0.2 to 0.5mm short of the back groove's back"}
WEBS = {"the web behind the back groove is at least min_wall", "the web behind the front groove is at least min_wall"}
APART = "no_interference(tray, divider)"


def test_the_example_lists_the_skill_for_its_assembly_and_its_checks(example):
    code, reply = build_example(example)
    assert code == 0 and reply["ok"]
    assert why_of(reply)[NAME] == ["assembly desk_tray", "checks() in desk_tray"]
    assert set(statuses(reply).values()) == {"pass"} and SIDES | ENDS | WEBS | {APART, "min_wall"} == set(statuses(reply))


def test_the_examples_docstring_ends_with_the_review_of_its_six_items(example):
    text = (example / "parts" / "tray.py").read_text()
    review = text[text.index("Review (reviewing-a-design"):text.index('"""', text.index("Review ("))]
    for n, item in enumerate(["intake", "views", "sizes", "evidence", "break-checks", "objections"], start=1):
        assert f"{n}. {item}:" in review, item
    assert "aicad measure parts/tray.py" in review and "aicad render parts/tray.py" in review
    assert "aicad build parts/tray.py -o desk_tray.slide=0.1mm" in review


@pytest.mark.parametrize("override, failed", [
    ("desk_tray.slide=0.1mm", SIDES | ENDS),  # the clearance itself
    ("desk_tray.divider.thickness=3.4mm", SIDES),  # a fat divider in grooves sized for 3mm
    ("desk_tray.tray.groove_depth=3mm", WEBS | {"min_wall"}),  # the web behind each groove 0.5mm
    ("desk_tray.divider.length=97.4mm", {APART}),  # into the walls: the end gap, a distance, passes at 0.2mm
])
def test_each_example_check_fails_when_its_param_is_broken(example, override, failed):
    code, reply = build_example(example, override)
    assert code == 1
    assert {name for name, status in statuses(reply).items() if status == "fail"} == failed, statuses(reply)
