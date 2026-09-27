# aicad Milestone 1b: Feedback — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Everything the AI learns from a build arrives as structured, actionable data, meaning a single error type, diagnostics, part tests and a text form. The model also gains nested assemblies, a hardware catalog and a printer profile.

**Architecture:**
- **Error base.** A new pure-Python `aicad.errors` holds `AicadError` (code, path, source, measured, expected). Every error the library raises derives from it.
- **Diagnostics.** `aicad.diagnostics` (pure) defines `Diagnostic`, `CheckResult`, `BuildResult` and the text formatter. The geometric lints and check evaluation live in `aicad.kernel.lint` and `aicad.kernel.measure`, since they need OCP.
- **Declared vs evaluated.** Part tests (`checks()`) and the catalog are declared in pure Python; the kernel evaluates them.
- **Entry point.** `aicad.build(part, profile)` is the single call that runs evaluate, then lints, then checks, and returns a `BuildResult`. It never raises for a modelling error.

**Tech Stack:** Python ≥3.12, uv, build123d ≥0.13 (for its OCP bindings), pytest, Hypothesis. `tomllib` is used for `project.toml`.

**Spec:** `docs/superpowers/specs/2026-09-26-aicad-design.md`. The relevant sections are §3, §4.1–4.4, §5.2 (anchoring) and §10: the 1b row, plus the "Milestone 1a carry-overs".

**Plan style (deviation from writing-plans):** each task is a *design brief*. It fixes the interfaces, exact messages and codes, and the required test cases, and the implementer writes the code test-first. Milestone 1a showed that design briefs given to a strong implementer work well (Task 7, nominal frames). At this scale, pre-writing every line was the bottleneck. The tests listed in each task are the contract: implement **all** of them, plus any obviously missing edge case.

## Global Constraints

- Everything in `.superpowers/sdd/m1a-constraints.md` still applies: OCP 8 naming, `IsSame`, box and face-frame conventions, the Hypothesis profiles, and no raw OCCT exceptions.
- **Layering:** `aicad.errors`, `aicad.refs`, `aicad.core`, `aicad.diagnostics`, `aicad.catalog` and `aicad.profile` are pure Python and never import OCP or `aicad.kernel`. Only `aicad.kernel` imports OCP.
- **Every exception raised by aicad code derives from `aicad.errors.AicadError`.** That includes errors raised for bad user input: never a bare `ValueError`, `KeyError`, `TypeError` or `AttributeError`. Where Python semantics need the builtin type (`__getattr__` must raise `AttributeError` for `hasattr()` to work; `UnitError` is also a `TypeError`), inherit from both.
- **Error codes are kebab-case strings**, drawn from the spec §4.2 list plus those introduced here. Messages start with the path of the thing at fault (`part.feature: …`).
- Lengths shown to the user carry units (`2mm`, not `2.0`).
- The suite stays green. The only xfail is the known OCCT segfault.
- Commit after each task. End commit messages with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

---

### Task 1: One error base, with source locations

**Files:** Create `src/aicad/errors.py`. Modify every module that raises. Tests go in `tests/test_errors.py`, plus updates to existing tests where messages or codes change.

**Design:**
- `class AicadError(Exception)`:
  - Class attribute `code = "error"`.
  - `__init__(self, message: str, *, path: str | None = None, code: str | None = None, source: str | None = None, measured=None, expected=None)`.
  - `str(err)` is `f"{path}: {message}"` when `path` is set, otherwise `message`.
  - `.to_dict()` returns `{"level": "error", "code", "path", "source", "message", "measured", "expected"}`. Measured and expected values are `str()`-ed if they are Quantities.
- **Re-base the existing hierarchy onto `AicadError`**, keeping every class name and every public attribute:
  - `ModelError`, `EncapsulationError`, `ParamError`, `DuplicateNameError`, `UnitError(AicadError, TypeError)`
  - `ReferenceDiagnostic` and its subclasses
  - `KernelOpError`, which keeps `.feature` and `.code`
  - Their `str()` output must stay exactly as today, except where this task changes it.
- **New `UnknownRoleError(AicadError, AttributeError)`, code `unknown-role`.** It replaces the bare `AttributeError` in `Feature.__getattr__` and `Part.__getattr__`. `Part`'s message must list features, child parts **and** ports, e.g. `"shelf has no feature, part, or port 'lft' (features: base; parts: left, right; ports: none)"`.
- **Remove the stray built-in exceptions:**
  - `ValueError` in `Holes.inputs()` and in `Fillet.__init__` becomes `ModelError`.
  - `KeyError` in `Built.owner_of` becomes `ModelError` with the message `"<ref>: not part of <root path>"`.
  - Passing a `Port` where a face `Ref` is expected (`.on(port)`, `Holes.through(port)`, `Shell(port, …)`, `Fillet(…)`) raises `ModelError` with the message `"<feature>: <port> is a port; use <port>.ref for its face, or mate() to join parts"`.
