"""The Task 7 review's carry-overs, closed in M2b Task 9:

1. a render label names a face as inspect and messages do
   (`refs.tags.face_label`: sources first, then the longest; spec §4.3), so
   a face merged from two features reads the same in both;
2. the tree and inspect show a loft's effective `ruled`: a two-section loft
   is always built ruled, so it reads `ruled=true`;
3. `angle()` of a cone: the error names the face's surface kind (a single
   conical face is not "a face set"), and a cone against a plane square to
   its axis reads the angle between their normals, as a tapered planar side
   does, so a circle taper can be read back (90deg - taper against its end)."""
import shutil
from pathlib import Path

import pytest

from aicad import Angle, Box, Datum, Extrude, Loft, Part, Sketch, build, build_file, deg, mm
from aicad.cli import main
from aicad.kernel.faces import FaceKey, faces_of
from aicad.kernel.measure_expr import measure
from aicad.kernel.render import render
from aicad.kernel.render_scene import _label
from aicad.refs.tags import face_label

SCENE = Path(__file__).parent / "fixtures" / "projects" / "m2b_scene"


class Flush(Part):
    """Two boxes side by side, flush on top: the fused top carries
    `flush.a.top` and `flush.long_name.top`."""

    def build(self):
        self.a = Box(20 * mm, 20 * mm, 10 * mm)
        self.long_name = Box(10 * mm, 20 * mm, 10 * mm).at(15 * mm, 0 * mm, 0 * mm)


class Tower(Part):
    """A three-section loft, smooth (not ruled)."""

    def build(self):
        self.transition = Loft([Sketch.rect(40 * mm, 40 * mm), Sketch.rect(30 * mm, 30 * mm).at(0 * mm, 0 * mm, 20 * mm),
                                Sketch.rect(20 * mm, 20 * mm).at(0 * mm, 0 * mm, 40 * mm)])


class Pin(Part):
    def build(self):
        self.shank = Extrude(Sketch.circle(5 * mm), 20 * mm, taper=5 * deg)
        self.axial = Datum.offset(self.origin, 30 * mm)
        self.tilted = Datum.frame(at=(0 * mm, 0 * mm, 30 * mm), normal=(1, 0, 1))
        self.rod = Extrude(Sketch.circle(2 * mm).at(0 * mm, 0 * mm, 20 * mm), 5 * mm)


class Tapered(Part):
    taper: Angle = 5 * deg

    def build(self):
        self.shank = Extrude(Sketch.circle(5 * mm), 10 * mm, taper=self.taper)


def value(result, expr):
    out = measure(result, expr)
    assert "error" not in out, (expr, out)
    return out["value"]


def error(result, expr):
    out = measure(result, expr)
    assert "error" in out, (expr, out)
    return out["error"]


# --- 1. render labels -------------------------------------------------------------------------------------


def test_a_render_label_is_the_face_label_of_its_tags():
    result = build(Flush())
    assert result.ok, str(result)
    body = result.built.body
    labels = {_label(body, f) for f in faces_of(body.shape)}
    assert "flush.long_name.top (+1)" in labels  # the longest, as inspect and messages name it
    assert "flush.a.top (+1)" not in labels
    for face in faces_of(body.shape):
        assert _label(body, face) == face_label(body.table.faces.get(FaceKey(face), ())), face


def test_the_drafted_post_keeps_its_piece_labels():
    result = build_file("parts/scene.py:Post", root=SCENE)
    (iso,) = render(result.built, views=("iso",), labels=True)
    texts = {entry.split("  ", 1)[-1].removeprefix("– ").removesuffix(" (not visible in this view)")
             .removesuffix(" (in view, no room for a label)")
             for entry in iso.legend}
    assert "post.split.below[post.stock.side[+u]] (+3)" in texts
    assert "post.split.above[post.stock.side[+v]] (+2)" in texts


# --- 2. a loft's effective `ruled` ------------------------------------------------------------------------


def test_a_two_section_loft_shows_ruled_true(tmp_path, monkeypatch, capsys):
    root = Path(shutil.copytree(SCENE, tmp_path / "scene"))
    monkeypatch.chdir(root)
    assert main(["inspect", "parts/scene.py:Tray", "transition"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert "  args  sections=2 ruled=true" in lines, lines


def test_the_tree_shows_the_effective_ruled():
    tray = build_file("parts/scene.py:Tray", root=SCENE)
    [node] = [f for f in tray.tree["features"] if f["path"] == "tray.transition"]
    assert (node["sections"], node["ruled"]) == (2, True)
    tower = build(Tower())
    assert tower.ok, str(tower)
    [node] = [f for f in tower.tree["features"] if f["path"] == "tower.transition"]
    assert (node["sections"], node["ruled"]) == (3, False)


# --- 3. a cone's angle ------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def pin():
    result = build(Pin())
    assert result.ok, str(result)
    return result


def test_a_cone_against_its_end_reads_90deg_less_the_taper(pin):
    """The side's outward normal leans toward `end` by the taper, so it
    stands 85deg from the end's normal and 95deg from the start's, as a
    planar side tapered 5deg does."""
    assert value(pin, "angle(pin.shank.side, pin.shank.end)") == {"value": pytest.approx(85, abs=1e-9), "unit": "deg"}
    assert value(pin, "angle(pin.shank.end, pin.shank.side)")["value"] == pytest.approx(85, abs=1e-9)
    assert value(pin, "angle(pin.shank.side, pin.shank.start)")["value"] == pytest.approx(95, abs=1e-9)
    assert value(pin, "angle(pin.shank.side, pin.axial)")["value"] == pytest.approx(85, abs=1e-9)


def test_a_cone_against_a_plane_not_square_to_its_axis_is_not_measurable(pin):
    err = error(pin, "angle(pin.shank.side, pin.tilted)")
    assert err["code"] == "not-measurable"
    assert "pin.tilted is not square to the axis of pin.shank.side" in err["message"], err
    assert "the angle varies around the cone" in err["message"], err


def test_the_angle_error_names_each_faces_surface_kind(pin):
    err = error(pin, "angle(pin.shank.side, pin.rod.side)")
    assert err["code"] == "not-measurable"
    assert "angle() needs two planar faces or two cylinders" in err["message"]
    assert "pin.shank.side is conical" in err["message"] and "pin.rod.side is cylindrical" in err["message"], err
    assert "face set" not in err["message"]
    err = error(pin, "angle(pin, pin.shank.end)")
    assert "pin is a part" in err["message"], err


def test_the_cone_angle_matches_the_closed_form_for_other_tapers():
    for taper in (1.5, 12.0, -7.0):
        result = build(Tapered(taper=taper * deg))
        assert result.ok, str(result)
        got = value(result, "angle(tapered.shank.side, tapered.shank.end)")["value"]
        assert got == pytest.approx(90 - taper, abs=1e-9), taper
