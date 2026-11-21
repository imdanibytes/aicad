"""R3 Task 10 (spec §7, §10.4 "Discovery"): `aicad help stiffness` covers the plate superelement (its gate, its
couplings, its term and its fallback), the section solve (its store, the drawn T-slot, Misumi's traced It, the warping
band, the shear centre), the first mode's line and how to read it, calibrating with a dial (`measured=`, its
procedure, and what `calibration-out-of-range` means), the bracket coupon's procedure and `Bracket(stiffness=)`, and
the validation machine (examples/htmcnc) told without its figures; `help structure` the superelement and the section
solve beside the slicer's classes, and "too soft to read"; `help cutting`'s frame (Extrusion and Bracket); the
building-mechanisms skill and the guide pages. The kernel's constants the page states (the pure page can't import
them) are held to the kernel here; the page's quoted plate term is one of `SAMPLE`'s lines, which
tests/test_r2_weak_router.py holds to the router's build."""
import re
from pathlib import Path

import pytest

from aicad.help_pages import topic_text
from aicad.skills import resource_text, skill_text
from aicad.kits.cnc.help import PLATE_SAMPLE, SAMPLE, tip_text
from aicad.structure.stiffness_help import FORM_PLATE, stiffness_text

ROOT = Path(__file__).parents[1]


def _flat(text: str) -> str:
    return " ".join(text.split())


def _pages() -> str:
    """The stiffness page and the CNC kit's tip page (engine spec §2.7, E7: a machine tool's tip, its springs and its
    worked router moved to `aicad help tip`), read together: what R2 put on one page, now on two."""
    return stiffness_text() + "\n" + tip_text()


def _section(text: str, head: str) -> str:
    """The page's section under `head` (a line of its own), to the next unindented line."""
    lines = text.splitlines()
    i = lines.index(head)
    end = next((k for k in range(i + 1, len(lines)) if lines[k] and not lines[k].startswith(" ")), len(lines))
    return _flat("\n".join(lines[i:end]))


@pytest.mark.parametrize("words", [
    # the plate superelement: what it is, its gate, its band, what it never uses
    "A plate on the loop is a superelement, not sliced", "passes the plate gate",
    "cover at least 80% of its flat area", "is at most 1.2", "a degree-16 Legendre basis", "a boss capped at 2·t",
    "one multi-node element in the frame (a Super)", "Its band is how its patches grip, not where it is held",
    "held rigid at its screw centres at the stiff end and by their mean (RBE3) at the soft",
    "a clamped washer and its contact may be stiffer", "A held rotation, a rigid ring or a rigid disc is never used",
    # its term, read
    f"Reading its term (the report's \"{FORM_PLATE}\")", "a log singularity", "a one-sided pocket's offset is not modelled",
    # the fallback
    "The fallback: a part the gate refuses", "(an angle, a rib", "keeps R2's plate band",
    "a plate banded x0.284 to x… (not a superelement)", "\"not a superelement (<why>)\", the gate's own reason",
    # the section solve and its store
    "the warping-function solve's (sectionproperties", "A/200", "but a plain rectangle (Roark's, exact enough)",
    "A drawn section reads its own solve, a drawn T-slot's too", "only the fallback where the solve fails",
    "$AICAD_CACHE_DIR", "sections/ and plates/", "never decides a result",
    "more than 10% of its depth off its centroid", "a transverse load's twist is not modelled",
    # the first mode, read
    "Reading the line: the lumped figure is the one to act on, and the one the flag reads",
    "bounds on that same model's mode, not on the machine's",
    # calibrating with a dial
    "Calibrating with a dial (measured=)", "on the work, not the bench", "at least twice the dial's division",
    "push once first to take up the play", "cnc.Dial(along=\"x\", moved=0.06*mm, force=50*N, resolution=0.01*mm, "
    "at=self.x.travel.to(0*mm))", "Scaling every term instead would let a dial hide a missing one",
    "A refusal is a finding. calibration-out-of-range means no factor in 0.3 to 3x makes the model read the dial: "
    "the model misses a term", "never move the reading, the pose or the force until it fits",
    # the coupon's procedure
    "The procedure: clamp one piece to the bench", "a slipping joint is no stiffness", "Bracket(\"HBLFSN5\", "
    "stiffness=700*N*m)",
    # validation, its honest result
    "Validation: a measured machine (examples/htmcnc)", "examples/htmcnc/ASSUMPTIONS.md",
    "committed before its first tip_ok ran", "X's band brackets its reading", "Z's centre is within 2x of its reading",
    "Y's centre misses by more than 2x, and so does the load-point split", "pinned as the recorded result, not loosened",
    "tests/test_r3_htmcnc.py", "examples/htmcnc/SENSITIVITY.md",
])
def test_the_stiffness_page_covers_r3(words):
    assert words in _flat(_pages()), words


