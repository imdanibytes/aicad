"""Fuzzing `cutting_force` (R1 spec §4): random materials, catalogue and own end mills, feeds, depths, widths,
coefficients, spindles and speeds. The oracle is the test's own Sandvik/Kienzle arithmetic on the coefficients copied
here: F̄t = kc·ap·ae·fz·z/(π·D), kc = 350·hm^-0.25 for 6061 at hm = 2·fz·ae/(D·φe), φe = arccos(1 - 2·ae/D), or the
unit-power kc of wood and plastics; the slot's means π/8·F̄t along the feed, π/4·F̄t across, 0.3·F̄t axial; the
spindle's cap P·min(1, n/n_max)/vc.

Properties: F̄t equals the closed form; it scales linearly in ap and in the flutes, as fz^(1-mc) and as
ae·hm^-mc (Kienzle) or linearly (unit power) in fz and ae, as 1/D at a fixed width; it rises with fz, ap and ae; its
components keep their ratios; a coefficient of your own scales it linearly; the power cap is constant below the
spindle's top speed (constant torque) and says the spindle stalls exactly when F̄t is over it; random invalid
arguments only ever raise an AicadError, and an accepted cut is a finite force over 0."""
import math
from dataclasses import replace

import pytest
from hypothesis import assume, given, note, settings
from hypothesis import strategies as st

from aicad import N, mm, rpm
from aicad.core.units import Quantity
from aicad.errors import AicadError
from aicad.parts import cutting_force
from aicad.parts import tool_data as td

UNIT_POWER = {"hardwood": 273.0, "plywood": 273.0, "oak": 273.0, "pmma": 273.0, "polycarbonate": 273.0,
              "softwood": 91.0, "pine": 91.0, "mdf": 91.0, "hdpe": 150.0}
KC11, MC = 350.0, 0.25  # aluminium_6061, Kienzle
MATERIALS = sorted(UNIT_POWER) + ["aluminium_6061"]
SPINDLES = {  # power at the cutter (W), rpm range
    "DC52_500W": (190, 3000, 12000), "VFD65_1500W": (1500, 8000, 24000), "VFD80_2200W": (2200, 7500, 24000),
    "MAKITA_RT0701C": (450, 10000, 30000), "DEWALT_DWP611": (450, 16000, 27000), "KRESS_800": (420, 10000, 29000),
}


def examples(ci: int, fuzz: int | None = None) -> settings:
    """`ci` examples under the default `ci` profile; under `--hypothesis-profile=fuzz` the profile's own count."""
    hunting = settings.default.max_examples > 25
    return settings(max_examples=(fuzz or settings.default.max_examples) if hunting else ci)


def near(x, y, rel=1e-9, abs_=1e-300) -> bool:
    return abs(x - y) <= max(rel * max(abs(x), abs(y)), abs_)


def phi(ae, d):
    return math.acos(max(-1.0, 1 - 2 * ae / d))


def hm_of(fz, ae, d):
    return 2 * fz * ae / (d * phi(ae, d))


def kc_of(material, fz, ae, d):
    return KC11 * hm_of(fz, ae, d) ** -MC if material == "aluminium_6061" else UNIT_POWER[material]


def ft_of(material, fz, ap, ae, d, z, kc=None):
    k = kc if kc is not None else kc_of(material, fz, ae, d)
    return k * ap * ae * fz * z / (math.pi * d)


def cutter(d, flute_l, flutes):
    return td.EndMillSpec("FUZZ", 6 * mm, d * mm, flute_l * mm, 60 * mm, flutes)


@st.composite
def cuts(draw, *, catalogue=True):
    """`(material, spec, fz, ap, ae)`: a catalogue end mill or one of your own, a cut it takes."""
    if catalogue and draw(st.booleans()):
        spec = draw(st.sampled_from(sorted(td.END_MILLS.values(), key=lambda e: e.name)))
    else:
        spec = cutter(draw(st.floats(0.5, 25)), draw(st.floats(1, 60)), draw(st.integers(1, 6)))
    d, flute = spec.d.value, spec.flute_l.value
    material = draw(st.sampled_from(MATERIALS))
    fz = draw(st.floats(0.001, 0.5))
    ap = draw(st.floats(0.01, 1.0)) * flute
    ae = draw(st.one_of(st.just(1.0), st.floats(0.01, 1.0))) * d
    return material, spec, fz, ap, ae


