# Shell investigation: nondeterminism and refusals without a cause

harden-m2, 2026-10-01. OCCT 8.0.1 (cadquery-ocp 8.0.1), `BRepOffsetAPI_MakeThickSolid::MakeThickSolidByJoin`
as `ops.shell` calls it: `GeomAbs_Arc` join, `BRepOffset_Skin`, `Intersection=False`, `SelfInter=False`,
`RemoveIntEdges=False`, tolerance `SHELL_TOL` = 1e-3. The two problems come from spec §10's M2b carry-overs and
`.superpowers/sdd/shell-tight-report.md`.

## Summary

| question | answer |
|---|---|
| Can the nondeterminism be reproduced? | Yes, but rarely: 5 of about 830 captured shell inputs. |
| What triggers it? | Where the input's sub-shapes live in memory. OCCT 8 hashes a `TopoDS_Shape` by its `TShape` address, and the thick solid walks hash maps in hash order. The same objects always give the same result; a copy (new addresses) can give another. |
| Is it global state, a cache, parallel mode or fuzzy settings? | No. `BOPAlgo_Options::GetParallelMode()` is False, aicad sets no fuzzy value, and the thick solid has no parallel switch. The input is not mutated: its BREP is byte-identical before and after a shell. |
| What differs? | Validity, volume and shell structure, with the same face and edge counts. One input gave 7695mm³ (valid, two crossing shells) or 77341mm³ (invalid). |
| Different *accepted* geometry? | Not found. Every variation was between two refusal reasons ("not a valid solid" and "crossing shells"). 292 inputs that build, each rebuilt from 16 address layouts (4672 builds), gave one result each. |
| Can a setting make it deterministic? | No. No setting controls the map order. |
| Bare refusals | 363 of 537 refusals had no cause. 131 still did not with the first version of the causes, 150 after the final review's corrections (§2, After). Three new causes, each measured against the shells that build, now cover the rest. |

## 1. Nondeterminism

### Reproduction

1. Capture every `ops.shell` input. A `sitecustomize` on `PYTHONPATH` wraps `aicad.kernel.ops.shell` in each fuzz
   worker. It writes the input BREP, the opening face indices, the thickness and the outcome.
2. Run the ops fuzz, one seed at a time: `--hypothesis-profile=fuzz --hypothesis-seed=1` (then 2 and 3). This gave
   412 shell calls. Run a hunt of 300 programs of 1-3 hole, revolve, fillet, pocket or boss steps followed by 1-2
   shells (`random.Random("hunt")`). This gave 456 more.
3. For each input, run `ops.shell` 6-8 times in one process. Before each run, read the BREP again (new `TShape`
   objects) and churn the allocator with a random number of throwaway booleans. Compare the outcomes.
4. Run every input that built 16 times this way.

All probes ran under `tools/quiet.py`.

The same flip shows without a BREP round trip. `BRepBuilderAPI_Copy` of one input in one process, 30 copies:
25 gave the valid, two-shell result (7694.996mm³) and 5 gave the invalid one (77340.879mm³). On the *same* objects,
40 calls in a row gave 40 identical results.

### What varies

| input | outcomes across address layouts |
|---|---|
| fuzz seed 1, `pocket0.end` opened, t = 1.0165mm (two captures) | "OCCT left the hollow's wall crossing the body's own surface" or "result is not a valid solid" |
| fuzz seed 3, t = 0.4mm | the same two |
| hunt, t = 0.60mm and t = 0.89mm | the same two |

The pair is always a solid with an inner shell that crosses the outer one, or the same faces assembled into an
invalid solid. Both are refused. Nothing flipped between built and refused, and no built result varied:

| set | inputs that build | layouts each | varied |
|---|---|---|---|
| fuzz seeds 1-3 | 193 | 16 | 0 |
| hunt | 99 | 16 | 0 |
| the 14 shell inputs of the fuzz regressions (the hunted loose shells included) | 14 | 50 (with churn), plus 25 full rebuilds of the input | 0 |

The figures in the old carry-over (a 0.3065 or a 0.334mm loose edge, 267.65 or 267.48mm³) did not reproduce. The
input to `shell_leaves_a_loose_edge` gave 267.651084mm³ and a 0.30655mm edge on every one of 50 layouts and 25
rebuilds. The likeliest explanation is that the old figures came from a different input, made by code from before
the tightening change.

### Why

