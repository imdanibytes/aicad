# aicad Milestone 1d: IDE Surface (CLI + MCP) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The AI-facing tools of spec §6: `build`, `test`, `inspect`, `measure`, `query`, `render`, `export` and `catalog`. They are available from one binary as a CLI (in-process) and as an MCP server (`aicad mcp serve --stdio`, which runs every geometry action in the crash-isolated worker). Replies follow a stable, versioned schema, and the 1c→1d carry-overs are cleared.

**Architecture:**
- **One core per action:** `aicad.actions` holds pure functions that take a `BuildResult` (or a target plus options) and return JSON-safe dicts.
- **Worker:** `aicad.worker` dispatches through an action registry. Every action except `catalog` does *build-then-act* in one request, so it never sees a stale tree.
- **CLI:** `aicad.cli` (argparse) calls the actions in-process.
- **MCP:** `aicad.mcp_server` (the official `mcp` SDK) calls them through `WorkerClient`.
- **Render:** `aicad.kernel.render` tessellates with `BRepMesh` and rasterizes with a numpy z-buffer into a Pillow PNG. There is no VTK, because the installed OCP is the VTK-free build. **This settles spec §9.**

**Spec:** `docs/superpowers/specs/2026-09-26-aicad-design.md`, §4.3, §6, §7, and §10 (the 1d row plus the "1b/1c carry-overs into 1d").

**Plan style:** design briefs, as in 1b and 1c. The listed tests are the contract.

## Global Constraints

- Everything in `.superpowers/sdd/m1c-constraints.md` still applies. The code sets are ALLOWABLE, STOPPING, ADVISORY and INTERNAL.
- **The MCP server process never imports OCP or `aicad.kernel`.** It talks to the worker only. `aicad.mcp_server` and `aicad.client` are in the meta-test's pure list.
- **Stdio MCP writes only protocol messages to stdout.** Logs go to stderr.
- **Every reply carries `"schema": 1`.** Its shape is documented in spec §6 and pinned by contract tests.
- **Quantities in structured output** are `{"value": <float mm or deg>, "unit": "mm"|"deg"|"mm2"|"mm3"|"g"}`. The text form shows `3mm`.
- **Source paths:** structured output keeps absolute paths. The text form shows paths relative to the **project root** everywhere, in the CLI and over MCP alike.
- **Dependencies:** `mcp` (the official SDK) is the optional extra `aicad[mcp]`. `numpy` and `pillow` are explicit dependencies.
- **Never run `-m crash`.** It opens the macOS crash dialog.
- Commit after each task. End commit messages with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

---

### Task 1: Reply schema, structured values, source-path convention

**Files:** `src/aicad/errors.py` (`_plain`), `src/aicad/diagnostics.py`, `src/aicad/_build.py`, `src/aicad/worker.py`, `src/aicad/client.py`, and spec §4.3/§6. Tests: `tests/test_schema.py`.

**Design:**
- **`to_dict()`** of every result gains `"schema": 1`.
  - A `Quantity` renders as `{"value", "unit"}`.
  - Strings like `"1000mm³"` go away: volumes become `{"value": 1000.0, "unit": "mm3"}`. Add area and volume dimensions to `Quantity`, or return a small `Measure` type from `aicad.core.units`.
- **Text form:** add `format_result(result, root=...)`. Every caller passes the project root: `build_file`, the worker and the CLI. When no root is found, paths are shown relative to the cwd.
- **The worker's reply schema is settled and documented in spec §6:**
  - `ready`
  - `progress`, as `{"stage", "part", "feature"?, "source"}`. Nested record returns are no longer emitted.
  - `result`
  - `error`, as `WorkerError`
  - `cancelled` (Task 6)
- **Contract tests** pin the key sets and types of each message and of `BuildResult.to_dict()`, `Diagnostic`, and `CheckResult`.

**Tests:** schema keys; quantity dicts for measured and expected; `json.dumps(..., allow_nan=False)` succeeds on every reply type; the text form is identical in-process and via the worker for the same project (parity).

---

### Task 2: Part tree and dotted-path resolution

**Files:** `src/aicad/tree.py` (pure: works on recorded parts) and `src/aicad/paths.py`. Tests: `tests/test_tree.py`, `tests/test_paths.py`.

**Design:**
- **`part_tree(part) -> dict`** is `{path, class, source, params: {name: value-dict}, ports: [{name, path, face, hardware?, source}], features: [{name, path, type, source, roles}], children: [...]}`.
  - It works on a *partially recorded* tree. When `build()` raised halfway, the tree includes whatever was registered before the error, and `"incomplete": true` marks the failing part.
  - `build_file` keeps the partial tree on failure, so `BuildResult.tree` is always present. `to_dict()` includes it under `"tree"`, and the text form's `build` output gets a short tree (Task 7).
