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
- I2: in `holds` the refusal names the loads, the parts that move and the members in the user's terms."""
import shutil
from pathlib import Path

import numpy as np
import pytest

import aicad.structure.frame as fr
from aicad import build_file
from aicad.structure.frame import REF_FORCE, REF_MOMENT, Beam, Frame, Linear, Spring, Tie, Undecided, Unsolved, solve
from tests.structure.test_frame import A, B, IY, IZ
from tests.structure.test_frame import E as E_LEG
from tests.structure.test_frame import G as G_LEG
from tests.structure.test_frame import KAPPA as KAPPA_LEG
from tests.structure.test_fuzz_r2_drive_per_load import verdicts
from tests.structure.test_fuzz_r2_linear import _rot, slender
from tests.structure.test_fuzz_r2_springs import KAPPA, E, G, _section

RIGID = (REF_FORCE,) * 3 + (REF_MOMENT,) * 3
ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


def _kinds(got) -> list:
    """`verdicts`' readings as words: "mechanism", "refused" or "finite"."""
    return [v if isinstance(v, str) else "finite" for v in got]


def _hidden():
    """fix-A3-rereview I1's repro (`probes/a3rr/hide_repro.py`): a turned chain of two 1666 x 5.15mm rods, the root
    joint free along them, 30N at the tip chosen square to `Linear`'s computed free motion. Its work on the exact
    free motion is 3.9e-6 of the load, yet both solvers read a finite 6.4e4mm at 9d6d5c4d."""
    f, fixed, tip, R = slender(_rot(4.325510808177217, 2.443593306860709, 0.8488113410558097),
                               (1665.786008232898, 5.1521259348543555), (20.0, 100.0), (0,), 0)
    lin = Linear(f, fixed)
    free = lin._classified(None)

    def Fr(v):
        F = np.zeros(6 * len(f.nodes))
        F[6 * tip:6 * tip + 3] = 30 * v
        return lin.Z.T @ F

    x, perp = R[:, 0], R[:, 1]
    a, b = float((free.Q.T @ Fr(perp))[0]), float((free.Q.T @ Fr(x))[0])
    th = np.arctan2(-a, b)
    return f, fixed, tip, {tip: np.r_[30 * (np.cos(th) * perp + np.sin(th) * x), 0, 0, 0]}


def test_a_drive_rounding_could_hide_under_driven_is_refused_never_read_finite():
    """I1: the repro's load does under `DRIVEN` of work on `Linear`'s free motion, but its reach is far over aicad's
    cap (it bends the rods by metres), so `Linear` refuses it, capped; `solve`'s rounding differs, and it refuses too.
    Neither reads it finite."""
    f, fixed, tip, load = _hidden()
    assert _kinds(verdicts(f, fixed, load)) == ["refused", "refused"]
    with pytest.raises(Undecided) as lin:
        Linear(f, fixed).solve([load], keep=True)
    err = lin.value
    assert err.capped and err.work <= fr.DRIVEN and err.reach > fr.REACH_CAP, (err.work, err.reach)
    assert err.code == "ill-conditioned" and err.source
    assert f"under aicad's {fr.DRIVEN:g} for a drive" in err.message, err.message
    assert f"over aicad's cap of {fr.REACH_CAP:g}" in err.message, err.message
    assert "hold the motion" in err.message and "stiffer section" in err.message and "rod" in err.message, \
        err.message
    assert "square the load to it" not in err.message, err.message  # it is square to it already
    with pytest.raises(Undecided):
        solve(f, fixed, load)


def test_the_reach_cap_is_aicads():
    """aicad's: the false refusals it makes are all on frames that deflect 138mm or more at 30N (fix-A3-rereview's
    truth_cap.py), and the weak router's largest undriven reach, 1.56e-6, stands 6x under it."""
    assert fr.REACH_CAP == 1e-5 and fr.FREE_LEAK == 10.0 and fr.DRIVEN == 1e-6


def _arm(nodes=100, slide=True, spare=False):
    """A stiff 60x60 arm 600mm long in `nodes` pieces along x from a joint (a spring free along x when `slide`, else
    `RIGID`), loaded at its tip; with `spare`, an unloaded 60x60 block on a slide of its own beside it (a free motion
    the load does no work on). `(frame, fixed, tip)`."""
    f = Frame()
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
    f = Frame()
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


def _verdicts_as(monkeypatch, at: dict):
    """`_Free.verdict` with the calls `at` (index -> verdict) answered so: a load aicad can't tell drives a free motion
    at that state of the release loop. The calls are counted in the list returned."""
    real = fr._Free.verdict
    calls = []

    def verdict(self, Fr, size, *args):
        got = real(self, Fr, size, *args)
        calls.append(got)
        return at.get(len(calls) - 1, got)

    monkeypatch.setattr(fr._Free, "verdict", verdict)
    return calls


TIPPED = np.array([49.721, 48.084, -1000.0, -13794.053, -12220.541, 0.0])  # one corner lifts; three carry it


