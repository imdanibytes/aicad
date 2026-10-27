# Freeform surfaces: the mouse (design, 2026-10-26)

## Why

The fourth generality test after the router, the cast-iron vise and the car tire. Daniel asked for "something with
complex curves". The object is a **computer mouse**: an ambidextrous, two-button, wheel mouse whose top is one
doubly curved surface lofted through spline sections, filleted at its ends, shelled, and slit into two buttons. It is
injection-moulded ABS, the process every such housing uses.

Options considered (the object is ours to pick):

| object | freeform content | why not / why |
|---|---|---|
| propeller | twisted airfoil lofts, a patterned blade | one loft aicad can already build; little else curved |
| kettle spout | a section swept and scaled along a 3D curve | one feature (a path sweep) and a revolve |
| **mouse** | a lofted spline top, end blends, a shell of it, button slits through it, a moulded process | **chosen**: every freeform weak point at once (shell, fillet, cut, draft on a B-spline) |

The first probe (a 7-section spline loft, `Shell` from its flat bottom) failed: `shell thickness=2mm did not hollow
the solid`. OCCT's join offset (`BRepOffsetAPI_MakeThickSolid::MakeThickSolidByJoin`) hands back the loft unchanged,
or throws, on a B-spline body (OCCT-160). That decides the first task.

## Principles

- **Generic, no carve-outs.** Every addition is a kernel, measure, check or process capability any part can use; the
  mouse is the showcase, not a special case.
- **Mismatches stay visible.** A wall the shell leaves thinner than asked, a blend that is G1 where G2 was asked, a
  side face with less draft than the mould needs: each is a reading in a check or a lint, never hidden.
- **Additive.** Nothing existing changes meaning; `examples/router` is not touched.

## 1. Shell on freeform bodies

`ops.shell` tries the join offset first, as today. When that fails (an exception, not done, or the solid unhollowed:
the OCCT-160 cases), it falls back to OCCT's *simple* offset (`MakeThickSolidBySimple`) of the open shell (the body's
faces less the openings), on one condition and under three guards:

