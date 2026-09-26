# aicad — AI-native parametric CAD: Design Spec

**Date:** 2026-09-26
**Status:** Draft for review
**Name:** `aicad` is a placeholder.

## 1. Goal

A Python DSL for 3D mechanical parts that an AI agent can write, edit, build, see, and verify on its own. Primary target: 3D printing. Secondary: general manufacturing (STEP export).

The AI works on plain source files. A modeling "IDE" surface — exposed as both an MCP server and a CLI from one binary — builds those files and returns diagnostics, test results, renders, and measurements.

### What makes it AI-native

1. **Design intent as the vocabulary.** Parameters with units, hardware-aware helpers (`clearance(M3)`), named features. The AI edits intent, not raw coordinates.
2. **A tight feedback loop.** Every build returns compact, structured diagnostics and test results tied to part paths and source lines. Renders highlight failures visually.
3. **Stable semantic references (plumbing).** Faces/edges are addressed by feature + role (`self.base.top`), not indices, so edits don't silently retarget geometry.

### Success criteria

- An AI agent (Claude via MCP) can complete the eval tasks in §8.5 ending with all tests green and exportable output.
- Changing an upstream parameter never silently re-targets a named reference (enforced by reference-stability tests).
- Incremental rebuilds in the warm MCP server only rebuild changed parts and their dependents.

### Non-goals (v1)

- Geometric sketch constraint solver
- Live interactive 3D viewer for humans (`aicad view` is a later addition)
- Visual version diff (before/after renders across git revisions)
- Slicing / print-time estimation
- 2D drafting, BIM, Fusion 360 integration
- A CLI→daemon connection (the CLI cold-starts each run)

## 2. Architecture

```
  .py part files (source of truth, in git)
              │
              ▼
        aicad core library
   ┌──────────┴───────────┐
   ▼                      ▼
 CLI (aicad build …)   MCP server (aicad mcp serve --stdio)
```

- One Python package, one entry point `aicad`. The MCP server is the `mcp serve` subcommand; its dependency is an optional extra (`aicad[mcp]`).
- CLI and MCP are thin front-ends over the same core functions: CLI = argparse → core → text formatter; MCP = tool call → core → JSON + inline images.
- MCP stdio mode writes **only** protocol messages to stdout; all logging goes to stderr.
- The MCP server stays warm (kernel loaded, in-memory build cache). The CLI cold-starts each invocation.

**Stack:** Python 3.12, uv, build123d (OpenCascade), official `mcp` Python SDK.

## 3. Core model

### 3.1 `Part` — the single concept

Modeled on PyTorch's `nn.Module`. There is no separate assembly type: an assembly is a `Part` whose children are `Part`s.

| PyTorch | aicad |
|---|---|
| `nn.Module` | `Part` |
| submodules as attributes | child parts / features as attributes, auto-named from the attribute name |
| `forward()` | `build()` |
| `nn.Parameter` | typed, unit-aware params (`Length`, `Angle`, `Bolt`, …) |
| `print(model)` | tree summary of parts, params, ports |
| `state_dict()` | flat dump of all params by path (`shelf.left.wall = 2mm`) |

```python
class Bracket(Part):
    wall: Length = 2*mm
    bolt: Bolt = M3
    width: Length = 40*mm

    def build(self):
        self.base = Box(self.width, 20*mm, self.wall)
        self.upright = Box(self.width, self.wall, 30*mm).on(self.base.top, align="back")
        self.mount = Holes(clearance(self.bolt), n=2, spacing=25*mm).through(self.base.top)
        self.port("mount", self.base.bottom)
        self.port("shelf", self.upright.front)

    def checks(self):
        yield min_wall()

class Shelf(Part):
    def build(self):
        self.left = Bracket()
        self.right = Bracket(bolt=M4)
        self.board = Plank(length=600*mm)
        mate(self.board.end_a, self.left.shelf)
        mate(self.board.end_b, self.right.shelf)
```

