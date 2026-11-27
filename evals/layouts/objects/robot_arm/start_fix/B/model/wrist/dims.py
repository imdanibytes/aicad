from aicad import mm

from model.dims import HOBBY_SERVO, J5_FROM_J3, LU, REACH

J5_TO_FLANGE = REACH - LU - J5_FROM_J3  # J5 axis to the flange's face: 100mm
FLANGE_T = 10 * mm  # the printed flange
FLANGE_START = J5_TO_FLANGE - FLANGE_T  # 1mm clear of the wrist body's face
BODY_END = FLANGE_START - 1 * mm  # the wrist body's front face
J6_BASE = BODY_END - HOBBY_SERVO.case_h  # the J6 servo's base: its case then ends at the body's face
