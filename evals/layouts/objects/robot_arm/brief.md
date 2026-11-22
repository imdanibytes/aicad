# A desktop robot arm

I want a desktop six-axis robot arm I can make myself: printed parts in PETG, aluminium plates I can have cut, and
bought motors, bearings, belts and screws. It should lift **1 kg** at a reach of **450mm**, measured from the
shoulder's axis to the tool flange with the arm stretched out level. It sits on a desk, so it must not tip over with
that load stretched out in any direction, and its base must fit in a **250 x 250mm** square.

The joints:

- **J1, base yaw**: the whole arm turns about a vertical axis, at least ±150deg.
- **J2, shoulder pitch** and **J3, elbow pitch**: at least ±90deg each.
- **J4, forearm roll**, **J5, wrist pitch**, **J6, wrist roll**: at least ±90deg each.

J1 to J3 are each driven by a NEMA 17 stepper through a GT2 belt reduction of at least 4:1; J4 to J6 by hobby
servos. Every joint turns on bearings, never on a printed bore. On the flange there is a small parallel-jaw gripper,
driven by a servo, that opens to at least 40mm.

Build it to exactly this parts tree, using these names for the assemblies and parts (a part name used more than once
is one part class placed several times):

```
arm                         the whole arm (the main assembly)
  base                      sub-assembly
    base_plate              aluminium plate, 6mm, the arm's foot
    base_housing            printed, holds the J1 motor and bearing
    foot (x4)               printed or rubber feet
    j1_motor                NEMA 17 stepper
    j1_pulley_small         GT2 pulley on the motor
    j1_pulley_large         GT2 pulley on the turntable
    j1_belt                 GT2 belt
    j1_bearing              the turntable's bearing
  shoulder                  sub-assembly: turns on J1
    turntable               aluminium plate, 6mm
    shoulder_cheek (x2)     printed, the two sides carrying J2
    j2_motor, j2_pulley_small, j2_pulley_large, j2_belt
    j2_shaft                steel shaft
    j2_bearing (x2)
  upper_arm                 sub-assembly: turns on J2
    upper_link (x2)         aluminium plate, the two sides of the upper arm
    upper_spacer (x2)       printed, holding the links apart
    elbow_housing           printed
    j3_motor, j3_pulley_small, j3_pulley_large, j3_belt
    j3_shaft
    j3_bearing (x2)
  forearm                   sub-assembly: turns on J3
    forearm_tube            printed
    j4_servo
    j4_bearing
    roll_housing            printed, turns on J4
  wrist                     sub-assembly: on the roll housing
    wrist_body              printed
    j5_servo
    j6_servo
    flange                  printed tool flange, turns on J6
  gripper                   sub-assembly: on the flange
    gripper_body            printed
    jaw (x2)                printed
    gripper_servo
    guide_rod (x2)          steel rods the jaws slide on
```

Write down any size you choose that I haven't given, with your reason.
