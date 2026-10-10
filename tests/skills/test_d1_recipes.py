"""Every D1 recipe (spec §6) is in its skill's resources and builds clean (tests/skills/recipes.py)."""
import pytest

from aicad import build, skills
from aicad.profile import Profile
from tests.skills import recipes

FDM = Profile(process="fdm")
RECIPES = {  # the skill whose resource shows it, a line it shows, the part
    "guide rods": ("building-mechanisms", 'hole.bore(8 * mm, fit="slide")', recipes.RodBlock),
    "LM8UU retention": ("fitting-parts", 'hole.bore(LM8UU, fit="press", shoulder=True)', recipes.BearingHousing),
    "rod clamping": ("building-mechanisms", 'hole.nut_trap(M3, slot="+v", inset=4 * mm)', recipes.RodBlock),
    "lead screws": ("building-mechanisms", "fixed at one end only", recipes.MotorAndScrew),
    "motor mounts": ("building-mechanisms", 'hole.clearance(M3, seat="counterbore")', recipes.MotorAndScrew),
    "a board above a full footprint": ("housing-electronics", "hang it from the lid", recipes.Lid),
    "a shaft's axial stack": ("fitting-parts", "Stack(lower=B608.width", recipes.ShaftStack),
    "nut traps": ("designing-for-fdm", "hole.nut_trap(M3)", recipes.RodBlock),
    "tool reach": ("building-mechanisms", "reach(self.mount.screws)", recipes.MotorAndScrew),
}


@pytest.mark.parametrize("recipe", sorted(RECIPES))
def test_each_recipe_is_in_its_skill(recipe):
    skill, line, _ = RECIPES[recipe]
    text = skills.resource_text(skill, "decisions.md")
    assert line in text, (skill, line)


@pytest.fixture(scope="module")
def built():
    return {cls: build(cls(), FDM) for cls in {part for _, _, part in RECIPES.values()}}


@pytest.mark.parametrize("recipe", sorted(RECIPES))
def test_each_recipe_builds_clean(built, recipe):
    result = built[RECIPES[recipe][2]]
    assert result.ok, [d.message for d in result.diagnostics]
    assert not [d for d in result.diagnostics if d.level == "error"]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]
