# Strandbeest probe: the brief

Design one leg of Theo Jansen's Strandbeest, the walking linkage. Make it a printable desk model, turned by a hand crank.

- **The linkage:** use Jansen's "holy numbers" for the bar lengths: a = 38.0, b = 41.5, c = 39.3, d = 40.1, e = 55.8, f = 39.4, g = 36.7, h = 65.7, i = 49.0, j = 50.0, k = 61.9, l = 7.8, m = 15.0. Here m is the crank radius, and a and l place the fixed pivot relative to the crank axle. Scale them by 2 (1 unit = 2mm). You may look up the linkage's topology (which bar joins which) on the web; that is domain knowledge, not aicad.
- **The build:** printed bars (PETG, on a 220 x 220mm bed), joints on bought pins or screws, a frame that holds the crank axle and the fixed pivot, and a hand crank.
- **It must move:** a full turn of the crank, with no bar hitting another or the frame at any angle. Bars that cross must sit in different layers.
- **The foot:** report the path the foot traces over a turn (stride length, step height, the flat part where it would touch the ground), from aicad if it can tell you.
- **Stretch goal:** a second leg on the same crank, 180 degrees out of phase.

Check what you can with aicad: fits, printability, collisions over the crank's turn, and the foot's path. Render the leg at four crank angles.

Wherever aicad cannot model or check something you need, record it as a stuck point.

Work in `docs/superpowers/practice/strandbeest-probe/project/` (an aicad project). When done, give your report in four sections:
1. What I built: the parts (made and bought), how it works, and the numbers aicad checked.
2. Stuck points, each with what you wanted, what you had to do instead, and what would have helped.
3. Commands that failed.
4. Renders and exports (saved inside the project, under `renders/` and `exports/`).
