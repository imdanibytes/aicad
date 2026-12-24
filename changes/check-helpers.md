### Added

- `aicad.checks.part_in_checks()` and `aicad.core.part.part_in_build()`: the part whose `checks()` or `build()` is running, for a kit's call that belongs in one. `aicad.checks.declared_by(part)`: the declarations a part's `checks()` yields, read and not run.

### Changed

- What a kit's check measures and reports with has names of its own, where it was private: in `aicad.kernel.measure`, `check_result`, `unit_of`, `named_child`, `placed_bodies`, `motion_trsf`, `step_moves` and the like; in `aicad.kernel.lint_common`, `face_names`, `face_sources` and `walk`; `aicad.kernel.connections.placed_leaves` and `round_faces`, `aicad.kernel.units.node_below`, `aicad.kernel.export.write_file`, `aicad.process.declared_value` and `setter_source`.
