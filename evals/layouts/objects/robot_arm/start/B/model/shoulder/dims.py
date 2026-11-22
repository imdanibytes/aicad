from aicad import mm

H2 = 110 * mm  # J2 axis over the turntable's underside: the 304T pulley's flange (98.5mm radius) clears the turntable by 5mm
J2_PINION = 16  # GT2 teeth on the J2 motor
J2_GEAR = 304  # GT2 teeth on the J2 shaft: 19:1, the brief's 4:1 or more, set by the torque at J2 (arm.py's check)
J2_CENTRE = 138.5 * mm  # motor axis to J2 axis: set so the belt's
# path is the 660mm stock loop
CHEEK_T = 10 * mm  # the printed cheeks' thickness: holds the 7mm bearing and a 3mm lip
CHEEK_IN = 52 * mm  # y of a cheek's inner face: the upper arm's 48mm gap and its links' 4mm plus 2mm clear
PULLEY_Y = CHEEK_IN + CHEEK_T + 0.5 * mm  # y where the pulleys' hubs start, 0.5mm outside the right cheek
J2_MOTOR_LENGTH = 48 * mm
