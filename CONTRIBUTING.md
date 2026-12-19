# Contributing to aicad

Thank you for helping. aicad is an AI-native parametric CAD library in Python on build123d and OpenCascade: parts that know how they are made, checked and fabricated. This file covers how to set up, test and send a change. AI agents working on the repository follow the same rules, in [CLAUDE.md](CLAUDE.md).

By taking part you agree to the [Code of Conduct](CODE_OF_CONDUCT.md). Report security problems privately, as [SECURITY.md](SECURITY.md) explains, not in a public issue. Every other issue, a bug, a gap, a slow path or a flaky test, follows [ISSUES.md](ISSUES.md).

## Setting up

You need Python 3.13 or 3.14 and [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/imdanibytes/aicad
cd aicad
uv sync                     # the locked dependencies, the dev group included (pytest, xdist, Hypothesis, mcp)
uv run aicad --help
```

Run everything through `uv run`, so it uses the project's environment.

## Where things are

[docs/guide/repository.md](docs/guide/repository.md) describes the source tree. In brief:

- `src/aicad/`: the library. `core/` is the model in pure Python. `kernel/` holds the code that imports OpenCascade (packages and kits keep theirs in a `kernel/` folder of their own). `kits/` holds the domain kits (mech, wood, sheet, fluid, ...), each registered through the one `Kit` contract, so the core imports none of them.
- `examples/`: example projects, from a wall bracket to the router, the engine and the bridge. Many tests build them.
- `tests/`: one folder per area, plus `tests/occt/` for the OpenCascade repro tests.
- `tools/`: the developer tools named below.
- `docs/guide/`: the user guides. `docs/superpowers/`: the design spec, the roadmap, the milestone specs and plans, probes, research and the OpenCascade issue catalog.

## Running the tests

The suite is large and many tests build real geometry, so a full run takes a long time. While you work, run only what your change can reach.

**Affected tests.** `tools/affected_tests.py` compares your branch with `master` and picks the test files your change can affect. Then it runs them in parallel with pytest-xdist:

```sh
uv run python tools/affected_tests.py --run                 # pick and run
uv run python tools/affected_tests.py --run -- -m "not slow"  # a quicker loop; args after -- go to pytest
uv run python tools/affected_tests.py --why                 # list the picks and why each was picked
uv run python tools/affected_tests.py --files src/aicad/kernel/evaluate.py
```

The picks come from the **test map**, `tests/deps.jsonl`. For each test file it records the repository files the tests ran, read and listed, including those run in subprocesses. The map is not committed. It is shared on the `test-map` branch: `uv run python tools/test_map.py fetch` downloads it, and `affected_tests.py` fetches it by itself when you have none. With no map at all it picks every test file. New or changed test files always run, and a change to `pyproject.toml` or `uv.lock` selects everything. The map records what ran, not a proof of what can run, so the full suite still runs before a merge.

**Markers.** Every area is a marker named after its folder (`-m kernel`, `occt`, `mech`, `structure`, `parts`, ...). `toplevel` marks the files directly in `tests/`, and `evals` marks `evals/tests/`. There are also these:

- `slow`: a test that took 10s or more when the map was last recorded, or any test in a file that took 60s or more. The marker comes from the map, so fetch the map before using `-m "not slow"` in a fresh checkout.
- `fuzz`: the Hypothesis fuzz tests (`test_fuzz_*` files).
- `crash`: tests that deliberately crash OpenCascade in a subprocess, to show a known crash still happens.
- `budget`: the timing and size budgets in `tests/budgets/`.

Markers combine: `uv run pytest -n auto -m "mech and not slow"`.

**The full suite** runs before every merge, on a machine with many cores:

```sh
uv run pytest -n auto --dist loadfile --record-deps
```

`--dist loadfile` keeps each test file on one worker. `--record-deps` refreshes your local map. Under `-n` the test plugin sets `OMP_NUM_THREADS=1` and the other BLAS thread limits, so workers don't oversubscribe the machine. Run one full suite at a time. After a green full suite, a maintainer publishes the map with `uv run python tools/test_map.py publish`. Never commit `tests/deps.jsonl`.

**Budgets.** After the full suite, run the scale budgets on their own:

```sh
AICAD_BUDGETS=fixture,router uv run pytest tests/budgets -m budget
```

Each measurement fails at more than 2x this host's baseline in `tests/budgets/baselines.json`. A host without a baseline skips that comparison and prints its numbers. `uv run python tools/budgets.py` prints the numbers. Re-record (`--record --router`) only for a new host or a deliberate change in cost, and commit the file.

**Hypothesis profiles.** `ci` is the default: small and derandomized, so the suite stays fast and repeatable. `fuzz` is a long random hunt:

```sh
uv run pytest tests/kernel/test_fuzz_ops.py -k random --hypothesis-profile=fuzz
```

## Rules for tests

- **Tests are isolated and don't depend on load.** A test module must leave the process as it found it. That means no module imported from a project or a test file outside aicad's loader, and no change to `sys.path`, the working directory or the environment. `tests/isolation.py` fails the module that leaks. Import an example's modules with `tests.helpers.example_lib(root)`, and use `monkeypatch` for paths and the environment.
- **No wall-clock asserts** outside a real timeout test (`tests/architecture/test_test_clocks.py` enforces this). To time work, use `time.process_time()`, with `threadpool_limits(1)` around numpy work, or count steps.
- A test that passes alone and fails in the full run is a bug to find. Don't blame load.
- **Never loosen a test to make it pass.** Fix the regression your change caused. Never leave code failing.
- **Fuzz the invariants.** New invariants get Hypothesis fuzz tests that run under both the `ci` and `fuzz` profiles.

## Rules for code

- **Pattern instances share shapes** within a build. Never run a destructive boolean on a part's body. Use `kernel/nondestructive.py` (`nd_cut`, `nd_common`, `nd_fuse`), or copy first (OCCT-082).
- **A build never raises for a modelling mistake.** A failed op, a bad reference or a broken rule comes back as a diagnostic with its code, its source line and, where one is known, a plain-language cause. Code that finds such a mistake raises aicad's coded errors (`ModelError`, `KernelOpError`), and the build turns them into diagnostics. Only a bug, in aicad or in the user's own Python, surfaces as an exception.
- **No deprecation shims or aliases when code moves.** aicad is pre-1.0. Move the code, update every caller in the same change (`src/`, `tests/`, `examples/`, `docs/`, help pages and skills), and delete the old name.
- **Only kernel code imports OpenCascade:** `src/aicad/kernel/` and the `kernel/` folders of a package or kit (`hole/kernel/`, `kits/mech/kernel/`). The core stays free of any domain: a new process, material, trait or relation kind comes from a kit, through the `Kit` contract, with no edit to the core.
- **Build time is budgeted.** The router's cold build is the yardstick (`tests/budgets/baselines.json`). A milestone may add at most what its plan budgets.
- **No physics simulation or MuJoCo export.** These are out of scope unless the roadmap takes them up.

## OpenCascade bugs

OpenCascade (OCCT) crashes, misleads or builds wrong geometry in known ways. [docs/superpowers/occt-issues.md](docs/superpowers/occt-issues.md) catalogs each one. Every misbehaviour you find gets the following, in the same change as the guard or workaround that handles it:

1. **An entry** in the catalog's section for its operation, with every field filled in (write "not recorded" rather than guess). Use the next free ID: one more than the highest `OCCT-NNN` in the Index at the end of the file. IDs are never reused or renumbered. If two open pull requests take the same number, the later one renumbers.
2. **A row in the Index.**
3. **A repro test**, `tests/occt/test_occt_NNN.py`. It is pure OCP with no aicad import, uses the smallest input that shows the bug, and asserts today's wrong behaviour, so it fails when OCCT fixes it. Its failure message names the entry and the guard to re-check.
4. **For a crash or a hang**, the repro runs in a subprocess and carries the `crash` marker (see `tests/occt/test_occt_001.py`). Run native-crash probes with `uv run python tools/quiet.py script.py`.

The catalog's own "How to add an entry" section has the details.

## How larger work runs

A small fix needs only a pull request. A new capability (a feature family, a kit, a change to the model) runs as a milestone:

1. **A spec** in `docs/superpowers/specs/YYYY-MM-DD-aicad-<topic>-design.md`. It says what the work adds, the decisions taken and why, and what it leaves out. When the work closes, the spec ends with an `## Outcome`: what landed, the numbers, and the carry-overs.
2. **A plan** in `docs/superpowers/plans/`, broken into tasks with a budget for any build time the work adds.
3. **Tasks**, each reviewed before the next. Then batches of fixes from the reviews, each reviewed again, and a final review. Stop polishing when the reviews turn up only edge cases.
4. **Hypothesis fuzz tests** for the work's invariants.
5. **The close-out:** the spec's Outcome, the milestone record in §10 of the main spec (`docs/superpowers/specs/2026-09-26-aicad-design.md`), `docs/superpowers/roadmap.md`, the guides and `CHANGELOG.md`.

The roadmap (`docs/superpowers/roadmap.md`) lists the next milestones in order. Open an issue to talk about a direction before you write a spec for it.

## Docs

User-facing docs live in `docs/guide/`, and each kit's help ships beside its code in `help.toml`. [docs/guide/writing-docs.md](docs/guide/writing-docs.md) sets the standards for writing them. Update the docs in the same pull request as the change they describe.

## Branches and pull requests

- Fork the repository and work on a branch named for the change. Don't work on `master`.
- Keep a pull request to one change. Run the affected tests (`uv run python tools/affected_tests.py --run`) and say in the description what you ran.
- Fill in the pull request template: what changed, the tests you ran, the docs you updated, and any OCCT entries you added.
- A maintainer runs the full suite and the budgets before merging. Branches merge to `master` with `--no-ff`, so each change stays one visible merge.

## Commit messages

Look at `git log --oneline` to see the style. A subject line:

- says in plain words what the change does or adds, usually as a phrase rather than an imperative: `A compression spring member drawn as the tube its coils fill (#90)`, `mech.tie: one motion state's ties; Mech over them (W2 T1)`;
- may start with the area or file it touches, followed by a colon: `engine: ...`, `golden: ...`, `spec, plan: ...`, `test_drill: ...`;
- ends with the issue numbers it closes in parentheses, `(#90)`, and in milestone work with the milestone and task, `(W2 T5)`;
- uses no conventional-commit prefixes (`feat:`, `fix:`). A review's fixes are `<milestone> fix batch N: the review of T1-T3`. A merge is `Merge <branch or milestone>: <what it adds>`.

Add a body when the reason for the change isn't obvious from the diff.

## Versioning and releases

aicad follows [semantic versioning](https://semver.org) at 0.x: until 1.0, a minor release may break the API, and every break is listed in [CHANGELOG.md](CHANGELOG.md). Each pull request that changes behaviour adds a line under the changelog's unreleased section. A release is a `vX.Y.Z` tag on `master`. The release workflow builds it and publishes it to PyPI by trusted publishing, so no token is stored anywhere.

## License

aicad is licensed under [Apache-2.0](LICENSE). By contributing you agree that your contribution is licensed under the same terms.
