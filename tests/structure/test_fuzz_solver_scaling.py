"""R2 fix H1's properties: the solver's one Jacobi scaling reads a load off a zero row's degenerate free motions as
solved, never blown up (the final review's I4: with the 1e-300 floor, 1472 of 2000 such verdicts flipped and
|Kx - F|/|F| reached 2.3e123), and a check filter keeps a check when its name or its function starts with a prefix
(the after-probe's stuck point #12)."""
import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from aicad.checks import CheckFilter
from aicad.strength import frame


@given(st.integers(6, 18), st.integers(1, 4), st.data(), st.integers(0, 2 ** 32 - 1))
def test_a_load_off_a_zero_rows_free_motions_is_solved(n, free, data, seed):
    zero = data.draw(st.integers(0, n - 1))
    rng = np.random.default_rng(seed)
    a = rng.normal(size=(n, n - free)) * np.exp(rng.uniform(-4, 4, size=(n, 1)))
    a[zero] = 0.0
    k = a @ a.T
    f = k @ rng.normal(size=n)
    size = float(np.linalg.norm(f))
    x, motion = frame._relative(k, f, size)
    assert motion is None  # the load does no work on any free motion
    assert float(np.linalg.norm(k @ x - f)) <= 1e-7 * size
    assert frame.jacobi_scale(k)[zero] == np.sqrt(max(float(np.abs(np.diag(k)).max()), 1.0))


prefix = st.text("abc_", min_size=1, max_size=4)


@given(st.text("abc_ ", min_size=1, max_size=8), st.one_of(st.none(), st.text("abc_", min_size=1, max_size=8)),
       st.lists(prefix, max_size=3), st.lists(prefix, max_size=3))
def test_a_filter_keeps_a_check_by_its_name_or_its_function(name, function, only, skip):
    f = CheckFilter(tuple(only), tuple(skip))
    said = [name] + ([function] if function else [])
    expected = (not only or any(s.startswith(p) for s in said for p in only)) and \
        not any(s.startswith(p) for s in said for p in skip)
    assert f.wants(name, function) == expected
    assert f.wants(name) == ((not only or any(name.startswith(p) for p in only))
                             and not any(name.startswith(p) for p in skip))  # by its name alone, as before
    unknown = f.unknown([name], [function])
    assert all(not any(s.startswith(u.split(" ", 1)[1]) for s in said) for u in unknown)
