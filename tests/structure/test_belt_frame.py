"""belt_ok's frame rule (E1 Task 8, spec §3, §9.2): the belt's tension alone on the frame that closes its loop, both
bounds; the slack the frame's give takes up against the tensioner's take-up, and the tension it can reach."""
from pathlib import Path

import pytest

from aicad.kits.mech.belt_checks import RULES
from aicad.project import build_file

ROOT = Path(__file__).parents[1] / "fixtures" / "plotter_probe"


def _frame(cls):
    result = build_file(f"{ROOT / 'parts' / 'frames.py'}:{cls}", root=str(ROOT))
    [c] = [c for c in result.checks if c.name.endswith("frame")]
    return c


def test_the_rule_is_listed():
    assert RULES[-1] == "frame" and len(RULES) == 11


def test_the_probes_frame_lets_the_tensioner_reach_only_a_few_newtons():
    c = _frame("BeltX")
    assert not c.passed and "the tensioner's range takes up only 24mm, so it reaches only" in c.message
    reached = float(c.message.split("reaches only ")[1].split("N a span")[0])
    assert 2.0 < reached < 10.0 and "not 44.5N" in c.message  # the research: near 10N, from its 54mm closing
    assert "the rods bearing on both towers" in c.message
    assert any(i.name == "take-up" and i.value.value == pytest.approx(24.0) for i in c.inputs)


def test_the_strutted_frame_keeps_its_tension():
    c = _frame("BeltStrut")
    assert c.passed and c.warns is None and "within the tensioner's 24mm take-up" in c.message
    assert "xrods[0]" in c.message and c.measured.value < 1.0  # the belt's slack, mm


def test_a_frame_it_cannot_model_passes_with_the_reason():
    from aicad import build
    from aicad.kits import mech
    from tests.mech.test_belt_motion import Axis

    class Loose(Axis):  # the pulley and the idler stand on nothing that joins them
        def checks(self):
            yield from mech.belt_ok(self.belt, slide=self.slide())

    [c] = [c for c in build(Loose()).checks if c.name.endswith("frame")]
    assert c.passed and c.message == ("the frame between its wraps is not checked: nothing joins pulley to idler: "
                                      "holds(...) on the parts between them checks it")
