### Added

- `solid.strong_ok(between=[("up", "down")])`: the parts go from one sim to the other and back without end, and the swing is held to what they bear endlessly (#413).
- `solid.strong_ok(short=["kicked"])`: the sims whose loads are soon gone, which a print bears more of than loads that stay (#412).

### Changed

- `solid.strong_ok` warns `fatigue-unread` on a pass whose stress would break a part in time if it swung between two states nobody said it swings between, or whose finish isn't given (#413).
- `solid.strong_ok` warns `joint-unread` on a pass that takes a weld, glue or a grip as given (`as_one=`, `gripped=`), and names each joint with the force and moment it carries (#414).
- A project's own material with no `max_service_temp` has no strength over 25°C in `solid.strong_ok`, `solid.buckling`, `overload.carries_ok` and grown parts: nothing said how it stands heat, and it was read as holding to 100°C or to any heat.

### Fixed

- `solid.strong_ok` holds a part to its strength at its own temperature, and a print to its strength along and across its layers, at its infill, with the safety factors `structure.holds_ok` uses. It read the cold, short-term yield whatever the heat, the layers or how long the load stayed (#412).
- `solid.buckling` reads a warm part's stiffness and `overload.carries_ok` a warm part's strength; a part hotter than its figures hold to never passes, and `overload.carries_ok` refuses a print (#412).
- `solid.strong_ok` and `overload.carries_ok` read the loads in the phases of a sim in time (`over=`). They left them out and passed the part unloaded.
