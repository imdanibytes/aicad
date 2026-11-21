"""Bearing bores (D1 Task 5, spec §2, §9.2): hole.bore takes linear bearings and aicad.parts' ball bearings; press
is the FDM bore table's 0.1mm; shoulder= leaves a retaining lip at the far end, which brings its under-seat check."""
import pytest

from aicad import BEARING_608, Cylinder, Holes, Part, build, hole, min_wall, mm
from aicad.hole import HoleError
from aicad.kits.mech import LM8UU, LinearBearing, ball_bearing
from aicad.profile import Profile

FDM = Profile(process="fdm")


def sizes(spec, process="fdm"):
    return [(s.shape, round(s.d, 6), None if s.length is None else round(s.length, 6), s.role)
            for s in spec.resolve(process, FDM if process == "fdm" else Profile()).segments]


def test_an_lm8uu_press_bore():
    assert sizes(hole.bore(LM8UU, fit="press")) == [("circle", 15.1, None, "wall")]
    assert sizes(hole.bore(LinearBearing("LM8UU"), fit="press")) == [("circle", 15.1, None, "wall")]
    assert sizes(hole.bore(LM8UU, fit="press"), "cnc") == [("circle", 15.0, None, "wall")]


def test_a_shoulder_leaves_a_lip():
    spec = hole.bore(LM8UU, fit="press", shoulder=True)
    assert sizes(spec) == [("circle", 15.1, 24.0, "seat"), ("circle", 11.7, None, "wall")]  # lip 11.5 typical + 0.2
    assert [c.kind for c in spec.checks] == ["under seat"] and str(spec) == 'hole.bore(LM8UU, fit="press", shoulder=True)'
    assert sizes(hole.bore(ball_bearing("608"), fit="press", shoulder=True)) == [
        ("circle", 22.1, 7.0, "seat"), ("circle", 20.2, None, "wall")]  # NSK's Da max 20.0 + [fits] hole
    assert sizes(hole.bore(BEARING_608, fit="press", shoulder=True))[1] == ("circle", 20.2, None, "wall")
    assert sizes(hole.bore(LM8UU, fit="press", shoulder=12 * mm))[1] == ("circle", 12.2, None, "wall")


def test_a_bearing_of_your_own_takes_plain_shoulders_labelled_as_given():
    """Probe FINDINGS quick fix 9 (the orrery's 6806): `BallBearingSpec(..., shaft_shoulder=33*mm)` crashed in
    hole.bore(shoulder=True) with "'Quantity' object has no attribute 'source'". Plain lengths are labelled given (a
    typical Source titled with your source= text), as a CableSpec's are; a sourced one is kept."""
    from aicad.cards import Source, Sourced, sourced
    from aicad.kits.mech import BallBearingSpec

    spec = BallBearingSpec("6806", 30 * mm, 42 * mm, 7 * mm, shaft_shoulder=33 * mm, housing_shoulder=39 * mm,
                           source="NSK's 6806 page")
    for value in (spec.shaft_shoulder, spec.housing_shoulder):
        assert isinstance(value, Sourced) and value.typical and value.source.title == "NSK's 6806 page", value
        assert value.source.where == "given with BallBearingSpec(...)"
    made = hole.bore(spec, fit="press", shoulder=True)
    assert sizes(made) == [("circle", 42.1, 7.0, "seat"), ("circle", 39.2, None, "wall")]
    assert "NSK's 6806 page" in made.segments[1].note, made.segments[1].note
    bare = BallBearingSpec("6806", 30 * mm, 42 * mm, 7 * mm, housing_shoulder=39 * mm)
    assert bare.housing_shoulder.source.title == "your own bearing (no source given)"
    nsk = Source("NSK", "6806 abutment table", "maker")
    kept = BallBearingSpec("6806", 30 * mm, 42 * mm, 7 * mm, housing_shoulder=sourced(39 * mm, nsk))
    assert kept.housing_shoulder.source is nsk


def test_a_bearings_shoulder_that_is_not_a_length_is_refused_naming_the_field():
    from aicad.kits.mech import BallBearingSpec
    from aicad.parts import PartError

    with pytest.raises(PartError) as exc:
        BallBearingSpec("6806", 30 * mm, 42 * mm, 7 * mm, housing_shoulder=39)
    assert "housing_shoulder" in exc.value.message and "39*mm" in exc.value.message, exc.value.message


