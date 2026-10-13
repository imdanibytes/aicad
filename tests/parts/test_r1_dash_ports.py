"""R1 batch 9 (probes b and c, COMPARISON.md §4 "Ports with '-' cannot be measured"): `aicad measure ...
t.ry.slot_-y0.center` was `bad-expression: unexpected character '-'`. Batch 8 renamed the extrusion's -x and -y slots
slot_nx0 and slot_ny0, which measure, joint() and checks address; a port of your own whose name holds a "-" (port()
takes any name) is measured too."""
import pytest

from aicad import Assembly, Box, Datum, Part, build, joint, mm
from aicad.kernel.measure_expr import measure
from aicad.parts import Extrusion, TNut


class Dashed(Part):
    """A block with a frame port named with a "-"."""

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)
        self.mount = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.port("mount-a", self.mount)


class Frame(Assembly):
    def build(self):
        self.rail = Extrusion("HFS5-2020", length=200 * mm)
        self.nut = TNut("HNTT5-5")
        joint(self.rail.slot_ny0, self.nut.slot)
        self.block = Dashed().at(100 * mm, 0 * mm, 0 * mm)


@pytest.fixture(scope="module")
def frame():
    result = build(Frame())
    assert result.ok, [str(d) for d in result.diagnostics]
    return result


@pytest.mark.parametrize("port, centre", [("slot_nx0", (-10, 0, 100)), ("slot_ny0", (0, -10, 100))])
def test_the_renamed_slots_are_measured(frame, port, centre):
    out = measure(frame, f"frame.rail.{port}.center")
    assert "error" not in out, out
    assert [round(v["value"], 6) for v in out["value"]] == list(centre), out


def test_a_t_nut_jointed_into_a_renamed_slot_sits_in_it(frame):
    out = measure(frame, "distance(frame.rail.slot_ny0, frame.nut.slot)")
    assert "error" not in out and out["value"]["value"] == pytest.approx(0.0, abs=1e-6), out


def test_a_port_named_with_a_dash_is_measured(frame):
    out = measure(frame, "frame.block.mount-a.center")
    assert "error" not in out, out
    assert [round(v["value"], 6) for v in out["value"]] == [100, 0, 10], out
