"""A four-rotor drone that carries a camera for about twenty minutes: the whole of it, wired, down to its screws.

Intake:
- Purpose: a camera drone to build at home, big enough to fly quietly on one large battery (assumed). Its size follows from the
  propeller: 254mm (10in) is the largest a common 2216 motor turns, and 390mm between opposite motors leaves 22mm between tips.
- Payload: DJI's O4 Air Unit Pro, a camera and its video transmitter in one kit (assumed: 36g, and its maker publishes sizes).
- Weight: 1.38kg with everything on it. `Drone.checks` weighs the model against what the propellers were worked out for.
- Battery: Tattu's 5200mAh 4-cell pack. At a likely 43W a motor and 12W for the electronics it hovers about 20 minutes on 80%
  of its 77Wh, and 10 in the worst case the propeller sums allow. aicad does not work out a flight time: this is by hand.
- Each propeller is sure of 1.5 times its share of the weight on a nearly flat battery, with the body and arms in its air, and
  likely gives 2.4 times.
- Boards: a flight controller and a four-in-one motor controller, both Holybro's: they publish drawings.

Options considered:
1. Aluminium tubes for arms, 25 x 1mm. Chosen: the solid kit reads them, and they weigh 120g together. Tubes of 20 x 1mm save
   22g, but with them the arms ring at 159Hz, inside the propellers' speeds. Carbon would save about 50g, but its strength
   runs along the fibres and aicad has no such material for that check.
2. Blades for 6750rpm. Chosen over 7000rpm, sure of less, 1.5 times with nothing in hand, and over 6500rpm, which may take more
   than the motor's 17A on a full battery.
3. The video transmitter against the aluminium top plate, not in the canopy: it makes the most heat of the small electronics.

How it is made: the nylon parts are laser sintered, one print service's order; the plates are laser cut from 1.5mm sheet; the
four motor mounts are milled. Set the motor controllers' current limit to 14.5A a motor before flying (`model/propulsion/specs.py`
says why), and spin the propellers up behind a guard first.

Where things are: `model/` has a file for each part, by what it belongs to; `model/arm.py`, `model/avionics/stack.py` and
`model/avionics/camera_head.py` are its assemblies, `model/drone.py` the whole. The slow checks have files of their own here:
`parts/arm.py` its strength, `parts/hover.py` its heat.

    uv run aicad build examples/drone/parts/drone.py --level fast
"""
from model.drone import Drone

__main_part__ = Drone
