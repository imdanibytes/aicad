### Added

- `stiffness_ok` and `cnc.tip_ok` read any kit's drives and straight motions: a kit's `FrameSprings.trains` gives its drives (`aicad.strength.frame_springs.DriveTrain`), and a motion that is an `aicad.mechanism.LinearMotion` says what it carries.

### Changed

- `aicad.mechanism.motion_of` was `aicad.kits.mech.checks.motion_of`, and whether a slide moves a part is `slide.carries(part, top)`.
- Kits may use `aicad.mechanism`.
- `aicad.kits.structure.member_bands.torsion` takes one `how` ("typical", "single" or "cells") in place of `typical=` and `solved=`; a catalogue section says which in its `j_how`.
