---
name: working-to-a-standard
description: Use when a part is made to, or must mate with, a published standard, whatever its process: a Gridfinity bin or baseplate, a pipe flange (EN 1092-1, ASME B16.5), a D-shaft or keyway, a NEMA motor face, a DIN rail, a thread, a bearing: every dimension the standard fixes from its document, as named constants with their source, corner radii and clearances included. A build lists it when a part follows a spec card (follows()) or a part file names a standard that has one (card-available); otherwise read it by name.
---

# Working to a standard

A standard part mates with things made by other people to the same
document: a bin with every Gridfinity baseplate, a flange with every flange
of its size and class, a knob with every shaft of its kind. So its sizes
are not yours to round: each comes from the standard's table or from the
user, and anything else is a guess, to be marked as one. A square corner
where the standard has a radius, a straight hub where it tapers, a bolt
circle a millimetre off: each one builds, and none of them fits.

## Check

- [ ] named: The docstring names the standard, with the part, table or clause used and the size or class (EN 1092-1, DN50 PN16, type 11; Gridfinity, a 2 x 2 x 4 unit bin; NEMA ICS 16, frame 17).
- [ ] constants: Every dimension the standard fixes is a named constant with its source on its line; a value not taken from the document itself is marked typical, with where it came from (the maker's drawing, a measurement).
- [ ] every-dimension: Every feature the standard shapes takes all of its dimensions from it, corner radii, chamfers, steps, gaps and clearances included, none rounded, each from resources/numbers.md's tables, the standard's document or a value the user gives (a square corner where the standard has a radius stops a bin seating in its baseplate).
- [ ] type: Where the standard has types or classes (a weld-neck, slip-on or blind flange; a raised or flat face; a pressure class), the type is named and the geometry is that type's: a weld neck's hub tapers to the pipe's outside diameter and is bored to the pipe's inside; a slip-on's hub is straight and bored to take the pipe.
- [ ] mating-side: The process's allowance is added on the side that lets the mating part go in, from the standard's nominal (a hole fit(d, "clearance") or clearance(), a press bore fit(d, "press")), and a clearance the standard already includes (a Gridfinity bin's 0.5mm gap to its neighbour) is not added twice.
- [ ] pattern: A hole pattern from a standard is placed as it says (a flange's bolt holes straddling the centre lines, their count a multiple of 4; a motor's screw square centred on its pilot), and one hole's centre is measured on the model.
- [ ] measured: Each dimension that mates is measured on the built model (aicad measure) and equals the standard's value plus the stated allowance.
- [ ] thin-feature: A feature the standard makes thinner than the project's min_wall (a Gridfinity stacking lip's top) is checked on its own, min_wall(t, on=feature), and allowed narrowly, not by lowering min_wall for the project. Not applicable without one.

## Cards first

aicad has spec cards for common standards: a card holds each value with
its source, helpers that make the holes and hardware, rules the build
checks and conventions to answer.

1. **Look for a card.** `aicad card` lists them with their keywords
   (`aicad catalog QUERY` names one too); `aicad card NAME` shows its
   specs, their helpers (signatures), values, roles, rules and
   conventions (MCP: `aicad://cards`, `aicad://cards/NAME`). A build
   whose part file names a card's standard says so: the
   `card-available` hint.
2. **Follow it.** Take the values and helpers from the spec, never typed
   in, and bind its roles in `build()`:
   `self.follows(spec, pad=self.web.front, holes=self.vesa_holes)`. The
   build then checks the card's rules (a failed one is a failed check,
   `follows-rule`) and lists its conventions under `cards:`: answer each,
   as you answer this skill's Check items.
3. **No card for your standard?** Use the method below: the values from
   `resources/numbers.md`, the standard's document or the user, as named
   constants with their sources.

## Decide first

