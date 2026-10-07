"""A diameter hole, or a spec hole without a seat, never lists `seat` in `inspect`'s valid paths or an unknown-role
message; a seated spec hole does (M6a Task 4 fix round 1): `paths` and `role_listing` agree with the tree."""
import pytest

from aicad import M3, Box, Holes, Part, build, hole, mm
from aicad.core.graph import role_listing
from aicad.paths import valid_paths
from aicad.tree import part_tree


def drilled(spec):
    class Block(Part):
        def build(self):
            self.body = Box(30 * mm, 30 * mm, 10 * mm)
            self.h = Holes(spec).through(self.body.top)

    return Block().record()


@pytest.mark.parametrize("spec", [3.4 * mm, hole.clearance(M3)])
def test_a_hole_without_a_seat_never_lists_one(spec):
    p = drilled(spec)
    assert not any(path.endswith(".seat") for path in valid_paths(p))
    assert "seat" not in role_listing(p.h)
    assert "seat" not in part_tree(p)["features"][1]["roles"]
    with pytest.raises(Exception) as err:
        p.h.sead
    assert "seat" not in str(err.value)


def test_a_seated_hole_lists_its_seat():
    p = drilled(hole.clearance(M3, seat="counterbore"))
    assert any(path.endswith(".h.seat") for path in valid_paths(p))
    assert role_listing(p.h) == "wall, bottom, start, seat"
