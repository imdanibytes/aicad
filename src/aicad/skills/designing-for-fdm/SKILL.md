---
name: designing-for-fdm
description: Use when a part is printed on an FDM printer (process fdm), from a hook, clip, knob or bin to a bracket or a case: which face goes on the bed so the load runs along the layers, then overhangs, round and pointed tops, bridges, walls, ribs, hollows and the bed chamfer, each fdm lint fixed by the geometry rather than an allow().
---

# Designing for FDM

An FDM printer lays a part down in layers of plastic, and a part is two to
four times weaker across its layers than along them. So the way it sits on
the bed decides its strength, its overhangs and its finish: choose it first,
from the load, then shape every feature so it prints that way up without
support. A part that builds is not yet a part that prints.

## Check

- [ ] orientation: The docstring says which face lies on the bed and why (the load along the layers, a flat face down, no support); the part is modelled that way up, or its class's print_direction (else the project's [fdm] print_direction) says how it prints.
- [ ] layers: A part that bends, hooks, clamps or flexes has the bend in the layers' plane (a hook, a clip or a bracket prints on its side), and the build has no load-across-layers warning; the lint reads a load's direction, not the bending it causes, so the docstring's orientation is the evidence for a bend; a tab or lug that bends across its layers is the classic printed failure: structure.holds_ok() (from aicad.kits import structure) checks it (about half the strength in them, aicad help structure).
- [ ] bed-face: The face on the bed is flat and large enough to hold the part down, and no other feature reaches below it (a render along the print direction shows it); a part larger than the bed is cut with fdm.split (half-lap seams, aicad help fdm), not shrunk.
- [ ] overhangs: No face faces down more than 45deg from vertical (no potential-overhang warning): a ledge gets a 45deg chamfer or cone under it, or the part is turned; no allow() for it.
- [ ] round-tops: A hole or round underside in a wall that stands upright in the print is round only up to [fdm] max_round_top (5mm, typical) across; a wider one has a teardrop or pointed top, 45deg sides pointing up the print direction (a connector's opening too).
- [ ] bridges: A flat roof (a bridge) spans about 10mm or less (typical) and is the only overhang allowed, by allow("potential-overhang", on=<its feature>) with its span in the reason, never a whole-part allow; a pointed top or a cone replaces it where the shape allows (a push-mount clip's back pocket in a host thicker than its panel, up to 18.5mm, roofs 10.3 to 12.5mm: use a fir tree in a wall over 18.5mm (it takes a blind hole) or a TIE_SLOT, aicad help clips). Not applicable without a flat roof.
- [ ] walls: Every wall is at least the project's min_wall (1.2mm, three lines of 0.4mm, typical; 2mm where a screw, insert or clamp load goes through it) and about uniform: min_wall() passes and there is no thin-wall warning; a wall that must be stiffer gets ribs, not thickness.
- [ ] hollow: A hollow over a solid base (a bin, a holder, a pot, a block of pockets: a floor thicker than its walls, or a foot or step below it) is a pocket cut down from the top that stops above the bed, not a Shell. Not applicable without one, or to a case whose floor is a wall like the others (a Shell, housing-electronics).
- [ ] corners: Inside corners on the load path are filleted, 1mm or more (typical).
- [ ] flex: A flexing feature (a snap beam, a clip's jaws, a snap-in slot) flexes in the bed's plane, tapers from root to tip, has a root fillet half its thickness or more, and is PETG or nylon, not PLA. Not applicable without one.
- [ ] bed-chamfer: The bed face's edges have a 0.4 to 0.5mm chamfer against the first layer's flare (elephant's foot), or the docstring says why not (a face that mates flat).
- [ ] standard: A part made to a published standard (a Gridfinity bin, a D-shaft bore, a motor's face) takes every dimension from it, corner radii included, as working-to-a-standard says. Not applicable otherwise.

## Decide first

| the part or feature | how it prints | in aicad |
|---|---|---|
| a hook, a clip, a bracket, anything that bends | on its side: the bend lies in the layers | model it as used; `print_direction = (0, 1, 0)` on its class, or the project's `[fdm] print_direction = [0, 1, 0]` |
| a knob or cap with a blind bore from its base | face down, the bore opening upward; or base down, the bore's roof a short bridge | `print_direction = (0, 0, -1)` on its class; or `allow(..., on=self.bore)` |
| a box, a bin, a plate | on its largest flat face | the default, `+z` |
| a hole across an upright wall, over 5mm | a teardrop or pointed top, pointing up the print | a spec hole is one already: a plain round one (`Holes(hole.clearance(...))`, not a seat) a teardrop, a D (`hole.panel(PANEL_M8)`, a D-bore) its flat turned up the print and its round part a teardrop clipped at the flat, no `allow()`; else a `Sketch.path` teardrop (the example) |
| a ledge or an underside sticking out | a 45deg chamfer or cone under it | `Chamfer`, or the 45deg drawn in the profile |
| a flat roof that must stay flat | a bridge, about 10mm or less | `allow("potential-overhang", on=self.slot, reason="8mm bridge")` |
| a bin, a holder, a pot | one pocket from the top, the floor solid | `Extrude(..., cut=True)` stopping above the bed |
| a wall that must be stiffer | ribs 0.8 to 1.2mm and at least `min_wall` (1.2mm at the default), not a thicker wall | `Box(...).on(...)` ribs |
| a snap or a clip | flexing in the bed's plane, tapered, a root fillet | PETG; `overload.push` with the part it snaps past (`aicad help overload`) |

Rules in `resources/decisions.md`; the numbers in `resources/numbers.md`.

## Steps

1. **Find the load and choose the bed face.** Say where the force goes
   (`designing-an-object`), then turn the part so it bends along the layers
   and a flat face is down. Write the choice and its reason in the docstring.
2. **Model it in its print pose, or as used and say how it prints.** A
   part prints `[fdm] print_direction` up (`[0, 0, 1]` by default; `[0, 1,
   0]` on its side). Modelled in its print pose, bed face on z = 0, it needs
   nothing more. Modelled as assembled but printed another way up (a lid
   modelled plate up, printed plate down), its class says so:
   `print_direction = (0, 0, -1)`. The lints, `max_overhang()`, teardrops
   and `export --each` read each part's own direction, and `aicad render
   FILE --part P --print` shows it.
3. **Build and read the fdm lints.** Each warning names its feature.
   `potential-overhang` on a face: chamfer it or turn the part. On a round
   top ("round top 14mm across"): a teardrop, `turn=` on the face so its
   point runs up the print. On a flat roof: aicad has no bridge rule yet
   (M3a), so it warns at any span: a pointed top if it can be, else
   `allow(..., on=)` that feature with its span. `thin-wall`: thicken it, or
   check a standard's thin feature on its own (`min_wall(t, on=feature)`).
   `load-across-layers`: turn the part.
4. **Walls, ribs and hollows.** Keep walls uniform; stiffen with ribs. A
   hollow over a solid base is one pocket from the top: a `Shell` follows
   every step and chamfer of a base and hollows it too.
5. **Corners, flex and the bed edge.** Fillet the inside corners the load
   bends; lay a flexing feature in the bed's plane; chamfer the bed face's
   edges, `Chamfer(0.5*mm, edges_of=<the bed face>)`.
6. **Check and look.** `min_wall()` in `checks()`; a `check()` for what aicad
   cannot measure (a bridge's span, a snap's strain). Render it as it
   prints (`--views along-y` looks down on a part printed along +y, as the
   nozzle sees it) and through each hole that matters (`--section`). Where
   PrusaSlicer is installed, `slicing.prints_ok(self)` slices it, supports
   and all, and reads the file back; `supports="least"` and
   `slicing.least_touching_ok(self)` keep the supports easy to pull off
   (`aicad help slicing`).

## Sounds like

| the user says | they mean |
|---|---|
| "it snapped along the lines" | the load across the layers: print it on its side |
| "the hole came out droopy", "egg-shaped hole" | a round top over 5mm: a teardrop or pointed top |
| "the corners lift off the bed" | a thick block warping: uniform walls, ribs, a bed chamfer |

More in `resources/sounds-like.md`.

## Gears

- **Start from the solver**, never from involute maths: `mech.Planetary.options(ratio=, planets=, fits_in=, process="fdm")` for a gearbox, `mech.GearSpec` for one gear (`aicad help gears`).
- **Module** 1.5mm suits a 0.4mm nozzle; 1mm is the floor (`resources/numbers.md`). Every top land at least one extrusion width.
- **Backlash** is `[fits] gear_backlash`, each tooth's thinning (0.1mm on FDM); raise it toward 0.2mm if printed gears bind.
- **Print flat**, the gear's face on the bed (its axis along Z).
- **Helical gears** run quieter: up to 30deg helix on FDM, 45deg as a herringbone (no axial thrust); a pair has opposite hands (`aicad help gears`).
- **A worm** (`mech.WormPair`): module 1mm or more, printed on its end (allow its flanks' overhang); its wheel is a plain helical gear, point contact: grease it. Self-locking is never guaranteed.
- **A rack** prints on its side; a rack longer than the bed prints in `segments=` cut at tooth spaces.
- **Shafts** go in a D-shaft bore, not a round one, for torque: `Holes(hole.bore(D_SHAFT_6), depth)` sizes the D and its flat from the shaft and the process. Model the bought-in shaft (`process = "none"`) and check `no_interference` against it.
- **Planets slide in axially:** a ring traps its planets radially, so leave the ring open on one side.

## Threads

- **Model them, never by hand:** `Thread(thread.metric("M10"), length).on(face)` for a screw, `Holes(hole.tapped(thread.metric("M10")))` for a nut, and `threads_mate(screw.thread, nut.tapped)` to prove they mate (`aicad help threads`).
- **Clearance** is `[fits] thread`, 0.2mm a side by default. M6 is at its limit there (`threads_mate` needs a quarter of the depth engaged): if a printed pair may need more, use M8 or larger and raise it.
- **Size:** M6 and up print reliably, M8 and up hold more and have room for clearance; M5 warns; below M5 use a heat-set insert or a pilot (`hole.insert`, `hole.pilot`).
- **Print the axis vertical**; a 60deg thread's flanks are 30deg off the bed: allow that overhang on the thread.

## Known limits

- No bridge-length rule yet (M3a): see Step 3.
- `load-across-layers` reads a load's direction, not the bending it causes (`holds_ok` does, with `[fdm] walls` and `infill`); a snap is solved with what it snaps past by `overload.push` (it needs CalculiX: `aicad help overload`), its force and the share of its strength it uses; without it, state its strain in a `check()`.

## Resources

- `resources/decisions.md`: orientation, overhangs, holes, bridges, walls and ribs, hollows, snaps, materials, strength across the layers, splitting a part larger than the bed, and the fdm settings in aicad.
- `resources/numbers.md`: the rules of thumb, with sources.
- `resources/sounds-like.md`: a user's words about a print, and the rule they point to.
- `example/`: a phone stand printed on its side, with a teardrop cable hole.
- `working-to-a-standard` (listed once a part follows a spec card or names one; otherwise read it by name): a part made to a published standard.
