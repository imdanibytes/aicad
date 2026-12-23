"""Tolerance values (spec 2026-12-03-aicad-tolerance-values-design.md): `Tolerance` as a value read wherever a class
is, graded fits (selective assembly) in `fits_ok` and `mech.PlainBearing`, a bare bore, the crush read hot, the oil
hole at an angle, and `fits_ok` leaving a plain bearing's shells to the bearing (#40)."""
import math

import pytest

from aicad import Assembly, Box, Cylinder, Holes, Part, Tolerance, build, mm
from aicad.core import iso286
from aicad.core.iso286 import ToleranceError
from aicad.core.units import N, deg, rpm
from aicad.kits import mech
from aicad.kits.mech import plain_bearing as P


# --- the value -----------------------------------------------------------------------------------------------------

def test_a_tolerance_reads_like_a_class():
    t = Tolerance.shaft(0 * mm, -0.007 * mm)
    assert (t.upper, t.lower, t.side, t.width) == (0.0, -0.007, "shaft", 0.007)
    assert str(t) == "0/-0.007"
    assert iso286.limits(t, 50) == (0.0, -0.007)
    assert iso286.fit_text(50, t) == "⌀50 0/-0.007"
    assert iso286.fit_text(50, "h5", grades=3) == "⌀50 h5 (0/-0.011) 3 GRADES"
    assert iso286.is_shaft(t) and not iso286.is_shaft(Tolerance.hole(0.008 * mm, 0 * mm))
    assert iso286.is_shaft("g6") and not iso286.is_shaft("H7")
    assert iso286.tol_text(40, Tolerance(0.1 * mm, 0 * mm)) == "40 +0.1/0"
    assert iso286.bounds(50.0, fit=t) == (50.0, 49.993, 50.0)


@pytest.mark.parametrize("args, words", [
    ((-0.01 * mm, 0 * mm), "the upper deviation comes first"),
    (("a", 0 * mm), "is a length"),
    ((0 * mm, -0.01 * mm, "axle"), "side is"),
    ((float("inf"), 0 * mm), "finite"),
])
def test_tolerance_refusals(args, words):
    with pytest.raises(ToleranceError) as err:
        Tolerance(*args)
    assert words in err.value.message and err.value.code == "bad-tolerance"


def test_grades_split_the_band_evenly_smallest_first():
    assert iso286.grade_limits(Tolerance(0 * mm, -0.009 * mm), 50, 3) == [(-0.006, -0.009), (-0.003, -0.006),
                                                                          (0.0, -0.003)]
    assert iso286.grades_text(Tolerance(0 * mm, -0.009 * mm), 50, 3) == "1 -0.006/-0.009, 2 -0.003/-0.006, 3 0/-0.003"


# --- Part.fit ------------------------------------------------------------------------------------------------------

class Pin(Part):
    process = "turn"
    material = "steel"
    tol = Tolerance.shaft(-0.004 * mm, -0.010 * mm)
    grades = 3

    def build(self):
        self.body = Cylinder(10 * mm, 30 * mm)
        self.fit(self.body, self.tol, grades=self.grades)


class Bore(Part):
    process = "cnc"
    material = "steel"
    tol = Tolerance.hole(0.006 * mm, 0 * mm)
    grades = 3

    def build(self):
        self.block = Box(40 * mm, 40 * mm, 30 * mm).at(0 * mm, 0 * mm, 0 * mm)
        self.bore = Holes(20 * mm).through(self.block.top)
        self.fit(self.bore, self.tol, grades=self.grades)


class PinInBore(Assembly):
    pin_kind = Pin
    bore_kind = Bore

    def build(self):
        self.housing = self.bore_kind()
        self.pin = self.pin_kind()

    def checks(self):
        yield mech.fits_ok(self)


def test_part_fit_takes_a_tolerance_and_grades():
    r = build(Pin(), checks=False)
    (made,) = r.built.part.declared_fits
    assert made.cls == Pin.tol and made.grades == 3 and made.shaft


@pytest.mark.parametrize("cls, grades, words", [
    (Tolerance(0 * mm, -0.01 * mm), None, "with its side"),
    (Tolerance.shaft(0 * mm, -0.01 * mm), 1, "a whole number 2 to 9"),
    (Tolerance.shaft(0 * mm, -0.01 * mm), True, "a whole number 2 to 9"),
])
def test_part_fit_refusals(cls, grades, words):
    class Bad(Pin):
        tol = cls

    Bad.grades = grades
    r = build(Bad(), checks=False)
    assert any(words in d.message for d in r.diagnostics), [d.message for d in r.diagnostics]


