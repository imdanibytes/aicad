"""Fuzzing the sheaths' invariants (sheaths spec §5, pure).

- A bundle's lanes: each member's lane inside the bundle; two members always go round; where they go round, no two
  lanes overlap, whatever their ods and order.
- A split: every two-way split `splits` offers covers the members once, each side non-empty and passing, the first
  member staying, the most even first.
- A sheath weighs its members' g/m: its density times its section is their g/m summed.
- Two members' pieces are one path whichever way each runs them."""
import itertools
import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.wiring.kernel.solve import lane_radius, ring
from aicad.kits.wiring.kernel.sheath_measured import splits
from aicad.kits.wiring.kernel.sheath_bodies import same_pieces
from aicad.kits.wiring import clip_rules as clr
from aicad.kits.wiring.path import PathLine, reversed_piece

ods = st.lists(st.floats(2, 20), min_size=2, max_size=8)


@given(ods)
def test_every_lane_lies_inside_its_bundle(ds):
    D = clr.bundle_d(ds)
    for d in ds:
        assert lane_radius(D, d) + d / 2 <= D / 2 + 1e-9


@given(ods, st.randoms(use_true_random=False))
def test_lanes_that_go_round_never_overlap(ds, rnd):
    """Laid round the wall in any order, two members always fit (Glenair's D for two is d1 + d2), and wherever they
    go round in one turn no two lanes overlap."""
    ds = list(ds)
    rnd.shuffle(ds)
    D = clr.bundle_d(ds)
    angles, fits = ring(ds, D)
    if len(ds) == 2:
        assert fits
    if not fits:
        return
    centres = [(lane_radius(D, d) * math.cos(a), lane_radius(D, d) * math.sin(a)) for d, a in zip(ds, angles)]
    for (i, a), (j, b) in itertools.combinations(enumerate(centres), 2):
        assert math.dist(a, b) >= (ds[i] + ds[j]) / 2 - 1e-6


class _C:
    def __init__(self, i, od):
        self.name = f"c{i}"
        self.spec = type("S", (), {"od": type("Q", (), {"value": od})()})()


@given(ods, st.floats(4, 40))
def test_every_split_covers_its_members_once(ds, window):
    cables = [_C(i, d) for i, d in enumerate(ds)]
    found = splits(cables, lambda D: D <= window)
    worst = []
    for stay, move in found:
        assert stay and move and stay[0] is cables[0]
        assert sorted(id(c) for c in (*stay, *move)) == sorted(id(c) for c in cables)
        ds_ = [clr.bundle_d([c.spec.od.value for c in g]) for g in (stay, move)]
        assert all(D <= window for D in ds_)
        worst.append(max(ds_))
    assert worst == sorted(worst)


@given(st.lists(st.tuples(st.floats(2, 20), st.floats(5, 300)), min_size=2, max_size=6))
def test_a_sheath_weighs_its_members_g_per_m(members):
    from aicad.kits.wiring.sheaths import density

    D = clr.bundle_d([d for d, _ in members])
    rho = density([d for d, _ in members], [g for _, g in members])
    assert rho * math.pi * (D / 2) ** 2 == pytest.approx(sum(g for _, g in members), rel=1e-9)


points = st.tuples(*(st.floats(-100, 100) for _ in range(3)))


@given(st.lists(points, min_size=2, max_size=6, unique=True))
def test_one_path_either_way_round(pts):
    pieces = [PathLine(a, b) for a, b in zip(pts, pts[1:])]
    back = [reversed_piece(p) for p in reversed(pieces)]
    assert same_pieces(pieces, pieces) and same_pieces(pieces, back) and same_pieces(back, pieces)
