# Fillets that heal (W4)

Workstream W4 of the plan from the open GitHub issues (2026-12-03,
https://claude.ai/artifact/HEdj8ief9a1DHPfa8VScgZ): root cause R4, "fillets die on slivers and merged faces".
Issues: #78 (a root ring 0.4mm short of a flange's side), #56.1 and #65.3 (a fillet that fails on a few edges fails
the whole feature), #47.1 (a second root ring crossing the first's fillet), #47.2 (a fillet between cored faces is
not cored), #60.2 (a Draft whose neutral merged into another face), #56.2 (a section exactly on an axis).

## 1. The problem

`Fillet` hands its edges to OCCT's `BRepFilletAPI_MakeFillet`. Where OCCT cannot round an edge, the feature
fails, and the model has to drop the round or shrink it everywhere. The commonest case in the examples is a root
edge ending near a step that is smaller than the radius (OCCT-800). The intake manifold's runner blocks stand 0.4mm
inside the flange's sides, so their roots could not be rounded at 3mm. A cast part's corners are what fillets are
for, so this blocks the cast style (#77) and softer grown bodies.

Two readings downstream are also wrong:
- A fillet face between two cored faces is read as cast in the mould, so it needs draft and a way out (#47.2).
- A `Draft` whose neutral face merged into a bigger face cannot find the face (#60.2).

## 2. Design

**The pipeline.** `Fillet(..., heal=True)` is the default:

1. Try the native fillet. If it is done and valid, it is the result, and nothing below runs.
2. If it fails, split the edges into OCCT's contours (tangent chains). Find each chain that rounds on its own, then
   the largest set of them that rounds together. Round that set natively.
3. Roll each edge that is still sharp (`kernel/fillet_heal.py` `roll`):
   1. Build a box around the edge's whole curve, enlarged by 3r.
   2. Split the box by the two faces' extended surfaces.
   3. Take the free wedge piece.
   4. Fillet the wedge's own edge, which OCCT can do because the wedge has no step.
   5. The blend is the wedge less its rounded copy.
   6. Trim the blend by the material side of each convex face within 1.5r of the edge (the step OCCT could not get
      past), and by mitre planes where it meets another rolled edge.
4. Fuse the blends into the body in one boolean, with blends that meet at a mitre unioned first. A blend whose box
   or mitre faces end up on the skin is a leak and is refused.
5. Name any edge still sharp, with why: a convex edge is not rolled, a surface that cannot be extended, or a fuse
   that failed. The rest of the fillet still rounds, with a `fillet-sharp` warning that gives the largest radius
   that rounds those edges on their own.
6. If an edge that rounds on its own is left sharp, the fillet fails whole, with its old report. This happens when
   the edges only fail together, as on a 5mm cube's top at r4. In that case no partial result is a fair guess.

`fillet-rolled` (info) names the rolled edges. `heal=False` keeps the old behaviour.

**Naming.** Rolled faces are tagged like any fillet's: `<feature>.faces` and `<feature>.face[a, b]`. A face on the
surface of A, B or a trim keeps that face's tags, so every downstream reading treats a rolled fillet like a native
one.

**Provenance (#47.2).** The cast kit's `cored_test` and `machined_test` count a fillet or chamfer face as covered
when both of its sides are covered, recursively. A fillet between cored faces is cored, and one between machined
faces is machined.

**Draft (#60.2).** If the neutral reference resolves to no face, because it was merged away, the Draft uses that
face's nominal frame. A merged planar face that the neutral crosses is split there, and only the piece on the
neutral face's side is drafted.

**Section on an axis (#56.2).** This already works on master: `aicad render ... --section yz:-146.25` on the
engine's head casting shows the cut face. No change.

## 3. Out of scope

- Rolling convex edges.
- G2 and variable-radius heal.
- Freeform surfaces (B-spline faces are not extended).
- Corner patches where a rolled blend meets an earlier fillet.

## Outcome

Landed (2026-12-03, branch `claude/project-thread-pqawim`, merged straight to master):

- `kernel/fillet_heal.py`, and `blend_ops.fillet(heal=)` / `_healed`.
- `Fillet(heal=True)`.
- The notes `fillet-rolled` (info) and `fillet-sharp` (warning, allowable).
- Provenance through fillets in the cast kit's `cored_test` and `machined_test`.
- Draft on a merged neutral (`feature_apply._made_plane`, `_split_merged`).
- OCCT-800 (`tests/occt/test_occt_800.py`).
- `tests/kernel/test_fillet_heal.py`, with a Hypothesis fuzz test of rolled roots over radius, gap and width: one
  valid solid, adding material within the fillet's bound.

Examples changed:
- The engine's intake manifold rounds its four runner blocks' roots on the flange (`block_root_1..4`, rolled; #78).
- The engine block's jacket floor and roof, and its crankcase bay's rounds, are no longer listed as cored by hand:
  the fillets between cored faces are cored by provenance (#47.2).

Carry-overs:
- Corner patches where a rolled blend meets an earlier fillet. The engine head's lug feet and the cam cover's lugs
  (#65.3) roll, but leave creases at the root fillets, so those examples are unchanged.
- A second root ring whose blend crosses the first ring's torus (#47.1): the fuse fails, so the fillet still fails
  with its edge report. The issue's sketch workaround stands.
- Rolling convex edges.
- G2 and variable-radius heal.
- Freeform faces (no extended surface).
