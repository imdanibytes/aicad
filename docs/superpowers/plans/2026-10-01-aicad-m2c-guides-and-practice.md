# aicad Milestone 2c: Guides and practice — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** evidence that the M2 vocabulary expresses conventional designs. This plan delivers the M2c row of spec §10:
- the design guides, shipped as package data with front matter, and the first two of them, `woodwork-casework` and `fdm-enclosures`, each with code that builds in CI (§6);
- the MCP resources `aicad://guides`, `aicad://guides/<name>` and `aicad://reference/frames`, beside the existing `aicad://reference/features`;
- the MCP prompts `design` and `review-structure`;
- guide pointers in build replies: `"guides"` in `BuildResult.to_dict()` (§4.3) and a last text line `guides: aicad://guides/...`;
- the CLI's `aicad guide [NAME]` and `aicad help frames`;
- the README and every example rewritten in M2 spellings (wall bracket, enclosure, bookshelf, and a new revolved knob), with no `deprecated` warning from any of them;
- the cheap practice fixes that serve the re-run: `Datum.axial` (friction 9), `arc_to(center=)` (10), a hint for length × length (11), `diameter` of a planar circular face (14), `bbox` of a feature, an instance or a part pattern (15), a parameter/feature name-collision hint (16), the pocket-not-shell idiom in the FDM guide (17);
- the M2c carry-overs of spec §10: the never-assigned message's three cosmetic faults, the `kill_tree` pid-reuse fix, the README's missing `gap()` and `fit(Length)`;
- the practice re-run by fresh agents against the spec's bar, its reports in `docs/superpowers/practice/m2/`, and the friction it finds;
- spec §10's M2c status.

**Architecture:**
- **Guides (`aicad.guides`, pure).** A package whose directory holds the guides as Markdown files (`src/aicad/guides/<name>.md`) with TOML front matter between `+++` lines. The module loads them (`load_guides()`), renders the index (`index_text()`) and a guide (`guide_text(name)`), and matches a part tree against them (`matching(tree)`). `register_dir()` lets a process add-on (roadmap, "the process add-on contract", item 4) add its own guide directory without touching core. `code_blocks()` extracts fenced blocks, so the tests can build every Python block of the README and the guides.
- **Prompts (`aicad.prompts`, pure).** The `design` and `review-structure` prompt texts, as plain functions.
- **Reference (`aicad.reference`).** Gains `frames_text()`, the frame conventions of §3.3 and §5.2 with the default-pose table and the `Datum.axial` table. It is what `aicad help frames` prints and `aicad://reference/frames` serves.
- **Replies.** `BuildResult.to_dict()` gains `"guides"`. `aicad.replies.guides_line()` formats the text line, which both `aicad build` and the MCP `build` tool print after the status line (only the `build` command, only when the list is not empty). The MCP server registers the new resources, the resource template and the prompts; it still never imports OCP or the kernel.
- **Core and kernel fixes.** `Datum.axial` is a pure constructor that makes a `Datum.frame`-kind datum, so the kernel and the cache are unchanged. `SketchPath.arc_to` takes `center=`. `kernel.measure_expr` measures a planar circular face's `diameter`/`radius` and the `bbox` of a feature, an instance or a whole part pattern.
- **Examples.** The 1d examples are frozen byte for byte under `tests/fixtures/projects/examples_1d/`, where the compatibility tests keep reading them. `examples/` becomes the M2 set: the M2a enclosure and the M2b bookshelf move there from their fixtures (`git mv`), the wall bracket is rewritten, and a revolved knob is added.
- **Practice.** The controller runs fresh agents on twelve briefs. Each agent may see only the README, `examples/`, the CLI help and the guides and references (through `aicad guide` and `aicad help`, which print exactly what the MCP resources serve). A suite test builds every project they write.

**Tech stack:** Python 3.14, build123d/OCP (kernel only), the official `mcp` SDK 2.2 (`mcp.server.mcpserver.MCPServer`: `resource`, `prompt`), `tomllib` for front matter, pytest + Hypothesis.

**Spec:** `docs/superpowers/specs/2026-09-26-aicad-design.md`. It covers:
- §1 (invariants 1, 3, 7);
- §3.1 ("The examples, README and guides use `Assembly` from M2c on");
- §3.3 (datums, the face-frame rule);
- §4.3 (`"guides"` in `BuildResult.to_dict()`);
- §5.2 (frames);
- §6 ("Design guides (M2c)": the files, the resources, the prompts, the pointers, `aicad guide`);
- §10 (the M2c row, its success criteria, the M2a carry-overs "into M2c or 1e", the M2b carry-overs marked M2c);
- §11 (layer 2, Guidance; "honest limits").

Every `(M2 decision, confirmed 2026-09-28)` item stays binding, and so does every `(M2 decision, 2026-09-29/30)` item.

**Evidence** (what M2c must answer):
- `docs/superpowers/friction-log.md`: item 8 (structure followed the tool, not the material: the guides, prompts and pointers), items 9–18 (the M2b practice).
- `docs/superpowers/practice/tier1/REPORT.md`, `tier2/REPORT.md`: the report format the re-run repeats, and the 1d scores the re-run must beat.
- `docs/superpowers/practice-parts.md`: the twelve objects' conventional designs and the scoring notes.
- `docs/superpowers/roadmap-backcast-cnc-router.md`, "Addendum (2026-09-29): the process add-on contract": each process supplies its own guide, so the guide format and loader must take guides from outside core.
- `.superpowers/sdd/progress.md`: M2b merged (6f07a1e), 4641 tests passing.

**Plan style:** design briefs, as in M2a and M2b. Each task gives:
- **Files**;
- **Interfaces**: what it consumes from earlier tasks and what it produces, with exact names and signatures;
- **Design**;
- **Tests**: the contract. The implementer writes them first (TDD), watches them fail, then writes the code, and implements **all** of them;
- **Steps**: the checkbox sequence.

## Global Constraints

- **Inherited.** Everything in `.superpowers/sdd/m2b-constraints.md` still applies (and through it m2a, m1d, m1c, m1b and m1a). In particular:
  - Only `src/aicad/kernel/` imports OCP. The pure layers never import OCP or `aicad.kernel`, and `tests/test_meta.py` enforces this. **M2c adds two pure modules**, `aicad.guides` and `aicad.prompts`, to that list.
  - Every exception raised by aicad code derives from `aicad.errors.AicadError`, including those for bad user input.
  - Error codes are kebab-case strings, and messages start with the path of the thing at fault.
  - Lengths shown to the user carry units (`2mm`); angles carry `deg`.
  - Randomised sweeps use `random.Random(<fixed string seed>)`. The default Hypothesis profile is `ci` (derandomized); never register a profile named `"default"`.
  - Never run a probe that may crash natively as bare `python`: use `uv run python tools/quiet.py probe.py`.
