# Tier 2 practice report

Five parts, modelled using only README.md, examples/, and `aicad <command>
--help` -- no reading of src/, tests/, docs/, or practice-tier1-done/.
Everything about aicad's actual capabilities below was learned by writing
code and reading the CLI's error messages and diagnostics, not by reading
its source.

Projects: `practice/shelf_bracket/`, `practice/pipe_flange/`,
`practice/pillow_block/`, `practice/picture_frame/`, `practice/sliding_box/`.

---

## 1. Shelf bracket (SLS nylon / PA12)

**Builds:** yes. **Checks:** 2/2 passing (`min_wall`, a shelf-depth check).
**Edit-build cycles:** ~18 (most of it spent probing for a rotate/slot/
chamfer primitive that doesn't exist).
**Render:** `practice/shelf_bracket/out/shelf_bracket-iso.png`

**Matches the conventional design?** Partially. The L-shape, fillet, and
hole layout match; the diagonal gusset and the slots do not, for reasons
below.

**Friction:**
- *Wanted:* `Slot(...)` for the wall leg's slotted screw holes. *Got:*
  `ImportError: cannot import name 'Slot'`. *Fallback tried:* drilling a
  dense row of overlapping round `Holes()` to fake a slot. *Got:* the cut
  itself fails once two holes overlap: `invalid-solid: splits the body
  into N pieces` (even for just two overlapping circles) -- aicad doesn't
  union overlapping hole tools before cutting. *What I built instead:* a
  row of separate, non-overlapping round holes (discrete positions, not a
  continuous slot). *Fix:* either a `Slot`/elongated-hole primitive, or
  make `Holes()` union overlapping tools before the cut.
- *Wanted:* a 45-degree diagonal gusset. *Got:* no `Rotate`, no `Chamfer`,
  no `Sketch`/`Polygon`/`Prism`/`Extrude`/`Loft`/`Mirror`/`LinearPattern`
  import exists, and `Placed.on()` takes no `angle`/`rotation`/`orientation`
  /`tilt`/`pitch` keyword (all tried, all `TypeError`). The only
  transform available is `.on(face, offset=(u, v))`, which reorients a
  box to match whatever face it's attached to, but only in 90-degree
  increments (see the picture frame for how this reorientation actually
  works). *What I built instead:* a staircase of 8 stacked boxes of
  shrinking depth, approximating the 45-degree diagonal with steps. *Fix:*
  either an explicit rotate/angle-placement, or an extruded-profile
  (sketch/polygon) primitive.

---

## 2. Pipe flange, DN25 PN16 slip-on (CNC steel)

**Builds:** yes. **Checks:** 3/3 passing.
**Edit-build cycles:** ~4.
**Render:** `practice/pipe_flange/out/pipe_flange_d_n25-iso.png` (and a
`-bottom.png` to check the hub).

**Dimensions used** (recalled from memory, not looked up -- flag before
using for anything real): D (flange OD) 115mm, b (thickness) 16mm, K
(bolt circle) 85mm, 4x14mm bolt holes, raised face 68mm OD x 2mm, bore
34mm (clearance on a 33.7mm / DN25 pipe). The hub OD/height (48mm/20mm)
are my own estimate, not a standard figure.

**Matches the conventional design?** Mostly, with one deliberate
simplification and one real gap:
- The hub is a straight `Cylinder`, not the tapered hub a real slip-on
  flange has -- there's no loft/taper primitive, only prismatic `Box`/
  `Cylinder`, so a taper isn't expressible at all (not just "no time to
  do it").
- The bore has no lead-in chamfer top or bottom.

**Friction:**
- *Wanted:* `Chamfer(...)` on the bore's edges. *Got:* no `Chamfer` import
  anywhere in aicad -- `Fillet` is the only edge-break feature.
- *Wanted (fallback):* `Fillet(1mm, edges_between=(some_face, self.bore))`
  to at least round the bore's edges instead. *Got:*
  `bad-feature-args: expected a face reference like self.base.top, got
  <Holes object>` -- a `Holes()` feature doesn't expose a face for its own
  bore wall the way a `Box`/`Cylinder` does, so there's no reference to
  fillet at all. *What I built instead:* nothing -- the bore is left
  square-edged. *Fix:* a `Chamfer` feature, and/or a face reference for a
  hole's own bore wall.
- Minor: `Holes(...).through(self.hub.bottom)` failed with
  `reference-cardinality: expected 1 face, got 0 (consumed by 'hub')` --
  the face you attach *to* gets consumed by the union and disappears;
  you have to use the *opposite* named face (`hub.top`, spatially the
  lower, far end) to reference the hub's open end. Not a bug, just
  non-obvious until you hit it once.

---

## 3. Pillow-block bearing housing, 608 bearing (CNC aluminium 6061)

**Builds:** yes, first try after the catalog lookups. **Checks:** 3/3
passing.
**Edit-build cycles:** ~2 (one dimension fix after the first render showed
the mounting holes cutting into the boss).
**Render:** `practice/pillow_block/out/pillow_block-iso.png`

**Matches the conventional design?** Yes, closely. `BEARING_608` and
`fit(bearing, "press")` came straight from the catalog (bore 8mm, OD
22mm, width 7mm, press-fit bore 21.9mm) -- no hand-typed bearing numbers.
The pocket-plus-through-hole trick (a blind `Holes(press_d, bearing.width)`
pocket from the boss top, and a separate, narrower through-hole from the
base) produces a genuine shoulder where the two diameters meet, which is
exactly the axial-locating feature asked for, and it's not a workaround --
that's just how you'd model it in any CAD tool.

**Friction:**
- Same slot problem as the shelf bracket: "two slotted mounting holes"
  became two round holes per side (four holes total), for the same
  `invalid-solid` reason.
- The only real hiccup was a design mistake, not an aicad limitation: my
  first boss/base dimensions put the mounting holes right where the boss
  was, so `aicad build` succeeded but the render showed the holes biting
  into the boss. Fixed by enlarging the base and shrinking the boss
  slightly.

---

## 4. Picture frame, 5x7 inch (oak, woodwork, process none)

**Builds:** yes. **Checks:** 3/3 passing.
**Edit-build cycles:** ~25 (this part accounts for most of the session's
time -- see below).
**Render:** `practice/picture_frame/out/picture_frame-iso.png` and
`-top.png`.

**Are the rails separate parts? No** -- and not by choice. I tried
building a `Rail(Part)` class and instantiating it four times first,
matching the enclosure example's Case/Lid/Pcb style. Two things blocked
it, both confirmed by the CLI's own errors, not assumed:
- A child `Part` instance has no `.on()`: attempting
  `Rail(...).on(face, offset=...)` gives
  `unknown-role: rail has no feature, part, or port 'on'`. Only plain
  features (`Box`, `Cylinder`, ...) support `.on()`.
- `mate()` has no offset: `mate(a, b, offset=(...))` gives
  `TypeError: mate() got an unexpected keyword argument 'offset'`. `mate()`
  only makes two ports/faces exactly coincident.

Between them, there is no way in aicad today to place four independent
sibling `Part` instances at four different corners of a rectangle. So the
whole frame is **one `Part`**, and the four rails are `Box` **features**
chained corner-to-corner with `.on()`.

**Matches the conventional design? No, and this is the biggest mismatch
in the whole set.** The corners are square butt joints, not 45-degree
mitres -- there is no way to cut an angled joint at all (no `Chamfer`, no
arbitrary-angle placement, no polygon/sketch/extrude). For a picture
frame, whose entire visual identity is the mitred corner, this is a
significant gap, not a cosmetic one.

**What did work, and was worth documenting carefully:** `.on(face,
offset=(u, v))` **does reorient** a box to match whatever face it's
attached to -- its local x/y/z get remapped to the target face's own two
in-plane axes plus the face's outward normal -- which is how the four
rails form clean 90-degree corners with no explicit rotate call. Getting
this right took a lot of trial and error:
- The u/v mapping follows the target face's *world* normal, not the box's
  original local face names: for a face whose outward normal is a given
  world axis, the other two world axes (in x, y, z order) become u and v,
  and a newly-attached box's local x -> u, local y -> v, local z ->
  extension (the normal direction).
- A first feature (no `.on()`) is **not** centred in z: it sits with its
  bottom at world z=0 (x and y are centred, z is not) -- this cost a
  couple of cycles until I checked `bbox()` on `.top`/`.bottom` directly.
- Face names (`front`/`back`/`top`/`bottom`/`left`/`right`) are fixed
  local identities, but which one ends up "up" depends entirely on the
  attachment history -- I initially guessed wrong (used `.front` when
  `.back` was the upward one) and got the rebate lip built 9mm into the
  wrong side of the frame (a z-range of -9..0 instead of 6..15) before
  checking a specific face's `bbox()` to find the real convention.
- Once two originally-separate faces merge in a boolean union (e.g. the
  backing ring's top surface, once all four rails are joined), querying
  a single rail's own face by name can return the whole merged face
  (spanning the entire frame), or resolve to "no faces" if that rail's
  contribution was fully consumed -- expected behaviour once you know
  about it, surprising the first time.

**Other friction:**
- The rebate (for glass/mat/print/backing) has no dedicated feature
  either -- no generic rectangular pocket/subtract, only `Holes()` (round)
  and `Shell()` (uniform offset shell, not a one-sided step). Built
  instead as an **additive** stack: a full-width backing layer plus a
  narrower, raised face lip shifted toward the outer edge, leaving the
  inner strip of the backing exposed as the rebate shelf. Works, and
  isn't really a "fake" -- it's how you'd actually assemble a lipped
  frame moulding from timber -- but it took the corner-attachment
  discoveries above to place correctly.
- The hanging slot: same `invalid-solid` problem as the other two parts'
  slots. Two round holes stand in for it.

---

## 5. Sliding-lid box (plywood, process none)

**Builds:** yes. **Checks:** 2/2 passing.
**Edit-build cycles:** ~10.
**Render:** `practice/sliding_box/out/sliding_box-iso.png`

**Is the lid a separate part? Yes** -- `Lid(Part)`, mated to the box with
`mate()`.

**Matches the conventional design?** Reasonably well: four walls, a
groove near the top of three walls (back, left, right), the front wall
stopping short so the lid can slide in, and a lid with a finger notch.

**Friction:**
- The groove (a dado near the top of a wall) has no cut primitive either,
  for the same reason as the picture frame's rebate: no rectangular
  subtract. Built each grooved wall as three Z-stacked slabs -- a
  full-thickness base, a thinner mid slab shifted flush to the outer
  face (leaving the inner face recessed by the groove depth), and a
  full-thickness cap -- the same additive technique as the frame's rebate
  and the bracket's gusset staircase. It is workable, but it's the same
  gap showing up a third time.
- The finger notch: a `Holes()` circle centred exactly on the lid's front
  edge doesn't make a notch, it **severs the edge face into two pieces**
  (`reference-cardinality: expected 1 face, got 2`) -- any full-depth cut
  that touches a flat face's boundary disconnects that face into two
  regions, however narrow the cut. Fixed by making the notch a *blind*
  hole (not `.through()`, but `Holes(d, depth)`) so material remains at
  the bottom of the edge and the face stays one piece. This is a real
  gap: there's no way to cut a true edge-breaking scallop that goes all
  the way through.
- Placing the lid: `mate()` only makes two faces exactly coincident, with
  no offset, and it appears to align the *centroids* of the two mated
  faces. My first attempt mated the lid's whole bottom face to a wall's
  top face and the lid ended up centred on that wall's footprint,
  sticking 43mm out of the back of the box. Fixed by mating the lid's
  *back* edge face to the groove backstop's inner face instead (both
  similarly-sized, similarly-positioned faces), which correctly seats it
  flush. Getting a moving part like a drawer or a sliding lid to land in
  the right resting position by `mate()` alone requires hunting for a
  same-size, same-position face pair -- there's no way to just say "put
  this here, offset by (x, y, z)".

---

## Missing features, ranked by how many parts they blocked

1. **No arbitrary-angle placement, and no polygon/sketch/extrude/loft
   primitive** (only axis-aligned `Box`/`Cylinder`, reoriented in
   90-degree steps by `.on()`) -- blocked **3 parts**: the shelf bracket's
   45-degree gusset (built as a stepped staircase instead), the picture
   frame's mitred corners (built as square butt joints instead -- the
   single biggest conventional-design mismatch in this set), and the
   pipe flange's tapered hub (built as a straight cylinder instead).
