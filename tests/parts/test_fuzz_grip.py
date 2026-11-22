"""Fuzzing the grip rules (hardware spec §2) with the `ci` and `fuzz` profiles (`--hypothesis-profile=fuzz`).

- A fastener passes exactly at the stock length that fits: the shortest that meets every minimum (a blind rivet's,
  one whose range holds the grip); every shorter one fails a minimum, every longer one is "long".
- A failing verdict names the stock length that fits, or says none does.
- A hex bolt's thread-past-the-nut rule is monotone in its length; a rivet's allowance too.
- `Pivot` lays its stack out in order, nothing overlapping, its items off the layers; and the grip read from the build
  is the one it laid out (a few builds)."""
import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import M8, Assembly, Box, Holes, Part, build, grips_ok, hole, mm
from aicad import fastener
from aicad.parts import BLIND_RIVETS, CHICAGO_SCREWS, RIVETS, SHOULDER_BOLTS, Pivot
from aicad.parts import grip_rules as gr
from aicad.profile import Profile

HEX_BOLTS = {f"{std} {size}": fastener.screw(f"{std} {size}") for std in ("ISO 4014", "ISO 4017")
             for size in ("M3", "M4", "M5", "M6", "M8", "M10", "M16")}
HEX = sorted(HEX_BOLTS)
SHOULDER = sorted(SHOULDER_BOLTS)


@st.composite
def hex_case(draw):
    spec = HEX_BOLTS[draw(st.sampled_from(HEX))]
    turning = draw(st.floats(1, 150))
    under = draw(st.floats(0, 8))  # washers under the nut
    nut = turning + under
    pivot = draw(st.booleans())
    return spec, gr.GripStack(nut=nut, nut_h=draw(st.floats(2, 12)), last=nut, turning=turning), pivot


@given(hex_case())
def test_a_hex_bolt_passes_exactly_at_the_length_that_fits(case):
    spec, stack, pivot = case
    fit = gr.fits(spec, stack, pivot)
    for length in spec.lengths:
        v = gr.judge(spec, length, stack, pivot)
        assert v.ok == (fit is not None and abs(length - fit) < 1e-9), v.message
        if not v.ok:
            assert (f"{gr.designation(spec, fit)} fits" in v.message) if fit is not None else "no stock length" in v.message
        if fit is not None and length < fit:
            assert not gr.meets(spec, length, stack, pivot)


@given(hex_case(), st.floats(0, 50))
def test_the_thread_past_the_nut_is_monotone_in_length(case, more):
    spec, stack, _ = case
    past = [ok for ok, text in gr.reasons(spec, 60, stack) if "past the nut" in text]
    longer = [ok for ok, text in gr.reasons(spec, 60 + more, stack) if "past the nut" in text]
    assert not past[0] or longer[0]


@given(st.sampled_from(SHOULDER), st.floats(1, 90), st.floats(0.05, 1.0))
def test_a_shoulder_fits_at_the_shortest_length_over_its_stack_and_play(name, stack_len, play):
    spec = SHOULDER_BOLTS[name]
    stack = gr.GripStack(nut=None, last=stack_len, play=play)
    fit = gr.fits(spec, stack, pivot=True)
    over = [l for l in spec.lengths if l - stack_len >= play - 1e-6]
    assume(over)
    assert fit == min(over)


@given(st.sampled_from(sorted(RIVETS)), st.floats(0.5, 30))
def test_a_rivet_fits_at_the_shortest_length_past_its_grip_by_its_allowance(name, grip):
    spec = RIVETS[name]
    fit = gr.fits(spec, gr.GripStack(last=grip))
    need = grip + spec.allowance[0] * spec.d.value
    longer = [l for l in spec.lengths if l >= need - 1e-6]
    assert fit == (min(longer) if longer else None)


@given(st.sampled_from(sorted(BLIND_RIVETS)), st.floats(0.5, 26))
def test_a_blind_rivet_passes_exactly_within_its_lengths_range(name, grip):
    spec = BLIND_RIVETS[name]
    for length, a, b in spec.grips:
        assert gr.judge(spec, length, gr.GripStack(last=grip)).ok == (a - 1e-6 <= grip <= b + 1e-6)


