### Added

- `flow.wind([part], speed=, along="+x", ground="-z")`: open air past parts, with no duct to draw round them. The ground goes by with the air, as under a car that drives, or stands still with `ground_moves=False` (#362).
- `flow.drag_ok(part, at_most=)`: how hard a fluid holds parts back, as a force or a coefficient (`at_most=0.3, area=`), with its range, the rub's share and the faces it is on. It fails where any of the range passes the limit (#363).
- `flow.past` and `flow.wind` take how much the fluid shakes as it comes in, `turbulence=` and `eddies=`, and say it (#365).

### Changed

- `flow.past` solves each flow on a coarser mesh too, starts the finer one from it, and says each push with how far it may be off (#366).
- A flow has settled once the push along its own way stands still; how far the lift still wanders is counted in its range (#375).

### Fixed

- The fluid's mesh is four times finer along a part's sharp edges. The cells before an edge the flow leaves read a false suction, which was half of a car body's drag on its upright back.
- A flow's first cells are thin enough for its speed unless `grid=` says otherwise (`flow.Grid.fitted`), and a push read under thicker ones is said to be unsure, so no `drag_ok` passes on it. A car body's nose read three times its measured drag under cells thicker than the slow air on it, and refining the rest of the mesh did not show it.
- A flow's pressure slopes were worked out in a way that stays off by a share of themselves on tetrahedra, however fine: a sphere's drag read 4% high on every mesh. It is now within 1% of the published figure.
- `flow.past` takes parts with round faces at any mesh size: it said "the two meshes are not of one surface", or held the round face still as if no air reached it (#361).
- `Grid.finer` makes a mesh: it kept the layers' whole thickness on smaller cells, which left no room for them (#367).
