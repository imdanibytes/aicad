# aicad — AI-native parametric CAD: Design Spec

**Date:** 2026-09-26
**Status:** Draft for review. Revised 2026-09-28 for milestone 2 (placement and vocabulary): §1, §3, §4.2–4.4, §5.2, §6, §8, §10. Calls made while writing M2 down, beyond the design session's decisions, are marked *(M2 decision, confirmed 2026-09-28)* with their reason.
**Name:** `aicad` is a placeholder.

## 1. Goal

A Python DSL for 3D mechanical parts that an AI agent can write, edit, build, see, and verify on its own. It is general-purpose: it does not assume one manufacturing process. Each part declares how it is made (FDM printing, powder sintering, CNC machining, or nothing in particular) and what it is made of, so one assembly can mix a printed lid, a milled aluminium plate and a pine shelf (§3.1, §4.4). The process picks the manufacturability lints the part gets; FDM printing has the richest set today. Output is STL/3MF for printing and STEP for everything else.

The AI works on plain source files. A modeling "IDE" surface — exposed as both an MCP server and a CLI from one binary — builds those files and returns diagnostics, test results, renders, and measurements.

### What makes it AI-native

1. **Design intent as the vocabulary.** Parameters with units, hardware-aware helpers (`clearance(M3)`), named features. The AI edits intent, not raw coordinates.
2. **A tight feedback loop.** Every build returns compact, structured diagnostics and test results tied to part paths and source lines. Renders highlight failures visually.
3. **Stable semantic references (plumbing).** Faces/edges are addressed by feature + role (`self.base.top`, `self.post.end`, `self.post.side["+u"]`), not indices, so edits don't silently retarget geometry.

### Invariants (non-negotiable)

The main product risk is sliding into being "Python that makes STEP files." What makes aicad worth building is semantic intent, stable references, structured feedback, and editability by an AI. These rules protect that and must not be weakened for convenience:

1. **`build()` records a feature graph; it never computes geometry directly.** The graph is what enables incremental rebuilds, diagnostics tied to features, inspection, and AI reasoning.
2. **Strict encapsulation.** A parent uses only a child's ports and params, and places a child by its origin. There is no "just this once" access to internal faces or datums.
3. **Feedback is structured and machine-actionable.** Every diagnostic and test result follows the schema in §4.3. Raw kernel errors never reach the agent as the primary message.
4. **Perception tools are core, not extras.** `inspect`, `measure`, `query`, and `render` are how the AI perceives space. They get the same care as `build`.
5. **Builds are deterministic by contract** (§5.4).
6. **One physical piece per `Part`.** A `Part` is one body of one material made by one process; an `Assembly` has no body and only places parts. Joints position parts and never fuse them (§3.1, §3.6).
7. **No silent geometric choice.** When a reference, placement or joint has more than one valid reading, aicad stops and lists the readings (`reference-cardinality`, `ambiguous-joint`); it never picks one.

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
- A general joint solver (several port pairs solved together) and moving joints (revolute, slider): joints are rigid, one per child (§3.6)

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

### 3.1 `Part` and `Assembly`

Modeled on PyTorch's `nn.Module`. There are two node kinds, both written as classes with params and a `build()` (milestone 2; before it, a `Part` could hold both features and child parts):

- A **`Part`** is one physical piece: one body (a single valid solid), one material, one process. Its `build()` records features, datums and ports. It has no child parts.
- An **`Assembly`** has no body of its own. Its `build()` records child parts and sub-assemblies, places them (§3.3) and joints them (§3.6), and may declare datums, ports and checks. It records no body features.

| PyTorch | aicad |
|---|---|
| `nn.Module` | `Part` (a leaf with a body) or `Assembly` (a container) |
| submodules as attributes | child parts / features / datums as attributes, auto-named from the attribute name |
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
        self.upright = Box(self.width, self.wall, 30*mm).on(self.base.top, offset=(0*mm, 10*mm - self.wall/2))
        self.mounting = Holes(clearance(self.bolt), at=[(-12*mm, 0*mm), (12*mm, 0*mm)]).through(self.base.top)
        self.port("mount", self.mounting, hardware=self.bolt)  # a hole-pattern port (§3.6)
        self.port("shelf", self.upright.front)

    def checks(self):
        yield min_wall()

class Shelf(Assembly):
    def build(self):
        self.left = Bracket()
        self.right = Bracket(bolt=M4).at(600*mm, 0*mm, 0*mm)
        self.board = Plank(length=600*mm)
        joint(self.left.shelf, self.board.end_a)
```

**What an `Assembly` may do** *(M2 decision, confirmed 2026-09-28: the list is closed, so "no body" is checkable)*:
- declare params, `process` and `material` (defaults its children inherit; see below), and `checks()`;
- assign child `Part`s and `Assembly`s, singly or as patterns (§3.5);
- place a child with `.at()` or `.on()` (§3.3), or with `joint()` (§3.6); an unplaced child sits at the assembly's origin;
- record datums (`Datum.offset`, `Datum.offsets`, `Datum.frame`), built from its own origin, its own datums, or a child's port;
- declare ports: a datum or frame of its own, or a child's port forwarded (`self.port("mount", self.case.mount)`);
- `allow()` lints for itself and its descendants.

**What it may not do:** record a body feature (`Box`, `Cylinder`, `Extrude`, `Revolve`, `Loft`, `Holes`, `Fillet`, `Chamfer`, `Shell`, `Split`, `Draft`) (`assembly-feature`); cut or join across its children (model the hole in each part, aligned by a shared param or datum) *(M2 decision, confirmed 2026-09-28: a cross-part feature would edit a child's body from outside, which breaks encapsulation and the per-part cache)*; reference a child's faces, features or datums other than through ports (`encapsulation`). `fits(x, inside=self)` on an assembly is `needs-body`; `mass()` sums its parts; it has no lints of its own.

**Migrating a `Part` with children** *(M2 decision, confirmed 2026-09-28: keep old files building through one deprecation window, then make the rule strict)*. Through M2 and M1e, a `Part` that assigns a child part still builds exactly as before (its own body, if any, stays fixed; its children are placed as in 1d), and the build reports one `deprecated` warning at its class line:
- with no body features: `enclosure is a Part with child parts and no body: declare it class Enclosure(Assembly) (a Part with child parts is an error from M3)`;
- with body features too: `bracket_kit has a body and child parts: move the body into its own Part and make bracket_kit an Assembly (a Part with child parts is an error from M3)`.

Each message ends with the milestone that removes the spelling, as every `deprecated` message does (§4.2).

From M3 it is the error `part-has-children`. The examples, README and guides use `Assembly` from M2c on.

**Process and material.** A part declares how it is made and what of with two plain class attributes, `process` and `material` (both `None` by default). They are not params, so they cannot be overridden from the CLI:

```python
class Kit(Assembly):               # no process of its own: the project default applies
    def build(self):
        self.frame = Frame()       # process = "cnc", material = "aluminium_6061"
        self.lid = Lid()           # process = "fdm", material = "petg"
        self.shelf = Shelf()       # process = "none", material = "pine"
```

A part's *effective* process is its own `process`, else the nearest ancestor's, else the project default (`[project] process` in `project.toml`, §4.4), else `"none"`. The effective material resolves the same way (`[project] material`); with no material named anywhere, the part is the project's anonymous material (`[material] density`). An `Assembly` may set both; they only pass down to its parts. The processes are a closed set, `fdm`, `sls`, `cnc` and `none` (`aicad.process.PROCESSES`); no feature, child, port or param may take either name (`reserved-name`); a part naming another kind is an `unknown-process` error, and a material that is neither built in nor defined in `project.toml` is `unknown-material` (§4.2), both at the line of the class that set it, and both checked once the tree is recorded, before any geometry is built. A value that is not a string is named by its type. The effective process picks the part's lints (§4.2) and the material its density for `mass()` (§6); `inspect` and the part tree show both for every part, and whether each is inherited (§4.3).

### 3.2 Rules

- **Naming from attributes.** Assigning a feature, datum or child to `self.<name>` registers it with the stable path `<parent>.<name>`; a pattern's instances are `<parent>.<name>[i]` (§3.5). The AI never invents IDs; all diagnostics, measurements, and selectors use these paths.
- **Params** are declared as annotated class attributes with defaults. They can be overridden at construction (`Bracket(bolt=M4)`) and addressed by path (`shelf.right.wall`). Values carry units; mixing incompatible units is an error.
- **Encapsulation.** A parent may use only a child's **ports** and **params**, never its internal features, faces or datums; the one thing it knows about every child without a port is its origin, which `.at()` and `.on()` place *(M2 decision, confirmed 2026-09-28: placement needs a frame on every child, and the origin carries no geometry to leak; using a child's origin as a joint anchor or a datum base still needs `self.port("origin", self.origin)`)*. Once a child declares a port on its own origin (under any name, `origin` by convention), the parent may write `self.child.origin` where a port is expected (`joint()`, `.on()`): it means that port, so the port named `origin` needs no other spelling; without the port it is `encapsulation`, naming the declaration to add *(M2 decision, 2026-09-29, M2a Task 9)*. Violations are a diagnostic error. The other way round, values flow from parent to child **only through params**: a part's `build()` may not read `self.owner` (an `owner-read` error), so everything a part's geometry depends on is in its own cache key (§5.3).
- **Ports** are named interfaces declared with `self.port(name, ref)`: a face, a datum, a frame, or a hole pattern (§3.6), optionally with `hardware=`. A parent sees only the ports a child declares; a child re-exposes a datum as `self.port("level3", self.levels[2])`. `joint(a, b)` positions parts by connecting ports and checks compatibility.
- **Convention:** one top-level part or assembly per file; plain Python imports between files.
- `build()` records a **feature graph** and does not compute geometry directly. The engine evaluates the graph (§5).

### 3.3 Origins, datums and placement

**Origins.** Every `Part` and every `Assembly` has an origin datum, `self.origin`: a frame at (0, 0, 0) with u = +x, v = +y, n = +z in the node's own coordinates. `origin` is a reserved name. A part models its body around its own origin; an assembly places its children relative to its own origin, and its parent places it by that origin in turn. The root's origin is the world's.

**Directions** are written as strings in the node's own axes, `"+x"`, `"-x"`, `"+y"`, `"-y"`, `"+z"`, `"-z"`, the same in Python and in paths *(M2 decision, confirmed 2026-09-28: one spelling everywhere, and axis names that never mean a face's u/v; the mirrored-offset bugs of the practice parts came from frame-relative guesses)*. A general direction is a 3-tuple in the node's axes.

**Datums** are features with a frame and no geometry. They are graph nodes like any feature, in timeline order, and are the most robust reference kind: one built from params depends on no topology.
- `Datum.offset(plane, h)`: a frame parallel to `plane` (a datum, a frame port, or one planar face by its nominal frame), moved `h` along its n; u and v as `plane`'s.
- `Datum.offsets(plane, [h0, h1, …])`: a datum pattern, one datum per height, indexed like any pattern (`self.levels[2]`, §3.5).
- `Datum.frame(ref=None, at=(u, v, n), normal="+z", turn=0*deg)`: a frame whose origin is `at` in `ref`'s frame (`ref` defaults to the owner's origin), whose n is `normal` in the node's axes, and whose u and v follow the face-frame rule of §5.2 in the node's axes (v is the node's +z projected onto the plane, or +y when n is ±z; u = v × n), then turned by `turn` about n. `Datum.frame(at=(0*mm, d/2, 0*mm), normal="+y")` is the frame of a box's back face: n +y, u −x, v +z.
- `Datum.axial(axis="+z", *, at=(0*mm, 0*mm, 0*mm), turn=0*deg)` *(M2 decision, 2026-10-01, M2c Task 1: every revolve of the practice parts started from `Datum.frame(normal="-y")`, a frame only the help's table explained)*: the plane through an axis, the plane a revolve's half-section is drawn on. Its origin is `at` = (x, y, z) in the owner's origin frame; v is `axis` (one of the six direction strings, anything else `bad-feature-args`), u is radial and n = u × v. With `turn = 0`:

  | axis | u | v | n |
  |---|---|---|---|
  | `+z` | `+x` | `+z` | `-y` |
  | `-z` | `+x` | `-z` | `+y` |
  | `+x` | `+y` | `+x` | `-z` |
  | `-x` | `+y` | `-x` | `+z` |
  | `+y` | `+x` | `+y` | `+z` |
  | `-y` | `+x` | `-y` | `-z` |

  `turn` turns the plane about the axis, right-handed about v: u' = cos t·u + sin t·(v × u), n' = u' × v, v unchanged. So `Datum.axial("+z")` is `Datum.frame(normal="-y")`, and a `Revolve` (`axis="v"`) of a sketch on it turns about the z axis. The axis runs through the *placed* sketch's origin, so `.on(Datum.axial(...), offset=(du, dv))` moves the revolve axis du off the datum's axis too (a `Revolve(..., offset=-du)` puts it back). It is a `Datum.frame` whose `normal` and `turn` give that u and v by the face-frame rule (computed in pure Python), so evaluation, the cache and `inspect` treat it as one.

A datum based on a face uses that face's nominal frame (§5.2), so it is as stable as the face's frame; a datum on a derived face (no nominal frame) uses its centroid frame, and is as fragile as that. A datum can never be consumed or become empty.

**Placement.** Features, sketches and child parts are placed by one of two methods (a feature or child with neither sits on its owner's origin, as a feature does on the world XY plane today):
- `.on(ref, offset=(u, v), lift=0*mm, turn=0*deg)`: built in `ref`'s frame, `offset` along its u and v from its origin, raised `lift` along its n, turned `turn` about its n (right-handed: counterclockwise as you face the frame from the n side). `ref` is one planar face (its nominal frame), a datum, or, in an assembly, a child's port. The placed thing's own (+x, +y, +z) land on (u, v, n): a feature's `bottom`/`start` sits on the face and it grows along n. An assembly's `.on(ref)` of a child puts the child's origin frame onto `ref` the same way, frames co-directed, where a joint sets two faces against each other *(M2 decision, confirmed 2026-09-28: `.on()` means "build in this frame" for features and parts alike; facing is the joint's job)*. Existing `.on(face, offset=(u, v))` code is unchanged.
- `.at(x, y, z=0*mm, turn=0*deg)`: shorthand for `.on(self.origin, offset=(x, y), lift=z, turn=turn)` of the owner. *(M2 decision, confirmed 2026-09-28: the decision's `at=(x, y, z)` is a method, not a keyword, so every placement is one chained call that reads like `.on()` and patterns chain after it.)*

A child is placed once: by `.at()`/`.on()`, or by one joint (a second placement is `bad-joint`). A cut or add that `lift` leaves floating off the body is `invalid-solid`, as today.

### 3.4 Features: sketches and operations

Features add to, cut from, or modify the part's one body. There is no sketch constraint solver: sketches are parametric primitives with named edges.

**Sketches** are 2D regions made by the `Sketch` constructors, placed like a feature (`.on()`, `.at()`, `.at_each()`), in their placement frame's (u, v) plane and centred on its origin (a path is drawn relative to it). A sketch is a value, not a feature: it has no path, and its edges are named through the operation that sweeps them. (The name keeps them apart from the project profile of §4.4.)

| sketch | edges (keys) | notes |
|---|---|---|
| `Sketch.rect(du, dv)` | `+u`, `-u`, `+v`, `-v` | the edge at the +u side is `+u`, and so on |
| `Sketch.circle(r)` | one edge, no key | its swept face is plain `side` |
| `Sketch.slot(length, width)` | `+u`, `-u` (the round ends), `+v`, `-v` (the flats) | overall length along u; `length > width` |
| `Sketch.polygon(n, across_flats= \| across_corners=)` | `0` … `n-1` | regular; edge 0's outward normal is +u, numbered counterclockwise about n |
| `Sketch.polygon(points=[(u, v), …])` | `0` … `k-1` | edge i runs from point i to point i+1, the last closing to point 0, in the order given; the points run counterclockwise (clockwise points are `invalid-sketch`, since edges are numbered counterclockwise) |
| `Sketch.d_shape(d, across_flat)` | `arc`, `flat` | a D-shaft section; the flat faces +v, `across_flat` from the circle's far (−v) side; `0 < across_flat < d` |
| `Sketch.path(start=(u, v))` … `.close()` / `.mirror("v")` | each segment's `key=`, else its index `0` … `k-1` in the order drawn; `fillet[i]`; `mirror[<key>]` | an outline of lines, arcs and fillets, positions relative to the sketch origin (below) |

A sketch that is not one simple closed region (fewer than 3 points, self-intersecting, a zero size, a slot not longer than it is wide) is `invalid-sketch`, at the sketch's line.

**Paths** *(M2 decision, 2026-09-29, M2b Task 2b: real profiles, a rail's head and foot, a wheel's tread and flange, a knob, are outlines of lines and arcs)*. `Sketch.path(start=(u, v))` is a builder: a value, each step returning a new one. `.line_to(p)` draws a straight segment; `.arc_to(p, radius=r, ccw=True)` the minor arc (at most a half turn) of radius r, turning counterclockwise about n (`ccw=False`: clockwise), or `.arc_to(p, through=q)` the three-point arc, or `.arc_to(p, center=c)` (`centre=` is the same argument) the arc about `c` *(M2 decision, 2026-10-01, M2c Task 1: a rail crown placed by its parabolic sag put the centre 8µm off the axis, so the mirror kept two crown faces)*: its radius is the distance from the current point to `c` (zero is `invalid-sketch`), it turns counterclockwise about n (`ccw=False`: clockwise) through any sweep short of a full turn (a major arc is allowed; an end on the start is `invalid-sketch`, use `Sketch.circle`), and `p` only needs to lie on its circle: the arc ends at `c + r·(p − c)/|p − c|`, and a `p` more than 0.01mm off the circle is `invalid-sketch` naming its distance from c, the radius, and the on-circle point probably meant (`end (0, 50.45)mm is 50.45mm from the center; radius 50mm; did you mean (0, 50)mm?`) *(M2 decision, 2026-10-01, M2c final review: the first 1%-of-r allowance moved an end 0.45mm silently, and the 8µm case needs only 0.01mm; refuse rather than guess)*. Exactly one of `radius=`, `through=` and `center=` is given, else `bad-feature-args`; `.tangent_arc_to(p)` the arc tangent to the segment before; `.fillet(r)` rounds the corner at the current point, between the segment before and the one after (the closing line, or segment 0 when the path is already back at its start). `.close()` ends the outline, adding a line back to the start unless the path is there (`.close(fillet=r)` also rounds the start corner); `.mirror("v")` ends a half profile drawn from and back to the v axis (u = 0) with its mirror image across it (`"u"`: across v = 0), as for a symmetric rail or wheel section. Each segment is keyed by its `key=` (a name) or else its 0-based index in the order drawn, the closing line included; fillets are `fillet[i]` in the order given; a mirrored copy is `mirror[<key>]` (`rail.side["mirror[web]"]`, `rail.side[mirror[web]]` in a path); a fillet at the mirror line rounds across it and is not copied. An end segment that meets its image with no corner, a line square to the mirror line or an arc centred on it, is merged with it into one segment across the line that keeps the author's key (a rail's `foot` and `crown` are each one face; there is no `mirror[foot]`) *(M2 decision, 2026-09-30: the kernel's face merging after any later fuse would join the two faces, and both keys would then name the one face)*; a fillet at such a seam has no corner and is `invalid-sketch`, and so is a one-arc half centred on the line (a whole circle: use `Sketch.circle`) or an arc centred on the line turning half a circle or more. `side[key]` is the face the segment sweeps. An outline drawn clockwise is kept, with the same keys. `invalid-sketch`, each message naming the segment at fault (`path segment web_fillet: arc radius 4mm is too small for its 10mm chord (at least 5mm)`): an open outline (an unclosed builder passed to an operation, or a `mirror` whose ends are off the line), a zero-length segment, an arc radius under half its chord, a through point in line with its ends, a tangent arc straight ahead, a fillet too large for its segments or two overlapping on one, a fillet at a smooth corner, a segment folding back or meeting another (lines and arcs alike, the polygon test extended to arcs), a duplicated key; a key that is not a name is `bad-feature-args`. The geometry is resolved in pure Python (`aicad.core.sketch_path`); the kernel builds each segment as a `GC_MakeSegment` or three-point `GC_MakeArcOfCircle` edge, joined by `BRepBuilderAPI_MakeWire`, each key kept through the builder's `Edge()` copy as for every sketch, never matched by geometry. A path has no closed-form inradius: a taper closes it at the first event of its mitred inward offset (§5.5, M2b Task 2 fix round 1), which for a convex arc or fillet of radius r is r; the cause then names it (`taper 2deg: the 3mm fillet at toe closes at 85.91mm from its start; depth is 90mm`).

**Operations** sweep a sketch. Each names its faces in its own terms, which stay true in any orientation *(from the session: operation-relative names are history-trackable and removed the silent-orientation failures at the root)*:
- `start`: the face at the sketch's position (OCCT `FirstShape`);
- `end`: the far face (`LastShape`);
- `side[key]`: the face swept by the sketch edge `key` (`Generated(edge)`); `side` alone is every side face. `self.post.side["+u"]` in Python, `post.side[+u]` in a path.

| operation | makes | faces | notes |
|---|---|---|---|
| `Extrude(sketch, depth, taper=0*deg)` | a prism along the sketch frame's +n | `start`, `end`, `side[key]` | `taper > 0` narrows toward `end` (a cut's floor), strictly between −90deg and 90deg; a taper that closes the section before `depth` is `feature-failed`, naming the depth at which it closes |
| `Extrude(sketch, depth=None, taper=0*deg, cut=True)` | a pocket along −n, into the material | `side[key]` (walls), `end` (floor, blind only), `start` (the ceiling under an overhang only) | `depth=None` cuts through everything; a cut's `start` has a face only where material stands over the opening (the pocket's ceiling under an overhang); it lies on the sketch plane, facing −n. Elsewhere it is never produced *(M2 decision, 2026-09-28)*. *(M2 decision, confirmed 2026-09-28: a cut on a face goes into the material, as `Holes` does, so depths are always positive)* |
| `Revolve(sketch, angle=360*deg, axis="v", offset=0*mm, cut=False)` | a solid of revolution about an axis line in the sketch plane: the sketch frame's `u` or `v` direction through the sketch origin shifted `offset` along the perpendicular in-plane direction (`axis="v", offset=-12*mm` revolves a rect centred 12mm off the axis into a ring) | `side[key]`; `start`, `end` only when `angle < 360deg` | the sketch must lie entirely on one side of the axis line (touching allowed), else `invalid-sketch` naming the side and the overlap; an edge on the axis sweeps no face, so its `side[key]` is empty. *(M2 decision, 2026-09-29: the axis is a line, Fusion-style, so any sketch can be revolved, not only a half-section drawn from the axis.)* |
| `Loft(sections, ruled=False, cut=False)` | a solid through ≥ 2 placed sketches, in order | `start` (first section), `end` (last), `side[key]` | per-key sides only when every section has the same edge keys (rect → rect); otherwise the sides are only `side`, and `side[key]` is `unknown-role` saying why *(M2 decision, confirmed 2026-09-28: a round-to-square transition is legitimate; only its per-edge names are undefined)* |

**Loft sections** *(M2b Task 4)*. Each section is placed in its own frame; neighbouring sections may not share a plane (sections further apart may: an arch's two ends on one floor), and no two may touch or cross. A keyed loft pairs each key's edge with the same key's edge in the next section, so every section must face the same way along the loft: a keyed section on an opposite-facing frame (`Sketch.rect(...).on(block.bottom)` under a section on `block.top`) has its keys running the other way round and is refused, saying so. To taper a through-pocket, place both sections on the same face and push the far one in with `lift`:

```python
self.pocket = Loft([Sketch.rect(20 * mm, 20 * mm).on(self.block.top),
                    Sketch.rect(10 * mm, 10 * mm).on(self.block.top, lift=-20 * mm)], cut=True)  # through a 20mm block