def _extent(item) -> float:
    """A Pivot item's length along its axis: a sleeve's cut, a washer's thickness, a nut's height."""
    return item.length if item.kind == "sleeve" else item.spec.h.value if item.kind == "washer" else \
        item.spec.height.value


@given(st.lists(st.tuples(st.floats(1, 30), st.floats(0, 25)), min_size=1, max_size=4), st.data())
def test_a_pivot_lays_its_stack_out_in_order(layers, data):
    spans, z = [], 0.0
    for t, gap in layers:
        spans.append((z, z + t))
        z += t + gap
    gaps = len(spans) - 1
    sleeves = data.draw(st.sets(st.integers(1, gaps), max_size=gaps)) if gaps else set()
    sleeves = {g for g in sleeves if spans[g][0] - spans[g - 1][1] > 5}
    try:
        p = Pivot("ISO 4014 M8", layers=[(a * mm, b * mm) for a, b in spans], sleeves=tuple(sorted(sleeves)),
                  nut_washers=1, length=None)
    except Exception as err:  # a stack no stock length takes is refused, saying so
        assert "no stock length" in str(err)
        return
    items = sorted([(i.z0, i.z0 + _extent(i), i.kind) for i in p.items] + [(a, b, "layer") for a, b in spans])
    for (a0, a1, _), (b0, b1, _) in zip(items, items[1:]):
        assert a1 <= b0 + 1e-9, items
    assert p.head_z < spans[0][0]
    stack = p._stack(max(b for _, b, k in items if k != "nut"))
    assert gr.meets(p.fastener, p.length.value, stack, pivot=True)


class Plate(Part):
    process = "cnc"
    material = "steel"
    t = 5.0

    def build(self):
        self.b = Box(30 * mm, 30 * mm, self.t * mm).at(0 * mm, 0 * mm, 0 * mm)
        self.h = Holes(hole.clearance(M8)).through(self.b.top)


@settings(max_examples=4)
@given(st.floats(5, 12), st.floats(5, 12), st.floats(2, 9))  # an ISO 4014 M8 pivot: 40mm long at least
def test_the_grip_read_from_the_build_is_the_one_the_pivot_laid_out(t1, t2, gap):
    t1, t2, gap = round(t1, 2), round(t2, 2), round(gap, 2)

    class A(Plate):
        t = t1

    class B(Plate):
        t = t2

    class J(Assembly):
        def build(self):
            self.a = A().at(0 * mm, 0 * mm, 0 * mm)
            self.b = B().at(0 * mm, 0 * mm, (t1 + gap) * mm)
            self.p = Pivot("ISO 4014 M8", layers=[(0 * mm, t1 * mm), ((t1 + gap) * mm, (t1 + gap + t2) * mm)])

        def checks(self):
            yield from grips_ok(self)

    r = build(J(), Profile(process="cnc"))
    [g] = r.checks
    assert g.passed, g.message
    pivot = Pivot("ISO 4014 M8", layers=[(0 * mm, t1 * mm), ((t1 + gap) * mm, (t1 + gap + t2) * mm)])
    nut = next(i for i in pivot.items if i.kind == "nut")
    assert g.measured.value == pytest.approx(nut.z0 - pivot.head_z, abs=1e-6)


@given(hex_case())
def test_a_fully_threaded_bolt_never_passes_as_a_pivot(case):
    spec, stack, _ = case
    assume(spec.thread_length is None)
    assert gr.fits(spec, stack, pivot=True) is None
    assert all(not gr.judge(spec, l, stack, pivot=True).ok for l in spec.lengths)


@given(st.sampled_from(sorted(CHICAGO_SCREWS)), st.floats(5, 80))
def test_a_clamping_chicago_screw_that_fits_leaves_its_screw_one_d_of_thread(name, stack_len):
    spec = CHICAGO_SCREWS[name]
    fit = gr.fits(spec, gr.GripStack(last=stack_len))
    if fit is None:
        return
    short = stack_len - fit
    assert spec.clamp.value - 1e-6 <= short <= spec.engage.value - spec.thread.d.value + 1e-6
