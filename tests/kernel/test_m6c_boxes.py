"""M6c's box culling (spec 2026-10-24-aicad-m6c-scale-design.md §6): `kernel.boxes`' sort-and-sweep finds the pairs
the Python double loops did, in their order, and `no_interference` does the same work in the same order as its
loop over every pair did, so its results are unchanged (the fixture's checks, a pattern that clashes, two
patterns, boxes that touch). The Hypothesis equivalences are in `test_fuzz_m6c_boxes.py`."""
from pathlib import Path

import numpy as np
import pytest
from OCP.Bnd import Bnd_Box
from OCP.gp import gp_Pnt

from aicad import Assembly, Box, Cylinder, Part, build, build_file, mm, no_interference
from aicad.kernel import boxes as B
from aicad.kernel import exploded as X
from aicad.kernel import measure as M

ROOT = Path(__file__).resolve().parents[2] / "examples" / "machine_scale"


def _bnd(lo, hi, gap=0.0):
    box = Bnd_Box(gp_Pnt(*lo), gp_Pnt(*hi))
    box.SetGap(gap)
    return box


# --- the helper ---------------------------------------------------------------------------------


def test_touching_boxes_meet_and_apart_boxes_do_not():
    rows = [(0, 0, 0, 1, 1, 1), (1, 0, 0, 2, 1, 1), (2.5, 0, 0, 3, 1, 1)]
    assert B.overlapping_pairs(rows) == [(0, 1)]  # touching at x = 1
    assert B.overlapping_pairs(rows, tol=0.5) == [(0, 1), (1, 2)]
    assert B.overlapping_pairs(rows, strict=True) == []
    assert B.overlapping_pairs(rows, rows) == [(0, 0), (0, 1), (1, 0), (1, 1), (2, 2)]


def test_a_negative_tol_asks_for_a_deeper_overlap():
    rows = [(0, 0, 0, 1, 1, 1), (0.995, 0, 0, 2, 1, 1), (0.5, 0, 0, 1.5, 1, 1)]
    assert B.overlapping_pairs(rows, tol=-0.01, strict=True) == [(0, 2), (1, 2)]


def test_degenerate_boxes_and_empty_sets():
    flat = [(0, 0, 0, 1, 1, 0), (0, 0, 0, 1, 1, 0), (0, 0, 1, 1, 1, 1)]
    assert B.overlapping_pairs(flat) == [(0, 1)]
    assert B.overlapping_pairs([]) == []
    assert B.overlapping_pairs(flat, []) == []


def test_the_sweep_axis_does_not_change_the_pairs():
    """A row along y (swept along y) and a row along x give the same pairs as the double loop."""
    for axis in range(3):
        c = np.zeros((40, 3))
        c[:, axis] = np.arange(40) * 0.75
        rows = np.hstack([c, c + 1.0])
        assert B.overlapping_pairs(rows) == B.double_loop(rows)


def test_bad_input_is_refused():
    with pytest.raises(ValueError):
        B.overlapping_pairs([(0, 0, 0, np.nan, 1, 1)])
    with pytest.raises(ValueError):
        B.overlapping_pairs([(0, 0, 0, 1, 1, 1)], gaps_a=[0.1, 0.2])


def test_bnd_meeting_is_isout_with_the_gaps():
    """`IsOut`'s test: within the sum of the two gaps on every axis, touching included."""
    xs = [_bnd((0, 0, 0), (1, 1, 1), 0.1), _bnd((1.2, 0, 0), (2, 1, 1), 0.1), _bnd((2.2001, 0, 0), (3, 1, 1), 0.1)]
    ref = [(i, j) for i, x in enumerate(xs) for j, y in enumerate(xs) if i < j and not x.IsOut(y)]
    assert ref == [(0, 1)]
    few = B._FEW
    try:
        B._FEW = 0  # the sweep, not the small sets' IsOut
        assert B.bnd_meeting(xs) == ref
    finally:
        B._FEW = few


def test_bnd_meeting_falls_back_on_a_void_box():
    xs = [_bnd((0, 0, 0), (1, 1, 1)), Bnd_Box()] * 40
    assert B.bnd_arrays(xs) is None
    assert B.bnd_meeting(xs) == [(i, j) for i, x in enumerate(xs) for j, y in enumerate(xs)
                                 if i < j and not x.IsOut(y)]