def test_graded_alike_pairs_grade_for_grade():
    """A pin -0.004/-0.010 in a bore +0.006/0, each in 3 grades: grade for grade the clearance runs 0.008 to 0.012
    (the bands' 0.004 to 0.016 is a clearance fit too, but wider)."""
    r = build(PinInBore())
    (c,) = [c for c in r.checks if c.name.endswith("fits_ok")]
    assert c.passed, c.message
    assert "3 grades paired grade for grade" in c.message
    assert "a clearance fit, 0.008 to 0.012mm clear" in c.message


def test_graded_one_side_reads_the_whole_bands():
    class Plain(Bore):
        grades = None

    class Rig(PinInBore):
        bore_kind = Plain

    r = build(Rig())
    (c,) = [c for c in r.checks if c.name.endswith("fits_ok")]
    assert "graded 3 and not ways: each side's whole band" in c.message
    assert "0.004 to 0.016mm clear" in c.message


# --- plain bearings ------------------------------------------------------------------------------------------------

SHELL = mech.BearingShellSpec(50 * mm, 20 * mm, 2 * mm, wall_tol=Tolerance(-0.010 * mm, -0.016 * mm),
                              lining="cupb24sn4", wall_grades=3)


class Crank(Part):
    process = "turn"
    material = "steel"

    def build(self):
        self.main = Cylinder(25 * mm, 40 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.fit(self.main, Tolerance.shaft(0 * mm, -0.009 * mm), grades=3)


class Saddle(Part):
    process = "cnc"
    material = "grey_iron"

    def build(self):
        self.body = Box(90 * mm, 90 * mm, 20 * mm)
        self.bore = Holes(54 * mm).through(self.body.top)
        self.fit(self.bore, Tolerance.hole(0.012 * mm, 0 * mm), grades=3)


class Main(Assembly):
    def build(self):
        self.crank = Crank()
        self.saddle = Saddle()
        self.upper = mech.BearingShell(SHELL)
        self.lower = mech.BearingShell(SHELL).at(0 * mm, 0 * mm, 0 * mm, turn=180 * deg)

    def bearing(self, **kw):
        return mech.PlainBearing((self.upper, self.lower), journal=(self.crank, self.crank.main),
                                 housing=(self.saddle, self.saddle.bore), load=8000 * N, speed=6000 * rpm,
                                 oil="SAE 10W-30", oil_temp=100, min_film=0.0015 * mm, name="main", **kw)

    def checks(self):
        yield mech.fits_ok(self)
        yield from self.bearing(hot=130).checks()


def test_graded_journal_bore_and_walls_pick_a_wall_for_each_cell():
    """Journal 0/-0.009 and bore +0.012/0 in 3 grades, walls -0.010/-0.016 in 3 grades: ungraded the clearance runs
    0.020 to 0.053 (a 0.033 spread past the 0.025 to 0.050 band); graded, each of the 9 cells takes the wall grade that
    centres it and the worst cell stays in the band."""
    m = build(Main(), checks=False).built.part
    b = m.bearing()
    assert b.graded and len(b.cells) == 9
    lo, hi = b.clearance_range
    assert 0.025 <= lo and hi <= 0.050, (lo, hi)
    # the loosest journal (grade 1, smallest) in the largest bore (grade 3) takes the thickest wall (grade 3)
    loose = next(c for c in b.cells if (c.journal, c.bore) == (1, 3))
    tight = next(c for c in b.cells if (c.journal, c.bore) == (3, 1))
    assert loose.wall == 3 and tight.wall == 1
    whole = mech.PlainBearing(SHELL.plain(), journal=Tolerance.shaft(0 * mm, -0.009 * mm),
                              housing=Tolerance.hole(0.012 * mm, 0 * mm), load=8000 * N, speed=6000 * rpm,
                              viscosity=0.01)
    assert whole.cells[0].wall == 2  # ungraded journal and bore: one cell, the middle wall grade
    (c,) = [c for c in whole.checks() if c.name.endswith("oil clearance")]
    assert "selection: all -> wall 2" in c.note


def test_the_assembly_reads_grades_from_the_declarations_and_fits_ok_leaves_the_shells():
    r = build(Main())
    checks = {c.name: c for c in r.checks}
    assert checks["main: oil clearance"].passed, checks["main: oil clearance"].message
    assert "journal 1 bore 3 -> wall 3" in checks["main: oil clearance"].message
    fits = next(c for n, c in checks.items() if n.endswith("fits_ok"))
    assert fits.passed and "left to mech.PlainBearing" in fits.message, fits.message
    hot = checks["main: crush hot"]
    assert hot.passed and "grey_iron" in hot.message  # iron grows less than the steel back: no crush lost


def test_hot_crush_in_an_aluminium_housing():
    """An aluminium bore (23.4e-6/K) round a steel back (about 12e-6): at 130C a 54mm bore grows 0.068mm more,
    taking pi/2 of it, about 0.107mm of crush; a 0.04mm crush goes loose."""
    b = mech.PlainBearing(SHELL.plain(), journal="h5", housing="H5", load=8000 * N, speed=6000 * rpm,
                          viscosity=0.01, hot=130, housing_material="aluminium_6061")
    from aicad.materials import value

    al, st = value("aluminium_6061", "expansion").number, value("steel", "expansion").number
    assert b.hot_loss == pytest.approx(math.pi / 2 * (al - st) * 110 * 54, abs=1e-6)
    (hot,) = [c for c in b.checks() if c.name.endswith("crush hot")]
    assert not hot.ok and "a cast iron cap" in hot.fix


def test_a_bare_bore_has_no_crush_and_reads_its_running_material():
    b = mech.PlainBearing(None, d=26 * mm, width=18 * mm, journal="f7", housing="H7", lining="alsn20",
                          load=1500 * N, speed=3000 * rpm, oil="SAE 10W-30", oil_temp=100)
    names = [c.name for c in b.checks()]
    assert names == ["bearing 26 x 18: oil clearance", "bearing 26 x 18: specific load", "bearing 26 x 18: oil film"]
    # f7 at 26: -0.020/-0.041; H7: +0.021/0
    assert b.clearance_range == (0.02, 0.062)
    assert b.allowable == 35.0


@pytest.mark.parametrize("kw, words", [
    ({}, "takes d= and width="),
    ({"d": 26 * mm, "width": 18 * mm}, "takes lining="),
    ({"d": 26 * mm, "width": 18 * mm, "lining": "pla"}, "a material with a bearing_pressure"),
    ({"d": 26 * mm, "width": 18 * mm, "lining": "alsn20", "hot": 100}, "a bare bore has none"),
])
def test_bare_bore_refusals(kw, words):
    with pytest.raises(P.PlainBearingError) as err:
        mech.PlainBearing(None, journal="f7", housing="H7", load=1500 * N, speed=3000 * rpm, viscosity=0.01, **kw)
    assert words in err.value.message


def test_the_oil_hole_turns_from_the_crown():
    from aicad.kernel.measure_expr import measure

    spec = mech.BearingShellSpec(50 * mm, 20 * mm, 2 * mm, oil_hole=5 * mm, oil_hole_at=45 * deg)
    r = build(mech.BearingShell(spec), checks=False)
    p = measure(r, f"{r.built.part.path}.crown")["value"]
    at = [v["value"] for v in p["center"]]
    assert p["normal"][:2] == pytest.approx([math.sqrt(0.5)] * 2)
    assert at[0] == pytest.approx(27 * math.sin(math.pi / 4), abs=1e-6)
    assert at[1] == pytest.approx(27 * math.cos(math.pi / 4), abs=1e-6)
    assert spec.plain().oil_hole_at.value == 0


# --- the oil hole meets its feed; the tang sits in its notch ----------------------------------------------------------

FED = mech.BearingShellSpec(50 * mm, 20 * mm, 2 * mm, oil_hole=5 * mm, oil_hole_at=45 * deg, tang=True)


class FedHousing(Part):
    process = "cnc"
    material = "grey_iron"
    notched = True

    def build(self):
        from aicad import Datum, Extrude, Sketch

        self.body = Box(90 * mm, 90 * mm, 20 * mm)
        self.bore = Holes(54 * mm).through(self.body.top)
        a = math.radians(45)
        self.feed_at = Datum.frame(at=(38.5 * math.sin(a) * mm, 38.5 * math.cos(a) * mm, 10 * mm),
                                   normal=(math.sin(a), math.cos(a), 0.0))
        self.feed = Extrude(Sketch.circle(3 * mm).on(self.feed_at), 12.5 * mm, cut=True)
        if self.notched:
            mech.tang_notch(self, "notch", FED)


class FedMain(Assembly):
    spec = FED
    housing_kind = FedHousing

    def build(self):
        self.housing = self.housing_kind()
        self.shell = mech.BearingShell(self.spec)

    def checks(self):
        yield mech.oil_holes_ok(self)


def test_the_oil_hole_meets_the_feed_and_the_tang_its_notch():
    r = build(FedMain())
    (c,) = [c for c in r.checks if c.name.endswith("oil_holes_ok")]
    assert c.passed, c.message
    assert "100% open" in c.message
    assert not [d for d in r.diagnostics if "overlap" in d.code], [d.message for d in r.diagnostics]


def test_a_cast_housings_notch_is_machined_with_its_bore():
    class CastHousing(FedHousing):
        process = "cast"

    r = build(CastHousing(), checks=False)
    assert [m.target for m in r.built.part.machining] == [r.built.part.notch]
    assert not [d for d in r.diagnostics if d.code in ("cnc-inside-corner", "unused-allow") and d.suppressed_reason is None]


def test_a_hole_at_the_crown_misses_a_feed_off_it():
    class Crown(FedMain):
        spec = mech.BearingShellSpec(50 * mm, 20 * mm, 2 * mm, oil_hole=5 * mm, tang=True)

    r = build(Crown())
    (c,) = [c for c in r.checks if c.name.endswith("oil_holes_ok")]
    assert not c.passed and "0% open" in c.message and "its centre on metal" in c.message
    assert "oil_hole_at" in c.message


def test_a_tang_with_no_notch_clashes():
    class Bare(FedHousing):
        notched = False

    class Clash(FedMain):
        housing_kind = Bare

    r = build(Clash(), checks=False)
    assert [d for d in r.diagnostics if "overlap" in d.code], [d.code for d in r.diagnostics]


def test_the_notch_follows_the_shell_laid_along_x_and_turned():
    """The engine's lower shells lie along +x, turned 180deg: the notch cut with the same at, turn and axis takes
    the tang, so the pair does not overlap."""
    spec = mech.BearingShellSpec(50 * mm, 20 * mm, 2 * mm, tang=True)

    class Cap(Part):
        process = "cnc"
        material = "grey_iron"

        def build(self):
            self.body = Box(20 * mm, 90 * mm, 90 * mm)
            self.bore = Holes(54 * mm).through(self.body.right)
            mech.tang_notch(self, "notch", spec, at=(-10 * mm, 0 * mm, 45 * mm), turn=180 * deg, axis="+x")

    class Pair(Assembly):
        def build(self):
            self.cap = Cap()
            self.shell = mech.BearingShell(spec).at(-10 * mm, 0 * mm, 45 * mm, turn=180 * deg, axis="+x")

    r = build(Pair(), checks=False)
    assert not [d for d in r.diagnostics if "overlap" in d.code or (d.level == "error" and not d.suppressed_reason)], \
        [(d.code, d.message) for d in r.diagnostics]


def test_the_bom_lists_the_grades():
    from aicad.kernel.fab_bom import bom_rows

    r = build(Main())
    rows, _ = bom_rows(r, r.profile)
    notes = {row.designation: row.note for row in rows}
    shell = next(n for d, n in notes.items() if d.startswith("half shell"))
    assert shell == "graded: walls in 3 grades: 1 -0.014/-0.016, 2 -0.012/-0.014, 3 -0.01/-0.012"
    crank = next(row.note for row in rows if "crank" in row.used_on)
    assert crank == "graded: main 0/-0.009 in 3 grades: 1 -0.006/-0.009, 2 -0.003/-0.006, 3 0/-0.003"


def test_a_graded_fit_on_a_face_ref_names_its_feature_in_the_bom_note():
    """Review fix: `Part.fit` on a face ref (`self.c.side`) graded: the BOM's note names the feature and its face."""
    from aicad import Cylinder, Part, build, mm

    class Pin(Part):
        def build(self):
            self.c = Cylinder(10 * mm, 20 * mm)
            self.fit(self.c.side, "h6", grades=3)

    assert build(Pin(), checks=False).built.part.graded_note() == "graded: c.side h6 in 3 grades"


def test_a_graded_bore_callout_says_its_grades():
    from aicad.drawing import callouts
    from aicad.fab.tables import HoleCall

    text, gaps = callouts.hole_text(HoleCall("bore", "bore", 45.0, None, fit="H4", grades=3))
    assert text == "⌀45 H4 (+0.007/0) 3 GRADES THRU" and gaps == []
