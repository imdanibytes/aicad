# Contributing to aicad

Thank you for helping. aicad is engineering as code: an AI-native Python library on build123d and OpenCascade, extended by kits, in which parts know how they are made, checked and fabricated. This file covers how to set up, test and send a change. [CLAUDE.md](CLAUDE.md) sums up the same points for AI agents.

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
- `docs/guide/`: the user guides. `docs/occt-issues.md`: the OpenCascade issue catalog. `docs/sources/`: the research notes and tables the code cites as its sources.

## Running the tests

The suite is large and many tests build real geometry, so a full run takes a long time. While you work, run only what your change can reach.

**Tiers.** Cheap tests run often and expensive ones once per batch of changes. Every tier runs only what the change affects:

| Tier | When | What runs |
| --- | --- | --- |
| `quick` | after an edit | affected test files recorded under 10s each |
| `merge` | before a push; CI on every push to master | affected test files under 60s each |
| `full` | CI every night; before a release, or whenever you want it | everything affected since the last full pass, however slow, with the examples and their goldens |

```sh
uv run python tools/affected_tests.py --tier quick --run
uv run python tools/affected_tests.py --tier merge --run
gh workflow run ci.yml --ref <branch> -f tier=full
```

`--base last-full` counts what changed from the commit that last passed the full tier, which is the one the published test map was recorded at. A night that fails publishes no map, so what it covered is run again the next night: fix a failed night before anything else. A test file you changed, or one with no recorded time yet, runs at every tier, but the examples' goldens only at `full`.

**Affected tests.** `tools/affected_tests.py` compares your branch with `master` and picks the test files your change can affect. Then it runs them in parallel with pytest-xdist:

```sh
uv run python tools/affected_tests.py --run                 # pick and run
uv run python tools/affected_tests.py --run -- -m "not slow"  # a quicker loop; args after -- go to pytest
uv run python tools/affected_tests.py --why                 # list the picks and why each was picked
uv run python tools/affected_tests.py --files src/aicad/kernel/evaluate.py
```

