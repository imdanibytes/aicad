### Added

- A design is a whole system: `Thing` (a room, a rule, a liquid: what has no shape), `FlowPort` and `connect()` (what passes between things, in kinds a kit can add), `limit()` (what must hold) and an assembly's `sims()` (`Sim`, `Phase`, `given`: what happens to it, settled or in time). Every limit, and every check that rests on what a sim gives, is read again in each (`aicad help sims`, [A whole system](docs/guide/systems.md)).
- Two situations in one build no longer read the first one's temperatures: each is a sim (#289).
- Heat along the connections a design declares: `thermal.HeatPath`, `Insulation` and `HeatMass`, settled or in time.
- An uncertain value's range is carried through every analysis that reads it, uncertain values together where they multiply. What cannot be bounded is said to be doubtful and never passes a limit.
- `examples/fridge/`: a refrigerator's circuit, heat and thermostat solved together through a normal and a hot day.
- What a sim in time isn't sure of (the air's convection, a joint's conductance) is one figure from its start to its finish, so its range ends as the settled one's does.

### Removed

- `aicad.kernel.faces.EXACT_EPS`: volumes are integrated by `aicad.kernel.integrals`, which bounds its own error.
- `aicad.kernel.measure.run.run_gap`: `aicad.kernel.measure.at_pose.run_gap`, which reads a gap at a pose too.
