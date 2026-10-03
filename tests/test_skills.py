"""The five first skills (M2d Task 5): exactly these five in the package,
their Check ids (binding: the proof loop's scorer uses them), what each
matches, their resources (every number cited or labelled typical; a
two-column "sounds like" table), and their examples (each passes `aicad
test` clean and lists its own skill). Each example is copied to `tmp_path`
first, so no build cache lands in the package."""
import contextlib
import io
import json
import re
import shutil
from pathlib import Path

import pytest

from aicad import skills
from aicad.cli import main

ROOT = Path(__file__).parents[1]
NAMES = ["designing-an-object", "fitting-parts", "housing-electronics", "making-joints", "mounting-and-bracing"]
WOODS = ["pine", "oak", "plywood", "mdf", "birch", "beech", "maple", "walnut", "ash"]

CHECK_IDS = {
    "designing-an-object": ["intake", "options", "pieces", "loads", "skills-answered", "checks-pass", "measured",
                            "explained"],
    "making-joints": ["corner-joint", "plywood-corner", "bottom-groove", "shelf-housed", "back-rebated",
                      "depth-limit", "sliding-lid", "hinged-lid", "front-rail"],
    "mounting-and-bracing": ["load-stated", "arm-under-shelf", "brace-below", "arm-length", "wall-fixing",
                             "shelf-fixing", "hanging", "print-orientation"],
    "fitting-parts": ["from-mating-part", "plug-envelope", "reach", "bearing-seat", "insert-boss", "press-stated",
                      "sliding-fit"],
    "housing-electronics": ["board-part", "standoffs", "connectors-declared", "connector-flush", "board-clearance",
                            "lid", "vents", "walls"],
}

MATCHES = {
    "designing-an-object": skills.Match(always=True),
    # M2d Task 8 (friction 56, 75, 77, 86): narrower rules
    "making-joints": skills.Match(processes=("none", "cnc"), materials=tuple(WOODS[:3] + ["birch_plywood"] + WOODS[3:]),
                                  kits=("wood",), min_parts=2),
    "mounting-and-bracing": skills.Match(wall_loads=True,
                                         lints=("port-obstructed", "load-on-brace", "load-across-layers")),
    "fitting-parts": skills.Match(hardware=("bolt", "insert", "bearing", "connector"), approach_tools=True,
                                  lints=("opening-too-small",)),
    "housing-electronics": skills.Match(materials=("fr4",), hardware=("connector",), lints=("opening-too-small",)),
}

# a number with a unit: 6mm, 0.25 mm, 45deg, 30%, 10kg, 55 to 60°C, 25µm, 1/4 in
UNIT = re.compile(r"\d(?:\.\d+)?\s*(?:mm²|mm³|mm|cm|m|in|deg|°|%|kg|g|µm|N)(?![a-zA-Z])")
CITED = re.compile(r"typical|§\d|https?://")


@pytest.fixture(autouse=True)
def package_skills(monkeypatch):
    """The package's own skills only, whatever the environment adds (the
    environment reaches the build worker too)."""
    monkeypatch.setattr(skills, "SKILL_DIRS", [skills.PACKAGE_DIR])
    monkeypatch.setattr(skills, "REGISTERED", [])
    monkeypatch.setenv(skills.ENV, str(skills.PACKAGE_DIR))
    monkeypatch.setenv(skills.ENV_ONLY, "1")


def test_the_package_holds_exactly_the_five():
    assert sorted(skills.check_skills()) == NAMES


@pytest.mark.parametrize("name", NAMES)
def test_each_has_its_binding_check_ids(name):
    found = skills.check_skills()[name]
    assert 1 <= len(found.checks) <= 12
    assert [c.id for c in found.checks] == CHECK_IDS[name]
    assert all(c.text for c in found.checks)


@pytest.mark.parametrize("name", NAMES)
def test_each_matches_what_the_plan_says(name):
    assert skills.check_skills()[name].match == MATCHES[name]


@pytest.mark.parametrize("name", NAMES)
def test_each_skill_md_is_short_and_has_resources_and_an_example(name):
    found = skills.check_skills()[name]
    text = (found.path / "SKILL.md").read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 130, len(text.splitlines())
    assert {"decisions.md", "numbers.md", "sounds-like.md"} <= set(found.resources)
    assert (found.path / "example" / "project.toml").is_file()
    assert list((found.path / "example" / "parts").glob("*.py"))
    # the Check list comes before the steps: the rules are up front
    assert text.index("## Check") < text.index("## Steps")


@pytest.mark.parametrize("name", NAMES)
def test_every_number_in_numbers_md_is_cited_or_typical(name):
    text = skills.resource_text(name, "numbers.md")
    bare = [line for line in text.splitlines() if UNIT.search(line) and not CITED.search(line)]
    assert bare == []
    assert sum(1 for line in text.splitlines() if UNIT.search(line)) >= 3


