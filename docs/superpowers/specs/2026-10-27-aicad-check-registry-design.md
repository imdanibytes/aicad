# Check registry and run context: design

**Date:** 2026-10-27. **From:** the design review of master aec07cf (`/mnt/project-files/review/aicad-design-review.html`,
findings 1 and 5). Daniel chose "both, in that order": this spec, then part roles (a spec of its own).

## Problem

A check declaration (`aicad.checks.Declaration` and its 32 subclasses across `checks.py`, `kits/mech`, `parts`,
`structure` and `fab`) has no interface to its measurement. `kernel.measure._run_one` finds the measurement through a
chain of `isinstance` tests and `type(decl).__name__ == "TipOk"` string tests, and `check_cache._siblings` keeps its
own by-name table of which declarations of the same `checks()` each check reads. A new check edits both; a new
sibling read the table misses keys the check without it, and the cache replays a stale verdict.

Each run's memos (units, views, graphs, plans, facts, circuits, loops, records, mass, the skipped deferred checks and
the checked pairs) are twelve `ContextVar`s in nine modules, each set and reset by hand in `run_checks` or
`_build`. Parallel checks (perf track C) need one object to hand a worker.

## Design

### 1. A declaration names its measurer and its reads

`Declaration` gains, pure (no kernel import: the strings are resolved by the kernel on first use):

- `measured_by: ClassVar[Measured | None]`, where `Measured(measure, names=None, guarded=True)` holds
  `"module:function"` strings. The kernel calls `names(node, decl, call)` first, outside the guard (it refuses a part
  the check names that the checking node cannot reach; its value is `call.named`), then `measure(node, decl, call)`
  inside the guard: an `AicadError` becomes the check's failed result in its own words, any other exception "the
  kernel failed to measure this check". `guarded=False` (a `check()`, whose user code is `on_error`'s to judge; a
  `Refused`) calls `measure` unguarded. No `measured_by` is `unsupported-check`, as before.
- `depends_on(declared) -> list`: the declarations of the same `checks()` the check reads, in declared order; `[]` by
  default. `check_cache` keys a check on exactly these (`_siblings` goes).

`_run_one` becomes: resolve, name, measure. A `Call` (`kernel.measure`) carries what one `checks()` shares: the
profile, `declared`, `narrow` (the narrowed `min_wall`s), `mates` (each `threads_mate` measured once) and `again(d)`,
measuring another declaration of the same call (a `turns` with pressed pairs measures through it).

Each measurer lives beside its measurement: the geometric checks' in `kernel.measure`, `holds`' in
`kernel.structure`, `tip_ok`'s in `kernel.tip`, and so on. Behaviour is unchanged: the same naming before the guard,
the same order of reads, the same messages.

### 2. One run context

`aicad.check_run` (pure) holds `CheckRun`: the run's memos as plain fields, `current()` (None outside a run) and
`running(...)` (a context manager that installs one and removes it). `run_checks` makes one; each module that kept
its own `ContextVar` reads its field of `current()` instead (None outside a run: computed fresh, as before). `_build`
passes the skipped list and the checked pairs in through `running` and reads them back from it. A worker gets the
run by `contextvars.copy_context()` or by being handed the object.

## Invariants (tested, fuzzed)

- Every `Declaration` subclass in aicad has a `measured_by` whose functions import.
- `depends_on(declared)` is a subsequence of `declared`; changing a declaration a check reads changes its cache key;
  changing one it does not read leaves the key alone.
- Outside a run `current()` is None, and every memo reader computes fresh.
- Results of a full build are unchanged: the affected tests, the router's and plotter's included.

## Plan

1. `Measured`, `measured_by`, `depends_on()` on every declaration; the measurers; `_run_one` through them.
2. `check_cache` keys on `depends_on()`; `_siblings` removed.
3. `CheckRun`; the twelve memos moved onto it.
4. Tests: the registry's coverage, the fuzzed `depends_on()`/key invariants, the run context; the affected suite.
5. Review, fixes, merge to master (Daniel 2026-10-26: no PRs, straight to master after a rebase and green tests).

## Outcome

Done 2026-10-27, pushed straight to master. Every one of the 32 declaration types names its measurer; `_run_one` is
resolve, name, measure; `check_cache._siblings` is gone (the cache keys on `depends_on`); `aicad.check_run.CheckRun`
holds the run's memos. `tests/test_check_registry.py` holds the invariants, fuzzed, and an oracle test of
`depends_on` against the old table. An independent review found no behaviour change. The affected suite (15,255
tests) passed but for `test_worker_actions.py::test_export_to_an_unwritable_out_dir_is_an_export_failed_action_error`,
which fails on master too in a root container (the directory is writable to root).

Carry-overs: `check_cache._operands` (the narrowed checks' operands) and `_records` still dispatch on type, and could
become declaration methods; `kernel.controller`, `trips`, `tip` and `electrics` still pick sibling declarations
by type name inside their measurements; per-part state (`_CHECKING`) stays its own ContextVar. Parallel checks (perf
track C) builds on `CheckRun` and `Call`.
