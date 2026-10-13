# Router probe: the brief

Design a desktop CNC router that cuts wood, plywood, MDF and plastics, and can take light passes in aluminium. It needs a working area of at least 300 x 300mm and at least 80mm of Z travel. The spindle is bought: either a 300 to 500W DC spindle with a 52mm clamping diameter and an ER11 collet, or a compact trim router clamped at its 65mm body. Choose one and say why. The tool is a 1/8" or 6mm end mill.

Choose and justify, saying why for each:
- the kinematics, for example a moving gantry or a moving table;
- the guides, for example MGN12 or MGN15 rails, or supported rods;
- the drives, for example SFU1204 ball screws with BK/BF end supports, lead screws, or GT2/GT3 belts on X and Y;
- NEMA 17 or NEMA 23 steppers;
- the frame, for example 2040/2080 aluminium extrusion, or plates.

Structural plates may be machined from 6061 aluminium (send-out machining, aicad's `cnc` process) or printed. Printed parts are PETG or ASA, on an FDM printer with a 0.4mm nozzle and a 220 x 220 x 250mm bed, so large printed pieces must be split.

The machine also needs:
- a spoilboard with a way to clamp work;
- a way to manage the moving cables, for example a drag chain;
- a place for the controller, a 100 x 75mm board;
- a stance on a bench on rubber feet.

Every screw must be reachable with a screwdriver or hex key once the machine is assembled.

Show, with aicad checks where they exist:
1. Each axis covers its full travel without collisions, with the tool both reaching the spoilboard and clearing the work.
2. The tool tip reaches the whole working area.

Then say what you could and could not check about whether the machine is up to the job:
- motor torque, including Z lifting the spindle;
- the drive's stiffness and backlash;
- how far the tool tip deflects under a cutting force (say which force you assumed and where it came from);
- the frame's stiffness;
- the spindle mount's grip.

Wherever aicad cannot check or model something you need, record it as a stuck point.

Work in `docs/superpowers/practice/router-probe-after/<X>/project/`, an aicad project; `project.toml` is already there. When you are done, write `REPORT.md` there with four sections:
1. What I built.
2. Stuck points, each with what you wanted, what you had to do instead, and what would have helped.
3. Commands that failed.
4. Renders and exports, with a print or machining file for each made piece.
