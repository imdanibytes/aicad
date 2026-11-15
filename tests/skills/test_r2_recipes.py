"""The R2 recipe: building-a-cnc-machine's "A router's tool tip" (E7: building-mechanisms' before) is built. Its code
lines are tests/skills/recipes.py's `ROUTER_TIP` line for line (test_d1_recipes reads the whole resource), a project
file on examples/router written into a copy of it and built: both tip_ok checks run, the second with the cutter at
its cut's peak, and pass (the router's own allow covers their straddles)."""
import re
import shutil
from pathlib import Path

import pytest

from aicad import build_file, skills
from tests.skills import recipes

HEADING = "## A router's tool tip"
ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


def _section() -> str:
    text = skills.resource_text("building-a-cnc-machine", "decisions.md")
    text = text[text.index(HEADING):]
    return text[:text.index("\n## ", 1)] if "\n## " in text[1:] else text


def test_each_code_line_is_the_recipes_line():
    lines = [line.strip() for line in _section().splitlines()
             if re.match(r"\s{4,}\S", line) and not line.strip().startswith("-")]
    missing = [line for line in lines if line not in recipes.ROUTER_TIP]
    assert len(lines) == 3 and not missing, (lines, missing)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))
    (root / "parts" / "tip.py").write_text(recipes.ROUTER_TIP)
    return build_file("parts/tip.py", root=root, only=["tip_ok(x.z.cutter.tip, y.spoil)"])


def test_it_builds_and_both_tips_pass(built):
    # a build with only= is partial, so never ok: no error, and the two checks it names the ones it ran
    assert not [d for d in built.diagnostics if d.level == "error"], [d.message for d in built.diagnostics]
    assert built.partial.run == 2, built.partial
    tips = [c for c in built.checks if c.name.startswith("tip_ok")]
    assert len(tips) == 2 and all(c.status == "pass" for c in tips), [c.message for c in tips]
    assert "the cutter at its cut's" not in tips[0].message and "the cutter at its cut's" in tips[1].message, \
        [c.message[:300] for c in tips]
