"""One mesh of a part for every analysis: in its own axes, with the lines of what touches it drawn on it, as fine as the
finest of the design's checks asks."""
from dataclasses import dataclass

import numpy as np
import pytest

from aicad import Assembly, Box, Cylinder, Length, Part, build, mm
from aicad.analysis.elements import Sizing, finest
from aicad.analysis.kernel.part_mesh import drawn, part_mesh
from aicad.checks import Declaration, Measured
from aicad.kernel.measure.base import check_result
from aicad.profile import Profile
from tests.solid.shapes import box

pytest.importorskip("netgen")
SEEN = []


@dataclass(frozen=True, eq=False)
class Reads(Declaration):
    """A check that reads its part's mesh, no larger than `size`."""

    measured_by = Measured("tests.analysis.test_part_mesh:measure_reads")
    part: object = None
    size: float = 5.0
    keyed = False

    def meshes(self):
        return ((self.part, Sizing(size=self.size)),)


def measure_reads(node, decl, call):
    made = part_mesh(node.children[decl.part.name], [Sizing(size=decl.size)])
    SEEN.append((decl.name, made))
    return check_result(node, decl, "pass", f"{len(made.el.tets)} tets")


class Plate(Part):
    process = "turn"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 5 * mm).at(0 * mm, 0 * mm, 0 * mm)


class Post(Part):
    process = "turn"
    material = "aluminium_6061"

    def build(self):
        self.body = Cylinder(8 * mm, 20 * mm).at(5 * mm, 3 * mm, 5 * mm)


class Stand(Assembly):
    along: Length = 0 * mm

    def build(self):
        self.plate = Plate().at(self.along, 0 * mm, 0 * mm)
        self.post = Post().at(self.along, 0 * mm, 0 * mm)

    def checks(self):
        yield Reads(part=self.plate, size=9.0, name="coarse")
        yield Reads(part=self.plate, size=4.0, name="fine")


def _stand(**how):
    SEEN.clear()
    result = build(Stand(**{k: v for k, v in how.items() if k == "along"}), Profile(process="turn"),
                   **{k: v for k, v in how.items() if k != "along"})
    assert not [d for d in result.diagnostics if d.level == "error"], [str(d) for d in result.diagnostics]
    return result, dict(SEEN)


def _areas(mesh):
    a, b, c = (mesh.points[mesh.tris[:, i]] for i in range(3))
    return np.bincount(mesh.tri_face, np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2)


def test_two_checks_of_a_part_read_one_mesh_as_fine_as_the_finer_asks():
    _, seen = _stand()
    assert seen["coarse"] is seen["fine"] and seen["coarse"].sizing.size == 4.0


def test_a_neighbours_edge_is_an_edge_of_the_mesh_and_a_face_keeps_its_number():
    _, seen = _stand()
    made = seen["fine"]
    p = made.el.points[np.unique(made.el.tris)]
    ring = np.abs(np.hypot(p[:, 0] - 5, p[:, 1] - 3) - 8) < 1e-3
    assert (ring & (np.abs(p[:, 2] - 5) < 1e-6)).sum() >= 8
    assert sorted(_areas(made.el)) == pytest.approx([150, 150, 200, 200, 1200, 1200], rel=1e-6)


def test_a_part_keeps_its_mesh_where_its_assembly_puts_it():
    _, here = _stand()
    _, there = _stand(along=25 * mm)
    one, other = here["fine"], there["fine"]
    assert np.allclose(one.el.points, other.el.points, atol=1e-9)
    assert np.allclose(other.stands[1] - one.stands[1], [25, 0, 0])


def test_finer_at_a_point_is_the_same_body_and_the_same_mesh_each_time():
    _, seen = _stand()
    made = seen["fine"]
    more = made.finer(((-20.0, -15.0, 0.0, 0.2),))
    assert more is made.finer(((-20.0, -15.0, 0.0, 0.2),)) and more.drawn is made.drawn
    assert len(more.el.tets) > 1.15 * len(made.el.tets)


def test_what_overlaps_a_part_or_would_leave_a_sliver_is_not_drawn_on_it():
    plate = box((0, 0, 0), (40, 30, 5))
    beside, through, hair = box((0, 0, 5), (10, 10, 9)), box((15, -5, -5), (20, 50, 20)), box((0.01, 0, 5), (20, 30, 9))
    got = drawn(plate, {"beside": beside, "through": through, "hair": hair})
    assert set(got.apart) == {"through", "hair"} and "sliver" in got.apart["hair"]
    assert len(got.face_of) == 7 and np.array_equal(np.unique(got.face_of), np.arange(6))


def test_a_contact_that_leaves_a_strip_beside_it_is_drawn_only_for_elements_that_small():
    plate, head = box((0, 0, 0), (40, 30, 5)), box((20, 0.5, 5), (28, 8, 9))  # 0.5mm in from the plate's long edge
    assert "sliver of a face 0.5mm" in drawn(plate, {"head": head}, 4.0).apart["head"]
    assert not drawn(plate, {"head": head}, 1.0).apart
    rib = box((-5, 10, 5), (45, 10.5, 9))  # the contact itself as narrow: what lands there is drawn
    assert not drawn(plate, {"rib": rib}, 4.0).apart


def test_the_finest_of_each_thing_asked():
    got = finest([Sizing(size=5, per_edge=2), Sizing(walls=1.0, curvature=3, points=((0, 0, 0, 1),))])
    assert (got.size, got.walls, got.per_edge, got.curvature, len(got.points)) == (5, 1.0, 2, 3, 1)
    assert got.on(4.0).size == 4.0 and got.on(9.0).size == 5