The picks come from the **test map**, `tests/deps.jsonl`. For each test file it records the repository files the tests ran, read and listed, including those run in subprocesses, and which functions of `src/` they ran. A change inside functions picks only the test files that ran one of them: editing one check in `checks.py` picks the tests that ran that check, not every test that imports the module. A changed constant counts as a change to the functions that read it, and to the files that refer to it. Any other change to code that runs at import (a class's own statements, a decorated function added, a constant another reads) picks every test that ran the module. The map is not committed. It is shared on the `test-map` branch: `uv run python tools/test_map.py fetch` downloads it, and `affected_tests.py` fetches it by itself when you have none. With no map at all it picks every test file. New or changed test files always run, and a change to `pyproject.toml` or `uv.lock` selects everything. The map records what ran, not a proof of what can run, so CI runs every test once a week.

**The examples' tests.** `tests/examples/` holds one test file per example (`examples/<name>/`): the example built whole, its golden (`tests/examples/golden.py`: its checks, diagnostics, parts and fab pack against the recorded ones) and its own assertions, reading one build where they can, and the tests that read a whole example to hold an area's numbers on it (`test_router_tip_report.py`, `test_poses_golden.py`, ...). A change to aicad's own code (`src/`) does not pick them: the unit and area tests are what cover the code, each on a small model built in seconds, and the full tier builds the examples the change can reach. A change to an example, to its test file or to another file it reads still picks it, and `--examples` makes `src/` pick them too. So a test of a behaviour belongs in its area, on the smallest model that shows it; an example's test holds what is true of that design. A new example needs its golden: bind `test_unchanged = golden_test("<name>/parts/<file>.py")` in its `tests/examples/test_<name>.py`, record it on purpose with `AICAD_RECORD_GOLDEN=1 uv run pytest tests/examples/test_<name>.py -k test_unchanged`, and `tests/test_example_goldens.py` checks every example has one.

**Markers.** Every area is a marker named after its folder (`-m kernel`, `occt`, `mech`, `structure`, `parts`, ...). `toplevel` marks the files directly in `tests/`. There are also these:

- `slow`: a test that took 10s or more when the map was last recorded, or any test in a file that took 60s or more. The marker comes from the map, so fetch the map before using `-m "not slow"` in a fresh checkout.
- `fuzz`: the Hypothesis fuzz tests (`test_fuzz_*` files).
- `crash`: tests that deliberately crash OpenCascade in a subprocess, to show a known crash still happens.
- `budget`: the timing and size budgets in `tests/budgets/`.

Markers combine: `uv run pytest -n auto -m "mech and not slow"`.

**CI** runs the tests on GitHub across 20 runners, time-balanced from the map (`tools/shard_tests.py`). On a pull request it runs the test files the change can affect, slow ones included, the examples' only where the change touches them. On a push to master it runs the merge tier, every night the full tier, and on Sundays and by hand every test. The nightly and Sunday runs, and one by hand on master, run each file in a process of its own (`tools/record_map.py`) and, when all pass, publish the refreshed map to the `test-map` branch. Open a pull request to get your change tested there.

**The full suite** on your own machine:

```sh
uv run pytest -n auto --dist loadfile --record-deps
```

`--dist loadfile` keeps each test file on one worker. `--record-deps` refreshes your local map, but keeps a test file's functions only where the file had its process to itself: a file that runs after another never re-runs what the earlier one imported or cached. To record the functions too, run each file in its own process with `uv run python tools/record_map.py` (what CI does on master). Under `-n` the test plugin sets `OMP_NUM_THREADS=1` and the other BLAS thread limits, so workers don't oversubscribe the machine. Run one full suite at a time. Never commit `tests/deps.jsonl`.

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
- **No wall-clock asserts** outside a real timeout test (`tests/architecture/test_test_clocks.py` enforces this). To hold a speed claim, count the steps the work takes (booleans, solves, samples: `counted` in `tests/helpers.py`), which no machine changes: CI's machines differ over twofold in CPU seconds for the same work. `time.process_time()` serves only for a bound far from the time it takes, or a ratio of two timings in one test.
- A test that passes alone and fails in the full run is a bug to find. Don't blame load.
- **Never loosen a test to make it pass.** Fix the regression your change caused. Never leave code failing.
- **Fuzz the invariants.** New invariants get Hypothesis fuzz tests that run under both the `ci` and `fuzz` profiles.

## Rules for code

- **Pattern instances share shapes** within a build, and a boolean that fails must never read as an empty result. Make every boolean with `kernel/nondestructive.py` (`nd_cut`, `nd_common`, `nd_fuse`), never by calling OpenCascade's (OCCT-082).
- **A build never raises for a modelling mistake.** A failed op, a bad reference or a broken rule comes back as a diagnostic with its code, its source line and, where one is known, a plain-language cause. Code that finds such a mistake raises aicad's coded errors (`ModelError`, `KernelOpError`), and the build turns them into diagnostics. Only a bug, in aicad or in the user's own Python, surfaces as an exception.
- **No deprecation shims or aliases when code moves.** aicad is pre-1.0. Move the code, update every caller in the same change (`src/`, `tests/`, `examples/`, `docs/`, help pages and skills), and delete the old name.
- **Only kernel code imports OpenCascade:** `src/aicad/kernel/` and the `kernel/` folders of a package or kit (`hole/kernel/`, `kits/mech/kernel/`). The core stays free of any domain: a new process, material, trait or relation kind comes from a kit, through the `Kit` contract, with no edit to the core.
- **Build time is budgeted.** The router's cold build is the yardstick (`tests/budgets/baselines.json`). Say in the pull request if a change adds to it.

## OpenCascade bugs

OpenCascade (OCCT) crashes, misleads or builds wrong geometry in known ways. [docs/occt-issues.md](docs/occt-issues.md) catalogs each one. Every misbehaviour you find gets the following, in the same change as the guard or workaround that handles it:

1. **An entry** in the catalog's section for its operation, with every field filled in (write "not recorded" rather than guess). Use the next free ID: one more than the highest `OCCT-NNN` in the Index at the end of the file. IDs are never reused or renumbered. If two open pull requests take the same number, the later one renumbers.
2. **A row in the Index.**
3. **A repro test**, `tests/occt/test_occt_NNN.py`. It is pure OCP with no aicad import, uses the smallest input that shows the bug, and asserts today's wrong behaviour, so it fails when OCCT fixes it. Its failure message names the entry and the guard to re-check.
4. **For a crash or a hang**, the repro runs in a subprocess and carries the `crash` marker (see `tests/occt/test_occt_001.py`). Run native-crash probes with `uv run python tools/quiet.py script.py`.

The catalog's own "How to add an entry" section has the details.

## Docs

User-facing docs live in `docs/guide/`, and each kit's help ships beside its code in `help.toml`. [docs/guide/writing-docs.md](docs/guide/writing-docs.md) sets the standards for writing them. Update the docs in the same pull request as the change they describe.

## Branches and pull requests

- Fork the repository and work on a branch named for the change. Don't work on `master`.
- Keep a pull request to one change. Run the affected tests (`uv run python tools/affected_tests.py --run`) and say in the description what you ran.
- Fill in the pull request template: what changed, the tests you ran, the docs you updated, and any OCCT entries you added.
- A maintainer runs the full suite and the budgets before merging. Branches merge to `master` with `--no-ff`, so each change stays one visible merge.

## Commit messages

A subject line says in plain words what the change does, may start with the area it touches followed by a colon (`engine: ...`), and ends with the issue numbers it closes in parentheses, `(#90)`. Add a body when the reason for the change isn't obvious from the diff.

## Versioning and releases

aicad follows [semantic versioning](https://semver.org) at 0.x: until 1.0, a minor release may break the API, and every break is listed in [CHANGELOG.md](CHANGELOG.md). Each pull request that changes behaviour adds a file of its own to `changes/` (`changes/<what-it-is>.md`: `### Fixed` over its lines), so two never edit one file; `uv run python tools/changelog.py release X.Y.Z DATE` joins them into the changelog. A release is a `vX.Y.Z` tag on `master`. The release workflow builds it and publishes it to PyPI by trusted publishing, so no token is stored anywhere.

## License

aicad is licensed under [Apache-2.0](LICENSE). By contributing you agree that your contribution is licensed under the same terms.