### 3.2 Rules

- **Naming from attributes.** Assigning a feature or child part to `self.<name>` registers it with the stable path `<parent>.<name>`. The AI never invents IDs; all diagnostics, measurements, and selectors use these paths.
- **Params** are declared as annotated class attributes with defaults. They can be overridden at construction (`Bracket(bolt=M4)`) and addressed by path (`shelf.right.wall`). Values carry units; mixing incompatible units is an error.
- **Encapsulation.** A parent may use only a child's **ports** and **params**, never its internal features or faces. Violations are a diagnostic error.
- **Ports** are named interfaces declared with `self.port(name, ref)`: a face, frame, or hole pattern. `mate(a, b)` positions parts by connecting ports and checks compatibility.
- **Convention:** one top-level part per file; plain Python imports between files.
- `build()` records a **feature graph** and does not compute geometry directly. The engine evaluates the graph (§5).

## 4. Intent, diagnostics, and tests

### 4.1 Intent is computed, not solved

- Intent helpers resolve meaning to numbers at build time, e.g. `clearance(M3)` → 3.4mm, `insert_hole(M3_heatset)`, `fit(bearing_608, "press")`.
- They are backed by a built-in **hardware catalog** (bolts, nuts, heat-set inserts, magnets, bearings) with print-tuned tolerances.
- Relationships between dimensions are plain Python expressions over params. There is no constraint solver.

### 4.2 Two tiers of feedback

| | Compiler diagnostics | Part tests |
|---|---|---|
| Owner | the library, always on | the author (AI/human), per part, in `checks()` |
| Question | "Is this geometry sane and printable?" | "Does this part do what I intended?" |
| Levels | `error` (blocks export) / `warning` / `info` | pass / fail |

**v1 diagnostics:**
- `invalid-solid` (error): not a closed, valid manifold solid
- `no-effect` (error): a feature changed nothing, e.g. a hole cut into empty space
- `feature-failed` (error): a kernel operation failed, e.g. a fillet too large, rewritten as described in §5.4
- `encapsulation` (error): a parent reached into a child's internals
- `port-mismatch` (error): incompatible mated ports, e.g. an M4 bolt mated to an M3 clearance hole
- `thin-wall` (warning): a wall is below the printer profile's minimum
- `overhang` (warning): an unsupported overhang exceeds the profile's maximum angle
- `exceeds-build-volume` (warning)
- `fragile-reference` (warning): a query selector was used where a tagged reference exists or could exist
- `unused-port` (info)

**Suppression:** `self.allow("overhang", reason="printed on its side")`. A reason is required and is shown in build output.

**Part tests:** `checks()` yields checks. Built-in helpers are `min_wall(t=None)`, `max_overhang(a=None)`, `no_interference(a, b)`, `fits(x, inside=y, margin=m)`, and a generic `check(name, bool_expr)`. When an argument is omitted, the printer profile default is used. Tests run recursively: testing a part tests all of its descendants.

### 4.3 Structured results

Every diagnostic and test result has: `level/status`, `code`, `part_path`, `source (file:line)`, `message`, `measured`, `expected`, and an optional 3D `location`. `render` uses `location` to highlight failures in red.

Text form (CLI and compact MCP output):
```
parts/bracket.py:14 bracket.upright  error  feature-failed  fillet r=3mm failed — adjacent face is only 2mm wide
parts/shelf.py:9    shelf            FAIL   screw reach     measured 3.1mm, expected >= 4mm
```

### 4.4 Printer profile

`project.toml` holds the printer and project defaults: nozzle diameter, layer height, min wall, max overhang angle, build volume, default units, and the default fit tolerances used by the catalog.

## 5. Engine

### 5.1 Pipeline

load file → create the root `Part` with params and overrides → run `build()` recursively to produce the feature graph → evaluate features in the kernel adapter → tag topology → run diagnostics → run part tests → produce outputs (summary, renders, measurements, exports).

### 5.2 Stable references

