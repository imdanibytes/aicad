"""Ties in `tip_ok`'s and `stiffness_ok`'s report, ranked the same on every machine (theaiserver's goldens at master
9f82822d and 584106ac: the same build listed a gantry's mirror poses, joints and terms in another order, its solve's
last digits moving with the platform's BLAS):

- `band_of`: the worst pose, of poses within `TIED` of it the first (weak_router's y.plate -150mm and 150mm: tied
  to `settled` digits, they once straddled a rounding boundary on GitHub's runners and the report named the other);
- `_closing_order`: the stays-closed joints, tied ones by name (HTMCNC's ynut_bracket_l and _r);
- `_ranked`: the terms by their share of the work, a share under `TERM_NOISE` of the whole as 0 (a term that carries
  nothing reads 1e-14µm of noise: the router's x.z.cap_a and cap_b, HTMCNC's xnut_bracket and xscrew's drive)."""
from types import SimpleNamespace

from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.structure.kernel.stiffness_measured import band_of, settled
from aicad.kits.structure.kernel.stiffness_report import _closing_order, _ranked

NOISE = st.floats(min_value=-1e-7, max_value=1e-7)  # relative: a solve's last digits on another machine


def _reading(delta, pose):
    return SimpleNamespace(delta=delta, pose=pose, direction=0, end="soft", free=None)


@given(NOISE, NOISE, NOISE)
def test_the_worst_pose_of_tied_poses_is_the_first(a, b, c):
    readings = [_reading(0.5, 0), _reading(0.977 * (1 + a), 6), _reading(0.6, 7), _reading(0.977 * (1 + b), 8),
                _reading(0.977 * (1 + c), 2)]
    value, pose = band_of(readings, 0, "soft")
    assert pose == 2
    assert settled(value) == settled(0.977)


def test_tied_poses_across_a_rounding_boundary_are_still_tied():
    """Two poses 1e-8 apart either side of the sixth digit's boundary (`settled` rounds them apart): the first."""
    assert band_of([_reading(1.66959499, 6), _reading(1.66959501, 8)], 0, "soft")[1] == 6
    # the weak router's soft end along x, as read on a 4-CPU box, its two poses 2.6e-6 apart
    assert band_of([_reading(1.6696019517103813, 6), _reading(1.6695975742162268, 8)], 0, "soft")[1] == 6


def test_a_worse_pose_past_noise_still_wins():
    assert band_of([_reading(0.977, 2), _reading(0.98, 8)], 0, "soft")[1] == 8


@given(NOISE, NOISE)
def test_mirror_joints_close_in_name_order(a, b):
    got = _closing_order([(20.2, "the joint x.z.bed–x.plate"), (21.0 * (1 + a), "the joint ynut_bracket_l–yplate_l"),
                          (21.0 * (1 + b), "the joint ynut_bracket_r–yplate_r"), (1.99, "the joint y.spoil–y.plate")])
    assert [t for _, t in got] == ["the joint ynut_bracket_r–yplate_r", "the joint ynut_bracket_l–yplate_l",
                                   "the joint x.z.bed–x.plate", "the joint y.spoil–y.plate"]


@given(st.floats(min_value=-5e-6, max_value=5e-6), st.floats(min_value=-5e-6, max_value=5e-6))
def test_near_zero_mirror_joints_tie_past_the_largest_preloads_noise(a, b):
    # HTMCNC's tip_ok z: 13N and 4.13N, then ynut_bracket_l and _r both at 0.00852N, each carrying noise of the 13N
    got = _closing_order([(13.0, "the joint jaw_hi–zplate"), (4.13, "the joint jaw_lo–zplate"),
                          (0.00852 + a, "the joint ynut_bracket_l–yplate_l"),
                          (0.00852 + b, "the joint ynut_bracket_r–yplate_r")])
    assert [t for _, t in got][2] == "the joint ynut_bracket_r–yplate_r"


@given(st.lists(st.floats(min_value=-2e-13, max_value=2e-13), min_size=4, max_size=4), NOISE, NOISE)
def test_terms_that_carry_nothing_rank_in_the_loops_order(noise, a, b):
    parts = {"x.z.spindle's nose": 0.168 * (1 + a), "x.z.cutter": 0.0325, "left": 0.0107 * (1 + b),
             "x.z.cap_a": noise[0], "x.z.screw's drive": noise[1], "y.screw's drive": noise[2], "x.z.cap_b": noise[3]}
    assert [k for k, _ in _ranked(parts)] == ["x.z.spindle's nose", "x.z.cutter", "left", "x.z.cap_a",
                                             "x.z.screw's drive", "y.screw's drive", "x.z.cap_b"]
