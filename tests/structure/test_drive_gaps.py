"""R2 fix batch A4 (fix-A3-rereview I1, I2, m2, m3; the controller's decisions): the drive test's last gaps.

- I1: a load whose work on a free motion is under `DRIVEN` is undriven only while its own reach of rounding is under
  aicad's `REACH_CAP` (1e-5 of itself); over it, rounding could hide a drive several times `DRIVEN`, so it is refused
  (`Undecided`, coded `ill-conditioned`), never read finite.
- m3: a drive is judged per free motion: the load's work over the free motion's own size at the loaded nodes, so a
  slide of a hundred nodes no longer dilutes it tenfold (down to the load's reach over `DRIVEN`, under which rounding
  could put the work there).
- m2: `Undecided` mid-way through `solve`'s contact-release loop is not refused there: an undecided drive is a step
  direction as a drive is, an undecided still state a provisional one, and the refusal comes only where the loop ends
  on it (or nothing closes on its step).
- I2: in `holds` the refusal names the loads, the parts that move and the members in the user's terms.

R3 (spec §6): the kinematic reference puts each load's reach at rounding, so I1's cap, m2's undecided states and I2's
"can't tell" refusal are retired with `Undecided`; the tests of them below are restated by what each case now reads."""
import shutil
from pathlib import Path

import numpy as np
import pytest

import aicad.strength.frame as fr
from aicad import build_file
from aicad.strength.frame import REF_FORCE, REF_MOMENT, Beam, BeamFrame, Spring, Tie, Unsolved, solve
from aicad.strength.frame_linear import Linear
from tests.structure.test_frame import A, B, IY, IZ
from tests.structure.test_frame import E as E_LEG
from tests.structure.test_frame import G as G_LEG
from tests.structure.test_frame import KAPPA as KAPPA_LEG
from tests.structure.test_fuzz_drive_per_load import verdicts
from tests.structure.test_fuzz_linear import _rot, slender
from tests.structure.test_fuzz_springs import KAPPA, E, G, _section

RIGID = (REF_FORCE,) * 3 + (REF_MOMENT,) * 3
ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


def _kinds(got) -> list:
    """`verdicts`' readings as words: "mechanism", "refused" or "finite"."""
    return [v if isinstance(v, str) else "finite" for v in got]


def _hidden():
    """fix-A3-rereview I1's repro (`probes/a3rr/hide_repro.py`): a turned chain of two 1666 x 5.15mm rods, the root
    joint free along them, 30N at the tip chosen square to `Linear`'s computed free motion at 9d6d5c4d (R2's
    reference; its turn from across the rods toward them, `test_kinematic.HIDDEN`, pinned here since R3's computed
    free motion is the exact one). Its work on the exact free motion is 1.4e-5 of the load, yet both solvers read a
    finite 6.4e4mm at 9d6d5c4d."""
    from tests.structure.test_kinematic import HIDDEN, HIDDEN_TURN

    f, fixed, tip, R = slender(_rot(*HIDDEN_TURN), (1665.786008232898, 5.1521259348543555), (20.0, 100.0), (0,), 0)
    v = np.cos(HIDDEN) * R[:, 1] + np.sin(HIDDEN) * R[:, 0]
    return f, fixed, tip, {tip: np.r_[30 * v, 0, 0, 0]}


def test_a_drive_r2s_rounding_hid_is_a_mechanism_in_both_solvers():
    """I1: the repro's load, square to R2's computed free motion. R3 restated (spec §6; R2 refused it `Undecided`,
    capped, in both solvers): a mechanism in both, the drive R2's rounding hid (1.4e-5 of itself on the exact free
    motion, the study's C3 item 4). Neither reads it finite, as before."""
    f, fixed, tip, load = _hidden()
    assert _kinds(verdicts(f, fixed, load)) == ["mechanism", "mechanism"]  # R3: mechanisms (were refused)


def test_the_reach_cap_and_free_leak_are_retired_and_driven_is_aicads():
    """R3 restated (spec §6): `REACH_CAP` and `FREE_LEAK` retired with the grey band (each load's reach on the
    kinematic reference at most 1.4e-9 of it, 700x under `DRIVEN`); `DRIVEN` aicad's 1e-6."""
    assert not hasattr(fr, "REACH_CAP") and not hasattr(fr, "FREE_LEAK") and fr.DRIVEN == 1e-6


