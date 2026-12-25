"""A station whose bending is the solve's rounding reads its section's depth for any bending (`structure_readings.
_stress`, `STRESS_NOISE`): its gradient's direction is noise, which differed between machines (theaiserver at master
584106ac: the plotter's y.left_end and y.right_end, carrying nothing pinned, read a depth of 10.6mm or 212mm of a
217.5mm section, so their stations fell inside a joint's zone or not, and `holds` listed 58 inputs or 60)."""
import math

from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.structure.kernel.structure_readings import _stress
from aicad.strength.sections import StationSection

W, H = 60.0, 20.0  # along e1 (y), e2 (z)
EDGE = ((W / 2, H / 2), (-W / 2, H / 2), (-W / 2, -H / 2), (W / 2, -H / 2), (0.0, H / 2), (0.0, -H / 2))
I_Z, I_Y = H * W ** 3 / 12, W * H ** 3 / 12  # about e2 (bending along e1), about e1
S = ((0.0,) * 3,) * 3
SEC = StationSection(W * H, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), I_Z, I_Y, (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 1e4, "solid",
                     W * H, I_Z, I_Y, EDGE, 0, S, S)
AXES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


@given(st.floats(0, 2 * math.pi), st.floats(1e-14, 2e-5))
def test_a_noise_moment_reads_the_deepest_depth_whatever_its_direction(angle, size):
    forces = (0.0, 0.0, 0.0, 0.0, size * math.cos(angle), size * math.sin(angle))
    sigma, depth, _ = _stress(SEC, AXES, forces)
    assert sigma < 1e-6
    assert depth == SEC.deepest == W


def test_a_real_moment_reads_the_depth_it_bends_across():
    assert _stress(SEC, AXES, (0.0, 0.0, 0.0, 0.0, 1e4, 0.0))[1] == H  # about y: strains along z, across its 20mm
    assert _stress(SEC, AXES, (0.0, 0.0, 0.0, 0.0, 0.0, 1e4))[1] == W