- Each primitive and feature tags the faces and edges it produces with `(feature path, role)`. For example, `Box` produces `top/bottom/front/back/left/right`, and `Holes` produces `wall/rim_entry/rim_exit` for each hole.
- Tags are carried through booleans, fillets, chamfers, and shells using OpenCascade's modification history (Modified/Generated/Deleted).
- References resolve through tags. Query selectors (`faces(normal=+Z, largest=True)`) are allowed as a fallback and produce `fragile-reference`.
- If a tagged reference resolves to no faces, or to an ambiguous set, that is an error naming the reference and its source line.

### 5.3 Caching

- Each part's result is keyed by a hash of its class source, param values, and the keys of its child parts.
- The warm MCP server keeps an in-memory cache, and there is a disk cache at `.aicad/cache/`.
- Editing one part rebuilds only that part and the parts above it.

### 5.4 Error translation

Kernel exceptions are caught at the feature boundary. They are rewritten to point at the part path and user source line, with a plain-language cause where one can be determined. Raw kernel tracebacks are only shown with `--debug`.

## 6. IDE surface (CLI + MCP)

Each MCP tool has a matching CLI command (`aicad <action>`). The CLI writes images to `out/`; MCP returns them inline.

| Action | Returns |
|---|---|
| `build(file, overrides?)` | diagnostics + test results + short part tree. No images. |
| `test(project_dir)` | all parts' tests and diagnostics; non-zero exit on failure (CI-friendly) |
| `render(file, part?, views?, section?, highlight?, labels?)` | PNGs (default views: iso, front, top), failures highlighted, optional feature labels and section cuts |
| `inspect(file, path?)` | part tree, params with current values, ports, features with source lines |
| `measure(file, expr)` | a value with units, e.g. `bracket.mount.wall.diameter`, `distance(lid.bottom, pcb.top)`, `bbox(x)`, `volume(x)`, `mass(x)` |
| `query(file, selector)` | the matching faces/edges with tags, plus a highlighted render |
| `catalog(q)` | hardware dimensions and recommended hole sizes |
| `export(file, fmt, part?)` | STL / 3MF / STEP into `out/`; refused while any `error` diagnostics remain |

Principles:
- The AI edits source with its normal file tools. No tool rewrites source code.
- `overrides` (for example, `{"bracket.wall": "3mm"}`) allow "what if" builds without editing files.
- Output is compact and predictable, to keep context cost low.

## 7. Layout

**User project:**
```
my-enclosure/
  project.toml
  parts/
    pcb_mount.py
    enclosure.py
  out/              # gitignored
  .aicad/cache/     # gitignored
```

**Library:**
```
aicad/
  core/         Part, params, units, feature graph      (pure Python, no kernel import)
  kernel/       build123d adapter — only module importing build123d
  refs/         topology tagging + selectors
  catalog/      hardware data
  diagnostics/  compiler lints
  checks/       part-test helpers
  render/
  export/
  cli.py
  mcp_server.py
```

## 8. Testing strategy (for aicad itself)

1. **Unit tests:** units, params, the catalog, and feature-graph construction. Pure Python and fast.
2. **Geometry tests:** build example parts and assert volume, bounding box, and face/edge counts within a tolerance.
3. **Reference-stability tests:** vary upstream params and assert that tagged references still resolve to the same semantic faces.
4. **Diagnostic fixtures:** for every diagnostic code, one part that triggers it and one that doesn't.
5. **AI evals:** a task suite run by Claude through the MCP server. Initial tasks are a Raspberry Pi 4 case, a wall hook rated for 2kg, and a hinged box. Each is scored on reaching all-green tests plus a successful export, and on the number of build/render iterations it took.
6. **Front-end parity:** CLI and MCP results for the same action produce identical core results.

## 9. Open questions (to settle during planning)

- The exact render backend (offscreen VTK vs. build123d/ocp tessellation plus a lightweight rasterizer)
- The initial scope of the hardware catalog
