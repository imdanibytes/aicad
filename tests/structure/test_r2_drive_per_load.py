"""R2 fix batch A3 (fix-A2-rereview C1; the controller's decision): a load drives a free motion when its work on it is
over `DRIVEN` of itself and over `FREE_LEAK` times that load's own reach of rounding (about ε·Σ|v_jᵀF_s|/λ_j over the
reference's soft modes: what the frame's rounding can put on the free motion from this load), never the frame-wide
reach of A2, which one unloaded slender member anywhere raised for every load. Work under `DRIVEN` is undriven; work
between the two is refused, coded `ill-conditioned`, naming the load and the free motion: aicad can't tell."""
import numpy as np
import pytest

import aicad.structure.frame as fr
from aicad.errors import AicadError
from aicad.structure.frame import IllConditioned, Linear, Undecided, solve
from tests.structure.test_fuzz_r2_conditioning import SLENDER, assert_agree, outcomes_linear, outcomes_solve
from tests.structure.test_fuzz_r2_drive_per_load import crit, verdicts
from tests.structure.test_fuzz_r2_linear import _rot, slender, tip_loads


@pytest.mark.parametrize("with_rod", [False, True])
def test_a_driven_slide_beside_an_unloaded_slender_rod_is_a_mechanism_in_both_solvers(with_rod):
    """C1's repro: 0.06N of 30N along an undriven slide. With an unloaded 1000 x 2mm rod elsewhere on the ground,
    72ba843f read a finite 29.29µm in both solvers (the rod's soft mode raised the frame-wide limit to 2.3e-3)."""
    f, fixed, tip, load = crit(with_rod)
    got = verdicts(f, fixed, load)
    assert [v if isinstance(v, str) else "finite" for v in got] == ["mechanism", "mechanism"]


def test_the_drive_limit_is_the_loads_own_reach_not_the_frames():
    """The rod raises no limit for a load that bends none of it: the load's reach of rounding stays at rounding's
    own (under 1e-10 of the load), with the rod or without, and its work, 1.4e-3, is a drive."""
    for with_rod in (False, True):
        f, fixed, tip, load = crit(with_rod)
        lin = Linear(f, fixed)
        free = lin._classified(None)
        F = np.zeros(6 * len(f.nodes))
        F[6 * tip:6 * tip + 6] = load[tip]
        Fr, size = lin.Z.T @ F, float(np.linalg.norm(F))
        assert free.bound(Fr) <= 1e-10 * size
        assert free.verdict(Fr, size) == "driven"


SLENDER_SLIDES = [  # (rod, the free joint, the drive in rad): a slide free along the rods, driven by the load
    ((1000.0, 2.0), 0, 3e-3), ((1000.0, 3.0), 0, 3e-4), ((2000.0, 3.0), 0, 1e-5), ((2000.0, 3.0), 2, 1e-5),
    ((1000.0, 6.0), 0, 1e-5), ((2000.0, 6.0), 2, 3e-4)]


@pytest.mark.parametrize("rod, at, drive", SLENDER_SLIDES)
def test_a_driven_slide_in_a_slender_chain_never_reads_finite(rod, at, drive):
    """The re-review's second probe: a rod–block–rod chain free to slide along itself, loaded across turned by
    `drive` toward the slide. 72ba843f read each a finite deflection (1000 x 2mm rods at 3e-3: 8.9e5mm). Now a
    mechanism, or refused where the load bends the rods so hard that rounding could carry its drive (never finite),
    alike in both solvers."""
    f, fixed, tip, R = slender(np.eye(3), rod=rod, free=(0,), at=at)
    load = {tip: np.r_[30 * np.sin(drive), 30 * np.cos(drive), 0, 0, 0, 0]}
    got = verdicts(f, fixed, load)
    assert all(isinstance(v, str) for v in got) and got[0] == got[1], got


def _undecided():
    """A load rounding can't place: 1000 x 2mm rods, the root joint free along them, 30N across turned 3e-3 toward
    the slide: its work on the slide 1.2e-3 of itself, over `DRIVEN`, under its reach (3.6e-4, times `FREE_LEAK`)."""
    f, fixed, tip, R = slender(np.eye(3), rod=(1000.0, 2.0), free=(0,), at=0)
    return f, fixed, tip, {tip: np.r_[30 * np.sin(3e-3), 30 * np.cos(3e-3), 0, 0, 0, 0]}


def test_a_load_rounding_cant_place_is_refused_coded_naming_the_load_and_the_motion_in_both_solvers():
    f, fixed, tip, load = _undecided()
    with pytest.raises(Undecided) as lin:
        Linear(f, fixed).solve([load], keep=True)
    with pytest.raises(Undecided) as sol:
        solve(f, fixed, load)
    for err in (lin.value, sol.value):
        assert isinstance(err, IllConditioned) and isinstance(err, AicadError) and err.code == "ill-conditioned"
        assert err.source  # at the user's line
        assert "can't tell whether" in err.message, err.message
        assert f"frame node {tip}" in err.message and "30N" in err.message, err.message  # the load
        assert "slides along its x" in err.message, err.message  # the free motion: the root spring's free dof
        assert "rod" in err.message, err.message  # what the load bends, and so what to stiffen
        assert "square the load to it" in err.message and "hold the motion" in err.message, err.message  # fixes
    assert lin.value.loads == [0]


def test_an_undriven_load_rounding_puts_over_driven_is_refused_never_called_undriven():
    """A turned slender chain free about its last joint, loaded square to the freed motion: in exact arithmetic no
    work, but rounding puts 2e-6 and 3.9e-6 of loads 1 and 2 on it in `Linear`, over `DRIVEN` and well inside their
    reach (1.2e-3): refused, each read alone too, the batch-mates' verdicts kept. Measured; A2 called both undriven by
    the frame-wide reach. `solve`'s own rounding puts 3.3e-6 of load 2 there (refused) and 6.6e-7 of load 1 (under
    `DRIVEN`: undriven at 9d6d5c4d; R2 fix A4, its reach 100x over `REACH_CAP`: refused, capped), as the rule says;
    never a mechanism."""
    turn = (5.859079748638109, 2.5781963064388562, 1.3522793502612653)
    f, fixed, tip, R = slender(_rot(*turn), (1804.6705280613473, 6.512323307646627),
                               (20.409114452176368, 132.47411976686396), (3,), 2)
    loads = tip_loads(R, tip)
    with pytest.raises(Undecided) as lin:
        Linear(f, fixed).solve(loads, keep=True)
    assert lin.value.loads == [1, 2]
    got, want = outcomes_linear(f, fixed, loads), outcomes_solve(f, fixed, loads)
    assert isinstance(got[1], Undecided) and isinstance(got[2], Undecided) and isinstance(want[2], Undecided)
    assert got[3] == want[3] == "mechanism"  # the moment about the rods drives the free twist
    assert_agree(got, want, rel=SLENDER)
    for e in (got[1], got[2], want[2]):
        assert f"frame node {tip}" in e.message and "turns about its x" in e.message, e.message


def test_the_drive_constants_are_aicads_and_the_frame_wide_reach_is_gone():
    """`FREE_LEAK` multiplies the load's own reach (aicad's 10: measured, rounding's actual leak at most 0.76 of the
    reach over 13,800 loads on turned slender chains, fix-A3-rereview); `SOFT_KEEP` the modes the reach is summed over
    exactly (the rest bounded by the softest of them)."""
    assert fr.FREE_LEAK == 10.0 and fr.SOFT_KEEP == 1e-4 and fr.DRIVEN == 1e-6
    assert "reach" not in fr._Free.__dataclass_fields__  # A2's frame-wide reach
