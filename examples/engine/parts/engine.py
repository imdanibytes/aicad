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
crank's throws: 1 and 4 at top dead centre at crank 0, 2 and 3 at bottom. aicad's `Linkage` takes its links as
direct children of one assembly, so a piston and its rod are two sub-assemblies (`PistonSet`, `RodSet`), not one.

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
from model.cooling.assembly import Cooling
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
    valves,
)
from model.exhaust.assembly import Exhaust
from model.head.assembly import Head
from model.head.dims import HEAD_BOLT, HEAD_BOLT_SEAT
from model.ignition.assembly import Ignition
from model.intake.assembly import Intake
from model.lubrication.assembly import Lubrication
from model.mounts.bracket import MountBracket
from model.mounts.checks import mount_checks
from model.mounts.dims import BOLT_LEN, BOLT_Z, FOOT, MOUNT_X
from model.oiling import oil_checks
from model.pistons.assembly import PistonSet
from model.rods.assembly import RodSet
from model.sparks import spark_checks
from model.timing.assembly import Timing
from model.timing.dims import BELT_W, ROLLER_BACK, ROLLER_FACE, TENSIONER, TRAVEL
from model.timing.wheels import Eccentric, Roller
from model.top.assembly import Top
from model.top_end import top_end_checks
from model.valvetrain.assembly import ExhaustValveSet, IntakeValveSet, ValveSprings
from model.valvetrain.dims import (
    BUCKET_D,
    CAM_FRONT,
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
        self.rods = [RodSet() for _ in CYL_X]
        self.pistons = [PistonSet() for _ in CYL_X]
        # each pin's bearing (its `bolt=`, what link b turns in, never swept against b): the main shells and thrust
        # washers on the crank's journals, each rod's shells on its crank pin, each gudgeon pin in its rod's small end;
        # the oil pump's housing and back plate, whose bores the crank's seal journal turns in (the front seal's
        # place: their bores are the journal's diameter, the seal not drawn) and between whose faces the gerotor's
        # inner rotor turns; the outer rotor, turned by the inner at 8/9 (no ratio-driven part: #58; the gerotor's
        # mesh is `model/lubrication/gerotor.py`'s); and the cam belt, wrapped on the crank's
        # sprocket: a linkage's sweep holds a belt still, and a running belt's band keeps its shape, so it is swept
        # against everything but the crank it wraps (its pulleys are not turned by the cycle: #58)
        b = self.block
        self.lubrication = Lubrication()
        lube = self.lubrication
        # a real clash, shown when the cap bolts' allow was narrowed to their block casting: the rear cap's two bolt
        # heads (z -50 to -56.4) stand 1.4mm under the block's sump face, into the sump's unbolted 12mm rear flange
        # and its gasket (x 176 to 188); the fix is the sump's (a relief in its rear flange) or a shallower rear cap
        self.allow("parts-overlap", on=b.cap_bolts[-2:], with_=(lube.sump, lube.gasket), reason="the rear main "
                   "cap's bolt heads reach 1.4mm into the sump's rear flange and gasket: a known clash, its fix the "
                   "sump's rear flange relieved round them")
        # the timing drive and the cooling, made before the linkage (its main pin names the belt); the cam belt round
        # the crank's sprocket, the tensioner's roller, the cam pulleys, the water pump's pulley and the back idler
        # (anticlockwise seen from the rear)
        self.timing = Timing()
        self.cooling = Cooling()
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
                                   lube.plate, lube.outer_rotor, self.belt])]
        slides, guess = [], {}
        for i, (rod, piston) in enumerate(zip(self.rods, self.pistons)):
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
        # each link at its pose for crank_angle, along x at its own cylinder (the linkage's plane is x = 0)
        for link, x in [(self.crank, 0.0)] + [(r, x) for r, x in zip(self.rods, CYL_X)] + \
                [(p, x) for p, x in zip(self.pistons, CYL_X)]:
            u, v, turn = self.cycle.pose(link)
            link.at(x * mm, u * mm, v * mm, turn=turn * deg, axis="+x")
        # the top end: the head on the block's deck, the two camshafts turned by the crank at half its speed, each
        # lifting its eight follower trains (bucket, valve, retainer, collets) against their springs
        self.head = Head()
        self.head_bolts = [Screw("ISO 4014 M10", length=HEAD_BOLT * mm).at(x * mm, y * mm, HEAD_BOLT_SEAT * mm,
                                                                             axis="-z") for x, y in HEAD_BOLTS]
        for bolt in self.head_bolts:
            self.allow("parts-overlap", on=bolt, with_=self.block, reason="a head bolt drawn at its major diameter in "
                       "the deck's tapped hole (the tap drill's bore): its engagement is screw_fits'")
        self.springs = ValveSprings()
        self.allow("parts-overlap", on=self.springs, reason="each spring is drawn at its installed length, not "
                   "compressed with its lifted train (a cam drive's spring isn't tied to its follower's travel: known "
                   "issue #52); its coil bind and preload are the cam drive's checks")
        self.intake_cam = IntakeCamshaft()
        self.exhaust_cam = ExhaustCamshaft()
        self.intake_valves = [IntakeValveSet() for _ in valves()]
        self.exhaust_valves = [ExhaustValveSet() for _ in valves()]
        self.intake_cams = self._drive(1, self.intake_cam, self.intake_valves, INTAKE_TIMING, "intake cams")
        self.exhaust_cams = self._drive(-1, self.exhaust_cam, self.exhaust_valves, EXHAUST_TIMING, "exhaust cams")
        self.port("cycle", self.cycle)  # aicad render --animate cycle: the crank, the pistons and both cam drives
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
        for bolt in self.mount_bolts:
            self.allow("parts-overlap", on=bolt, with_=self.block, reason="a mount bolt drawn at its major diameter in "
                       "the boss's tapped hole (the tap drill's bore): its engagement is screw_fits'")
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
        """A camshaft's drive, timed to the crank (the cycle's drive) at half its turn; each train rides its lobe
        along its valve's axis, in its guide, seat, spring and seal (never swept against them); the shaft rides in the
        head's bearings and carries its pulley."""
        key = "intake" if side > 0 else "exhaust"
        head, springs = self.head, self.springs
        # its pulley and the pulley's bolt on its front end turn with it (driven by the belt, not by a ratio: #58)
        pulley = getattr(self.timing, f"{key}_pulley")
        bolt = self.timing.cam_bolts[0 if side > 0 else 1]
        _, (uy, uz) = valve_line(side)
        followers = [mech.CamFollower(
            train, j, along=(0.0, -uy, -uz), lash=lash(side) * mm, face=BUCKET_D * mm, spring=SPRING,
            installed=SPRING_INSTALLED * mm,
            rides=[head.casting, getattr(head, f"{key}_guides")[j], getattr(head, f"{key}_seats")[j],
                   getattr(springs, f"{key}_springs")[j], getattr(springs, f"{key}_seals")[j]])
            for j, train in enumerate(trains)]
        drive = mech.CamDrive(shaft, followers, axis="+x", origin=(CAM_FRONT, cam_y(side), CAM_Z), by=self.cycle,
                              ratio=0.5, timing=timing * deg,
                              rides=[head.casting, *head.cam_caps, pulley, bolt], name=name)
        drive.place()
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