| the standard | where its numbers are | in aicad |
|---|---|---|
| Gridfinity (bins, baseplates) | the `gridfinity` card (`aicad card gridfinity`): the 42mm grid, 7mm height units, the foot's and the socket's profiles, the stacking lip | `gridfinity.bin(2, 1, 3)`: ruled `Loft`s from `foot_profile()`, `lip_profile()` (a baseplate's `socket_profile()`); `self.follows(spec, footprint=self.foot_0.start)` |
| a pipe flange | EN 1092-1 (DN, PN) or ASME B16.5 (NPS, class): outside diameter, bolt circle, hole count and size, thickness, raised face (PN16 DN15 to DN50, class 150 ½ to 2 in), the weld neck's hub (EN 1092-1 PN16; ASME's is not tabled: say where yours comes from) (`resources/numbers.md`) | `Revolve` of the hub and disc; `Holes(at=polar(n, K/2, start=180*deg/n))`, straddling the centre lines |
| a D-shaft (a knob, a pulley) | the shaft's maker: its diameter and the size across its flat | `hole.bore(D_SHAFT_6)`, or `Shaft(...)` of your own with the maker's sizes |
| a motor's face (NEMA 17, 23) | the `nema_motor` card (`aicad card nema_motor`): NEMA ICS 16 as makers draw it, the pilot and the screws' square (M3 or #4-40 UNC on a 17, M5 on a 23) | `nema_motor.face(17)`: `Holes(spec.pilot_hole())`, `Holes(clearance(spec.screw), at=spec.pattern())`, `self.follows(spec, pilot=..., holes=...)`; the example |
| a DIN rail mount | EN 60715: the 35mm top-hat rail, 7.5mm deep (1mm steel) or 15mm (1.5mm steel) | a clip profile from the rail's sizes |
| screws, nuts, inserts, a 608 bearing, USB-C | ISO and the catalog (`aicad catalog`) | `hole.clearance()`, `hole.insert()`, `hole.pilot()`, `fit()`, `Plug` (`fitting-parts`, `aicad help holes`) |
| involute gears: spur, internal, a planetary set | KHK's gear dimensions and the planetary conditions, in aicad.kits.mech (aicad help gears) | mech.Planetary.options(...) first; mech.SpurGear/RingGear or gear_sketch/ring_sketch; mech.meshes_ok and mech.turns_ok in checks() |

Flanges, D-shafts and DIN rails have no card yet: `resources/numbers.md`
has small flanges (EN 1092-1 PN16, ASME B16.5 class 150) and DIN rail
values, with their sources. Use its table, or a value the user gives; when
neither has the value, mark it typical and say so. Rules in
`resources/decisions.md`.

## Steps

1. **Find the values.** Name the standard, the size and the class. Take
   each value from `resources/numbers.md`'s table or from the user (their
   drawing, their part, a measurement). When neither has it, take the best
   source you have (a maker's drawing, the catalog), mark the value typical
   with that source, and say so in the docstring and in your answer.
2. **Write the constants first**, at the top of the part file, one per
   line with its source (`DN25_K = 85 * mm  # EN 1092-1, PN16, DN25: the
   bolt circle`), and build every standard feature from them.
3. **Name the type and model that type** (a weld neck tapers; a slip-on
   does not).
4. **Add the allowance on the mating side**: `clearance()` or `fit()` from
   the standard's nominal, and nothing on a gap the standard already gives.
5. **Check the relations** in `checks()`: each allowance in its typical
   range, the part covering what it must; a check that a param equals its
   own default proves nothing.
6. **Measure** each mating size on the model (`aicad measure FILE
   "flange.bolts[0].center"`, `"flange.bore.wall.diameter"`) and quote the
   standard's value beside it.

## Sounds like

| the user says | they mean |
|---|---|
| "it won't sit in my baseplate", "doesn't fit the grid" | the `gridfinity` card: the radii, steps and gaps of the foot and the socket |
| "a DN25 flange", "a 1 inch flange" | the flange table for that size and class, and a named type |
| "the knob spins on the shaft" | the D-shaft's flat from its maker, and a press fit |

More in `resources/sounds-like.md`.

## Known limits

- A standard with no card (`aicad card` lists those there are; flanges and D-shafts have none) has no table in aicad: type the values in from `resources/numbers.md` or the user, with their source.
- No tolerance model: name a thread's class (a modelled thread is the basic profile, `aicad help threads`), state a fit.

## Resources

- `resources/decisions.md`: finding the values, types, mating allowances, patterns, and each standard above.
- `resources/numbers.md`: the values this skill gives, with their sources.
- `resources/sounds-like.md`: a user's words, and the standard they point to.
- `example/`: a printed plate for a NEMA 17 stepper, slotted to tension its belt, following the `nema_motor` card.
