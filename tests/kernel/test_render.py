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
from aicad.kernel.render import BACKGROUND, HATCH, RenderedView, render

EXAMPLES = Path(__file__).parents[2] / "examples"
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

L_FACE = "wall_bracket.base.right"  # merged with upright.right: an L-shaped face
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
    assert f"\u2013 {FILLET} (+1) (not visible in this view)" in iso.legend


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
