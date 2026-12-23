"""An assembly's joints as a system that moves (`aicad.kernel.mechanisms`), on one station of the large-assembly
fixture: a six-legged platform, 220 bodies."""
import math
from pathlib import Path

import numpy as np
import pytest

from aicad import Assembly, Box, Part, mm
from aicad.cache import BuildCache
from aicad.core.graph import ModelError
from aicad.kernel.mass import mass_inertia
from aicad.kernel.mechanisms import clashes, driven, mechanism
from aicad.kernel.occurrences import compile_design
from aicad.mechanism.joints import moves
from aicad.profile import active_profile
from aicad.project import recorded

ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "platform_line"
LEGS = [f"leg {i}" for i in range(6)]


@pytest.fixture(scope="module")
def station(tmp_path_factory):
    with recorded(str(ROOT / "parts" / "platform_line.py"), root=str(ROOT)) as line:
        design = compile_design(line, active_profile(), BuildCache(tmp_path_factory.mktemp("cache")))
        assert design.top.count == 11000
        yield mechanism(design.top.held[0], active_profile())


def all_by(length):
    """Every leg out by `length(t)` (m), so the platform only rises or falls."""
    return {leg: (lambda t: (length, 0.0, 0.0)) for leg in LEGS}


def test_it_closes_as_drawn_and_has_six_freedoms(station):
    assert np.abs(station.system.residual(station.built, 0.0)).max() < 1e-12
    assert len(station.movers) == 13
    m = station.system.mobility(station.built)
    assert (m.freedoms, m.redundant) == (6, 0)
    assert driven(station, all_by(0.0)).system.mobility(station.built).freedoms == 0


def test_its_legs_carry_its_weight(station):
    held = driven(station, all_by(0.0)).system
    forces = held.solve(held.assemble(station.built))
    nodes = station.of.built.children
    grams, *_ = mass_inertia([nodes[name] for name in station.movers], active_profile())
    feet = [i for i, j in enumerate(held.joints) if j.name.startswith("foot")]
    assert forces.on_b[feet, :3].sum(axis=0) == pytest.approx([0, 0, grams * 1e-3 * 9.80665], abs=1e-6)


def test_moved_parts_stand_where_the_legs_put_them(station):
    held = driven(station, all_by(-0.05)).system
    places = station.places(held.assemble(station.built))
    index, was = station.of.index, station.of.places
    fell = was[index["platform"]][2, 3] - places[index["platform"]][2, 3]
    across = math.hypot(*(b - a for a, b in zip(was[index["barrel_0"]][:2, 3], was[index["rod_0"]][:2, 3])))
    rise = was[index["rod_0"]][2, 3] - was[index["barrel_0"]][2, 3]
    length = math.hypot(across, rise) - 50
    assert fell == pytest.approx(rise - math.sqrt(length ** 2 - across ** 2), abs=1e-6)
    assert places[index["frame"]] == pytest.approx(was[index["frame"]], abs=0)


def test_a_rod_drawn_in_too_far_runs_into_its_tube(station):
    """The rod's end stands 175 mm off the tube's floor as drawn: 1 mm more takes a disc of it 1 mm thick."""
    states = [driven(station, all_by(-d * 1e-3)).system.assemble(station.built) for d in (100, 174, 176)]
    found, booleans = clashes(station, (100, 174, 176), states)
    assert booleans > 0
    assert {(c.t, c.a, c.b) for c in found} == {(176.0, f"barrel_{i}.tube", f"rod_{i}.rod") for i in range(6)}
    assert [c.volume for c in found] == pytest.approx([math.pi * 12 ** 2] * 6, rel=1e-6)


class Arm(Part):
    def build(self):
        self.bar = Box(10 * mm, 10 * mm, 10 * mm)


@pytest.mark.parametrize("kind, other, code", [("wobble", "b", "bad-feature-args"), ("revolute", "a", "bad-feature-args"),
                                               ("revolute", "loose", "not-a-child")])
def test_a_joint_that_makes_no_sense_is_refused_where_it_is_said(kind, other, code):
    class Pair(Assembly):
        def build(self):
            self.a, self.b = Arm(), Arm().at(20 * mm, 0 * mm)
            moves(kind, self.a, Arm() if other == "loose" else getattr(self, other), at=self.origin)

    with pytest.raises(ModelError) as e:
        Pair().record()
    assert e.value.code == code
