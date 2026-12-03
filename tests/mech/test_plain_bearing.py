"""Plain bearings (`aicad.kits.mech.plain_bearing`): half shells and thrust washers as bought parts, a journal in its
shells in a housing bore checked for its oil clearance (ISO 286 limits and the walls'), crush, specific load and least
film (Sommerfeld's number, the short bearing), and a shaft's end float over its thrust washers."""
import math

import pytest

from aicad import Assembly, Box, Cylinder, Holes, Part, Tolerance, build, mm
from aicad.core.units import MPa, N, bar, deg, rpm, um
from aicad.kits import mech
from aicad.kits.mech import plain_bearing as P
from aicad.kits.mech.mech_materials import LININGS
from aicad.materials import value

# a 50mm journal 25mm wide; walls 2mm made 0.013 to 0.015 under (the oil clearance), crush 0.05mm
MAIN = mech.BearingShellSpec(50 * mm, 25 * mm, 2 * mm, wall_tol=Tolerance(-0.013 * mm, -0.015 * mm), crush=0.05 * mm,
                      lining="alsn20", groove=4 * mm, oil_hole=5 * mm)
GROUND = Tolerance.shaft(0 * mm, -0.006 * mm)  # a ground journal's deviations


# --- the textbook film ---------------------------------------------------------------------------------------------

def test_sommerfeld_and_the_least_film_by_hand():
    """A 50mm journal 25mm long (L/D 0.5), 0.05mm diametral clearance (c 0.025mm), 3000rpm, 5000N, 0.02 Pa s (about
    SAE 30 at 80C): P = 5000 / (50 x 25) = 4MPa; S = (25/0.025)^2 x 0.02 x 50 / 4e6 = 0.25. The short bearing at
    e 0.6: (1 - 0.36)^2 / (pi 0.6 sqrt(pi^2 0.64 + 16 x 0.36)) / 0.5^2 = 0.4096 / 6.5505 / 0.25 = 0.2501, so e is
    0.600 and h_min = 0.025 x 0.4 = 0.010mm."""
    f = P.film(50.0, 25.0, 0.05, 0.02, 3000.0, 5000.0)
    assert f.s == pytest.approx(0.25, rel=1e-12)
    hand = 0.4096 / (math.pi * 0.6 * math.sqrt(math.pi ** 2 * 0.64 + 16 * 0.36)) / 0.25
    assert hand == pytest.approx(0.2501, abs=1e-4)
    assert f.e == pytest.approx(0.6, abs=5e-4)
    assert f.h_min == pytest.approx(0.010, abs=2e-5)
    assert P.short_bearing_s(f.e, 0.5) == pytest.approx(0.25, rel=1e-9)


def test_sae_30_at_80c_is_about_17_mpa_s():
    """Walther's line through SAE 30's 100 and 11 cSt: 19.3 cSt at 80C, x 0.844 g/cm3 = 16.3 mPa s (Shigley's chart
    reads about 2.5 µreyn, 17 mPa s)."""
    oil = mech.OILS["SAE 30"]
    assert oil.kinematic(40) == pytest.approx(100.0, rel=1e-9)
    assert oil.kinematic(100) == pytest.approx(11.0, rel=1e-9)
    assert oil.kinematic(80) == pytest.approx(19.3, abs=0.1)
    assert 0.014 < oil.viscosity(80) < 0.019


def test_trumpler():
    assert P.trumpler(50.0) == pytest.approx(0.00708)


def test_linings_are_materials_with_a_bearing_pressure():
    for name, p in (("alsn20", 35.0), ("cupb24sn4", 60.0), ("snsb8cu4", 15.0)):
        found = value(name, "bearing_pressure")
        assert found.number == p and found.source is LININGS
        assert value(name, "density").number > 0


# --- the bearing's checks ------------------------------------------------------------------------------------------

