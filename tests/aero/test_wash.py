"""What stands in a propeller's air, against a wing under a V-22's rotor, and the shadow read off a design."""
import math

import numpy as np
import pytest

from aicad import Assembly, Box, Cylinder, Part, build, mm
from aicad.kits import aero
from aicad.kits.aero.kernel.wash_measured import in_the_wash
from aicad.kits.aero.wash import standing

RADIUS = 100.0


def pushed(found) -> float:
    """The push on what stands there over the thrust of a rotor whose air goes the same speed all over its disc."""
    ring = np.diff(np.linspace(0, 1, len(found.middles) + 1) ** 2)
    return float((found.takes * ring).sum() / (1 + (found.eases * ring).sum()))


def test_a_wing_under_a_tilt_rotor():
    """F. F. Felker and J. S. Light, NASA 19860018588 (1986): a wing from the axis outward over 14% of the disc, 0.42 radii below, was pushed
    by 0.091 to 0.103 of the thrust. Their own drag coefficient for it is 1.4: a flat top's 2.0 is too much for a wing with a round nose."""
    wide = 0.14 * math.pi  # of the radius, reaching one radius out
    x, y = np.meshgrid(np.arange(0, 1, 0.005), np.arange(-wide / 2, wide / 2, 0.005))
    out = np.hypot(x, y).ravel()

    def under(facing):
        return pushed(standing(1.0, out, np.full(out.shape, 0.42), np.full(out.shape, facing), 0.005**2))
    assert under(math.pi / 4) < 0.091 and under(1.0) > 0.103
    assert under(math.pi / 4 + (1 - math.pi / 4) / 4) == pytest.approx(0.08, abs=0.01)  # 1.4


class Fan(Part):
    process, material = "none", "pa12"

    def build(self):
        self.disc = Cylinder(RADIUS * mm, 2 * mm)

    def in_air(self):
        return [aero.Wash(RADIUS)]


class Bar(Part):
    process, material = "none", "pa12"
    round = False

    def build(self):
        self.body = Cylinder(10 * mm, 300 * mm) if self.round else Box(20 * mm, 20 * mm, 300 * mm)


def stood(*places, lean=None, **how):
    class Craft(Assembly):
        def build(self):
            self.fan = Fan()
            for k, (kind, z) in enumerate(places):
                setattr(self, f"bar{k}", kind().at(-150 * mm, 0 * mm, z * mm, axis="+x"))

    class Leaning(Assembly):
        def build(self):
            self.craft = Craft().at(50 * mm, 10 * mm, 5 * mm, axis=lean)
    result = build(Leaning() if lean else Craft())
    node = result.built.children["craft"] if lean else result.built
    return in_the_wash(node, node.children["fan"].part)


Rod = type("Rod", (Bar,), {"round": True})


def test_a_bars_shadow_is_read_off_the_design():
    found, names, driven = stood((Bar, -30))
    assert names == ["bar0"] and not driven
    sinks = 20 / math.hypot(20, RADIUS)
    share = 4 * 10 * RADIUS / math.sqrt(1 + sinks) / (math.pi * RADIUS**2)  # 20mm wide, across the narrowed air
    assert pushed(found) * (1 + (found.eases * np.diff(np.linspace(0, 1, 25) ** 2)).sum()) == pytest.approx(2.0 / 4 * share * (1 + sinks) ** 2, rel=0.03)


def test_a_round_bar_is_pushed_less_and_one_further_down_harder():
    flat, rod, deep = (pushed(stood((kind, z))[0]) for kind, z in ((Bar, -30), (Rod, -30), (Bar, -90)))
    assert rod / flat == pytest.approx(0.6, abs=0.05)
    assert deep > 1.2 * flat


def test_what_stands_over_it_behind_another_or_leans_with_it():
    alone = pushed(stood((Bar, -30))[0])
    assert pushed(stood((Bar, 40))[0]) == 0
    found, names, _ = stood((Bar, -30), (Bar, -70))
    assert pushed(found) == pytest.approx(alone) and names == ["bar0"]
    assert pushed(stood((Bar, -30), lean=(1, 2, 0.5))[0]) == pytest.approx(alone, rel=0.02)


def test_another_propeller_there_is_named_and_not_read_as_a_bar():
    class Second(Fan):
        def build(self):
            self.disc = Cylinder(RADIUS * mm, 2 * mm)
    class Two(Assembly):
        def build(self):
            self.fan = Fan()
            self.lower = Second().at(0 * mm, 0 * mm, -60 * mm)
    node = build(Two()).built
    found, names, driven = in_the_wash(node, node.children["fan"].part)
    assert not names and driven == ["lower"] and pushed(found) == 0
