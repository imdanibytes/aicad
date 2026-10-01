# M2 practice re-run: tier 1 report

Scope: five single printed parts (`wall_hook`, `cable_clip`, `hex_organizer`, `gridfinity_bin`, `knob`), each its own project under `docs/superpowers/practice/m2/<slug>/`. Sources used were the README, `examples/` (the knob and wall bracket for idiom), the CLI help, `help features`, `help frames`, the `fdm-enclosures` guide and the catalog. The `design` prompt's step 1 (process and material) was given by the tasks; all are fdm. Every part builds, every check passes, `aicad test` passes on each.

---

## 1. Wall hook (fdm, PETG)

- **Builds:** yes
- **Checks passing:** 3/3 (min_wall; countersink leaves plate thickness; screw heads clear the arm). One warning, `potential-overhang` on the screw holes' walls (x2), allowed with a reason: the holes lie horizontal in the on-its-side print and are about 4.8mm, below the guide's 5mm round-top limit.
- **Edit->build cycles:** 3 (1: the first build was fine but the `front` render was a blank rectangle because the profile lies in xy and `front` looks along y, found by looking at the image, `top` shows it; 2: a messy arc-endpoint expression tidied; 3: the overhang warning gained an `allow()`).
- **Matches conventional design:** partially. Back plate with two countersunk holes, J arm with a lip, modelled on its side: yes. Departure by the author: the lip end is square, not rounded or tapered, and the round holes were not made teardrop (a teardrop cut would lose the countersink chamfer, since `Holes` is the only thing a `Chamfer` can take `holes.wall` from).
- **Friction:**
  - Wanted: a per-part print orientation (hook "printed on its side" while described in use orientation). Had to write: the part modelled lying down (profile in xy, width on z), so "plate", "arm", "front" mean something unusual. Fix: the guide already says it is not in aicad; a worked example of a side-printed part (which axis the holes then take) would help.
  - Wanted: the `front` view of a profile-in-xy part to show the profile. Had to write: render `top`. Fix: a one-line note in the guide that views are fixed world directions.
  - Wanted: a countersunk teardrop hole. Had to write: round hole plus `allow()`. Fix: a `Holes` option for a pointed top, or letting `Chamfer` work on a cut pocket's wall.
- **Render:** `docs/superpowers/practice/m2/wall_hook/out/wall_hook-iso.png`, `docs/superpowers/practice/m2/wall_hook/out/wall_hook-top.png`

---

## 2. Cable clip for a desk edge (fdm, PETG)

