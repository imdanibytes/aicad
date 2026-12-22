"""`mech.Linkage` and `mech.CamDrive` with links, followers and shafts at any depth below the assembly that makes them
(relations spec §5.5, GitHub #44, #76.2, #53.2): a slider-crank whose rod and piston live in one sub-assembly swept as
the flat one is; a cam drive whose followers live in a head, swept and exported as a motion port; `linkage-pose` when
a nested link stands elsewhere than the solve puts it; `place()` refusing a nested link; and the frame, the assembly
whose build() makes it."""
import math

import pytest

from aicad import Assembly, Box, Length, Part, SignedLength, build, deg, mm
from aicad.core.graph import ModelError
from aicad.kits import mech
from aicad.kits.mech import CamError, LinkageError
from tests.helpers import swept_in_full
from tests.mech.cam_rig import AXIS_Z, CURVE, LASH, LOBES, SPRING, Rail, ValveSet

build = swept_in_full(build)  # check levels: these tests mean the certified sweep

R, L = 40.0, 140.0


class Bar(Part):
    """A flat bar from (0, 0) along its own x `length`, 5mm thick from `z0` up its own z."""

    length: Length = 100 * mm
    z0: Length = 0 * mm

    def build(self):
        self.bar = Box(self.length + 20 * mm, 12 * mm, 5 * mm).at(self.length / 2, 0 * mm, self.z0)


class Piston(Part):
    z0: Length = 0 * mm

    def build(self):
        self.body = Box(24 * mm, 20 * mm, 5 * mm).at(0 * mm, 0 * mm, self.z0)


# the piston set stands 10mm along x and 5mm along y, turned 90deg: its rod and piston placed back where the crank's
# solve at 0deg puts them (the rod along +u from the crank pin, the piston at the rod's end)
SET = (10.0, 5.0, 90.0)


def _into_set(x: float, y: float, turn: float) -> tuple:
    """A pose (x, y, turn deg) in the engine's axes, in the piston set's (placed at `SET`)."""
    sx, sy, st = SET
    c, s = math.cos(math.radians(st)), math.sin(math.radians(st))
    dx, dy = x - sx, y - sy
    return (c * dx + s * dy, -s * dx + c * dy, turn - st)


class PistonSet(Assembly):
    """The rod and the piston, one sub-assembly: placed where the crank at 0deg stands them (`off` moves the piston
    along its bore, a mis-placed link)."""

    off: Length = 0 * mm
    piston_z: SignedLength = 18 * mm
    lift: Length = 0 * mm  # the piston stood this far along the plane's normal from its rod (`SplitLift`)

    def build(self):
        self.rod = Bar(length=L * mm, z0=12 * mm)
        self.piston = Piston(z0=self.piston_z)
        x, y, t = _into_set(R, 0, 0)
        self.rod.at(x * mm, y * mm, 0 * mm, turn=t * deg)
        x, y, t = _into_set(R + L + self.off.value, 0, 0)
        self.piston.at(x * mm, y * mm, self.lift, turn=t * deg)


class Engine(Assembly):
    """The flat slider-crank (`test_linkage_slide.Engine`'s): bed, crank, rod and piston, its own children."""

    on_bed = False

    def build(self):
        self.bed = Bar(length=(R + L + 60) * mm)
        self.crank = Bar(length=R * mm, z0=6 * mm)
        self.rod = Bar(length=L * mm, z0=12 * mm)
        self.piston = Piston(z0=(0 if self.on_bed else 18) * mm)
        self.lk = self.linkage(self.rod, self.piston)
        self.lk.place()
        self.port("crank_motion", self.lk)

    def linkage(self, rod, piston):
        return mech.Linkage(self.bed, [
            mech.LinkPin("main", self.bed, (0, 0), self.crank, (0, 0)),
            mech.LinkPin("big end", self.crank, (R, 0), rod, (0, 0)),
            mech.LinkPin("gudgeon", rod, (L, 0), piston, (0, 0))],
            slides=[mech.LinkSlide("bore", piston, (0, 0), self.bed, (0, 0), along=(1, 0))],
            drive="main", range=(0 * deg, 720 * deg), name="crank",
            guess={rod: (R, 0, 0 * deg), piston: (R + L, 0, 0 * deg)})

    def checks(self):
        yield mech.turns_ok(self, self.lk)


class OnBed(Engine):
    on_bed = True


class Nested(Engine):
    """The same, its rod and piston in one sub-assembly (`PistonSet`): the crank placed here, by `.at()`."""

    off = 0.0
    place_all = False

    def build(self):
        self.bed = Bar(length=(R + L + 60) * mm)
        self.crank = Bar(length=R * mm, z0=6 * mm)
        self.set = PistonSet(off=self.off * mm, piston_z=(0 if self.on_bed else 18) * mm)
        self.set.at(SET[0] * mm, SET[1] * mm, 0 * mm, turn=SET[2] * deg)
        self.lk = self.linkage(self.set.rod, self.set.piston)
        if self.place_all:
            self.lk.place()
        self.crank.at(0 * mm, 0 * mm, 0 * mm)
        self.port("crank_motion", self.lk)


