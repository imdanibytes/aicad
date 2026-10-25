# M6c: Scale

**Status:** approved by Daniel 2026-10-24 ("two parallel threads": M6c beside the drawings track, M9a–M9c). Thread: "Scale assemblies for M6c". OCCT IDs 080–089 reserved (the drawings thread holds 070–079).

## Why

The roadmap's M6c makes a machine-sized assembly cheap to build, read and export: instancing, culling, tree paging, a structured STEP, cache garbage collection and budgets that fail a regression. F1 already shipped the structured STEP (`kernel/xcaf.py`: a product per part definition, an instance per placement, named by BOM id), so what is left is scale.

A probe on the cloud box (4 CPUs) with a 257-part machine (12 classes, 252 pattern instances, 4 interference checks) measured where a large tree hurts today:

| what | today | why |
|---|---|---|
| cold build | 6.1s | fine: a part pattern builds its body once and places it by `TopLoc_Location` (shared `TShape`) |
| warm build after a one-leaf edit (the cover) | 5.9s | every check of the root re-measures (3.3s): the check cache keys a check on its checking part's whole subtree |
| `aicad inspect` (root) | 1,302 lines, 103 KB (about 30,000 tokens) | a block per instance, every feature of every instance |
| `aicad build`'s part tree | 257 lines | a line per instance |
| a lint on a patterned part | 16 identical `cnc-stock` lines for 16 brackets | a diagnostic per instance |
| a failing `no_interference` of two 40-part patterns | one 10 KB message | every overlapping pair spelled out |
| `render` (3 views) | 2.4s, 1,512 face meshes | each instance is copied and meshed again |
| `export --format step` | 8.0s, 4.2 MB | flat: each instance's solid copied and written whole |
| fab pack's assembly STEP | 0.8 MB | already instanced (F1) |
| `.aicad/cache` | grows without bound | nothing ever deletes an entry |
| budgets | none | no test fails when a build gets slower |

So the build itself instances well; the replies, the render, the plain STEP, the warm edit and the cache do not.

## Principles

1. **Small models read as before.** Paging and collapsing switch on only when a tree would not fit the budget, so every small model's `build` and `inspect` text stays byte-identical, and so do their tests.
2. **Every node stays reachable.** A collapsed or cut-off tree names how to reach what it hides: `inspect PATH`, `--depth`, `--kinds`.
3. **Instancing never changes a picture or a file's geometry.** A render made with shared meshes is byte-identical to one made per instance; an instanced STEP reads back to the same solids at the same places.
4. **A cache never decides a result.** GC deletes only entries; a deleted entry is a miss. A narrower check key holds everything the check reads, or the check keeps the wide key.
5. **The BOM's public API does not change** (`fab/bom.py`, `kernel/fab_bom.py`): the drawings thread reads part identity through it.

## 1. The fixture: `examples/machine_scale`

