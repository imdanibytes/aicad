---
name: machining-parts
description: Use when a part is milled or turned on a CNC machine (process cnc), in metal, plastic or wood, from a plate, a bracket or a pillow block to a flange or a hub: start from stock, reach every feature in few setups, round inside corners to the cutter (or dog-bone them), keep pockets shallow and walls thick enough, drill standard and tapped holes, break the edges, and give tight tolerances to fits only.
---

# Machining parts

A milled part is cut by a round, spinning cutter that comes from a few
directions, usually the top, out of a piece of stock. That decides its
shape: every vertical inside corner keeps the cutter's radius, a pocket is
as deep as the tool reaches, a feature on another side is another setup,
and a round part is turned. Design for the cutter, and the part costs less
and comes out as drawn.

## Check

- [ ] stock: The docstring names the stock the part is cut from (a plate's or a bar's thickness, a round bar's diameter), and a check() keeps the part's sizes within it.
- [ ] setups: Every feature is reached from as few sides as possible (one or two setups, named in the docstring, each with the faces it is clamped by and the datum face it is measured from); nothing needs a cutter under an overhang (an undercut) unless a special cutter is named.
- [ ] inside-corners: Every vertical inside corner of a pocket, slot or step is rounded, about 1.3 times the cutter's radius and at least a third of the cavity's depth (typical), in a check(); where a square part must seat, dog-bone reliefs instead, or the mating part's corners stated as at least as round. Not applicable to a turned part.
- [ ] pocket-depth: Each pocket's depth is at most 4 times its narrowest width, and each blind or drilled hole's depth at most 4 times its diameter (10 times only where it must be, and said so), typical: the cnc-pocket-depth and cnc-hole-depth lints read them; any allowed says why. Not applicable to a turned part with no pocket or deep hole.
- [ ] walls: Walls are at least 0.8mm in metal and 1.5mm in plastic (typical): the cnc-thin-wall lint reads them; min_wall(t) in checks() for a stated minimum (min_wall() alone reads [fdm]).
- [ ] holes: Holes are standard drill sizes (ISO 273 clearances from hole.clearance(), tap drills from hole.tapped(), as in resources/numbers.md, otherwise whole or half millimetres, typical); a tapped hole is its tap drill (the screw's diameter less its pitch, for ISO coarse threads) with about 1.5 to 2 times the diameter of thread in aluminium (more adds little), and the thread is named on the port's hardware= and in the docstring (hole.tapped keeps a machined thread cosmetic).
- [ ] heads: A screw head that must sit flush or below is hole.clearance(screw, seat="counterbore") (DIN 974-1: M3 6, M4 8, M5 10, M6 11mm, from the standard) or seat="countersink" with a flat head (ISO 10642, 90deg), with about 3mm or more of material left under it.
- [ ] tolerances: Only fits carry a tolerance tighter than the shop's default (about ±0.1mm, typical): a bearing bore (M7/N7 for a pressed outer ring, H7 only for a slide-in seat), a dowel hole (H7), a locating face; each is stated in a check() or the docstring with its fit, the project's [fits] press and close set to the machined fits, and nothing else is.
- [ ] edges: Outside edges are broken with a 0.2 to 0.5mm chamfer or round (typical), every one (a turned part's rim, its raised face's edge, its bore's mouths), and each tapped hole's entry is chamfered; a pocket floor's own corners may stay as the end mill leaves them.
- [ ] turned: A round part (a flange, a hub, a collar, a spacer) is turned: a Revolve of its half-section, chamfered on its edges, with holes off its axis (a bolt circle) drilled after, straddling the centre lines: Holes(at=polar(n, r, start=180deg/n)). Not applicable to a milled part.
- [ ] standard: A part made to a published standard (a pipe flange, a shaft, a motor's face) takes every dimension from it, as working-to-a-standard says. Not applicable otherwise.

## Decide first

| the feature | the convention | in aicad |
|---|---|---|
| a part from plate | the plate's stock thickness, profiled and pocketed from the top | `Extrude(outline, stock)` and cuts from `.end` |
| a round part | turned from bar: a half-section revolved | `Revolve(Sketch.path(...).on(Datum.axial("+z")))` |
| a pocket | inside corners at the cutter, 4 times its width deep at most | `Extrude(rounded_rect(...).on(face), d, cut=True)` (the example) |
| a square part seated in a pocket | dog-bones: a cutter-sized hole at each corner; or the part's corners at least the pocket's radius, stated | `Holes(cutter, at=corners).through(floor)` (no dog-bone feature yet) |
| a screw into the part | a tapped hole: the tap drill, the thread named, the entry chamfered | `Holes(hole.tapped(M4))` (the thread M4x0.7 in its spec), `port(..., hardware=M4)`, and a `Chamfer` on its entry (`hole.tapped` cuts only the drill) |
| a screw through the part | a clearance hole, ISO 273, no printing allowance | `Holes(hole.clearance(M5))`: a cnc part's holes are nominal |
| a head below the surface | a counterbore, DIN 974-1 (M5 cap screw: 10mm) | `Holes(hole.clearance(M5, seat="counterbore"))` |
| a bolt circle | drilled, holes straddling the centre lines | `Holes(d, at=polar(4, r, start=45*deg))` |
| a bearing pressed in | M7/N7 (0 to −28µm at 22mm), a shoulder; H7 only for a slide-in seat | `[fits] press = "-0.015mm"`, `close = "0.01mm"`; `fit(BEARING_608, "press")` |
| a base that must line up | slots along the way it adjusts (a pillow block: across the shaft), 1.5 times as long as wide | `Sketch.slot(...)` cut |

Rules in `resources/decisions.md`; numbers in `resources/numbers.md`.

## Steps

1. **Name the stock, the setups and the datum.** Pick the stock
   (`resources/numbers.md`), the sides the cutter comes from, the faces the
   vice grips, and the datum face every depth is measured from (a plate's
   underside; a pillow block's base, parallel to its bore, its shaft height
   stated). Model the part so every feature is cut from those faces (`.end`
   of a plate is the top). Write them as a setups paragraph in the
   docstring, one entry per setup: the faces clamped, the datum, the
   features cut, and why none is cut through a clamped face (a worked
   pillow block is in `resources/decisions.md`, "A setups paragraph").
2. **Milled or turned.** A prismatic part is an `Extrude` of its outline,
   then cuts; a round part is a `Revolve` of its half-section, so its
   steps, chamfers and grooves are one profile.
3. **Pockets and slots.** Draw each pocket's outline with its corners
   rounded at the cutter (a `Sketch.path` with `.fillet(r)` at each corner,
   `close(fillet=r)`); keep it shallow. A square part that must seat gets
   dog-bones (`Holes` of the cutter's diameter at the corners).
4. **Holes.** Clearance holes `hole.clearance(M5)` (nominal on a cnc part:
   a drill cuts true; `clearance()` with `[fits] clearance = "0mm"` too).
   Tapped holes `hole.tapped(M4)`: the tap drill, the thread named in the
   spec and on the port's `hardware=`, the entry chamfered with a `Chamfer`
   (`hole.tapped` cuts only the drill). Heads below the
   surface: `seat="counterbore"`.
5. **Edges and fits.** Break the outside edges (`Chamfer(0.5*mm,
   edges_of=self.plate.end)`). Set the project's `[fits]` to the machined
   fits, not the printer's: `press = "-0.015mm"` (a bearing's outer ring
   pressed into aluminium, M7/N7) and `close = "0.01mm"` (H7: a slide-in
   seat, a dowel's hole), so `fit(BEARING_608, "press")` is 21.985mm, not
   the printed 21.9mm (the example's `project.toml`). State each fit's band
   in a `check()`; leave everything else at the default.
6. **Check.** `min_wall(0.8*mm)` (metal) in `checks()`; a `check()` for each
   rule aicad cannot measure (corner radius against the cutter, pocket
   depth, thread length), with the rule in its name. Measure the holes
   (`aicad measure FILE "plate.mount_holes.wall.diameter"`) and look through
   them: `aicad render FILE --section xz:0`.
7. **Files.** `aicad export FILE --format step --each` writes each machined
   part as its STEP, as modelled in its own axes, to
   `out/machine/<part path>.step` (printed parts go to `out/print/`); the CAM
   program sets the work's zero. The shop's files: `aicad export FILE
   --format fab` (a STEP per part in its shop frame, hole tables, the BOM with
   every screw's length; `buy(...)` in `checks()` adds what has no body).
   Asked for G-code: `aicad help toolpath` (a route, then FreeCAD's files,
   checked in simulation; say that no machine has run them).

## Sounds like

| the user says | they mean |
|---|---|
| "can I make a square pocket", "sharp inside corner" | a corner radius at the cutter, or dog-bones |
| "it's too expensive to machine" | fewer setups, default tolerances, standard holes, shallower pockets |
| "the screw head sticks up" | a counterbore or countersink |

More in `resources/sounds-like.md`.

## Known limits

- The CNC lints read the model (`aicad help lints`): inside corners, pocket depth, hole depth, small holes, a blind
  tap's depth past its thread (`hole.tapped(M3, thread_length=8*mm)` in a hole drilled 0.5·D deeper), threads under
  M6, thin walls, undercuts, setups (naming the features each setup alone reaches: move or open those to an axis
  already used), a part larger than the mill or the lathe takes (`[cnc] travel`, `[turn] swing` and `length`), stock and knife edges, and a rail's datum face. An error lint fails the build
  until fixed or allowed with its reason (`self.allow("cnc-inside-corner", on=..., reason=...)`); `[cnc] shop =
  "self"` (or a part's `shop = "self"`) holds the part to Hubs' recommended lines, and `[cnc] cutter` sets the
  corner radius read. Not linted: edge breaks, fits and tolerances, standard drill sizes, sheet goods, the tool
  holder's reach: those stay `check()`s or the docstring.
- A machined thread is cosmetic unless `hole.tapped(..., modelled=True)`; no tolerances, no dog-bone feature: name the thread, state the fit, draw the reliefs as `Holes`.

## Resources

- `resources/decisions.md`: stock, setups and workholding, corners, pockets, holes and threads, fits, turned parts, wood on a router.
- `resources/numbers.md`: the rules of thumb, with sources.
- `resources/sounds-like.md`: a user's words, and the machining rule they mean.
- `example/`: an aluminium adapter plate, one setup: a recess, tapped and counterbored holes, the machined `[fits]`.
- `examples/router` (in aicad's repository): a desktop router's machined 6061 plates (its stages' beds, plates
  and motor plates, the uprights, the foot brackets), each exported for the shop to `out/machine/<part path>.step`
  (step 7).
- `working-to-a-standard` (listed once a part follows a spec card or names one; otherwise read it by name): a part made to a published standard.
