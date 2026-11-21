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
from aicad.kits.cnc.help import TIP_EXAMPLE, tip_text
from aicad.structure.stiffness_help import coupon_tip, stiffness_text


def _flat(text: str) -> str:
    return " ".join(text.split())


def _pages() -> str:
    """The stiffness page and the CNC kit's tip page (engine spec §2.7, E7: a machine tool's tip, its springs and its
    worked router moved to `aicad help tip`), read together: what R2 put on one page, now on two."""
    return stiffness_text() + "\n" + tip_text()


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
    "a friction pivot", "A joining plate", "a brace", "Guler's tests",
    # R2 fix G2 (T4 I3, T7 I1: was "bounded: rigid within its band"): a bounded joint's finite soft end
    "is bounded, not modelled: rigid at its stiff end; at its soft end EN 1993-1-8's nominally pinned limit, "
    "S·L/(E·I) = 0.5 over the member it joins", "never pinned inside the band: pinned only in the outer bound",
    # the members
    # R3 Task 6: Misumi's It is its traced outline's solve (was "0.10 to 0.15·I", the typical band it replaces);
    # R3 Task 10: a drawn T-slot reads its own solve (spec §2, since Task 5), the open wall only the class rule's
    # fallback (was "open wall's J", R2's hold)
    "x0.284 to x2", "from its solve to 0.10·I", "Vlasov's restrained warping at its stiff end",
    "A drawn section reads its own solve, a drawn T-slot's too", "the open wall's ½∮t³/3",
    # reading a band, a break-even, a straddle
    # R3 Task 8: "calibrated", a joint term scaled to a dial (tip_ok(measured=))
    "sourced, given, calibrated, derived, typical, unverified, placeholder, bounded, omitted",
    "no stiffness is printed without",
    "straddles (passes, warning stiffness-straddles)", "break-evens", "Read the top term before buying stiffer rails",
    # the accuracy evidence, the play, the first mode
    "11% to 2x off measured", "65-70%", "1.9x too stiff", "never multiplied into it", "play-exceeds",
    "50µm unpreloaded", "low-first-mode",
    # the cheapest measurement and the worked example
    "two 2020 pieces, one bracket", "a dial indicator", "weak_router.py", "TwoZRails", "axial paths",
])
def test_the_stiffness_page_covers_its_parts(words):
    assert words in _flat(_pages()), words


@pytest.mark.parametrize("words", [
    # R2 fix G2 (T12 I2): a newcomer acts on a straddle from the page alone
    "A straddle: follow decides:, not the top term", "self.allow(\"stiffness-straddles\", reason=",
    "the build keeps the warning until it is allowed", "(also play-exceeds: allow('stiffness-straddles', ...) covers it "
    "with this check)", "the one allow covers them all", "No allow covers a fail", "cross: the point's motion square to",
    "stays closed: an untorqued face-to-face joint's closure break-even, a preload a screw, not a torque",
    "\"a mechanism at <pose> (pinned)\": with the joints pinned the loop moves freely there",
    "on a pass \"passes only if it is over\"", "no set of up to three settles it",
    # T12 I3: the remedy for play the cut reverses
    # E7: the generic page's words (the load, a cut's force its example)
    "A preloaded (double) nut takes the nut's out; firmware backlash compensation acts only where the commanded "
    "direction reverses, never where the load reverses on the nut (a cut's force",
    # fix-A2/A3/A4: ill-conditioned; R3 (spec §6): its two forms (the per-load and capped cases retired)
    "ill-conditioned: aicad refuses rather than guess; one code, two forms", "can't tell a free motion from a soft one",
    "too soft to read", "an estimated condition over aicad's 1e13", "decides: says it can't tell",
    # T2 I4: preload-exceeded per class
    "P0 by series and class, each range at its top (MGN Z1 0.02·C; HG Z0 0.02·C, ZA 0.07·C, ZB 0.1·C)",
    "an MGN's Z0 and \"unbranded\" state no preload and never warn",
    # T5 I2, T6 I2, I4: the plate rule, the stubby rule, belts; T12 m2, m4
    "at least 5x as wide as deep, shorter than 3x its width along its member", "factors on its member's bending "
    "compliance", "a stubby part (its longest extent under 2x its mean thickness", "A belt-driven slide is refused",
    "it is solved rigid at every band end: a moment past decompression only warns decompresses",
    "0.22 to 0.98mm across its 20-series row", "the load in the bracket's plane",
    # the worked example retold (fix-G1 report concern 2)
    "the top term is its single brackets", "the beam rolls on them: a mechanism", "59 to 390µm along Y",
    "whole designs swapped, not each fix applied in turn",
])
def test_the_page_says_how_to_act_on_its_report(words):
    assert words in _flat(_pages()), words