def test_the_stale_readings_are_gone():
    """R2's hold of a drawn T-slot to its open wall (stale since the section solve, Task 5), "R3's measured= the
    rest" (R3 has it) and "aicad does not take it yet" (the coupon: Bracket(stiffness=))."""
    text = _flat(_pages())
    for stale in ("held to its open wall's J", "R3's measured= the rest", "does not take it yet",
                  "Rayleigh, an upper bound"):
        assert stale not in text, stale


def test_the_validation_quotes_no_htmcnc_figure():
    """HTMCNC's figures live in tests/test_r3_htmcnc.py and its ASSUMPTIONS.md (its bench is being refined): the page
    tells its result in words, its only figure the research's 2x criterion."""
    section = _section(tip_text(), "Validation: a measured machine (examples/htmcnc)")
    figures = re.findall(r"\d+(?:\.\d+)?\s*(?:µm|mm|N/µm|N|Hz|%)", section)
    assert figures == [], figures
    assert set(re.findall(r"\d+(?:\.\d+)?x", section)) == {"2x"}, section


def test_the_quoted_plate_term_is_the_builds():
    """The plate term the page reads is `SAMPLE`'s (tests/test_r2_weak_router.py holds each SAMPLE line to the
    router's built report), and its words are the kernel's term's (`tip.py`'s short form)."""
    assert PLATE_SAMPLE in SAMPLE
    source = (ROOT / "src" / "aicad" / "structure" / "kernel" / "stiffness_loops.py").read_text(encoding="utf-8")
    assert "a plate (Ritz, its patches \"" in source and "\"rigid at their screw centres to mean)\"" in source
    assert "(not a superelement)" in source and "; not a superelement (" in source
    assert "a clamped washer may be stiffer" in (ROOT / "src" / "aicad" / "structure" / "kernel" / "plate_measured.py").read_text()


def test_the_pages_kernel_figures_are_the_kernels():
    """The page is pure (tests/test_meta.py), so it states the kernel's constants as text: each is held here."""
    from aicad.structure.kernel import plate_measured as kp
    from aicad.kernel import solve_store
    from aicad.structure.kernel import stiffness_measured as tip, warping
    from aicad.structure.kernel import stiffness_loops
    from aicad.structure import plates as sp
    from aicad.kits.cnc.tip_data import CALIBRATION

    text = _flat(_pages())
    assert f"cover at least {kp.COVER:.0%} of its flat area" in text
    assert f"its thickness is at most {kp.RATIO:g})" in text
    assert f"a degree-{sp.DEGREE} Legendre basis" in text and f"a boss capped at {sp.CAP:g}·t" in text
    assert f"a largest triangle of A/{warping.MESH}" in text
    assert f"more than {stiffness_loops.SHEAR_CENTRE:.0%} of its depth off its centroid" in text
    assert all(f"{kind}/" in text for kind in solve_store.KINDS)
    assert f"no factor in {CALIBRATION[0]:g} to {CALIBRATION[1]:g}x" in text


