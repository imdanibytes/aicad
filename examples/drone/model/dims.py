"""The drone's shared numbers, mm unless said. Its axes: x forward, y to its left, z up; z 0 is the arms' centre line, and
the middle of the airframe is over the origin. An arm is drawn along its own x, from the drone's middle outward."""
from aicad import N, V, kg

# what it must do
WEIGHT = 1.378 * kg                 # everything on it, battery and camera too: `Drone.checks` weighs the model against it
SHARE = WEIGHT.value / 1000 / 4 * 9.81 * N  # what one propeller carries, hovering
RESERVE = 1.85                      # times its share: what each can lift flat out on a nearly flat battery

# the propellers' places
REACH = 195.0                       # a motor's axis from the drone's middle: tips 22mm apart, 68mm clear of the middle
PROP_D = 254.0                      # 10in

# the battery's volts where a motor gets them
LOADED = (13.4 * V, 16.5 * V)       # flat out: all four on a nearly flat battery, one alone on a full one; the circuit in
                                    # `model/drone.py` is held to it

# the arm
TUBE_OD, TUBE_WALL = 25.0, 1.0      # `parts/arm.py`: a 20mm tube rings inside the propellers' speeds
TUBE_IN, TUBE_OUT = 30.0, 177.0     # its two ends, from the drone's middle
CLAMP_IN, CLAMP_OUT = 34.0, 54.0    # the two clamp halves that hold it between the plates
CLAMP_W = 36.0
CLAMP_SCREWS = ((38.0, 14.0), (50.0, 14.0), (38.0, -14.0), (50.0, -14.0))  # along the arm, across it
SPLIT = 0.25                        # each half stops this short of the tube's centre line, so the screws close on the tube

# the plates
GAP = 29.0                          # between the two plates: the clamps' height
PLATE_T = 1.5
PLATE_TOP = GAP / 2 + PLATE_T       # the top plate's top
PLATE_END, PLATE_HALF = 57.0, 19.5  # the plates' outline: how far it reaches along an arm, and its half width there
STACK = 30.5 / 2                    # the boards' screws, the usual 30.5mm square
VIDEO = 25.5 / 2                    # the video transmitter's

# the motor's mount
SEAT = 16.5                         # the face the motor stands on, over the tube's centre line
SLEEVE_IN, SLEEVE_OUT = -40.0, -20.0  # the sleeve round the tube, from the motor's axis

# the legs
LEG_AT = 140.0                      # from the drone's middle
GROUND = -78.5                      # the feet's undersides
PAD = 4.0                           # the pad between the bottom plate and the battery: past the screws' heads

# the boards on the top plate, over its top
ESC_UP = 8.0                        # the speed controllers' board, on spacers
FC_UP = 19.6                        # the flight controller, on spacers over that
PCB = 1.6                           # how thick each board is
