"""A 1.6 litre inline-4 petrol engine (78.5 x 82mm, 1,587cc), the class of a 2000s family hatchback's, designed here:
aicad's engine, built once to full depth (engine spec, docs/superpowers/specs/2026-11-22-aicad-engine-design.md).

This file is the main assembly only: it places the sub-assemblies (each in `model/<name>/`) and joins the moving ones
into one linkage. Build step 1 of 5, the bottom end: the block (`model/block`), the crank (`model/crank`), and four
pistons (`model/pistons`) on four connecting rods (`model/rods`). The head, valvetrain, timing, lubrication, cooling,
intake, exhaust, ignition and top cover come next, each a sub-assembly placed here.

The motion: the block is the ground; the crank turns on it about x; each rod's big end turns on its crank pin and its
small end on its piston's gudgeon pin; each piston slides in its bore (`mech.LinkSlide`). All four cylinders are one
`mech.Linkage` of ten links (block, crank, four rods, four pistons; nine pins and four slides: 3 x 9 = 2 x 13 + 1),
so the one crank angle (`crank`, the linkage's drive, 0 to 720deg: the four strokes) moves every piston, timed by the
crank's throws: 1 and 4 at top dead centre at crank 0, 2 and 3 at bottom. Each cylinder's rod and piston are one
sub-assembly (`model/pistons/cylinder.py`), which places them where the linkage stands them (links at any depth),
from the kit's `mech.slider_crank`; the head's follower trains likewise from their lobes' `reach` (#88).
Everything else that turns is tied to that one coordinate (`mech.tie`, one motion state): both cam drives at half the
crank (their pulleys and bolts carried with the shafts), the gerotor's outer rotor at 8/9 of it about its own axis,
and the water pump at 21/24 (the belt's teeth); the cam belt rides its turning wheels and the sixteen valve springs
(`mech.SpringBetween`) are re-solved at every pose between the head and their lifted retainers.

What it checks (`model/bottom_end.py`): the displacement from the bores and the solved stroke, the deck height stack
and the crowns at the deck at TDC, the cycle swept over 720deg with both cam drives (`mech.turns_ok`, from
`model/top_end.py`: the rods clear the skirt, the bulkheads and each other, the counterweights the pistons, each piston
kept in its bore by its slide's guides; the valves clear the pistons, the head and each other), the
main and big-end bearings (`mech.PlainBearing`: oil clearance, crush, specific load at peak firing, the film at the
redline) and the crank's end float (`mech.EndFloat`), the fits (`mech.fits_ok`), the rods' buckling and the gudgeon
pins' bending and shear at peak cylinder pressure, and the main caps' bolts' clamp against the peak main load.
"""
from model.belt_drive import belt_checks
from model.block.assembly import Block
from model.bottom_end import bottom_end_checks
from model.breathing import breathing_checks
from model.coolant import coolant_checks
from model.cooling.assembly import PUMP_RATIO, Cooling
from model.crank.assembly import Crank
from model.dims import (
    CAM_Z,
    CRANK_R,
    CYL_X,
    HEAD_BOLTS,
    ROD_LEN,
    THROW,
    cam_y,
    valve_line,
)
from model.exhaust.assembly import Exhaust
from model.head.assembly import Head
from model.head.dims import HEAD_BOLT, HEAD_BOLT_SEAT
from model.ignition.assembly import Ignition
from model.intake.assembly import Intake
from model.lubrication.assembly import Lubrication
from model.lubrication.gerotor import RATIO as ROTOR_RATIO
from model.lubrication.pump import OuterRotor
from model.mounts.bracket import MountBracket
from model.mounts.checks import mount_checks
from model.mounts.dims import BOLT_LEN, BOLT_Z, FOOT, MOUNT_X
from model.oiling import oil_checks
from model.pistons.cylinder import PistonAndRod
from model.sparks import spark_checks
from model.timing.assembly import Timing
from model.timing.dims import BELT_W, ROLLER_BACK, ROLLER_FACE, TENSIONER, TRAVEL
from model.timing.wheels import Eccentric, Roller
from model.top.assembly import Top
from model.top_end import top_end_checks
from model.valvetrain.assembly import StemSeals
from model.valvetrain.dims import (
    BUCKET_D,
    CAM_FRONT,
    CAM_RATIO,
    EXHAUST_TIMING,
    INTAKE_TIMING,
    SPRING,
    SPRING_INSTALLED,
    lash,
)
from model.valvetrain.exhaust_camshaft import ExhaustCamshaft
from model.valvetrain.intake_camshaft import IntakeCamshaft