- **`resolve(root: Part, path: str) -> Part | Feature | Ref | Port`** takes a dotted path from the root part.
  - Supported forms:
    - `enclosure.lid` (a part)
    - `enclosure.lid.plate` (a feature)
    - `enclosure.lid.plate.top` (a ref)
    - `enclosure.shell.inner[enclosure.base.bottom]`, `round.face[a.top, a.front]` (derived refs, in the bracket syntax of `str(Tag)`; paths inside the brackets are root-based)
    - `enclosure.lid.hinge` (a port)
  - An unknown path raises `AicadError` with code `unknown-path`, suggesting close matches (`difflib`) from all valid paths.
  - Round-trip: `resolve(root, str(x)) is x` (or an equal ref) for every node, ref and port in a fixture tree.

**Tests:** the tree for a nested assembly; a partial tree after `build()` raises; resolving every form; unknown path suggestions; the round-trip property over a fixture tree.

---

### Task 3: `measure`

**Files:** `src/aicad/kernel/measure_expr.py` (kernel-side evaluation) and `src/aicad/measure_parse.py` (a pure parser). Tests: `tests/test_measure.py`.

**Design:**
- **Grammar** (a hand-written parser; never `eval`): `expr := path | path "." prop | func "(" expr ("," expr)* ")"`.
  - Functions:
    - `distance(a, b)`: the minimum distance between the shapes, with closest points;
    - `angle(a, b)`: between planar faces or axes;
    - `bbox(x)`;
    - `volume(x)`;
    - `area(x)`;
    - `mass(x)`: uses `profile.density`, a new profile field defaulting to 1.24 g/cm³ (PLA), with the unit `g`.
  - Properties on refs:
    - `.area`;
    - `.normal` (planar);
    - `.center`;
    - `.diameter` / `.radius` (cylindrical: a single cylinder, or a set of equal cylinders; otherwise `ambiguous-measure`);
    - `.count` (number of faces).
  - Properties on parts: `.volume`, `.mass`, `.bbox`.
- **`measure(result: BuildResult, expr: str) -> dict`** gives `{expr, value (a quantity dict or a list/dict of them), location?}`.
  - Errors: `bad-expression` (with a column index), `unknown-path` (from Task 2), `not-measurable` (e.g. the diameter of a planar face), `ambiguous-measure`.
  - All are STOPPING-type error replies, never exceptions.

**Tests:** each function and property on fixture geometry with exact expected values; parser errors with a column; unknown path with suggestions; `mass` using a profile density loaded from TOML.

---

### Task 4: `render`

**Files:** `src/aicad/kernel/render.py`. Add `numpy` and `pillow` as explicit dependencies. Tests: `tests/kernel/test_render.py`.

**Design:**
- **`render(result, *, part=None, views=("iso","front","top"), size=(800, 600), highlight=None, labels=False, section=None) -> list[RenderedView]`**, where each `RenderedView` has `{view, png: bytes, width, height}`.
- **Tessellation:** `BRepMesh_IncrementalMesh`, with the deflection derived from the body size. Keep the triangle-to-face mapping so faces can be highlighted.
- **Views:**
  - The named cameras are `iso` (from +X+Y+Z toward the origin), `front` (looking along +Y, from −Y), `back`, `left`, `right`, `top` and `bottom`.
  - Orthographic projection, auto-fitted to the body's bounding box with a margin.
- **Rasterizer:**
  - A numpy z-buffer.
  - Flat Lambert shading from one key light plus ambient light.
  - Sharp and silhouette edges drawn as dark lines, either from the BRep edges projected on top with a depth test, or from feature-angle edges.
  - Children get distinct muted colours.
- **Highlighting:**
  - `highlight` is a list of refs or paths (drawn in red), or `"diagnostics"`, which highlights the faces nearest each error or warning `location` and draws a red marker at each location.
  - Failed checks with a `location` are marked too.
- **Labels:** small text tags of the feature paths at the face centroids, using Pillow's default font.
- **Section:** `{"plane": "xy"|"yz"|"xz", "offset": mm}` cuts the shapes with a half-space before tessellating, and draws the cut faces in a hatch colour.
- **Performance target:** under 1.5s for the wall-bracket example with 3 views at 800×600 on this machine. Measure it and report the timing.

**Tests:**
- the PNG decodes to the requested size;
- the image isn't blank (pixel variance above a threshold);
- a highlighted face produces red pixels at its projected centroid;
- the `iso` and `top` silhouettes differ;
- a section view shows the hatch colour;
- a `diagnostics` highlight marks the thin-wall location;
- determinism: the same build gives byte-identical PNGs.

