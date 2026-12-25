"""R3 Task 8 (spec §5): `Bracket(..., stiffness=)`, a bracket coupon's result: a given rotational stiffness in the
bracket's plane (N·m/rad) that replaces the joint table's row for that bracket (`joint_springs.bracket(given=)`),
out of plane and in torsion still the placeholder's 0.25x of it, pinned at its soft end, so the row's kind is its
weakest row's, `placeholder` (R3 Task 8's review: those rows stay calibratable by a dial); keyed by the check cache
(the part's state, by value).

- The part takes it (a torque, N·m per radian, over 0) and refuses anything else, naming the coupon.
- The row: one given bracket reads its figure at every end in plane; a corner of two reads one shared term (R3 Task
  9), each given one its own figure and every other its share of the table's corner row; kind `placeholder` whatever
  the count (its out-of-plane rows), and every one given, no source of aicad's.
- The corner's tip_ok: a given stiffness at the row's own centre reads the uncalibrated centre exactly; twice it
  halves the bracket's share in plane; the term says "given in plane, Bracket(stiffness=)" and "out of plane 0.25x
  it, a placeholder", and counts as a placeholder.
- The check cache re-measures when a bracket's stiffness changes and replays when it doesn't."""
import re

import pytest

from aicad import N, build, m, mm
from aicad.errors import AicadError
from aicad.kits.cnc import Bracket
from aicad.kits.cnc import frame_data as fd
from aicad.kits.structure import joint_springs as js
from tests.mech.test_measured import blocks, corner, tip_of


def test_the_part_takes_a_rotational_stiffness():
    br = Bracket(spec=fd.BRACKET_2028, stiffness=350 * N * m)
    assert br.stiffness.value == pytest.approx(350.0) and br.stiffness.dim == "torque"
    assert Bracket(spec=fd.BRACKET_2028).stiffness is None
    with pytest.raises(AicadError) as exc:
        Bracket(spec=fd.BRACKET_2028, stiffness=0 * N * m)
    assert exc.value.code == "bad-part" and "k = F·L²/δ (aicad help stiffness)" in exc.value.message, exc.value.message
    with pytest.raises(AicadError) as exc:
        Bracket(spec=fd.BRACKET_2028, stiffness=350 * mm)
    assert exc.value.code == "unit-mismatch" and "stiffness=350*N*m" in exc.value.message, exc.value.message


def test_a_given_bracket_replaces_its_row():
    k = 350e3  # N·mm/rad
    one = js.bracket(20.0, 1, in_torsion=True, given=(k,))
    assert one.kind == "placeholder" and one.sources == ()
    for end in ("stiff", "centre", "soft"):
        assert one.at(end)[4] == pytest.approx(k)
    assert one.centre[5] == pytest.approx(0.25 * k) and one.soft[5] == 0.0 and one.stiff[5] == pytest.approx(k)
    assert "given (Bracket(stiffness=), a coupon's), out of plane and in torsion 0.25x it (placeholder: pinned at " \
        "the soft end)" in one.model, one.model
    assert js.bracket(20.0, 1, given=(None,)) == js.bracket(20.0, 1)  # none given: the table's row, unchanged
    # a corner of two, one given: its figure plus the other's share of the table's row for two
    row = js.bracket(20.0, 2)
    mixed = js.bracket(20.0, 2, given=(k, None))
    assert mixed.kind == row.kind == "placeholder"  # their out-of-plane rows' (#208)
    for end in ("stiff", "centre", "soft"):
        assert mixed.at(end)[4] == pytest.approx(k + row.at(end)[4] / 2)
    both = js.bracket(20.0, 2, given=(k, 2 * k))
    assert both.kind == "placeholder" and both.sources == () and both.centre[4] == pytest.approx(3 * k) == both.soft[4]


def _term(c, axis):
    """The bracket term's line in `axis`'s ranking: (its words, its kind, its stiff µm, its soft µm or None)."""
    line = next(ln for ln in blocks(c)[axis].splitlines() if re.match(r"\s+\d\. the brackets", ln))
    kind = re.findall(r"\((\w+)\)", line)[-1]
    got = re.search(r"([\d.e+]+)µm–(?:([\d.e+]+)µm|a mechanism)", line)
    return line, kind, float(got[1]), None if got[2] is None else float(got[2])


def _centre(c, axis):
    return float(re.search(r"centre ([\d.e+]+)µm", blocks(c)[axis].splitlines()[0])[1])


@pytest.fixture(scope="module")
def corners():
    centre = js.BRACKET_ROWS[20][0] / 1000  # N·m/rad: the row's own centre
    return {what: tip_of(build(corner(stiffness=(k,)), only=["tip_ok"]))
            for what, k in (("table", None), ("centre", centre), ("twice", 2 * centre))}


def test_a_given_stiffness_reads_in_the_corners_tip_ok(corners):
    table, centre, twice = corners["table"], corners["centre"], corners["twice"]
    line, kind, _, _ = _term(centre, "z")
    assert kind == "placeholder" and "(given in plane, Bracket(stiffness=); out of plane 0.25x it, a placeholder" \
        in line, line
    assert "1 placeholder" in blocks(centre)["z"] and "given," not in blocks(centre)["z"].split("terms:")[1], \
        centre.message
    for axis in "xyz":  # the row's own centre given: the same centre (out of plane its 0.25x, as the table's)
        assert _centre(centre, axis) == pytest.approx(_centre(table, axis), rel=1e-6), axis
    # along x the corner turns in the bracket's plane: twice the stiffness, half its share there
    assert _term(twice, "x")[2] == pytest.approx(_term(centre, "x")[2] / 2, rel=0.02)


def test_a_corner_of_two_reads_one_term_with_its_given_brackets():
    mixed = tip_of(build(corner(stiffness=(700.0, None)), only=["tip_ok"]))
    line, kind, _, _ = _term(mixed, "z")
    assert "the brackets bra0, bra1: 2 BRACKET_2028 (1 given in plane, Bracket(stiffness=), the rest the 20-series row" \
        in line and kind == "placeholder", line
    both = tip_of(build(corner(stiffness=(700.0, 700.0)), only=["tip_ok"]))
    line, kind, _, _ = _term(both, "z")
    assert "the brackets bra0, bra1: 2 BRACKET_2028 (given in plane" in line and kind == "placeholder", line
    assert len(re.findall(r"the brackets bra0, bra1: ", both.message)) == 3, both.message


def test_the_check_cache_keys_a_brackets_stiffness(tmp_path):
    from aicad.cache import BuildCache

    cache = BuildCache(tmp_path / "cache")

    def run(k):
        return build(corner(stiffness=(k,)), only=["tip_ok"], cache=cache)

    first = run(500.0)
    assert any("tip_ok" in x for x in first.check_cache["misses"]), first.check_cache
    assert any("tip_ok" in x for x in run(500.0).check_cache["hits"])
    changed = run(900.0)
    assert any("tip_ok" in x for x in changed.check_cache["misses"]), changed.check_cache
    assert _centre(tip_of(changed), "x") < _centre(tip_of(first), "x")
