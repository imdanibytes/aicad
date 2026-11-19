"""R2 fix batch A3 (fix-A2-rereview C1; the controller's decision): a load drives a free motion when its work on it is
over `DRIVEN` of itself and over `FREE_LEAK` times that load's own reach of rounding (about ε·Σ|v_jᵀF_s|/λ_j over the
reference's soft modes: what the frame's rounding can put on the free motion from this load), never the frame-wide
reach of A2, which one unloaded slender member anywhere raised for every load. Work under `DRIVEN` is undriven; work
between the two is refused, coded `ill-conditioned`, naming the load and the free motion: aicad can't tell. R3 (spec
§6): on the kinematic reference each load's reach is at rounding (at most 1.4e-9 of it), so the band between is empty
and retired with `FREE_LEAK` and `Undecided`: work over `DRIVEN` is a drive, under it none (the restated tests below
say what each case now reads, and why)."""
import numpy as np
import pytest

import aicad.structure.frame as fr
from aicad.structure.frame import Unsolved, solve
from aicad.structure.frame_linear import Linear
from tests.structure.test_fuzz_r2_conditioning import outcomes_linear, outcomes_solve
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
    """A load rounding couldn't place on R2's reference: 1000 x 2mm rods, the root joint free along them, 30N across
    turned 3e-3 toward the slide: its work on the slide 1.2e-3 of itself there, over `DRIVEN`, under its reach (3.6e-4,
    times R2's `FREE_LEAK`). On the kinematic reference its work is 3e-3 of itself, its reach 3.8e-14."""
    f, fixed, tip, R = slender(np.eye(3), rod=(1000.0, 2.0), free=(0,), at=0)
    return f, fixed, tip, {tip: np.r_[30 * np.sin(3e-3), 30 * np.cos(3e-3), 0, 0, 0, 0]}


def test_a_load_rounding_cant_place_is_refused_coded_naming_the_load_and_the_motion_in_both_solvers():
    """R3 restated (spec §6; was refused `Undecided` in both): a mechanism in both solvers, the right answer, since it
    does 3e-3 of itself of work on the exact slide (the study's C3 item 2)."""
    f, fixed, tip, load = _undecided()
    got = Linear(f, fixed).solve([load], keep=True)
    assert got.modes[0] is not None  # R3: a mechanism (was Undecided)
    slide = np.abs(got.modes[0][:, 0])
    assert float(slide.max()) == pytest.approx(1.0) and float(np.abs(got.modes[0][:, 1:]).max()) < 1e-6
    with pytest.raises(Unsolved):  # R3: a mechanism in `solve` too
        solve(f, fixed, load)


# the turned chain's loads 1 and 2 against a 50-digit solve of the same reduced stiffness (`test_r3_kinematic.exact`):
# the study's C1 read 3.80e4 and 4.32e4mm, 6.5e-5 and 6.2e-5 off it
TURNED = (5.859079748638109, 2.5781963064388562, 1.3522793502612653)


def test_an_undriven_load_rounding_puts_over_driven_is_refused_never_called_undriven():
    """A turned slender chain free about its last joint, loaded square to the freed motion: in exact arithmetic no
    work. R3 restated (spec §6; R2 refused loads 1 and 2 `Undecided`, rounding putting 2e-6 and 3.9e-6 of them on R2's
    computed free motion): on the kinematic reference they do 2.6e-12 and 9.4e-12 of themselves of work on it, so they
    read finite in both solvers, 3.80e4 and 4.32e4mm, each within 1e-4 of a 50-digit solve (the study's C1: 6.5e-5,
    6.2e-5); load 3, the moment about the rods, still drives the free twist."""
    from tests.structure.test_r3_kinematic import exact

    f, fixed, tip, R = slender(_rot(*TURNED), (1804.6705280613473, 6.512323307646627),
                               (20.409114452176368, 132.47411976686396), (3,), 2)
    loads = tip_loads(R, tip)
    got, want = outcomes_linear(f, fixed, loads), outcomes_solve(f, fixed, loads)
    assert got[3] == want[3] == "mechanism"  # the moment about the rods drives the free twist
    for c, mm in ((1, 3.80e4), (2, 4.316e4)):  # R3: finite (was Undecided)
        truth = exact(f, fixed, loads[c], 1)
        for u in (got[c], want[c]):
            assert isinstance(u, np.ndarray), u
            assert float(np.abs(u - truth).max()) <= 1e-4 * float(np.abs(truth).max())
            assert float(np.abs(u).max()) == pytest.approx(mm, rel=2e-3)


def test_the_drive_constants_are_aicads_and_the_frame_wide_reach_is_gone():
    """R3 restated (spec §6): `FREE_LEAK` (R2's 10, the grey band's width over a load's reach) and `REACH_CAP` retired
    with the grey band; `SOFT_KEEP` stays, the modes the reach is summed over exactly, for the per-motion floor
    (`_Free.scale`); `DRIVEN` stays aicad's 1e-6."""
    assert fr.SOFT_KEEP == 1e-4 and fr.DRIVEN == 1e-6
    assert not hasattr(fr, "FREE_LEAK") and not hasattr(fr, "REACH_CAP") and not hasattr(fr, "Undecided")
    assert "reach" not in fr._Free.__dataclass_fields__  # A2's frame-wide reach
