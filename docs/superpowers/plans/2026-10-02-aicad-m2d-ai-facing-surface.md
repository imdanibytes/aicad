# aicad Milestone 2d: The AI-facing surface — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** close the gaps the M2 practice re-run left (8 of 12 against a bar of 9): the structure and orientation an agent gets wrong with a correct language. This plan delivers the M2d spec (`docs/superpowers/specs/2026-10-01-aicad-m2d-ai-facing-surface-design.md`, approved 2026-10-02, section 6 included):
- **booleans between parts** in an assembly: `Cut(target, by=tool)`, `Tool` parts (tool bodies), `meeting(a, b)` regions, dependency order with cycle refusal, and `cut_by[...]` tags (spec §1);
- **the wood kit** `aicad.kits.wood`: `finger_joint`, `rebate`, `dado`, `groove`, `mitre`, `butt`, each built only from core nodes, each with `reason=`, each refusing boards it does not suit (spec §1);
- **load direction** on ports (`load=`), a lint registry with reasons and fix hints, `allow(..., on=)` narrowed to one feature or port, and the lints `port-obstructed`, `load-on-brace`, `opening-too-small` and `load-across-layers` (spec §2);
- **knowledge as skills**: the Agent Skills format in the package, served over MCP, installable as a Claude Code plugin, and pushed into build output as Check items; the five first skills; the two M2c guides decomposed into them and deprecated (spec §3);
- **the proof loop**, run by the controller with fresh agents, at most three rounds (spec §6);
- **`aicad compare`** (spec §4);
- **the discoverability sweep**: friction 22 to 43 each fixed or deferred with a reason (spec §5);
- **the remaining skills** the rounds show are needed, and **the full twelve-part re-run** (spec §6, criterion 5);
- spec §3.1, §3.7, §4.2, §6 and §10, and the roadmap's M4b note, updated.

**Architecture:**
- **Part booleans (`aicad.core.boolean`, pure; `aicad.kernel.boolean`).** `Cut`, `meeting` and region selections are nodes an `Assembly` records, like its datums. A cut is an **assembly-level operation recorded in the assembly's graph**: the target part's own body and own cache entry are never edited. The assembly's evaluation applies its cuts after placing both parts, in one dependency order with its placements, datums and joints (`_placement_order` gains `"cut"` and `"meeting"` steps). From then on the cut body is the target's body everywhere: measure, lints, checks, render, export. The new faces carry a tag owned by the cut (`cut_by[<tool>]`). A cut result is cached under a key made of both parts' keys and their relative placement.
- **Kits (`aicad.kits`, pure).** A kit call records ordinary core nodes (`meeting`, `Cut`) and returns a `KitJoint` that the assembly assigns to `self.<name>`; each node it made is registered as `<name>_<role>` and carries the call (`wood.finger_joint`), its `reason=` and its line. A kit's refusal is a pure rule function the kernel runs on the evaluated meeting (`RegionInfo`), raising `bad-joinery`. `aicad.kits.electronics.Plug` is a `Tool` built from core features, sized from a catalog `Connector`.
- **Lints.** `aicad.lints` (pure) holds each lint's metadata (code, level, processes, what it measures, its fix, its origin). `aicad.kernel.lint` runs body lints (per part, as modelled), port lints (per part, on loaded or face ports) and assembly lints (`opening-too-small`, on placed bodies after cuts). Diagnostics record the features and ports they flag, so `allow(code, on=...)` can match them.
- **Skills (`aicad.skills`, pure).** Skills live in the package at `src/aicad/skills/<name>/`: `SKILL.md` (Agent Skills front matter `name`, `description`; a body with a `## Check` list), `aicad.toml` (what the skill matches), `resources/*.md`, and `example/` (an aicad project CI builds). The loader mirrors `aicad.guides` (package directory, `aicad.skills` entry points, `register_dir`, `AICAD_SKILL_DIRS`), sharing its directory code through a new private module `aicad._dirs`. A build reply carries `"skills"` (each matched skill with why it matched and its Check items) and the text form ends with a `skills:` line and the Check items. The MCP server serves `aicad://skills`, `aicad://skills/{name}`, `aicad://skills/{name}/resources/{file}` and `aicad://skills/{name}/example`; the repo root is a Claude Code plugin and marketplace whose `skills` path is `./src/aicad/skills/`, so the files exist once.
- **Guides: deprecated, not views** (§3.7). The two M2c guide files stay byte for byte, frozen; `aicad guide`, the `aicad://guides*` resources and `"guides"` keep working through 1e and are removed in M3. The `guides:` text line is replaced by the skills block. Nothing new points to a guide.
- **Compare (`aicad.compare`, pure, plus the worker).** Builds each option, renders each iso view at one shared scale into one sheet, and lists the numbers and the differences.

**Tech stack:** Python 3.14, build123d/OCP (kernel only), the official `mcp` SDK 2.2 (`MCPServer`: `resource`, resource templates, `prompt`, `tool`), `tomllib`, Pillow (the compare sheet), pytest + Hypothesis.

**Spec:** the M2d spec above, and `docs/superpowers/specs/2026-09-26-aicad-design.md`: §3.1 (Assembly: what it may do), §3.2 (ports), §3.6 (joints), §3.7 (deprecations), §4.2 (codes, lints, suppression), §4.3 (structured results), §5.3 (cache), §5.5 (error translation), §6 (IDE surface), §10 (M2d row and carry-overs).

**Evidence** (what M2d must answer):
- `docs/superpowers/practice/m2/REPORT.md` (8 of 12; the misses) and `docs/superpowers/practice/m2/seeds/REPORT-seeds.md` (shelf bracket 3 of 3 inverted, sliding box 3 of 3 butt corners);
- `docs/superpowers/research/2026-10-01-construction-conventions.md` (the craft content: checklists, rules of thumb with sources, the "how people ask" appendix);
- `docs/superpowers/friction-log.md` items 22 to 43;
- `docs/superpowers/occt-issues.md` (OCCT-029, -030, -031 for booleans and their measures);
- the roadmap's M4b note (`docs/superpowers/roadmap-backcast-cnc-router.md`, lines about "No cross-part feature").

**Plan style:** design briefs, as in M2a to M2c. Each task gives **Files**, **Interfaces** (what it consumes and produces, with exact names and signatures), **Design**, **Tests** (the contract: written first, watched failing, all implemented) and **Steps**. Tasks 6 and 9 are run by the controller, as M2c Task 7 was.

## File structure

```
src/aicad/
  _dirs.py                 NEW  pure: package/entry-point/env directory discovery shared by guides and skills
  core/boolean.py          NEW  pure: Cut, Tool, meeting, Meeting, RegionPattern, RegionRef, RegionInfo, KitCall
  kits/__init__.py         NEW  pure: KitJoint, kit_call()
  kits/wood.py             NEW  pure: finger_joint, rebate, dado, groove, mitre, butt, *_depth helpers, rules
  kits/electronics.py      NEW  pure: Plug (a Tool from a Connector)
  lints.py                 NEW  pure: LintInfo, LINTS, lints_text()
  skills/__init__.py       NEW  pure: the skills library
  skills/<name>/           NEW  SKILL.md, aicad.toml, resources/*.md, example/{project.toml,parts/*.py}
  compare.py               NEW  pure: option parsing, numbers, differences, the sheet's text
  kernel/boolean.py        NEW  cuts, meetings, regions, the cut cache key
  kernel/lint.py           MOD  registry, port and assembly lints, flagged features
  kernel/compare_sheet.py  NEW  the side-by-side image
  core/part.py             MOD  Assembly records Cut/meeting/Tool/KitJoint; port(load=); allow(on=)
  kernel/evaluate.py       MOD  "cut" and "meeting" steps; Built children replaced by cut bodies
  catalog/__init__.py, catalog/data.py  MOD  Connector, USB_C
  diagnostics.py           MOD  codes; Diagnostic.flags (internal)
  tree.py, paths.py, kernel/measure_expr.py, kernel/render.py, kernel/export.py, checks.py  MOD
  _build.py, replies.py, cli.py, mcp_server.py, prompts.py, reference.py  MOD
.claude-plugin/plugin.json, .claude-plugin/marketplace.json  NEW
docs/superpowers/practice/m2d/  NEW  the proof loop's brief, parts, rounds and reports
```

## Global Constraints

