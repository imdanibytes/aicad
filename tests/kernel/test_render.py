"""Headless PNG rendering (`aicad.kernel.render`): what the AI looks at to
check its geometry."""
import runpy
from io import BytesIO
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from aicad import Box, Length, Part, build, mm
from aicad.errors import AicadError
from aicad.kernel.render import BACKGROUND, RenderedView, render
from aicad.kernel.render_scene import HATCH

EXAMPLES = Path(__file__).parents[2] / "tests" / "fixtures" / "projects" / "examples_1d"
WallBracket = runpy.run_path(str(EXAMPLES / "wall_bracket.py"))["WallBracket"]


@pytest.fixture(scope="module")
def bracket():
    result = build(WallBracket())
    assert result.built is not None
    return result


def _pixels(view: RenderedView) -> np.ndarray:
    image = Image.open(BytesIO(view.png))
    assert image.format == "PNG"
    return np.asarray(image.convert("RGB")).astype(int)


def _is_red(rgb) -> bool:
    r, g, b = rgb
    return r > 150 and g < 90 and b < 90


def _red_near(pixels: np.ndarray, xy, radius: int = 2) -> bool:
    x, y = (int(round(c)) for c in xy)
    patch = pixels[max(0, y - radius): y + radius + 1, max(0, x - radius): x + radius + 1]
    return any(_is_red(p) for p in patch.reshape(-1, 3))


def _mask(view: RenderedView) -> np.ndarray:
    """Pixels that are not background."""
    return np.any(_pixels(view) != np.array(BACKGROUND), axis=2)


def test_png_decodes_to_the_requested_size(bracket):
    views = render(bracket, views=("iso", "front"), size=(320, 240))
    assert [v.view for v in views] == ["iso", "front"]
    for v in views:
        assert (v.width, v.height) == (320, 240)
        assert _pixels(v).shape == (240, 320, 3)


def test_default_views_are_iso_front_top(bracket):
    assert [v.view for v in render(bracket, size=(160, 120))] == ["iso", "front", "top"]


def test_image_is_not_blank(bracket):
    (view,) = render(bracket, views=("iso",), size=(320, 240))
    pixels = _pixels(view)
    assert pixels.reshape(-1, 3).var(axis=0).sum() > 100
    assert 0.05 < _mask(view).mean() < 0.95  # the body fills a good part of the frame


def test_every_named_view_renders(bracket):
    names = ("iso", "front", "back", "left", "right", "top", "bottom")
    views = render(bracket, views=names, size=(160, 120))
    assert [v.view for v in views] == list(names)
    assert all(_mask(v).mean() > 0.05 for v in views)


def test_unknown_view_is_an_aicad_error(bracket):
    with pytest.raises(AicadError, match="sideways") as err:
        render(bracket, views=("sideways",))
    assert err.value.code == "bad-render-args"
    with pytest.raises(AicadError) as err:
        render(bracket, size=(2, 2))
    assert err.value.code == "bad-render-args"
    with pytest.raises(AicadError) as err:
        render(bracket, highlight=[42])
    assert err.value.code == "bad-render-args"


def test_highlighted_face_is_red_at_its_projected_centroid(bracket):
    part = bracket.built.part
    (plain,) = render(bracket, views=("iso",), size=(400, 300))
    (lit,) = render(bracket, views=("iso",), size=(400, 300), highlight=[part.upright.back])
    # the upright's back face (the iso camera looks from +X+Y+Z): x in [-20, 20], y = 15, z from 0 to 54
    centroid = (0.0, 15.0, 27.0)
    assert _red_near(_pixels(lit), lit.to_pixel(centroid))
    assert not _red_near(_pixels(plain), plain.to_pixel(centroid))


def test_highlight_takes_dotted_paths(bracket):
    (by_ref,) = render(bracket, views=("iso",), size=(200, 150), highlight=[bracket.built.part.upright.back])
    (by_path,) = render(bracket, views=("iso",), size=(200, 150), highlight=["wall_bracket.upright.back"])
    assert by_path.png == by_ref.png