def test_the_page_prints_every_fix_and_test():
    """T12 I2: the whole fix list, read from the table the report prints from."""
    from aicad.kits.cnc.tip_data import FIXES

    text = _flat(_pages())
    for cls, (fix, test) in FIXES.items():
        assert _flat(f"{cls}: {fix}; test: {test}") in text, cls


def test_the_brace_row_is_the_codes_formula_and_names_its_k_b():
    """T12 I1: k_b·a²/2 (`joint_springs.brace`, the research's §3), with the k_b it assumes and its figure from it,
    against the 45-series row it is compared with."""
    from aicad.structure.joint_springs import BRACKET_ROWS, brace
    from aicad.structure.stiffness_help import BRACE_A, BRACE_K

    assert brace(15e3, 100.0) == pytest.approx(15e3 * 100.0 ** 2 / 2)  # 75 kN·m/rad, N·mm/rad
    text = _flat(_pages())
    assert "a diagonal brace k_b·a²/2" in text and "k_b·a² (" not in text
    assert f"about {BRACE_K / 1e3:g}kN/mm: {brace(BRACE_K, BRACE_A) / 1e6:g} kN·m/rad at a = 100mm" in text
    assert f"about {brace(BRACE_K, BRACE_A) / BRACKET_ROWS[45][0]:.0f}x a 45-series bracket's 8" in text


@pytest.mark.parametrize("module, name, value, words", [
    ("aicad.structure.springs", "GUIDE_LATERAL", (0.4, 0.6, 0.9), "lateral 0.6x"),
    ("aicad.structure.joint_springs", "TWO_BRACKETS", (1.8, 1.4, 2.2), "1.8x one (1.4 to 2.2x)"),
    ("aicad.kits.cnc.tool_springs", "FLUTE_STIFF", 0.85, "flutes at 0.85·D"),
    ("aicad.kits.cnc.tool_springs", "FEW_SOFT", 0.55, "takes 0.55·D"),
    ("aicad.structure.joint_springs", "T_NUT_SLIP", (21e3, 11e3, 36e3), "21kN/mm, 11 to 36"),
    ("aicad.structure.stiffness_data", "GUIDE_PLAY", {"Z0": 0.004, "ZF": 0.012, "unbranded": 0.012}, "Z0 4µm, ZF"),
    ("aicad.structure.springs", "PRELOAD_HOLDS", 3.0, "THK's 3 x its preload P0"),
])
def test_the_pages_figures_follow_their_tables(monkeypatch, module, name, value, words):
    """T12 m5: the page reads its figures from the constants they describe, so a changed table changes the page."""
    import importlib

    monkeypatch.setattr(importlib.import_module(module), name, value)
    assert words in _flat(_pages()), words


def test_the_page_states_its_signature_and_the_research_targets():
    text = _flat(_pages())
    # R2 fix B2: tip_ok's cut= (the cutter at the cut's peak, the loop at the load)
    # R3 Task 8: measured= (a dial test, cnc.Dial)
    assert "cnc.tip_ok(tip, work, *, load, within=None, k=None, by=(), at=None, torque=None, cut=None, " \
        "measured=None, name=None)" in text
    assert TIP_EXAMPLE in tip_text()
    assert "wood ±0.1mm at 25N is 0.25 N/µm" in text and "aluminium ±0.025mm at 15N is 0.6 N/µm" in text
    assert max(len(line) for line in _pages().splitlines()) <= 116


def test_the_coupon_moves_its_arm_about_0_6mm():
    """1kg (9.81N) on a 200mm arm about one 2020 bracket at 0.7 kN·m/rad: 2.8mrad, 0.56mm at the arm's end; across
    the row's 0.4 to 1.8 kN·m/rad, 0.98 to 0.22mm (R2 fix G2, T12 m4)."""
    assert coupon_tip() == pytest.approx(9.81 * 200 / 0.7e6 * 200)
    assert coupon_tip("soft") == pytest.approx(9.81 * 200 / 0.4e6 * 200)
    assert coupon_tip("stiff") == pytest.approx(9.81 * 200 / 1.8e6 * 200)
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
    assert "cnc.tip_ok(self.cutter.tip, self.spoil, load=cut" in _flat(topic_text("cutting"))