def _bearing(**kw):
    args = {"journal": GROUND, "housing": "H5", "load": 5000 * N, "speed": 3000 * rpm, "oil": "SAE 30", "oil_temp": 80}
    args.update(kw)
    return mech.PlainBearing(MAIN, **args)


def test_the_clearance_comes_from_the_limits_and_the_walls():
    b = _bearing()
    # H5 at 54: +0.013/0; the walls -0.013/-0.015 each; the journal 0/-0.006
    assert b.clearance_range == pytest.approx((0.026, 0.013 + 0.030 + 0.006))
    # crush: 0.05 less pi/2 x the bore's deviation
    assert b.crush_range == pytest.approx((0.05 - math.pi / 2 * 0.013, 0.05), abs=1e-6)
    assert b.specific_load == pytest.approx(4.0)
    checks = {c.name: c for c in b.checks()}
    assert list(checks) == ["bearing 50 x 25: oil clearance", "bearing 50 x 25: crush", "bearing 50 x 25: specific load",
                            "bearing 50 x 25: oil film"]
    assert all(c.ok for c in checks.values()), [c.measured for c in checks.values()]
    film = checks["bearing 50 x 25: oil film"]
    assert "Ocvirk" in film.note and "SAE 30 at 80C" in film.note


def test_an_iso_class_journal_reads_its_limits():
    b = _bearing(journal="g5")  # g5 at 50: -0.009/-0.020
    assert b.clearance_range == pytest.approx((0.026 + 0.009, 0.013 + 0.030 + 0.020))
    assert "g5 (-0.009/-0.02)" in next(b.checks()).note


def test_a_too_tight_journal_fails_naming_the_fix():
    c = next(_bearing(journal="k5").checks())  # k5 at 50: +0.013/+0.002
    assert not c.ok
    assert c.measured == "0.013 to 0.041mm" and c.expected.startswith("0.025 to 0.05mm")
    assert "a looser journal or bore class, or thinner walls" in c.fix


def test_the_film_check_reads_the_worse_end_and_fails_under_min_film():
    b = _bearing(min_film=20 * um)
    (film,) = [c for c in b.checks() if c.name.endswith("oil film")]
    assert not film.ok and "a more viscous oil" in film.fix
    worst = min(b.film(lo).h_min for lo in b.clearance_range)
    assert film.measured == f"{P.num(worst * 1000, 2)}µm"


def test_an_overloaded_lining_fails():
    b = _bearing(load=50000 * N)
    (p,) = [c for c in b.checks() if c.name.endswith("specific load")]
    assert not p.ok and p.measured == "40MPa" and "35MPa" in p.expected
    assert _bearing(load=50000 * N, allowable=45 * MPa).specific_load == pytest.approx(40.0)


def test_a_viscosity_instead_of_an_oil():
    b = mech.PlainBearing(MAIN, journal=GROUND, housing="H5", load=5000 * N, speed=3000 * rpm, viscosity=0.02)
    assert b.film(0.05).s == pytest.approx(0.25)


@pytest.mark.parametrize("kw, words", [
    ({"oil": None}, "oil= (a mech.Oil"),
    ({"viscosity": 0.02}, "one of them"),
    ({"oil_temp": None}, "needs oil_temp="),
    ({"oil": "castor"}, "PlainBearing oil is a mech.Oil"),
    ({"oil_temp": 400}, "a temperature in C"),
    ({"journal": "H5"}, "a shaft's class"),
    ({"housing": "g5"}, "a hole's class"),
    ({"journal": "cd7"}, "PlainBearing journal"),
    ({"journal": (-0.02 * mm, 0 * mm)}, "a Tolerance (Tolerance.shaft"),
    ({"journal": Tolerance.hole(0 * mm, -0.02 * mm)}, "a shaft's tolerance, got Tolerance.hole"),
    ({"journal": 5}, "an ISO 286 class"),
    ({"load": 0 * N}, "load and speed are over 0"),
    ({"speed": 5 * mm}, "angular speed"),
    ({"clearance": (0.001, 0.0005)}, "least first"),
])
def test_refusals(kw, words):
    with pytest.raises(Exception) as err:
        _bearing(**kw)
    assert words in str(err.value)
    assert "test_plain_bearing.py" in (getattr(err.value, "source", None) or "")