def _arm(nodes=100, slide=True, spare=False):
    """A stiff 60x60 arm 600mm long in `nodes` pieces along x from a joint (a spring free along x when `slide`, else
    `RIGID`), loaded at its tip; with `spare`, an unloaded 60x60 block on a slide of its own beside it (a free motion
    the load does no work on). `(frame, fixed, tip)`."""
    f = BeamFrame()
    g = f.node((0, 0, 0))
    a = f.node((0, 0, 0))
    f.springs.append(Spring(g, a, ((0.0,) if slide else RIGID[:1]) + RIGID[1:], tag="slide"))
    A_, Iy, Iz, J = _section(60.0, 60.0)
    last = a
    for k in range(1, nodes + 1):
        p = f.node((600.0 * k / nodes, 0, 0))
        f.beams.append(Beam(last, p, E, G, A_, Iy, Iz, J, KAPPA * A_, KAPPA * A_, (0, 1, 0), tag=("arm",)))
        last = p
    if spare:
        q, s0 = f.node((0, 500, 0)), f.node((0, 500, 0))
        f.ties.append(Tie(g, q, arm=True))
        f.springs.append(Spring(q, s0, (0.0,) + RIGID[1:], tag="spare slide"))
        s1 = f.node((100, 500, 0))
        f.beams.append(Beam(s0, s1, E, G, A_, Iy, Iz, J, KAPPA * A_, KAPPA * A_, (0, 1, 0), tag=("block",)))
    return f, {g: range(6)}, last


def test_a_drive_is_judged_per_free_motion_not_diluted_by_its_hundred_nodes():
    """m3: 30N turned 3e-6 toward a slide that moves a hundred nodes works 3e-6 of itself per unit of the slide at
    the tip, but only 3e-7 on the slide's unit motion over all its nodes, under `DRIVEN`: 9d6d5c4d read it finite in
    both solvers. It is a mechanism."""
    f, fixed, tip = _arm()
    th = 3e-6
    load = {tip: np.r_[30 * np.sin(th), 0, 30 * np.cos(th), 0, 0, 0]}
    lin = Linear(f, fixed)
    free = lin._classified(None)
    F = np.zeros(6 * len(f.nodes))
    F[6 * tip:6 * tip + 6] = load[tip]
    assert free.work(lin.Z.T @ F) < fr.DRIVEN * 30  # the diluted work: under DRIVEN
    assert _kinds(verdicts(f, fixed, load)) == ["mechanism", "mechanism"]


def test_a_load_square_to_its_free_motion_or_on_another_part_still_reads_finite():
    """m3's normalisation is floored at the load's reach over `DRIVEN`: a load square to the slide, and a load on a
    held arm beside an unloaded block's free slide (which moves none of the loaded node, so only rounding's share of
    it is there), stay undriven in both solvers."""
    f, fixed, tip = _arm()
    assert _kinds(verdicts(f, fixed, {tip: np.r_[0, 0, 30.0, 0, 0, 0]})) == ["finite", "finite"]
    f, fixed, tip = _arm(slide=False, spare=True)
    for v in ((0, 0, 30.0), (30.0, 0, 0), (0, 30.0, 0), (17.0, 13.0, 19.0)):
        assert _kinds(verdicts(f, fixed, {tip: np.r_[v, 0, 0, 0]})) == ["finite", "finite"], v


def _corners(pts=((10, 20), (-10, 20), (-10, -20), (10, -20))):
    """A post on a block bearing on the ground at `pts` (one-way), held in-plane and in twist at its centre by a
    spring (free normal to the ground and about the in-plane axes, which the corners hold), so its free motions are
    classified on the reference (`tests/structure/test_frame.py`'s block, sprung)."""
    f = BeamFrame()
    ground, block = f.node((0, 0, 0)), f.node((0, 0, 0))
    up = ((0, 0, 1), (1, 0, 0), (0, 1, 0))
    f.springs.append(Spring(ground, block, (0.0, 1e5, 1e5, 1e9, 0.0, 0.0), up, tag="slide"))
    corners = []
    for x, y in pts:
        a, b = f.node((x, y, 0)), f.node((x, y, 0))
        f.ties += [Tie(ground, a, arm=True), Tie(block, b, arm=True)]
        corners.append(len(f.ties))
        f.ties.append(Tie(a, b, up, (0,), one_way=True))
    top = f.node((0, 0, 50))
    f.beams.append(Beam(block, top, E_LEG, G_LEG, A, IY, IZ, 0.1 * A * B * B, KAPPA_LEG * A, KAPPA_LEG * A, (1, 0, 0)))
    return f, ground, top, corners