@pytest.mark.parametrize("call, words", [
    (lambda: hole.bore(8 * mm, shoulder=True), "shoulder= is for a bearing"),
    (lambda: hole.bore(LM8UU, shoulder=16 * mm), "between the bore (8mm) and the outside (15mm)"),
    (lambda: hole.bore(LM8UU, shoulder="yes"), "shoulder= is True or a lip's diameter"),
])
def test_shoulder_refusals(call, words):
    with pytest.raises(HoleError) as exc:
        call()
    assert exc.value.code == "bad-hole" and words in exc.value.message, exc.value.message


class Housing(Part):
    """A Ø25 printed housing, `height` tall, an LM8UU pressed in from the top with a lip at the bottom."""

    process = "fdm"
    height = 26 * mm

    def build(self):
        self.body = Cylinder(12.5 * mm, self.height)
        self.pocket = Holes(hole.bore(LM8UU, fit="press", shoulder=True)).through(self.body.top)

    def checks(self):
        yield min_wall()


@pytest.fixture(scope="module")
def housings():
    return {h: build(type("H", (Housing,), {"height": h * mm})(), FDM) for h in (26, 24.5)}


def test_an_lm8uu_pocket_with_a_shoulder_holds_its_wall_check(housings):
    """Spec §9.2: an LM8UU press pocket with a shoulder builds and holds its wall check."""
    result = housings[26]
    assert result.ok and all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]
    under = next(c for c in result.checks if c.name == "pocket: under seat")
    assert "under seat 2mm" in under.message


def test_a_lip_thinner_than_min_wall_fails(housings):
    under = next(c for c in housings[24.5].checks if c.name == "pocket: under seat")
    assert under.status == "fail" and "0.5mm" in under.message


def test_fit_takes_a_linear_bearing_s_od():
    from aicad import fit

    assert fit(LM8UU, "press", FDM).value == pytest.approx(14.9)
    assert fit(LinearBearing("LM8UU"), "press", FDM).value == pytest.approx(14.9)


def test_a_shielded_688_takes_its_shielded_lip():
    """NSK's Da max is 14.4 open and 14.2 shielded; B688ZZ (5mm wide) is told apart from the open 688 by its name."""
    from aicad.kits.mech import BallBearing
    from aicad.kits.mech.catalogue.data import B688, B688ZZ, F688ZZ

    assert sizes(hole.bore(B688ZZ, fit="press", shoulder=True)) == [
        ("circle", 16.1, 5.0, "seat"), ("circle", 14.4, None, "wall")]  # 14.2 + 0.2
    assert sizes(hole.bore(BallBearing("688ZZ"), fit="press", shoulder=True))[1][1] == 14.4
    assert sizes(hole.bore(F688ZZ, fit="press", shoulder=True))[1][1] == 14.4
    assert sizes(hole.bore(B688, fit="press", shoulder=True))[1][1] == 14.6  # 14.4 + 0.2


def test_the_lip_says_which_bearing_it_is_sized_for():
    text = hole.bore(ball_bearing("608"), fit="press", shoulder=True).explain(process="fdm")
    assert "the open bearing's" in text and "shoulder=" in text and "[fits] hole" in text
    assert "shielded" in hole.bore(ball_bearing("688ZZ"), fit="press", shoulder=True).explain(process="fdm")


def test_a_flanged_bearing_takes_its_round_twin_s_lip():
    from aicad.kits.mech.catalogue.data import F608
    assert sizes(hole.bore(F608, fit="press", shoulder=True))[1] == ("circle", 20.2, None, "wall")


def test_a_catalog_bearing_with_no_twin_asks_for_a_lip():
    from aicad import Bearing

    six_thousand = Bearing(name="6000", bore=10 * mm, od=26 * mm, width=8 * mm)
    with pytest.raises(HoleError) as exc:
        hole.bore(six_thousand, shoulder=True)
    assert exc.value.code == "bad-hole" and "shoulder=20*mm" in exc.value.message
    assert sizes(hole.bore(six_thousand, fit="press", shoulder=20 * mm))[1] == ("circle", 20.2, None, "wall")


def test_a_shielded_catalog_688_finds_its_twin():
    from aicad import Bearing

    shielded = Bearing(name="688ZZ", bore=8 * mm, od=16 * mm, width=5 * mm)
    assert sizes(hole.bore(shielded, fit="press", shoulder=True))[1][1] == 14.4


def test_an_unknown_item_reports_itself_before_the_shoulder():
    from aicad.catalog import CatalogError

    with pytest.raises(CatalogError, match="expected a shaft"):
        hole.bore("junk", shoulder=True)


def test_fit_s_error_names_linear_bearings():
    from aicad import fit
    from aicad.catalog import CatalogError

    with pytest.raises(CatalogError, match="LM8UU"):
        fit("junk", "press")
