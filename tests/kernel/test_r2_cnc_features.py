"""R2 spec §6: the CNC lints from features, and the error level. On a 6061 block (`process = "cnc"`):

- `cnc-hole-depth`: depth over diameter; 4 to 10 x an info (Hubs' typical), past 10 x a warning, past 40 x an error,
  which fails the build until `allow(code, on=, reason=)` silences it; `[cnc] shop = "self"` (or a part's own
  `shop = "self"`) errs past 4 x;
- `cnc-small-hole`: under 2.5mm warns (an error under shop "self");
- `cnc-tap-depth`: a blind tap drilled to its thread's end warns, naming the drill depth; `hole.tapped(...,
  thread_length=)` 0.5·D short of the drill clears it, as does a through tap;
- `cnc-thread`: an info under M6;
- `screw_fits` into tapped aluminium under 2·d warns `short-engagement` (Nord-Lock), naming the screw that engages
  2·d; a tapped hole's `thread_length` is what a screw engages."""
from pathlib import Path

import pytest

from aicad import M3, M6, Assembly, Box, Holes, Part, build, hole, mm, screw_fits
from aicad.errors import AicadError
from aicad.profile import Profile, ProfileError, load_profile

CNC = Profile(process="cnc", material="aluminium_6061")
HOLE_LINE = next(i for i, line in enumerate(Path(__file__).read_text().splitlines(), 1)
                 if line.strip().startswith("self.hole = Holes("))


class Bar(Part):
    """A 30 x 30 6061 bar `h` tall, one `d` hole through it from its top."""

    process = "cnc"
    material = "aluminium_6061"
    h = 20
    d = 5.0

    def build(self):
        self.body = Box(30 * mm, 30 * mm, self.h * mm)
        self.hole = Holes(self.d * mm).through(self.body.top)


def _bar(**attrs):
    return type("B", (Bar,), attrs)


def _lints(part, code, profile=CNC):
    result = build(part, profile)
    return result, [d for d in result.diagnostics if d.code == code]


@pytest.mark.parametrize("h, level", [(20, None), (25, "info"), (50, "info"), (55, "warning"), (205, "error")])
def test_hole_depth_grades_by_hubs_columns(h, level):
    result, found = _lints(_bar(h=h)(), "cnc-hole-depth")
    assert [d.level for d in found] == ([level] if level else []), [d.message for d in found]
    if level:
        [d] = found
        assert d.message.startswith(f"b.hole: its hole drilled {h:.1f}mm deep (through) at Ø5mm, {h / 5:.1f} x its "
                                    f"diameter (Hubs (Protolabs Network), CNC machining design guide: 4 x recommended, "
                                    f"10 x typical, 40 x feasible); fix: "), d.message
        assert d.source.endswith(f":{HOLE_LINE}") and d.measured == f"{h / 5:.1f} x D", (d.source, d.measured)
    assert result.ok == (level != "error")


def test_an_error_lint_is_silenced_by_an_allow_naming_why():
    class Deep(Bar):
        h = 205

        def build(self):
            super().build()
            self.allow("cnc-hole-depth", on=self.hole, reason="gun-drilled by the shop")

    result, [d] = _lints(Deep(), "cnc-hole-depth")
    assert d.level == "error" and d.suppressed_reason == "gun-drilled by the shop" and result.ok


def test_other_errors_still_cannot_be_allowed():
    from aicad.diagnostics import ALLOWABLE_ERRORS

    assert ALLOWABLE_ERRORS == {"cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth",
                                # R2 Task 11: the B-rep lints that err
                                "cnc-inside-corner", "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut"}


@pytest.mark.parametrize("how", ["profile", "part", "ancestor"])
def test_shop_self_makes_the_recommended_line_the_error_line(how):
    part = _bar(h=25, shop="self")() if how == "part" else _bar(h=25)()
    if how == "ancestor":
        class Rig(Assembly):
            shop = "self"

            def build(self):
                self.bar = _bar(h=25)()

        part = Rig()
    profile = Profile(process="cnc", material="aluminium_6061", cnc_shop="self") if how == "profile" else CNC
    result, [d] = _lints(part, "cnc-hole-depth", profile)
    assert d.level == "error" and not result.ok, d.message
    assert "(shop \"self\": the recommended line is the error line, aicad's R2 research" in d.message, d.message


def test_a_bad_shop_is_refused_at_its_line():
    result = build(_bar(shop="home")(), CNC)
    [d] = [d for d in result.diagnostics if d.code == "bad-profile"]
    assert d.level == "error" and "shop is \"send-out\"" in d.message and "got 'home'" in d.message, d.message


def test_cnc_settings_are_read_from_the_project(tmp_path: Path):
    toml = tmp_path / "project.toml"
    toml.write_text('[cnc]\nshop = "self"\ncutter = "6mm"\n')
    p = load_profile(toml)
    assert p.cnc_shop == "self" and p.cnc_cutter == 6 * mm
    toml.write_text('[cnc]\nspeed = "1"\n')
    with pytest.raises(ProfileError, match="unknown key"):
        load_profile(toml)
    toml.write_text('[cnc]\ncutter = "-1mm"\n')
    with pytest.raises(ProfileError):
        load_profile(toml)


def test_a_small_hole_warns_and_errs_under_shop_self():
    _, [d] = _lints(_bar(d=2.0, h=6)(), "cnc-small-hole")
    assert d.level == "warning" and d.message.startswith("b.hole: Ø2mm, under Hubs") and "2.5mm" in d.message
    _, [d] = _lints(_bar(d=2.0, h=6, shop="self")(), "cnc-small-hole")
    assert d.level == "error"
    _, found = _lints(_bar(d=2.5, h=6)(), "cnc-small-hole")
    assert found == []