- **Codes and messages fixed from the 1a carry-overs:**
  - `positive()` raises `UnitError` with code `invalid-size`, e.g. `"Shell thickness: must be > 0, got -2mm"`. The `unit-mismatch` code stays for dimension errors.
  - The single-solid check in `kernel/ops.py` raises code `invalid-solid`. For `fuse`: `"<feature>: does not touch the body (result would be <n> separate solids)"`. For `cut`: `"<feature>: splits the body into <n> pieces"`. For anything else: `"<feature>: result is not a single solid (<n> solids)"`. Pass the op kind into `_shape_or_raise` to choose the message.
  - An empty required set (`_nonempty` in `evaluate.py`) says `expected at least 1 face, got 0 (consumed by '…')`. Keep the class `ReferenceCardinalityError`; `expected` may be the string `">=1"`.
  - Kernel messages show sizes with units, e.g. `fillet r=15mm failed`, not `r=15.0`.
- **Reference errors name the consumer.** When `evaluate._apply` or mate resolution catches a `ReferenceDiagnostic` for a feature, it re-raises the same class with `path` set to the consuming feature or part. The message becomes `"ribbed.cap: ribbed.body.top: expected 1 face, got 2 (split by 'ribbed.rib')"`. Keep the original `ref`, `expected`, `actual` and `cause` attributes, and add `used_by`.
- **Source locations.**
  - `Node.__init__` records `self._source = "file.py:LINE"`: the first stack frame whose file is outside the installed `aicad` package, i.e. the user's part file. Features call `super().__init__()`.
  - `Port` and `Mate` record their source the same way.
  - Every error raised on behalf of a node carries `source=node._source`.
  - `Part` records the source of its class definition (`inspect.getsourcefile` plus the first line).
  - Keep it cheap: walk with `sys._getframe`, no `inspect.stack()`.

**Tests (all required):**
1. `AicadError.to_dict()` includes every field, and Quantities are rendered as strings.
2. Every existing error class is an `AicadError`, and `UnitError` is also a `TypeError`.
3. For each case below, the error has the stated code and `str()`:
   - unknown role
   - unknown Part attribute (lists features, parts and ports)
   - a Port passed to `.on()`
   - `Holes` without `.through()`
   - non-positive size
   - a fuse that doesn't touch the body
   - a cut that splits the body in two
   - a consumed opening, with "at least 1"
4. A split-reference error names its consumer: the `Ribbed` example from `tests/kernel/test_evaluate.py`.
5. The source location points at the test file and line where the feature was constructed, e.g. `err.source.endswith("test_errors.py:<n>")`. Compute `<n>` in the test by reading `inspect.currentframe().f_lineno` on the construction line.
6. There are no stray built-ins, checked by a **meta-test**. Grep `src/aicad` for `raise (ValueError|KeyError|TypeError|AttributeError)\(`, ignoring a `# builtin-ok` marker comment, and assert there are no matches.

---

### Task 2: Nested assemblies — port forwarding, and mating to the parent's own body

**Files:** Modify `src/aicad/core/part.py` and `src/aicad/kernel/evaluate.py`. Tests in `tests/core/test_assemblies.py` and `tests/kernel/test_assemblies_eval.py`.

**Design:**
- **Port forwarding.** `self.port(name, self.child.some_port)` is allowed when `some_port` belongs to a **direct child**. The new `Port` records `ref=child_port.ref` and `via=child_port`, and `str()` shows the outer name (`box.lid_hinge`). A port of a grandchild can only be forwarded through the child's own forwarded port. Anything else is an `EncapsulationError`.
- **Mate to the parent's own port.** `mate(anchor, moving)` accepts an `anchor` that is a port of the part being recorded (its own body stays fixed), or a port of a direct child. `moving` must be a port of a direct child, possibly a forwarded one. Moving it moves that child's whole subtree.
- **Evaluation.**
  - Anchoring on the parent's own port resolves against `built.body`, using the nominal frame as usual.
  - Forwarded ports resolve through `Built.faces(ref)` in the owning subtree.
  - Mate dependency ordering must handle both new cases.
