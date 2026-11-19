"""Fuzz the turning process (the vise's gaps): a random stepped shaft turned about a random axis reads its own
diameter and length (`turn-stock`), the smallest bar at least `DIAMETER_ALLOWANCE` over it, and nothing off its
axis; a cross hole anywhere along it is always off the axis (`turn-off-axis`); and a machined pair's class leaves a
clearance that grows with the pitch, the trapezoidal one's over the metric. `ci` profile in the suite;
`--hypothesis-profile=fuzz` for more."""
import re

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Cylinder, Datum, Holes, Part, build, mm, thread
from aicad.processes.turn import turn_rules as rules
from aicad.thread.kernel.thread_checks import class_clearance
from aicad.profile import Profile

TURN = Profile(process="turn", material="steel")
AXES = {(1, 0, 0): "+x", (-1, 0, 0): "-x", (0, 1, 0): "+y", (0, -1, 0): "-y", (0, 0, 1): "+z", (0, 0, -1): "-z"}


def shaft(r1, l1, r2, l2, axis, cross=None):
    class Shaft(Part):
        turn_axis = axis

        def build(self):
            self.base = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal=AXES[axis])
            self.head = Cylinder(r1 * mm, l1 * mm).on(self.base)
            self.neck = Cylinder(r2 * mm, l2 * mm).on(self.head.top)
            if cross is not None:  # a cross hole through the head, square to the axis, from its side
                side = (0, 0, 1) if axis[2] == 0 else (1, 0, 0)
                at = tuple((c * cross * l1 + s * r1) * mm for c, s in zip(axis, side))
                self.cross_at = Datum.frame(at=at, normal=AXES[side])  # facing out: drilled in
                self.cross = Holes(min(r1, l1 * 0.4) * mm, depth=2 * r1 * mm).through(self.cross_at)

    return Shaft()


def codes(result, code):
    return [d for d in result.diagnostics if d.code == code]


@settings(deadline=None)
@given(st.floats(4, 40), st.floats(5, 60), st.floats(0.3, 0.9), st.floats(5, 80), st.sampled_from(sorted(AXES)))
def test_a_shaft_reads_its_bar_on_any_axis(r1, l1, k, l2, axis):
    r = build(shaft(r1, l1, r1 * k, l2, axis), TURN)
    [d] = codes(r, "turn-stock")
    m = re.search(r"Ø([\d.]+) x ([\d.]+)mm turned about (\S+),", d.message)
    assert m, d.message
    assert abs(float(m[1]) - 2 * r1) < 1e-3 * 2 * r1 + 1e-9 and abs(float(m[2]) - (l1 + l2)) < 1e-3 * (l1 + l2)
    assert m[3] == AXES[axis]
    bar = rules.bar_for(float(m[1]))
    assert d.expected == (f"Ø{bar:g}mm bar" if bar is not None else "a bar"), d.message
    assert bar is None or bar >= 2 * r1 + rules.DIAMETER_ALLOWANCE - 2e-3
    assert codes(r, "turn-off-axis") == []


@settings(deadline=None, max_examples=15)
@given(st.floats(6, 30), st.floats(10, 40), st.floats(0.3, 0.7), st.sampled_from(sorted(AXES)))
def test_a_cross_hole_is_always_off_the_axis(r1, l1, at, axis):
    r = build(shaft(r1, l1, r1 / 2, 10, axis, cross=at), TURN)
    assert [d for d in codes(r, "turn-off-axis") if "cross" in d.message], [d.message for d in r.diagnostics]


@given(st.sampled_from(sorted(rules.BAR_SIZES)), st.floats(0, 1))
def test_the_bar_is_the_smallest_listed_over_the_allowance(size, f):
    d = size - rules.DIAMETER_ALLOWANCE - f * 0.99  # a part this bar just clears
    bar = rules.bar_for(d)
    assert bar is not None and bar >= d + rules.DIAMETER_ALLOWANCE - 1e-3
    assert not [b for b in rules.BAR_SIZES if d + rules.DIAMETER_ALLOWANCE - 1e-3 <= b < bar]


@given(st.sampled_from(["M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16", "M20"]),
       st.sampled_from(["Tr10x2", "Tr12x3", "Tr16x4", "Tr20x4", "Tr24x5"]))
def test_a_class_leaves_a_clearance_growing_with_the_pitch(m, tr):
    _, _, cm = class_clearance(thread.metric(m))
    _, _, ct = class_clearance(thread.trapezoidal(tr))
    assert 0 < cm < ct  # e's deviation is 35µm over g's at one pitch, and Tr's pitches are coarser
    assert abs(cm - (15 + 11 * thread.metric(m).pitch.value) / 1000) < 1e-12
