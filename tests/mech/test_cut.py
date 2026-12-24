"""W2 fix batch C: the slack line, the cut's terms and the marks along it (W2 spec §5, §6, §9; W1 spec §7).

- The slack line prices only the spans it measures: a span that can't turn at a sampled pose has no length, so no
  slack figure either (T4 I1). A moving span's slack is 5% of its worst, said in it (T4 m7); the still spans' sag
  comes from `cable_rules.sag` (T4 m4).
- The turn line's D/2 is printed as the radius is, to the 0.01mm it has (T4 m3: 27.5 + 2.8 is not R30.25).
- The cut is its terms: every one of them is a cut-list column, and the columns add up to the cut (T4 I2).
- The clamp and clip marks come from one walk along the cut cable, its lanes counted where they lie (T7 m3)."""
import pytest

from aicad import build
from tests.mech.test_chain_rules import Sided, _rules
from tests.mech.test_clip import TwoClips


def _by_rule(result) -> dict:
    return {c.name.removeprefix("cables_ok(").replace("): ", ":"): c for c in result.checks}


@pytest.fixture(scope="module")
def sided():
    return _by_rule(build(Sided()))


def test_a_span_that_cant_turn_gets_no_slack_figure(sided):
    """T4 I1: the slack line gave 6.9mm on span 0 and, in the same line, said span 0 was not measured."""
    slack = sided["cside:slack"].message
    assert "its span 0 (carriage.j0 to base.s): not measured (it can't turn at -o pos=" in slack, slack
    assert "mm on its span 0" not in slack, slack
    assert slack.startswith("slack 5% on its terminal and moving spans: none measured;"), slack


def test_the_turn_lines_half_diameter_is_the_radiuss_own(sided):
    """T4 m3: a 5.5mm cable's D/2 is 2.75mm, beside R30.25 (5·5.5 + 2.75), not 2.8."""
    turn = sided["cside:turn"].message
    assert "R30.25 (k_moving 5·5.5mm, " in turn and ") + D/2 2.75mm (" in turn, turn


def test_a_moving_spans_slack_is_said_in_it():
    """T4 m7: a span the slide moves its ends apart takes 5% of its worst, stowed in it ("on its span 0 ... (its
    ends move apart)"); here it is the cable's one span, so 5% of its free."""
    from aicad.kits.wiring.kernel.cable_lengths import _mm

    rules, _ = _rules(cables=(), side="CF9_4X05")
    length = rules["cside:length"]
    assert length.passed, length.message
    free = next(i for i in length.inputs if i.name == "free").value.value
    slack = rules["cside:slack"].message
    assert f"slack 5% on its terminal and moving spans: {_mm(0.05 * free)} on its span 0 (carriage.j0 to base.side) " \
           f"(its ends move apart)" in slack, slack


def test_the_still_spans_sag_is_read_from_the_formula(monkeypatch):
    """T4 m4: "sag 0 of 12.7mm" is `cable_rules.sag` of the span with no extra length, not a literal."""
    from aicad.kits.wiring import rules as cr

    seen = []

    def sag(length, extra):
        seen.append((length, extra))
        return 3.25

    monkeypatch.setattr(cr, "sag", sag)
    slack = _by_rule(build(TwoClips()))["cable:slack"].message
    assert "1 still span between supports taut, its sag 3.25 of 12.7mm (FAA AC 43.13-1B)" in slack, slack
    assert seen and all(extra == 0 for _, extra in seen) and any(length == pytest.approx(52) for length, _ in seen)


# --- T4 I2: the cut is its terms --------------------------------------------------------------------------------------

TERMS = ("free mm", "slack", "taut mm", "chain mm", "clamps mm", "clips mm", "lanes mm", "end a mm", "end b mm",
         "loop mm", "cut mm")


def _cut_rows(result) -> tuple:
    """`(text, {cable path: {heading: cell}})`: the cut list `export --format cables` writes, read by its headings."""
    from aicad.kits.wiring.kernel.harness import _clips, _records, _warnings, cut_list

    records, chains = _records(result)
    text = cut_list(result.built.part.path, records, chains, _warnings(result), _clips(result))
    lines = text.split("\n\n")[0].splitlines()
    head = lines[2].split("\t")
    return text, {r.split("\t")[0]: dict(zip(head, r.split("\t"))) for r in lines[3:]}


def _number(cell: str) -> float:
    return float(cell.split(" ")[0] or 0)


def _adds_up(row: dict) -> None:
    """(free - taut)·(1 + slack) + taut + chain + clamps + clips + lanes + end a + end b + loop, rounded up to 10mm,
    from the row's own cells. Each cell is printed to 0.1mm, so the sum from them is within half a cell of each term's
    weight (free 1 + slack, taut slack, the rest 1) of the true sum: never short by more than that rounding."""
    free, slack, taut, *rest, cut = (_number(row[h]) for h in TERMS)
    exact = (free - taut) * (1 + slack) + taut + sum(rest)
    rounding = 0.05 * (1 + 2 * slack + len(rest))
    assert exact - rounding <= cut < exact + 10 + rounding and cut % 10 == 0, (row, exact)


@pytest.fixture(scope="module")
def two_clips():
    return build(TwoClips())


@pytest.fixture(scope="module")
def shared():
    from tests.mech.test_bundle import Shared

    return build(Shared())


