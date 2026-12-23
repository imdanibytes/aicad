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

from aicad import M3, M5, M6, M10, Assembly, Box, Datum, Extrude, Holes, Part, Sketch, build, hole, mm, screw_fits
from aicad.errors import AicadError
from aicad.hole.kernel.hole_checks import HoleAxis, Rays
from aicad.kits.machining.kernel import cnc_lints
from aicad.profile import Profile, load_profile
from aicad.settings import ProfileError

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
    from aicad.diagnostics import allowable_errors
    from aicad.kit import every_kit

    every_kit()
    assert allowable_errors() == {"cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-hole-entry",
                                # R2 Task 11: the B-rep lints that err
                                "cnc-inside-corner", "cnc-pocket-depth", "cnc-thin-wall", "cnc-tall-wall",
                                "cnc-undercut", "turn-slender",
                                # plan rev 2 item 10: a gear's shoulder in its cutter's way
                                "gear-runout",
                                # plan rev 2 item 10: a profile-cut part's face off its profile (machined after)
                                "cut-profile",
                                # a face no straight wire passes: sunk or milled in another step
                                "wire-path"}


@pytest.mark.parametrize("how", ["profile", "part", "ancestor"])
def test_shop_self_makes_the_recommended_line_the_error_line(how):
    part = _bar(h=25, shop="self")() if how == "part" else _bar(h=25)()
    if how == "ancestor":
        class Rig(Assembly):
            shop = "self"

            def build(self):
                self.bar = _bar(h=25)()

        part = Rig()
    profile = Profile(process="cnc", material="aluminium_6061", sections={"cnc": {"shop": "self"}}) \
        if how == "profile" else CNC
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
    assert p.settings("cnc").shop == "self" and p.settings("cnc").cutter == 6 * mm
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


class Flange(Part):
    """#42: a 14mm 6061 flange (z 38 to 52) over a 28mm gap to a 10mm cheek (z 0 to 10), joined by a spine; an M10
    tapped `depth` deep at x 10 comes out of the flange into the hollow of a tube that stands from the cheek up to
    the flange round its axis (bore Ø8.8, over the tap drill's Ø8.5): the material beside the bore runs on down the
    tube's wall to the cheek, the bore's axis across the hollow to the cheek's face."""

    process = "cnc"
    material = "aluminium_6061"
    depth = 14.0

    def build(self):
        self.cheek = Extrude(Sketch.rect(60 * mm, 40 * mm), 10 * mm)
        self.spine = Extrude(Sketch.rect(10 * mm, 40 * mm).at(-25 * mm, 0 * mm, 10 * mm), 28 * mm)
        self.tube = Extrude(Sketch.circle(8 * mm).at(10 * mm, 0 * mm, 10 * mm), 28 * mm)
        self.hollow_at = Datum.frame(at=(10 * mm, 0 * mm, 38 * mm), normal="+z")
        self.hollow = Holes(8.8 * mm, 27.5 * mm).through(self.hollow_at)
        self.flange = Extrude(Sketch.rect(60 * mm, 40 * mm).at(0 * mm, 0 * mm, 38 * mm), 14 * mm)
        self.taps = Holes(hole.tapped(M10), self.depth * mm, at=[(10 * mm, 0 * mm)]).through(self.flange.end)


@pytest.mark.parametrize("depth, fires", [(14.0, False), (20.0, False), (12.0, True)])
def test_a_tap_that_comes_out_into_air_within_its_depth_is_through(depth, fires):
    """#42: drilled 14mm (or 20) through the flange it comes out into the tube's hollow and meets nothing more within
    its depth: through, no relief needed below its thread (before, the lint read on across the hollow to the cheek,
    42mm, and called it blind). 12mm stays in the flange: blind, drilled to its thread's end."""
    result, found = _lints(type("F", (Flange,), {"depth": depth})(), "cnc-tap-depth")
    assert result.built is not None and any(d.code == "cnc-stock" for d in result.diagnostics), str(result)  # linted
    assert bool(found) == fires, [d.message for d in result.diagnostics]
    if fires:
        assert "blind M10x1.5, drilled to its thread's end (12.0mm drilled" in found[0].message, found[0].message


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
    c = _fit(length=8)  # 2mm engaged past the 6mm plate, under 1·d (3mm): it fails; an M3x10 engages 4mm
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


# --- Batch F (T10 I2, minors) ------------------------------------------------------------------------------------------


