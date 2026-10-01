"""`measure` after M2c Task 1: the diameter and radius of a flat face
whose outline is one circle (friction 14), and `bbox()` of a feature, an
instance, a whole feature pattern or a whole part pattern (friction 15, the
M2a carry-over). Expected values are closed forms written here."""
import math
import shutil
from pathlib import Path

import pytest

from aicad import Box, Part, build, build_file, mm
from aicad.kernel.measure_expr import measure

PROJECTS = Path(__file__).parent / "fixtures" / "projects"


def _copy(tmp_path_factory, name):
    root = tmp_path_factory.mktemp(name) / name
    shutil.copytree(PROJECTS / name, root)
    return root


def _result(root, target):
    result = build_file(target, root=root)
    assert result.ok, str(result)
    return result


@pytest.fixture(scope="module")
def practice(tmp_path_factory):
    return _copy(tmp_path_factory, "m2b_practice")


@pytest.fixture(scope="module")
def flange(practice):
    return _result(practice, "parts/pipe_flange.py:PipeFlange")


@pytest.fixture(scope="module")
def knob(practice):
    return _result(practice, "parts/control_knob.py:ControlKnob")


@pytest.fixture(scope="module")
def gridfinity(practice):
    return _result(practice, "parts/gridfinity_bin.py:GridfinityBin")


@pytest.fixture(scope="module")
def bookshelf(tmp_path_factory):
    return _result(_copy(tmp_path_factory, "m2a_bookshelf"), "parts/bookshelf.py:Bookshelf")


def value(result, expr):
    out = measure(result, expr)
    assert "error" not in out, out
    return out


def error(result, expr):
    out = measure(result, expr)
    assert "value" not in out, out
    return out["error"]


def box(out):
    v = out["value"]
    return [q["value"] for q in v["min"]], [q["value"] for q in v["max"]]


# --- planar diameter and radius ------------------------------------------------------------------------


def test_the_hub_end_diameter_is_the_tapered_hub_outer_diameter(flange):
    want = 2 * (24 - 20 * math.tan(math.radians(8)))  # 42.37837mm
    out = value(flange, "pipe_flange.hub.end.diameter")
    assert out["value"]["unit"] == "mm"
    assert out["value"]["value"] == pytest.approx(want, abs=1e-5)
    assert out["location"][0] == pytest.approx(0, abs=1e-6) and out["location"][1] == pytest.approx(0, abs=1e-6)
    assert out["location"][2] == pytest.approx(36, abs=1e-6)  # the circle's centre: 16mm plate + 20mm hub
    radius = value(flange, "pipe_flange.hub.end.radius")["value"]["value"]
    assert radius == pytest.approx(want / 2, abs=1e-5)


def test_a_disc_with_holes_measures_its_outline(flange):
    assert value(flange, "pipe_flange.plate.end.diameter")["value"]["value"] == pytest.approx(115, abs=1e-6)
    assert value(flange, "pipe_flange.plate.side.diameter")["value"]["value"] == pytest.approx(115, abs=1e-6)


def test_a_planar_face_whose_outline_is_not_a_circle_has_no_diameter(gridfinity):
    err = error(gridfinity, "gridfinity_bin.body.end.diameter")
    assert err["code"] == "not-measurable"
    assert "gridfinity_bin.body.end is planar and its outline is not a circle, so it has no diameter or radius" in (
        err["message"])


def test_flat_discs_of_different_radii_are_ambiguous():
    from aicad import Chamfer, Cylinder

    class Pins(Part):
        def build(self):
            self.base = Box(60 * mm, 30 * mm, 5 * mm)
            self.pins = Cylinder(5 * mm, 10 * mm).on(self.base.top).at_each([(-15 * mm, 0 * mm), (15 * mm, 0 * mm)])
            self.edge = Chamfer(1 * mm, edges_of=self.pins[0].top)  # pin 0's top shrinks to radius 4mm

    result = build(Pins())
    assert result.ok, str(result)
    assert value(result, "pins.pins[0].top.diameter")["value"]["value"] == pytest.approx(8, abs=1e-9)
    assert value(result, "pins.pins[1].top.radius")["value"]["value"] == pytest.approx(5, abs=1e-9)
    err = error(result, "pins.pins.top.diameter")
    assert err["code"] == "ambiguous-measure"
    assert "4mm" in err["message"] and "5mm" in err["message"]