def test_iso_and_top_silhouettes_differ(bracket):
    iso, top = render(bracket, views=("iso", "top"), size=(320, 240))
    assert (_mask(iso) ^ _mask(top)).mean() > 0.05


def test_section_view_shows_the_hatch_colour(bracket):
    (plain,) = render(bracket, views=("iso",), size=(400, 300))
    (cut,) = render(bracket, views=("iso",), size=(400, 300), section={"plane": "yz", "offset": 0})
    hatch = np.all(_pixels(cut) == np.array(HATCH), axis=2)
    assert hatch.sum() > 200
    assert np.all(_pixels(plain) == np.array(HATCH), axis=2).sum() == 0


def test_bad_section_is_an_aicad_error(bracket):
    with pytest.raises(AicadError, match="plane") as err:
        render(bracket, section={"plane": "ab", "offset": 0})
    assert err.value.code == "bad-render-args"


def test_diagnostics_highlight_marks_the_thin_wall_location():
    result = build(WallBracket(wall=0.5 * mm))
    thin = [d for d in result.diagnostics if d.code == "thin-wall"]
    assert thin and all(d.location is not None for d in thin)
    (view,) = render(result, views=("iso",), size=(400, 300), highlight="diagnostics")
    pixels = _pixels(view)
    for d in thin:
        assert _red_near(pixels, view.to_pixel(d.location))
    (plain,) = render(result, views=("iso",), size=(400, 300))
    assert not any(_red_near(_pixels(plain), plain.to_pixel(d.location)) for d in thin)


def test_failed_check_location_is_marked():
    from aicad import min_wall

    class ThinPlate(Part):
        def build(self):
            self.plate = Box(20 * mm, 20 * mm, 0.5 * mm)

        def checks(self):
            yield min_wall(1 * mm)

    result = build(ThinPlate())
    failed = [c for c in result.checks if not c.passed and c.location is not None]
    assert failed
    (view,) = render(result, views=("top",), size=(300, 300), highlight="diagnostics")
    assert _red_near(_pixels(view), view.to_pixel(failed[0].location))


def test_same_build_gives_byte_identical_pngs(bracket):
    kwargs = dict(views=("iso", "top"), size=(320, 240), labels=True, highlight="diagnostics")
    first = render(bracket, **kwargs)
    second = render(bracket, **kwargs)
    again = render(build(WallBracket()), **kwargs)
    assert [v.png for v in first] == [v.png for v in second] == [v.png for v in again]


# --- labels: numbered markers plus a legend -------------------------------------------------

L_FACE = "wall_bracket.upright.right"  # merged with base.right: an L-shaped face, named as inspect names it
FILLET = "wall_bracket.corner.face[wall_bracket.base.top, wall_bracket.upright.front]"


def _marker(view, text):
    (m,) = [m for m in view.markers if m.text == text]
    return m


def test_label_markers_sit_on_their_own_faces(bracket):
    for view in render(bracket, views=("iso", "top", "front", "right"), labels=True, debug=True):
        assert view.markers, view.view
        for m in view.markers:
            assert view.face_ids[m.y, m.x] == m.face, (view.view, m)


def test_l_shaped_and_fillet_faces_get_markers_inside_them(bracket):
    # the L face shows from the iso camera; the fillet (hidden behind the upright there) from the top
    iso, top = render(bracket, views=("iso", "top"), labels=True, debug=True)
    for view, text in ((iso, L_FACE + " (+1)"), (top, FILLET + " (+1)")):
        m = _marker(view, text)
        assert view.face_ids[m.y, m.x] == m.face
        # well inside: every pixel 6px away along each axis is the same face
        for dx, dy in ((6, 0), (-6, 0), (0, 6), (0, -6)):
            assert view.face_ids[m.y + dy, m.x + dx] == m.face, (text, dx, dy)