class NestedOnBed(Nested):
    on_bed = True


class Misplaced(Nested):
    off = 0.5


class Placed(Nested):
    place_all = True


class Lifted(Nested):
    """The piston set stood 30mm along the plane's normal (an engine's cylinders along its crank): still where the
    solve stands it."""

    def build(self):
        self.bed = Bar(length=(R + L + 60) * mm)
        self.crank = Bar(length=R * mm, z0=6 * mm)
        self.set = PistonSet(piston_z=18 * mm)
        self.set.at(SET[0] * mm, SET[1] * mm, 30 * mm, turn=SET[2] * deg)
        self.lk = self.linkage(self.set.rod, self.set.piston)
        self.crank.at(0 * mm, 0 * mm, 0 * mm)
        self.port("crank_motion", self.lk)


def _sweep(result, name="turns(crank)"):
    return next(c for c in result.checks if c.name == name)


def test_the_frame_is_the_assembly_whose_build_makes_it():
    engine = Nested().record()
    assert engine.lk.frame is engine
    assert engine.lk.ported_parts() == (engine.bed, engine.crank, engine.set)


def test_a_nested_slider_crank_sweeps_as_the_flat_one():
    flat, nested = _sweep(build(Engine())), _sweep(build(Nested()))
    assert flat.passed and nested.passed, (flat.message, nested.message)
    assert "crank at 0deg to crank at 720deg" in nested.message
    assert nested.measured == flat.measured


def test_a_nested_piston_on_the_bed_fails_as_the_flat_one():
    flat, nested = _sweep(build(OnBed())), _sweep(build(NestedOnBed()))
    assert not flat.passed and not nested.passed
    assert "piston" in nested.message and "bed" in nested.message, nested.message
    assert nested.measured == flat.measured


def test_a_nested_link_poses_and_animates():
    from aicad.kernel.animate import animate

    result = build(Nested())
    lk, piston = result.built.part.lk, result.built.part.set.piston
    moved = {id(p): m for p, m in lk.to(450 * deg).moves}
    assert moved[id(piston)].frame is result.built.part
    (out,) = animate(result, "crank_motion", views=("top",), size=(120, 90), frames=3)
    assert out.motions == (("crank_motion", 0.0, 720.0, "deg"),)


def test_a_misplaced_nested_link_is_refused():
    """The piston set stands its piston 0.5mm along the bore from where the crank at 0deg puts it: the sweep that
    would move it from there is refused, naming it, the offset and the `.at()` in its own sub-assembly's axes."""
    sweep = _sweep(build(Misplaced()), "turns_ok")
    assert not sweep.passed and sweep.code == "linkage-pose"
    assert "misplaced.set.piston is inside misplaced.set, whose build() places it 0.5mm and 0deg from" in sweep.message
    assert "PistonSet.build() with self.piston.at(-5 * mm, -170 * mm, 0 * mm, turn=-90 * deg)" in sweep.message


def test_a_nested_link_stands_anywhere_along_the_planes_normal():
    sweep = _sweep(build(Lifted()))
    assert sweep.passed, sweep.message
    Lifted().record().lk.to(90 * deg)  # no linkage-pose


def test_a_misplaced_link_is_refused_where_the_motion_is_used():
    lk = Misplaced().record().lk
    with pytest.raises(ModelError) as err:
        lk.to(90 * deg)
    assert err.value.code == "linkage-pose"


def test_place_refuses_a_nested_link():
    with pytest.raises(LinkageError, match="placed.set.rod is inside placed.set: place it in PistonSet.build"):
        Placed().record()


def test_a_link_outside_the_making_assembly_is_refused():
    class Stray(Engine):
        def build(self):
            self.bed = Bar(length=(R + L + 60) * mm)
            self.crank = Bar(length=R * mm, z0=6 * mm)
            self.lk = self.linkage(Bar(), Piston())

    with pytest.raises(LinkageError, match="one of its links, is not assigned yet"):
        Stray().record()


def test_a_linkage_of_assigned_parts_is_made_in_a_build():
    engine = Engine().record()
    with pytest.raises(LinkageError, match="make it in the build\\(\\) of the assembly holding its links"):
        engine.linkage(engine.rod, engine.piston)


# --- a cam drive whose followers live in the head --------------------------------------------------------------------


def _reach(i: int, at: float = 0.0) -> float:
    """Follower i's own origin from the cam's axis at drive `at` (both followers on one line: lobe i's phase)."""
    return CURVE.base.value + max(CURVE.lift(at - LOBES[i].phase.value), LASH)


