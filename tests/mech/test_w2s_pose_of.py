"""W2 (#88): a nested link placed by the state. A sub-assembly holding a slider-crank's rod and slider places them from
`mech.slider_crank`, and one holding a cam follower from `Lobe.reach`, the kit's one copy of each closed form, read
from the parent's param before the parent's motion exists; `linkage-pose` passes at every build angle and still
catches a wrong placement. The engine's `PistonAndRod` and head trains read the same."""
import math
from importlib import import_module
from pathlib import Path

import pytest

from aicad import Angle, Assembly, Length, deg, mm
from aicad.core.graph import ModelError
from aicad.core.units import UnitError
from aicad.kits import mech
from aicad.kits.mech import LinkageError
from tests.mech.cam_rig import AXIS_Z, CURVE, LASH, LOBES, SPRING, Rail, ValveSet
from tests.helpers import example_lib
from tests.mech.test_linkage_any_depth import Bar, Piston

R, L = 40.0, 140.0
ENGINE = Path(__file__).resolve().parents[2] / "examples" / "engine"
ANGLES = (0.0, 37.0, 200.0, 333.3)


class Set(Assembly):
    """The rod and the piston, placed where the crank at `crank_angle` stands them (`mech.slider_crank`); `throw` a
    wrong crank pin (a mis-placed link)."""

    crank_angle: Angle = 0 * deg
    offset: Length = 0 * mm
    throw: Angle = 0 * deg

    def build(self):
        self.rod = Bar(length=L * mm, z0=12 * mm)
        self.piston = Piston(z0=18 * mm)
        rod, piston = mech.slider_crank(self.crank_angle, crank=R * mm, rod=L * mm, along=(1, 0),
                                        offset=self.offset, throw=self.throw)
        for link, (u, v, turn) in ((self.rod, rod), (self.piston, piston)):
            link.at(u * mm, v * mm, 0 * mm, turn=turn * deg)


class Engine(Assembly):
    """Bed, crank and the nested set, built at `crank_angle`; the bore `offset` off the crank's axis."""

    crank_angle: Angle = 0 * deg
    offset: Length = 0 * mm
    wrong: Angle = 0 * deg

    def build(self):
        e = self.offset.value
        self.bed = Bar(length=(R + L + 60) * mm)
        self.crank = Bar(length=R * mm, z0=6 * mm)
        self.set = Set(crank_angle=self.crank_angle, offset=self.offset, throw=self.wrong)
        x0 = R + math.sqrt(L * L - e * e)  # the slider's pin at crank 0: the rod built along +u to it
        self.lk = mech.Linkage(self.bed, [
            mech.LinkPin("main", self.bed, (0, 0), self.crank, (0, 0)),
            mech.LinkPin("big end", self.crank, (R, 0), self.set.rod, (0, 0)),
            mech.LinkPin("gudgeon", self.set.rod, (L, 0), self.set.piston, (0, 0))],
            slides=[mech.LinkSlide("bore", self.set.piston, (0, 0), self.bed, (0, e), along=(1, 0))],
            drive="main", range=(0 * deg, 720 * deg), at=self.crank_angle, name="crank",
            guess={self.set.rod: (R, 0, math.degrees(math.asin(e / L)) * deg), self.set.piston: (x0, e, 0 * deg)})
        u, v, turn = self.lk.pose(self.crank)
        self.crank.at(u * mm, v * mm, 0 * mm, turn=turn * deg)
        self.port("crank_motion", self.lk)


@pytest.mark.parametrize("angle", ANGLES)
@pytest.mark.parametrize("offset", [0.0, 12.0])
def test_a_nested_slider_crank_placed_from_the_kit_passes_linkage_pose(angle, offset):
    engine = Engine(crank_angle=angle * deg, offset=offset * mm).record()
    engine.lk.to((angle + 90) * deg)  # the motion used: its nested links checked (linkage-pose), no error
    rod, piston = mech.slider_crank(angle, crank=R, rod=L, along=(1, 0), offset=offset)
    for got, want in ((engine.lk.pose(engine.set.rod), rod), (engine.lk.pose(engine.set.piston), piston)):
        assert math.dist(got[:2], want[:2]) < 1e-9 and abs((got[2] - want[2] + 180) % 360 - 180) < 1e-9


def test_a_wrong_placement_is_still_caught():
    engine = Engine(crank_angle=37 * deg, wrong=1 * deg).record()
    with pytest.raises(ModelError) as err:
        engine.lk.to(90 * deg)
    assert err.value.code == "linkage-pose"
    assert "engine.set.rod is inside engine.set" in str(err.value) and "Set.build() with self.rod.at(" in \
        str(err.value)


def test_the_engines_cylinders_read_the_kit():
    """`PistonAndRod` places its rod and piston from `mech.slider_crank`: the engine's crank radius and rod, the bore
    along its z (the plane's v), turned onto its x."""
    with example_lib(ENGINE):
        dims, cylinder = import_module("model.dims"), import_module("model.pistons.cylinder")
        for throw in (0.0, 180.0):
            for angle in ANGLES:
                cyl = cylinder.PistonAndRod(throw=throw * deg, crank_angle=angle * deg).record()
                want = mech.slider_crank(angle, crank=dims.CRANK_R, rod=dims.ROD_LEN, throw=throw)
                for link, (u, v, turn) in zip((cyl.rod, cyl.piston), want):
                    at = vars(link)["_placement"]
                    assert (at.offset, at.lift, at.turn) == ((0.0, u), v, turn)


