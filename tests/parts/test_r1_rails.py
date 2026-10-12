"""Rails and their blocks with HIWIN's ratings (R1 spec §2): MGN9 and MGN12 gain C, C0, the static moments, the
radial rigidity by preload class and the mass; MGN15 and HGR15/20 are new, each with its screw and its holes."""
import pytest

from aicad import M3, M4, M5, M6, N, g, m, mm
from aicad.parts import Carriage, PartError, Rail, data


@pytest.mark.parametrize("name, c, c0, mx, my, z0, mass", [
    ("MGN9C", 1.86, 2.55, 11.8, 7.4, 37, 20),
    ("MGN12H", 3.72, 5.88, 38.2, 36.3, 63, 50),
    ("MGN15H", 6.37, 9.11, 73.5, 57.8, 87, 90),
    ("HGH15CA", 14.7, 23.47, 120, 100, 196, 180),
    ("HGW20CC", 27.1, 36.68, 270, 200, 232, 400),
])
def test_the_blocks_carry_hiwins_ratings(name, c, c0, mx, my, z0, mass):
    s = data.carriage(name)
    assert s.c.value == pytest.approx(c * 1000) and s.c0.value == pytest.approx(c0 * 1000)
    assert s.m0x.to(N * m) == pytest.approx(mx) and s.m0y.to(N * m) == pytest.approx(my) and s.m0z == s.m0y
    assert s.stiffness("Z0").value == pytest.approx(z0 * 1000) and s.mass.value == pytest.approx(mass)
    assert s.c.source.kind == "maker" and "HIWIN" in s.c.source.title


def test_a_preload_class_it_is_not_sold_in_is_refused():
    with pytest.raises(PartError) as exc:
        data.MGN12H.stiffness("ZA")
    assert "classes Z0, Z1" in exc.value.message, exc.value.message
    assert data.HGH15CA.stiffness("ZB").value == pytest.approx(483 * 1000)


@pytest.mark.parametrize("name, screw, kg_m", [("MGN9", M3, 0.38), ("MGN12", M3, 0.65), ("MGN15", M3, 1.06),
                                               ("HGR15", M4, 1.45), ("HGR20", M5, 2.21)])
def test_the_rails_screw_and_mass(name, screw, kg_m):
    s = data.rail(name)
    assert s.screw is screw and s.mass_per_m.value == pytest.approx(kg_m * 1000)  # g per m
    holes = Rail(name, 240 * mm).record().holes
    assert holes.spec.fit == "stated" and holes.spec.item is screw and holes.spec.bore_d == s.hole_d


@pytest.mark.parametrize("name, tap", [("MGN15C", M3), ("HGH15CA", M4), ("HGH20CA", M5), ("HGW15CC", M5),
                                       ("HGW20CC", M6)])
def test_the_new_blocks_build_on_their_rails(name, tap):
    s = data.carriage(name)
    assert s.tap is tap
    from aicad import evaluate
    from aicad.kernel.faces import bounds

    x0, y0, z0, x1, y1, z1 = bounds(evaluate(Carriage(name)).shape)
    assert z1 == pytest.approx(s.height.value, abs=1e-6) and (y1 - y0) == pytest.approx(s.width.value, abs=1e-6)