A desktop gantry frame, modelled as aicad users model: 300 leaf parts of 12 part classes, 250 of them pattern instances (`.at_each`, `grid`, patterns of sub-assemblies), the rest placed singly; a few sub-assembly classes (a carriage of a block and its screws, patterned). It has interference checks across patterns (a pattern against itself and against another, six in all), holes, fasteners and one `buy` declaration, so the fab pack runs on it, its bought rows too. It has no `fits` check (the final review's reading of this section): `fits(x, inside)` asks for `x` inside `inside`'s box, and the fixture's fasteners stand at schematic places, none inside the part it would fit in, so a `fits` would need new geometry; §5's narrowed `fits` key is tested on small models instead. It is an example, not a test helper: the budgets, the after-probe and users all run it the same way. Its docstring records its counts, and a test asserts them (12 part classes, 300 leaves, 250 pattern instances).

## 2. Tree paging

**The rule.** A reply's tree has a byte budget, `TREE_BUDGET` = 9,000 bytes (about 3,000 tokens: aicad text runs about 3 to 4 bytes a token, so 3 is the conservative figure; no tokenizer is a dependency). The tree is laid out in up to three passes, and the first that fits is printed:

1. **Full**, as today.
2. **Patterns collapsed:** a part pattern whose instances differ only in placement prints once, as its prototype with a range: `part machine_scale.screws[0-119] (Screw x120)  instances of machine_scale.screws, at_each`, its features and children once, under the range. An instance that differs (a Cut changed it, its own children differ) prints on its own.
3. **Depth-limited:** the deepest depth that fits, each cut-off node ending `(+N parts below: inspect <path>)`.

When pass 2 or 3 was used, the reply's last line says so, with the calls that page: `tree: 300 parts, patterns collapsed, depth 2 of 4 (9 KB budget): inspect PATH, --depth N, --kinds part,feature,port`.

**`inspect`** gains `depth=` (the levels of parts below the path, `0` the node alone) and `kinds=` (any of `part`, `feature`, `port`, `param`: what each node lists; default all). An explicit `depth` or `kinds` is obeyed, with patterns still collapsed when over budget. The JSON (`--json`, the MCP structured reply) is never cut: it is for programs; it gains `"collapsed"` for a pattern range and `"below"` counts.

**`build`'s short tree** follows the same rule with the same budget.

**Diagnostics and failures across a pattern.** Diagnostics that differ only by a pattern index (the same code, source line and message once the index is taken out) print once, with the range: `machine_scale.brackets[0-15]  info  cnc-stock  (16 alike)  machine_scale.brackets[i]: 40 x 40 x 40mm, ...`. A check over patterns that fails on many pairs names the first three pairs in full and then counts the rest, grouped when they are alike: `... and 37 more pairs alike (base_screws[i] and base_washers[i], 56.478mm³ each; 2259.12mm³ in all)`. The JSON keeps every diagnostic and every pair.

**Counts.** `inspect` of an assembly gains one summary line: `parts 300 (12 classes, 250 in patterns)  features 41  ports 12`. A paged tree (`build`'s and `inspect`'s, a pass past the first) also counts each class's leaf parts on the line before its trailer, most first, cut at 600 bytes with `+N more`: `classes: CapScrew x152, Washer x40, Spacer x32, ...`; the JSON's node gains `"classes"` (`{class: count}`, uncut).

## 3. Instanced render meshes

`render`'s scene meshes each distinct local body once and draws every instance by transforming the mesh's vertices and edge segments with the instance's placement (`numpy` matmul). Distinct means the same `TShape` and the same face highlight and label state; a section cut, a print pose and any per-instance highlight fall back to a mesh per instance, as now. The triangulation is made with the deflection the instance would have had (the deflection depends on the body's size, the same for every instance). A test renders the fixture and a few examples both ways and asserts byte-identical PNGs.

This is also the cost X1's pose-cost note named for pose animation (`/mnt/project-files/explode/pose-cost.md`: meshes made once and moved).

## 4. An instanced plain STEP

`aicad export --format step` of an assembly writes the XCAF assembly structure F1 built (`kernel.xcaf.write_xcaf`), its part products named by class and path (`Screw machine_scale.screws[0]`), not by BOM id (the fab pack keeps its BOM names, unchanged). A part (no children) is written flat, as today, byte for byte. The file is deterministic (F1's canon: the fixed time stamp, NAUO renumbering, the canonical colour tail).

**Shared sub-assemblies.** Alike sub-assemblies share one product, referenced by a NAUO per instance: alike means the same class and the same components in the same order, each with the same name relative to its assembly, the same product (so congruent bodies by `export._same_body`, or the same shared sub-assembly) and the same relative location (within 1e-7mm, `xcaf.SHARE_TOLERANCE`). A carriage with a cut instance inside it, or with a component moved, is its own product. The fixture's eight carriages are one `Carriage machine_scale.carriages[0]` product: 14 products (12 part classes, the root, one carriage), 273 NAUOs for 300 part instances, 413 KB (438 KB with a product per carriage). The fab pack's STEP (BOM names) is unchanged, a product per sub-assembly as F1 wrote it.

**Instance names under a shared sub-assembly.** The root's components are named by their full paths, as before. A sub-assembly product's components are named relative to it: `.block`, `.screws[2]`, and its own body (a part with children) `(own body)`. Both readers name an instance by joining (`fab.step_count.joined`): a relative name is appended to its parent instance's full name (`machine_scale.carriages[3]` and `.screws[2]` give `machine_scale.carriages[3].screws[2]`; `(own body)` gives `rack.hs[1] (own body)`); any other name stands as written. So `read_back` reports every leaf, those under a shared product too, by its path in the build, at its world placement (the locations composed down the tree); the pure-Python counter expands each assembly product once per placement and reports the same `part_instances`, in the same depth-first file order. Its `instances` stay the NAUOs as written.

**Read back by two readers:** OCCT's `STEPCAFControl_Reader` (as F1's test does), and a small pure-Python entity count (`PRODUCT`, `NEXT_ASSEMBLY_USAGE_OCCURRENCE`, `MANIFOLD_SOLID_BREP`), independent of OCCT. FreeCAD opening it (products and instances counted by `FreeCADCmd`) runs on theaiserver if FreeCAD is there, as part of the after-probe; it is reported, not a suite test.

