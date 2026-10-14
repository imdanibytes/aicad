"""The Earth arm as a sub-assembly, in its own frame (+x toward the Earth, turned about the post by the machine).

It holds the arm plate, the relay Gc -> J -> Gp along it (equal Gc and Gp, one idler: Gp turns with Gc in the arm's own
frame, so the Moon arm turns with the Moon tube in space), the Earth's gear with the Moon arm bolted on, and the Earth.
`rel` is the Moon tube's turn in this frame, the arm's own turn taken away.
"""
from aicad import M3, Angle, Assembly, Pose, deg, mm, no_interference, screw_fits
from aicad.kits import mech
from aicad.parts import BallBearing, Rod

from lib.arms import MOON_T, PIVOT_HUB_D, PIVOT_HUB_H, Ball, EarthArmPlate, MoonArm, PivotGear
from lib.dims import ARM_T, ARM_Z, BOLTS_AT, CJ, GC, GP, J, JP, L5, R_EARTH, SHAFT, W
from lib.gears import HubGear, IdlerGear, Spacer
from lib.tubes import MOON_TUBE_D

PIN_AT = R_EARTH / 2  # the idler J's pin, midway (J and Gp have 38 and 28 teeth, Gc 28: equal centre distances)
EARTH_R = 9 * mm  # the Earth's radius
EARTH_BASE = L5 + W + PIVOT_HUB_H + MOON_T + 1 * mm  # the Earth's flat sits 1mm over the Moon arm's top (z 107mm)


class EarthArm(Assembly):
    rel: Angle = 0 * deg  # the Moon tube's (Gc's) turn in this frame
    moon_offset: Angle = 0 * deg  # the Moon arm's turn beyond Gp's: set at the epoch so it points at the Sun

    def build(self):
        self.plate = EarthArmPlate(insert_start=BOLTS_AT).at(0 * mm, 0 * mm, ARM_Z)
        self.pin = Rod(SHAFT, length=20 * mm).at(PIN_AT * mm, 0 * mm, ARM_Z)
        self.stub = Rod(SHAFT, length=46 * mm).at(R_EARTH * mm, 0 * mm, ARM_Z)
        self.spacers = Spacer(od=11 * mm, height=2 * mm).at_each(
            [Pose(PIN_AT * mm, 0 * mm, ARM_Z + ARM_T), Pose(R_EARTH * mm, 0 * mm, ARM_Z + ARM_T)])
        self.gc = HubGear(spec=GC, press=MOON_TUBE_D)
        self.j = IdlerGear(spec=J, hub_d=30 * mm, hub_h=3 * mm)
        self.gp = PivotGear(spec=GP, hub_d=PIVOT_HUB_D, hub_h=PIVOT_HUB_H, insert_start=self.moon_offset)
        self.moon_arm = MoonArm()
        self.earth = Ball(radius=EARTH_R, bore=SHAFT, bore_depth=12 * mm).at(R_EARTH * mm, 0 * mm, EARTH_BASE)
        self.j_bearing = BallBearing("608")
        self.gp_bearings = BallBearing("608").at_each([Pose(R_EARTH * mm, 0 * mm, L5), Pose(R_EARTH * mm, 0 * mm, L5 + 10 * mm)])
        relay = self.make_relay()
        poses = relay.poses(self.rel)
        self.gc.at(Pose(poses[self.gc].u, poses[self.gc].v, L5, poses[self.gc].turn))
        self.j.at(Pose(poses[self.j].u, poses[self.j].v, L5, poses[self.j].turn))
        self.gp.at(Pose(poses[self.gp].u, poses[self.gp].v, L5, poses[self.gp].turn))
        self.j_bearing.at(poses[self.j].u, poses[self.j].v, L5)
        self.moon_arm.at(Pose(poses[self.gp].u, poses[self.gp].v, L5 + W + PIVOT_HUB_H,
                              poses[self.gp].turn + self.moon_offset))
        self.port("relay", relay)
        self.port("j", self.j)
        self.port("gc", self.gc)
        self.port("gp", self.gp)
        self.port("plate", self.plate)
        self.port("moon_arm", self.moon_arm)
        self.port("earth", self.earth)

    def make_relay(self):
        return mech.Train([(CJ, self.gc, self.j, 0 * deg), (JP, self.j, self.gp, 0 * deg)],
                          carried=[(self.moon_arm, self.gp)])

    def checks(self):
        relay = self.make_relay()
        yield mech.meshes(self.gc, self.j, CJ)
        yield mech.meshes(self.j, self.gp, JP)
        yield mech.turns(self, relay)
        # the Moon's whole orbit round the Earth, in this frame (the Sun, the post and the tubes are round the axis, so
        # they look the same in it at every turn of the arm): Gc once round, the Moon arm with Gp once round
        orbit = relay.input_for(self.gp, 360 * deg)
        yield mech.turns(self, relay, over=orbit, steps=72, name="the Moon's orbit",
                         also=[(self.moon_arm, self.j), (self.moon_arm, self.earth), (self.moon_arm, self.plate),
                               (self.moon_arm, self.stub), (self.moon_arm, self.pin), (self.moon_arm, self.gc)])
        for a, b in [(self.plate, self.pin), (self.plate, self.stub), (self.j, self.pin), (self.j, self.j_bearing),
                     (self.gp, self.stub), (self.gp, self.gp_bearings), (self.moon_arm, self.stub),
                     (self.earth, self.stub), (self.earth, self.moon_arm), (self.gc, self.plate)]:
            yield no_interference(a, b)
        yield screw_fits(M3, 8 * mm, through=self.moon_arm.screws, into=self.gp.inserts)
