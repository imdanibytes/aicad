### Added

- The circuit kit: electronic circuits as part of a design, solved by ngspice. Resistors, capacitors, coils, supplies, switches, diodes, cables and makers' SPICE models are joined at their pins with `connect`; `limit` holds their voltages, currents and heat at rest and in every sim, over what each value may be, and their heat warms the parts that hold them. `circuit.starts_ok` holds the first moments after the supplies come on, `circuit.temps_ok` whether the circuit was solved as warm as it gets ([Electronic circuits](docs/guide/electrics.md#8-electronic-circuits), `aicad help circuit`).

### Changed

- A value under 10 and its range are printed to four figures: 0.0335 (0.0331 to 0.0338), where it read 0.0 (0.0 to 0.0).
- `aicad help analyses` says which analyses stand ready and need no asking.

### Fixed

- `aicad analyse` of a design whose circuits feed something with a fallback of its own, like the fridge's door, no longer stops with an error.
