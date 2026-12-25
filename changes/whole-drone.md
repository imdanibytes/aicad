### Added

- `examples/drone/` is a whole four-rotor camera drone, wired, where it was the propellers alone ([Examples](docs/guide/examples.md)).

### Fixed

- Check workers' results are kept: a part class with no annotated attribute could be keyed differently in a worker than in the build it worked for, which then said "this worker's tree differs" and measured everything again itself.
- `build_order` puts identical parts on in name order: their volumes, the same but for the last digit, decided it, so the steps of a build could differ from one computer to another.