- **Inherited.** Everything in `.superpowers/sdd/m2b-constraints.md` still applies (and through it m2a, m1d, m1c, m1b and m1a), and so do the M2c plan's binding values. In particular:
  - Only `src/aicad/kernel/` imports OCP. The pure layers never import OCP or `aicad.kernel` (`tests/test_meta.py`). **M2d adds these pure modules** to `PURE`: `aicad._dirs`, `aicad.kits`, `aicad.lints`, `aicad.skills`, `aicad.compare` (`aicad.core.boolean` is already covered by `aicad.core`).
  - Every exception raised by aicad code derives from `aicad.errors.AicadError`; error codes are kebab-case; messages start with the path of the thing at fault; lengths carry units (`2mm`), angles `deg`.
  - Kernel ops never let a raw OCCT exception escape (`KernelOpError`). Every OCCT list is read through `aicad.kernel.history.shapes_of`.
  - Test oracles never call the code under test or its helpers: expected volumes from closed forms written in the test, expected normals from vector arithmetic in the test, and a region's side from its vertices.
  - Randomised sweeps use `random.Random(<fixed string seed>)`; the Hypothesis profile is `ci`.
  - **Never run a script that may crash natively as bare `python`**: `uv run python tools/quiet.py probe.py`.
  - **Process cleanup**: kill only PIDs you started, checked with `ps -p <pid> -o command`; never `pkill -f` or `killall`.
  - **OpenCascade catalog**: any new OCCT behaviour that crashes, misleads or gives wrong geometry gets an entry in `docs/superpowers/occt-issues.md` in the same commit as its guard or workaround.
  - **CPU and battery** (the user's standing rule): at most one full suite at a time, never in parallel with practice agents' builds or another suite; run the task's own tests while iterating and the full suite once at the end of the task; at most three practice agents at once; after a run, check for stray `python` processes you started (by PID) and end them.
- **Code sets.** M2d adds exactly these diagnostic codes, each listed in spec §4.2 by the task that adds it (the meta-tests must pass):
  - stopping errors: `cut-cycle` (Task 1), `bad-joinery` (Task 2);
  - warnings, in `ALLOWABLE`: `port-obstructed`, `load-on-brace`, `load-across-layers`, `opening-too-small` (Task 3);
  - advisory: `bad-skill` (Task 4), in `ADVISORY`, mirroring `bad-guide`.
  Every other error uses an existing code: `bad-feature-args`, `bad-check-args`, `encapsulation`, `reference-cardinality`, `no-effect`, `invalid-solid`, `feature-failed`, `needs-body`, `unknown-path`, `not-measurable`, `bad-request`, `bad-port`, `bad-allow`, `unit-mismatch`.
- **Schema 1, additive.** Every structured reply keeps `"schema": 1`. New keys only, nothing renamed or removed:
  - `BuildResult.to_dict()["skills"]` (Task 4); `"guides"` stays, deprecated;
  - the tree: an assembly node's `"cuts"`, `"meetings"` and `"kit_calls"` lists; a part node's `"cut_by"` list (the cuts applied to it); a tool node `"kind": "tool"` with `"approach"`; a port record's `"load"` (`[x, y, z]` or null);
  - `aicad compare --json` (Task 7) is a new reply kind with its own keys.
- **Serialize.** `serialize.FORMAT` becomes **8** in Task 1: a cache entry may now be a cut result (a `LocalBody` keyed by the cut key, holding the target's cut body in the target's own frame and the `cut_by` tags). No other task changes what an entry stores.
- **Binding M2d values** (decided here; each task records its own in the spec, marked *(M2 decision, 2026-10-02, M2d Task N)*):
  - **Cuts.** `Cut(target, by=...)` is recorded only in an `Assembly`, between its **direct** children (a part, a part-pattern instance, a `Tool`), or by a region of one of its own meetings. `by=` takes one tool or a list (applied in list order). The tool is unchanged ("keep tools"). A cut that removes less than the boolean noise floor (`ops` guard, max(1e-6·M, 1e-9mm³)) is `no-effect`; one that leaves the target in pieces is `invalid-solid`. A cut uses the tool's body **after** every cut applied to the tool, so cuts run in dependency order; a cycle (A cut by B, B cut by A, directly or through others) is `cut-cycle`, naming every step: `cut cycle: box.side cut by box.front -> box.front cut by box.side`.
  - **Order of an assembly's evaluation.** One dependency order over placements, joints, datums, meetings and cuts: a cut runs after the placements of its target and its tools and after every cut applied to its tools; a meeting runs after the placements of both its parts; a placement, joint or datum that uses a cut's faces runs after that cut. Meetings read the parts' **own** placed bodies (before any assembly cut), so a meeting never depends on a cut.
  - **Tags.** Every face a cut creates on its target carries `Tag(feature=<the Cut>, role="cut_by", key=<the tool's name relative to the assembly>)`: `box.side.cut_by[front]`, `box.side.cut_by[fl_meeting.slabs]`, `enclosure.case.cut_by[plug]`. The target's own tags survive (modified faces keep them; split faces' pieces keep them).
  - **Tools.** A `Tool` is a part kind (`"tool"`): a body that only cuts. It has no process and no material (setting either is `bad-feature-args`), no mass, no lints, no BOM line; `fits`, `no_interference` and `gap` refuse it (`bad-check-args`); export and render leave it out (an explicit `export --part <tool>` is `needs-body` naming why). It may declare `approach`: the direction, in its own axes, along which it leaves its seat (a plug pulled out).
  - **Meetings.** `meeting(a, b)` is the overlap of the two placed own bodies when its volume exceeds 1e-6mm³ (`kind="overlap"`), else their coplanar contact faces when the shared area exceeds 1e-6mm² (`kind="contact"`), else `reference-cardinality` naming the closest distance. Its frame's axes are `a`'s placed axes; its origin the centre of its box in that frame.
  - **Slabs.** `slabs(count=None, *, pitch=None, along=None, odd=False)`: `along` defaults to the axis of the region's longest extent; `pitch` defaults to the region's smallest extent; `count` defaults to `max(1, round(L / pitch))`, and with `odd=True` an even count becomes the nearer odd number to `L / pitch` (a tie goes up), at least 3. Slab `i` is the region between `i·L/n` and `(i+1)·L/n` along the axis, intersected with the region.
  - **Clearance.** `Cut(..., clearance=c)` grows a box-shaped region (a meeting box or a slab) by `c` on every face before cutting. On any other tool it is `bad-feature-args`.
  - **Load.** `port(..., load=d)`: `d` is the direction of the force the mating part puts on this part, in this part's own axes: one of `"+x"` … `"-z"`, `"down"` (= `"-z"`), `"up"` (= `"+z"`), or a non-zero 3-tuple. Only face, datum and frame ports take a load; a hole-pattern port with `load=` is `bad-port`.
  - **`port-obstructed`** (warning, every process): a face port whose face has material of the same part standing on it: sample a 25 × 25 grid over the port face's original outline (its feature's tool face), offset each point 1e-3mm along ±n, and classify both points against the final body; a point with material on both sides is covered. It fires when the covered area is at least max(1mm², 1% of the outline's area), naming the features whose tool boxes hold the covered points and the covered percentage.
  - **`load-on-brace`** (warning, every process): a loaded face port whose face, with θ the angle between the load and the face's inward normal, has 10deg < θ < 80deg (the mating part bears on a slope, typically a brace's diagonal) or θ > 100deg (the load pulls the mating part off the face: it hangs from the fixings, the brace above it).
  - **`load-across-layers`** (warning, `fdm`): a loaded port of an fdm part whose load is within 45deg of the print direction (`[fdm] print_direction`), unless the load presses toward the bed and, under at least 90% of a 9 × 9 grid on the port face, material runs unbroken from the face to the part's lowest level along the print direction (a column in compression).
  - **`opening-too-small`** (warning, every process): for each `Tool` with an `approach` in an assembly, its placed body swept along `approach` by the assembly's bounding-box diagonal overlaps the placed body (after cuts) of a part other than its host (the part whose port it is jointed or placed on) by more than max(1e-3mm³, the boolean noise floor). It names the part hit and where along the approach, from the tool's seat, the overlap starts and ends (0.01mm).
  - **Kit rule thresholds** (labelled typical in the kit's docs, from the research): a finger joint needs a corner overlap and at least 3 fingers; a rebate's depth (the overlap across `a`'s thickness) is at most 2/3 of `a`'s thickness and the overlap lies on two adjacent faces of `a`'s own box; a dado's and a groove's depth is at most 1/2 of `a`'s thickness; a mitre needs a corner overlap of two boards of equal thickness (within 1e-6mm); a butt needs a contact, not an overlap. Defaults: `rebate_depth(t) = t/2`, `dado_depth(t) = t/3`, `groove_depth(t) = t/3`; fingers about as wide as the thinner board is thick, an odd count.
  - **Skills.** A skill folder name equals its `name`, matching `[a-z0-9]+(-[a-z0-9]+)*`, at most 64 characters; `description` is one line of at most 1024 characters starting `Use when`; the `## Check` list has 1 to 12 items, each `- [ ] <id>: <text>` with a kebab-case `id` unique in the skill; a Check item's full id is `<skill>/<id>`.
- **Copy.** Skills, README and examples are written as the repo's docs are: plain English, short sentences, British spelling in prose, units on every number. **Honest limits (§11):** a rule of thumb is labelled `typical` or carries its source; where aicad has no check for a rule, the skill says so. Only M2 spellings in examples, skills and practice projects.
- **Compatibility.** Every existing test keeps passing, with only these sanctioned edits (the implementer lists each in the task report):
  1. `tests/test_meta.py`'s `PURE` gains the new pure modules (Tasks 2, 3, 4, 7).
  2. Exact result-key sets gain `"skills"`: `tests/test_schema.py`'s `RESULT_KEYS`, `tests/test_build.py` (about line 743), `tests/test_cli.py` (about line 136) (Task 4).
  3. A test that compares the whole text of `aicad build` or of the MCP `build` tool for a build that printed a `guides:` line: that line is replaced by the skills block of the same build (Task 4). Every build now ends with at least the `designing-an-object` block, so every whole-text build assertion gains it, and nothing else.
  4. Exact tree key sets gain the new tree keys (Tasks 1, 2, 3): wherever a test asserts the exact keys of an assembly node, a part node or a port record.
  5. `tests/kernel/test_serialize.py`'s format assertions become 8 (Task 1).
  6. The README's generated "Features" section is regenerated (`tests/test_reference.py`) (Tasks 1, 2, 3, 8).
  7. The MCP `INSTRUCTIONS` and the `design` prompt text change (Task 4): assertions of their exact text get the new text. `tests/test_m2c_practice.py`'s check that `BRIEF.md` quotes the design prompt compares it with the frozen M2c text, kept as `aicad.prompts.DESIGN_M2C`.
  8. `examples/wall_bracket.py` and `examples/enclosure` change (Task 5): `tests/test_m2c_examples.py`'s assertions about them follow (the wall bracket printed on its side; the enclosure's USB opening cut by a `Plug`).
  9. A test asserting the old wording of a message the sweep rewrites (Task 8), or the file names `render --section` writes (Task 8): the new wording or names, with the same code, path and source.
  10. Resource listings asserted exactly (`tests/test_mcp.py`, `tests/test_mcp_guides.py`) gain the new resources and templates (Tasks 3, 4).

  Nothing else in an existing test is edited. Old spellings keep building with `deprecated` warnings only.
- **TDD.** Write each task's tests first, watch them fail, then implement. The suite stays green after every task (`uv run pytest -q`; 5158 tests at 26368c7).
- Commit after each task. End commit messages with a blank line, then `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

---

### Task 1: Booleans between parts — `Cut`, `Tool`, dependency order, `cut_by` tags

**Files:**
- Create: `src/aicad/core/boolean.py` (the `Cut` and `Tool` nodes; `meeting` comes in Task 2), `src/aicad/kernel/boolean.py`;
  tests `tests/core/test_m2d_cut.py`, `tests/kernel/test_m2d_cut.py`, `tests/kernel/test_m2d_cut_cache.py`, `tests/test_m2d_cut_paths.py`.
- Modify:
  - `src/aicad/core/part.py` (`Assembly` records `Cut` nodes and `Tool` children; `Part.kind` `"tool"`; a `Cut` in a `Part` is refused);
  - `src/aicad/kernel/evaluate.py` (`_placement_order` gains `"cut"` steps; cut bodies replace `Built` children);
  - `src/aicad/kernel/ops.py` (`cut_body`: a history-tracked boolean cut of a tagged body by a shape);
  - `src/aicad/kernel/serialize.py` (`FORMAT = 8`), `src/aicad/cache.py` (`cut_key`);
  - `src/aicad/tree.py` (`"cuts"`, `"cut_by"`, tool nodes), `src/aicad/paths.py` and `src/aicad/kernel/measure_expr.py` (`cut_by[...]`, a cut's `removed`);
  - `src/aicad/checks.py` (tools refused by `fits`, `no_interference`, `gap`; `mass()` skips tools), `src/aicad/kernel/render.py`, `src/aicad/kernel/export.py` (tools left out);
  - `src/aicad/diagnostics.py` (`cut-cycle` in `STOPPING`), `src/aicad/__init__.py` (exports `Cut`, `Tool`), `src/aicad/reference.py` (the features reference lists them);
  - `docs/superpowers/specs/2026-09-26-aicad-design.md` (§3.1, §4.2, §4.3, §5.3);
  - sanctioned edits 4, 5, 6.

**Interfaces:**
- *Consumes:* `Part`, `Assembly`, `Node`, `Ref`, `caller_source`, `note_made` (`aicad.core.graph`, `aicad.core.part`); `PartPattern` instances; `Built`, `Built.moved`, `_placement_order`, `_frame_in`, `LocalBody`, `TaggedShape`, `Tag`; `ops` boolean guards (`_guard_volume`, `_noise`, `_require_within`); `cache.part_key`, `BuildCache.load/store`.
- *Produces:*
  - `aicad.core.boolean.Tool(Part)`: `kind == "tool"`; class attribute `approach: str | tuple | None = None`;
  - `aicad.core.boolean.Cut(target: Part, *, by: object, clearance: Quantity = 0*mm)` (a `Node`; `target`, `tools: tuple`, `clearance: float` in mm, `faces -> Ref`, `_kit: KitCall | None`), assigned to `self.<name>` in an `Assembly`;
  - `Part.cuts -> list[Cut]` (an assembly's, in recording order);
  - `aicad.kernel.boolean.apply_cut(built: Built, cut: Cut, cache, stats) -> None` and `cut_key(target_key: str | None, tool_keys: list[str | None], relative: list[list[float]], clearance: float) -> str | None`;
  - `aicad.kernel.ops.cut_body(body: TaggedShape, tool, tag: Tag) -> TaggedShape`;
  - the tree keys and the measure paths below.

**Design:**
- **Recording.** `Cut(target, by=...)` checks at construction: `target` is a direct child of the assembly being recorded that is a `Part` and not a `Tool` (a `Tool` target: `bad-feature-args` `a Tool only cuts; it cannot be cut`); a whole `PartPattern` target is `bad-feature-args` naming the instances (`cut each instance: Cut(self.posts[0], by=...)`); a grandchild is `encapsulation` (`Cut takes direct children of box; case.lid is inside case: put the Cut in case's build()`). `by` is a direct child part, a `Tool`, a part pattern (each instance, in index order), a region (Task 2), or a list of them; `target` among its tools is `bad-feature-args`. Recorded in a `Part` (not an `Assembly`), it is `bad-feature-args`: `Cut joins parts, so it belongs in an Assembly's build(); inside a part, cut with Extrude(cut=True)`. It must be assigned to `self.<name>`, as every node is (the never-assigned check covers it). `clearance` other than 0 on a part or tool is `bad-feature-args` (regions only, Task 2).
- **Tools.** `Tool` is a `Part` subclass recorded and cached like any part. The recorder refuses `process` or `material` set on a `Tool` class (`bad-feature-args` at the class line). An `Assembly` may hold `Tool` children, placed with `.at()`, `.on()` or `joint()`. A `Part` cannot (it has no children). `approach` is validated as a direction (`bad-feature-args` otherwise). `mass()` and the BOM skip tools; `fits`, `no_interference` and `gap` with a tool are `bad-check-args`: `enclosure.plug is a Tool: it carries no material; whether it reaches its seat is the opening-too-small lint`.
- **§3.1 amended.** `Assembly` may now also record `Cut` and (Task 2) `meeting`, and hold `Tool` children. The rule it still keeps: no body feature (`assembly-feature`), and no reference into a child's faces except through ports or through its own cuts' faces (`self.groove_cut.faces`), which belong to the assembly's own node. Encapsulation and the per-part cache hold: a part's `build()` never sees a cut made to it, and its own cache entry is unchanged; the cut is the assembly's.
- **Evaluation.** `_placement_order` gains a `("cut", cut)` step per cut, with the dependencies of the binding order (Global Constraints). A cycle among cut steps alone is `cut-cycle` (`cut cycle: box.side cut by box.front -> box.front cut by box.side`), and a mixed cycle keeps today's `placement cycle:` wording, naming cut steps as `box.side cut by box.front`. `apply_cut` takes the target's placed body and each tool's placed body (after the tool's own cuts), cuts in world coordinates (`ops.cut_body`, `BRepAlgoAPI_Cut` with `Modified`/`Generated` history through `shapes_of`), maps the result back to the target's own frame, and replaces the target's `Built` (its `body`, `local_body` and tag table); `on_feature` reports the `Cut` before it runs, so a crash names it. Guards: the removed volume (tool-sized `Common`, never a difference of two body volumes, per OCCT-029) below the noise floor is `no-effect` (`box.c1 removes nothing from box.side: box.front does not overlap it`); a result of two solids is `invalid-solid` naming the pieces' volumes.
- **Tags.** `cut_body` tags every face generated from the tool's faces `Tag(cut, "cut_by", key)`, `key` the tool's name relative to the assembly (`front`, `posts[2]`, `plug`); modified faces keep their tags; a face split by the cut keeps its tags on each piece.
- **Cache.** `cut_key` is a sha256 over `["cut", FORMAT, target_key, [tool keys], relative placements (each tool's placement relative to the target's, 4×4 rounded to 1e-9), clearance]`, where a target or tool key is its own part key extended by the keys of the cuts already applied to it. Any `None` makes it `None` (not cached). The entry stores a `LocalBody` in the target's own frame. Stats list it as `box.c1` among hits or misses.
- **Tree** (§4.3): the assembly node gains `"cuts": [{"name": "c1", "target": "side", "by": ["front"], "clearance": {"value": 0, "unit": "mm"}, "kit": null, "source": ...}]`; the target's node gains `"cut_by": ["box.c1"]`; a tool node is `"kind": "tool"` with `"approach"` (`[x, y, z]` or null), no `process`, `material` or `mass`. `inspect` shows a cut as `c1  Cut(side, by=front)  removes 1234.5mm3` and a tool as `plug  tool  approach +x`.
- **Paths and measures.** `box.side.cut_by[front]` resolves to the faces of `side`'s body tagged by a cut of its assembly with key `front` (none: `unknown-path` listing the keys); `box.c1` is the cut node: `box.c1.removed` is the removed volume (mm³), `bbox(box.c1)` the removed region's box. `query` and `render --highlight` take them.
- **Export and render** use the cut bodies; tools are left out.
- **OCCT.** A cut of a tagged body by a part touching it face to face (a board flush with another) is the case to watch for loose faces (OCCT-031's loose boxes after a boolean); any new misbehaviour goes into `occt-issues.md` in the same commit.

**Tests:**
- `tests/core/test_m2d_cut.py`: each refusal above with its code and message (`Cut` in a `Part`; a `Tool` target; a whole pattern target; a grandchild; the target among its tools; a non-zero clearance with a part tool; `process` on a `Tool`; a bad `approach`); a `Cut` never assigned is the never-assigned error; `Assembly.cuts` lists cuts in order; `aicad help features` lists `Cut` and `Tool`.
- `tests/kernel/test_m2d_cut.py` (closed-form oracles):
  - a 100 × 50 × 20mm board cut by a 30 × 30 × 30mm block overlapping one corner by 10 × 10 × 20mm: the target's volume is 100·50·20 − 10·10·20 mm³ (1e-7 relative), the tool's is unchanged, `box.c1.removed` is 2000mm³, and `box.side.cut_by[block]` is the two new walls (area 2·10·20mm², normals from vector arithmetic in the test);
  - **frames under turns**: the same with the assembly turned 37deg about z and the target placed `.at(x, y, z, turn=20deg)`: same volumes, and the new walls' normals equal the test's rotated vectors (1e-9);
  - `no_interference(side, block)` fails before the cut and passes after; `mass(box)` falls by the removed volume times density; `fits` and `no_interference` with a `Tool` are `bad-check-args`;
  - order: A cut by B and B cut by C, declared in the order A-cut first: B is cut first, and A's removed volume equals the overlap with B's cut body (closed form);
  - `cut-cycle`: A by B, B by A, and a three-step cycle, each naming every step in order;
  - a placement `.on(self.c1.faces)` of a third part lands on the cut wall (a frame from the cut faces), and runs after the cut;
  - `no-effect` for a tool that only touches; `invalid-solid` for a tool that slices the target in two, naming both volumes;
  - a part-pattern tool (`posts`, 4 instances) cuts four notches (volume closed form); each notch's faces are `cut_by[posts[i]]`;
  - export of the assembly to STEP holds the cut body and no tool; `render` draws no tool;
  - a 40-instance part-pattern tool cutting one board holds under a time bound (reads lists through `shapes_of`).
- `tests/kernel/test_m2d_cut_cache.py`: a second build is a cut hit; changing the tool's size, the target's size, the relative placement, or a cut applied to the tool each misses; moving the whole assembly (same relative placement) hits; the cut entry's format is 8; a cut whose target is uncacheable is not cached.
- `tests/test_m2d_cut_paths.py`: `aicad measure` of `box.side.cut_by[block].area`, `box.c1.removed`, `bbox(box.c1)`; `inspect` shows the cut and the tool lines; the tree keys `cuts`, `cut_by`, `kind: tool`, `approach`; an unknown key is `unknown-path` listing the keys.

**Steps:**
- [ ] Write the four test files; run `uv run pytest tests/core/test_m2d_cut.py tests/kernel/test_m2d_cut.py tests/kernel/test_m2d_cut_cache.py tests/test_m2d_cut_paths.py -q`; expect `ImportError: cannot import name 'Cut'`.
- [ ] Implement `aicad.core.boolean` (`Cut`, `Tool`) and the recording rules in `part.py`.
- [ ] Implement `ops.cut_body`, `kernel/boolean.py`, the `"cut"` steps in `evaluate.py`; then the cache key and `FORMAT = 8` (sanctioned edit 5).
- [ ] Tree, paths, measure, inspect, checks, render and export; `cut-cycle` in `STOPPING`; the reference and README section (sanctioned edit 6).
- [ ] Run the task's tests, then `uv run pytest -q` once; fix only sanctioned edit 4 assertions; list them.
- [ ] Record in the spec, marked *(M2 decision, 2026-10-02, M2d Task 1)*: §3.1's amended "What an Assembly may do" and "What it may not do" (cuts are assembly-level operations recorded in the assembly's graph; the target's own body and cache entry are unchanged); §4.2 `cut-cycle`; §4.3 the tree keys; §5.3 the cut key.
- [ ] Commit: `git commit -m "M2d Task 1: booleans between parts: Cut, Tool, cut order and cycles, cut_by tags, the cut cache"` (with the Co-Authored-By trailer).

---

### Task 2: `meeting(a, b)` and the wood kit

**Files:**
- Create: `src/aicad/kits/__init__.py`, `src/aicad/kits/wood.py`;
  `tests/core/test_m2d_meeting.py`, `tests/kernel/test_m2d_meeting.py`, `tests/core/test_m2d_wood_kit.py`, `tests/test_m2d_wood_kit.py`;
  fixtures `tests/fixtures/projects/m2d_wood/` (`project.toml`, `parts/kit_box.py`, `parts/hand_box.py`, `parts/core_box.py`).
- Modify:
  - `src/aicad/core/boolean.py` (`meeting`, `Meeting`, `RegionPattern`, `RegionRef`, `RegionInfo`, `KitCall`);
  - `src/aicad/core/part.py` (an assembly records meetings; assigning a `KitJoint` registers its nodes);
  - `src/aicad/kernel/boolean.py` (meetings, regions, rules), `src/aicad/kernel/evaluate.py` (`"meeting"` steps);
  - `src/aicad/tree.py` (`"meetings"`, `"kit_calls"`, a cut's `"kit"`), `src/aicad/paths.py`, `src/aicad/kernel/measure_expr.py` (a meeting's `volume`, `area`, `bbox`, `center`);
  - `src/aicad/diagnostics.py` (`bad-joinery`), `src/aicad/reference.py` (meetings, regions and the kit in the features reference);
  - `tests/test_meta.py` (`PURE` gains `aicad.kits`; sanctioned edit 1);
  - `docs/superpowers/specs/2026-09-26-aicad-design.md` (§3.1, §3.4, §4.2), `docs/superpowers/roadmap-backcast-cnc-router.md` (the M4b note).

**Interfaces:**
- *Consumes:* Task 1's `Cut`, `apply_cut`, the step order, `cut_body`.
- *Produces:*
  - `aicad.core.boolean.meeting(a: Part, b: Part, *, rule: Callable[[RegionInfo], str | None] | None = None) -> Meeting`;
  - `Meeting.slabs(count: int | None = None, *, pitch: Quantity | None = None, along: str | None = None, odd: bool = False) -> RegionPattern`; `RegionPattern[i] -> RegionRef`, `RegionPattern[a:b:c] -> RegionRef` (a selection of slabs);
  - `Meeting.half(toward: Part) -> RegionRef`;
  - `RegionInfo` (frozen dataclass, pure): `kind: str` (`"overlap"` | `"contact"`), `extents: tuple[float, float, float]` (mm, in `a`'s axes), `along: str` (the longest axis, a direction name), `depth: float` (the extent along `a`'s thinnest own-box axis), `a_thickness: float`, `b_thickness: float` (each part's thinnest own-box extent), `a_faces: tuple[str, ...]` (the faces of `a`'s own box the region lies on), `corner: bool` (the region's faces touched by `a`'s rest and `b`'s rest are adjacent), `volume: float`, `area: float`;
  - `aicad.kits.KitJoint`: `call: str`, `reason: str | None`, `nodes: dict[str, Node]` (role → node), `source: str | None`; `aicad.core.boolean.KitCall(call, reason, source, args)`;
  - `aicad.kits.wood`: `finger_joint(a, b, *, fingers: int | None = None, clearance: Quantity = 0*mm, reason: str | None = None)`, `rebate(a, b, *, reason=None)`, `dado(a, b, *, reason=None)`, `groove(a, b, *, clearance=0*mm, reason=None)`, `mitre(a, b, *, reason=None)`, `butt(a, b, *, reason=None)`, each returning a `KitJoint`; `rebate_depth(t: Quantity) -> Quantity`, `dado_depth(t)`, `groove_depth(t)`.

**Design:**
- **`meeting(a, b)`** records a `Meeting` node in the assembly (direct children only, as `Cut`); evaluated after both placements, from the own placed bodies (binding values). It changes no geometry. Measurable: `box.m.volume`, `.area` (a contact's shared area), `bbox(box.m)`, `.center`. A meeting with a `rule` runs it on its `RegionInfo`; a returned string is `bad-joinery` at the rule owner's line (the kit call), with the message `<path>: <string>`.
- **Regions.** `slabs` and `half` are lazy selections evaluated with the meeting; a contact meeting cannot be sliced or cut by (`bad-feature-args`: `meeting(front, side) is where they touch (a face, no overlap): it cannot cut; a joint needs the boards to overlap`). `half(toward=b)`: the overlap box split by the diagonal plane that contains the `along` axis and the edge where the box's face touched by `a`'s rest meets the face touched by `b`'s rest; it is the half adjacent to `toward`'s rest. Not a corner (the two faces opposite, a tee): `bad-feature-args` `meeting(front, shelf) is not a corner: front and shelf meet in a tee`. `Cut(..., by=region, clearance=c)` grows a box region by `c` per face (binding values).
- **Kit calls record core nodes, nothing else.** Each kind returns a `KitJoint`; `self.fl = wood.finger_joint(self.front, self.left, reason="strong corner")` registers `fl_meeting` and the cuts `fl_front`, `fl_left` (named after the parts' attribute names) and records the call once under `"kit_calls"`. The kinds:

  | kind | records | rule refuses (`bad-joinery`, with the fix) |
  |---|---|---|
  | `finger_joint(a, b, fingers=None)` | `m = meeting(a, b)`; `Cut(a, by=m.slabs(fingers, odd=fingers is None)[1::2], clearance)`; `Cut(b, by=m.slabs(...)[0::2], clearance)` | no overlap (`front and left only touch: a finger joint needs the boards to overlap at the corner by each other's thickness; lengthen front by 9mm`); not a corner; fewer than 3 fingers (`a 12mm-wide joint at 9mm fingers gives 1: use wood.rebate`) |
  | `rebate(a, b)` | `Cut(a, by=meeting(a, b))` | no overlap; depth over 2/3 of `a`'s thickness or through it; the overlap not on two adjacent faces of `a`'s box (`this is a housing in the face of a: use wood.dado`) |
  | `dado(a, b)` | `Cut(a, by=meeting(a, b))` | no overlap; depth over 1/2 of `a`'s thickness (`a dado deeper than half the side weakens it; typical is a third, 6mm in 18mm`) |
  | `groove(a, b, clearance=0)` | `Cut(a, by=meeting(a, b), clearance)` | no overlap; depth over 1/2 of `a`'s thickness |
  | `mitre(a, b)` | `m = meeting(a, b)`; `Cut(a, by=m.half(toward=b))`; `Cut(b, by=m.half(toward=a))` | no overlap; not a corner; unequal thicknesses (`a mitre of 9mm and 12mm boards is not at 45deg: use wood.rebate`) |
  | `butt(a, b)` | `meeting(a, b)` (the choice, named) | an overlap (`front and side overlap: a butt joint has them touch; shorten front by 9mm, or use rebate or finger_joint`) |

  Rebate, dado and groove depths are set by how far the boards overlap, which the author sizes; `rebate_depth`, `dado_depth` and `groove_depth` give the typical values to size them with (Decision for the user 4). `fingers=` overrides the count.
- **Transparent.** The tree's `"kit_calls"` entry is `{"name": "fl", "call": "wood.finger_joint", "args": {"a": "front", "b": "left", "fingers": null, "clearance": …}, "reason": "...", "made": ["fl_meeting", "fl_front", "fl_left"], "source": ...}`, and each made node's tree record carries `"kit": "fl"`. `inspect` prints the call, its reason, then each node it made in core spelling, valid as code: `self.fl_front = Cut(self.front, by=self.fl_meeting.slabs(5)[1::2])` (the count as evaluated). The existing placement `joint()` keeps its meaning; no kit name uses the word.
- **The roadmap.** M4b's "No cross-part feature: §3.1 forbids it, and this keeps it so" and the "What changed" bullet are rewritten: laser finger and tab joints between flat parts are `aicad.kits.wood.finger_joint` (or a laser kit's variant) on sheet parts, recorded in the assembly's graph as M2d's cuts are, so encapsulation and the per-part cache still hold; the `FingerJoint` value passed to both parts and its `port-mismatch` check are dropped, since one cut makes both sides; M4b adds kerf compensation (`clearance=` from `[laser] kerf`) and DXF export of cut bodies.

