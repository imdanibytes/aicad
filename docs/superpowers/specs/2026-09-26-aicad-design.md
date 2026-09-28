# aicad — AI-native parametric CAD: Design Spec

**Date:** 2026-09-26
**Status:** Draft for review
**Name:** `aicad` is a placeholder.

## 1. Goal

A Python DSL for 3D mechanical parts that an AI agent can write, edit, build, see, and verify on its own. It is general-purpose: it does not assume one manufacturing process. Each part declares how it is made (FDM printing, powder sintering, CNC machining, or nothing in particular) and what it is made of, so one assembly can mix a printed lid, a milled aluminium plate and a pine shelf (§3.1, §4.4). The process picks the manufacturability lints the part gets; FDM printing has the richest set today. Output is STL/3MF for printing and STEP for everything else.

The AI works on plain source files. A modeling "IDE" surface — exposed as both an MCP server and a CLI from one binary — builds those files and returns diagnostics, test results, renders, and measurements.

### What makes it AI-native

1. **Design intent as the vocabulary.** Parameters with units, hardware-aware helpers (`clearance(M3)`), named features. The AI edits intent, not raw coordinates.
2. **A tight feedback loop.** Every build returns compact, structured diagnostics and test results tied to part paths and source lines. Renders highlight failures visually.
3. **Stable semantic references (plumbing).** Faces/edges are addressed by feature + role (`self.base.top`), not indices, so edits don't silently retarget geometry.

### Invariants (non-negotiable)

The main product risk is sliding into being "Python that makes STEP files." What makes aicad worth building is semantic intent, stable references, structured feedback, and editability by an AI. These rules protect that and must not be weakened for convenience:

1. **`build()` records a feature graph; it never computes geometry directly.** The graph is what enables incremental rebuilds, diagnostics tied to features, inspection, and AI reasoning.
2. **Strict encapsulation.** A parent uses only a child's ports and params. There is no "just this once" access to internal faces.
3. **Feedback is structured and machine-actionable.** Every diagnostic and test result follows the schema in §4.3. Raw kernel errors never reach the agent as the primary message.
4. **Perception tools are core, not extras.** `inspect`, `measure`, `query`, and `render` are how the AI perceives space. They get the same care as `build`.
5. **Builds are deterministic by contract** (§5.4).

### Success criteria

- An AI agent (Claude via MCP) can complete the generation and modification eval tasks in §8.5, ending with all tests green and exportable output, with a low regression rate across edits.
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

**Process and material.** A part declares how it is made and what of with two plain class attributes, `process` and `material` (both `None` by default). They are not params, so they cannot be overridden from the CLI:

```python
class Assembly(Part):              # no process of its own: the project default applies
    def build(self):
        self.frame = Frame()       # process = "cnc", material = "aluminium_6061"
        self.lid = Lid()           # process = "fdm", material = "petg"
        self.shelf = Shelf()       # process = "none", material = "pine"
```

A part's *effective* process is its own `process`, else the nearest ancestor's, else the project default (`[project] process` in `project.toml`, §4.4), else `"none"`. The effective material resolves the same way (`[project] material`); with no material named anywhere, the part is the project's anonymous material (`[material] density`). The processes are a closed set, `fdm`, `sls`, `cnc` and `none` (`aicad.process.PROCESSES`); no feature, child, port or param may take either name (`reserved-name`); a part naming another kind is an `unknown-process` error, and a material that is neither built in nor defined in `project.toml` is `unknown-material` (§4.2), both at the line of the class that set it, and both checked once the tree is recorded, before any geometry is built. A value that is not a string is named by its type. The effective process picks the part's lints (§4.2) and the material its density for `mass()` (§6); `inspect` and the part tree show both for every part, and whether each is inherited (§4.3).

### 3.2 Rules

- **Naming from attributes.** Assigning a feature or child part to `self.<name>` registers it with the stable path `<parent>.<name>`. The AI never invents IDs; all diagnostics, measurements, and selectors use these paths.
- **Params** are declared as annotated class attributes with defaults. They can be overridden at construction (`Bracket(bolt=M4)`) and addressed by path (`shelf.right.wall`). Values carry units; mixing incompatible units is an error.
- **Encapsulation.** A parent may use only a child's **ports** and **params**, never its internal features or faces. Violations are a diagnostic error. The other way round, values flow from parent to child **only through params**: a part's `build()` may not read `self.owner` (an `owner-read` error), so everything a part's geometry depends on is in its own cache key (§5.3).
- **Ports** are named interfaces declared with `self.port(name, ref)`: a face, frame, or hole pattern. `mate(a, b)` positions parts by connecting ports and checks compatibility.
- **Convention:** one top-level part per file; plain Python imports between files.
- `build()` records a **feature graph** and does not compute geometry directly. The engine evaluates the graph (§5).
- **Features.** `Box(dx, dy, dz)` and `Cylinder(r, h)` add material, on the world XY plane or `.on(face, offset=(u, v))` (face frames: §5.2); `Holes(diameter, depth=None, at=[(u, v)]).through(face)` drills; `Fillet(r, edges_of=face | edges_between=(a, b))` rounds edges; `Chamfer(d, edges_of=face | edges_between=(a, b))` bevels them by `d` on both faces (an equal-distance chamfer; a countersink is `Chamfer(d, edges_between=(plate.top, holes.wall))`, which applies to every hole of that `Holes` feature, so use one `Holes` per group); `Shell(openings, thickness)` hollows. `Fillet` and `Chamfer` take the same arguments and tag their faces the same way: `<feature>.faces`, and `<feature>.between(a, b)` for the face that replaced the a|b edge (§5.2).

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

**v1 diagnostics.** Every code aicad reports, with its level. Errors stop the build and cannot be allowed; warnings and info are the lints, reported on geometry that built, and can be allowed (see Suppression). `model-error` is only the default of the `ModelError` class: every place aicad raises one names a specific code below.

*Errors from the geometry:*
- `invalid-solid` (error): not a closed, valid manifold solid, e.g. a feature that does not touch the body or splits it into pieces
- `no-effect` (error): a feature changed nothing, e.g. a hole cut into empty space
- `feature-failed` (error): a kernel operation failed, e.g. a fillet or chamfer too large, rewritten as described in §5.5
- `not-planar` (error): a placement, hole or mate needs a flat face and its reference resolved to a curved one
- `missing-frame` (error): a primitive face lost its nominal frame (§5.2)

