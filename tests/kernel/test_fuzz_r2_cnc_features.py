"""Fuzzing R2's CNC lints from features (`kernel.cnc_lints`, `aicad.kits.machining.cnc_rules`).

- The grading is monotone: a deeper hole is never graded milder, and a shop of "self" never milder than "send-out".
- A through hole's reading is its bar's height over its diameter, graded by Hubs' columns (4, 10 and 40 x) written out.
- A blind tap fires `cnc-tap-depth` exactly when its drill runs less than 0.5·D past its thread."""
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import M3, M4, M5, M6, Box, Holes, Part, build, hole, mm
from aicad.kits.machining import cnc_rules as rules
from aicad.profile import Profile

CNC = Profile(process="cnc", material="aluminium_6061")
RANK = {None: 0, "info": 1, "warning": 2, "error": 3}


@given(st.floats(0.0, 100.0), st.floats(0.0, 100.0))
def test_grading_is_monotone_and_self_is_never_milder(a, b):
    lo, hi = sorted((a, b))
    for shop in rules.SHOPS:
        assert RANK[rules.hole_depth_level(lo, shop)] <= RANK[rules.hole_depth_level(hi, shop)]
    assert RANK[rules.hole_depth_level(hi, "self")] >= RANK[rules.hole_depth_level(hi, "send-out")]
    for rec in (False, True):
        for feas in (False, True):
            assert RANK[rules.graded(rec, feas, "self")] >= RANK[rules.graded(rec, feas, "send-out")]


class Bar(Part):
    process = "cnc"
    material = "aluminium_6061"
    h = 20
    d = 5.0

    def build(self):
        self.body = Box(30 * mm, 30 * mm, self.h * mm)
        self.hole = Holes(self.d * mm).through(self.body.top)


@settings(deadline=None)
@given(st.integers(5, 150), st.sampled_from([3.0, 4.0, 5.0, 6.5, 8.0]))
def test_a_through_holes_reading_is_its_height_over_its_diameter(h, d):
    result = build(type("B", (Bar,), {"h": h, "d": d})(), CNC)
    found = [x for x in result.diagnostics if x.code == "cnc-hole-depth"]
    r = h / d  # Hubs' columns, written out (T10 m6: not the implementation's own hole_depth_level)
    level = None if r <= 4 + 1e-9 else "info" if r <= 10 + 1e-9 else "warning" if r <= 40 + 1e-9 else "error"
    assert [x.level for x in found] == ([level] if level else []), [x.message for x in found]
    if found:
        assert found[0].measured == f"{h / d:.1f} x D"


class Tap(Part):
    process = "cnc"
    material = "aluminium_6061"
    screw = M3
    thread = 6.0
    extra = 0.0

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 40 * mm)
        self.taps = Holes(hole.tapped(self.screw, thread_length=self.thread * mm),
                          (self.thread + self.extra) * mm).through(self.body.top)


@settings(deadline=None)
@given(st.sampled_from([M3, M4, M5, M6]), st.integers(4, 15), st.integers(0, 16))
def test_a_blind_tap_fires_exactly_when_its_relief_is_under_half_its_diameter(screw, thread, quarters):
    extra = quarters * 0.25
    result = build(type("T", (Tap,), {"screw": screw, "thread": float(thread), "extra": extra})(), CNC)
    fires = bool([x for x in result.diagnostics if x.code == "cnc-tap-depth"])
    assert fires == (extra < 0.5 * screw.d.value - 1e-6), (screw.name, thread, extra)