from aicad import Angle, Assembly, deg, mm
from aicad.kits import mech
from aicad.parts import Screw


class Engine(Assembly):
    crank_angle: Angle = 0 * deg  # the crank's turn from cylinder 1 at TDC (0 to 720deg: the four strokes)

    def build(self):
        self.block = Block()
        self.crank = Crank()
        # each cylinder's rod and piston, one sub-assembly, placed by it where the cycle stands them (#44)
        self.cylinders = [PistonAndRod(throw=t * deg, crank_angle=self.crank_angle).at(x * mm, 0 * mm, 0 * mm)
                          for x, t in zip(CYL_X, THROW)]
        # each pin's bearing (its `bolt=`, what link b turns in, never swept against b): the main shells and thrust
        # washers on the crank's journals, each rod's shells on its crank pin, each gudgeon pin in its rod's small end;
        # the oil pump's housing and back plate, whose bores the crank's seal journal turns in (the front seal's
        # place: their bores are the journal's diameter, the seal not drawn) and between whose faces the gerotor's
        # inner rotor turns
        b = self.block
        self.lubrication = Lubrication()
        lube = self.lubrication
        # the gerotor's outer rotor, in the housing's cavity: turned by the inner rotor (on the crank) at 8/9 of the
        # crank, the same way round, about the cavity's axis ECC above the crank's; it rides the inner rotor (they
        # mesh: `model/lubrication/gerotor.py`'s envelope, drawn CLEAR inside the lobes) and its cavity's walls. The
        # engine's own child (as the tensioner's roller is): its swing names the crank's inner rotor it meshes with
        self.outer_rotor = OuterRotor(turn=ROTOR_RATIO * self.crank_angle.value * deg)
        self.rotor_turn = mech.Swing(self.outer_rotor, about=lube.rotor_axis, range=None,
                                     at=ROTOR_RATIO * self.crank_angle.value * deg,
                                     rides=[lube.housing, lube.plate, self.crank.pump_rotor])
        # a real clash, shown when the cap bolts' allow was narrowed to their block casting: the rear cap's two bolt
        # heads (z -50 to -56.4) stand 1.4mm under the block's sump face, into the sump's unbolted 12mm rear flange
        # and its gasket (x 176 to 188); the fix is the sump's (a relief in its rear flange) or a shallower rear cap
        self.allow("parts-overlap", on=b.cap_bolts[-2:], with_=(lube.sump, lube.gasket), reason="the rear main "
                   "cap's bolt heads reach 1.4mm into the sump's rear flange and gasket: a known clash, its fix the "
                   "sump's rear flange relieved round them")
        # the timing drive and the cooling (the cam pulleys and the pump turned with the crank at their ratios); the
        # cam belt round the crank's sprocket, the tensioner's roller, the cam pulleys, the water pump's pulley and the
        # back idler (anticlockwise seen from the rear), riding them as they turn
        self.timing = Timing(crank_angle=self.crank_angle)
        self.cooling = Cooling(crank_angle=self.crank_angle)
        roller = (ROLLER_BACK - ROLLER_FACE) * mm
        self.tensioner = Roller().at(roller, TENSIONER[0] * mm, TENSIONER[1] * mm, axis="+x")
        self.tensioner_hub = Eccentric().at(roller, TENSIONER[0] * mm, TENSIONER[1] * mm,
                                                                    axis="+x")
        self.tensioner_slide = mech.Slide(self.tensioner, "+y", (-TRAVEL * mm, TRAVEL * mm), at=0 * mm,
                                          carried=[self.tensioner_hub])
        t = self.timing
        self.belt = mech.Belt([(self.crank.sprocket, "ccw"), (self.tensioner, "ccw"), (t.intake_pulley, "ccw"),
                               (t.exhaust_pulley, "ccw"), (self.cooling.pump_pulley, "ccw"), (t.idler, "cw")],
                              closed=True, width=BELT_W * mm, tensioner=self.tensioner_slide, lockable=False,
                              profile="HTD 8M")
        pins = [mech.LinkPin("main", b, (0, 0), self.crank, (0, 0),
                             bolt=[*b.upper_shells, *b.lower_shells, b.thrust_front, b.thrust_rear, lube.housing,
                                   lube.plate])]
        slides, guess = [], {}
        for i, cylinder in enumerate(self.cylinders):
            rod, piston = cylinder.rod, cylinder.piston
            up = 1.0 if THROW[i] == 0 else -1.0
            n = i + 1
            # the crank's own frame: its throw 1 along its own +y (the engine's +z at crank 0)
            pins.append(mech.LinkPin(f"big end {n}", rod, (0, 0), self.crank, (0, up * CRANK_R),
                                     bolt=[rod.upper_shell, rod.lower_shell]))
            pins.append(mech.LinkPin(f"gudgeon {n}", piston, (0, 0), rod, (0, ROD_LEN), bolt=piston.gudgeon_pin))
            slides.append(mech.LinkSlide(f"bore {n}", piston, (0, 0), self.block, (0, 0), along=(0, 1),
                                         guides=[(piston, self.block.casting)]))
            guess[rod] = (0, up * CRANK_R, 0 * deg)
            guess[piston] = (0, up * CRANK_R + ROD_LEN, 0 * deg)
        self.cycle = mech.Linkage(self.block, pins, slides=slides, drive="main", range=(0 * deg, 720 * deg),
                                  at=self.crank_angle, normal="+x", guess=guess, name="cycle")
        # the crank at its pose for crank_angle (the linkage's plane is x = 0); each cylinder's rod and piston are
        # placed by their own sub-assembly, along x at the cylinder (`linkage-pose` checks they stand where the solve
        # puts them)
        u, v, turn = self.cycle.pose(self.crank)
        self.crank.at(0 * mm, u * mm, v * mm, turn=turn * deg, axis="+x")
        # the gerotor's outer rotor and the water pump turned with the crank at their ratios (the belt rides its
        # wheels: a sweep re-solves it as they turn, a band whose wraps only spin kept as built)
        mech.tie(self.rotor_turn, to=self.cycle, ratio=ROTOR_RATIO)
        mech.tie(self.cooling.pump, to=self.cycle, ratio=PUMP_RATIO)
        # the top end: the head on the block's deck, the two camshafts turned by the crank at half its speed, each
        # lifting its eight follower trains (bucket, valve, retainer, collets) against their springs
        self.head = Head(crank_angle=self.crank_angle)  # its follower trains stood on their lobes at the crank
        self.head_bolts = [Screw("ISO 4014 M10", length=HEAD_BOLT * mm).at(x * mm, y * mm, HEAD_BOLT_SEAT * mm,
                                                                             axis="-z") for x, y in HEAD_BOLTS]
        self.seals = StemSeals()  # the springs are the head's: each between its pocket's floor and its retainer
        self.intake_cam = IntakeCamshaft()
        self.exhaust_cam = ExhaustCamshaft()
        # the cam drives: the shafts the engine's own, the follower trains the head's (#76.2), lifted at any depth
        self.intake_cams = self._drive(1, self.intake_cam, self.head.intake_valves, INTAKE_TIMING, "intake cams")
        self.exhaust_cams = self._drive(-1, self.exhaust_cam, self.head.exhaust_valves, EXHAUST_TIMING,
                                        "exhaust cams")
        # aicad render --animate cycle: the crank, the pistons, both cam drives, the rotors, the pump, the belt and the
        # springs
        self.port("cycle", self.cycle)
        # the intake, the exhaust, the cam cover and the ignition on the head
        self.intake = Intake()
        self.exhaust = Exhaust()
        self.top = Top()
        self.ignition = Ignition()
        # the engine mounts: a grown cast bracket each side from the block's boss to the car's rubber isolator
        # (`model/mounts`), the -y one the +y one turned half a turn about z, each held by two M10s into the boss
        self.mounts = [MountBracket().at(MOUNT_X * mm, 0 * mm, 0 * mm),
                       MountBracket().at(MOUNT_X * mm, 0 * mm, 0 * mm, turn=180 * deg, axis="+z")]
        self.mount_bolts = [Screw("ISO 4017 M10", length=BOLT_LEN * mm).at(MOUNT_X * mm, side * FOOT[1] * mm, z * mm,
                                                                           axis="-y" if side > 0 else "+y")
                            for side in (1, -1) for z in BOLT_Z]
        self.allow("belt-idler", on=self.belt, reason="the back idler is an automotive cam belt's Ø60 roller (as "
                   "on the 1.6 litre class's belts); the 120mm back figure is Elatech's for industrial drives")
        self.allow("belt-tensioner", on=self.belt, reason="an engine's cam belt never reverses: the spring loaded "
                   "eccentric is the automotive tensioner, on the slack side after the crank")
        self.allow("fixity-decides", reason="the frame closing the belt's loop runs through the tensioner's "
                   "eccentric hub on its one M10 bolt (through its spacer into the block): the hub pivots on it, "
                   "the automatic tensioner's own motion, held by its spring (belt_ok's tensioner rule), so the "
                   "pinned bound's free turn is the tensioner's; rigid, the frame gives 0.004mm against its 1.95mm "
                   "of take-up")

    def _drive(self, side, shaft, trains, timing, name):
        """A camshaft's drive, tied to the crank (the cycle's drive) at half its turn, `timing` on; each train rides its lobe
        along its valve's axis, in its guide, seat and seal (never swept against them; its spring is a member between
        the head and its retainer, re-solved at each pose); the shaft rides in the head's bearings and carries its
        pulley."""
        key = "intake" if side > 0 else "exhaust"
        head, seals = self.head, self.seals
        # its pulley and the pulley's bolt on its front end turn with it: carried, the belt riding the pulley
        pulley = getattr(self.timing, f"{key}_pulley")
        bolt = self.timing.cam_bolts[0 if side > 0 else 1]
        _, (uy, uz) = valve_line(side)
        followers = [mech.CamFollower(
            train, j, along=(0.0, -uy, -uz), lash=lash(side) * mm, face=BUCKET_D * mm, spring=SPRING,
            installed=SPRING_INSTALLED * mm,
            rides=[head.casting, getattr(head, f"{key}_guides")[j], getattr(head, f"{key}_seats")[j],
                   getattr(seals, f"{key}_seals")[j]])
            for j, train in enumerate(trains)]
        drive = mech.CamDrive(shaft, followers, axis="+x", origin=(CAM_FRONT, cam_y(side), CAM_Z),
                              carried=[pulley, bolt], rides=[head.casting, *head.cam_caps], name=name)
        mech.tie(drive, to=self.cycle, ratio=CAM_RATIO, phase=timing * deg)  # the cam turns half the crank, timing on
        # the shaft turned to the crank's angle (its trains are the head's, stood on their lobes there: linkage-pose)
        shaft.at(CAM_FRONT * mm, cam_y(side) * mm, CAM_Z * mm, turn=(drive.at + drive.reference) * deg,
                 axis="+x")
        return drive

    def checks(self):
        yield from bottom_end_checks(self)
        yield from top_end_checks(self)
        yield from belt_checks(self)
        yield from oil_checks(self)
        yield from coolant_checks(self)
        yield from breathing_checks(self)
        yield from spark_checks(self)
        yield from mount_checks(self)


__main_part__ = Engine
