"""Fillet, Chamfer and Shell on several faces at once: a list of faces, or a feature for all it has (#301)."""
import math

import pytest

from aicad import Box, Chamfer, Cylinder, Fillet, Part, Shell, build, mm
from aicad.kernel import faces

A, R = 40, 5
CORE = A - 2 * R


class Cube(Part):
    def build(self):
        self.body = Box(A * mm, A * mm, A * mm)
        self.work()

    def work(self):
        pass


def volume(part):
    result = build(part)
    assert result.ok, [d.message for d in result.diagnostics]
    return faces.volume(result.built.body.shape)


def cube(work):
    return type("RoundedCube", (Cube,), {"work": work})()


def everywhere(self):
    self.round = Fillet(R * mm, edges_of=self.body)


def by_two_faces(self):  # the top's and the bottom's edges, and the four between them
    self.round = Fillet(R * mm, edges_of=[self.body.top, self.body.bottom, self.body.left, self.body.right])


@pytest.mark.parametrize("work", [everywhere, by_two_faces])
def test_every_edge_of_a_cube_rounds_in_one_fillet(work):
    exact = CORE ** 3 + 6 * CORE ** 2 * R + 3 * math.pi * CORE * R ** 2 + 4 / 3 * math.pi * R ** 3
    assert volume(cube(work)) == pytest.approx(exact, rel=1e-6)


def test_a_feature_names_its_own_faces_only():
    def work(self):
        self.boss = Cylinder(8 * mm, 10 * mm).on(self.body.top)
        self.edges = Chamfer(1 * mm, edges_of=self.boss)  # its free rim, and its foot in the corner with the cube

    plain = A ** 3 + math.pi * 64 * 10
    rim = math.pi * (2 * 8 - 2 / 3) / 2  # a 1 x 1 triangle turned about the axis, its centroid 8 - 1/3 out (Pappus)
    foot = math.pi * (2 * 8 + 2 / 3) / 2
    assert volume(cube(work)) == pytest.approx(plain - rim + foot, rel=1e-6)


def test_a_duct_is_open_at_both_ends():
    def work(self):
        self.hollow = Shell([self.body.top, self.body.bottom], 3 * mm)

    assert volume(cube(work)) == pytest.approx((A ** 2 - 34 ** 2) * A, rel=1e-9)


def test_a_refusal_names_paths():
    def work(self):
        self.round = Fillet(R * mm, edges_of=(self.body.top, self.body.left))

    [d] = [d for d in build(cube(work)).diagnostics if d.level == "error"]
    assert "(rounded_cube.body.top, rounded_cube.body.left)" in d.message and "object at" not in d.message, d.message
