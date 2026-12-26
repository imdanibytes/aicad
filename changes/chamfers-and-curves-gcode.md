### Added

- **Chamfers in the G-code** (kits `making` and `toolpath`): `making.chamfer_mill` is a pointed mill a route can use, and `toolpath.gcode_ok` has FreeCAD cut chamfers and countersinks with it, straight, round a corner or round a hole's rim. A chamfer whose slope is no chamfer mill's, or that has no room beside it for the mill, gets no toolpath: the check fails and says which.
- **Fillets, domes and slopes in the G-code** (kit `toolpath`): a ball mill (`making.mill` with `corner=` half its `d=`) runs over them both ways once the flat mills have cut them in steps, held to the same 0.05mm as every other face. The simulation reads the ball itself.

### Fixed

- A `making.route` from a block with a bare side counted that side as one to cut where the part had a dome or another curved face: OpenCascade's box round such a part is loose.
- `toolpath.gcode_ok` gets G-code for a blank hardly wider than the part. FreeCAD finds no way into a strip much thinner than the pass it is told to take, so a thin strip is roughed in thinner passes, or left to the finishing pass.
