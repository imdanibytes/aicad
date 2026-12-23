"""Dimensions the lubrication's parts share (mm), in the engine's axes.

The oil pump: a gerotor in a cast aluminium housing on the block's front face, round the crank's seal journal (its
inner rotor on the journal's two flats, crank driven at crank speed). The housing, back to front along -x: its back
wall (the journal through it at its nominal, a running fit), the rotors' cavity, the kidney ports cut in the cavity's
front wall, the drillings that join them to the pickup, the filter and the block's main gallery, and the front face;
its outline (front view, (y, z)) reaches out to the exhaust side for the spin-on filter's boss and up over the
gallery's front mouth.

The oil's path: the strainer in the sump's well -> the pickup tube -> its flange on the housing's underside -> the inlet
drilling -> the inlet kidney -> the rotors -> the outlet kidney -> the cross drilling (plugged at the housing's side)
-> the filter boss's feed and annular groove -> the filter -> its centre nipple (3/4-16 UNF) -> the return drilling
-> the riser drilling (plugged at the housing's top) -> the gallery mouth (an O-ring face gland on the block) -> the
block's main gallery -> its five feeds to the main bores' crowns -> the upper shells' oil holes and grooves -> the
crank's cross-drilled mains -> the pins' drillings -> the big ends; and from the gallery the two cross drillings at
the block's ends (plugged at the boss) -> the risers up the deck -> the gasket -> the head's risers -> its galleries
-> the cam journals' feeds."""
from model.dims import BLOCK_FRONT, SUMP_Z

# --- the gerotor (an 8-lobe inner rotor in a 9-lobe outer one: an epitrochoid's, model/lubrication/gerotor.py) -----
LOBES = 8               # the inner rotor's lobes (the outer has 9)
GEN_R = 38.0            # the outer rotor's lobe circles' pitch radius
ECC = 3.0               # the eccentricity: the outer rotor's centre off the crank's axis (along +z)
ROLLER_R = 7.0          # the outer rotor's lobe circles' radius
CLEAR = 0.06            # the rotors' clearance (the inner rotor's profile offset in by it)
OUTER_D = 92.0          # the outer rotor's outside (its cavity's bore, H7: a running fit drawn at nominal)
ROTOR_W = 12.0          # both rotors' width (the cavity's depth)

# --- the housing, along x -----------------------------------------------------------------------------------------
PLATE_T = 5.0           # the back plate (steel, between the housing and the block: the cavity's back wall)
HOUSING_BACK = BLOCK_FRONT - PLATE_T         # -193: the housing's back face, on the plate
CAVITY_BACK = HOUSING_BACK                   # the rotors' cavity, machined into the housing's back face
CAVITY_FRONT = CAVITY_BACK - ROTOR_W         # -205
KIDNEY_FRONT = CAVITY_FRONT - 12.0           # -217: the ports, 12mm into the cavity's front wall
HOUSING_FRONT = BLOCK_FRONT - 36.0           # -224
# the housing's outline seen from the front, (y, z), anticlockwise from the intake side's foot: its bottom on the
# block's sump face (the sump's flange under it across the front), up over the rotors, out over the block's gallery
# mouth, and out to the exhaust side for the spin-on filter's boss (past the block's side)
OUTLINE = ((92.0, SUMP_Z), (92.0, -30.0), (54.0, -20.0), (54.0, 36.0), (24.0, 66.0), (-20.0, 68.0), (-62.0, 86.0),
           (-62.0, 92.0), (-92.0, 92.0), (-92.0, 30.0), (-152.0, 25.0), (-152.0, SUMP_Z))