def test_legend_lists_exact_tag_strings(bracket):
    iso, top = render(bracket, views=("iso", "top"), labels=True)
    for view in (iso, top):
        assert [m.number for m in view.markers] == list(range(1, len(view.markers) + 1))
        assert list(view.legend[:len(view.markers)]) == [f"{m.number}  {m.text}" for m in view.markers]
    assert f"{_marker(iso, L_FACE + ' (+1)').number}  {L_FACE} (+1)" in iso.legend
    assert f"{_marker(top, FILLET + ' (+1)').number}  {FILLET} (+1)" in top.legend
    assert f"\u2013 {FILLET} (+1) (in view, no room for a label)" in iso.legend


def test_hidden_faces_are_listed_as_not_visible(bracket):
    (top,) = render(bracket, views=("top",), labels=True)
    assert "\u2013 wall_bracket.base.bottom (not visible in this view)" in top.legend
    assert not any(m.text.startswith("wall_bracket.base.bottom") for m in top.markers)
    # the upright's 4mm side is edge-on from the top: no marker, listed as not visible
    (front,) = render(bracket, views=("front",), labels=True, size=(400, 300))
    hidden = [line for line in front.legend if line.endswith("(not visible in this view)")]
    assert hidden and all(line.startswith("\u2013 ") for line in hidden)


def test_label_markers_do_not_overlap(bracket):
    for view in render(bracket, views=("iso", "top"), labels=True):
        points = [(m.x, m.y) for m in view.markers]
        for i, (x0, y0) in enumerate(points):
            for x1, y1 in points[i + 1:]:
                assert (x0 - x1) ** 2 + (y0 - y1) ** 2 >= 14 ** 2


def test_legend_widths_are_pillows_own():
    """The legend is wrapped from cached character advances and pair
    kernings (`_Widths`); each string, and so each prefix the old per-prefix
    wrap measured, reads exactly what Pillow's `textlength` does."""
    from PIL import ImageDraw, ImageFont

    from aicad.kernel.render import FONT_SIZE, _widths, _wrap

    font = ImageFont.load_default(size=FONT_SIZE)
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    texts = ["\u2013 gearbox.ring.teeth.flank[12] (+3) (not visible in this view)", "AVATAR To Wo yy fi ffl",
             "12  bracket.mount[1].wall (+1)", "    continued: x=12.5mm, y=-3mm", "Tj LT Ty P. W, \u2026 more"]
    widths = _widths(font)
    for text in texts:
        for i in range(1, len(text) + 1):
            assert widths.length(text[:i]) == draw.textlength(text[:i], font=font), text[:i]

    for text in texts:
        for width in (5, 40, 90, 200, 1000):
            lines = _wrap(text, width, font)
            assert "".join("".join(lines).split()) == "".join(text.split())  # nothing lost
            if width > 5:
                assert all(widths.length(line) <= width for line in lines)


def test_a_legend_line_breaks_between_words():
    """#269: a long step line left one letter, the `s` of `steps`, on a line of its own."""
    from PIL import ImageFont

    from aicad.kernel.render import FONT_SIZE, _widths, _wrap

    font = ImageFont.load_default(size=FONT_SIZE)
    text = "20  head.fan_unit  off along +z, 441mm, fitted whole after its own steps"
    full = _widths(font).length(text)
    for width in range(130, int(full) + 1):
        lines = _wrap(text, width, font)
        assert " ".join(line.strip() for line in lines).split() == text.split(), width
        assert all(line.startswith("    ") and line.strip() for line in lines[1:])
    assert _wrap("1  " + "x" * 60, 100, font)[0].startswith("1  x")  # one long word: broken where the line ends


def test_no_labels_means_no_legend(bracket):
    (view,) = render(bracket, views=("iso",))
    assert view.markers == () and view.legend == ()


def test_labels_change_the_image(bracket):
    (plain,) = render(bracket, views=("iso",), size=(400, 300))
    (labelled,) = render(bracket, views=("iso",), size=(400, 300), labels=True)
    assert plain.png != labelled.png