- **Code sets.** M2c adds **one** diagnostic code, the advisory warning `bad-guide` (controller amendment after Task 3's review: a guide that fails to load is skipped by matching and reported, never fatal to a reply); it is in `ADVISORY` and spec §4.2. Apart from it, M2c adds no diagnostic code. Every error it raises uses a code that spec §4.2 or §6 already names: `bad-feature-args`, `invalid-sketch`, `not-measurable`, `ambiguous-measure`, `duplicate-name`, `unit-mismatch`, `bad-request`. The two meta-tests in `tests/test_meta.py` must pass.
- **Guide directories (after Task 3's fix round).** Read `guide_dirs()`, never `GUIDE_DIRS` directly: its order is the package directory, then `aicad.guides` entry points (sorted by name), then `register_dir` (`REGISTERED`), then `AICAD_GUIDE_DIRS`; `AICAD_GUIDE_DIRS_ONLY=1` (tests) replaces them. The first directory wins on a duplicate name (a warning on the matching path, a `GuideError` naming both files on the strict path). `BuildResult.guides` holds the matched URIs.
- **Schema 1.** Every structured reply carries `"schema": 1`. The only new key is `"guides"` in `BuildResult.to_dict()` (and in `client.synthetic_reply`'s result, as `[]`), which spec §4.3 already lists. Nothing is renamed or removed.
- **Serialize.** `serialize.FORMAT` is 6 from Task 1's fix round (controller amendment, 2026-10-01): a cache entry stores one tool box per feature and instance, for `bbox(feature)`. No later M2c task changes what a cache entry stores; the edits of `tests/kernel/test_serialize.py`'s format assertions to 6 are sanctioned.
- **Source paths:** structured output keeps absolute paths. The text form shows paths relative to the **project root**.
- **Stdio MCP writes only protocol messages to stdout.** The MCP server process never imports OCP or `aicad.kernel` (`test_importing_the_server_never_loads_the_kernel` still passes).
- **Binding M2 values** (spec §3, as in M2a and M2b): directions `"+x"` … `"-z"` or a non-zero 3-tuple; turns right-handed about n; `.on()` co-directed, a joint facing; the face-frame rule (v is the node's +z projected onto the plane, or +y when n is along z; u = v × n); placement accuracy 1e-6 mm.
- **Binding M2c values** (decided below, recorded in the spec by the task named):
  - **Guide files** are `src/aicad/guides/<name>.md`. Each starts with TOML front matter between a first line `+++` and the next line `+++`, with exactly the keys `name` (equal to the file stem), `title`, `summary` (one sentence), `processes` (a list of process kinds) and `materials` (a list of material names; empty means any material). The body after the front matter is the guide; it starts with `# <title>`.
  - **A guide matches a build** when some node of its tree with `"kind": "part"` has an effective process in the guide's `processes` and, if the guide's `materials` is not empty, an effective material in it. A guide with no `processes` is a topic guide: it is listed in the index but never pointed to. The pointer list is the matching guides' URIs (`aicad://guides/<name>`), sorted by name.
  - **The pointer text line** is `guides: <uri>, <uri>`. It is the last line of the `aicad build` text output and of the MCP `build` tool's text, after the status line, and only when the list is not empty. No other command or tool prints it (`aicad test`, and the build text an action appends on a failed build, do not).
  - **Every fenced `python` block** in the README and in a guide is a whole part file that builds. A block whose info string is `python fragment` is only compiled. A block whose info string is `toml project.toml` is the `project.toml` of every later `python` block in the same file, until the next such block.
- **Copy.**
  - Guides, README and examples are written as the repo's docs are: plain English, short sentences, British spelling in prose (code identifiers as they are), units on every number (`18mm`, `45deg`).
  - **Honest limits (§11).** A rule of thumb is labelled `typical` or carries its source, and is never presented as a standard unless it is one. Where aicad has no check for a rule (a shelf's sag), the guide says so.
  - **Only M2 spellings** in `examples/`, the README, the guides, the prompts and the practice projects: no `mate(`, no `Part` with child parts, `Assembly` for anything with children (§3.1).
- **Compatibility.** Every existing test keeps passing, with only these sanctioned edits:
  1. `tests/test_meta.py`'s `PURE` gains `"aicad.guides"` and `"aicad.prompts"` (Tasks 3, 4).
  2. The exact result-key sets gain `"guides"`: `tests/test_schema.py`'s `RESULT_KEYS`, and the `set(out) == {...}` assertions in `tests/test_build.py` (about line 743) and `tests/test_cli.py` (about line 136) (Task 3).
  3. A test that compares the **whole** text output of `aicad build` or of the MCP `build` tool, for a build that matches a guide, gains the one trailing `guides: …` line in its expected text, and nothing else (Task 3). The implementer lists each such edit in the task report.
  4. `tests/test_reference.py`: the README's generated "Features" section is regenerated (`features_markdown()`), and `tests/kernel/test_reference_frames.py`'s map from the feature column to what builds it gains the `Datum.axial` rows (Task 1).
  5. A test that asserts the old wording of a message M2c rewrites (the never-assigned message, Task 2; the duplicate-name and unit-mismatch messages, Task 1) gets the new wording. The assertion's code, path and source stay the same. The implementer lists each in the report.
  6. **The examples move** (Task 6):
     - the 1d files move byte for byte (`git mv`) to `tests/fixtures/projects/examples_1d/` (`wall_bracket.py`, `enclosure/`, `bookshelf/`), and the `EXAMPLES` constant of `tests/test_examples.py`, `tests/kernel/golden_examples.py` and `tests/kernel/test_render.py` points there (their assertions are unchanged: the hashes, the goldens and the CLI lines still hold, since the files are the same bytes);
     - `tests/fixtures/projects/m2a_enclosure` and `m2a_bookshelf` move (`git mv`) to `examples/enclosure` and `examples/bookshelf`, and the path constants in `tests/test_m2a_examples.py`, `tests/test_m2b_bookshelf.py`, `tests/test_determinism.py` and `tests/test_shell_corpus.py` follow them (their assertions are unchanged).
  7. `tests/test_mcp.py` or `tests/test_reference.py` assertions that list the server's resources exactly gain the new ones (Task 4).

  Nothing else in an existing test is edited. Old spellings keep building with `deprecated` warnings only (the frozen 1d examples prove it until M3).
- **"No `deprecated` warning anywhere in CI"** (M2c success criterion 2) means: no build of `examples/`, the README's blocks, the guides' blocks or the practice projects reports a `deprecated` diagnostic. The compatibility fixtures (`examples_1d`, and the deprecation tests' own fixtures) exist to emit them until M3 removes the spellings (§3.7), and stay.
- **TDD.** Write each task's tests first, watch them fail, then implement. The suite (`uv run pytest -q`, 4641 tests at the start) stays green after every task.
- Commit after each task. End commit messages with a blank line, then `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

---

### Task 1: Practice fixes — `Datum.axial`, `arc_to(center=)`, planar diameters, `bbox` of features, and two hints

**Files:**
- Modify:
  - `src/aicad/core/datums.py` (`Datum.axial`);
  - `src/aicad/core/sketch_path.py` (`arc_to(center=)`, its docstring);
  - `src/aicad/kernel/measure_expr.py` (planar `diameter`/`radius`; `bbox()` of a feature, an instance, a whole feature pattern or a whole part pattern);
  - `src/aicad/core/part.py` (the duplicate-name hint when a parameter holds the name);
  - `src/aicad/core/units.py` (the length × length hint);
  - `src/aicad/reference.py` (`_datums()` lists `Datum.axial`; `DEFAULT_FRAMES` gains its six rows; the `Sketch.path` keys note lists `.arc_to(p, center=c)`);
  - `README.md` (the generated "Features" section only, sanctioned edit 4);
  - `tests/kernel/test_reference_frames.py` (sanctioned edit 4).
- Create:
  - `tests/core/test_datum_axial.py`, `tests/kernel/test_datum_axial_frames.py`;
  - `tests/core/test_arc_center.py`, `tests/kernel/test_arc_center.py`;
  - `tests/test_m2c_measure.py`;
  - `tests/core/test_m2c_hints.py`.

**Interfaces:**
- *Consumes:* `Datum.frame` and the face-frame rule (`aicad.core.directions`), `SketchPath` and its `_Segment` arcs (`centre`, `radius`, `ccw`), `measure_expr`'s `_Target`, `_bbox`, `NotMeasurable`, `AmbiguousMeasure`; `DuplicateNameError`; `Quantity.__mul__`.
- *Produces:*
  - `Datum.axial(axis: str = "+z", *, at: tuple = (0*mm, 0*mm, 0*mm), turn: Quantity = 0*deg) -> Datum`, a datum of kind `"frame"` (its `normal` and `turn` computed so the frame is the one below);
  - `SketchPath.arc_to(p, *, radius=None, through=None, center=None, centre=None, ccw: bool | None = None, key: str | None = None) -> SketchPath` (`centre=` is an alias of `center=`);
  - measure: `<face>.diameter` / `.radius` of a planar face whose outer boundary is one circle; `bbox(<feature | instance | feature pattern | part pattern>)`;
  - the new message wordings below.

**Design:**
- **`Datum.axial`** (friction 9): the plane through an axis, the plane a revolve's half-section is drawn on. Its origin is `at` = (x, y, z) in the owner's origin frame; v is the axis; u is radial; n = u × v. With `turn = 0`:

  | axis | u | v | n |
  |---|---|---|---|
  | `+z` | `+x` | `+z` | `-y` |
  | `-z` | `+x` | `-z` | `+y` |
  | `+x` | `+y` | `+x` | `-z` |
  | `-x` | `+y` | `-x` | `+z` |
  | `+y` | `+x` | `+y` | `+z` |
  | `-y` | `+x` | `-y` | `-z` |

  `turn` turns the plane about the axis, right-handed about v: u' = cos t·u + sin t·(v × u), n' = u' × v, v unchanged. So `Datum.axial("+z")` is today's `Datum.frame(normal="-y")`, and `Revolve(sketch.on(Datum.axial("+z")))` (`axis="v"`, the default) turns the sketch about the z axis. The constructor computes, in pure Python, the `normal` (n') and the frame `turn` that make `Datum.frame`'s face-frame rule give u' and v; it returns that `Datum(_kind="frame")`, so evaluation, the cache and `inspect` (its `datum … frame` line) need nothing new. `axis` must be one of the six direction strings; anything else is `bad-feature-args`: `Datum.axial axis must be one of +x, -x, +y, -y, +z, -z (the axis the plane contains), got 'z'`. A non-angle `turn` is `unit-mismatch`, as for `Datum.frame`.
- **`arc_to(p, center=c)`** (friction 10): the arc about `c` from the current point to `p`.
  - Its radius is the distance from the current point to `c`; zero is `invalid-sketch`.
  - `p` only needs to lie on that circle: the end is `c + r·(p − c)/|p − c|`, the point of the circle in `p`'s direction. When that moves `p` by more than 1% of `r`, it is `invalid-sketch`, naming both distances: `path profile: arc_to end (12, 3)mm is 9.1mm from the center (5, 0)mm, but the arc starts 10mm from it; an arc about a center keeps one radius (the end may be off by at most 0.1mm, 1% of it)`.
  - It turns counterclockwise about n by default (`ccw=False`: clockwise), any sweep short of a full turn, so a major arc is allowed. An end on the start (a sweep of 0 or 360deg) is `invalid-sketch`: `… is a full circle: use Sketch.circle`.
  - Exactly one of `radius=`, `through=` and `center=` (or `centre=`); `center=` and `centre=` together, or none of the three, is `bad-feature-args`, extending today's message: `arc_to takes radius=, through= or center=, exactly one`.
  - The segment it makes is an ordinary arc segment with that exact centre, so `mirror("v")`'s merge of an arc centred on the mirror line (M2b Task 2b) applies exactly.
- **Planar `diameter` and `radius`** (friction 14): a face set whose faces are all planar and whose outer wires are each one circle (every edge of the outer wire a circle arc with one centre and radius, within 1e-6 mm) measures that circle: `pipe_flange.hub.end.diameter` is the hub's outer diameter, whatever holes the face has. Several faces of different outer radii are `ambiguous-measure`, as for cylinders. A planar face whose outline is not one circle is `not-measurable`: `gridfinity_bin.body.end is planar and its outline is not a circle, so it has no diameter or radius`. The location is the circle's centre. A mixed set (cylinders and planar discs) stays `not-measurable`.
- **`bbox` of a feature, an instance or a pattern** (friction 15, and the M2a carry-over "`measure` of a whole part pattern"): `bbox(x)` where `x` is a feature (`control_knob.body`), a feature-pattern instance (`control_knob.ribs[0]`) or a whole feature pattern (`control_knob.ribs`) is the box of every face tagged with it now (all its roles' faces, keyed sides and derived faces, as `query` of it returns). A whole part pattern (`bookshelf.posts`) is the box of all its instances' bodies, placed. If none of `x`'s faces survives, it is `not-measurable` with the cause the no-face note gives (`control_knob.x has no faces left: …`). `x.volume`, `x.area` and the other properties of a feature or instance keep today's `not-measurable` message. The message for `bbox` of a datum is unchanged.
- **The duplicate-name hint** (friction 16): when the name being assigned is one of the part's parameters, `duplicate-name` reads `'hub' is already a parameter (hub: Length = 24mm); parameters, features, datums and child parts share one namespace: name the parameter for what it holds (hub_diameter, hub_count) or the feature for what it is`. The two suggestions are `<name>_diameter` and `<name>_count` literally; the rest of the duplicate-name messages are unchanged.
- **The length × length hint** (friction 11): `cannot multiply 3mm by 4mm (only by plain numbers): aicad has no area quantities yet; divide one length by another first, as in x * (x / r) / 2, which is a length`. Only a length times a length gets the hint; other products keep today's text.
- **Reference.** `aicad help features` lists `Datum.axial(axis="+z", at=(0*mm, 0*mm, 0*mm), turn=0*deg)` under Datums, the `Sketch.path` steps note lists `.arc_to(p, center=c)`, and `DEFAULT_FRAMES` gains six rows `('Datum.axial("+z")', "—", "-y", "+x", "+z")` … (one per axis, from the table). The README's generated section is regenerated.

**Tests:**
- `tests/core/test_datum_axial.py`: each axis records a frame datum; a bad axis (`"z"`, `(0, 0, 1)`, `"+w"`) is `bad-feature-args` naming the six; `turn=5*mm` is `unit-mismatch`; `Datum.axial` is listed by `aicad help features`.
- `tests/kernel/test_datum_axial_frames.py`:
  - for each of the six axes and `turn ∈ {0, 30, 90, 180, 270}deg`, `measure` of `p.axial.normal` and the evaluated frame's u, v, n equal vectors computed in the test from the table and the rotation formula (the oracle never calls `aicad.core.directions` or `frames.*`), 1e-9;
  - `at=(5*mm, 6*mm, 7*mm)`: `p.axial.center` is (5, 6, 7) mm;
  - **a revolve on it** (frames under turns): `Revolve(Sketch.rect(10*mm, 20*mm).on(p.axial, offset=(5*mm, 10*mm)))` for `axis="+z"` is a tube r ∈ [0, 10] mm, z ∈ [0, 20] mm (`bbox`), and for `axis="+x"` the same tube along x; its volume is π·10²·20 mm³ (1e-7 relative, a closed form in the test);
  - Hypothesis (`ci` profile): random axis, `turn` in [−360, 360] deg and `at` in [−50, 50] mm; the frame is orthonormal and right-handed, v equals the axis exactly, and u is square to the axis.
- `tests/core/test_arc_center.py`: exactly-one-of rules (`radius` + `center`, `center` + `centre`, none) are `bad-feature-args`; a zero radius, an end off the circle by more than 1% (the message names both distances and the allowance) and a full circle are `invalid-sketch`; an end off by 0.5% is accepted and projected (the segment's end point, read from the recorded path, is on the circle within 1e-12 mm); `centre=` gives the same recorded path as `center=`.
- `tests/kernel/test_arc_center.py`:
  - **the friction-10 regression**: the 60E1-style crown, `Sketch.path(start=(0*mm, 0*mm)).line_to((x, 0*mm))…` drawn half-section with its crown arc `arc_to((w, top - w*(w/R)/2), center=(0*mm, top - R), key="crown")` (the parabolic sag, 8 µm off the circle at the test's numbers), then `.mirror("v")` and an `Extrude`: `side[crown]` is one face, cylindrical, of radius R (`measure … .radius`, 1e-9 mm), centred on the axis;
  - a major arc (`ccw=True` through 270deg) builds; its area equals the closed form;
  - a `Revolve` of a path with a quarter-round `arc_to((r - c, h), center=(r - c, h - c))` builds and its volume equals Pappus' closed form (computed in the test).
- `tests/test_m2c_measure.py` (on `tests/fixtures/projects/m2b_practice`, copied to `tmp_path`):
  - `pipe_flange.hub.end.diameter` = 2·(24 − 20·tan 8°) mm = 42.37804 mm and `.radius` half of it (1e-5); `pipe_flange.plate.end.diameter` = 115 mm (a disc with bolt holes and the hub's footprint); `pipe_flange.plate.side.diameter` is still the cylinder's 115 mm;
  - `gridfinity_bin.body.end.diameter` is `not-measurable` saying `is planar and its outline is not a circle`;
  - `bbox(control_knob.ribs[0])` is z ∈ [0, 15] mm, x ∈ [√(15² − 0.8²), 16] mm, y ∈ [−0.8, 0.8] mm (rib 0 stands at angle 0; only its faces outside the barrel survive the fuse; bounds computed in the test); `bbox(control_knob.ribs)` spans all 18 ribs (x and y bounds computed in the test from each rib's outer corners at 20deg steps); `bbox(control_knob.body)` is the barrel (±15 mm, z [0, 16]); `control_knob.ribs[0].volume` keeps today's `not-measurable` message;
  - `bbox(bookshelf.posts)` on the bookshelf fixture spans the four posts (x [−400, 400], y [−150, 150], z [0, 1600] mm);
  - a feature whose every face was consumed (a test part: a `Box`, then a larger `Box` swallowing it) is `not-measurable` with the consumed cause.
- `tests/core/test_m2c_hints.py`: a part with `hub: Length` assigning `self.hub = Box(...)` is `duplicate-name` whose message contains `is already a parameter`, `hub_diameter` and `hub_count`; `(3*mm) * (4*mm)` is `unit-mismatch` whose message ends with the area hint; `(3*mm) * 2` and `(3*mm) * (2*deg)`'s messages are unchanged.
- `tests/test_reference.py` (unchanged) passes with the regenerated README section; `tests/kernel/test_reference_frames.py` builds the six new rows.

**Steps:**
- [ ] Write the six test files above; run `uv run pytest tests/core/test_datum_axial.py tests/kernel/test_datum_axial_frames.py tests/core/test_arc_center.py tests/kernel/test_arc_center.py tests/test_m2c_measure.py tests/core/test_m2c_hints.py -q`; expect failures (`AttributeError: type object 'Datum' has no attribute 'axial'`, `unexpected keyword argument 'center'`, `not-measurable`).
- [ ] Implement `Datum.axial`, then `arc_to(center=)`, then the two measures, then the two hints, each until its tests pass.
- [ ] Update `aicad.reference` and the sanctioned rows in `test_reference_frames.py`; regenerate the README section from `features_markdown()`.
- [ ] Run the full suite: `uv run pytest -q`; all pass (list every sanctioned edit-5 message change in the report).
- [ ] Record in the spec, marked *(M2 decision, 2026-10-01, M2c Task 1)*: `Datum.axial` in §3.3 (with the table), `arc_to(center=)` in §3.4's `Sketch.path` row, planar `diameter` and feature `bbox` in §6's measure row.
- [ ] Commit: `git commit -m "M2c Task 1: Datum.axial, arc_to(center=), planar diameters, bbox of features and patterns, name and unit hints"` (with the Co-Authored-By trailer).

---

### Task 2: Refusal messages and worker hygiene (the M2c carry-overs)

**Files:**
- Modify:
  - `src/aicad/core/part.py` (`_check_all_assigned`, `_held_in`, and where a node joins `_made`);
  - `src/aicad/core/graph.py` (only if `_made` registration lives there);
  - `src/aicad/client.py` (`kill_tree`).
- Create: `tests/core/test_m2c_unassigned.py`, `tests/test_m2c_kill_tree.py`.

**Interfaces:**
- *Consumes:* `_made`, `_check_all_assigned`, `_held_in`, `_unassigned_what`, `_made_at` (M2b hardening, I2); `aicad.client.kill_tree`.
- *Produces:* the three message behaviours and the reaping order below. No new public name.

**Design** (spec §10, M2b carry-overs, "Cosmetic, for M2c" and "pid reuse"):
- **A private attribute.** When a never-assigned node is held by an attribute of the part whose name starts with `_` and is not one of the attributes aicad's own `Part` machinery sets (compare against the names a fresh `Part` instance has before `build()`, not a hand-kept list), the message says so: `a Fillet made here is held in self._round, a private attribute, which records nothing: features, datums and parts are named by public attributes; name it self.round`. A container in a private attribute reads the same, naming the container (`held in the list self._rounds, a private attribute, …`).
- **The wording.** The plain never-assigned message no longer presumes a mistake: `a Fillet made here is never assigned to self.<name>, so the part does not record it: assign it (self.<name> = ...), or use a pattern (.at_each) for repeats; a node made only to be thrown away should not be made in build()`, then today's `(N more never assigned, made at …)` suffix. The public-container case keeps its `(holding it in the list self.rounds records nothing)` clause.
- **A constructor that raised.** A node joins `_made` only once its constructor has returned. A constructor that raises, with the error caught inside `build()`, leaves nothing to report, and the build goes on (the caught error is the author's business, as any caught exception is).
- **`kill_tree` and pid reuse.** It signals the process group **before** reaping the child (`os.killpg(proc.pid, SIGKILL)` while `proc` is unreaped, so its pid, and so its group id, cannot have been reused), ignoring `ProcessLookupError` and `PermissionError`, then `proc.wait()`. Every caller keeps its behaviour: a timeout still kills the worker's whole group (the existing `tests/test_worker.py` timeout and `spawns_and_hangs` tests pass unchanged).

**Tests:**
- `tests/core/test_m2c_unassigned.py`:
  - `self._round = Fillet(...)` is `bad-feature-args` at the `Fillet` line; the message contains `held in self._round, a private attribute` and `name it self.round`;
  - `self._rounds = [Fillet(...)]` names `the list self._rounds, a private attribute`;
  - a bare `Fillet(...)` reads the new wording exactly (the test holds the expected string), with the `1 more never assigned, made at line N` suffix when two are lost;
  - `try: Fillet(-1*mm, edges_of=self.body.top) except AicadError: pass` inside `build()` builds with no error; so does a child `Part` subclass whose `__init__` raises `ValueError` after `super().__init__()`, caught the same way;
  - aicad's own private attributes (`_features`, `_children`, …) never appear in a message (a part with a never-assigned `Box` and nothing private gets the plain wording).
- `tests/test_m2c_kill_tree.py`: with `os.killpg` and the process's `wait` replaced by recorders, `kill_tree(proc)` calls `killpg(pid, SIGKILL)` before `wait`; a `ProcessLookupError` from `killpg` is swallowed and `wait` still runs; on a real `sleep 60` child started with `start_new_session=True`, `kill_tree` returns and the child is reaped (`proc.returncode` is `-SIGKILL`).

**Steps:**
- [ ] Write both test files; run them; expect the message and order assertions to fail.
- [ ] Implement the three message changes and the `_made` timing; then `kill_tree`.
- [ ] `uv run pytest -q`; all pass (list sanctioned edit-5 message updates in the report).
- [ ] In spec §10, strike the three cosmetic items and the pid-reuse item as done in M2c Task 2.
- [ ] Commit: `git commit -m "M2c Task 2: clearer never-assigned messages, caught constructors, kill_tree before reaping"`.

---

### Task 3: The guides library, `aicad guide`, `aicad help frames`, and guide pointers in builds

**Files:**
- Create:
  - `src/aicad/guides/__init__.py` (the loader, matching, the index, code blocks; pure);
  - `tests/fixtures/guides/` (three small test guides: `alpha.md` processes `["fdm"]` materials `[]`; `beta.md` processes `["none", "cnc"]` materials `["pine", "oak"]`; `topic.md` processes `[]`);
  - `tests/test_guides_lib.py`, `tests/test_guide_pointers.py`, `tests/test_help_frames.py`.
- Modify:
  - `src/aicad/_build.py` (`to_dict()` adds `"guides"`);
  - `src/aicad/client.py` (`synthetic_reply`'s result adds `"guides": []`);
  - `src/aicad/replies.py` (`guides_line`);
  - `src/aicad/cli.py` (`cmd_build` prints the line; the `guide` command; `help` takes `frames`; the module docstring's command list);
  - `src/aicad/mcp_server.py` (the `build` tool's text ends with the line; resources come in Task 4);
  - `src/aicad/reference.py` (`frames_text()`);
  - `pyproject.toml` (only if the wheel build does not already ship `src/aicad/guides/*.md`; the test below checks);
  - the sanctioned edits 1–3.

**Interfaces:**
- *Consumes:* `aicad.tree.part_tree` nodes (`kind`, `process.value`, `material.value`, `children`); `aicad.process.PROCESSES`; `reference.DEFAULT_FRAMES`, `_frame_rows()`; Task 1's `Datum.axial` table.
- *Produces:*
  - `aicad.guides.Guide`: a frozen dataclass `(name: str, title: str, summary: str, processes: tuple[str, ...], materials: tuple[str, ...], body: str, path: pathlib.Path)` with the property `uri -> str` (`"aicad://guides/<name>"`);
  - `aicad.guides.GuideError(AicadError)`, code `"bad-request"`;
  - `aicad.guides.GUIDE_DIRS: list[pathlib.Path]` (initially the package directory) and `register_dir(path) -> None` (appends a resolved directory once);
  - `aicad.guides.parse_guide(text: str, path: pathlib.Path) -> Guide`;
  - `aicad.guides.guide_dirs() -> list[pathlib.Path]`: `GUIDE_DIRS`, then each directory in the environment variable `AICAD_GUIDE_DIRS` (`os.pathsep`-separated). The variable reaches the build worker, which inherits the environment, so a test or an add-on's development setup can point both processes at extra guides;
  - `aicad.guides.load_guides() -> dict[str, Guide]` (name → guide, sorted by name; reads every `*.md` in `guide_dirs()`);
  - `aicad.guides.guide(name: str) -> Guide` (unknown: `GuideError` `no guide named 'x' (guides: a, b)`);
  - `aicad.guides.index_text() -> str`, `aicad.guides.guide_text(name: str) -> str`;
  - `aicad.guides.matching(tree: dict | None) -> list[str]` (URIs);
  - `aicad.guides.CodeBlock`: a frozen dataclass `(lang: str, info: str, code: str, line: int)` (`lang` is the info string's first word, `info` the rest, `line` the 1-based line of the opening fence);
  - `aicad.guides.code_blocks(markdown: str) -> list[CodeBlock]`;
  - `aicad.guides.project_blocks(markdown: str) -> list[tuple[CodeBlock, str | None]]`: each `python` block that must build (not `python fragment`) with the text of the `toml project.toml` block in force, or None;
  - `aicad.replies.guides_line(guides: list[str]) -> str | None`;
  - `aicad.reference.frames_text() -> str` (no trailing newline);
  - `BuildResult.to_dict()["guides"]`.

**Design:**
- **Parsing.** `parse_guide` requires the first line to be `+++` and a later line `+++`; the TOML between them is read with `tomllib`. Missing or extra keys, a `name` that is not the file stem, `processes` or `materials` not lists of strings, or a body that does not start with `# <title>` are `GuideError` naming the file and the fault. Unknown process kinds are **not** refused at load (a process add-on may ship a guide for its own kind); the shipped guides' kinds are checked by Task 5's tests. Two guides of one name in `GUIDE_DIRS` are a `GuideError` naming both files.
- **The index** (`index_text()`, also `aicad guide` with no name and, in Task 4, `aicad://guides`):
  ```text
  aicad design guides: aicad guide NAME prints one (MCP: aicad://guides/NAME)

  <name>  <title>
    processes <p1, p2 | none listed: a topic guide>  materials <m1, m2 | any>
    <summary>
  ```
  one three-line entry per guide, sorted by name, the names left-aligned to the longest; no trailing newline.
- **A guide's text** (`guide_text(name)`, `aicad guide NAME`, `aicad://guides/NAME`) is its body with trailing whitespace stripped (the front matter is not shown).
- **Matching** follows the binding rule in Global Constraints. It reads only the tree (pure), so it works on a failed build's partial tree, and `None` gives `[]`. `BuildResult.to_dict()` computes `"guides": matching(self.tree)`.
- **The text line.** `guides_line([])` is None; otherwise `"guides: " + ", ".join(uris)`. `cmd_build` prints it after `format_result(...)`, and the MCP `build` tool appends it as the last line of its text, in both cases only when not None. `--json` is unchanged apart from the new key.
- **`aicad guide [NAME]`.** No name: prints `index_text()`, exit 0. A name: prints `guide_text(name)`, exit 0. An unknown name: prints `aicad guide: no guide named 'x' (guides: fdm-enclosures, woodwork-casework)` to stderr, exit 2 (bad usage, like an unknown command). `aicad help` takes `features` or `frames`.
- **`frames_text()`** is the conventions in one place, in this order and with these headings (each a line, then indented lines):
  1. `aicad frames: how u, v and n are chosen` and a blank line;
  2. `Directions`: `"+x" ... "-z" are the node's own axes (a part's or an assembly's); a general direction is (x, y, z) in them`;
  3. `Face frames`: `n is the outward normal; v is the node's +z projected onto the face, or +y when n is along z; u = v x n, to your right as you face the face`, and `a role names the face in the feature's placed orientation: a Box hung under a shelf has its top facing down`;
  4. `Placement`: `.on(ref, offset=(u, v), lift, turn)`: the placed thing's +x, +y, +z land on ref's u, v, n (co-directed); `turn` is right-handed about n (counterclockwise seen from the n side); `.at(x, y, z, turn)` is `.on(self.origin, offset=(x, y), lift=z, turn=turn)`; `joint(a, b)`: the two ports' frames face each other (n opposed), `offset` and `turn` in a's frame;
  5. `Datums`: one line each for `Datum.offset`, `Datum.frame` (stating the face-frame rule and `turn`) and `Datum.axial`, then the `Datum.axial` table of Task 1 (axis, u, v, n), then `Revolve(sketch.on(Datum.axial("+z"))) turns the sketch about the z axis (axis="v", the default)`;
  6. `Default-pose frames (on the part's origin, no .on())`, then `_frame_rows()`.

  Every frame row it prints comes from `DEFAULT_FRAMES` or the `Datum.axial` table, which the kernel tests pin (Task 1, `test_reference_frames.py`), so the text cannot drift from the code.
- **Packaging.** `importlib.resources.files("aicad.guides")` must list the `.md` files in an installed wheel: hatchling ships package data by default; if a test build shows otherwise, add `[tool.hatch.build.targets.wheel] include`.

**Tests:**
- `tests/test_guides_lib.py` (with `GUIDE_DIRS` monkeypatched to `tests/fixtures/guides`):
  - `load_guides()` is `{"alpha", "beta", "topic"}` in order, each field parsed (`beta.processes == ("none", "cnc")`, `alpha.materials == ()`), `uri` `aicad://guides/beta`;
  - each malformed variant (written to `tmp_path` in the test: no `+++`, unclosed front matter, a missing key, an extra key, `name` not the stem, `processes = "fdm"`, body not starting with `# <title>`, a duplicate name in a second registered directory) is `GuideError` naming the file;
  - `register_dir` twice adds the directory once; a guide in it loads; a directory in `AICAD_GUIDE_DIRS` loads too, after `GUIDE_DIRS`;
  - `index_text()` equals the expected text written out in the test (the three entries, `topic`'s `processes none listed: a topic guide`, `alpha`'s `materials any`);
  - `guide("nope")` is `GuideError` listing `alpha, beta, topic`;
  - `code_blocks` on a sample with a `python`, a `python fragment`, a `toml project.toml`, a `text` and an unclosed fence: lang, info, code and line of each; the unclosed fence is a `GuideError`;
  - `project_blocks` pairs each building `python` block with the `toml project.toml` text in force (none before the first; the latest after), and leaves out fragments.
- `tests/test_guide_pointers.py` (with the fixture guides: `GUIDE_DIRS` monkeypatched for in-process calls, and `AICAD_GUIDE_DIRS` set with `monkeypatch.setenv` before any worker starts, for the MCP build):
  - `matching` of hand-made trees: an fdm part → `[alpha]`; a `none`/`pine` part → `[beta]`; a `none`/`fr4` part → `[]`; an assembly whose own process is `fdm` but whose parts are `none`/`oak` → `[beta]` (assemblies never match); a `cnc`/`aluminium_6061` part → `[]`; both kinds → `[alpha, beta]`; `None` → `[]`; `topic` never matches;
  - a CLI build of `tests/fixtures/projects/m2b_practice/parts/picture_frame.py` (`none`/`oak`) ends with the line `guides: aicad://guides/beta`, and its `--json` has `"guides": ["aicad://guides/beta"]`;
  - a build of a `none`/`fr4` part prints no `guides:` line and has `"guides": []`;
  - a failed build (a part that raises in `build()` after recording a child) still lists its guides from the partial tree;
  - `aicad test` and `aicad inspect` print no `guides:` line;
  - the MCP `build` tool (in-process `AicadTools`, as `tests/test_mcp.py` does) ends its text with the same line, and its structured content has the same `guides`;
  - `client.synthetic_reply(...)["result"]["guides"] == []`.
- `tests/test_help_frames.py`:
  - `aicad help frames` prints `frames_text()` and exits 0; it contains every `DEFAULT_FRAMES` row as `_frame_rows()` prints it, and the six `Datum.axial` rows;
  - each of the six headings appears once, in order;
  - `aicad guide` with the real package directory exits 0 (Task 5 fills it); `aicad guide nope` exits 2 with the stderr message;
  - `importlib.resources.files("aicad.guides")` is a directory that `load_guides()` reads (the packaging check).

**Steps:**
- [ ] Create the fixture guides and write the three test files; run them; expect `ModuleNotFoundError: aicad.guides`.
- [ ] Implement `aicad.guides`; add it to `tests/test_meta.py`'s `PURE` (sanctioned edit 1).
- [ ] Add `"guides"` to `to_dict()` and `synthetic_reply`; update the result-key sets (sanctioned edit 2).
- [ ] Add `guides_line`, the CLI and MCP `build` line, `aicad guide`, `aicad help frames`, `frames_text()`.
- [ ] `uv run pytest -q`; fix only the sanctioned edit-3 whole-text assertions; list them in the report.
- [ ] Record in spec §6, marked *(M2 decision, 2026-10-01, M2c Task 3)*: the front matter keys, the matching rule, the text line's place, `aicad guide`'s exit codes, `aicad help frames`, `register_dir` for process add-ons; and in §7 the `guides/` row (package with data).
- [ ] Commit: `git commit -m "M2c Task 3: aicad.guides, aicad guide, aicad help frames, guide pointers in build replies"`.

---

### Task 4: MCP resources and prompts

**Files:**
- Create: `src/aicad/prompts.py` (pure), `tests/test_mcp_guides.py`.
- Modify: `src/aicad/mcp_server.py` (`create_server`, `INSTRUCTIONS`, the module docstring), `tests/test_meta.py` (`PURE` gains `"aicad.prompts"`, sanctioned edit 1), and sanctioned edit 7 if an existing test lists the resources exactly.

**Interfaces:**
- *Consumes:* Task 3's `index_text`, `guide_text`, `load_guides`, `GuideError`, `frames_text`; `reference.features_text`.
- *Produces:*
  - `aicad.prompts.design_prompt(object: str, process: str | None = None, material: str | None = None) -> str`;
  - `aicad.prompts.review_structure_prompt(file: str) -> str`;
  - `aicad.mcp_server.FRAMES_URI = "aicad://reference/frames"`, `GUIDES_URI = "aicad://guides"`, `GUIDE_TEMPLATE = "aicad://guides/{name}"`;
  - the server's resources `aicad://reference/features`, `aicad://reference/frames`, `aicad://guides`, the template `aicad://guides/{name}`, and the prompts `design` and `review-structure`.

**Design:**
- **Resources.** `create_server` registers, beside the features resource:
  - `FRAMES_URI` → `frames_text()`, `text/plain`, described `the frame conventions: directions, face frames (u, v, n), placement, datums including Datum.axial, and the default-pose frames (the text of aicad help frames)`;
  - `GUIDES_URI` → `index_text()`, `text/plain`, described `the design guides: name, title, processes, materials and summary of each (the text of aicad guide)`;
  - `GUIDE_TEMPLATE` → `guide_text(name)`, `text/markdown`, described `one design guide: structure, joinery and fasteners, rules of thumb, and the aicad idiom as code that builds (aicad guide NAME)`. An unknown name raises `GuideError`, which the SDK returns as a resource error; its message lists the guides.
  The texts are byte-equal to the CLI's (the tests compare them).
- **Prompts.** `server.prompt(name="design", description=...)` wraps `design_prompt`; `server.prompt(name="review-structure", description=...)` wraps `review_structure_prompt`. Their arguments are `object` (required), `process` and `material` (optional), and `file` (required).
- **`design_prompt` text**, exactly (with `{process_line}` = `Use process {process} and material {material}.` when both are given, `Use process {process}; choose the material and say why.` or `Use material {material}; choose the process and say why.` when one is, else `Choose the process and the material that suit it, and say why.`):
  ```text
  Design {object} with aicad.

  1. Process and material. {process_line} The process decides the structure: a printed part, a CNC part and a piece of furniture of the same size are built differently.
  2. Read the guide. Read aicad://guides and the guide for that process and material, then aicad://reference/features and aicad://reference/frames. Follow the guide's structure, joinery and rules of thumb.
  3. Decide the pieces before modelling. One Part per physical piece (a board, a leg, a lid), each with its own process and material; an Assembly places them (.at, .on, joint) and holds the checks between them. Write the piece list with each piece's material and how it joins its neighbours.
  4. Model. A param for every size someone would change; datums for shared levels; patterns for repeats; sketches and operations for shapes. Build after every edit and read the diagnostics.
  5. Check. Add checks(): min_wall for printed parts; fits, no_interference and gap between parts; check() for the design's own rules. Measure the dimensions that matter and render iso and a section.
  6. Iterate until the build is ok and every check passes. Then say where the design departs from the guide's conventions, and why.
  ```
- **`review_structure_prompt` text**, exactly:
  ```text
  Review the structure of {file} against aicad's design guides.

  1. Call build on {file}. Its reply ends with the guides that match its processes and materials (guides: ...). Read each one.
  2. Call inspect on {file} for the part tree: the parts, each one's process and material, how each is placed, and its features.
  3. Compare the model with the guide. Is each physical piece its own Part, in an Assembly? Does the structure follow the conventional design (continuous posts rather than stacked segments; a pocket over a solid base rather than a shell of everything)? Are the joints, fasteners and rules of thumb respected?
  4. List each departure from convention: what the model does, what the guide expects, and the edit that would fix it. Say which departures are deliberate and sound.

  Do not edit the file: report only.
  ```
- **`INSTRUCTIONS`** gains one sentence at its end: `Before modelling, read aicad://guides and the guide for the part's process and material (a build's reply lists the matching ones), and aicad://reference/frames for how u, v and n are chosen; the design prompt walks through the workflow.`

**Tests** (`tests/test_mcp_guides.py`; `pytest.importorskip("mcp")`; the server in-process as `tests/test_reference.py` does):
- `list_resources()` contains the three fixed URIs with their mime types; `list_resource_templates()` contains `aicad://guides/{name}`;
- `read_resource(FRAMES_URI)` equals `frames_text()`; `read_resource(GUIDES_URI)` equals `index_text()`; with `GUIDE_DIRS` monkeypatched to the Task 3 fixtures, `read_resource("aicad://guides/beta")` equals `guide_text("beta")` and `"aicad://guides/nope"` is an error whose message lists `alpha, beta, topic`;
- `list_prompts()` names `design` (arguments `object` required, `process` and `material` optional) and `review-structure` (`file` required);
- `get_prompt("design", {"object": "a bookshelf", "process": "none", "material": "pine"})` returns one user message equal to `design_prompt("a bookshelf", "none", "pine")`, which contains `Use process none and material pine.`; with no process or material it contains `Choose the process and the material`; with only one, its own line;
- `get_prompt("review-structure", {"file": "parts/bookshelf.py"})` equals `review_structure_prompt("parts/bookshelf.py")`;
- the prompts and `INSTRUCTIONS` contain no `mate(`;
- importing `aicad.mcp_server` and serving these still never loads OCP or `aicad.kernel` (the existing end-to-end check, run once more after a `read_resource` of each new URI).

**Steps:**
- [ ] Write `tests/test_mcp_guides.py`; run it; expect missing resources and prompts.
- [ ] Implement `aicad.prompts` and register everything in `create_server`; add `aicad.prompts` to `PURE`.
- [ ] `uv run pytest -q`; all pass (sanctioned edit 7 listed if used).
- [ ] Record in spec §6 the resources' mime types, the template, the prompts' exact arguments and the `INSTRUCTIONS` sentence *(M2 decision, 2026-10-01, M2c Task 4)*.
- [ ] Commit: `git commit -m "M2c Task 4: MCP resources for guides and frames, the design and review-structure prompts"`.

---

### Task 5: The first two guides — `woodwork-casework` and `fdm-enclosures`

**Files:**
- Create: `src/aicad/guides/woodwork-casework.md`, `src/aicad/guides/fdm-enclosures.md`, `tests/test_guides.py`.

**Interfaces:**
- *Consumes:* Task 3's loader, `project_blocks`, `matching`; Task 1's `Datum.axial`, `arc_to(center=)`; the whole M2 vocabulary (`Assembly`, `Datum.offsets`, `.on`, `.at`, `.at_each`, `grid`, `joint`, `Extrude`, `Split`, `Draft`, `Holes`, `Chamfer`, `insert_hole`, `clearance`, `fit`, `fits`, `no_interference`, `gap`, `min_wall`, `check`).
- *Produces:* the two shipped guides, which Task 6's README and examples link to and Task 7's agents read.

**Design:**
- **Front matter.**
  - `woodwork-casework`: `title = "Woodwork: casework, furniture, frames and boxes"`, `processes = ["none", "cnc"]`, `materials = ["pine", "oak", "plywood", "mdf", "birch", "beech", "maple", "walnut", "ash"]` (the built-in woods, and the usual names a project defines in `[materials]`), a one-sentence summary.
  - `fdm-enclosures`: `title = "FDM printing: printed parts and enclosures"`, `processes = ["fdm"]`, `materials = []`, a one-sentence summary.
- **Sections**, in this order and with exactly these headings in both: `## Structure`, `## Joinery and fasteners`, `## Rules of thumb`, `## In aicad`, `## Checks`. Under 400 lines each. Every number labelled `typical` or sourced (Global Constraints, "Honest limits").
- **`woodwork-casework` content** (what each section must cover):
  - *Structure:* casework is two sides (or four continuous posts), shelves between them, a back that stops racking, a top; posts and sides run full height and shelves sit at named levels, never legs stacked between shelves (friction 7–8); solid wood runs its grain along the long dimension; frames and boxes: four rails mitred at the corners with a rebate; a box of four walls with a groove for a sliding lid; tables: four legs, an apron between them, the top overhanging, legs tapered on their inside faces.
  - *Joinery and fasteners:* dados (housings) for shelves, rebates for backs, grooves for panels and lids, mortise and tenon for aprons, mitres for frames, screws and confirmat or cam fittings for sheet goods, buttons or figure-8 fasteners for solid tops; which joint suits solid wood, plywood and MDF.
  - *Rules of thumb (typical):* shelf spans for books (19mm softwood up to about 750mm, 18mm plywood up to about 800mm, 18mm MDF up to about 600mm, since MDF creeps), stating that aicad has no sag check yet (§10 "Later"); dado depth about a third of the side's thickness; a back of 6–12mm plywood in a rebate as deep as the back is thick; solid wood moves across the grain, about 1% of its width with the seasons, so a solid top is fixed so it can move; a tenon about a third of the stock's thickness; a sliding lid's groove about a third of the wall's thickness deep, the lid 0.5–1mm thinner than the groove and 1–2mm short of its bottom each side; for `cnc` wood, inside corners keep the cutter's radius (dog-bones).
  - *In aicad:* one `Part` per board, an `Assembly` for the piece; `Datum.offsets` for shelf levels from params; a shelf `.on(levels[i])`; a dado cut by the side panel in itself at the same levels (an `Assembly` cannot cut across its children, §3.1: both parts read the shared levels from params); the back `joint`ed with an offset; a tapered leg as `Extrude` + `Split` + `Draft` (§3.8); materials per part (`material = "plywood"` on the back); `allow()` is never needed for furniture (process `none`).
  - *Checks:* `no_interference(shelves, sides)`; `gap(shelf.end, side.dado.end, at_most=…)` for a housing's fit; `check()` for spans (`check("shelf span for books", span <= 750*mm)`) with the rule's source in its name; `mass()` to sanity-check.
  - **Code that builds** (two `python` blocks, each with a `toml project.toml` block, `[project] process = "none"`, `material = "pine"`):
    1. **A bookcase with housed shelves**: `Bookcase(Assembly)` of two `Side` panels (18mm, each with three dados `Extrude(Sketch.rect(...).on(self.panel.side["+u"], …), 6*mm, cut=True)` at levels from a shared `levels` param), three `Shelf` parts placed `.on()` the assembly's `Datum.offsets` levels and running into the dados, a plywood `Back` (`material = "plywood"`) jointed into rebates with an offset; checks `no_interference(self.shelves, self.sides)`, a `gap` between each shelf end and its dado floor (at most 0.5mm), and the span `check()`. At most about 80 lines.
    2. **A mitred frame**: `Frame(Assembly)` of two part patterns of one `Rail` (oak, `material = "oak"` on the rail), each rail a trapezoid `Extrude(Sketch.polygon(points=…))` with a rebate cut along its inner edge, as M2b's picture frame; check `no_interference(self.long, self.short)`. At most about 50 lines.
- **`fdm-enclosures` content:**
  - *Structure:* a printed part is designed for its print orientation (layers are weakest across them: a hook prints on its side); an enclosure is a case printed open side up, a lid, and the board mounted on standoffs on its hole pattern; walls of uniform thickness; ribs rather than thick walls; the bed face flat.
  - *Joinery and fasteners:* heat-set inserts in bosses (the catalog's `insert_hole()`), screws through clearance holes (`clearance()`), a lid with a lip inside the case wall, snap fits (short cantilevers in the print plane), press fits (`fit(d, "press")`), countersinks as a `Chamfer` on a `Holes` wall.
  - *Rules of thumb (typical, for a 0.4mm nozzle):* walls at least 2–3 perimeters (1.2mm), 2mm for an enclosure; overhangs up to 45deg from vertical without support; bridges short; holes print undersize, which `clearance()`'s `[fits] clearance` allowance absorbs; a boss at least 1.5mm of wall around its insert; a lid's lip 0.2–0.3mm clear of the wall each side; ribs 0.5–0.75 of the wall they stiffen; a 0.4–0.5mm chamfer on bed edges against the first layer's flare.
  - *In aicad:* `process = "fdm"`; the case `Part` with standoffs as one `Cylinder(...).at_each(...)` pattern on the board's hole spacing; the board jointed by its hole-pattern port (`joint(self.case.board, self.pcb.mount, turn=0*deg)`, M2a); the lid jointed on the rim; vents as a `grid` pattern of `Sketch.slot` cuts; **hollow above a solid base with one pocket cut, not `Shell`** (`Shell` runs last and would hollow the base too; friction 17); a countersink is `Chamfer(d, edges_between=(plate.top, holes.wall))`; an overhang the design accepts (a bore's roof printed as a bridge) is `self.allow("potential-overhang", reason=...)`; the project's `[fdm] print_direction` sets the build direction for every part (a per-part orientation is not in aicad yet: say so).
  - *Checks:* `min_wall()`; `fits(pcb, inside=case, margin=…)`; `no_interference(lid, case)`; `check()` for the insert holes staying blind.
  - **Code that builds** (two `python` blocks, each with a `toml project.toml` block, `[project] process = "fdm"`, `material = "petg"`, an `[fdm]` section with `min_wall = "1.2mm"`):
    1. **A board enclosure**: `Enclosure(Assembly)` of a `Case` (a `Box`, `Shell` open at the top, four standoffs with `insert_hole(M3_HEATSET)` holes on a 58 × 23mm spacing, a `grid` of vent slots cut through one side), a `Lid` with a lip, and a `Pcb` part (`process = "none"`, its own `[materials.fr4]`) with an M3 hole pattern; `joint(self.case.board, self.pcb.mount, turn=0*deg)` and `joint(self.case.rim, self.lid.seat)`; checks `fits`, both `no_interference`s and `min_wall`. Different sizes from `examples/enclosure`, so it is not a copy. At most about 90 lines.
    2. **A printed holder** showing the solid-base pocket: a desk tool holder, `Extrude(Sketch.rect(...))` body, one pocket `Extrude(Sketch.rect(...).on(self.body.end), depth, cut=True)` stopping 2mm above the bed, two countersunk screw holes in its back wall (`Holes` + `Chamfer`), a 0.5mm `Chamfer` on the bed edges; checks `min_wall()` and `check("solid floor", …)`. At most about 40 lines.

**Tests** (`tests/test_guides.py`, on the real package directory):
- `load_guides()` keys are exactly `["fdm-enclosures", "woodwork-casework"]`; front matter as above; every listed process is in `aicad.process.PROCESSES`; every material is built in or one of the named woods;
- each guide has the five headings once each, in order, and is under 400 lines;
- each guide has at least two building `python` blocks; for every block from `project_blocks(text)`: written as `parts/block_<i>.py` under `tmp_path/<guide>_<i>/` with its project.toml, `aicad build parts/block_<i>.py --root … --json` exits 0 with `ok`, no `error` row, no `deprecated` row, and every check passing; every `python fragment` block compiles (`compile(code, …, "exec")`);
- the bookcase block's tree is an `assembly` with at least 7 child parts (2 sides, 3 shelves, a back, …), its `guides` is exactly `["aicad://guides/woodwork-casework"]`, and its checks include a `no_interference` and one `gap` per shelf end, all passing (the shelves sit in their housings);
- the frame block's tree has 4 rail children;
- the enclosure block's `guides` is exactly `["aicad://guides/fdm-enclosures"]` (the `fr4` board matches no guide); its tree is an `assembly` of 3 parts;
- the holder block's pocket floor is 2mm above the bed (`distance(holder.pocket.end, holder.body.start)` or the path the block uses);
- no guide contains `mate(`; each mentions `aicad://reference/frames` or `aicad help frames` once at least.

**Steps:**
- [ ] Write `tests/test_guides.py`; run it; expect no guides found.
- [ ] Write `woodwork-casework.md` with its two blocks; build each block by hand with `uv run aicad build` until clean; then the prose.
- [ ] Write `fdm-enclosures.md` the same way.
- [ ] `uv run pytest tests/test_guides.py -q`, then `uv run pytest -q`; all pass.
- [ ] Render the bookcase and the enclosure blocks (`aicad render … --views iso`) into the scratchpad and attach the paths to the report for the controller to look at (not committed).
- [ ] Commit: `git commit -m "M2c Task 5: the woodwork-casework and fdm-enclosures guides, with code that builds"`.

---

### Task 6: Examples and README in M2 spellings

**Files:**
- Move (`git mv`, byte for byte):
  - `examples/wall_bracket.py`, `examples/enclosure/`, `examples/bookshelf/` → `tests/fixtures/projects/examples_1d/` (same names);
  - `tests/fixtures/projects/m2a_enclosure/` → `examples/enclosure/`;
  - `tests/fixtures/projects/m2a_bookshelf/` → `examples/bookshelf/`.
- Create:
  - `examples/wall_bracket.py` (rewritten);
  - `examples/knob/project.toml`, `examples/knob/parts/knob.py`, `examples/knob/.gitignore` (as the other projects');
  - `tests/test_m2c_examples.py`.
- Modify:
  - `README.md` (rewritten outside its generated "Features" section);
  - `examples/enclosure/parts/*.py` and `examples/bookshelf/parts/bookshelf.py`: comments and docstrings only (say they are examples; point to the guides), no code change (their geometry tests still pass);
  - the sanctioned edit-6 path constants (`tests/test_examples.py`, `tests/kernel/golden_examples.py`, `tests/kernel/test_render.py`, `tests/test_m2a_examples.py`, `tests/test_m2b_bookshelf.py`, `tests/test_determinism.py`, `tests/test_shell_corpus.py`). The knob's and the new wall bracket's determinism checks go in the new test file, not in `test_determinism.py`.

**Interfaces:**
- *Consumes:* Tasks 1–5 (`Datum.axial`, `arc_to(center=)`, `fit(Length)`, the guides, `aicad guide`, the MCP resources and prompts).
- *Produces:* `examples/` = `wall_bracket.py`, `enclosure/`, `bookshelf/`, `knob/`, every one built clean in CI; the README Task 7's agents read.

**Design:**
- **Wall bracket** (`examples/wall_bracket.py`, still a single file with `class WallBracket(Part)`, `process = "fdm"`, the same params): the base `Extrude(Sketch.rect(self.width, self.depth), self.floor)`; the upright `Extrude(Sketch.rect(self.width, self.wall), self.height).on(self.base.end, offset=(0*mm, (self.depth - self.wall) / 2))`; a centred triangular gusset `Extrude(Sketch.polygon(points=[…]).on(self.gusset_plane), 4*mm)` on `self.gusset_plane = Datum.frame(at=(-2*mm, 0*mm, 0*mm), normal="+x")` (u is +y, v is +z in that frame: the frames text says so), its legs two thirds of the base's free depth and of the upright's height; the wall screws `Holes(clearance(self.screw), …).through(self.upright.side["-v"])`, either side of the gusset; the shelf inserts as now; `checks()` as now plus `check("gusset clears the screws", …)`. It still runs as a script (`print(build(WallBracket()))`).
- **Knob** (`examples/knob/`, `[project] process = "fdm"`, `material = "pla"`, `[fits] press = "-0.1mm"` with a comment that the resin/FDM coupon calibrates it in M3): `Knob(Part)` with params `radius`, `height`, `top_round` (the top edge's radius, `c` below), `shaft` (6mm), `flat` (4.5mm), `bore_depth`; `self.axial = Datum.axial("+z")`; the body `Revolve(Sketch.path().line_to((r, 0*mm)).line_to((r, h - c)).arc_to((r - c, h), center=(r - c, h - c), key="round").line_to((0*mm, h)).close().on(self.axial))`; 18 grip ribs as one `polar` pattern stopping below the round; the bore `Extrude(Sketch.d_shape(fit(self.shaft, "press"), self.flat).on(self.body.side[0]), self.bore_depth, cut=True)`; the pointer groove; `self.allow("potential-overhang", reason="the blind bore's roof prints as a short bridge")`; checks `min_wall()` and `check("the bore stays blind", …)`. The module docstring says it is the revolve idiom and points to `aicad help frames`.
- **Enclosure and bookshelf**: the M2a/M2b fixtures, moved. Only comments change: each module docstring says what it shows and which guide it follows.
- **README** (keeping the install, project, processes, CLI and repository sections' facts, rewritten where they use old spellings):
  - "A part": unchanged in substance (it is already M2-valid), checked by the block test;
  - **new "An assembly"** section: one short `Assembly` with two parts, `.at()`, a `joint()`, and `gap()` / `no_interference` checks (a `toml project.toml` block before it);
  - "Processes and materials": `class Kit(Assembly)` instead of `Part` (with a `toml project.toml` block giving `process = "none"`, `material = "oak"`), its shown output updated to what it now prints;
  - **"Features"**: the generated section stays where it is; above it a short paragraph names the M2 vocabulary (sketches, `Extrude`, `Revolve` on `Datum.axial`, `Loft`, `Split`, `Draft`, patterns, `joint`), and mentions `fit(24*mm, "press")` and `gap(a, b, at_least=, at_most=)` (the README carry-over);
  - **new "Design guides"** section: what a guide is, `aicad guide`, `aicad guide woodwork-casework`, `aicad help frames`, the MCP resources (`aicad://guides`, `aicad://guides/<name>`, `aicad://reference/features`, `aicad://reference/frames`), the `design` and `review-structure` prompts, and the `guides:` line of a build;
  - the examples list: the four examples, each with one line and the guide it follows;
  - the MCP section lists the resources and prompts;
  - the repository tree adds `guides/` and `prompts.py`;
  - no `mate(`, no "mated", no `Part` with children anywhere.

**Tests** (`tests/test_m2c_examples.py`; every project copied to `tmp_path` first, so no cache lands in the repo):
- `examples/` holds exactly `wall_bracket.py`, `enclosure/`, `bookshelf/`, `knob/` (and nothing else but `.gitignore`s);
- **no `deprecated` anywhere** (M2c success criterion 2): `aicad test --json` of each project and `aicad build --json` of `wall_bracket.py` have `ok`, no `error` row and no `deprecated` row; the same holds for every building `python` block of the README (`project_blocks(README)`, built as in Task 5's test) and, re-asserted here, of each guide; every README `python fragment` compiles;
- **wall bracket**: CLI build `ok`, its checks pass, its text ends with `guides: aicad://guides/fdm-enclosures`; `wall_bracket.gusset.end.normal` is (1, 0, 0) and `wall_bracket.gusset.start.normal` (−1, 0, 0); it runs as a script (`ok — 3 checks passed`);
- **knob**: builds `ok`; `inspect` lists `axial` as a datum with `n -y  u +x  v +z`; `knob.body.side[round]` is one face; `bbox(knob)` is 2·radius wide and `height` tall; `bbox(knob.ribs[0])` stops at `height - top_round` in z; `knob.bore.side[arc].diameter` equals `fit(6*mm, "press")` under the project's `[fits]` (5.9mm, computed in the test as 6mm plus the project's `press` allowance) and `knob.bore.side[flat]` is planar; `check_determinism` passes;
- **bookshelf**: a build lists `aicad://guides/woodwork-casework` in its text (last line) and as `"guides"` (M2c success criterion 1);
- **enclosure**: lists exactly `aicad://guides/fdm-enclosures`;
- **README**: contains `class Kit(Assembly)`, `joint(`, `gap(`, `fit(`, `Datum.axial`, `aicad guide`, `aicad help frames`, `aicad://guides`, `aicad://reference/frames`, `review-structure`; contains none of `mate(`, `mated`, `class Kit(Part)`; its shown `aicad build` output for the kit equals what the CLI now prints (built in the test, compared line by line);
- the moved fixtures' existing tests (`test_m2a_examples.py`, `test_m2b_bookshelf.py`, `test_determinism.py`, `test_shell_corpus.py`) and the 1d tests (`test_examples.py`, `test_aliases.py`'s goldens, `test_render.py`) pass with only the path constants changed.

**Steps:**
- [ ] `git mv` the 1d examples to `tests/fixtures/projects/examples_1d/`; repoint `test_examples.py`, `golden_examples.py`, `test_render.py`; run them: all pass, hashes intact.
- [ ] `git mv` the two M2a fixtures to `examples/`; repoint the four test files; run them: all pass.
- [ ] Write `tests/test_m2c_examples.py`; run it; expect the wall bracket, knob and README assertions to fail.
- [ ] Write the wall bracket and the knob; then rewrite the README.
- [ ] `uv run pytest -q`; all pass.
- [ ] Render each example (`--views iso`) into `docs/images/m2c/` (`wall-bracket-iso.png`, `enclosure-iso.png`, `bookshelf-iso.png`, `knob-iso.png`) and link them from the README's examples list.
- [ ] Commit: `git commit -m "M2c Task 6: examples and README in M2 spellings; the 1d examples frozen as fixtures; a revolved knob"`.

---

### Task 7: The practice re-run (controller-run, with fresh agents)

This task is run by the controller, not by one implementer. Its parts are: the briefs and the build test, which an implementer writes; the twelve models, which fresh practice agents write; and the scoring, which a fresh scoring agent writes and the controller checks.

**Files:**
- Create:
  - `docs/superpowers/practice/m2/BRIEF.md` (the practice agents' brief: rules, sources, workflow, report format);
  - `docs/superpowers/practice/m2/TASKS.md` (the twelve task statements);
  - `docs/superpowers/practice/m2/<slug>/project.toml` and `parts/*.py` for the twelve slugs `wall_hook`, `cable_clip`, `hex_organizer`, `gridfinity_bin`, `knob`, `shelf_bracket`, `pipe_flange`, `pillow_block`, `picture_frame`, `sliding_box`, `bookshelf`, `enclosure` (written by the practice agents);
  - `docs/superpowers/practice/m2/REPORT-tier1.md`, `REPORT-tier2.md`, `REPORT-assemblies.md` (one per practice agent);
  - `docs/superpowers/practice/m2/REPORT.md` (the scoring table and the verdict);
  - `tests/test_m2c_practice.py`.
- Modify: `docs/superpowers/friction-log.md` (new entries from 19), `docs/superpowers/practice-parts.md` (a pointer to the M2 re-run under "Scoring notes").

**Interfaces:**
- *Consumes:* everything above, as an outside agent sees it: `README.md`, `examples/`, `uv run aicad --help` and each command's `--help`, `aicad help features`, `aicad help frames`, `aicad guide`, `aicad guide NAME`, `aicad catalog`.
- *Produces:* the M2c success criterion 3 evidence.

**Design:**
- **The bar** (spec §10, M2c success criteria, confirmed by the user 2026-09-28), restated in `REPORT.md`'s verdict:
  1. every one of the 12 parts builds and passes its checks;
  2. at least 9 of the 12 match their conventional design (`practice-parts.md`, scored per its "Scoring notes"), and each that does not names a gap outside M2's scope (e.g. text and engraving, threads, sweeps; spec §10 "Later");
  3. no silent wrong geometry from orientation (a scorer checks each part's renders and at least one measured dimension per part against its brief);
  4. the furniture (the bookshelf) and the picture frame are assemblies of one part per piece.
- **The twelve tasks** (`TASKS.md`): tier 1 parts 1–5 and tier 2 parts 6–10 of `practice-parts.md`, each copied with its process and material, but without the "Tests:" line (that is for scoring, not for the agent). Plus two whose statements differ from the examples, so they cannot be copied:
  - **bookshelf**: an oak bookcase 1200mm tall, 800mm wide and 280mm deep, four shelves with the lowest 100mm above the floor, a 6mm plywood back, a 40mm cord hole in the bottom shelf 30mm from the back; it must not wobble; it is not 3D printed;
  - **enclosure**: a PETG enclosure for a 70 × 40 × 1.6mm board with four M3 mounting holes on a 62 × 32mm rectangle and 12mm of components above it, a 10 × 5mm opening in one end for a USB connector, vents, and a screwed lid.
- **The practice agents' rules** (`BRIEF.md`):
  - Sources: only `README.md`, `examples/`, the CLI's help and the `aicad guide`/`aicad help` texts (which are what the MCP resources serve), and `aicad catalog`. **Not** `src/`, `tests/`, `docs/` (other than writing its own `docs/superpowers/practice/m2/<slug>/` and its report), `.superpowers/`, or git history.
  - Work in `docs/superpowers/practice/m2/<slug>/` as a project (`project.toml`, `parts/<slug>.py`); run every command as `uv run aicad … --root docs/superpowers/practice/m2/<slug>`; probes that may crash natively go through `uv run python tools/quiet.py`.
  - Workflow: the `design` prompt's six steps (the brief quotes `aicad.prompts.design_prompt` for each task, so the agent follows the same workflow an MCP client would).
  - Each part declares its process and material, has meaningful `checks()`, builds with no error and no `deprecated`, and has its renders (`--views iso,front`) under its own `out/` (gitignored; not committed).
  - Report format: exactly the tier 1 and tier 2 reports' (`docs/superpowers/practice/tier1/REPORT.md`): per part **Builds**, **Checks passing**, **Edit→build cycles**, **Matches conventional design** (yes / partially / no, and why: the language, the author, or the guidance), **Friction** (wanted / had to write / fix). The agents do not read the old reports; `BRIEF.md` gives the format with a blank example.
- **Dispatch**: three fresh agents, run in parallel, each on its own slugs: tier 1 (parts 1–5), tier 2 (parts 6–10), the assemblies (bookshelf, enclosure). Each writes only its own directories and its report.
- **Scoring**: a fourth fresh agent (it did not model any part) reads `practice-parts.md`, `TASKS.md`, the three reports, the parts' code, their renders and `aicad measure` of their key dimensions, and writes `REPORT.md`: a table of the 12 (builds, checks, conventional yes/partially/no, the reason class, the friction items), the bar's four items each marked met or not with evidence, and a comparison with the 1d tier reports' scores. "Partially" counts as **not** matching for the bar. The controller checks the scoring (it may overrule a score, saying why in `REPORT.md`) before the verdict stands.
- **If the bar is missed**: one improvement round. For each miss, classify:
  - *guidance* (the guide, the README or an example was silent or misleading): fix the guide or doc in this task, and re-run that part once with a new fresh agent;
  - *language inside M2's scope* (an M2 feature misbehaves): stop and report to the user with the case; do not patch the language inside this task;
  - *outside M2's scope*: it counts as a named gap (bar item 2) and goes to the friction log.
  After that round the verdict stands either way, and a miss is reported to the user, not re-run again.
- **Friction**: every new friction item the reports name becomes a numbered entry (19 onwards) in `friction-log.md`, in its existing style, and each is classified "fixed in M2c", "deferred to <milestone>" or "open".

**Tests** (`tests/test_m2c_practice.py`, written before the agents run, so it fails until they are done):
- the twelve slug directories exist, each with `project.toml` and at least one `parts/*.py`;
- for each: `aicad test <dir> --json` is `ok`, every main part's build has no `error` row and no `deprecated` row, and has at least one check, all passing;
- `bookshelf`'s main part's tree is an `assembly` with at least 7 child parts (4 posts or 2 sides, 4 shelves, a back), and its `guides` lists `aicad://guides/woodwork-casework`;
- `picture_frame`'s is an `assembly` with exactly 4 rail children;
- `enclosure`'s is an `assembly` whose `guides` is `["aicad://guides/fdm-enclosures"]`;
- the test's wall-clock time is reported in the task report; if the module takes more than 90s, its projects build once per session (a module-scoped fixture), not once per assertion.

**Steps:**
- [ ] (Implementer) Write `BRIEF.md`, `TASKS.md` and `tests/test_m2c_practice.py`; run the test: it fails (no projects). Commit: `git commit -m "M2c Task 7: the practice re-run brief, tasks and build test"`.
- [ ] (Controller) Dispatch the three practice agents with `BRIEF.md` and their slugs; wait for all three.
- [ ] (Controller) Run `uv run pytest tests/test_m2c_practice.py -q`; a failing part goes back to its agent once to fix (a build or check failure is the agent's to fix, within its own sources).
- [ ] (Controller) Dispatch the scoring agent; check its scores; record any overrule.
- [ ] (Controller) If the bar is missed, run the improvement round above, once.
- [ ] Add the friction entries and the `practice-parts.md` pointer; `uv run pytest -q`; all pass.
- [ ] Commit: `git commit -m "M2c Task 7: the M2 practice re-run: twelve parts, reports, scoring and friction"`.

---

### Task 8: Close M2c — spec §6 and §10, the friction log, the ledger

**Files:**
- Modify: `docs/superpowers/specs/2026-09-26-aicad-design.md` (§3.3, §3.4, §6, §7, §10), `docs/superpowers/friction-log.md` (statuses), `.superpowers/sdd/progress.md`.

**Interfaces:**
- *Consumes:* every task's report and Task 7's verdict.
- *Produces:* the spec's "Milestone 2c: done" paragraph and its carry-overs.

**Design:**
- **§10, "Milestone 2c: done"** (dated, branch `m2c`), as M2a's and M2b's are: each success criterion mapped to its tests and files:
  1. the resources and prompts → `tests/test_mcp_guides.py`; each guide's code builds → `tests/test_guides.py`; the bookshelf lists `aicad://guides/woodwork-casework` → `tests/test_m2c_examples.py`;
  2. README and examples in M2 spellings, no `deprecated` → `tests/test_m2c_examples.py` (with the compatibility fixtures named as the deliberate exception);
  3. the practice re-run → `docs/superpowers/practice/m2/REPORT.md` (the verdict, the score, e.g. "10 of 12 conventional") and `tests/test_m2c_practice.py`.
- **§10, "Milestone 2c carry-overs"**: the deferred items below, each with its reason and target, and anything the tasks found and deferred.
- **The friction log**: items 9, 10, 14, 15, 16 marked **Fixed** in M2c Task 1 (with the spelling); 11 "hint added; area quantities deferred to M8a"; 17 "guidance in `fdm-enclosures`; `Shell(keep_solid_below=)` deferred"; 13 and 18 "deferred" with their targets; item 8 "Fixed in M2c" (guides, resources, prompts, pointers; the evals' with/without comparison is 1e's).
- **Spec text**: each task's *(M2 decision, 2026-10-01, M2c Task N)* entries are checked present; §6's "Design guides (M2c)" paragraph says "as built"; §11's layer-2 row needs no change.
- **The ledger**: M2c done, with the suite count and the practice score.

**Tests:** none new. `uv run pytest -q` passes; `grep -n "M2c" docs/superpowers/specs/2026-09-26-aicad-design.md` shows the done paragraph and its carry-overs.

**Steps:**
- [ ] Write the §10 paragraphs and the friction statuses.
- [ ] `uv run pytest -q`; all pass.
- [ ] Commit: `git commit -m "Spec §10: M2c done, its carry-overs; friction log statuses"`.

---

## Deferred (out of M2c), with reasons

- **`press_fit(a, b, on=…)`** (friction 13): a new check with its own geometry (the shared ring within the fit's allowance). It belongs with **M3b**, the calibration loop, where press allowances become measured values. Meanwhile a numeric `check()` states the fit.
- **Per-part print orientation** (friction 18): it belongs in the process add-on contract's settings (**M3a**), next to the resin process's orientation on the plate. Meanwhile `allow()` with a reason and the project-wide `[fdm] print_direction` cover it, and the FDM guide says so.
- **Area quantities** (friction 11): a units change, part of the `Quantity` refactor the roadmap puts in **M8a**. M2c adds the hint only.
- **`Shell(keep_solid_below=…)`** (friction 17): the pocket idiom covers the case, and the guide teaches it. It is a language addition with no second use yet.
- **The Gridfinity stacking lip**: not a gap in the language (a tapered `Extrude` or a `Loft` profile); a practice agent may model it.
- **A Claude Code skill** (friction 8): the `design` prompt carries the same workflow over MCP. Whether a skill adds anything is a question for **1e**, which measures guided and unguided runs.
- **Evals with and without guides** (friction 8): **1e**.
- **More guides** (`cnc-metal`, `sla-resin`, `calibration`, `laser-boxes`, `sheet-enclosures`, `linear-motion`, `machine-frames`): each arrives with its process add-on or milestone (**M3a**, **M3b**, M4, M5, M7, M8), as the roadmap's contract says. `register_dir()` is the hook.
- **M2a carry-overs "into M2c or 1e"** not taken:
  - fuzz outcomes comparing the code and the path: test infrastructure, no user effect (**1e**);
  - batching patterns on derived faces: performance (later);
  - pattern-joint turn snapping and `spacing_text`: no practice part needs them (later);
  - `Sketch.polygon(points=)` with its origin outside: fails loudly already (later);
  - absolute source paths inside `bad-joint` messages: the text form would need the root when the message is made (**1e**);
  - `export --part` of a whole part pattern (later);
  - `volume` and `mass` of a whole part pattern (M2c adds only `bbox`) (later);
  - the cut ceiling's anchor on a partly covered opening (later).
- **M2b carry-overs not marked M2c** (OCCT crash classes, shell nondeterminism, bare-cause refusals, the taper, path, revolve, loft, split and draft limits, the boolean noise floor, `angle()` near square, fingerprint volumes, fuzz invariants, leaked children, Ctrl-C): unchanged, they stay in §10. None serves the guides or the re-run.
- **The flange's EN 1092-1 dimensions and the 1:8 wheel profile**: they need the standards in hand. They are noted, not checked.

## Decisions this plan makes where the spec is silent or ambiguous

Each is recorded in the spec by the task named, marked *(M2 decision, 2026-10-01, M2c Task N)*:
1. **Front matter is TOML between `+++` lines** (Task 3), with exactly `name`, `title`, `summary`, `processes`, `materials`; read with the standard library's `tomllib`, so no YAML dependency.
2. **The matching rule** (Task 3): parts only, not assemblies; the process in `processes`; the material in `materials` unless it is empty; topic guides (no processes) are never pointed to; sorted by name.
3. **The `guides:` line is printed by both `aicad build` and the MCP `build` tool** (Task 3), after the status line, only when not empty, so the CLI and MCP texts stay equal (`tests/test_mcp.py` compares them). Other commands do not print it.
4. **`register_dir()`** (Task 3) lets a process add-on ship its own guide directory (roadmap, process add-on contract, item 4). Unknown process kinds in front matter are not refused at load.
5. **`aicad guide` and `aicad help frames`** (Task 3) are the CLI twins of the new resources. An unknown guide name exits 2.
6. **`Datum.axial`'s table** (Task 1): v is the axis; u is +x, or +y for an x axis; n = u × v; `turn` turns the plane about the axis.
7. **`arc_to(center=)`, with `centre=` as an alias** (Task 1). The keyword matches the existing `.center` measure property; the alias spares agents a refusal over spelling. The end is projected onto the circle within 1% of the radius, and anything more is `invalid-sketch`.
8. **A planar face's `diameter`** is its outer circle's (Task 1); **`bbox` of a feature, an instance or a part pattern** is the union (Task 1).
9. **`python fragment` blocks** are only compiled; every other `python` block in the README and the guides builds in CI (Global Constraints).
10. **The 1d examples are frozen as fixtures** (`tests/fixtures/projects/examples_1d`), so the compatibility tests (hashes, goldens, `deprecated` counts) keep running until M3, and the M2a fixtures move to `examples/` (Task 6).
11. **The practice re-run uses the CLI twins of the MCP resources** (Task 7): the texts are equal (tested), and a subagent may not have the MCP server attached.
12. **The bookshelf and enclosure briefs differ from the examples** (Task 7), so a re-run agent cannot pass by copying.

## Decisions for the user (defaults chosen so work can proceed)

- **"No `deprecated` warning anywhere in CI".** Default: no `deprecated` from the examples, the README, the guides or the practice projects; the 1d compatibility fixtures keep emitting them until M3 removes the spellings, as §3.7 promises. The alternative, deleting the compatibility tests now, would drop the proof that old files still build.
- **`center=` or `centre=` for `arc_to`.** Default: `center=` canonical, to match the `.center` measure property, with `centre=` accepted as an alias.
- **The re-run's bookshelf and enclosure briefs.** Default: the varied briefs in Task 7 (an oak bookcase 1200mm tall; a 70 × 40mm board). The alternative is the original briefs, which the examples now answer outright.

## Self-review

| Requirement (spec §6, §10 M2c row and success criteria, M2c carry-overs, friction) | Task |
|---|---|
| Guides as package Markdown with front matter naming processes and materials (§6) | 3 (format), 5 (content) |
| A guide covers structure, joinery and fasteners, rules of thumb, and the idiom as code that builds (tested) | 5 |
| The first two guides: `woodwork-casework` (none or cnc; woods), `fdm-enclosures` (fdm) | 5 |
| Kits of process idioms come later, not in core | Deferred (none built) |
| Resources `aicad://guides`, `aicad://guides/<name>`, `aicad://reference/features`, `aicad://reference/frames` | 4 (features exists) |
| Prompts `design` (`object`, `process?`, `material?`) and `review-structure` (`file`) | 4 |
| `"guides"` in the result (§4.3) and the `guides:` text line | 3 |
| `aicad guide NAME`, `aicad guide` | 3 |
| Criterion 1: resources and prompts served; each guide's code builds in CI; the bookshelf lists `aicad://guides/woodwork-casework` | 4, 5, 6 |
| Criterion 2: README and examples (wall bracket, enclosure, bookshelf, a revolved knob) in M2 spellings; no `deprecated` | 6 |
| §3.1: examples, README and guides use `Assembly` from M2c on | 5, 6 |
| M2a: "M2c moves them to `examples/`" (the M2 enclosure and bookshelf) | 6 |
| Criterion 3: the practice re-run, its sources, report format, the bar (all build; ≥ 9 of 12; named gaps; no silent orientation errors; assemblies of one part per piece), reports in `practice/m2/` | 7 |
| Friction 8 (guides, resources, prompts, pointers) | 3, 4, 5 |
| Friction 9 (`Datum.axial`) | 1, used in 6 |
| Friction 10 (`arc_to(center=)`) | 1, used in 6 |
| Friction 11 (length × length) | 1 (hint); area quantities deferred |
| Friction 13, 18 | Deferred, with targets |
| Friction 14 (planar diameter), 15 (bbox of an instance), 16 (name hint) | 1 |
| Friction 17 (shell-last hollows the foot) | 5 (guide idiom); the language change deferred |
| M2a carry-over: `measure` of a whole part pattern | 1 (`bbox`); `volume`/`mass` deferred |
| M2b carry-over: cosmetic never-assigned messages (private attribute, wording, caught constructor) | 2 |
| M2b carry-over: `kill_tree` pid reuse | 2 |
| M2b carry-over: README lacks `gap()` and `fit(Length)` | 6 |
| Roadmap: the guide format compatible with the process add-on contract | 3 (`register_dir`, kinds not refused at load) |
| §11: honest limits in guides | Global Constraints, 5 |
| Spec §10's M2c status and carry-overs | 8 |
