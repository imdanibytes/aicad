# M6c: Scale — implementation plan

**Spec:** `docs/superpowers/specs/2026-10-24-aicad-m6c-scale-design.md`. Branch `claude/project-thread-s4d3u3`. OCCT IDs 080–089 (any OpenCascade misbehaviour found gets an entry in `docs/superpowers/occt-issues.md` with an Index row and a `tests/occt/test_occt_08N.py` repro asserting the current bug).

**Goal:** a 300-part machine is cheap to read, render, export, edit and keep cached, and budgets fail a regression.

**The fixture:** `examples/machine_scale` (Task 1, done with the spec): 300 leaves, 12 part classes, 250 in patterns, 7 checks. `tests/test_m6c_fixture.py` asserts the counts. Every task measures on it (`AICAD_TIMING=1`, cloud box numbers are noisy: compare before/after in the same session).

**Tests:** each task's own tests, plus `uv run python tools/affected_tests.py --run -- -m "not slow"` before its commit. Never the full suite (theaiserver runs it once at the end). Each task commits on the branch with its before/after numbers in the message.

**Never change** the BOM's public API (`fab/bom.py`, `kernel/fab_bom.py`), nor any small model's `build`/`inspect` text.

## Task 1: The fixture (done)

`examples/machine_scale/parts/machine_scale.py`, `tests/test_m6c_fixture.py`.

## Task 2: Replies at scale (spec §2)

Files: `src/aicad/replies.py` (`short_tree`, `inspect_text`, `_part_lines`, the diagnostics and check-failure lines), `src/aicad/actions.py` (the inspect action), `src/aicad/cli.py` and `src/aicad/mcp_server.py` (`--depth`, `--kinds`; `depth`, `kinds`), `src/aicad/tree.py` if the part dict needs a pattern marker.

- `TREE_BUDGET = 9000` bytes. The three passes (full, patterns collapsed, depth-limited), the trailing `tree: ...` line when a pass past the first was used, `(+N parts below: inspect <path>)`.
- A pattern collapses when every instance's printed block equals instance 0's once the index is replaced (compare the text, not the model, so "differs only by placement" is exact).
- `inspect --depth N --kinds part,feature,port,param`; the MCP tool's fields; the JSON never cut, with `collapsed`/`below`.
- The assembly summary line `parts N (K classes, M in patterns)  features F  ports P`.
- Diagnostics alike but for the index print once with a range and `(n alike)`; a pattern check's failure names three pairs and counts the rest (find where `NoInterference` builds its message, `checks.py`/`kernel`), JSON unchanged.
- Tests (`tests/test_m6c_replies.py`): the fixture's build tree and root inspect fit 9,000 bytes and name the paging calls; `inspect machine_scale.carriages[3].screws[2]` reaches a collapsed node; the bookshelf's and enclosure's build and inspect text are byte-identical to master's (capture them from master first with `git stash`/a worktree and keep them as golden strings in the test); depth/kinds obeyed; diagnostics collapsed; a deliberately failing 40-pair interference message is under 2 KB. Fuzz (`tests/test_fuzz_m6c_replies.py`, `ci`/`fuzz`): random trees fit, every hidden node is named reachable, a fitting tree prints in full; collapsed diagnostics expand back exactly.

## Task 3: Instanced render meshes (spec §3)

File: `src/aicad/kernel/render.py` (`_scene` and its body loop, `_edge_segments`).

- Group bodies by (`TShape` identity of the local body, highlight set, label flag); mesh the group's first local body once (in its local frame, with the deflection that instance gets), and append each instance's vertices and edge segments transformed by its placement (`gp_Trsf` to a 4x4, numpy). Section, print pose and explode-with-overlaps keep the per-instance path where needed (explode only moves bodies: it can share meshes).
- Check the deflection rule (it may depend on the world box): the shared mesh must give the same triangles as meshing the placed copy, or the PNG changes. If OCCT meshes a located shape differently from its unlocated one, record it as OCCT-080 and choose the path that keeps bytes equal.
- Tests (`tests/kernel/test_m6c_render_instancing.py`): the fixture, the bookshelf and the router-free examples render byte-identical PNGs with sharing on and off (a module flag); the fixture's mesh calls drop to one per distinct body (count via a hook or the timing span); a fuzz over random patterns and turns.
- Measure: the fixture's 3-view render before/after.

## Task 3b: Instancing in the build (found in Task 3)

Task 3 found that pattern instances do not share a `TShape`: every cache hit deserialises its own copy (`BuildCache.load` → `load_local`), and a miss builds afresh. Files: `src/aicad/cache.py`, `src/aicad/kernel/evaluate.py` (where a part's local body is loaded or built).

- Within one build, a part key loaded or built once gives every later part with that key the same `LocalBody` shapes (shared `TShape`s), each placed by its own `TopLoc_Location`; the tag tables are rebuilt against each part's own graph (`graph_paths(part)`), as `load_local` does, without re-reading BRep. Never share across builds (the memory LRU holds bytes, not shapes) and never share a body a later step mutates in place (check that nothing does: `Cut` and meetings must make new shapes).
- Tests: the fixture's 120-odd CapScrew instances share one `TShape`; cold and warm build results (checks, measures, the fab pack's BOM and STEP bytes, renders) equal to before; memory: deserialisations drop to one per key (count via a hook); a fuzz over random pattern assemblies with Cuts on some instances.

## Task 4: An instanced plain STEP (spec §4)

Files: `src/aicad/kernel/export.py`, `src/aicad/kernel/xcaf.py`, the export action.

