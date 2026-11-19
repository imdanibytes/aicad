"""Property-based fuzz of the sealing pipe threads and the hose thread (`ci` runs a few examples,
`--hypothesis-profile=fuzz` many):

- every taper's cone runs 1:16 on diameter, its gauge plane `gauge_length` from its small end, its useful thread past
  its gauge plane; its E0 the pitch diameter there;
- the gauge-plane diameters rise with the size (ISO 7-1 and NPT), the pitches never shorten with it, NPT's pitches
  are 27, 18, 14 and 11.5 tpi, and NPT's E0 and L2 follow ASME B1.20.1's formulas;
- a socket's tap drill lies under its pitch diameter, a taper's under its minor diameter at the gauge plane;
- a designation round-trips through its constructor and its drawing callout;
- `mate_fault` passes exactly R into an Rc or Rp of its size and hand, and a thread into its own."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import thread
from aicad.drawing.kernel.drawing_auto import thread_designation
from aicad.thread import ISO7, NH, NPT, mate_fault

INCH = 25.4
ISO_SIZES = list(ISO7)
NPT_SIZES = list(NPT)
HANDS = st.sampled_from(["right", "left"])


def _size(text: str) -> float:
    whole, _, frac = text.rpartition(" ") if " " in text else ("", "", text)
    num, _, den = frac.partition("/")
    return (float(whole) if whole else 0.0) + (float(num) / float(den) if den else float(num))


def _tapers():
    return st.one_of(st.sampled_from(ISO_SIZES).map(lambda s: thread.pipe(f"R{s}")),
                     st.sampled_from(ISO_SIZES).map(lambda s: thread.pipe(f"Rc{s}")),
                     st.sampled_from(NPT_SIZES).map(thread.npt))


@given(_tapers(), st.floats(0, 40))
def test_every_cone_tapers_1_in_16(t, s):
    assert t.taper == 1 / 16
    assert t.major_at(s) - t.major_at(0) == pytest.approx(s / 16)
    assert t.major_at(t.gauge_length.value) == pytest.approx(t.major_d.value)
    assert t.e0.value == pytest.approx(t.pitch_d.value - t.gauge_length.value / 16)
    assert t.useful_length > t.gauge_length
    assert t.minor_d < t.pitch_d < t.major_d


@given(st.sampled_from(["iso7", "npt"]), st.data())
def test_gauge_diameters_rise_with_size(family, data):
    sizes = ISO_SIZES if family == "iso7" else NPT_SIZES
    a, b = sorted(data.draw(st.lists(st.sampled_from(sizes), min_size=2, max_size=2, unique=True)), key=_size)
    make = (lambda s: thread.pipe(f"R{s}")) if family == "iso7" else thread.npt
    ta, tb = make(a), make(b)
    assert ta.major_d < tb.major_d and ta.pitch_d < tb.pitch_d
    assert ta.pitch <= tb.pitch and ta.gauge_length <= tb.gauge_length


@given(st.sampled_from(NPT_SIZES))
def test_npt_pitches_and_formulas(size):
    tpi, od, e0, _, l2, _, _ = NPT[size]
    assert tpi in (27, 18, 14, 11.5)
    p = 1 / tpi
    assert e0 == pytest.approx(od - (0.05 * od + 1.1) * p, abs=1e-4)  # ASME B1.20.1's E0
    assert l2 == pytest.approx((0.8 * od + 6.8) * p, abs=1e-4)  # and L2
    t = thread.npt(size)
    assert t.depth.value == pytest.approx(0.8 * INCH * p) and t.label == f"{size}-{tpi:g} NPT"


@given(st.one_of(st.sampled_from(ISO_SIZES).map(lambda s: thread.pipe(f"Rc{s}")),
                 st.sampled_from(ISO_SIZES).map(lambda s: thread.pipe(f"Rp{s}")),
                 st.sampled_from(NPT_SIZES).map(thread.npt), st.sampled_from(list(NH)).map(thread.nh)))
def test_a_tap_drill_leaves_thread(t):
    assert t.tap_drill < t.pitch_d
    if t.tapered:
        assert t.tap_drill < t.minor_d  # tapped without a reamer: under the root at the gauge plane


@given(st.one_of(_tapers(), st.sampled_from(ISO_SIZES).map(lambda s: thread.pipe(f"Rp{s}")),
                 st.sampled_from(list(NH)).map(thread.nh)), HANDS)
def test_a_designation_round_trips(t, hand):
    again = thread.pipe(t.designation, hand=hand)
    assert again.designation == t.designation and again.hand == hand
    text = thread_designation(again, "2A" if t.family == "nh" else None)
    assert text.startswith(t.designation) and text.endswith("LH") == (hand == "left")


@given(st.sampled_from(ISO_SIZES), st.sampled_from(ISO_SIZES), st.sampled_from(["Rc", "Rp", "G", "R"]), HANDS, HANDS)
def test_an_r_mates_only_its_own_socket(a, b, kind, ha, hb):
    screw = thread.pipe(f"R{a}", hand=ha)
    nut = thread.pipe(f"{kind}{b}", hand=hb) if kind != "G" or b in thread.spec.PIPE else None
    if nut is None:
        return
    fault = mate_fault(screw, nut)
    assert (fault is None) == (kind in ("Rc", "Rp") and a == b and ha == hb), fault
    assert mate_fault(screw, thread.npt(a) if a in NPT else thread.npt("3/4")) is not None
