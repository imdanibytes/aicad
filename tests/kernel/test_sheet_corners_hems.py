"""Sheet metal, round two (spec 2026-10-28): closed corners (overlap and mitre, a round relief), hems and jogs to
their developed lengths, a sketched flange leg, embosses and extruded holes left out of the blank (the collar's
pre-pierced hole cut), a perforation's holes and open area, the round-two lints, the bend order against the
straight and gooseneck punches, the bending force, the profile's [sheet] tooling, brake_force and nest_gap, and
nesting flats on a stock sheet."""
import math

import pytest
from shapely.geometry import box

from aicad import Box, Extrude, Holes, Part, Sketch, build, deg, mm
from aicad.kernel.faces import volume
from aicad.kits.sheet import Corner, Embosses, ExtrudedHoles, Flange, Hem, Jog, Perforation
from aicad.core.units import kN
from aicad.kits.sheet.kernel.bend_order import plan
from aicad.kits.sheet.kernel.sheet_features import collar_sizes
from aicad.kits.sheet.kernel.sheet_lints import flat_of
from aicad.kits.sheet.kernel.unfold import unfold
from aicad.profile import Profile, load_profile
from aicad.kits.sheet.sheet_rules import bend_force, developed, din_k_factor, pre_pierce

SHEET = Profile(process="sheet", material="steel")
BEND = developed(90, 1, 1, din_k_factor(1, 1))  # a 90deg bend, r = t = 1mm


class Two(Part):
    """A 100 x 60mm base with its front and left sides bent up 20mm, their corner closed as `kind`."""

    corner = None
    gap = 0.2 * mm
    relief = None

    def build(self):
        self.base = Extrude(Sketch.rect(100 * mm, 60 * mm), 1 * mm)
        self.front = Flange(self.base.side["-v"], height=20 * mm, toward=self.base.end)
        self.left = Flange(self.base.side["-u"], height=20 * mm, toward=self.base.end)
        if self.corner is not None:
            self.c = Corner(self.front, self.left, kind=self.corner, gap=self.gap, relief=self.relief)


def _two(**kw):
    return build(type("TwoAs", (Two,), kw)(), SHEET)


def codes(result):
    return sorted(d.code for d in result.diagnostics if d.level in ("error", "warning"))


@pytest.fixture(scope="module")
def open_area():
    return flat_of(_two().built, SHEET).area


def test_an_overlap_corner_runs_each_leg_on_to_the_other(open_area):
    r = _two(corner="overlap")
    flat = flat_of(r.built, SHEET)
    # the 18mm legs: front's runs on to left's outside face (r + t = 2mm past the base's edge), left's to 0.2mm
    # short of front's inside face (r - 0.2 = 0.8mm)
    assert flat.area - open_area == pytest.approx(18 * 2 + 18 * 0.8, abs=0.05)
    assert flat.overlap == 0 and not codes(r)
    assert flat.size == pytest.approx((100 + 18 + BEND, 60 + 18 + BEND), abs=1e-3)


def test_a_mitre_corner_meets_on_the_bisecting_plane(open_area):
    flat = flat_of(_two(corner="mitre").built, SHEET).area
    # drawn on the inside faces, each leg runs on to the bisector: r - g/2 * sqrt(2) past the base's edge
    assert flat - open_area == pytest.approx(2 * 18 * (1 - 0.1 * math.sqrt(2)), abs=0.05)


def test_a_round_relief_takes_material_from_the_corner(open_area):
    plain = flat_of(_two(corner="overlap").built, SHEET).area
    relieved = flat_of(_two(corner="overlap", relief=4 * mm).built, SHEET).area
    assert 0 < plain - relieved < math.pi * 2 ** 2


def test_a_corner_gap_out_of_range_warns():
    assert "sheet-corner" in codes(_two(corner="overlap", gap=0.05 * mm))
    assert "sheet-corner" in codes(_two(corner="mitre", gap=1.2 * mm))
    wide = _two(corner="overlap", gap=1.5 * mm)
    (refused,) = [d for d in wide.diagnostics if d.level == "error"]
    assert "gap=1.5mm" in refused.message and "inside radius" in refused.message


class Hems(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(80 * mm, 50 * mm), 1 * mm)
        self.closed = Hem(self.base.side["+u"], 6 * mm, toward=self.base.end)


class OpenHem(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(80 * mm, 50 * mm), 1 * mm)
        self.hem = Hem(self.base.side["+v"], 3 * mm, toward=self.base.end, gap=0.5 * mm)


class Jogged(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(80 * mm, 50 * mm), 1 * mm)
        self.jog = Jog(self.base.side["-u"], 20 * mm, toward=self.base.end, offset=6 * mm)


