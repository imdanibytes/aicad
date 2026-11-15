"""The skills (M2d Task 5's five, and Task 9's three): exactly these in the
package, their Check ids (binding: the proof loop's scorer uses them), what
each matches, their resources (every number cited or labelled typical; a
two-column "sounds like" table), and their examples (each passes `aicad
test` clean and lists its own skill, except a skill that matches nothing,
which no build can list). Each example is copied to `tmp_path` first, so no
build cache lands in the package."""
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
NAMES = ["building-a-cnc-machine", "building-mechanisms", "designing-an-object", "designing-for-fdm", "fitting-parts", "housing-electronics",
         "machining-parts", "making-joints", "mounting-and-bracing", "working-to-a-standard"]  # D1 Task 9: mechanisms
# M2d Task 9: read by name for a standard with no card; the skills that point to it. M2e Task 4: also listed when a
# part follows a spec card or names one (card-available), as its own example (a NEMA 17 plate) does since M2e Task 10
POINTED_TO = {"working-to-a-standard": ["designing-an-object", "designing-for-fdm", "machining-parts"]}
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
    # M2d Task 9
    "designing-for-fdm": ["orientation", "layers", "bed-face", "overhangs", "round-tops", "bridges", "walls",
                          "hollow", "corners", "flex", "bed-chamfer", "standard"],
    "machining-parts": ["stock", "setups", "inside-corners", "pocket-depth", "walls", "holes", "heads", "tolerances",
                        "edges", "turned", "standard"],
    # D1 Task 9
    "building-mechanisms": ["bought-in", "guide-rods", "lead-screw", "motor-mount", "stroke",
                            "reach", "nut-traps", "load-path",
                            "belt", "drive-sizing",  # G2b Task 11: the tensioner in belt (at most 12)
                            "stiffness",  # E7: pen-lift to building-a-cnc-machine, stiffness_ok its own
                            "cables"],  # W1 Task 11: bearing-retention in guide-rods, the cables their own
    # E7 (engine spec §2.7): a machine that moves a tool
    "building-a-cnc-machine": ["axes", "travel", "tool", "cut", "drives", "tip", "pen-lift", "feet", "switches",
                               "controller"],
    "working-to-a-standard": ["named", "constants", "every-dimension", "type", "mating-side", "pattern", "measured",
                              "thin-feature"],
}

MATCHES = {
    "designing-an-object": skills.Match(always=True),
    # M2d Task 8 (friction 56, 75, 77, 86): narrower rules
    # the table: the wood process and its solid woods
    "making-joints": skills.Match(processes=("none", "cnc", "wood"),
                                  materials=tuple(WOODS[:3] + ["birch_plywood"] + WOODS[3:]
                                                  + ["white_oak", "red_oak", "cherry", "poplar", "douglas_fir",
                                                     "white_pine"]),
                                  kits=("wood",), min_parts=2),
    "mounting-and-bracing": skills.Match(wall_loads=True,
                                         lints=("port-obstructed", "load-on-brace", "load-across-layers")),
    "fitting-parts": skills.Match(hardware=("bolt", "insert", "bearing", "connector", "contact", "wood_screw"), approach_tools=True,
                                  lints=("opening-too-small",)),
    "housing-electronics": skills.Match(materials=("fr4",), hardware=("connector",), lints=("opening-too-small",)),
    # M2d Task 9
    "designing-for-fdm": skills.Match(processes=("fdm",)),
    "machining-parts": skills.Match(processes=("cnc",)),
    # D1 Task 9
    "building-mechanisms": skills.Match(kits=("mech",), hardware=("motor", "linear_bearing", "lead_screw", "flange_nut",
                                                                  "rod", "rail", "carriage", "shaft_support",
                                                                  "bearing_block", "coupler", "pillow_block",
                                                                  "pulley", "idler", "servo")),  # G2b Task 11
    # E7: the CNC kit's parts and a plotter's or router's board
    "building-a-cnc-machine": skills.Match(hardware=("spindle", "end_mill", "collet", "eibotboard", "mks_dlc32")),
    # M2e Task 4; G1 Task 7: gears (kit mech, the gears-available hint)
    "working-to-a-standard": skills.Match(follows=True, kits=("mech",), lints=("card-available", "gears-available")),
}

