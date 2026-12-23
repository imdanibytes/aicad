"""GitHub #73: a cam's followers drop onto their seats once its shaft is out (`core.motions.Settles`, read under
each state a build order tries, `kernel.settle`). The valve set of `test_build_order_press` (a plate, the stem up
through it, the spring on the plate, the retainer on the spring, the split collets in the stem's groove) with a bucket
on the stem's top and a camshaft over it, the train (bucket, stem, retainer, collets) its follower. Built with the
lobe holding the valve open, the retainer stands into the spring (drawn at its installed length) by the valve's
travel. With the shaft out the train is back on its seat, so the spring stays under the retainer until the collets
are out with the retainer pressed; read as built, the spring would come off up through the retainer it overlaps, and
the collets would be left with no spring to press."""
import pytest

from aicad import Angle, Assembly, Cylinder, Part, build, build_order, deg, mm
from aicad.fab.declare import BuildOrder
from aicad.kernel import states as S
from aicad.kernel.build_order import _decl
from aicad.kernel.press import rests_on_spring, spring_ends
from aicad.kits import mech
from tests.kernel.test_build_order_press import COLLET_L, INSTALLED, SPRING, Collet, Plate, Retainer, Spring, Stem

CURVE = mech.LiftCurve(17 * mm, 8 * mm, 110 * deg, at=1 * mm, ramp=(0.25 * mm, 25 * deg))
LOBES = [mech.Lobe(CURVE, width=14 * mm, z=20 * mm, phase=0 * deg)]
LASH = 0.2
FACE = 64.0  # the bucket's face, the valve shut: 4mm over the stem's top (z 60)
AXIS_Z = FACE + LASH + 17.0  # the camshaft's axis (along x, its lobe over the stem): the base circle `LASH` over it


class Bucket(Part):
    """A Ø30 cup on the stem's top, its face at its own origin."""

    def build(self):
        self.cup = Cylinder(15 * mm, 4 * mm).at(0 * mm, 0 * mm, -4 * mm)


class Train(Assembly):
    """What the lobe lifts: the bucket, the stem, the retainer and the collets, its own origin on the bucket's face
    (each part where the press rig places it, `FACE` lower)."""

    def build(self):
        down = -FACE * mm
        self.bucket = Bucket()
        self.stem = Stem().at(0 * mm, 0 * mm, down)
        self.retainer = Retainer().at(0 * mm, 0 * mm, down)
        self.collets = [Collet(length=COLLET_L * mm).at(0 * mm, 0 * mm, down, turn=t * deg) for t in (0, 180)]
        self.port("seat", self.retainer.seat)


class Rig(Assembly):
    angle: Angle = 30 * deg  # the cam's build angle: the lobe part way up its flank, the valve open

    def build(self):
        self.plate = Plate()
        self.camshaft = mech.Camshaft(LOBES, d=20 * mm, length=45 * mm)
        self.train = Train()
        self.spring = self._spring()
        follower = mech.CamFollower(self.train, 0, along="-z", lash=LASH * mm, face=30 * mm, spring=SPRING,
                                    installed=INSTALLED * mm, rides=[self.plate, self.spring])
        self.cams = mech.CamDrive(self.camshaft, [follower], axis="+x", origin=(-27, 0, AXIS_Z),
                                  range=(0 * deg, 360 * deg), at=self.angle)
        self.cams.place()

    def _spring(self):
        return Spring(length=INSTALLED * mm).at(0 * mm, 0 * mm, 10 * mm)

    def checks(self):
        yield build_order(self)


def settling(angle: float = 30.0):
    """The rig built at cam angle `angle` (deg), read as a build order reads it with the camshaft in and out:
    `(travel, {unit key: how far it stands higher out than in (mm)}, whether the retainer then rests on the spring)`."""
    r = build(Rig(angle=angle * deg))
    node = r.built
    cams = node.part.cams
    decl = _decl(node, BuildOrder(default=True, function="build_order"))

    def bodies(left):
        return {b.key: b for b in S._scene_bodies(node, decl, None, frozenset(left))[1]}

    built, out = bodies(()), bodies(("camshaft",))
    up = (0.0, 0.0, 1.0)
    shifts = {k: S._span([out[k]], up)[0] - S._span([b], up)[0] for k, b in built.items() if k in out}
    spring = out["spring"]
    rests = rests_on_spring(out["train.retainer"], spring, spring_ends(spring)) is not None
    return cams.travel(cams.followers[0]), shifts, rests


def test_the_train_settles_onto_its_seat_with_the_shaft_out():
    """The scene a build order reads: the train as built while the shaft is in, back up its line by the valve's
    travel once it is out, the retainer on the spring's end; nothing else moves."""
    travel, shifts, rests = settling()
    assert travel > 3.0, travel  # built open
    for key, shift in shifts.items():
        assert abs(shift - (travel if key.startswith("train.") else 0.0)) < 1e-6, (key, shift, travel)
    assert rests