def force(material, spec, fz, ap, ae, **kw):
    return cutting_force(material, spec, fz=fz * mm, ap=ap * mm, ae=ae * mm, **kw)


@given(cut=cuts())
@examples(300)
def test_the_force_is_sandviks_closed_form(cut):
    material, spec, fz, ap, ae = cut
    c = force(*cut)
    d, z = spec.d.value, spec.flutes
    note(str(c))
    assert near(c.kc, kc_of(material, fz, ae, d))
    assert near(c.ft.to(N), ft_of(material, fz, ap, ae, d, z))
    if material == "aluminium_6061":
        assert near(c.hm, hm_of(fz, ae, d))
    else:
        assert c.hm is None
    assert c.cap is None
    ft = c.ft.to(N)  # the slot's means, in their ratios whatever the width
    assert near(c.feed.to(N), math.pi / 8 * ft) and near(c.across.to(N), math.pi / 4 * ft)
    assert near(c.axial.to(N), 0.3 * ft)
    assert math.isfinite(ft) and ft > 0


@given(cut=cuts(), k=st.floats(0.01, 1.0))
@examples(200)
def test_linear_in_the_depth(cut, k):
    material, spec, fz, ap, ae = cut
    a, b = force(*cut), force(material, spec, fz, ap * k, ae)
    assert near(b.ft.to(N), k * a.ft.to(N)) and near(a.kc, b.kc)
    assert ap * k == ap or b.ft.to(N) <= a.ft.to(N)


@given(cut=cuts(), k=st.floats(0.01, 1.0))
@examples(200)
def test_feed_per_tooth_scales_as_kienzle_says(cut, k):
    """Unit power: linear in fz. Kienzle: hm is linear in fz, so F̄t goes as fz^(1-mc)."""
    material, spec, fz, ap, ae = cut
    a, b = force(*cut), force(material, spec, fz * k, ap, ae)
    power = 1 - MC if material == "aluminium_6061" else 1.0
    assert near(b.ft.to(N), a.ft.to(N) * k ** power, rel=1e-9)
    assert b.ft.to(N) <= a.ft.to(N)


@given(cut=cuts(), k=st.floats(0.01, 1.0))
@examples(200)
def test_width_scales_as_the_chip_thickness_says(cut, k):
    """Unit power: linear in ae. Kienzle: F̄t goes as ae·hm(ae)^-mc; either way a narrower cut is a smaller force."""
    material, spec, fz, ap, ae = cut
    d = spec.d.value
    a, b = force(*cut), force(material, spec, fz, ap, ae * k)
    ratio = k if material != "aluminium_6061" else k * (hm_of(fz, ae * k, d) / hm_of(fz, ae, d)) ** -MC
    assert near(b.ft.to(N), a.ft.to(N) * ratio, rel=1e-9)
    assert b.ft.to(N) <= a.ft.to(N) * (1 + 1e-12)


@given(material=st.sampled_from(sorted(UNIT_POWER)), d=st.floats(1, 25), k=st.floats(1.0, 4.0),
       fz=st.floats(0.001, 0.5), ap=st.floats(0.1, 10), ae=st.floats(0.05, 1.0), z=st.integers(1, 6))
@examples(200)
def test_diameter_and_flutes_scale_as_one_over_d_and_z(material, d, k, fz, ap, ae, z):
    """At a fixed width (under both diameters), a unit-power F̄t goes as 1/D; for any material, linearly in z."""
    width = ae * d
    small, large = cutter(d, 60, z), cutter(d * k, 60, z)
    a, b = force(material, small, fz, ap, width), force(material, large, fz, ap, width)
    assert near(b.ft.to(N), a.ft.to(N) / k)
    for m in (material, "aluminium_6061"):
        one, many = force(m, cutter(d, 60, 1), fz, ap, width), force(m, cutter(d, 60, z), fz, ap, width)
        assert near(many.ft.to(N), z * one.ft.to(N)) and near(many.kc, one.kc)


