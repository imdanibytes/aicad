"""Heat inside a part (`aicad.kits.flow.conduct`) against exact answers."""
import math

import numpy as np
import pytest

from aicad.kits.flow.conduct import Solid
from tests.solid.shapes import box, meshed

pytest.importorskip("netgen")
K, C, LONG = 0.2, 1.5e6, 20.0  # W/(m·K), J/(m³K), mm


@pytest.fixture(scope="module")
def rod():
    mesh = meshed(box((0, 0, 0), (LONG, 4, 4)), size=2.0)
    n = len(mesh.tets)
    return mesh, Solid(mesh, np.full(n, K), np.full(n, C))


def _ends(mesh, hot):
    x = mesh.points[:, 0]
    return {**{int(i): hot for i in np.flatnonzero(x < 1e-9)}, **{int(i): 0.0 for i in np.flatnonzero(x > LONG - 1e-9)}}


def test_a_rod_between_two_temperatures(rod):
    mesh, heat = rod
    got = heat.temperature(held=_ends(mesh, 50.0))
    assert np.allclose(got, 50 * (1 - mesh.points[:, 0] / LONG), atol=1e-8)


def test_a_film_agrees_with_the_heat_it_guides(rod):
    """A rod held at one end in air at 0 °C: a fin, its far end's temperature cosh by hand (its Biot number 0.005, so
    each section is at one temperature, as the hand formula takes it)."""
    mesh, heat = rod
    film, held = np.full(len(mesh.tris), 0.5), {i: 50.0 for i, t in _ends(mesh, 50.0).items() if t}
    got = heat.temperature(film=film, held=held)
    m = math.sqrt(0.5 * 4 / (K * 4e-3)) * 1e-3
    far = 50 / (math.cosh(m * LONG) + 0.5 / (m * 1e3 * K) * math.sinh(m * LONG))
    assert got[mesh.points[:, 0] > LONG - 1e-9].mean() == pytest.approx(far, rel=0.005)
    # told as a heat at its own temperatures, a film of another size gives the same answer
    heat_in = -heat.film(film) @ got
    assert np.allclose(heat.temperature(heat=heat_in, film=3 * film, at=got, held=held), got, atol=1e-6)


def test_a_slab_warms_from_one_end_as_the_error_function_says(rod):
    mesh, heat = rod
    t, step = np.zeros(len(mesh.points)), 1.0
    held = {i: 50.0 for i, v in _ends(mesh, 50.0).items() if v}
    for _ in range(100):
        t = heat.temperature(held=held, before=t, step=step)
    x = mesh.points[:, 0]
    exact = np.array([50 * math.erfc(v * 1e-3 / (2 * math.sqrt(K / C * 100))) for v in x])
    assert np.abs(t - exact).max() < 0.6
