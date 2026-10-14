# SCARA probe: the brief

Design a desktop SCARA robot arm that draws with a pen. It has two arm links turning in the horizontal plane (a shoulder and an elbow), a small Z lift for the pen, and a fixed base.

- **Reach:** it must cover an A4 sheet (297 x 210mm) on the table in front of its base.
- **Drives:** NEMA 17 steppers, with a reduction you choose (belts, gears or a planetary box) so the arm holds its position against a 2N side load at the pen with the motors powered.
- **The build:** printed links and housings (PETG, on a 220 x 220mm bed), bought bearings at each joint, motors placed so their mass sits low or near the shoulder.
- **Cables:** run the elbow motor's and the pen lift's cables from the base through the moving joints, so they survive the joints' full rotation.

Check what you can with aicad:
- that the pen reaches every corner of the sheet;
- each motor's torque at the worst pose;
- that nothing collides over the joints' ranges;
- that the cables are long enough and bend gently enough;
- fits and printability.

Render it at three poses.

Wherever aicad cannot model or check something you need, record it as a stuck point.

Work in `docs/superpowers/practice/scara-probe/project/` (an aicad project). When done, give your report in four sections:
1. What I built: the parts (made and bought), how it works, and the numbers aicad checked.
2. Stuck points, each with what you wanted, what you had to do instead, and what would have helped.
3. Commands that failed.
4. Renders and exports (saved inside the project, under `renders/` and `exports/`).
