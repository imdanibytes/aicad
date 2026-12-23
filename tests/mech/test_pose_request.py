"""`pose=` on `render`, `measure` and `export` (#55): the model at a pose a check names (`mech.poses_ok(names=)`) or at
its motion ports' values, its solids moved and nothing rebuilt (`kernel.measure.at_pose.at_pose`): the same as the model
built there, a held body (a cable) re-solved, and refused where the request reads the model as built."""
import pytest

from aicad import Assembly, Box, Datum, Part, build, deg, mm
from aicad.actions import ACTIONS, run, validate
from aicad.client import WorkerError
from aicad.kits import mech
from tests.mech.test_poses import WiredFourBar


class Leaf(Part):
    """A 40 x 30 x 4mm leaf from its hinge line (x = 0) outward along +x."""

    def build(self):
        self.box = Box(40 * mm, 30 * mm, 4 * mm).at(20 * mm, 0 * mm, 0 * mm)
        self.pin = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+y")
        self.port("axis", self.pin)


class Body(Part):
    def build(self):
        self.box = Box(20 * mm, 30 * mm, 8 * mm).at(-12 * mm, 0 * mm, 0 * mm)


class Wing(Assembly):
    def build(self):
        self.body = Body()
        self.leaf = Leaf().at(0 * mm, 0 * mm, 10 * mm)
        self.swing = mech.Swing(self.leaf, about=self.leaf.axis, range=(-90 * deg, 90 * deg), at=0 * deg)
        self.port("fold", self.swing)

    def checks(self):
        yield mech.poses_ok(self, self.swing, at=[{self.swing: -90 * deg}, {self.swing: 45 * deg}],
                            names=["up", "half"])


class Drone(Assembly):
    def build(self):
        self.wing = Wing()


@pytest.fixture(scope="module")
def drone():
    result = build(Drone())
    assert result.ok, result
    return result


def ask(result, action, **params):
    spec = ACTIONS[action]
    return run(spec, result, validate(action, spec, {"target": "drone.py", **params}))


def test_a_named_pose_and_the_motions_value_measure_the_model_there(drone):
    built = ask(drone, "measure", expr="bbox(wing.leaf)")
    named = ask(drone, "measure", expr="bbox(wing.leaf)", pose="up")
    assert named == ask(drone, "measure", expr="bbox(wing.leaf)", pose="wing.up")
    assert named == ask(drone, "measure", expr="bbox(wing.leaf)", pose="wing.fold=-90deg")
    assert named != built
    assert "50" in str(named), named  # the leaf stands up from z = 10 to 50mm
    assert ask(drone, "measure", expr="bbox(wing.leaf)") == built  # the build itself stays where it is
    volume = ask(drone, "measure", expr="wing.leaf.volume", pose="half")["value"]["value"]
    assert volume == pytest.approx(4800.0)


@pytest.mark.parametrize(("pose", "words"), [
    ("shut", "no check names it; the poses named are wing.up, wing.half, or give a motion port's value"),
    ("wing.fold=120deg", "outside its range -90 to 90deg"),
    ("wing.fold=3mm", "expected an angle"),
    ("wing.fold=90", "expected a length or an angle with its unit, like wing.fold=20mm or wing.fold=90deg"),
    ("wing.fold=10deg,wing.fold=20deg", "names wing.fold twice"),
    ("wing.flap=90deg", "no motion port 'flap'"),
])
def test_a_pose_the_model_does_not_have_is_refused(drone, pose, words):
    out = ask(drone, "measure", expr="bbox(wing.leaf)", pose=pose)
    assert out["error"]["code"] == "bad-pose" and words in out["error"]["message"], out


@pytest.mark.parametrize(("action", "given", "words"), [
    ("render", {"explode": 1.0}, "takes a 'pose' or 'explode', not both"),
    ("render", {"animate": "wing.fold"}, "takes a 'pose' or 'animate', not both"),
    ("measure", {"clearances": "wing.fold"}, "takes a 'pose' or 'clearances', not both"),
    ("export", {"format": "fab"}, "takes a 'pose' for stl, 3mf and step only"),
    ("export", {"format": "stl", "each": True}, "takes a 'pose' or 'each', not both"),
])
def test_a_request_that_reads_the_model_as_built_takes_no_pose(action, given, words):
    with pytest.raises(WorkerError, match=words):
        validate(action, ACTIONS[action], {"target": "drone.py", "pose": "up", **given})


def test_a_posed_export_is_its_own_file_with_the_solids_moved(drone, tmp_path):
    from OCP.STEPControl import STEPControl_Reader

    from aicad.kernel.common import bnd_box

    out = ask(drone, "export", format="step", out_dir=str(tmp_path), pose="wing.fold=-90deg")
    [written] = out["files"]
    assert written["path"].endswith("drone-wing.fold-90deg.step")
    reader = STEPControl_Reader()
    reader.ReadFile(written["path"])
    reader.TransferRoots()
    top = bnd_box(reader.OneShape()).CornerMax().Z()
    assert top == pytest.approx(50.0, abs=1e-3)


def test_a_posed_render_draws_the_model_there(drone):
    asked = {"views": ["front"], "size": [200, 150]}
    still = ask(drone, "render", **asked)["views"][0]["png"]
    assert ask(drone, "render", pose="up", **asked)["views"][0]["png"] != still


def test_a_cable_is_solved_again_at_the_pose():
    """Its body, in the world and in its own frame, is the one the model built at that angle has: its ends are on
    their ports there."""
    result = build(WiredFourBar(), checks=False)
    there = at_pose_of(result.built, 30 * deg)
    cable, d, t = there.children["cable"], there.children["coupler"], there.children["anchor"]
    assert cable is not result.built.children["cable"] and t is result.built.children["anchor"]
    from aicad.kernel.evaluate import port_frame
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape

    from aicad.kernel.measure.across import vertex_at

    for node, port in ((d, d.part.j), (t, t.part.t)):
        at = vertex_at(port_frame(there, port).frame.origin)
        assert BRepExtrema_DistShapeShape(at, cable.body.shape).Value() < 0.01
    assert cable.key is None and cable.local_body is not result.built.children["cable"].local_body


def at_pose_of(built, angle):
    from aicad.kernel.measure.at_pose import at

    return at(built, built.part.lk.to(angle))
