"""Dimensions the crank's parts share (mm). The crank's own axes: z along the crank's axis (the engine's x: the same
numbers), its first throw toward +y (the engine's +z at crank 0: cylinder 1 at top dead centre); the crank sub-assembly
is placed turned onto the engine's x (`axis="+x"`), so its own x is the engine's y."""
from model.dims import BLOCK_FRONT, BLOCK_REAR

NOSE_SEAL_D = 38.0      # the journal through the block's front wall and the oil pump's back plate, and under the
# pump's inner rotor (its two flats there)
SEAL_D = 33.0           # forward of the rotor, the front seal's journal through the pump housing's front wall: under
# the flats (34mm across), so the inner rotor slides off forward over it, as it goes on
NOSE_D = 32.0           # the nose: the sprocket and the pulley on one key
NOSE_SEAL_END = BLOCK_FRONT - 38.0   # -226: the seal journal's end (through the block's front wall and the oil
# pump's housing, the pump's inner rotor on its flats), the sprocket's back face
SPROCKET_W = 28.0       # the cam belt sprocket's width along the axis: the 25mm belt + 3mm, unflanged (Gates Table 23)
PULLEY_HUB = 38.0       # the crank pulley's hub along the axis (its rim 16mm clear of the sprocket: the covers)
NOSE_END = NOSE_SEAL_END - SPROCKET_W - PULLEY_HUB   # -292: the nose's end
KEY_L = 50.0            # the nose's key: DIN 6885-1 10 x 8 x 50 (the sprocket's 28 and the pulley's hub)
CENTRE_BOLT = "M14x1.5" # the pulley's centre bolt, into the nose's end

REAR_JOURNAL_END = BLOCK_REAR + 2.0  # 190: main 5's journal runs on out through the block's rear wall
FLANGE_D = 76.0         # the flywheel flange (its rim the rear seal's journal)
FLANGE_START = REAR_JOURNAL_END     # 190: the flange, 2mm behind the block's rear face
FLANGE_END = FLANGE_START + 14.0    # 204: the flywheel's seat
FLYWHEEL_BOLT_PCD = 56.0
FLYWHEEL_BOLTS = 6
SPIGOT_D = 40.0         # the flywheel's spigot on the flange's end
SPIGOT_H = 6.0

CHEEK_PIN_R = 27.0      # a cheek's round end about its pin
CW_R = 62.0             # the counterweight's radius (clear of the piston's skirt at BDC: 68)
CW_HALF = 60.0          # the counterweight's half angle off the throw's opposite (deg)
OIL_HOLE = 6.5          # the oil drillings, main to pin

FLYWHEEL_D = 276.0      # the flywheel (its ring gear's teeth not drawn: a disc to the tips)
FLYWHEEL_T = 24.0
PULLEY_D = 140.0        # the crank pulley (a 6PK ribbed belt's, later)
PULLEY_RIM = 22.0       # its rim's width along the axis
SPROCKET_TEETH = 21     # the cam belt sprocket: 21 teeth, HTD 8M (model/timing/dims.py)
PUMP_FLATS = 34.0       # the seal journal's two flats across, under the oil pump's inner rotor (model/lubrication)
