"""The timber-framed garden shed (`examples/shed`): it builds with every check passing and no warning; every member is
C16 at an EN 336 size inside the longest length sold; the middle rafter and joist pass their span checks; and the fab
pack's `timber.md`: a cut list row per member, every length bought holding its pieces, and a nail schedule row per
nail joint with the nails to buy; every rafter is tied down, its uplift carried to the sole plate, and the anchors
are bought rows of the BOM."""
import re
import shutil
from pathlib import Path

import pytest

from aicad import build_file

SHED = Path(__file__).parent.parent / "examples" / "shed"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(SHED, tmp_path_factory.mktemp("s") / "shed", ignore=IGNORE))
    return build_file("parts/shed.py", root=root)


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]
    framing = [c for c in result.checks if c.name.startswith("framing ")]
    assert len([c for c in framing if c.name.startswith("framing span")]) == 2
    assert len(framing) > 150 and not [c for c in framing if c.warns]
    assert len([c for c in framing if " tied to " in c.name]) == 12 + 24  # each rafter's, each stud's two


def test_every_rafter_is_held_down_to_the_sole(result):
    lifts = [c for c in result.checks if c.name.startswith("framing uplift")]
    assert len(lifts) == 12
    for c in lifts:
        assert c.passed and "H2.5A resist 2.30kN" in c.message and c.message.count("SSP resist 1.78kN") == 2
        assert float(c.measured.rstrip("%")) < 50, c.message


def test_the_anchors_are_bought(result):
    from aicad.kernel.fab_bom import bom_build
    from aicad.profile import Profile

    bom = bom_build(result, getattr(result, "profile", None) or Profile())
    rows = {r.designation: r.qty for r in bom.rows if r.kind == "bought"}
    assert rows == {"Simpson Strong-Tie H2.5A hurricane tie": 12, "Simpson Strong-Tie SSP stud plate tie": 24}, rows


def test_every_member_is_stock(result):
    stock = [d for d in result.diagnostics if d.code == "timber-stock"]
    assert len(stock) == 64
    assert all("C16" in d.message for d in stock)
    notched = [d.path.rsplit(".", 1)[1] for d in stock if "notched" in d.message]
    assert len(notched) == 12 and all("rafter" in n for n in notched)


def test_the_rafter_and_joist_spans(result):
    spans = {c.name.split(":")[1].split(" on ")[0].strip(): c for c in result.checks
             if c.name.startswith("framing span")}
    rafter = next(c for k, c in spans.items() if "rafter" in k)
    joist = next(c for k, c in spans.items() if "joist" in k)
    assert "span 1276mm" in rafter.message and "span 1000mm" in joist.message
    for c in (rafter, joist):
        share = float(re.search(r"\((\d+)%", c.message).group(1))
        assert share < 50, c.message


def test_the_timber_pack(result):
    from aicad.kernel.fab_bom import bom_build
    from aicad.kernel.fab_timber import write_timber
    from aicad.profile import Profile

    profile = getattr(result, "profile", None) or Profile()
    text, gaps = write_timber(result.built, bom_build(result, profile), profile)
    assert not gaps, gaps
    cut = text.split("## Cut list")[1].split("##")[0]
    assert len([line for line in cut.splitlines() if line.startswith("| P")]) == 64
    buy = text.split("## Lengths to buy")[1].split("##")[0]
    for row in (line for line in buy.splitlines() if re.match(r"\| \d+ x \d+mm C16 \| [\d.]+ \|", line)):
        _, _, length, qty, pieces, off, _ = row.split("|")
        assert float(off) >= 0, row
    schedule = text.split("## Nail schedule")[1]
    joints = [line for line in schedule.split("| nail (d")[0].splitlines() if line.startswith("| ") and "---" not in line]
    nails = [c for c in result.checks if c.name.startswith("framing ") and " nailed " in c.name or "skew-nailed" in c.name]
    assert len(joints) - 1 == len(nails)
    assert re.search(r"Bought [\d.]+m, cut [\d.]+m: \d+% offcut and kerf", text)
    anchors = text.split("## Framing anchors")[1]
    assert "| Simpson Strong-Tie H2.5A hurricane tie | 12 | 2.30 (safe working load)" in anchors