```

A circle has no keys to pair: its seam is lined up with its neighbour's, so turning a circle section changes nothing.

**`Box` and `Cylinder`** stay, as shorthands: `Box(dx, dy, dz)` is `Extrude(Sketch.rect(dx, dy), dz)` and `Cylinder(r, h)` is `Extrude(Sketch.circle(r), h)`, with the same geometry, tags and frames. Their old role names are permanent aliases, not deprecated:

| shorthand | alias | canonical |
|---|---|---|
| Box | `bottom`, `top` | `start`, `end` |
| Box | `right`, `left`, `back`, `front` | `side[+u]`, `side[-u]`, `side[+v]`, `side[-v]` |
| Cylinder | `bottom`, `top`, `side` | `start`, `end`, `side` |

Both names resolve to the same faces. Messages and `inspect` name a `Box`'s or `Cylinder`'s faces by the alias, the vocabulary the author wrote *(M2 decision, confirmed 2026-09-28: a reader of `Box` code thinks in top/front; display follows the feature class)*, and list the canonical name beside it in `inspect`.

**Scoped world selectors.** `feat.face("-z")` is the one face role of `feat` whose nominal normal is closest to the direction, in the part's own axes as modelled, within 45°. No such role, or two equally close, is `reference-cardinality`, listing each role with the direction it points. It resolves to a role at build time (`inspect` shows `post.face(-z) = post.start`), so it is deterministic and not a `fragile-reference`. *(M2 decision, confirmed 2026-09-28: part-local, never world-after-joints, so a joint that turns the part cannot retarget a reference inside it.)* The candidates are every face role the feature itself produced, with the normal it had when the feature was applied, whatever later features consume; a selected role with no face in the result is the no-face error with its cause (merged into X when the feature was placed, consumed by a later feature X), never another role *(M2 decision, 2026-09-29)*.

**Holes, edges and shells** (as in milestone 1, extended):
- `Holes(diameter, depth=None, at=[(u, v)]).through(face)` drills, through or blind. `.through()` of several faces (a pattern's `standoffs.top`) drills the `at` offsets on each face, and is itself a pattern with the same indices (`inserts[2].wall`). Overlapping holes in one `Holes` are fused into one tool before the cut, so they merge instead of failing `invalid-solid` (M2a). A hole's `start` has a face only where material stands over its opening (the hole's ceiling under an overhang); it lies on the drilled face's plane, facing −n. Elsewhere it is never produced *(M2 decision, 2026-09-28)*.
- `Fillet(r, edges_of=face | edges_between=(a, b))` rounds edges; `Chamfer(d, edges_of=… | edges_between=…)` bevels them by `d` on both faces (a countersink is `Chamfer(d, edges_between=(plate.top, holes.wall))`, applied to every hole of that `Holes` feature, so use one `Holes` per group). Both tag `<feature>.faces`, and `<feature>.between(a, b)` for the face that replaced the a|b edge (§5.2). Keyed sides work as faces: `edges_between=(post.side["+u"], post.side["+v"])`.
- `Shell(openings, thickness)` hollows.

**Split and Draft** (Fusion's face tools; they replace the furniture-specific `Taper` idea):
- `Split(faces, at=datum)` splits each face in `faces` (a face ref, a set ref such as `stock.side` or a pattern's set role such as `standoffs.side`, each splitting every face it names, or a list of them) along the plane of `at` (a datum, a datum pattern's instance, an origin, or one planar face's nominal frame; a datum pattern or a list is `bad-feature-args`, `Split at= needs one plane; got 5 frames: use levels[i]`). A face may be planar or curved (a cylinder's side splits into bands); only `at` must be planar (`not-planar`). The body's geometry is unchanged (its volume is checked); only faces are added. Each face must be crossed by the plane (points beyond 1e-6mm on both sides), else `no-effect` naming every face it misses, each by its ref's label and instance, with where it lies: `post.split: post.knee misses post.stock.end (the face lies 1450mm above the plane)`, `(the face lies in the plane)`, `(the face lies above the plane, touching it)`, several joined by `; ` *(M2b Task 5)*. Each source tag keeps resolving, now to all its pieces, and keeps its nominal frame.
- The pieces are named by the `Split` feature, relative to the splitting plane's n *(M2 decision, confirmed 2026-09-28: named relative to the datum, not the world or the face, so they stay true in any orientation; the pieces are derived faces with a source, the same scheme as `shell.inner(...)` and `fillet.between(...)`)*: `self.split.above(ref)` is the piece(s) of `ref` on the n side of the plane, `self.split.below(ref)` the other side, and `self.split.above` / `self.split.below` all of them. Paths: `post.split.below[post.stock.side[+u]]`. A non-convex face may give several pieces on one side, and so may a curved one (a cylinder split through its axis gives 3 pieces: its seam splits one side's); the set says so. `split.below(ref)` of a face the split never split is `never produced (post.split splits post.stock.side[+u] and post.stock.side[+v]; post.stock.end is not among them)`. The edge between two pieces of one face is kept by every later coplanar merge, so a fuse never joins them again; a `Shell` cannot open one piece alone (`feature-failed`: open the whole face, or split after the shell) *(M2b Task 5)*. So a feature fused flush across a split face stays several faces, one each side of the crease, and a single-face use of its role is `reference-cardinality` naming the split, not the fuse, as the cause: `plate.top: expected 1 face, got 3 (split by 'b.split', whose crease stays through later merges; last changed by 'b.plate')`. The crease between two pieces still in one plane is no corner: `Fillet`/`Chamfer(edges_of=<the source>)` leave it out, and `edges_between=(split.below, split.above)` is `feature-failed` saying so; once a draft tilts a piece, it is a corner like any other *(M2b Task 6)*.
- `Draft(faces, angle, neutral=datum)` tilts each planar face in `faces` about the line where its plane meets the neutral plane. A positive `angle` moves the face into the material, more with distance from the neutral plane on either side, so the part narrows away from it *(M2 decision, confirmed 2026-09-28: a taper is the common case, and the rule needs no pull direction)*. The angle is the face's draft, measured from the pull direction (the neutral plane's n): the face stands `angle` from the pull direction, leaning away from the neutral plane; the angle is set, not added to a tilt the face already has *(M2 decision, 2026-09-29: OCCT's and Fusion's meaning, found by the M2b spike)*. So on a face already drafted or tapered, a smaller angle moves it outward: a +5deg tapered side drafted 2deg ends at 2deg, gaining material. That builds, with the warning `draft-reduces` saying so and how to add instead (to lean 7deg in total, use 7deg); mirrored, a negative angle on a face already leaning further outward moves it inward and warns too; a deliberate reduction can be `allow()`ed. It never widens silently *(M2b Task 6, fix round 1, controller decision)*. A draft to the angle a face already stands at is `no-effect` (`body.side[+u] already stands 5deg from the pull direction`). A pocket's walls face into the cavity, so for mould release (the pocket narrowing toward its floor, away from the opening's neutral plane) they need a negative angle; a positive one undercuts them. `faces` is as `Split`'s (a face ref, a set ref, a pattern's set role, a split's pieces, or a list of them) and `neutral` as `Split`'s `at` (one plane; a datum pattern or a list is `bad-feature-args`); `angle` is an angle strictly between -90deg and 90deg (`bad-feature-args`: `Draft angle must be between -90deg and 90deg, got 95deg`; a length is `unit-mismatch`), and `0deg` is `no-effect` (`a 0deg draft changes nothing`). A face's side of the neutral plane is taken from its points. Refused, each naming the face at fault by its ref's label and instance (`post.split.below[post.stock.side[+u]]`, `bosses[2].right`), never only the first face or the feature: a curved face (`not-planar`); a face parallel to the neutral plane (`feature-failed`: `post.stock.end is parallel to the neutral plane post.knee, so it has no line to tilt about`); a face the neutral plane crosses, with points beyond 1e-6mm on both sides (`feature-failed`: `post.knee crosses post.stock.side[+u]; a draft narrows away from the neutral plane on both sides, which one face cannot do: Split it at post.knee first and draft the pieces`), since choosing a side for it would be a silent geometric choice *(M2b Task 6)*; a face meeting a neighbour in its own plane (the other piece of a split face, or a face a fuse kept apart from it) along an edge off the neutral plane: the pieces of one face can part only along the edge between them, so an undrafted sibling cannot follow the tilt there and two drafted siblings would need one plane to narrow two ways (`feature-failed`: `... lie in one plane and meet along an edge 3mm off the neutral plane b.origin: b.split.above[b.side[+u]] cannot follow the tilt there; draft about a plane through that edge (b.at3), or draft before splitting`) *(M2b Task 6: the post foot's pieces meet their siblings at the knee, which is its neutral plane)*; a draft that would also tilt a face nobody named (a face joined to a drafted one by a smooth edge); and an angle the neighbouring faces cannot follow, with the cause (§5.5). The drafted faces keep their tags and also carry `<draft>.faces`; each is checked, after building, to stand at `angle` from the pull direction about its line on the neutral plane. A primitive tag whose every face was tilted has no nominal frame left and anchors at its centroid frame (a placement or datum on it reads its current plane); one with an undrafted face left keeps its frame, over all its faces, so a placement on it needs one face (`reference-cardinality`). A scoped selector keeps reading the normals recorded when its feature was applied, so `body.face("+x")` still selects a tilted `side[+u]`, and a direction between a tilted face's new normal and another role's old one can tie. A tag's frame is dropped too when a later feature consumes the undrafted rest of it, so every face left is tilted: it then reads its current plane, never the stale frame *(M2b Task 6, fix round 1)*. A frame is dropped only when every face of its tag was drafted and none lies on the frame's plane (1e-9 rad, 1e-6mm): a face a coplanar fuse merged with a drafted face carries the draft's tag but still lies on its own frame, which it keeps *(fix round 2)*. `draft.face(d)` chooses from `faces` as it was drafted: one face gives its tilted normal; several with different normals select nothing, and the message points at the source (`select on post.stock (post.stock.face("+x")) or a piece (post.split.below(post.stock.face("+x")))`).

A tapered leg is: extrude the section, `Split` the inner faces at a knee datum, `Draft` the pieces below it (§3.8).

### 3.5 Patterns

`.at_each(poses)` places copies of a feature, sketch or child part, in one call, as one graph node:
- A pose is `(u, v)`, `(u, v, n)`, or `Pose(u, v, n=0*mm, turn=0*deg)`, relative to the placement it follows: after `.on(ref)`, in `ref`'s frame from the `.on()` point; alone, in the owner's origin frame. Helpers return pose lists: `grid(nu, nv, pitch_u, pitch_v)` (centred) and `polar(n, radius, start=0*deg)` (each pose turned to face out). `.on(pattern_ref)` places one instance on each element of a datum pattern or multi-face ref.
  *(M2 decision, 2026-09-29, M2a Task 5: a pose's u, v and n run along `ref`'s own axes, not the `.on()` turn's, and its turn adds to the `.on()` turn, so `.on(top, turn=15*deg).at_each(polar(8, r))` keeps the circle and turns every rib 15deg more. `.on(pattern)` followed by `.at_each()` is `bad-feature-args`, as is a second `.at_each()`. A datum op stays one frame: `Datum.offset(levels, h)` is `bad-feature-args` (use `levels[i]`, or `Datum.offsets` for a pattern); a pattern is expanded only by placement (`.on(pattern)`) and by `Holes.through(pattern)`. A "multi-face ref" here means a pattern's set role (`standoffs.top`) or a list of refs, each numbered in order from 0; a plain ref that resolves to several faces (`base.side`) is not a pattern and is still `reference-cardinality` where one face is needed, since indices never come from geometry. An add or cut pattern's instances are joined to the body in one boolean where every target is a datum, an origin or a face's nominal frame (a pattern on a derived, centroid-anchored face is applied one instance at a time). The geometry and tags equal one application per instance, and each instance still reports its own `no-effect` (`case.p[1]: fuse had no effect: the tool ... lies inside the body ...`, or a cut's `does not reach the body`). One diagnostic difference is known: where an earlier instance of the same pattern splits a later instance's target face, one application per instance reports `reference-cardinality` at the later instance, while the batched route resolves every target before the feature (as a `Holes` pattern does) and so builds, or reports that instance's `no-effect`. This never changes geometry, since only nominal-frame targets are batched and a nominal frame does not move. A batch that fails `invalid-solid` is applied again one instance at a time, so what it reports is the one-at-a-time route's: an instance with no effect is not hidden by another instance's apart solid (M2 decision, 2026-09-29) (M2a Task 5, fix rounds 1–2).)*
- **Naming** *(M2 decision, confirmed 2026-09-28: 0-based in list order, Python's indexing; paths use the same index)*: the attribute names the pattern (`self.standoffs`), instances are `self.standoffs[i]` (`case.standoffs[2].top`), and a role on the pattern is the set over every instance (`self.standoffs.top`, 4 faces). Slices are allowed (`self.levels[1:]`) and read as a list; a pattern made from a slice numbers its own instances from 0. Inserting a pose shifts the later indices, as a list does; where instance identity matters, use separate attributes.
- **Patterns of parts** share one class and one set of params: they are one cache key, so the body is built once. An override on a pattern applies to every instance (`bookshelf.posts.height=1500mm`); an indexed override (`posts[0].height`) is `bad-override` *(M2 decision, confirmed 2026-09-28: per-instance params would make instances different parts; give such a part its own attribute)*.
  *(M2 decision, 2026-09-29, M2a Task 8: `Post(...).at_each(poses)` and `Post(...).on(pattern)` (a datum pattern, a slice or list of frames, or a set role) return a `PartPattern`; assigning it adds the children `posts[0]` … as fresh copies of the constructed part (its prototype), each with its own single-frame placement. `.on(frame).at_each(poses)` works as for features; anything after a pattern (`.at_each()`, `.on()`, `.at()`) is `bad-feature-args`. A whole-pattern override also reaches parts inside the instances (`bookshelf.posts.foot.w`), and an indexed key at any depth is `bad-override`. With a cache, the first instance is the one miss and the rest hit in the same build; an `Assembly` owning the pattern is listed too, as every part is. `no_interference` and `fits` take a part pattern (each instance; a pattern against itself checks each pair) or an `Assembly` (all its bodies); `fits(inside=self)` on an Assembly stays `needs-body`.)*
- `inspect` lists a pattern once with its count, and each instance on request (`inspect … case.standoffs[2]`).

### 3.6 Joints

`joint(anchor, moving, offset=(u, v, n), turn=0*deg, flip=False)` (Fusion's term) positions the child that owns `moving` relative to `anchor`. It never fuses: each part keeps its own body, material and process, and checks such as `no_interference` see them apart.
- **Where:** inside an assembly's `build()` (or, until M3, a deprecated `Part` with children). `anchor` is a datum or port of the assembly itself, or a port of a direct child; `moving` is a port of a direct child, possibly forwarded. Each child is placed at most once (`bad-joint`); chains are placed in dependency order and a loop is `joint-cycle`. There is no general solver: one joint places one child *(from the session: a multi-pair solve hides intent and can be ambiguous)*.
- **Frames and offset** *(M2 decision, confirmed 2026-09-28: the conventions 1d's `mate` already uses, extended)*: ports are frames (a face's nominal frame, a datum, a frame, or a pattern's frame). By default the two frames face each other: the moving frame's origin lands on the anchor frame's point `offset` = (u, v, n) *in the anchor frame*, its n is the anchor's −n, its v is the anchor's v, and its u the anchor's −u. `turn` then rotates the moving part about the anchor's n (right-handed, as `.on()`); `flip=True` makes the frames coincide instead (n along the anchor's n, used to put a datum on a datum). A positive n offset leaves a gap.
- **Compatibility:** if both ports declare hardware, they must take the same bolt (an M3 bolt joins an `M3_HEATSET` insert), or it is `port-mismatch`. A pattern port joins only a pattern port.

**Hole-pattern ports.** `self.port(name, holes, face=None, hardware=None)` of a `Holes` feature is a pattern port: a frame at the centroid of the hole centres on the drilled face (the `.through()` faces, which must share one plane, else `bad-port`), with the u and v of the pattern's layout frame, plus the hole centres in that frame. *(M2 decision, 2026-09-29)* The layout frame is never an instance's own turned face: it is the frame of the ref the drilled faces' pattern was laid out on, the `.on()` target of the patterned feature (pose offsets are in that ref's axes, §3.5), so a turn on symmetric standoffs, or a polar pattern's per-instance turns, never turns a jointed board. For a target pattern (`.on(levels)`, `.on(standoffs.top)`) it is the first drilled instance's target, followed back through a target that is itself an instance's placed end; with `face=` it is that face's frame; for a `Holes` drilled on one face, that face. Drilled faces from targets whose frames disagree (a list of unrelated faces) take the first drilled face's layout frame. n and the centre are the drilled plane's. `face=` puts the port on another planar face the holes pass through, parallel to the first (a through hole's far side: `face=self.board.bottom`).

Joining two pattern ports aligns the frames as above and requires the moving points to land on the anchor points (within 1e-3 mm), given the facing frames:
- The candidate `turn`s are the rotations about n that map one point set onto the other, found exactly (a rectangle has 2, a square 4, an asymmetric pattern 1).
- None: `port-mismatch`, naming both patterns (`case.board: 4 holes 43 x 23mm; pcb.mount: 4 holes 45 x 23mm`).
- More than one and no `turn=`: `ambiguous-joint`, listing them (`case.board and pcb.mount join at turn=0deg or turn=180deg; say which`). aicad never picks one.
- A `turn=` that is not a candidate: `port-mismatch`, listing the candidates.
- A pattern joint takes only an n offset (a spacer's gap); a u or v offset is `bad-joint` *(M2 decision, confirmed 2026-09-28: any in-plane offset would pull the holes out of line, which the joint exists to prevent)*.
  *(M2 decision, 2026-09-29, M2a Task 10: without `turn=`, a pattern with exactly one candidate turn joins at it, and the placement record shows that turn; a given `turn=` is checked directly (every hole within 1e-3 mm), first, so `-180deg` works where `180deg` does. The candidates are one per pairing of the holes: for each pairing, the least-squares turn (else the minimax one) is kept when every hole lands within 1e-3 mm, and shown as the roundest turn that also fits (a whole degree, a half, else to 1e-6deg), in [0, 360). `face=` must be one planar face whose normal is parallel (either way) to the drilled plane's, and each hole centre, projected onto it, must lie off its material next to an edge it shares with the holes' walls: a floor the blind holes never reach is `bad-port`. The plane check is 1e-6 mm, in the part's own axes. `fits` leaves out the pattern port's faces on both sides of the joint; the insert bottoms, below the board, still count.)*

### 3.7 Compatibility and deprecations

Existing code keeps building. The old spellings below are accepted and report one `deprecated` warning each (§4.2), at the line that used them, naming the new spelling:

| old | new | until |
|---|---|---|
| `mate(anchor, moving)` | `joint(anchor, moving)` (same meaning, no offset) | removed in M3 |
| a `Part` with child parts | `Assembly` (§3.1) | `part-has-children` error from M3 |
| a tree port's `face` key (§4.3) | `ref` | removed with the next schema version |
| a `Box`'s or `Cylinder`'s tree `roles` (§4.3): the alias names | changed in M2a to the canonical names; the alias list is `list(aliases)` | changed, not deprecated (M2a Task 11) |

M3 is the first milestone after the evals (1e). *(M2 decision, confirmed 2026-09-28: one window, through M2 and 1e, removed in M3: the evals and guides use only the new names, and one window is enough for a pre-1.0 library.)* Not deprecated, and kept: `.on(face, offset=(u, v))`, every semantic tag and path, and the `Box`/`Cylinder` role names. The codes `bad-mate` and `mate-cycle` are renamed `bad-joint` and `joint-cycle` at once, with no alias *(M2 decision, confirmed 2026-09-28: a code is matched by tools that read the message too; two codes for one error would split the meta-test's lists)*.

### 3.8 Examples

**The bookshelf**, as an assembly of pine posts and shelves and a plywood back (replacing the 1d example's 16 leg segments):

```python
class Post(Part):
    """A square post, floor to top. Its +u and +v faces taper over the foot;
    the assembly turns each post so they face inward."""
    material = "pine"
    height: Length = 1600 * mm
    section: Length = 40 * mm
    foot: Length = 150 * mm           # the length of the taper
    taper: Angle = 2 * deg

    def build(self):
        self.stock = Extrude(Sketch.rect(self.section, self.section), self.height)
        self.knee = Datum.offset(self.origin, self.foot)
        self.split = Split([self.stock.side["+u"], self.stock.side["+v"]], at=self.knee)
        self.draft = Draft(self.split.below, self.taper, neutral=self.knee)


class Shelf(Part):
    material = "pine"
    width: Length = 720 * mm
    depth: Length = 300 * mm
    thickness: Length = 18 * mm
    cord_hole: Length = 0 * mm        # 0: no cord hole
    cord_inset: Length = 30 * mm      # back edge to the hole's centre

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        if self.cord_hole > 0 * mm:   # on top, v = +y is toward the back
            at = (0 * mm, self.depth / 2 - self.cord_inset)
            self.cord = Extrude(Sketch.circle(self.cord_hole / 2).on(self.board.top, offset=at), cut=True)
            # or: Holes(self.cord_hole, at=[at]).through(self.board.top)


class BackPanel(Part):
    material = "plywood"
    width: Length = 800 * mm
    height: Length = 1450 * mm
    thickness: Length = 6 * mm

    def build(self):
        self.sheet = Box(self.width, self.height, self.thickness)   # modelled flat; its +y ends up vertical
        self.port("face", self.sheet.bottom)                        # n -z, u -x, v +y


class Bookshelf(Assembly):
    width: Length = 800 * mm
    depth: Length = 300 * mm
    height: Length = 1600 * mm         # floor to the top of the top shelf
    board: Length = 18 * mm
    post: Length = 40 * mm
    foot: Length = 150 * mm            # floor to the bottom shelf's underside
    SHELVES = 5

    def undersides(self) -> list[Length]:
        gap = (self.height - self.foot - self.SHELVES * self.board) / (self.SHELVES - 1)
        return [self.foot + i * (gap + self.board) for i in range(self.SHELVES)]

    def build(self):
        u, v = self.width / 2 - self.post / 2, self.depth / 2 - self.post / 2
        self.posts = Post(height=self.height, section=self.post, foot=self.foot).at_each([
            Pose(-u, -v, turn=0 * deg), Pose(u, -v, turn=90 * deg),       # +u, +v faces turned to the middle
            Pose(u, v, turn=180 * deg), Pose(-u, v, turn=270 * deg),
        ])
        self.levels = Datum.offsets(self.origin, self.undersides())
        between = self.width - 2 * self.post
        self.bottom = Shelf(width=between, depth=self.depth, thickness=self.board, cord_hole=35 * mm).on(self.levels[0])
        self.shelves = Shelf(width=between, depth=self.depth, thickness=self.board).on(self.levels[1:])
        self.back_plane = Datum.frame(at=(0 * mm, self.depth / 2, 0 * mm), normal="+y")   # n +y, u -x, v +z
        span = self.height - self.foot
        self.back = BackPanel(width=self.width, height=span)
        joint(self.back_plane, self.back.face, offset=(0 * mm, self.foot + span / 2, 0 * mm))

    def checks(self):
        gap = self.undersides()[1] - self.undersides()[0] - self.board
        yield check("a shelf gap takes a 300mm book", gap >= 300 * mm)
        yield no_interference(self.back, self.posts)
