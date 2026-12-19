"""M2d Task 3: `USB_C` and `Plug` (spec M2d §1, §2). A `Plug` is an
ordinary `Tool` built from core features: the tip box, grown by
`clearance` on each side, from the tip face at its origin back along its
own -z, and the overmold box behind it, grown by `clearance` too; `point > 0` gives each box's top
(+y) a 45deg roof `point` high. Volumes from closed forms written here."""
import json

import pytest

from aicad import USB_C, mm
from aicad.catalog import Connector
from aicad.library.catalogue_search import lookup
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


# --- fix round 1 (M2d Task 5): how far a socket's mouth may sit inside a wall, and the counterbore ---------------


def test_a_connector_carries_its_typical_maximum_mouth_recess():
    # the research (§6): the socket's face flush with, or within about 1mm of, the outer wall
    assert USB_C.max_recess == 1 * mm
    mine = Connector("JST_XH", 7 * mm, 5 * mm, 6 * mm, 4 * mm, 5 * mm, 9 * mm, 7 * mm, 10 * mm)
    assert mine.max_recess == 1 * mm
    assert Connector("X", 7 * mm, 5 * mm, 6 * mm, 4 * mm, 5 * mm, 9 * mm, 7 * mm, 10 * mm,
                     max_recess=0.5 * mm).max_recess == 0.5 * mm


@pytest.mark.parametrize("clearance", [0.0, 0.3])
def test_a_counterbored_plug_runs_its_overmold_up_to_the_mouth(clearance):
    # the overmold's box (grown by the clearance) runs from the tip face back over the tip and the overmold:
    # one prism, the tip inside it
    built = evaluate(Plug(clearance=clearance * mm, counterbore=USB_C.tip_length))
    ow, oh, olength = OVERMOLD
    expected = (ow + 2 * clearance) * (oh + 2 * clearance) * (TIP[2] + olength)
    assert vol(built.body.shape) == pytest.approx(expected, rel=1e-9)
    b = bounds(built.body.shape)
    assert b[5] == pytest.approx(0.0, abs=1e-6) and b[2] == pytest.approx(-(6.65 + 20), abs=1e-6)


def test_a_counterbored_plugs_tip_port_is_unchanged():
    plug = Plug(counterbore=USB_C.tip_length, point=1 * mm)
    built = evaluate(plug)
    frame = port_frame(built, plug.ports["tip"])
    assert frame.origin == pytest.approx((0, 0, 0), abs=1e-9)
    assert frame.n == pytest.approx((0, 0, 1), abs=1e-12)
    # the overmold's box keeps the plug's 1mm roof; the counterbore, cut into a wall, a full 45deg point (half its
    # width high), so its top is no bridge; the tip (its roof 1.5 + 1mm high) lies inside it
    ow, oh = OVERMOLD[0] + 0.6, OVERMOLD[1] + 0.6
    expected = (ow * oh * OVERMOLD[2] + roof(ow, 1.0, OVERMOLD[2])
                + ow * oh * TIP[2] + roof(ow, ow / 2, TIP[2]))
    assert vol(built.body.shape) == pytest.approx(expected, rel=1e-9)


def test_a_partial_counterbore_runs_the_overmold_that_far_over_the_tip():
    built = evaluate(Plug(clearance=0 * mm, counterbore=4 * mm))
    w, h, length = TIP
    ow, oh, olength = OVERMOLD
    expected = w * h * (length - 4) + ow * oh * (olength + 4)
    assert vol(built.body.shape) == pytest.approx(expected, rel=1e-9)


@pytest.mark.parametrize("depth", [-1.0, 7.0])
def test_a_counterbore_outside_the_tip_is_refused(depth):
    from aicad import build

    [d] = build(Plug(counterbore=depth * mm)).diagnostics
    assert d.code == "bad-feature-args" and "6.65mm" in d.message
