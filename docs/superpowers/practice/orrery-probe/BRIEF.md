# Orrery probe: the brief

Design a printable, hand-cranked orrery of the Sun, the Earth and the Moon.

- **Ratios:** the Earth goes round the Sun once a year (365.25 days). The Moon goes round the Earth once per sidereal month (27.32 days). One turn of the crank is one day, or another ratio you choose and state.
- **Accuracy:** each ratio within 1% of the true one. Say how close you got.
- **The build:** the Sun on a fixed central post; the Earth on an arm that turns round it; the Moon on a smaller arm that turns round the Earth. Use nested shafts or tubes where the drive must pass through a turning arm.
- **Parts:** printed gears and parts (PETG, on a 220 x 220mm bed), with bought bearings or bushings where shafts turn.

Check what you can with aicad:
- each gear mesh;
- each train's ratio against its target;
- that nothing collides as the arms turn through a full year;
- fits and printability.

Render it at three dates.

Wherever aicad cannot model or check something you need, record it as a stuck point.

Work in `docs/superpowers/practice/orrery-probe/project/` (an aicad project). When done, give your report in four sections:
1. What I built: the parts (made and bought), how it works, and the numbers aicad checked.
2. Stuck points, each with what you wanted, what you had to do instead, and what would have helped.
3. Commands that failed.
4. Renders and exports (saved inside the project, under `renders/` and `exports/`).
