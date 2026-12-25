"""R2 fix H1 (the final review's I4, m4, m7, m13): the solver's one Jacobi scaling, an MGN ZF block's preload, the
reference classes' attribution, and the open wall's discriminant clamped.

I4: one Jacobi scaling for the solver's three eigen and hold steps (`_relative_eigen`, `_free_motions`, `_hold`), a
dof nothing holds (a zero diagonal) scaled at the largest diagonal (at least 1), never floored at 1e-300. With the
floor, an exact zero row degenerate with other free motions mixed into them (LAPACK returns any basis of the zero
eigenspace), its 1/1e-150 blew the free motions and the solution up: |Kx - F|/|F| reached 2.3e123."""
import numpy as np

from aicad.strength import frame


def _degenerate(seed: int, n: int = 12, free: int = 3, zero: int = 4):
    """A PSD matrix with `free` free motions, one of them the exact zero row and column `zero`, and a load in its range
    (no work on any free motion)."""
    rng = np.random.default_rng(seed)
    a = rng.normal(size=(n, n - free)) * np.exp(rng.uniform(-3, 3, size=(n, 1)))
    a[zero] = 0.0
    k = a @ a.T
    f = k @ rng.normal(size=n)
    return k, f


def test_the_three_scalings_are_one_and_a_zero_diagonal_is_the_largest():
    k, _ = _degenerate(0)
    d = frame.jacobi_scale(k)
    assert d[4] == np.sqrt(max(np.abs(np.diag(k)).max(), 1.0))  # as `_hold` and D2's `_free_motions` took it
    assert np.allclose(np.delete(d, 4), np.sqrt(np.abs(np.delete(np.diag(k), 4))))
    assert np.array_equal(frame._relative_eigen(k)[0], d)
    zeros = np.zeros((12, 12))
    assert np.array_equal(frame.jacobi_scale(zeros), np.ones(12))  # nothing held anywhere: unit scaling


def test_a_load_off_a_degenerate_zero_rows_free_motions_is_solved_not_blown_up():
    worst = 0.0
    for seed in range(40):
        k, f = _degenerate(seed)
        x, motion = frame._relative(k, f, float(np.linalg.norm(f)))
        assert motion is None, seed  # the load does no work on any free motion
        worst = max(worst, float(np.linalg.norm(k @ x - f) / np.linalg.norm(f)))
    assert worst < 1e-8, worst


def test_the_open_walls_discriminant_never_goes_under_zero():
    """m13: a piece whose line runs through another's middle (c = g² exactly, rounding a hair under): the sqrt took
    a negative and warned `invalid value encountered in sqrt` (seen from test_fuzz_members), its NaN masked."""
    from aicad.strength.sections import walls

    quad = np.array([[1.7, 2.9], [8.989041646776242, 3.299839807374754], [23.16728513295397, 11.388561068900506],
                     [23.96696474770348, -3.1895222246519803]])  # (0,0), (1,0), (3,1), (3,-1) turned 0.0548, x7.3
    with np.errstate(invalid="raise"):
        ds, t = walls(quad, np.roll(quad, -1, axis=0))
    assert np.all(np.isfinite(t)) and np.all(t > 0)


def test_an_mgn_zf_block_is_a_clearance_class_with_no_preload():
    """m4: Hiwin's MGN ZF is a clearance class (4-10µm, no preload): it never warns `preload-exceeded`, and a block
    of your own at ZF is not read at the light preload's 0.02·C, assumed (it was: a warning with no preload)."""
    from dataclasses import replace

    from aicad.kits.mech.catalogue.data import MGN12H
    from aicad.strength import springs as sp

    for spec in (MGN12H, replace(MGN12H, name="MY12", rail="MY12")):  # Hiwin's series, and a block of your own
        p0, words = sp.preload_p0(spec, "ZF")
        assert p0 == 0.0 and "clearance" in words and "Hiwin" in words, words
        assert not sp.preload_exceeded(spec, "ZF", 1e6)
    p0, words = sp.preload_p0(replace(MGN12H, name="MY12", rail="MY12"), "Z1")  # any other class: still assumed
    assert p0 == 0.02 * MGN12H.c.value and "assumed" in words


def test_the_reference_classes_attribute_the_hobby_range_to_the_research_survey():
    """m7: "hobby routers measured 0.03 to 2.5" is the research's own survey, not Majda et al.'s (who give the 2 and
    30 N/µm classes)."""
    from aicad.kits.cnc.tip_data import CLASSES

    majda, hobby = CLASSES.split("; ")
    assert "Majda et al." in majda and "2 N/µm" in majda and "30" in majda
    assert "0.03 to 2.5" in hobby and "Majda" not in hobby and "survey" in hobby, CLASSES
