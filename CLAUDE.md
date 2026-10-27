# aicad: working rules for Claude

aicad is an AI-native CAD Python DSL on build123d/OpenCascade. Run everything with `uv run` (`uv sync` first on a fresh machine).

## Where things are
- **Main spec:** `docs/superpowers/specs/2026-09-26-aicad-design.md`. §10 is the milestone record.
- **Roadmap:** `docs/superpowers/roadmap-backcast-cnc-router.md`. The north star is a desktop CNC router.
  - Done: R1, W1, W2, R2, F1 (the fab pack: `aicad export --format fab`), R3 (the second stiffness pass: plate superelements, solved sections, the first mode, `measured=`, `examples/htmcnc`), W3 (electrics: power ports and circuits, current at every link, `electrics_ok`, `mech.trips` and slotted holes, the router switched on), X1 (exploded views: `aicad render --explode --steps`, the fab pack's `explode-iso.png`), M6c (scale: paged replies, build and render instancing, a structured plain STEP, narrower check keys, `aicad cache`, budgets, `examples/machine_scale`), controller settings (`controller_ok`, the fab pack's `controller/`: grbl `$` settings and FluidNC axes from the model), M9a–M9c (shop drawings: `aicad drawing`, HLR views and sections, dimensions and hole callouts from `measure`, ISO 2768/286 limits, the assembly's BOM table and balloons, DXF, the fab pack's `drawings/`), W4 (the mains side: AC circuits, `earthed`, `estop_ok`, the router's mains box and cords).
  - Next, per the roadmap's 2026-10-23 and 2026-10-25 addenda: pose animation (X1's carry-over), and M9's carry-over of automatic step and wall dimensions. Two-motor gantry axes are deferred: the router has a fixed gantry.
- **Milestone specs and plans:** `docs/superpowers/specs/`, `docs/superpowers/plans/`. Each closed spec ends with an `## Outcome` that lists its carry-overs.
- **Probes and after-probes:** `docs/superpowers/practice/`. **Research:** `docs/superpowers/research/`.
- **OpenCascade issues:** `docs/superpowers/occt-issues.md`.

## How work runs
- Drive milestones end to end: spec, plan, then subagent-driven tasks with a review per task. Then fix batches, each re-reviewed; a final review; an after-probe against a fresh baseline; then the close-out docs and the merge.
- After each milestone, share renders of `examples/router` (iso, front, top, from-x-y+z at 1600x1200, the probe pose `-o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm`) in `/mnt/project-files/renders/<milestone>/`, with what the milestone added and what is still missing against the roadmap's end state.
- Ask the user only on direction forks, outward or destructive actions, or big spends. Technical decisions are delegated.
- Favour CAD capability over eval or process work. Cap polish loops: stop re-reviewing when the reviews turn up only edge cases.

## Rules
- **Branches:** work on a milestone branch. Merge to `master` with `--no-ff` only after a green full suite, then push `master` to `origin` (GitHub, private).
  - On the user's Mac, also push to `gitea` (a Tailscale-only NAS backup). A cloud session can't reach gitea.
- **Tests while working: run only what the change affects.** `uv run python tools/affected_tests.py --run` picks the test files your diff against `master` can reach and runs them in parallel (pytest-xdist). Add `--why` to see why each file was picked, `-- -m "not slow"` for a quicker loop, `--files <path>...` to ask about specific paths. It reads `tests/deps.jsonl`, a record of which repo files each test file ran, read and listed, the build-worker subprocesses included. The map is not committed: it is local, and shared through the `test-map` branch (`uv run python tools/test_map.py fetch`; `affected_tests.py` fetches it when the checkout has none, and picks every test file when there is none anywhere). The `slow` marker comes from it too, so fetch it before `-m "not slow"` in a fresh checkout. New or changed test files always run; `pyproject.toml` or `uv.lock` changes select everything.
- **Test groups** are markers: one per area (`-m kernel`, `occt`, `mech`, `structure`, `parts`, ... from `tests/<area>/`; `toplevel`, `evals`), plus `fuzz`, `slow` (a test of 10s or more, or any test of a file of 60s or more, when last recorded) and `crash`. They compose: `uv run pytest -n auto -m "mech and not slow"`.
- **Full suite: only before a merge, and on theaiserver** through Remote Control, not the 4-CPU cloud box. Run it as `uv run pytest -n auto --dist loadfile --record-deps`: that also refreshes the local `tests/deps.jsonl` (a partial run updates only the files it ran). When it is green, publish the map with `uv run python tools/test_map.py publish`, which pushes it to the `test-map` branch, laid over what is there (standing permission: that branch exists for this). Never commit the map with code: committed, every two branches that re-recorded it conflicted. Under `-n` the plugin sets `OMP_NUM_THREADS=1` and the other BLAS thread limits (unless set), so workers don't oversubscribe the box. Run one full suite at a time. Kill only processes you started.
- **Budgets: after the full suite, on theaiserver,** run `AICAD_BUDGETS=fixture,router uv run pytest tests/budgets -m budget` on its own (inside `-n` the 2x checks skip). It fails at 2x of `tests/budgets/baselines.json`; re-record with `uv run python tools/budgets.py --record --router` only when the host or a deliberate cost change calls for it, and commit the file.
- **Pattern instances share shapes** within a build: never run a destructive boolean on a part's body; use `kernel/nondestructive.py` (`nd_cut`, `nd_common`, `nd_fuse`) or copy first (OCCT-082).
- **Never leave code failing.** Fix a regression the milestone caused; don't loosen a test to pass it.
- **Fuzz tests:** every milestone commits Hypothesis fuzz tests for its invariants, with `ci` and `fuzz` profiles (`--hypothesis-profile=fuzz` for the long run).
- **OpenCascade bugs:** every misbehaviour gets an entry in `docs/superpowers/occt-issues.md` with an Index row, plus a pure-OCP repro test, `tests/occt/test_occt_0NN.py`, asserting the current bug. Crash repros run in a subprocess with the `crash` marker. F1 used 064–069; M9 used 070 (071–079 unused); M6c used 080–082; since then each thread takes a block of ten (the vise 140–149, the tire 150–159, using 150–151), so ask for the next block.
- **Research and probe agents** use plain HTTP fetches, not browser tools.
- **Probes report cost:** tool calls, stuck points and wall time, plus tokens by kind and an API-equivalent $ figure with the prices stated (`evals/probe_runs.py`).
- **Build time:** the router's cold build is about 117s on theaiserver (about 78s on the Mac before W3), and a milestone may add at most what its plan budgets. Speed work in general is deferred.
- **No physics sim or MuJoCo export** unless the user asks.
- **Never type the user's credentials.**
