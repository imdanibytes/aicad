"""Smooth shading (the mouse): `render` shades each pixel by its triangle's surface normals interpolated at the
pixel, so a freeform face reads as a surface rather than its facets. Expected values: a ball's normal at a point is
the direction from its centre; the interpolation is the barycentric mix of the three vertex normals."""
import numpy as np
import pytest
from OCP.BRepPrimAPI import BRepPrimAPI_MakeSphere
from OCP.gp import gp_Pnt

from aicad.kernel import render


def test_a_meshed_ball_carries_its_surface_normals():
    mesh = render._mesh(BRepPrimAPI_MakeSphere(gp_Pnt(1, 2, 3), 10.0).Shape(), 0.05)
    radial = (mesh.nodes - np.array([1, 2, 3])) / 10.0
    assert len(mesh.normals) == len(mesh.nodes)
    assert np.allclose(np.linalg.norm(mesh.normals, axis=1), 1.0)
    assert np.abs(mesh.normals - radial).max() < 1e-6  # outward, the surface's own


def test_a_pixel_mixes_its_triangles_vertex_normals():
    n = np.array([[0.0, 0.0, 1.0], [0.0, 0.6, 0.8], [0.6, 0.0, 0.8]])
    scene = render._Scene(np.zeros((3, 3)), np.array([[0, 1, 2]]), np.array([0]), [], np.zeros((0, 2, 3)), [],
                          normals=n)
    px, py, w = np.array([0.5, 10.5, 0.5]), np.array([0.5, 0.5, 10.5]), 20
    pix = np.array([0, 10, 10 * w, 3 * w + 3])  # the three corners' pixels, and one inside
    flat = np.array([[0.0, 0.0, 1.0]])
    got = render._smooth_normals(scene, np.zeros(4, dtype=int), pix, px, py, w, flat)
    assert np.allclose(got[:3], n)
    mix = 0.4 * n[0] + 0.3 * n[1] + 0.3 * n[2]
    assert got[3] == pytest.approx(mix / np.linalg.norm(mix))


def test_a_face_with_no_normals_shades_flat():
    scene = render._Scene(np.zeros((3, 3)), np.array([[0, 1, 2]]), np.array([0]), [], np.zeros((0, 2, 3)), [],
                          normals=np.zeros((3, 3)))
    flat = np.array([[0.0, 0.0, 1.0]])
    got = render._smooth_normals(scene, np.zeros(1, dtype=int), np.array([0]), np.array([0.5, 10.5, 0.5]),
                                 np.array([0.5, 0.5, 10.5]), 20, flat)
    assert np.allclose(got, flat)
