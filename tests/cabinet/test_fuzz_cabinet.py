"""The cabinet kit's invariants, fuzzed (the 2026-11-16 enclosure spec, §3):

- A gasket's compression falls as the gap grows, is 0 at its free height and within its range exactly between the
  heights its range's ends give.
- A gland holds one cable exactly when its diameter is within its clamping range; a brush plate a bundle exactly
  when the bundle's diameter (70% fill) is within its slot; a bundle grows with each cable added, and one cable is
  its own diameter.
- A gland on a sleeved bundle holds it exactly when the bundle is within its sleeve and the sleeve within the
  gland's range.
- An opening the spec accepts lies inside its panel's flat field and over no other on the same panel; one it
  refuses is off the field or over another.
- `sealed_ok`'s and `vents_ok`'s verdicts do not depend on the order the openings are declared in.

    uv run pytest tests/cabinet/test_fuzz_cabinet.py --hypothesis-profile=fuzz
"""
import math

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Assembly, build, mm
from aicad.kits import cabinet
from aicad.kits.cabinet.rows import FILL, bundle, clamps, compression, within
from aicad.kits.cabinet.spec import footprint
from aicad.profile import Profile

ROW = cabinet.DOOR_GASKET
lengths = st.floats(min_value=0.0, max_value=40.0, allow_nan=False)


def _examples(n: int) -> int:
    """`n` under the ci profile (derandomized: a few builds), the profile's own under fuzz."""
    return n if settings.default.derandomize else min(settings.default.max_examples, 60)


@given(lengths, lengths)
def test_compression_falls_as_the_gap_grows(a, b):
    lo, hi = sorted((a, b))
    assert compression(ROW.free, lo) >= compression(ROW.free, hi)
    assert compression(ROW.free, ROW.free) == 0.0
    c = compression(ROW.free, a)
    lo_h, hi_h = ROW.height_at(ROW.compression[1]), ROW.height_at(ROW.compression[0])
    if abs(a - lo_h) > 1e-6 and abs(a - hi_h) > 1e-6:  # off the range's two edges
        assert within(c, ROW.compression) == (lo_h < a < hi_h)


@given(st.floats(min_value=0.5, max_value=20.0, allow_nan=False))
def test_a_gland_holds_one_cable_in_its_range(d):
    lo, hi = cabinet.GLAND_M16.clamp
    ok, why = clamps(cabinet.GLAND_M16, [d])
    assert ok == (lo <= d <= hi), why
    assert not clamps(cabinet.GLAND_M16, [d, d])[0]  # a gland clamps one cable


@given(st.lists(st.floats(min_value=1.0, max_value=15.0, allow_nan=False), min_size=1, max_size=8))
def test_a_brush_holds_a_bundle_within_its_slot(ods):
    d = bundle(ods)
    assert clamps(cabinet.BRUSH_100, ods)[0] == (d <= cabinet.BRUSH_100.bundle + 1e-9)
    assert d >= max(ods) - 1e-9 or len(ods) == 1
    if len(ods) == 1:
        assert d == ods[0]
    else:
        assert math.isclose(d, math.sqrt(sum(x * x for x in ods) / FILL))
        assert bundle([*ods, 1.0]) > d


SIZE = (300 * mm, 220 * mm, 260 * mm)
ROWS = (cabinet.GLAND_M16, cabinet.BRUSH_100, cabinet.FAN_120, cabinet.GRILLE_120)


@given(st.lists(st.tuples(st.sampled_from(("back", "left", "right", "top", "bottom")), st.sampled_from(ROWS),
                          st.integers(-150, 150), st.integers(-150, 150)), min_size=1, max_size=4))
def test_accepted_openings_lie_in_their_fields_and_apart(drawn):
    openings = []
    for i, (panel, row, u, v) in enumerate(drawn):
        at = (u * mm, v * mm)
        if row in (cabinet.FAN_120, cabinet.GRILLE_120):
            openings.append(cabinet.vent(panel, at, row, name=f"o{i}"))
        else:
            openings.append(cabinet.entry(panel, at, row, name=f"o{i}"))
    try:
        spec = cabinet.shell(SIZE, openings=openings)
    except cabinet.CabinetError as err:
        assert "flat field" in str(err) or "overlaps" in str(err)
        return
    for i, o in enumerate(spec.openings):
        hu, hv = footprint(o)
        u0, u1, v0, v1 = spec.flat(o.panel)
        assert u0 - 1e-9 <= o.at[0] - hu and o.at[0] + hu <= u1 + 1e-9
        assert v0 - 1e-9 <= o.at[1] - hv and o.at[1] + hv <= v1 + 1e-9
        for p in spec.openings[i + 1:]:
            if p.panel == o.panel:
                qu, qv = footprint(p)
                assert abs(p.at[0] - o.at[0]) >= hu + qu or abs(p.at[1] - o.at[1]) >= hv + qv


OPENINGS = (cabinet.entry("back", (60 * mm, -40 * mm), cabinet.GLAND_M16, name="feed", plugged=True),
            cabinet.entry("back", (-70 * mm, -40 * mm), cabinet.BRUSH_100, name="bundle"),
            cabinet.vent("right", (20 * mm, 0 * mm), cabinet.FAN_120, name="fan"),
            cabinet.vent("left", (-20 * mm, 40 * mm), cabinet.GRILLE_120, name="outlet"))


def _verdicts(openings) -> tuple:
    spec = cabinet.shell(SIZE, openings=openings)

    class Cab(Assembly):
        def build(self):
            self.shell = cabinet.Cabinet(spec=spec)

        def checks(self):
            yield cabinet.sealed_ok(self.shell)
            yield cabinet.vents_ok(self.shell)

    r = build(Cab(), Profile(process="sheet"))
    return tuple((c.status, sorted(c.message.split("; "))) for c in r.checks if c.name.startswith("shell "))


@settings(max_examples=_examples(3))
@given(st.permutations(OPENINGS), st.sampled_from((None, "fan", "outlet")))
def test_sealed_and_vents_do_not_depend_on_the_openings_order(order, unfiltered):
    def made(seq):
        return [cabinet.vent(o.panel, (o.at[0] * mm, o.at[1] * mm), o.row, name=o.name, filter=False)
                if o.name == unfiltered else o for o in seq]

    assert _verdicts(made(order)) == _verdicts(made(OPENINGS))


@given(st.lists(st.floats(min_value=0.5, max_value=12.0, allow_nan=False), min_size=1, max_size=8))
def test_a_sleeved_gland_holds_a_bundle_exactly_when_sleeve_and_gland_both_do(ods):
    """A gland on a sleeved bundle (the enclosure review, 2026-11-16): it holds the bundle exactly when the bundle's
    diameter is within its sleeve's range and the sleeve's outside (at least its relaxed diameter, plus its wall twice)
    within the gland's range; the sleeve's outside never under the bundle's."""
    g, sl = cabinet.GLAND_M16, cabinet.SLEEVE_PET_10
    d = bundle(ods)
    od = sl.over(d)
    assert od >= d + 2 * sl.wall - 1e-9 and od >= sl.fits[0]
    ok, why = clamps(g, ods, sl)
    lo, hi = g.clamp
    assert ok == (sl.fits[0] - 1e-9 <= d <= sl.fits[1] + 1e-9 and lo - 1e-9 <= od <= hi + 1e-9), (ods, d, od, why)