```

Paths read as the design: `bookshelf.posts[2].stock.start` is a floor contact, `bookshelf.posts[0].split.below` the tapered faces, `bookshelf.levels[3]` a shelf underside, `bookshelf.back` a plywood part with its own mass and cut size.

**The enclosure board, jointed by its hole pattern** (the centre post of the 1d example is gone):

```python
# Case.build: four standoffs as one pattern, an insert in each
floor = self.cavity.inner(self.body.bottom)
self.standoffs = Cylinder(self.boss_d / 2, self.standoff).on(floor).at_each(corners(self.hole_dx, self.hole_dy))
self.inserts = Holes(*insert_hole(self.insert)).through(self.standoffs.top)
self.port("board", self.inserts, hardware=self.insert)             # frame at the pattern centre, n +z

# Pcb.build: the clearance holes, as a port on the board's underside
self.mounting = Holes(clearance(self.bolt), at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
self.port("mount", self.mounting, face=self.board.bottom, hardware=self.bolt)

class Enclosure(Assembly):
    def build(self):
        self.pcb = Pcb()
        self.case = Case(...)                                       # sized from the pcb's params, as before
        self.lid = Lid(...)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)        # 43 x 23mm fits at 0 or 180deg: say which
        joint(self.case.rim, self.lid.seat)
