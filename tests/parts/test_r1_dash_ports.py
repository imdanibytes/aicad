"""R1 batch 9 (probes b and c, COMPARISON.md §4 "Ports with '-' cannot be measured"): `aicad measure ...
t.ry.slot_-y0.center` was `bad-expression: unexpected character '-'`. Batch 8 renamed the extrusion's -x and -y slots
slot_nx0 and slot_ny0, which measure, joint() and checks address; a port of your own whose name holds a "-" (port()
takes any name) is measured too."""
import pytest

from aicad import Assembly, Box, Datum, Part, build, joint, mm
from aicad.kernel.measure_expr import measure
from aicad.kits.cnc import Extrusion, TNut


class Dashed(Part):
    """A block with a frame port named with a "-"."""

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)
        self.mount = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.port("mount-a", self.mount)
        self.side = Datum.frame(at=(0 * mm, 10 * mm, 5 * mm), normal="+y")  # parallel to the rail's slot_ny0
        self.port("side-a", self.side)
        self.port("top-face", self.body.top)  # a face port: bbox() measures it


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


def test_a_port_named_with_a_dash_is_measured_inside_a_function(frame):
    """R1 batch 9 review: a dashed name parsed only at the top level; distance() and bbox() are how a port is
    measured."""
    out = measure(frame, "distance(frame.block.side-a, frame.rail.slot_ny0)")
    assert "error" not in out, out
    assert out["value"]["value"] == pytest.approx(20.0), out  # y=10 to the slot's plane at y=-10
    out = measure(frame, "bbox(frame.block.top-face)")
    assert "error" not in out, out
    out = measure(frame, "bbox(frame.block.mount-a)")  # parsed and resolved: a frame has no box, said by name
    assert out["error"]["code"] == "not-measurable" and "frame.block.mount-a is a frame port" in out["error"]["message"]


def test_signs_keep_their_reading_inside_an_index_and_a_selector():
    from aicad.measure_parse import parse

    assert parse("distance(a.stock.side[-u], b.body.face(-z))").args[0].text == "a.stock.side[-u]"
    assert parse("bbox(a.stock.face((0, -0.6, 0.8)))").args[0].text.endswith("face((0, -0.6, 0.8))")
    assert parse("distance(a.mount-a, b.top)").args[0].text == "a.mount-a"
