"""W3 Task 6 fuzz (spec §10.2): for any catalogue cable row, terminal, socket, port power and currents i1 <= i2 in
0.01 to 40A, a link that fails at i1 fails at i2 (the verdict is monotone in the current: over its rating stays over,
a misfit stays a misfit), and a link's fit never depends on the current (nor does a signal circuit rate anything)."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import A, Power, V
from aicad.kits.wiring.cable_catalogue import CABLES, TERMINALS
from aicad.kits.wiring.device_sockets import SOCKETS
from aicad.kits.wiring.links import CableEnd, links_of, verdict

specs = st.sampled_from(sorted(CABLES))
terminals = st.one_of(st.none(), st.sampled_from(sorted(TERMINALS)))
sockets = st.one_of(st.none(), st.sampled_from(sorted(SOCKETS)))
powers = st.sampled_from([None, Power.out(48 * V, 7.3 * A), Power.into(24 * V, amps=2 * A),
                          Power.out(None, 5.6 * A, set_by="motor")])
amps = st.floats(0.01, 40, allow_nan=False)


@st.composite
def ends(draw):
    out = []
    for i in range(2):
        term = draw(terminals)
        out.append(CableEnd(f"p{i}", None if term is None else TERMINALS[term], "", None if (s := draw(sockets)) is None
                       else SOCKETS[s], draw(powers), draw(st.integers(0, 16)),
                       tuple((f"m{k}", CABLES[n]) for k, n in enumerate(draw(st.lists(specs, max_size=2)))),
                       draw(st.booleans()) if i == 0 else False))
    return out


def _state(found) -> tuple:
    fails, _ = verdict(found)
    return {(lk.kind, lk.name) for lk in found if lk.failed}, {(lk.kind, lk.name) for lk in found if lk.over}, fails


@given(specs, ends(), amps, amps, st.floats(0, 70), st.sampled_from([1.0, 0.8]), st.booleans())
def test_a_link_that_fails_at_i1_fails_at_i2(name, end_list, a, b, ambient, grouped, signal):
    i1, i2 = sorted((a, b))
    kw = {"ambient": ambient, "grouped": grouped, "signal": signal}
    lo = links_of(CABLES[name], end_list, amps=i1, **kw)
    hi = links_of(CABLES[name], end_list, amps=i2, **kw)
    misfit_lo, over_lo, fits_lo = _state(lo)
    misfit_hi, over_hi, fits_hi = _state(hi)
    assert over_lo <= over_hi  # over its rating at i1: over at i2
    # a fit never depends on the current (its fix may: the terminal named is one rated for the current too)
    assert misfit_lo == misfit_hi and len(fits_lo) == len(fits_hi)
    assert [lk.rating for lk in lo] == [lk.rating for lk in hi]  # nor does a rating
    if signal:
        assert not over_hi and all(lk.rating is None for lk in hi)  # a signal is fit-checked, not rated


@given(specs, ends(), amps, st.floats(0, 70), st.sampled_from([1.0, 0.8]), st.booleans())
def test_the_fits_are_read_with_no_current_known(name, end_list, a, ambient, grouped, signal):
    """Fix batch 7 (I1, M5): with no current known (amps=None) every fit is still read, the same misfits as at any
    current, and nothing is over a rating."""
    kw = {"ambient": ambient, "grouped": grouped, "signal": signal}
    unknown = links_of(CABLES[name], end_list, amps=None, **kw)
    known = links_of(CABLES[name], end_list, amps=a, **kw)
    misfit_none, over_none, fits_none = _state(unknown)
    misfit_a, _, fits_a = _state(known)
    assert misfit_none == misfit_a and len(fits_none) == len(fits_a)
    assert not over_none and all(lk.amps is None for lk in unknown)