- `export --format step` of an assembly: `write_xcaf` with part products named `<Class> <first instance path>` and assemblies `<Class> <short path>` (add a naming parameter to `write_xcaf`; the fab pack's call is unchanged). A part stays the flat `_step`, byte for byte.
- The byte-stability spike: write the fixture twice in one process and in two subprocesses; compare bytes. If unstable, implement the parsed fingerprint and compare that (spec kill criterion) and say so in the commit.
- A pure-Python STEP entity counter (`src/aicad/fab/step_count.py`, no OCP): counts `PRODUCT(`, `NEXT_ASSEMBLY_USAGE_OCCURRENCE(`, `MANIFOLD_SOLID_BREP(` and returns product names.
- Tests (`tests/test_m6c_step.py`): the fixture reads back through `STEPCAFControl_Reader` (F1's read-back helper in `xcaf.py`) and through the counter with 12 part products and 300 part instances, the placements of 20 sampled instances within 1e-6mm of the build's; size ≤ 1.3× the sum of a STEP per class; byte-stable; a part's STEP unchanged against master's bytes (golden digest). Fuzz: random pattern assemblies read back to the same placements.

## Task 5: Narrower check keys (spec §5)

File: `src/aicad/check_cache.py` (`CheckStore.key`, `_Identities.subtree`, `_siblings`).

- For `NoInterference`, `Fits`, `Gap`, `MinWall`, `MaxOverhang` and `mass`-based `check()`s only where the declaration's reads are its operands: key on the operands' subtree digests (with their world placements) plus the existing declaration and sibling parts of the key, instead of `N`'s subtree. Read each check class to confirm what it reads (a `Tool` envelope, `threads_mate` siblings, `allow`, fit profile fields); when in doubt keep the wide key.
- Tests (`tests/test_m6c_check_keys.py`): edit the fixture's cover-like leaf (a panel) and assert the interference checks over other parts replay (`result.check_cache` hits) and one over the edited part re-measures; moving an operand re-measures; a fuzz that edits random leaves of a small pattern assembly and asserts every replayed result equals a fresh measurement (`ci`/`fuzz`).
- Measure: the fixture's warm build after a one-leaf edit, before/after.

## Task 6: Culling (spec §6)

Files: wherever `NoInterference` pairs bodies (find the box test: `checks.py` / `kernel/`), a helper `kernel/boxes.py` (numpy sort-and-sweep: `overlapping_pairs(boxes_a, boxes_b, tol) -> list[(i, j)]` in the double loop's order).

- Replace the Python double loop; keep pair order. Use it where else a quadratic box loop over parts exists (search `bounds(` loops in `kernel/render.py`'s explode overlaps and `fab`).
- Tests (`tests/kernel/test_m6c_boxes.py`): the sweep equals the double loop on random boxes (Hypothesis, `ci`/`fuzz`), touching boxes within the tolerance included; the fixture's checks give the same results.

## Task 7: Derived-face pattern batching (spec §7)

File: `src/aicad/kernel/evaluate.py` (`_batchable`, `_apply_extrude`, `_apply_batch`, the frame resolution of a placement on a derived face).

- Resolve a derived face's frame once, on the body before the feature, for every instance; then batch. Look for other features with the same per-instance re-read (Holes on a derived face, Revolve).
- Tests (`tests/kernel/test_m6c_derived_batch.py`): a 10 × 10 grid of cut boxes on a shell's inner face (or a cut's floor) builds in < 2s and lands every instance where the frame says; a 3-instance pattern on a derived face equals three single features placed on the pre-feature frame. Run the affected tests: any golden or example that relied on the drift is updated, and the commit lists each.

## Task 8: Cache GC and `aicad cache` (spec §8)

Files: `src/aicad/cache.py` (`BuildCache.get` touches mtime; `collect(cap)`; called after a build that stored), `src/aicad/project.py` (`[cache] max_size`), `src/aicad/kernel/solve_store.py`, `src/aicad/cli.py` (`aicad cache [--gc|--clear]`), help text.

- Size parsing (`"2GB"`, `"500MB"`), `$AICAD_CACHE_MAX`; collect to 80% of the cap, oldest mtime first, never the entry just stored; tolerate races (another process deleting).
- Tests (`tests/test_m6c_cache_gc.py`): over-cap store collected to ≤ 80%, most recent kept; a hit refreshes; 10,000-entry scan time bound; the CLI's three forms; fuzz on random sizes/access orders (`ci`/`fuzz`).

## Task 9: Budgets (spec §9)

Files: `tests/budgets/test_m6c_budgets.py`, `tests/budgets/baselines.json`, `tools/budgets.py`, the `budget` marker in `pyproject.toml`/`conftest.py`.

- Measurements, each in a fresh subprocess with an empty cache dir: fixture cold build, warm one-leaf edit (copy the example to tmp, edit a panel), 3-view render, root inspect bytes; the router's cold build and render (marked `slow`).
- Absolute budgets always asserted for the fixture; regression at 2× per hostname; unknown host: skip with the numbers.
- `tools/budgets.py --record` writes the host's baselines.

## Task 10: Help, docs, fuzz audit

- `aicad help` lines for `inspect --depth/--kinds`, `aicad cache`, the structured STEP; the inspect MCP docstring.
- Confirm every task committed its fuzz file with `ci`/`fuzz` profiles.

## After the tasks

Fix batches from the reviews, a final review, the after-probe against a fresh baseline on the fixture (a fresh agent reading a 300-part machine: tool calls and tokens before/after), then on theaiserver: the full suite with `--record-deps`, the router cold build against master, FreeCAD's read of the fixture STEP if FreeCAD is installed, `tools/budgets.py --record`, and the router renders into `/mnt/project-files/renders/m6c/`. Then the close-out (`## Outcome`, spec §10, the roadmap, CLAUDE.md) and Daniel's go before the merge.
