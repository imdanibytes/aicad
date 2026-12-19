"""Every G2b recipe (spec §6) is in building-mechanisms' resources and builds clean (tests/skills/recipes.py); each
code block of the G2b sections is in recipes.py line for line."""
import inspect
import re

import pytest

from aicad import build, skills
from aicad.profile import Profile
from tests.skills import recipes

FDM = Profile(process="fdm")
RECIPES = {  # the line the resource shows, the part
    "a belt axis": ("mech.Belt([(self.pulley, \"ccw\"), (self.idler, \"ccw\")]", recipes.BeltAxis),
    "a printed tooth clamp": ("hole.belt_clamp()", recipes.ClampedCarriage),
    "an idler tensioner": ("hole.nut_trap(M3, slot=", recipes.Tensioner),
    "a servo pen lift": ("mech.Follower(self.sleeve, along=\"+z\"", recipes.PenLift),
    "a rod along an axis": ("axis=\"+y\"", recipes.RodAlongY),
}
SECTIONS = ["## A belt axis", "## A printed tooth clamp", "## An idler tensioner", "## A servo pen lift",
            "## A rod along an axis"]


@pytest.mark.parametrize("recipe", sorted(RECIPES))
def test_each_recipe_is_in_the_skill(recipe):
    line, _ = RECIPES[recipe]
    assert line in skills.resource_text("building-mechanisms", "decisions.md"), line


@pytest.fixture(scope="module")
def built():
    return {cls: build(cls(), FDM) for _, cls in RECIPES.values()}


@pytest.mark.parametrize("recipe", sorted(RECIPES))
def test_each_recipe_builds_clean(built, recipe):
    result = built[RECIPES[recipe][1]]
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], [
        d.message for d in result.diagnostics]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks if c.status != "pass"]


def _code_lines(heading: str) -> list[str]:
    text = skills.resource_text("building-mechanisms", "decisions.md")
    text = text[text.index(heading):]
    text = text[:text.index("\n## ", 1)] if "\n## " in text[1:] else text
    return [line.strip() for line in text.splitlines() if re.match(r"\s{4,}\S", line)
            and not line.strip().startswith("-")]


@pytest.mark.parametrize("heading", SECTIONS)
def test_each_code_line_is_a_recipe_line(heading):
    source = inspect.getsource(recipes)
    missing = [line for line in _code_lines(heading) if line not in source]
    assert not missing, missing
