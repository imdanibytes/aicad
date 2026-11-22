from aicad import mm
from aicad.kits import mech

from model.dims import PLATE_T

FOOT_H = 8 * mm  # rubber feet's height (assumed: lifts the plate clear of the desk, a typical bumper)
PLATE_TOP = FOOT_H + PLATE_T  # world z of the plate's top face
J1_BEARING = mech.B6205  # 25 x 52 x 15 deep groove (catalogue): the largest bore the pulley hub can take
J1_PINION = 16  # GT2 teeth on the motor
J1_GEAR = 80  # GT2 teeth on the turntable: 5:1, the brief's 4:1 or more
J1_CENTRE = 100.0 * mm  # motor axis to the J1 axis: set so the belt's path is the 300mm stock loop (see belt_ok);
# the motor's body (21mm half-width) clears the tower (72mm)
J1_MOTOR_FACE_Z = 62 * mm  # world z of the J1 motor's flange face: its 40mm body then clears the flange
WING_T = 6 * mm  # thickness of the printed plate the motor hangs from
J1_BELT_Z = J1_MOTOR_FACE_Z + WING_T + 10 * mm  # world z of the belt's plane: over the wing, 5.5mm hub + 1mm flange + half the face
BEARING_LIP = 2.5 * mm  # the housing's lip under the bearing (the seat's shoulder)
FLANGE_TOP = J1_BELT_Z + 4.5 * mm  # the large pulley's upper flange: half the 7mm face and a 1mm flange over the belt plane
BEARING_BOTTOM = FLANGE_TOP + 1.5 * mm + BEARING_LIP  # the lip sits 1.5mm over the pulley's flange
HOUSING_TOP = BEARING_BOTTOM + J1_BEARING.width  # world z of the housing's top face
TURNTABLE_Z = HOUSING_TOP + 1 * mm  # world z of the turntable's underside, 1mm clear of the housing
HUB_LENGTH = TURNTABLE_Z - FLANGE_TOP  # the large pulley's hub: from its flange up to the turntable
HOUSING_SCREW_XY = 38 * mm  # the housing's four M4 screws, at (+-38, +-38)mm: 54mm from the axis
FOOT_XY = 112 * mm  # the feet stand at (+-112, +-112)mm: their 10mm pads end at 122mm, inside the 125mm half of a 250mm square
