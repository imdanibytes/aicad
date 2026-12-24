### Added

- A part or a check of any kit can load a frame: its class declares `loading = Loading("module:function")` (`aicad.structure.loading`) and `holds_ok` adds up what is published, so a rope or a chain needs no change to aicad. `line=True` is a line in tension, as a belt is.
- `Kit(frame_springs=...)`: the springs a kit's parts are in a load path's frame, with their own ratings (`aicad.structure.frame_springs`), as a carriage on its rail and a ball-screw drive are.
- `LinearBearingSpec(dynamic=...)`: a linear bearing's dynamic load rating, which `holds_ok` rates its sliding joint against; an `LM8UU` has THK's.

### Changed

- `aicad.kits.mech.belt_checks.BeltRule` was `aicad.checks.BeltRule`, and `aicad.kits.mech.kernel.belts` was `aicad.kernel.belts`.
- Kits may use `aicad.flexible`, `aicad.kernel.flexible_body`, `aicad.structure.loading` and `aicad.structure.frame_springs`; a flexible body also draws itself, gives its length to buy and says which way it drives a slide.
- `holds_ok` names the catalogue a linear bearing's rating comes from in the failure's message.

### Removed

- `aicad.checks.BeltRule` (now `aicad.kits.mech.belt_checks.BeltRule`).
- `LM8UU_DYNAMIC` of the mechanisms kit (now `LM8UU.dynamic`).
