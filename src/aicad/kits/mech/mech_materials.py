"""The mech kit's pseudo-materials (open core O5; spec §2 "Pseudo-materials"): effective densities of its bought motion
parts' envelopes (a stepper, a rolling bearing, a GT2 belt, a hobby servo), so each solid body weighs what the part
does. Family `pseudo` (`aicad.materials.pseudo`).

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.materials.pseudo import fitted, pseudo

MATERIALS = (
    # a stepper's 280g over mech.Nema(17)'s 40mm body (73.9cm³; Leison/Hanpose 17HS4401: its 34 and 48mm
    # motors read 240 and 334g against 220 and 350g)
    fitted("stepper_motor", 3.79, "fitted so mech.Nema(17, 40mm) weighs a NEMA 17-40's 280g; a NEMA 23-55's "
           "~575g from it is an estimate"),
    # typical: an LM8UU's about 14g and a 608's about 12g over their solid rings (3.03 and 2.31cm³: 14.9 and 11.3g)
    fitted("rolling_bearing", 4.9, "fitted so an LM8UU's and a 608's solid rings weigh about their typical 14g and "
           "12g: 14.9g and 11.3g"),
    # typical: a GT2 belt's 11.0 g/m (ISC's Gates 2MGT-06 weights) over its 6 x 1.38mm section (G2b)
    fitted("gt2_belt", 1.33, "a GT2 belt's 11.0 g/m over its 6 x 1.38mm bounding section"),
    # typical: effective densities, so Servo("SG90")'s body weighs TowerPro's 9g and Servo("MG90S")'s its 13.4g
    # (its metal gears; G2b: the Servo part reads the one named for its spec)
    pseudo("servo", 1.15),
    pseudo("servo_mg90s", 1.60),
)
