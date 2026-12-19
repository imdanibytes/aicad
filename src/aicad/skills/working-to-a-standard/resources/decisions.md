# Working to a standard: decision rules

From the construction-conventions research (§9 machined flanges, its "never
invent dimensions" rule; cross-cutting finding 4), the fdm-enclosures
design guide's "working to a standard" rule (docs/sources/design-guides/), which this replaces, and the M2
practice re-run, where a Gridfinity bin with square corners and a flange
with a straight hub labelled a weld neck both built and neither fitted.

## Finding the values

- Take each value from a spec card when the standard has one (`aicad
  card`: NEMA 17 and 23 motor faces, Gridfinity, VESA and the rest), and
  follow it; otherwise from a table: `resources/numbers.md` (small flanges,
  DIN rail, pipe diameters), the catalog, or the standard's document if you
  have it. A maker's datasheet repeats the
  standard's mating sizes for its own part and is as good.
- Or from the user: a value they give (their drawing, their part, a
  measurement of the mating part) is the value, said so in the docstring.
- When neither a table nor the user has it, take the best source you have,
  mark the value typical with that source, and say so in the docstring and
  in your answer: the user then knows which numbers to check.
- Never round a standard value: a 31mm square is not "about 30mm".

## Writing them down

- One named constant per value, at the top of the part file, its source on
  its line, and every standard feature built from the constants:

      # EN 1092-1, PN16, DN25, type 11 (weld neck)
      DN25_D = 115 * mm  # the outside diameter
      DN25_K = 85 * mm  # the bolt circle: 4 x M12 in 14mm holes

- The docstring names the standard, the part or table, the size and the
  class, so a reader can check the constants against the document.

## Types and classes

- Many standards have types: a flange is weld neck, slip-on, socket weld,
  threaded, lap joint or blind, with a raised, flat or ring-joint face, in a
  pressure class. Name the one you model, and model that one:
  - **weld neck**: a long hub that tapers to the pipe's outside diameter,
    butt-welded to the pipe; bored to the pipe's inside diameter. For
    pressure, heat, cycling, or when the user cannot say;
  - **slip-on**: a short straight hub, bored to the pipe's outside
    diameter plus a clearance, the pipe fillet-welded inside and out. For
    low-pressure water and air;
  - **blind**: no bore, to close a line.
- A hub drawn straight but called a weld neck, or tapered but called a
  slip-on, is the beginner's mistake.

## The mating side

- The standard's value is the nominal of the joint. Add your process's
  allowance on the side that lets the mating part in: a hole larger
  (`clearance(M3)`, `fit(22*mm, "clearance")`), a peg or a pilot smaller, a
  press bore by `fit(d, "press")`.
- Where the standard already includes a clearance (a Gridfinity bin is
  0.5mm smaller than its 42mm grid, so neighbours do not touch), keep it,
  and do not add the printer's allowance on top.

## Patterns

- A bolt circle: the count and the circle from the table; holes evenly
  spaced, a multiple of 4 for a flange, straddling the centre lines (none
  on them): `Holes(d, at=polar(n, K / 2, start=180*deg / n))` (4 holes:
  `start=45*deg`; 8: `start=22.5*deg`).
- A rectangle or square of holes is centred where the standard centres it
  (a motor's square on its shaft and pilot).
- Measure one hole's centre on the model: `aicad measure FILE
  "flange.bolts[0].center"`.

## Thin features

- A standard may make a feature thinner than your printer's usual minimum
  (a Gridfinity stacking lip's top). Keep the standard's size, check that
  feature on its own (`min_wall(t, on=self.lip)`), allow `thin-wall` on it
  with the standard as the reason, and keep the project's `min_wall` for
  every other wall.

## Gridfinity

- A modular storage grid: baseplates with square sockets on a 42mm pitch,
  and bins whose feet drop into them. Heights come in 7mm units. Every
  value, with its source, is in the `gridfinity` card (`aicad card
  gridfinity`): follow `gridfinity.bin(...)` or `gridfinity.baseplate(...)`
  and the build checks the outline, the feet or sockets and the height.
- A bin is a whole number of units each way, 0.5mm smaller than the grid
  overall (once, not per unit); one foot per unit, each with the stepped,
  tapered profile and rounded corners (a square foot does not seat in a
  rounded socket); a solid floor; and, to stack, the lip on top with its
  own profile, so the next bin's feet drop into it.
- A bin's height is N units ("4u"), measured from the bottom of the feet to
  the top of the wall; the stacking lip stands above that.
- Model each foot as a ruled `Loft` of the card's `foot_profile()` sections
  on `Datum.offsets` levels, one per unit (`setattr(self, f"foot_{k}",
  ...)` over `spec.unit_centres()`), after the body that joins them; cut
  the lip with a ruled `Loft` of `lip_profile()`, and a baseplate's sockets
  with `socket_profile()`.

## Flanges

- Outside diameter D, bolt circle K, hole count and size n × d,
  thickness C, raised face d1 × f1, hub dimensions: all from EN 1092-1
  (DN, PN) or ASME B16.5 (NPS, class) for the size and class.
  `resources/numbers.md` has PN16 DN15 to DN50 and class 150 ½ to 2 in;
  the pipe's outside diameter from EN 10220 or ISO 4200 there too.
  Thickness and hub vary with the type: the table's C is typical for one
  type, so say which.
- A gasket face is always there: a raised face (the default) as a short
  step, d1 across and f1 high, or a flat face to meet cast iron.
- The bolt holes straddle the centre lines, none on them:
  `Holes(d, at=polar(n, K / 2, start=180*deg / n))`, so 4 holes start at
  45deg. Chamfer the edges.
- Modelled as turned (`machining-parts`): one `Revolve` of the disc, the
  hub and the raised face, then the bolt holes by `polar`.

## Shafts and bores

- A D-shaft's diameter and the size across its flat come from its maker
  (a potentiometer's or a motor's drawing), or measured with callipers and
  said so. The bore is `Sketch.d_shape(bore_d, flat + (bore_d - d))` with
  `bore_d = fit(d, "press")` (`across_flat` runs from the flat to the far
  side, so it moves by the fit's allowance too), or a clearance bore with a
  grub screw on the flat.
- A keyway's sizes come from the key standard for the shaft's diameter
  (ISO 773, DIN 6885).
- A printed bore runs upright in the print, or its roof bridges
  (`designing-for-fdm`: print a knob face down).

## Motor faces, rails, bought-in parts

- A stepper's face (NEMA 17, 23): the `nema_motor` card (`aicad card
  nema_motor`) has the pilot and the screws' square from NEMA ICS 16 as
  makers draw it. A 17 takes #4-40 UNC in the standard and M3 on the metric
  motors sold for printers and most hobby kits, on the same 31.0mm square:
  name the one yours takes. The pilot boss locates the motor: its hole is
  `spec.pilot_hole()` (a clearance fit); the screws' holes are
  `clearance(spec.screw)` at `spec.pattern()`; follow the spec with both.
- A DIN rail (EN 60715): the 35mm top-hat rail, TH35-7.5 (7.5mm deep, 1mm
  steel) or TH35-15 (15mm deep, 1.5mm steel); a clip is sized from the
  rail.
- Screws, nuts, heat-set inserts, a 608 bearing and USB-C are in the
  catalog (`aicad catalog`), sized by ISO or the connector's specification:
  use them, not your own numbers (`fitting-parts`).
