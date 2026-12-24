"""Hardware, fits and buying spec §6: pure properties (run under the `ci` and `fuzz` Hypothesis profiles,
`--hypothesis-profile=fuzz` for the long run).

- A cut-to-length order fits one piece exactly when the length and its plus tolerance are within the longest piece,
  and its line always states the length and the tolerance.
- A clip's screw by rule C over a typical base engages at least its least and stays within its cap, and the range of
  bases it says the length suits holds at both ends.
- A housing's chosen crimp contact takes the core; none is chosen only where no contact of it does."""
import re

from hypothesis import given
from hypothesis import strategies as st

from aicad.cards._core import sourced
from aicad.core.units import mm
from aicad.kits.wiring.cable_catalogue import TERMINALS
from aicad.kits.wiring.clip_catalogue import HT_MB_BASE, clip
from aicad.kits.mech.catalogue.stock_data import CutStock

lengths = st.floats(1, 6000, allow_nan=False, allow_infinity=False)
tols = st.floats(0, 5, allow_nan=False, allow_infinity=False)


@given(st.floats(10, 6000, allow_nan=False), tols, tols, lengths)
def test_an_order_fits_one_piece_exactly_when_its_long_side_does(longest, minus, plus, length):
    cut = CutStock("M", longest * mm, minus * mm, plus * mm)
    assert cut.fits(length) == (length + plus <= longest + 1e-9)
    line = cut.order("thing", length)
    assert line.startswith(f"order cut to {round(length, 3) + 0.0:g}mm {cut.tolerance} ")
    assert ("one piece of M thing" in line) == cut.fits(length)
    assert ("±" in cut.tolerance) == (abs(minus - plus) < 1e-9)


@given(st.sampled_from(["HT_MB3A", "HT_MB4A", "HT_MB3APT_A"]), st.floats(0.1, 3.8, allow_nan=False),
       st.floats(1.0, 30.0, allow_nan=False), st.sampled_from(["cnc", "fdm"]))
def test_a_typical_bases_screw_engages_within_its_cap_over_the_bases_it_names(name, t, wall, process):
    from aicad.kits.wiring.clip_rules import bought, mount_plan

    spec = clip(name)
    t = min(t, spec.height.value)
    spec = spec.with_base(sourced(t * mm, HT_MB_BASE))
    plan = mount_plan(spec, "screw", None, process, wall)
    if plan.refused or plan.thread is None:
        return
    for kind, item, _, why in bought(spec, plan):
        if kind != "screw" or "length to suit" in item:
            continue
        n = float(item.split("x")[1])
        assert n - t >= 0, (item, why)
        got = re.search(r"engages ([\d.]+)mm or more(?: within ([\d.]+)mm)? under any base from ([\d.]+) to ([\d.]+)mm",
                        why)
        assert got, why
        least, cap = float(got[1]), (float(got[2]) if got[2] else None)
        lo, hi = float(got[3]), float(got[4])
        assert lo - 1e-9 <= t <= hi + 1e-9 or n - t < least, (t, why)  # the base it was chosen for is in the range
        for b in (lo, hi):
            if lo <= hi:
                assert n - b >= least - 1e-6 and (cap is None or n - b <= cap + 1e-6), (b, why)


@given(st.sampled_from(["JST_XH", "JST_VH", "JST_PH", "MICROFIT_3"]), st.floats(0.01, 3.0, allow_nan=False))
def test_a_chosen_contact_takes_the_core_and_none_only_where_none_does(name, mm2):
    term = TERMINALS[name]
    chosen, choices = term.contact_for(mm2)
    assert choices
    if chosen is None:
        assert not any(c.takes(mm2) for c in choices)
    else:
        assert chosen.takes(mm2) and chosen in choices
        # within the maker's range but for the rounding of its printed sections (GAUGE_ROUNDING)
        assert chosen.wire[0] * 0.98 - 1e-12 <= mm2 <= chosen.wire[1] * 1.02 + 1e-12