def test_render_leaves_the_shapes_unmeshed(bracket):
    """Rendering meshes a copy: the build's own shapes keep no triangulation
    (which would change later bounding boxes)."""
    from OCP.BRep import BRep_Tool
    from OCP.TopLoc import TopLoc_Location

    from aicad.kernel.faces import faces_of

    render(bracket, views=("iso",), size=(160, 120))
    for face in faces_of(bracket.built.body.shape):
        assert BRep_Tool.Triangulation_s(face, TopLoc_Location()) is None


class _Block(Part):
    width: Length = 10 * mm

    def build(self):
        self.body = Box(self.width, 10 * mm, 10 * mm)


class Pair(Part):
    def build(self):
        self.a = _Block()
        self.b = _Block(width=30 * mm)


def test_part_selects_a_subtree():
    result = build(Pair())
    (whole,) = render(result, views=("top",), size=(200, 200))
    (one,) = render(result, part="pair.a", views=("top",), size=(200, 200))
    (same,) = render(result, part=result.built.part.a, views=("top",), size=(200, 200))
    assert one.png == same.png
    assert one.png != whole.png
    with pytest.raises(AicadError, match="pair.zzz"):
        render(result, part="pair.zzz")


def test_failed_build_has_nothing_to_render():
    class Broken(Part):
        def build(self):
            self.body = Box(-1 * mm, 10 * mm, 10 * mm)

    result = build(Broken())
    assert result.built is None
    with pytest.raises(AicadError):
        render(result)


# --- triads for datums and frame ports (M2a Task 11, spec §6) --------------------------------------------------

SCENE = Path(__file__).parents[1] / "fixtures" / "projects" / "m2a_scene"
RED, GREEN, BLUE = (lambda p: p[0] > 180 and p[1] < 90 and p[2] < 90,
                    lambda p: p[1] > 130 and p[0] < 90 and p[2] < 110,
                    lambda p: p[2] > 180 and p[0] < 100 and p[1] < 130)


@pytest.fixture(scope="module")
def shelf():
    from aicad import build_file

    result = build_file("parts/scene.py:Bookshelf", root=SCENE)
    assert result.ok, str(result)
    return result


def _colours_near(view: RenderedView, point, radius: int) -> set[str]:
    x, y = (int(round(c)) for c in view.to_pixel(point))
    patch = _pixels(view)[max(0, y - radius): y + radius + 1, max(0, x - radius): x + radius + 1].reshape(-1, 3)
    return {name for name, test in (("red", RED), ("green", GREEN), ("blue", BLUE)) if any(test(p) for p in patch)}


@pytest.mark.parametrize("path, origin", [
    ("bookshelf.levels[2]", (0.0, 0.0, 408.0)),  # a datum
    ("bookshelf.back", (0.0, 200.0, 0.0)),  # a frame port
    ("bookshelf.case.board", (0.0, 0.0, 8.0)),  # a hole-pattern port
])
def test_a_frame_is_drawn_as_a_triad_at_its_origin(shelf, path, origin):
    (plain,) = render(shelf, views=("iso",), size=(500, 400))
    (lit,) = render(shelf, views=("iso",), size=(500, 400), highlight=[path])
    assert _colours_near(lit, origin, 30) == {"red", "green", "blue"}
    assert _colours_near(plain, origin, 30) == set()  # none of the three without the highlight


def test_the_triad_axes_point_along_u_v_and_n(shelf):
    """Each axis is about 12% of the view's extent: the u axis of the level
    (+x) is red about that far along +x of its origin, n (+z) blue above."""
    (view,) = render(shelf, views=("front",), size=(600, 600), highlight=["bookshelf.levels[3]"])
    x0, y0 = view.to_pixel((0.0, 0.0, 612.0))
    pixels = _pixels(view)
    right = [RED(pixels[int(round(y0)), int(round(x0)) + d]) for d in range(8, 40)]
    up = [BLUE(pixels[int(round(y0)) - d, int(round(x0))]) for d in range(8, 40)]
    assert sum(right) > 20 and sum(up) > 20


def test_a_whole_datum_pattern_draws_every_datum(shelf):
    (view,) = render(shelf, views=("iso",), size=(500, 400), highlight=["bookshelf.levels"])
    for z in (0.0, 204.0, 408.0, 612.0):
        assert "blue" in _colours_near(view, (0.0, 0.0, z), 30)


