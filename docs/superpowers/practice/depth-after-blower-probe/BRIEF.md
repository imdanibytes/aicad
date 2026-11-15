# Blower probe: the brief

aicad at master 2a67f56f, 2026-11-15. Project folder: `docs/superpowers/practice/depth-after-blower-probe/project/`.

Design a centrifugal blower for a small fume extractor, printed in PETG on a 250 x 250mm bed, driven by a bought motor.

- **The impeller:** about 120mm across, 12 to 16 backward-curved blades between a hub disc and a front shroud with a round inlet eye. The blades must be real curved blades (an arc or an airfoil-like section), not flat plates, and they should lean back against the rotation. A hub that takes the motor's shaft (a 5mm shaft with a flat, held by a set screw or clamp).
- **The housing:** a spiral volute (its wall's radius grows around the turn, from a cut-off near the impeller to a rectangular outlet), a bell-mouth inlet in front of the eye, a square outlet flange that takes a 40 x 40mm duct with four screw holes. Split into two printable halves joined by screws, with a motor mount on the back half.
- **The motor:** pick a real small BLDC or brushed motor around 24V with a 5mm shaft, from aicad's catalogue or as a bought part you describe.

Check what you can with aicad: the impeller's clearance to the housing all round (tip and cut-off at least 1.5mm), that it spins without hitting anything, that every printed part fits the bed and prints (overhangs, walls), the screws and their bosses, the impeller's balance (its centre of mass on the axis) and the masses.

Render the blower whole, in a section through the axis, and exploded.

Wherever aicad cannot model or check something you need, record it as a stuck point.
