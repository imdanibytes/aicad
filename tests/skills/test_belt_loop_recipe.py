"""The E1 recipe (spec §7): a stiff belt loop is in building-mechanisms' resources, builds clean (holds and belt_ok's
frame rule passing) and each of its code lines is in tests/skills/recipes.py."""
import inspect
import re

from aicad import build, skills
from aicad.profile import Profile
from tests.skills import recipes

HEADING = "## A stiff belt loop"


def test_the_recipe_is_in_the_skill():
    text = skills.resource_text("building-mechanisms", "decisions.md")
    assert HEADING in text and "yield structure.holds_ok(self.frame, loads=self.belt)" in text


def test_it_builds_clean():
    result = build(recipes.StiffLoop(), Profile(process="fdm"))
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], [
        d.message for d in result.diagnostics]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks if c.status != "pass"]
    [frame] = [c for c in result.checks if c.name.endswith("frame")]
    assert "within the tensioner's 24mm take-up" in frame.message


def test_each_code_line_is_a_recipe_line():
    text = skills.resource_text("building-mechanisms", "decisions.md")
    text = text[text.index(HEADING):]
    text = text[:text.index("\n## ", 1)] if "\n## " in text[1:] else text
    lines = [line.strip() for line in text.splitlines()
             if re.match(r"\s{4,}\S", line) and not line.strip().startswith("-")]
    source = inspect.getsource(recipes)
    missing = [line for line in lines if line not in source]
    assert lines and not missing, missing
