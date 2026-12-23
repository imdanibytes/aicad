"""The pump example (`examples/pump`): its golden (`tests/examples/golden.py`), and its casing in every size, held to
what the params alone say of it."""
import pytest

from aicad import mm, variant
from aicad.kernel.common import compound, distance
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import centroid, sound_solid
from aicad.core.part_sizes import table
from tests.examples.golden import EXAMPLES, golden_test
from tests.helpers import example_lib

test_unchanged = golden_test("pump/parts/casing.py")
SIZES = ("80-180", "65-160", "125-260", "80-180 hung")


@pytest.mark.parametrize("size", SIZES)
def test_every_size_is_what_its_params_say(size):
    with example_lib(EXAMPLES / "pump"):
        from parts.casing import Casing
        assert tuple(table(Casing)) == SIZES
        part = variant(Casing, size)
        body = evaluate(part).body

    def faces(*roles) -> list:
        return [k.face for k, tags in body.table.faces.items() for f, role in roles
                if any(t.feature.name == f and t.role == role for t in tags)]

    assert sound_solid(body.shape)
    wall, half = part.wall / mm, part.width / mm / 2
    for role, axis, at in ((("suction", "end"), 2, half + 3 * wall + 0.45 * part.inlet / mm),
                           (("discharge", "end"), 1, part.lift / mm + 2 * wall)):
        assert [centroid(f)[axis] for f in faces(role)] == [pytest.approx(at, abs=1e-6)]
    assert len(faces(("suction_bolts", "wall"))) == len(faces(("discharge_bolts", "wall"))) == part.bolts
    assert len(faces(("studs", "wall"))) == 12
    assert ("foot" in {t.feature.name for tags in body.table.faces.values() for t in tags}) is (part.feet == "pair")
    water = faces(("passage", "side"), ("throat", "side"))
    outside = faces(("volute", "side"), ("neck", "side"), ("case", "end"))
    assert distance(compound(water), compound(outside)) >= 0.6 * wall  # no thin place but where a round eats in
