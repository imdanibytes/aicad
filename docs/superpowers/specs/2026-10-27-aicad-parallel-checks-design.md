# Parallel checks (perf track C): design

Status: in progress (2026-10-27). Thread "Restart aicad perf work from master". Builds on the check registry and run
context (`2026-10-27-aicad-check-registry-design.md`, master 1c1d3e4f). OCCT IDs 170-179.

## 1. Why

A build is one process, and checks are most of it. Router cold build in the cloud box (4 cores, master 1c1d3e4f,
in-process timing of every `_run_declared`): 995 checks measured, 250s of checks in a 287s build. By type: `turns`
(Swept) 90s, `tip_ok` 85s, `reach` 35s, cable rules 28s, the rest under 12s. The two longest single checks are
`turns(x.plate, y.plate, x.z.plate)` 90s and `tip_ok wood` 75s. Pose builds re-measure nearly every check
(track D: 613 of 641), so they gain alike. Checks are independent of each other: `Declaration.depends_on` names
declarations a check reads (their fields), never their results, and the shared state is memos (`CheckRun`) a
check fills for itself when it finds them empty.

## 2. What

`run_checks` measures the checks the check cache does not replay across processes: this one and up to
`workers - 1` spawned check workers, each of which rebuilds the same tree from the build cache and measures the
checks it is given. Results are byte-for-byte those of a serial run (§6).

### 2.1 Workers are spawned, not forked

The CLI forks only before the kernel loads (`supervise.fork_hazard`): OCCT's native state does not survive a fork on
macOS. So a worker is a fresh `python -m aicad.kernel.check_pool`, given the build's recipe on stdin: the target, root,
overrides, the profile (pickled), the cache directory, the deferred flag, `--only`/`--skip`, and the line that made
the root part (its `_call_source`, which the check cache keys), and its tasks. It builds the target
through `project.build_file` (no lints: `check_pool.WORK` set), which hits the build cache the parent just filled (every body was
written to disk by `BuildCache.put`), declares every node's checks as `run_checks` does, and measures its tasks.
A warm rebuild of the router costs a few seconds, paid on another core while the parent measures its own share.

### 2.2 When

Parallel only when all hold, else serial as today:
- the build was given a recipe: `build_file(spread=True)`, which only the CLI passes, and no check run is current
  (a build inside another build's checks stays serial); `aicad.build(part)` called directly has none;
- the build cache has a directory and every part hit or was stored (`_uncacheable` empty), so a worker's rebuild is
  warm;
- `workers > 1`: `$AICAD_CHECK_WORKERS` (an integer; `1` turns it off), else `auto` = min(4, the cores this
  process may run on, `frame._cores`);
- the checks to measure are worth it: their estimated seconds (§3) over `MIN_PARALLEL` (20s).

The suite sets `AICAD_CHECK_WORKERS=1` (`tests/conftest.py`), so its builds stay serial and xdist workers never fan
out again; the parallel path has its own tests (`tests/test_check_pool.py`).

### 2.3 What a task is

A task is one declaration to measure: `(node path, index in that node's declared list, label)`. The worker's own
declaration must give the same label at that index; a mismatch (a build that declares differently in another
process: user code reading time or randomness) fails the worker's whole share, which the parent then measures
itself (§5). A keyed task carries its key, and the worker's own key must match it (a source saved between the
parent's load and the worker's: another tree). Keys, replays, `skipped`, `pairs` and the deferred filter stay in the parent: only the misses and the
unkeyed checks are sent.

### 2.4 Results back

Each result comes back as the check cache's own entry (`verdicts.dump_check`: the result and the project files it
read) with `clean` (no user code ran inside, `_Watch`) and its `seconds`; a result with no exact JSON form comes back
pickled. The parent stores keyed clean results (`CheckStore` bookkeeping: hits, misses, uncached, as today), adds
the reads to the build's, and assembles the results in declaration order.

## 3. Scheduling

Longest first onto the least loaded process (LPT). A check's estimate is its last measured seconds by label, kept per
project in `.aicad/check-times.json` (written after each run, measured checks only); else a per-type default
(`turns`/Swept 30s, `tip_ok` 20s, `reach` 3s, any other 0.2s). The parent takes the single heaviest task first (it
needs no rebuild), and its share is planned net of nothing; each worker's share is planned net of its startup
(`STARTUP`, 5s).

## 4. Resources

- BLAS: every process runs BLAS as a serial build would (the parent's environment, `frame._bounded_blas` within).
  Dividing the threads among the processes was tried first: the plotter axis's frame readings then differed from a
  serial build's in the 11th digit (the contact solves round by thread count, track A), and the timing was the same.
- Lifetime: a worker reads its stdin to EOF on a daemon thread and exits when it closes, so a parent killed by a
  timeout or a crash takes its workers with it. Workers are in the parent's process group.
- Memory: each worker holds its own tree; `auto` caps at 4.

## 5. Failure

A worker that dies, times out with the build, or answers with a mismatch or an error of its own: its unfinished
tasks are measured by the parent, serially, after its own share. A check that fails inside a worker is a result
like any other (`_handled`, `on_error`); only a `on_error` that re-raises is a worker error (re-measured in the
parent, which raises as today).

## 6. Invariants (fuzz and examples)

- The results of a parallel run equal a serial run's, field for field, in order, on the router, plotter, vise, tire
  and mouse examples (`--json` output less timings), and on random partitions of a small project's checks.
- The check cache after a parallel run holds what a serial run stores (the same keys and entries).
- Any partition and any worker failure leave the results unchanged.

## 7. Splitting a check (C2)

A `Swept` of two or more sweeps estimated at `SPLIT_MIN` (10s) or more is one task per sweep (`Task.part`): each
piece measures its sweep alone (`check_pool.SPLIT`, `Piece`), and the parent joins them in sweep order through
`_swept` itself, so the result and its first failure are a serial run's. The router's root `turns` splits in three;
the results are identical, with no gain yet (147.7s against 142s): `tip_ok` of the wood is now the critical path.

## 8. Later

- `tip_ok`'s poses, one task each.
- Pose builds: track D's pose-invariant reuse.

## Outcome

Merged to master 2026-10-27. Router cold build in the cloud box (4 cores, master 2b0f6669 merged): serial 259s,
spread (`auto`, 4 processes) 138s; all 1001 check results identical to the serial run's (`--json`, less timings).
Full suite green (`-n 3`, 15,591 tests), bar one test that fails on master too when run as root
(`test_export_to_an_unwritable_out_dir_is_an_export_failed_action_error`). OCCT IDs 170-179 unused.

Carry-overs: split `tip_ok` by pose (the wood's, about 75s cold, is now the critical path); pose builds
(track D's pose-invariant reuse); the suite runs checks serially (`AICAD_CHECK_WORKERS=1`), so only
`tests/test_check_pool.py` exercises the spread path.