# a number with a unit: 6mm, 0.25 mm, 45deg, 30%, 10kg, 55 to 60°C, 25µm, 1/4 in
UNIT = re.compile(r"\d(?:\.\d+)?\s*(?:mm²|mm³|mm|cm|m|in|deg|°|%|kg|g|µm|N)(?![a-zA-Z])")
# a value a standard fixes, quoted from its table, says so: "from the standard" (M2d Task 9 fix round 1)
CITED = re.compile(r"typical|§\d|https?://|from the standard")


@pytest.fixture(autouse=True)
def package_skills(monkeypatch):
    """The package's own skills only, whatever the environment adds (the
    environment reaches the build worker too)."""
    monkeypatch.setattr(skills, "SKILL_DIRS", [skills.PACKAGE_DIR])
    monkeypatch.setattr(skills, "REGISTERED", [])
    monkeypatch.setenv(skills.ENV, str(skills.PACKAGE_DIR))
    monkeypatch.setenv(skills.ENV_ONLY, "1")


def test_the_package_holds_exactly_these_skills():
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
    assert "designing-an-object" in listed
    assert name in listed, listed
    if name == "working-to-a-standard":  # M2e Task 10: listed because its motor plate follows the nema_motor card
        [why] = [s["why"] for s in reply["skills"] if s["name"] == name]
        assert why == ["follows nema_motor NEMA 17 on motor_plate"], why


@pytest.mark.parametrize("name", sorted(POINTED_TO))
def test_a_skill_read_by_name_is_pointed_to(name):
    found = skills.check_skills()
    assert "read it by name" in found[name].description
    for pointer in POINTED_TO[name]:
        assert f"`{name}`" in (found[pointer].path / "SKILL.md").read_text(encoding="utf-8"), pointer


def test_the_readmes_check_lines_quote_the_skills_as_they_are():
    """Every `[ ] id: text` line the README or one of its guides (docs/guide/)
    shows under a `check NAME` line is that skill's item word for word, or,
    ending `, ...`, a prefix of it: a Check item's wording change must reach
    them too."""
    found = skills.check_skills()
    skill, seen = None, 0
    docs = [ROOT / "README.md", *sorted((ROOT / "docs" / "guide").glob("*.md"))]
    for line in "\n".join(path.read_text() for path in docs).splitlines():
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


# --- M2d Task 9: the three skills' own rules, on their examples ------------------------------------------------


