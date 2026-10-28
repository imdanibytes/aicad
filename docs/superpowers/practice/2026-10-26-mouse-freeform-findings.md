# Freeform computer mouse: status and findings

The fourth object after the router, the vise and the tire: a three-button wired mouse (`examples/mouse`), 118 x 63 x 39mm. Daniel asked for "something with complex curves". The mouse was picked because one moulding exercises every freeform weak point at once: a loft through spline sections, rounds on it, a shell of it, cuts through it, and draft read on B-spline faces.

It builds with all 7 checks passing and no warning. The top shell, the base and the wheel read no moulding lint.

## What aicad gained for it

- **Shell on freeform bodies.** OCCT's join offset leaves a smooth spline loft unhollowed or throws (OCCT-160). `Shell` now falls back to OCCT's simple offset when every edge it keeps is tangent, and says so in a `shell-smooth-offset` note.
  - The walls are measured afterwards: 7 x 7 samples per inner face, within 2%.
  - A sharp kept edge is refused, naming the two faces, their angle and the fix (a Fillet).
  - A convex radius smaller than the wall is refused in 0.3s. Before, OCCT ran for minutes on it.
  - The rim is cut back to a flat opening's plane, as the join offset leaves it. Where OCCT's boolean can't cut it (OCCT-162), the note says how far the rim reaches past the plane.
- **Surface measures.**
  - `aicad measure 'curvature(face)'` gives the tightest convex and concave radii.
  - `aicad measure 'continuity(a, b)'` gives the gap, the normal angle and the curvature jump across the shared edge, and a level: G2, G1, G0 or apart.
- **The `smooth(a, b, "G1" | "G2")` check.** It reports a failure as the angle, or as the jump with the radii it comes from.
- **Moulding read on freeform faces.** The mouse first had its own `moulded` process; the tire, merged first, brought `process = "mould"` with the same four `mould-*` lints, so the mouse was folded into it. Its `project.toml` sets `[mould]` to an ABS injection moulding's figures: min wall 1.1mm, draft 1deg, inside radius 1mm (Protolabs and Fabcon, in `aicad.mould_rules`). What the mouse added to the shared lints:
  - A freeform face that dishes in tighter than the inside radius counts as an inside corner (cast parts too).
  - A `mould` part's fab-pack blank reads "moulded", not "printed", and is not a machined part.
- **Smooth shading in `aicad render`.** Each pixel is shaded by its triangle's surface normals, interpolated. Before, a freeform face rendered as lumpy facets.
- **Fixes found on the way:**
  - The undercut reading (casting and moulding) no longer counts a ray that grazes a face's boundary. This is a drafted slit's own edge, whose tolerance OCCT grows to 0.13mm.
  - A tapered spline outline's closing depth was read as 0mm, because OCCT's 2D offset splits a spline into more edges.
  - A tapered spline outline's refusal now names OCCT-161 and the way round (a loft to an inset copy).
  - Freeform inside-corner radii are read to 2%, the error of OCCT's B-spline fillet approximation.
- **OCCT issues:**
  - OCCT-160: the join offset on a spline loft.
  - OCCT-161: `DraftAngle` can't tilt a spline prism's side.
  - OCCT-162: a boolean misreads a simple-offset hollow.
  Each has a pure-OCP repro.
- **Tests:** unit tests, Hypothesis fuzz (curvature of balls and bores, the fillet jump, the smooth shell's thickness on random domes, freeform draft), the three repros, and `tests/test_mouse.py`.

## Where aicad fell short (findings)

1. **No extrude "up to a face".** The button posts must end inside a 1.8mm wall that slopes. Their tops were set by hand from rays fired at the wall, and they only fit where the top is nearly flat (x 44). A post further forward, where real mice press, has no height that stays inside the wall over its whole top.
2. **Fillets are rolling-ball, so G1 only.** The nose and tail rounds pass `smooth(..., "G1")`, but their curvature jumps 0.18 and 0.19 per mm, which shows as a highlight break on a glossy shell. There is no G2 blend (curvature-continuous fillet) and no variable-radius fillet.
3. **Draft only on planar faces, and taper not on spline outlines.** `Draft` refuses curved faces, and a tapered `Extrude` of a spline outline fails in OCCT (OCCT-161). The base's drafted edge is a loft to a hand-inset outline, so its draft is approximate (the lint reads it over the 1deg minimum).
4. **No closed periodic spline.** A closed smooth outline needs two splines that meet tangent, so every oval has two seams.
   *Since (path sweeps, 2026-10-27):* `Sketch.spline(points)` is one closed periodic spline, and `Spine.spline(points, closed=True)` sweeps a ring. The mouse itself is not yet remodelled with it.
5. **No path sweep, curve network or Gordon surface.** The shell is a loft through cross-sections only. Shapes defined by side curves, or by a top curve and a plan curve, can't be modelled directly.
   *Since (path sweeps, 2026-10-27):* `Sweep(profile, along, guide=rail, scale="uniform"|"u"|"v")` carries a profile along a spine with its size set by a guide rail (24 stations, swept smooth: OCCT's own guide modes fail, OCCT-270), and `sections=[(s, sketch), ...]` changes the profile along the way. That is the first step towards side-curve surfaces; a curve network or Gordon surface is still missing.
6. **The moulding model is basic:**
   - The mould is still read as two halves parted between up-facing and down-facing faces.
   - There is no modelled parting surface, no side actions or lifters, no shrinkage, and no sink-mark check for the posts on a thin wall.
   - Core-pin holes are left out of the draft lint.
7. **No check that a button can be pressed.** Nothing checks the plastic tongue's flex, its click force, or the switch's travel through the post (D2F: 0.5mm pretravel, 0.25 overtravel). Only the 0.3mm rest gap is checked.
8. **The shell's join offset is slow before the fallback.** It takes about 3s to fail on the mouse. The whole top shell builds in about 15s cold, and the moulding lints add more.
9. **Silhouettes.** Thin dark streaks still show along some freeform silhouettes in renders, from the mesh's chords against the outline test.

## Not modelled (what the mouse still lacks)

- The base's fixing: no screws, bosses or clips.
- The wheel's yoke, axle and encoder. The wheel floats in its slot.
- The cable and its strain relief, the sensor and lens, the PTFE feet, and side buttons.
- The board's standoffs and its hole pattern. The board lies on the base.

## Follow-up 2026-10-28: the base's fixing

The hardware-fits spec (§5) gives the mouse its base's fixing. Two EJOT PT K25 thread-forming screws go up through counterbored clearance holes in the base, into two 5.5mm bosses moulded in the shell behind the board. The bosses are drafted 1.5deg, grown from the foot's plane `until` the wall's inside, and their roots are rounded 1.2mm: a 1mm fillet on the drafted root reads 0.96mm, under the mould's 1mm.

Their pilots are `hole.pilot(PT_K25, "forming", material="abs", wall=1.8*mm)` (EJOT's ABS row). The fab pack finds the two screws, PT K25x7, a 1.2mm grip and 5.8mm engaged, and the base's build step drives them into `shell.pilots`. The bosses' walls are over 60% of the 1.8mm shell, so `mould-boss-sink` notes them at info level.

The nose is still held only by the foot round it: a real mouse hooks its base under the nose. The board's standoffs are not modelled.
