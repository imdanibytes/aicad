# Performance review (2026-10-08)

Where aicad spends its time, and what to change. Measured on `7a9851c` (after the `shapes_of` commits) on the
author's laptop, with the new developer timing (`aicad.timing`, below), cProfile, and micro-benchmarks. Nothing
here changes behaviour; each finding is a suggestion with its evidence, risk and expected gain.

## How it was measured

- **Instrumentation** (`src/aicad/timing.py`): `AICAD_TIMING=1 aicad build ...` prints, at exit, per span the calls,
  total, self time and longest call; `AICAD_TIMING=<path>` appends the same as a JSON line (how the CLI worker's
  table is read). Spans: `build.load/record/evaluate/lint/checks/follows/tree/guides/to_dict`, `feature.<Type>`,
  `feature.Cut(assembly)`, `feature.bookkeeping`, `cache.key/load/store`, `guard.sound/within`, `lint.<code>`,
  `check.<Declaration>`, `check.distance/divide-faces/inside`, `render.*`, `export.*`, `action.<name>`. Off, a span
  is one flag test.
- **Corpus**: `aicad build`, `render` (3 views) and `export --format stl`, one process each, sequentially, on the 37
  projects under `examples/`, `src/aicad/skills/*/example`, `docs/superpowers/practice/{m2,m2d/round-3,bed,
  g1-probe-after,m6a-probe-after}`. Builds were cold (fresh disk cache), render and export warm (every key hit).
- **Four read-only reviews** (lint/measure, evaluate/ops/tags, core/cache/project, render/export/transport), each
  confirming suspicions with micro-benchmarks.

## Done on this branch

Each fix below was checked against `HEAD` (`7a9851c`) on the 33 project builds of the corpus: every check result
(status, message, measured value, location), every diagnostic (code, message, location) and every geometry
fingerprint (`kernel.fingerprint`) is identical; labelled renders are byte-identical PNGs with identical legends;
STL and 3MF exports are byte-identical.