---

### Task 5: `export` and `query`

**Files:** `src/aicad/kernel/export.py` and `src/aicad/kernel/query.py`. Tests: `tests/kernel/test_export.py`, `tests/kernel/test_query.py`.

**Design:**
- **`export(result, fmt, *, part=None, out_dir) -> dict`.**
  - It is refused while `result` has any unsuppressed error diagnostic (code `export-blocked`, listing the errors). Failed checks do *not* block export; say so in the reply, and add a `warnings` count.
  - **STL:** binary, via `StlAPI_Writer` after meshing with a profile-derived tolerance.
  - **3MF:** a zip with `[Content_Types].xml`, `_rels/.rels` and `3D/3dmodel.model`, holding one object per solid and units in mm. Write it by hand; add no dependency.
  - **STEP:** `STEPControl_Writer` in AP214 with units in mm.
  - Output goes to `out/<part path>.<ext>` under the project root; `part` selects a subtree.
  - It returns `{files: [{path, bytes, format, part}], triangles?}`.
- **`query(result, selector) -> dict`.** The selector is either:
  - a path (Task 2), which lists that ref's faces; or
  - `faces(<part path>, key=value, ...)` with filters `type=plane|cylinder|…`, `normal=+x|-x|+y|-y|+z|-z|<x,y,z>`, `largest`, `smallest`, `near=<x,y,z>`, and `tag=<glob>`.

  It returns `{selector, faces: [{index, tags: [paths], type, area, center, normal?}], png?}`, where the PNG is a render with the matched faces highlighted (only with `render=True`).

**Tests:**
- STL, 3MF and STEP files are written, and are valid and readable back: re-import STEP with `STEPControl_Reader` and compare volumes; parse the 3MF XML and check the vertex count; STL is non-empty with the triangle count from the mesh;
- export is blocked when there's an error;
- the query selectors each match the expected faces on a fixture;
- query tags list derived tags.

---

### Task 6: Worker action registry, build-then-act, cancellation, profile-field keying

**Files:** `src/aicad/worker.py`, `src/aicad/client.py`, `src/aicad/actions.py` (new), `src/aicad/cache.py` and `src/aicad/catalog`. Tests: `tests/test_worker_actions.py`.

**Design:**
- **`aicad.actions.ACTIONS`** is a table of `name → Action(fn, params_schema, needs_build: bool)`. The actions are `build`, `test`, `inspect`, `measure`, `query`, `render`, `export`, `catalog` and `ping`.
  - Parameter validation happens in one place and gives a `worker-error` with the bad field.
  - `Worker.handle` is a registry lookup, replacing the `if`/`elif`.
  - Every `needs_build` action runs `build_file` (normally a cache hit) and then acts on that `BuildResult` in the same request.
  - The reply is `{result: <BuildResult.to_dict() summary>, action: <action output>}`.
  - Binary outputs (PNGs) are returned base64-encoded in JSON. Exported files are written to disk, and their paths are returned.
- **`WorkerClient.call(action, **params)`** is the generic entry point; `.build()` and friends are thin wrappers.
- **`WorkerClient.cancel()`** kills and restarts the worker. It can be called from another thread while a request is in flight. The in-flight call returns a `cancelled` result, a new STOPPING code `cancelled` saying "the request was cancelled; the worker was restarted".
- **Profile-field keying (carry-over):**
  - Catalog helpers (`clearance`, `fit` and `insert_hole`, if it reads the profile) and any other profile read during recording record which fields they read, through the active-profile ContextVar.
  - A part's cache key includes only those fields' values, not the whole profile.
  - Test: changing `max_overhang` in `project.toml` keeps every part a hit; changing `fits.clearance` misses the parts that call `clearance()`.

**Tests:** each action through the worker; validation errors; build-then-act freshness (edit the file and `measure` in the same client, and the new geometry is measured); cancel from a thread during a sleepy build; profile-field keying.

---

### Task 7: The CLI and `aicad test`

**Files:** `src/aicad/cli.py`, plus `[project.scripts] aicad = "aicad.cli:main"` in `pyproject.toml`. Tests: `tests/test_cli.py`.

