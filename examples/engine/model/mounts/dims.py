"""The engine mounts' brief (grown bodies spec §7 proof 3): the car they mount the engine in, its bay's free space round
each mount, and the loads, shared by the three variants (`model/mounts/bracket.py`). In the bracket's section, the
plane across the crank (u along the engine's y, v along z), for the bracket on the +y (intake) side; the -y one is it
turned half a turn about z.

**The car (stated, not a maker's figures).** A small rear-drive two-seater (the class of a 1990s 1.6 roadster), the
engine in it lengthwise: two mounts, one each side of the block at main 2, onto rubber isolators on the front
crossmember; the gearbox's own mount at its tail carries the gearbox. Each isolator's top plate at y +-190, z -70 (the
crank's axis at z 0): beside the sump (its flange inside y +-91), 15mm under its face, and out past the skirt by the
bracket's run. Lengthwise is this proof's choice, so the brackets come off the block's sides as the brief asks; a
transverse hatchback's mounts would sit on its ends.

**The space** round each mount (the bay's free section at the mount's x, a design choice, plausible for the class):
from the block's milled boss (y 104) out to y 215, z -80 (the crossmember's top) to 20, less the chassis rail's corner
over the outer end (a line from (215, -30) to (160, 20)). A bracket that grows past it is refused, naming the load.

**The loads**, at the isolator's top plate (the bracket's pad), per bracket: the engine's weight (119.0kg, its centre
of mass at x -8, y -3, z 112: read from the model, `aicad measure parts/engine.py engine.mass`, and held to the model by
`mount_checks`), the whole of it on the two side mounts (conservative: the gearbox's mount takes none of it), half
each, 584N:
- bump: 3g down on the engine, the isolator pushing up 3 x 584N (a car's usual design bump factor);
- the drive's peak torque reaction in first gear, over 1g: the engine's peak torque (152N m: a brake mean effective
  pressure of 1.2MPa, typical of the class's naturally aspirated 1.6s, on the 1,587cc) times first gear (3.14, the
  class's) is the reaction on the powertrain about its axis, 477N m, carried by the two mounts 380mm apart as +-1,250N
  on each, with its 584N: up 1,840N on one, down 670N on the other (a pull: the isolator's bolt);
- cornering at 1g: 584N across on each mount (each way), and the roll: the engine's 1,167N across at its centre of
  mass, 182mm over the isolators' plates, tips it over the 380mm between them, moving 560N of the weight from the
  inner mount to the outer: the outer up 1,144N with the push inward, the inner up 25N with the push outward.
Braking (along x, out of the bracket's plane) is the isolators' shear, not the bracket's section: not grown here.

**The margin**: 3 on the material's allowable (the engine's practice), on top of the 3g bump."""
import math

from model.block.dims import (  # noqa: F401 (MOUNT_X: the mounts' x)
    MOUNT_BOLT_Z,
    MOUNT_BOSS_Z,
    MOUNT_FACE_Y,
    MOUNT_X,
)
from model.dims import BORE, CYLINDERS, STROKE

ENGINE_MASS = 119.0          # kg, the model's (aicad measure parts/engine.py engine.mass: 119,015g)
ENGINE_COM = (-8.4, -3.0, 112.4)  # mm, its centre of mass, the same measure
G = 9.81
SHARE = ENGINE_MASS * G / 2  # N, each side mount's: 584
BUMP = 3.0                   # g
BMEP = 1.2                   # MPa, typical of a naturally aspirated 1.6 at its peak torque
DISPLACEMENT = CYLINDERS * math.pi / 4 * BORE ** 2 * STROKE  # mm3, 1,587cc
PEAK_TORQUE = BMEP * DISPLACEMENT / (4 * math.pi) / 1000      # N m, 152
FIRST_GEAR = 3.14
ISOLATOR_Y = 190.0           # the isolators' top plates, each side
ISOLATOR_Z = -70.0
TORQUE_SHARE = PEAK_TORQUE * FIRST_GEAR / (2 * ISOLATOR_Y / 1000)  # N, +-1,250 on each mount
LATERAL = 1.0                # g, cornering
ROLL_TRANSFER = LATERAL * ENGINE_MASS * G * (ENGINE_COM[2] - ISOLATOR_Z) / (2 * ISOLATOR_Y)  # N, 560: the weight
#                              cornering moves from the inner mount to the outer (its centre of mass over the plates)

THICKNESS = 60.0             # the bracket along x, the boss's width: the plane-stress read of the cast bracket's far
#                              face at margin 3 asks for it (at 24 a solid bracket reached 1.5, at 50 the grown one
#                              2.64: the bending at the head room's root, which the frame read of T6 did not see)
FOOT = (MOUNT_FACE_Y, MOUNT_FACE_Y + 20.0)   # the foot on the boss's milled face: u 104 to 124, the bolts through it
FOOT_Z = MOUNT_BOSS_Z        # v -45 to 0, the boss's height
BOLT_Z = MOUNT_BOLT_Z        # its two M10s
BOLT_LEN = 35.0              # ISO 4017 M10 x 35: 20 through the foot, 15 into the boss's thread
PAD = (ISOLATOR_Y - 15.0, ISOLATOR_Y + 15.0)  # the pad on the isolator's plate, u 175 to 205
PAD_T = 12.0                 # its thickness over the plate, the isolator's M10 stud up through it
SPACE = ((MOUNT_FACE_Y, -80.0), (215.0, -80.0), (215.0, -30.0), (160.0, 20.0), (MOUNT_FACE_Y, 20.0))
