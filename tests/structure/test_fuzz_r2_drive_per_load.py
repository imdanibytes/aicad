"""R2 fix batch A3 (fix-A2-rereview C1; the controller's decision): whether a load drives a free motion is told against
that load's own reach, never the frame's. A driven free motion stays a mechanism whatever else is in the frame: here a
stiff arm on an undriven slide, loaded off square to it, with unloaded slender rods (each carrying a block) hung
anywhere on it or on the ground. At 72ba843f one unloaded 1000 x 2mm rod raised the frame-wide drive limit to 2.3e-3
and the slide read a finite 29µm (`crit()`, 0.115° off square)."""
import numpy as np
from hypothesis import example, given
from hypothesis import strategies as st

from aicad.structure.frame import REF_FORCE, REF_MOMENT, Beam, BeamFrame, Spring, Unsolved, solve
from aicad.structure.frame_linear import Linear
from tests.structure.test_fuzz_r2_linear import _rot
from tests.structure.test_fuzz_r2_springs import KAPPA, E, G, _section

RIGID = (REF_FORCE,) * 3 + (REF_MOMENT,) * 3


def _beam(f, i, j, side, y, tag):
    A, Iy, Iz, J = _section(side, side)
    f.beams.append(Beam(i, j, E, G, A, Iy, Iz, J, KAPPA * A, KAPPA * A, tuple(y), tag=(tag,)))


def armed(R=np.eye(3), rods=(), sin=np.sin(2e-3), across=0.0):
    """A stiff 60x60 arm, 600mm along R's first column from a fixed node, joined at its middle by a spring free along
    that column (a slide nothing drives), the rest `RIGID`, in R's rows; each rod `(at, length, side, turn)` an unloaded
    rod of that length and side, turned by `turn` (three angles, `_rot`) and carrying a 100x100x20 block, hung by
    `RIGID` springs at node `at` (0 the ground, 1 the arm's root, 2 its middle before the slide, 3 after, 4 the tip).
    Loaded 30N at the tip, `sin` of it along the slide, the rest square to it at `across` rad about it.
    `(frame, fixed, tip, load)`."""
    R = np.asarray(R, float)
    x, y, z = R[:, 0], R[:, 1], R[:, 2]
    rows = tuple(map(tuple, R.T))
    f = BeamFrame()
    g = f.node((0, 0, 0))
    a = f.node((0, 0, 0))
    f.springs.append(Spring(g, a, RIGID, rows))
    b = f.node(tuple(300.0 * x))
    _beam(f, a, b, 60.0, y, "arm")
    c = f.node(tuple(300.0 * x))
    f.springs.append(Spring(b, c, (0.0,) + RIGID[1:], rows, tag="slide"))
    tip = f.node(tuple(600.0 * x))
    _beam(f, c, tip, 60.0, y, "carriage arm")
    for at, length, side, turn in rods:
        base = (g, a, b, c, tip)[at]
        T = _rot(*turn)
        p = np.asarray(f.nodes[base], float)
        r0 = f.node(tuple(p))
        f.springs.append(Spring(base, r0, RIGID))
        r1 = f.node(tuple(p + length * T[:, 0]))
        _beam(f, r0, r1, side, T[:, 1], "rod")
        r2 = f.node(tuple(p + length * T[:, 0]))
        f.springs.append(Spring(r1, r2, RIGID))
        r3 = f.node(tuple(p + (length + 20.0) * T[:, 0]))
        _beam(f, r2, r3, 100.0, T[:, 1], "block")
    cos = np.sqrt(1.0 - sin * sin)
    square = np.cos(across) * z + np.sin(across) * y
    load = {tip: np.r_[30.0 * (sin * x + cos * square), 0, 0, 0]}
    return f, {g: range(6)}, tip, load


def crit(with_rod=True):
    """fix-A2-rereview C1's repro: the arm loaded 0.115° off square to its slide (0.06N of the 30N drives it), with
    or without an unloaded 1000 x 2mm rod on the ground."""
    return armed(rods=[(0, 1000.0, 2.0, (0.0, -np.pi / 2, 0.0))] if with_rod else [])


def verdicts(f, fixed, load):
    """`(Linear's, solve's)` for one load: "mechanism", "refused" or its displacements."""
    from aicad.structure.frame import IllConditioned

    out = []
    try:
        got = Linear(f, fixed).solve([load], keep=True)
        out.append("mechanism" if got.modes[0] is not None else got.u[0])
    except IllConditioned:
        out.append("refused")
    try:
        out.append(solve(f, fixed, load).u)
    except Unsolved:
        out.append("mechanism")
    except IllConditioned:
        out.append("refused")
    return out


turns = st.tuples(*(st.floats(0, 6.283) for _ in range(3)))
# rods 2mm and up over a metre clear the gap (the re-review: 1000 x 2 at 2.2e-13, the lowest that does; 1.2mm and under
# are refused `ill-conditioned`, rightly: wires); a rod's length times its slenderness kept at or under that
appendages = st.lists(st.tuples(st.integers(0, 4), st.floats(200.0, 1000.0), st.floats(2.0, 12.0), turns),
                      max_size=3)


@given(turns, appendages, st.floats(-5.0, 0.0), st.floats(0, 6.283))
@example((0.0, 0.0, 0.0), [(0, 1000.0, 2.0, (0.0, -np.pi / 2, 0.0))], float(np.log10(np.sin(2e-3))), 0.0)  # C1
def test_a_driven_slide_is_a_mechanism_whatever_hangs_beside_it(turn, rods, drive, across):
    """The slide driven by 1e-5 to all of the load (its work 7e-6 of the load and up, over `DRIVEN`), the frame
    turned anyhow, up to three unloaded slender rods hung anywhere: a mechanism in both solvers, never a finite
    deflection nor a refusal (the load excites none of the rods' soft modes, so its own reach stays at rounding)."""
    f, fixed, tip, load = armed(_rot(*turn), rods, 10.0 ** drive, across)
    got = verdicts(f, fixed, load)
    assert [v if isinstance(v, str) else "finite" for v in got] == ["mechanism", "mechanism"], got