class Tab(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(80 * mm, 50 * mm), 1 * mm)
        self.tab = Flange(self.base.side["-v"], toward=self.base.end,
                          outline=Sketch.polygon(points=[(-30 * mm, 0 * mm), (30 * mm, 0 * mm), (15 * mm, 20 * mm),
                                                         (-15 * mm, 20 * mm)]))


def test_a_closed_hem_develops_with_k_zero():
    r = build(Hems(), SHEET)
    flat = flat_of(r.built, SHEET)
    assert flat.size[0] == pytest.approx(80 + 6 + math.pi * 0.05, abs=1e-3)
    assert flat.bends[0].angle == pytest.approx(180) and flat.bends[0].k == 0
    assert not codes(r)


def test_an_open_hem_short_and_tight_warns():
    r = build(OpenHem(), SHEET)
    hem = [d.message for d in r.diagnostics if d.code == "sheet-hem"]
    assert len(hem) == 2 and any("leg" in m for m in hem) and any("gap" in m for m in hem)
    flat = flat_of(r.built, SHEET)
    assert flat.size[1] == pytest.approx(50 + 3 + developed(180, 0.25, 1, din_k_factor(0.25, 1)), abs=1e-3)


def test_a_jog_develops_its_rise_between_two_bends():
    flat = flat_of(build(Jogged(), SHEET).built, SHEET)
    rise = 6 - 2 * 1 - 1  # (offset - (2r + t)(1 - cos a)) / sin a at 90deg
    assert flat.size[0] == pytest.approx(80 + 2 * BEND + rise + 20, abs=1e-3)
    assert len(flat.bends) == 2 and {b.up for b in flat.bends} == {True, False}


def test_a_jog_with_no_rise_is_refused():
    class Flat(Part):
        def build(self):
            self.base = Extrude(Sketch.rect(80 * mm, 50 * mm), 1 * mm)
            self.jog = Jog(self.base.side["-u"], 20 * mm, toward=self.base.end, offset=2 * mm)

    r = build(Flat(), SHEET)
    assert r.built is None or any(d.level == "error" for d in r.diagnostics)


def test_a_sketched_leg_lays_flat_as_drawn():
    flat = flat_of(build(Tab(), SHEET).built, SHEET)
    assert flat.size[1] == pytest.approx(50 + BEND + 20, abs=1e-3)
    # the bend runs the edge's length (as a flange's does, less its ends); the leg past it is the sketch
    assert flat.area == pytest.approx(80 * 50 + 80 * BEND + (60 + 30) / 2 * 20, abs=0.05)


class Forms(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(200 * mm, 120 * mm), 1 * mm)
        self.f = Flange(self.base.side["+u"], height=20 * mm, toward=self.base.end)
        self.e = Embosses(self.base.end, 2 * mm, d=20 * mm, at=[(-60 * mm, 30 * mm)])
        self.e2 = Embosses(self.base.end, -2 * mm, size=(30 * mm, 10 * mm), at=[(-60 * mm, -30 * mm)])
        self.x = ExtrudedHoles(self.base.end, 3.2 * mm, 1.5 * mm, at=[(40 * mm, 40 * mm), (40 * mm, -40 * mm)])
        self.p = Perforation(self.base.end, 3 * mm, 5 * mm, size=(80 * mm, 60 * mm), at=(-10 * mm, 0 * mm))


@pytest.fixture(scope="module")
def forms():
    r = build(Forms(), SHEET)
    return r, flat_of(r.built, SHEET)


def test_forms_stay_out_of_the_blank_and_a_collar_is_pre_pierced(forms):
    r, flat = forms
    part = r.built.part
    kinds = sorted(f.kind for f in flat.forms)
    assert kinds == ["collar", "collar", "emboss", "emboss"]
    d0 = collar_sizes(part.x, 1)[2]
    big_d = 3.2 + 1  # the collar's mean diameter
    assert d0 == pytest.approx(pre_pierce(big_d, 1.5 + 1, 1, 1))  # H from the far face
    collars = [h.ring for h in flat.holes if part.x in h.features]
    assert len(collars) == 2
    for ring in collars:
        assert ring.area == pytest.approx(math.pi * d0 ** 2 / 4, rel=0.02)
    # the embosses' bases are drawn, not cut: the blank's area is the sheet less its holes
    holes = sum(h.ring.area for h in flat.holes)
    assert flat.area == pytest.approx(200 * 120 + 120 * BEND + 18 * 120 - holes, abs=0.5)


def test_a_perforation_cuts_its_field_and_reports_its_open_area(forms):
    r, flat = forms
    part = r.built.part
    centres = part.p.centres()
    perf = [h.ring for h in flat.holes if part.p in h.features]
    assert len(perf) == len(centres) > 150
    xs = sorted({round(c[0], 3) for c in centres})
    assert xs[1] - xs[0] == pytest.approx(2.5)  # staggered rows: alternate holes half a pitch across
    share = len(centres) * math.pi * 3 ** 2 / 4 / (80 * 60)
    blank = [d.message for d in r.diagnostics if d.code == "sheet-blank"][0]
    assert f"{share * 100:.0f}%" in blank


