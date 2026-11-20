"""Helical and herringbone gears (G2a Task 6, spec §3.1): the normal module, the transverse quantities (20deg at
20deg -> 21.17deg), a helical pair's centre distance, the refusals (a wrong hand is refused naming the fix), the
twist, built pairs that mesh, the FDM helix-angle note; a spur GearSpec unchanged."""
import math

import pytest

from aicad import Angle, Assembly, Sketch, build, deg, mm, no_interference
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_valid, solids_of
from aicad.kernel.measure_expr import measure
from aicad.kits import mech
from aicad.kits.mech import GearError
from aicad.profile import Profile, using

A = mech.GearSpec(20, 1.5 * mm, helix_angle=20 * deg, hand="right")
B = mech.GearSpec(40, 1.5 * mm, helix_angle=20 * deg, hand="left")


def test_the_transverse_quantities():
    assert A.transverse_pressure_angle.value == pytest.approx(21.17283, abs=1e-5)  # spec §7.1
    assert A.transverse_module.value == pytest.approx(1.5 / math.cos(math.radians(20)), rel=1e-12)
    assert A.pitch_d.value == pytest.approx(20 * 1.5 / math.cos(math.radians(20)), rel=1e-12)  # z·mn/cosβ
    assert A.tip_d.value == pytest.approx(A.pitch_d.value + 2 * 1.5, rel=1e-12)  # unshifted: + 2·mn
    assert A.shift == 0.0  # 20 teeth at αt 21.17deg do not undercut (limit -0.388)
    assert A.label == "20T m1.5mm 20deg right" and mech.GearSpec(20, 1.5 * mm).label == "20T m1.5mm"


def test_a_helical_pairs_centre_distance_uses_the_transverse_module():
    m = mech.Mesh(A, B)
    assert m.centre_distance.value == pytest.approx(47.888000, abs=1e-6)  # mn(z1+z2)/(2cosβ), unshifted
    assert m.working_pressure_angle.value == pytest.approx(21.17283, abs=1e-5)
    at = math.radians(A.transverse_pressure_angle.value)
    bb = math.atan(math.tan(math.radians(20)) * math.cos(at))
    assert m.flank_gap.value == pytest.approx(0.1 * math.cos(at) * math.cos(bb), rel=1e-12)


@pytest.mark.parametrize("b, words", [
    (mech.GearSpec(40, 1.5 * mm, helix_angle=20 * deg, hand="right"),
     "20T m1.5mm 20deg right and 40T m1.5mm 20deg right are both right-handed: on parallel shafts their hands are "
     "opposite: b needs hand='left'"),
    (mech.GearSpec(40, 1.5 * mm, helix_angle=15 * deg, hand="left"), "give both helix_angle=20deg"),
    (mech.GearSpec(40, 1.5 * mm), "give both helix_angle=20deg"),
    (mech.GearSpec(40, 1.5 * mm, helix_angle=20 * deg, hand="left", herringbone=True),
     "20T m1.5mm 20deg right and 40T m1.5mm 20deg left herringbone: a herringbone meshes only with a herringbone: "
     "give both herringbone=True, or neither"),
])
def test_a_mismatched_pair_is_refused_with_the_fix(b, words):
    with pytest.raises(GearError) as exc:
        mech.Mesh(A, b)
    assert exc.value.code == "bad-gear" and words in exc.value.message, exc.value.message


@pytest.mark.parametrize("kwargs, words", [
    (dict(helix_angle=46 * deg), "helix_angle must be 0deg to 45deg"),
    (dict(helix_angle=20 * deg, hand="up"), 'hand is "right" or "left"'),
    (dict(herringbone=True), "a herringbone needs a helix angle"),
    (dict(helix_angle=20 * deg, internal=True), "a helical ring is not supported yet"),
    (dict(helix_angle=20 * deg, herringbone=1), "herringbone must be True or False, got 1"),
])
def test_bad_helical_specs_are_bad_gear(kwargs, words):
    with pytest.raises(GearError) as exc:
        mech.GearSpec(40, 1.5 * mm, **kwargs)
    assert words in exc.value.message, exc.value.message


def test_a_helix_angle_that_is_not_an_angle_is_refused():
    with pytest.raises(Exception) as exc:
        mech.GearSpec(40, 1.5 * mm, helix_angle=20)
    assert "GearSpec helix_angle" in exc.value.message and exc.value.source.startswith(__file__), exc.value.message


def test_the_twist_follows_the_hand():
    assert A.twist(8 * mm).value == pytest.approx(10.451366, abs=1e-6)
    assert B.twist(8 * mm).value == pytest.approx(-8 * math.tan(math.radians(20)) / (B.pitch_d.value / 2)
                                                  * 180 / math.pi, abs=1e-9)
    assert mech.GearSpec(20, 1.5 * mm).twist(8 * mm).value == 0


class Pair(Assembly):
    turn: Angle = 0 * deg  # a's turn, pose_b's angle_a

    def build(self):
        m = mech.Mesh(A, B)
        self.a = mech.SpurGear(A, 8 * mm).at(0 * mm, 0 * mm, turn=self.turn)
        self.b = mech.SpurGear(B, 8 * mm).at(m.pose_b(angle_a=self.turn, at=37 * deg))

    def checks(self):
        yield mech.meshes_ok(self.a, self.b, mech.Mesh(A, B))