- **Worked example as a test.** A `Box` enclosure with its own body. It has a child `Lid` whose `hinge` port is forwarded as `lid_hinge`. A grandchild `Pin` sits inside `Lid`. Mating `self.lid.lid_hinge` onto the enclosure's own `rim` port places the lid, and the pin moves with it.

**Tests (all required):**
1. A forwarded port's `str()` and `ref` are correct.
2. Forwarding a grandchild's port directly raises `EncapsulationError`, and the message names the chain.
3. A mate onto the parent's own port places the child flush, with centres coincident and normals opposed.
4. A forwarded port used as `moving` moves the whole subtree, including the grandchild.
5. Dependency ordering: a parent-anchored mate declared *after* a mate that depends on it still gives the correct placement.
6. The existing `mate()` errors (self-mate, cycle, already placed) still fire, now with a mix of parent and child ports.

---

### Task 3: Printer profile

**Files:** Create `src/aicad/profile.py`. Tests in `tests/test_profile.py`.

**Design:**
- `@dataclass(frozen=True) class Profile` with these defaults, which suit a generic 0.4 mm FDM printer:
  - `nozzle=0.4*mm`, `layer_height=0.2*mm`, `min_wall=0.8*mm`
  - `max_overhang=45*deg`, `print_direction=(0,0,1)`
  - `build_volume=(220*mm, 220*mm, 250*mm)`
  - `fits = {"clearance": 0.3*mm, "close": 0.15*mm, "press": -0.1*mm}`
- `load_profile(path: Path | None) -> Profile`. `None` or a missing file returns the defaults. The TOML format is:
  ```toml
  [printer]
  nozzle = "0.6mm"
  min_wall = "1.2mm"
  max_overhang = "50deg"
  print_direction = [0, 0, 1]
  build_volume = ["256mm", "256mm", "256mm"]
  [fits]
  clearance = "0.25mm"
  ```
  - Strings are parsed as `<number><unit>` with the units `mm`, `cm`, `in` and `deg`.
  - An unknown key, a bad unit, or a wrong dimension raises `AicadError` (code `bad-profile`), naming the file and key: `"project.toml: printer.min_wall: expected a length like 1.2mm, got '1.2'"`.
- `find_profile(start: Path) -> Profile` walks up from `start` looking for `project.toml` and stops at the filesystem root.

**Tests:** the defaults; a full TOML round-trip; a partial file keeps the other defaults; each error case with its exact message; `find_profile` from a nested directory.

---

### Task 4: Hardware catalog, hardware params, typed ports

**Files:** Create `src/aicad/catalog/__init__.py` and `src/aicad/catalog/data.py`. Modify `src/aicad/core/part.py`. Tests in `tests/test_catalog.py`.

**Design:**
- **Items**, frozen dataclasses with a `kind` and a `name`:
  - `Bolt`: `name`, `d`, `head_d`, `head_h`, `nut_af`, `nut_h`
  - `Insert`: heat-set, with `name`, `bolt`, `hole_d`, `depth`
  - `Bearing`: `name`, `bore`, `od`, `width`
  - All lengths are Quantities.
- **Data,** from standard ISO values. Cite the standard in a comment. Items: `M3`, `M4`, `M5` (ISO 4762 socket heads, ISO 4032 nuts); `M3_HEATSET` and `M4_HEATSET` (typical ruthex-style: M3 hole 4.0 mm × 5.7 mm deep; M4 hole 5.6 mm × 8.1 mm deep); `BEARING_608` (8 × 22 × 7).
- **Helpers:**
  - `clearance(bolt, fit="normal", profile=None)` returns a diameter, following ISO 273 fine/normal/coarse (M3: 3.2/3.4/3.6) **plus** `profile.fits["clearance"]`. The fit names are `"close" | "normal" | "loose"`.
  - `insert_hole(insert, profile=None)` returns `(diameter, depth)`.
  - `fit(bearing, "press" | "close" | "clearance", profile=None)` returns the housing bore: `od` plus the profile's fit allowance.
  - `lookup(query: str) -> list[item]` does a case-insensitive substring and word match over names and kinds, e.g. `"m3 heat"` finds `M3_HEATSET`.