```

With `hole_dx=45*mm` on the case only, the build stops with `port-mismatch`; without `turn=`, with `ambiguous-joint`.

## 4. Intent, diagnostics, and tests

### 4.1 Intent is computed, not solved

- Intent helpers resolve meaning to numbers at build time, e.g. `clearance(M3)` → 3.4mm, `insert_hole(M3_heatset)`, `fit(bearing_608, "press")`. `fit(item, mode)` takes a catalog bearing (its OD) or a plain diameter (`fit(24*mm, "press")`, a shaft or wheel seat) and adds the profile's `[fits]` allowance for `mode` (`"clearance"`, `"close"`, `"press"`; negative for a press fit) *(M2b Task 8 fix round 1: a wheel pressed onto an axle seat is the same fit as a bearing in a housing)*.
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
- `invalid-solid` (error): not a closed, valid manifold solid, e.g. a feature that does not touch the body or splits it into pieces (a `Part` is one piece, §3.1)
- `no-effect` (error): a feature changed nothing, e.g. a hole cut into empty space, or a `Split` whose plane misses a face it was given (the message names those faces)
- `feature-failed` (error): a kernel operation failed, e.g. a fillet or chamfer too large, a taper that closes the section, a loft through crossing sections, a draft the neighbouring faces cannot follow; rewritten as described in §5.5
- `not-planar` (error): a placement, hole, datum, split, draft or joint needs a flat face and its reference resolved to a curved one
- `missing-frame` (error): a primitive face lost its nominal frame (§5.2)

*Errors from references and structure:*
- `reference-cardinality` (error): a reference resolved to a different number of faces/edges than the operation requires (§5.2); also a scoped selector (`post.face("-z")`) that matches no role or two, listing each role with the direction it points
- `unknown-reference` (error): no feature ever produced the reference
- `encapsulation` (error): a parent reached into a child's internals, e.g. a feature used a child's face or port, or a joint or datum used a child's face, datum or origin that the child did not declare as a port
- `port-mismatch` (error): incompatible jointed ports, e.g. an M4 bolt jointed to an M3 heat-set insert. Hardware is compared by the bolt it takes, so an M3 bolt and an `M3_HEATSET` insert join. For hole-pattern ports (§3.6): a pattern jointed to a non-pattern, two patterns whose points no turn maps onto each other (the message gives each pattern's count and spacing), or a `turn=` that is not one of the candidates (listed)
- `ambiguous-joint` (error): a pattern joint that fits at more than one turn and was given no `turn=`; the message lists every `turn=` that fits (§3.6)
- `bad-port` (error): `port()` of something that cannot be a port (a feature, a curved face, a part), or a hole-pattern port whose holes do not share one plane, or whose `face=` is not a planar face parallel to it
- `unknown-role` (error): no such face role, feature, part or port; or a `side[key]` with a key the sketch does not have (the message lists its keys), or of a loft whose sections have different keys
- `unknown-path` (error): a dotted path (`enclosure.lid.plate.top`, `enclosure.shell.inner[enclosure.base.bottom]`, `bookshelf.posts[2].stock.side[+u]`, `case.standoffs.face(-z)`) that names no part, feature, datum, face or port in the recorded tree, or an instance index past a pattern's end; the message suggests close matches, and for a `measure` path with brackets adds that the paths inside them must be full paths from the root
- `bad-render-args` (error): `render()` given an unknown view, a bad image size, a malformed section (`{"plane": "xy"|"yz"|"xz", "offset": mm}`) or something it cannot highlight
- `bad-expression` (error): a `measure` expression that does not parse (`distance(a.top`), names an unknown function, or passes a function something other than a path; the reply carries the 1-based column
- `not-measurable` (error): a `measure` expression asks for a measure its target does not have: the diameter of a planar face whose outline is not a circle, the normal of a curved one, the volume of a face set, the angle between a plane and a cylinder, anything of a failed build
- `ambiguous-measure` (error): a `measure` face set whose faces disagree: `.diameter` of cylinders with different radii (listed), `.normal` of planes facing different ways
- `export-blocked` (error): `export` refused because the build has unsuppressed errors, which the reply lists; failed checks and warnings do not block an export
- `bad-export-args` (error): `export` given an unknown format (`stl`, `3mf`, `step`) or a `part` that is not a part of the build
- `export-failed` (error): the kernel failed to mesh or write the export file
- `bad-query` (error): a `query` selector that does not parse (`faces(a.plate, normal=+q)`), names an unknown filter, or passes `faces()` something other than a part
- `duplicate-name` (error): a name assigned twice, or a node assigned under two names. A part's features, child parts, params and ports share one namespace, so a port cannot take a feature's, child's or param's name, nor the reverse
- `reserved-name` (error): an attribute aicad defines on every node (`name`, `owner`, `path`, a part's `features`, ...) was assigned, or declared as a param; or a part, feature or port was given a name `measure` reads as a property (`area`, `volume`, `mass`, `bbox`, `count`, `center`, `normal`, `diameter`, `radius`), which params and plain attributes may still use; or a feature, child part, port or param was named `process` or `material`, which a part may only set as a string class attribute (§3.1); or a feature, child part or param was named `origin`, every node's own datum (§3.3); a port may be, as `self.port("origin", self.origin)` exposes the origin (§3.2)
- `unassigned-feature` (error): a feature used a face of a feature not yet assigned to `self.<name>`
- `timeline-order` (error): a feature uses a face of a feature that is not earlier in the timeline
- `foreign-reference` (error): a reference resolved against a part tree it does not belong to
- `bad-joint` (error): `joint()` outside an assembly's `build()`, of something that is not a port or datum, of a part to itself, of a part already placed (by another joint, `.at()` or `.on()`), or a pattern joint with a u or v offset (§3.6). Named `bad-mate` before M2
- `joint-cycle` (error): joints that place each other in a loop (`joint cycle: a -> b -> a`), or joints, `.on()` placements and assembly datums that do (`placement cycle: ...`). Named `mate-cycle` before M2
- `assembly-feature` (error): an `Assembly` recorded a body feature (§3.1); the message says to put it in a `Part`
- `frozen-feature` (error): a feature changed (`.on()`, `.through()`, an attribute) after its part was recorded
- `frozen-part` (error): a param or public attribute set on a recorded part from outside its own `build()` (§5.3)
- `missing-build` (error): a `Part` subclass that does not define `build()`
- `needs-body` (error): a feature, or a check, needs a body that the part does not have, e.g. `fits(x, inside=self)` in an `Assembly`
- `unsupported-feature` (error): a feature type the kernel does not know how to evaluate
- `model-error` (error): the `ModelError` default; no aicad raise site uses it

*Errors from values and inputs:*
- `unit-mismatch` (error): a value with the wrong dimension, e.g. `40` or `30*deg` where a length is expected
- `invalid-size` (error): a size that must be positive is not
- `bad-arithmetic` (error): quantity arithmetic that has no answer, e.g. `10*mm / 0`
- `unknown-param` (error): a part constructed with a parameter it does not have
- `unknown-hardware` (error): a catalog item or fit the catalog has no data for
- `bad-feature-args` (error): a feature's arguments are wrong, e.g. `Fillet` or `Chamfer` without exactly one of `edges_of=`/`edges_between=`, a port or a non-reference where a face is expected, `Holes` without `.through()`, an add `Extrude` without a depth, a `Loft` with fewer than two sections, an empty `.at_each()`, a direction that is not one of `"+x"` … `"-z"` or a non-zero 3-tuple
- `invalid-sketch` (error): a sketch that is not one simple closed region: fewer than 3 points, self-intersecting, a zero size, a slot not longer than it is wide, a D-shape's flat outside the circle, a revolve sketch crossing its axis (§3.4)
- `bad-profile` (error): a malformed or invalid `project.toml`; the file is the error's `source`, the key its `path`
- `unknown-process` (error): a part's `process` is not one of the kinds (`fdm`, `sls`, `cnc`, `none`), which the message lists; at the line of the class that set it (§3.1)
- `unknown-material` (error): a part's `material` is neither built in nor defined as `[materials.<name>]` in `project.toml`; the message lists the known ones, at the line of the class that set it (§3.1)
- `user-code-error` (error): an ordinary exception raised by the user's own `build()` or `checks()` code
- `allow-needs-reason` (error): `allow()` without a reason
- `cannot-allow` (error): `allow()` of a code that is not a lint
- `bad-allow` (error): `allow()` called outside `build()`, or on a part other than the one being built

*Errors from checks* (a failed check carries the code):
- `not-a-child` (error): a check helper (`no_interference`, `fits`) given something that is not a `Part`
- `bad-check-args` (error): `check()` without a non-empty name, or `gap()` without a bound or given something that is not a face
- `not-a-check` (error): `checks()` returned or yielded something that is not a check declaration
- `unsupported-check` (error): a check declaration type aicad does not know how to run

*Errors from loading a project* (`aicad.project`, §5.3–5.4):
- `bad-target` (error): no such part file or class
- `ambiguous-part` (error): the file defines several `Part` subclasses and no `__main_part__`
- `no-part` (error): the file defines no `Part` subclass
- `import-error` (error): the part file, or a module it imports, fails to import (a `SyntaxError` or `ImportError`, at the user's line)
- `bad-override` (error): an override value that is not a quantity or catalog item of the parameter's kind, or an override of one instance of a part pattern (`posts[0].height`; §3.5)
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
- `potential-overhang` (warning, heuristic, **fdm parts only**): a downward face is steeper than the `[fdm]` max overhang angle, relative to its print direction. This is a face-angle heuristic, not a printability verdict. It does not model bridges, local supports, or orientation choice. A curved face is read across its whole surface, not at one normal: a cylinder's or cone's steepest point in closed form (its normal turns with u alone, so a vertical hole never faces down), any other curved face by sampling (a grid over its UV bounds, its steepest point found by climbing from the steepest sample). A face steeper than the limit is a **round** only where it curves the same all round: a cylinder, a sphere, a torus across its tube, or a freeform face read at the flattest curvature among all its steep samples (never at one point; one curving both ways is no round). A **cone is a straight-line overhang**, judged by its angle alone and never a round top: a drill point's 118deg tip is a 59deg overhang, flagged at any turn of the part. A round's downward-facing part, on every face of the same surface (a hole's wall split by a later cut is one round), is measured across it, no wider than its diameter: a cylinder across its axis, a torus across its tube (each point turned about the torus's axis into the meridian plane of the steepest point and measured across the print direction's part in that plane, that meridian's own arc in closed form, so a fillet running round a disc or a post is measured across the fillet, not the ring, and a ring reads one width whichever way the print direction tilts), a sphere through its centre (how far its downward part reaches from the vertical line through the centre in some direction, plus how far it reaches the opposite way), a freeform face over the hull of its downward parts seen from above. **Width** is that measure: a hole's round top is its diameter D (a 4.8mm hole is 4.8mm across), a fillet's or rounded edge's underside is its radius r (it turns through a quarter circle, so an r = 5mm round is 5mm across), whether it runs along a straight edge (a cylinder) or round a disc or post (a torus), a rounded box's corner (an eighth of a sphere) also its radius r, a ball's or dome's underside its diameter; one limit, `[fdm] max_round_top` (default 5mm), holds for all of them. A **round top** (concave: a hole's roof, a dome) no wider than the limit prints, so it is not flagged; a wider one says `round top 12mm across; use a teardrop or pointed top`. A **round underside** (convex: a ball's, a peg's, a rounded edge's) is exempt when it is small, reaches the plate, and its steep part lies within its radius of the plate; anything higher, or hanging off the plate however little, warns. Exactly: no wider than the limit, **the lowest of its steep points lies within the first layer** (`[fdm] layer_height`) of the plate (the round reaches the plate), and **every steep point of it** (each point steeper than the max overhang: its steep samples, where its steep part ends between samples (bisected on the angle from each steep sample toward its non-steep grid neighbours, on a sampled face and on a cylinder sampled for an odd trim), its climbed steepest point, and in closed form the extreme heights of a cylinder's steep region (its steep arc's ends and steepest line, at both ends of the face) and of a sphere's or torus's (at its u range's ends, its height extremes, where the steep region starts and where it meets the v range's ends), so neither a partial arc nor a freeform round can hide its highest steep point between samples) **lies within the round's own radius r of the plate**, both measured along the print direction from the body's lowest point (the whole body's, so a ball standing apart in a multi-solid body is measured from the plate the body stands on). A freeform round's r is its smallest radius of curvature over its steep samples (conservative). A round on a bottom edge passes (its steep part lies within about 0.29r of the plate), as do a box's bottom corner and a small ball on the bed. Higher, or off the plate at all, it is judged like a planar underside, whatever is under it, and says `round underside 4.8mm across off the plate; use a chamfer or cone under it`: a ball or ring on a post (even a short one: a 4mm ball 0.5mm up), a rod lying across a raised step, a peg out of a wall, a rod bridging two posts (even 0.5mm up), a ball standing apart in a multi-solid body, a bead along a wall, a round on an overhanging edge, the arms of a curved or lofted rod rising from the plate, a ring tilted far enough that its far side's steep band lifts past r (whichever way it tilts). A slightly tilted rod or ring is judged by how high its steep band lifts, so its length matters as much as its tilt: the band's top is about length x sin(tilt) + 0.29r up, so tilted 3deg an r = 2mm rod 20mm long passes (1.05mm + 0.59mm) and one 40mm long warns (2.1mm + 0.59mm). Faces of one surface are judged as one round, wherever they lie (a torus cut into separate arcs pools their steep points): conservative by design, it can warn where each arc alone would pass. This is conservative on purpose (such rounds do overhang in print; `allow()` one that prints, with the reason): a rule asking whether material lies under the lowest line proved fragile, its verdict flipping under tiny tilts and on a bead half in a wall, and a rule reading one "lowest line" per surface missed a rod rising from the plate. A wider one says `round underside 20mm across; use a chamfer or cone under it`, wherever it sits: a round over 5mm on a bottom edge, or a ball on the bed, warns. The location is a curved face's steepest point; a planar face's is its centroid, and a planar face is judged as before, whatever its size (a short flat roof is a bridge the lint does not model: friction 28). A planar or freeform face lying on the plate (all of it within the first layer, `[fdm] layer_height`, of the body's lowest height) is skipped: a bottom chamfer 0.2mm tall is squashed into the first layer. A face rising higher from the plate at a tilt (a wedge's 70deg underside) is judged. A face is steep only past the limit by more than 1e-3deg, the same margin in the lint and the check. The `max_overhang()` check reads the same faces through the same code against its own limit, so it leaves out the same rounds and cannot disagree with the lint *(harden-m2, 2026-10-01, fix round 1: cones, hanging round undersides, closed-form cylinders and cones; fix round 2: the plate rule for round undersides, a torus's tube centre, a sphere measured through its centre, a planar face touching the plate judged; fix round 3: a round underside's steep points within its radius of the plate, replacing the per-surface lowest line, and the first layer as the plate threshold; fix round 4: a round underside must also reach the plate, and a sampled round's steep part's edge is bisected; friction 21, the lint read one normal per curved face, at its UV mid-point, so a 12mm hole through an upright wall passed and a 3mm round-topped slot warned at 90deg)*.
- `exceeds-build-volume` (warning, **fdm parts only**): the part, as modelled, is larger than the `[fdm]` build volume
- `fragile-reference` (warning): a query selector was used where a tagged reference exists or could exist (not reported yet: query selectors do not exist yet)
- `unused-port` (info): a child's port that no joint uses: `port 'x' is not used by any joint`. A port also counts as used when a child is placed on it (`.on()`), when an assembly datum is built on it, when a `gap` check measures from it, or when a used port (or a root port) forwards it *(M2a Tasks 7 and 9; `gap`: M2b Task 8 fix round 1)*
- `uncacheable-part` (info): a part could not be cached because a param, external attribute or class data attribute changed in place after it was recorded, or because a param, external or class data attribute is not plain data (the message names it) (§5.3)
- `draft-reduces` (warning): a `Draft` reduces a face's existing lean. A positive draft moves the face outward, because it already leaned further from the pull direction (a tapered or already drafted side, a loft side): `body.side[+u]: already leans 5deg from the pull direction; drafting to 2deg moves it outward (adds material). To lean 7deg in total, use 7deg.` Mirrored, a negative draft moves a face that already leaned further out inward (`... moves it inward (removes material)`; fix round 2). It builds; allow it when the reduction is meant (§3.4) *(M2b Task 6, fix round 1, controller decision)*

*Advisory* (never stops the build, and cannot itself be allowed):
- `deprecated` (warning): an old spelling that still works (§3.7): `mate()`, or a `Part` with child parts. The message names the new spelling and the milestone that removes the old one, at the line that used it. One code for every deprecation *(M2 decision, confirmed 2026-09-28: easy to find, and one list to empty in M3)*.
- `bad-guide` (warning): a design guide file or directory (§6) that could not be read, which the build skipped: a file that is not UTF-8 or has no valid front matter, a second guide of a name already loaded (the first directory wins), an `AICAD_GUIDE_DIRS` entry that is not a directory, or an `aicad.guides` entry point that names no package. Its path is the file, directory or entry point, and the message is the fault. A broken guide never breaks a build reply; `aicad guide` and the MCP guide resources refuse the same faults. `allow()` refuses it *(M2 decision, 2026-10-01, M2c Task 3 fix round 1)*.
- `unused-allow` (info): an `allow(code, …)` that suppressed nothing in its scope during a build (including one shadowed by an inner allow of the same code). Its path is the allowing part, its source the `allow()` line, and the message names the code. It is only reported when the lints ran.
- `override-kept` (info): a parent's `build()` set a child's param after an override had set it (`self.lid.thickness = 4 * mm` under the override `enclosure.lid.thickness=3mm`). The override wins, as it does over a constructor keyword (`Lid(thickness=4 * mm)`); the message names both values (`enclosure.lid.thickness: kept override 3mm; build() set 4mm`), at the `setattr` line. An override cannot apply to a child that was already used (recorded) before it was assigned to its parent: that is a `frozen-part` error naming the line that used it.
- `override-overwritten` (info): the part's own `build()` replaced an overridden param (`self.thickness = max(self.thickness, 4 * mm)` under the override `lid.thickness=3mm`). Clamping like this is legitimate, so the new value applies; the message names both values (`enclosure.lid.thickness: override 3mm replaced by build() (4mm)`), at the `setattr` line. Setting the value the override already gave says nothing; a root part's own overrides count too.

*Internal* codes mark an aicad bug or an abstract base class, never a user's modelling error: `error`, `reference`, `bad-check`, `bad-diagnostic`; the build cache's own `cache-corrupt` and `cache-mismatch`, which only ever become a cache miss; and `worker-error` (the build worker failed to start, broke the protocol, or hit an aicad bug). A meta-test keeps every code in the source in one of these lists (`ALLOWABLE`, `STOPPING`, `INTERNAL`, `ADVISORY` in `aicad.diagnostics`), and another keeps every code in those lists named in this section. From M3, `part-has-children` (error) replaces the `deprecated` warning for a `Part` with child parts (§3.7).

**Suppression:** `self.allow("potential-overhang", reason="printed on its side")`. A reason is required and is shown in build output. An allow covers its part and its descendants; the innermost allow of a code wins.

**Part tests:** `checks()` yields checks. Built-in helpers are `min_wall(t=None)`, `max_overhang(a=None)`, `no_interference(a, b)`, `fits(x, inside=y, margin=m)`, `gap(a, b, at_least=None, at_most=None)`, and a generic `check(name, bool_expr)`. `gap` measures the smallest distance between two faces as placed (face to face: a face buried wholly inside the other part still reads a positive gap, so pair `gap` with `no_interference`), each a face port of a direct child (forwarded ports too) or a face of the checking part itself, and passes when it lies within the bounds given (at least one; touching is 0mm); a child's face named other than through a port is `encapsulation`, and anything but a face is `bad-check-args` *(M2b Task 8 fix round 1: a wheel's flange running inside its railhead is a distance between two parts' faces, which `check()` cannot see)*. When an argument is omitted, the `[fdm]` setting is used. These checks run whatever the part's process: the author asked for them. Tests run recursively: testing a part tests all of its descendants. `fits(x, inside=y, margin=m)` requires `x` inside `y`'s bounding box and not interfering with it, and measures the margin as the distance from `x` to the faces of `y`, leaving out only intended contact. That is the faces of `y` that `x` is jointed to, e.g. the standoff tops a board rests on (every face of a pattern port), and faces that `x` touches only within the plane of such a face. Those are the coplanar supports: a board jointed to one standoff and resting on four leaves out the tops of the other three too, plus the standoffs' sides where they meet those tops at the top edge. Any other face that `x` touches is 0mm away, so a board pressed against a wall fails. If no joint joins `x` and `y`, nothing is left out. `inside=self` measures against the checking part's own body. `no_interference` and `fits` take a part, an assembly (all its bodies) or a part pattern (every instance).

### 4.3 Structured results

Every diagnostic and test result has: `level/status`, `code`, `path` (the part at fault; for a check, the part whose `checks()` declared it), `source (file:line)`, `message`, `measured`, `expected`, and an optional 3D `location` (world coordinates, mm). `render` uses `location` to highlight failures in red. A message names a face by its most specific tag (one naming its sources first, then the longest), plus `(+N)` for the N other tags it carries: `wall between enclosure.pcb.lip.back (+1) and …`.

A check result's `code` is set when the check failed because of an error (the error's code, e.g. `encapsulation`, or `user-code-error`); otherwise it is empty. Its `location` is the thinnest wall's midpoint (`min_wall`), a point on the steepest overhanging face (`max_overhang`), the closest point (`fits`, `no_interference`), the midpoint of the closest pair (`gap`), or the centroid of the overlap when two parts interfere. In JSON (`to_dict()`), a NaN or infinite number is `null`.

*Structured form (schema 1, as built in milestone 1d):* `BuildResult.to_dict()` is `{"schema": 1, "ok": bool, "diagnostics": [...], "checks": [...], "cache": {"hits": [paths], "misses": [paths]} | null, "tree": {...} | null, "profile": {"process", "material"} | null}`, diagnostics sorted errors first. `profile` holds the project defaults a part falls back to (§4.4); it is null for a result that never loaded a profile (a loading failure the client synthesised, or a result made by hand).
- A tree node (`aicad.tree.part_tree`) is `{path, class, source, params, process, material, ports, features, children}`. `process` and `material` are the part's effective ones, `{"value", "inherited", "from"}`, where `from` is `"own"`, the ancestor's path, or `"project"`; a material also has its `density` (left out when the name is unknown). The anonymous material (`[material] density`) reads `"default"`, as in `inspect` and `measure`.
- *Milestone 2 adds to the tree node* (additive: the schema stays 1, and a reader of 1d's keys is unaffected, with one exception: a `Box`'s or `Cylinder`'s feature `roles` are canonical since M2a, and its 1d alias list is `list(aliases)`, below) *(M2 decision, confirmed 2026-09-28: nothing is renamed or removed until the aliases go in M3, so the reply contract of §5.6 holds)*:
  - `kind`: `"part"` or `"assembly"` (a deprecated `Part` with children reads `"part"`).
  - `placement`: how the parent placed this node: `null` for the root; `{"by": "origin"}` (unplaced); `{"by": "at", "at": [q, q, q], "turn": q}`; `{"by": "on", "ref": path, "offset": [q, q], "lift": q, "turn": q}`; `{"by": "joint", "anchor": path, "moving": path, "offset": [q, q, q], "turn": q, "flip": bool}`; each with its `source`. `q` is a quantity. *(M2a Task 11: the recorded tree reads it from the recorded placements and joints, so a failed build shows it too; `{"by": "origin"}` has no `source`. A built result's tree takes the evaluated records, so a hole-pattern joint given no `turn=` shows the one candidate turn it took; where it was not evaluated (a recorded tree, or a build that stopped, e.g. at `ambiguous-joint`) its `"turn"` is `null`, since nobody chose one, and `inspect` reads `turn auto`.)*
  - `features` include datums (`"type": "Datum"`; the implicit `origin` is not listed). A feature's `roles` are its instance's roles, keyed sides included (`["start", "end", "side[+u]", …]`), and a `Box` or `Cylinder` adds `"aliases": {"top": "end", …}`. *(roles: canonical since M2a; the 1d alias list is `list(aliases)`, in declared order: a changed meaning of a 1d key, recorded in §3.7.)* A pattern feature adds `"count"`.
  - A part pattern appears as one child per instance (`bookshelf.posts[0]` …), each with `"pattern": "bookshelf.posts"` and `"index"`.
  - A port adds `"kind"` (`"face"`, `"datum"`, `"frame"`, `"pattern"`) and `"ref"` (the path it names). `"face"` keeps the same path for every kind, deprecated until the next schema version (§3.7). A pattern port adds `"count"`.
- `BuildResult.to_dict()` adds `"guides"`: the URIs of the design guides that match the processes and materials in the tree (§6), `[]` when none do.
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
max_round_top = "5mm"    # a round top (hole D), or a round underside rising from the plate (fillet r), this wide or less prints
build_volume = ["220mm", "220mm", "250mm"]

[fits]                   # the catalog's fit allowances, shared by every process
clearance = "0.3mm"

[materials.walnut]       # a named material; overrides a built-in one of that name
density = "0.65g/cm3"

[material]               # the anonymous default material (back-compat)
density = "1.24g/cm3"
```

- `[project]`: `process` and `material`, the defaults for every part that sets neither itself nor inherits one (§3.1).
- `[fdm]`: nozzle diameter, layer height (> 0 and at most the nozzle, else `bad-profile`; the overhang lint's first layer and the mesh tolerance), min wall, max overhang angle, max round top (the widest round top, or round underside reaching the plate with its steep part within its radius of it, that prints without support: a hole's diameter, a fillet's radius, a rounded box corner's radius; a round underside off the plate or steep any higher warns at any width; default 5mm, §4.2 `potential-overhang`), print direction (default +Z) and build volume. `[printer]` is the same section under its old name; having both is `bad-profile`. Missing keys default to a generic 0.4 mm FDM printer.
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

The profile passed to `build()` is the *active* profile for the whole run: recording, evaluation, lints and checks. Catalog helpers that take a profile (`clearance()`, `fit()`, for a bearing or a plain diameter alike) default to it, and to `Profile()` outside a build.

**Printed as modelled.** Each part is printed in the pose its own `build()` models it in, in its own origin frame, never in the pose a placement or joint puts it in. The lints (`thin-wall`, `potential-overhang`, `exceeds-build-volume`) and the `min_wall`/`max_overhang` checks therefore measure each part's body as modelled, before its assembly moves it. A lid jointed upside down onto its case is checked as it was modelled, and printed. Only reported locations are mapped into the assembly. `no_interference`, `fits` and `gap` are about the assembly, so they measure the placed parts.

## 5. Engine

### 5.1 Pipeline

load file → create the root `Part` or `Assembly` with params and overrides → run `build()` recursively to produce the feature graph → evaluate each part's features (datums included) in the kernel adapter, in its own origin frame → tag topology → place children (`.at()`, `.on()`, joints, in dependency order) → run diagnostics → run part tests → produce outputs (summary, renders, measurements, exports).

### 5.2 Stable references

**This is the core technical risk of the project.** It is built and tested first (§10, milestone 0).

- Each primitive and feature tags the faces and edges it produces with a role. For example, `Box` produces `top/bottom/front/back/left/right`, `Holes` produces `wall` (every hole wall) and, for blind holes, `bottom`, and an `Extrude` produces `start`, `end` and `side[key]` (§3.4).
- **Derived roles are registered by op (decided in milestone 1c).** `ops.DERIVED_ROLES` maps each op that makes derived faces to its roles: `holes` → `{wall, bottom}` (from M2, also `start`: the ceiling under an overhang, §3.4), `fillet` → `{faces, face}`, `chamfer` → `{faces, face}`, `shell` → `{inner, rim}`; from M2, `extrude_cut` → `{side, end, start}` (`start`: the ceiling under an overhang, §3.4), `revolve_cut` and `loft_cut` → `{side, end}`, `split` → `{below, above}`, `draft` → `{faces}`. An add operation's `start`, `end` and `side` are primitive faces. It is keyed by op, not a flat set of role names, because a role name alone does not say whether a face is derived: a blind hole's `bottom` is derived, `Box.bottom` is a primitive face. A tag is derived when its feature's op lists its role, or when it has a `source`. A meta-test runs every public op and checks that each role it produces is a primitive's or registered for that op.
- **Blind holes (milestone 1c).** `Holes(diameter, depth=None, at=None)`. With `depth=None` a hole goes through the body. With a `depth` it ends `depth` below the face in a flat face tagged `bottom`, a derived face. A depth that reaches the far side of the body (equal to its thickness or beyond) is a through hole there: the cut drops the tool's end, so that hole has no `bottom` face (`holes.bottom` then resolves to an empty set, naming the Holes feature). `depth` comes second, so `Holes(*insert_hole(M3_HEATSET))` is a blind hole for the insert.
- **How tags are represented (decided after milestone 0):**
  - **Tags point at feature-graph objects, not names:** `Tag(feature=<node>, role, source=None, key=None, index=None)`. From M2, `key` is a sketch edge's key (`side[+u]`: `Tag(<post>, "side", key="+u")`) and `index` a pattern instance (`standoffs[2].top`: `Tag(<standoffs>, "top", index=2)`); an alias (`top` of a `Box`) is a second name for the same tag, not a second tag. The feature is its node in the feature graph (§3.2), compared by identity. Renaming an attribute never re-keys internal tracking, and paths are never parsed.
  - **Derived faces record where they came from in `source`,** which holds a tag, or a tuple of tags for faces between two others. Faces are never named by concatenating strings. Examples:
    - a shell's inner faces: `Tag(<shell>, "inner", source=Tag(<base>, "bottom"))`
    - a fillet face: `Tag(<round>, "face", source=(Tag(<base>, "top"), Tag(<base>, "front")))`
    - edges, and chamfers later, use the same pattern: an edge is where two tagged faces meet.
  - **Paths are only a view of the tag.** The dotted path (`bracket.base.top`, `shell.inner[base.bottom]`, `standoffs[2].top`, `stock.side[+u]`) is computed from the graph and used only for display, for lookup (CLI/MCP arguments), and on disk. It is never used as an identity.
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
  - `.on()`, `Holes`, datums and joints locate a face by its **nominal frame**: the frame (centre, u, v, n) the face had when its primitive created it. That frame is carried through every op and move.
  - Unrelated edits to the same face (a boss elsewhere on `base.top`, a hole, a fillet) therefore never shift existing holes or placements. This is exactly what the §8.5 modification tasks test.
  - Derived faces (fillet faces, hole walls and bottoms, shell rims and blends) have no nominal frame and fall back to the current face's centroid frame.
  - **Shell inner faces are the exception (milestone 1c).** An inner face offset from a single face with a nominal frame, `Tag(<shell>, "inner", source=<tag>)`, gets a nominal frame of its own: the source face's frame moved by the thickness along −n, then flipped so that n points out of the inner face (into the cavity). v is kept and u is reversed with n, so the frame stays right-handed; this matches the centroid frame's axes, so offsets on `inner(...)` read the same as before. Editing one feature placed on an inner face therefore no longer moves another one. Inner faces offset from a curved face, or blending between two faces, keep the centroid fallback.
  - Consequence: an inner side wall anchors at the *outer* wall's mid-height, not the cavity's. With a floor and an open top, an inner wall spans z = t..h, but its anchor sits at h/2, not (h+t)/2.
  - A face grown by a merge (e.g. two flush boxes fused) keeps each source tag's own nominal frame, so `.on(a.top)` and `.on(b.top)` anchor at the centres of `a` and `b` respectively, not at the merged face's centre.
  - Frames move rigidly with their part. After a joint or placement, a child's in-plane orientation (u, v) is intrinsic to the part: it is rotated with it, not re-derived from world "up". Every frame is computed in its part's own origin frame; placing the part moves it.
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

**Milestone 2 reference kinds.** Each is a new way a reference resolves; each gets the M0-style tests and fuzzing of §8.8 before anything is built on it.

- **Datums** resolve to a frame, never to faces. `self.origin` is the part's own identity frame. `Datum.offset(plane, h)` is `plane`'s frame (a datum's, or a face's nominal frame) moved `h` along n; `Datum.frame(...)` is computed from its `ref`'s frame as §3.3 says. A datum is evaluated in timeline order with the features, so a face-based datum sees the face as it is at that point, and it is frozen from then on: a later feature on its face never moves it. A datum is never empty and never consumed. In a path it is `bookshelf.levels[3]`; `measure` gives its `.center` and `.normal`, `inspect` its frame.
- **Operation tags** come from the builders' own history, as the M0 tags do:

  | operation | builder (OCCT) | `start` | `end` | `side[key]` |
  |---|---|---|---|---|
  | `Extrude` | `BRepPrimAPI_MakePrism`; with `taper`, that prism then one `BRepOffsetAPI_DraftAngle` tilting every side about the sketch plane | `FirstShape()` (tapered: then its `Modified`) | `LastShape()` (tapered: then its `Modified`) | `Generated(edge)` / `Shapes(edge)` (tapered: then its `Generated`) |
  | `Revolve` | `BRepPrimAPI_MakeRevol` | `FirstShape()` (partial only) | `LastShape()` (partial only) | `Revol().Shape(edge)`; where MakeRevol rebuilt that face, its one image among `Generated(edge)` |
  | `Loft` | `BRepOffsetAPI_ThruSections`; each planar side then rebuilt as a plane | `FirstShape()` | `LastShape()` | `GeneratedFace(edge)` of the key's edge in each section but the last (one face per segment of a ruled loft); unkeyed, plain `side` for every face `Generated` from a section edge |

  An add `Extrude` of a `rect` or `circle` sketch (and so every `Box` and `Cylinder`) is built with `BRepPrimAPI_MakeBox`/`BRepPrimAPI_MakeCylinder` instead of the prism, with the cylinder's seam at the sketch frame's u. Its faces are read from the builder's own accessors (`TopFace()` is `end`, `BottomFace()` `start`, a box's four side faces `side[±u]`/`side[±v]` by their axis in the sketch frame, a cylinder's `LateralFace()` `side`), never matched by geometry: a primitive has a known layout, so there is no arbitrary history to match against. This keeps a 1d `Box`'s topology exactly (face order and orientation, and so the kernel's behaviour downstream and exports), and a 1d `Cylinder`'s wherever its frame's u is OCCT's default x (e.g. on a `top`); elsewhere the seam moved to u, so a Cylinder later cut across its old or new seam can differ in face count and fingerprint from 1d (bodies are source-keyed, §5.3, so nothing stale is served), and `tests/kernel/test_primitive_prism.py` checks that it gives the same faces, tags and frames as the prism route, in turned and tilted frames and after the M0 operations. Cuts and the other sketch kinds use the prism *(M2 decision, 2026-09-29)*.

  A tapered `Extrude` (`taper != 0`) is never the box or cylinder route. A tapered circle is the cone primitive, `BRepPrimAPI_MakeCone` (radius r at the sketch plane, `r − depth·tan(taper)` at the far end; axis n, or −n for a cut tool; its x the sketch frame's u, so the seam is at u), its faces read from the builder's own accessors (`BottomFace()` `start`, `TopFace()` `end`, `LateralFace()` `side`), exact up to where the taper closes; radii within 1e-7 mm of each other (which `MakeCone` refuses) are `feature-failed` *(M2 decision, 2026-09-29)*. Every other sketch is the straight prism, whose faces are named as above, with every side then tilted by `taper` in one `BRepOffsetAPI_DraftAngle` (neutral plane the sketch plane, pull direction the sweep direction), each face named through the draft's history, every face exactly once; `tests/kernel/test_taper_cone.py` checks the two routes give the same faces, tags and frames. `LocOpe_DPrism` is not used: the M2b spike found it rounds every corner that moves outward into a cone no key names, rounds reflex corners, and splits a tapered circle's cone in three *(M2b spike, 2026-09-29)*. Each tapered side gets the face-frame rule's frame of its actual, tilted face. A cut's tapered tool is swept along −n, so a positive taper narrows toward the floor (a drafted pocket). A through tool reaches past the far side of the material below it — for a narrowing taper, the body inside the sketch's own straight footprint; for a widening one, the whole body — by 1 mm or a twentieth of the margin before the taper closes, whichever is less, so a through cut builds wherever the blind cut to the body's far side does *(M2b Task 2, fix round 2: a quarter failed a nearly circular slot 3% short of closing)*; a through cut's errors name no depth. Footprint reach is conservative: it counts all the material under the straight footprint, so a through cut is refused as closing even where the material that sets its reach lies outside the narrowing tool (a thin wall under the footprint's rim, deep below a plate), which the tool would never touch; a blind cut to the depth needed builds. A through cut that leaves its tool's `end` face in the body (its reach came back short: the `Common` giving the material under the footprint is checked, and falls back to the whole body when it reports a failure) is `feature-failed` (`the tool stops short of the body's far side, leaving its end face inside the body`), never kept as a pocket; one whose boolean fails with its tool narrowed to within a tenth of its width gets the narrowing cause. A taper closes a section at its inradius (§3.4); for a `points` polygon, at the first inward offset (sharp corners) at which the section changes shape: an edge collapses, a neck pinches it in two, or it vanishes. `DraftAngle` has limits aicad reports rather than builds around, each measured (M2b Task 2): it leaves a face untouched at 1e-4 rad or less (a smaller taper is `feature-failed`, never built straight); it failed a slot whose straight part is under about 0.15 of its width narrowed below 1/21 of its width (as its drafted circle did), a 4 × 2 mm and a 6 × 4 mm slot widened to 21 times their width (a 20 × 2 mm slot built to 100 times) and D shapes widened about 34–36 times, which are `feature-failed` with the §5.5 cause; rects and regular polygons built to 100 times. A drafted result whose only faults are curved drafted faces failing `BRepCheck` on their own is repaired with `ShapeFix_Shape`, taken only when the repair keeps the volume (1e-9) and maps every face one to one through its history; any other invalid result is refused.

  A `Revolve` turns its sketch about the axis line of its own placement frame (turn included), each pattern instance about its own. Its sides are read from the sweep itself, `MakeRevol.Revol().Shape(edge)`: at 360deg `MakeRevol.Generated` reports an edge square to the axis as deleted though its disc is in the solid (the M2b spike). Where MakeRevol rebuilt a swept face (a vertex on the axis leaves a cone a degenerate apex edge), the side is that face's one image in the solid among `Generated(edge)`. An edge on the axis sweeps no face (the sweep's shape is null, and only `IsNull()` is asked of it: its `ShapeType()` crashes OCCT); its `side[key]` is known with no face, and reads `never produced (edge 3 lies on the revolve axis, so it makes no face)`. OCCT's limits, measured by the M2b Task 3 fuzz, are refused (`feature-failed`, with the cause), never built: an angle within 1e-9 rad of a whole turn (MakeRevol closes it, its start and end one face: use 360deg); a straight edge a little off parallel (square) to the axis, which OCCT sweeps as a cylinder (a plane) rather than the cone it is, changing the volume (an edge 1mm long whose ends differ by 2e-4mm in radius; each straight edge's swept surface is checked against its ends, within 1e-7mm); and an edge within a hair of the axis but not on it, from which OCCT sweeps nothing. **The cap-frame rule** (a revolve's, and a loft's, `start` and `end`): a cap's nominal frame is its section's frame, `flipped()` when the solid lies on that frame's +n side, so its n points out of the solid; `start`'s section is the sketch frame, `end`'s the sketch frame turned `angle` about the axis line, so both turn with the feature. The side is judged from a point of the solid: the sketch face's centroid turned a little (a degree, or half the angle) into the sweep, about the axis. A cut `Revolve` builds its tool as an add is, then cuts it: its `side[key]`, `start` and `end` become the groove's faces where they lie in material, derived (`DERIVED_ROLES["revolve_cut"]`, no nominal frame); a cap left with no face (the opening, on or outside the body's surface) is dropped from the history, as an extrude cut's opening is, and reads `never produced (the cap is the groove's opening, which has no face)` *(M2b Task 3, 2026-09-30)*.

  A `Loft` builds each section's face in its own placement frame (turn included) and refuses, before building, two neighbouring sections in one plane or any two that touch or cross (`feature-failed`, `loft sections 0 and 1 share a plane` / `cross`). A two-section loft is ruled. Each wire is handed to `ThruSections` running the same way round along the loft (counterclockwise about its n, reversed where the loft travels along the other side of it); keyed, each starts at the first section's first key, so the builder pairs the edges by key (`CheckCompatibility(False)`), and each keyed side is checked to join that key's edge in the sections it spans (a ruled side's edges are the sections' own; a smooth side must be in `Generated` of each). A keyed section facing the other way along the loft (its keys running the other way round) cannot be paired by key and is refused, saying so; every circle has its seam lined up, carried round the loft from the first polygon's first vertex (or the first circle's seam) by the least turn between section planes, since a seam turned with its section would twist the loft (a cone into a hyperboloid of another volume; rect → circle moved by 4e-4 and grew a sliver face) (M2b Task 4, fix round 1). After building, `BRepAlgoAPI_Check` finding a self-intersection is `feature-failed` (`loft sides cross each other between sections 0 and 1 (...)`); a twist whose sections stay simple (a square into a square turned 150deg) builds. OCCT makes every loft side a B-spline (the M2b spike); each one whose poles lie within 1e-7mm of a plane is rebuilt as a true `Geom_Plane` face, and every straight edge between planes as a fresh line (with ThruSections' edges, a thick solid opening such a side left the solid whole), substituted with `BRepTools_ReShape` and its tags carried through that recorded substitution (`ReShape.Value`), never re-matched by geometry; so a loft side takes a placement, a draft, a shell opening and a coplanar merge. A planar side with one face gets the face-frame rule's frame; `start` and `end` follow the cap-frame rule with the first and last sections' frames. A cut `Loft` builds its tool as an add is and cuts it: its faces are derived (`DERIVED_ROLES["loft_cut"]`), a cap with no face (the opening) is dropped and reads `never produced (the cap is the pocket's opening, which has no face)`. A loft is never a feature pattern: a section placed `.at_each()` or `.on(pattern)` is `bad-feature-args`; its repetition is a part pattern *(M2b Task 4, 2026-09-30)*.

  The sketch builds its wire with each edge mapped to its key before the sweep, so a side is named by key, never by edge order. For a loft, aicad orders every section's edges by key, so the builder pairs them by key. A cut operation builds the tool the same way, cuts it (`BRepAlgoAPI_Cut`), and carries the tool's tags across the cut: the tool's `side[key]` becomes the pocket wall, its `end` the floor; its `start` is left outside the body. Then booleans, fillets, chamfers and shells carry these tags as they carry any tag.
- **Frames of operation faces.** An add operation's planar side faces get nominal frames when they are made, by the face-frame rule, as a primitive's do. A placed add feature's `end` (a `Box`'s or `Cylinder`'s `top`) takes the placement frame moved along n by the depth (the height), and its `start` (`bottom`) the placement frame `flipped()` (n and u reversed, v kept), mirroring a cut's floor and ceiling. So a feature turned by `.on(…, turn=)`, `.at(…, turn=)` or a turned datum has end faces that turn with it, and an offset on them (`Holes(at=…)`, `.on(bar.top, offset=…)`) runs along the feature, not across it. With no turn, on a face or datum whose frame follows the face-frame rule, this is exactly the face-frame rule's frame, so the tables above are unchanged *(M2 decision, 2026-09-28)*. A cut's floor (`end`, blind) gets a nominal frame like a shell's inner face: the sketch's frame moved by the depth along −n, with n unchanged (it faces out of the pocket), so a feature placed on the floor keeps its place when an unrelated pocket changes. Pocket walls have no nominal frame (centroid fallback), like hole walls. A cut's or hole's `start` under an overhang (§3.4) gets the sketch's (the drilling frame's) frame flipped: on the sketch plane, n = −n, v kept, u reversed, so a feature placed on the ceiling keeps its place *(M2 decision, 2026-09-28)*.
- **Split pieces.** `Split` cuts every named face in one `BRepFeat_SplitShape`, fed the edges `BRepAlgoAPI_Section` makes on each face from the datum's plane, and reads the pieces from its `Modified(face)` history, never by geometric matching *(M2b spike: the BOP splitter, `BRepAlgoAPI_Splitter`, maps a face to a compound rather than its pieces, can return a compound instead of a solid, and a plane in the face's own plane broke the solid)*. Each piece keeps every tag of its source face (the set grows, as §5.2 "Split" says) and gains the plain `Tag(<split>, "below" | "above")` (what `split.below` names, as a fillet's faces carry `faces` beside `face[a, b]`) and `Tag(<split>, "below" | "above", source=t)` for every tag `t` of its source face, by which side of the plane its centroid lies; each piece is then checked to lie wholly on that side (within 1e-6mm), else `feature-failed`. A query's source matches as a query (`Tag.matches`, element-wise for a pair): `split.below(post.stock.side)` names the pieces of every side and `split.below(standoffs.side)` those of every instance, while a concrete source matches only itself; so `shell.inner(box.side)` likewise names the inner faces of every side. The pieces are derived faces with no nominal frame. The volume is unchanged (checked, 1e-9 relative). The edge between two pieces of one face is marked a crease (C0), since SplitShape makes it smooth and `DraftAngle` spreads across smooth edges. `fuse`'s coplanar merge (`ShapeUpgrade_UnifySameDomain`) is given `KeepShape` for every edge shared by a `below` and an `above` piece of the same split, so a later fuse never joins the pieces again (without it the merge silently undid the split).
- **Draft.** `BRepOffsetAPI_DraftAngle`, one `Add` per face, pull direction the neutral plane's n, each face's OCCT angle taking the sign of its side of the neutral plane (a positive OCCT angle moves a face on the n side into the material, the M2b spike). DraftAngle reports a drafted face as `Generated` from it and its neighbours as `Modified`: the drafted faces keep their tags (added through their `Generated` image) and gain `Tag(<draft>, "faces")`, every other face keeps its tags through `Modified`, and a result face left untagged is `feature-failed`. DraftAngle also tilts every face joined to a drafted one by a smooth edge (reported `Generated`): refused, as is any face nobody named whose `Modified` image's plane normal turned (more than 1e-9 rad; the image comes from the history, the normals only validate it). When the builder is not done, the face at fault is the drafted face next to the shape `ProblematicShape()` names, and the cause (`explain.explain_draft`) the neighbour the tilted plane would cut away whole: `draft 75deg failed: b.side[+u] cannot tilt 75deg; its neighbour b.start would have to shrink past zero`. After building, each drafted face's plane is checked against the rule (its source's horizontal direction turned to stand at the angle from n, 1e-9 rad, through its line on the neutral plane, 1e-6mm), else `feature-failed`. A tag whose every face was tilted drops its nominal frame and falls back to the centroid frame, which is not `missing-frame`: the plane really changed. It is recognised from the tag table alone (`evaluate._is_tilted`): every face carrying the tag also carries some `Tag(<Draft>, "faces")`, so a cache round trip keeps it. Evaluation drops such a tag's frame after every feature (`tagged.drop_tilted_frames`), not only after the draft: a cut that later consumes the undrafted face of a partly drafted tag would otherwise leave its frame stale, and a placement on it half-buried; `_flat_frame` never reads a frame of a wholly tilted tag either *(M2b Task 6, fix round 1)*. A positive draft that moves a face outward is noted on the part's local body (`LocalBody.notes`, cache entry format 5) and reported as the `draft-reduces` warning, so a cache hit reports it too. A tag with an undrafted face left (a post's `side[+u]` above the knee) keeps its frame, which still lies on that face. Scoped selectors read the normals recorded when their feature was applied (`record_roles`), never the current ones, and a datum taken before the draft keeps its frozen frame *(M2b Task 6: the nominal-against-current tests of the M2a carry-over)*.
- **Shell** *(M2 decision, 2026-09-30: tighten mis-ranged edges, refuse the rest)*. `BRepOffsetAPI_MakeThickSolid::MakeThickSolidByJoin`, join `GeomAbs_Arc`, tolerance 1e-3 (`ops.SHELL_TOL`); tags come from its own `Generated`/`Modified` history (`inner[...]`, `inner[between(a, b)]` for a rolled face at a concave edge, `rim`). OCCT can return a valid solid with an edge looser than `ops.LOOSE_EDGE` (1e-2mm) that the input did not have, and a later boolean snaps its vertices onto such an edge's inflated vertex (a revolve's side 0.25mm off its plane). Every such edge found (the ops fuzz, and a hunt of revolve-then-shell programs) was the line along a cone's inner offset where it meets the rolled face at the cone's foot, its line and the cone's pcurve stopping 0.02-0.4mm short of its vertices while the rolled face's pcurve spans them: right geometry, wrong range. `kernel.tighten` extends that edge's range to its vertices' own parameters on its curve (and the pcurve that follows it), lets `BRepLib::SameRange`/`SameParameter` reparametrize the other pcurve, and resets the tolerances to what the geometry needs; no surface, face or vertex moves, so the history and every tag stand. It acts only on edges the op made, only when each vertex lies on the curve's line (1e-7mm), no further along it from the curve's end than the edge's own tolerance (the gap it already covered; one end may move in, as the line can overshoot one vertex and stop short of the other), and each pcurve either spans the vertices or follows the curve exactly, never loosening an edge or vertex the input had, and the result is kept only if it then measures tight (`tighten.edge_gap`: vertex to curve end, curve to each pcurve, measured, not the tolerance flag, within `SHELL_TOL`; no edge or vertex above the limit), is valid, and has the same volume. Anything else is `feature-failed`: `OCCT left an edge near (x, y, z) 0.21mm loose (its curve does not meet its vertices and faces), which later features would snap onto, and it cannot be tightened (<why>): try another thickness or opening`. Tried and rejected, on the corpus and the loose fuzz shells: a smaller tolerance (1e-4 to 1e-6), `Intersection`, `SelfInter` and `RemoveIntEdges` (still loose, or not done); `BRepOffset_MakeOffset` directly (the same algorithm, the same result); `GeomAbs_Intersection` (no rolled faces, but on these shells mostly not done, unchanged or invalid, and where it built, a wall of the wrong volume, 5366mm3 against 3112mm3); `MakeThickSolidBySimple` (cannot remove faces); forced `SameParameter` and `ShapeFix_Shape` alone (leave the tolerance, since the 3D curve is short). Measured in `.superpowers/sdd/shell-tight-report.md` and held by `tests/test_shell_corpus.py`: realistic shells (enclosures, standoff covers, cups, knobs, lofted bins, drafted boxes) never left a loose edge, before or after; the revolve hunt's loose refusals fell from 24 to 2 of about 800 shells that otherwise build. *(M2b hardening, 2026-09-30)* OCCT can also return a solid that reads valid whose shells cross (a box shelled open at the floor of a pocket in its bottom came back as a sealed box-shaped void with the pocket's walls running through it); any two shells of a solid within `SHELL_TOL` are `feature-failed`: `OCCT left the hollow's wall crossing the body's own surface near (x, y, z), so the openings do not open into the hollow: try another thickness or opening` (`ops._require_apart_shells`); two shells whose distance OCCT cannot measure are refused too. *(M2b hardening review, 2026-09-30)* An opened shell adds no shell to the solid: a result with more shells than its input left a sealed void no opening reaches (a dumbbell opened at one end, its neck no wider than twice the wall), and is `feature-failed`: `OCCT left a sealed void near (x, y, z) that no opening reaches (the solid has 2 shells, it had 1): …; use a thinner wall, or open that part too`.
- **Pattern instances.** Each instance is evaluated as its own feature application (or, for parts, its own placement of one cached body) and tagged with its `index`. `standoffs.top` is the union over instances; `standoffs[2].top` one instance. Indices come from the pose list, never from geometry, so a size change never renumbers them.
- **Scoped selectors** (`feat.face("-z")`) resolve at build time against the nominal frames of `feat`'s own role tags, in the part's own origin frame, and are then an ordinary role reference. A role without a nominal frame takes part only through its current planar normal; curved roles never match. Each role's normal is recorded, per feature and instance, when the feature is applied (an add tool's before its fuse), kept through the build cache, and is what the selector chooses from, so a later feature that consumes the chosen role makes the selector the no-face error with its cause and never retargets it *(M2 decision, 2026-09-29)*.
- **Port frames and joints.** A face port's frame is the face's nominal frame (or centroid frame); a datum or frame port is the datum's frame; a pattern port's frame is at the centroid of the hole centres on the drilled plane, with the drilled face's u and v. A joint moves the moving part by the rigid motion that takes its port frame onto the anchor frame turned and offset as §3.6 says (`mate_transform` of 1d, generalised: offset, turn, flip). Joint and placement transforms apply to whole parts and never touch a part's tags.

Frames of the M2 roles, in the default pose (on the part's origin, no `.on()`):

| feature | role | n | u | v |
|---|---|---|---|---|
| origin, `Datum.offset(origin, h)` | — | +z | +x | +y |
| `Datum.frame(normal="+y")` | — | +y | −x | +z |
| `Extrude(Sketch.rect)` | start | −z | −x | +y |
| `Extrude(Sketch.rect)` | end | +z | +x | +y |
| `Extrude(Sketch.rect)` | side[+u] / side[−u] | +x / −x | +y / −y | +z |
| `Extrude(Sketch.rect)` | side[+v] / side[−v] | +y / −y | −x / +x | +z |
| `Extrude(Sketch.circle)` | start / end | −z / +z | −x / +x | +y |
| `Extrude(…, cut=True)` on a Box's top | end (floor) | +z | +x | +y |
| `Extrude(…, cut=True)` on a Box's top | side[+u] (wall) | −x (into the pocket) | centroid frame | centroid frame |

The `Extrude(Sketch.rect)` rows equal the `Box` rows above, since a `Box` is that extrude.

### 5.3 Caching

*As built in milestone 1c (`aicad.cache`).*

- **What is cached:** each part's own **local body**: its `TaggedShape` as modelled, in its own origin frame, before any placement or joint moves it. Children come from their own entries, and placements and joints are re-applied on every build, so moving a child re-runs no geometry. An `Assembly` has no body; its entry is only its children's keys. The instances of a part pattern share one key, so the body is built once and placed N times. `build(part, cache=BuildCache(...))` and `build_file(..., cache=...)` use a cache; `BuildResult.cache` lists the hits and misses by part path, whenever a cache was given: a part whose own body fails is a miss, and a build that failed before evaluating (a loading error) has empty lists.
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
  - the **profile fields the part read** while it recorded, with their values under the profile it was recorded under (*profile-field keying*, milestone 1d). `Part.record()` wraps each part's own `build()` in `aicad.profile.recording_reads()`, and every read of a `Profile` field inside it (a catalog helper such as `clearance()` or `fit()` reading `fits`, or user code reading `active_profile().density`) is noted; a nested child's recording collects its own. So a part that calls `clearance()` is keyed on `fits`, and a part that reads no field is keyed on none: changing a field only the lints read (`min_wall`, `max_overhang`, `max_round_top`, `layer_height`, `print_direction`, `build_volume`, and the project's default `process`) keeps every part a hit, as does changing a field only `mass()` reads (`material`, `materials`, `density`), and changing `fits.clearance` misses the parts that read `fits` and their ancestors (through the child keys). A value a parent derives from the profile reaches a child only as a param or as keyed plain-data external state, both in the child's key (a child reading `self.owner` in its `build()` is an `owner-read` error, §3.2, and handing it a part, a function or another object makes it uncacheable), so the child misses too when that value changes. Mutable module globals are not supported by the cache: a child reading a global its parent's `build()` set (`G["d"] = clearance(M3)`) is keyed on neither. Reads that bypass attribute access (`vars(profile)`, `profile.__dict__`) are not seen, and not supported. Module-level reads happen at import, outside any build, under the default profile, so they depend on nothing in `project.toml`.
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
- **Identity in memory, paths on disk.** Live tag tables hold feature-graph nodes and OCCT face handles, neither of which can be saved as-is. The disk cache stores each face as its index in a canonical face ordering (`TopExp.MapShapes`), mapped to tag *paths*, with the nominal frames of live tags (tool-primitive and consumed tags are pruned) and each tag's change history. Loading resolves the paths back to nodes in the freshly recorded feature graph. A `Box`'s or `Cylinder`'s tag is written under its alias (`base.top`, not `base.end`, and `base.front` with no key), as before M2a, and a loaded alias is normalised back to the canonical tag, so entries and headers read the same as in 1d and the entry format did not change *(M2a Task 4)*.
- Editing one part rebuilds only that part and the parts that depend on it.

### 5.4 Determinism

Part files are plain Python, and v1 does not sandbox them. Instead, builds are **deterministic by contract**: `build()` and `checks()` must not use randomness, the clock, network access, or file reads outside the project. Project data files must be read with `aicad.read_project_file(path, mode="text"|"bytes")`. It resolves the path against the project root, refuses paths outside it (`bad-project-path`), and records the file's hash as a dependency of the part that is recording, which puts it in that part's cache key and, through the child keys, in its ancestors' keys. Any other read, such as a raw `open()`, is invisible to the cache and breaks both caching and determinism. Given the same inputs (§5.3), a build must produce the same geometry.

`aicad.determinism.check_determinism(target)` (behind `aicad test --determinism`) loads the target and builds it twice, each a fresh import, and compares **geometry fingerprints**: a sha256 over `describe(built)`, a canonical description of every solid (part path, volume, bounds, and each face's surface type, area, centroid, planar normal and tag paths), with every float rounded to 1e-6. Tag paths name faces canonically (`base.end`, `base.side[+u]`, never the aliases `base.top`, `base.right`), so a `Box` and the `Extrude(Sketch.rect(...))` it stands for fingerprint identically *(M2a Task 4)*. If either build fails with an error (an unsuppressed error stopped it, so it made no geometry), its own diagnostics are returned; failing checks and warnings do not stop the comparison. If the fingerprints match, the build is deterministic. If they differ, the two descriptions are compared again with a tolerance (`abs(a - b) <= 1e-6 * max(1, |a|)` per float), so values that merely straddle a rounding boundary are not a false alarm. Only a difference beyond it is a `nondeterministic-build` error, at the part's source, naming the first differing entry (e.g. `volume differs between two builds (1500.2 vs 1612.9)`). This check also runs in aicad's own CI over the example parts.

### 5.5 Error translation

Kernel exceptions are caught at the feature boundary. They are rewritten to point at the part path and user source line, with a plain-language cause where one can be determined.

Kernel ops raise `KernelOpError` with a diagnostic `code`: `feature-failed` (the kernel could not do it, or returned an invalid solid while reporting success), `no-effect` (the op ran but changed nothing), or `not-planar` (a placement, hole, datum, split, draft or joint reference resolved to a curved face where a flat one is needed). Every OCCT call inside an op, including history queries made after building, is covered. Raw OCCT exceptions never escape an op.

**Plain-language causes** (`aicad.kernel.explain`, milestone 1c). When an op fails, heuristics look at the input geometry for the likely reason and append it to the message; the diagnostic also carries it as `cause`. They name faces by their most specific tag and lengths with units, and they never raise (an explainer that fails gives no cause, and the message is unchanged):
- fillet: an adjacent face narrower than the radius (`fillet r=5mm failed: adjacent face plate.left is only 3mm wide`);
- shell: walls that leave no cavity, an earlier fillet (or, from M2b, a post or boss: any convex cylinder or sphere) thinner than the wall (a fillet's cause adds `or round that edge after the shell`), or *(M2 decision, 2026-09-30)* an opening that runs smoothly into its neighbour (`the opening box.body.top runs smoothly into box.high.face[...] (tangent along their edge), and a shell cannot open a face that blends into the next: shell first and round the rim after (Fillet(r, edges_of=<shell>.rim)), or leave that edge sharp`): OCCT's thick solid fails on it at any thickness (a box rounded on every edge); a loose edge left by the shell and not tightened says so (§5.2 "Shell");
- cut or fuse with no effect: the tool's and the body's bounds (the tool does not reach the body, or lies inside it). *(M2 decision, 2026-09-30, M2b Task 2 fix round 3.)* A fuse or cut is checked on tool-sized shapes only, never by differencing the body's volume: OCCT's volume integral of a body is off on freeform faces (8e-4 of a filleted chamfer), and on analytic faces trimmed by BSpline intersection edges (1.6e-5 of a pipe tee), and even exact integration of a body a boolean re-trimmed is noisy on the body's scale. *(M2 decision, 2026-09-30, M2b Task 2 fix round 4: each quantity is one boolean, the material sets the noise, bounds, per-instance effect.)* With body B, tool T and result R, each volume is one tool-sized boolean read to a relative accuracy of 1e-7 of that small shape (never the difference of two: the integral of a freeform Common is off by 2e-4 of a 0.05mm cube). First R must lie within the bounds of B (a cut) or of B and T (a fuse), beyond R's own tolerance plus 1e-6 mm, else `feature-failed` (`the result reaches …mm outside the body`). A fuse adds the material M = vol(T − B) and must lose none of T, vol(T − R) = 0, else `feature-failed` (`the fuse lost part of the tool`); a cut removes M = vol(B ∩ T) and must leave none of it, vol(R ∩ T) = 0, else `feature-failed` (`the cut left material inside the tool`). The defect is judged within max(1e-6·M, 1e-9 mm³), the material the boolean acts on, not the tool (a through cut's tool is as long as the body's diagonal, and 1e-6 of it hid a 1.4µm membrane left across a 500mm cut); when M is itself within the tool's noise, within that. These are checked first, so a wrong result is never reported as `no-effect`. Then a boolean whose M is within the tool's noise, max(1e-6·vol(T), 1e-9 mm³), had no effect. A fuse guards the shape it returns: a coplanar-face merge the guards refuse is dropped, as an invalid one is, for the un-merged union. A pattern's instances are checked as one tool, overlapping instances fused first, and then each on its own, as one at a time would (§5.2): an instance none of whose faces is left, or whose own effect is within its tool's noise — vol(Tᵢ − B) for a fuse, vol(B ∩ Tᵢ) for a cut, less what the earlier instances whose bounds meet it took — is `no-effect`, named `feature[i]` (an instance flush with the body keeps a face and is caught by the second).
- from M2b: a tapered extrude that closes (`taper 10deg closes a 40mm section 113.4mm from its start; depth is 150mm`; the section is twice its inradius, lengths to 4 significant digits; a through cut: `taper 20deg closes a 6mm section 8.242mm from its start; a through cut needs 26mm`, naming the pattern instance at fault), refused before any geometry is built; a loft whose sections cross or share a plane (naming the two); a draft face parallel to the neutral plane, one the neutral plane crosses, pieces of one face meeting off the neutral plane, or a draft angle steeper than a neighbouring face allows (`draft 75deg failed: b.side[+u] cannot tilt 75deg; its neighbour b.start would have to shrink past zero`), each naming the face at fault; a split plane that misses a face (`no-effect`, naming the face and the datum's offset from it).

**Debug.** Raw kernel tracebacks are only shown on request: `build(..., debug=True)`, `build_file(..., debug=True)` and a worker request with `"debug": true` (the CLI's `--debug`, in 1d) give each error diagnostic made from an exception a `detail`, its formatted exception chain. When OCCT itself raised (a `Standard_Failure` inside an op), that raw kernel exception is in the chain. When a builder merely reported it was not done (`IsDone()` false, the common case, as for the too-large fillet), OCCT raised nothing, so the `KernelOpError` records the builder and its status (`builder_status`), and the detail starts with it: `OCCT: BRepFilletAPI_MakeFillet: IsDone()=False, NbFaultyContours()=4, faulty contours [1, 2, 3, 4]` (a fillet's faulty contours; their `StripeStatus` is not asked, because that query can segfault inside OCCT; a chamfer's builder reports `BRepFilletAPI_MakeChamfer: IsDone()=False`). The text form prints it under the row, indented. Without debug, `detail` is absent from `to_dict()` and the text form is unchanged.

### 5.6 Crash isolation

OpenCascade can crash the whole process (a segfault was observed while fuzzing in milestone 1a). The warm MCP server must therefore never evaluate geometry in its own process. The CLI can run in-process, since a crash there only ends that one command.

*As built in milestone 1c:* `aicad.client.WorkerClient` (pure Python: it never imports OCP or the kernel) runs builds in a `python -m aicad.worker` subprocess, started lazily on the first request and reused.
- **Protocol:** JSON lines, schema 1. Every reply carries `"schema": 1`, and every reply to a request its `"id"`. A request is `{"id": n, "action": name, "cwd": str | null, "timeout": s | null, ...params}`: `name` is one of the actions of §6, `cwd` (the client's working directory; any action) is where the worker changes to first, and `timeout` (seconds, any action; the client sends its own timeout plus 10s, `aicad.client.WATCHDOG_GRACE`) is when the worker ends itself mid-request (*M2b close, 2026-10-01*): OCCT can spin forever in native code holding the GIL, so the watchdog is `faulthandler.dump_traceback_later(timeout, exit=True)`, whose own thread needs no GIL; it dumps every thread's stack to stderr and exits with status 1. The client kills the worker at its own timeout first, so normally only a worker whose client is gone (killed mid-request) gets there, instead of spinning on; a client stalled past timeout + 10s (Ctrl-Z, say) can wake to that EOF too, and reads an EOF at or after its deadline as a `kernel-timeout`, not a `worker-exit` *(final review)*.
  - `{"schema": 1, "ready": true, "pid": P}` once, at start.
  - `{"schema": 1, "id": n, "pong": true, "pid": P}` for a `ping`.
  - `{"schema": 1, "id": n, "progress": {"stage": "record"|"evaluate"|"lint"|"checks", "part": path, "feature": path, "source": "/abs/file.py:LINE" | null}}` while a build runs; `feature` only while evaluating a feature. After the build, an action other than `build` sends `{"stage": "act", "action": name, "part": <root path>, "source": null}` before it acts.
  - `{"schema": 1, "id": n, "result": BuildResult.to_dict() (§4.3), "text": str, "cache": {"dir": str | null, "entries": int, "memory_bytes": int}, "action": <output>}` to end an action that builds; `text` is the text form relative to the project root, and `build` has no `action`.
  - `{"schema": 1, "id": n, "action": <output>}` to end `test` or `catalog`.
  - `{"schema": 1, "id": n | null, "error": {"type": str, "code": "worker-error", "message": str, "traceback": str | null}}` for a request that cannot be served, and the worker carries on: a malformed one (bad JSON, an unknown action, a missing param, a param of the wrong type such as `overrides` that is not an object, a param the action does not take) has `type` `WorkerError`, a message naming the field and no traceback; an aicad bug has the exception's type and its traceback. The client raises either as a `WorkerError`.
  - A reply the worker never sent (a crash, exit, timeout or cancel) is made by the client in the shape of a `result` reply, with `"cache": null` in both places and `"action": null` (except for `build`).
- **Actions** (`aicad.actions.ACTIONS`, *milestone 1d*): a table of `name -> Action(fn, params, needs_build)`. `Worker.handle` is a lookup in it, and the params schema is checked in one place (`aicad.actions.validate`). Every `needs_build` action runs `build_file` (normally a cache hit) and then acts on that `BuildResult` in the same request, so it always sees the file as it is now: edit a part and `measure` it through the same client, and the new geometry is measured. An action's output carries `"schema": 1`; a user's mistake (an `AicadError` with a non-internal code: a bad expression, an unknown view, a build with nothing to render) is always an output `{"schema": 1, ..., "error": {"code", "message"}}`, never an error reply. PNGs are base64 strings in the JSON; exported files are written to disk and their absolute paths returned. `WorkerClient.call(action, **params)` is the client's generic entry point, and `build()`, `inspect()`, `measure()`, `query()`, `render()`, `export()`, `catalog()`, `test()` and `ping()` are thin wrappers.
- **Cancellation:** `WorkerClient.cancel()` may be called from any thread while a request is in flight. It marks the request cancelled and kills the worker (its whole process group, as a timeout does); the in-flight call then sees the worker's stdout close and returns a result with one `cancelled` error ("the request was cancelled; the worker was restarted"), named like a crash by the last progress line. It returns True, and then that request always ends `cancelled`, even if the worker's reply arrived as it was killed: the request ends atomically with `cancel()` seeing it in flight. `cancel()` restarts the worker **lazily**: the next request starts a new one, and a killed worker is never reused. It is a no-op returning False with nothing in flight, and during a cold start (while a new worker is still importing aicad, before the request is sent). Cancelling a `ping` gives the same `cancelled` result. `call()` refuses an `id` or `action` among its params (`WorkerError`), since the client sets both.
- **Isolation:** the protocol runs on private duplicates of stdin and stdout; fd 1 and `sys.stdout` point at stderr and fd 0 at `/dev/null`, so user code can neither write into nor read from it. `sys.exit()` in user code is a `user-code-error`, never the end of the worker. `faulthandler` dumps a crashing worker's Python stack to stderr.
- **Stages:** each progress line names what the worker is doing: `record` once as a part starts its `build()` (not again when a nested record returns to its parent, so a crash in the rest of the parent's `build()` names the last child to start recording), `evaluate` before each part's body and before each feature, `lint` once for the tree, and `checks` before each part's `checks()`. Before the first line the worker is loading the part file. A crash, exit or timeout is worded by the last stage reported: "while running build() of lid", "while evaluating lid.round", "while linting enclosure", "while running checks() of lid", "while loading parts/lid.py". Its path is the last feature (or part) reported, else the target, at that line's source.
- **`kernel-crash`:** if the worker dies of a signal mid-request, the reply is a result with one error naming it (`SIGSEGV`, or any other; `signal N` for one without a name). Only while evaluating does it blame OpenCascade and suggest other dimensions ("OpenCascade crashed while evaluating lid.round (SIGSEGV); the worker was restarted. Try different dimensions for this feature."); in another stage it says the worker crashed and points at native code that stage calls. The next request starts a new worker.
- **`worker-exit`:** if the worker exits without a signal (exit code ≥ 0), the error says so and points at user code, not OpenCascade: "the build worker exited (exit code 3) while running build() of lid; this usually means os._exit() or a native library abort in user code".
- **`kernel-timeout`:** if a request takes longer than the client's `timeout` (120s by default), the worker is killed and the reply is a `kernel-timeout` error, named the same way. The worker leads its own process group (`start_new_session`), and the whole group is killed (`aicad.client.kill_tree`), so a process user code started goes with it *(M2b close, 2026-10-01)*. Only a timeout (and `cancel()`) kills the group: a process user code started outlives a `kernel-crash`, a `worker-exit` or the watchdog's own exit (§10 carry-overs, **silent**). Only a timeout while evaluating suggests other dimensions; in another stage it suggests looking for a loop or a slow call there.
- The worker keeps one `BuildCache` for its lifetime (§5.3); its disk directory follows each request's project root. A target with no `project.toml` above it is cached in memory only, so no `.aicad/` appears next to loose files.
- The known OCCT segfault runs with the suite (marker `crash`): on macOS the worker routes fatal signals to a plain exit with the signal's number (`aicad.worker.quiet_fatal_signals`), so a crash leaves no crash report or dialog, and the client reads that exit code as the signal (`aicad.client.worker_returncode`; a part calling `os._exit(11)` itself would read as SIGSEGV). The crash path is also tested by killing the worker mid-build.

## 6. IDE surface (CLI + MCP)

Each MCP tool has a matching CLI command (`aicad <action>`). The CLI writes images to `out/`; MCP returns them inline and writes them to `out/` too.

As built in milestone 1d, the tools and commands are:

| Tool / command | Returns |
|---|---|
| `build(file, overrides?)` | a short part tree (as far as recording got, on failure too), diagnostics and check results. No images. |
| `test(dir?, determinism?)` | every `parts/*.py` main part's build; a helper module with no part is skipped; the CLI exits 1 on any failure (CI-friendly) |
| `inspect(file, path?)` | the part tree with params and their values, each part's process and material (and where each comes from), ports and features with source lines; or the part, feature, port or face at `path`. From M2a: each node's kind and placement, datums and their frames, patterns with their counts, a port's kind (and a pattern port's points), and what a scoped selector resolves to |
| `measure(file, expr)` | a value with units and where it was measured: `enclosure.lid.volume`, `enclosure.case.standoff1.top.center`, `distance(a.bottom, b.top)`, `angle(a, b)`, `bbox(x)`, `mass(x)` (per part material, §4.4); a bare part path also gives its process and material. From M2a, paths take instances, keyed sides, selectors and datums (`case.standoffs[2].top.center`, `bookshelf.posts[0].stock.face(-z)`, `distance(bookshelf.levels[0], bookshelf.levels[1])`). *(M2 decision, 2026-10-01, M2c Task 1)* A set of planar faces each bounded outside by one circle measures that circle's `.diameter` and `.radius` (`pipe_flange.hub.end.diameter`, whatever holes it has; located at its centre; different radii `ambiguous-measure`; a planar outline that is not a circle `not-measurable`); `bbox(x)` also takes a feature, a feature-pattern instance or a whole feature pattern (what it contributes: a face tagged only with it, or that instance, counts in full; a face also carried by another feature or instance, merged by a fuse, counts only inside its own tool, the solid it added or removed before the boolean, kept per feature and instance by evaluation, one per tool (a `Holes` with several `at` points has one per hole; `LocalBody.tools`): a tool that fills its axis-aligned box (a `Box`, an untapered rect) is kept as that box, and clipping to it is exact; one that does not (its volume short of its box's: a turned rect, a circle, a taper, a revolve) also keeps its solid, and the shared face is clipped to the solid itself, never to the box, so a 45deg diamond, a round boss or a tapered boss merged with a neighbour's face claims none of the neighbour's face in its box's corners *(M2 decision, 2026-10-01, harden 3: clip exactly rather than to the box; the solid is kept only for a tool that shares a face, zlib-compressed in cache entry format 7)*, so a rib whose start fused into the barrel's bottom spans only its own 2mm of that bottom and two stacked boxes measure 0..10mm and 10..20mm; a face region shared by two features and inside both their tools counts for each: a feature's contribution is the final faces inside its tool, not the material it newly removed (a 45deg diamond pocket over an earlier square pocket reads x ±10); only another feature or instance that added or removed solid makes a face shared: the tags of a feature with no tool (a draft, split, fillet, chamfer or shell) never do, so a drafted pocket's walls, which keep `pocket.side` and add `<draft>.faces`, count in full and `bbox(tray.pocket)` is its tilted walls and floor *(fix round 2)*; a shared face that a draft also moved (two stacked boxes' merged front, tilted whole) is `not-measurable`, "a face it shares with <feature> was moved by <draft>", since the tool from before the draft no longer says which part of it is whose: measure one of its faces *(fix round 2)*; a whole feature pattern is the union of its instances; a feature with no tool, a fillet, chamfer, draft, split or shell, is its faces when they are its own, else `not-measurable`, "the box of a <kind> is not defined"; none left is `not-measurable` with the cause; *M2c Task 1 fix rounds 1 and 2*) and a whole part pattern (`bbox(bookshelf.posts)`, its instances' bodies) |
| `query(file, selector, render?)` | the faces a selector (`faces(enclosure.lid, normal=-z)`) matches, with their tags; with `render`, a highlighted picture |
| `render(file, part?, views?, section?, highlight?, labels?, flip?)` | PNGs (default views: iso, front, top), diagnostics highlightable, optional numbered face labels with a legend, and section cuts |
| `export(file, format, part?, out?)` | STL, 3MF or STEP files under `out/`; refused (`export-blocked`) while any unsuppressed `error` remains |
| `catalog(query)` | hardware dimensions and the hole sizes to model under the project's profile; `lookup()` also matches aliases (`nut`, `screw`, `bolt`, `insert`, `heat-set`, `bearing`) |

**Added in milestone 2** (M2a unless marked):
- `render(highlight=[...])` of a datum, a frame port or a pattern port draws its frame as a triad (u red, v green, n blue) at its origin, since it has no faces to colour.
- `aicad help features` (and the MCP resource `aicad://reference/features`) lists every feature and sketch with its arguments, its roles, their aliases and their default-pose frames, generated from the op registry and `ROLES`, so the list cannot drift from the code. The same text is in the README.
- *(M2 decision, 2026-09-29, M2a Task 11: what the IDE surface shows of M2a.)*
  - **Paths** take `posts[2]`, `levels[3]`, `standoffs[2].top`, `stock.side[+u]`, `standoffs.face(-z)` (a general direction `face((0, 0.6, 0.8))`) and `bracket.origin`; a bracket's meaning comes from what precedes it (a pattern or datum-pattern name: an index; `side`: a sketch key; a derived role: source paths). An index out of range or a key the sketch lacks is `unknown-path` saying why (`case.standoffs has 4 instances (0-3)`, `post.stock.side has no key '+w' (keys: +u, -u, +v, -v)`). `valid_paths` lists a Box's aliases then its canonical names, keyed sides, the first instance of each pattern and its roles, and datums.
  - **Role listings.** An unknown-role message, `valid_paths` and `inspect`'s roles line list a Box's or Cylinder's aliases first, then the canonical names after `also`, `+k`/`-k` pairs as `±k`: `Box has no face 'tpo' (faces: top, bottom, front, back, left, right; also start, end, side[±u], side[±v])`. The tree's `roles` are canonical and its `aliases` map every declared name (`{"top": "end", …}`; a Cylinder's `side` maps to itself).
  - **Inspect** kinds add `"instance"` (a feature-pattern instance: its faces), `"datum"` (a datum instance or an origin: its `frame`) and `"pattern"` (a whole part pattern, `bookshelf.posts`: `pattern bookshelf.posts (Post x4)`, `part pattern of 4 instances, bookshelf.posts[0]…[3]`; paths resolve it, query gives every instance's faces, render highlights every instance, measure says to measure one). The roles line and the unknown-role message list the same names (an operation's `start, end, side; also side[±u], side[±v]`). Text lines: a part's second line `kind part  placed at (600, 0, 0)mm turn 0deg` (`placed on <path>` with offset, lift and turn when not zero; `joint bookshelf.case.board <- bookshelf.pcb.mount turn 0deg`, full paths as everywhere else in `inspect`, so they paste back (pattern-joint error messages stay relative to the assembly), `turn auto` for an unevaluated hole-pattern joint given no `turn=`; `unplaced (on the owner's origin)`; a part-pattern instance adds `instance 2 of bookshelf.posts`); `feature case.standoffs (Cylinder x4)`; `instance case.standoffs[2] (Cylinder, 2 of 0-3)`; `datum bookshelf.levels[3]  frame  origin (0, 0, 612)mm  n +z  u +x  v +y` (a datum feature lists each of its datums so); `port case.board -> case.inserts  pattern, 4 holes 43 x 23mm` with its `frame` and `points` lines (a datum or frame port says `datum`/`frame`; a face port's line is 1d's); `ref bracket.post.face(-z) = bracket.post.start` (the node's `selects`); a Box face `face bracket.base.top (end)  n +z`. An operation's faces list its keyed sides.
  - **Measure.** `x.count` counts faces, as in 1d; `case.standoffs.count` is `not-measurable`, saying the feature is a pattern of 4 instances that `inspect` lists. A datum, an origin, or a datum, frame or hole-pattern port measures `.center` (its origin) and `.normal` (its n); `distance()` of two parallel datums is their separation, two that are not parallel are `not-measurable` (`… are not parallel; they meet`), and of a datum and anything else it is the distance from the datum's unbounded plane (0 when crossed); `angle()` takes datums as planes. A selector whose role has no face is `not-measurable` with its cause (and `query` gives no faces and that note), as for a plain role; its other errors stay `reference-cardinality`. Neither is a request error for MCP's `isError`.
  - **Query** of a datum or a datum or frame port is `bad-query` (a frame has no faces); of a feature-pattern instance, the faces tagged with that instance.
  - **Render.** An unknown `highlight` path is `bad-render-args`; a feature-pattern instance highlights its faces. With `labels`, each triad gets a numbered marker beside its origin (moved apart from any marker already there) and a legend line `N  <path>  triad: u red, v green, n blue`, after the faces' lines. A highlighted frame's triad is drawn over the picture, each axis 12% of the view's extent, and the view is fitted to include its origin; a whole datum pattern draws every datum.
  - **Legacy rename.** `Holes.face` (the value given to `.through()`) is now `Holes.target`, so `holes.face(d)` is the selector on every feature.
- *(M2 decision, 2026-09-30, M2b Task 7: what the IDE surface shows of M2b.)*
  - **Tree.** A feature node adds the arguments that shape it (additive, schema 1; `aicad.tree.feature_args`): an `Extrude`'s `"taper"` when not zero; a `Revolve`'s `"axis"` (`"u"`/`"v"`), `"offset"` when not zero, and `"angle"`; a `Loft`'s `"sections"` (the count) and its effective `"ruled"` (a two-section loft is built ruled, so it reads `true` whatever was passed; M2b Task 9); a `Split`'s `"at"` and a `Draft`'s `"angle"` and `"neutral"` (paths). Angles and lengths are quantities. `roles` is `role_names()`: a Split `["below", "above"]`, a Draft `["faces"]`, a full revolve its keyed sides only.
  - **Paths** take `post.split.below`, `post.split.above`, `post.split.below[post.stock.side[+u]]` (one full path from the root, as `shell.inner[...]`; two are `unknown-path`), `post.draft.faces`, a revolve's or keyed loft's `side[key]`. A full revolve's `start`/`end` and an unkeyed loft's `side[key]` are `unknown-path` saying why. `valid_paths` lists a split's `below`, `above`, its first piece by source, and a draft's `faces`.
  - **Inspect.** A feature with arguments adds a line after its roles, `args  axis=v angle=360deg` (`taper=5deg`, `sections=2 ruled=true`, `at=post.knee`, `angle=2deg neutral=post.knee`). A split lists `below` and `above` (face counts), then each piece by source, below first (`face post.split.below[post.stock.side[+u]]  n (0.999, 0, -0.035)`). A draft's `faces` line is followed by one line per face, named by its most specific other tag, with its current direction (the node's face row adds `"each": [{"path", "n"}]`). A revolve's on-axis side reads `no face: never produced (edge 3 lies on the revolve axis, so it makes no face)`.
  - **Measure and query.** Pieces and drafted faces measure as faces (`angle(post.split.below[post.stock.side[+u]], post.split.above[post.stock.side[+u]])` is the draft angle); `post.split.below.count` counts faces, and `.count` of a feature is `not-measurable`. `tag=*.split.below*` globs piece tags, brackets literal. A cone measures against a plane or datum square to its axis: `angle()` of their normals, the same all round, so a circle taper reads back as a tapered planar side does (`angle(pin.shank.side, pin.shank.end)` is 85deg for `taper=5deg`); against any other plane it is `not-measurable` (`the angle varies around the cone`). `angle()`'s error names each argument's surface kind (`pin.shank.side is conical`), not "a face set". A render label is the face's name in messages and inspect (`refs.tags.face_label`: a tag naming its sources, then the longest), so the two agree on a merged face *(M2b Task 9, from the Task 7 review)*.
  - **Reference.** `aicad help features` lists `Revolve`, `Loft`, `Split` and `Draft` with their notes, and `DEFAULT_FRAMES` adds a 90deg revolve's and a rect loft's `start` and `end`.
- **Design guides (M2c, as built).** Markdown files shipped in the package (`aicad/guides/<name>.md`), each with front matter naming the processes and materials it covers. A guide covers the structure a piece of that kind conventionally has, joinery and fasteners, rules of thumb (spans, walls, bend radii), and the idiomatic aicad pattern as code that builds (tested). The first two are `woodwork-casework` (process `none` or `cnc`; `pine`, `oak`, `plywood` and other woods) and `fdm-enclosures` (process `fdm`). Kits of process idioms (`wood.dado`) come later, as a separate package on the core vocabulary, not in core.
  - MCP **resources**: `aicad://guides` (the index: name, title, processes, materials), `aicad://guides/<name>`, `aicad://reference/features`, and `aicad://reference/frames` (the frame conventions of §3.3 and §5.2).
  - MCP **prompts**: `design` (`object`, `process?`, `material?`): choose the material and process, read the matching guide, decide the pieces (one `Part` per physical piece) and the `Assembly`, model, build, check and render, iterate. `review-structure` (`file`): compare a model's structure with the guides for its processes and materials, and list what departs from convention.
  - A build reply lists the guides matching the tree's processes and materials: `"guides"` in the result (§4.3), and a last text line `guides: aicad://guides/woodwork-casework`. The CLI prints a guide with `aicad guide NAME`, and lists them with `aicad guide`.
  - *(M2 decision, 2026-10-01, M2c Task 3: the guide library `aicad.guides`.)*
    - **Front matter.** A guide file `<name>.md` (UTF-8; a byte-order mark is fine) starts with a line `+++`, TOML, and a line `+++`, with exactly the keys `name` (the file's stem, a slug `[a-z0-9][a-z0-9-]*`), `title`, `summary` (one sentence), `processes` (a list of process kinds, non-empty strings; empty: a topic guide) and `materials` (a list of material names, non-empty strings; empty: any material); the body starts with `# <title>`. A process kind is not checked on load, so a process add-on can ship a guide for its own kind.
    - **Where guides come from**, in this order: the package's own directory (`aicad.guides.GUIDE_DIRS`); the directories named by the `aicad.guides` entry points of the installed distributions, sorted by entry-point name, each value a package (`aicad_sla = "aicad_sla.guides"`) whose directory holds the guides; the directories `aicad.guides.register_dir(path)` added (that process only); then each directory in the environment variable `AICAD_GUIDE_DIRS` (`os.pathsep`-separated), which the build worker inherits. An entry point is resolved with `importlib.metadata` and the import system's finders, without importing the add-on, so the CLI, the MCP server and the build worker (which builds and so computes the pointers) all see the same guides, and the pure layers stay free of add-on code. `AICAD_GUIDE_DIRS_ONLY=1` makes `AICAD_GUIDE_DIRS` the only directories (for tests). Only files named `*.md` are read.
    - **Precedence and faults.** On a duplicate name the first directory wins, so an add-on cannot replace a core guide. A pointer must always resolve, so every reader loads the way matching does: `aicad guide`, the MCP guide resources and every build reply skip a guide that does not load (a file that cannot be read or is not UTF-8, bad front matter, an entry point that names no package or whose metadata cannot be read), skip the later of two guides of one name, and ignore unknown front-matter keys, so an add-on's newer guide loads in an older core. A build reports a `bad-guide` warning per fault (§4.2), as it does for an `AICAD_GUIDE_DIRS` entry that is not a directory; the index ends with a `skipped: <path>: <fault>` line per fault. The guide of a name that did not load is `bad-request` naming the file; one no file has is `bad-request` listing the guides. Strict validation (any fault is `bad-request`, an unknown key and a duplicate included, the latter naming both files) is the explicit `aicad.guides.load_guides(strict=True)` (`check_guides()`), which the tests of the shipped guides use. Parsed guides are cached on the directories and each file's path, modification and change time and size; a file that failed is read again each time. *(Fix rounds 1 and 2, 2026-10-01.)*
    - **Matching.** A guide matches a build when some node of its tree with `"kind": "part"` has an effective process in the guide's `processes` and, unless its `materials` is empty, an effective material in them. Assemblies never match, and a topic guide is listed in the index but never pointed to. It reads only the tree, so a failed build's partial tree points to guides too. `"guides"` is the matching guides' URIs (`aicad://guides/<name>`), sorted by name (`[]` for a build the worker never answered).
    - **The text line** `guides: <uri>, <uri>` is the last line of `aicad build`'s text and of the MCP `build` tool's text, after the status line, only when the list is not empty. No other command or tool prints it.
    - **`aicad guide`** prints the index (a three-line entry per guide: name and title; processes and materials; summary) and exits 0; `aicad guide NAME` prints the guide's body (without its front matter) and exits 0, reading that guide alone, so a broken file elsewhere does not stop it; an unknown name prints `aicad guide: no guide named 'x' (guides: a, b)` to stderr and exits 2, as bad usage does; a named guide that does not load prints the fault to stderr and exits 1; the index lists a guide that does not load as a `skipped:` line and exits 0. An `AICAD_GUIDE_DIRS` entry that is not a directory is a note on stderr.
    - **`aicad help frames`** prints the frame conventions in one place (`aicad.reference.frames_text()`, the text of `aicad://reference/frames`): directions, the face-frame rule, `.on()`/`.at()`/joint placement, the datums with the `Datum.axial` table, and the default-pose frames. Every frame row comes from `DEFAULT_FRAMES`, which the kernel tests pin.
  - *(M2 decision, 2026-10-01, M2c Task 4: the MCP resources and prompts.)*
    - **Resources.** `aicad://reference/features` (`aicad help features`), `aicad://reference/frames` (`aicad help frames`) and `aicad://guides` (`aicad guide`, the index) are `text/plain`; the template `aicad://guides/{name}` (`aicad guide NAME`, the body without front matter) is `text/markdown`. Each text is byte-equal to the CLI's (`aicad.mcp_server.FRAMES_URI`, `GUIDES_URI`, `GUIDE_TEMPLATE`). A guide that cannot be served is the SDK's anticipated resource error, so the client reads the message: a name no guide has is a not-found error (`-32602`) whose message lists the guides, `no guide named 'x' (guides: a, b)`; a guide that does not load is a resource error (`-32603`) naming the file and the fault. Both are still `GuideError`s.
    - **Prompts** (`aicad.prompts`, pure; each returns one user message): `design` takes `object` (required), `process` and `material` (optional); `review-structure` takes `file` (required). Their texts are `aicad.prompts.design_prompt` and `review_structure_prompt`, verbatim from the M2c plan, Task 4. In `design`, step 1 reads `Use process P and material M.`, `Use process P; choose the material and say why.`, `Use material M; choose the process and say why.`, or `Choose the process and the material that suit it, and say why.`, as the arguments are given (an empty string counts as not given).
    - **`INSTRUCTIONS`** ends with: `Before modelling, read aicad://guides and the guide for the part's process and material (a build's reply lists the matching ones), and aicad://reference/frames for how u, v and n are chosen; the design prompt walks through the workflow.`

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
| `inspect` (builds) | `path?` (full, or relative to the root) | `{"path", "kind": "part"\|"feature"\|"port"\|"ref" (from M2a also "instance"\|"datum"\|"pattern"), "node"}`: the part tree (`aicad.tree.part_tree`) or the node at `path`; works on a failed build's partial tree. When the build evaluated, a feature's node adds `"faces": [{"role", "path", "faces" (count), "n"?, "curved"?, "note"?}]` (its roles, then its derived refs) and a face ref's adds `"faces"` (count) and, when it has a nominal frame or is one planar face, `"frame": {"origin": [quantities], "n", "u", "v"}` (the nominal frame, §5.2); a ref with no face has a `note` saying why (§5.2, "Deleted") |
| `measure` (builds) | `expr` | `{"expr", "value", "location"?}` (`aicad.kernel.measure_expr`) |
| `query` (builds) | `selector`, `render?`, `view?` (`iso`), `size?` (`[800, 600]`) | `{"selector", "faces": [...], "png"?}` (`aicad.kernel.query`), `png` base64 |
| `render` (builds) | `part?` (full, or relative to the root), `views?` (`["iso", "front", "top"]`), `size?`, `highlight?`, `labels?`, `section?` | `{"views": [{"view", "width", "height", "png", "markers", "legend"}]}`, `png` base64; a triad's marker (from M2a) has `"face": -1`, since it marks a frame, not a face |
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
| `aicad help features` | | the features reference (`aicad.reference`): every feature's and sketch's arguments, roles, aliases and keys, datums, placement, and the default-pose frame table; the MCP resource `aicad://reference/features` serves the same text (M2a) |
| `aicad test [DIR]` | `--determinism` | a line per `parts/*.py` (`parts/a.py  ok — 2 checks passed`; a failed file's rows indented under it; `skipped (no part)` for a helper module), then the total (`FAILED — 1 of 3 parts failed, 1 skipped`) |
| `aicad mcp serve --stdio` | | the MCP server; without the `mcp` extra it says how to install it and exits 2 |

The commands that build also take `--override KEY=VALUE` (`-o`, repeatable), `--root DIR` (a relative `TARGET` is relative to it, else to the working directory), `--debug` and `--json`; `test` takes `--debug` and `--json`, and `DIR` defaults to the working directory's project. `--json` prints the structured reply on one line: `BuildResult.to_dict()` for `build`, the action's output for the others, with each PNG's base64 replaced by the absolute `path` it was written to. For a command that builds (all but `build`, `catalog` and `test`), the output also carries the `build` block next to it, `{"ok", "errors", "warnings", "failed_checks"}` (counts; allowed diagnostics are not counted), so an action that succeeds on a failed build never reads as success. PNGs and exports go to `<root>/out/` (or `--out DIR`) and their absolute paths are printed. Sources in the text form are relative to the project root. When a non-`build` action's build is not ok, the build's text form follows the action's output. Exit codes: 0 ok; 1 when the build has errors or failed checks, or the action returns an `error` (printed `error: <code>: <message>`); 2 for bad usage (an unknown command or flag, a malformed `KEY=VALUE`, `WxH` or section) or a missing `mcp` extra.

**Timeout** *(harden-m2, 2026-10-01)*. The commands that build (`build`, `inspect`, `measure`, `query`, `render`, `export` and `test`) take `--timeout SECONDS`, else `AICAD_TIMEOUT`, else 120s (the worker client's default); `0`, or more than 1e7 seconds, is no limit (faulthandler's backstop timer overflows near 1e13), and anything but a number of seconds ≥ 0 is bad usage (2). OCCT can spin in native code holding the GIL, where neither a Python timer nor Ctrl-C reaches it, so the `aicad` script forks (`aicad.supervise`): the child runs the command exactly as before, its stdout, stderr and exit code unchanged (identical output, except that when stdout is a pipe closed early the exit is 1, silently), and the parent, which builds nothing, kills it (SIGKILL) at the limit. The error is `kernel-timeout`, named and worded by the child's last progress line as the worker's is: "the kernel did not finish within 120s while evaluating lid.round; aicad build was stopped. Try different dimensions for this feature, or a longer timeout (--timeout SECONDS, or AICAD_TIMEOUT; 0 for no limit)." It prints as a failed build's text form, or with `--json` as a build the worker never answered (§6 MCP: `BuildResult`'s shape for `build`, `{"schema", "error", "build"}` for the other actions, `{"schema", "error"}` for `test`, which drops the files `test` had already finished; `test`'s text is relative to the root it tests); the exit code is 1; with `--debug` the child's Python stack is dumped to stderr first (`faulthandler`). The clock starts once the child has loaded the kernel, and `test` restarts it for each part file, so the limit bounds each file (with `--determinism`, its check too), not the run. Ctrl-C reaches both processes, and the parent forwards a SIGINT sent to it alone (the child takes a second SIGINT within 0.5s as the same one): a child in Python code stops as it always did (the `KeyboardInterrupt` traceback); one spinning in native code is killed 2s later (at once on a second Ctrl-C) with `interrupted; the kernel did not stop …` on stderr; either way the parent then ends by SIGINT. SIGTERM or SIGHUP to the parent kill the child first. The child installs `quiet_fatal_signals` and `faulthandler`, so an OCCT crash in the CLI prints its stack and exits with the signal's number, without the macOS crash dialog, and the parent then prints a `kernel-crash` error worded by the last progress line as the worker's crash is (§5.6), in the text form or the `--json` shapes above, keeping the child's exit code; and it ends itself 10s past the limit (`faulthandler.dump_traceback_later`, as the worker's watchdog) should the parent be killed outright. Only the child is killed: a process user code started outlives a CLI timeout (the child shares the terminal's process group, so killing the group would end the user's shell job). `main(argv)` called with arguments (the tests) runs in-process, unforked and unlimited. A stopped job (Ctrl-Z) keeps its wall clock running, so a build stopped past its limit is killed when it resumes. The fork is checked, not assumed, safe: just before it the parent must have one thread and no OCP, `aicad.kernel`, VTK or Objective-C module (nor an OCCT `libTK*` or `libvtk*` library, however loaded); otherwise it prints a one-line `note: not forking (…)` on stderr and runs the command in-process. There, and without `os.fork` (Windows), only the backstop applies, at the limit itself and re-armed for each file `test` starts: the stack and exit 1, without the message.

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
                   (M2: Assembly, datums, sketches, operations, patterns, joints)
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
  guides/          the design guides (`<name>.md`, package data) and their loader,
                   matching, index and code blocks (M2c)                          (pure Python)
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
8. **Every new reference kind gets M0-style tests and fuzzing before it is used** (milestone 2). The M0 table (§10) is the template: survive a cut, split, merge, delete, fillet, shell, and a ~20-set parameter sweep with zero silent retargets. Per kind:

   | kind | reference tests (must hold across the sweep) | fuzz: added to the op pool, with invariants |
   |---|---|---|
   | datums (`origin`, `offset`, `offsets`, `frame`) | a datum from params moves only with its params; a face-based datum keeps its frame through later cuts, fillets and shells of that face; never empty | random datum chains; every frame is right-handed and unit; a face-based datum lies in its face's plane |
   | `start` / `end` / `side[key]` (`Extrude`, taper, `Revolve`, `Loft`) | M0 scenarios 1–6 on each role; `side[key]` is the face whose outward normal is the key's direction, under random sizes, turns and tapers; a rect → rect loft keys its sides, a rect → circle loft gives `side` only | every face of the result tagged; each key's face lies on the plane swept by its edge; `start`/`end` on the sketch planes |
   | cut operations | walls and floor tagged; through cuts have no `end`; the floor's nominal frame survives an unrelated pocket; overlapping `Holes` merge | volume decreases; no tool `start` tag survives in the body |
   | `Box` / `Cylinder` aliases | `Box` and `Extrude(Sketch.rect)` give the same fingerprint (§5.4) and the same faces for each alias and canonical name | both spellings drawn at random give identical fingerprints |
   | `Split` pieces | `below`/`above` lie on the right side of the plane under a sweep of datum heights; the source tag resolves to all pieces; volume unchanged | random splits of random faces; volume and validity unchanged; pieces cover the source face's area |
   | `Draft` | drafted faces keep their tags and gain `draft.faces`; angle sweep of ±0.5–10°; frames dropped only for fully tilted tags | valid solid or a clean `feature-failed`; volume moves in the direction of the angle's sign |
   | patterns | instance i keeps its index and faces across a sweep; adding a pose at the end adds only index n | random pose lists; count and index stable; the set ref is the union of instances |
   | scoped selectors | `face(d)` resolves to the same role across a sweep and under any joint or placement turn of the part | agrees with a brute-force nominal-normal search |
   | joints and placements | the moving port frame lands on the anchor frame at the offset, turn and flip within 1e-6 mm; chains independent of declaration order | random frames, offsets, turns and flips; the transform is rigid and proper |
   | pattern joints | candidate turns equal a brute-force search; a spacing change is always `port-mismatch`; a rectangle without `turn=` is always `ambiguous-joint` | random point sets, including symmetric ones (square, regular polygon) |

   A kind that needs geometric matching instead of history (the M0 fallback) in more than a few cases stops its milestone for review, as M0's kill criterion did.
9. **Examples as tests.** Every example and every guide's code builds with no errors and no `deprecated` warnings in CI, and is checked for determinism (§5.4).

## 9. Decisions on the open questions

- **Placement and vocabulary: settled in the design session of 2026-09-28** (`docs/superpowers/design-session-placement-briefing.md`, "Decisions"). Origins on every part and assembly, datums, operation-relative face names, `joint` with offsets and pattern ports, Fusion-style operations with `Split` and `Draft`, `Part` vs `Assembly`, and design guides as MCP resources. Specified in §3, §5.2 and §6, scheduled in §10 (milestone 2). Candidate C of the research (layout and members, process kits) is later, as a library on the core.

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
| **1e Evals** | the generation and modification tasks, and the metrics in §8.5. *Runs after milestone 2* (below), against the M2 vocabulary | evidence it works for an AI |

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

**Milestone 1d carry-overs into 1e** (from the 1d reviews). 1e itself is the AI evals (§8.5), now after milestone 2; these are known gaps, none of which breaks a correct build:
- **The cache:**
  - mutable module globals are invisible to it. A module-level dict or list that a part reads, mutated between builds in the same worker, is not in the key (the key has the module's source bytes, not its state), so a stale body can be served. §5.3 lists this as unsupported; detect it, or key on the globals a recording reads.
  - `vars(profile)` (and `profile.__dict__`, `object.__getattribute__`) bypasses the profile-read recorder, so a field read that way is not keyed. It is documented as unsupported in part code (`aicad.profile`).
  - `-0.0` over-keys: floats are keyed by `repr()`, so `-0.0` and `0.0` give different keys. That is a spurious miss, never a stale hit.
  - only exact types count as plain data: a subclass of `int`, `str`, `tuple` (a `namedtuple`), `dict`, ... makes the part `uncacheable-part` (enum members aside, which are keyed), which is safe but slow.
- **Cancellation:** `WorkerClient.cancel()` is a no-op during a cold start (the worker is still starting, so nothing is in flight to kill). The MCP server's helper thread retries until the call is in flight, but a direct `WorkerClient` caller gets `False` and the request runs on.
- **`fits`:** the coplanar-contact rule still relies on OCCT's closest-point solutions (1b, above).
- **Determinism:** the tolerance still compares faces in `describe()` order (1c, above).
- **Wall thickness:** the `thin-wall` lint and `min_wall` measure only opposite flat faces, so a curved wall is invisible to them: the enclosure example's standoffs have 1.5mm walls round their insert holes, yet `min_wall` reports the thinnest wall as 2mm. A thin boss would pass unseen; measure cylinder-to-cylinder (and cylinder-to-plane) walls too.
- ~~**Mating:** `mate()` puts face centres together with no offset, so a board is centred on one support face. The enclosure example carries a centre post for this. An offset (or a hole-pattern port) would let a board be mated by its mounting holes.~~ Moved into M2a: `joint()` offsets and hole-pattern ports (§3.6).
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

**Milestone 2: placement and vocabulary.** The design session of 2026-09-28 (§9) turned the friction log and the practice reports into §3.1–3.8: every one of the twelve modelled objects built, but 8 of 10 practice parts could not express their conventional design (no subtractive shapes but round holes, no sketches or operations, placement only by `.on(face)`, no joint offset, no way to place a `Part`). Milestone 2 runs before the evals (1e), so they measure the vocabulary an agent will actually use. M2a comes first and includes the sketches and the cut `Extrude`, because the missing generic subtract was the most common gap (8 of 10 practice parts); `taper=` waits for M2b, since it needs a different builder whose history had not been checked (as built: the prism plus one `DraftAngle`, and the cone primitive for a circle, §5.2). Each sub-milestone has its own plan, keeps every existing test passing (old spellings with `deprecated` warnings only), and adds the reference tests and fuzzing of §8.8 for each reference kind it introduces.

| | Scope | Delivers |
|---|---|---|
| **M2a Foundation** | `Assembly` and the `Part`-with-children deprecation (§3.1); origins, `Datum.offset`/`offsets`/`frame`, `.at()`, `.on(…, lift, turn)` for features and children (§3.3); string directions; scoped selectors `feat.face(d)`; patterns `.at_each`, `Pose`, `grid`, `polar`, `.on(pattern)`, `Holes.through()` of several faces (§3.5); `joint()` with offset, turn and flip, `mate` as its deprecated alias, frame-valued and hole-pattern ports, `ambiguous-joint` (§3.6); sketches (`Sketch.rect`, `.circle`, `.slot`, `.polygon`, `.d_shape`) and `Extrude`, add and cut, without `taper=` (§3.4), after a short spike on the prism and cut histories of §5.2; `Box`/`Cylinder` as extrude shorthands with their aliases; merged overlapping `Holes`; the §4.2 codes of these (`invalid-sketch` included); the additive tree keys (§4.3); inspect/measure/render of datums, patterns and ports; `aicad help features` | parts placed by intent, assemblies of separate parts, and generic pockets, slots and sockets |
| **M2b Shape vocabulary** | **first**, a spike on the remaining OCCT histories of §5.2 (the tapered prism, revol, `ThruSections`, `BOPAlgo_Splitter`, `DraftAngle`) with M0's kill criterion; then `Extrude(taper=)`, `Revolve`, `Loft` (§3.4), `Split` and `Draft`, and their §5.5 causes | the rest of the vocabulary: revolves, lofts, tapers |
| **M2c Guides and practice** | the design guides, MCP resources and prompts, and guide pointers in build replies (§6); README and every example rewritten in the M2 vocabulary; a practice re-run | evidence the vocabulary expresses conventional designs |
| **M2d The AI-facing surface** (proposed; spec under review) | `docs/superpowers/specs/2026-10-01-aicad-m2d-ai-facing-surface-design.md`: cross-part booleans and a transparent `aicad.kits.wood`; `load=` on ports with measurable lints; human-competency skills served over MCP; a friction sweep | closes the gaps M2c's practice re-run left: the structure and orientation an agent gets wrong with a correct language |

**M2a success criteria:**
- The enclosure builds as an `Assembly` with the board jointed by its hole pattern (§3.8): no centre post; `fits(pcb, inside=case, margin=2mm)` passes with all four standoff tops as supports; removing `turn=` gives `ambiguous-joint` listing `turn=0deg` and `turn=180deg`; changing the case's `hole_dx` alone gives `port-mismatch` naming both spacings.
- The bookshelf builds as an `Assembly` of 4 continuous `Box` posts (no taper yet), shelves `.on()` datum levels, and a plywood `BackPanel` part jointed with an offset; changing `height` moves every level and the panel with no other edit; `mass(bookshelf)` uses pine and plywood.
- The 1d enclosure file, unchanged, still builds with `deprecated` warnings only (one for `mate`, one for the `Part` with children), and gives the same geometry fingerprint as before.
- A 20-offset `.at_each` of a feature and of a part builds each body once (one cache miss per class).
- The missing generic subtract is expressible, each as a test part in its conventional design: a hex socket (`Extrude(Sketch.polygon(6, across_flats=…), depth, cut=True)`, hex organizer), a snap slot and slotted holes (`Sketch.slot` cut; cable clip, shelf bracket, pillow block), a rectangular pocket and a groove (`Sketch.rect` cut; picture frame rebate, sliding box), a D-flat bore (`Sketch.d_shape` cut, knob), and a countersunk hole (`Chamfer` on `holes.wall`, wall hook).
- Prism history spike: `start`, `end` and every `side[key]` are tagged from `MakePrism` history, not geometric matching, and a cut carries the tool's tags to its walls and floor, across the M0 scenarios; a failure stops M2a for review (M0's kill criterion).
- `Box(…)` and `Extrude(Sketch.rect(…), …)` give identical fingerprints; every existing test and example builds unchanged.
- The §8.8 rows for datums, patterns, scoped selectors, joints, pattern joints, operation tags of `Extrude`, cuts and the `Box`/`Cylinder` aliases pass, and the fuzz pool includes them.

**Milestone 2a: done** (2026-09-29, branch `m2a`). Every M2a row above is built as §3.1–3.7, §4.2, §4.3 and §6 describe, and each success criterion has its test:
- **1, 2:** the M2 enclosure and the M2 bookshelf are fixture projects, `tests/fixtures/projects/m2a_enclosure` and `m2a_bookshelf` (`tests/test_m2a_examples.py`; renders in `docs/images/m2a/`). M2c moves them to `examples/`. The enclosure's `fits` passes with the board on all four standoff tops (it measures 3mm, to the inner wall). The bookshelf's `height` override moves every level but the bottom one, which is `foot` above the floor and so stays; the shelves stay on their levels, and the posts and the back panel reach the new top. Its mass is the pine posts and shelves at 0.55g/cm³ plus the plywood back at 0.60g/cm³. Neither project needed a change to §3.8 to build, apart from the posts, which were one `Box` each until M2b; since M2b Task 9 they are §3.8's `Extrude` + `Split` + `Draft`.
- **3:** `examples/enclosure`, byte for byte the 1d files (checked by hash), builds with exactly three `deprecated` warnings: one per `mate()` call site (two) and one for the `Part` with children. Its `describe()` equals the golden captured from the 1d code, once the `Box`/`Cylinder` role names are mapped to the canonical ones (`tests/test_examples.py`).
- **4:** `tests/test_part_pattern_cache.py`. In the bookshelf, the misses are one per distinct part (class and params), so the cord-hole shelf and the plain shelves are two misses, and `posts[1..3]` and `shelves[1..3]` hit in the first build. The enclosure's second build is all hits.
- **5:** `tests/test_m2a_practice.py`. **6:** `tests/kernel/test_prism_spike.py` (GO). **7:** `tests/kernel/test_aliases.py`, and the whole suite.
- **8:** the §8.8 rows each have a test file, and `test_m2a_examples.py` asserts that the fuzz pool has the prism and the pocket, and that the datum, pattern, joint, pattern-joint, alias and selector modules run Hypothesis in the `ci` profile. §8.9: both projects pass `check_determinism`.

**Milestone 2a carry-overs** (from the M2a reviews; none breaks a correct build):
- **Into M2b:**
  - ~~nominal and current normals cannot be told apart until `Draft` exists: before it, no M2a operation tilts a tagged face, so a test cannot show that a scoped selector (§3.4) or a face-based datum reads the nominal normal rather than the current one. Add those tests with `Draft`;~~ Done in M2b Task 6 (`tests/kernel/test_draft_frames.py`);
  - ~~the bookshelf's posts become `Extrude` + `Split` + `Draft` (§3.8); the fixture already turns each post so its +u and +v faces point inward;~~ Done in M2b Task 9 (`tests/test_m2b_bookshelf.py`);
  - ~~`Extrude(Sketch.rect/circle)` adds are built with `MakeBox`/`MakeCylinder`, not `MakePrism` (§5.2), so the prism-history spike covers adds only through its own forced route; `Extrude(taper=)` needed its own spike~~ Done in M2b (as built: the prism plus one `DraftAngle`, not `LocOpe_DPrism`, and the cone primitive for a circle, §5.2; `tests/kernel/test_m2b_spike.py`, `test_taper_cone.py`).
- **Into M2c or 1e:**
  - **fuzz outcomes:** where a Hypothesis test expects an error (the `Box`/`Extrude` alias draw), it compares only the error code, since the messages name faces by alias on one side and by canonical name on the other. Compare the code and the path;
  - **patterns:** an add or cut pattern on a derived face (no nominal frame) is applied one instance at a time, so it is still quadratic (a 10 × 10 grid of boxes took about 15s); batch it once a derived face's frame is fixed for the whole pattern;
  - **pattern joints:**
    - a candidate turn is snapped to the roundest turn that still fits (§3.6), which can raise the worst hole error up to the 1e-3mm tolerance;
    - `spacing_text` (`4 holes 43 x 23mm`) gives the extents along the port's own u and v, not the pattern's side lengths, so it is not rotation-invariant: a pattern drilled at an angle to its face's axes reads as its extents;
  - **sketches:** a `Sketch.polygon(points=)` whose origin lies outside its outline anchors `end` off the face. It fails loudly (a reference error), never silently;
  - **messages:** `bad-joint` (and a few `features` messages) embed absolute source paths, where the text form elsewhere shows paths relative to the project root (§4.3);
  - `export --part` of a whole part pattern (`bookshelf.posts`) is an error that asks for one instance; exporting every instance is not supported;
  - `measure` of a whole part pattern (`bbox(bookshelf.posts)`) is `not-measurable` and asks for one instance, while `query` and `no_interference` accept the whole pattern (every instance). Measuring the union of its instances is not supported yet;
  - **cut ceilings:** a cut's `start` ceiling (§3.4, M2a Task 1) has the sketch frame `flipped()` as its nominal frame, with its origin at the sketch centre. Where the overhang covers only part of the opening, that origin may lie in the air, off the ceiling face, so `.on(pocket.start)` places there. Anchor it on the covered part (or its centroid) once a derived face's frame is settled;
  - **fuzz finding (resolved, 2026-09-29):** with the `fuzz` profile (seed 1), `test_random_op_sequences_keep_invariants` reported `pocket4.start survived the cut` (program `((10, 10, 10), [hole (0.5, 0.5, 1, 0), prism (0.5, 0.5, 2, 990), pocket (0.625, 0.515625, 3, 513), prism (0.5, 0.25, 1, 260), pocket (0.5, 0.5, 2, 513)])`). It was the test oracle, not the kernel: the surviving `start` is a genuine ceiling (on the sketch plane of the hexagon prism's slanted side, facing −n, under the circle prism that pokes out through that side and the base box beyond it), but OCCT's Common of that body with the invariant's 1e-3mm circular slab came back empty (thicker slabs, up to 5e-3mm, too). The invariant now judges each surviving `start` face by classifying points just above it in the old body; the program is the fuzz regression `ceiling_on_a_slanted_side_slab_probe_misses`, with `test_ceiling_on_a_slanted_side_is_under_material`.

**M2b success criteria:**
- Spike: every remaining role of the §5.2 builder table (tapered extrude, revolve, loft, split, draft) is tagged from history, not geometric matching, across the M0 scenarios. A failure here stops M2b for review (M0's kill criterion).
- The bookshelf's posts are `Extrude` + `Split` + `Draft` (§3.8): each post's two inner faces taper over the foot, `posts[i].split.below` resolves to 2 faces per post, and a sweep of `foot` and `taper` keeps every reference.
- The remaining practice-report gaps are expressible as their conventional design, each added as a test part: a chamfered stepped base (`Loft` or `Extrude(taper=)`, gridfinity), a revolved knob body with barrel ribs (`Revolve`, `polar` pattern), a tapered hub (flange), and mitred rails as four parts (picture frame).
- The §8.8 rows for tapered extrudes, `Revolve`, `Loft`, split and draft pass, with their fuzz.

**Milestone 2b: done** (2026-09-30, branch `m2b`; the hardening review's fixes merged 2026-10-01, and the closing pass below). Every M2b row above is built as §3.4, §5.2, §5.5 and §6 describe (the taper as the prism plus one `DraftAngle`, and the cone primitive for a circle; `Split` by `BRepFeat_SplitShape`; `Revolve` about an axis line of its own frame; `Loft` with planar sides rebuilt as planes; `Draft` setting the angle from the pull direction), with `Sketch.path` (lines, arcs, fillets, mirror) added for the practice parts' profiles. Each success criterion has its test:
- **1:** `tests/kernel/test_m2b_spike.py` and `docs/milestone-2b-spike.md` (GO, 2026-09-29): every remaining role of the §5.2 table is read from history across the M0 scenarios (`tests/kernel/scenarios_m2b.py`, `test_scenarios_m2b.py`); no role needed the geometric fallback.
- **2:** the bookshelf fixture `tests/fixtures/projects/m2a_bookshelf` has §3.8's posts, unchanged: `Extrude` + `Split` at the knee (`foot` above the floor, the bottom shelf's underside) + `Draft` of the +u and +v lower pieces, 2deg (`tests/test_m2b_bookshelf.py`). Each post's floor face is the 34.76188mm square in its own corner of the bookshelf, under each post's turn (the taper faces the middle, checked in world coordinates); each post keeps its 40 × 40 × 1600mm bounds; the knee bends each inner face by the taper; a 20-pair sweep of `foot` (80–230mm) and `taper` (0.5–4deg), 3 of them as whole bookshelves, keeps every reference's face count, the closed-form volume `40²·h − (40·f²·tan a − f³·tan² a/3)` and the footprint; the mass counts the tapered posts; the cache still misses once per distinct part; `check_determinism` passes. Each post's two outer faces stand square to its `end`, full height, flat on the bookshelf's outline in world coordinates. Renders: `docs/images/m2b/bookshelf-iso.png`, `bookshelf-front.png`, `post-foot-iso.png`, `post-foot-closeup-iso.png`, `post-foot-closeup-front.png` (the two close-ups are crops of a 1200×6000 render of one post, since `render` has no zoom; at 800×600 the 5mm taper is about 1.5px).
- **3:** `tests/test_m2b_practice.py` (`tests/fixtures/projects/m2b_practice`: the Gridfinity bin's stepped chamfered foot, the control knob's revolved body with 18 ribs as a `polar` pattern, the flange's tapered hub, the picture frame's mitred rails as two part patterns of one `Rail`), with the 1:8 wheelset showcase (`tests/test_m2b_wheelset.py`); renders in `docs/images/m2b/`.
- **4:** the §8.8 rows: `tests/kernel/test_taper.py`, `test_taper_cone.py`, `test_revolve.py`, `test_loft.py`, `test_split.py`, `test_draft.py`, `test_draft_frames.py`, `test_sketch_path.py`; perception in `tests/test_m2b_paths.py`, `test_m2b_measure.py`, `test_m2b_inspect.py`. The fuzz: `tests/test_m2b_fuzz_pool.py` asserts that the op pool draws `taper`, `revolve`, `loft`, `split` and `draft`, and that `test_fuzz_taper`, `test_fuzz_revolve`, `test_fuzz_loft`, `test_fuzz_split` and `test_fuzz_draft` run Hypothesis in the `ci` profile. The op, taper, revolve and loft fuzz run each example in a worker process (`tests/kernel/fuzz_isolation.py`), so a native OCCT crash in a known class is logged, not fatal. §8.9: `tests/test_determinism.py` covers the bookshelf, the practice parts and the wheelset display.

**Milestone 2b carry-overs** (from the M2b reviews, reports and fuzz, and the hardening review). None is known to break a correct build, though the shell's nondeterminism could fail `check_determinism` on an input where it varies. Each fails loudly where it bites, **except those marked silent**: there a wrong, approximate or varying result is accepted without a word.
- **OCCT crashes (known classes, `tests/kernel/fuzz_isolation.KNOWN_CRASHES`, pinned in `tests/kernel/test_known_crashes.py`):** a native crash inside OCCT is caught by the worker in a real build and reported as `kernel-crash`, but not avoided. A hang (OCCT spinning in native code) is a `kernel-timeout` after the client's timeout (120s), the worker killed with its process group (§5.6); ~~the in-process CLI has no timeout~~ the CLI's builds stop at the same limit (`--timeout`, `AICAD_TIMEOUT`, 120s by default) as a `kernel-timeout`, and Ctrl-C stops a spin in native code 2s later (§6 "Timeout", *harden-m2, 2026-10-01*; see the Ctrl-C item below for the MCP server):
  - **fillet:** `BRepFilletAPI_MakeFillet` segfaults on some edges, now reachable on loft-fused faces (a fillet of a face a twisted loft stands on; a chamfer, a loft, then a fillet);
  - **shell:** `MakeThickSolidByJoin` segfaults on some inputs (three pinned in M2b Task 2's follow-up; the seed 1–9 fuzz still logs the class);
  - **draft:** `BRepOffsetAPI_DraftAngle::Build` segfaults on a face bordered by chamfers on several sides and on a face with a revolved cone standing on it, reproduced in raw OCCT (seeds 4, 7, 9), each at `faceops.draft`'s `op.Build()`. A pre-check that refuses those shapes could turn some crashes into clear errors.
  - The fuzz isolation counts a crash as known only when its last noted op is in `KNOWN_CRASHES` **and** its Python stack stands at that op's OCCT builder call (`KNOWN_SITES`: `ops.fillet`'s `_shape_or_raise` at `op.Build()`, `ops.shell` at `op.MakeThickSolidByJoin(`, `faceops.draft` at `op.Build()`; M2b hardening review); anywhere else in the op it is `NativeCrash`, a finding. The sites match the source line's text, not its number, so renaming `op` at a site turns its crashes into `NativeCrash` until the site is updated (it fails closed). A crash inside `explain.explain_fillet`'s own OCCT attempts is at no known site, so it would be reported as a finding.
  - A fuzz call past its timeout (120s, `AICAD_FUZZ_TIMEOUT`) is a hang: the worker's own watchdog ends it with its stack (the test side kills its process group 10s later if not), and the call is logged (`"hang": true`) and fails as `FuzzHang`, never a known crash *(M2b close)*. A hang Hypothesis shrinks costs up to the timeout per step.
- **Shell:**
  - **Silent. OCCT's thick solid is nondeterministic across calls in one process:** the same input gave a 0.3065 or a 0.334mm loose edge, and 267.65 or 267.48mm³, depending on what ran before. Loose edges are now tightened or refused loosest first, so the message is stable across fresh processes. Every fixture passes `check_determinism`, but an input on which the thick solid varies could fail it, and two builds of it in one long-lived process (the MCP server, the worker) could differ. Investigate, or build shells in a fresh process. For the same reason the three hunted tightening regressions (`shell_tightened_after_a_shell`, `…_after_two_revolves`, `…_after_a_hole_and_a_revolve`) may turn flaky: they run in process and assert the raw shell comes back loose, which what ran before them can change.
  - only the shell is guarded against loose edges; booleans and fillets are not (**silent** if one occurs: a later boolean snaps onto a loose edge unreported; none has been seen outside shells);
  - ~~a shell that ignored its opening but left a void clear of the outer surface (a sealed cavity) is not caught~~ Refused since the hardening review: an opened shell that adds a shell to the solid left a sealed void no opening reaches, and is `feature-failed` naming it (the dumbbell), and two shells whose distance OCCT cannot measure are refused too (§5.2 "Shell"). `shell_wall_disagreements` stays a corpus-only check;
  - a sphere corner blend whose edge really ends 0.2mm from its vertex stays refused (`shell_loose_beyond_tightening`).
- **Bare-cause refusals:** most fuzz refusals still read OCCT's bare `failed` or `result is not a valid solid`, without a cause (about 300 per three ops-fuzz seeds); in the shell corpus, a half-cone lying on a plate with its apex on it is still a bare `failed`. Each should get its §5.5 cause, as the tangent opening, the thin post and the fillet thinner than the wall did.
- **Taper:** the `DraftAngle` limits (no tilt at 1e-4 rad or less, slots and D shapes at extreme ratios) are measured, not documented OCCT behaviour; a through cut's reach is conservative (all the material under the straight footprint), so it can be refused over a thin part of a body that is deep elsewhere; the closing depth of a concave `points` polygon is not checked by the fuzz, which covers convex kinds only; the closing error's `message` is its `cause` alone, with no `extrude … failed:` head, unlike every other feature error; a filleted path closes at its smallest fillet radius / tan(taper), where the fillets vanish (and DraftAngle's cone would invert), so a small fillet limits a taper strongly, which may surprise.
- **Sketch paths:** mirrored straight-through segments stay two coplanar faces (one key per drawn segment); `arc_to(radius=)` is always the minor arc; the start corner of a path that `close()` joins cannot be filleted.
- **Revolve (the guards, silent):** a planar side's frame uses the face-frame rule, so its u and v come from world +z; only the caps turn with the feature. `inspect` of a build that failed later loses the full-revolve on-axis reason. The guards on the surface OCCT made (a cone it silently swept as a cylinder) use measured thresholds, not documented OCCT behaviour: **silent:** an edge whose radius differs by 1e-7mm or less is still swept as a cylinder (within OCCT's confusion tolerance), and a generic `SurfaceOfRevolution` is accepted as exact. The pure `on_axis` and the kernel's null sweep can disagree for an edge between 1e-9 and 1e-7mm off the axis; the kernel still refuses it, but the message falls back to the generic `it was consumed when … was added`.
- **Loft:** a smooth loft of three or more sections can be refused where a ruled one builds (OCCT's B-spline sides overshoot a section; the message says `ruled=True`); a keyed section facing the other way along the loft is refused; **silent:** there is no twist limit (a square into a square turned 150deg builds, validly, and nothing says it is twisted); the plane rebuild makes fresh edges, which only face-level tags survive.
- **Split:** `split_faces` marks the crease C0 in place on the result's shapes; the shell's "one face" guard for a piece is a heuristic (a shared edge and one surface); misses in one set ref are ordered by instance, then by label, not by sketch key order; `Fillet(edges_of=)` of a split source includes the crease only once drafted, and no test covers a fillet across an undrafted crease beyond `edges_between`'s refusal.
- **Draft:** `no-effect` applies per face (one face already at the angle stops the whole draft); `draft-reduces` is allowable only, not advisory (the two sets must be disjoint); `smooth_edges` treats any tangent edge as no corner, so `Fillet(edges_of=)` leaves out tangent edges too; `Draft`'s per-face inspect lines apply only to its `faces`, not to other multi-normal refs such as `post.split.below`.
- **Booleans (silent):** a fuse or cut is judged within max(1e-6·M, 1e-9mm³) of the material M it acts on (§5.5), a floor set by OCCT's volume noise on freeform faces. A fuse that loses, or a cut that leaves, less than that passes unreported: a small void in a huge block (up to 1mm³ in a litre of material) is accepted.
- **Measure (silent):** `angle()` of a cone and a plane takes the plane as square to the cone's axis when |n·axis| is within 1e-6 of 1 (about 0.08deg off square) and reads the angle at the face's mid-parameter, so a plane that far off gives an angle off by up to that much.
- **Fingerprint:** `describe()`'s volumes, and so `fingerprint`, are OCCT's default-accuracy integral (`faces.volume`), off by up to 8e-4 on freeform faces: stable for the same geometry, so determinism holds, but a determinism diff shows that number, not the exact volume `measure` and `mass()` read (`volume_props`).
- **Fuzz invariants:** the piece cover counts a face's wire gaps as slack only up to `SHELL_TOL` (1e-3mm, the build tolerance); a face with a wider gap fails the invariant as a loose face (hardening review I1); the slack is summed per face over its gaps (`gaps × diag/2`), so many 1e-3mm gaps on a large face can hide about 1mm² of lost cover (**silent**, in the test's own invariant); `assert_tilted_frames_dropped` relies on the ops fuzz naming its steps `<op><index>`.
- **Language added in M2b beyond the plan:** `gap(a, b, at_least=, at_most=)` (a check between two parts' faces) and `fit(length, mode)`; every feature, datum or part that a `build()` makes and never assigns is refused (`bad-feature-args`) when `build()` returns, naming the line that made it, instead of silently dropped (hardening review I2; a list, tuple or dict holding one is still refused at its assignment, also outside `build()`). A node whose constructor raised, with the error caught inside `build()`, is not reported: it joins the made list only once its constructor has returned (done in M2c Task 2).
- **Worker and process (final review):**
  - ~~**pid reuse:**~~ done in M2c Task 2 (`kill_tree` signals the group before reaping). It was: `kill_tree` may signal the process group of an already-reaped pid (`aicad.client`, the `killpg` after `wait`). The window is negligible; the M2c fix is to `killpg` before reaping, or `waitid` with `WNOWAIT`.
  - **Leaked children (silent):** processes started by user code survive a `kernel-crash`, a `worker-exit` or the watchdog's `_exit`, because only a timeout (and `cancel()`) kills the process group.
  - **Ctrl-C:** it no longer reaches the worker directly, as the worker has its own session. The MCP server cancels and closes it; a killed host leaves a worker that exits at stdin EOF, or at its watchdog (at most 130s).
  - **`gap()` (silent):** it is face to face, so a face buried wholly inside the other part reads a positive gap; pair `gap` with `no_interference` (§4.2).
  - ~~**Cosmetic, for M2c:**~~ all three done in M2c Task 2 (private-attribute message, the plain wording, caught constructors). They were: `self._x = Feature(...)`, a private attribute, gets the misleading "never assigned" message (`core/part.py`, `_check_all_assigned`); the "discarded on purpose" wording of that message; a node from a constructor that raised and was caught is reported as unassigned.
  - **README:** it lacks `gap()` and `fit(Length)`; the M2c README rewrite covers this.
- **Practice and friction (entries 9–18 of `docs/superpowers/friction-log.md`, all but 12 open):** the revolve-plane idiom (`Datum.frame(normal="-y")`) is repeated in every revolve; an arc by end and radius needs exact trigonometry; a length times a length is `unit-mismatch`; there is no press-fit geometry check (the wheelset's press fit is a numeric `check()`); a planar circular face has no `diameter`; a pattern instance has no `bbox`; a parameter and a feature cannot share a name; the Gridfinity bin has no stacking lip; the modelling frame is the print frame (`allow()` or a project-wide print direction). The flange's dimensions are recalled from EN 1092-1, not checked, and the 1:8 wheel profile is scaled from typical full-size values.
- **Perception (closed in M2b Task 9, from the Task 7 review):** a render label is the face's name in messages and inspect (`face_label`); the tree and inspect show a two-section loft as `ruled=true`; `angle()` of a cone and a plane square to its axis reads the circle taper back, and its error names each surface kind.

**M2c success criteria:**
- `aicad://guides`, `woodwork-casework` and `fdm-enclosures` served over MCP, with the `design` and `review-structure` prompts; each guide's code builds in CI; a build of the bookshelf lists `aicad://guides/woodwork-casework`.
- README and `examples/` (wall bracket, enclosure, bookshelf, plus a revolved knob) use only M2 spellings: no `deprecated` warning anywhere in CI.
- **Practice re-run:** fresh agents that see only the README, the examples, the CLI help and the MCP resources model the same ten practice parts plus the bookshelf and the enclosure, with the same report format as the tier 1 and tier 2 reports. Pass: every part builds and passes its checks; at least 9 of the 12 match their conventional design (bar confirmed by the user, 2026-09-28), and any that do not name a gap outside M2's scope (e.g. text); no silent wrong geometry from orientation; the furniture and the picture frame are assemblies of one part per piece. The reports go to `docs/superpowers/practice/m2/`, and the remaining friction feeds 1e and later work.

**Milestone 2c: done, with success criterion 3 not met** (2026-10-01, branch `m2c`). Criteria 1 and 2 are met; criterion 3's bar item 2 is missed, 8 of 12 against the 9 the bar needs. Each criterion and its evidence:
- **1:** the resources and prompts are `tests/test_mcp_guides.py`; each guide's code builds in CI (`tests/test_guides.py`, `tests/test_guides_lib.py`); the bookshelf's build lists `aicad://guides/woodwork-casework` (`tests/test_m2c_examples.py`).
- **2:** the README and `examples/` are in M2 spellings with no `deprecated` warning (`tests/test_m2c_examples.py`). The deliberate exception is the frozen 1d compatibility fixtures (`tests/fixtures/projects/examples_1d`), which keep emitting `deprecated` until M3 removes the spellings (§3.7).
- **3: not met.** The re-run is `docs/superpowers/practice/m2/REPORT.md` (checked by `tests/test_m2c_practice.py`): three fresh agents, twelve parts. The first scoring gave 5 of 12 conventional. After the controller's review (the bookshelf overruled to yes, since the task's own wording was ambiguous) it was 6, and after one improvement round (guide and README fixes, commit 0b41afa; the Gridfinity bin and the enclosure re-modelled by fresh agents, both yes) it is **8 of 12 against the bar's 9** (two of the eight are weak evidence: the knob copied from the example, and the enclosure re-run adapted from the guide's worked example). Of the bar's four items: 1 (every part builds and passes its checks), 3 (no silent wrong geometry from orientation; the caveat: the solids are right, but the shelf bracket's shelf interface is upside down in 3 of 3 attempts and nothing catches it, which M2d's `port-obstructed` and `load-on-brace` lints address) and 4 (the bookshelf and the picture frame are one part per piece) are met; item 2 is missed. The four misses: the hex organizer (a named gap outside M2's scope: text), the shelf bracket, the pipe flange and the sliding box (authors not following an example or guide that showed the conventional design). No M2 language feature misbehaved, and against 1d (about 1 to 2 of 10 on the same parts, all for want of language) every remaining in-scope miss is expressible. The bar and the scores were not changed.
- **Cause, from the seed check** (`docs/superpowers/practice/m2/seeds/REPORT-seeds.md`: the three in-scope misses re-run twice each by fresh agents, diagnostic and not the verdict): two misses are systematic. The shelf bracket's orientation was wrong in 3 of 3 (the guidance does not reach the agent at the moment it decides, and nothing in the tool's feedback tells it). The sliding box's butt corners were chosen in 3 of 3 (the conventional corner costs more to write than the shortcut). The pipe flange miss was noise. So the remaining gap is structure and orientation an agent gets wrong with a correct language, which a language feature does not close; it is the question M2d takes up.
- The user reviewed the result (2026-10-01) and chose a follow-up milestone, M2d, over spending a second improvement round on M2c. Its spec is `docs/superpowers/specs/2026-10-01-aicad-m2d-ai-facing-surface-design.md`; at this writing its section 6 awaits the user's review. Reports: `practice/m2/REPORT.md` (with its "Improvement round", "Controller review" and "Verdict" sections), `REPORT-tier1.md`, `REPORT-tier2.md`, `REPORT-assemblies.md`, `REPORT-rerun-gridfinity_bin.md`, `REPORT-rerun-enclosure.md`, `seeds/REPORT-seeds.md`.
- Built beyond the criteria: friction 9, 10, 14, 15, 16 fixed in Task 1 (`Datum.axial`, `arc_to(center=)`, a planar face's `diameter`, `bbox` of a feature, instance or part pattern, the name hint), and 11's hint; the process hardening of Task 2 (`kill_tree`, the never-assigned messages); `aicad guide`, `aicad help frames` and the `guides:` line (Task 3); the examples and README (Task 6). Each task's *(M2 decision, 2026-10-01, M2c Task N)* entries are in §3.3, §3.4, §4.3 and §6 (Tasks 1, 3 and 4 have them; Tasks 2, 5, 6 and 7 added no M2 decision entries).

**Milestone 2c carry-overs.** Into **M2d** (its friction sweep, section 5 of its spec, and its core):
- friction 22 to 43 of `docs/superpowers/friction-log.md`, each to be fixed or deferred with a reason, except those already deferred below (27 to M3, 31 to M8, 32 and 33 to "Later", 39 to M8). They include the discoverability gaps (cut direction, `Sketch.slot` arguments, an inline `Datum`, `render --section` overwriting the plain views, one `measure` expression per call), per-feature `allow()` and `min_wall` (28, 42), a port on a split face (29), the headroom footprint (43), and the loop and per-instance idioms (35, 38);
- the shelf bracket's orientation and the sliding box's butt corners (the seed check's systematic misses): cross-part booleans, `load=` on ports with measurable lints, and the guide knowledge as skills;
- friction 19 (mirror placement), 20 (shell failure with no cause) and ~~21 (the overhang lint misses large round holes in an upright wall)~~ (21 fixed in harden-m2, 2026-10-01: curved faces sampled, rounds measured against `[fdm] max_round_top`, §4.2);
- weak evidence in the re-run: the knob task can be satisfied by copying `examples/knob`, and the enclosure task now sits close to the guide's worked example, so neither counts as a fresh sample; the bookshelf task's wording ("four shelves", "30mm from the back") is ambiguous and should be fixed before the next re-run.

Deferred **to later milestones**, each with its reason:
- **`press_fit(a, b, on=)`** (friction 13): a new check with its own geometry; **M3b**, where press allowances become measured.
- **Per-part print orientation** (friction 18): the process add-on contract's settings, **M3a**. `allow()` with a reason and `[fdm] print_direction` cover it meanwhile.
- **Area quantities** (friction 11): the `Quantity` refactor, **M8a**.
- **`Shell(keep_solid_below=)`** (friction 17): the pocket idiom covers it and the guide teaches it; no second use yet.
- **A countersunk teardrop hole** (friction 27): M3's hole vocabulary. **CNC-metal and SLS guides** (31) and **stability and measured-value checks** (39): **M8**. **Catalog tables, text and engraving** (32, 33): "Later".
- **Further guides** (`cnc-metal`, `sla-resin`, `calibration`, `laser-boxes`, `sheet-enclosures`, `linear-motion`, `machine-frames`): each arrives with its process add-on or milestone (M3a, M3b, M4, M5, M7, M8); `register_dir()` is the hook.
- **A Claude Code skill and evals with and without guides** (friction 8): **1e** measures guided and unguided runs. M2d's skills are the competency form of the same knowledge.
- **The Gridfinity stacking lip, the flange's EN 1092-1 dimensions and the 1:8 wheel profile:** noted, not checked; the last two need the standards in hand.
- **Found by the tasks, deferred** (minor, from the ledger): a multi-face location mean for `measure`, the `Bolt` name-hint suffix, batched `_note_tool`, attribute-name oddities and the concurrent-reap window in the process hardening, `aicad test` printing guide problems once per part, environment notes shown twice, a missing prompt argument reading "Internal server error" (the SDK) and an in-memory MCP client wire test, `inspect` verbosity on merged faces, and the bad-joint/.on() message for a parameter passed as a port now names it (fixed in M2c).
- **M2a carry-overs "into M2c or 1e" not taken:** fuzz outcomes comparing the code and the path (**1e**); batching on derived faces, pattern-joint turn snapping and `spacing_text`, `Sketch.polygon(points=)` with its origin outside, `export --part` of a whole part pattern, `volume` and `mass` of a whole part pattern, and the cut ceiling's anchor on a partly covered opening (all later); absolute source paths in `bad-joint` messages (**1e**).
- **M2b carry-overs** not marked M2c (OCCT crash classes, shell nondeterminism, bare-cause refusals, the taper, path, revolve, loft, split and draft limits, the boolean noise floor, `angle()` near square, fingerprint volumes, fuzz invariants, leaked children, Ctrl-C): unchanged, above.

**Removed in M3** (the first milestone after 1e; §3.7): `mate()`; a `Part` with child parts becomes the error `part-has-children`; the tree port key `face` (with the next schema version).

**Later:** Candidate C of the placement research (per-part layouts of named levels and grids, members along paths with end treatments), process kits (`aicad.wood`, `aicad.sheet`) as a separate package, `Sweep`, text and engraving, `Split` of a body, moving joints (revolute, slider) and a general joint solver, a cut list / bill of materials from the parts of an assembly, chamfer variants, a wider catalog, the Pi case eval, `aicad view`, and visual diffs. Also **structural simulation from material properties**: material entries would gain a stiffness (Young's modulus) and a strength (yield or bending strength), enabling an analytic `sag()` / load check first (e.g. a shelf's deflection under a distributed load, as a simply supported beam), and FEA later. The material table has neither field yet.

## 11. Vision: from parts to machines

The long-term aim is that an agent given an ambitious brief, such as "design a small CNC router", can produce a buildable design. That means:
- parts and assemblies;
- the engineering that justifies them;
- the outputs each part's process needs.

The whole loop stays checkable: every claim is a check, a measurement or a simulation result the agent can read.

This section is direction, not scope. It exists so that choices made in earlier milestones leave room for these layers. Each layer builds on the ones below it and is useful on its own.

| Layer | What it adds | Builds on |
|---|---|---|
| **1. Geometry** (M0–M2) | Parametric parts and assemblies as code, stable face names, joints, patterns, a shape vocabulary, and per-part process and material. | — |
| **2. Guidance** (M2c) | Per-process design guides served over MCP, and process kits as a library. | 1 |
| **3. Measured competence** (1e) | Evals of real agents on the practice set and harder briefs. Each later layer adds its own evals. | 1–2 |
| **4. Catalog** | Real purchased parts with ports and datasheet dimensions: linear rails and carriages, ball screws and nuts, stepper and servo motors, couplers, bearings, extrusion profiles and their fasteners. Most of a machine is bought parts; designing it becomes choosing, sizing and jointing them. | 1 |
| **5. Engineering checks** | Materials gain stiffness, strength and damping. Analytic checks run as ordinary `checks()`: beam and gantry deflection under load, bolt and pin shear, motor torque against required acceleration, and a first natural frequency for chatter and resonance. Every check says which model it used and its assumptions. | 1, 4 |
| **6. Process outputs** | Per-part process drives its outputs. **Sheet metal** is a new process kind: bends, K-factor and bend allowance, flat patterns, DXF cut files. **Drawings**: 2D views with dimensions, tolerances, hole and thread callouts, and bills of materials. Stable face names let dimensions attach to design intent, not raw geometry. **CNC**: machining setups and features (pockets, profiles, drilling) exported for a CAM engine, and later G-code through an integrated CAM kernel rather than a home-grown one. | 1, 5 |
| **7. Simulation** | FEA on meshed parts and assemblies with an open solver (e.g. CalculiX or FEniCS): static stress and deflection, modal analysis, and thermal where it matters. Boundary conditions come from joints and ports, so loads and fixtures are named, not picked. Results come back as fields the agent can query, with plain-language summaries and the same "every claim is checkable" rule. | 5 |
| **8. System design** | Whole-machine trade-offs across layers, e.g. rigidity against cost against travel. Stack-ups of tolerances through joints. Motion paths checked for collisions with moving joints. | 4–7 |

Principles that carry through every layer:
- **Every answer is checkable.** A simulation or calculation is a check with its inputs, method and assumptions named. It never gives a bare number.
- **Integrate proven engines; don't reinvent them.** That applies to OCCT for geometry, and to an FEA solver and a CAM kernel when those layers arrive. aicad's own value is the naming, the intent, the feedback loop and the agent-facing surface.
- **Honest limits.** A layer states where its models stop being valid, e.g. an analytic beam check on a short, deep beam, or FEA without mesh-convergence evidence. It refuses, or warns, rather than giving a confident wrong answer.
- **Reality checks start with the user's own machines.** The maintainer's printer is a resin (MSLA) printer, so a `sla` process kind (fine detail, tighter fits with undersized holes, supports and peel forces instead of overhang limits, drain holes for hollow parts, orientation on the plate) comes before FDM-only assumptions are trusted. The first physical test is a resin fit-calibration coupon whose measured results feed `[fits]`.
- **The flagship eval.** A small desktop CNC router exercises catalog parts, assemblies, structural checks, sheet metal and machined plates at once. When an agent can take that brief to a buildable, justified design, the vision is met.