@pytest.mark.parametrize("turn", [0 * deg, 9 * deg])
def test_a_built_helical_pair_meshes(turn):
    result = build(Pair(turn=turn))
    assert result.ok, str(result)
    [check] = [c for c in result.checks if c.name.startswith("meshes")]
    assert check.status == "pass", check.message


HA = mech.GearSpec(20, 1.5 * mm, helix_angle=30 * deg, hand="right", herringbone=True)
HB = mech.GearSpec(40, 1.5 * mm, helix_angle=30 * deg, hand="left", herringbone=True)


class Herringbones(Assembly):
    turn: Angle = 3 * deg  # a's turn, pose_b's angle_a

    def build(self):
        m = mech.Mesh(HA, HB)
        self.a = mech.SpurGear(HA, 10 * mm).at(0 * mm, 0 * mm, turn=self.turn)  # a turned as pose_b's angle_a says
        self.b = mech.SpurGear(HB, 10 * mm).at(m.pose_b(angle_a=self.turn))

    def checks(self):
        yield mech.meshes_ok(self.a, self.b, mech.Mesh(HA, HB))
        yield no_interference(self.a, self.b)


def test_a_herringbone_pair_builds_as_one_extrude_and_meshes():
    result = build(Herringbones())
    assert result.ok, str(result)
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]
    a = result.tree["children"][0]
    # one Extrude(herringbone=True) (Task 1: the lower half swept, mirrored and sewn), not two fused halves
    assert [f["name"] for f in a["features"]] == ["teeth"]
    built = evaluate(Herringbones()).children["a"]
    assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1


def test_a_herringbone_pair_meshes_at_another_phase():
    result = build(Herringbones(turn=-7 * deg))
    assert result.ok and all(c.status == "pass" for c in result.checks), str(result)


SPECS = {"spur": mech.GearSpec(20, 1.5 * mm), "helical": A, "herringbone": HA}


@pytest.mark.parametrize("kind", SPECS)
def test_a_bore_is_cut_at_turn_0_whatever_the_twist(kind):
    """The bore's frame is the part's own, the untwisted bottom section's that pose_b phases: a D-bore's flat faces
    +y and an off-axis bore sits on +x, on a spur, a helical and a herringbone gear alike (G2a Task 6 fix round 1)."""
    spec = SPECS[kind]

    class Bored(Assembly):
        def build(self):
            self.d = mech.SpurGear(spec, 8 * mm, bore=Sketch.d_shape(5 * mm, 4.5 * mm))
            self.off = mech.SpurGear(spec, 8 * mm, bore=Sketch.circle(1 * mm).at(5 * mm, 0 * mm)).at(60 * mm, 0 * mm)

    result = build(Bored())
    assert result.ok, str(result)
    flat = measure(result, "bbox(bored.d.hole.side[flat])")["value"]  # the flat at y 2mm, x -1.5 to 1.5mm
    assert [flat["min"][1]["value"], flat["max"][1]["value"]] == pytest.approx([2.0, 2.0], abs=1e-3), flat
    assert [flat["min"][0]["value"], flat["max"][0]["value"]] == pytest.approx([-1.5, 1.5], abs=1e-3), flat
    off = measure(result, "bbox(bored.off.hole.side)")["value"]  # x 4 to 6mm, y -1 to 1mm about the gear at x 60
    assert [off["min"][0]["value"], off["max"][0]["value"]] == pytest.approx([64.0, 66.0], abs=1e-3), off
    assert [off["min"][1]["value"], off["max"][1]["value"]] == pytest.approx([-1.0, 1.0], abs=1e-3), off


def test_a_gear_twisting_over_360deg_is_refused_at_its_line():
    steep = mech.GearSpec(10, 1 * mm, helix_angle=45 * deg)
    with pytest.raises(GearError) as exc:
        mech.SpurGear(steep, 50 * mm)
    assert ("10T m1mm 45deg right twists 405.1deg over its 50mm width, more than 360deg: give width <= 44.42mm, or a "
            "smaller helix_angle") in exc.value.message, exc.value.message
    assert exc.value.source.startswith(__file__)
    mech.SpurGear(mech.GearSpec(10, 1 * mm, helix_angle=45 * deg, herringbone=True), 50 * mm)  # 203deg out and back


def test_on_fdm_a_helix_over_30deg_warns_and_a_herringbone_does_not():
    with using(Profile(process="fdm")):
        steep = mech.GearSpec(30, 1.5 * mm, helix_angle=35 * deg)
        [check] = [c for c in steep.checks(process="fdm") if "helix angle" in c.label]
        assert check.ok and check.note.startswith("warning: a 35deg helix")
        [check] = [c for c in mech.GearSpec(30, 1.5 * mm, helix_angle=35 * deg, herringbone=True).checks(process="fdm")
                   if "helix angle" in c.label]
        assert check.ok and check.note is None
        assert not [c for c in mech.GearSpec(30, 1.5 * mm).checks(process="fdm") if "helix angle" in c.label]


def test_a_spur_spec_is_unchanged():
    s = mech.GearSpec(12, 1.5 * mm)
    assert s._t() == (1.5, math.radians(20), s.shift, 1.0, 1.25)
    assert set(s.to_plain()) == {"teeth", "module", "pressure_angle", "shift", "backlash", "backlash_from", "internal",
                                 "addendum", "dedendum", "root_fillet"}
    assert {"helix_angle", "hand", "herringbone"} <= set(A.to_plain())