# --- bbox of a feature, an instance, a pattern ------------------------------------------------------------


def _rib_corners():
    """(x, y) of each rib's two outer corners: 16mm out, 0.8mm either side, at 20deg steps."""
    corners = []
    for k in range(18):
        t = math.radians(20 * k)
        for dv in (-0.8, 0.8):
            corners.append((16 * math.cos(t) - dv * math.sin(t), 16 * math.sin(t) + dv * math.cos(t)))
    return corners


def _corner_box():
    corners = _rib_corners()
    return ([min(c[0] for c in corners), min(c[1] for c in corners)],
            [max(c[0] for c in corners), max(c[1] for c in corners)])


def test_bbox_of_all_the_ribs(knob):
    (x0, y0), (x1, y1) = _corner_box()
    lo, hi = box(value(knob, "bbox(control_knob.ribs)"))
    assert lo == pytest.approx([x0, y0, 0], abs=1e-6)
    assert hi == pytest.approx([x1, y1, 15], abs=1e-6)


def test_bbox_of_one_rib_includes_the_bottom_it_shares(knob):
    # The ribs' starts are coplanar with the barrel's bottom, so the fuse merges them all into one face that
    # carries every rib's start and the body's side[0]. Rib 0's faces are its own (outside the barrel, x from
    # sqrt(15^2 - 0.8^2) to 16mm, y within 0.8mm, z 0 to 15mm) and that shared bottom, which spans every rib.
    (x0, y0), (x1, y1) = _corner_box()
    lo, hi = box(value(knob, "bbox(control_knob.ribs[0])"))
    assert lo == pytest.approx([x0, y0, 0], abs=1e-6)
    assert hi == pytest.approx([x1, y1, 15], abs=1e-6)
    # its own side faces alone: the box the M2b practice measured instead
    lo, hi = box(value(knob, "bbox(control_knob.ribs[0].side)"))
    assert lo == pytest.approx([math.sqrt(15 ** 2 - 0.8 ** 2), -0.8, 0], abs=1e-6)
    assert hi == pytest.approx([16, 0.8, 15], abs=1e-6)


def test_bbox_of_the_body_is_the_barrel_and_the_shared_bottom(knob):
    (x0, y0), (x1, y1) = _corner_box()  # the bottom it shares with the ribs
    lo, hi = box(value(knob, "bbox(control_knob.body)"))
    assert lo == pytest.approx([x0, y0, 0], abs=1e-6)
    assert hi == pytest.approx([x1, y1, 16], abs=1e-6)
    # the barrel above the bottom: its chamfer reaches 15mm all round
    lo, hi = box(value(knob, "bbox(control_knob.body.side[2])"))
    assert lo == pytest.approx([-15, -15, 15], abs=1e-6)
    assert hi == pytest.approx([15, 15, 16], abs=1e-6)


def test_other_measures_of_an_instance_keep_their_message(knob):
    err = error(knob, "control_knob.ribs[0].volume")
    assert err["code"] == "not-measurable"
    assert "control_knob.ribs[0] is a pattern instance; measure one of its faces" in err["message"]


def test_bbox_of_a_whole_part_pattern(bookshelf):
    lo, hi = box(value(bookshelf, "bbox(bookshelf.posts)"))
    assert lo == pytest.approx([-400, -150, 0], abs=1e-6)
    assert hi == pytest.approx([400, 150, 1600], abs=1e-6)


def test_bbox_of_a_consumed_feature_says_why():
    class Swallow(Part):
        def build(self):
            self.small = Box(10 * mm, 10 * mm, 10 * mm).at(0 * mm, 0 * mm, 5 * mm)
            self.big = Box(40 * mm, 40 * mm, 40 * mm)

    result = build(Swallow())
    assert result.ok, str(result)
    err = error(result, "bbox(swallow.small)")
    assert err["code"] == "not-measurable"
    assert err["message"].startswith("swallow.small has no faces left: ")
    assert "consumed" in err["message"] and "swallow.big" in err["message"]


def test_bbox_of_a_datum_is_unchanged(knob):
    err = error(knob, "bbox(control_knob.axial)")
    assert err["code"] == "not-measurable"
    assert "bbox() measures parts and faces; control_knob.axial is a datum (a frame)" in err["message"]