def _example(tmp_path, name) -> Path:
    return Path(shutil.copytree(skills.PACKAGE_DIR / name / "example", tmp_path / name,
                                ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__")))


def _cli(*argv) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main([str(a) for a in argv])
    return code, buf.getvalue()


def test_designing_for_fdm_reflects_the_current_lints():
    text = (skills.PACKAGE_DIR / "designing-for-fdm" / "SKILL.md").read_text(encoding="utf-8")
    items = {c.id: c.text for c in skills.check_skills()["designing-for-fdm"].checks}
    assert "max_round_top (5mm" in items["round-tops"] and "teardrop or pointed top" in items["round-tops"]
    assert "load-across-layers" in items["layers"]
    assert "no allow()" in items["overhangs"]
    assert 'allow("potential-overhang", on=<its feature>)' in items["bridges"]  # never a whole-part allow
    assert "print_direction = (0, 0, -1)" in text and "M3a" in text  # a part's own direction (L1); no bridge rule yet
    assert "per-part print direction" not in text


def test_the_fdm_example_with_a_round_cable_hole_warns_where_the_teardrop_does_not(tmp_path):
    root = _example(tmp_path, "designing-for-fdm")
    part = root / "parts" / "phone_stand.py"
    code = part.read_text(encoding="utf-8")
    assert "teardrop(self.cable).on(" in code
    part.write_text(code.replace("teardrop(self.cable).on(", "Sketch.circle(self.cable / 2).on("), encoding="utf-8")
    code, out = _cli("build", "parts/phone_stand.py", "--root", root, "--json")
    rows = [(d["code"], d["message"]) for d in json.loads(out)["diagnostics"] if d["level"] == "warning"]
    assert [c for c, _ in rows] == ["potential-overhang"], rows
    assert "stand.cable_hole" in rows[0][1] and "round top 14mm across" in rows[0][1], rows


def test_the_machining_example_taps_and_counterbores_from_the_screws(tmp_path):
    root = _example(tmp_path, "machining-parts")
    code, out = _cli("measure", "parts/adapter_plate.py", "adapter_plate.tapped_holes.wall.diameter",
                     "adapter_plate.mount_holes.wall.diameter", "adapter_plate.counterbores.wall.diameter",
                     "--root", root)
    assert code == 0, out
    lines = out.splitlines()
    assert lines[0].startswith("adapter_plate.tapped_holes.wall.diameter = 3.3mm")  # M4 less its 0.7mm pitch
    assert lines[1].startswith("adapter_plate.mount_holes.wall.diameter = 5.5mm")  # ISO 273 normal, no allowance
    # fix round 1: a machined counterbore is DIN 974-1's (M5 cap screw: 10mm), not the printed head + 0.4mm
    assert lines[2].startswith("adapter_plate.counterbores.wall.diameter = 10mm")


def test_the_machining_example_sets_machined_fits(tmp_path):
    # fix round 1: H7 against a 608's outer ring (0 to -8um) slides; a pressed ring is M7/N7, so a cnc project's
    # [fits] press gives a machined press bore, not the printing default of -0.1mm
    root = _example(tmp_path, "machining-parts")
    code, out = _cli("catalog", "BEARING_608", "--root", root)
    assert code == 0, out
    assert "close=22.01mm press=21.985mm" in out  # H7 (22.000 to 22.021); inside M7 and N7 (21.972 to 22.000)
    items = {c.id: c.text for c in skills.check_skills()["machining-parts"].checks}
    assert "M7/N7 for a pressed outer ring, H7 only for a slide-in seat" in items["tolerances"]
    assert "[fits] press and close" in items["tolerances"]
    for name in ("machining-parts", "fitting-parts"):  # IT7 is 21um at 18 to 30mm; 25um only at 30 to 50mm
        assert "+0 to +25µm at 25 to 50mm" not in skills.resource_text(name, "numbers.md"), name


def test_the_machining_examples_recess_seats_a_foot_no_sharper_than_its_corners(tmp_path):
    # fix round 1: the recess keeps the cutter's 4mm corners, so the foot it takes must be at least as round
    root = _example(tmp_path, "machining-parts")
    part = root / "parts" / "adapter_plate.py"
    code = part.read_text(encoding="utf-8")
    assert "locating pocket" not in code.replace("not a locating pocket", "")
    assert "foot_corner: Length = 5 * mm" in code
    part.write_text(code.replace("foot_corner: Length = 5 * mm", "foot_corner: Length = 3 * mm"), encoding="utf-8")
    code, out = _cli("build", "parts/adapter_plate.py", "--root", root, "--json")
    failed = [c["name"] for c in json.loads(out)["checks"] if c["status"] != "pass"]
    assert failed == ["the foot seats without dog-bones: its corners no tighter than the recess's"], failed


def test_the_standard_example_takes_nema_17s_sizes(tmp_path):
    root = _example(tmp_path, "working-to-a-standard")
    code, out = _cli("measure", "parts/motor_plate.py", "motor_plate.pilot.wall.diameter",
                     "motor_plate.motor_holes[0].center", "motor_plate.motor_holes[2].center", "--root", root)
    assert code == 0, out
    lines = out.splitlines()
    assert lines[0].startswith("motor_plate.pilot.wall.diameter = 22.3mm")  # the 22.0mm pilot plus 0.3mm
    assert lines[1].startswith("motor_plate.motor_holes[0].center = (-15.5mm, -15.5mm,")  # a 31.0mm square
    assert lines[2].startswith("motor_plate.motor_holes[2].center = (15.5mm, 15.5mm,")  # the card's pattern()


def test_working_to_a_standard_gives_flange_values_to_use():
    # fix round 1: the agents can read a flange's values (not "never from memory" with nothing to read)
    text = skills.resource_text("working-to-a-standard", "numbers.md")
    assert "verify against EN 1092-1 / ASME B16.5 before manufacture" in text
    assert "| 25 | 115 | 85 | 4 × 14 (M12) |" in text  # EN 1092-1 PN16 DN25
    assert "| 2 | 150 (6.00) | 120.7 (4.75) | 4 × 19 (⅝ in) |" in text  # ASME B16.5 class 150 NPS 2
    # M2e Task 10: the NEMA motor and Gridfinity rows moved to their cards; numbers.md points to them
    assert "`aicad card nema_motor`" in text and "`aicad card gridfinity`" in text and "stacking lip" in text
    assert not [line for line in text.splitlines() if line.startswith(("| NEMA", "| Gridfinity"))]
    decisions = skills.resource_text("working-to-a-standard", "decisions.md")
    assert "never take it from memory" not in decisions and "ask the user to confirm" not in decisions
    assert "polar(n, K / 2, start=180*deg / n)" in decisions.split("## Flanges")[1]
    code, out = _cli("help", "features")
    assert "start=180*deg/n" in out