- **Hardware params on Parts:** `bolt: Bolt = M3` declares a parameter that must be a `Bolt` instance. It can be overridden (`Bracket(bolt=M4)`), and the wrong kind raises `ParamError`: `"Bracket.bolt: expected a Bolt like M3, got BEARING_608"`.
- **Typed ports:** `self.port(name, ref, hardware=M3)` records an optional catalog item. `mate()` compares the two ports' hardware: if both are set and they differ, it raises `ModelError` with code `port-mismatch`: `"shelf: shelf.left.mount (M3) mated to shelf.board.hole (M4)"`.
- The catalog is re-exported from `aicad`: `M3`, `M4`, `M5`, `M3_HEATSET`, `M4_HEATSET`, `BEARING_608`, `clearance`, `insert_hole`, `fit`, `lookup`, `Bolt`, `Insert`, `Bearing`.

**Tests:** the M3 clearance values for all three fits, with and without a profile; the insert hole; press and clearance fits for the 608; lookup; hardware params (default, override, wrong kind); port-mismatch; matching hardware mates fine; `Holes(clearance(self.bolt))` inside a part builds and the wall diameter matches.

---

### Task 5: Geometric lints

**Files:** Create `src/aicad/diagnostics.py` (pure: `Diagnostic` and levels) and `src/aicad/kernel/lint.py` (OCP). Tests in `tests/kernel/test_lint.py`.

**Design:**
- `@dataclass(frozen=True) class Diagnostic`:
  - `level` (`"error"`, `"warning"` or `"info"`), `code`, `path`, `message`
  - `source`, `measured`, `expected` and `location` (xyz tuple), each defaulting to `None`
  - `suppressed_reason: str | None = None`
  - `.to_dict()`
