from aicad import mm

LINK_T = 4 * mm  # the upper arm's aluminium plates
LINK_Y = 26 * mm  # a link's centre plane: y = +-26, its inner face 24mm from the middle
GAP = 2 * (LINK_Y - LINK_T / 2)  # the 48mm between the links
J3_PINION = 16
J3_GEAR = 192  # 12:1 (the brief's 4:1 or more), set by the torque at J3 (arm.py's check)
J3_CENTRE = 149.36 * mm  # motor axis to J3 axis, set so the belt is the stock loop
PULLEY_Y = LINK_Y + LINK_T / 2 + 0.5 * mm  # where the J3 pulleys' hubs start: 0.5mm outside the right link