def test_every_tip_ok_code_has_its_entry():
    """Every code tip_ok raises or warns, R3's calibration-out-of-range among them, is on the page."""
    from aicad import diagnostics

    text = _pages()
    r3 = {"calibration-out-of-range"}
    assert r3 <= diagnostics.stopping()  # the mech kit's (open core O6: `Kit(stops=)`)
    for code in r3 | {"ill-conditioned", "bad-check-args", "bad-load", "stiffness-straddles", "play-exceeds",
                      "low-first-mode", "preload-exceeded", "decompresses", "slips"}:
        assert code in text, code


@pytest.mark.parametrize("words", [
    "The torsion constant J is the slice's own warping-function solve", "Bredt's closed cell) is only the fallback",
    "A drawn T-slot reads its own section's solve", "the warping solve on its traced outline, labelled",
    "one Ritz plate superelement instead", "a Super, one multi-node stiffness", "saying \"not a superelement\" and why",
    "the frame is too soft to read",
])
def test_help_structure_has_the_superelement_and_the_section_solve(words):
    assert words in _flat(topic_text("structure")), words


def test_help_structure_drops_the_typical_j():
    assert "J a labelled typical" not in _flat(topic_text("structure"))


def test_help_parts_gives_the_solved_j_and_the_brackets_stiffness():
    from aicad import N, m
    from aicad.kits.cnc import Bracket

    text = _flat(topic_text("machines"))  # its "The frame"
    assert "(J labelled typical)" not in text
    assert "J the warping solve on its traced outline, labelled" in text
    assert "Bracket(\"HBLFSN5\", stiffness=...), its stiffness in its plane from a coupon" in text
    assert "(stiffness=700*N*m, the table's 20-series centre" in text
    assert Bracket("HBLFSN5", stiffness=700 * N * m).stiffness is not None  # the value the page shows is one that runs


def test_the_skill_and_its_resources_carry_r3():
    """E7: the plate and first-mode limits are building-mechanisms' (stiffness_ok's), the dial and the validation
    machine building-a-cnc-machine's (tip_ok's)."""
    skill = _flat(skill_text("building-mechanisms"))
    for words in ("a Ritz superelement, banded by how its screws grip", "its term saying \"not a superelement\"",
                  "Dunkerley's and Rayleigh's bounds on the same model", "a coupon's Bracket(..., stiffness=)"):
        assert words in skill, words
    cnc = _flat(skill_text("building-a-cnc-machine"))
    for words in ("a coupon's Bracket(..., stiffness=), a dial's measured=[cnc.Dial(...)]", "examples/htmcnc",
                  "calibration-out-of-range refusal means the model misses a term", "calibrating with a dial"):
        assert words in cnc, words
    recipe = _flat(resource_text("building-a-cnc-machine", "decisions.md"))
    assert "`measured=[cnc.Dial(along=\"x\", moved=0.06*mm, force=50*N, resolution=0.01*mm)]`" in recipe
    assert "X brackets its reading, Z centres within 2x, Y and the load-point split miss" in recipe
    said = resource_text("building-mechanisms", "sounds-like.md")
    assert "I measured it with a dial" in resource_text("building-a-cnc-machine", "sounds-like.md")
    assert "it says not a superelement" in said


def test_the_guide_pages_say_what_r3_changed():
    router = _flat((ROOT / "docs" / "guide" / "router.md").read_text(encoding="utf-8"))
    for words in ("What R3 changed in what the router reads", "Its plates are solved", "Its sections are solved",
                  "Its first mode is the lumped model's", "Once it is built, a dial calibrates it",
                  "[examples/htmcnc/](../../examples/htmcnc/)", "\"not a superelement\""):
        assert words in router, words
    frame = _flat((ROOT / "docs" / "guide" / "frame-strength.md").read_text(encoding="utf-8"))
    assert "its flat plates as Ritz plate superelements" in frame and "a warping-function solve" in frame
    examples = _flat((ROOT / "docs" / "guide" / "examples.md").read_text(encoding="utf-8"))
    assert "[examples/htmcnc/](../../examples/htmcnc/)" in examples
    assert "straddles along X and Z" not in examples
