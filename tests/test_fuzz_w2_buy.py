"""Fuzzing W2's to-buy block (spec §9): for any clips, the cut list's to-buy block lists each row once with how many
(a printed tie slot bought as none), a tie per tie-based clip by its row, and each mount's screws, nuts and inserts
summed by size."""
from collections import Counter

from hypothesis import given
from hypothesis import strategies as st

from aicad.checks import Input
from aicad.kernel.cable_export import cut_list

ROWS = ["HT_MB4A", "HT_MB3A", "HT_157_04130", "TIE_SLOT", "HT_RB5"]
TIES = ["", "HT_T50R", "HT_T18R"]
BUYS = [(), (("M3", 1),), (("M3", 1), ("M3_HEATSET", 1)), (("M3", 1), ("M3 nut", 1)), (("M4", 1), ("HNTT5-4", 1))]


def _record(i, row, tie, buy) -> dict:
    got = {"clip": Input("clip", f"rig.c{i}", "declared", row), "row": Input("row", row, "datasheet", ""),
           "tie": Input("tie", tie, "datasheet", ""), "mount": Input("mount", "", "derived", "")}
    got.update({f"buy {name}": Input(f"buy {name}", n, "derived", "") for name, n in buy})
    return got


@given(st.lists(st.tuples(st.sampled_from(ROWS), st.sampled_from(TIES), st.sampled_from(BUYS)), max_size=12))
def test_the_to_buy_block_counts_each_clip_tie_and_screw(clips):
    records = [_record(i, *c) for i, c in enumerate(clips)]
    text = cut_list("rig", {}, [], [], records)
    block = text.split("# to buy\n")[1].split("\n\n")[0].splitlines()[1:]
    got = {line.split("\t")[0]: (int(line.split("\t")[1]), line.split("\t")[2]) for line in block
           if line.count("\t") == 2}
    rows = Counter(r for r, _, _ in clips if r != "TIE_SLOT")
    ties = Counter(t for _, t, _ in clips if t)
    hardware = Counter()
    for _, _, buy in clips:
        for name, n in buy:
            hardware[name] += n
    for name, n in rows.items():
        assert got[name] == (n, "clips")
    for name, n in ties.items():
        assert got[name] == (n, "ties")
    for name, n in hardware.items():
        assert got[name][0] == n
    assert "TIE_SLOT" not in got
