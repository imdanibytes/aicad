# Propellers

A propeller for a drone, from the thrust it must give: the `propeller` kit works out its blades, makes them a solid part, and checks what it lifts, what its motor draws and how hard its blades are stressed. The full reference is `uv run aicad help propeller`. [Back to the guide](README.md)

## From a thrust to a checked part

Say how much one propeller must lift to hover, how large it is and how fast it should turn. A drone of 1.2kg on four rotors asks 2.94N of each. The motor's three figures come from its maker's page.

```toml project.toml
[project]
process = "sls"
material = "pa12"

[materials.pa12]
modulus = 1650
yield_strength = 48
```

```python
"""One rotor of a 1.2kg four-rotor drone: a 254mm (10in) propeller in sintered nylon on a 920rpm/V motor."""
from aicad import A, Assembly, N, V, mm, rpm
from aicad.kits import propeller

BLADES = propeller.shape(thrust=2.94 * N, diameter=254 * mm, speed=7000 * rpm)
MOTOR = propeller.Motor(920, idle=0.8 * A, full=(16 * V, 16.4 * A, 9857 * rpm), most=17 * A)


class Rotor(Assembly):
    def build(self):
        self.prop = propeller.Propeller(shape=BLADES, hole=6 * mm)

    def checks(self):
        on = dict(motor=MOTOR, volts=(14 * V, 16.8 * V))
        yield propeller.flies_ok(self.prop, **on, thrust=2.94 * N, reserve=1.75)
        yield propeller.blades_ok(self.prop, **on, margin=3)


__main_part__ = Rotor
```

`propeller.shape` gives the blade that wastes least at that thrust and speed. `BLADES.other_hand()` is its mirror image, and a four-rotor drone needs two of each.

- **`propeller.flies_ok`** finds the speed, the power and the throttle the propeller hovers at. It fails where the propeller can't lift `reserve` times its share of the weight on a nearly flat battery (`propeller-thrust`), where the motor draws more than it bears on a full one (`propeller-current`), and where the tips pass 0.7 of the speed of sound (`propeller-tip-speed`). What stands in the propeller's air takes some of its lift. The check reads that off the assembly whose `checks()` it is in and names it, so declare it where the arms and the body are, not on a rotor by itself as above. `alone=True` leaves it out, for a propeller on a thrust stand.
- **`propeller.blades_ok`** bends the blades under the air and their own spin, as fast as the motor can turn them, and holds the highest stress to the material's strength over `margin` (`propeller-stress`).

A nylon blade is soft. The one above turns 8deg coarser at its tips flat out, so it lifts more and draws more than its drawn shape would, and both checks count that. The part's material therefore needs a `modulus` and a `yield_strength`.

## Changing it

- **Too little thrust:** a larger diameter, or a stronger motor.
- **Too much current:** a faster `speed=`, which gives the blades less pitch, or a smaller diameter.
- **Too much stress:** thicker sections (`thick=(0.18, 0.12)`) or a stiffer material.
- **Quieter, and longer in the air:** a larger diameter and a slower `speed=`, as far as the motor's current allows.

- **Another height, or another planet:** `propeller.shape(..., air=Surroundings(altitude=3000 * m))` shapes the blades for that air, and a sim's `surroundings=` checks them in it ([A whole system](systems.md)). `thrust=` is yours to give, so on Mars give the lift Mars's gravity asks for.

## Blades you already have

Measure them and give their shape: `propeller.BladeShape(diameter, hub, blades, radii, chords, pitches, thicks, cambers=)`, in mm, degrees and shares of the chord. A camber is how far the middle of a section rises over its straight chord. Give it: blades sold for drones have 3 to 8%, `cambers` left out means 4%, and a DJI Phantom 3's blades, at 7.5%, lift about a seventh more than that says.

## How far to trust it

Every answer is a range, and a check holds its worse end. The sums are blade element momentum theory with sections worked out by XFOIL and what a blade loses by being wide by a vortex lattice, and nothing in them is fitted. The range is how far they were out on what was measured:

| Measured | Thrust, of what was reckoned | Power |
|---|---|---|
| Nine propellers alone, 5 to 15 inch: five of drones by NASA, four by the [University of Illinois](https://m-selig.ae.illinois.edu/props/propDB.html) | 0.90 to 1.20 | 0.93 to 1.41 |
| Those five drones whole, less what the kit finds their bodies and arms take | 0.86 to 1.13 | not measured |

- **The power is more often reckoned too low than too high,** by a tenth on average, and most for small or strongly curved blades.
- **A whole drone loses more than the kit finds.** Those five lifted 4 to 12% less than their propellers did alone. The kit finds 2 to 5% of it, the air's push on what stands under the blades, and what takes the rest is not known. The low end of the range counts all of it, the likely figure only what was found.
- **One propeller falls outside:** the Slow Flyer 10x4.7, whose sections' curve isn't published. Taken at 4%, it gave 1.22 to 1.29 of the thrust for 1.22 to 1.54 of the power.

NASA's are from [TM-2018-219758](https://rotorcraft.arc.nasa.gov/Publications/files/Russell_1180_Final_TM_022218.pdf). `tests/propeller/test_benchmarks.py` holds all of them, and the blade's bending against a finite element run.

The kit does not read noise, sideways flight and wind, propellers beside or under each other, ducts, water, fatigue, knocks, or the corner where a blade meets its hub. It says how the blades ring, and leaves it to you to keep the frame away from that. Spin a new propeller up behind a guard before you stand near it.

[examples/drone/](../../examples/drone/) is the pair above, with the other blades that were considered (`parts/rotors.py`), and a whole drone on larger blades (`parts/drone.py`). A boat's propeller, shape only, is in [examples/organic/](../../examples/organic/).