@pytest.mark.parametrize("name", NAMES)
def test_sounds_like_is_a_two_column_table(name):
    rows = [line for line in skills.resource_text(name, "sounds-like.md").splitlines() if line.startswith("|")]
    assert len(rows) >= 4  # a header, its rule, and at least two rows
    for row in rows:
        assert row.endswith("|"), row
        cells = row.strip("|").split("|")
        assert len(cells) == 2 and all(c.strip() for c in cells), row
    assert set(rows[1].replace("|", "").strip()) <= {"-", " "}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """Each skill's example, copied and run through `aicad test --json`, and
    its main part built (`--json`): {name: (test reply, build reply)}."""
    out = {}
    mp = pytest.MonkeyPatch()
    mp.setattr(skills, "SKILL_DIRS", [skills.PACKAGE_DIR])
    mp.setenv(skills.ENV, str(skills.PACKAGE_DIR))
    mp.setenv(skills.ENV_ONLY, "1")
    try:
        for name in NAMES:
            root = Path(shutil.copytree(skills.PACKAGE_DIR / name / "example",
                                        tmp_path_factory.mktemp(name) / "example"))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = main(["test", str(root), "--json"])
            test_reply = (code, json.loads(buf.getvalue()))
            [part] = sorted((root / "parts").glob("*.py"))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = main(["build", f"parts/{part.name}", "--root", str(root), "--json"])
            out[name] = (test_reply, (code, json.loads(buf.getvalue())))
    finally:
        mp.undo()
    return out


@pytest.mark.parametrize("name", NAMES)
def test_each_example_passes_aicad_test_clean(built, name):
    (code, reply), _ = built[name]
    assert code == 0 and reply["ok"] is True, reply
    assert reply["parts"]
    for part in reply["parts"]:
        result = part["result"]
        assert result["ok"] is True, part
        rows = [(d["level"], d["code"]) for d in result["diagnostics"]]
        assert not [r for r in rows if r[0] in ("error", "warning")], rows
        assert not [r for r in rows if r[1] == "deprecated"], rows
        assert result["checks"] and all(c["status"] == "pass" for c in result["checks"]), result["checks"]


@pytest.mark.parametrize("name", NAMES)
def test_each_examples_build_lists_its_own_skill(built, name):
    _, (code, reply) = built[name]
    assert code == 0
    listed = [s["name"] for s in reply["skills"]]
    assert name in listed and "designing-an-object" in listed


def test_the_readmes_check_lines_quote_the_skills_as_they_are():
    """Every `[ ] id: text` line the README shows under a `check NAME` line is
    that skill's item word for word, or, ending `, ...`, a prefix of it: a
    Check item's wording change must reach the README too."""
    found = skills.check_skills()
    skill, seen = None, 0
    for line in (ROOT / "README.md").read_text().splitlines():
        head = re.match(r"check ([a-z0-9-]+) \(", line)
        if head:
            skill = head.group(1)
            continue
        item = re.match(r"  \[ \] ([a-z0-9-]+): (.*)$", line)
        if not item:
            skill = None if not line.startswith("  ") else skill
            continue
        assert skill in found, line
        texts = {c.id: c.text for c in found[skill].checks}
        text = item.group(2)
        if text.endswith(", ..."):
            assert texts[item.group(1)].startswith(text[:-len(", ...")]), (skill, line)
        else:
            assert texts[item.group(1)] == text, (skill, line)
        seen += 1
    assert seen >= 10


def test_a_custom_bolt_lists_fitting_parts_as_a_catalog_bolt_does():
    # round 2 revisions (shelf_bracket-1's WOOD5 screw listed no fitting-parts)
    from aicad import Bolt, Box, Holes, Part, mm
    from aicad.tree import part_tree

    wood5 = Bolt(name="WOOD5", d=5 * mm, head_d=9 * mm, head_h=3 * mm, nut_af=8 * mm, nut_h=4 * mm)

    class Plate(Part):
        def build(self):
            self.body = Box(40 * mm, 40 * mm, 5 * mm)
            self.screws = Holes(5.5 * mm, at=[(0 * mm, 0 * mm)]).through(self.body.top)
            self.port("fixings", self.screws, hardware=wood5)

    plate = Plate()
    plate.record()
    tree = part_tree(plate)
    assert tree["ports"][0]["hardware_kind"] == "bolt"
    why = {m.skill.name: m.why for m in skills.matching(tree, [])}
    assert why["fitting-parts"] == ("hardware bolt on plate.fixings",)


def test_housing_electronics_states_the_boards_load():
    # after the proof loop (round 3's enclosure-2 followed the example, which stated no board load): the
    # standoffs item, the steps and the example state it where the board sits on its standoffs
    texts = {c.id: c.text for c in skills.check_skills()["housing-electronics"].checks}
    assert 'its underside `load="up"` or the standoff tops `load="down"`' in texts["standoffs"]
    assert "load-unstated" in texts["standoffs"]
    folder = skills.PACKAGE_DIR / "housing-electronics"
    assert 'self.port("underside",\n   self.board.bottom, load="up")' in (folder / "SKILL.md").read_text()
    example = (folder / "example" / "parts" / "sensor_box.py").read_text()
    assert 'self.port("underside", self.board.bottom, load="up")' in example
