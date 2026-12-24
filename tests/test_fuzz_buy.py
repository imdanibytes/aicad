"""Fuzzing W2's to-buy block (spec §9): for any clips, the cut list's to-buy block lists each row once with how many
(a printed tie slot bought as none), a tie per tie-based clip by its row, and each mount's screws, nuts, T-nuts and
inserts summed by item, each with its kind's unit (W2 fix T7 I1: a T-nut is a T-nut, whatever its name), no item
twice (T7 m6). And for any screwed mount (fix T7 m5): every item it buys has its kind, and a screw named with a
length (MxL) engages all its thread past the clip's base even at the clip's full height: never short; one that
something stops (a blind hole, a T-nut's slot floor, an insert's hole) is length to suit, the range past the base
given."""
from collections import Counter
from dataclasses import replace

from hypothesis import given
from hypothesis import strategies as st

from aicad.checks import Input
from aicad.kits.wiring.kernel.harness import cut_list
from aicad.kits.wiring import CLIPS, TIES
from aicad.kits.wiring import clip_rules as clr

ROWS = ["HT_MB4A", "HT_MB3A", "HT_157_04130", "TIE_SLOT", "HT_RB5"]
TIES_ = ["", "HT_T50R", "HT_T18R"]
BUYS = [(), (("screw", "M3x10", 1),), (("screw", "M3x10", 1), ("insert", "M3_HEATSET", 1)),
        (("screw", "M3x10", 1), ("nut", "M3 nut", 1)),
        (("screw", "M4, length to suit (HT_MB4's base + 4 to 6mm)", 1), ("t-nut", "HNTT5-4", 1)),
        (("screw", "M3, length to suit (HT_MB4A's base + 3 to 6mm)", 1), ("t-nut", "HNTT5-3", 1))]
UNITS = {"screw": "screws", "nut": "nuts", "t-nut": "T-nuts", "insert": "inserts"}


def _record(i, row, tie, buy) -> dict:
    got = {"clip": Input("clip", f"rig.c{i}", "declared", row), "row": Input("row", row, "datasheet", ""),
           "tie": Input("tie", tie, "datasheet", ""), "mount": Input("mount", "", "derived", "")}
    got.update({f"buy {kind}: {name}": Input(f"buy {kind}: {name}", n, "derived", "") for kind, name, n in buy})
    return got


@given(st.lists(st.tuples(st.sampled_from(ROWS), st.sampled_from(TIES_), st.sampled_from(BUYS)), max_size=12))
def test_the_to_buy_block_counts_each_clip_tie_and_screw(clips):
    records = [_record(i, *c) for i, c in enumerate(clips)]
    text = cut_list("rig", {}, [], [], records)
    block = text.split("# to buy\n")[1].split("\n\n")[0].splitlines()[1:]
    lines = [line.split("\t") for line in block if line.count("\t") == 2]
    names = [line[0] for line in lines]
    assert len(names) == len(set(names)), names  # each item once
    got = {name: (int(n), unit) for name, n, unit in lines}
    rows = Counter(r for r, _, _ in clips if r != "TIE_SLOT")
    ties = Counter(t for _, t, _ in clips if t)
    hardware = Counter()
    for _, _, buy in clips:
        for kind, name, n in buy:
            hardware[(kind, name)] += n
    for name, n in rows.items():
        assert got[name] == (n, "clips")
    for name, n in ties.items():
        assert got[name] == (n, "ties")
    for (kind, name), n in hardware.items():
        assert got[name] == (n, UNITS[kind]), (name, got[name])
    assert set(got) == {*rows, *ties, *(name for _, name in hardware)}
    assert "TIE_SLOT" not in got
    # fix batch F (fix C re-review m3): the footnote explains only the lines the block has (a plotter's printed tie slots
    # buy no clip and no screw), and names none of them when nothing is bought
    notes = [line for line in text.splitlines() if line.startswith("# clips:")]
    assert len(notes) == bool(rows or ties or hardware), notes
    assert ("# clips: one per catalogue clip, by row" in text) == bool(rows)
    assert ("; ties: one per tie-based clip" in text) == bool(ties and notes)
    assert ("; screws: one per screwed mount" in text) == bool(hardware)


SCREWED = sorted(n for n, c in CLIPS.items() if c.fixing is not None)


@given(st.sampled_from(SCREWED), st.sampled_from(["fdm", "cnc", "none"]), st.floats(0.5, 40.0),
       st.sampled_from([None, 6.0, 8.0]))
def test_a_screwed_mount_buys_each_item_by_its_kind_and_never_a_short_screw(name, process, wall, slot):
    spec = replace(CLIPS[name], base=None)  # the unpublished base's rules (a catalogue base: test_fuzz_buying.py)
    plan = clr.mount_plan(spec, "screw", TIES["HT_T50R"] if spec.tie_max is not None else None, process, wall,
                          slot=slot if process == "none" else None)
    if plan.refused is not None:
        return
    assert set(plan.kinds) == {item for item, _ in plan.buy} and set(plan.kinds.values()) <= set(UNITS)
    bought = clr.bought(spec, plan)
    assert [(item, n) for kind, item, n, _ in bought if kind != "screw"] == [(i, n) for i, n in plan.buy
                                                                              if plan.kinds[i] != "screw"]
    lo, hi, _ = plan.thread
    [(screw, why)] = [(item, why) for kind, item, _, why in bought if kind == "screw"]
    assert screw.startswith(plan.screw)
    if screw.startswith(f"{plan.screw}x"):  # a named length: through, never short at the clip's full height
        assert hi is None and spec.height is not None and spec.family != "p_clip"
        assert float(screw.removeprefix(f"{plan.screw}x")) - spec.height.value >= lo - 1e-9, (screw, plan.thread)
    else:
        assert ", length to suit (" in screw and "unpublished" in why, (screw, why)
        assert hi is not None or spec.height is None or spec.family == "p_clip", (screw, plan.thread)