**Size:** the fixture's STEP is at most 1.3× the sum of one STEP per part class.

**Byte-stability spike** (the roadmap's risk): the fixture's STEP is written twice in one process and in two processes and compared byte for byte. If it cannot be made byte-stable, the kill criterion is a parsed fingerprint (sorted products, instance paths and rounded placements) and the test compares that.

## 5. Narrower check keys

A check whose reads are exactly its operands is keyed on the operands' subtrees instead of its checking part's whole subtree: `no_interference(a, b)`, `fits(x, inside)`, `gap(a, b)`, `min_wall`, `max_overhang`, `mass(x)`. Each operand's subtree digest is the one `_Identities.subtree` already makes, with its world placement, so moving an operand re-measures the check. Its siblings (`no_interference`'s `threads_mate`s) stay in the key. Every other check keeps the wide key.

A test edits one leaf of the fixture and asserts which checks replay, and a fuzz test edits random leaves and asserts that a narrowed key's replayed result equals a fresh measurement.

## 6. Bounding-volume culling

`no_interference` of two patterns, or of a pattern with itself, already rejects pairs by their boxes before measuring a distance (184 distances measured for 14,340 pairs on the probe), but the box test is a Python double loop. It becomes a sort-and-sweep over x with numpy box arrays, so pairs cost `O(n log n + k)`. The result is the same set of pairs, in the same order (a test). The render's view fitting and the fab pack's overlap report use the same helper.

## 7. Batching patterns on derived faces (the M2a carry-over)

An add or cut pattern on a derived face (a face with no nominal frame, anchored at its centroid frame) is applied one instance at a time, because each instance's frame was read again after the instances before it changed the face: a 10 × 10 grid took about 15s. Every instance now uses the face's frame as it was before the feature, read once, so the whole pattern is batched in one boolean. This changes where instances 1.. land on a derived face (they no longer drift with the centroid of a face their own earlier instances cut), which is what a pattern means; any example or test that relied on the drift is fixed, and the change is listed in the Outcome. A 10 × 10 grid on a derived face builds in under 2s (a test with a time bound).

## 8. Cache garbage collection

`BuildCache`'s disk store gets a size cap: `[cache] max_size` in `project.toml` (default `"2GB"`), or `$AICAD_CACHE_MAX`. A hit touches the entry's mtime; after a build stores anything, the store is scanned and, when over the cap, the least recently used entries are deleted down to 80% of it. The scan is one `os.scandir`, timed in a test on 10,000 entries. A file in use is never half-deleted (writes stay atomic; a read of a vanished file is a miss).

`aicad cache` reports the store (`.aicad/cache: 1,204 entries, 312 MB, cap 2 GB`), `aicad cache --gc` collects now, `aicad cache --clear` empties it. The solve store (`kernel.solve_store`, outside the project) gets the same cap and the same LRU.

## 9. Budgets