def _helical_span(shape) -> tuple[float, float]:
    """The z range of a body's helical faces (a modelled thread's flanks: neither plane, cylinder nor cone)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane

    from aicad.kernel.faces import bounds, faces_of

    zs = [bounds(f)[2::3] for f in faces_of(shape)
          if BRepAdaptor_Surface(f).GetType() not in (GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone)]
    return min(z for z, _ in zs), max(z for _, z in zs)


@pytest.mark.parametrize("process, modelled", [("fdm", None), ("cnc", True)])
def test_a_modelled_thread_runs_its_thread_length_not_the_whole_hole(process, modelled):
    """T10 I2: `hole.tapped(thread_length=)` is the thread the body has, as screw_fits and cnc-tap-depth read it."""
    from aicad.kernel.evaluate import evaluate

    def span(thread):
        class Tap(Part):
            def build(self):
                self.process = process
                self.body = Box(30 * mm, 30 * mm, 20 * mm)
                spec = hole.tapped(M6, modelled) if thread is None else hole.tapped(M6, modelled, thread_length=thread)
                self.tap = Holes(spec, 14 * mm).through(self.body.top)

        Tap.process = process
        return _helical_span(evaluate(Tap()).local_body.shape)

    lo, hi = span(8 * mm)
    assert hi == pytest.approx(20, abs=0.6) and lo == pytest.approx(12, abs=0.6), (lo, hi)
    assert span(None)[0] < 8, span(None)  # without it the thread runs the 14mm hole


def test_a_through_holes_thread_length_is_checked_against_the_hole():
    """T10 m1: as with depth=, a through tap's thread_length longer than the material it goes through is refused."""
    class Through(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(20 * mm, 20 * mm, 20 * mm)
            self.taps = Holes(hole.tapped(M3, thread_length=30 * mm)).through(self.body.top)

    result = build(Through(), CNC)
    [d] = [d for d in result.diagnostics if d.level == "error"]
    assert not result.ok and d.code == "bad-hole" and d.message.startswith(
        "hole.tapped(M3, thread_length=30*mm)'s thread (30mm) is longer than the hole (20.5mm through"), d.message

    class Fits(Through):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 20 * mm)
            self.taps = Holes(hole.tapped(M3, thread_length=12 * mm)).through(self.body.top)

    assert build(Fits(), CNC).ok


def test_the_info_tier_is_labelled_aicads_choice():
    """T10's hole-depth gradient (controller decision): 4 to 10 x is an info, not the research's warning, because a
    jobber drill goes 10 x D routinely and 4 x is the end mill's figure; the message and the help say so."""
    from aicad.lints import lints_text

    _, [d] = _lints(_bar(h=25)(), "cnc-hole-depth")
    assert d.level == "info" and ("an info from 4 to 10 x is aicad's choice (a jobber drill goes 10 x D routinely; 4 x "
                                  "is the end mill's figure), where the research warns past 4 x") in d.message, d.message
    _, [d] = _lints(_bar(h=55)(), "cnc-hole-depth")
    assert "aicad's choice" not in d.message, d.message
    assert "aicad's choice" in " ".join(lints_text().split()).split("cnc-hole-depth")[1].split("cnc-small-hole")[0]


class DeepTaps(Part):
    """An M5 tap through a 25mm bar: 5 x its nominal 5mm (6 x its Ø4.2 tap drill)."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(30 * mm, 30 * mm, 25 * mm)
        self.taps = Holes(hole.tapped(M5)).through(self.body.top)


def test_a_tapped_holes_depth_is_over_its_nominal_diameter():
    """T10 m4: Hubs' ratio is over the nominal diameter; the tap drill's would overstate it 1.2 x."""
    _, [d] = _lints(DeepTaps(), "cnc-hole-depth")
    assert d.measured == "5.0 x D" and "drilled 25.0mm deep (through) at M5 (its nominal 5mm; a Ø4.2mm tap drill), " \
        "5.0 x its diameter" in d.message, d.message


class EdgeHole(Part):
    """A Ø5 blind hole 30 deep in a 4.6mm square post: its bore breaks out of all four sides, no side ray in material."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(4.6 * mm, 4.6 * mm, 40 * mm)
        self.hole = Holes(5 * mm, 30 * mm, at=[(0 * mm, 0 * mm)]).through(self.body.top)


def test_a_hole_with_no_material_beside_its_bore_is_read_down_its_axis():
    """T10 m3: no side ray starts in material, so the blind hole is read by its floor down its axis, not skipped."""
    _, [d] = _lints(EdgeHole(), "cnc-hole-depth")
    assert d.level == "info" and "drilled 30.0mm deep (blind) at Ø5mm, 6.0 x its diameter" in d.message, d.message