OCCT 8's `TopTools_ShapeMapHasher` hashes a shape by its `TShape` pointer and its location. `BRepOffset_MakeOffset`
(analysis, inter-3d, loop making) iterates `NCollection_Map`/`DataMap`s, whose order follows those hashes. So the
order in which it intersects and trims faces depends on where the allocator put the input's sub-shapes. That
depends on everything the process did before, and on ASLR across processes. For almost every input the order does
not matter. On near-degenerate ones (an inner wall grazing the outer surface) it decides how the faces are
assembled.

### Fix: what was done and what was not

- **No setting fixes it.** Parallel mode is already off, and nothing in the API fixes the map order. Rebuilding
  the input from a canonical BREP does not help either, because the addresses still differ.
- **No build-twice guard.** A second build on a copy would cost about as much as the shell itself. It would also
  catch a flip only when the two layouts happen to differ (about 30% for the inputs that flip), and every flip found
  is between two refusals. If a varying *accepted* result is ever found, that guard is the remedy: compare volume,
  face count and validity, and refuse on a mismatch.
- **Pinned:** `test_a_hunted_shell_does_not_depend_on_where_its_input_lives` (`tests/kernel/test_fuzz_ops.py`).
  The hunted tightening regressions assert that the raw shell comes back loose, and the carry-over feared that this
  could turn flaky. For their four inputs, the raw result is now asserted identical on 6 fresh copies. A copy is
  enough to expose the flip on an input that varies (above).
- **`check_determinism`:** the flips found are between two failures. A failed build is not fingerprinted, so they
  cannot fail it. The failure *message* of such a part can differ between two builds.

## 2. Refusals without a cause

### Sample

There were 537 refused shells: fuzz seeds 1-3 and the hunt, captured as above. The six vent variants of friction
20 are counted separately. 363 had no cause:

| bare refusal | count | what OCCT did |
|---|---|---|
| `failed` (builder not done) | 196 | `BRepOffset_NotConnectedShell` 105, `UnknownError` 75; 4 raised (`GeomAPI_ProjectPointOnCurve::LowerDistanceParameter`, `BRep_Tool:: no parameter on edge`) |
| `did not hollow the solid` | 133 | every one: OCCT returned the input unchanged (no face `Generated`, same volume) |
| `result is not a valid solid` | 34 | mostly invalid by `BRepCheck`; some inside out (valid, negative volume, 2-5 shells); 1 not done |

The `BRepOffset_Error` codes do not tell a user what to change. They now go in the debug detail
(`builder_status`: `BRepOffsetAPI_MakeThickSolid: IsDone()=False, Error()=BRepOffset_NotConnectedShell`), not in
the message.

### Causes found, and how each was checked

Each new cause is a fact about the input that can be measured. Each was kept only if it is rare among the 297
shells that build (the 292 fuzz and hunt inputs that build, in the table of §1, and the 5 vent variants below that
build):

