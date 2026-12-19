"""Every D1 recipe (spec §6) is in its skill's resources and builds clean (tests/skills/recipes.py); each code block
of the D1 sections is in recipes.py line for line (fix round 1)."""
import inspect
import re

import pytest

from aicad import build, mm, skills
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
    "a coupler's set screws": ("building-mechanisms", "reach([self.coupler.set_a, self.coupler.set_b])",
                               recipes.MotorAndScrew),
}
# the D1 sections whose code blocks are recipes (None: the whole file)
SECTIONS = [("building-mechanisms", None), ("fitting-parts", "## LM8UU retention"),
            ("fitting-parts", "## A shaft's axial stack"),  # designing-for-fdm's nut traps: inline forms only
            ("housing-electronics", "## A board above a part that fills the footprint: hang it from the lid")]
# its lower lip's overhang, allowed on that feature (a warning kept, suppressed); the rod clamp's slit opening its bore
# (hole-edge), allowed on the bore
ALLOWED = {recipes.BearingHousing, recipes.RodBlock}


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


def _code_lines(skill: str, heading: str | None) -> list[str]:
    text = skills.resource_text(skill, "decisions.md")
    if heading is not None:
        text = text[text.index(heading):]
        text = text[:text.index("\n## ", 1)] if "\n## " in text[1:] else text
    return [line.strip() for line in text.splitlines() if re.match(r"\s{4,}\S", line)
            and not line.strip().startswith("-")]


@pytest.mark.parametrize("skill, heading", SECTIONS)
def test_each_code_block_is_a_built_recipe_line_for_line(skill, heading):
    """Review Minor 2: a snippet in a resource cannot drift from the part the tests build."""
    source = re.sub(r"\s+", "", inspect.getsource(recipes))
    lines = _code_lines(skill, heading)
    missing = [line for line in lines if re.sub(r"\s+", "", line.split("  #")[0]) not in source]
    assert missing == [], (skill, heading, missing)


@pytest.mark.parametrize("recipe", sorted(RECIPES))
def test_each_recipe_has_no_stray_warning_or_info(built, recipe):
    """Review Minor 7: none but an allowed one (BearingHousing's lip)."""
    cls = RECIPES[recipe][2]
    stray = [(d.code, d.message) for d in built[cls].diagnostics if d.level in ("warning", "info")
             and not (cls in ALLOWED and d.suppressed_reason)]
    assert stray == []


def test_a_spacer_too_wide_fails_its_own_check():
    """Review Important 2: the stack's check reads the spacer it builds: 13mm rubs past the inner ring's 12.2mm."""
    [result] = [c for c in build(recipes.ShaftStack(spacer_r=6.5 * mm), FDM).checks if c.name.startswith("the spacer")]
    assert result.status == "fail" and "(13mm)" in result.name, result.name


def test_the_rod_clamp_screw_crosses_its_slit(built):
    """Review N4: the clamp's slit runs from the block's end through the fixed rod's bore and past the clamp screw
    (a screw in solid material clamps nothing): the slit spans x -40 to -8 through the block's height, the screw's
    axis (x -14) crossing it."""
    from aicad.kernel.measure_expr import measure

    result = built[recipes.RodBlock]
    slit = measure(result, "bbox(rod_block.slit)")["value"]
    lo, hi = (tuple(round(c["value"], 6) for c in slit[k]) for k in ("min", "max"))
    assert lo == (-40, -0.5, 0) and hi == (-8, 0.5, 16), (lo, hi)
    axis = measure(result, "rod_block.clamp.axis")["value"]
    assert -40 < axis["point"][0]["value"] < -8 and [round(c, 6) for c in axis["direction"]] == [0, 1, 0], axis