2. **No slotted/elongated-hole primitive, and overlapping `Holes()` fail
   the boolean cut** (`invalid-solid: splits the body into N pieces`)
   **instead of merging into one** -- blocked **3 parts**: the shelf
   bracket's adjustment slots, the pillow block's mounting slots, and the
   picture frame's hanging slot. All three fell back to rows of separate,
   non-overlapping round holes.
3. **No generic rectangular pocket/subtract feature** (only `Holes()` for
   round holes and `Shell()` for a uniform offset shell) -- blocked
   **2 parts**: the picture frame's rebate and the sliding box's groove,
   both worked around by stacking boxes additively rather than cutting a
   pocket.
4. **`mate()` has no offset, and `Part` instances have no `.on()`** --
   blocked **2 parts**: the picture frame (couldn't assemble four rails
   as separate `Part`s at all, had to become one part with four features)
   and the sliding box (placing the lid took hunting for a coincidentally
   same-sized face pair instead of a simple positional offset).
5. **No `Chamfer` primitive** (only `Fillet`) -- blocked **1 part**: the
   pipe flange's bore lead-ins are left square-edged.
6. **A `Holes()` feature exposes no face for its own bore wall**, so you
   can't `Fillet`/`Chamfer` a drilled hole's edge even as a substitute for
   a real chamfer -- blocked **1 part**: the pipe flange, compounding
   friction point 5.