1. **Walls that collide** (`_colliding_walls`; friction 20). A face is offset inward by t. If a point a wall's
   thickness behind it lies within a wall (at most t away) of another face that shares no vertex with it and faces
   it, the two walls collide. Faces next to each other are left out, because their walls always meet at a convex
   edge. "Faces it" means the two normals there have a dot product below -0.5: a vent's web is at -1, while a face
   across a small chamfer is at 0 (final review: a 12x12x6 box with its top-front edge chamfered 0.5, shelled
   1.5mm open at the bottom, was said to have colliding walls 1.288mm apart; it now gets no cause). A web of
   exactly two walls counts (`d <= t`): the 7mm pitch below fails, and the first version, testing `d < t`, named
   nothing there. The friction 20 vents
   show it: six 3mm vents on a 6mm pitch, cut 3mm deep, then a 2mm shell. The web between two vents is 3mm, and
   two walls need 4mm. With the pitch measured:

   | vents | builds? | cause fires |
   |---|---|---|
   | 3mm deep, 6mm pitch (web 3mm) | no | yes |
   | 3mm deep, 7mm pitch (web 4mm = 2t) | no | yes |
   | 3mm deep, 9mm pitch (web 6mm) | yes | no |
   | 1.5, 1.9 or 2mm deep (not deeper than the wall) | yes | (it is only asked on failure) |
   | one vent | yes | no |

   The first version (no facing test, `d < t`) fired on 193 of 369 bare refusals (the vents included) and on 13
   of the 297 shells that build (4%). With the facing test it holds on 9 of the 297 (3%; 3 of them vent variants
   whose vents are not deeper than the wall), and it is the reported cause of 136 of the 537 refusals. It drops 37
   refusals the first version named (most of them were given an earlier cause anyway); in the 28 of them from the
   hunt, the two faces met at about 90deg (|dot| < 0.05) in 18 and ran parallel (dot 1) in 7, and the most
   nearly facing pair was at dot -0.36. So it is a measured fact
   ("the walls ... collide near"), and the fix it suggests is conditional ("if a feature cut before the Shell made
   them, cut it after the Shell; or use thickness < g/2"). Message:
   `the walls offset from vented.vents[0].side[+u] and vented.vents[1].side[-u] collide near (-11.5, -22.4, 11.2):
   the material between them is only 3mm thick, no thicker than two walls (4mm): if a feature cut before the Shell made
   them, deeper than the wall, cut it after the Shell; or use thickness < 1.5mm`.
2. **An opening too narrow for its walls** (`_narrow_opening`). The thick solid extends the inward offset of each
   face that meets the opening at a convex edge, and the hollow reaches the opening only where a point of it lies
   more than a wall behind all of them. A 45deg chamfer with legs d opened with walls t needs d > 2t: it reaches
   d/2. Below that, OCCT hands the body back unchanged. The cause fires at a reach of 1.05 t or less, only when every
   opening that could be measured is that narrow, and names the narrowest; an opening that cannot be measured (no
   convex neighbour, no sample point) is skipped. Of the 297 shells that build, the narrowest reached 1.65 t, and
   none fired. It is the reported cause of 36 of the 537 refusals (42 in the first version, which named the
   widest opening and counted an unmeasured one as reaching 0). Message: `the opening bevel.face[base.back, base.bottom] is too narrow for walls of 1mm: no
   point of it lies more than 0.75mm inside the faces around it, so their walls close it off: open a wider face, or
   use a thinner wall`.
3. **A corner of more than three faces on the opening** (`_crowded_corner`). Two chamfers or fillets meet at a
   corner of the opening. A 30mm cube had its front-top and front-left edges chamfered or filleted: shelled open
   at the top it does not hollow, and open at the bottom it builds. The cause fired on 57 of 369 bare refusals and
   on none of the 297 shells that build. Message: `the opening base.top has a corner near (0, 2, 30) where 4 faces
   meet (base.left, bevel.face[base.front, base.left], bevel.face[base.front, base.top]), and OCCT's shell fails at
   a corner where more than three faces meet: shell first and add the feature that made that corner after, or
   open another face`.

They run after the existing causes, in this order: the body too thin, a tangent opening, a fillet or post thinner
than the wall, then narrow, corner, collide. Explaining a refusal takes a median of 0.19s, a p95 of 0.45s and a
maximum of 0.94s, shell included. `_colliding_walls` stops looking after 2s (the budget, spec §5.5).

### After

The same 537 refusals were run through `ops.shell` again, with the first version of the causes and again after
the final review's corrections (the facing test and `d <= t` for colliding walls, unmeasured openings skipped):

| refusal | before | first version | after review |
|---|---|---|---|
| with a cause | 174 | 404-406 | 387 |
| the walls collide | — | 148 | 136 |
| an opening runs smoothly into its neighbour (existing) | 97 | 97 | 97 |
| a fillet or round face thinner than the wall (existing) | 53 | 53 | 53 |
| a corner of more than three faces | — | 43 | 43 |
| an opening too narrow | — | 42 | 36 |
| crossing shells, sealed void (existing) | 22 | 22 | 22 |
| **bare** | **363** | **131** | **150** |

(The counts move by one or two between re-runs: the inputs that flip trade "not a valid solid" for a crossing or colliding cause. All 537 stay refused.)

The 150 still bare after the review (the first version's 131 in brackets):

| refusal | count | OCCT |
|---|---|---|
| `failed` | 58 (54) | `BRepOffset_NotConnectedShell` |
| `failed` | 34 (25) | `UnknownError` |
| `failed` | 2 (2) | raised |
| `did not hollow the solid` | 35 (30) | input returned unchanged |
| `result is not a valid solid` | 21 (20) | |

Most have a cylinder or cone among their faces (holes, revolves, tapers), and no simple measure separated them
from shells that build. They stay bare.

## What remains

- **Nondeterminism:** the address dependence is unfixable from Python. The only variations seen are between two
  refusals. A long-lived process (the MCP server, the worker) can still report a different *reason* for the same
  failing shell on a second build.
- **150 bare refusals per about 870 fuzz and hunt shells** (17%; 131 before the final review's corrections), mostly `NotConnectedShell` and `UnknownError` on
  bodies with curved faces.
- **The colliding-walls cause** also holds on 3% of shells that build (9 of 297). When such a shell fails for another reason,
  the message names a real collision that is not the reason. Its fix is worded as a condition for that reason.
- **Scratch tooling was not committed** (the final review re-ran it from the session scratchpad): the capture `sitecustomize`, the hunt, and the variance and
  classification scripts.