`tests/budgets/` holds timing budgets for the fixture and the router, with the `budget` marker (and `slow`), measured by `tools/budgets.py` (each measurement a fresh `aicad` subprocess on a copy of the example with empty caches; the fixture's the median of 3 runs). theaiserver is this project's CI (there is no GitHub Actions workflow, and M6c adds none):

- **Absolute** (the roadmap's exit demo, on any machine): the fixture's cold build ≤ 90s, a warm build after a one-leaf edit ≤ 5s, `render` at the default views ≤ 10s, the root `inspect` ≤ `TREE_BUDGET`.
- **Regression:** `tests/budgets/baselines.json` holds each measurement per machine (by hostname). A measurement over 2× its machine's baseline fails. A machine with no baselines is measured and skipped with the numbers printed. `tools/budgets.py --record` writes a machine's baselines (with `--router`, the router's too).
- The router's cold build and render are measured too (regression only).

**Where each runs.** The full suite (`uv run pytest -n auto --dist loadfile --record-deps`) runs the absolute budgets and the tests of the comparison itself (`regressions`, `over_absolute`, `record`, the baselines file). It does not run the 2× regressions: under pytest-xdist the other workers load the box, which no baseline was measured under, so those tests skip there unless `AICAD_BUDGETS` is set, and the router's run only with `AICAD_BUDGETS=router`. The regressions are their own step, on theaiserver, after the full suite is green: at the merge, `uv run python tools/budgets.py --record --router` once (it measures the fixture and the router and writes theaiserver's entry; commit `tests/budgets/baselines.json` with the merge), and then, and before any later merge, `AICAD_BUDGETS=fixture,router uv run pytest tests/budgets -m budget` alone, with no `-n`, which fails a measurement over 2× that entry. `--record` without `--router` leaves the router's baselines out, and its 2× check would then pass with nothing to compare.

## 10. Sequencing and size

1. The fixture (§1): first, as every later task measures on it.
2. Tree paging (§2).
3. Render instancing (§3).
4. Instanced plain STEP and its readers, with the byte-stability spike (§4).
5. Narrower check keys (§5).
6. Culling (§6).
7. Derived-face batching (§7).
8. Cache GC and `aicad cache` (§8).
9. Budgets (§9).
10. Fuzz tests, help text, docs.

**Router build budget:** M6c may add nothing to the router's cold build (±2%, noise); render and warm edits should get faster, and the after-probe reports by how much.

## 11. Fuzz tests (`ci` and `fuzz` profiles)

- Collapsing: a collapsed diagnostic list expands back to exactly the original list; a failure's text names its first pairs and counts all of them.
- Tree paging: for random trees, the printed tree fits the budget, every node is reachable by a path it names, and a tree that fits is printed in full.
- Render instancing: random poses and patterns render byte-identical with and without shared meshes.
- STEP: random pattern assemblies read back to the same placements and solids; written twice, the same bytes (or fingerprint).
- Check keys: a random leaf edit replays a narrowed check only when a fresh measurement equals it.
- Culling: the sweep returns exactly the pairs the double loop does.
- Cache GC: random entry sizes and access orders keep the store under the cap and never delete the entry just stored.

## 12. Out of scope

- Render levels of detail (bought parts as envelopes; the M3 scope lists it): later, if the fixture's render misses its budget.
- Speed work on the router's checks (`turns`, `tip_ok`, `reach`), which dominate its cold build: deferred, as CLAUDE.md says.
- A GitHub Actions workflow.
- Pose animation (X1's carry-over), which §3 prepares.

## 13. Success criteria

- `examples/machine_scale` builds cold in ≤ 90s and warm after a one-leaf edit in ≤ 5s on theaiserver, renders in ≤ 10s, and its root `inspect` and build tree fit 9,000 bytes; every node is reachable by path.
- Its `export --format step` reads back with 12 part products and 300 part instances (250 of them in patterns) through OCCT and through the pure-Python count, is ≤ 1.3× the per-class sum, and is byte-stable (or fingerprint-stable, per the kill criterion). FreeCAD's count is reported from theaiserver.
- A leaf edit replays every check whose operands it did not touch.
- A 10 × 10 grid on a derived face builds in under 2s.
- The cache stays under its cap; `aicad cache` reports and collects.
- The absolute budget tests run in the full suite; the 2× regression tests run as their own step after it on theaiserver (`tools/budgets.py --record --router` at the merge, then `AICAD_BUDGETS=fixture,router uv run pytest tests/budgets -m budget`, §9) and fail at 2× a baseline.
- Every small model's `build` and `inspect` text is unchanged; the full suite is green.
- The router's cold build is within ±2% of master.

## Decisions

1. **Bytes, not a tokenizer.** The roadmap's "≤ 3,000 tokens measured with a tokenizer" becomes ≤ 9,000 bytes: no tokenizer ships without a network download (tiktoken fetches its tables), and 3 bytes a token over-counts aicad's text.
2. **Paging only over budget**, so small models' replies and their tests do not change.
3. **The plain STEP of an assembly becomes structured**; a part's stays flat and unchanged.
4. **Budgets run on theaiserver**, the project's only CI, with per-machine baselines.

## Outcome

M6c is done: a 300-part machine is cheap to read, render, export, edit and keep cached, and budgets fail a regression. PR #12, branch `claude/project-thread-s4d3u3`.

**What landed:**
- **The fixture,** `examples/machine_scale`: 300 leaves, 12 part classes, 250 in patterns, eight Carriage sub-assemblies, six `no_interference` checks and one `buy` (§1; no `fits`, see there).
- **Replies at scale** (§2): the three-pass tree under `TREE_BUDGET` (9,000 bytes), `inspect --depth/--kinds` (CLI and MCP), the summary line, a `classes:` line on a paged tree, alike diagnostics collapsed under `DIAG_BUDGET` (4,000) and a failing check's pairs under `CLASH_BUDGET` (8,000). Small models' text is byte-identical (goldens in `tests/fixtures/golden/m6c/`).
- **Instancing in the build** (Task 3b, found in Task 3): a part key loaded or built once gives every later part with that key the same shapes, each placed by its own location. The 152 CapScrews share one `TShape`. Because shapes are now shared, every measuring boolean is non-destructive (`kernel/nondestructive.py`: `nd_common`, `nd_cut`, `nd_fuse`; OCCT-082), an assembly `Cut` cuts copies, and the STEP writer copies the bodies it hands XCAF.
- **Shared render meshes** (§3): a distinct body is meshed once, in its local frame, and every instance's mesh is placed by numpy (OCCT-080: a located shape meshes differently from its unlocated copy). The fixture's render makes 12 meshes for 300 bodies.
- **A structured plain STEP** (§4): `export --format step` of an assembly writes a product per distinct body and per alike sub-assembly (one Carriage for eight), instances by NAUO, named `<Class> <first path>`, byte-stable (`canon.share_values`, signed zeros made positive). A part's STEP and the fab pack's STEPs are byte-identical to master's. `fab/step_count.py` counts a STEP without OCP. Own bodies are named under their own assembly (OCCT-081). The reply states products and instances.
- **Narrower check keys** (§5) for `no_interference`, `fits` and `gap`, keyed on the operands' subtrees and placements.
- **Box culling** (§6): `kernel/boxes.py`'s sort-and-sweep, used by measure, states, build_order and the exploded view.
- **Batching on derived faces** (§7): every instance's frame is read on the pre-feature body, and the batch falls back to one at a time on any error.
- **Cache GC** (§8): `store_gc.py` collects to 80% of the cap (`$AICAD_CACHE_MAX`, `[cache] max_size`, 2 GB), oldest first; `aicad cache [--gc|--clear] [--json]`.
- **Budgets** (§9): `tools/budgets.py`, `tests/budgets/` and theaiserver's baselines in `tests/budgets/baselines.json`.

**What changed from the spec:**
- `_same_body` (which bodies share a product) is stricter: topology counts, then volume, then a two-way non-destructive cut against a small limit. A pattern instance with a small cut now gets its own product, where the volume test alone merged it.
- Alike sub-assemblies share one product in the plain STEP. This came from the after-probe, where the agent found eight Carriage products.
- The 2x regression budgets don't run inside the full suite. A loaded box skips them, so they are their own step after it (§9, §13).
- The patterned derived-face frame no longer drifts with the centroid. The M2a decision in the main spec records it.

**Numbers** (theaiserver, at `c8e0b6d` against master `e95e40c`):
- **Fixture.** Cold build 4.28s, warm one-leaf edit 1.29s, 3-view render 1.05s, root inspect 4,925 B, build text 8,312 B. The plain STEP is 413 KB, written in 0.91s, with 14 products and 300 part instances.
  - Before (the cloud-box probe of a 257-part machine): inspect 103 KB, the flat STEP 4.2 MB in 8.0s, and a warm edit 5.9s.
  - On master with the fixture: cold build 4.83s, warm edit 4.28s, render 1.81s, inspect 127,710 B.
- **Router.** Cold build 1m58.8s and 1m58.9s against master's 1m59.0s and 1m58.5s; all four builds passed 647 checks. Render 3.71s against 4.12s.
- **Budget check:** every measurement within 0.99x to 1.02x of its fresh baseline.
- **The full suite at `c8e0b6d`:** 14,473 passed, 12 skipped, 0 failed, in 7m18s. The refreshed `tests/deps.json.gz` is committed.

**The after-probe** (`/mnt/project-files/m6c/after-probe.md`). A fresh agent was asked for the class counts, a carriage edit, a STEP and the mass:
- **Baseline:** 16 calls, $0.50, 159s.
- **After (ea79763):** 14 calls, $0.45, 107s.
- Its two stuck points were fixed before merge: no per-class counts, and eight Carriage products.

**OCCT IDs:** 080–082 used (080 located meshing, 081 own-body NAUO naming, 082 in-place changes to shared shapes by booleans). 083–089 are unused, so the next free ID is 083.

**Carry-overs:**
- **FreeCAD.** "The STEP opens in FreeCAD" is unchecked: FreeCAD isn't installed on theaiserver or in the cloud box. OCCT's XCAF reader and the pure-Python counter both read it back.
- **Render levels of detail** (bought parts as envelopes): the fixture renders well inside budget without them.
- **The flat STEP of a part, and the fab pack:** signed zeros can still differ with the cache's state. The plain assembly STEP makes them positive.
- **`no_interference` distance ties:** with several equally near pairs, which pair is named can change.
- **OCCT-080:** the slide's and the router's pictures differ by a few pixels from before M6c, because every body is now meshed in its local frame.
- **The stricter `_same_body`:** it can split a BOM row where a small cut differs. The drawings thread was told.
- **Speed work on the router's checks** (`turns` 51s, `tip_ok` 34s, `reach` 14s): still deferred.
