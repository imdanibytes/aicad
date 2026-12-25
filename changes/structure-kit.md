### Changed

- Whether a frame holds its loads, how far it gives and how it stands on its feet are a kit, `aicad.kits.structure`: `from aicad.kits.structure import Load, Support, feet_ok, holds_ok, stiffness_ok`. `structure.stiffness_ok` is written after `from aicad.kits import structure` (was `from aicad import structure`).
- What those checks are made of stays in the core, in `aicad.strength` (was `aicad.structure`): the materials' figures (`data`, `fatigue`), sections (`sections`), the frame solver (`frame`, `frame_linear`), screw joints (`joints`), springs (`springs`, `frame_springs`) and what a part's load is declared with (`loading`, `LoadError` among it).
- `aicad help --find` puts a page whose first line holds the word before other pages' headings.
- An import of a module that is now a kit says so: `No module named 'aicad.structure': it is a kit: from aicad.kits.structure import ...`.

### Removed

- `aicad.Load`, `aicad.Support`, `aicad.feet_ok` and `aicad.holds_ok`: import them from `aicad.kits.structure`.
