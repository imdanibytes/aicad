"""M2d Task 3: `USB_C` and `Plug` (spec M2d §1, §2). A `Plug` is an
ordinary `Tool` built from core features: the tip box, grown by
`clearance` on each side, from the tip face at its origin back along its
own -z, and the overmold box behind it, grown by `clearance` too; `point > 0` gives each box's top
(+y) a 45deg roof `point` high. Volumes from closed forms written here."""
import json

import pytest

from aicad import USB_C, mm
from aicad.catalog import Connector, lookup
from aicad.kernel.evaluate import evaluate, port_frame
from aicad.kernel.faces import bounds, volume_props
from aicad.kits.electronics import Plug

TIP = (8.25, 2.40, 6.65)  # w, h, length (mm), typical
OVERMOLD = (12.4, 6.5, 20.0)


def vol(shape) -> float:
    return volume_props(shape).Mass()


def boxes(clearance: float) -> float:
    w, h, length = TIP
    ow, oh, olength = OVERMOLD
    return (w + 2 * clearance) * (h + 2 * clearance) * length + (ow + 2 * clearance) * (oh + 2 * clearance) * olength


def roof(w: float, p: float, length: float) -> float:
    """A 45deg roof `p` high on a box `w` wide: a trapezoid (w at its foot, w - 2p at its top) swept `length`."""
    return p * (w + (w - 2 * p)) / 2 * length


def test_usb_c_holds_the_typical_values():
    assert isinstance(USB_C, Connector) and USB_C.kind == "connector" and USB_C.name == "USB_C"
    assert (USB_C.socket_w, USB_C.socket_h) == (8.94 * mm, 3.26 * mm)
    assert (USB_C.tip_w, USB_C.tip_h, USB_C.tip_length) == (8.25 * mm, 2.40 * mm, 6.65 * mm)
    assert (USB_C.overmold_w, USB_C.overmold_h, USB_C.overmold_length) == (12.4 * mm, 6.5 * mm, 20 * mm)
    assert USB_C.typical
    assert USB_C in lookup("usb") and USB_C in lookup("usb-c")


def test_a_connector_takes_a_datasheets_numbers():
    mine = Connector("JST_XH", 7 * mm, 5 * mm, 6 * mm, 4 * mm, 5 * mm, 9 * mm, 7 * mm, 10 * mm)
    assert mine.kind == "connector" and not mine.typical
    built = evaluate(Plug(connector=mine, clearance=0 * mm))
    assert vol(built.body.shape) == pytest.approx(6 * 4 * 5 + 9 * 7 * 10, rel=1e-9)


@pytest.mark.parametrize("clearance", [0.0, 0.3, 0.5])
def test_the_plugs_volume_is_its_two_boxes(clearance):
    built = evaluate(Plug(clearance=clearance * mm))
    assert vol(built.body.shape) == pytest.approx(boxes(clearance), rel=1e-9)


def test_point_adds_the_roofs():
    p = 1.0
    built = evaluate(Plug(point=p * mm))
    expected = boxes(0.3) + roof(TIP[0] + 0.6, p, TIP[2]) + roof(OVERMOLD[0] + 0.6, p, OVERMOLD[2])
    assert vol(built.body.shape) == pytest.approx(expected, rel=1e-9)


def test_a_point_wider_than_half_a_box_is_refused():
    from aicad import build

    result = build(Plug(point=5 * mm))  # the tip is 8.85mm wide: at most 4.425mm
    [d] = result.diagnostics
    assert d.code == "bad-feature-args" and d.path == "plug"
    assert "4.425mm" in d.message


def test_the_tip_port_is_the_tip_face_pointing_into_the_socket():
    plug = Plug()
    built = evaluate(plug)
    frame = port_frame(built, plug.ports["tip"])
    assert frame.origin == pytest.approx((0, 0, 0), abs=1e-9)
    assert frame.n == pytest.approx((0, 0, 1), abs=1e-12)
    assert plug.ports["tip"].hardware == USB_C
    assert plug.kind == "tool" and type(plug).approach == "-z"
    # the body lies behind the tip face, along -z
    b = bounds(built.body.shape)
    assert b[5] == pytest.approx(0.0, abs=1e-6) and b[2] == pytest.approx(-(6.65 + 20), abs=1e-6)


def test_aicad_catalog_usb_lists_usb_c_marked_typical(capsys):
    from aicad.cli import main

    assert main(["catalog", "usb", "--json"], supervise=False) == 0
    out = json.loads(capsys.readouterr().out)
    [item] = [i for i in out["items"] if i["name"] == "USB_C"]
    assert item["kind"] == "connector"
    assert item["socket_w"] == {"value": 8.94, "unit": "mm"} and item["tip_length"] == {"value": 6.65, "unit": "mm"}
    assert item["values"] == "typical"
    assert main(["catalog", "usb"], supervise=False) == 0
    [line] = [x for x in capsys.readouterr().out.splitlines() if "USB_C" in x]
    assert line.startswith("connector USB_C") and "typical" in line and "socket_w=8.94mm" in line
