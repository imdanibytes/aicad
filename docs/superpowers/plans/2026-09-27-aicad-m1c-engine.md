# aicad Milestone 1c: Engine — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Builds become file-driven, cached, deterministic and crash-safe. The engine loads part files from a project, caches each part's geometry on disk and in memory (identity in memory, paths on disk), detects nondeterministic builds, runs OCCT in a restartable worker process so a segfault becomes a `kernel-crash` diagnostic, and explains kernel failures in plain language. It also clears the 1a/1b carry-overs assigned to 1c.

**Architecture:**
- `aicad.project` loads part files and applies overrides.
- `aicad.kernel.fingerprint` gives canonical geometry hashes.
- `aicad.kernel.serialize` turns a `TaggedShape` into bytes and back: BRep plus a JSON tag table keyed by paths.
- `aicad.cache` computes keys and runs the memory and disk store.
- `aicad.worker` and `aicad.client` run builds in a subprocess over JSON lines.
- `evaluate()` gains an optional cache and a progress hook.
- The 1d CLI/MCP will call `aicad.client` (MCP) or `aicad.project.build_file` (CLI).

**Spec:** `docs/superpowers/specs/2026-09-26-aicad-design.md`: §5.1 and §5.3–5.6, §6 (overrides), §10 (the 1c row and the carry-overs from 1a and 1b).

**Plan style:** design briefs, as in 1b. Each task fixes the interfaces, exact messages and codes, and the required tests. The implementer writes the code test-first. Implement **all** of the listed tests.

## Global Constraints

- Everything in `.superpowers/sdd/m1b-constraints.md` still applies. Every exception derives from `AicadError`. Pure layers never import OCP.
- Every new error or diagnostic code must go into `ALLOWABLE`, `STOPPING` or `INTERNAL`. The meta-test in `tests/test_meta.py` enforces this.
- Never unpickle data from disk. The cache format is JSON plus OCCT BRep.
- Subprocess tests that deliberately crash OCCT carry the `crash` marker, which is opt-in, because they trigger the macOS crash dialog.
- The suite stays green. Commit after each task. End commit messages with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

---

### Task 1: Project loading, overrides, lazy imports, frozen features

**Files:** create `src/aicad/project.py`; modify `src/aicad/__init__.py`, `src/aicad/core/part.py`, `src/aicad/core/features.py` and `src/aicad/core/graph.py`. Tests go in `tests/test_project.py`, with fixture projects under `tests/fixtures/projects/`.

**Design:**
- **`find_root(start) -> Path`:** the nearest ancestor containing `project.toml`. If there is none, the start directory.
- **`load_part_class(target: str, root: Path | None = None) -> type[Part]`**, where the target is `"parts/enclosure.py"` or `"parts/enclosure.py:Enclosure"`.
  - The module is imported fresh on every call. Before loading, remove every `sys.modules` entry whose file is under `root`, so edits are picked up.
  - `root` is added to `sys.path` for the duration, so part files can do `from parts.pcb import Pcb`.
  - **Choosing the part:**
    - an explicit `:ClassName`;
    - otherwise a module-level `__main_part__`, which is the class;
    - otherwise the single `Part` subclass *defined in that file*.
  - **Errors:**
    - several candidate classes: `ambiguous-part`, listing the class names;
    - no candidate: `no-part`;
    - a missing file or class: `bad-target`;
    - a `SyntaxError` or `ImportError` in user code: `import-error`, with `source` at the user's file and line and the message of the original exception.
- **`build_file(target, *, overrides: dict[str, str] | None = None, profile: Profile | None = None, root=None) -> BuildResult`:**
  - It loads the class and finds the profile (`find_profile(root)` unless one is given).
  - It applies overrides and calls `aicad.build`.
  - A loading error becomes a single error diagnostic in the `BuildResult`. It never raises for an `AicadError`.
- **Overrides:** the keys are dotted param paths, e.g. `"wall"` or `"enclosure.wall"` for the root part and `"enclosure.lid.thickness"` for a child. The values are strings parsed with the profile's quantity parser (`"3mm"`, `"30deg"`) or catalog item names (`"M4"`).
  - Root overrides are applied at construction.
  - A child's overrides are applied when the child is registered on its parent, in `Part.__setattr__`, before the child records. They come from a ContextVar that `build()` sets.
  - An override that matches no param after the whole tree has been recorded raises `unknown-param`, listing the closest valid paths, since spec §5.2 asks for closest-path suggestions. Use `difflib.get_close_matches`.
  - A bad value raises `unit-mismatch` or `bad-override`, naming the key.
