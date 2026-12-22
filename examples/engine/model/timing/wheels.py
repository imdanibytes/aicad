"""The timing drive's wheels: the camshafts' 42-tooth pulleys and the two smooth rollers (the tensioner's, the back
idler's) and their hubs, each built along its own z from its front face (z 0) back toward the block; placed with
`axis="+x"` (their own x, y the engine's y, z)."""
from aicad import M6, M10, Box, Cylinder, Holes, Length, Part, SignedLength, hole, mm
from aicad.kits import mech
from aicad.kits.mech.catalogue.drive_data import IdlerSpec, PulleySpec
from aicad.thread import thread_of
from model.frames import auto, pattern
from model.timing.dims import (
    ARM,
    ARM_BACK,
    BELT_W,
    CAM_TEETH,
    ECC_DIR,
    ECCENTRIC,
    FACE,
    LUG,
    ROLLER_D,
    ROLLER_FACE,
    SPACER_D,
)

CAM_PULLEY = mech.htd8m_pulley(CAM_TEETH, belt=BELT_W * mm, bore=11 * mm, name="cam pulley")
ROLLER = mech.htd8m_idler(ROLLER_D * mm, belt=BELT_W * mm, bore=35 * mm, face=ROLLER_FACE * mm, name="roller")
BOLT_SEAT = 16.0        # the centre bolt's counterbore: its hex head (16mm across flats) sunk in the pulley's front
SEAT_D = 19.0


class CamPulley(mech.Pulley):
    """A camshaft's pulley: 42 teeth, HTD 8M, sintered steel, its back face on the camshaft's front end, held by an M10
    centre bolt sunk in its front. No key: set to the timing marks and clamped (as many twin-cam belt engines)."""

    process = "cnc"
    material = "steel"
    spec: PulleySpec = CAM_PULLEY

    def build(self):
        s = self.spec
        self.rim = Cylinder(s.od / 2, s.face)
        self.web = Holes(76 * mm, depth=(FACE - 12) * mm).through(self.rim.start)  # the web: lightened from the front
        self.seat = Holes(SEAT_D * mm, depth=6 * mm).through(self.web.bottom)
        self.bolt_hole = Holes(hole.clearance(M10)).through(self.rim.end)
        self.port("bore", auto(self, 0, 0, s.face.value, '+z'))
        self.port("belt", auto(self, 0, 0, s.face.value / 2, '+z'), hardware=s)

    @property
    def designation(self) -> str:
        return f"cam pulley, HTD 8M {CAM_TEETH}T, {FACE:g}mm face"


class Roller(mech.Idler):
    """A smooth steel roller (Ø60 x 26) on its own 6202 bearing (drawn as one with it), on its hub."""

    material = "steel"
    spec: IdlerSpec = ROLLER

    @property
    def designation(self) -> str:
        return f"timing roller Ø{ROLLER_D:g} x {ROLLER_FACE:g}, on a 6202-2RS"


class Hub(Part):
    """A roller's hub: a Ø35 x 26 steel boss in the roller's bearing, bored for its M10 bolt `offset` off its axis (the
    tensioner's eccentric: turned on its bolt, it swings the roller into the belt; the idler's is concentric). The
    tensioner's carries an arm at its back to its spring's lug."""

    process = "cnc"
    material = "steel"
    offset: Length = 0 * mm
    arm: bool = False

    def build(self):
        e = self.offset.value
        n = (ECC_DIR[0] ** 2 + ECC_DIR[1] ** 2) ** 0.5
        sy, sz = e * ECC_DIR[0] / n, e * ECC_DIR[1] / n  # the bolt's axis off the boss's (its own x, y: the engine's y, z)
        self.boss = Cylinder(35 / 2 * mm, ROLLER_FACE * mm)
        if self.arm:
            # the arm: a plate behind the roller from the boss to the lug, and the lug the spring pushes up
            _, length = ARM
            self.arm_plate = Box((length + 17.5) * mm, 14 * mm, ARM_BACK * mm).at(
                (sy - length / 2 + 8.75) * mm, sz * mm, ROLLER_FACE * mm)
            self.lug = Box(LUG[0] * mm, LUG[1] * mm, LUG[2] * mm).at((sy - length) * mm, sz * mm, ROLLER_FACE * mm)
        self.bolt_hole = Holes(hole.clearance(M10)).through(
            auto(self, sy, sz, 0, '-z'))
        tool_holes_at_f, tool_holes_at_o = pattern(self, "tool_holes_at", (0, 0, 0), '-z',
            [(u, sz - 9 if sz > 0 else 9, 0) for u in (-8, 8)])
        self.tool_holes = Holes(4 * mm, depth=5 * mm, at=tool_holes_at_o).through(tool_holes_at_f)
        self.port("bolt", auto(self, sy, sz, 0, '-z'))


class Spacer(Part):
    """A bolt's spacer sleeve: a steel tube between the block's front face and a roller's hub (or a cover's post), its
    bore the M10 bolt's clearance (11mm, medium): the bolt runs from the hub's clearance hole through it into the
    block's tapped hole, clamping hub and spacer to the block (the connection graph's screw, which holds the
    tensioner's eccentric hub on the belt's frame path)."""

    process = "turn"
    material = "steel"
    length: Length = 30 * mm
    d: Length = SPACER_D * mm

    def build(self):
        self.tube = Cylinder(self.d / 2, self.length)
        self.hole = Holes(hole.clearance(M10)).through(self.tube.start)


class Eccentric(Hub):
    """The tensioner's hub: eccentric by ECCENTRIC, with its arm and the spring's lug."""

    arm = True
    offset: SignedLength = ECCENTRIC * mm


class CoverPost(Part):
    """A timing cover's post: a Ø12 steel standoff, its front tapped M6 for the cover's bolt, an M6 stud at its back
    screwed into the face it stands on (drawn at its major diameter in that tapped hole: `threaded`, its engagement the
`thread-engagement` lint's)."""

    process = "turn"
    material = "steel"
    length: Length = 40 * mm
    traits = frozenset({"threaded"})  # `aicad.traits`: its stud in the face's tapped hole, a found thread relation
    modelled = False  # the stud drawn at its major diameter

    def thread_spec(self):
        """Its stud's thread, M6."""
        return thread_of(M6)

    def thread_span(self) -> tuple[float, float]:
        """Where its stud's thread runs along its own z: the 12mm past the tube's back."""
        return self.length.value, self.length.value + 12.0

    def build(self):
        self.tube = Cylinder(6 * mm, self.length)
        self.stud = Cylinder(3 * mm, 12 * mm).at(0 * mm, 0 * mm, self.length)
        self.tap = Holes(hole.tapped(M6, thread_length=12 * mm), depth=15 * mm).through(self.tube.start)