@given(cut=cuts(), kc=st.floats(1, 5000), k=st.floats(1.0, 10))
@examples(200)
def test_a_coefficient_of_your_own_is_used_linearly(cut, kc, k):
    material, spec, fz, ap, ae = cut
    own = force(*cut, kc=Quantity(kc, "stress"))
    more = force(*cut, kc=Quantity(kc * k, "stress"))
    assert own.kc == kc and own.hm is None and "your kc" in str(own)
    assert near(own.ft.to(N), ft_of(material, fz, ap, ae, spec.d.value, spec.flutes, kc=kc))
    assert near(more.ft.to(N), k * own.ft.to(N))
    other = force("walnut", spec, fz, ap, ae, kc=Quantity(kc, "stress"))  # no table entry needed with kc=
    assert near(other.ft.to(N), own.ft.to(N))


@given(cut=cuts(), head=st.sampled_from(sorted(SPINDLES)), at=st.one_of(st.none(), st.floats(0, 1)))
@examples(200)
def test_the_spindles_cap_is_constant_torque_and_stalls_when_over(cut, head, at):
    """F̄t ≤ P·min(1, n/n_max)/vc: below its top speed the cap does not change with rpm (constant torque)."""
    material, spec, fz, ap, ae = cut
    power, lo, hi = SPINDLES[head]
    n = hi if at is None else lo + (hi - lo) * at
    kw = {"spindle": td.SPINDLES[head]} if at is None else {"spindle": td.SPINDLES[head], "rpm": n * rpm}
    c = force(*cut, **kw)
    d = spec.d.value
    vc = math.pi * d / 1000 * n / 60
    cap = power * min(1.0, n / hi) / vc
    assert near(c.cap.to(N), cap)
    top = force(*cut, spindle=td.SPINDLES[head])
    assert near(c.cap.to(N), top.cap.to(N), rel=1e-9)
    assert near(c.ft.to(N), top.ft.to(N))  # the force does not depend on the spindle's speed
    assert ("the spindle stalls" in str(c)) == (c.ft.to(N) > c.cap.to(N)), str(c)


# --- invalid arguments --------------------------------------------------------------------------------------------

JUNK = st.one_of(
    st.none(), st.booleans(), st.integers(-5, 5), st.floats(allow_nan=True, allow_infinity=True), st.text(max_size=4),
    st.just([1]), st.just(object()),
    st.builds(lambda x, u: x * u, st.floats(allow_nan=True, allow_infinity=True),
              st.sampled_from([mm, N, rpm, mm / mm])),
    st.builds(lambda x: Quantity(x, "stress"), st.floats(allow_nan=True, allow_infinity=True)),
)


def _finite_positive(c) -> bool:
    parts = [c.ft, c.feed, c.across, c.axial] + ([c.cap] if c.cap is not None else [])
    return all(math.isfinite(q.to(N)) and q.to(N) > 0 for q in parts)


INFINITE = "cutting_force accepts an infinite fz= or kc= (only `> 0` is checked): F̄t comes back inf N, not refused"


@given(cut=cuts(), arg=st.sampled_from(["material", "cutter", "fz", "ap", "ae", "spindle", "rpm", "kc"]), junk=JUNK)
@examples(150, 2000)
def test_junk_arguments_raise_only_aicad_errors(cut, arg, junk):
    """One argument replaced by anything: an AicadError or a cut; an accepted cut is a finite force over 0 (the
    domain of INFINITE is skipped: test_infinite_inputs_pinned)."""
    material, spec, fz, ap, ae = cut
    kw = {"material": material, "cutter": spec, "fz": fz * mm, "ap": ap * mm, "ae": ae * mm}
    if arg == "rpm":
        kw["spindle"] = td.DC52_500W
    kw[arg] = junk
    if arg in ("fz", "kc") and isinstance(junk, Quantity) and junk.value == math.inf:
        assume(False)  # INFINITE
    material = kw.pop("material")
    cut_by = kw.pop("cutter")
    try:
        c = cutting_force(material, cut_by, **kw)
    except AicadError:
        return
    assert _finite_positive(c), str(c)


@pytest.mark.xfail(strict=True, reason=INFINITE)
@pytest.mark.parametrize("kw", [{"fz": math.inf * mm}, {"kc": Quantity(math.inf, "stress")}])
def test_infinite_inputs_pinned(kw):
    args = {"fz": 0.1 * mm, "ap": 2 * mm, "ae": 3 * mm, **kw}
    try:
        c = cutting_force("hardwood", td.C3D_201, **args)
    except AicadError:
        return
    assert _finite_positive(c), str(c)


