### Changed

- `toolpath.gcode_ok` and `aicad export --format gcode` write shorter files. FreeCAD's tiny steps are joined into longer lines and arcs, a fifth of `within=` off them at most (0.01mm), and what a line only repeats is left out. The change gear's file goes from 13MB to 3MB, and from 449,000 lines to 117,000. What is checked and simulated is the shortened file.
