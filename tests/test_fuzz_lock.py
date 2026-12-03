"""Fuzz the whiffletree lock's code (`examples/lock`): for any key the keyway takes, each gate is the average of the
end pins its beam rests on; one cut moved a step moves the two gates its follower carries (one for the last cut) by a
quarter step each, and no other; only the true key opens; the key's profile puts each land where its cut says.
`ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
from itertools import pairwise
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tests.helpers import example_lib

LOCK = Path(__file__).parent.parent / "examples" / "lock"


@pytest.fixture(scope="module")
def lock():
    with example_lib(LOCK):
        from parts import lock as module
    return module


def cut_keys(depths=8, macs=4):
    """Keys the keyway takes: six cuts, each 0..depths-1, neighbours within macs."""
    def ok(cuts):
        return all(abs(a - b) <= macs for a, b in pairwise(cuts))
    return st.lists(st.integers(0, depths - 1), min_size=6, max_size=6).map(tuple).filter(ok)


@given(cuts=cut_keys())
def test_each_gate_is_its_pins_average(lock, cuts):
    heights = [lock.LEDGE_X + lock.PIN_R] + [lock.land(d) + lock.FOL_LEN + lock.PIN_R for d in cuts]
    for i, g in enumerate(lock.gates(cuts)):
        assert g == pytest.approx((heights[i] + heights[i + 1]) / 2, abs=1e-12)


@given(cuts=cut_keys(), i=st.integers(0, 5), up=st.booleans())
def test_one_cut_moves_the_two_gates_on_its_follower(lock, cuts, i, up):
    moved = list(cuts)
    moved[i] += 1 if up else -1
    if not 0 <= moved[i] < lock.DEPTHS:
        return
    before, after = lock.gates(cuts), lock.gates(tuple(moved))
    changed = {k for k, (a, b) in enumerate(zip(before, after, strict=True)) if abs(a - b) > 1e-12}
    assert changed == ({i, i + 1} if i < 5 else {5})
    assert all(abs(after[k] - before[k]) == pytest.approx(lock.STEP / 2) for k in changed)


@given(cuts=cut_keys())
def test_only_the_true_key_opens(lock, cuts):
    assert lock.opens(cuts) == (cuts == lock.KEY)


@given(cuts=cut_keys())
def test_the_profile_puts_each_land_at_its_cut(lock, cuts):
    profile = lock.key_profile(cuts)

    def edge(z):
        for (z0, x0), (z1, x1) in pairwise(profile):
            if z0 <= z <= z1:
                return x0 + (x1 - x0) * (z - z0) / (z1 - z0)
        raise AssertionError(f"z {z} off the profile")

    for d, z in zip(cuts, lock.Z_FOL, strict=True):
        for dz in (-0.99 * lock.LAND, 0.0, 0.99 * lock.LAND):
            assert edge(z + dz) == pytest.approx(lock.land(d))
