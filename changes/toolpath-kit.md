### Added

- **G-code for a milled part** (kit `toolpath`): `toolpath.gcode_ok` has FreeCAD's CAM write the G-code for a part's `making.route`, reads the files back as the machine's control would, and cuts the blank with them in simulation. It fails where a face comes out more than 0.05mm off, where a rapid move, a shank or a holder meets the part, the stock or a clamp, where a cut is deeper than the flutes or heavier than the tool may push, and where a word would do something else on that control. `aicad export --format gcode` writes the files, for LinuxCNC or grbl, only where they pass. It needs FreeCAD 26.3, and nothing it wrote has been cut on a real machine yet: `aicad help toolpath`. The new example is `examples/change_gear`, a milled gear.
- `making.bolted`: a part held to a plate by a screw through a hole of its own, its outside left free (a gear, a disc).

### Fixed

- `cnc-setups` counts one setup for a spur gear's teeth. It asked for one from each side as well, for the root fillets that happen to face an axis, though the cutter that makes the other fillets makes those.
- A `making.route` takes a named face (a `Port`) wherever it takes a face.
