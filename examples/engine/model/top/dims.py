"""The top's figures: the cam cover (a cast aluminium shell on the head's top face), its gasket (an NBR cord in a
groove in the cover's foot), its bolts into the head's lugs, the plug chimneys (each sealed on its tower's top by an
O-ring in a face gland), the coils' bosses and the oil filler. In the engine's axes."""
from aicad import mm
from aicad.kits import fluid
from model.head.dims import HEAD_FRONT, HEAD_REAR, TOP_Z

COVER_H = 40.0          # the cover over the head's top face
COVER_TOP = TOP_Z + COVER_H   # 385: the coils' heads sit here
COVER_WALL = 5.0        # its roof
COVER_X = (HEAD_FRONT - 5.0, HEAD_REAR + 5.0)   # its outside at the foot: 5mm past the head's ends (the groove's
#                                                 outer wall over the end land)
COVER_Y = 96.0          # its sides' outside at the foot (4mm past the head's top face's edge, 92; the lugs' 107 past it)
CAVITY = (179.0, 82.5)  # the inside's half length and half width at the foot (inside the head's valley: 183, 86)
CAVITY_CORNER = 8.0
LUG_T = 10.0            # the cover's bolt lugs, over the head's (model/head/dims.py: COVER_LUG_X, Y and R)
COVER_BOLT = 25.0       # ISO 4017 M6 x 25: the lug's 10, 15 into the head's lug
COVER_TORQUE = 10.0     # N m (M6 into aluminium, a rubber gasket: the makers' 8 to 10)
# the gasket: an NBR cord (Ø4 free, a 5mm groove: 79% full) squeezed to 3.2 (20%) in a groove round the foot, over
# the head's top face's land (y 86 to 92 a side, x 183 to 188 an end)
GROOVE_W = 5.0
GROOVE_DEPTH = 3.2
GROOVE_Y = 89.0         # the side grooves' middles
GROOVE_X = 185.5        # the end grooves'
GROOVE_CORNER = 10.5    # its corners' middle radius: round the head's valley's 8
CORD = 4.0              # the cord's free section (drawn squeezed: CORD_DRAWN wide, GROOVE_DEPTH tall)
CORD_DRAWN = 3.9       # its section's area kept: 3.9 wide by 3.2
CORD_SQUEEZE = (0.15, 0.30)   # the static elastomer gasket's squeeze range asked (ISO 3601-2's static 15 to 30%)
# the chimneys over the plug towers, each an O-ring in a face gland in its foot on the tower's top (the well's Ø24)
CHIMNEY_R = 20.0        # (drafted 1.5deg: about 19.1 at the foot, 4.5mm of wall outside the gland's groove)
CHIMNEY_BORE = 24.0
TOWER_GLAND = fluid.Gland(fluid.oring(25 * mm, 1.5 * mm), "face", 25 * mm, pressure="external")  # oil mist outside
# the coils' bosses under the roof: each coil's ear bolt (M6 x 20) at (x, COIL_EAR_Y)
COIL_EAR_Y = 35.0
COIL_BOSS_R = 7.0
COIL_BOSS_H = 15.0      # down from the roof's top
COIL_TAP_DEPTH = 15.0
COIL_TAP_THREAD = 12.0
# the oil filler: a boss on the roof over the exhaust cam, its Ø40 bore, the cap's spigot sealed by an O-ring
FILLER = (86.0, -55.0)
FILLER_BOSS_R = 22.0
FILLER_BOSS_H = 8.0
FILLER_BORE = 40.0
FILLER_GLAND = fluid.Gland(fluid.oring(33.5 * mm, 3.55 * mm), "piston", FILLER_BORE * mm, service="static")
CAP_D = 52.0
CAP_T = 8.0
SPIGOT_L = 12.0         # the cap's spigot down its bore (the boss's 8 and the roof's 4 of 5)
CAP_RING = 5.0          # the gland's groove, its lower flank up from the spigot's foot
PEAK_CRANKCASE = 0.1    # bar: the crankcase's pressure the cover's seals hold (blow-by, the PCV's valve shut)
