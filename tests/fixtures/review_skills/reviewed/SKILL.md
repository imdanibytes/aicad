---
name: reviewed
description: Use when testing aicad review (every build).
---

# Reviewed

A fixture skill whose Check items carry machine forms in `aicad.toml`, one
of each kind, and one item without a form. Its notes are in
[resources/notes.md](resources/notes.md).

## Check

- [ ] walls: Every wall is at least min_wall, and min_wall() is checked.
- [ ] reach: Every plug reaches its seat.
- [ ] heavy-enough: The part weighs 1g to 1000g.
- [ ] free: Anything else a reviewer sees.
