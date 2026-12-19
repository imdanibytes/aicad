"""Fuzzing W9's catalogue batch with the `ci` and `fuzz` profiles (`--hypothesis-profile=fuzz`):

- a thread's clearance hole is ISO 273's row of its size at every pitch: the bore by the major diameter alone (#37);
- a hand socket fits the hex it is asked for: never under it, the next size up, its drive the smallest that takes it;
- a hex-head bolt's tool is a socket of its own across-flats (#49);
- a made GT2 pulley's pitch diameter is its teeth's 2mm pitch round, its outside 0.508 under (#31);
- a stud's nut-end thread never runs past its length's band, and its metal end is 2d (#64.2);
- a pump's flow falls as its pressure rises, from its curve's first to zero at its most (#31);
- a plain bearing's side flow rises with its feed pressure and its clearance (#59.4)."""
import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import fastener, hole, mm, thread
from aicad.access import SocketTool, tool_for
from aicad.catalog import CatalogError
from aicad.fastener import thread_sizes
from aicad.fastener.stud import STUDS, stud_of
from aicad.kits.devices import PUMPS
from aicad.kits.mech import side_flow
from aicad.kits.mech.catalogue import drive_data as dd
from aicad.parts import HAND_SOCKETS, hand_socket, socket_for
from aicad.fastener import metric

SIZES = [s for s in metric.ISO_273.sizes if metric.ISO_261.has(s) and float(s[1:]) >= 3]


@given(st.sampled_from(SIZES), st.sampled_from(["close", "normal", "loose"]))
def test_fuzz_the_bore_is_the_sizes_row_at_every_pitch(size, fit):
    coarse, fines = thread_sizes.pitches(size)
    row = thread_sizes.clearances(size)
    for p in (coarse, *fines):
        name = size if p == coarse else f"{size}x{p:g}"
        try:
            spec = hole.clearance(thread.metric(name), fit)
        except CatalogError:  # no screw table lists the size
            continue
        want = row[fit].value if hasattr(row[fit], "value") else row[fit]
        assert spec.segments[0].d.value == pytest.approx(want)


@given(st.floats(5.0, 32.0))
def test_fuzz_a_hand_socket_is_the_next_size_up(s):
    sock = hand_socket(s)
    assert sock.s.value >= s - 1e-9
    smaller = [v.s.value for v in HAND_SOCKETS.values() if v.drive == sock.drive and s - 1e-9 <= v.s.value < sock.s.value]
    assert not smaller


@given(st.sampled_from(["M5", "M6", "M8", "M10", "M12", "M16", "M20"]))
def test_fuzz_a_hex_head_takes_its_own_socket(size):
    bolt = fastener.screw(f"ISO 4017 {size}")
    assert isinstance(tool_for(bolt), SocketTool)
    assert socket_for(bolt).s.value >= bolt.form.af - 1e-9


@given(st.integers(60, 200), st.sampled_from([5.0, 6.0, 8.0, 10.0]))
def test_fuzz_a_made_pulley_by_its_teeth(teeth, bore):
    p = dd.gt2_pulley(teeth, bore=bore * mm)
    assert p.pd.value == pytest.approx(teeth * 2 / math.pi, abs=1e-6)
    assert p.od.value == pytest.approx(p.pd.value - 0.508, abs=1e-6)


@given(st.data())
def test_fuzz_a_studs_thread_fits_its_length(data):
    table = STUDS["DIN 835"]
    size = data.draw(st.sampled_from(table.sizes))
    spec = stud_of(table, size)
    length = data.draw(st.sampled_from(spec.lengths))
    assert spec.metal_end.value == pytest.approx(2 * spec.d.value)
    assert spec.b(length) <= length + 1e-9


@given(st.sampled_from(sorted(PUMPS)), st.floats(0, 20), st.floats(0, 20))
def test_fuzz_a_pumps_flow_falls_with_pressure(name, a, b):
    p = PUMPS[name]
    lo, hi = sorted((a, b))
    assert p.flow_at(lo) >= p.flow_at(hi) >= 0
    assert p.flow_at(p.bar_max) == 0


@given(st.floats(5, 50), st.floats(0.02, 0.1), st.floats(3, 30), st.floats(0.5, 6), st.floats(0.005, 0.05),
       st.floats(0, 0.9), st.floats(1.01, 3))
def test_fuzz_side_flow_rises_with_feed_and_clearance(r, c, land, feed, mu, e, k):
    q = side_flow(r, c, land, feed, mu, e)
    assert q > 0
    assert side_flow(r, c, land, feed * k, mu, e) > q
    assert side_flow(r, c * k, land, feed, mu, e) > q