def _verdicts(monkeypatch):
    """`_Free.verdict`'s answers, in order, through the release loop (counted in the list returned)."""
    real = fr._Free.verdict
    calls = []

    def verdict(self, Fr, size, *args):
        got = real(self, Fr, size, *args)
        calls.append(got)
        return got

    monkeypatch.setattr(fr._Free, "verdict", verdict)
    return calls


TIPPED = np.array([49.721, 48.084, -1000.0, -13794.053, -12220.541, 0.0])  # one corner lifts; three carry it


def test_each_state_of_the_release_loop_on_three_corners_is_decided_undriven(monkeypatch):
    """m2: with every corner engaged, a corner pulls, is released, and the loop ends on the three that carry it. R3
    restated (spec §6; at 9d6d5c4d this test patched the first state undecided and checked the loop moved on from it):
    no state can be undecided now; each is decided, undriven, and the solution is the frame's."""
    f, ground, top, corners = _corners()
    calls = _verdicts(monkeypatch)
    got = solve(f, {ground: range(6)}, {top: TIPPED})
    assert calls == ["undriven", "undriven"]
    assert got.converged and got.released == [corners[3]]


# a block on four corners tipped past one edge: the loop releases one corner, then a second, steps along the free
# tilt until a released corner closes, then frees the last and finds the block tips (a mechanism)
TIPPING_AT = ((16.14041000202488, -12.086004062979361), (4.574801844594944, -4.2508084351914555),
              (-10.22500655620631, 8.739946297453633), (-24.12001804680984, -24.189113852624054))
TIPPING = np.array([-23.844, 22.319, -1000.0, 11134.052, 16505.871, 0.0])


def test_a_drive_mid_loop_is_a_step_and_the_loop_reaches_the_frames_mechanism(monkeypatch):
    """m2: the mid-way drive steps on, closes a corner, and the loop reaches the frame's own verdict: a mechanism, its
    third and last states driven, five in all. R3 restated (spec §6; this test also patched the third and the last
    state undecided, the first stepping on as the drive did and the last refused): those states are the drive's, and
    every verdict the loop takes is "driven" or "undriven", never a third (folded in from R2's test that the loop
    refused an undecided state it ended on)."""
    f, ground, top, corners = _corners(TIPPING_AT)
    calls = _verdicts(monkeypatch)
    with pytest.raises(Unsolved):
        solve(f, {ground: range(6)}, {top: TIPPING})
    assert calls[2] == "driven" and calls[-1] == "driven" and len(calls) == 5, calls
    assert set(calls) <= {"driven", "undriven"}, calls


def _stage(tmp_path_factory, lines: list[str], name: str):
    stage = ("from aicad.kits.structure import Load, Support, holds_ok\nfrom aicad import *\nfrom lib.stage import Stage\n"
             "\n\nclass OneStage(Stage):\n    def checks(self):\n"
             + "\n".join(lines) + "\n\n\n__main_part__ = OneStage\n")
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp(name) / "router", ignore=IGNORE))
    (root / "parts" / "one.py").write_text(stage)
    return root


def _off_path(force: tuple) -> str:
    """A holds of the stage with its bed (and so its drive) off the path: its plate free along its rails (x)."""
    return (f"        yield holds_ok(self.plate, self.carriages, self.rails, supports=[Support(self.bed)], "
            f"loads=[Load(self.plate.flange_seat, force=({force[0]!r} * N, {force[1]!r} * N, {force[2]!r} * N), "
            f"kind='short')])")