**Design:**
- **Commands:** `aicad build|test|inspect|measure|query|render|export|catalog <args>`, all running in-process and calling `aicad.actions`.
  - `--override k=v` (repeatable)
  - `--json` (prints the action's structured reply)
  - `--debug`
  - `--root DIR`
  - `render --views iso,top --out DIR`, which writes PNGs to `out/` by default and prints their paths
  - `export --format stl|3mf|step [--part PATH]`
- **Exit codes:** 0 when ok, 1 when there are errors or failed checks, 2 for a usage error.
- **`aicad test [DIR]`:**
  - It builds the main part of every `parts/*.py` file whose module defines exactly one candidate or `__main_part__`. It skips helper modules with no Part, and reports ambiguous files as errors.
  - `--determinism` also runs `check_determinism`.
  - The output is a per-file summary plus a total line.
- **`aicad mcp serve --stdio`** is wired in Task 8. Here, it prints a helpful error if the `mcp` extra is missing.
- **`build`'s text output** starts with a short part tree: the paths, params with their values, and a count of ports. It is shown even on failure, using the partial tree from Task 2.

**Tests:** each command's text output and `--json` shape on the fixture project; exit codes; override parsing; `test` over a fixture directory (one ok, one failing, one helper module); `render` writes files; `--debug` shows the detail; `console_scripts` is resolvable (`uv run aicad --help` in a subprocess).

---

### Task 8: The MCP server

**Files:** `src/aicad/mcp_server.py`, plus `mcp` as the `aicad[mcp]` optional extra (`uv add --optional mcp mcp`). Tests: `tests/test_mcp.py`.

**Design:**
- **`aicad mcp serve --stdio`** starts a FastMCP server (the official `mcp` SDK) whose tools map one-to-one onto the worker actions: `build`, `test`, `inspect`, `measure`, `query`, `render`, `export` and `catalog`.
  - Each tool's parameters mirror the CLI: `file`, `overrides`, `root`, `debug`, plus the action's own parameters.
  - The docstrings are written for an AI: they say what the tool returns and when to use it.
- **Replies:**
  - The text content is the text form, which is compact and suits the AI's context.
  - The structured content is the JSON reply.
  - `render` and `query(render=True)` return MCP `ImageContent` (PNG), one per view.
- **The server owns one `WorkerClient`** and never imports OCP (a meta-test enforces this). Any `WorkerError`, crash or timeout becomes a structured tool result, not an exception out of the server; it is flagged as an error only when the request itself was invalid.
- **Cancellation:** an MCP request cancellation calls `WorkerClient.cancel()`.
- **The project root** comes from the `file` argument (`find_root`), or from the server's cwd.
- **Logging goes to stderr only.**

**Tests:**
- Calling the tool functions directly (without a transport) gives the same payload as the CLI's `--json` (parity).
- An **stdio end-to-end** test starts `uv run aicad mcp serve --stdio` as a subprocess, connects with the SDK's stdio client, lists the tools, calls `build`, `render` (and receives an image) and `measure` on the fixture project, then shuts down cleanly.
- The server process doesn't have OCP loaded: `sys.modules` checked via a debug tool or at startup.

---

### Task 9: Polish carry-overs, docs, and example

1. **An override overwritten by the part's own `build()`:** an info row `override-overwritten` (ADVISORY) stating the override and the value `build()` set. Implemented by running the `_overridden` check also when the part is recording itself.
2. **Builder status in the debug detail:** `KernelOpError` records the builder and its status, e.g. `BRepFilletAPI_MakeFillet: IsDone()=False`, plus the fillet's `NbFaultyContours` and `StripeStatus` where available. The debug detail shows it.
3. **Wordy messages that list several tags:** use the most specific tag plus `(+N)`, e.g. `wall between enclosure.pcb.lip.back (+1) and …`.
4. **`lookup("nut")`** finds bolts by their nut properties: add searchable aliases (`nut`, `screw`, `bolt`, `insert`, `bearing`). Give `Bolt`/`Insert`/`Bearing` a compact `repr`, e.g. `Bolt(M3)`.
5. **Examples:**
   - Rewrite `examples/wall_bracket.py` to use `aicad.build`, the catalog (`clearance(self.bolt)`, `insert_hole`) and `checks()`.
   - Add `examples/enclosure/`, a project with `project.toml`, a case with standoffs and blind insert holes, a lid, a PCB, and `checks()` using `fits`/`no_interference`.
   - Test both through the CLI.
6. **`README.md`** covers: what aicad is, install (`uv sync`, `uv sync --extra mcp`), a 20-line DSL example, the CLI commands, the MCP setup snippet for Claude Code (`claude mcp add aicad -- uv run --directory <repo> aicad mcp serve --stdio`), and the project layout.
7. **Spec:**
   - §6: document the implemented tools and the schema.
   - §9: record the render decision.
   - §10: mark 1d done, and list any 1d→1e carry-overs.

## Out of scope (1e)

The AI evals (§8.5).
