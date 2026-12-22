"""A one-stage rig for `mech.ShaftLoads.of` and `Train(frame=)` (loads from the model): a pinion and a wheel, each on a
turned shaft (two steps) between two 6204s, the train laid in a frame of the assembly. Only recorded (pure Python):
the kit reads the placements, nothing is built."""
from aicad import Assembly, Cylinder, Datum, Extrude, Part, Sketch, deg, joint, mm
from aicad.core.pattern import Pose
from aicad.kits import mech
from aicad.kits.mech.train import placed_at
from aicad.kits.mech import BallBearing

P = mech.GearSpec(19, 2 * mm, helix_angle=15 * deg, hand="left")
G = mech.GearSpec(41, 2 * mm, helix_angle=15 * deg, hand="right")
MESH = mech.Mesh(P, G)


class Stepped(Part):
    """Ø20 from z -40 to 0, Ø25 from 0 to 60 (mm, its own z); a keyseat's floor for a 25mm shaft's key at z 30, its
    port `key_seat`."""

    process = "turn"
    material = "steel"

    def build(self):
        self.seat = Cylinder(10 * mm, 40 * mm).at(0 * mm, 0 * mm, -40 * mm)
        self.body = Cylinder(12.5 * mm, 60 * mm)
        self.floor = Datum.frame(at=(0 * mm, 12.5 * mm - mech.parallel_key(25 * mm).t1, 30 * mm), normal="+y")
        self.port("key_seat", self.floor)


class SteppedCut(Stepped):
    """`Stepped` with a 25mm shaft's keyseat milled from z 40 to 56 on +y, no key in it."""

    def build(self):
        super().build()
        self.seat_at = Datum.frame(at=(0 * mm, 12.5 * mm, 48 * mm), normal="+y")
        key = mech.parallel_key(25 * mm)
        self.keyseat = Extrude(Sketch.slot(16 * mm, key.b, along="v").on(self.seat_at), key.t1, cut=True)


def rig(normal="+y", at=(0.0, 0.0, 50.0), turn=0.0, link_at=0.0, input_turn=0.0, n_gear=10.0, n_wheel=10.0,
        bearings=(-30.0, 50.0), wheel_bearings=(-30.0, 50.0), off=0.0, width_p=20.0, width_g=20.0, keys=False,
        cut=False, flip_pinion=False, flip_wheel=False,
        flip_wheel_shaft=False):
    """The rig recorded: the frame `Datum.frame(at=, normal=, turn=)`, the link `at` angle, the input's turn, each
    gear `n_gear` / `n_wheel` along its shaft (same_shaft), each shaft's bearings at their n along it (the bearing's
    own origin, its centre half its 14mm width on), the first bearing of the pinion's shaft `off` mm off its axis;
    `keys`: a 16mm key jointed to the pinion shaft's keyseat (z 22 to 38) and a 10mm one built in its axes at z 50;
    `cut`: the pinion's shaft a `SteppedCut`; `flip_pinion`, `flip_wheel`: that gear placed upside down on its shaft
    (its own z against the frame's n, its origin at its far face, so its face spans the same place); `flip_wheel_shaft`:
    the wheel's shaft itself, 60mm long past its shoulder, turned over the same way."""

    class Rig(Assembly):
        def build(self):
            self.layout = Datum.frame(at=tuple(c * mm for c in at), normal=normal, turn=turn * deg)
            self.shaft_p = SteppedCut() if cut else Stepped()
            self.shaft_g = Stepped()
            self.pinion = mech.SpurGear(P, width_p * mm)
            self.wheel = mech.SpurGear(G, width_g * mm)
            train = self.train()
            poses = train.poses(input_turn * deg)
            o, u, v, n = train.layout_axes
            for flip, gear, w in ((flip_pinion, self.pinion, width_p), (flip_wheel, self.wheel, width_g),
                                  (flip_wheel_shaft, self.shaft_g, 60.0)):
                if flip:  # the frame turned 180deg about its u: v and n reversed
                    pose = poses[gear]
                    x, y, z, axis, t = placed_at((o, u, tuple(-c for c in v), tuple(-c for c in n)),
                                                 Pose(pose.u, -pose.v, -(pose.n + w * mm), pose.turn))
                    gear.at(x * mm, y * mm, z * mm, turn=t * deg, axis=axis)
            train.place(poses)
            for name, member, zs in (("p", self.shaft_p, bearings), ("g", self.shaft_g, wheel_bearings)):
                pose = poses[member]
                for i, z in enumerate(zs):
                    shift = off if (name == "p" and i == 0) else 0.0
                    bearing = BallBearing("6204")
                    setattr(self, f"bearing_{name}{i}", bearing)
                    train.put(bearing, Pose(pose.u + shift * mm, pose.v, pose.n + z * mm, pose.turn))
            if keys:
                self.key = mech.Key(d=25 * mm, length=16 * mm)
                joint(self.shaft_p.key_seat, self.key.seat, flip=True)
                self.end_key = mech.Key(d=25 * mm, length=10 * mm, middle=50 * mm)
                train.put(self.end_key, poses[self.shaft_p])

        def train(self):
            return mech.Train([(MESH, self.pinion, self.wheel, link_at * deg)],
                              same_shaft=[(self.pinion, self.shaft_p, -n_gear * mm),
                                          (self.wheel, self.shaft_g, -n_wheel * mm)], frame=self.layout)

    made = Rig()
    made.record()
    return made
