"""E1 discovery (spec §7, §9.3): aicad help structure and its MCP resource, its worked example builds and holds,
help materials' strength table, the skills' items, the API's areas."""
import sys
import types

import anyio
import pytest

from aicad import build, skills
from aicad.cli import main
from aicad.help.pages import api_text, materials_text
from aicad.profile import Profile
from aicad.kits.structure.structure_help import structure_text
from aicad.kits.structure.structure_help import STRUCTURE_EXAMPLE


def test_help_structure_covers_the_spec():
    text = structure_text()
    for words in ("holds_ok(*path", "Load(port", "Support(", "The bounds", "fixity-decides", "needs FEA",
                  "Saint-Venant", "folds", "k_orient", "SF 2.5 short, 4 sustained", "Joints", "pull-out", "Seams",
                  "frame rule", "Limits", "Example: a tower on a base"):
        assert words in text, words
    assert main(["help", "structure"]) == 0


def test_the_mcp_serves_it():
    from aicad.mcp_server import INSTRUCTIONS, STRUCTURE_URI, create_server

    [served] = list(anyio.run(create_server().read_resource, STRUCTURE_URI))
    assert served.content == structure_text() and STRUCTURE_URI in INSTRUCTIONS


def test_the_worked_example_builds_and_holds():
    module = types.ModuleType("structure_example")
    exec(compile(STRUCTURE_EXAMPLE, "structure_example.py", "exec"), module.__dict__)
    sys.modules["structure_example"] = module
    try:
        result = build(module.Stand(), Profile(process="fdm", material="petg"))
    finally:
        del sys.modules["structure_example"]
    assert result.ok and all(c.passed for c in result.checks), [c.message for c in result.checks]
    [held] = [c for c in result.checks if c.name.startswith("holds")]
    assert "2 parts, 1 joints" in held.message
    # the page's quoted result (the final review's m7)
    assert "the worst member at x0.0567 of its allowable" in held.message
    assert "the path's own give 1.71mm to 1.71mm" in held.message and "tower L/d 4.3: approximate" in held.message
    [fits] = [c for c in result.checks if c.name.startswith("screw_fits")]
    assert "x0.0258 of its capacity, head bearing governs" in fits.message
    text = structure_text()
    for words in ("x0.0567 of its allowable", "1.71mm", "L/d 4.3", "x0.0258", "head's bearing governing"):
        assert words in text, words


def test_help_materials_has_the_strength_table():
    text = materials_text()
    assert "petg" in text and "Prusament PETG" in text and "11.8MPa along the layers, 5.88MPa across" in text


def test_the_api_lists_the_structure_area():
    text = api_text()
    # R1 Task 10: and feet_ok
    assert "aicad.kits.structure: feet_ok, FeetOk, Holds, holds_ok, Load, stiffness_ok, StiffnessOk, Support" in text
    assert any(line.startswith("aicad.kits.fdm: ") and "split" in line for line in text.splitlines())


@pytest.mark.parametrize("skill, item, words", [
    ("building-mechanisms", "load-path", "holds_ok("),
    ("building-mechanisms", "load-path", "frame rule"),
    ("designing-for-fdm", "layers", "across its layers"),
    ("designing-for-fdm", "bed-face", "fdm.split"),
])
def test_the_skills_fold_the_new_rules_in(skill, item, words):
    text = skills.skill_text(skill)
    [line] = [x for x in text.splitlines() if x.startswith(f"- [ ] {item}:")]
    assert words in line