def test_allow_still_refuses_an_error_that_stops_the_build():
    """T10 m6: only the CNC lints' errors can be allowed; an error that stops the build cannot."""
    class Stop(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.allow("bad-hole", reason="it is fine")

    with pytest.raises(AicadError) as e:
        Stop().record()
    assert e.value.code == "cannot-allow" and "it is an error that stops the build" in e.value.message


def test_one_shop_rule_for_the_profile_and_a_part():
    """T10 m2: `[cnc] shop` and a part's `shop` are checked by `cnc_rules.shop_problem`, one wording."""
    from aicad.kits.machining import cnc_rules

    expected = cnc_rules.shop_problem("home")
    assert expected.startswith("shop is \"send-out\"") and expected.endswith("got 'home'")
    result = build(_bar(shop="home")(), CNC)
    [d] = [d for d in result.diagnostics if d.code == "bad-profile"]
    assert d.message.endswith(expected), d.message
    with pytest.raises(ProfileError) as e:
        Profile(process="cnc", material="aluminium_6061", sections={"cnc": {"shop": "home"}})
    assert expected in str(e.value), str(e.value)


def test_a_short_engagement_names_a_length_that_fits_every_pair():
    """T10 m5: grips of 6 and 9mm into a 10mm thread: an M5x16 engages 7 to 10mm (2·d at the deeper grip, 10mm at the
    shallower one, at the thread's end); no longer screw fits both, so a deeper tap is named."""
    from aicad import M5
    from aicad.hole.kernel.hole_checks import _engaging_fix

    assert _engaging_fix(M5, 6.0, 9.0, 10.0, 10.0) is None or "M5x16" not in _engaging_fix(M5, 6.0, 9.0, 10.0, 10.0)
    assert _engaging_fix(M5, 6.0, 6.0, 10.0, 12.0) == "an M5x16 engages 10.0mm"
    assert _engaging_fix(M5, 6.0, 8.0, 10.0, 12.0) == ("an M5x20 in a deeper tap engages 12.0mm to 14.0mm "
                                                       "(hole.tapped(M5, thread_length=14*mm))")


class TwoTaps(Part):
    """A 6061 block with two M3 taps 8mm deep, `taps` and `more`, under a 6mm plate's clearance holes."""

    process = "cnc"
    material = "aluminium_6061"
    allowed = False

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 20 * mm)
        self.taps = Holes(*_tap8(), at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.body.top)
        self.more = Holes(*_tap8(), at=[(0 * mm, 12 * mm)]).through(self.body.top)
        if self.allowed:
            self.allow("short-engagement", on=self.taps, reason="the cover's screws: it is lifted off by hand")


def _tap8():
    return hole.tapped(M3, thread_length=8 * mm), 9.5 * mm


class Lid(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 6 * mm).at(0 * mm, 0 * mm, 20 * mm)
        self.screws = Holes(hole.clearance(M3), at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.body.top)
        self.screw = Holes(hole.clearance(M3), at=[(0 * mm, 12 * mm)]).through(self.body.top)


class Covered(Assembly):
    allowed = False
    on_child = False

    def build(self):
        self.block = type("T", (TwoTaps,), {"allowed": self.allowed})()
        self.lid = Lid()
        if self.on_child:
            self.allow("short-engagement", on=self.block, reason="the block's screws hold a cover")

    def checks(self):
        yield screw_fits(M3, 10 * mm, through=self.lid.screws, into=self.block.taps)
        yield screw_fits(M3, 10 * mm, through=self.lid.screw, into=self.block.more)


def _short(result):
    return [(d.message.split(":")[0], d.suppressed_reason) for d in result.diagnostics if d.code == "short-engagement"]


def test_short_engagement_is_allowed_on_the_tapped_holes_it_names():
    """T10 I1: `allow("short-engagement", on=the tapped Holes)` covers the screws into those holes only (the warning
    flags its into= holes), so an allow never covers a joint it does not name."""
    assert _short(build(Covered(), CNC)) == [("screw_fits(M3x10)", None), ("screw_fits(M3x10)", None)]
    got = _short(build(type("C", (Covered,), {"allowed": True})(), CNC))
    assert sorted(got, key=str) == sorted([("screw_fits(M3x10)", "the cover's screws: it is lifted off by hand"),
                                           ("screw_fits(M3x10)", None)], key=str), got
    got = _short(build(type("C", (Covered,), {"on_child": True})(), CNC))
    assert [r for _, r in got] == ["the block's screws hold a cover"] * 2, got


def test_a_hole_across_a_gap_is_drilled_from_the_first_wall():
    """#215: two flanges 20mm apart on a web, a Ø6 hole through both: the drill cuts 10mm of each, whatever depth the
    hole was asked for, not the 40mm from the first face to the last."""

    class Clevis(Part):
        def build(self):
            self.low = Box(40 * mm, 40 * mm, 10 * mm)
            self.web = Box(5 * mm, 40 * mm, 40 * mm).at(17.5 * mm, 0 * mm, 0 * mm)
            self.high = Box(40 * mm, 40 * mm, 10 * mm).at(0 * mm, 0 * mm, 30 * mm)

            self.hole = Holes(6 * mm).through(self.high.top)

    rays = Rays(build(Clevis(), CNC).built.local_body.shape)
    axis = HoleAxis(index=None, number=0, point=(0.0, 0.0, 0.0), direction=(0.0, 0.0, 1.0), u=(1.0, 0.0, 0.0),
                    v=(0.0, 1.0, 0.0))
    for depth in (None, 14.0, 25.0, 35.0):
        cut, _, _ = cnc_lints._drilled(rays, axis, r=3.0, seat=0.0, depth=depth)
        assert cut == pytest.approx(10.0, abs=0.01)