def test_an_unknown_highlight_path_is_bad_render_args(shelf):
    with pytest.raises(AicadError) as err:
        render(shelf, views=("iso",), size=(100, 100), highlight=["bookshelf.levelz[2]"])
    assert err.value.code == "bad-render-args"
    assert "bookshelf.levels" in err.value.message


def test_a_feature_pattern_instance_highlights_its_faces():
    from aicad import build_file

    case = build_file("parts/scene.py:Case", root=SCENE)
    (plain,) = render(case, views=("top",), size=(400, 300))
    (lit,) = render(case, views=("top",), size=(400, 300), highlight=["case.standoffs[1]"])
    # standoff 1 at (21.5, -11.5): its top ring, 1.5mm out from the insert's axis
    ring = (21.5 + 2.5, -11.5, 8.0)
    assert _red_near(_pixels(lit), lit.to_pixel(ring)) and not _red_near(_pixels(plain), plain.to_pixel(ring))
    other = (-21.5 + 2.5, -11.5, 8.0)
    assert not _red_near(_pixels(lit), lit.to_pixel(other))


def test_labels_name_each_triad_in_the_legend(shelf):
    (view,) = render(shelf, views=("iso",), size=(700, 500), labels=True,
                     highlight=["bookshelf.levels[1]", "bookshelf.back"])
    triads = [line for line in view.legend if "triad" in line]
    faces = [m for m in view.markers if m.face >= 0]
    k = len(faces)  # after the numbered faces' lines, before the ones not visible
    assert triads == [f"{len(faces) + 1}  bookshelf.levels[1]  triad: u red, v green, n blue",
                      f"{len(faces) + 2}  bookshelf.back  triad: u red, v green, n blue"]
    assert view.legend[k:k + 2] == tuple(triads)
    # two frames at one point (a datum and the port on it) get markers apart
    (both,) = render(shelf, views=("iso",), size=(700, 500), labels=True,
                     highlight=["bookshelf.levels[2]", "bookshelf.mid"])
    a, b = [m for m in both.markers if m.face == -1]
    assert (a.x - b.x) ** 2 + (a.y - b.y) ** 2 >= 17 ** 2
    first = next(m for m in view.markers if m.number == len(faces) + 1)
    assert first.text == "bookshelf.levels[1]" and first.face == -1
    x, y = view.to_pixel((0.0, 0.0, 204.0))
    assert abs(first.x - x) <= 20 and abs(first.y - y) <= 20


def test_a_whole_part_pattern_highlights_every_instance(shelf):
    (by_path,) = render(shelf, views=("iso",), size=(200, 150), highlight=["bookshelf.posts"])
    (by_parts,) = render(shelf, views=("iso",), size=(200, 150),
                         highlight=[f"bookshelf.posts[{i}]" for i in range(4)])
    assert by_path.png == by_parts.png


class Tray(Part):
    """A box shelled open at the top with a standoff near each corner of its
    floor: the minimal repro of the enclosure case's iso picture."""

    height: Length = 25 * mm

    def build(self):
        from aicad import Cylinder, Shell

        self.body = Box(60 * mm, 40 * mm, self.height)
        self.cavity = Shell(self.body.top, 2 * mm)
        floor = self.cavity.inner(self.body.bottom)
        for i, at in enumerate([(u, v) for u in (-21.5 * mm, 21.5 * mm) for v in (-11.5 * mm, 11.5 * mm)], 1):
            setattr(self, f"post{i}", Cylinder(3.5 * mm, 6 * mm).on(floor, offset=at))


