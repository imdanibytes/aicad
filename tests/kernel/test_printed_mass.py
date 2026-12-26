"""#332: a filament print weighs its walls, its solid top and bottom layers and its infill, not its whole body. Held to
sums done by hand on a block, and to a body's own symmetry."""
import math

import numpy as np
import pytest

from aicad import Assembly, Box, Cylinder, Holes, Part, build, g, mm
from aicad.kernel.mass import grams_per_cm3, mass_and_centre, mass_inertia
from aicad.profile import Profile

PETG = 1.27 / 1000  # g/mm³


def printed(**fdm) -> Profile:
    return Profile(process="fdm", material="petg", sections={"fdm": fdm})


class Block(Part):
    """60 x 40 x 30 on the bed: a core 57.6 x 37.6 x 28.4 inside three 0.4mm walls and 0.8mm skins."""

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 30 * mm)


CORE = (57.6, 37.6, 28.4)


def weigh(part, profile):
    return mass_and_centre([build(part, profile, checks=False).built], profile)


@pytest.mark.parametrize("infill", [0.1, 0.4, 1.0])
def test_a_block_weighs_its_walls_skins_and_infill(infill):
    grams, centre = weigh(Block(), printed(infill=infill))
    assert grams == pytest.approx(PETG * (60 * 40 * 30 - (1 - infill) * math.prod(CORE)), rel=1e-3)
    assert centre == pytest.approx((0, 0, 15), abs=1e-3)


def test_its_inertia_is_the_solids_less_the_cores():
    profile = printed(infill=0.2)
    grams, _, inertia = mass_inertia([build(Block(), profile, checks=False).built], profile)

    def about(axis, size):
        a, b = (s for k, s in enumerate(size) if k != axis)
        return math.prod(size) * (a * a + b * b) / 12

    by_hand = [PETG * (about(k, (60, 40, 30)) - 0.8 * about(k, CORE)) for k in range(3)]
    assert np.diag(inertia) == pytest.approx(by_hand, rel=2e-3)
    assert np.array(inertia) - np.diag(np.diag(inertia)) == pytest.approx(np.zeros((3, 3)), abs=grams * 1e-2)


def test_the_skins_lie_across_the_print_direction():
    side = type("Side", (Block,), {"print_direction": (1, 0, 0)})()
    grams, _ = weigh(side, printed(infill=0.1))
    assert grams == pytest.approx(PETG * (72000 - 0.9 * 58.4 * 37.6 * 27.6), rel=1e-3)


def test_a_wall_thinner_than_its_perimeters_is_solid():
    class Leaf(Part):
        def build(self):
            self.body = Box(60 * mm, 2 * mm, 30 * mm)

    assert weigh(Leaf(), printed(infill=0.1))[0] == pytest.approx(PETG * 3600)


def test_a_hole_has_walls_round_it():
    class Drilled(Block):
        def build(self):
            super().build()
            self.hole = Holes(10 * mm).through(self.body.top)

    grams, _ = weigh(Drilled(), printed(infill=0.1))
    core = (CORE[0] * CORE[1] - math.pi * 6.2 ** 2) * CORE[2]
    assert grams == pytest.approx(PETG * (72000 - math.pi * 25 * 30 - 0.9 * core), rel=2e-3)


def test_a_step_has_solid_layers_under_it():
    class Step(Part):
        def build(self):
            self.low = Box(60 * mm, 40 * mm, 10 * mm)
            self.high = Box(20 * mm, 40 * mm, 20 * mm).at(-20 * mm, 0 * mm, 10 * mm)

    grams, centre = weigh(Step(), printed(infill=0.1))
    # where the low part's skin lies, the core goes up into the high one, up to its side and not yet inside its walls
    low, high = 57.6 * 37.6 * 8.4, (18.8 * 0.8 + 17.6 * 19.2) * 37.6
    assert grams == pytest.approx(PETG * (60 * 40 * 10 + 20 * 40 * 20 - 0.9 * (low + high)), rel=2e-3)
    assert centre[0] < -5


def test_a_print_weighs_the_same_wherever_it_stands():
    class Pair(Assembly):
        def build(self):
            self.here = Block()
            self.there = Block().at(100 * mm, 20 * mm, 5 * mm, axis="+x")

    profile = printed(infill=0.1)
    kids = build(Pair(), profile, checks=False).built.children
    here, there = (mass_inertia([kids[k]], profile) for k in ("here", "there"))
    assert there[0] == pytest.approx(here[0], rel=1e-9)
    assert there[1] == pytest.approx((115, 20, 5), abs=1e-3)
    assert sorted(np.linalg.eigvalsh(there[2])) == pytest.approx(sorted(np.linalg.eigvalsh(here[2])), rel=1e-6)


def test_only_filament_has_infill_and_a_given_weight_stands():
    solid = PETG * 72000
    for process in ("sls", "cnc"):
        profile = Profile(process=process, material="petg", sections={"fdm": {"infill": 0.1}})
        assert weigh(Block(), profile)[0] == pytest.approx(solid)
    given = type("Given", (Block,), {"weighs": 50 * g})()
    assert weigh(given, printed(infill=0.1))[0] == 50


def test_a_finite_element_body_weighs_what_the_print_does():
    profile = printed(infill=0.1)
    node = build(Block(), profile, checks=False).built
    assert grams_per_cm3(node, profile) * 72 == pytest.approx(mass_and_centre([node], profile)[0])


def test_a_round_body_is_weighed_within_a_hundredth():
    class Rod(Part):
        def build(self):
            self.body = Cylinder(20 * mm, 60 * mm)

    grams, centre = weigh(Rod(), printed(infill=0.1))
    assert grams == pytest.approx(PETG * math.pi * (400 * 60 - 0.9 * 18.8 ** 2 * 58.4), rel=1e-2)
    assert centre == pytest.approx((0, 0, 30), abs=1e-2)


def test_a_layer_cut_at_the_height_of_a_corner_is_whole():
    """A pocket's floor at a layer's own middle: each triangle that met at its corners gave the corner a last digit of
    its own, the outline did not close and the layer was lost (`examples/plotter_axis`)."""
    from aicad.kernel.plan_sections import sections_at

    rng = np.random.default_rng(332)
    for _ in range(50):
        (x, y), h = rng.uniform(1, 9, 2), rng.uniform(1, 9)
        around = [(0, 0), (20, 0), (20, 30), (0, 30)]
        corners = np.array([(px + x, py + y, z) for z in (0, h, 10) for px, py in around])  # a level of corners at h
        ring = [(k, (k + 1) % 4) for k in range(4)]
        sides = [t for low in (0, 4) for a, b in ring
                 for t in ((low + a, low + b, low + 4 + b), (low + a, low + 4 + b, low + 4 + a))]
        [region] = sections_at(corners[np.array(sides)], np.array([h]))
        assert region.area == pytest.approx(600)
