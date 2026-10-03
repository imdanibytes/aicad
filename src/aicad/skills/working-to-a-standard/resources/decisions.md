# Working to a standard: decision rules

From the construction-conventions research (§9 machined flanges, its "never
invent dimensions" rule; cross-cutting finding 4), the M2c fdm-enclosures
guide's "working to a standard" rule, which this replaces, and the M2
practice re-run, where a Gridfinity bin with square corners and a flange
with a straight hub labelled a weld neck both built and neither fitted.

## Finding the values

- Take each value from a table: `resources/numbers.md` (small flanges,
  NEMA 17, Gridfinity, DIN rail, pipe diameters), the catalog, or the
  standard's document if you have it. A maker's datasheet repeats the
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

      # NEMA ICS 16, frame size 17 (the motor's datasheet repeats these)
      NEMA17_BOLTS = 31.0 * mm  # the screws' square, centre to centre (M3 on a metric motor)
      NEMA17_PILOT = 22.0 * mm  # the pilot boss, across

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

- A modular storage grid: baseplates with square pockets on a 42mm pitch,
  and bins whose feet drop into them. Heights come in 7mm units.
- A bin is a whole number of units each way, 0.5mm smaller than the grid
  overall; one foot per unit, each with the specification's stepped,
  tapered profile and rounded corners (the radius matters: a square foot
  does not seat in a rounded pocket); a solid floor; and, to stack, a lip on
  top with its own profile (4.4mm tall, from a sharp top edge on the
  wall's outside face, inward and down: 1.9mm at 45deg, 1.8mm upright,
  0.7mm at 45deg), so the next bin's feet drop into it. The lip's upright
  sits 1.9mm inside the outside face, 0.25mm outside the foot's upright
  (2.15mm in): put it at the foot's inset and the bins nest with no
  clearance and stand high.
- A bin's height is N units ("4u" or "Nu"): 7mm each, measured from the
  bottom of the feet to the top of the wall, the stacking lip standing
  above that (typical: generators differ on whether the lip counts, so
  name the one you match).
- Model the foot as a ruled `Loft` of rounded sections on `Datum.offsets`
  levels (the README's Modelling section builds one) and pattern it per
  unit; the lip as a revolve-like loft or a cut on the top.
- The values are in the Gridfinity specification; `resources/numbers.md`
  has the common ones, typical until checked against it.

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
  said so. The bore is `Sketch.d_shape(fit(d, "press"), flat + allowance)`,
  or a clearance bore with a grub screw on the flat.
- A keyway's sizes come from the key standard for the shaft's diameter
  (ISO 773, DIN 6885).
- A printed bore runs upright in the print, or its roof bridges
  (`designing-for-fdm`: print a knob face down).

## Motor faces, rails, bought-in parts

- A stepper's face (NEMA 17, 23): the screw square and the pilot boss, from
  NEMA ICS 16 and the motor's drawing. NEMA ICS 16 gives #4-40 UNC screws;
  the metric motors sold for printers and most hobby kits take M3 on the
  same 31.0mm square: name the one yours takes. The pilot boss locates the
  motor: its hole is a clearance fit; the screws' holes are `clearance()`.
- A DIN rail (EN 60715): the 35mm top-hat rail, TH35-7.5 (7.5mm deep, 1mm
  steel) or TH35-15 (15mm deep, 1.5mm steel); a clip is sized from the
  rail.
- Screws, nuts, heat-set inserts, a 608 bearing and USB-C are in the
  catalog (`aicad catalog`), sized by ISO or the connector's specification:
  use them, not your own numbers (`fitting-parts`).
