# Drawings, round two

## Why

Item 3 of the next-steps plan (rev 2, 2026-10-28): the test objects' shop drawings left out cuts a maker has to make.
The table's mortises and peg holes are cut by the assembly, the gripper's shuttle slot and the shed's birdsmouth by a
kit's placed tool, so the part's own features measured nothing of them and the `undimensioned-feature` lint could
only say "not checked". A wood or timber part was dimensioned to 0.001mm. The valve's turned parts had no pipe thread
callout and no gland groove limits. M9's step-dims carry-overs were open: cosmetic thread lines, steps inside one
sketch, tube slot and vent dimensions, and hole ordinates on the flat view.

## Principles

- A cut is dimensioned from what it removes: the tool's stored contribution, clipped to the part's blank in its shop
  frame. No per-kit or per-assembly special case.
- A cut that cannot be read as a simple shape still gets its box ordinates and a note saying so, never silence.
- A cut that removes nothing inside the blank (a trim outside it) needs nothing.
- Precision belongs to the process, not to the drawing.

## 1. Regions (`kernel/drawing_regions.py`)

`regions(node, frame, feature, index)` intersects each `Built.tools` entry with the blank box (`nd_common`), unifies
same-domain faces and classifies the result:

- **box**: through or blind, with its depth and the floor point;
- **prism**: a constant section along one axis, by its section's corners;
- **round**: a cylinder, as a hole callout (`⌀d THRU` or `↧depth`); rounds that share an axis and diameter (a peg
  hole a groove splits) are joined;
- **other**: its box ordinates along the thinnest axis, plus a `bore` callout for a slanted drill.

`drawing_auto.cut_items` falls back to regions when `measure` cannot read an extrude cut, and adds every `Cut` of the
part in its parent assembly (not a clip's `MountCut`, not a welded tube's templated cope). `features()` then holds
each of them to the same needs as an extrude pocket.

## 2. Precision by process

`Process.places` (default 3): `wood` and `timber` 0, `sheet` 1. `drawing_auto.places_of` reads it; `_Auto.num` and
`drawing_flat.flat_dims` print with it. `tolerance.num` rounds half up through `Decimal` and strips zeros only after
a decimal point (710 stays 710).

## 3. Turned parts

A cutting `Revolve` is a dimensioned feature. `_turned` puts its profile's shoulders as ordinates along the axis from
the near blank end and its diameters as `⌀d`, skipping the blank's own. A fluid kit groove (`Gland.section`, sketch
`kit = "fluid"`) gets its floor's fit (`h9` on a piston, `H9` on a rod) and its width `+0.25/0` (ISO 3601-2,
typical values, `seals.GROOVES`). A pipe thread's designation (`G3/4A`) comes through `_threads` like any thread;
when a later boolean loses its start or end face it is read from `drawing_views.thread_sites`. Bores a `Revolve` cuts
count as listed holes (`fab_holes._turned_axes`), so they are no `unlisted-hole`.

## 4. Step-dims leftovers

- **Cosmetic threads** (ISO 6410): `cosmetic_body` replaces the modelled thread band with a plain cylinder at its
  major diameter, and `thread_lines` draws thin lines at the minor diameter side on and a 3/4 arc end on.
- **Steps inside one sketch:** `_inner` gives the planar faces inside a solid's box their ordinates.
- **Tube slots and vents** (the bike): read as regions, a slot by its box, a vent hole by its callout.
- **Flat view holes:** `flat_dims` locates each hole of a flat pattern (a round by its centre, else its box corners).

## 5. Tests

`tests/drawing/test_round_two.py`: a jointed beam (an assembly mortise, a peg hole, a triangular notch), whole-mm wood
printing, `num` cases, a pitched rafter's ordinates inside its blank, a turned spool (bore, gland groove, thread
callout, cosmetic body, no unlisted hole), an inner corner and flat-hole ordinates. `test_fuzz_round_two.py`
(Hypothesis, `ci` and `fuzz` profiles): `num` reads back within half its last place; a mortise and a notch at random
places are dimensioned as their regions.

## Outcome

Done 2026-10-28 (branch `claude/project-thread-z3x12m`, merged straight to `master`: no PR, Daniel 2026-10-26).

- The table, shed, gripper and valve drawings have no `undimensioned-feature` info left: the legs' mortises, the
  breadboard's pegs (`⌀10 THRU`), the rafter's birdsmouth (seat and plumb cut) and plumb end, the guide's grooves
  (`⌀22.8 h9 (0/-0.052)`, `⌀15.48 H9`, `2.8 +0.25/0`), the bonnet's `G3/4A` and the body's `M36x1.5-6g`. The bike's
  tube slots and vents are dimensioned; what is left there is notes. The PC case's flat holes are located to 0.1mm.
- Changed from the brief: the timber kit's notes no longer cover its cuts for the lint (the regions dimension them).
  A rafter turned off the world axes is boxed from its shop-frame shape, not the world box.
- No OpenCascade bug turned up: OCCT 380-389 unused.
- The valve's fab pack runs since item 2's build order landed: its drawings carry no warning; its gaps are bought
  parts' sources and the spring's stock length (item 4).
- Carry-overs: a slanted drill's angle is not dimensioned (it says "see the
  model"); a gland's mating fits (bore H8, piston f7) are not drawn; the ISO 3601 groove values are typical, from
  memory, not read against the standard; a face gland's groove (fluids round two) gets plain diameters only.