def _tilted(th: float, plane: str = "y") -> tuple:
    s, c = 30 * np.sin(th), 30 * np.cos(th)
    return (float(s), float(c), 0.0) if plane == "y" else (float(s), 0.0, float(c))


@pytest.fixture(scope="module")
def tilted(tmp_path_factory):
    """The router's stage, its drive off the path, 30N square to its rails and turned 1e-5 toward them."""
    root = _stage(tmp_path_factory, [_off_path(_tilted(0.0)), _off_path(_tilted(1e-5)), _off_path(_tilted(1e-5, "z"))],
                  "t")
    got = build_file("parts/one.py", root=root)
    return [c for c in got.checks if c.name.startswith("holds")]


def test_holds_says_a_load_turned_1e5_toward_free_rails_is_not_carried(tilted):
    """m3, the re-review's stageprobe: about a hundred nodes move with the plate, so 1e-5 of the load along the free
    rails read 9.8e-7 of it on the slide's unit motion, under `DRIVEN`, and 9d6d5c4d passed it at 1.66µm. Square to
    the rails it still passes."""
    square, toward_y, toward_z = tilted
    assert square.passed and square.warns != "load-not-carried", square.message
    for c in (toward_y, toward_z):
        assert c.passed and c.warns == "load-not-carried", c.message
        assert "slide along x on their rails, and no drive on the path holds them along it" in c.message, c.message


@pytest.fixture(scope="module")
def refused(tmp_path_factory):
    """The stage's drive off the path, 30N turned 0.01 toward the rails and square to them. R3: with no grey band to
    force (R2 set `FREE_LEAK` at 1e30 and `REACH_CAP` at 0 here), aicad's `TOO_SOFT` at 1 makes every held solve too
    soft to read, so the square load, which the solver must read, is refused; the turned one drives the rails, decided
    before any stiffness is read. Forced, since no stage path is too soft naturally within reason (the R3 review asked
    for one): the square load's path estimates a condition of 1.6e5 to 1.7e6 (measured), 6e6x under `TOO_SOFT`, and
    the softest material aicad has (printed plastic, a hundredth of the rails' steel) brings it nowhere near; only a
    wire-thin member does (`test_kinematic`'s hairs), which the stage has none of and its drive hint needs."""
    root = _stage(tmp_path_factory, [_off_path(_tilted(1e-2)), _off_path(_tilted(0.0))], "r")
    mp = pytest.MonkeyPatch()
    mp.setattr(fr, "TOO_SOFT", 1.0)
    try:
        got = build_file("parts/one.py", root=root)
    finally:
        mp.undo()
    return [c for c in got.checks if c.name.startswith("holds")]


def test_holds_refuses_a_load_it_cant_place_in_the_users_terms(refused):
    """I2: a refusal in the user's terms at the holds' line, coded `ill-conditioned`, never a frame node nor a
    spring's kind. R3 restated (spec §6, the study's C3 item 5; R2's "can't tell whether" refusal is retired): the
    turned load drives the carriages along their rails (load-not-carried), and the square one is refused "too soft
    to read", its members read from the true stiffness's response under the load: the rails, then the plate (R2's
    reference soft modes named the carriages and the plate on the kinematic one, saying nothing of what is soft). R2
    fix H1's hint stays where a path is still refused: its drive beside the path, the parts to add."""
    driven, still = refused
    assert driven.passed and driven.warns == "load-not-carried", driven.message
    assert "slide along x on their rails, and no drive on the path holds them along it" in driven.message
    assert not still.passed and still.code == "ill-conditioned", still.message
    assert still.source and still.source.endswith("one.py:9"), still.source
    m = still.message
    assert "too soft to read (ill-conditioned)" in m and "the load bends " in m, m
    assert "frame node" not in m and "guide slides" not in m and "its x" not in m, m
    # the rails' shares tie to 5e-12; ties order by name (frame._ranked)
    assert "the load bends rails[0], rails[1], plate most: stiffen them (a stiffer section) or shorten them" in m, m
    assert ("; screw's drive beside the path (SFU1204: nut to bk) has parts off it: add nut, screw and bk to the path"
            in m), m  # R2 fix H1's hint, on a path still refused (test_holds_drive_path)
