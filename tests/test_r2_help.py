"""R2 Task 12 (spec §9 "Help and skills", §11.4 "Discovery"): `aicad help stiffness` (MCP aicad://reference/stiffness)
covers the loop and its ends, the springs, the joint table with its evidence, the kinds, how to read a band and a
break-even, the accuracy evidence, the play, the bracket coupon and a worked weak-to-stiff example; `help structure`
gains guides, drives, springs and the plate band; `help addressing` the ordered `without=`, `out=` and the offered
state (its example built on the states' bench); `help lints` the CNC lints with both lines and the shop; `help holes`
`thread_length=`; the two skills say to run `tip_ok` and that the CNC rules are lints; `--find` finds the page."""
import pytest

from aicad.cli import main
from aicad.help_find import find
from aicad.help_pages import STATES_EXAMPLE, TOPICS, addressing_text, topic_text
from aicad.skills import resource_text, skill_text
from aicad.structure.stiffness_help import TIP_EXAMPLE, coupon_tip, stiffness_text


def _flat(text: str) -> str:
    return " ".join(text.split())


def test_stiffness_is_a_topic_on_the_cli_and_the_mcp(capsys):
    assert "stiffness" in {name for name, _, _ in TOPICS}
    assert main(["help", "stiffness"]) == 0
    assert capsys.readouterr().out == stiffness_text() + "\n"
    from aicad.mcp_server import INSTRUCTIONS

    assert "aicad://reference/stiffness" in INSTRUCTIONS


@pytest.mark.parametrize("words", [
    # the loop and its two ends
    "the blocks of the connection graph", "A dangling branch", "declare its drive",
    # the springs
    "Carriage(preload=", "lateral 0.7x", "the coupler's twist reflected through the lead",
    "a stepped carbide rod at its stiff end", "Spindle(..., stiffness=)", "Nema(..., holding=)",
    # the joint table, each row with its evidence
    "four M5 at 5kN across 60mm, 200N·m", "about its compression edge", "(Macillo)", "20-series 0.7 kN·m/rad",
    "a friction pivot", "A joining plate", "a brace", "Guler's tests", "bounded: rigid within its band",
    # the members
    "x0.284 to x2", "0.10 to 0.15·I", "open wall's J",
    # reading a band, a break-even, a straddle
    "sourced, given, derived, typical, unverified, placeholder, bounded, omitted", "no stiffness is printed without",
    "straddles (passes, warning stiffness-straddles)", "break-evens", "Read the top term before buying stiffer rails",
    # the accuracy evidence, the play, the first mode
    "11% to 2x off measured", "65-70%", "1.9x too stiff", "never multiplied into it", "play-exceeds",
    "50µm unpreloaded", "low-first-mode",
    # the cheapest measurement and the worked example
    "two 2020 pieces, one bracket", "a dial indicator", "weak_router.py", "TwoZRails", "axial paths",
])
def test_the_stiffness_page_covers_its_parts(words):
    assert words in _flat(stiffness_text()), words


def test_the_page_states_its_signature_and_the_research_targets():
    text = _flat(stiffness_text())
    # R2 fix B2: tip_ok's cut= (the cutter at the cut's peak, the loop at the load)
    assert "mech.tip_ok(tip, work, *, load, within=None, k=None, by=(), at=None, torque=None, cut=None, " \
        "name=None)" in text
    assert TIP_EXAMPLE in stiffness_text()
    assert "wood ±0.1mm at 25N is 0.25 N/µm" in text and "aluminium ±0.025mm at 15N is 0.6 N/µm" in text
    assert max(len(line) for line in stiffness_text().splitlines()) <= 116


def test_the_coupon_moves_its_arm_about_0_6mm():
    """1kg (9.81N) on a 200mm arm about one 2020 bracket at 0.7 kN·m/rad: 2.8mrad, 0.56mm at the arm's end."""
    assert coupon_tip() == pytest.approx(9.81 * 200 / 0.7e6 * 200)
    assert "about 0.6mm" in stiffness_text()


@pytest.mark.parametrize("words", [
    "Guides, drives and springs (R2)", "Carriage(preload=\"Z0\")", "A mech.BallScrewPair in the model is a spring",
    "against its C0", "preload-exceeded", "load-not-carried", "keeps its moment", "x0.284 to x2 in its plane",
    "aicad help stiffness",
])
def test_help_structure_gains_guides_drives_springs_and_the_plate_band(words):
    assert words in _flat(topic_text("structure")), words


def test_help_addressing_gains_the_ordered_states_and_its_example_builds():
    text = _flat(addressing_text())
    for words in ("takes the parts off in that order", "its straight way out verified", "out={part: \"+z\"}",
                  "no-straight-escape", "A failing reach offers the state that passes", STATES_EXAMPLE):
        assert words in text, words
    from aicad import build, reach
    from tests.reach.test_r2_states import Bench

    class Shelved(Bench):
        shelf = True

        def checks(self):
            # the page's own constant, as tests/test_help_discovery.py builds ANY_OF_EXAMPLE
            yield eval(STATES_EXAMPLE.removeprefix("yield "), {"reach": reach, "self": self})

    [c] = [c for c in build(Shelved()).checks if c.name.startswith("reach")]
    assert c.passed, c.message


def test_help_lints_gives_the_cnc_lints_both_lines_and_the_shop():
    text = _flat(topic_text("lints"))
    for code in ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-inside-corner",
                 "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut", "cnc-setups", "cnc-stock", "cnc-acute-edge",
                 "rail-datum"):
        assert f"{code} " in text, code
    assert "Hubs' recommended line warns, its feasible line errs" in text and "shop = \"self\"" in text
    assert "warns under 0.8mm and errs under 0.5mm" in text  # both lines in one lint's words


def test_help_holes_gives_thread_length_and_the_relief():
    text = _flat(topic_text("holes"))
    assert "thread_length=" in text and "Hubs' 0.5·D unthreaded below it" in text and "cnc-tap-depth" in text


def test_help_cutting_points_at_tip_ok():
    assert "mech.tip_ok(self.cutter.tip, self.spoil, load=cut" in _flat(topic_text("cutting"))


def test_the_machining_skill_says_its_rules_are_lints():
    text = _flat(skill_text("machining-parts"))
    assert "No CNC lints yet" not in text
    assert "The CNC lints read the model (`aicad help lints`)" in text and "[cnc] shop = \"self\"" in text
    assert "thread_length=8*mm" in text and "Not linted: edge breaks, fits and tolerances" in text


def test_the_mechanisms_skill_says_to_state_a_tolerance_and_read_the_top_term():
    text = _flat(skill_text("building-mechanisms"))
    assert "mech.tip_ok(cutter.tip, work, load=, within=, by=[x, y, z])" in text
    assert "its top term is read before buying stiffer rails" in text and "aicad help stiffness" in text
    recipe = _flat(resource_text("building-mechanisms", "decisions.md"))
    assert "yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z])" in recipe


@pytest.mark.parametrize("words", [["stiffness"], ["stiff"]])
def test_find_finds_the_page_first(words):
    assert find(words, limit=3)["hits"][0]["source"] == "help stiffness"
