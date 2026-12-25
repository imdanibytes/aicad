"""The propellers of a 1.2kg four-rotor drone, 254mm (10in) across: the propeller kit's example. Each is worked out from the
thrust it must give, and checked on its motor.

Intake:
- Purpose: a camera drone of 1.2kg with everything on it, on a frame about 450mm between motors (assumed: the commonest size
  to build at home, and the largest propeller it takes is 10in).
- Motor: T-Motor's AIR2216II, 920rpm per volt, on a 4-cell battery (assumed: the usual match for that size, and its maker
  publishes a full table of thrust, current and speed: https://store.tmotor.com/goods.php?id=1220).
- Each propeller carries a quarter of the weight, 2.94N. Flat out on a nearly flat battery it likely gives over twice that, the
  usual rule for a drone that films and does not race, and is sure of 1.75 times (assumed enough).
- Process: laser-sintered PA12 (assumed: the way most print services make a thin part in one piece).
- Two of each hand, held on the motor's 6mm threaded adapter by its nut (assumed).

Options considered (hovering, and flat out on a full battery, at the likely figures):
1. Blades for 7000rpm, 88mm of pitch: 39W to hover, up to 16.3A, sure of 1.77 times the weight. Chosen: the motor stays inside its 17A.
2. Wider blades for 6000rpm: 36W to hover, and up to 18.3A, more than the motor bears.
3. Three blades 203mm across, for a tighter frame: 44W to hover, and no more than 1.37 times the weight to be sure of.

How it is made: each propeller in one piece, flat in the bed, its hub's flat face down, with no supports. The nylon is soft: flat out
the tips bend 8mm and turn 8deg coarser, and the checks count what that adds to the thrust and the current. Spin a new one up
behind a guard before you stand near it.

    uv run aicad build examples/drone/parts/rotors.py
"""
from aicad import Assembly, A, N, V, mm, rpm
from aicad.kits import propeller

WEIGHT = 1.2 * 9.81 * N
SPEED = 7000 * rpm
MOTOR = propeller.Motor(920, idle=0.8 * A, full=(16 * V, 16.37 * A, 9857 * rpm), most=17 * A, name="T-Motor AIR2216II KV920",
                        source="store.tmotor.com/goods.php?id=1220, with its T1045 propeller")
BATTERY = (14 * V, 16.8 * V)  # 4 lithium cells, nearly flat under load and fully charged
BLADES = propeller.shape(thrust=WEIGHT / 4, diameter=254 * mm, speed=SPEED)


class Rotors(Assembly):
    """One propeller of each hand, side by side as they are printed: a drone takes two of each."""

    def build(self):
        self.left = propeller.Propeller(shape=BLADES, hole=6 * mm)
        self.right = propeller.Propeller(shape=BLADES.other_hand(), hole=6 * mm).at(0 * mm, 45 * mm, 0 * mm)

    def checks(self):
        on = dict(motor=MOTOR, volts=BATTERY)
        for prop in (self.left, self.right):
            yield propeller.flies_ok(prop, **on, thrust=WEIGHT / 4, reserve=1.75)
            yield propeller.blades_ok(prop, **on, margin=3)


__main_part__ = Rotors
