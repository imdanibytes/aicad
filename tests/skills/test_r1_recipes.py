"""The R1 recipe (spec §5): a router's ball-screw axis is in building-a-cnc-machine's resources (E7:
building-mechanisms' before), builds clean (its drive's four results and its stroke pass) and each of its code lines
is in tests/skills/recipes.py."""
import inspect
import re

from aicad import build, skills
from aicad.profile import Profile
from tests.skills import recipes

HEADING = "## A router's ball-screw axis"


def test_the_recipe_is_in_the_skill():
    text = skills.resource_text("building-a-cnc-machine", "decisions.md")
    assert HEADING in text and "pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), " \
                                "coupler=self.coupler)" in text


def test_it_builds_clean():
    result = build(recipes.BallScrewAxis(), Profile(process="cnc"))
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], [
        d.message for d in result.diagnostics]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks if c.status != "pass"]
    drives = [c.name for c in result.checks if c.name.startswith("drives")]
    assert drives == ["drives(motor)", "drives(motor): speed", "drives(motor): thrust", "drives(motor): holding"]


def test_each_code_line_is_a_recipe_line():
    text = skills.resource_text("building-a-cnc-machine", "decisions.md")
    text = text[text.index(HEADING):]
    text = text[:text.index("\n## ", 1)] if "\n## " in text[1:] else text
    lines = [line.strip() for line in text.splitlines()
             if re.match(r"\s{4,}\S", line) and not line.strip().startswith("-")]
    source = inspect.getsource(recipes)
    missing = [line for line in lines if line not in source]
    assert lines and not missing, missing


def test_the_motor_is_jointed_to_the_coupler():
    """R1 final review, carry-over 16: the recipe placed the motor with .at(), 0.3mm off the coupler's seat; it is
    jointed to it, as the router guide's (docs/guide/router.md) axis is."""
    import math

    from aicad.kernel.evaluate import evaluate, port_frame

    text = skills.resource_text("building-a-cnc-machine", "decisions.md")
    assert "joint(self.coupler.seat_a, self.motor.shaft_tip)" in text and "Nema(23, model=\"23HS22-2804S\").at(" \
        not in text
    built = evaluate(recipes.BallScrewAxis())
    tip, seat = port_frame(built, built.part.motor.shaft_tip), port_frame(built, built.part.coupler.seat_a)
    assert math.dist(tip.origin, seat.origin) < 1e-6, (tip.origin, seat.origin)