- `lint(built: Built, profile: Profile) -> list[Diagnostic]` runs over every body in the tree. Each diagnostic's `path` is the owning part and its `source` is the part's source. The v1 lints:
  - **`thin-wall`** (warning, heuristic): a pair of planar faces with opposite normals whose separation is less than `profile.min_wall` and whose projections onto the shared plane overlap. Checking projected-rectangle overlap is enough for v1. `measured` is the separation, `expected` is `">= min_wall"`, and `location` is the midpoint.
  - **`potential-overhang`** (warning, heuristic):
    - A face whose outward normal points "down" relative to `print_direction` at an angle past `max_overhang` from vertical, and which is not on the build plate (its lowest point above the body's minimum along the print direction by more than 1e-6).
    - Planar faces use their normal; curved faces use the normal at the UV mid-point.
    - The message says it is a heuristic, e.g. `"face overhangs 90deg from vertical (max 45deg; heuristic: ignores bridges/supports)"`.
  - **`exceeds-build-volume`** (warning): the body's bounding box, on any axis, is larger than `build_volume`.
  - **`unused-port`** (info): a port of a child that no mate uses, reported for children only, not the root part.
- There is no `fragile-reference` lint: query selectors don't exist yet. Note this in the module docstring.

**Tests:**
- thin-wall: fires on a 0.5 mm plate but not on a 2 mm one; fires on a shell with 0.6 mm walls.
- potential-overhang: fires on the underside of a T-shaped bridge (a box on a narrower box), but not on the bottom face lying on the plate, and not on a 45° chamfer-like face at the limit (use a rotated primitive, or skip that sub-case if no primitive can express it, and say so).
- exceeds-build-volume: fires for 300 mm but not for 200 mm.
- unused-port: fires for an unmated child port but not for the root's ports.
- `to_dict()`.

---

### Task 6: Part tests (`checks()`)

**Files:** Create `src/aicad/checks.py` (pure declarations) and `src/aicad/kernel/measure.py` (OCP evaluation). Modify `src/aicad/core/part.py` to add the `checks()` hook, which defaults to no checks. Tests in `tests/kernel/test_checks.py`.

**Design:**
- **Declarations**, which are data only:
  - `min_wall(t=None)`, `max_overhang(a=None)`: `None` means use the profile's value
  - `no_interference(a: Part, b: Part)`: both are children of the checking part
  - `fits(x: Part, inside: Part, margin=0*mm)`
  - `check(name: str, ok: bool, measured=None, expected=None)`
  - Each records the `source` of its call.
- **Results:** `@dataclass(frozen=True) class CheckResult` with `name`, `path`, `status` (`"pass"` or `"fail"`), `message`, `measured`, `expected` and `source`, plus `.to_dict()`.
- **Evaluation:** `run_checks(built, profile) -> list[CheckResult]` calls `part.checks()` for every part in the tree, recursively. The checks:
  - `min_wall`: re-uses the thin-wall measurement from `lint.py`. It fails if any wall is under the limit, and `measured` is the thinnest wall.
  - `max_overhang`: fails if any face overhangs more than the limit.
  - `no_interference`: fails if the common volume of the two placed solids is more than 1e-6 mm³. `measured` is the overlap volume.
  - `fits`:
    - `x`'s bounding box lies inside `inside`'s bounding box;
    - `x` does not interfere with `inside`;
    - the minimum distance between the solids (`BRepExtrema_DistShapeShape`) is at least `margin`;
    - `measured` is that distance.
  - `check`: passes or fails on `ok`.
- **Naming:** default names are `min_wall`, `max_overhang`, `no_interference(lid, body)` and `fits(pcb, body)`; `check()` uses the given name.

**Tests:** for each helper, one passing case and one failing case with exact `measured` values where they are deterministic. Also: checks run recursively, since a child's checks appear with the child's path; a check referencing a non-child part raises `EncapsulationError` naming the part; and a `checks()` method that raises produces an error result rather than crashing.

---

### Task 7: `aicad.build()`, results, text form, and `allow()`

**Files:** Create `src/aicad/build.py`, which may import the kernel, since this is the orchestration layer. Add the text formatter `format_result(result) -> str` to `src/aicad/diagnostics.py`. Modify `src/aicad/core/part.py` to add `allow()`. Export from `aicad`. Tests in `tests/test_build.py`.

**Design:**
- **`build(part: Part, profile: Profile | None = None) -> BuildResult`:**
  1. `record` and `evaluate`. Any `AicadError` becomes a single error `Diagnostic`, built from `err.to_dict()`, and the build stops.
  2. `lint`.
  3. `run_checks`.
  - Only a non-aicad exception (a bug) propagates.
- **`BuildResult`:** `ok: bool` (no unsuppressed error diagnostics and no failed checks), `built: Built | None`, `diagnostics: list[Diagnostic]`, `checks: list[CheckResult]`, and `.to_dict()`.
- **`Part.allow(code: str, reason: str)`:** callable inside `build()`, where it applies to that part and its descendants. A diagnostic with that code in scope keeps its level but gets `suppressed_reason` set, and doesn't count against `ok`. A missing or empty reason raises `ModelError` (code `allow-needs-reason`). Error-level codes that stop the build (e.g. `invalid-solid`) cannot be allowed; that raises `ModelError` naming the code.
- **Text form (spec §4.3)**, one line per item, sorted errors → failed checks → warnings → info:
  ```
  parts/bracket.py:14  bracket.upright  error    feature-failed  fillet r=3mm failed …
  parts/shelf.py:9     shelf            FAIL     screw reach     measured 3.1mm, expected >= 4mm
  parts/box.py:3       box              warning  thin-wall       … [allowed: printed on its side]
  ```
  The columns are separated by two spaces and left-aligned to the widest entry in each column. The last line is a summary: `ok` or `FAILED — 1 error, 1 failed check, 2 warnings`.

**Tests:** a clean part gives `ok` and a summary line; a modelling error becomes one error diagnostic with its source, and there is no exception; failed checks make `ok` False; `allow()` suppresses a warning with its reason shown, needs a reason, and refuses stop-the-build codes; the exact text form for a fixture with one of each kind; `to_dict()` is JSON-serialisable (`json.dumps` succeeds).

---

### Task 8: Milestone 1a carry-over tests and hardening

**Files:** tests under `tests/kernel/`, plus small source changes where a test demands them.

1. **Rotating `moved()`:** after a rotation, `frame.u`, `frame.v` and `frame.n` are rotated correctly.
2. **Chained-mate twist:** a flipped middle part in a chain of three. Assert the third part's footprint orientation, i.e. which way its `front` points in world space, and pin it.
3. **Stronger fuzz frame invariant:** every surviving frame lies in its face's plane. The face normal equals `frame.n`, and `(centroid − origin)·n ≈ 0`. Also run it after `moved()` in the kernel tests.
4. **Explicit derived tags:** `_flat_frame` falls back to the centroid frame **only** for derived tags (`tag.source is not None`, or roles produced by derived ops: fillet `faces`/`face`, shell `inner`/`rim`). A primitive tag without a frame raises `AicadError` (code `missing-frame`), which guards against a cache load that drops frames in 1c.
5. **`annotationlib`:** on Python ≥ 3.14, read annotations with `annotationlib.get_annotations(cls, format=Format.FORWARDREF)`, so that names imported only under `TYPE_CHECKING` don't raise. Keep the current path for 3.12 and 3.13. Add a test that is skipped below 3.14.

---

## Out of scope (1c and later)

Build caching, determinism checks, worker-process crash isolation, the CLI and MCP server, render, and export.
