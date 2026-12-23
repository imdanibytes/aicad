"""Dimensions the connecting rod's parts share (mm). The rod's own axes (the sub-assembly's): origin on the big end's
axis at the rod's middle, y along the rod to the small end, z along the crank pin (the engine's x), x across."""
from aicad import Datum, Extrude, deg, mm
from model.dims import GPIN_D, ROD_W

EYE_R = 30.0            # the big end's eye outside (round the 45mm bore)
SHOULDER_X = 35.0       # the bolt shoulders' outside, each side of the axis
SHOULDER_TOP = 12.0     # the rod's bolt shoulders' top (the bolts' taps run through them from the split face)
CAP_BOSS = 18.0         # the cap's bolt bosses, down from the split (the bolts' heads bear on their underside)
BOLT_X = 28.5           # the rod bolts' axes, each side (a 1.5mm wall to the eye's bore)
BOLT = "M8"             # ISO 4017 M8 x 30 rod bolts up through the cap's bosses, into the rod's shoulders' taps: their
# heads under the cap, reached from the sump with the piston on the rod
BOLT_LEN = 30.0         # 18 through the cap's boss, 12 into the shoulder's tap (1.5d in 42CrMo4)
TAP_THREAD = SHOULDER_TOP   # the shoulder's tap, through it
SMALL_END_R = 15.0      # the small end's outside
SMALL_END_BORE = GPIN_D
SMALL_END_W = ROD_W     # the small end's width along z (it runs between the piston's bosses)
BEAM_ROOT = 13.0        # the I-beam's half width at the big end and at the small end
BEAM_TIP = 8.5
FLANGE = 4.2            # the I-beam's flanges at the faces, each side of its pocket (3mm and more down the drafted sides)
WEB = 6.0               # the web's thickness
SPLIT = 0.0             # the cap's joint face (y)
DRAFT = 5 * deg         # the forging dies' draft, from the parting plane at the rod's middle (3 to 7deg)
STOCK = 2.0             # forged proud of the split and of the bolts' seats
DIE_R = 3.0             # the dies' radius round a pocket's floor
POCKET_R = 4.2          # a pocket's corners at its mouth: its draft leaves 3.6mm at its floor
BLEND_R = 8.0           # the beam's blend into each eye


def both_dies(part, name: str, outline, y: float = 0.0) -> None:
    """`part`'s `name`_a and `name`_b: `outline()` at the parting plane (z 0), its middle at `y`, drawn up to the rod's one
    face and down to the other, each side leaning `DRAFT` as its die draws off."""
    for half, normal in (("a", "+z"), ("b", "-z")):
        at = Datum.frame(at=(0 * mm, y * mm, 0 * mm), normal=normal)
        setattr(part, f"{name}_{half}_at", at)
        setattr(part, f"{name}_{half}", Extrude(outline().on(at), ROD_W / 2 * mm, taper=DRAFT))