def test_form_lints():
    class Bad(Part):
        def build(self):
            self.base = Extrude(Sketch.rect(100 * mm, 80 * mm), 1 * mm)
            self.tall = Embosses(self.base.end, 4 * mm, d=20 * mm, at=[(0 * mm, 0 * mm)])
            self.edge = Embosses(self.base.end, 1 * mm, d=10 * mm, at=[(-43 * mm, 0 * mm)])
            self.thin = ExtrudedHoles(self.base.end, 2.5 * mm, 1.5 * mm, at=[(30 * mm, 20 * mm)])

    msgs = [d.message for d in build(Bad(), SHEET).diagnostics if d.code == "sheet-form"]
    assert any("bad.tall stands 4mm" in m for m in msgs)
    assert any("bad.edge" in m and "blank's edge" in m for m in msgs)
    assert any("bad.thin" in m and "0.65" in m for m in msgs)


class Channel(Part):
    """A 300mm channel, 60 wide with 45mm walls, each wall's top bent in 8mm."""

    def build(self):
        self.base = Extrude(Sketch.rect(60 * mm, 300 * mm), 1 * mm)
        self.a = Flange(self.base.side["-u"], height=45 * mm, toward=self.base.end)
        self.b = Flange(self.base.side["+u"], height=45 * mm, toward=self.base.end)
        self.la = Flange(self.a.end, 8 * mm, toward=self.a.inner)
        self.lb = Flange(self.b.end, 8 * mm, toward=self.b.inner)


@pytest.fixture(scope="module")
def channel():
    return flat_of(build(Channel(), SHEET).built, SHEET)


def test_a_return_lipped_channel_needs_the_gooseneck(channel):
    straight = plan(channel, ("straight",), "steel")
    assert straight.steps is None and straight.blocked is not None and straight.hits
    assert "straight" in straight.reason
    both = plan(channel, ("straight", "gooseneck"), "steel")
    assert both.steps is not None and len(both.steps) == 4
    assert "gooseneck" in {s.punch for s in both.steps}
    # each lip before its wall (the outermost first); the last wall goes over the gooseneck, the part turned
    order = [str(s.bend.flange) for s in both.steps]
    assert order.index("channel.la") < order.index("channel.a") and order.index("channel.lb") < order.index("channel.b")
    assert both.steps[-1].punch == "gooseneck"


def test_a_tray_bends_with_the_straight_punch_and_its_forces_are_air_bending():
    r = _two(corner="overlap")
    flat = flat_of(r.built, SHEET)
    got = plan(flat, ("straight",), "steel")
    assert got.steps is not None and {s.punch for s in got.steps} == {"straight"}
    for s in got.steps:
        assert s.force == pytest.approx(bend_force(s.bend.length, 1, "steel"))
    # F = 1.33 Rm L t^2 / V: 400N/mm^2, a 100mm bend in 1mm on an 8mm V
    assert bend_force(100, 1, "steel") == pytest.approx(1.33 * 400 * 100 * 1 / 8)


def test_the_bend_order_and_force_lints():
    strict = Profile(process="sheet", material="steel",
                     sections={"sheet": {"tooling": ("straight",), "brake_force": 5 * kN}})
    r = build(Channel(), strict)
    assert "sheet-bend-order" in codes(r)
    r = _two()
    weak = Profile(process="sheet", material="steel", sections={"sheet": {"brake_force": 5 * kN}})
    assert "sheet-brake-force" in codes(build(Two(), weak))


def test_the_sheet_sections_round_two_keys(tmp_path):
    from aicad.profile import load_profile
    from aicad.settings import ProfileError
    from aicad.kits.sheet.sheet_rules import PUNCH_NAMES
    from aicad.kits.sheet.sheet_settings import PUNCHES

    assert PUNCHES == PUNCH_NAMES
    toml = tmp_path / "project.toml"
    toml.write_text('[project]\nprocess = "sheet"\n[sheet]\ntooling = ["straight"]\nbrake_force = "100kN"\n'
                    'nest_gap = "8mm"\n')
    p = load_profile(toml)
    sheet = p.settings("sheet")
    assert sheet.tooling == ("straight",) and sheet.brake_force.value == pytest.approx(100_000)
    assert p.settings("sheet").nest_gap.value == 8
    for bad in ('tooling = ["swan"]', 'brake_force = "-1kN"', 'nest_gap = "-1mm"'):
        toml.write_text(f"[sheet]\n{bad}\n")
        with pytest.raises(ProfileError):
            load_profile(toml)


