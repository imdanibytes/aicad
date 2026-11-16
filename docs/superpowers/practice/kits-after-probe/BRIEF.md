# Board enclosure probe: the brief

aicad at origin/master@34dc0a9, 2026-11-16. Repo root: `/home/user/aicad-after`. Project folder: `docs/superpowers/practice/kits-after-probe/project/`.

Design a small printed enclosure for a wireless sensor board, printed in PETG, that sits outdoors on a wall.

- **The board:** an 80 x 60 x 1.6mm FR-4 board on four standoffs. On it, a TO-220 linear regulator (an LM7805-class part) taking 12V down to 5V at 0.4A, so it dissipates about 2.8W, with a small clip-on heatsink if you need one.
- **The antenna:** a 2.45GHz microstrip patch antenna (a single patch, or a small 2 x 1 array if you prefer) on its own FR-4 board (εr about 4.4), mounted under the lid so it radiates up through the lid. Say what it resonates at, its beamwidth and gain, and which way it points.
- **The box:** a base and a lid. The lid has a lip that locates inside the base wall with a small clearance all round, and is held by four screws into the base. A cable entry for the 12V lead.

Check what you can with aicad: that the board and antenna fit, the lid lip clearance, that both printed parts print, the screws and their bosses, the regulator's temperature inside the closed box on a 40°C day (and whether the box needs vents), whether the warm box still leaves the lid lip a clearance, and whether the antenna is still on frequency when it is warm.

Render the enclosure whole, in a section, and exploded.

Wherever aicad cannot model or check something you need, record it as a stuck point.
