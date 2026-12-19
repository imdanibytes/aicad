"""A1's discovery (spec §7, §9.3): `aicad help addressing` covers exports, motion ports, paths in messages and the
"build once, place many" recipe, each snippet built (tests/addressing/parts.py); building-mechanisms says to build
an axis as a sub-assembly that exports its motion, pointing to examples/plotter; the README shows it."""
from pathlib import Path

import pytest

from aicad import Assembly, Pose, build, mm, no_interference, skills
from aicad.core.graph import EncapsulationError
from aicad.help_pages import ADDRESSING, SNIPPETS, addressing_text
from aicad.kits import mech
from aicad.kits.mech import Rod
from aicad.profile import Profile
from tests.addressing.parts import Axis, Carriage, Gantry, Pad, Rail, TwoAxes

ROOT = Path(__file__).parents[1]
EXPORTS = ('self.port("carriage", self.carriage)', 'self.port("travel", self.slide)',
           'self.port("carriage", self.x.carriage)', "yield mech.turns_ok(self, [self.x.travel, self.y.travel])")


def test_the_addressing_page_covers_exports():
    text = addressing_text()
    assert "Sub-assemblies: exports." in text
    for snippet in EXPORTS:
        assert snippet in SNIPPETS and snippet in text, snippet
    for words in ("naming the port to add", "re-exports its child's export", "at=self.x.travel.to(40 * mm)",
                  "its path from the checking part", "Build once, place many", "examples/plotter"):
        assert words in text, words


@pytest.mark.parametrize("part", [TwoAxes, Gantry], ids=lambda c: c.__name__)
def test_the_worked_exports_build_clean(part):
    result = build(part(), Profile(process="fdm"))
    assert result.ok and not [d for d in result.diagnostics if d.level in ("error", "warning")], [
        (d.code, d.message) for d in result.diagnostics]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]


def test_the_pages_refusals_are_the_ones_it_says():
    """What the page claims about refusals: an unexported grandchild names the port to add; a port forwards a direct
    child's export, never a grandchild's (the one-level form named); a pattern's export is indexed a level up; a
    motion a child holds but does not export is refused in a sizing check."""

    class Inside(Assembly):
        def build(self):
            self.x = Axis()

        def checks(self):
            yield no_interference(self.x.carriage, self.x.rail)

    [check] = [c for c in build(Inside(), Profile(process="fdm")).checks if c.name.startswith("no_interference")]
    assert check.status == "fail" and check.code == "encapsulation"
    assert 'inside.x.rail is inside x, which does not export it: add self.port("rail", self.rail) in Axis.build()' \
        in check.message and check.message.endswith(ADDRESSING), check.message

    class Reached(Assembly):
        def build(self):
            self.gantry = Gantry()
            self.port("c", self.gantry.x.carriage)

    with pytest.raises(EncapsulationError) as exc:
        Reached().record()
    assert 'a level at a time' in exc.value.message and 'self.port("c", self.gantry.carriage)' in exc.value.message

    class Bank(Assembly):
        def build(self):
            self.posts = Pad().at_each([Pose(0 * mm, 0 * mm, 0 * mm), Pose(30 * mm, 0 * mm, 0 * mm)])
            self.port("posts", self.posts)

    class Mid(Assembly):
        def build(self):
            self.mid = Bank()

        def checks(self):
            yield no_interference(self.mid.posts[1], self.mid.posts[0])

    result = build(Mid(), Profile(process="fdm"))
    assert result.ok and all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]

    class Raw(Assembly):
        def build(self):
            self.rail = Rail()
            self.carriage = Carriage()
            self.rod = Rod(8 * mm, length=100 * mm)
            self.slide = mech.Slide(self.carriage, along="+x", range=(0 * mm, 60 * mm), rides=[self.rail])
            self.port("rod", self.rod)

    class Sag(Assembly):
        def build(self):
            self.x = Raw()

        def checks(self):
            yield mech.sag_ok(self.x.rod, self.x.slide, share=2)

    [check] = [c for c in build(Sag(), Profile(process="fdm")).checks if c.name.startswith("sag")]
    assert check.status == "fail" and 'add self.port("travel", self.slide) in Raw.build(), and name it ' \
        'self.x.travel' in check.message, check.message


def test_the_skill_says_to_export_an_axis_motion():
    found = skills.check_skills()["building-mechanisms"]
    [stroke] = [c for c in found.checks if c.id == "stroke"]
    assert 'self.port("travel", slide)' in stroke.text and "self.x.travel, self.y.travel" in stroke.text
    text = (found.path / "SKILL.md").read_text(encoding="utf-8")
    assert "examples/plotter`" in text and "Two axes from one sub-assembly" in text


def test_the_readme_shows_a_sub_assembly():
    """The README's guides (docs/guide/, linked from the README) show it: the assemblies guide the sub-assembly and
    examples/plotter, the bought-parts guide a screw driven at the bench, the frame-strength guide a sliding joint."""
    guide = ROOT / "docs" / "guide"
    text = (guide / "assemblies.md").read_text(encoding="utf-8")
    assert "**Sub-assemblies.**" in text and 'self.port("travel", self.slide)' in text
    assert "[examples/plotter/](../../examples/plotter/)" in text
    assert "desk=False" in (guide / "bought-parts.md").read_text(encoding="utf-8")
    assert "sliding joint" in (guide / "frame-strength.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "](docs/guide/assemblies.md)" in readme and "](examples/plotter/)" in readme
