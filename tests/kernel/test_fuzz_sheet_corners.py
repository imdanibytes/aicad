"""Fuzz sheet metal's round two (spec 2026-10-28): a random closed corner (overlap or mitre, at any thickness, height
and gap) lays flat with no overlap, each leg run on by the hand formula; a jog at a random offset and angle develops
its rise to `(offset - (2r + t)(1 - cos a)) / sin a`; random parts nested on a sheet never overlap and stay on it;
and the bend order `plan` finds for a random channel is one its checker accepts state by state. `ci` profile in the
suite; `--hypothesis-profile=fuzz` for more."""
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from shapely import affinity
from shapely.geometry import Polygon, box

from aicad import Extrude, Part, Sketch, build, deg, mm
from aicad.kits.sheet import Corner, Flange, Jog
from aicad.kits.sheet.kernel.bend_order import _hits, _Model, plan
from aicad.kits.sheet.kernel.nest import NestItem, nest
from aicad.kits.sheet.kernel.sheet_lints import flat_of
from aicad.kits.sheet.kernel.unfold import NotASheet
from aicad.profile import Profile
from aicad.kits.sheet.sheet_rules import developed, din_k_factor

SHEET = Profile(process="sheet", material="steel")
BUILDS = max(6, settings.default.max_examples // 3)  # the geometric cases build a part each


def _corner_part(w, d, h, t, kind, gap):
    class Cornered(Part):
        def build(self):
            self.base = Extrude(Sketch.rect(w * mm, d * mm), t * mm)
            self.front = Flange(self.base.side["-v"], height=h * mm, toward=self.base.end)
            self.left = Flange(self.base.side["-u"], height=h * mm, toward=self.base.end)
            if kind is not None:
                self.c = Corner(self.front, self.left, kind=kind, gap=gap * mm)

    return Cornered()


@settings(max_examples=BUILDS)
@given(st.floats(50, 160), st.floats(50, 120), st.floats(10, 30), st.floats(0.8, 2.5),
       st.sampled_from(["overlap", "mitre"]), st.floats(0.1, 0.8))
def test_a_closed_corner_lays_flat_with_its_run_ons(w, d, h, t, kind, share):
    gap = share * t  # under the inside radius (r = t for steel): the overlap's second leg still runs on
    flat = flat_of(build(_corner_part(w, d, h, t, kind, gap), SHEET).built, SHEET)
    plain = flat_of(build(_corner_part(w, d, h, t, None, gap), SHEET).built, SHEET)
    r = t
    leg = h - t - r
    if kind == "overlap":
        grown = leg * (r + t) + leg * (r - gap)
    else:
        grown = 2 * leg * (r - gap / 2 * math.sqrt(2))
    assert flat.overlap == 0
    assert flat.area - plain.area == pytest.approx(grown, abs=0.02 * leg + 0.05)
    assert flat.size == pytest.approx(plain.size, abs=1e-3)


@settings(max_examples=BUILDS)
@given(st.floats(0.8, 2), st.floats(40, 90), st.floats(1, 3), st.floats(8, 30))
def test_a_jog_develops_to_its_formula(t, angle, rise, leg):
    r = t
    a = math.radians(angle)
    offset = rise * math.sin(a) + (2 * r + t) * (1 - math.cos(a))

    class Jogged(Part):
        def build(self):
            self.base = Extrude(Sketch.rect(80 * mm, 50 * mm), t * mm)
            self.jog = Jog(self.base.side["-u"], leg * mm, toward=self.base.end, offset=offset * mm,
                           angle=angle * deg)

    flat = flat_of(build(Jogged(), SHEET).built, SHEET)
    bend = developed(angle, r, t, din_k_factor(r, t))
    assert flat.size[0] == pytest.approx(80 + 2 * bend + rise + leg, abs=2e-3)
    assert sorted(b.angle for b in flat.bends) == pytest.approx([angle, angle], abs=1e-3)


_shape = st.one_of(
    st.tuples(st.floats(10, 300), st.floats(10, 200)).map(lambda s: box(0, 0, *s)),
    st.tuples(st.floats(30, 200), st.floats(30, 200), st.floats(0.2, 0.8)).map(
        lambda s: Polygon([(0, 0), (s[0], 0), (s[0], s[1] * s[2]), (s[0] * s[2], s[1] * s[2]), (s[0] * s[2], s[1]),
                           (0, s[1])])),
    st.tuples(st.floats(10, 120), st.floats(0, 360)).map(
        lambda s: affinity.rotate(box(-s[0], -s[0] / 3, s[0], s[0] / 3).buffer(2), s[1])))


@given(st.lists(_shape, min_size=1, max_size=14), st.floats(0, 10),
       st.tuples(st.floats(250, 800), st.floats(250, 600)))
def test_nests_never_overlap_and_stay_on_the_sheet(shapes, gap, sheet):
    items = [NestItem(f"P{i}", s) for i, s in enumerate(shapes)]
    got = nest(items, sheet, gap)
    assert len(got.unplaced) + sum(len(s.placed) for s in got.sheets) == len(items)
    for s in got.sheets:
        assert s.placed
        frame = box(gap, gap, sheet[0] - gap, sheet[1] - gap).buffer(1e-6)
        for i, p in enumerate(s.placed):
            assert p.polygon.within(frame)
            assert p.polygon.area == pytest.approx(p.item.polygon.area)
            for q in s.placed[i + 1:]:
                assert p.polygon.distance(q.polygon) >= gap - 1e-5
    for item in got.unplaced:  # only what fits no way round
        x0, y0, x1, y1 = item.polygon.bounds
        assert min(x1 - x0, y1 - y0) > min(sheet) - 2 * gap - 1e-6 or max(x1 - x0, y1 - y0) > max(sheet) - 2 * gap - 1e-6


@settings(max_examples=BUILDS)
@given(st.floats(30, 120), st.floats(15, 60), st.floats(4, 20), st.floats(0.8, 2))
def test_the_order_found_passes_the_checker_state_by_state(width, wall, lip, t):
    class Channel(Part):
        def build(self):
            self.base = Extrude(Sketch.rect(width * mm, 200 * mm), t * mm)
            self.a = Flange(self.base.side["-u"], height=wall * mm, toward=self.base.end)
            self.b = Flange(self.base.side["+u"], height=wall * mm, toward=self.base.end)
            self.la = Flange(self.a.end, lip * mm, toward=self.a.inner)
            self.lb = Flange(self.b.end, lip * mm, toward=self.b.inner)

    r = build(Channel(), SHEET)
    if r.built is None:  # the lips meet across a narrow channel: refused, nothing to order
        return
    flat = flat_of(r.built, SHEET)
    if isinstance(flat, NotASheet):  # the lips touch across the channel: one closed tube, no flat
        return
    got = plan(flat, ("straight", "gooseneck"), "steel")
    if got.steps is None:
        assert got.blocked is not None and got.hits
        return
    model = _Model(flat)
    index = {id(b): i for i, b in enumerate(flat.bends)}
    done: set = set()
    for step in got.steps:
        i = index[id(step.bend)]
        assert not _hits(model, done, i, step.punch, step.turned)
        done.add(i)
    assert len(done) == len(flat.bends)