@pytest.mark.parametrize("kw, words", [
    ({"wall": 20 * mm}, "a quarter of its bore"),
    ({"lining": "pla"}, "a material with a bearing_pressure"),
    ({"groove": 20 * mm}, "under half its width"),
    ({"tang": "yes"}, "True or False"),
    ({"wall_tol": Tolerance(0 * mm, -2 * mm)}, "over half of the"),
    ({"wall_tol": (0 * mm, -0.02 * mm)}, "wall_tol is a Tolerance"),
    ({"wall_grades": 1}, "a whole number 2 to 9"),
    ({"oil_hole_at": 30 * deg}, "give oil_hole= too"),
    ({"oil_hole": 5 * mm, "oil_hole_at": 84 * deg}, "runs past its half"),
    ({"crush": -0.1 * mm}, "0 or more"),
])
def test_shell_refusals(kw, words):
    args = {"d": 50 * mm, "width": 25 * mm, "wall": 2 * mm}
    args.update(kw)
    with pytest.raises(P.PlainBearingError) as err:
        mech.BearingShellSpec(args.pop("d"), args.pop("width"), args.pop("wall"), **args)
    assert words in err.value.message


def test_a_pair_that_differs_past_groove_hole_and_tang_is_refused():
    other = mech.BearingShellSpec(50 * mm, 25 * mm, 2.5 * mm)
    with pytest.raises(P.PlainBearingError, match="differ past their groove"):
        mech.PlainBearing((MAIN, other), journal=GROUND, housing="H5", load=1 * N, speed=1 * rpm, viscosity=0.02)
    mech.PlainBearing((MAIN, MAIN.plain()), journal=GROUND, housing="H5", load=1 * N, speed=1 * rpm, viscosity=0.02)


# --- end float -----------------------------------------------------------------------------------------------------

WASHER = mech.ThrustSpec(60 * mm, 80 * mm, 2.5 * mm, thickness_tol=Tolerance(-0.01 * mm, -0.05 * mm))


def test_end_float_is_the_worst_case_stack():
    # the crank's thrust journal 30 +0.05/0 between its faces, the block's web 24.95 0/-0.05, a washer each side
    ef = mech.EndFloat((30 * mm, Tolerance(0.05 * mm, 0 * mm)), [(24.95 * mm, Tolerance(0 * mm, -0.05 * mm)), WASHER, WASHER])
    assert ef.range == pytest.approx((30 - (24.95 + 2 * 2.49), 30.05 - (24.9 + 2 * 2.45)))
    (c,) = ef.checks()
    assert c.ok and c.name == "end float" and "worst case" in c.note
    tight = mech.EndFloat((30 * mm, 0.02 * mm), [(25 * mm, "h9"), WASHER, WASHER])
    (c,) = tight.checks()
    assert not c.ok and "thinner washers" in c.fix


def test_end_float_refusals():
    with pytest.raises(P.PlainBearingError, match="a list of what sits"):
        mech.EndFloat((30 * mm, 0.02 * mm), [])
    with pytest.raises(P.PlainBearingError, match="a mech.ThrustWasher"):
        mech.EndFloat((30 * mm, 0.02 * mm), [3])
    with pytest.raises(P.PlainBearingError, match="least < most"):
        mech.EndFloat((30 * mm, 0.02 * mm), [WASHER], band=(0.3 * mm, 0.1 * mm))
    with pytest.raises(P.PlainBearingError, match="under its outer"):
        mech.ThrustSpec(80 * mm, 60 * mm, 2 * mm)


# --- the parts in an assembly --------------------------------------------------------------------------------------