- **Lazy `aicad/__init__`:** use a PEP 562 `__getattr__`, so `import aicad` and `import aicad.core.part` do not import OCP. Test this in a subprocess by checking `sys.modules`.
- **Frozen features:**
  - After `record()` completes, features are frozen. `.on()`, `.through()` and similar mutators raise `ModelError` with code `frozen-feature`: `"<feature>: cannot change after <part> was recorded; edit build() instead"`.
  - Public read-only `Node.owner` and `Node.name` properties are added, and `aicad.kernel.*` uses them instead of `_owner` and `_name`.

**Tests:**
1. Target forms: `file.py`, `file.py:Class`, and `__main_part__`.
2. `ambiguous-part`, `no-part` and `bad-target`, each with its exact message.
3. `import-error` points at the user's line.
4. Reload picks up an edited file within the same process, including an edited imported sibling module.
5. Overrides for root and child params, a catalog override, `unknown-param` with a suggestion, and a bad unit.
6. `build_file` end-to-end on the fixture project: 1 root, 2 children, one in another file.
7. Lazy import, checked in a subprocess.
8. `frozen-feature`.
9. There is no `._owner` or `._name` access in `src/aicad/kernel` (a grep meta-test).

---

### Task 2: Geometry fingerprint and determinism check

**Files:** create `src/aicad/kernel/fingerprint.py` and `src/aicad/determinism.py`. Tests go in `tests/kernel/test_fingerprint.py` and `tests/test_determinism.py`.

**Design:**
- **`fingerprint(built: Built) -> str`:** a sha256 over a canonical description of every solid in tree order.
  - For each solid: the part path, the volume, and the bounding box.
  - For each face, sorted: the surface type, the area, the centroid, the planar normal (or `None`), and the sorted tag paths.
  - Floats are rounded to 1e-6 (`round(x, 6)`, with `-0.0` normalised to `0.0`).
  - Also provide `describe(built) -> list[dict]`, the canonical pre-hash data, so a mismatch can say what differs.
- **`check_determinism(target: str, *, overrides=None, root=None) -> list[Diagnostic]`:**
  - It loads the part twice, each time as a fresh import, builds each, and compares fingerprints.
  - On a mismatch it returns one error diagnostic, `nondeterministic-build`, at the part's source, with a message naming the first differing entry, e.g. `"enclosure.lid: volume differs between two builds (1234.5 vs 1240.1); build() must not use randomness, the clock, or files outside the project"`.

**Tests:**
- The fingerprint is stable across two builds of every example and fixture part.
- It changes when a param changes.
- It is independent of the process: compute it in a subprocess and compare.
- A part using `random.random()` in `build()` is flagged, with the message naming what differs.
- `-0.0` normalisation.

---

### Task 3: Serialization and the build cache

**Files:** create `src/aicad/kernel/serialize.py` and `src/aicad/cache.py`; modify `src/aicad/kernel/evaluate.py` and `src/aicad/_build.py`. Tests go in `tests/kernel/test_serialize.py` and `tests/test_cache.py`.

**Design:**
- **`dump_tagged(ts: TaggedShape, path_of) -> bytes`** and **`load_tagged(data: bytes, node_of) -> TaggedShape`**.
  - The format is `MAGIC + JSON header length + JSON header + BRep bytes`. Use `BinTools` if it round-trips, otherwise `BRepTools.Write_s` to a string; verify either with a test.
  - The header is `{format: 1, faces: [[face_index, [tag_json...]]...], frames: [[tag_json, frame]...], last_change: [[tag_json, feature_path]...]}`.
  - `face_index` is the 1-based index in `TopExp.MapShapes(shape, FACE)` of the **loaded** shape. A test must prove that the order is the same after writing and reading back.
  - `tag_json` is `{"f": feature_path, "r": role, "s": null | tag_json | [tag_json, tag_json]}`.
  - Frames are stored as floats.
  - When serializing, prune `frames` down to tags that still exist on some face, which drops tool-primitive tags.
  - `node_of(path)` maps a feature path back to the node in the freshly recorded graph. If it can't, it raises `cache-mismatch`, which is INTERNAL, and the caller treats that as a cache miss.
- **Cache key (§5.3):** `part_key(part, profile) -> str` is a sha256 of:
  - the part's class qualname and module file;
  - the source hashes of the module's transitive **project** imports (an AST scan of `import` and `from` statements that resolve to files under the root);
  - the resolved params (`str()` of each value, sorted by name);
  - `profile` (a canonical dump of its fields);
  - the versions of aicad, build123d and OCP;
  - the keys of the part's child parts, sorted by name.
