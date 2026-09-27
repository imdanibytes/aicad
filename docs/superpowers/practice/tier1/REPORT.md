# aicad Tier-1 parts report

Scope note up front: aicad's entire public shape/feature vocabulary
(confirmed by checking `aicad.__all__`, since neither the README nor the
examples enumerate it fully) is exactly **Box, Cylinder, Fillet, Shell,
Holes** -- plus `.on()` placement, ports, and the hardware catalog
(bolts/inserts). There is no chamfer, no polygon/hexagon, no sweep/loft/
revolve, no pattern/array, no text/engrave, and no generic boolean
subtract (only round Holes and box Shell are subtractive). Every part
below runs into this same short list of gaps in different combinations.

---

## 1. Wall hook (PETG)

- **Builds:** yes
- **Checks passing:** 2/2 (`min_wall`, a sanity check on arm reach), 5
  `potential-overhang` warnings (inherent to a hook shape -- the arm and
  lip project outward and need support material regardless of design;
  the linter has no way to mark an overhang as accepted/intentional)
- **Edit->build cycles:** 3 (two failures, both `Fillet(edges_between=...)`
  referencing the wrong face of the pair, e.g. `arm_up.back` instead of
  `arm_up.front` -- the kernel's "share no edge" error was the only way to
  discover the right face name)
- **Matches conventional design:** partially. A back plate with two screw
  holes and an arm-with-lip is the right topology, but:
  - the screw holes are plain round through-holes, not countersunk (no
    countersink/counterbore feature exists)
  - the "curved" arm is two straight box segments joined by a rounded
    `Fillet` at the bend, not a true swept curve (no sweep/loft/revolve
    primitive exists)
- **Friction:**
  - Wanted: `Countersink(hole_d, head_d, head_angle)`. Had to write: a
    plain `Holes(d, at=[...]).through(face)`. Fix: any counterbore/
    countersink feature.
  - Wanted: a swept/curved arm profile. Had to write: two `Box` segments
    plus a `Fillet` at the joint. Fix: a sweep-along-a-path or revolve
    primitive.
  - Wanted: to just name "the corner where these two boxes meet". Had to
    write: guess-and-check which of the two faces in
    `edges_between=(a, b)` is the one still exposed after the union,
    since attaching a box via `.on()` silently consumes part of the
    parent's face and the wrong guess produces a "share no edge" error
    with no hint about which face *is* right. Fix: have the error suggest
    the valid face pairs, the way `UnknownRoleError` already lists valid
    face names.
- **Render:** `/Users/danibytes/workspace/aicad-practice/practice/wall_hook/out/wall_hook-iso.png`

---

## 2. Desk-edge cable clip (PETG)