**Tests:**
- `tests/core/test_m2d_meeting.py`: `meeting` outside an `Assembly`, of a grandchild, of a part with itself: refused with codes; slab arguments validated (`count=0`, `pitch=-1mm`, `along="w"`); a contact region as `by=` is `bad-feature-args`.
- `tests/kernel/test_m2d_meeting.py` (closed forms):
  - two 9mm boards overlapping at a corner, 100mm tall: `kind` overlap, volume 9·9·100mm³, `extents` (9, 9, 100) in `a`'s axes, `along` `+z`, `corner` true, `depth` 9;
  - the same boards butted: `kind` contact, area 9·100mm², and a cut by it refused;
  - apart by 3mm: `reference-cardinality` naming `3mm`;
  - `slabs(odd=True)` on L = 100, pitch 9: 11 slabs (100/9 = 11.1); on L = 90: 11 (10 is even and 10.0 is a tie → up); `count=5` overrides; slab volumes 9·9·(100/n);
  - `half(toward=...)` volumes are each half the block; their faces' normals are the ±45deg diagonal computed in the test; a tee is refused;
  - the whole set under an assembly turned 30deg and boards placed with turns (frames under turns).
- `tests/core/test_m2d_wood_kit.py`: each kind records exactly the nodes in the table (names, `by=` selections, clearance); `reason=` lands in the tree; `KitJoint` registration names; the helpers' values (`rebate_depth(18mm) == 9mm`, `dado_depth(18mm) == 6mm`).
- `tests/test_m2d_wood_kit.py`:
  - **criterion 3** (`test_kit_box_and_hand_box_build_to_the_same_geometry`): `kit_box.py` (a 9mm plywood box, four walls jointed with `wood.finger_joint` at each corner, a 6mm bottom in `wood.groove`) and `hand_box.py` (the same box, each board cutting its own fingers and groove with `Extrude(cut=True)` from shared parameters, the M2c way) build to the same geometry: for each board, the symmetric difference of the two bodies has volume < 1e-6mm³ (computed in the test with `BRepAlgoAPI_Cut` both ways on the exported solids, not with aicad helpers) and equal bounding boxes (1e-6mm); each board's volume equals the closed form written in the test; `no_interference` passes for every pair in both; `mass` is equal;
  - `core_box.py` (the kit's calls written out by hand with `meeting` and `Cut`, as `inspect` prints them) builds to the same geometry as `kit_box.py`, and `inspect` of `kit_box` prints those lines;
  - each refusal of the table, at the kit call's line, with its fix;
  - `mitre` of two 18mm boards: each board's end is a 45deg face (normal from the test's vectors); `rebate` at `rebate_depth`; `dado` of a shelf in a side; `groove(clearance=0.15mm)`: the groove is 0.3mm wider and 0.15mm deeper than the lid's tongue (measured).