def test_a_taut_spans_cut_adds_up_from_its_cut_list_row(two_clips):
    """T4 I2: TwoClips' 52mm between its clips is taut: the row gives it (taut mm) and the clips' straights (clips
    mm), so its cells add up to its cut; the record's terms do so exactly."""
    from aicad.kits.wiring import rules as cr

    text, rows = _cut_rows(two_clips)
    row = rows["two_clips.cable"]
    assert _number(row["taut mm"]) == pytest.approx(52) and _number(row["clips mm"]) == pytest.approx(56)
    _adds_up(row)
    length = _by_rule(two_clips)["cable:length"]
    got = {i.name: i.value for i in length.inputs}
    v = {k: (x.value if hasattr(x, "value") else x) for k, x in got.items()}
    exact = ((v["free"] - v["taut"]) * (1 + v["slack"]) + v["taut"] + v["chain"] + v["clamps"] + v["clips"]
             + v["lanes"] + v["end a"] + v["end b"] + v["loop"])
    assert v["cut"] == cr.round_up(exact)
    assert f"free {v['free']:.1f}mm (52mm of it taut: no slack) " in length.message, length.message
    free_source = next(i.source for i in length.inputs if i.name == "free")
    assert "the taut input is the part of it cut with no slack" in free_source
    # the formula, under the rows, names the columns it adds
    assert "\n\n# cut mm = (free mm - taut mm) x (1 + slack) + taut mm + chain mm + clamps mm + clips mm + lanes mm " \
           "+ end a mm + end b mm + loop mm, rounded up to 10mm" in text, text


def test_a_shared_clips_lanes_are_a_column_and_add_up(shared):
    """T4 I2: the lanes (D - d)/2 at each span end in a shared clip are a term of the cut: a column, adding up."""
    _, rows = _cut_rows(shared)
    assert _number(rows["shared.sp"]["lanes mm"]) == pytest.approx(14) and \
        _number(rows["shared.z"]["lanes mm"]) == pytest.approx(18)
    for row in rows.values():
        _adds_up(row)


# --- T7 m3: one walk for the clamp and clip marks, its lanes counted --------------------------------------------------

def _marks(text: str) -> list:
    return [float(m.rpartition(" ")[2].removesuffix("mm")) for m in text.split("; ") if m]


def test_a_clip_after_a_shared_span_is_marked_past_its_lanes(shared):
    """T7 m3: the spindle's cable shares clips a and b with Z's (a 16mm bundle): each span end at them adds
    (16 - 9)/2 = 3.5mm, the lane it may lie in, so a is marked 3.5mm on (span 0 ends there) and b 3.5 + 7mm on (span
    1 ends there and starts at a), the taut span between them with no slack; the marks rise and stay inside the cut."""
    from aicad.kits.wiring.kernel.solve import solve_cable

    root = shared.built.part
    span0, held_a, span1, _, _ = solve_cable(shared.built, root.sp).parts
    rules = _by_rule(shared)
    got = {i.name: i.value for i in rules["sp:length"].inputs}
    a = got["end a"].value + span0.length * 1.05 + 3.5 + held_a.length / 2
    b = a + held_a.length / 2 + span1.length + 7.0 + held_a.length / 2
    marks = _marks(got["clip marks"])
    assert marks == pytest.approx([a, b], abs=0.05), got["clip marks"]
    assert marks == sorted(marks) and marks[-1] < got["cut"].value - got["end b"].value


def test_every_mark_rises_from_end_a_and_ends_inside_the_cut(shared, two_clips):
    """T7 m3: one walk gives both lists, each rising from end a and inside the cut."""
    from aicad.kits.wiring.kernel import measured as kc

    for result in (shared, two_clips):
        for check in result.checks:
            if not check.name.endswith(": length") or not check.inputs:
                continue
            got = {i.name: i.value for i in check.inputs}
            for name in ("marks", "clip marks"):
                marks = _marks(got[name])
                assert marks == sorted(marks) and all(0 < m < got["cut"].value for m in marks), (check.name, marks)
    assert not hasattr(kc, "clip_marks") and not hasattr(kc, "clamp_marks")  # one walk: `marks`


# --- T7 I1, m5: what the clips buy ------------------------------------------------------------------------------------

def test_the_mount_record_buys_each_item_by_its_kind_and_the_cut_list_says_so(two_clips):
    """T7 I1, m5: each mount record names what it buys as "buy <kind>: <item>", the screw with its length (here
    M3x6 by rule C: tapped 6mm into the 12mm 6061 base, blind, under an HT_MB4A's typical 1.5mm base at its hole);
    the to-buy block counts it by item in its kind's unit, and its footnote explains the clip, tie and
    screw lines."""
    mounts = [c for c in two_clips.checks if c.name.endswith(": mount")]
    assert len(mounts) == 2
    for check in mounts:
        bought = {i.name: i for i in check.inputs if i.name.startswith("buy ")}
        # hardware-fits spec §6: HT_MB4A's base at its hole is in its row (typical), so rule C names a stock length
        assert list(bought) == ["buy screw: M3x6"], list(bought)
        source = next(iter(bought.values())).source
        assert "rule C" in source and "the base is typical" in source, source
    text, _ = _cut_rows(two_clips)
    block = text.split("# to buy\n")[1].split("\n\n")[0]
    assert "\nM3x6\t2\tscrews\n" in block, block
    assert "\n# clips: one per catalogue clip, by row (a printed TIE_SLOT is its host's own feature: none bought); " \
           "ties: one per tie-based clip, by row; screws: " in block, block
