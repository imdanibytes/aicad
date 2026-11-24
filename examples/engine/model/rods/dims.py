"""Dimensions the connecting rod's parts share (mm). The rod's own axes (the sub-assembly's): origin on the big end's
axis at the rod's middle, y along the rod to the small end, z along the crank pin (the engine's x), x across."""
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
FLANGE = 3.5            # the I-beam's flanges, each side of its pocket
WEB = 6.0               # the web's thickness
SPLIT = 0.0             # the cap's joint face (y)