class Head(Assembly):
    """The two valve sets where the drive stands them (on their lobes' middles, below the shaft along -z) and the
    rails they run in."""

    sink: Length = 0 * mm

    def build(self):
        self.valves = [ValveSet(), ValveSet()]
        for i, v in enumerate(self.valves):
            lobe = LOBES[i]
            v.at((lobe.z + lobe.width / 2), 0 * mm, (AXIS_Z - _reach(i)) * mm - (self.sink if i else 0 * mm))
        self.rails = [Rail().at(0 * mm, 22 * mm, 0 * mm), Rail().at(0 * mm, -22 * mm, 0 * mm)]


class CamHead(Assembly):
    sink = 0.0
    place_all = False

    def build(self):
        self.camshaft = mech.Camshaft(LOBES, d=20 * mm, length=100 * mm)
        self.head = Head(sink=self.sink * mm)
        self.cams = mech.CamDrive(self.camshaft, [
            mech.CamFollower(v, i, along="-z", lash=LASH * mm, face=30 * mm, spring=SPRING, installed=37 * mm,
                             rides=self.head.rails) for i, v in enumerate(self.head.valves)],
            axis="+x", origin=(0, 0, AXIS_Z), range=(0 * deg, 360 * deg))
        if self.place_all:
            self.cams.place()
        self.camshaft.at(0 * mm, 0 * mm, AXIS_Z * mm, turn=(self.cams.at + self.cams.reference) * deg,
                         axis="+x")
        self.port("cams", self.cams)

    def checks(self):
        yield mech.turns_ok(self, self.cams)


class SunkValve(CamHead):
    sink = 0.3


class PlacedCams(CamHead):
    place_all = True


def test_a_cam_drive_with_followers_in_the_head_sweeps_and_exports():
    result = build(CamHead())
    sweep = _sweep(result, "turns(cams)")
    assert sweep.passed, sweep.message
    rig = result.built.part
    assert rig.cams.frame is rig
    assert rig.cams.ported_parts() == (rig.camshaft, rig.head)
    assert not [c for c in result.checks if c.code == "bad-port"]


def test_a_cam_drive_with_nested_followers_animates():
    from aicad.kernel.animate import animate

    result = build(CamHead())
    (out,) = animate(result, "cams", views=("front",), size=(120, 90), frames=3)
    assert out.motions == (("cams", 0.0, 360.0, "deg"),)


def test_a_sunk_follower_is_refused():
    sweep = _sweep(build(SunkValve()), "turns_ok")
    assert not sweep.passed and sweep.code == "linkage-pose"
    assert "follower sunk_valve.head.valves[1] is inside sunk_valve.head, whose build() places it 0.3mm" in \
        sweep.message, sweep.message
    assert "Head.build() with self.valves[1].at(" in sweep.message, sweep.message


def test_place_refuses_a_nested_follower():
    with pytest.raises(CamError, match="placed_cams.head.valves\\[0\\] is inside placed_cams.head: place it in "
                                       "Head.build"):
        PlacedCams().record()


class Shop(Assembly):
    """The nested engine and the cam head one level down, their motions swept here through their motion ports."""

    def build(self):
        self.engine = Nested()
        self.rig = CamHead().at(0 * mm, 300 * mm, 0 * mm)

    def checks(self):
        yield mech.turns_ok(self, self.engine.crank_motion)
        yield mech.turns_ok(self, self.rig.cams)


def test_a_parent_sweeps_the_exported_motions_of_nested_parts():
    result = build(Shop())
    for name in ("turns(crank)", "turns(cams)"):
        sweep = _sweep(result, name)
        assert sweep.passed, sweep.message


class SplitLift(Lifted):
    """The piston set with its piston stood 40mm along the plane's normal from its rod: the gudgeon pin's two holes
    40mm apart."""

    def build(self):
        self.bed = Bar(length=(R + L + 60) * mm)
        self.crank = Bar(length=R * mm, z0=6 * mm)
        self.set = PistonSet(piston_z=18 * mm, lift=40 * mm)
        self.set.at(SET[0] * mm, SET[1] * mm, 0 * mm, turn=SET[2] * deg)
        self.lk = self.linkage(self.set.rod, self.set.piston)
        self.crank.at(0 * mm, 0 * mm, 0 * mm)
        self.port("crank_motion", self.lk)


def test_two_pinned_links_at_split_lifts_are_refused():
    """A rod at lift 0 and its piston 40mm along the normal each stand where the solve does, but the gudgeon pin
    joining them would be 40mm long: `linkage-pose`, naming the pin and both lifts. The crank (the frame's own child,
    in the plane) still meets a lifted rod anywhere along its length (`Lifted`)."""
    lk = SplitLift().record().lk
    with pytest.raises(ModelError) as err:
        lk.to(90 * deg)
    assert err.value.code == "linkage-pose", err.value
    assert "pin gudgeon joins split_lift.set.rod" in str(err.value) and "40mm apart" in str(err.value), err.value