- **Builds:** yes
- **Checks passing:** 4/4 (min_wall; slot 4.5mm is narrower than the 6mm cable; jaws reach at least the desk thickness; slot wider than the ring wall). No warnings.
- **Edit->build cycles:** 3 (1: `no-effect` error on the bore cut: I lifted the cut sketch to z = -1mm expecting it to cut upward, but a cut runs opposite the sketch's normal, so it ran away from the body; the error text with both bounding boxes made the fix clear, lifting above the part instead; 2: a sed typo in my shell, not aicad; 3: replaced a tautological check).
- **Matches conventional design:** partially. C clamp (25mm gap, exactly the desk's thickness, so it relies on PETG flex) and a 7mm channel for a 6mm cable with a 4.5mm snap slot facing away from the desk: yes. Not done by the author: no lead-in chamfer on the slot, no jaw grip bump or tapered jaw to hold the desk; a snug-fit (e.g. 24.8mm gap) was not chosen because the task gave one number.
- **Friction:**
  - Wanted: to know which way `Extrude(cut=True)` runs when the sketch is placed on a datum or the origin. Had to write: trial and error from the `no-effect` message. Fix: say in the Extrude entry that a cut runs against the sketch's n (into the body when placed on a face).
  - Wanted: a circle at a (x, y) position on the origin plane. Had to write: `Sketch.circle(r).on(self.origin, offset=(x, y))`, which worked; this was only discoverable from the README's `.at()` equivalence line.
- **Render:** `docs/superpowers/practice/m2/cable_clip/out/cable_clip-iso.png`, `docs/superpowers/practice/m2/cable_clip/out/cable_clip-top.png`

---

## 3. Hex-key / screwdriver organizer (fdm, PLA)

- **Builds:** yes
- **Checks passing:** 4/4 (min_wall; deepest pocket leaves a 5mm floor; widest pocket fits the block depth; mouth chamfer leaves the web). No warnings.
- **Edit->build cycles:** 1 (built clean first time; one comment edit after).
- **Matches conventional design:** partially. Block, eight hex pockets 1.5 to 8mm across flats (plus 0.3mm), depth growing with key size (12 + 3 mm/mm), chamfered mouths and bed edge: yes. The "label" is the depth ordering only: aicad has no text or engraving, so size numbers cannot be on the block. Language gap. A pocket for round-shank screwdrivers was not added (the author's choice).
- **Friction:**
  - Wanted: engraved or embossed size labels. Had to write: nothing; depth coding stands in. Fix: a text sketch, or the guide stating labels are out of scope.
  - Wanted: a feature per hole in a loop. Had to write: `setattr(self, f"pocket_{i}", ...)` in a `for` loop, which worked but is only implied by the README's "assigning to `self.<name>`"; a guide example with a loop of differently sized holes would help (`Holes` and patterns assume equal holes).
- **Render:** `docs/superpowers/practice/m2/hex_organizer/out/hex_organizer-iso.png`

---

## 4. Gridfinity bin, 1x2x3u (fdm, PLA)

- **Builds:** yes
- **Checks passing:** 4/4 (min_wall; footprint under the grid pitch; pocket floor above the base; lip above the floor). One warning, `potential-overhang` on `body.start`, allowed with a reason: between the two feet the body bottoms out on a 0.5mm strip.
- **Edit->build cycles:** 4 (1: `unassigned-feature`, a `Datum.offset(...)` made inline inside a sketch's `.on()` is refused: assign every datum to `self.<name>`, found from the error text; 2: restructured to `Datum.offsets` held in `self.base_levels` and `self.lip_levels`; 3: `invalid-solid` "does not touch the body", the second foot loft was built before the body that joins the two feet, fixed by building the body first; 4: the overhang warning, `allow()`).
- **Matches conventional design:** partially. Per cell: the published base profile (0.8 chamfer, 1.8 vertical, 2.15 chamfer, 4.75 high) as a ruled loft on a 42mm pitch, footprint 41.5 x 83.5, height 21mm to the lip's top, one pocket with a stacking lip that mirrors the base profile: yes. Differences by the author: square corners (no 3.75mm corner radius), no magnet holes, no scoop, and the lip's exact numbers are from memory of the standard (not verifiable from the sources). Height 21mm is taken to include the lip; some conventions add the lip on top.
- **Friction:**
  - Wanted: a tapered base (narrowing downward) as one profile. Had to write: a ruled `Loft` through four rectangles on four datum levels (`Extrude(taper=)` can only narrow along the extrude direction). Fix: a worked loft-through-datums example for stepped profiles.
  - Wanted: rounded rectangular sections for a loft. Had to write: sharp corners. `Sketch.rect` has no corner radius; a `Sketch.path` with fillets exists but its loft keys matching is untested.
  - Wanted: to reference a datum in a loop. Had to write: `Datum.offsets` assigned once, then `self.base_levels[i]`.
- **Render:** `docs/superpowers/practice/m2/gridfinity_bin/out/gridfinity_bin-iso.png`, `docs/superpowers/practice/m2/gridfinity_bin/out/gridfinity_bin-section.png`

---

## 5. Knob with a D-shaft bore (fdm, PLA)

- **Builds:** yes
- **Checks passing:** 4/4 (min_wall; bore blind; pointer leaves the top solid; wall round the bore). One warning, `potential-overhang` on `bore.end` (the bore's roof, a 6mm bridge), allowed with a reason.
- **Edit->build cycles:** 1 (the `examples/knob` idiom built first time; sizes changed: a 5.5mm flat for a 6mm D-shaft).
- **Matches conventional design:** yes. Revolved body with a rounded top edge, 18 grip ribs (`polar`), a D bore at `fit(6mm, "press")` (5.9mm measured), a groove pointer, and a bed chamfer. Closely follows the shipped example, so it was easy but is not independent evidence.
- **Friction:**
  - Wanted: a section render alongside iso and front in one command. Had to write: `--section` replaces the views and writes the same filename, overwriting the plain iso; I rendered the section to a separate `--out` directory and renamed it. Fix: name section files differently (`-section`), or let `--views` and `--section` coexist.
  - Wanted: the standard D-shaft flat (across-flat) value. Had to write: 5.5mm, a guess; the catalog has no shaft entry. Fix: a `catalog` shaft or D-shaft entry.
- **Render:** `docs/superpowers/practice/m2/knob/out/knob-iso.png`, `docs/superpowers/practice/m2/knob/out/knob-section.png`

---

## Ranked friction (by how many of your parts it cost, and how much)

1. **No per-part print orientation, and no teardrop/pointed hole** — wall hook, cable clip (modelled on their sides, so names and views are unusual), and the horizontal holes that raise `potential-overhang` and need `allow()`; also the bin's feet. Cost: author workarounds on three parts.
2. **`--section` overwrites the plain render's file and replaces the views** — knob, gridfinity bin. Cost: re-rendering and renaming files.
3. **How `cut=True` runs, and that every datum must be assigned to `self`** — cable clip and gridfinity bin, three failed builds. The error messages were good; the guide and features reference say nothing.
4. **No text, no rounded-rect sketch, no loop example for non-uniform holes** — hex organizer (labels), gridfinity bin (corner radius), hex organizer (per-size pockets).
5. **No shaft or standard-part dimensions in the catalog** (D-shaft flat, Gridfinity numbers) — knob, gridfinity bin. Values were from memory.
6. **Fixed-direction views (`front` looks along y)** — wall hook, cable clip: a blank-looking `front` render for a profile in xy.
