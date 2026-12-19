# Sounds like

What a user says about a printed part, and the rule it points to (research,
appendix rows for §5 and §7, and docs/sources/design-guides/fdm-enclosures.md).

| the user says | the rule to apply |
|---|---|
| "it snapped along the lines", "it split in layers" | the load across the layers: turn the part so it bends along them (a hook or clip on its side) |
| "make it strong" (a printed part) | orientation first, then walls (more perimeters), then fillets in the loaded corners; infill last |
| "the hole came out droopy", "egg-shaped hole", "saggy top" | a round top over about 5mm: a teardrop or pointed top, pointing up the print |
| "it needed supports", "stringy mess underneath" | an overhang past 45deg or a long bridge: chamfer it, point it, or turn the part |
| "the corners lift off the bed", "it warped" | a thick block: uniform walls with ribs, a flat face down, a bed chamfer |
| "the bottom edge flares out", "won't fit flush" | elephant's foot: a 0.4 to 0.5mm chamfer round the bed face |
| "the clip snapped", "the snap broke first time" | a snap beam in the bed's plane, tapered, a root fillet, PETG or nylon |
| "the bin is hollow underneath", "it fell through the bottom" | a pocket from the top that stops above the bed, not a Shell |
| "it fits my grid" (a Gridfinity bin), "it fits the motor" | a standard: every dimension from it (working-to-a-standard) |
| "the gears bind", "the gears are too tight", "they seize" | backlash: raise [fits] gear_backlash; check the flank gap with mech.meshes_ok |
| "the teeth skip", "it jumps a tooth" | contact ratio and centre distance: GB.checks(parts=...); a stiffer ring wall |
| "the screw won't go in", "the thread binds", "the nut is too tight" | [fits] thread too small for this printer: raise it (M8 and up have room; M6 is at its limit at 0.2mm); threads_mate shows the window |
| "the worm slips back", "the slide runs back on its own" | a worm is never sure to self-lock: a brake, or fewer starts and a smaller lead angle |