- **What is cached per part:** the part's own **local body** (pre-mate) only. Children come from their own entries, and mates are re-applied every build, which is cheap.
- **`BuildCache(dir: Path | None)`:** an in-memory dict from key to bytes, plus an optional disk directory, `.aicad/cache/<key>.aicb`, written atomically (a temp file, then `os.replace`). A corrupt or unreadable entry is deleted and treated as a miss; it never raises.
- **`evaluate(part, cache=None)`:** for each part, if its key hits, the local body comes from `load_tagged`; otherwise it is evaluated and stored. `aicad.build(part, profile, cache=None)` threads the cache through and returns `BuildResult.cache = {"hits": [paths], "misses": [paths]}`.
- **Re-record issue from 1b:** `build()` records into a fresh copy of the part tree when the tree was recorded under another profile, instead of re-recording in place. Implement this by re-instantiating from the class and params: `type(part)(**part.params())`, with overrides re-applied. Older `BuildResult`s then stay valid. Test this.

**Tests:**
- A serialize round-trip keeps the fingerprint, every tag lookup (`built.faces(ref)`), the frames, and `last_change`.
- Face order is stable across the round-trip.
- Pruning drops tool tags.
- A second build hits every part, and its fingerprint equals a fresh build's.
- Editing a child's module source makes only that child and its ancestors miss.
- Changing one child's param makes only that child and its ancestors miss.
- A profile change makes everything miss.
- A corrupt disk entry becomes a miss, is rebuilt, and is replaced.
- A disk cache survives a new `BuildCache` instance, i.e. across processes: test with a subprocess.
- Placement on a cached body equals placement on a fresh one: the nominal frames survive.

---

### Task 4: Worker process and crash isolation (§5.6)

**Files:** create `src/aicad/worker.py` (run as `python -m aicad.worker`) and `src/aicad/client.py`; modify `src/aicad/kernel/evaluate.py` to add the progress hook. Tests go in `tests/test_worker.py`, and `tests/kernel/test_known_crashes.py` is rewritten.

**Design:**
- **`evaluate` progress hook:** a ContextVar callback `on_feature(feature)`, called just before each feature is applied, and `on_part(part)` before each part.
- **Protocol:** JSON lines. Requests go to the worker's stdin and responses come back on its stdout. The worker's own prints and logs go to stderr, never stdout.
  - A request: `{"id": n, "action": "build", "target": str, "overrides": {...}, "root": str}`. Also `{"id": n, "action": "ping"}`.
  - Before each feature the worker writes `{"id": n, "progress": {"feature": path, "source": src}}`.
  - It finishes with `{"id": n, "result": BuildResult.to_dict(), "text": format_result(result, root=root), "cache": {...}}`.
  - The worker keeps one in-memory `BuildCache` for its lifetime, and uses the disk cache under `root/.aicad/cache`.
- **`WorkerClient(python=sys.executable, timeout=120)`:** `.build(target, overrides=None, root=None) -> dict`.
  - It starts the worker lazily.
  - If the worker process dies, it is restarted for the next request, and the response is a synthetic result with a single error diagnostic:
    - code `kernel-crash` (STOPPING)
    - `path` = the last progress feature
    - `source` = its source
    - message `"OpenCascade crashed while evaluating <feature> (<signal name>); the worker was restarted. Try different dimensions for this feature."`
  - If there is no progress yet, the message names the target.
  - On a timeout, it kills and restarts the worker and returns `kernel-timeout` (STOPPING), naming the last feature and the timeout.
  - `.close()` stops the worker. The client is also a context manager.
- **Signal names** come from `signal.Signals(-returncode).name` when possible.

**Tests:**
- A worker build of the fixture project equals the in-process `build_file` result, in both the text and `to_dict`.
- Ping works.
- **Crash, with the `crash` marker:** a fixture part file reproducing the known OCCT segfault gives a `kernel-crash` result naming the fillet feature and its source line. The *next* request on the same client succeeds.
- A timeout, using a fixture part whose `build()` sleeps longer than a 2-second test timeout, gives `kernel-timeout` and then a successful next request.
- The stdout protocol isn't corrupted by user `print()` in `build()`.
- **Replace the old known-crash xfail tests:** the reproducer now runs through `WorkerClient`, and the assertion is that the result is `kernel-crash`. It keeps the `crash` marker. Delete the "segfaults today" pin; the worker test covers it.

---

### Task 5: Plain-language kernel causes (§5.5) and `--debug`

**Files:** modify `src/aicad/kernel/ops.py` and `src/aicad/kernel/evaluate.py`; create `src/aicad/kernel/explain.py`. Tests go in `tests/kernel/test_explain.py`.