*Errors from references and structure:*
- `reference-cardinality` (error): a reference resolved to a different number of faces/edges than the operation requires (§5.2)
- `unknown-reference` (error): no feature ever produced the reference
- `encapsulation` (error): a parent reached into a child's internals, e.g. a feature used a child's face or port
- `port-mismatch` (error): incompatible mated ports, e.g. an M4 bolt mated to an M3 heat-set insert. Hardware is compared by the bolt it takes, so an M3 bolt and an `M3_HEATSET` insert mate
- `unknown-role` (error): no such face role, feature, part or port
- `unknown-path` (error): a dotted path (`enclosure.lid.plate.top`, `enclosure.shell.inner[enclosure.base.bottom]`) that names no part, feature, face or port in the recorded tree; the message suggests close matches, and for a `measure` path with brackets adds that the paths inside them must be full paths from the root
- `bad-render-args` (error): `render()` given an unknown view, a bad image size, a malformed section (`{"plane": "xy"|"yz"|"xz", "offset": mm}`) or something it cannot highlight
- `bad-expression` (error): a `measure` expression that does not parse (`distance(a.top`), names an unknown function, or passes a function something other than a path; the reply carries the 1-based column
- `not-measurable` (error): a `measure` expression asks for a measure its target does not have: the diameter of a planar face, the normal of a curved one, the volume of a face set, the angle between a plane and a cylinder, anything of a failed build
- `ambiguous-measure` (error): a `measure` face set whose faces disagree: `.diameter` of cylinders with different radii (listed), `.normal` of planes facing different ways
- `export-blocked` (error): `export` refused because the build has unsuppressed errors, which the reply lists; failed checks and warnings do not block an export
- `bad-export-args` (error): `export` given an unknown format (`stl`, `3mf`, `step`) or a `part` that is not a part of the build
- `export-failed` (error): the kernel failed to mesh or write the export file
- `bad-query` (error): a `query` selector that does not parse (`faces(a.plate, normal=+q)`), names an unknown filter, or passes `faces()` something other than a part
- `duplicate-name` (error): a name assigned twice, or a node assigned under two names. A part's features, child parts, params and ports share one namespace, so a port cannot take a feature's, child's or param's name, nor the reverse
- `reserved-name` (error): an attribute aicad defines on every node (`name`, `owner`, `path`, a part's `features`, ...) was assigned, or declared as a param; or a part, feature or port was given a name `measure` reads as a property (`area`, `volume`, `mass`, `bbox`, `count`, `center`, `normal`, `diameter`, `radius`), which params and plain attributes may still use; or a feature, child part, port or param was named `process` or `material`, which a part may only set as a string class attribute (§3.1)
- `unassigned-feature` (error): a feature used a face of a feature not yet assigned to `self.<name>`
- `timeline-order` (error): a feature uses a face of a feature that is not earlier in the timeline
- `foreign-reference` (error): a reference resolved against a part tree it does not belong to
- `bad-mate` (error): `mate()` outside `build()`, of something that is not a port, of a part to itself, or of a part another mate already places
- `mate-cycle` (error): mates that place each other in a loop
- `frozen-feature` (error): a feature changed (`.on()`, `.through()`, an attribute) after its part was recorded
- `frozen-part` (error): a param or public attribute set on a recorded part from outside its own `build()` (§5.3)
- `missing-build` (error): a `Part` subclass that does not define `build()`
- `needs-body` (error): a feature, or a check, needs a body that the part does not have
- `unsupported-feature` (error): a feature type the kernel does not know how to evaluate
- `model-error` (error): the `ModelError` default; no aicad raise site uses it

*Errors from values and inputs:*
- `unit-mismatch` (error): a value with the wrong dimension, e.g. `40` or `30*deg` where a length is expected
- `invalid-size` (error): a size that must be positive is not
- `bad-arithmetic` (error): quantity arithmetic that has no answer, e.g. `10*mm / 0`
- `unknown-param` (error): a part constructed with a parameter it does not have
- `unknown-hardware` (error): a catalog item or fit the catalog has no data for
- `bad-feature-args` (error): a feature's arguments are wrong, e.g. `Fillet` or `Chamfer` without exactly one of `edges_of=`/`edges_between=`, a port or a non-reference where a face is expected, or `Holes` without `.through()`
- `bad-profile` (error): a malformed or invalid `project.toml`; the file is the error's `source`, the key its `path`
- `unknown-process` (error): a part's `process` is not one of the kinds (`fdm`, `sls`, `cnc`, `none`), which the message lists; at the line of the class that set it (§3.1)
- `unknown-material` (error): a part's `material` is neither built in nor defined as `[materials.<name>]` in `project.toml`; the message lists the known ones, at the line of the class that set it (§3.1)
- `user-code-error` (error): an ordinary exception raised by the user's own `build()` or `checks()` code
- `allow-needs-reason` (error): `allow()` without a reason
- `cannot-allow` (error): `allow()` of a code that is not a lint
- `bad-allow` (error): `allow()` called outside `build()`, or on a part other than the one being built

*Errors from checks* (a failed check carries the code):
- `not-a-child` (error): a check helper (`no_interference`, `fits`) given something that is not a `Part`
- `bad-check-args` (error): `check()` without a non-empty name
- `not-a-check` (error): `checks()` returned or yielded something that is not a check declaration
- `unsupported-check` (error): a check declaration type aicad does not know how to run

*Errors from loading a project* (`aicad.project`, §5.3–5.4):
- `bad-target` (error): no such part file or class
- `ambiguous-part` (error): the file defines several `Part` subclasses and no `__main_part__`
- `no-part` (error): the file defines no `Part` subclass
- `import-error` (error): the part file, or a module it imports, fails to import (a `SyntaxError` or `ImportError`, at the user's line)
- `bad-override` (error): an override value that is not a quantity or catalog item of the parameter's kind
- `bad-project-path` (error): `read_project_file()` of a path outside the project root, or of a file that cannot be read

*Errors from the engine* (§5.4, §5.6):
- `nondeterministic-build` (error): two builds of the same part disagree (`aicad test --determinism`)
- `kernel-crash` (error): the build worker died of a signal (a segfault in OpenCascade, most often); names the last part or feature it reported and the stage it was in (§5.6)
- `worker-exit` (error): the build worker exited without a signal (`os._exit()` or a native library abort in user code); named the same way
- `kernel-timeout` (error): a build took longer than the worker's timeout; named the same way
- `owner-read` (error): a part's `build()` read `self.owner`; values flow from parent to child through params only (the build cache keys on those), so pass the value in as a param
- `cancelled` (error): `WorkerClient.cancel()` stopped the request, from another thread; the worker was restarted. Named the same way
- `bad-request` (error): the MCP server refused a malformed tool param (what `aicad.actions.validate` refuses, or a malformed `section`) before asking the worker; its reply has `isError` set (§6)

*Lints:* each part's body gets the lints of its own effective process (§3.1, the table in §4.4); the others run on every part.
- `thin-wall` (warning, heuristic, **fdm parts only**): a wall is below the `[fdm]` minimum
- `potential-overhang` (warning, heuristic, **fdm parts only**): a downward face is steeper than the `[fdm]` max overhang angle, relative to its print direction. This is a face-angle heuristic, not a printability verdict. It does not model bridges, local supports, or orientation choice.
- `exceeds-build-volume` (warning, **fdm parts only**): the part, as modelled, is larger than the `[fdm]` build volume
- `fragile-reference` (warning): a query selector was used where a tagged reference exists or could exist (not reported yet: query selectors do not exist yet)
- `unused-port` (info): a child's port that no mate uses
- `uncacheable-part` (info): a part could not be cached because a param, external attribute or class data attribute changed in place after it was recorded, or because a param, external or class data attribute is not plain data (the message names it) (§5.3)

*Advisory* (never stops the build, and cannot itself be allowed):
- `unused-allow` (info): an `allow(code, …)` that suppressed nothing in its scope during a build (including one shadowed by an inner allow of the same code). Its path is the allowing part, its source the `allow()` line, and the message names the code. It is only reported when the lints ran.
- `override-kept` (info): a parent's `build()` set a child's param after an override had set it (`self.lid.thickness = 4 * mm` under the override `enclosure.lid.thickness=3mm`). The override wins, as it does over a constructor keyword (`Lid(thickness=4 * mm)`); the message names both values (`enclosure.lid.thickness: kept override 3mm; build() set 4mm`), at the `setattr` line. An override cannot apply to a child that was already used (recorded) before it was assigned to its parent: that is a `frozen-part` error naming the line that used it.
- `override-overwritten` (info): the part's own `build()` replaced an overridden param (`self.thickness = max(self.thickness, 4 * mm)` under the override `lid.thickness=3mm`). Clamping like this is legitimate, so the new value applies; the message names both values (`enclosure.lid.thickness: override 3mm replaced by build() (4mm)`), at the `setattr` line. Setting the value the override already gave says nothing; a root part's own overrides count too.

*Internal* codes mark an aicad bug or an abstract base class, never a user's modelling error: `error`, `reference`, `bad-check`, `bad-diagnostic`; the build cache's own `cache-corrupt` and `cache-mismatch`, which only ever become a cache miss; and `worker-error` (the build worker failed to start, broke the protocol, or hit an aicad bug). A meta-test keeps every code in the source in one of these lists (`ALLOWABLE`, `STOPPING`, `INTERNAL`, `ADVISORY` in `aicad.diagnostics`), and another keeps every code in those lists named in this section.

**Suppression:** `self.allow("potential-overhang", reason="printed on its side")`. A reason is required and is shown in build output. An allow covers its part and its descendants; the innermost allow of a code wins.

**Part tests:** `checks()` yields checks. Built-in helpers are `min_wall(t=None)`, `max_overhang(a=None)`, `no_interference(a, b)`, `fits(x, inside=y, margin=m)`, and a generic `check(name, bool_expr)`. When an argument is omitted, the `[fdm]` setting is used. These checks run whatever the part's process: the author asked for them. Tests run recursively: testing a part tests all of its descendants. `fits(x, inside=y, margin=m)` requires `x` inside `y`'s bounding box and not interfering with it, and measures the margin as the distance from `x` to the faces of `y`, leaving out only intended contact. That is the faces of `y` that `x` is mated to, e.g. the standoff top a board rests on, and faces that `x` touches only within the plane of such a face. Those are the coplanar supports: a board resting on four standoffs is mated to one, and the tops of the other three, plus the standoffs' sides where they meet those tops at the top edge, are left out too. Any other face that `x` touches is 0mm away, so a board pressed against a wall fails. If no mate joins `x` and `y`, nothing is left out. `inside=self` measures against the checking part's own body.

### 4.3 Structured results

Every diagnostic and test result has: `level/status`, `code`, `path` (the part at fault; for a check, the part whose `checks()` declared it), `source (file:line)`, `message`, `measured`, `expected`, and an optional 3D `location` (world coordinates, mm). `render` uses `location` to highlight failures in red. A message names a face by its most specific tag (one naming its sources first, then the longest), plus `(+N)` for the N other tags it carries: `wall between enclosure.pcb.lip.back (+1) and …`.

A check result's `code` is set when the check failed because of an error (the error's code, e.g. `encapsulation`, or `user-code-error`); otherwise it is empty. Its `location` is the thinnest wall's midpoint (`min_wall`), a point on the steepest overhanging face (`max_overhang`), the closest point (`fits`, `no_interference`), or the centroid of the overlap when two parts interfere. In JSON (`to_dict()`), a NaN or infinite number is `null`.

*Structured form (schema 1, as built in milestone 1d):* `BuildResult.to_dict()` is `{"schema": 1, "ok": bool, "diagnostics": [...], "checks": [...], "cache": {"hits": [paths], "misses": [paths]} | null, "tree": {...} | null, "profile": {"process", "material"} | null}`, diagnostics sorted errors first. `profile` holds the project defaults a part falls back to (§4.4); it is null for a result that never loaded a profile (a loading failure the client synthesised, or a result made by hand).
- A tree node (`aicad.tree.part_tree`) is `{path, class, source, params, process, material, ports, features, children}`. `process` and `material` are the part's effective ones, `{"value", "inherited", "from"}`, where `from` is `"own"`, the ancestor's path, or `"project"`; a material also has its `density` (left out when the name is unknown). The anonymous material (`[material] density`) reads `"default"`, as in `inspect` and `measure`.
- A diagnostic is `{"level", "code", "path", "source", "message", "measured", "expected", "location", "suppressed_reason"}`, plus `"cause"` and `"detail"` only when set (§5.5).
- A check result is `{"status", "name", "path", "source", "message", "measured", "expected", "code", "location"}`.
- `source` is `"/abs/file.py:LINE"` (absolute) or `null`; `location` is `[x, y, z]` in mm or `null`.
- `measured`/`expected`: a quantity is `{"value": <float>, "unit": "mm"|"deg"|"mm2"|"mm3"|"g"}` (`Quantity` has `area` and `volume` dimensions, read `12mm²`, `1000mm³`); a limit is `{"op": "<"|"<="|">"|">="|"==", "value": ...}` (`aicad.core.units.Bound`, read `>= 0.8mm`); a size (`exceeds-build-volume`) is a list of quantities. A value the user passed to `check()` is rendered the same way (a string stays a string). Messages and the text form still read `3mm`, `>= 0.8mm`, `1000mm³`.

Text form (CLI and compact MCP output). Errors come first, then failed checks, then warnings, then info. Passed checks are only counted. The columns are source (relative to the **project root**, the directory holding `project.toml` that `build_file` found, in the CLI and over MCP alike; relative to the working directory for a result with no root, such as `aicad.build(part)`), path, level (`FAIL` for a failed check), code (or check name), and message. They are separated by two spaces and left-aligned. An allowed diagnostic is listed with its reason and is not counted:
```
parts/bracket.py:14  bracket.upright  error    feature-failed      fillet r=3mm failed
parts/shelf.py:9     shelf            FAIL     screw reach         measured 3.1mm, expected >= 4mm
parts/case.py:16     case             warning  potential-overhang  case.latch.front overhangs 90deg from vertical (max 45deg; heuristic: ignores bridges/supports) [allowed: printed on its back]
FAILED — 1 error, 1 failed check, 2 checks passed
```
The last line is `ok — …` or `FAILED — …`, with counts of errors, failed checks, checks passed (always shown) and warnings. Zero counts are left out.

### 4.4 Project profile

`project.toml` (all of it optional) holds the project's defaults and the settings of each process:

```toml
[project]
process = "fdm"          # the default for parts that name none (fdm, sls, cnc, none)
material = "petg"        # the default material

[fdm]                    # the FDM printer ([printer] is its old name, still read)
nozzle = "0.4mm"
min_wall = "1.2mm"
max_overhang = "45deg"
build_volume = ["220mm", "220mm", "250mm"]

[fits]                   # the catalog's fit allowances, shared by every process
clearance = "0.3mm"

[materials.walnut]       # a named material; overrides a built-in one of that name
density = "0.65g/cm3"

[material]               # the anonymous default material (back-compat)
density = "1.24g/cm3"
```

- `[project]`: `process` and `material`, the defaults for every part that sets neither itself nor inherits one (§3.1).
- `[fdm]`: nozzle diameter, layer height, min wall, max overhang angle, print direction (default +Z) and build volume. `[printer]` is the same section under its old name; having both is `bad-profile`. Missing keys default to a generic 0.4 mm FDM printer.
- `[sls]`, `[cnc]`: those processes' settings. They have no keys yet (any key is `bad-profile`); keys arrive with their lints.
- `[fits]`: the default fit tolerances used by the catalog, whatever the process.
- `[materials.<name>]`: a named material, whose one key is `density`.
- `[material] density`: the anonymous material, used by a part with no material named anywhere (default PLA's 1.24g/cm³). It is named `"default"`, and a part or `[project] material` may name it explicitly.

**The default process** is `[project] process`, else `"fdm"` when the file has an `[fdm]` or `[printer]` section (projects written before processes existed keep their lints), else `"none"`. No `project.toml` at all is `"none"`. An explicit `process = "none"` next to a `[printer]` section is fine: the printer keys are kept for the parts that are fdm.

**Processes and their lints** (`aicad.process.PROCESSES`; adding a process is one entry there plus its lints):

| process | what | settings | body lints |
|---|---|---|---|
| `fdm` | FDM 3D printing | `[fdm]` | `thin-wall`, `potential-overhang`, `exceeds-build-volume` |
| `sls` | powder-bed sintering (SLS, MJF, DMLS) | `[sls]` | none yet (§10) |
| `cnc` | CNC machining, metal or wood | `[cnc]` | none yet (§10) |
| `none` | no process in particular | — | none |

`unused-port` and the other lints that are not about a process run on every part.

**Built-in materials** (`aicad.process.MATERIALS`, density in g/cm³): `pla` 1.24, `petg` 1.27, `abs` 1.04, `nylon` 1.01 (SLS/MJF PA12; `pa12` is the same entry; FDM PA6 is about 1.14, so define your own), `aluminium_6061` 2.70, `steel` 7.85, `stainless_316` 8.00, `pine` 0.55, `oak` 0.75, `plywood` 0.60. `mass()` of an assembly sums each part body's volume times its own effective material's density.

The process and material affect only the lints, which are never cached, and `mass()`, computed when measured, so they are not in any part's cache key (§5.3): changing `[project] process` or `material` re-runs the lints and changes the mass with every body still a cache hit. A part's own `process = ...` is in its key anyway, through the class source.

The profile passed to `build()` is the *active* profile for the whole run: recording, evaluation, lints and checks. Catalog helpers that take a profile (`clearance()`, `fit()`) default to it, and to `Profile()` outside a build.

**Printed as modelled.** Each part is printed in the pose its own `build()` models it in, never in the pose a mate puts it in. The lints (`thin-wall`, `potential-overhang`, `exceeds-build-volume`) and the `min_wall`/`max_overhang` checks therefore measure each part's body as modelled, before any mate moves it. A lid mated upside down onto its case is checked as it was modelled, and printed. Only reported locations are mapped into the assembly. `no_interference` and `fits` are about the assembly, so they measure the placed parts.

## 5. Engine

### 5.1 Pipeline

load file → create the root `Part` with params and overrides → run `build()` recursively to produce the feature graph → evaluate features in the kernel adapter → tag topology → run diagnostics → run part tests → produce outputs (summary, renders, measurements, exports).

### 5.2 Stable references

**This is the core technical risk of the project.** It is built and tested first (§10, milestone 0).

- Each primitive and feature tags the faces and edges it produces with a role. For example, `Box` produces `top/bottom/front/back/left/right`, and `Holes` produces `wall` (every hole wall) and, for blind holes, `bottom`.
- **Derived roles are registered by op (decided in milestone 1c).** `ops.DERIVED_ROLES` maps each op that makes derived faces to its roles: `holes` → `{wall, bottom}`, `fillet` → `{faces, face}`, `chamfer` → `{faces, face}`, `shell` → `{inner, rim}`. It is keyed by op, not a flat set of role names, because a role name alone does not say whether a face is derived: a blind hole's `bottom` is derived, `Box.bottom` is a primitive face. A tag is derived when its feature's op lists its role, or when it has a `source`. A meta-test runs every public op and checks that each role it produces is a primitive's or registered for that op.
- **Blind holes (milestone 1c).** `Holes(diameter, depth=None, at=None)`. With `depth=None` a hole goes through the body. With a `depth` it ends `depth` below the face in a flat face tagged `bottom`, a derived face. A depth that reaches the far side of the body (equal to its thickness or beyond) is a through hole there: the cut drops the tool's end, so that hole has no `bottom` face (`holes.bottom` then resolves to an empty set, naming the Holes feature). `depth` comes second, so `Holes(*insert_hole(M3_HEATSET))` is a blind hole for the insert.
- **How tags are represented (decided after milestone 0):**
  - **Tags point at feature-graph objects, not names:** `Tag(feature=<node>, role, source=None)`. The feature is its node in the feature graph (§3.2), compared by identity. Renaming an attribute never re-keys internal tracking, and paths are never parsed.
  - **Derived faces record where they came from in `source`,** which holds a tag, or a tuple of tags for faces between two others. Faces are never named by concatenating strings. Examples:
    - a shell's inner faces: `Tag(<shell>, "inner", source=Tag(<base>, "bottom"))`
    - a fillet face: `Tag(<round>, "face", source=(Tag(<base>, "top"), Tag(<base>, "front")))`
    - edges, and chamfers later, use the same pattern: an edge is where two tagged faces meet.
  - **Paths are only a view of the tag.** The dotted path (`bracket.base.top`, `shell.inner[base.bottom]`) is computed from the graph and used only for display, for lookup (CLI/MCP arguments), and on disk. It is never used as an identity.
  - In the DSL, derived references read as methods: `self.shell.inner(self.base.bottom)` and `self.round.between(self.base.top, self.base.front)`.
  - An unknown reference reports the closest existing paths, to soften renames.
- Tags are carried through booleans, fillets, chamfers, and shells using OpenCascade's modification history (Modified/Generated/Deleted).
- **References resolve to sets.** `self.base.top` is a `FaceSet` (and edge references are `EdgeSet`s), because one logical surface can become several geometric faces after edits.
- **Cardinality is explicit.** An operation that needs exactly one face calls `.one()`, or declares it in its signature (e.g. `.on(face)` requires one planar face). A mismatch raises the `reference-cardinality` diagnostic, reporting the expected count, the actual count, and the source line.
- **What happens to tags as geometry changes:**
  - **Split:** the face becomes several faces, all carrying the tag, and the set grows. This is valid.
  - **Merge:** the resulting face carries every source tag. This is valid.
  - **Deleted:** the reference resolves to an empty set. That is an error naming the feature that consumed the face.
    - `measure`, `query` and `inspect` of such a ref say why (`Built.no_face_message`), keeping their codes (`measure`: `not-measurable`; `query`: an empty `faces` with a `note`; `inspect`: a `note`). A placed primitive's `bottom` fused into the face it was placed on reads `bookshelf.foot1.bottom has no face in the result: it was merged into bookshelf.shelf1 when the feature was placed; did you mean bookshelf.foot1.top?`: the opposite role is suggested when it has a face, since role names follow the placement (the face table above). A face a later feature consumed reads `... it was consumed by a later feature, <feature>`, with no suggestion.
- Query selectors (`faces(normal=+Z, largest=True)`) are allowed as a fallback and produce `fragile-reference`.
- **Anchoring uses nominal frames (decided during milestone 1a).**
  - `.on()`, `Holes`, and mates locate a face by its **nominal frame**: the frame (centre, u, v, n) the face had when its primitive created it. That frame is carried through every op and move.
  - Unrelated edits to the same face (a boss elsewhere on `base.top`, a hole, a fillet) therefore never shift existing holes or placements. This is exactly what the §8.5 modification tasks test.
  - Derived faces (fillet faces, hole walls and bottoms, shell rims and blends) have no nominal frame and fall back to the current face's centroid frame.
  - **Shell inner faces are the exception (milestone 1c).** An inner face offset from a single face with a nominal frame, `Tag(<shell>, "inner", source=<tag>)`, gets a nominal frame of its own: the source face's frame moved by the thickness along −n, then flipped so that n points out of the inner face (into the cavity). v is kept and u is reversed with n, so the frame stays right-handed; this matches the centroid frame's axes, so offsets on `inner(...)` read the same as before. Editing one feature placed on an inner face therefore no longer moves another one. Inner faces offset from a curved face, or blending between two faces, keep the centroid fallback.
  - Consequence: an inner side wall anchors at the *outer* wall's mid-height, not the cavity's. With a floor and an open top, an inner wall spans z = t..h, but its anchor sits at h/2, not (h+t)/2.
  - A face grown by a merge (e.g. two flush boxes fused) keeps each source tag's own nominal frame, so `.on(a.top)` and `.on(b.top)` anchor at the centres of `a` and `b` respectively, not at the merged face's centre.
  - Frames move rigidly with their part. After a mate, a child's in-plane orientation (u, v) is intrinsic to the part: it is rotated with it, not re-derived from world "up".
- **Face frames (documented after the Tier 1 practice parts).** A planar face's frame is `(origin, n, u, v)`: n is the outward normal, and the rule is **u is to your right as you face the face, v is up** (world +Z; world +Y for a horizontal face). So `u = v × n`, and (u, v, n) is right-handed (`kernel.frames.face_frame`). `.on(face, offset=(u, v))` and `Holes(at=[(u, v)])` offset along u and v from the origin (the nominal centre). The frames of each primitive's roles, for a feature in the default pose (no `.on()`, standing on the world XY plane):

  | feature | role | n | u | v |
  |---|---|---|---|---|
  | Box | top | +z | +x | +y |
  | Box | bottom | −z | −x | +y |
  | Box | front | −y | +x | +z |
  | Box | back | +y | −x | +z |
  | Box | right | +x | +y | +z |
  | Box | left | −x | −y | +z |
  | Cylinder | top | +z | +x | +y |
  | Cylinder | bottom | −z | −x | +y |
  | Cylinder | side | curved: no frame | | |
  | Shell | inner(top) | −z | −x | +y |
  | Shell | inner(bottom) | +z | +x | +y |
  | Shell | inner(front) | +y | −x | +z |
  | Shell | inner(back) | −y | +x | +z |
  | Shell | inner(right) | −x | −y | +z |
  | Shell | inner(left) | +x | +y | +z |

  A shell's inner face faces into the cavity, so its n and u are its outer face's reversed and its v is kept. **The frame, and so the role names, come from the feature's placed orientation, not the world.** A feature placed `.on(face)` is built in that face's frame: its `bottom` sits on the face and its `top` points along the face's n. So a Box placed `.on(x.bottom)` has its `top` pointing down (−z), and its `bottom` is fused into `x`. `inspect` shows this: a face ref gives its frame (`frame  origin (0, 120, 18)mm  n +z  u +x  v +y`) and a feature lists each role with the direction it points (`face foot1.top  n -z`), or why it has no face (§6).

### 5.3 Caching

*As built in milestone 1c (`aicad.cache`).*

- **What is cached:** each part's own **local body**: its `TaggedShape` as modelled, before any mate moves it. Children come from their own entries, and mates are re-applied on every build, so moving a child re-runs no geometry. `build(part, cache=BuildCache(...))` and `build_file(..., cache=...)` use a cache; `BuildResult.cache` lists the hits and misses by part path, whenever a cache was given: a part whose own body fails is a miss, and a build that failed before evaluating (a loading error) has empty lists.
- A part's cache key is a sha256 over JSON **key material** (`key_material()`), which holds:
  - the part class's qualname and the **load root** (the root `build_file`/`load_part_class` loaded it from, else `find_root()` of its file)
  - the source of the part's module **and its transitive project imports**:
    - an AST scan of every `import`/`from` statement, including those in function bodies
    - each name resolved to its real file (`sys.modules`, else the file on disk), under the load root or next to the importing file
    - hashed as the **bytes the module executed**, which must still match the file on disk
  - the class's own public data attributes (a constant another module may reassign), as plain data (below)
  - the resolved param values, as plain data (below): a quantity by its full-precision value, a catalog item by its fields; a param holding anything else (a user hardware kind with an `object` field holding a reference, say) fails closed like external state
  - the part's **external state**: public non-param attributes set on it from outside its own `build()`, by a parent or a script. External state and class data are keyed **by value and type as plain data** (`aicad.cache.plain_key`), never by a `repr()` that could hold a memory address (which a long-lived worker reuses): None, bools, ints, floats, complex numbers, strings, bytes, `Decimal`, `Fraction`, `range`, pathlib paths (by their string), quantities, enum members, frozen dataclasses of these (catalog items are), and tuples, lists, dicts, sets and frozensets of these. Anything else (a part or feature, even inside a tuple; a function or lambda; a module; a namespace; any other object) **fails closed**: the part and its ancestors are not cached, and an info `uncacheable-part` names the attribute
  - the **data files** it depends on: those read with `read_project_file()` while it recorded, or by one of its source modules at import
  - the cache keys of its child parts
  - the **profile fields the part read** while it recorded, with their values under the profile it was recorded under (*profile-field keying*, milestone 1d). `Part.record()` wraps each part's own `build()` in `aicad.profile.recording_reads()`, and every read of a `Profile` field inside it (a catalog helper such as `clearance()` or `fit()` reading `fits`, or user code reading `active_profile().density`) is noted; a nested child's recording collects its own. So a part that calls `clearance()` is keyed on `fits`, and a part that reads no field is keyed on none: changing a field only the lints read (`min_wall`, `max_overhang`, `print_direction`, `build_volume`, and the project's default `process`) keeps every part a hit, as does changing a field only `mass()` reads (`material`, `materials`, `density`), and changing `fits.clearance` misses the parts that read `fits` and their ancestors (through the child keys). A value a parent derives from the profile reaches a child only as a param or as keyed plain-data external state, both in the child's key (a child reading `self.owner` in its `build()` is an `owner-read` error, §3.2, and handing it a part, a function or another object makes it uncacheable), so the child misses too when that value changes. Mutable module globals are not supported by the cache: a child reading a global its parent's `build()` set (`G["d"] = clearance(M3)`) is keyed on neither. Reads that bypass attribute access (`vars(profile)`, `profile.__dict__`) are not seen, and not supported. Module-level reads happen at import, outside any build, under the default profile, so they depend on nothing in `project.toml`.
  - a hash of the whole aicad package's source (engine and catalog), aicad's version, the kernel (build123d/OCP) versions, and the entry format
- **Fail closed.** A part is not cached (and neither are its ancestors) when:
  - its class has no source file (defined by `exec`, or at a REPL);
  - its module was replaced by a later load;
  - a source changed on disk after it executed;
  - a project-looking import cannot be resolved;
  - a source module may import dynamically: it imports `importlib` or `runpy` (or a submodule, or a name from one), or uses `exec`, `eval`, `__import__` or `import_module` in any form: a call, an alias (`from importlib import import_module as im`, `load = __import__`) or an attribute (`builtins.exec`);
  - a param, external attribute or class data attribute was changed in place after the part was recorded (an info `uncacheable-part` diagnostic says so);
  - a param, its external state or its class data holds something that is not plain data (an info `uncacheable-part` names the attribute);
  - or it was recorded under a profile other than the active one.
- **Recorded parts are frozen.** Once a part has been recorded, setting a param or any public attribute on it from outside its own `build()` is a `frozen-part` error, and changing a recorded feature is `frozen-feature`. Set values when constructing the part, or before anything uses it.
- **Rebuilding under another profile never re-records in place.** `build()` of a part already recorded under a different profile, or before these overrides applied, records a fresh copy of it (same class, params, external state, name and owner), so an older `BuildResult` keeps its feature graph and its references keep resolving.
- **Not keyed:**
  - raw `open()` reads;
  - module globals: reassigned from another module (`km.W = 9 * mm` in the parent's file), or mutated during a build (`G["d"] = ...` in a parent's `build()`, read by a child); mutable module state is unsupported;
  - nothing is keyed by a `repr()` any more (params, external state and class data are plain data by value; a value too deeply nested to encode fails closed too);
  - dynamic loading the AST scan cannot see (`getattr(builtins, "exec")`, a module fetched from `sys.modules` by name);
  - installed packages other than aicad and the kernel;
  - runtime mutation of aicad's own tables.

  All of these break caching (see §5.4).
- **Entries are not shared across checkout paths:** the key includes the absolute load root.
- **Storage.** `BuildCache(dir)` holds entries in memory and, with a `dir`, on disk as `<dir>/<key>.aicb`, written atomically; `BuildCache.for_root(root)` uses `<root>/.aicad/cache/`. The memory store is an LRU bounded by the total bytes of its entries (256 MB by default), so the long-lived build worker never grows without limit; an evicted entry is read back from disk when needed. An entry is JSON plus an OCCT BRep, never a pickle, signed with a whole-payload sha256 and stamped with the entry format (now 3). A corrupt, unreadable or older-format entry is a miss, and it is rebuilt: the cache never raises.
- **Identity in memory, paths on disk.** Live tag tables hold feature-graph nodes and OCCT face handles, neither of which can be saved as-is. The disk cache stores each face as its index in a canonical face ordering (`TopExp.MapShapes`), mapped to tag *paths*, with the nominal frames of live tags (tool-primitive and consumed tags are pruned) and each tag's change history. Loading resolves the paths back to nodes in the freshly recorded feature graph.
- Editing one part rebuilds only that part and the parts that depend on it.

### 5.4 Determinism

Part files are plain Python, and v1 does not sandbox them. Instead, builds are **deterministic by contract**: `build()` and `checks()` must not use randomness, the clock, network access, or file reads outside the project. Project data files must be read with `aicad.read_project_file(path, mode="text"|"bytes")`. It resolves the path against the project root, refuses paths outside it (`bad-project-path`), and records the file's hash as a dependency of the part that is recording, which puts it in that part's cache key and, through the child keys, in its ancestors' keys. Any other read, such as a raw `open()`, is invisible to the cache and breaks both caching and determinism. Given the same inputs (§5.3), a build must produce the same geometry.

`aicad.determinism.check_determinism(target)` (behind `aicad test --determinism`) loads the target and builds it twice, each a fresh import, and compares **geometry fingerprints**: a sha256 over `describe(built)`, a canonical description of every solid (part path, volume, bounds, and each face's surface type, area, centroid, planar normal and tag paths), with every float rounded to 1e-6. If either build fails with an error (an unsuppressed error stopped it, so it made no geometry), its own diagnostics are returned; failing checks and warnings do not stop the comparison. If the fingerprints match, the build is deterministic. If they differ, the two descriptions are compared again with a tolerance (`abs(a - b) <= 1e-6 * max(1, |a|)` per float), so values that merely straddle a rounding boundary are not a false alarm. Only a difference beyond it is a `nondeterministic-build` error, at the part's source, naming the first differing entry (e.g. `volume differs between two builds (1500.2 vs 1612.9)`). This check also runs in aicad's own CI over the example parts.

### 5.5 Error translation

Kernel exceptions are caught at the feature boundary. They are rewritten to point at the part path and user source line, with a plain-language cause where one can be determined.

Kernel ops raise `KernelOpError` with a diagnostic `code`: `feature-failed` (the kernel could not do it, or returned an invalid solid while reporting success), `no-effect` (the op ran but changed nothing), or `not-planar` (a placement, hole or mate reference resolved to a curved face where a flat one is needed). Every OCCT call inside an op, including history queries made after building, is covered. Raw OCCT exceptions never escape an op.

**Plain-language causes** (`aicad.kernel.explain`, milestone 1c). When an op fails, heuristics look at the input geometry for the likely reason and append it to the message; the diagnostic also carries it as `cause`. They name faces by their most specific tag and lengths with units, and they never raise (an explainer that fails gives no cause, and the message is unchanged):
- fillet: an adjacent face narrower than the radius (`fillet r=5mm failed: adjacent face plate.left is only 3mm wide`);
- shell: walls that leave no cavity, or an earlier fillet thinner than the wall;
- cut or fuse with no effect: the tool's and the body's bounds (the tool does not reach the body, or lies inside it).

**Debug.** Raw kernel tracebacks are only shown on request: `build(..., debug=True)`, `build_file(..., debug=True)` and a worker request with `"debug": true` (the CLI's `--debug`, in 1d) give each error diagnostic made from an exception a `detail`, its formatted exception chain. When OCCT itself raised (a `Standard_Failure` inside an op), that raw kernel exception is in the chain. When a builder merely reported it was not done (`IsDone()` false, the common case, as for the too-large fillet), OCCT raised nothing, so the `KernelOpError` records the builder and its status (`builder_status`), and the detail starts with it: `OCCT: BRepFilletAPI_MakeFillet: IsDone()=False, NbFaultyContours()=4, faulty contours [1, 2, 3, 4]` (a fillet's faulty contours; their `StripeStatus` is not asked, because that query can segfault inside OCCT; a chamfer's builder reports `BRepFilletAPI_MakeChamfer: IsDone()=False`). The text form prints it under the row, indented. Without debug, `detail` is absent from `to_dict()` and the text form is unchanged.

### 5.6 Crash isolation

OpenCascade can crash the whole process (a segfault was observed while fuzzing in milestone 1a). The warm MCP server must therefore never evaluate geometry in its own process. The CLI can run in-process, since a crash there only ends that one command.

*As built in milestone 1c:* `aicad.client.WorkerClient` (pure Python: it never imports OCP or the kernel) runs builds in a `python -m aicad.worker` subprocess, started lazily on the first request and reused.
- **Protocol:** JSON lines, schema 1. Every reply carries `"schema": 1`, and every reply to a request its `"id"`. A request is `{"id": n, "action": name, "cwd": str | null, ...params}`: `name` is one of the actions of §6, and `cwd` (the client's working directory; any action) is where the worker changes to first.
  - `{"schema": 1, "ready": true, "pid": P}` once, at start.
  - `{"schema": 1, "id": n, "pong": true, "pid": P}` for a `ping`.
  - `{"schema": 1, "id": n, "progress": {"stage": "record"|"evaluate"|"lint"|"checks", "part": path, "feature": path, "source": "/abs/file.py:LINE" | null}}` while a build runs; `feature` only while evaluating a feature. After the build, an action other than `build` sends `{"stage": "act", "action": name, "part": <root path>, "source": null}` before it acts.
  - `{"schema": 1, "id": n, "result": BuildResult.to_dict() (§4.3), "text": str, "cache": {"dir": str | null, "entries": int, "memory_bytes": int}, "action": <output>}` to end an action that builds; `text` is the text form relative to the project root, and `build` has no `action`.
  - `{"schema": 1, "id": n, "action": <output>}` to end `test` or `catalog`.
  - `{"schema": 1, "id": n | null, "error": {"type": str, "code": "worker-error", "message": str, "traceback": str | null}}` for a request that cannot be served, and the worker carries on: a malformed one (bad JSON, an unknown action, a missing param, a param of the wrong type such as `overrides` that is not an object, a param the action does not take) has `type` `WorkerError`, a message naming the field and no traceback; an aicad bug has the exception's type and its traceback. The client raises either as a `WorkerError`.
  - A reply the worker never sent (a crash, exit, timeout or cancel) is made by the client in the shape of a `result` reply, with `"cache": null` in both places and `"action": null` (except for `build`).
- **Actions** (`aicad.actions.ACTIONS`, *milestone 1d*): a table of `name -> Action(fn, params, needs_build)`. `Worker.handle` is a lookup in it, and the params schema is checked in one place (`aicad.actions.validate`). Every `needs_build` action runs `build_file` (normally a cache hit) and then acts on that `BuildResult` in the same request, so it always sees the file as it is now: edit a part and `measure` it through the same client, and the new geometry is measured. An action's output carries `"schema": 1`; a user's mistake (an `AicadError` with a non-internal code: a bad expression, an unknown view, a build with nothing to render) is always an output `{"schema": 1, ..., "error": {"code", "message"}}`, never an error reply. PNGs are base64 strings in the JSON; exported files are written to disk and their absolute paths returned. `WorkerClient.call(action, **params)` is the client's generic entry point, and `build()`, `inspect()`, `measure()`, `query()`, `render()`, `export()`, `catalog()`, `test()` and `ping()` are thin wrappers.
- **Cancellation:** `WorkerClient.cancel()` may be called from any thread while a request is in flight. It marks the request cancelled and kills the worker; the in-flight call then sees the worker's stdout close and returns a result with one `cancelled` error ("the request was cancelled; the worker was restarted"), named like a crash by the last progress line. It returns True, and then that request always ends `cancelled`, even if the worker's reply arrived as it was killed: the request ends atomically with `cancel()` seeing it in flight. `cancel()` restarts the worker **lazily**: the next request starts a new one, and a killed worker is never reused. It is a no-op returning False with nothing in flight, and during a cold start (while a new worker is still importing aicad, before the request is sent). Cancelling a `ping` gives the same `cancelled` result. `call()` refuses an `id` or `action` among its params (`WorkerError`), since the client sets both.
- **Isolation:** the protocol runs on private duplicates of stdin and stdout; fd 1 and `sys.stdout` point at stderr and fd 0 at `/dev/null`, so user code can neither write into nor read from it. `sys.exit()` in user code is a `user-code-error`, never the end of the worker. `faulthandler` dumps a crashing worker's Python stack to stderr.
- **Stages:** each progress line names what the worker is doing: `record` once as a part starts its `build()` (not again when a nested record returns to its parent, so a crash in the rest of the parent's `build()` names the last child to start recording), `evaluate` before each part's body and before each feature, `lint` once for the tree, and `checks` before each part's `checks()`. Before the first line the worker is loading the part file. A crash, exit or timeout is worded by the last stage reported: "while running build() of lid", "while evaluating lid.round", "while linting enclosure", "while running checks() of lid", "while loading parts/lid.py". Its path is the last feature (or part) reported, else the target, at that line's source.
- **`kernel-crash`:** if the worker dies of a signal mid-request, the reply is a result with one error naming it (`SIGSEGV`, or any other; `signal N` for one without a name). Only while evaluating does it blame OpenCascade and suggest other dimensions ("OpenCascade crashed while evaluating lid.round (SIGSEGV); the worker was restarted. Try different dimensions for this feature."); in another stage it says the worker crashed and points at native code that stage calls. The next request starts a new worker.
- **`worker-exit`:** if the worker exits without a signal (exit code ≥ 0), the error says so and points at user code, not OpenCascade: "the build worker exited (exit code 3) while running build() of lid; this usually means os._exit() or a native library abort in user code".
- **`kernel-timeout`:** if a request takes longer than the client's `timeout` (120s by default), the worker is killed and the reply is a `kernel-timeout` error, named the same way. Only a timeout while evaluating suggests other dimensions; in another stage it suggests looking for a loop or a slow call there.
- The worker keeps one `BuildCache` for its lifetime (§5.3); its disk directory follows each request's project root. A target with no `project.toml` above it is cached in memory only, so no `.aicad/` appears next to loose files.
- The known OCCT segfault runs with the suite (marker `crash`): on macOS the worker routes fatal signals to a plain exit with the signal's number (`aicad.worker.quiet_fatal_signals`), so a crash leaves no crash report or dialog, and the client reads that exit code as the signal (`aicad.client.worker_returncode`; a part calling `os._exit(11)` itself would read as SIGSEGV). The crash path is also tested by killing the worker mid-build.

## 6. IDE surface (CLI + MCP)

Each MCP tool has a matching CLI command (`aicad <action>`). The CLI writes images to `out/`; MCP returns them inline and writes them to `out/` too.

As built in milestone 1d, the tools and commands are:

| Tool / command | Returns |
|---|---|
| `build(file, overrides?)` | a short part tree (as far as recording got, on failure too), diagnostics and check results. No images. |
| `test(dir?, determinism?)` | every `parts/*.py` main part's build; a helper module with no part is skipped; the CLI exits 1 on any failure (CI-friendly) |
| `inspect(file, path?)` | the part tree with params and their values, each part's process and material (and where each comes from), ports and features with source lines; or the part, feature, port or face at `path` |
| `measure(file, expr)` | a value with units and where it was measured: `enclosure.lid.volume`, `enclosure.case.standoff1.top.center`, `distance(a.bottom, b.top)`, `angle(a, b)`, `bbox(x)`, `mass(x)` (per part material, §4.4); a bare part path also gives its process and material |
| `query(file, selector, render?)` | the faces a selector (`faces(enclosure.lid, normal=-z)`) matches, with their tags; with `render`, a highlighted picture |
| `render(file, part?, views?, section?, highlight?, labels?, flip?)` | PNGs (default views: iso, front, top), diagnostics highlightable, optional numbered face labels with a legend, and section cuts |
| `export(file, format, part?, out?)` | STL, 3MF or STEP files under `out/`; refused (`export-blocked`) while any unsuppressed `error` remains |
| `catalog(query)` | hardware dimensions and the hole sizes to model under the project's profile; `lookup()` also matches aliases (`nut`, `screw`, `bolt`, `insert`, `heat-set`, `bearing`) |

**Schema 1 at a glance** (the detail follows; §4.3 has the build result, §5.6 the worker's messages). Every structured reply carries `"schema": 1`:
```
build        {"schema": 1, "ok", "diagnostics", "checks", "cache", "tree", "profile"} (+ "build" over MCP)
action       {"schema": 1, <the action's keys>, "build": {"ok", "errors", "warnings", "failed_checks"}}
action error {"schema": 1, "error": {"code", "message", "column"?}, "build"}
no answer    {"schema": 1, "error": {"code", "message"}, "build"}   kernel-crash, kernel-timeout, worker-exit,
                                                                     cancelled, worker-error
test         {"schema": 1, "root", "ok", "parts": [...], "skipped": [...]}
```

**As served by the worker** (`aicad.actions`, milestone 1d; §5.6 has the protocol). The actions marked *builds* take `target`, `overrides`, `root` and `debug`, build first and reply `{"schema": 1, "result", "text", "cache", "action": <output>}`; the others reply `{"schema": 1, "action": <output>}`. Every output carries `"schema": 1`, and a user's mistake is an output `{"schema": 1, ..., "error": {"code", "message"}}`.

| Action | Params | Output |
|---|---|---|
| `build` (builds) | | none: the reply is the build |
| `test` | `dir`, `debug?`, `determinism?` | `{"root", "ok", "parts": [{"target", "file", "ok", "result", "text", "determinism"?}], "skipped": [target]}`: every `parts/*.py` main part built; helper modules (no part defined) skipped; an ambiguous file is its `ambiguous-part` error (`aicad.actions.run_tests`, which the CLI reuses) |
| `inspect` (builds) | `path?` (full, or relative to the root) | `{"path", "kind": "part"\|"feature"\|"port"\|"ref", "node"}`: the part tree (`aicad.tree.part_tree`) or the node at `path`; works on a failed build's partial tree. When the build evaluated, a feature's node adds `"faces": [{"role", "path", "faces" (count), "n"?, "curved"?, "note"?}]` (its roles, then its derived refs) and a face ref's adds `"faces"` (count) and, when it has a nominal frame or is one planar face, `"frame": {"origin": [quantities], "n", "u", "v"}` (the nominal frame, §5.2); a ref with no face has a `note` saying why (§5.2, "Deleted") |
| `measure` (builds) | `expr` | `{"expr", "value", "location"?}` (`aicad.kernel.measure_expr`) |
| `query` (builds) | `selector`, `render?`, `view?` (`iso`), `size?` (`[800, 600]`) | `{"selector", "faces": [...], "png"?}` (`aicad.kernel.query`), `png` base64 |
| `render` (builds) | `part?` (full, or relative to the root), `views?` (`["iso", "front", "top"]`), `size?`, `highlight?`, `labels?`, `section?` | `{"views": [{"view", "width", "height", "png", "markers", "legend"}]}`, `png` base64 |
| `export` (builds) | `format` (`stl`, `3mf`, `step`), `part?`, `out_dir?` (default `<root>/out`) | `{"format", "files": [{"path", "bytes", "format", "part"}], ...}` (`aicad.kernel.export`); paths absolute |
| `catalog` | `query`, `root?` | `{"query", "items": [...]}`: each item's dimensions as quantities, plus a bolt's `clearance` per fit and a bearing's housing `fit` per mode under the project's profile |
| `ping` | | `{"pong", "pid"}`, flat in the reply |

**The CLI** (`aicad.cli`, console script `aicad`; milestone 1d) runs these actions in-process through `aicad.actions` (`validate`, then `build_file`, then `run`), building through the project's disk cache as the worker does. Commands and arguments:

| Command | Arguments | Text output |
|---|---|---|
| `aicad build TARGET` | | a short part tree (a line per part: path, params with values, port count, `[incomplete]` where its `build()` stopped; shown on failure too, as far as recording got), then the text form (§4.3) |
| `aicad inspect TARGET [PATH]` | | the part tree with params, each part's process and material (`process fdm (own)  material petg 1.27g/cm³ (inherited from enclosure)`), ports (`port a.top -> a.floor.top`) and features, each with its source line; or the feature, port or face ref at `PATH`. A feature lists each role's face, then its derived faces (a shell's `inner[...]`, a fillet's or chamfer's `face[a, b]`), with the direction each points (`face a.foot.top  n -z`), or why it has none (consumed, or `never produced (through holes have no bottom)`); a face ref with a nominal frame shows it however many faces it now is (`2 faces`, then the frame); a face ref gives its frame (`frame  origin (0, 120, 18)mm  n +z  u +x  v +y`, §5.2): an axis-aligned direction as a signed axis, any other as a rounded vector |
| `aicad measure TARGET EXPR` | | `EXPR = 4800mm³  at (0, 0, 1)`; a bad expression gets a caret under its column |
| `aicad query TARGET SELECTOR` | `--render`, `--view`, `--size WxH`, `--out DIR` | `SELECTOR: N faces`, a line per face (part, index, type, area, center, normal, tags); `--render` writes `<out>/<root>-query-<view>.png` |
| `aicad render TARGET` | `--views iso,top`, `--part`, `--size WxH`, `--highlight PATH` (repeatable), `--labels`, `--section PLANE[:OFFSET]`, `--flip`, `--out DIR` | a line per view (`iso  800x600  /abs/out/enclosure-iso.png`), with the numbered legend under it when labelled |
| `aicad export TARGET --format stl\|3mf\|step` | `--part`, `--out DIR` | `wrote /abs/out/enclosure.stl  27484 bytes`, then triangles, warnings, failed checks |
| `aicad catalog QUERY` | `--root` | a line per item: dimensions, then clearance or fit sizes under the project's profile |
| `aicad test [DIR]` | `--determinism` | a line per `parts/*.py` (`parts/a.py  ok — 2 checks passed`; a failed file's rows indented under it; `skipped (no part)` for a helper module), then the total (`FAILED — 1 of 3 parts failed, 1 skipped`) |
| `aicad mcp serve --stdio` | | the MCP server; without the `mcp` extra it says how to install it and exits 2 |

The commands that build also take `--override KEY=VALUE` (`-o`, repeatable), `--root DIR` (a relative `TARGET` is relative to it, else to the working directory), `--debug` and `--json`; `test` takes `--debug` and `--json`, and `DIR` defaults to the working directory's project. `--json` prints the structured reply on one line: `BuildResult.to_dict()` for `build`, the action's output for the others, with each PNG's base64 replaced by the absolute `path` it was written to. For a command that builds (all but `build`, `catalog` and `test`), the output also carries the `build` block next to it, `{"ok", "errors", "warnings", "failed_checks"}` (counts; allowed diagnostics are not counted), so an action that succeeds on a failed build never reads as success. PNGs and exports go to `<root>/out/` (or `--out DIR`) and their absolute paths are printed. Sources in the text form are relative to the project root. When a non-`build` action's build is not ok, the build's text form follows the action's output. Exit codes: 0 ok; 1 when the build has errors or failed checks, or the action returns an `error` (printed `error: <code>: <message>`); 2 for bad usage (an unknown command or flag, a malformed `KEY=VALUE`, `WxH` or section) or a missing `mcp` extra.

**The MCP server** (`aicad.mcp_server`, `aicad mcp serve --stdio`; the `aicad[mcp]` extra, the official `mcp` SDK; milestone 1d) serves one tool per action. The server process owns one `WorkerClient` and never imports OCP or the kernel. The tools that build take `file` (relative to `root` if given, else to the server's working directory; `:Class` allowed), `overrides?` (`{"wall": "3mm"}`), `root?` and `debug?`, plus:

| Tool | Params | Annotations |
|---|---|---|
| `build` | | read-only |
| `inspect` | `path?` | read-only |
| `measure` | `expr` | read-only |
| `query` | `selector`, `render?`, `view?` (`iso`), `size?` (`[w, h]`), `out?` | read-only (with `render`, it writes one idempotent preview PNG under `out/`) |
| `render` | `views?` (`["iso", "front", "top"]`), `part?`, `size?`, `highlight?` (list), `labels?`, `section?` (`PLANE[:OFFSET]`), `flip?`, `out?` | writes files (not read-only, not destructive, idempotent) |
| `export` | `format` (`stl`, `3mf`, `step`), `part?`, `out?` | writes files |
| `catalog` | `query`, `root?` (default: the server's working directory) | read-only |
| `test` | `dir?` (default: the working directory's project), `determinism?`, `debug?` | read-only |

The schemas enumerate `format` (`stl`, `3mf`, `step`), `view` and `views` (`iso`, `front`, `back`, `left`, `right`, `top`, `bottom`), and bound `size` to two integers of 16 to 8192 pixels, so the SDK refuses those before the server runs (`isError`).

Each reply is a `CallToolResult` whose text content is the CLI's text form (the formatters live in `aicad.replies`, shared with the CLI) and whose structured content is the CLI's `--json` payload; for a building tool it always carries the `build` block (`build` too: `BuildResult.to_dict()` plus `build`). When the build is not ok, the text starts with a one-line status (`build FAILED — 1 error, 0 checks passed`) and ends with the build's text form. `render`, and `query` with `render`, return one PNG `ImageContent` per view and also write it to `<root>/out/` (or `out`), with its path in the structured content; `export` returns absolute paths. `isError` is set for an invalid request or an aicad-internal failure, and only then. A request is invalid when its code is on the allowlist `bad-expression`, `bad-query`, `unknown-path`, `bad-render-args`, `bad-export-args`, `bad-target` (no such file, class or part; a build's `bad-target` counts only when nothing loaded, i.e. no tree, since one raised by the part's own code is the model's failure) and `bad-request` (a malformed param); when the build reports `bad-override`, `unknown-param`, or `unit-mismatch` naming one of the request's `overrides` keys; or when a write fails (`export-failed`) under an `out` the request gave. An aicad-internal failure is `worker-error` (the worker would not start, or an aicad bug): the reply is shaped like a crash's, with the `build` block (`ok` false), and for `build` a `BuildResult`-shaped result with that one error. Everything else is a normal result with `isError` false: a failed build or failed checks, `needs-body` and `not-measurable` (an action on a failed build), `export-blocked`, `export-failed` under the default `out/`, and a worker that never answered (`kernel-crash`, `kernel-timeout`, `worker-exit`, `cancelled`: `{"schema": 1, "error": {"code", "message"}, "build"}`). Nothing raises out of the server. Requests run one at a time; when the client cancels one, the handler calls `WorkerClient.cancel()`, which kills the worker, and the next request starts a new one. A request cancelled before its call is in flight (its thread not yet started, or waiting its turn) is only marked, and skips the call; while the worker is starting, a helper thread retries `cancel()` until the call is in flight or has ended, and never outlives the request. Logs go to stderr; stdout carries only the protocol. With `AICAD_MCP_DEBUG=1` an extra `aicad_debug` tool reports the server's pid, its worker's pid and whether OCP or the kernel is loaded in the server process.

Replies follow schema 1: every structured reply carries `"schema": 1`; results are `BuildResult.to_dict()` (§4.3) and the worker's messages are listed in §5.6. Quantities are `{"value", "unit"}` and limits `{"op", "value"}`; sources are absolute in structured output and relative to the project root in the text form.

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

**Library** (as built through milestone 1d):
```
aicad/
  core/            Part, params and units, the v1 features, the feature graph   (pure Python)
  refs/            face tags, tag tables, face sets                                (pure Python)
  catalog/         hardware data; clearance(), insert_hole(), fit(), lookup()      (pure Python)
  kernel/          the only package importing OCP: evaluate, ops, lints, checks,
                   explain, measure, query, render, export, serialize, fingerprint
  diagnostics.py   Diagnostic, the code lists, the text form                       (pure Python)
  checks.py        the check declarations (min_wall, fits, ...)                    (pure Python)
  profile.py       the project profile and project.toml                            (pure Python)
  process.py       processes, their lints and settings; materials; per-part resolution (pure Python)
  measure_parse.py, paths.py, tree.py   measure expressions, dotted paths, the part tree (pure Python)
  _build.py        aicad.build()
  project.py       loading part files, overrides, build_file()
  cache.py, determinism.py
  worker.py        the build worker; client.py (pure) talks to it
  actions.py       the actions the worker and the CLI serve
  replies.py       the text forms the CLI and MCP share                            (pure Python)
  cli.py           the aicad command
  mcp_server.py    aicad mcp serve --stdio                                          (pure Python)
```

## 8. Testing strategy (for aicad itself)

1. **Unit tests:** units, params, the catalog, and feature-graph construction. Pure Python and fast.
2. **Geometry tests:** build example parts and assert volume, bounding box, and face/edge counts within a tolerance.
3. **Reference-stability tests:** vary upstream params and assert that tagged references still resolve to the same semantic faces. Cover split, merge, and delete cases through booleans, fillets, and shells.
4. **Diagnostic fixtures:** for every diagnostic code, one part that triggers it and one that doesn't.
5. **AI evals:** a task suite run by Claude through the MCP server.
   - **Generation tasks:** e.g. a wall hook rated for 2kg, a hinged box, and later a Raspberry Pi 4 case.
   - **Modification tasks** (weighted more heavily, since they test parametric stability): start from an existing, passing project and apply a change. For example, "add a 40mm fan mount without moving the mounting holes", "switch all fasteners from M3 to M4", or "make the walls 2.4mm thick and keep the PCB fit".
   - **Metrics:**
     - success, meaning all tests green plus a successful export
     - the number of build/render iterations
     - **regression rate:** how often an edit breaks a diagnostic or test that previously passed. Tracked per edit across the run.
6. **Front-end parity:** CLI and MCP results for the same action produce identical core results.
7. **Property-based fuzzing (Hypothesis):** random sequences of ops at random sizes, checking after every step that the solid is valid, every face is tagged, no tag moves to another plane, and volume changes in the expected direction. A step may fail cleanly with `KernelOpError`, but nothing else. The normal suite runs a small derandomized profile. A long `fuzz` profile runs on demand, with `AICAD_FUZZ_TRACE=1` to log each program so a crash can be reproduced. Every minimized failure becomes a named regression case.

## 9. Decisions on the open questions

- **Render backend: settled in milestone 1d** (`aicad.kernel.render`). OCCT tessellation (`BRepMesh_IncrementalMesh`, on a copy of each shape) plus a vectorised numpy z-buffer rasteriser, with Pillow writing the PNG. There is no VTK, OpenGL, GPU or display. The rejected option was offscreen VTK: a large dependency, and headless GL is fragile inside a worker process. The rasteriser is small, runs anywhere the worker does, and is byte-reproducible (serial meshing, a fixed order everywhere, z-buffer ties to the lower triangle, no PNG timestamp), so renders can be compared in tests. The cost is the lack of anti-aliasing, and a picture that is functional rather than pretty: flat Lambert shading, visible BRep edges, outlines, and hatched section faces. That is enough for an AI checking geometry.

## 10. Scope and milestones

Build a thin vertical slice first to prove the model feels right. Only then widen the geometry and the catalog.

**Milestone 0: reference-tracking spike.** Tag faces on Box and Cylinder, carry the tags through a boolean cut, Fillet, and Shell, and resolve `FaceSet`s. Nothing is built on top of this until the exit criteria below pass.

Exit criteria (all must pass):

| # | Scenario | Must be true |
|---|---|---|
| 1 | Survive a cut: a box with a hole through `top` | `base.top` resolves to exactly 1 face (now with a hole in it), and `hole.side` (the hole wall — the cutting cylinder's side face) resolves |
| 2 | Split: a slot cut all the way across `top` | `base.top` resolves to 2 faces; `.one()` raises `reference-cardinality` naming the slot |
| 3 | Merge: two boxes unioned flush | the coplanar tops merge into one face carrying both tags |
| 4 | Delete: a cut that removes all of `top` | `base.top` is empty; the error names the consuming cut feature |
| 5 | Fillet on the `top` edges | `top` is still 1 face; the new faces are tagged `fillet.faces`; the side faces keep their tags |
| 6 | Shell open at `top` | inner faces are tagged (e.g. `shell.inner.bottom`); `top` is reported as consumed by the shell |
| 7 | Parameter sweep: scenarios 1–6 across ~20 randomized dimension sets each | every reference resolves identically, with zero silent retargets |

**Fallback / kill criterion:** if OpenCascade's modification history is unreliable for Fillet or Shell, fall back to geometric matching (normal, position, adjacency) for the affected cases. If more than a few edge cases need the fallback, stop and reassess the reference design before starting milestone 1.

**Milestone 0 result: GO** (2026-09-26, see `docs/milestone-0-results.md`). It was proven for each operation on its own, on boxes. Testing chained operations is carried into milestone 1a.

**Milestone 1: the vertical slice (v1).**
- **Geometry:** Box, Cylinder, Holes, Fillet, Shell. Fillet and Shell are included on purpose, because they stress the reference tracking.
- **Model:** `Part`, unit-aware params, the feature graph, ports, `mate`, and encapsulation.
- **Feedback:** all the diagnostics in §4.2, the part-test helpers, and the structured results.
- **Actions:** `build`, `test`, `inspect`, `measure`, `query`, `render`, `export` (STL, 3MF, STEP). `catalog` is also included.
- **Catalog:** M3/M4/M5 bolts, nuts, and clearance holes; M3/M4 heat-set inserts; one bearing (608); simple fit rules (clearance / close / press).
- **Front-ends:** the CLI and `aicad mcp serve --stdio`.
- **Evals:** the wall hook, the hinged box, and at least two modification tasks.

Milestone 1 is built as five sub-milestones, each with its own plan. Each one produces working, tested software:

| | Scope | Delivers |
|---|---|---|
| **1a Core model** | structured tags (§5.2), `Part` + unit-aware params, the feature graph and its evaluation, the `Holes` feature, ports + `mate`, encapsulation, chained-operation tests, milestone 0 carry-overs | parts buildable and testable from Python |
| **1b Feedback** | **first:** one error base for everything the AI sees (`code`, path, source line, measured/expected; reference errors name the feature that *used* the ref; no stray built-in exceptions). **Early:** nested assemblies (port forwarding, mating a child to the parent's own port). Then the §4.2 diagnostics, part-test helpers, structured results (§4.3), the printer profile, the catalog | `build` feedback as data |
| **1c Engine** | the pipeline (§5.1), caching (§5.3), determinism (§5.4), error translation to source lines (§5.5), crash isolation in a worker process (§5.6) | fast, incremental, deterministic, crash-safe builds |
| **1d IDE surface** | the CLI + MCP server: build, test, inspect, measure, query, render, export, catalog | the AI-facing tools |
| **1e Evals** | the generation and modification tasks, and the metrics in §8.5 | evidence it works for an AI |

**Milestone 0 carry-overs into 1a** (from the final review):
- chained-operation invariant tests (every face tagged, volume changes in the right direction, no tag moves to a face with a different normal or location)
- dedupe faces and edges by `IsSame`, not raw `hash()`
- remove the double boolean build in `_shape_or_raise`
- `TagTable.advance()` must re-attribute tags that reappear after being consumed
- validate the `UnifySameDomain` result
- reject duplicate feature identities on `union()`

**Milestone 1a carry-overs** (from the 1a reviews; 1a merged 2026-09-27):
- **Into 1b's error base:**
  - a non-positive size must use its own code (e.g. `invalid-size`), not `unit-mismatch`
  - single-solid errors should say what happened ("does not touch the body", "splits the body into N pieces") and map to `invalid-solid`
  - an empty-set reference error should say "expected ≥1"
- **Into 1b tests:**
  - a rotation test for `moved()` frames (`u`)
  - a chained-mate twist test
  - strengthen the fuzz frame invariant: every surviving frame must lie in its face's plane
  - mark derived tags explicitly rather than "no frame ⇒ derived"
  - use `annotationlib` FORWARDREF for `TYPE_CHECKING`-only annotations on Python 3.14, or correct the docstring
- **Into 1c** (all done in 1c):
  - ~~freeze features after `record()` (cache-key integrity)~~ done: `frozen-feature`, and recorded parts are frozen too (`frozen-part`)
  - ~~prune `frames`, keeping only live tags and not tool-primitive tags, when serializing~~ done
  - ~~a cache round-trip test must assert that frames are equal~~ done
  - ~~accept any negative signal code in the segfault pin (other operating systems)~~ done: the crash tests accept any fatal signal, and a non-crash test kills the worker to cover the path

**Milestone 1b carry-overs** (from the 1b final review):
- **Into 1c** (done in 1c, except the one moved to 1d):
  - ~~tag tie-breaking and `last_change` depth~~ done: ties broken by tag structure, never `id()`; `TagTable.history` keeps every cause (§5.2)
  - ~~an explicit derived-tag flag~~ done: `ops.DERIVED_ROLES`, keyed by op (§5.2)
  - ~~lazy imports in `aicad/__init__` for the worker split~~ done (PEP 562)
  - ~~an `unused-allow` diagnostic~~ done (§4.2)
  - ~~blind holes (`Holes(depth=)`)~~ done (§5.2)
  - ~~the plain-language kernel causes of §5.5~~ done, with `debug` (§5.5)
  - ~~finer codes than `model-error`~~ done (§4.2)
  - ~~nominal frames for shell inner faces~~ done (§5.2): moving one standoff on a shelled floor no longer moves another
  - `fits`' coplanar-contact rule relies on OCCT's closest-point solutions: a face touching `x` both in the mate plane and elsewhere counts only if OCCT reports a point in the other region. *Not done in 1c: moved into 1d, then into 1e (below).*
  - ~~rebuilding the same Part instance under a different profile re-records it in place~~ done: `build()` records a fresh copy (§5.3)
- **Into 1d** (all done in 1d):
  - ~~structured `{value, unit}` for `measured`/`expected`~~ done (§4.3)
  - ~~a public `measure` API~~ done: `aicad.kernel.measure_expr.measure` and the `measure` action (§6)
  - ~~tuning wordy messages that name several tags~~ done: the most specific tag plus `(+N)` (§4.3)
  - ~~`lookup("nut")`~~ done: `lookup()` matches aliases (§6)
  - ~~a less noisy `Bolt` repr~~ done: `Bolt(M3)`
  - ~~the example should use `build()`, the catalog and `checks()`~~ done: `examples/wall_bracket.py`, plus the `examples/enclosure/` project

**Milestone 1c: done** (2026-09-27). The pipeline, caching, determinism, error translation and crash isolation are built as §5.1–5.6 describe.

**Milestone 1c carry-overs** (from the 1c reviews):
- **Into 1d:**
  - `fits`' coplanar-contact rule (carried over from 1b, above). *Not done in 1d: moved into 1e.*
  - ~~the CLI surface for 1c's engine: `aicad test --determinism` over `check_determinism`, `--debug` over `debug=True`, and the MCP server on `WorkerClient`~~ done (§6)
  - the determinism tolerance compares faces in `describe()` order, which is sorted by rounded values: two faces whose rounded sort keys swap between builds would still be reported. Match faces by tag before comparing if this shows up. *Not done in 1d (it has not shown up): moved into 1e.*
  - ~~the cache keys values by `repr()` and cannot see dynamic loading it cannot parse (§5.3 "Not keyed"); consider a canonical value encoding for params, and an `uncacheable-part` note when a key input has a default `object.__repr__`~~ done: params, external state and class data are keyed as plain data by value, and anything else is `uncacheable-part` (§5.3). Dynamic loading the AST scan cannot see is still not keyed (§5.3 "Not keyed")

**1c carry-overs into 1d** (from the 1c final review; all done in 1d):
- ~~**builder status in the debug detail:** a not-done builder raises no OCCT exception, so `detail` shows only aicad frames (§5.5). Record the builder and its status (e.g. `BRepFilletAPI_MakeFillet: IsDone() false`, the fillet's `StripeStatus`) in the `KernelOpError` so the detail says what OCCT reported.~~ done (§5.5)
- ~~**key only on the profile fields read while recording:** the key includes a dump of the whole profile, so a change to a field only the lints read (e.g. `max_overhang`) throws away every cached body. Record which profile fields a part's recording read (catalog helpers such as `clearance()`), and key on those alone; lints and checks re-run on every build anyway.~~ done (§5.3)
- ~~**the source-path display convention:** the text form shows sources relative to the working directory in-process and relative to the project root in the worker (`format_result(root=...)`), so the same build reads differently in the CLI and over MCP. Pick one (the project root) and use it everywhere, keeping absolute paths in `to_dict()`.~~ done: the project root everywhere (§4.3)
- ~~**a part overwriting its own overridden param:** if a part's own `build()` reassigns a param that was overridden (e.g. `self.thickness = 4*mm`), the override is lost silently while still counting as used. Forcing the override would break legitimate clamping (`self.t = max(self.t, 1*mm)`), so emit an info row instead (e.g. `override-overwritten`: "lid.thickness: override 10mm replaced by build() (4mm)"), by running the `_overridden` check also when the part is recording itself.~~ done: `override-overwritten` (§4.2)
- ~~**progress lines when a nested record returns:** these add extra lines to the protocol. Settle them when fixing the reply schema.~~ done: each part reports `record` once (§5.6)
- ~~**the 1d recommendations for the worker and MCP layer:**~~ all done (§5.6, §6):
  - a worker action registry (one table of actions and their request validation) instead of the `if`/`elif` in `Worker.handle`, so `test`, `inspect`, `measure`, `render` and `export` are added the same way;
  - build-then-act: every action other than `build` runs on the result of a build in the same request, so it never sees a stale tree;
  - a short part tree (paths, params, ports) that survives failures: returned even when the build stops, as far as recording got, so the AI can still navigate;
  - a dotted-path to ref/measure API: resolve `enclosure.lid.plate.top` from the MCP side to a face set and measurements, without Python;
  - cancellation: a request can be cancelled (the worker is killed and restarted, as for a timeout) when the AI moves on;
  - catch `WorkerError` at the MCP layer and turn it into a structured tool error, never an exception out of the server;
  - a stable, versioned reply schema for `result`, `progress`, `cache` and `error`, documented and tested as a contract.

**Milestone 1d: done** (2026-09-27). The CLI (`aicad`) and the MCP server (`aicad mcp serve --stdio`) serve `build`, `test`, `inspect`, `measure`, `query`, `render`, `export` and `catalog` as §6 describes, on the worker of §5.6 and reply schema 1. `README.md` covers installing aicad, a DSL example, the CLI and the Claude Code setup. `examples/` has a wall bracket and an enclosure project.

**Milestone 1d carry-overs into 1e** (from the 1d reviews). 1e itself is the AI evals (§8.5); these are known gaps, none of which breaks a correct build:
- **The cache:**
  - mutable module globals are invisible to it. A module-level dict or list that a part reads, mutated between builds in the same worker, is not in the key (the key has the module's source bytes, not its state), so a stale body can be served. §5.3 lists this as unsupported; detect it, or key on the globals a recording reads.
  - `vars(profile)` (and `profile.__dict__`, `object.__getattribute__`) bypasses the profile-read recorder, so a field read that way is not keyed. It is documented as unsupported in part code (`aicad.profile`).
  - `-0.0` over-keys: floats are keyed by `repr()`, so `-0.0` and `0.0` give different keys. That is a spurious miss, never a stale hit.
  - only exact types count as plain data: a subclass of `int`, `str`, `tuple` (a `namedtuple`), `dict`, ... makes the part `uncacheable-part` (enum members aside, which are keyed), which is safe but slow.
- **Cancellation:** `WorkerClient.cancel()` is a no-op during a cold start (the worker is still starting, so nothing is in flight to kill). The MCP server's helper thread retries until the call is in flight, but a direct `WorkerClient` caller gets `False` and the request runs on.
- **`fits`:** the coplanar-contact rule still relies on OCCT's closest-point solutions (1b, above).
- **Determinism:** the tolerance still compares faces in `describe()` order (1c, above).
- **Wall thickness:** the `thin-wall` lint and `min_wall` measure only opposite flat faces, so a curved wall is invisible to them: the enclosure example's standoffs have 1.5mm walls round their insert holes, yet `min_wall` reports the thinnest wall as 2mm. A thin boss would pass unseen; measure cylinder-to-cylinder (and cylinder-to-plane) walls too.
- **Mating:** `mate()` puts face centres together with no offset, so a board is centred on one support face. The enclosure example carries a centre post for this. An offset (or a hole-pattern port) would let a board be mated by its mounting holes.
- **Values:** `Bound` is not exported from `aicad`, so a user's `check(expected=...)` stays a string; quantity arithmetic has no length × length (area) products.
- **`out` resolution:** a relative `out` is resolved against the working directory in the CLI but against `root` in MCP, so the same relative path can land in two different places depending on which surface ran it. Align them.
- **Overrides and root-relative paths:** `inspect`, `render` and `export` take a root-relative child path (`lid.thickness`), but overrides do not accept one, so a caller must know the override key differs from the path it navigates by elsewhere.
- **`cache` means two things:** in one worker reply, `result.cache` holds `{hits, misses}` (the build's own cache read) while the reply's own `cache` holds `{dir, entries, memory_bytes}` (the disk cache's state). Same name, unrelated shapes, in the same JSON object.
- **Units in `measure` vs `query` text:** the `measure` text form prints a location without units, while `query` prints it with units. Pick one.
- **Stretched error codes:** `export-failed` is used for a PNG write failure, not just an export; `needs-body` is used for "part file did not load" as well as "no body to render/export"; `not-measurable` covers both a failed build and a request mistake (e.g. the diameter of a plane). Each could use a more specific code, or a documented note on the overload.
- **Lints for the other processes** (only `fdm` has lints; §4.4). Each new process gets its own lint set and `[<process>]` settings:
  - `cnc`: internal corner radius against the tool radius (a milled inside corner cannot be sharper than the cutter), and tool access (a face the cutter cannot reach from any allowed direction).
  - `sls`: minimum wall, escape holes for the unsintered powder, and enclosed voids that would trap it.
  - further processes (laser cutting, woodworking) the same way: one `PROCESSES` entry plus its lints.
- **Disk cache garbage collection:** the disk cache has no GC, so orphaned `.aicb` entries pile up after every aicad source change (the key changes, the old entry never gets cleaned up). Add eviction (LRU, or an age/size cap).

**Later:** more primitives (sketch + extrude/revolve, chamfer variants, patterns), a wider catalog, the Pi case eval, `aicad view`, and visual diffs. Also **structural simulation from material properties**: material entries would gain a stiffness (Young's modulus) and a strength (yield or bending strength), enabling an analytic `sag()` / load check first (e.g. a shelf's deflection under a distributed load, as a simply supported beam), and FEA later. The material table has neither field yet.
