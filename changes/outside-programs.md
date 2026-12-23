### Added

- One way for a kit to have an outside program calculate for it, `aicad.analysis.program`: what goes out, what comes back, which version ran, and no answer that did not settle. `Kit(programs=)` declares them and `aicad help analyses` lists them ([An outside program](docs/guide/kits.md#an-outside-program)).
- The overload kit: `overload.carries_ok` has CalculiX solve a part that yields or bends far, and holds its plastic strain, its movement and what stays bent to their limits (`aicad help overload`).

### Changed

- The flow kit's OpenFOAM is asked the same way. Its codes `no-flow-solver`, `flow-failed` and `flow-unsettled` are the core's `program-missing`, `program-failed` and `program-unsettled`, and its checks say which OpenFOAM ran.
