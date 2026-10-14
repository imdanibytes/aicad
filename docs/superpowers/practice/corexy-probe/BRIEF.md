# CoreXY probe: the brief

Design a CoreXY 3D printer with a 220 x 220 x 250mm build volume.

- **Motion:** two NEMA 17 motors at the back drive the toolhead in X and Y through two GT2 belts in the CoreXY layout. Neither motor owns an axis: X is their sum and Y their difference. The belts must stay parallel to the rails, and must not rub on each other or on the frame anywhere in the build area.
- **Z:** the bed moves down on three lead screws, each with its own motor, so the firmware can level it.
- **The frame:** 2020 aluminium extrusion.
- **The toolhead:** a bought hot end and part-cooling fan, as an envelope.
- **The bed:** a heated bed of 235 x 235mm.
- **Cables:** to the toolhead and to the heated bed, routed so they move with them.

Check what you can with aicad:
- that the toolhead reaches the whole build area and the bed travels the whole height, with nothing colliding;
- the belts' paths and tension;
- the motors' torque at 5,000mm/s² acceleration;
- that the frame is stiff enough not to rack under the belt tension;
- the cables' cut lengths;
- fits and printability of the printed parts.

Render it at two corners of the build volume.

Wherever aicad cannot model or check something you need, record it as a stuck point.

Work in `docs/superpowers/practice/corexy-probe/project/` (an aicad project). When done, give your report in four sections:
1. What I built: the parts (made and bought), how it works, and the numbers aicad checked.
2. Stuck points, each with what you wanted, what you had to do instead, and what would have helped.
3. Commands that failed.
4. Renders and exports (saved inside the project, under `renders/` and `exports/`).