class SprungRig(Rig):
    """The rig with its spring a member between the plate and the retainer: built as short as the open valve leaves it,
    as long as installed once the shaft is out (the engine's valves, #20)."""

    def _spring(self):
        return mech.SpringBetween(SPRING, self.plate.seat, self.train.seat)


def _verify(order, rig=Rig):
    """`verify` of the rig as built with its parts taken off in `order(rig)`, the rig the one built."""
    r = build(rig(), level="heavy")
    node = r.built
    decl = _decl(node, BuildOrder(default=True, function="build_order"))
    return S.verify(node, decl, r.profile, order=order(node.part), fixes=False, compound=True,
                    named=False)


@pytest.mark.parametrize("rig", [Rig, SprungRig])
def test_an_open_valve_comes_apart_once_its_camshaft_is_out(rig):
    """Taken apart as at the bench: the camshaft out, the bucket off, each collet out with the retainer pressed down
    its spring (out from the stem and up the spring's coils), then the retainer, the spring and the valve."""
    v = _verify(lambda rig: [rig.camshaft, rig.train.bucket, *rig.train.collets, rig.train.retainer, rig.spring,
                             rig.train.stem, rig.plate], rig)
    assert v.ok, v.result.message
    assert [o.press is not None for o in v.offs] == [False, False, True, True, False, False, False, False], v.offs


def test_the_spring_stays_under_its_seated_retainer():
    """With the camshaft out the retainer is back on the spring's end: the spring cannot come off before it. Read as
    built, the retainer stands into the spring's coils, which a sweep starting there passes through."""
    v = _verify(lambda rig: [rig.camshaft, rig.train.bucket, rig.spring])
    assert not v.ok and v.index == 2, v.offs
    assert "train.retainer" in v.blockers, (v.blockers, v.result.message)


class Deck(Assembly):
    """The rig without its camshaft, a sub-assembly (an engine's head): its valve stands open for a shaft it doesn't
    hold."""

    def build(self):
        self.plate = Plate()
        self.train = Train().at(0 * mm, 0 * mm, (AXIS_Z - LOBES[0].reach(30, lash=LASH)) * mm)
        self.spring = mech.SpringBetween(SPRING, self.plate.seat, self.train.seat)

    def checks(self):
        yield build_order(self)


class Machine(Assembly):
    def build(self):
        self.deck = Deck()
        self.camshaft = mech.Camshaft(LOBES, d=20 * mm, length=45 * mm)
        follower = mech.CamFollower(self.deck.train, 0, along="-z", lash=LASH * mm, face=30 * mm, spring=SPRING,
                                    installed=INSTALLED * mm, rides=[self.deck.plate, self.deck.spring])
        self.cams = mech.CamDrive(self.camshaft, [follower], axis="+x", origin=(-27, 0, AXIS_Z),
                                  range=(0 * deg, 360 * deg), at=30 * deg)
        self.camshaft.at(-27 * mm, 0 * mm, AXIS_Z * mm, turn=(30 + self.cams.reference) * deg, axis="+x")


def test_a_sub_assembly_is_put_together_with_no_camshaft_of_the_machine_s():
    """#20: the deck goes together on its own, its valve shut: the machine's cam drive, which holds it open, isn't
    there yet. Its collets go in with the spring pressed; as built, the open valve's spring has no travel left."""
    r = build(Machine(), level="heavy")
    [c] = [c for c in r.checks if c.path.endswith(".deck")]
    assert c.passed, c.message
    assert "spring compressor" in c.message


class Bay(Assembly):
    """The rig one level down: its drive is held by the rig, not by the assembly whose build order is read."""

    def build(self):
        self.rig = Rig()


def test_a_drive_held_below_settles_its_followers_too():
    """A build order of the bay reads the drive its rig holds (relations spec §5.5): with the rig's camshaft out, the
    train is back on its seat there too."""
    r = build(Bay())
    node = r.built
    cams = node.part.rig.cams
    decl = _decl(node, BuildOrder(default=True, function="build_order"))

    def bodies(left):
        return {b.key: b for b in S._scene_bodies(node, decl, None, frozenset(left))[1]}

    built, out = bodies(()), bodies(("rig.camshaft",))
    up = (0.0, 0.0, 1.0)
    travel = cams.travel(cams.followers[0])
    assert travel > 3.0
    for key in ("rig.train.stem", "rig.train.bucket", "rig.spring"):
        shift = S._span([out[key]], up)[0] - S._span([built[key]], up)[0]
        assert abs(shift - (travel if key.startswith("rig.train.") else 0.0)) < 1e-6, (key, shift)