def _post_sides(result):
    """`{post name: (pixels of its side in the iso view, whether a ray toward
    the iso camera from its side escapes the solid)}`."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector

    from aicad.kernel.faces import FaceKey, faces_of
    from aicad.kernel.render import _bodies
    from aicad.kernel.render_scene import _scene

    bodies = _bodies(result.built)
    body = bodies[0][1]
    scene = _scene(bodies, set(), None, False)
    ids = render(result, views=["iso"], debug=True)[0].face_ids
    rays = IntCurvesFace_ShapeIntersector()
    rays.Load(body.shape, 1e-6)
    out = {}
    for j, face in enumerate(faces_of(body.shape)):
        tags = [str(t) for t in body.table.faces.get(FaceKey(face), ())]
        name = next((t.split(".")[-2] for t in tags if t.endswith(".side") and ".post" in t), None)
        if name is None:
            continue
        pixels = int(np.isin(ids, [i for i, f in enumerate(scene.faces) if f.source == j]).sum())
        surf = BRepAdaptor_Surface(face)
        axis = surf.Cylinder().Location()
        escapes = False
        for u in np.linspace(surf.FirstUParameter(), surf.LastUParameter(), 24, endpoint=False):
            for v in np.linspace(surf.FirstVParameter(), surf.LastVParameter(), 5)[1:-1]:
                p = surf.Value(u, v)
                if (p.X() - axis.X()) + (p.Y() - axis.Y()) <= 0:  # faces away from the camera
                    continue
                rays.Perform(gp_Lin(gp_Pnt(p.X() + 1e-3, p.Y() + 1e-3, p.Z() + 1e-3), gp_Dir(1, 1, 1)), 0.0, 1e6)
                escapes |= rays.NbPnt() == 0
        out[name] = (pixels, escapes)
    return out


def test_iso_shows_every_standoff_the_walls_do_not_hide():
    sides = _post_sides(build(Tray(height=9 * mm)))
    assert len(sides) == 4
    assert all(pixels > 100 for pixels, _ in sides.values()), sides


def test_iso_hides_exactly_the_standoffs_tall_walls_occlude():
    # The enclosure case's iso picture shows one corner standoff: the iso
    # camera looks down at 35 degrees, so its 23mm walls hide the other three.
    sides = _post_sides(build(Tray()))
    assert len(sides) == 4
    assert {name: pixels > 0 for name, (pixels, _) in sides.items()} == {
        name: escapes for name, (_, escapes) in sides.items()
    }
    assert sum(pixels > 0 for pixels, _ in sides.values()) == 1


def test_a_trail_is_dashed_only_where_a_part_hides_it():
    """Whichever segment is hidden, read off the depth buffer at its two samples a pixel."""
    from types import SimpleNamespace

    from PIL import ImageDraw

    from aicad.kernel.render import _draw_trail

    depth = np.full((200, 200), 100.0)
    depth[80:120, 60:100] = 0.0  # nearer than the trail over x 30 to 50
    image = Image.new("RGB", (100, 100), "white")
    view = SimpleNamespace(width=100, height=100, to_pixel=lambda p: (p[0], p[1]))
    _draw_trail(ImageDraw.Draw(image), view, [(10, 50, 10), (90, 50, 10)], depth, np.array([0.0, 0.0, 1.0]), scale=1.0)
    thick = (np.asarray(image) != 255).any(axis=2)[45:56].sum(axis=0)
    assert thick[15:28].min() >= 4 and thick[53:85].min() >= 4  # in the open: solid
    assert thick[32:49].max() <= 3 and thick[32:49].min() == 0  # behind the part: thin, with gaps


def test_a_picture_s_pixels_are_bounded(bracket):
    from aicad.kernel.animate import animate

    with pytest.raises(AicadError, match="67.1 megapixels: a picture is at most 8.3") as err:
        render(bracket, size=(8192, 8192))
    assert err.value.code == "bad-render-args"
    with pytest.raises(AicadError, match="fewer frames or a smaller size"):
        animate(bracket, camera="orbit", size=(1920, 1080), frames=240)


def test_a_picture_is_the_same_however_many_samples_are_drawn_at_once(bracket, monkeypatch):
    from aicad.kernel import render as module

    whole = [v.png for v in render(bracket, views=("iso", "top"), size=(200, 150))]
    monkeypatch.setattr(module, "CHUNK", 777)
    assert [v.png for v in render(bracket, views=("iso", "top"), size=(200, 150))] == whole
