"""Fuzz the gear-cutting process (plan rev 2 item 10): the hob for a module never shrinks as the module grows, a
hob's run-out grows with the tooth depth, the hob and the helix (and so with the module, its depth 2.25 modules),
a shaper's over-travel with the module; any spur or helical gear's teeth are read off its body as its spec's (its
teeth, root and tip) and none of its faces is `turn-off-axis`; and a collar beside a pinion's teeth errs exactly when
it is nearer than its cutter's room. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import re

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Cylinder, Extrude, Part, Sketch, build, deg, mm
from aicad.kits.machining import gear_rules as rules
from aicad.kits import mech
from aicad.profile import Profile

GEAR = Profile(process="gear", material="steel")
MODULES = st.floats(0.3, 30)


@given(MODULES, MODULES)
def test_the_hob_never_shrinks_as_the_module_grows(a, b):
    lo, hi = sorted((a, b))
    assert rules.hob_for(lo) <= rules.hob_for(hi)
    assert rules.hob_for(lo) > 2.25 * lo * 2  # a hob is always far deeper than its teeth


@given(st.floats(0.1, 20), st.floats(0.1, 20), st.floats(40, 300), st.floats(0, 40))
def test_a_hobs_run_out_grows_with_depth_hob_and_helix(h1, h2, d, helix):
    lo, hi = sorted((h1, h2))
    assert rules.hob_runout(lo, d, helix) <= rules.hob_runout(hi, d, helix) + 1e-12  # depths under half the hob
    assert rules.hob_runout(lo, d, helix) <= rules.hob_runout(lo, d + 10, helix)
    assert rules.hob_runout(lo, d, 0) <= rules.hob_runout(lo, d, helix) + 1e-12
    assert abs(rules.hob_runout(lo, d) - (lo * (d - lo)) ** 0.5) < 1e-9


@given(MODULES, MODULES, st.floats(0, 40))
def test_the_room_grows_with_the_module(a, b, helix):
    lo, hi = sorted((a, b))
    room = [rules.hob_runout(2.25 * m, rules.hob_for(m), helix) for m in (lo, hi)]
    assert room[0] <= room[1] + 1e-9
    assert rules.shaper_overtravel(lo) <= rules.shaper_overtravel(hi)


class _Wheel(mech.SpurGear):
    pass


@settings(deadline=None, max_examples=6)
@given(st.integers(12, 45), st.sampled_from((1.0, 1.25, 1.5, 2.0)), st.floats(5, 14), st.sampled_from((0, 12, 20)))
def test_any_gears_teeth_are_read_as_its_spec(teeth, module, width, helix):
    spec = mech.GearSpec(teeth, module * mm, helix_angle=helix * deg, hand="right")
    r = build(_Wheel(spec, width * mm, bore=6 * mm), GEAR)
    [d] = [d for d in r.diagnostics if d.code == "gear-teeth"]
    assert f"m{module:g}, {teeth} teeth" in d.message and "(its spec)" in d.message, d.message
    m = re.search(r"root Ø([\d.]+), tip Ø([\d.]+)", d.message)
    assert abs(float(m[1]) - spec.root_d.value) < 2e-3 * spec.root_d.value, (m[1], spec.root_d)
    assert abs(float(m[2]) - spec.tip_d.value) < 2e-3 * spec.tip_d.value, (m[2], spec.tip_d)
    assert not [d for d in r.diagnostics if d.code in ("turn-off-axis", "gear-runout", "gear-keyway")]


SPEC = mech.GearSpec(17, 2 * mm)  # 4.5mm deep: a Ø63 hob's 16.2mm, a shaper's 3.5mm


@settings(deadline=None, max_examples=6)
@given(st.floats(0.5, 25), st.sampled_from(("hob", "shape")))
def test_a_collar_errs_exactly_when_it_is_inside_the_cutters_room(gap, method):
    def make(self):
        self.teeth = Extrude(mech.gear_sketch(SPEC), 10 * mm)
        self.neck = Cylinder(12 * mm, gap * mm).at(0 * mm, 0 * mm, 10 * mm)
        self.collar = Cylinder(25 * mm, 6 * mm).at(0 * mm, 0 * mm, (10 + gap) * mm)

    part = type("Pinion", (Part,), {"build": make, "spec": SPEC, "gear_method": method})()
    r = build(part, GEAR)
    depth = (SPEC.tip_d.value - SPEC.root_d.value) / 2
    need = rules.hob_runout(depth, rules.hob_for(2)) if method == "hob" else rules.shaper_overtravel(2)
    found = [d for d in r.diagnostics if d.code == "gear-runout"]
    if abs(gap - need) > 0.02:
        assert bool(found) == (gap < need), (gap, need, [d.message for d in found])
    for d in found:
        assert d.level == "error" and "collar" in d.message, d.message


@settings(deadline=None, max_examples=6)
@given(st.integers(36, 48), st.sampled_from((1.0, 1.5, 2.0)), st.floats(5, 10), st.booleans(), st.floats(0.5, 8))
def test_any_rings_internal_teeth_are_read_root_outside_and_shaped(teeth, module, width, spec_less, web):
    """Internal teeth (review): read with the spec or off the body alone, the root is the band's outer radius and the
    tip its inner (as the spec's), they are shaped (a hob cuts external teeth only), and a web inside them errs
    exactly when it is nearer the teeth than the shaper's over-travel (a groove past the root between)."""
    spec = mech.GearSpec(teeth, module * mm, internal=True)
    rim = spec.root_d.value + 10

    def make(self):
        if spec_less:
            self.body = Extrude(Sketch.circle(rim / 2 * mm), width * mm)
            self.teeth = Extrude(mech.ring_sketch(spec).on(self.body.end), cut=True)
        else:
            mech.RingGear.build(self)
        self.rim = Cylinder(rim / 2 * mm, web * mm).at(0 * mm, 0 * mm, -web * mm)
        self.groove = Extrude(Sketch.circle((spec.root_d.value / 2 + 1) * mm).at(0 * mm, 0 * mm, 0 * mm),
                              web * mm, cut=True)
        self.web = Cylinder(rim / 2 * mm, 3 * mm).at(0 * mm, 0 * mm, -(3 + web) * mm)

    if spec_less:
        part = type("Bare", (Part,), {"build": make})()
    else:
        part = type("Ring", (mech.RingGear,), {"build": make})(spec, width * mm, rim_d=rim * mm)
    r = build(part, GEAR)
    [d] = [d for d in r.diagnostics if d.code == "gear-teeth"]
    assert "internal teeth shaped" in d.message, d.message
    m = re.search(r"root Ø([\d.]+), tip Ø([\d.]+)", d.message)
    assert abs(float(m[1]) - spec.root_d.value) < 2e-3 * spec.root_d.value, (m[1], spec.root_d)
    assert abs(float(m[2]) - spec.tip_d.value) < 2e-3 * spec.tip_d.value, (m[2], spec.tip_d)
    found = [d for d in r.diagnostics if d.code == "gear-runout"]
    depth = (spec.root_d.value - spec.tip_d.value) / 2
    need = rules.shaper_overtravel(module if not spec_less else depth / 2.25)  # spec-less: the module read off it
    if abs(web - need) > 0.02:
        assert bool(found) == (web < need), (web, need, [d.message for d in found])
    for d in found:
        assert "narrower than the internal teeth's root" in d.message and "web" in d.message, d.message