class Journal(Part):
    process = "turn"
    material = "steel"
    cls = "h5"

    def build(self):
        self.main = Cylinder(25 * mm, 40 * mm).at(0 * mm, 0 * mm, -7.5 * mm)
        self.fit(self.main, self.cls)


class Housing(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(90 * mm, 90 * mm, 25 * mm)
        self.bore = Holes(54 * mm).through(self.body.top)
        self.fit(self.bore, "H5")


class Rig(Assembly):
    journal_kind = Journal

    def build(self):
        self.journal = self.journal_kind()
        self.housing = Housing()
        self.upper = mech.BearingShell(MAIN)
        self.lower = mech.BearingShell(MAIN.plain()).at(0 * mm, 0 * mm, 0 * mm, turn=180 * deg)

    def checks(self):
        yield from mech.PlainBearing((self.upper, self.lower), journal=(self.journal, self.journal.main),
                                     housing=(self.housing, self.housing.bore), load=5000 * N, speed=3000 * rpm,
                                     oil="SAE 30", oil_temp=80, clearance=(0.0005, 0.0011), name="main").checks()


class TightJournal(Journal):
    cls = "n5"


class TightRig(Rig):
    journal_kind = TightJournal


def _named(result, prefix):
    return {c.name: c for c in result.checks if c.name.startswith(prefix)}


def test_an_assembly_reads_the_declared_fits_and_passes():
    r = build(Rig())
    checks = _named(r, "main")
    assert len(checks) == 4
    assert all(c.passed for c in checks.values()), {n: c.message for n, c in checks.items()}
    # h5 at 50 (0/-0.011): 0.026 to 0.054
    assert "h5 (0/-0.011)" in checks["main: oil clearance"].message
    assert "H5 (+0.013/0)" in checks["main: oil clearance"].message


def test_a_too_tight_journal_fails_in_the_assembly_with_a_clear_message():
    r = build(TightRig())
    c = _named(r, "main")["main: oil clearance"]
    assert not c.passed
    # n5 at 50: +0.028/+0.017, so the least clearance is 0.026 - 0.028 = -0.002: never clear
    assert "-0.002 to 0.026mm" in c.message and "0.025 to 0.055mm" in c.message
    assert "a looser journal or bore class, or thinner walls" in c.message
    film = _named(r, "main")["main: oil film"]
    assert not film.passed and "does not clear its shells" in film.message


def test_shells_are_half_rings_with_their_features_and_bom_rows():
    from aicad.kernel.measure_expr import measure

    r = build(mech.BearingShell(mech.BearingShellSpec(50 * mm, 25 * mm, 2 * mm, tang=True)), checks=False)
    bbox = measure(r, f"bbox({r.built.part.path})")["value"]
    lo, hi = ([v["value"] for v in bbox[k]] for k in ("min", "max"))
    assert lo[1] == pytest.approx(0.0, abs=1e-6) and hi[1] == pytest.approx(27.0, abs=1e-6)  # +y half
    assert lo[0] == pytest.approx(-27.0, abs=1e-6) and hi[0] > 27.0  # the tang past the back at +x
    assert hi[2] == pytest.approx(25.0, abs=1e-6)
    plain = build(mech.BearingShell(mech.BearingShellSpec(50 * mm, 25 * mm, 2 * mm)), checks=False)
    volume = measure(plain, f"volume({plain.built.part.path})")["value"]["value"]
    assert volume == pytest.approx(math.pi / 2 * (27 ** 2 - 25 ** 2) * 25, rel=1e-6)
    grooved = build(mech.BearingShell(MAIN), checks=False)
    assert measure(grooved, f"volume({grooved.built.part.path})")["value"]["value"] < volume
    assert "half shell 50 x 25 x 2, alsn20 lining, grooved, oil hole" in mech.BearingShell(MAIN).designation


def test_a_thrust_washer_is_a_half_ring():
    from aicad.kernel.measure_expr import measure

    r = build(mech.ThrustWasher(WASHER), checks=False)
    volume = measure(r, f"volume({r.built.part.path})")["value"]["value"]
    assert volume == pytest.approx(math.pi / 2 * (40 ** 2 - 30 ** 2) * 2.5, rel=1e-6)
    assert "thrust washer 60/80 x 2.5" in mech.ThrustWasher(WASHER).designation


def test_a_shell_part_takes_only_a_spec():
    from aicad.core.part import ParamError

    with pytest.raises(ParamError, match="expected a BearingShellSpec"):
        mech.BearingShell(WASHER)
    with pytest.raises(ParamError, match="expected a ThrustSpec"):
        mech.ThrustWasher(MAIN)


def test_a_groove_in_both_shells_splits_the_bearing_into_two_lands():
    """Both shells grooved 4mm in a 25mm bearing: two 10.5mm lands, half the load each; the specific load reads the
    21mm of land, the film one land at half the load (the short bearing's capacity goes as L cubed)."""
    both = mech.PlainBearing((MAIN, MAIN), journal=GROUND, housing="H5", load=5000 * N, speed=3000 * rpm,
                             viscosity=0.02)
    one = mech.PlainBearing((MAIN, MAIN.plain()), journal=GROUND, housing="H5", load=5000 * N, speed=3000 * rpm,
                            viscosity=0.02)
    assert (both.lands, both.land) == (2, pytest.approx(10.5)) and (one.lands, one.land) == (1, 25.0)
    assert both.specific_load == pytest.approx(5000 / (50 * 21))
    c = 0.05
    assert both.film(c).h_min == pytest.approx(P.film(50.0, 10.5, c, 0.02, 3000.0, 2500.0).h_min)
    assert both.film(c).h_min < one.film(c).h_min
    (p,) = [x for x in both.checks() if x.name.endswith("specific load")]
    assert "two 10.5mm lands" in p.note


def test_a_spread_wider_than_the_band_asks_for_tighter_classes():
    b = mech.PlainBearing(MAIN.plain(), journal=Tolerance.shaft(0.01 * mm, -0.03 * mm), housing=Tolerance.hole(0.03 * mm, 0 * mm), load=5000 * N,
                          speed=3000 * rpm, viscosity=0.02)
    c = next(b.checks())
    lo, hi = b.clearance_range
    assert not c.ok and lo < 0.025 and hi > 0.05
    assert "tighter tolerance classes" in c.fix


# --- #59.4: side flow ------------------------------------------------------------------------------------------------

def _fed(groove=None, width=25.0):
    shell = mech.BearingShellSpec(50 * mm, width * mm, 2 * mm, wall_tol=Tolerance(-0.010 * mm, -0.015 * mm),
                                  groove=None if groove is None else groove * mm)
    return mech.PlainBearing((shell, shell), journal="g5", housing="H6", load=10000 * N, speed=3000 * rpm,
                             viscosity=0.01)


def test_side_flow_is_shigleys_closed_form():
    b = _fed()
    c = b.clearance_range[1]
    e = b.film(c).e
    r, cr, land = 25.0, c / 2, 12.5  # a hole or half groove: the full groove of no width, the upper bound
    q = math.pi * 3e5 * (r / 1000) * (cr / 1000) ** 3 * (1 + 1.5 * e * e) / (3 * 0.01 * land / 1000) * 60000
    assert b.side_flow(3 * bar) == pytest.approx(q, rel=1e-9)
    assert mech.side_flow(r, cr, land, 3.0, 0.01, e) == pytest.approx(q, rel=1e-9)


def test_a_groove_shortens_the_lands_and_raises_the_flow():
    plain, grooved = _fed(), _fed(groove=5.0)
    assert grooved.side_flow(3 * bar, plain.clearance_range[1]) > plain.side_flow(3 * bar)


def test_side_flow_refuses_no_pressure():
    with pytest.raises(mech.PlainBearingError):
        _fed().side_flow(0 * bar)
    with pytest.raises(Exception):
        _fed().side_flow(3.0)
