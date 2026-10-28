"""Fuzzing the fits' limits (hardware-fits spec §1) over random sizes and every class in the tables:

- a fit's largest clearance and largest interference add to the two bands' widths (the fit's tolerance), and its kind
  is clearance exactly when the bore's lowest is at or over the shaft's highest, interference exactly when the bore's
  highest is at or under the shaft's lowest;
- moving both sides by one offset leaves the fit as it was; H on h of one grade is a clearance fit, 0 at least;
- a bearing's rotating inner ring on any of the makers' seats (k5, k6, m5, m6, n6, and their table's class at any
  size) is never a clearance fit, its outer ring in H7 never an interference;
- ISO 492's bore and outside deviations never grow looser for a smaller ring;
- a keyseat's depth tolerance never tightens with a taller key, and its width text carries the class's limits."""
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.catalog import tolerances as tab
from aicad.drawing.tolerance import limits
from aicad.kits.mech import fits as F
from aicad.kits.mech.rating import PARALLEL_KEYS

sizes = st.floats(min_value=0.01, max_value=500.0, allow_nan=False)
bearing_sizes = st.floats(min_value=3.0, max_value=280.0, allow_nan=False)
shafts = st.sampled_from(sorted(f"{letter}{g}" for letter, grades in tab.GRADES.items() if letter.islower()
                                for g in grades))
holes = st.sampled_from(sorted(f"{letter}{g}" for letter, grades in tab.GRADES.items() if letter.isupper()
                               for g in grades))
devs = st.tuples(st.floats(-1, 1, allow_nan=False), st.floats(0.001, 1, allow_nan=False))


def _band(lower_and_width):
    lower, width = lower_and_width
    return (round(lower + width, 6), round(lower, 6))


@given(devs, devs)
def test_clearance_and_interference_add_to_the_fit_tolerance(h, s):
    hole, shaft = _band(h), _band(s)
    p = F.pair(hole, shaft)
    assert abs(p.max_clearance + p.max_interference - ((hole[0] - hole[1]) + (shaft[0] - shaft[1]))) < 1e-5


@given(devs, devs)
def test_the_kind_follows_the_limits(h, s):
    hole, shaft = _band(h), _band(s)
    kind = F.pair(hole, shaft).kind
    assert (kind == "clearance") == (hole[1] - shaft[0] >= -1e-12)
    if kind != "clearance":
        assert (kind == "interference") == (shaft[1] - hole[0] >= -1e-12)


@given(devs, devs, st.floats(-1, 1, allow_nan=False))
def test_a_common_offset_changes_nothing(h, s, off):
    hole, shaft = _band(h), _band(s)
    a = F.pair(hole, shaft)
    b = F.pair((hole[0] + off, hole[1] + off), (shaft[0] + off, shaft[1] + off))
    assert abs(a.max_clearance - b.max_clearance) < 1e-5 and abs(a.max_interference - b.max_interference) < 1e-5


@given(sizes, st.integers(5, 11))
def test_h_on_h_is_a_clearance_from_zero(d, grade):
    p = F.pair(limits(f"H{grade}", d), limits(f"h{grade}", d))
    assert p.kind == "clearance" and p.max_interference == 0


@given(sizes, shafts, holes)
def test_every_table_pair_reads_a_kind(d, shaft, hole):
    p = F.pair(limits(hole, d), limits(shaft, d))
    assert p.kind in F.KINDS
    assert p.max_clearance >= -p.max_interference - 1e-9
    assert p.text().startswith(("a clearance", "a transition", "an interference"))


@given(bearing_sizes, st.sampled_from(["k5", "k6", "m5", "m6", "n6"]))
def test_the_makers_seats_never_let_a_rotating_inner_ring_clear(d, seat):
    assert F.pair(F.bearing_bore(d), limits(seat, d)).kind in F.ROTATING_INNER


@given(bearing_sizes, st.sampled_from(["light", "normal"]))
def test_the_makers_table_class_holds_at_any_size(d, load):
    cls = F.seat_class(d, load)
    assume(cls is not None)
    assert F.pair(F.bearing_bore(d), limits(cls, d)).kind in F.ROTATING_INNER


@given(st.floats(min_value=3.0, max_value=500.0, allow_nan=False))
def test_an_outer_ring_in_h7_is_never_tight(d):
    assert F.pair(limits("H7", d), F.bearing_od(d)).kind in F.STATIONARY_OUTER


@given(st.floats(min_value=3.0, max_value=500.0), st.floats(min_value=3.0, max_value=500.0))
def test_iso_492_never_looser_for_a_smaller_ring(a, b):
    lo, hi = sorted((a, b))
    assert F.bearing_bore(lo)[1] >= F.bearing_bore(hi)[1]
    assert F.bearing_od(lo)[1] >= F.bearing_od(hi)[1]


@given(st.sampled_from(PARALLEL_KEYS), st.sampled_from(PARALLEL_KEYS), st.sampled_from(["P9", "N9"]))
def test_keyseat_tolerances(k1, k2, cls):
    a, b = sorted((k1, k2), key=lambda k: k.h.value)
    assert F.depth_tolerance(a.h.value) >= F.depth_tolerance(b.h.value)
    d = (k1.over.value + k1.up_to.value) / 2
    seat = F.KeySeat("key", d, 0.0, 30.0, k1, cls, F.depth_tolerance(k1.h.value))
    upper, lower = limits(cls, k1.b.value)
    assert seat.width_text().endswith(f"{cls} ({'+' if upper > 0 else ''}{upper:g}/{lower:g})".replace("+0/", "0/"))
    assert abs(seat.depth - (d - k1.t1.value)) < 1e-9


@given(st.lists(st.one_of(shafts, holes), min_size=1, max_size=6))
def test_a_round_keeps_its_last_shaft_class_and_its_last_hole_class(classes):
    """`Part.fit` replaces a declaration on the same target only by one of the same case (a tube's outside and its
    bore each keep one)."""
    from aicad import Cylinder, Part, build, mm

    class Tube(Part):
        def build(self):
            self.body = Cylinder(10 * mm, 10 * mm)
            for c in classes:
                self.fit(self.body, c)

    r = build(Tube(), checks=False)
    got = [c for _, c, _, _ in r.built.part.declared_fits]
    want = [c for c in (next((c for c in reversed(classes) if c[0].islower()), None),
                        next((c for c in reversed(classes) if c[0].isupper()), None)) if c]
    assert sorted(got) == sorted(want)
