"""Shared numbers: the gear specs and the housing's frame. World axes: the wheel's shaft is +z through the origin, the
worm's axis runs along +y at x = the centre distance, the rack runs along x at y = -18 (pitch line), z 6 to 14."""
from aicad import mm
from aicad.kits import mech

DRIVE = mech.WormPair(module=1.5*mm, starts=1, wheel_teeth=30, worm_d=14*mm)  # 30:1, centre distance 29.5mm
PINION = mech.GearSpec(24, 1.5*mm)  # 36mm pitch, 39mm tip
RACK = mech.Mesh(PINION, mech.RackSpec.of(PINION))  # 113.1mm of rack per pinion turn
GEAR_W = 8*mm  # wheel, pinion and rack width
WORM_LEN = 26*mm
RACK_TEETH = 49
RACK_LEN = RACK_TEETH * RACK.travel_per_turn / 24  # 230.9mm
RACK_H = 10*mm