- **Builds:** yes, but **without the snap-in slot** (see below)
- **Checks passing:** 2/2, 1 `potential-overhang` warning
- **Edit->build cycles:** 9. Six of those were spent trying to build the
  snap slot as a row of overlapping round `Holes` narrower than the cable
  (drilled from the jaw's underside up into the round cable channel, so
  they'd fuse into one slot). Every spacing/depth combination tried
  failed, with the kernel reporting either `splits the body into N
  pieces` (N = 2, 4, or 6 depending on spacing) or `boolean cut failed:
  result is not a valid solid` -- a genuine OpenCascade robustness limit
  on near-coincident cutting tools, not a parameter I got wrong. The
  remaining three cycles were the C-clamp geometry itself: a
  `Fillet` referencing a face fully consumed by the jaw (fixed by
  filleting `back.front`/`jaw.bottom` instead of `back.top`/`jaw.front`);
  a **mirrored offset sign** between attaching to `back.top` vs.
  `back.bottom` that silently built a Z-shape instead of a C-shape
  (caught only by looking at the render, not by any diagnostic); and a
  **double-counted height** (`back`'s height already included room for
  both jaws, then `.on()` added the jaws' height again on top of that,
  caught only by comparing `aicad measure bbox(...)` to the intended
  25mm gap).
- **Matches conventional design:** partially. The C-clamp shape and round
  cable channel are right. **The snap-in slot is missing entirely** --
  recorded as missing rather than faked, per the task's own instruction,
  because the natural workaround for it is real but numerically fragile
  in this kernel (see above).
- **Friction:**
  - Wanted: a rectangular slot cut from the channel out to the jaw's
    underside. Had to try: overlapping round holes (a known trick in
    other CAD tools) -- and it doesn't work reliably here. Fix: either a
    non-circular hole cross-section, or a generic boolean subtract so a
    thin box could cut the slot directly.
  - Wanted: to attach the bottom jaw the same way as the top jaw. Had to
    write: a *negated* offset for the bottom jaw, because `.on()`'s
    face-local 2D coordinate frame is mirrored between a box's `top` and
    `bottom` faces, and nothing flags this -- it just builds a valid but
    wrong solid. Fix: document (or better, make consistent) the axis
    convention for `.on()`'s local frame per face.
  - Wanted: a `top`/`bottom` face pair to mean "the two faces along this
    axis, in a fixed sense". Discovered instead that a box's own labelled
    `top` face, when that box was attached via `.on(parent.bottom)`,
    refers to what is physically its *outward* (lower) face, not its
    upward one -- the opposite of the top-attached case. This is silent;
    only `aicad measure distance(...)` returning 46mm instead of the
    expected 25mm exposed it.
  - Wanted: a single "total assembly height" parameter. Learned instead
    that every `.on(face)` attachment always grows a *new* volume
    starting from that face and extending further outward -- so a height
    that already accounts for sub-features doubles up once those
    sub-features are attached. Not documented; only caught by measuring.
- **Render:** `/Users/danibytes/workspace/aicad-practice/practice/cable_clip/out/cable_clip-iso.png`

---

## 3. Hex-key organizer (PLA)

- **Builds:** yes, first try
- **Checks passing:** 2/2, no warnings
- **Edit->build cycles:** 1
- **Matches conventional design:** partially. The block-with-a-row-of-
  holes topology and graded hole sizes are right, but each hole is
  **round**, sized to the key's across-corners (circumscribed) diameter
  plus clearance, rather than a true hexagonal socket -- so the key won't
  index on its flats and can spin in the hole. No chamfered entry either.
- **Friction:**
  - Wanted: `Polygon(6, across_flats=size)` or similar for a real hex
    socket. Had to write: a round hole sized to the *larger*
    across-corners diameter, which is both the wrong shape and
    oversized. Fix: a regular-polygon (or general profile) hole/pocket
    primitive.
  - Wanted: a chamfered lead-in on each hole. Had to write: nothing -- no
    substitute exists, since `Fillet` needs `edges_between` two *named*
    faces, and a round hole's own rim isn't offered as one here. Fix: a
    chamfer feature, or let `Fillet`/a countersink target a hole's rim
    directly.
  - Wanted: one patterned feature for "N holes, N different diameters".
    Had to write: 7 separate `Holes(...)` features (one per key size),
    since `Holes()` takes a single diameter (and single depth) shared by
    every point in its `at=[...]` list. Fix: allow per-point diameter (or
    a general pattern-with-varying-parameter mechanism).
- **Render:** `/Users/danibytes/workspace/aicad-practice/practice/hex_organizer/out/hex_organizer-iso.png`

---

## 4. Gridfinity bin, 1x2 units, 3u tall (PLA)

- **Builds:** yes
- **Checks passing:** 2/2, 3 `potential-overhang` warnings (expected: the
  steps are 90-degree right angles, not the real spec's 45-degree
  chamfers, so the linter correctly flags them -- this is the honest cost
  of the approximation, not a bug)
- **Edit->build cycles:** 5. `Shell()` doesn't take a `floor=` keyword
  (TypeError, not a diagnostic -- a straight Python exception at record
  time); shelling a box that already had the stepped base stacked onto it
  failed with `did not hollow the solid` (Shell only reliably hollows a
  *plain* box -- everything else that will ever attach to the part must be
  built first, then Shell called once, last, from the outermost face);
  attaching the second base step to the first step's `.bottom` face
  failed with "expected 1 face, got 0 (consumed by 'foot1')" -- the same
  top/bottom mirroring bug as the cable clip, fixed by attaching to
  `.top` instead; and attaching the lip to `body.top` after that face had
  already been consumed as the Shell's own opening (once a face is used
  as a Shell opening, nothing can ever attach to it again, so the lip had
  to be built as solid geometry *before* shelling, with the whole stack
  shelled in one call from the lip's own top face).
- **Matches conventional design:** reasonably close on the numbers that
  matter (42mm grid footprint minus fit gap, 7mm-per-u height, 3 visible
  base steps, a visible stacking-lip step) but the base and lip profiles
  are plain right-angle steps, not the real 45-degree-chamfered profile --
  no chamfer primitive exists to build the real one. The exact
  sub-millimetre breakdown of the official base/lip dimensions also
  isn't in aicad's own docs, so the step sizes here are reasonable
  approximations, not the certified spec numbers.
- **Friction:**
  - Wanted: chamfered base/lip steps. Had to write: square steps. Fix:
    same missing chamfer primitive as parts 1 and 3.
  - Wanted: to attach the lip after the body was already a finished,
    hollowed shell. Learned instead that `Shell()` can only safely target
    a still-solid, unadorned box, and that a face it consumes as an
    opening is gone for good -- so the whole solid stack (feet, body, lip)
    has to be fully built *before* the single Shell call. This ordering
    constraint isn't stated anywhere in the docs/examples and cost two
    build cycles to discover.
  - Same mirrored-face-label issue as the cable clip, again silent until
    the kernel's "expected 1 face, got 0" error (at least this one *did*
    surface as a diagnostic, unlike the cable clip's silent Z-shape).
- **Render:** `/Users/danibytes/workspace/aicad-practice/practice/gridfinity_bin/out/gridfinity_bin-iso.png`

---

## 5. Control knob (PLA)

- **Builds:** yes
- **Checks passing:** 2/2, 17 `potential-overhang` warnings (expected:
  round rib/bore edges meeting flat faces)
- **Edit->build cycles:** 2. The first build had **zero errors** but
  silently modeled the wrong thing: giving each rib `Cylinder` the same
  height as the knob body and attaching it `.on(body.top)` made the ribs
  start at the top of the knob and stick up *another full body-height*
  above it (since `.on()` always grows outward from the attachment face),
  not run down the barrel as intended. Only caught by comparing `aicad
  measure bbox(...)` (32mm tall) against the intended 16mm.
- **Matches conventional design:** partially. Diameter and a press-fit
  bore are present, and there's a pointer mark, but:
  - the grip ribs are a ring of round bumps standing proud of the **top
    rim**, not fins running the length of the barrel -- confirmed
    unbuildable, not just fiddly: attaching anything to a Cylinder's
    curved `.side` face is refused outright by the kernel ("is curved;
    this needs a flat face"), and there is no way to place a feature at
    an arbitrary absolute position independent of an existing flat face,
    so nothing can be planted flush against an existing barrel between
    z=0 and z=height.
  - the D-shaft bore is a plain round hole with no flat -- cutting a flat
    chord needs a non-circular subtraction, and there's no boolean
    subtract to hand-build one with (unlike the earlier round-hole
    workarounds, no combination of circles approximates a straight edge).
  - the pointer mark is a small raised pip, not an engraved/printed line
    (no text/engrave feature).
- **Friction:**
  - Wanted: fins running the height of the barrel. Had to write: a ring
    of bumps at the rim instead, because (a) `.on()` only accepts flat
    faces (confirmed via the kernel's own error message) and (b) even on
    a flat face, `.on()` always grows new material *outward* from that
    face -- there's no "attach flush, spanning the existing envelope"
    mode. Fix: either let features attach to curved faces (for radial
    ribs/knurling), or add a circular-pattern-around-an-axis primitive
    that doesn't need a placement face at all.
  - Wanted: a D-shaped bore. Had to write: a round one. Fix: same
    generic-boolean-subtract or non-circular-hole gap as parts 1-3.
  - Wanted: an engraved pointer line. Had to write: a raised pip. Fix: a
    text/engrave feature, or at minimum a linear-groove primitive.
- **Render:** `/Users/danibytes/workspace/aicad-practice/practice/control_knob/out/control_knob-iso.png`

---

## Ranked missing features (by how many of the 5 parts they blocked)

1. **No generic boolean subtract for non-circular/arbitrary shapes**
   (only round `Holes` and box `Shell` are subtractive) -- blocked correct
   results in **4/5** parts: wall hook (countersink), cable clip (snap
   slot -- attempted workaround, numerically fails), hex organizer (true
   hex socket), control knob (D-flat). This is the single highest-impact
   gap; every part's most visible deviation from "conventional design"
   traces back to it.
2. **No chamfer/counterbore/countersink primitive** (`Fillet` only rounds
   an edge between two *named* faces, never bevels, and can't target a
   hole's own rim) -- blocked **3/5** parts: wall hook (countersunk
   holes), hex organizer (chamfered entries), gridfinity bin (the real
   45-degree stepped base/lip profile).
3. **`.on()` is restricted to flat faces and always grows material
   outward from that face** (no attach-flush-to-an-existing-curved-face,
   no arbitrary absolute placement) -- outright blocked the design in
   **1/5** parts (control knob's barrel ribs, confirmed unbuildable by
   the kernel's own error) but caused a **silent wrong-geometry build**
   (no error at all) in **2/5** more (cable clip's mirrored C/Z shape and
   double-counted height; control knob's doubled total height) -- the
   costliest gap in terms of debugging time per part, because it doesn't
   fail loudly.
4. **No sweep/loft/revolve** (organic curved profiles) -- blocked **1/5**
   parts: the wall hook's curved arm, built as straight segments instead.
5. **No pattern/array feature** (repeat a feature at N positions, or with
   varying per-instance parameters) -- didn't outright block any part
   (always workaroundable with a Python loop or N separate features) but
   added authoring overhead in **3/5** parts: hex organizer (7 separate
   `Holes` features for 7 sizes), control knob (16 individually-placed
   rib cylinders), gridfinity bin (3 individually-authored base steps).
6. **No text/engrave feature** -- blocked **1/5** parts: the control
   knob's pointer mark, built as a raised pip instead of an engraved line.

A closely-related, cross-cutting piece of friction that isn't a missing
*feature* so much as a missing *diagnostic*: the mirrored face-label
convention between a box's `top`/`bottom` when attached to a parent's
`top` vs. `bottom` face bit two different parts (cable clip, gridfinity
bin) in two different ways -- once completely silently (wrong shape, no
error), once as a build-time error. Either fixing the convention to be
consistent, or having `aicad build`/`aicad inspect` show the resulting
face's actual outward direction, would have saved real time across the
five parts.
