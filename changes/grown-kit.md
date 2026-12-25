### Added

- A kit's feature says on its class what the core needs of it: `applied_by` (what makes it), `role_ref` (its faces by key), `inspected_by` (what `aicad inspect` adds) and `build_seconds` (`docs/guide/kits.md`).

### Changed

- Grown bodies are a kit, `aicad.kits.grown`: `from aicad.kits.grown import Grow` (was `from aicad import Grow`). Its numerics were `aicad.grow` and `aicad.kernel.grow`; the rules a process gives a grown body stay in `aicad.core.grow_types`.
- `aicad inspect --json` gives a kit's feature the `lines` its text prints.
- Kits may use `aicad.core.sketch_path`, `aicad.kernel.feature_apply` (`face_set`, `local_frame`, `placed_frames`, `join_solid`) and `aicad.kernel.serialize`.

### Removed

- `aicad.Grow`: import it from `aicad.kits.grown`.
- `Process(features=)`: a kit's feature class names its own `applied_by`.