OWN_SPEC = ("cutting_force takes an EndMillSpec of your own with flutes=0 or negative (EndMillSpec checks nothing): "
            "F̄t comes back 0N or negative, its components with it; a non-integer flutes= (2.5) is used as is")


@pytest.mark.xfail(strict=True, reason=OWN_SPEC)
@pytest.mark.parametrize("flutes", [0, -2])
def test_own_cutter_flutes_pinned(flutes):
    """The property it breaks: an accepted cut is a finite force over 0."""
    try:
        c = force("hardwood", cutter(6, 20, flutes), 0.1, 2, 3)
    except AicadError:
        return
    assert _finite_positive(c), str(c)


OWN_FIELDS = ("an EndMillSpec of your own whose d=, flute_l= or flutes= is not a Quantity or a whole number (a plain "
              "6, None, '2') crashes cutting_force with a bare AttributeError or TypeError (cutting.py:116, 124, "
              "168): EndMillSpec checks nothing, as M3's BallScrewSpec and EndSupportSpec")


@pytest.mark.xfail(strict=True, reason=OWN_FIELDS)
@pytest.mark.parametrize("field, value", [("d", 6.0), ("d", None), ("flute_l", None), ("flutes", None),
                                          ("flutes", "2")])
def test_own_cutter_plain_fields_pinned(field, value):
    try:
        force("hardwood", replace(cutter(6, 20, 2), **{field: value}), 0.1, 2, 3)
    except AicadError:
        return


@given(field=st.sampled_from(["d", "flute_l", "flutes", "shank"]), junk=JUNK)
@examples(80, 2000)
def test_an_own_cutter_with_junk_fields_raises_only_aicad_errors(field, junk):
    """Any value for one field of a cutter of your own: an AicadError or a finite force over 0. The values of
    OWN_FIELDS and OWN_SPEC (pinned above) are skipped so the suite stays green."""
    if field == "flutes":
        assume(isinstance(junk, int) and not isinstance(junk, bool) and junk > 0)  # OWN_SPEC, OWN_FIELDS
    elif field in ("d", "flute_l"):
        assume(isinstance(junk, Quantity))  # OWN_FIELDS
    spec = replace(cutter(6, 20, 2), **{field: junk})
    try:
        c = force("hardwood", spec, 0.1, 2, 3)
    except AicadError:
        return
    assert _finite_positive(c), str(c)


@given(material=st.sampled_from(MATERIALS), d=st.floats(0.01, 100), frac=st.floats(1e-15, 1.0),
       fz=st.floats(1e-9, 10), ap=st.floats(1e-6, 1.0), z=st.integers(1, 8))
@examples(100)
def test_extreme_cuts_are_refused_or_the_closed_form(material, d, frac, fz, ap, z):
    """Hair-thin to slot widths, tiny to huge feeds: refused with an AicadError, or the closed form as a finite force
    over 0 (Kienzle's kc at a tiny chip is large, never infinite)."""
    spec = cutter(d, 100, z)
    ae = frac * d
    try:
        c = force(material, spec, fz, ap * 100, ae)
    except AicadError as err:
        assert "too narrow" in str(err) or "over 0" in str(err), str(err)
        return
    assert _finite_positive(c), str(c)
    assert near(c.ft.to(N), ft_of(material, fz, ap * 100, ae, d, z), rel=1e-9)


@given(material=st.sampled_from(MATERIALS), d=st.floats(0.5, 25), eps=st.floats(-1e-9, 1e-9), cut=cuts())
@examples(100)
def test_a_slot_within_float_noise_of_d_is_the_slot(material, d, eps, cut):
    """ae a hair either side of D (float noise on ae=D) reads as the slot: the same force within that noise."""
    _, _, fz, _, _ = cut
    spec = cutter(d, 60, 2)
    slot = force(material, spec, fz, 1, d)
    noisy = force(material, spec, fz, 1, d + eps)
    assert near(noisy.ft.to(N), slot.ft.to(N), rel=1e-4)  # arccos is steep at -1: 1e-9 of width is ~6e-5 of φe
    assert ("slot means" in str(noisy)) == (d + eps >= d - 1e-9)