**Design:**
- When `fillet` fails, `explain_fillet(target, edges, r)` looks for the limiting face. For each edge, it takes the adjacent planar faces and their smallest in-plane width: the minimum bounding-box extent in the face's (u, v) frame, measured perpendicular to the edge. If `r >= width`, the message is `"fillet r=5mm failed: adjacent face <tag path> is only 3mm wide"`, or `"… only 3mm wide (radius must be smaller)"`. If no cause is found, keep the current message.
- When `shell` fails or has no effect:
  - if the thickness is at least half the smallest body extent: `"shell thickness=16mm failed: the body is only 20mm thick along z, so walls of 16mm leave no cavity"`;
  - if a fillet on the body has a radius no larger than the thickness: `"… the fillet <path> (r=2mm) is thinner than the wall; use thickness < 2mm"`.
- For a cut or fuse with no effect, name the tool's bounding box relative to the body: `"hole: cut had no effect: the tool (bounds …) does not reach the body (bounds …)"`.
- The cause is also available as `KernelOpError.cause` (the plain string) and in `to_dict()` as `"cause"`.
- **Debug:** `aicad.build(..., debug=True)` and `build_file(..., debug=True)` add `"detail"`, the formatted chain of the original OCCT exception, to error diagnostics. It is off by default. The text form shows `detail` only in debug mode, indented under the row.

**Tests:**
- A too-large fillet on a 3mm plate names the limiting face and its width.
- A thick shell names the extent.
- A shell thinner than a fillet case names the fillet.
- A cut that misses gives bounds in its message.
- `debug=True` includes a detail, and it is absent by default.

---

### Task 6: Geometry carry-overs

**Files:** `src/aicad/core/features.py`, `src/aicad/kernel/evaluate.py`, `src/aicad/kernel/ops.py`, `src/aicad/refs/tags.py`, and tests.

1. **Blind holes:** `Holes(diameter, at=..., depth=None)`. With `None` the hole goes through, as now. With a depth, the tool is a cylinder of that depth starting at the face. The roles are `wall` and, for blind holes, `bottom`, which is derived. `insert_hole()` returns `(d, depth)`, so `Holes(*insert_hole(M3_HEATSET))` makes a correct blind insert hole. Tests: the depth is measured; the `bottom` face exists and is planar at depth; a depth larger than the body is a through hole; a non-positive depth gives `invalid-size`.
2. **Nominal frames for shell inner faces:** an inner face whose source tag has a nominal frame gets the frame offset by the thickness along −n, with the same u and v. Placements on `hollow.inner(body.bottom)` then no longer drift. Test: the reviewer's drift probe, where moving standoff A must not move standoff B (`tests/kernel/test_nominal_frames.py`).
3. **Explicit derived tags:** put the derived roles in one place, `DERIVED_ROLES` in `kernel/ops.py`, next to the ops that make them. Add a test that every role produced by any op is either in some primitive's `ROLES` or in `DERIVED_ROLES`, and that the two sets are disjoint.
4. **Tag tie-breaking and cause history:**
   - `between()` sorts by `(str(tag), id-independent structural key)`, so equal strings still order deterministically. Use the tag's feature path, role and source recursively.
   - `TagTable.last_change` stays, and a new `history: Mapping[Tag, tuple[feature, ...]]` records every feature that changed the count.
   - `ReferenceCardinalityError` shows the most recent cause and, when there are several, `"(split by 'b', earlier by 'a')"`.

**Tests:** as listed per item.

---

### Task 7: Feedback carry-overs

1. **`unused-allow`** (info): an `allow(code, …)` that suppressed nothing in its scope during a build. Its path is the part, its source is the `allow()` line, and it names the code.
2. **Finer codes than `model-error`:** list every place that raises a bare `ModelError`/`model-error` and give each a specific code. Expected codes include:
   - `bad-mate` (self-mate, already placed, a non-port)
   - `mate-cycle`
   - `not-a-child`
   - `bad-feature-args` (e.g. Fillet argument errors)
   - `needs-body` (a feature with no body to act on)
   - `missing-build` (`build()` not implemented)
   - `bad-allow`

   Keep `model-error` only as the base default. Update `ALLOWABLE`/`STOPPING`/`INTERNAL`, the spec §4.2 list, and every test that asserts a code.
3. **Crash pin:** remove anything still asserting a specific signal, since Task 4 replaced it. Where a signal is checked, accept any negative return code.
4. **Spec:**
   - Update §5.3–5.6 to describe what was built: the cache granularity (local body per part), the worker protocol, `kernel-crash` and `kernel-timeout`, and `debug`.
   - Update §4.2 with every new code.
   - Mark the 1c carry-overs in §10 as done.
   - Add any new carry-overs into 1d.

## Out of scope (1d)

The CLI and MCP server, render, export, the public measure API, and structured `{value, unit}` results.
