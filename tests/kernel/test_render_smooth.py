"""Smooth shading (the mouse): `render` shades each pixel by its triangle's surface normals interpolated at the
pixel, so a freeform face reads as a surface rather than its facets. Expected values: a ball's normal at a point is
the direction from its centre; the interpolation is the barycentric mix of the three vertex normals."""
import numpy as np
import pytest
from OCP.BRepPrimAPI import BRepPrimAPI_MakeSphere
from OCP.gp import gp_Pnt

from aicad.kernel import render
from aicad.kernel import render_scene


def test_a_meshed_ball_carries_its_surface_normals():
    mesh = render_scene._mesh(BRepPrimAPI_MakeSphere(gp_Pnt(1, 2, 3), 10.0).Shape(), 0.05)
    radial = (mesh.nodes - np.array([1, 2, 3])) / 10.0
    assert len(mesh.normals) == len(mesh.nodes)
    assert np.allclose(np.linalg.norm(mesh.normals, axis=1), 1.0)
    assert np.abs(mesh.normals - radial).max() < 1e-6  # outward, the surface's own


def test_a_pixel_mixes_its_triangles_vertex_normals():
    n = np.array([[0.0, 0.0, 1.0], [0.0, 0.6, 0.8], [0.6, 0.0, 0.8]])
    scene = render_scene._Scene(np.zeros((3, 3)), np.array([[0, 1, 2]]), np.array([0]), [], np.zeros((0, 2, 3)), [],
                          normals=n)
    px, py, w = np.array([0.5, 10.5, 0.5]), np.array([0.5, 0.5, 10.5]), 20
    pix = np.array([0, 10, 10 * w, 3 * w + 3])  # the three corners' pixels, and one inside
    flat = np.array([[0.0, 0.0, 1.0]])
    got = render._smooth_normals(scene, np.zeros(4, dtype=int), pix, px, py, w, flat)
    assert np.allclose(got[:3], n)
    mix = 0.4 * n[0] + 0.3 * n[1] + 0.3 * n[2]
    assert got[3] == pytest.approx(mix / np.linalg.norm(mix))


def test_a_face_with_no_normals_shades_flat():
    scene = render_scene._Scene(np.zeros((3, 3)), np.array([[0, 1, 2]]), np.array([0]), [], np.zeros((0, 2, 3)), [],
                          normals=np.zeros((3, 3)))
    flat = np.array([[0.0, 0.0, 1.0]])
    got = render._smooth_normals(scene, np.zeros(1, dtype=int), np.array([0]), np.array([0.5, 10.5, 0.5]),
                                 np.array([0.5, 0.5, 10.5]), 20, flat)
    assert np.allclose(got, flat)


def test_a_steep_smooth_side_draws_no_outline_band():
    """A loft from a circle of r 20 up 40mm to one of r 18, seen from above: its side leans under 3deg from upright,
    so its depth changes fast within one face across a 2mm ring; only the silhouette is outlined (a pixel or two each
    side), not the ring (the mouse's sides from above drew a dark band)."""
    from io import BytesIO

    from PIL import Image

    from aicad import Datum, Loft, Part, Sketch, build, mm
    from aicad.kernel.render import BACKGROUND, EDGE, render

    class Leaning(Part):
        def build(self):
            self.top_at = Datum.frame(at=(0 * mm, 0 * mm, 40 * mm), normal="+z")
            self.body = Loft([Sketch.circle(20 * mm), Sketch.circle(18 * mm).on(self.top_at)])

    [view] = render(build(Leaning()), views=("top",), size=(400, 400))
    pixels = np.asarray(Image.open(BytesIO(view.png)).convert("RGB")).astype(int)
    row = pixels[200]
    edge = np.all(np.abs(row - np.array(EDGE)) <= 2, axis=1)
    covered = np.any(row != np.array(BACKGROUND), axis=1)
    assert covered.sum() > 200
    assert edge.sum() <= 8, edge.sum()  # the two silhouettes and the top's rim, a pixel or two each
