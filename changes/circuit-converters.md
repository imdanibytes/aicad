### Added

- Switching converters in the circuit kit: a coil's inductance falls as it carries current, by its datasheet's curve (`circuit.Inductor(falls=)`) or its core's (`turns=`, `core=circuit.T106_26` or a `circuit.CoilCore` of your own), and its core's loss is in its heat (#394); `circuit.loses_ok` holds what a circuit wastes and its efficiency, and the `voltage_swing` of a pin its ripple (#391); `circuit.SquareWave(after=)` comes on late, for two gates with a dead time (#393); `Capacitor(begins=)` and `Inductor(begins=)` say that a converter which feeds itself is running (#392) ([Electronic circuits](docs/guide/electrics.md#8-electronic-circuits)).
- `circuit.Between(least, likely, most)` is a range for any value of a component, its series `ohms=` too, and `Device(values=)` for one of its model's (#395).

### Fixed

- `within=` on a `circuit.Device`, `Diode`, `Switch` or `Lead` was ignored without a word, so that its results had no range. It is refused, and says what to write (#395).
