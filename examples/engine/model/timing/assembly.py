"""The timing drive's parts: the two cam pulleys bolted to the camshafts' front ends (turned half the crank from where
they stand at crank 0, `crank_angle`: the engine's cam drives carry them with their shafts), the back idler on its
hub, spacer and bolt, the tensioner's spacer, bolt, spring and the spring's post (its roller and eccentric hub are the
engine's own children: the belt's tensioner swing turns them), and the two covers on their posts. In the engine's
axes; the wheels along +x (`axis="+x"`: their own x, y the engine's y, z) from their front faces."""
from aicad import Angle, Assembly, deg, mm
from aicad.kits import mech
from aicad.parts import Screw
from model.dims import BLOCK_FRONT
from model.lubrication.dims import HOUSING_FRONT
from model.timing.cover import LOWER_POSTS, UPPER_POSTS, LowerCover, UpperCover
from model.timing.dims import (
    ARM_BACK,
    CAM_TEETH,
    COVER_BACK,
    COVER_T,
    CRANK_TEETH,
    EXHAUST,
    FACE,
    FACE_BACK,
    IDLER,
    INTAKE,
    ROLLER_BACK,
    ROLLER_FACE,
    STUD,
    TENSIONER,
    TENSIONER_SPRING_X,
    spring_post,
    spring_seat,
    stud_at,
)
from model.timing.wheels import CamPulley, CoverPost, Hub, Roller, Spacer

FRONT = FACE_BACK - FACE            # -254: the pulleys' fronts
ROLLER_FRONT = ROLLER_BACK - ROLLER_FACE   # -253
CAM_BOLT = 25.0         # ISO 4017 M10 x 25: 6mm through the pulley under its seat, 19 into the camshaft's 22mm thread
STUD_LEN = 80.0         # ISO 4017 M10 x 80: the hub's 26 (+ the arm's 5), the spacer, 15 into the block
SPRING = mech.CompressionSpring(2.5 * mm, 12 * mm, 7, 42 * mm, material="music_wire")
POST_BOLT = 55.0        # ISO 4017 M8 x 55: POST_IN into the block, its head where the spring's post wants it
POST_IN = 17.0          # into the block's front wall, its tip 4mm short of cylinder 1's bore
COVER_BOLT = 12.0       # ISO 4017 M6 x 12: the cover's 1.5, 10.5 into its post        # the tensioner spring's post: ISO 4017 M8 x 60, 22 into the block


class Timing(Assembly):
    crank_angle: Angle = 0 * deg  # the engine's crank angle: the cams, and their pulleys, turn half of it

    def build(self):
        cam = CRANK_TEETH / CAM_TEETH * self.crank_angle.value  # the cams' turn from crank 0: the belt's ratio
        self.intake_pulley = CamPulley().at(FRONT * mm, INTAKE[0] * mm, INTAKE[1] * mm, turn=cam * deg, axis="+x")
        self.exhaust_pulley = CamPulley().at(FRONT * mm, EXHAUST[0] * mm, EXHAUST[1] * mm, turn=cam * deg, axis="+x")
        seat = FRONT + FACE - 6.0
        self.cam_bolts = [Screw("ISO 4017 M10", length=CAM_BOLT * mm).at(seat * mm, y * mm, z * mm, turn=cam * deg,
                                                                          axis="+x")
                          for y, z in (INTAKE, EXHAUST)]
        # the back idler: its roller on a concentric hub, on a spacer, on an M10 bolt into the block's front face
        self.idler = Roller().at(ROLLER_FRONT * mm, IDLER[0] * mm, IDLER[1] * mm, axis="+x")
        self.idler_hub = Hub().at(ROLLER_FRONT * mm, IDLER[0] * mm, IDLER[1] * mm, axis="+x")
        self.idler_spacer = Spacer(length=(BLOCK_FRONT - ROLLER_BACK) * mm).at(ROLLER_BACK * mm, IDLER[0] * mm,
                                                                                IDLER[1] * mm, axis="+x")
        self.idler_bolt = Screw(STUD, length=STUD_LEN * mm).at(ROLLER_FRONT * mm, IDLER[0] * mm, IDLER[1] * mm,
                                                                  axis="+x")
        # the tensioner's fixed parts: its bolt (the eccentric's pivot), spacer, spring and the spring's post
        sy, sz = stud_at(TENSIONER)
        back = ROLLER_BACK + ARM_BACK
        self.tensioner_spacer = Spacer(length=(BLOCK_FRONT - back) * mm).at(back * mm, sy * mm, sz * mm, axis="+x")
        self.tensioner_bolt = Screw(STUD, length=STUD_LEN * mm).at(ROLLER_FRONT * mm, sy * mm, sz * mm, axis="+x")
        y, foot, top = spring_seat()
        self.tensioner_spring = mech.CoilSpring(SPRING, (top - foot) * mm).at(TENSIONER_SPRING_X * mm, y * mm,
                                                                               foot * mm)
        py, pz = spring_post()
        self.spring_post = Screw("ISO 4017 M8", length=POST_BOLT * mm).at(
            (BLOCK_FRONT - POST_BOLT + POST_IN) * mm, py * mm, pz * mm, axis="+x")
        # the covers on their posts
        front = COVER_BACK - COVER_T
        self.upper_cover = UpperCover()
        self.lower_cover = LowerCover()
        posts, bolts = [], []
        for y, z in (*UPPER_POSTS, *LOWER_POSTS):
            onto = HOUSING_FRONT if (y, z) in LOWER_POSTS[1:] else BLOCK_FRONT
            posts.append(CoverPost(length=(onto - COVER_BACK) * mm).at(COVER_BACK * mm, y * mm, z * mm,
                                                                                 axis="+x"))
            bolts.append(Screw("ISO 4017 M6", length=COVER_BOLT * mm).at(front * mm, y * mm, z * mm,
                                                                                    axis="+x"))
        self.cover_posts, self.cover_bolts = posts, bolts
