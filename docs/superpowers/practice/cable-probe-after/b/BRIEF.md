# Cable probe (W1 after-probe b): the brief

`project/` holds a working desktop CNC router: a copy of aicad's examples/router, a moving table with three ball-screw stages, NEMA 23 motors, a DC spindle, a drag chain on X, and feet. It has no cables.

Wire it for manufacture:
- each NEMA 23 motor to the controller board;
- the spindle to its speed controller, mounted next to the board;
- three limit switches (one per axis, at a stroke end you choose) to the board.

The motors and the spindle that move must run through drag chains: the X chain is there, and you may add or change chains.

For every cable, give:
- its type (conductors, cross-section, shielded or not, flex-rated or not, with a source);
- its route through the machine;
- its cut length for manufacture, at the worst position over the axes' strokes, with your allowances for terminations and slack;
- its connectors at each end.

Check, with aicad where it can:
- every moving cable's bend radius against its chain's radius;
- each chain's fill;
- that no cable is too short at any stroke end;
- that cables clear the moving parts.

Show the cables in a render if you can.

Wherever aicad cannot model or check something you need, record it as a stuck point.

Work in `docs/superpowers/practice/cable-probe-after/b/project/` (an aicad project). When done, write `REPORT.md` there with:
1. What I built (the cut list as a table).
2. Stuck points, each with what you wanted, what you had to do instead, and what would have helped.
3. Commands that failed.
4. Renders and exports.
