"""The vibration kit's fuzz (analysis layer spec §4 row P8): f1 never rises when mass is added.

- On R3's lumped model itself (`structure.modes`): any flexibility F and mass M, and any mass added (a positive
  semidefinite ΔM: a heavier point, a new one, more rotary inertia), the lumped mode and Dunkerley's bound do not
  rise.
- Through the kit, on the cantilever rig: its bar's density raised, `first_mode[structure]` does not rise (and
  falls as 1/√ρ, the bar its loop's only mass).
- The plugin's pure step (`lowest`): f1 is no direction's more, the band brackets it when each row's does, and the
  rows' order changes nothing.

    uv run pytest tests/analysis/test_fuzz_vibration.py --hypothesis-profile=fuzz
"""
import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad.materials import dense
from aicad import N, build, mm, structure
from aicad.core.units import Quantity
from aicad.kits import vibration
from aicad.kits.vibration import lowest
from aicad.profile import Profile
from aicad.structure.modes import dunkerley, lumped_mode
from tests.structure.e6_rigs import cantilever

SLACK = 1e-9


@st.composite
def models(draw):
    """`(F, M, ΔM)`: an SPD flexibility, a PSD block-diagonal mass and a PSD mass added (6 dofs a point)."""
    points = draw(st.integers(1, 4))
    n = 6 * points
    seed = draw(st.integers(0, 2 ** 32 - 1))
    rng = np.random.default_rng(seed)
    a = rng.normal(size=(n, n))
    F = a @ a.T + draw(st.floats(1e-3, 1.0)) * np.eye(n)
    M = np.zeros((n, n))
    for i in range(points):
        b = rng.normal(size=(6, 6))
        M[6 * i:6 * i + 6, 6 * i:6 * i + 6] = b @ b.T + draw(st.floats(1e-3, 10.0)) * np.eye(6)
    rank = draw(st.integers(1, n))
    c = rng.normal(size=(n, rank)) * draw(st.floats(1e-3, 100.0))
    added = c @ c.T
    if draw(st.booleans()):  # a heavier point alone: the block structure kept
        j = draw(st.integers(0, points - 1))
        added = np.zeros((n, n))
        d = rng.normal(size=(6, 6))
        added[6 * j:6 * j + 6, 6 * j:6 * j + 6] = d @ d.T
    return F, M, added


@given(models())
def test_added_mass_never_raises_the_lumped_mode(model):
    F, M, added = model
    before, after = lumped_mode(F, M), lumped_mode(F, M + added)
    assert after <= before * (1 + SLACK)
    assert dunkerley(F, M + added) <= dunkerley(F, M) * (1 + SLACK)
    assert dunkerley(F, M + added) <= after * (1 + SLACK)


BASE = cantilever()


class Rig(BASE):
    def checks(self):
        s = structure.stiffness_ok(self.bar.end, self.base, load=10 * N, within=1 * mm)
        yield s
        yield vibration.modes(of=s)


def _f1(density: float) -> float:
    profile = Profile(materials={"aluminium_6061": dense("aluminium_6061", "project", density)})
    got = build(Rig(), profile, only=["vibration"])
    [modes] = [c for c in got.checks if c.name == "vibration.modes"]
    assert modes.status == "pass", modes.message
    return modes.measured


@settings(max_examples=6)
@given(st.floats(0.5, 20.0), st.floats(1.0, 4.0))
def test_a_heavier_bar_never_raises_f1(density, factor):
    light, heavy = _f1(density), _f1(density * factor)
    assert heavy <= light * (1 + SLACK)
    assert heavy == pytest.approx(light / factor ** 0.5, rel=1e-6)


@st.composite
def rows(draw):
    n = draw(st.integers(1, 4))
    out = []
    for i in range(n):
        f = draw(st.floats(0.1, 1e4))
        lo = f * draw(st.floats(0.1, 1.0))
        hi = f * draw(st.floats(1.0, 50.0))
        out.append((f"along {'xyz?'[i]}", f"pose {i}", "band", lo, f, hi, "", "held at its feet"))
    return out


@given(rows(), st.randoms())
def test_lowest_is_the_least_and_bracketed(got, rnd):
    row, lo, hi = lowest(got)
    assert all(row[4] <= r[4] for r in got)
    assert lo <= row[4] <= hi
    shuffled = list(got)
    rnd.shuffle(shuffled)
    assert lowest(shuffled) == (row, lo, hi)