**Steps:**
- [ ] Write the fixtures and four test files; run them; expect `ImportError` for `meeting` and `aicad.kits`.
- [ ] Implement `meeting`, regions and `RegionInfo` (core then kernel), the `"meeting"` steps and rules.
- [ ] Implement `aicad.kits` and `aicad.kits.wood`; add `aicad.kits` to `PURE` (sanctioned edit 1).
- [ ] Tree, paths, measure, inspect, `bad-joinery`, the features reference and README section.
- [ ] Rewrite the roadmap's M4b note and "What changed" bullet as in the Design.
- [ ] Task tests, then `uv run pytest -q` once.
- [ ] Record in the spec *(M2 decision, 2026-10-02, M2d Task 2)*: §3.1 (meetings), §3.4 (regions, slabs, half, clearance), §4.2 `bad-joinery`, the kit's thresholds in §6 (kits paragraph replacing "Kits … come later").
- [ ] Commit: `git commit -m "M2d Task 2: meeting regions and the wood kit (finger_joint, rebate, dado, groove, mitre, butt); roadmap M4b"`.

---

### Task 3: Load direction, the lint registry, narrow `allow`, and the first four lints

**Files:**
- Create: `src/aicad/lints.py`, `src/aicad/kits/electronics.py`;
  `tests/core/test_m2d_load.py`, `tests/core/test_m2d_allow.py`, `tests/kernel/test_m2d_lints.py`, `tests/kernel/test_m2d_plug.py`, `tests/test_m2d_lint_criterion.py`, `tests/test_m2d_help_lints.py`;
  fixtures `tests/fixtures/projects/m2d_lints/`:
  - `bracket_f6ab7e0/` (the practice shelf bracket at f6ab7e0, byte for byte: `git show f6ab7e0:docs/superpowers/practice/m2/shelf_bracket/parts/shelf_bracket.py`, and its `project.toml`);
  - `bracket_seed2/` (`docs/superpowers/practice/m2/seeds/shelf_bracket-2/`, byte for byte);
  - `enclosure_f6ab7e0/` (the first-attempt enclosure at f6ab7e0, with only the annotation of Decision for the user 2 added and marked by a `# M2d criterion 2 annotation` comment).
- Modify:
  - `src/aicad/core/part.py` (`port(load=)`, `Port.load`; `allow(on=)`);
  - `src/aicad/kernel/lint.py` (the registry; port and assembly lints; flagged features);
  - `src/aicad/diagnostics.py` (`Diagnostic.flags`, internal; the four codes in `ALLOWABLE`);
  - `src/aicad/_build.py` (allow matching on flags), `src/aicad/tree.py` (port `"load"`);
  - `src/aicad/catalog/__init__.py`, `src/aicad/catalog/data.py` (`Connector`, `USB_C`);
  - `src/aicad/reference.py`, `src/aicad/cli.py` (`aicad help lints`), `src/aicad/mcp_server.py` (`aicad://reference/lints`);
  - `tests/test_meta.py` (`PURE` gains `aicad.lints`); sanctioned edits 4, 6, 10;
  - `docs/superpowers/specs/2026-09-26-aicad-design.md` (§3.2, §4.2, §6).

**Interfaces:**
- *Consumes:* Task 1's `Tool`, cut bodies and tool exclusion; `Built`, `port_frame`, the overhang sampler's grid helpers; `process_of`; `[fdm] print_direction`; `FaceKey`; `ToolBox`.
- *Produces:*
  - `Part.port(name, ref, *, face=None, hardware=None, load=None) -> Port`; `Port.load: tuple[float, float, float] | None` (a unit vector in the part's axes; a forwarded port keeps its child's load unless given);
  - `Part.allow(code, reason=None, *, on=None)`: `on` a feature, a feature-pattern instance, a face ref or a port of this part;
  - `aicad.lints.LintInfo(code: str, level: str, processes: tuple[str, ...] | None, measures: str, fix: str, origin: str)`, `aicad.lints.LINTS: dict[str, LintInfo]`, `aicad.lints.lints_text() -> str`;
  - `aicad.diagnostics.Diagnostic.flags: frozenset` (the feature, instance and port objects a lint flagged; not serialized);
  - `aicad.catalog.Connector(name, socket_w, socket_h, tip_w, tip_h, tip_length, overmold_w, overmold_h, overmold_length)` (kind `"connector"`), `aicad.catalog.USB_C`;
  - `aicad.kits.electronics.Plug(Tool)`: params `connector: Connector = USB_C`, `clearance: Length = 0.3*mm`, `point: Length = 0*mm`; port `tip`; `approach = "-z"` in its own axes (below).

**Design:**
- **`load=`** per the binding values. Tree port records gain `"load"`; `inspect` shows `port shelf  face base.end  load -z (down)`.
- **The registry.** `aicad.lints.LINTS` lists every lint, the v1 ones included (`thin-wall`, `potential-overhang`, `exceeds-build-volume`, `unused-port`), each with what it measures and its fix; a meta-test holds the registry equal to the kernel's implementations and to `ALLOWABLE`'s lint codes. `origin` is `"core"` or the kit's name (`"kits.wood"`), so a kit may contribute a lint by registering its info and its kernel implementation (none in M2d's first set). `aicad help lints` prints `lints_text()`: per lint `code  level  processes`, then `measures: …`, then `fix: …`. `aicad://reference/lints` serves the same text.
- **`port-obstructed`, `load-on-brace`, `load-across-layers`, `opening-too-small`** exactly as the binding values define them. Each message names the port or tool, what was measured, and the fix:
  - `shelf_bracket.seat is on shelf.end, but upright and gusset stand on 15% of it: a shelf joined here would cut through them; put the port on the face nothing stands on (shelf.start), and the gusset under the arm`;
  - `shelf_bracket.shelf's load (-z) pulls the shelf off its face (normal -z): the shelf would hang from the bracket, with the brace above it; a bracket carries the shelf on its arm's top face with the brace below; if the part is modelled upside down, give the load in its own axes (load="+z")`;
  - `hook.lip's load (-z) runs within 45deg of the print direction (+z): it pulls the layers apart; print the part on its side, or give [fdm] print_direction`;
  - `enclosure.plug (USB_C plug) cannot reach its seat: moving out along -x it hits enclosure.case from 7.50mm to 9.50mm out; cut the opening with the plug (Cut(self.case, by=self.plug)) and bring the socket within 6.65mm of the outer face (USB_C's insertion length, typical)`.
  Each diagnostic's `flags` holds the port (and, for `port-obstructed`, the covering features); its `source` is the port's or tool's line.
- **`allow(code, reason, on=x)`** suppresses a diagnostic of `code` only when every flag it carries is `x` or inside `x` (a face ref's faces, a pattern's instances); a body lint's flags are the features behind its flagged faces (the tags the lint already reads for `source`). Several scoped allows of one code coexist; each unused one is its own `unused-allow`. Without `on=`, today's whole-part behaviour is unchanged. `on=` of something not of this part is `bad-allow`. This fixes friction 28's scope half.
- **Connectors.** `USB_C` holds typical values from the research (§6: overmold about 11 to 13 × 6 to 8mm; insertion about 6.5mm) and the USB Type-C receptacle's 8.94 × 3.26mm opening, each labelled typical in `aicad catalog usb`: socket 8.94 × 3.26mm, tip 8.25 × 2.40 × 6.65mm, overmold 12.4 × 6.5 × 20mm. `Connector(...)` lets an author give a datasheet's numbers.
- **`Plug`** is an ordinary `Tool` built from core features: the tip box (grown by `clearance` per side) and the overmold box behind it, along its own −z from the tip face at the origin; with `point > 0` each box's top gains a 45deg point of that height (a printable roof). Port `tip` is the tip face (n +z, into the socket); `approach = "-z"`. Jointed `joint(self.pcb.usb, self.plug.tip)` to a socket port whose n points out of the socket, it seats in the socket.

**Tests:**
- `tests/core/test_m2d_load.py`: the accepted spellings, `"down"` = (0, 0, −1), a tuple normalised; a zero tuple, `"sideways"`, and `load=` on a hole-pattern port refused (`bad-port`); a forwarded port keeps the load; the tree's `"load"`.
- `tests/core/test_m2d_allow.py`: scoped allows of two features suppress only their own diagnostics; an allow `on=` another part's feature is `bad-allow`; two scoped allows of one code, one unused: one `unused-allow` at its line; an unscoped allow behaves as before (the existing allow tests pass unchanged).
- `tests/kernel/test_m2d_lints.py` (test parts written in the test; numbers from closed forms):
  - `port-obstructed`: an L bracket with the port on the face the upright and gusset stand on fires, naming both and the covered percentage (closed form: (40·5 + 5·76)/(40·100) = 14.5%); the port on the underside, cut by holes only, does not fire; a face 0.5% covered (under the threshold) does not;
  - `load-on-brace`: the arm-top port with `load="down"` does not fire; the underside port with `load="down"` fires (pulls off); a port on a 45deg gusset face fires (sloped); a 5deg face does not; an upside-down model with `load="+z"` on the underside does not;
  - `load-across-layers`: an fdm L printed standing (load along z, no column) fires; the same L printed on its side does not; a foot pad loaded straight down onto the bed (a column) does not; a `sls` part never gets it; `[fdm] print_direction = "+y"` changes the outcome as computed in the test;
  - `opening-too-small`: a plug seated 9.5mm inside a 2mm wall with a 10 × 5mm opening fires, with the range `7.50mm to 9.50mm` (closed form); after `Cut(case, by=plug)` with the socket 1mm inside, it does not; a plug whose envelope ends inside a 30mm-deep wall (the cut did not go through) fires; the host board is never counted;
  - each registered lint's info matches its implementation (the meta-test).