class Tapped(Part):
    """A 40 x 40 x 20 6061 block, an M3 tapped `depth` deep (`thread`: its thread_length) and an M6 through."""

    process = "cnc"
    material = "aluminium_6061"
    depth = 8.0
    thread = None

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 20 * mm)
        spec = hole.tapped(M3) if self.thread is None else hole.tapped(M3, thread_length=self.thread * mm)
        self.taps = Holes(spec, self.depth * mm, at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.body.top)
        self.big = Holes(hole.tapped(M6), at=[(0 * mm, 12 * mm)]).through(self.body.top)


def test_a_blind_tap_drilled_to_its_threads_end_warns_with_its_drill_depth():
    _, [d] = _lints(Tapped(), "cnc-tap-depth")
    assert d.level == "warning", d.message
    assert d.message.startswith("tapped.taps: its 2 holes blind M3x0.5, drilled to its thread's end (8.0mm drilled, "
                                "8.0mm of thread): Hubs, reducing CNC machining costs: 13 design tips asks 1.5mm "
                                "(0.5·D) below the thread; fix: drill 9.5mm deep for the 8mm thread, "
                                "Holes(hole.tapped(M3, thread_length=8*mm), 9.5*mm, ...)"), d.message
    assert d.measured == "0.00mm" and d.expected == ">= 1.5mm"


@pytest.mark.parametrize("depth, thread, fires", [(9.5, 8.0, False), (9.0, 8.0, True), (25.0, None, False)])
def test_a_thread_short_of_its_drill_or_a_through_tap_clears_it(depth, thread, fires):
    _, found = _lints(type("T", (Tapped,), {"depth": depth, "thread": thread})(), "cnc-tap-depth")
    assert bool(found) == fires, [d.message for d in found]


def test_a_thread_under_m6_is_an_info():
    _, found = _lints(Tapped(), "cnc-thread")
    assert [(d.level, d.message.split(":")[0]) for d in found] == [("info", "tapped.taps")], found
    assert "M3x0.5 tapped (2 holes); Hubs (Protolabs Network), CNC machining design guide recommends M6 or larger" \
        in found[0].message


def test_an_fdm_part_gets_none_of_them():
    class Printed(Tapped):
        process = "fdm"
        material = "petg"

        def build(self):
            self.body = Box(40 * mm, 40 * mm, 20 * mm)
            self.taps = Holes(2 * mm, 8 * mm).through(self.body.top)

    result = build(Printed(), CNC)
    assert not [d for d in result.diagnostics if d.code.startswith("cnc-")]


def test_thread_length_is_refused_when_it_is_not_a_positive_length_within_the_hole():
    with pytest.raises(AicadError) as e:
        hole.tapped(M3, thread_length=-1 * mm)
    assert e.value.code == "bad-hole"
    assert str(hole.tapped(M3, thread_length=8 * mm)) == "hole.tapped(M3, thread_length=8*mm)"

    class Over(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 20 * mm)
            self.taps = Holes(hole.tapped(M3, thread_length=10 * mm), 8 * mm).through(self.body.top)

    with pytest.raises(AicadError, match="is longer than the hole") as e:
        Over().record()
    assert e.value.code == "bad-hole"


class Plate(Part):
    """A 6mm plate with an M3 (or M5) clearance hole over the block's taps."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 6 * mm).at(0 * mm, 0 * mm, 20 * mm)
        self.screws = Holes(hole.clearance(M3), at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.body.top)


class Joint(Assembly):
    length = 12
    depth = 8.0
    thread = None
    block_material = "aluminium_6061"

    def build(self):
        self.block = type("T", (Tapped,), {"depth": self.depth, "thread": self.thread,
                                           "material": self.block_material})()
        self.plate = Plate()

    def checks(self):
        yield screw_fits(M3, self.length * mm, through=self.plate.screws, into=self.block.taps)


def _fit(**attrs):
    [c] = [c for c in build(type("J", (Joint,), attrs)(), CNC).checks if c.name.startswith("screw_fits")]
    return c


def test_a_screw_short_of_2d_in_tapped_aluminium_warns_naming_the_length_that_engages_it():
    c = _fit(length=8)  # 2mm engaged past the 6mm plate: over 1·d? no: under it fails; 10 engages 4mm
    assert not c.passed
    c = _fit(length=10)
    assert c.passed and c.warns == "short-engagement", c.message
    assert "; short-engagement: 4.0mm engaged is under 2·d (6mm) in aluminium (Nord-Lock, thread engagement in a " \
           "tapped hole" in c.message and "an M3x12 engages 6.0mm" in c.message, c.message


def test_2d_engaged_or_a_steel_part_passes_clean():
    assert _fit(length=12).warns is None
    assert _fit(length=10, block_material="steel").warns is None


def test_a_screw_engages_the_thread_not_the_drill():
    """An M3x16 engages 10mm past the plate: in an 8mm thread drilled 9.5mm deep it bottoms out at the thread's end."""
    c = _fit(length=16, depth=9.5, thread=8.0)
    assert not c.passed and "deeper than the 8mm thread of the 9.5mm tapped hole: it bottoms out" in c.message, \
        c.message
    assert _fit(length=14, depth=9.5, thread=8.0).passed  # 8mm engaged, at the thread's end