# --- the cam follower ------------------------------------------------------------------------------------------------


class Head(Assembly):
    """The two valve sets where the drive stands them at the shaft's turn `turned` (`Lobe.reach`); `lash` a wrong one."""

    turned: Angle = 0 * deg
    lash: Length = LASH * mm

    def build(self):
        self.valves = [ValveSet(), ValveSet()]
        for lobe, v in zip(LOBES, self.valves):
            v.at(lobe.z + lobe.width / 2, 0 * mm, (AXIS_Z - lobe.reach(self.turned, lash=self.lash)) * mm)
        self.rails = [Rail().at(0 * mm, 22 * mm, 0 * mm), Rail().at(0 * mm, -22 * mm, 0 * mm)]


class CamHead(Assembly):
    turned: Angle = 0 * deg
    lash: Length = LASH * mm

    def build(self):
        self.camshaft = mech.Camshaft(LOBES, d=20 * mm, length=100 * mm)
        self.head = Head(turned=self.turned, lash=self.lash)
        self.cams = mech.CamDrive(self.camshaft, [
            mech.CamFollower(v, i, along="-z", lash=LASH * mm, face=30 * mm, spring=SPRING, installed=37 * mm,
                             rides=self.head.rails) for i, v in enumerate(self.head.valves)],
            axis="+x", origin=(0, 0, AXIS_Z), range=(0 * deg, 360 * deg), at=self.turned)
        self.camshaft.at(0 * mm, 0 * mm, AXIS_Z * mm, turn=(self.cams.at + self.cams.reference) * deg, axis="+x")
        self.port("cams", self.cams)


@pytest.mark.parametrize("angle", (0.0, 45.0, 180.0, 333.3))
def test_a_nested_follower_placed_from_the_lobe_passes_linkage_pose(angle):
    rig = CamHead(turned=angle * deg).record()
    rig.cams.to((angle + 10) % 360 * deg)  # no linkage-pose
    for i, lobe in enumerate(LOBES):
        assert lobe.reach(angle, lash=LASH) == rig.cams._reach(rig.cams.followers[i], angle)


def test_reach_is_the_base_circle_out_by_the_lift_or_the_lash():
    nose, shut = LOBES[0], LOBES[1]  # at the shaft's turn 0: lobe 0's nose up, lobe 1 (phase 180deg) on its base circle
    assert nose.reach(0 * deg, lash=LASH * mm) == pytest.approx(CURVE.base.value + CURVE.lift_max.value)
    assert shut.reach(0, lash=LASH) == CURVE.base.value + LASH and shut.reach(0) == CURVE.base.value
    assert shut.reach(180) == nose.reach(0) == nose.reach(90, turned=90)  # a follower 90deg round meets it 90deg later


def test_a_follower_placed_with_the_wrong_lash_is_caught():
    rig = CamHead(turned=0 * deg, lash=0.5 * mm).record()  # lobe 1 on its base circle: the lash decides its stand
    with pytest.raises(ModelError) as err:
        rig.cams.to(10 * deg)
    assert err.value.code == "linkage-pose" and "follower cam_head.head.valves[1] is inside cam_head.head" in \
        str(err.value)


def test_the_engines_trains_read_the_lobes():
    with example_lib(ENGINE):
        head, dims = import_module("model.head.assembly"), import_module("model.dims")
        valve = import_module("model.valvetrain.dims")
        shaft = import_module("model.valvetrain.intake_camshaft").IntakeCamshaft
        for angle in (0.0, 333.3):
            for j in range(8):
                want = dims.cam_s(1) - shaft.spec.lobes[j].reach(valve.CAM_RATIO * angle + valve.INTAKE_TIMING,
                                                                 lash=valve.lash(1))
                assert head.train_s(1, j, angle) == want


# --- the closed form's own refusals ----------------------------------------------------------------------------------


@pytest.mark.parametrize("kw, why", [
    ({"crank": 40, "rod": 45, "offset": 10}, "does not reach the slider's line"),
    ({"crank": 0, "rod": 45}, "over 0"),
    ({"crank": 40, "rod": 140, "along": (0, 0)}, "not \\(0, 0\\)"),
    ({"crank": 40, "rod": 140, "along": "+x"}, "a \\(u, v\\) direction"),
])
def test_slider_crank_refuses(kw, why):
    with pytest.raises(LinkageError, match=why) as err:
        mech.slider_crank(0, **kw)
    assert err.value.code == "bad-linkage"


def test_slider_crank_takes_lengths_and_angles_or_plain_numbers():
    with pytest.raises(UnitError, match="slider_crank crank: expected a length"):
        mech.slider_crank(0, crank=40 * deg, rod=140)
    assert mech.slider_crank(30 * deg, crank=40 * mm, rod=140 * mm) == mech.slider_crank(30, crank=40, rod=140)
