"""Whether a part bent as far as it is has passed through itself: a strip rolled up along a circle."""
import numpy as np
import pytest

from aicad.kits.overload.meeting import through_itself
from tests.solid.shapes import box, meshed

pytest.importorskip("netgen")


def rolled(mesh, long: float, turn: float) -> np.ndarray:
    """How far each node goes as the strip along x is rolled up by `turn` degrees about y."""
    x, y, z = mesh.points.T
    r = long / np.radians(turn)
    at = x / r
    inner = r - z - at / 6  # each turn some 1mm inside the one before
    return np.column_stack([inner * np.sin(at), y, r - inner * np.cos(at)]) - mesh.points


@pytest.mark.parametrize("turn, meets", [(0.1, False), (180, False), (345, False), (385, True)])
def test_a_strip_rolled_past_its_own_start_runs_into_it(turn, meets):
    mesh = meshed(box((0, 0, 0), (100, 6, 2)), size=2.0)
    within = through_itself(mesh, rolled(mesh, 100.0, turn))
    assert bool(len(within)) == meets
    if meets:  # the last 25 degrees of it, and what they run into
        at = mesh.points[within, 0]
        assert ((at < 9) | (at > 91)).all()
