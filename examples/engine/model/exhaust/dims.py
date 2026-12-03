"""Dimensions the exhaust's parts share (mm), in the engine's axes.

The gas's path: the two exhaust valves of a cylinder -> the head's two ports -> the gasket's window -> the manifold's
port block, a cored chamber the width of the two mouths -> its primary, out from the head, bent down and in toward
the middle -> the collector's chamber, where the four primaries end side by side (4 into 1) -> its outlet down through
the downpipe's flange. The manifold hangs on five M8 studs in the head's face with nuts; a sheet heat shield over it
on four bosses cast on the port blocks' tops."""
from model.dims import CYL_X
from model.head.dims import MANIFOLD_Y, port_mouth

GASKET_T = 1.0          # the gasket, compressed: multi-layer stainless steel, three layers, the outer two beaded
FLANGE_BACK = -(MANIFOLD_Y + GASKET_T)   # -63: the flange's face on the gasket
FLANGE_T = 14.0
FLANGE_FRONT = FLANGE_BACK - FLANGE_T    # -77: where the nuts seat
FLANGE_X = 182.0
FLANGE_Z = (212.0, 268.0)
MOUTH_Z = port_mouth(-1)[1]   # 244.45: the head's exhaust ports' centres in its face
WINDOW = (58.5, 30.0)   # each cylinder's window round its two Ø23 mouths (2 x 17.25 + 23 and 1mm; the mouths'
# ellipses 25.2 high)
BLOCK_END = -105.0      # (y) the port blocks run out to here
BLOCK_WALL = 5.0        # cast iron: 5mm walls
PRIMARY_D = 28.0        # bore
PRIMARY_WALL = 5.0
PRIMARY_START = -88.0   # (y) inside its block's chamber
PRIMARY_Y = -140.0      # out to here, then down and in to the collector
PRIMARY_BEND = 40.0
PRIMARY_END_X = (-48.0, -16.0, 16.0, 48.0)   # where each cylinder's primary ends in the collector, side by side
COLLECTOR = (-75.0, 75.0, -165.0, -115.0, 95.0, 150.0)   # the collector's outside (x, x, y, y, z, z), 6mm walls
COLLECTOR_WALL = 6.0
PRIMARY_END_Z = COLLECTOR[5] - COLLECTOR_WALL - 6.0      # 138: the primaries' bores end 6mm into its chamber
OUTLET_D = 45.0
OUTLET_FLANGE = (110.0, 70.0, 12.0)     # the downpipe's flange under the collector: x, y, thick
OUTLET_Z = COLLECTOR[4] - OUTLET_FLANGE[2]   # 83: its face
OUTLET_STUDS = (-42.0, 42.0)            # (x) the downpipe's two M10 studs' taps
STUD = 25.0             # DIN 835 M8 x 25 studs (the metal end 2d, 16mm, into the head's aluminium)
STUD_END = 16.0         # its metal end, 2d
NUT = "ISO 4032 M8"
STUD_TORQUE = 22.0      # N m: the nuts (8, copper-plated; assumed: a maker's figure governs)
# the heat shield: a 1.2mm aluminised steel sheet over the manifold, on four bosses on the port blocks' tops
SHIELD_Z = 276.0        # its underside (6mm under the head's shoulder at its inner edge)
SHIELD_T = 1.2
SHIELD_Y = (-88.0, -172.0)   # its plate's inner edge and its flange's outer face
SHIELD_X = 170.0
SHIELD_DROP = 115.0     # the flange's height down the outside
BOSS_Y = -102.0        # (y) the bolts' heads (11mm across corners) clear of the head's shoulder over them (y -93.5)
BOSS_X = tuple(x - 15.0 * (1 if x > 0 else -1) for x in CYL_X)  # each 15mm in from its cylinder's line: a key
# straight up from each bolt clears the head's cover lugs (x +-50, +-150, R12) over the port blocks
BOSS_D = 16.0
SHIELD_BOLT = 12.0      # ISO 4017 M6 x 12 through the shield, 10.8 into each boss's tap
PEAK_PULSE = 3.0        # bar: the exhaust's peak pressure in the ports at full load (gauge; the blowdown's pulse)