KIDNEY_R = 34.5         # the kidney ports' centres off the outer rotor's centre, either side
KIDNEY_D = 14.0         # each a round port 12mm into the cavity's front wall
PORT_X = -212.0         # the drillings that meet the kidneys: in the front wall, through the ports' middle
PORT_D = 10.0
INLET = (KIDNEY_R, ECC)          # (y, z): the inlet's port on the +y side, the outlet's on -y
OUTLET = (-KIDNEY_R, ECC)
SIDE_Y = -152.0         # the housing's exhaust-side face: the outlet's cross drilling and the return's, plugged
SIDE_PLUG = "DIN 908 M14x1.5"
TOP_Z = 92.0            # the housing's top over the gallery: the riser's drilling, plugged
TOP_PLUG = "DIN 908 M12x1.5"
# the spin-on filter's boss on the housing's front face, on the exhaust side: its centre, the annular groove round the
# nipple (the filter's inlet holes over it), the feed from the outlet's cross drilling into the groove's top, and the
# return from the nipple's bore back to the riser
FILTER_Y = -112.0
GROOVE = (13.0, 26.0)   # the groove's inner and outer radius, 3mm deep
FILTER_Z = ECC - (GROOVE[0] + GROOVE[1]) / 2   # the groove's top on the outlet's cross drilling
RETURN_X = -202.0       # the return's cross drilling and the riser: its M14 plug's thread 2mm in from the back face
RETURN_D = 10.0
GALLERY_MOUTH = (-77.0, 76.0)   # the block's main gallery (model/block/dims.py GALLERY_Y, GALLERY_Z)
FILTER_THREAD = "3/4-16 UNF"
NIPPLE_L = 30.0         # the nipple: 18 into the housing, 12 out for the filter
NIPPLE_IN = 18.0
NIPPLE_BORE = 10.0
FILTER_D = 76.0         # the filter: Ø76 x 100 (the class of a 1.6 litre's, e.g. a Mann W 712 size)
FILTER_L = 100.0
HOUSING_BOLTS = ((60.0, -31.0), (-54.0, -30.0), (-64.0, 54.0), (14.0, 58.0))   # M8 into the block's front wall: clear
# of the cavity, the riser's drilling (y -77), the main cap's register (|y| < 48 under the axis), and with their heads
# clear of the belt's runs and the idler (the heads stand in front of the housing, in the belt's plane); the low two
# over the ledge (z -42), so their sockets come straight off forward over it, and clear of the filter's can and the
# lower cover's posts (18mm)

# --- the sump: a pressed steel pan (process sheet: a base and four walls bent up, flanges bent out) ----------------
SUMP_T = 1.5
SUMP_FRONT = -245.0     # its flange's outside at the front, under the housing's ledge (LEDGE)
SUMP_REAR = 188.0
SUMP_HALF = 94.0        # its flange's outside, each side
# the flange's width at each edge: the bolted sides' and front's wide enough to keep each hole 2.5t + r from its bend
# and 2t from the blank's edge (the sheet kit's lines), the rear's unbolted
RIM_SIDE, RIM_FRONT, RIM_REAR = 20.0, 19.0, 12.0
LEDGE = (-245.0, -42.0)  # the housing's ledge forward under the belt: to x -245, up to z -42 (the sump's front flange)
SUMP_FLOOR = -150.0     # the base's underside
GASKET_T = 1.0          # the sump gasket (cork-rubber), between the flange and the block's sump face
SUMP_BOLTS_X = (-206.0, -175.0, -86.0, 0.0, 86.0, 165.0)   # M6, each side: under the block's bulkheads (the skirt
# is 6.5mm between the bays) and the housing's foot
SUMP_FRONT_BOLTS = (-60.0, 0.0, 60.0)   # across the front flange, into the housing's ledge (at x FRONT_BOLT_X)
FRONT_BOLT_X = SUMP_FRONT + 6.5
SUMP_BOLT_Y = 87.25     # 9.75 out from the side wall's bend, 6.75 in from the flange's edge
DRAIN_X, DRAIN_Y = 80.0, 0.0
DRAIN_PLUG = "DIN 908 M14x1.5"

# --- the pickup ---------------------------------------------------------------------------------------------------
PICKUP_Y = INLET[0]
PICKUP_D = 18.0         # the tube's outside (1.2mm wall)
PICKUP_WALL = 1.2
STRAINER = (-120.0, PICKUP_Y, -138.0)  # the strainer's mouth (its face 10mm over the base's inside)
STRAINER_D = 60.0

# --- the dipstick: its tube down the intake side into the sump's wall --------------------------------------------
DIPSTICK_X = -44.0     # rearward of main 2's mount boss and bracket (x -116 to -56, drafted): the tube 7mm clear