- **Condition: smooth.** Every edge between two kept faces is tangent (G1: the faces' normals within 1deg along it,
  sampled). The simple offset does not trim offset faces against each other, so at a sharp edge its result is wrong.
  A body with a sharp kept edge keeps the join's failure, explained: `the join offset fails on this freeform body
  (OCCT-160) and the smooth fallback needs every edge between kept faces tangent; <A> and <B> meet at 86deg: fillet
  them first`.
- **Guard: valid.** The result is one valid solid and its
  volume is under the body's.
- **Guard: thickness.** Each inner face's samples lie `thickness` from the outer faces, within 2%; else `feature-failed`
  naming the worst reading and where (a convex radius under the thickness folds the offset).
- **History.** The simple offset keeps the outer faces as they were, `Generated(face)` is its inner face and
  every other face of the result is a rim wall on an opening's edge: tagged `inner[<tag>]` and `rim` as the join's are, frames
  from `_inner_frames`.

The reply notes which offset built the shell (`shell built by the smooth (simple) offset: the join offset failed,
OCCT-160`) as an info diagnostic `shell-smooth-offset`, so a reader knows.

**Before OCCT is asked**, on a body with a freeform kept face: a convex radius under the wall (read by `curvature`,
7 x 7 samples a face) is refused at once, naming the face, its radius and where. OCCT's join offset ran for minutes
on such a body (a 7mm wall over a 6mm fillet) where the refusal takes 0.3s.

## 2. Surface measures and a smoothness check

`aicad measure`:

- `curvature(face)`: the face's principal curvatures, sampled (9 x 9 over its parameters, inside the face): the least
  radius where it bulges out (convex) and where it dishes in (concave), signed by the face's outward normal, each
  with its point. A plane reads none; a cylinder r reads r convex.
- `continuity(a, b)`: along the edges the faces share (sampled, 21 per edge): the largest gap (G0), the largest angle
  between their normals (G1) and the largest jump in normal curvature across the edge (G2, 1/mm, read along the
  direction square to the edge in each face), with where each occurs. Faces that share no edge are `not-measurable`.

A check: `smooth(a, b, level="G1", *, angle=1*deg, jump=None, name=None)`: the faces meet tangent (G1: the normals
within `angle`) and, at `level="G2"`, with the curvature jump under `jump` (default 0.01/mm: radii of 50mm and 100mm
differ by 0.01). Faces are refs of the part's own (a feature role, a fillet's faces) or a direct child's face ports, as
`gap()` takes them. A failure names the reading and where.

## 3. Draft and undercut on freeform faces; an injection-moulding process

The casting lints read draft on planes, cylinders and cones only. A B-spline face now reads its draft from its
samples: the least angle between the surface and the pull direction over the samples (asin |n . pull|), 7 x 7 on a
freeform face. A freeform face whose normal turns through square to the pull (some samples face along it, some
against) has a parting line across it: the lint says so (`the face turns through square to the pull: the mould parts
across it; split it there`). This applies to `cast` parts too.

A new process `moulded` (injection moulding), the casting lints' machinery with its own rules and codes:

| | cast | moulded |
|---|---|---|
| codes | cast-draft, -undercut, -thin-wall, -inside-corner | mould-draft, -undercut, -thin-wall, -inside-corner |
| section | `[cast]` | `[moulded]` |
| min_wall | 4mm | 1.1mm (Protolabs: ABS 1.143 to 3.556mm, its least) |
| draft | 1deg | 1deg (Protolabs: 0.5deg least, 1 to 2deg typical) |
| fillet | 3mm | 1mm (Fabcon: inside radius at least half the nominal wall, about 2mm) |
| pull_direction | +z | +z |

Material `abs` (1.04 g/cm3, typical). `machined()` is not read for a moulded part (nothing is machined).
`Part.pull_direction` serves both processes.

## 4. The mouse (`examples/mouse`)

An ambidextrous wheel mouse, 118 x 62 x 38mm (sizes typical of a medium mouse, assumed). Parts:

- `TopShell` (moulded ABS, 2mm wall): a smooth `Loft` through nine spline sections across its length (each a flat
  foot and one spline over the top, start tangents leaning the sides 3deg in for draft), nose and tail rims filleted
  6mm, shelled 1.8mm open at the bottom; two slits 1.2mm wide cut down through the front half free the two button
  tongues; a wheel slot between them.
- `Base` (moulded ABS): a plate under the shell, its outline the shell's foot (the same section table), a sensor
  window, four feet recesses, two screw bosses.
- `Wheel`: a revolved tyre with grip ribs on an axle, in the slot.
- Two Omron D2F switches (`parts.LimitSwitch("D2F")`), under the button tongues.

Checks: the button tongues stand over the switch plungers (`gap`), the wheel clears its slot, the shell's sides
and top meet smooth (`smooth(..., "G1")`, and a G2 reading that is expected to fail at the rolling-ball fillets,
allowed with the reading), the moulding lints clean, the sizes measured.

## 5. Tests

- `tests/occt/test_occt_160.py`: pure OCP, the join offset of a lofted B-spline solid leaves it unhollowed or
  throws; the simple offset of its open shell hollows it.
- Unit tests per task; Hypothesis fuzz (`ci` and `fuzz` profiles): the fallback shell's volume within 3% of the
  outer area times the thickness on random smooth lofts; `curvature` of random spheres and cylinders exact within
  1e-3; `continuity` of a filleted box's fillet edges G1 within 0.1deg; draft of random tilted B-spline planes.

## Out of scope (named in the findings)

Path sweeps (a section along a 3D curve), curve-network surfaces (Gordon, N-sided fill), true G2 blends (OCCT's
fillets are rolling-ball, G1), variable-radius fillets, a modelled parting surface, mould shrinkage, snap-fits.

## Outcome

Done 2026-10-27 (branch `claude/project-thread-pywtvk`, merged straight to `master`: no PR, Daniel 2026-10-26).
Findings: `docs/superpowers/practice/2026-10-26-mouse-freeform-findings.md`. Renders: `/mnt/project-files/renders/mouse/`.

Built as planned: §1 to §3, and the mouse with all 7 checks passing and no moulding lint. Departures from §4:

- The tongues press their switches at x 44, not further forward: with no extrude up to a face, a post's top must sit
  inside the sloping 1.8mm wall over its whole top, which only the flatter crown allows.
- The base's edge is a loft to an inset outline (OCCT-161: a spline prism's side cannot be drafted); no feet
  recesses or screw bosses. The wheel is a plain drafted disc parted at its middle, without ribs, yoke or encoder.
- No G2 check is kept failing in the example: `continuity()` reads the jump (0.18 and 0.19 per mm) and the
  docstring says so, so the build stays clean.

Added beyond the plan: the smooth shell's rim cut back to a flat opening's plane (OCCT-162 when the cut fails, noted);
the undercut rays ignore a grazing hit on a face's boundary; a tapered spline outline's inradius read on its first
offset, and its refusal naming OCCT-161; freeform inside corners read to 2%; smooth shading in `aicad render`.
OCCT IDs used: 160, 161, 162 (163 to 169 free).

At the merge the tire (merged first) had its own moulding process, `mould`, with the same four lint codes, read per
mould piece (two-plate or segmented). The mouse's `moulded` process was folded into it rather than kept beside it:
the mouse is `process = "mould"` with `[mould]` set to the ABS figures in its `project.toml` (sources in
`aicad.mould_rules`), and the mouse's generic fixes went into the shared machinery (grazing rays, freeform inside
corners in `cast_lints._corners`). The tire's lints already read freeform draft from samples. Dropped with
`moulded`: the "parting across a freeform face" draft warning (the tire's review chose no draft reading there) and
the 7 x 7 freeform draft reading for `cast` parts.

Carry-overs: an extrude up to a face (or "into" a wall); G2 and variable-radius blends; draft on curved faces and a
tapered spline extrude; a closed periodic spline; path sweeps and curve networks; a parting surface, side actions,
shrinkage and sink marks; a button-flex (plastic cantilever) check; the base's fixing, the wheel's yoke.
