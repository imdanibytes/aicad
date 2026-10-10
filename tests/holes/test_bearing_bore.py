"""Bearing bores (D1 Task 5, spec §2, §9.2): hole.bore takes linear bearings and aicad.parts' ball bearings; press
is the FDM bore table's 0.1mm; shoulder= leaves a retaining lip at the far end, which brings its under-seat check."""
import pytest

from aicad import BEARING_608, Cylinder, Holes, Part, build, hole, min_wall, mm
from aicad.hole import HoleError
from aicad.parts import LM8UU, LinearBearing, ball_bearing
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