| Finding | Change | Measured |
|---|---|---|
| P1 | verdict cache (`aicad.verdicts`, `BuildCache.verdict_key`): a build whose every node is keyed stores its lint diagnostics and check results as JSON under the root key with the whole profile, the versions and `debug`; a diagnostic's flags are stored as the indices of the scoped allows that covered them | 41 part files built twice with one cache: identical replies, second builds 30.7s → 2.0s; warm CLI gearbox render 7.8s → 1.4s |
| P2 | `cache._package_sources` skips `__pycache__` and every dot path (`.aicad/`, `.DS_Store`) | a skill example's build no longer changes every key |
| P3, P8 | `measure`: one `_Unit` per placed body per `run_checks` (`_UNITS`); a unit's classifiers loaded once, points moved back instead of solids moved (`_Unit.holds`) | gearbox divide-faces 13 → 5 |
| P4 | `lint.overhangs`: a surface of extrusion swept along the print direction is skipped (`_along`) | overhangs over 7 projects 2.76s → 0.20s, same 137 findings |
| P5 | `render`: legend text measured from cached advances and pair kernings (`_Widths`) | labelled render: G1 gearbox 25.4s → 0.74s, knob 3.8s → 0.39s |
| P6 | `ops.cut` and a single-tool `fuse` share their intersection with the guard's material boolean (`_intersected`, `_require_sound(pave=)`) | gearbox ring cut −1.5s |
| P7 | `lint.thin_walls` loads one classifier | 12.3s → 1.5s on a 12×12 pocket grid (reviewer's benchmark) |
| P9 | `TagTable` lookups through a lazy (feature, role, key) index | ring `advance` 133ms → ~1ms |
| P10 | `client._read_lines` reads through a 64KB buffer | a 1MB reply 563ms → 25ms |
| P14 | `no_interference`: no boolean for pairs whose loose boxes are apart; no `_closest` for a pair whose boxes are no nearer than the best gap | slat bed 5.3s → 4.5s |
| P15 (part) | `export` and `query` import the renderer (numpy, Pillow) only to draw or to write 3MF; STL counts triangles with `NbTriangles()` | warm knob STL export 1.53s → 1.25s (CLI) |
| P17 | `cache.key_material` scans each module's sources once per build (`_sources`) | slat bed keys 0.9s → 0.03s a build |
| P18 (part) | `_first_keyword` compiles only the keywords whose words occur in the prose, cached | cold hints pass 118ms → 67ms |
| P13 | `_Unit.distance`: when the near faces are farther than `_NEAR`, the near-face filter is widened exactly (box distance at most the distance found, a lower bound) instead of falling back to the whole solids; the whole solids are measured only when a widened pass holds over half of either side's pieces | a planet 3mm off a ring 2.1s → 0.09s, 8mm 3.9s → 0.09s; shaft vs ring unchanged (0.41s) |
| P12 | `measure`: two prisms on the checking part's z axis whose heights overlap are measured across their axis, from the divided end pieces' top edges (each edge's box is local), in one plane; they overlap only if one point per boundary loop, halfway up the shared heights, lies inside the other; any other pair, motion or height keeps the face path | examples/gearbox `check.RigidSweep` 2.16s → 0.17s, `check.PartDistance` 1.26s → 0.90s, `check.distance` 2.57s → 0.18s; G1 probe 2.27s → 0.18s, 1.27s → 0.89s, 3.85s → 1.36s |

Corpus, 33 cold builds in one process: 57.2s → 44.5s; examples/gearbox 17.2s → 12.4s, G1 probe 19.4s → 14.5s.

Round 2 (P12, P13), measured against the round-1 head (`2115f8c`) with `aicad build --timeout 0`, one process each:
examples/gearbox 8.7s → 6.3s, G1 probe 10.0s → 7.5s (the checks span 3.5s → 1.1s and 4.8s → 2.3s; evaluate is
unchanged at 4.0s, `guard.sound` at 2.65s). The 41 part files of `tools/compare_builds.py` built in 29.7s → 24.8s in
one process. With `--ignore-location` all 41 are identical (`41 part files, 0 differ`). Without it only the two
gearbox builds differ, in the closest points the rigid sweep and `PartDistance` report: a gear's pair is now read
halfway up the gears, and where equally distant pairs tie (the G1 probe's three planets) the reported pair may be
another equally close one. Verdicts and measured values are unchanged. The full suite passes (8315 passed, 2 skipped).

P11: rejected. The glued defect boolean (`SetGlue(BOPAlgo_GlueShift)`, 3.6s → 0.61s on the ring) was built behind an
audit (`AICAD_GUARD_AUDIT`, every defect read glued and unglued) and its 4535 readings all agreed. An adversarial probe then injected defects whose faces cross the tool's faces: glue reads 0 for 436 of
1354 of them (seed 20261008), a cut that did nothing among them, so a missed defect would pass the guard. Glue is valid only
where shapes meet by coincidence, and the audited builds never had a crossing. The glued path was reverted (`4a96e9c`);
OCCT-041 records the behaviour, a test pins it, and `tools/probe_guard_glue.py` reproduces it. The guard stays
unglued, and so keeps its 2.6s on the gearbox.

Still open: P15's scene cache, P19 and the rest of tier 3. P11 is closed (rejected, above); P12 and P13 are done.
P16 is dropped by decision: a persistent CLI worker is not wanted. Its bytecode note was an artifact of the agent
shell (`PYTHONDONTWRITEBYTECODE` is set by the agent harness, not by the user's environment), not a finding.

P1 notes: a diagnostic's `flags` (what `allow(code, on=x)` matches) hold recorded ports and tags compared by
identity, so they are not stored; which scoped allows (`_build._scoped_allows`, in tree order) covered them is,
and that is fixed for one key. A value with no exact JSON form (a user `check()`'s `measured` that is not plain
data, a `Quantity` or a `Bound`) leaves that build's verdicts unstored, computed as before. Like the body cache,
it assumes a part's `checks()` is deterministic given what its key holds. Project files a check (or card rule)
reads with `read_project_file` (a `build()` inside one included) are read after the keys are made, so the entry lists
each path as read (links followed again on load) with its sha256 and is a miss once one reads differently (verdict format 2, from the branch review); the key also holds the package's location.

## The picture

| | wall | of which |
|---|---|---|
| Any CLI command, trivial part | ~1.2s | ~0.8–1.0s Python + OCP import in the worker; ~0.1s skills/guides/hints |
| `examples/gearbox` build | 18.6s | evaluate 7.7 (guard.sound **5.3**, the ring's cut 1.4), checks 7.8 (check.distance **4.1**, divide-faces **3.0**, inside 0.55), lint 1.9 (overhang **1.3**, port 0.46) |
| `g1-probe-after` build | 21.4s | evaluate 8.1, checks 10.5, lint 2.0 |
| `slat_bed-2` build | 6.5s | evaluate 4.1, checks 2.1 (173 NoInterference), cache.key **0.9**; STL export mesh 2.7 |
| gearbox `render` / `export`, every key a hit | ~11s | lint 1.9 + checks 7.7–9.9 re-run; the render itself 0.55s |

Corpus self time, 40 cold builds: check.distance 21%, guard.sound 16%, check.divide-faces 10%, the booleans
themselves (feature.Extrude self) 10%, build.guides 6%, assembly Cut 5%, overhang lint 5%, cache.key 5%, port lint 4%.

## Findings, ranked

Impact is what it saves where measured; risk is the chance of changing a result. IDs are for reference only.

### Tier 1: large, exact or low risk

**P1. Lint and checks re-run on every cache hit, and before every render, export, measure, query and inspect.**
`_build.py` `_build`; `worker.py` `build_then_act`. `BuildCache` keeps local bodies only, so a gearbox render with
every key hitting still spends ~10s in lint and checks before a 0.55s render (measured: warm build 10.2s against
18.5s cold).
*Fix:* a verdict entry in the cache keyed on the root key, the full canonical profile (the lints read fields the
part keys leave out: `min_wall`, `max_overhang`, ...), `_versions()` and the cut keys; store the diagnostics (before
`_apply_allows`) and check results as JSON; skip it when any part is uncacheable. Separately or instead, let the
geometry actions (render, export, query) build without lint/checks, as the reply's text already comes from the build.
*Impact:* high: an unchanged rebuild or follow-up action ~10s → <1s on the gearbox (CLI disk cache and MCP worker).
*Risk:* medium: the key must cover everything a lint or check reads.

**P2. The package digest hashes cache entries inside the package, so building a skill example invalidates every
project's cache.** `cache.py:126` `_package_sources` rglobs every file but `__pycache__`, including
`skills/*/example/.aicad/cache/*.aicb` (128 files, 4.1MB in this worktree) and `.DS_Store`. A build of a skill
example writes entries, `aicad_source` changes, and every key everywhere misses next process (the skill example
itself re-misses forever). *Fix:* skip path parts starting with `.`, or digest only source/data suffixes (`.py`,
`.toml`, `.md`, `.json`, `.csv`). *Impact:* high for the disk cache's hit rate; ~10ms a process. *Risk:* low.

**P3. A check's `_Unit` (with its `_divided` face split) is rebuilt for every check.** `measure.py` `_unit`: the
`units` dict is local to each check, so `meshes(sun, planets)`, `meshes(planets, ring)` and the sweep rebuild the same
placed units: 13 `ShapeUpgrade_ShapeDivideArea` runs for 5 distinct parts on the gearbox (measured: ring 0.56s,
planet 0.17s each). *Fix:* one unit cache per `run_checks` (passed down, or on the `Built`); pattern instances with
one local body could share the divided shape and move it. *Impact:* ~1.9s of 3.0s on the gearbox and the G1 probe.
*Risk:* none if the cache lives no longer than the evaluated tree (`_child` makes throwaway Builts for `owner`).

**P4. The overhang lint samples faces that cannot face down.** `lint.py` `overhangs` (~699) sends every
non-analytic face to `_sampled`: a gear flank is a `SurfaceOfExtrusion` along the print direction, its normal ⟂ d
everywhere, yet it gets a 17×17 grid and a pattern-search climb that halves to 1e-12 (~22k evaluations a planet).
*Fix:* skip an extrusion whose direction is ±d (exact: down ≡ 0); optionally treat a general extrusion as 1-D in u,
like `_turning`. Then (lower value) inline `_dot`'s 3-term arithmetic (443k `sum(genexpr)` calls) and stop the
climb/bisection at ~1e-9 instead of 1e-12. *Impact:* ~1.2s of 1.3s on the gearbox (0.205s → 0.015s a planet, same
result); scales with tooth count. *Risk:* none for the early-out; the tolerance change needs the boundary tests.

**P5. Labelled renders measure legend text one character at a time.** `render.py:853` `_wrap` calls
`draw.textlength(line + ch)` per character (quadratic), `_draw_legend` wraps all 897 legend lines although ~36 rows
fit, and `_legend_width` measures every label twice. Measured: `render(labels=True)` on the G1 gearbox 29.6s
(render.draw 28.6s, 60k `getlength` calls) against 0.28s without labels. *Fix:* per-font cached character advances
(the bundled font's layout is additive: measured equal to `getlength`), wrap by cumulative sums; stop wrapping
once the rows that fit are filled (count the rest cheaply). *Impact:* ~29s → <0.3s for `--labels`. *Risk:* low.

**P6. The boolean guard recomputes the boolean it guards.** `ops.py:293` `_require_sound` runs two more full
booleans after each guarded cut or fuse: the material one (`Common(B, T)` after `Cut(B, T)`; `Cut(T, B)` after a
fuse) redoes the intersection the operation just did. Two exact ways out, both measured:
- share one `BOPAlgo_PaveFiller` between the operation and the material boolean (ring cut: 3.10s → 1.50s for the two,
  volumes bit-identical; fuse likewise); this keeps the precision argument above `_require_sound` intact;
- or skip the material boolean when the defect is ≤ the noise and `vol(B) − vol(A)` exceeds the effect noise by more
  than its own integration error `GUARD_EPS·(vol(B)+vol(A))`: conclusive on 43 of 43 guarded booleans across the
  gearbox, knob, enclosure, G1 probe and slat bed (estimate within 7e-6 of the boolean); costs two volume
  integrations (one of them the previous step's result).

Related, same function: `_note_tool`, `_require_sound` and `_require_each_effect` each integrate the same tool's
guard volume (134ms each on the ring tool), and `fuse`'s fallback re-runs the whole guard for the same before and
tool. The assembly `Cut` (`ops.py` `_cut`) re-implements the guard by hand and repeats the single tool's `Common`.
*Impact:* ~1.2–1.5s on the gearbox and G1 probe; less on small parts. *Risk:* low (PaveFiller with the API's
default options).

**P7. `min_wall()` builds a solid classifier per candidate pair.** `lint.py:294` `thin_walls`, called by the check
with `limit=inf`: on a 100×100 plate with a 12×12 pocket grid, 12.3s (2,307 classifier builds) against 1.53s with
one classifier loaded once and `Perform` per pair (same 1,299 walls). The check only needs the minimum: sort the
candidates by thickness and classify in order until the first accepted one. *Impact:* 12s → ~0s on pocket grids,
bins, vents. *Risk:* none for the classifier; keep the tie-break for the early exit.

**P8. `_inside` builds a classifier per point × solid.** `measure.py:735`: 37× slower than a cached
`BRepClass3d_SolidClassifier` + `Perform` (ring: 10.1ms vs 0.27ms a point); 0.55s on the gearbox. *Fix:* one
classifier per unmoved solid in `_Unit`, test `p.Transformed(trsf⁻¹)`; a box-containment pre-check rules out most
pairs. *Impact:* ~0.5s gearbox. *Risk:* none.

**P9. Tag tables are scanned linearly for every lookup; `advance` is O(tags × faces).** `refs/tags.py:242`
`TagTable.advance` counts every tag in both tables by a full scan (`faces_with` → `_carries` → `matches`): 311 tags
× 311 faces on the ring cut is 193k `_carries` calls, 133ms, 99% of `propagate`. `faces_with`, `count`,
`is_known` and `faceset.resolve` (twice per resolve) scan likewise, and callers multiply it (`_flat_frame` 4–5 scans
per placement, `drop_tilted_frames` one per framed tag after every feature). *Fix:* index faces by
(feature, role) → key → faces (a match always needs feature and role equal), built lazily
(`cached_property` on the frozen table, positions kept for order); `drop_tilted_frames` returns at once when no face
carries a draft tag. Prototype: 133ms → 1.0ms, tables equal. Cache `Tag.__hash__` and `_is_query` in
`__post_init__` (193k hashes per ring `advance`). *Impact:* ~0.5s gearbox, growing with every op. *Risk:* none
if `_carries` stays the final filter.

**P10. The worker client reads replies a byte per syscall.** `client.py:150` `bufsize=0` makes `proc.stdout` a raw
`FileIO`, so `readline` is `read(1)` per byte: 525ms for a 1MB line against 29ms buffered. A gearbox render reply
(~150KB: result JSON and base64 PNGs) pays ~70–90ms. *Fix:* buffered reads (`io.BufferedReader(proc.stdout)` in
`_read_lines`, or `bufsize=-1` with the existing explicit flush). *Impact:* every MCP reply. *Risk:* low.

### Tier 2: large, needs a careful guard or a decision

**P11. The defect boolean is the costliest call in a build.** `Common(after, tool)` on the ring: 3.6s; with
`SetGlue(BOPAlgo_GlueShift)` 0.61s, `SetRunParallel` 1.21s, both 0.23s, injected defects (an island, a membrane)
still measured exactly. Glue is documented valid only when the shapes meet by coincidence, which is the sound case;
a missed defect is the failure mode. *Do:* only with `test_boolean_guards.py` and the ops fuzz passing, and an
OCCT-issues entry. Parallel changes nothing but loads every core (this laptop overheats). *Impact:* 2.4–3.4s on
the ring.

**P12. The rigid sweep's distance (4.1s gearbox, 21% of corpus self time).** `measure.py` `_Unit.distance` →
`_solutions`: ~0.12s per step on planet vs ring even with the near-face filter. Both units are z-prisms over one z
range and the motions are planar, so the distance between the near faces' top edges is the same (measured to
2e-8) at 0.0072s (17×). *Fix:* that reduction behind an exact guard (every face planar ⟂ e or an extrusion/cylinder
∥ e, extents along e overlapping, motion planar about e), else today's path. *Impact:* ~3.5s gearbox.
*Risk:* medium: the guard must be exact.

**P13. `_Unit.distance` falls back to whole solids.** When the near-face distance exceeds `_NEAR`
(`measure.py:685`), it measures the whole undivided shapes: 2.55s against 0.12s. *Fix:* re-filter the divided faces
by box distance ≤ the distance found (a lower bound) and measure those. *Impact:* any pair more than 1mm apart.
*Risk:* low (still exact).

**P14. `no_interference` and `fits` measure what boxes already answer.** `measure.py:493`: the `Common` runs for
disjoint boxes, and `_closest` on whole shapes for every clean pair, only to place the pass's location (slat bed:
173 checks, 0.85s booleans + 1.2s distance); `_clearance` (`fits`) runs one extrema per face of `inside`
unpruned. *Fix:* `Bnd_Box.IsOut` → overlap 0; prune `_closest` by box lower bound against the best so far; reuse
the P3 units. *Risk:* low (ties).
Done (above): the one verdict it changes is an error case: a disjoint pair whose overlap boolean failed ("did not
finish") now passes, its boxes proving there is no overlap.

**P15. Every render re-meshes the build; export imports the renderer.** `render.py` `_scene`: copy, mesh,
triangles and edges are 0.39s of a 0.66s gearbox render and are redone for every render or `query --render` of the
same cached build in the MCP worker. *Fix:* cache the scene's geometry per `Built` and (deflection, section), and
recolour per call. And `kernel.export` imports `kernel.render` for `_bodies`/`_triangles`, which pulls numpy and PIL
(~0.23s) into every CLI export: move those two to a small mesh module. *Risk:* memory per cached build.

**P16. CLI start-up is most of a small command.** Every command spawns a worker that imports the kernel
(~0.8–1.0s, OCP ~0.5s). A persistent per-project worker (the MCP path already has one) would amortise imports and
keep the in-memory cache and P15's scenes. *Risk:* high (lifecycle, timeouts, crash isolation); worth a design.
Separately: agent shells here run with `PYTHONDONTWRITEBYTECODE=1`, so worktrees compile everything each process
(~0.25s a process): `uv sync --compile-bytecode`, or `PYTHONPYCACHEPREFIX` for the worker.

### Tier 3: medium and small

| ID | Where | What | Fix | Impact |
|---|---|---|---|---|
| P17 | `cache.py` `key_material` → `_Scan.sources` | each part's key re-reads, hashes and AST-parses its module and imports (gearbox: 57 of 63ms; slat bed `cache.key` 0.9s); kit modules under the package are scanned though `aicad_source` covers them | memo per build (`memo[("sources", root, file)]`); skip files under `_PACKAGE` | 50ms–0.9s a build |
| P18 | `_build._guided` hints, `_dirs.entry_point_dirs` | `build.guides` 80–100ms per CLI build: `entry_points()` scanned twice, `_first_keyword` compiles 248 patterns and runs 2.7k searches, the same files tokenized/AST-parsed 2–3× | one source memo per build; one combined `lru_cache`d regex per keyword tuple; one `entry_points()` | ~50–80ms a build |
| P19 | `ops._guard_volume` | always integrates at `GUARD_EPS=1e-7`; on analytic shapes the default is already exact (25-hole plate: 21.7ms vs 1.2ms, same value) | `is_analytic(shape)` → default accuracy | ~20ms a reading, 3–4 per guarded boolean |
| P20 | `export._stl` | extracts every triangle to count them (0.11s vs 0.0025s with `NbTriangles()`) | count with `NbTriangles()` | 20% of an STL export |
| P21 | `export._same_body` (`--each`) | with no cache keys (loose files, scripts) a volume pair plus a `Common` per instance, the first's props recomputed each time: 1.83s a planet, 2.7s of 3.5s | first instance's props once; reject by centroid, inertia, topology counts first | loose-file exports |
| P22 | `export._3mf` | per-coordinate `_number` formatting and dict dedupe in Python (0.21s self of 0.71s) | numpy dedupe of exact triples, format only unique vertices; keep the 6-decimal merge, byte-identical | 3MF exports |
| P23 | `render._nearest_faces` (`highlight="diagnostics"`) | an extrema per (point, face), `faces_of` per point: 56ms a point | per-face boxes once, exact distance only where the box bound can win | per located diagnostic |
| P24 | `core/sketch_path.py` | `_check_simple` all n² segment pairs (ring: 46,665 pairs, 318 overlap); `_used_keys` rebuilt per segment; `_meet_any` rebuilds a spline's pieces in its inner loop; pattern instances re-record the same gear sketch | sort-and-sweep boxes; carry the key map; pieces once per check; memoize the kit's sketches by params | ~30–50ms a gearbox record; quadratic in teeth |
| P25 | `lint._port_lints`, `_obstructed`, `_under_mates` | intersectors and classifiers re-loaded per region and port; 625 rays per mate leaf even outside its projected box | per-lint-run cache by body; skip cells outside the box | 0.46–0.6s on gearbox, enclosure-1 |
| P26 | `lint._facing_load`, `_bearing_area` | `_loaded_faces(built)` per payload port (O(P²)); leaf boxes per face | once per lint run | slat bed 0.43s |
| P27 | `hole_checks.Rays` | classifier per ray start; intersector and `hole_axes` per `HoleCheck` | one `Rays` per local body | small today |
| P28 | `holes._through_length` | one `Common(body, probe)` per through spec hole | one boolean over a compound of non-overlapping probes | N-hole patterns |
| P29 | `measure._max_overhang`, `measure_expr` | `max_overhang()` re-runs the analysis the lint did; `bare()` integrates the same face 6×, the volume twice | share per shape; memoise per `measure()` | CLI measure |
| P30 | small | `core.units._number` uses the `numbers.Real` ABC (288 of 595ns per multiply); `replies.legend_text` list membership (quadratic); `query._by_path` O(F×W) `IsSame`; per-view normals and a 9-copy `_neighbour_max`; PNGs base64-encoded then decoded in-process, compare re-reads its own PNGs; `compound` unions tables in a loop (O(N²)); `_overlapping_groups` all box pairs; `sweeps._cycle` O(E²) `IsSame`; `fingerprint` integrates each face twice | fast paths, sets, maps | small each |

### Duplication worth folding (enables the fixes above landing once)

- **Point-in-solid: five implementations**, three uncached: `lint._Classifier` (cached), inline in `thin_walls`,
  `measure._inside`, `hole_checks.Rays.inside`, `cards.py`'s own cache. One `faces.SolidClassifier` fixes P7, P8, P27.
- **Bounding boxes: five helpers** of differing tightness: `ops._box`, `explain.bounds` (= `_box(optimal=True)`),
  `boolean._bounds` (same, as lists), `faces.bounds` (triangulation by default), `faces.extent_along`; plus
  `lint._tight_bounds`.
- **Tree walkers: about a dozen**: `_walk` in lint, measure and fingerprint; `_record_tree`, `_recorded_parts`,
  `_followed`, `_walk_deprecations`, `_allowing` (`_build`), `check_parts`, `_param_paths`, `graph_paths.walk`, and
  four over the tree JSON (`_tree_nodes`, `_source_files.walk`, `guides._parts`, `skills._nodes`); `_followed` and
  `_walk_deprecations` copy `tree.part_state`'s recorded-else-partial rule. `find_root` and `find_profile` walk up
  alike and both run per build.
- **Kernel**: `holes.spec_holes` repeats the tail of `ops.holes`; `_PIECE_ROLES` is in both `ops` and `faceset`,
  `ops._pieces` duplicates `faceset._divided_by`; `ops._one_surface` overlaps `faceops._one_plane`; `_compound` in
  measure and measure_expr; `_dot`/`_unit` in eight modules; the assembly `_cut` duplicates `_require_sound`.
- `project._protected()` recomputes `sysconfig`/`site` paths per call, beside `_build._library_roots` (cached).

## Suggested order

1. P2 (a cache-busting bug, one line), then P3, P4, P7, P8: small, exact, ~3.6s off the gearbox and a 12s worst case
   gone.
2. P1: the largest single win for agent loops (every render/export/measure after a build).
3. P6 (shared PaveFiller) and P9 (tag index): ~2s more off the gearbox, and op costs that grow with model size.
4. P5 and P10: user-visible latency in `--labels` renders and every MCP reply.
5. P12 and P11 behind their guards, with the fuzz suite and OCCT-issues entries: the remaining ~6s of the gearbox.

Estimated: the gearbox build 18.6s → ~13s after step 1 and 3, ~7s with step 5; a follow-up render or export of an
unchanged build ~11s → ~1s with P1.