def test_nesting_places_parts_apart_and_on_the_sheet():
    from aicad.kits.sheet.kernel.nest import NestItem, nest

    items = [NestItem(f"P{i}", box(0, 0, 100, 100)) for i in range(4)] + [NestItem("L", box(0, 0, 240, 45))]
    got = nest(items, (250, 250), 5)
    assert not got.unplaced
    placed = [p for s in got.sheets for p in s.placed]
    assert len(placed) == 5 and len(got.sheets) == 2
    # the long part first (largest), then the squares bottom-left: two above it, two more on the next sheet
    first = got.sheets[0]
    assert [p.item.id for p in first.placed] == ["L", "P0", "P1"]
    assert [p.polygon.bounds[:2] for p in first.placed] == [(5, 5), (5, 55), (110, 55)]
    for s in got.sheets:
        for p in s.placed:
            x0, y0, x1, y1 = p.polygon.bounds
            assert x0 >= 5 - 1e-6 and y0 >= 5 - 1e-6 and x1 <= 245 + 1e-6 and y1 <= 245 + 1e-6
        for i, a in enumerate(s.placed):
            for b in s.placed[i + 1:]:
                assert a.polygon.distance(b.polygon) >= 5 - 1e-6
    too_big = nest([NestItem("X", box(0, 0, 300, 10))], (250, 250), 5)
    assert too_big.unplaced and not too_big.sheets


def test_nesting_turns_a_part_to_fit():
    from aicad.kits.sheet.kernel.nest import NestItem, nest

    got = nest([NestItem("T", box(0, 0, 40, 200))], (250, 100), 5)
    (p,) = got.sheets[0].placed
    assert p.turn in (90, 270)
    assert p.place((0, 0)) == pytest.approx(tuple(p.polygon.exterior.coords[0])) or p.polygon.bounds[2] <= 245


def test_a_feature_the_sheet_kit_has_no_operation_for_is_named():
    """O2 fix batch: `apply` names a feature class it has no operation for, not a bare StopIteration (`bad-kit`)."""
    from aicad.kit import KitError
    from aicad.kits.sheet.kernel.sheet_features import apply

    class Bead:
        path = "plate/bead"

    with pytest.raises(KitError, match="the sheet kit has no operation for a Bead"):
        apply(Bead(), object(), {}, {}, None)


@pytest.mark.parametrize("d, warned", [(1.59, True), (1.6, False), (1.601, False), (1.61, False)])
def test_a_cut_hole_is_read_at_its_own_diameter(d, warned):
    """#74: a hole's width came from a polygon inside its circle, so one as wide as the sheet is thick was warned."""

    class Plate(Part):
        def build(self):
            self.body = Box(50 * mm, 40 * mm, 1.6 * mm)
            self.bore = Holes(d * mm).through(self.body.top)

    got = [x.code for x in build(Plate(), Profile(process="cut", material="steel")).diagnostics]
    assert ("cut-small-hole" in got) == warned


def test_a_closed_hem_folds_flat_whatever_the_profile_s_k_factor(tmp_path):
    """#138: `[sheet] k_factor` is a bend's; a closed hem's sheet has no radius to develop."""
    toml = tmp_path / "project.toml"
    toml.write_text("[sheet]\nk_factor = 0.42\n", encoding="utf-8")
    profile = load_profile(toml)

    class Hemmed(Part):
        process = "sheet"

        def build(self):
            self.base = Box(40 * mm, 40 * mm, 1 * mm)
            self.hem = Hem(self.base.side["+u"], 8 * mm, toward=self.base.end)

    [bend] = unfold(build(Hemmed(), profile).built, profile).bends
    assert bend.k == 0 and bend.developed == pytest.approx(math.pi * bend.radius)


@pytest.mark.parametrize("angle", [90, 60, 20])
@pytest.mark.parametrize("shape", [{"d": 30 * mm}, {"size": (30 * mm, 28 * mm)},
                                   {"size": (30 * mm, 28 * mm), "radius": 2 * mm}])
def test_an_emboss_keeps_the_sheet_s_thickness_at_any_angle(shape, angle):
    """#119: the hollow is the outside's offset square to its walls: a shallow wall was cut through by a hollow the
    thickness narrower in plan. The sheet stays one solid, its wall never under its thickness."""

    class Pressed(Part):
        process = "sheet"

        def build(self):
            self.plate = Box(60 * mm, 60 * mm, 1 * mm)
            self.emb = Embosses(self.plate.top, 2 * mm, angle=angle * deg, **shape)

    r = build(Pressed(), SHEET)
    assert r.ok, codes(r)
    flat = 60 * 60 * 1.0
    run = 0.0 if angle == 90 else 2 / math.tan(math.radians(angle))
    walls = 2 * (30 + 28) * math.hypot(2, run)  # at most: the walls' own area, a sheet's thickness of it
    assert flat * 0.99 < volume(r.built.local_body.shape) < flat + walls * 1.0