def test_an_undecided_start_of_the_release_loop_is_provisional_when_the_loop_moves_on(monkeypatch):
    """m2: with every corner engaged the load can't be told (patched: `Undecided`, under `DRIVEN`), but a corner
    pulls, is released, and the state the loop ends on is decided: the solution is the unpatched one. 9d6d5c4d refused
    at the start."""
    f, ground, top, corners = _corners()
    want = solve(f, {ground: range(6)}, {top: TIPPED})
    assert want.converged and want.released == [corners[3]]
    calls = _verdicts_as(monkeypatch, {0: "undecided"})
    got = solve(f, {ground: range(6)}, {top: TIPPED})
    assert calls == ["undriven", "undriven"]
    assert got.converged and got.released == want.released
    assert np.allclose(got.u, want.u, rtol=1e-9, atol=1e-12)


def test_an_undecided_state_the_release_loop_ends_on_is_refused(monkeypatch):
    """m2: where the loop ends on the state aicad can't tell (patched at its last solve), it refuses, naming it."""
    f, ground, top, corners = _corners()
    _verdicts_as(monkeypatch, {1: "undecided"})
    with pytest.raises(Undecided) as err:
        solve(f, {ground: range(6)}, {top: TIPPED})
    assert err.value.code == "ill-conditioned" and "can't tell whether" in err.value.message


# a block on four corners tipped past one edge: the loop releases one corner, then a second, steps along the free
# tilt until a released corner closes, then frees the last and finds the block tips (a mechanism)
TIPPING_AT = ((16.14041000202488, -12.086004062979361), (4.574801844594944, -4.2508084351914555),
              (-10.22500655620631, 8.739946297453633), (-24.12001804680984, -24.189113852624054))
TIPPING = np.array([-23.844, 22.319, -1000.0, 11134.052, 16505.871, 0.0])


def test_an_undecided_drive_mid_loop_is_a_step_as_a_drive_is_and_the_loop_goes_on(monkeypatch):
    """m2: the mid-way drive (patched: `Undecided`, over `DRIVEN`) steps on as the drive did, closes the same corner,
    and the loop reaches the frame's own verdict: a mechanism, after as many solves as unpatched. 9d6d5c4d refused at
    the mid-way state. Where nothing closes on an undecided step, it refuses."""
    f, ground, top, corners = _corners(TIPPING_AT)
    calls = _verdicts_as(monkeypatch, {})
    with pytest.raises(Unsolved):
        solve(f, {ground: range(6)}, {top: TIPPING})
    want = list(calls)
    assert want[2] == "driven" and want[-1] == "driven" and len(want) == 5, want
    calls = _verdicts_as(monkeypatch, {2: "undecided"})
    with pytest.raises(Unsolved):
        solve(f, {ground: range(6)}, {top: TIPPING})
    assert calls == want
    _verdicts_as(monkeypatch, {4: "undecided"})  # its last step closes nothing: can't tell whether it tips
    with pytest.raises(Undecided):
        solve(f, {ground: range(6)}, {top: TIPPING})


def _stage(tmp_path_factory, lines: list[str], name: str):
    stage = ("\nfrom aicad import *\nfrom lib.stage import Stage\n\n\nclass OneStage(Stage):\n    def checks(self):\n"
             + "\n".join(lines) + "\n\n\n__main_part__ = OneStage\n")
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp(name) / "router", ignore=IGNORE))
    (root / "parts" / "one.py").write_text(stage)
    return root


def _off_path(force: tuple) -> str:
    """A holds of the stage with its bed (and so its drive) off the path: its plate free along its rails (x)."""
    return (f"        yield holds(self.plate, self.carriages, self.rails, supports=[Support(self.bed)], "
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
    """The stage's drive off the path, 30N turned 0.01 toward the rails with `FREE_LEAK` at 1e30 (every drive within
    reach of rounding), and square to them with `REACH_CAP` at 0 (every still load's reach over it): both refused."""
    root = _stage(tmp_path_factory, [_off_path(_tilted(1e-2)), _off_path(_tilted(0.0))], "r")
    mp = pytest.MonkeyPatch()
    mp.setattr(fr, "FREE_LEAK", 1e30)
    mp.setattr(fr, "REACH_CAP", 0.0)
    try:
        got = build_file("parts/one.py", root=root)
    finally:
        mp.undo()
    return [c for c in got.checks if c.name.startswith("holds")]


def test_holds_refuses_a_load_it_cant_place_in_the_users_terms(refused):
    """I2: the load by its `Load` and the case, the motion by the parts that move (the carriages along x on their
    rails), the members it bends by name, the fixes; never a frame node nor a spring's kind ("guide"), never a name
    twice; coded `ill-conditioned` at the holds' line."""
    driven, still = refused
    for c, line in ((driven, 8), (still, 9)):
        assert not c.passed and c.code == "ill-conditioned", c.message
        assert c.source and c.source.endswith(f"one.py:{line}"), c.source
        m = c.message
        assert "can't tell whether" in m and "under the short loads" in m, m
        assert "the Load on one_stage.plate.flange_seat drives a free motion" in m, m
        assert "carriages[0], carriages[1], carriages[2], carriages[3] slide along x on their rails" in m, m
        assert "frame node" not in m and "guide slides" not in m and "its x" not in m, m
        assert "rails[" in m, m  # what the load bends
        assert "hold it along its rails" in m and "stiffer section" in m, m
    assert f"over aicad's {fr.DRIVEN:g} for a drive" in driven.message and "square the load to it" in driven.message
    assert "over aicad's cap of " in still.message and "square the load" not in still.message
