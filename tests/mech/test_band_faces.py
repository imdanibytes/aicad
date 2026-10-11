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
