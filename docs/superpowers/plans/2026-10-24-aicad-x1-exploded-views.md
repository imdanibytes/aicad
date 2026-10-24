# X1: Exploded views — implementation plan

**Spec:** `docs/superpowers/specs/2026-10-24-aicad-x1-exploded-views-design.md`. Branch `claude/project-thread-8jxec4`. OCCT IDs 090–099 (any OpenCascade misbehaviour found gets an entry and a `tests/occt/test_occt_09N.py` repro).

**Goal:** `aicad render TARGET --explode [FACTOR] --steps` draws each part moved out along its verified build-order way off, nested, numbered by step; and the CNC lints replay from the cache.

**Architecture:**
- `kernel/build_order.py`: `Step` gains `direction` and `travel`, written by `_plain_plan` and read by `orders_of` (old records default).
- `src/aicad/explode.py` (pure, no OCP): `offsets(plans, tree, factor, depth) -> (dict[path, vec], list[not_exploded])`. `tree` is a small plain description of each assembly node: its path, its world rotation (3x3) and its children's paths, so it stays pure and fuzzable.
- `kernel/render.py`: `render(..., explode=, explode_depth=, steps=, show_flexible=)` moves `_bodies()` by the offsets (`kernel.ops.moved`) before `_scene`; `steps` reuses the marker and legend machinery.
- Where plans come from: `orders_of(result)`; when the build didn't run `build_order`, the render action runs the deferred build orders through the check cache (the `--only build_order` path in `aicad.actions`/`_build`).
- `aicad.actions`, `cli.py`, `mcp_server.py`: the new arguments; `kernel/fab_export.py` writes `explode-iso.png`.
- CNC lint cache: findings stored with the part's cache entry (`aicad.cache.BuildCache`), keyed on the part key plus the profile fields the CNC lints read; diagnostics serialised as plain data with their sources.

**Tests:** `uv run pytest tests/<file> -q` for each task's own tests; never the full suite inside a task (it takes over an hour; the controller runs it once at the end). Each task commits on the branch.

## Task 1: Step direction and travel

- `Step.direction: tuple | None = None`, `Step.travel: float = 0.0`; filled in `_plan`/wherever steps are built from `_Off` (direction converted from world to the checking assembly's axes; `None` for no body or "already off").
- `_plain_plan` appends them; `orders_of` reads `s[10]`, `s[11]` when present.
- Tests (`tests/kernel/test_x1_step_record.py`): a small two- or three-part assembly (reuse a fixture from the F1 build-order tests) whose plan's steps carry the expected unit directions and travels; an old 10-field record still reads back.

## Task 2: The pure offsets

- `src/aicad/explode.py` per spec §2: one level, riding on same-direction parts removed later, the factor, companions, nesting through world rotations, `depth`, and the not-exploded list (no plan, `None` direction, cables and belts by kind passed in).
- Tests: `tests/test_x1_explode.py` worked examples (a stack of three along +z; two directions; nested sub-assembly rotated 90°), and `tests/test_x1_explode_fuzz.py` Hypothesis with the `ci`/`fuzz` profiles for spec §7's first five invariants.

## Task 3: Render moved bodies

- `render(explode=None, explode_depth=None, show_flexible=False)`; build `tree` from the `Built` tree; move bodies; hide cables/belts unless `show_flexible`; `section`/`print_pose` with explode is `bad-render-args`; `explode < 0` is `bad-render-args`. Return the not-exploded list on the `RenderedView`s (or alongside) so the action can print it.
- Tests (`tests/kernel/test_x1_render_explode.py`): `explode=0` bytes equal a plain render; a small assembly's exploded render differs and its moved body's bounding box shifted by the expected vector; bad combinations refused.

## Task 4: Step markers and legend

- `steps=True`: a numbered marker per moved part (`k` at the top level, `k.j` nested), placed at the part's visible pixel deepest inside its outline (as `labels` places face markers), and a legend `N  <part>  <way off>`.
- Tests: the legend's lines for a small assembly; byte-determinism of two renders.

## Task 5: The command, the MCP tool, the pack, help

- `aicad render --explode [FACTOR] (default 1.0 when given bare) --explode-depth N --steps --show-flexible`; file names `<part>-explode-<view>.png`; the not-exploded lines printed after the paths; JSON carries them.
- The render action runs deferred build orders when exploding and the result has none.
- MCP `render` gains the same fields.
- `export --format fab` writes `explode-iso.png` with steps; the pack's README/index (if it lists files) lists it.
- Help: `aicad help render` text and the render reference.
- Tests: CLI on a small example (`examples/slide` or a test fixture), the MCP tool's schema and a call, the pack's file present.

## Task 6: The CNC lint cache

- Store `cnc_lints.findings` per part in the build cache entry (or a sibling store keyed the same), keyed on the part key plus a canonical dump of the profile fields the CNC lints read (`min_wall`-style lint-only fields are not in the part key: find which the CNC lints read and key them). Replay into `node.__dict__["_cnc_findings"]` on a hit.
- Tests (`tests/test_x1_lint_cache.py`): cold vs warm findings identical (codes, messages, sources, flags); a profile change to a field the CNC lints read misses; a Hypothesis fuzz over hole layouts on a machined plate (`ci`/`fuzz`).
- Measure: warm router render at a new pose with `AICAD_TIMING`, before/after, in the commit message.

## After the tasks

Fix batches from the reviews, a final review, the full suite once, an after-probe (spec §10) against `ea04983`, the close-out (`## Outcome`, §10 of the main spec, the roadmap, CLAUDE.md's Done list), the router renders in `/mnt/project-files/renders/x1/`, then the merge.