- `tests/kernel/test_m2d_plug.py`: `Plug()` volume equals the two boxes' closed form; `point=` adds the prisms; the `tip` port's frame; `aicad catalog usb` lists `USB_C` with its values marked typical.
- `tests/test_m2d_lint_criterion.py` (**criterion 2**): `port-obstructed` fires on `bracket_f6ab7e0` (`seat`) and on `bracket_seed2` (`shelf`); `opening-too-small` fires on `enclosure_f6ab7e0`; neither fires on `examples/wall_bracket.py`, `examples/enclosure`, or the M2c re-run enclosure (`docs/superpowers/practice/m2/enclosure`, with the same annotation); seed 1 (`shelf_bracket-1`, no ports) is recorded in the test's docstring as not applicable (Decision for the user 1).
- `tests/test_m2d_help_lints.py`: `aicad help lints` equals `lints_text()` and lists all eight lints; `aicad://reference/lints` is byte-equal.

**Steps:**
- [ ] Copy the three fixtures (byte for byte; add the annotation to the enclosure only); write the six test files; run them; expect failures (`unexpected keyword argument 'load'`).
- [ ] `load=` and the tree key; `allow(on=)` and `Diagnostic.flags`.
- [ ] `aicad.lints` and the registry; the four lints; `Connector`, `USB_C`, `Plug`.
- [ ] `aicad help lints`, the MCP resource (sanctioned edit 10), the features reference.
- [ ] Task tests, then `uv run pytest -q` once.
- [ ] Record in the spec *(M2 decision, 2026-10-02, M2d Task 3)*: §3.2 `load=`; §4.2 the four lints with their measured definitions, `allow(on=)`; §6 `aicad help lints` and the resource.
- [ ] Commit: `git commit -m "M2d Task 3: load= on ports, the lint registry, allow(on=), port-obstructed, load-on-brace, load-across-layers, opening-too-small, USB_C and Plug"`.

---

### Task 4: Skills — the library, build output, MCP, the Claude Code plugin; guides deprecated

**Files:**
- Create:
  - `src/aicad/_dirs.py` (directory discovery moved out of `aicad.guides`, which imports it; behaviour unchanged);
  - `src/aicad/skills/__init__.py`;
  - `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`;
  - `tests/fixtures/skills/` (`alpha/` matches process `fdm`; `beta/` matches materials `pine, oak` and kit `wood`; `gamma/` matches lint `port-obstructed` and `loads = true`; `always/` matches every build), each with a `SKILL.md`, an `aicad.toml`, one `resources/notes.md`;
  - `tests/test_skills_lib.py`, `tests/test_skill_pointers.py`, `tests/test_mcp_skills.py`, `tests/test_plugin.py`.
