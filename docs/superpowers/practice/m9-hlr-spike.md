# M9 Task 1: the HLR spike on the router (2026-10-25)

The roadmap's drawing risk (spec §1, "The kill"): is OpenCascade's exact hidden-line removal (`HLRBRep_Algo`) fast enough for the router's part drawings, or do the views need `HLRBRep_PolyAlgo`?

**Answer: exact is fast enough.** The three heaviest made parts take 0.03–0.28s a view, and all four default views of all 25 made rows take 4.3s in all. The fallback stays as a safety net and is never used on the router. It is a face count, not a time (see Findings).

## How it was measured

- **Setup:** the cloud box (4 CPUs), cadquery-ocp 8.0.1. A warm copy of `examples/router`, built with `build_file("parts/router.py", deferred=True)` (321s on this box).
- **Parts:** the made rows from `bom_build(...).members`, each row's first instance, ranked by the face count of `local_body`.
- **Each view:** `kernel.drawing_views.project` of `shop_body(node)`, the part moved into its shop frame. The times are wall time for the whole call: HLR, edge classification, the coincident-hidden-line filter and the canonical sort.

## The three heaviest made parts

| Row | Part | Faces | Shop size (mm) | top | front | iso | top (poly) | front (poly) | iso (poly) |
|---|---|---|---|---|---|---|---|---|---|
| P04 | `router.y.plate` | 156 | 340 × 340 × 62 | 0.047s | 0.150s | 0.130s | 0.545s | 0.295s | 0.462s |
| P02 | `router.y.bed` | 128 | 500.2 × 248 × 53 | 0.025s | 0.060s | 0.185s | 0.286s | 0.179s | 0.227s |
| P07 | `router.x.bed` | 106 | 464.7 × 120 × 53 | 0.028s | 0.281s | 0.073s | 0.269s | 0.141s | 0.206s |

How many primitives each view has (exact against polygonal):

- **P04 top:** 106 primitives (76 visible arcs, 4 segments, 26 hidden) against 3021 segments.
- **P04 iso:** 768 against 6914.
- **P07 front:** 92 against 565.

The exact views keep every round hole as one arc. The polygonal ones break each into tens of segments, and they are slower here too, since the meshing dominates.

## Everything else

- **All 25 made rows,** four default views each (front, top, right, iso), exact: 4.33s. The slowest part was P07 at 0.67s for its four views.
- **Hole annotations** (`hole_sites` and `view_annotations` for three views): 0.33s for P04 (69 holes, 5 pitch circles), 0.11s for P02 and 0.01s for P07. P04's time goes to the through-hole length rays (`hole_checks.Rays`).
- **Budget:** both fit the spec §15 budget of under 0.5s per drawing.

## Findings

- **The kill can't interrupt a running view.** OpenCascade's HLR holds the GIL for the whole of `Hide()`: a Python ticker thread ran once in 1.9s on a 625-hole plate. HLR also has no user break in OCCT 8.0.1. A fork with the kernel loaded is unsafe, as `aicad.supervise` documents. A wall-time switch would also make a drawing's bytes depend on the machine. So `project_views` draws a shape with polygonal HLR, labelled `(approximate: polygonal HLR)`, when it has over `HEAVY` = 600 faces, decided before any view runs. On this box an iso view of a plate of 400 through holes (406 faces) took 1.8s, of 900 (906 faces) 8.8s and of 2025 (2031 faces) 43s, about the square of the faces, so 600 is about where a view reaches the 5s kill. It is four times the router's heaviest part (156 faces). A runaway view is still bounded by the command's own time limit. (Fix batch, 2026-10-25: it was "keep the first view over 5s, switch the later ones".)
- **OCCT-070:** a silhouette that lies on a cylinder's seam comes out in `VCompound` as a sharp edge, not in `OutLineVCompound`. It is harmless, because ISO 128 draws silhouettes and visible edges alike.
- **Edge-on circles become B-splines.** A circle seen edge on comes out of HLR as a B-spline along a line. `project` turns a polyline whose points are collinear into one segment, and a hidden one on a visible line is then dropped as coincident.
- **The polygonal path meshes a copy of the shape.** That way it never changes the triangulation the renderer reads.
