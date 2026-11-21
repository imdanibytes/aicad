"""The mech kit's catalogue (open core spec §4.7): bought motion parts and their sourced data, steppers and DC motors,
couplers, lead and ball screws, rods, linear bearings, rails and carriages, ball bearings and pillow blocks, GT2
pulleys, idlers and belts, servos. `aicad.kits.mech` exports them (`from aicad.kits.mech import Nema, LM8UU`); `aicad
catalog` finds their rows (`Kit.rows`) and classes. Pure Python: never imports OCP or `aicad.kernel`."""
