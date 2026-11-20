# Sounds like

What a user says about a part made to a standard, and what it points to.

| the user says | what to apply |
|---|---|
| "it won't sit in my baseplate", "doesn't fit the grid", "a Gridfinity bin" | the `gridfinity` card: the 42mm grid, the 0.5mm gap, the foot's profile and its corner radius |
| "a 4u bin", "they won't stack" | the `gridfinity` card: 7mm height units, and the stacking lip's profile |
| "a DN25 flange", "a 1 inch flange", "a flange for this pipe" | EN 1092-1 or ASME B16.5 for that size and class (resources/numbers.md's tables); ask or assume the type, and model it |
| "the flange leaks", "won't seal" | a gasket face (raised or flat), the bolt circle from the table |
| "the knob spins on the shaft", "the knob is loose" | the D-shaft's flat from its maker, a press fit or a grub screw on the flat |
| "the motor won't bolt on", "the motor doesn't sit flat" | the `nema_motor` card: the motor face's screw square and pilot, and the pilot's recess |
| "it clips on a DIN rail" | EN 60715's 35mm rail |
| "it's a standard size" | find which standard, name it, and take every value from it |
| "a 4:1 gearbox", "planetary", "sun and planets" | mech.Planetary.options(ratio=4, planets=3, fits_in=..., process=...) |
