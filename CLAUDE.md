# aicad: notes for AI agents

aicad is engineering as code: an AI-native Python DSL on build123d/OpenCascade, extended by kits. Run everything with `uv run` (`uv sync` first on a fresh machine). [CONTRIBUTING.md](CONTRIBUTING.md) has the full detail; these are the points an agent most needs. Keep [AGENTS.md](AGENTS.md) in sync with this file (Antigravity and other `AGENTS.md`-compatible agents auto-load `AGENTS.md`).

## Where things are
- **The source tree's layout:** `docs/guide/repository.md`. **User guides:** `docs/guide/`. **How to write docs:** `docs/guide/writing-docs.md`.
- **What changed in each release:** `CHANGELOG.md`; a change writes its lines in a file of its own, `changes/<what-it-is>.md`. **Issues:** `ISSUES.md` gives the format.
- **OpenCascade issues:** `docs/occt-issues.md`. **Sources the code cites:** `docs/sources/`.

## Tests
- **Run only what the change affects.** `uv run python tools/affected_tests.py --run` picks the test files your diff against `master` can reach (down to the functions it changed), from the test map `tests/deps.jsonl` (fetched from the `test-map` branch; never committed), and runs them in parallel. `--why` says why each was picked. `--tier quick` (files under 10s) is for after an edit, `--tier merge` (under 60s) for before a push.
- **Examples are end-to-end, not unit tests.** `tests/examples/` holds each example's test, built whole with its golden, and the oracles that read a whole example (the router's tip, poses, statics, heat goldens); a change to `src/` doesn't pick them (the nightly full tier does). Test a behaviour in its area on the smallest model that shows it, never by building an example.
- **Markers:** one per area folder (`-m kernel`, `occt`, `mech`, ...), `toplevel` for files directly in `tests/`, plus `fuzz`, `slow`, `crash` and `budget`, and `golden` (the examples' recorded goldens: CI runs them only in the full tier). They compose: `uv run pytest -n auto -m "mech and not slow"`.
- **The full suite runs on GitHub CI**, across 20 runners: a pull request runs the tests its change can affect, slow ones included (the examples' only where it touches them); a push to master runs the merge tier; the nightly run runs the full tier (everything affected since the last full pass, the examples and goldens too), Sunday's every test, and both publish the map when they pass. A failed night is fixed first. To get a change tested beyond the affected run, open a pull request. Locally it is `uv run pytest -n auto --dist loadfile --record-deps`, which takes hours on a small machine.
- **Tests are isolated and load-independent.** A test module leaves the process as it found it (no project or test-file module imported outside aicad's loader, no `sys.path`, cwd or env change): `tests/isolation.py` fails the module that does. Import an example's modules with `tests.helpers.example_lib(root)`. Never assert on wall-clock time outside a real timeout test. To hold a speed claim, count the steps the work takes (`tests/helpers.py`'s `counted`): the same work takes over twice the CPU seconds on one CI machine as on another. A test that passes alone and fails in the full run is a bug to find, not load.
- **Never loosen a test to pass it.** Fix the regression instead.

## Code
- **Pattern instances share shapes** within a build, and a boolean that fails must never read as an empty result: every boolean is made by `kernel/nondestructive.py` (`nd_cut`, `nd_common`, `nd_fuse`), never by calling OpenCascade's (OCCT-082).
- **A build never raises for a modelling mistake.** A failed op, a bad reference or a broken rule comes back as a diagnostic with its code, the source line and, where one is known, a plain-language cause; code that finds such a mistake raises aicad's coded errors (`ModelError`, `KernelOpError`), which the build turns into diagnostics. Only a bug, in aicad or in the user's own Python, surfaces as an exception.
- **Only kernel code imports OpenCascade:** `src/aicad/kernel/` and the `kernel/` folders of a package or kit. A new process, material, trait or relation kind comes from a kit, through the `Kit` contract.
- **No deprecation shims or aliases when code moves.** Move it, update every caller (`src/`, `tests/`, `examples/`, `docs/`, help pages, skills) in the same change and delete the old name.
- **OpenCascade bugs:** every misbehaviour gets an entry in `docs/occt-issues.md` with an Index row, plus a pure-OCP repro test, `tests/occt/test_occt_NNN.py`, asserting the current bug. Crash repros run in a subprocess with the `crash` marker. Take the next free number after the highest in the Index; numbers are never reused.
- **Never type anyone's credentials.**

## Issue triage & fix protocol

Never fix issues one-by-one with localised patches. The maintainer does not review code line-by-line, so architectural cleanliness is your primary responsibility.

1. **Cluster before coding**
   - Before writing any code, group open issues by underlying subsystem and root cause (not surface symptoms).
   - Tackle an entire cluster together with one unified design fix rather than separate per-issue workarounds.
2. **Zero special-case patches**
   - Forbidden: branching on specific shapes, magic tolerances, example names, or issue-specific edge cases (such as `if isinstance(...) and radius == ...`).
   - Generalise every fix into the owning core abstraction (geometry kernel helper, placement solver, constraint engine, or diagnostic emitter). Documented OpenCascade workarounds (`OCCT-NNN` in `docs/occt-issues.md`) live strictly in shared kernel primitives, never scattered at call sites.
   - If a fix requires adding a new special case, stop and redesign the underlying helper instead.
3. **Net-simplicity budget**
   - Track net lines of code (`git diff --stat src/aicad`) for every PR or commit batch.
   - Aim for negative or near-zero net LOC when resolving bug clusters. If fixing a cluster adds significant code, justify why a general abstraction required it and look for dead workarounds to delete.
   - Stay within `tests/architecture/ceilings.json` and the 1,500-line module ceiling (`uv run pytest tests/architecture/test_audit.py`).
4. **Mandatory refactor pass**
   - After closing every ~15 issues (measured from the last `refactor: cleanup pass` commit in `git log`), run a dedicated cleanup pass with no new features:
     - Consolidate duplicate OpenCascade error-handling and boolean/fillet workarounds into shared primitives.
     - Delete obsolete fallback paths made redundant by newer fixes.
     - Verify `uvx ruff check src tools tests`, `uv run pytest tests/architecture/test_audit.py`, and `uv run python tools/affected_tests.py --run` locally, and open a PR so CI verifies the full suite and all examples.