def test_exploded_meeting_is_the_meet_double_loop():
    boxes = [((0, 0, 0), (1, 1, 1)), None, ((0.995, 0, 0), (2, 1, 1)), ((0.5, 0.5, 0.5), (1.5, 1.5, 1.5)),
             ((0.5, 0.5, 0.5), (0.505, 1.5, 1.5)), ((0.2, 0.2, 0.2), (0.8, 0.8, 0.8))]
    ref = [(i, j) for i in range(len(boxes)) for j in range(i + 1, len(boxes)) if X._meet(boxes[i], boxes[j])]
    assert X._meeting(boxes) == ref == [(0, 3), (0, 5), (2, 3), (3, 5)]


# --- no_interference: the same work, in the same order ---------------------------------------


def _calls(monkeypatch):
    """Record each boolean and each exact distance `_no_interference` does, in order, with what it got."""
    seen = []
    overlap, closest = M._overlap, M._closest

    def rec_overlap(node, x, y, sx, sy):
        out = overlap(node, x, y, sx, sy)
        seen.append(("overlap", x.part.path, y.part.path, out[0]))
        return out

    def rec_closest(a, b):
        out = closest(a, b)
        seen.append(("distance", out))
        return out

    monkeypatch.setattr(M.static, "_overlap", rec_overlap)
    monkeypatch.setattr(M.static, "_closest", rec_closest)
    return seen


def _as_before(monkeypatch):
    """The loop over every pair as it was: `IsOut` pair by pair, and every pair's `Bnd_Box.Distance` tested."""
    def pair_boxes(same, xs, ys):
        ys = xs if same else ys
        pairs = [(x, y) for i, x in enumerate(xs) for j, y in enumerate(ys) if not same or i < j]
        return [k for k, (x, y) in enumerate(pairs) if not x.IsOut(y)], np.full(len(pairs), -np.inf)

    monkeypatch.setattr(M.static, "_pair_boxes", pair_boxes)


def _key(result):
    return [(c.name, c.status, c.message, c.measured, c.expected, c.location, len(c.marks), c.to_dict())
            for c in result.checks]


def _both(monkeypatch, run):
    with monkeypatch.context() as m:
        seen = _calls(m)
        now = _key(run())
    with monkeypatch.context() as m:
        _as_before(m)
        seen_before = _calls(m)
        before = _key(run())
    assert seen and seen == seen_before
    assert now == before
    return now, seen


def test_the_fixtures_checks_are_unchanged(monkeypatch):
    now, seen = _both(monkeypatch, lambda: build_file(str(ROOT / "parts" / "machine_scale.py"), root=str(ROOT)))
    interference = [row for row in now if row[0].startswith("no_interference")]
    assert len(interference) == 6 and all(row[1] == "pass" for row in now)
    assert interference[0][2] == "machine_scale.base_screws and machine_scale.base_screws do not overlap"
    # the same distances as before (`_both`): 151 in the probe, 119 since parts-overlap moved its overlapping parts apart
    assert sum(s[0] == "distance" for s in seen) == 119


class Pin(Part):
    def build(self):
        self.body = Cylinder(5 * mm, 10 * mm)


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class Rows(Assembly):
    """Pins in rows that clash with their neighbours (9.5mm apart, 10mm across), blocks that touch theirs (10mm
    apart, 10mm wide), and a row of pins set clear above the blocks."""

    def build(self):
        self.pins = Pin().at_each([(i * 9.5 * mm, j * 20 * mm, 0 * mm) for j in range(3) for i in range(8)])
        self.blocks = Block().at_each([(i * 10 * mm, 100 * mm, 0 * mm) for i in range(10)])
        self.clear = Pin().at_each([(i * 10 * mm, 100 * mm, 7 * mm) for i in range(10)])

    def checks(self):
        yield no_interference(self.pins, self.pins)
        yield no_interference(self.blocks, self.blocks)
        yield no_interference(self.blocks, self.clear)
        yield no_interference(self.pins, self.blocks)
        yield no_interference(self.pins, self.pins, allow=1000 * mm**3, name="allowed")


def test_clashes_touches_and_two_patterns_are_unchanged(monkeypatch):
    now, seen = _both(monkeypatch, lambda: build(Rows()))
    status = {row[0]: row[1] for row in now}
    assert status == {"no_interference(pins, pins)": "fail", "no_interference(blocks, blocks)": "pass",
                      "no_interference(blocks, clear)": "fail", "no_interference(pins, blocks)": "pass",
                      "allowed": "pass"}
    assert any(s[0] == "overlap" for s in seen) and any(s[0] == "distance" for s in seen)
