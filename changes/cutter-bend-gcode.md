### Changed

- `toolpath.gcode_ok` counts how far each mill bends in the 0.05mm it holds the part to. At spots all over the walls it finds the pass that cuts there last, how deep and wide that pass is, and how far its push bends the cutter; that and the path's own error must fit together. The check says the most any mill bends, or which tool puts which face out. A long thin cutter that passed before can now fail: give it a lighter finishing pass or stand it out less.
- It also holds each earlier pass to the metal it leaves: a roughing cut whose cutter can bend through that into the wall fails, with the tool and the face named.

### Fixed

- `toolpath.gcode_ok` held each mill's force to the wrong cut. It took the move with the most metal in its way as the heaviest, often a slow ramp, where a faster or deeper cut pushes harder. The change gear's 2mm cutter reads 15N, not 1N.