- Modify:
  - `src/aicad/guides/__init__.py` (imports from `_dirs`; nothing else);
  - `src/aicad/_build.py` (`to_dict()["skills"]`), `src/aicad/client.py` (`synthetic_reply`'s `"skills": []`);
  - `src/aicad/replies.py` (`skills_lines`; `guides_line` kept for `"guides"`, no longer printed);
  - `src/aicad/cli.py` (`aicad skill`; `cmd_build` prints the skills block instead of the `guides:` line; `aicad guide` prints a deprecation note on stderr);
  - `src/aicad/mcp_server.py` (resources, the `build` tool's text, `INSTRUCTIONS`), `src/aicad/prompts.py` (`design` and `review-structure` point to skills; `DESIGN_M2C` frozen);
  - `src/aicad/diagnostics.py` (`bad-skill` in `ADVISORY`);
  - sanctioned edits 1, 2, 3, 7, 10;
  - `docs/superpowers/specs/2026-09-26-aicad-design.md` (§3.7, §4.2, §4.3, §6, §7), `README.md` (installing the plugin; the skills).

**Interfaces:**
- *Consumes:* `aicad.guides`' loader pattern (tolerant readers, one strict check, caching on path and stat); the tree (`kind`, effective `process` and `material`, ports' `hardware` and `load`, `"kit_calls"`, tool nodes); a build's diagnostic codes; `aicad.catalog.lookup` (a hardware name to its kind).
- *Produces:*
  - `aicad.skills.Skill(name: str, description: str, body: str, checks: tuple[CheckItem, ...], match: Match, path: Path)` with `uri -> str` (`aicad://skills/<name>`) and `resources -> tuple[str, ...]`;
  - `aicad.skills.CheckItem(id: str, text: str)` with `full_id -> str` (`<skill>/<id>`);
  - `aicad.skills.Match(always: bool, processes: tuple, materials: tuple, kits: tuple, hardware: tuple, tools: bool, loads: bool, lints: tuple)`;
  - `aicad.skills.SkillMatch(skill: Skill, why: tuple[str, ...])`;
  - `SkillError(AicadError)` (`bad-request`), `UnknownSkillError(SkillError)`;
  - `SKILL_DIRS`, `register_dir(path)`, `skill_dirs()`, `load_skills(*, strict=False) -> dict[str, Skill]`, `check_skills()`, `skill(name)`, `index_text()`, `skill_text(name)` (the whole `SKILL.md`), `resource_text(name, file)`, `example_text(name)`, `matching(tree, codes) -> list[SkillMatch]`, `pointers(tree, codes) -> tuple[list[SkillMatch], list[SkillError]]`; entry-point group `aicad.skills`; env `AICAD_SKILL_DIRS`, `AICAD_SKILL_DIRS_ONLY`;
  - `aicad.replies.skills_lines(skills: list[dict]) -> list[str]`;
  - `BuildResult.to_dict()["skills"]`: `[{"name", "uri", "why": [...], "checks": [{"id", "text"}]}]`, sorted by name.

**Design:**
- **A skill folder** (`src/aicad/skills/<name>/`):
  - `SKILL.md`: front matter between `---` lines with `name` and `description` (Agent Skills; one line each, a value optionally in double quotes; other keys ignored by readers, refused by the strict check except `license`); then the body: when to use it, its steps, a `## Check` section in the binding format, and links to its resources by relative path (`resources/decisions.md`);
  - `aicad.toml`: one `[match]` table with exactly the keys of `Match` (defaults false or empty);
  - `resources/*.md`: decision tables, numbers with sources, a "sounds like" table (a non-expert's words → the convention);
  - `example/`: an aicad project (`project.toml`, `parts/*.py`) that `aicad test` passes in CI.
- **Matching** (pure, on the tree and the build's diagnostic codes): a skill matches when `always`; or some part node's effective process is in `processes` (when not empty) and its material in `materials` (when not empty), at least one of the two given; or a `"kit_calls"` call's kit (`wood` of `wood.finger_joint`) is in `kits`; or a port's hardware kind is in `hardware`; or `tools` and the tree has a tool; or `loads` and a port has a load; or a diagnostic's code is in `lints`. `why` lists each reason (`process fdm`, `material oak`, `kit wood`, `hardware connector on pcb.usb`, `tool enclosure.plug`, `load on shelf_bracket.seat`, `lint port-obstructed`).
- **Build output.** The text of `aicad build` and of the MCP `build` tool ends, after the status line, with:
  ```text
  skills: designing-an-object, mounting-and-bracing (aicad skill NAME, aicad://skills/NAME)
  check designing-an-object (every build):
    [ ] intake: The part file's docstring records ...
  check mounting-and-bracing (load on shelf_bracket.seat; lint port-obstructed):
    [ ] arm-under-shelf: The shelf rests on ...
  ```
  It replaces the `guides:` line (`"guides"` stays in the JSON, deprecated). `aicad test` and other commands do not print it; `aicad test --json` carries `"skills"` per part reply.
- **CLI.** `aicad skill` prints the index (a three-line entry per skill: name; what it matches; its description); `aicad skill NAME` prints the `SKILL.md`; `aicad skill NAME FILE` a resource (`resources/decisions.md`); `aicad skill NAME --example` the example project (each file under a `# file: <path>` header). Exit codes as `aicad guide`'s (0; 2 for an unknown name; 1 for a skill that does not load).
- **MCP.** Resources `aicad://skills` (`text/plain`), templates `aicad://skills/{name}` (`text/markdown`), `aicad://skills/{name}/resources/{file}` (`text/markdown`) and `aicad://skills/{name}/example` (`text/plain`), each byte-equal to the CLI's. Errors as the guide resources'. `INSTRUCTIONS` ends: `Start with the designing-an-object skill (aicad://skills/designing-an-object); a build's reply lists the skills that apply and their Check items: answer each. aicad://reference/frames explains u, v and n; aicad://reference/lints the lints.` The `design` prompt (`object`, `process?`, `material?`) becomes: read and follow `designing-an-object`, with the object, process and material filled in; `review-structure` reviews a file against the Check items of the skills its build lists. `DESIGN_M2C` keeps the M2c text (sanctioned edit 7).
- **The plugin.** The repo root is a Claude Code plugin and its own marketplace:
  - `.claude-plugin/plugin.json`: `name` `aicad`, `description`, `version` (aicad's), `"skills": "./src/aicad/skills/"`, and `mcpServers` `{"aicad": {"command": "uv", "args": ["run", "--directory", "${CLAUDE_PLUGIN_ROOT}", "--extra", "mcp", "aicad", "mcp", "serve"]}}`;
  - `.claude-plugin/marketplace.json`: name `aicad`, one plugin `aicad` with `"source": "./"`;
  - README: `claude plugin marketplace add <path or owner/repo>`, then `claude plugin install aicad@aicad`. The skills exist once, in the package; no symlinks (their behaviour in the plugin cache is not documented).
- **Guides deprecated** (§3.7 gains rows): `aicad guide [NAME]`, `aicad://guides`, `aicad://guides/{name}`, the `aicad.guides` entry-point group and `"guides"` in the result are kept, unchanged, until M3 (`"guides"` until the next schema); `aicad guide` prints `aicad guide is deprecated: use aicad skill (guides are removed in M3)` on stderr only, so its stdout and the resources stay byte-equal. The two guide files are frozen. The process add-on contract's item 4 becomes "ships skills" (`aicad.skills` entry points), recorded in the roadmap in Task 10.

**Tests:**
- `tests/test_skills_lib.py` (fixtures via `AICAD_SKILL_DIRS` and `_ONLY`): loading, fields, `Check` items with full ids; every malformed variant (no front matter, a `name` not the folder, a description not starting `Use when` or over 1024 characters, no `## Check`, a bad item line, a duplicate id, 13 items, `aicad.toml` with an unknown key or a wrong type, a duplicate skill name in a second directory) is skipped by readers and a `SkillError` naming the file under `strict=True`; `index_text()` written out in the test; `resource_text` of a missing file and of `../x` (refused: a resource is a file directly in `resources/`); entry points and `register_dir` as the guides' tests do.
- `tests/test_skill_pointers.py`: `matching` on hand-made trees for each rule and their `why`; an assembly's own process never matches; a CLI build of a fixture part ends with the skills block (exact text in the test); `--json`'s `"skills"`; a failed build still lists skills from its partial tree; `aicad test` prints no block; the MCP `build` text ends with the same block; `synthetic_reply` has `"skills": []`; a skill that fails to load is a `bad-skill` warning in the build.
- `tests/test_mcp_skills.py`: the four resources byte-equal to the CLI's; an unknown name is a not-found error listing the skills; `INSTRUCTIONS` names `designing-an-object`; the `design` prompt names the skill and fills the object.
- `tests/test_plugin.py`: both JSON files parse; `plugin.json`'s `skills` path starts `./` and is the package's skills directory; its MCP command names `aicad mcp serve`; the marketplace's plugin source is `./` and its name matches; every folder under the skills path passes `check_skills()`. (When the `claude` CLI is on PATH, `claude plugin validate .` exits 0; the test skips otherwise.)
- Existing guide tests pass unchanged; `aicad guide`'s stderr note is asserted in one new test.

**Steps:**
- [ ] Move the directory code to `_dirs.py` (the guide tests pass unchanged); create the fixtures; write the four test files; run them; expect `ModuleNotFoundError: aicad.skills`.
- [ ] Implement `aicad.skills`; add `aicad._dirs` and `aicad.skills` to `PURE`.
- [ ] `"skills"` in the result; `skills_lines`; the CLI and MCP block; `aicad skill`; the resources; `INSTRUCTIONS` and the prompts; `bad-skill`.
- [ ] The plugin files and the README section.
- [ ] Task tests, then `uv run pytest -q` once; fix only sanctioned edits 2, 3, 7, 10; list each.
- [ ] Record in the spec *(M2 decision, 2026-10-02, M2d Task 4)*: §6 "Skills" (format, directories, matching, the build block, the CLI, resources, the plugin) replacing "Design guides" as the current mechanism; §3.7 the guide deprecation rows; §4.2 `bad-skill`; §4.3 `"skills"`; §7 the `skills/` row.
- [ ] Commit: `git commit -m "M2d Task 4: skills: the library, Check items in build replies, aicad skill, MCP resources, the Claude Code plugin; guides deprecated"`.

---

### Task 5: The five first skills, and the examples brought to them

**Files:**
- Create, each with `SKILL.md`, `aicad.toml`, `resources/` and `example/`:
  - `src/aicad/skills/designing-an-object/`;
  - `src/aicad/skills/making-joints/`;
  - `src/aicad/skills/mounting-and-bracing/`;
  - `src/aicad/skills/fitting-parts/`;
  - `src/aicad/skills/housing-electronics/`;
  - `tests/test_skills.py`, `tests/test_m2d_examples.py`.
- Modify: `examples/wall_bracket.py` (load stated; printed on its side), `examples/enclosure/parts/*.py` (the board declares its USB-C socket; a `Plug` cuts the opening), `examples/bookshelf/parts/*.py` (shelves and back with `wood.dado` and `wood.rebate`), `README.md` (a "Skills" section; the kit and lints in the tour); sanctioned edit 8.

**Interfaces:**
- *Consumes:* Tasks 1 to 4 (the kit, `Plug`, `load=`, the lints, the skills format).
- *Produces:* the five skills, whose names and Check ids the proof loop's scorer uses.

**Design:**
- **Content comes from the research**, not from memory: each skill's `resources/numbers.md` cites the research section and its sources for every number, labelled typical where it is a rule of thumb; `resources/sounds-like.md` takes the research appendix's rows that belong to it; `resources/decisions.md` holds the decision rules. `SKILL.md` stays under about 120 lines: when to use it, its steps, how to do each step in aicad (the kit call, the port with `load=`, the `Plug`), and its Check list.
- **The two guides are decomposed** (a table in the task report maps each guide section to its new home): casework structure and joints → `making-joints` (a later `building-shelves-and-cabinets` takes the carcass layout); fasteners, inserts and clearances → `fitting-parts`; the board enclosure, standoffs, connector reach, vents and the screwed lid → `housing-electronics`; FDM walls, overhangs and orientation → `mounting-and-bracing` (orientation under load) and a later `designing-for-fdm`. What has no home yet stays in the frozen guides until Task 9.
- **Matching** (`aicad.toml`):

  | skill | matches |
  |---|---|
  | `designing-an-object` | `always = true` |
  | `making-joints` | processes `none`, `cnc` with the woods (`pine`, `oak`, `plywood`, `mdf`, `birch`, `beech`, `maple`, `walnut`, `ash`); kit `wood` |
  | `mounting-and-bracing` | `loads = true`; lints `port-obstructed`, `load-on-brace`, `load-across-layers` |
  | `fitting-parts` | hardware `bolt`, `insert`, `bearing`, `connector`; `tools = true`; lint `opening-too-small` |
  | `housing-electronics` | material `fr4`; hardware `connector`; lint `opening-too-small` |

- **Check items** (the ids are binding; the wording may be tightened by the implementer and by the loop's revisions):
  - `designing-an-object`: `intake` (the part file's docstring records the purpose, what it holds or carries, how plain or fancy, and the known constraints, each marked as given or assumed); `options` (at least two options considered, the choice and its reason stated); `pieces` (one Part per physical piece, each with its process and material, an Assembly placing them); `loads` (every port where the object carries or is carried states `load=`); `skills-answered` (every Check item of every skill the build lists is answered with evidence: a measure, a render, a check); `checks-pass` (every check passes; every warning is fixed or allowed narrowly with a reason); `measured` (the sizes the user gave are measured and match); `explained` (the answer says where the design departs from a skill's convention, and why).
  - `making-joints`: `corner-joint` (every corner of a box or carcass is a named joint other than a plain butt; a `wood.butt` carries a reason); `plywood-corner` (in plywood, a rebate or lock mitre unless a reason is given); `bottom-groove` (a box bottom sits in a groove in all four sides, unglued); `shelf-housed` (a fixed shelf sits in a dado or on a named support); `back-rebated` (a carcass back sits in rebates or a groove); `depth-limit` (no groove, dado or rebate deeper than the kit allows); `sliding-lid` (grooves in exactly three sides, the fourth side's top at or below the groove's bottom, the tongue 0.2 to 0.5mm thinner than its groove).
  - `mounting-and-bracing`: `load-stated`; `arm-under-shelf` (the carried thing rests on the arm's flat top face, which is the loaded port; nothing stands on it); `brace-below` (the brace is below the arm, meeting it at half its length or more from the wall); `arm-length` (2/3 to 3/4 of the shelf's depth, typical); `wall-fixing` (two fixings or more, the top one within 15mm of the arm's top, typical; into studs, or the anchors named); `shelf-fixing` (the shelf is fixed to the arm); `hanging` (a wall-hung cabinet or rack hangs on a French cleat or a hanging rail, not on screws through a thin back); `print-orientation` (a printed bracket lies on its side: no `load-across-layers`).
  - `fitting-parts`: `from-mating-part` (every hole and opening is sized from the mating part: `clearance()`, `fit()`, `insert_hole()`, a `Plug`); `plug-envelope` (a connector opening is cut by its plug's envelope, not the socket's size); `reach` (no `opening-too-small`); `bearing-seat` (a press fit from `fit()`, a shoulder that clears the inner ring, a corner smaller than the bearing's chamfer); `insert-boss` (a boss wall at least one hole diameter); `press-stated` (a press fit's interference is stated in a `check()`: aicad has no press-fit check yet); `sliding-fit` (a sliding part has a stated clearance).
  - `housing-electronics`: `board-part` (the board is its own Part in `fr4`, jointed by its hole pattern); `standoffs` (on the hole pattern, 3 to 5mm or more for parts underneath, with inserts or self-tap holes); `connectors-declared` (each edge connector is a port with its `Connector` and a `Plug` on it); `connector-flush` (each socket within about 1mm of the outer face, or the wall thinned there: no `opening-too-small`); `board-clearance` (0.5mm or more between the board and the inner walls); `lid` (a locating lip and screws into inserts in 8 to 9mm bosses, or snaps; it clears the components: a components envelope and `no_interference`); `vents` (pointed slots or a grid, about 2mm slots on 2mm webs, typical); `walls` (2mm or more, uniform: `min_wall`).
- **Worked examples** show each idiom on an object that is **not** one of the proof loop's five parts, so an agent cannot pass by copying: `designing-an-object` a printed wall hook (intake in the docstring, two options, load stated); `making-joints` a small plywood drawer (finger-jointed corners, a grooved bottom); `mounting-and-bracing` a printed headphone hanger (arm with the brace below, `load="down"`, printed on its side); `fitting-parts` a printed bearing block for a 608 (`fit()`, shoulder, corner radius, the press stated in a check); `housing-electronics` a sensor box for a 50 × 25mm board with a USB-C socket on a long side (a `Plug` cuts the opening, screwed lid).
- **Examples.** `examples/wall_bracket.py` states `load` on its shelf port and is printed on its side (the research convention; the docstring says why); `examples/enclosure` declares the board's USB-C socket as a port with `USB_C`, places a `Plug(point=…)` on it and cuts the opening with it; `examples/bookshelf` houses its shelves with `wood.dado` and its back with `wood.rebate`. Each builds with no warning.

**Tests:**
- `tests/test_skills.py`: `check_skills()` loads exactly the five; each has 1 to 12 Check items with the ids above; each `resources/numbers.md` cites a source or `typical` on every line that holds a number (a regex over lines with a unit); each `sounds-like.md` is a two-column table; each `example/` passes `aicad test` with no error, no warning and no `deprecated`; each example's build lists its own skill among `"skills"`.
- `tests/test_m2d_examples.py`: the three examples build clean; the wall bracket's shelf port has a load and no lint fires; the enclosure's opening is `enclosure.case.cut_by[plug]` and measures the plug's envelope plus clearance; the bookshelf's shelves sit in dados `dado_depth(18mm)` deep (measured); `no_interference` passes everywhere; each example lists the skills its tree implies (`making-joints` for the bookshelf; `housing-electronics` and `fitting-parts` for the enclosure; `mounting-and-bracing` for the bracket).

**Steps:**
- [ ] Write both test files; run them; expect failures (no skills, examples unchanged).
- [ ] Write the five skills, examples first (each `aicad test` green), then `SKILL.md`, then the resources.
- [ ] Update the three examples and the README (sanctioned edit 8).
- [ ] Task tests, then `uv run pytest -q` once.
- [ ] Commit: `git commit -m "M2d Task 5: the five first skills, decomposed from the guides and the research; examples state loads, cut with a Plug, and use the wood kit"`.

---

### Task 6: The proof loop (controller-run, with fresh agents)

This task is run by the controller. An implementer writes the brief, the parts list and the build test; fresh practice agents write the attempts; a fresh scorer per round scores them; the controller checks the scores, classifies the misses, makes or dispatches the revisions, and starts the next round.

**Files:**
- Create:
  - `docs/superpowers/practice/m2d/BRIEF.md` (the agents' brief);
  - `docs/superpowers/practice/m2d/TASKS.md` (the five task statements, in a non-expert's words);
  - `docs/superpowers/practice/m2d/PARTS.md` (the conventional design of each, the scorer's reference, with the research sections it comes from; not shown to the practice agents);
  - `docs/superpowers/practice/m2d/round-<r>/<slug>-<k>/` (`k` = 1, 2), `round-<r>/REPORT-<slug>-<k>.md`, `round-<r>/SCORES.md`;
  - `docs/superpowers/practice/m2d/REPORT.md` (every round's table, the revisions, the verdict on criterion 1);
  - `tests/test_m2d_practice.py`.
- Modify: `docs/superpowers/friction-log.md` (new entries from 44), skills, kit and lint files as the revisions require.

**Interfaces:**
- *Consumes:* what an outside agent sees: `README.md`, `examples/`, the CLI's help, `aicad skill` (and its resources and examples), `aicad help features|frames|lints`, `aicad catalog`.
- *Produces:* criterion 1's evidence.

**Design:**
- **The five parts** (`TASKS.md`), each written as the user would ask, with the intake answers a user would give (since no live user is present):
  1. `shelf_bracket`: brackets for a 200mm-deep pine shelf holding books, on a stud wall, made in nylon by an online SLS service;
  2. `sliding_box`: a box about 150 × 100 × 70mm outside in 9mm birch plywood with a lid that slides out, for pencils; the user has a table saw and a router table;
  3. `enclosure`: a PETG case for a 60 × 35 × 1.6mm board with four M2.5 holes on a 52 × 27mm rectangle, 10mm of components on top, and a USB-C socket on one short edge, flush with the board's edge; a cable must plug in while the case is closed; vents; a lid that unscrews;
  4. `spice_rack` (new): a pine rack for twelve 45mm jars 90mm tall, two shelves of six with a rail so jars cannot fall off, hung on a plasterboard wall;
  5. `storage_box` (new): a toy box in 12mm plywood, about 600 × 400 × 400mm, with a lid on two hinges.
  Their numbers differ from every example and skill example (copy risk, M2c carry-over).
- **`PARTS.md`** states each part's conventional design from the research (§1, §2, §5, §6), as must-haves the scorer checks: the bracket (arm under the shelf, brace below, arm 2/3 to 3/4 of 200mm, two or more wall fixings with the top one near the arm, a shelf fixing, the seat port loaded); the sliding box (named corner joints, a grooved bottom, grooves in three sides, a lowered front, a lid with clearance and a notch); the enclosure (standoffs on the pattern with inserts, the socket within about 1mm of the outer face, an opening sized to the plug, a lid with lip and screws into bosses, vents, walls ≥ 2mm); the spice rack (sides with housed shelves, a rail per shelf, a back or hanging rail, hung on a cleat or rail into studs or named anchors, the load stated at the hanging interface, no butt corners); the storage box (named corner joints suited to plywood, a bottom in a groove or rebate, a lid panel with hinge recesses at the back edge, a lid stay noted).
- **Agents.** Each attempt is one fresh agent (one model for every round, named in `REPORT.md`; M2c used `sonnet`), given `BRIEF.md`, `TASKS.md` and one slug and attempt number; ten agents per round, at most three at once. Sources: as M2c's brief, with `aicad skill` and `aicad help lints` added and the guides removed from the list; workflow: the `designing-an-object` skill; the report answers every Check item the final build lists, with evidence. They write only their own directory and report, and never read `docs/` beyond `TASKS.md` and the brief.
- **Scoring (strict).** A fresh scorer per round, who modelled nothing, scores each attempt as M2's `REPORT.md` did (code, `aicad test`, renders iso/front/a section, at least one `aicad measure` of a key dimension) against `PARTS.md` **and** every Check item of the skills the build lists. An attempt is **yes** only if it builds, its checks pass, it meets every must-have, and every applicable Check item holds; anything less is no ("partially" counts as no). The controller checks the scores and may overrule one, saying why in `SCORES.md`.
- **A round passes** when all ten attempts are yes: 6 of 6 for the three systematic misses and 4 of 4 for the new parts (criterion 1).
- **Revise and repeat.** After a round that does not pass, the controller classifies each miss:
  - *skill content* (missing, unclear, wrong) or *skill delivery* (the build did not list it, or its Check item was not pushed): revise the skills: split, merge, reword, add an item, or add a skill if the miss names a gap none covers;
  - *kit* (the convention still costs more than the shortcut, a kind is missing, a refusal is unclear): revise the kit (TDD, as a Task 2 change);
  - *lint* (a measurable mistake not flagged, or a misfire): add or tune a lint (TDD; a new code gets its §4.2 line and meta-test entry);
  - *discoverability*: pull the matching Task 8 fix forward;
  - *aicad bug* (a feature misbehaves): fix it as a bug (TDD) before the next round, and say so in `REPORT.md`;
  - *outside scope* (needs text, threads, sweeps, the intent-level API): stop the loop and report to the user; criterion 1 cannot be met by revision.
  Not allowed: changing a task's text (except an ambiguity the scorer names, recorded in `REPORT.md`), the must-haves, the bar or the scoring rule. Each round's revisions are one commit (`M2d Task 6: round <r> revisions: …`) after the task tests and one full suite; the next round re-runs **all ten** attempts with new fresh agents, so a revision cannot pass by regressing another part.
- **Cap: three rounds.** If round 3 does not pass, the loop stops: the verdict stands (criterion 1 not met), `REPORT.md` records every round and the remaining misses with their classes and the next lever each suggests (for example the intent-level API the spec defers), and the controller reports to the user. Tasks 7 and 8 go ahead (they do not depend on the verdict); Task 9 waits for the user's decision.
- **Friction.** New friction items the reports name are numbered from 44 in `friction-log.md` and given a status (fixed in M2d, deferred with target, or open into Task 8).

**Tests** (`tests/test_m2d_practice.py`, written before round 1, failing until the final round's directories exist): for the final round recorded in `REPORT.md`, each of the ten projects exists, `aicad test --json` is ok, no `error` or `deprecated` row, at least one check, all passing; each build's `"skills"` includes `designing-an-object`; `sliding_box-*` and `storage_box-*` trees have `"kit_calls"` and no butt without a reason; `shelf_bracket-*` has a loaded port and no `port-obstructed` or `load-on-brace`; `enclosure-*` has a tool and no `opening-too-small`. (The structural asserts encode only must-haves that are measurable; the scorer's verdict is the criterion.) Built once per module.

**Steps:**
- [ ] (Implementer) Write `BRIEF.md`, `TASKS.md`, `PARTS.md` and `tests/test_m2d_practice.py`; the test fails. Commit: `git commit -m "M2d Task 6: the proof loop's brief, tasks, conventional designs and build test"`.
- [ ] (Controller) Round 1: dispatch ten fresh agents, at most three at once; then the scorer; check its scores.
- [ ] (Controller) If the round fails and fewer than three rounds have run: classify, revise (tests and one full suite), commit, and run the next round.
- [ ] (Controller) Write `REPORT.md` (each round's table, the revisions, the verdict); add the friction entries; run `uv run pytest tests/test_m2d_practice.py -q`, then the full suite once.
- [ ] Commit: `git commit -m "M2d Task 6: the proof loop: <n> rounds, verdict <met|not met>"`.

---

### Task 7: `aicad compare`

**Files:**
- Create: `src/aicad/compare.py`, `src/aicad/kernel/compare_sheet.py`, `tests/test_compare.py`, `tests/test_m2d_compare_cli.py`.
- Modify: `src/aicad/cli.py` (`compare`), `src/aicad/actions.py` and `src/aicad/worker.py` (the `compare` action), `src/aicad/mcp_server.py` (the `compare` tool), `src/aicad/skills/designing-an-object/` (its `options` step and Check item use `aicad compare` for structural options), `tests/test_meta.py` (`PURE` gains `aicad.compare`), `docs/superpowers/specs/2026-09-26-aicad-design.md` (§6).

**Interfaces:**
- *Consumes:* the build worker's build and render actions; the tree; `mass`; checks and diagnostics in `BuildResult`.
- *Produces:*
  - `aicad.compare.Option(name: str, file: str, overrides: tuple[str, ...])`, `parse_option(text: str) -> Option`;
  - `aicad.compare.numbers(result: dict) -> dict` (`size` (bbox, mm), `mass` (g), `parts` (count, tools excluded), `checks` (`passed`, `total`, failed names), `lints` (code → count));
  - `aicad.compare.differences(trees: dict[str, dict]) -> list[str]`;
  - `aicad.compare.sheet_text(rows: list[dict], differences: list[str]) -> str`;
  - `aicad.kernel.compare_sheet.compose(images: list[tuple[str, Path]], out: Path) -> Path`;
  - CLI `aicad compare FILE [FILE ...] [--option "NAME FILE [-o K=V ...]"] [--root R] [--out DIR] [--json]`; MCP tool `compare(options: list[{"name": str | None, "file": str, "overrides": list[str]}], root?, out?)`.

**Design:**
- **Options.** A positional `FILE` is an option named after its stem (a second of the same stem gets `-2`). `--option` takes one shell-quoted string: a name, a file, then `-o K=V` pairs, so one file can be several options. Two or more options are required (`bad-request` otherwise).
- **Each option** is built (and its iso view rendered) through the worker, one after another, sharing the cache. A failed build is a row with its status and errors, not a failure of the command.
- **The sheet** (`<out>/compare/compare.png`): the iso renders side by side at one scale (each camera fitted to the largest option's box), each labelled with its name; and `<out>/compare/compare.md`: the table (option, status, size, mass, parts, checks, lints) and the differences. The text reply is the table and differences; `--json` gives `{"schema": 1, "options": [...], "differences": [...], "sheet": <path>}`; the MCP tool returns the text and the PNG.
- **Differences** (pure, on the trees): parts present in only some options (by path); a part's process or material that differs; params that differ (path, values); per part, the count of each feature type that differs; kit calls that differ (`fl: wood.finger_joint` vs `wood.rebate`); size or mass that differ by more than 1%. At most 20 lines, then `… N more`.

**Tests:**
- `tests/test_compare.py` (pure): `parse_option` spellings and errors; `numbers` from a fixture reply; `differences` on hand-made trees for each kind of difference, and the 20-line cap; `sheet_text` written out exactly.
- `tests/test_m2d_compare_cli.py`: `aicad compare` of `tests/fixtures/projects/m2d_wood/parts/kit_box.py` and a rebated variant (`--option`): exit 0; the PNG exists with both labels' widths (image width ≥ 2 × the single render's); the table's masses equal `aicad measure` of each; the differences name the kit call; one option failing to build is a row with its error; one option alone is `bad-request`; the MCP tool returns the same text and an image.

**Steps:**
- [ ] Write both test files; run them; expect failures.
- [ ] Implement `aicad.compare`, the sheet, the action, the CLI and the MCP tool; add `aicad.compare` to `PURE`.
- [ ] Update `designing-an-object` (its `options` step and item mention `aicad compare`); its example still builds.
- [ ] Task tests, then `uv run pytest -q` once.
- [ ] Record in spec §6 *(M2 decision, 2026-10-02, M2d Task 7)*: the command, the option syntax, the sheet, the MCP tool.
- [ ] Commit: `git commit -m "M2d Task 7: aicad compare: options side by side, numbers, checks and lints, differences"`.

---

### Task 8: The discoverability sweep (friction 22 to 43)

**Files:**
- Create: `tests/test_m2d_friction.py`, `tests/test_friction_log.py`.
- Modify: as each item needs: `src/aicad/kernel/render.py` and `src/aicad/cli.py` (22, 26), `src/aicad/reference.py` (23, 24, 25, 35, 36, 38, 40), `src/aicad/kernel/explain.py` and `src/aicad/kernel/evaluate.py` (23, 29, 40), `src/aicad/core/sketch.py` (24), `src/aicad/core/part.py` (35), `src/aicad/core/features.py` and `src/aicad/kernel/measure_expr.py` (37), `src/aicad/cli.py`, `src/aicad/actions.py`, `src/aicad/mcp_server.py` (41), `src/aicad/checks.py` and `src/aicad/kernel/lint.py` (42), the skills where an idiom belongs; `docs/superpowers/friction-log.md` (every status); `README.md` (regenerated section); sanctioned edits 6, 9.

**Interfaces:**
- *Consumes:* Task 3's `allow(on=)`; Task 5's skills.
- *Produces:* the per-item changes below; `Part.add(name: str, node) -> node`; `Sketch.slot(length, width, *, along="u")`; `Holes(..., at=polar(n, radius))`; `aicad measure FILE EXPR [EXPR ...]`; `min_wall(t=None, *, on=None)`.

**Design** — each open item fixed or deferred with its reason:

| # | item | outcome |
|---|---|---|
| 22 | `render --section` overwrites the plain view | **fix**: a section writes `<name>-<view>-section-<plane>.png` and keeps the plain views; the help says the cut side faces the camera unless `--flip` |
| 23 | cut direction undocumented | **fix**: the features reference states that `Extrude(cut=True)` runs against n, with an example from a datum; `inspect` prints each cut's direction (`cuts along -z, against the face's n`); a `no-effect` cut's message names the direction it went and the side the body is on |
| 24 | `Sketch.slot` argument order | **fix**: `Sketch.slot(length, width, *, along="u")` with the names in the help table (positional calls unchanged); `along="v"` turns it |
| 25 | inline `Datum` refused | **fix**: the refusal names the fix (`assign it: self.level = Datum.offset(...); for several, Datum.offsets`), and the reference has a loop example with `Datum.offsets` |
| 26 | views are fixed world directions | **fix**: `--views` also takes a direction (`along+x`, `along-z`), a view looking along it |
| 27 | countersunk teardrop | already **deferred** to M3 (hole vocabulary) |
| 28 | short bridges; whole-part `allow` | **fixed** by Task 3's `allow(on=)`; the bridge-length threshold **deferred** to M3a (process settings in the add-on contract, where a `max_bridge` belongs with the printer's profile) |
| 29 | a port on a split face refused | **fix**: a face port resolves to the piece holding its nominal frame's origin when exactly one does; otherwise the error names each piece's centre and suggests a datum seat |
| 30 | no worked screwed lid | already **fixed** in M2c; now in `housing-electronics` |
| 31 | no SLS or CNC guide | already **deferred** to M8; partly met: `designing-an-object` matches every build |
| 32, 33 | catalog tables; text | already **deferred** to "Later" |
| 34 | rounded rectangle | already **fixed** in M2c (idiom); `Sketch.rect(radius=)` **deferred** ("Later": a convenience, the idiom works) |
| 35 | loop of differently sized features | **fix**: `Part.add(name, node)` (validates the name as attribute assignment does) and a reference example |
| 36 | circle at (x, y) | **fix**: the `Sketch` help shows `.at()` beside `circle` |
| 37 | `Holes(at=polar)`, one hole's measure | **fix**: `Holes(d, at=polar(n, radius, start=0deg))`; `bbox(f.holes[0])` and `f.holes[0].center` measure one hole |
| 38 | one pattern instance cannot differ | **fix by idiom**: the subclass idiom in the reference; `rails[2].set(...)` **deferred** ("Later": no second case) |
| 39 | stability check | already **deferred** to M8 |
| 40 | loft before its body | **fix**: the `Loft` help says joins need the body first; the refusal names the order |
| 41 | one `measure` expression per call | **fix**: `aicad measure FILE EXPR [EXPR ...]` and the MCP `measure` tool's `expr: str | list[str]`, one result line each, one build |
| 42 | `min_wall` project-wide | **fix**: `min_wall(t, on=feature)` per feature in `checks()`, and `allow("thin-wall", on=...)` narrows the lint |
| 43 | headroom is one number | **deferred** with reason: modelling the components as an envelope and checking `no_interference` with the lid (taught by `housing-electronics`) answers it without a new check |
| 19 | mirror placement (M2c carry-over) | **deferred** to "Later" (Candidate C layouts): the `HAND` subclass idiom works and `making-joints`' example shows it |

The friction log's status line of each item states the outcome, the commit, and for a deferral its reason and target.

**Tests:**
- `tests/test_m2d_friction.py`: one test per fixed item: a section keeps the iso file and writes the named section file; `inspect` shows a cut's direction and a missing cut's message names it; `Sketch.slot(length=14*mm, width=5*mm, along="v")` equals a turned slot (bbox); the inline-datum refusal names `Datum.offsets`; `--views along-z` renders; a port on a split face resolves (or names the pieces); `Part.add` registers and refuses a bad name; `Holes(at=polar(4, 42.5*mm))` builds 4 holes at the closed-form centres and `bbox(flange.bolts[0])` is one hole's; the `Loft` refusal names the order; `aicad measure` with three expressions prints three lines from one build; `min_wall(1*mm, on=self.lip)` passes where the project-wide 2mm fails, and the lint narrows.
- `tests/test_friction_log.py` (**criterion 4**): parses `friction-log.md`; each item 22 to 43 has a status line that starts **fixed** or **deferred**, a deferral names a reason and a milestone or "Later"; none is "open".

**Steps:**
- [ ] Write both test files; run them; expect failures.
- [ ] Fix each item in the table's order, each with its test passing.
- [ ] Update every status line in `friction-log.md`.
- [ ] Task tests, then `uv run pytest -q` once.
- [ ] Commit: `git commit -m "M2d Task 8: the discoverability sweep: friction 22 to 43 fixed or deferred with reasons"`.

---

### Task 9: The remaining skills, and the twelve-part re-run (controller-run)

**Files:**
- Create: new skill folders under `src/aicad/skills/` as the rounds showed are needed; `docs/superpowers/practice/m2d/rerun/` (`TASKS.md`, twelve slug directories, the agents' reports, `REPORT.md`); `tests/test_m2d_rerun.py`.
- Modify: `tests/test_skills.py` (its expected set of skills), the frozen guides' remaining content now has a home (the task report says where each section went).

**Interfaces:**
- *Consumes:* Task 6's `REPORT.md` (which gaps the rounds showed), Tasks 7 and 8.
- *Produces:* criterion 5's evidence.

**Design:**
- **Which skills.** A candidate from the spec's list (`allowing-for-wood-movement`, `building-shelves-and-cabinets`, `fastening`, `designing-for-fdm`, `preparing-resin-prints`, `machining-parts`, `working-to-a-standard`) is written only if a round's miss or friction item names its gap, or the twelve-part set needs it and no skill covers it (the set has SLS, CNC and FDM parts the five do not cover: `machining-parts` and `designing-for-fdm` are the expected ones). Each follows Task 5's format and tests; the task report lists each skill with the evidence that called for it, and each candidate not written with why.
- **The re-run.** The twelve parts of `docs/superpowers/practice/m2/TASKS.md`, with the M2c carry-overs fixed first: the bookshelf's wording ("four shelves above the base, plus a top"; "the cord hole's centre 30mm from the back panel's front face"), and the knob and enclosure tasks given sizes no example or skill example has. One fresh agent per tier, as M2c's Task 7 (three agents, at most three at once), with the Task 6 brief's sources and workflow; one fresh scorer, by `REPORT.md`'s method (strict, "partially" is no); the controller checks the scoring.
- **The bar** (criterion 5): at least 9 of 12 conventional, and each miss names a gap outside M2d's scope (text, threads, sweeps, the intent-level API). It is run **once**: a miss is reported to the user, not re-run.

**Tests** (`tests/test_m2d_rerun.py`): the twelve projects build with `aicad test --json` ok, no `error` or `deprecated`, at least one check each, all passing; the bookshelf and the picture frame are assemblies of one part per piece (as `test_m2c_practice.py` asserts); every build lists `designing-an-object`. `tests/test_skills.py`'s expected set lists the new skills, each with a building example.

**Steps:**
- [ ] (Implementer) Write the new skills, each with its tests; one full suite; commit `M2d Task 9: skills <names>`.
- [ ] (Implementer) Fix the three task statements; write `rerun/TASKS.md` and `tests/test_m2d_rerun.py` (failing). Commit.
- [ ] (Controller) Dispatch the three practice agents; then the scorer; check the scores.
- [ ] (Controller) Write `rerun/REPORT.md` with the verdict on criterion 5; friction entries; `uv run pytest tests/test_m2d_rerun.py -q`, then the full suite once.
- [ ] Commit: `git commit -m "M2d Task 9: the twelve-part re-run: <score> of 12"`.

---

### Task 10: Close M2d — the spec, the roadmap, the friction log, the ledger

**Files:**
- Modify: `docs/superpowers/specs/2026-09-26-aicad-design.md` (§3.1, §3.7, §4.2, §6, §10, §11), `docs/superpowers/specs/2026-10-01-aicad-m2d-ai-facing-surface-design.md` (status: done, with a pointer to §10), `docs/superpowers/roadmap-backcast-cnc-router.md` (the process add-on contract's item 4: skills), `docs/superpowers/friction-log.md`, `.superpowers/sdd/progress.md`.

**Interfaces:**
- *Consumes:* every task's report; Task 6's and Task 9's verdicts.
- *Produces:* the spec's "Milestone 2d: done" paragraph and its carry-overs.

**Design:**
- **§10's M2d row** loses "(proposed; spec under review)"; **"Milestone 2d: done"** (dated, branch `m2d`) maps each success criterion to its evidence:
  1. Task 6's `REPORT.md` final round (10 of 10, or the score and the user's decision) and `tests/test_m2d_practice.py`;
  2. `tests/test_m2d_lint_criterion.py` (with seed 1 not applicable, as decided);
  3. `tests/test_m2d_wood_kit.py::test_kit_box_and_hand_box_build_to_the_same_geometry`;
  4. `tests/test_friction_log.py` and the friction log's statuses;
  5. Task 9's `rerun/REPORT.md` and `tests/test_m2d_rerun.py`.
- **Carry-overs**: everything deferred (Task 8's table), anything the rounds found and did not fix, the guides' removal in M3, and the candidate skills not written with their reasons.
- **The roadmap**: the process add-on contract's item 4 ("its own guide") becomes "its own skills, through the `aicad.skills` entry-point group"; the M4b note is already rewritten (Task 2) and is checked present.
- **§11's layer 2** names skills, kits and lints.
- **Spec text**: each task's *(M2 decision, 2026-10-02, M2d Task N)* entries are checked present.
- **The ledger**: M2d done, the suite count, the loop's rounds and the re-run's score.

**Tests:** none new. `uv run pytest -q` passes; `grep -n "Milestone 2d: done" docs/superpowers/specs/2026-09-26-aicad-design.md` finds the paragraph.

**Steps:**
- [ ] Write §10's paragraphs, the other spec edits, the roadmap item, the friction statuses and the ledger.
- [ ] `uv run pytest -q` once.
- [ ] Commit: `git commit -m "Spec §10: M2d done, its carry-overs; roadmap add-on contract ships skills"`.

---

## Success criteria → their tests or measures

| spec §6 criterion | measured by |
|---|---|
| 1. Final round: 6 of 6 for the three systematic misses, both new parts in both attempts | Task 6: `docs/superpowers/practice/m2d/REPORT.md`'s final-round table (strict scorer, controller-checked); `tests/test_m2d_practice.py` (builds, checks, and the measurable must-haves) |
| 2. `port-obstructed` on the first-attempt brackets, `opening-too-small` on the first-attempt enclosure, neither on the examples | Task 3: `tests/test_m2d_lint_criterion.py` (fixtures from f6ab7e0 and seed 2; the enclosure with the declared socket; `examples/`); seed 1 not applicable (no port) |
| 3. A finger-jointed box with the kit and by hand build to the same geometry | Task 2: `tests/test_m2d_wood_kit.py` (symmetric difference < 1e-6mm³ per board, closed-form volumes, equal boxes and mass) |
| 4. Every friction item 22 to 43 fixed or deferred with a reason | Task 8: `tests/test_friction_log.py`, and a test per fix in `tests/test_m2d_friction.py` |
| 5. The twelve-part re-run scores at least 9 of 12, each miss outside scope | Task 9: `docs/superpowers/practice/m2d/rerun/REPORT.md`; `tests/test_m2d_rerun.py` |

## Deferred (out of M2d), with reasons

- **The intent-level API** (parts declaring their purpose): out of scope by the spec; revisited only if Task 6's rounds still miss with skills, kits and lints in place.
- **Dovetails and mortise-and-tenon**: later, on the same kit pattern (the spec says so).
- **A lint for unnamed joints** (two wood parts meeting with no kit call): not in the first set; a candidate revision if a round shows butt corners still pass silently.
- **`sla` for `load-across-layers`**: the `sla` process arrives in M3a; the lint takes it then.
- **Bridge-length threshold, `Sketch.rect(radius=)`, `rails[i].set()`, mirror placement, the headroom footprint**: Task 8's table.
- **More connectors** (micro-USB, USB-A, barrel jacks): `Connector(...)` takes a datasheet's numbers; the catalog grows with M3's wider catalog.
- **Rendering tools** (a ghosted plug in renders): not needed by any criterion.

## Decisions this plan makes where the spec is silent or ambiguous

Each is recorded in the spec by the task named, marked *(M2 decision, 2026-10-02, M2d Task N)*:
1. **A cut is the assembly's operation** (Task 1): recorded in the assembly's graph between direct children; the target's own body and cache entry are unchanged; the result is cached by both keys and their relative placement. This is how §3.1's "no cross-part feature" rule changes: the reasons it gave (encapsulation, the per-part cache) still hold.
2. **Cuts use the tool's cut body; meetings use own bodies** (Tasks 1, 2), so cuts chain in dependency order and meetings never depend on cuts.
3. **`Tool` is a part kind** (Task 1), so a tool is modelled with the same features, placements and cache as any part.
4. **Kit refusals are pure rules on the evaluated meeting** (Task 2), so kits stay pure and transparent, and a refusal can read real geometry.
5. **Kit nodes are named `<call>_<role>`** (Task 2), so they are ordinary attributes; the call is recorded once in `"kit_calls"`.
6. **The measured forms of the lints** (Task 3): the thresholds in Global Constraints.
7. **Skill matching metadata lives in `aicad.toml`**, not in `SKILL.md`'s front matter (Task 4), so `SKILL.md` stays plain Agent Skills and needs no YAML parser.
8. **The plugin is the repo root with `"skills": "./src/aicad/skills/"`** (Task 4), so the skill files exist once.
9. **Guides are deprecated, not views** (Task 4): frozen and served unchanged until M3, because the M2c guide tests and add-on hooks keep working and the frozen texts never point anywhere new; the `guides:` line gives way to the skills block.
10. **Worked examples avoid the loop's objects** (Task 5), so a pass cannot come from copying.
11. **Every loop round re-runs all ten attempts** (Task 6), so a revision cannot pass by regressing another part.

## Decisions for the user (defaults chosen so work can proceed)

1. **Criterion 2 on seed 1.** `shelf_bracket-1` declares no port, so `port-obstructed` cannot fire on it. **Default:** criterion 2 is measured on f6ab7e0 and seed 2, and seed 1 is recorded as not applicable; the `designing-an-object` `loads` item and `mounting-and-bracing` are what catch a bracket with no loaded port.
2. **Criterion 2 on the first-attempt enclosure.** That model has no connector, so no tool knows where the plug goes. **Default:** the fixture is the f6ab7e0 file plus a marked annotation: the board declares its USB-C socket at the opening (a port with `USB_C`) and the assembly places a `Plug` on it. Nothing else changes.
3. **`load-on-brace`'s measured form.** The spec's wording ("the force path goes into a brace instead of the main member") has no direct measure. **Default:** it fires when the load pulls the mating part off its face (the bracket upside down, brace above the shelf) or when the face is sloped 10 to 80deg to the load (the shelf on a diagonal).
4. **How the kit's depth defaults apply.** Booleans cannot add material, so a rebate's or dado's depth is how far the boards overlap. **Default:** the author sizes the boards with `wood.rebate_depth(t)` (t/2), `dado_depth(t)` (t/3) and `groove_depth(t)` (t/3), any other number overrides, and the kit refuses an overlap outside the kind's range. The finger count is a true default (`fingers=` overrides).
5. **The loop's cost.** Three rounds of ten fresh agents plus a scorer each (up to 33 agent runs), at most three at once. **Default:** as planned. The alternative, re-running only the failed attempts after round 1, is cheaper but can hide a regression.

## Self-review

| Requirement (M2d spec) | Task |
|---|---|
| §1 `Cut(target, by=tool)`, keep tools | 1 |
| §1 `meeting(a, b)` as a reference, no geometry change | 2 |
| §1 tool bodies: cut, then gone, no material or mass | 1 (`Tool`), 3 (`Plug`) |
| §1 rule 1: dependencies and cycle refusal naming the cycle | 1 |
| §1 rule 2: tags survive, `side.cut_by[front]` | 1 |
| §1 `aicad.kits.wood`: finger_joint, rebate, dado, groove, mitre, butt; defaults from research; refusals with reasons; `reason=`; tree and inspect show the features made; `joint()` keeps its meaning | 2 |
| §2 `load=` on ports, optional | 3 |
| §2 lints with reason and fix; kits and skills may contribute | 3 (registry, `origin`), 4 (skills match lints) |
| §2 `port-obstructed`, `load-on-brace`, `opening-too-small`, `load-across-layers` | 3 |
| §2 lints warn; `allow()` narrowed to a feature or port (friction 28) | 3 |
| §3 skills as folders with `SKILL.md` and resources (decision tables, numbers with sources, sounds-like, a worked example CI builds) | 4 (format), 5 (content) |
| §3 delivery: an installable plugin; MCP serves the same files; build output carries Check items | 4 |
| §3 the guides decomposed into skills and resources | 5 (and 9 for the rest) |
| §3 the five first skills | 5 |
| §3 later skills grown by the loop | 6 (revisions), 9 |
| §4 `aicad compare` | 7 |
| §5 every friction item 22 to 43 fixed or deferred with a reason | 8 |
| §6 the loop: write, practise twice each plus two new parts, score strictly, revise, repeat; then the remaining skills | 6, 9 |
| §6 criteria 1 to 5 | see "Success criteria" |
| Main spec §3.1 changed by cross-part `Cut` | 1 (and 2 for meetings) |
| Roadmap M4b's "no cross-part feature" note reconciled | 2 (rewrite), 10 (add-on contract item 4) |
| OCCT catalog for new boolean behaviour | 1 (Global Constraints rule) |
