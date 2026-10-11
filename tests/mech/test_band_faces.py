"""A cold turns (E1 Task 10, spec §6): a belt's band, re-solved at every step, is measured on its whole faces; the
rigid units' faces are still divided once per run. The messages are unchanged (tests/mech/test_belt_motion.py)."""
from aicad import build
from aicad.kernel import measure
from tests.mech.test_belt_motion import Axis, LowPost


def test_a_band_keeps_its_faces_whole(monkeypatch):
    made = []
    real = measure._Unit.__init__

    def spy(self, built, divide=True):
        made.append((type(built.part).__name__, divide))
        real(self, built, divide)

    monkeypatch.setattr(measure._Unit, "__init__", spy)
    [check] = [c for c in build(type("A", (Axis,), {"post": LowPost})()).checks if c.name.startswith("turns")]
    assert check.status == "pass" and "closest a.belt and a.stop, 0.3mm" in check.message
    bands = [divide for name, divide in made if name == "Belt"]
    rigid = [divide for name, divide in made if name != "Belt"]
    assert bands and not any(bands) and rigid and all(rigid)


def test_a_bands_distances_are_the_same_divided_or_whole():
    """Whole faces only loosen the boxes that prune the search: each distance from the band is the one its divided
    faces give (review T10 minor 7)."""
    import pytest

    result = build(type("A", (Axis,), {"post": LowPost})())
    band = result.built.children["belt"]
    whole, divided = measure._Unit(band, divide=False), measure._Unit(band)
    others = [u for name, u in result.built.children.items() if name != "belt" and u.solids()]
    assert others
    for other in others:
        unit = measure._Unit(other)
        assert whole.distance(unit)[0] == pytest.approx(divided.distance(unit)[0], abs=1e-9), other.part.name