def test_the_machining_skill_says_its_rules_are_lints():
    text = _flat(skill_text("machining-parts"))
    assert "No CNC lints yet" not in text
    assert "The CNC lints read the model (`aicad help lints`)" in text and "[cnc] shop = \"self\"" in text
    assert "thread_length=8*mm" in text and "Not linted: edge breaks, fits and tolerances" in text


def test_the_cnc_skill_says_to_state_a_tolerance_and_read_the_top_term():
    text = _flat(skill_text("building-a-cnc-machine"))  # E7: the router's tip, out of building-mechanisms
    assert "cnc.tip_ok(cutter.tip, work, load=, within=, by=[x, y, z])" in text
    assert "its top term is read before buying stiffer rails" in text and "aicad help stiffness" in text
    recipe = _flat(resource_text("building-a-cnc-machine", "decisions.md"))
    assert "yield cnc.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z])" in recipe


def test_the_tip_recipes_calls_take_the_arguments_they_show():
    """R2 fix G2: the router's tool tip is its own recipe in decisions.md (its code lines were inside "A router's
    ball-screw axis", whose lines tests/skills/test_r1_recipes.py builds, and failed there since Task 12); each line
    parses and every keyword it gives tip_ok or cutting_force is one they take."""
    import ast
    import inspect
    import re

    from aicad.kits import cnc, mech
    from aicad.kits.cnc import cutting_force

    text = resource_text("building-a-cnc-machine", "decisions.md")
    section = text[text.index("## A router's tool tip"):]
    section = section[:section.index("\n## ", 1)] if "\n## " in section[1:] else section
    lines = [line.strip() for line in section.splitlines() if re.match(r"\s{4,}\S", line)]
    takes = {"tip_ok": set(inspect.signature(cnc.tip_ok).parameters),
             "cutting_force": set(inspect.signature(cutting_force).parameters)}
    called = set()
    for line in lines:
        for call in (n for n in ast.walk(ast.parse(line.removeprefix("yield "))) if isinstance(n, ast.Call)):
            name = getattr(call.func, "attr", getattr(call.func, "id", ""))
            if name in takes:
                called.add(name)
                assert {k.arg for k in call.keywords} <= takes[name], (line, takes[name])
    assert called == set(takes), lines


@pytest.mark.parametrize("words", [["stiffness"], ["stiff"]])
def test_find_finds_the_page_first(words):
    assert find(words, limit=3)["hits"][0]["source"] == "help stiffness"


@pytest.mark.parametrize("words", [["deflection"], ["tolerance"], ["straddle"], ["ill-conditioned"]])
def test_find_reaches_the_page(words):
    """T12 m6: "deflection" and "tolerance" reach the page (they went to help structure and help belts only)."""
    assert "help stiffness" in {hit["source"] for hit in find(words)["hits"]}, words


# --- Batch H2 (final review m1, I2; after-probe stuck points 5 and 7) -------------------------------------------------


def test_the_page_says_a_soft_end_mechanism_straddles_at_best():
    """Final review m1: the check passes a soft end that is a mechanism as a straddle (warned), never "never passes"."""
    text = _flat(_pages())
    assert text.count("never passes at its soft end: a straddle at best") == 2, text
    assert "and the check never passes. " not in text and "and never passes. " not in text


def test_help_addressing_says_holes_left_empty_are_no_fastening():
    text = _flat(addressing_text())
    assert "A part a target screw is driven into or clamps is never taken off" in text
    assert "reach(..., empty=[self.spoil.clamp])" in text


def test_help_lints_says_how_through_channels_fillets_and_setups_read():
    text = _flat(topic_text("lints"))
    assert "and so is a fillet beside such a floor (past 4 x the pocket-depth rule reads that floor instead)" in text
    assert "a run through the part counts only within 4 x its width); a round bottom's lowest line is its floor" in text
    assert "naming what needs each setup: the features whose faces (or floor edges) it alone of them reaches" in text
