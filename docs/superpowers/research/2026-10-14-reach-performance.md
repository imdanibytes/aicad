# reach's speed (2026-10-14)

`reach` took 57s of the router's 88s build (2026-10-13, Apple M4 Max). Branch `reach-perf` makes it about 11s with
every verdict and word unchanged. Measured with cProfile, `AICAD_TIMING` and boolean counts.

## The profile

`reach` alone on `examples/router` (built once without checks, then only its 40 `Reach` checks under cProfile):

| | before | after |
|---|---|---|
| reach, 40 checks | 68.1s | 9.0s |
| `_fix` (a blocked screw's fix search) | 55.0s, 37 calls | 0 calls (none worded) |
| `_tilted` (a ball-end key's 24 tilts) | 63.0s, 186 calls (most inside `_fix`) | 6.0s, 31 calls |
| booleans in the main loop's tilt searches | 1732, 1126 of them empty (counted with the fixes already unworded) | 756, 150 empty |
| `_bounding` (faces named for a message) | 6.4s, 4551 calls | only for the hit a message reports |
| bodies and boxes (`_bodies`), cylinders (`_cylinder`) | 0.8s, 0.03s | the same |

The slowest check was `router.x.z`'s `reach(nut.holes, tool=ball_key(), at=ends)`: 9.1s before, 3.7s after. Each
rail's was 5.3s before and 0.3s after.

**Where the time went.** Every router `reach` runs `at=any_of(...)` over a stage's ends. `_any_of` ran `_reach` at
each position, and `_reach` worded every blocked position in full, but `_any_of` read only that position's blocked
screws, heads and tilts:

- the message, with its faces named;
- the fixes, searched: each grip held straight, then a ball-end key's 24 tilts at each grip, each tilt a boolean
  against every part near the axis.

`_any_of` dropped those words, then measured the screws blocked in every position again at the first position, to
word them. The router passes, so all 37 fix searches, 55s, were thrown away.

**What is left** is real work. On the router, each stage's six nut screws are blocked by the BF10 support at the
stage's near end. A ball-end key's 24 tilts each meet the BF10 along the key, so each tilt costs one boolean that
overlaps it, about 7 to 9ms. That is 606 such booleans, about 5.5s. The straight checks of every screw at every
position take about 2s.

## What changed (`src/aicad/kernel/access.py`)

- `_reach(brief=True)`, called from `_any_of` for each position: the outcome without its words. No message is built
  and no fix is searched; only a position where a belt cannot run keeps its result. The screws blocked in every
  position are measured again at the first position and worded in full, as before.
- `_first_hit(named=False)`: a hit's faces are named only for the hit a message reports (`blocked[0]`), not for each
  blocked screw, tilt or grip.
- `_clear`: a tilt's or a grip's try asks only whether any (piece, part) pair blocks. That answer does not depend on
  the order the pairs are cut in, so the pair that blocked the last try is cut first. The pairs and their booleans
  are the same as before.

The main loop still cuts the pieces and parts in their order, so the part a message names is the same one.

## Tried and dropped

- **Caching the tool solids and cylinders**: building them takes 0.03s in all.
- **Pruning by bounding box**: each piece's box is already tested against each part's box before any boolean. An
  oriented box round each cylinder pruned 100 of the 1854 empty booleans, about 0.15s.
- **One model across a screw group**: the bodies are already built once per position per check. Sharing them across
  the six checks of a stage at the same three positions would save at most 0.7s, mostly re-solving the drag chain.
- **Batching distance queries**: reach has none in its hot path; `extent_along` runs only in a fix search.
- **Boolean options** (`SetUseOBB`, `SetRunParallel`, `SetNonDestructive`, `SetCheckInverted(False)`), on the 1683
  (cylinder, part) pairs of the router's reach:
  - every option gives bitwise identical volumes and centres;
  - CPU time is within 1% of the default, except `SetCheckInverted(False)`, which is 7% faster but changes the
    answer for an inverted solid.

No OpenCascade misbehaviour turned up, so `docs/superpowers/occt-issues.md` has no new entry.

## Sameness

**Every reach result.** A logging patch on `kernel.measure._run_declared` wrote each `Reach` result as a JSON line:
its path, name, status, code, message, measured and expected values, source, location, marks, local location and
warning. It was applied to master (from `git archive`) and to the branch alike. Each side then built every part
class of every example file and ran the 27 test files that use reach (825 tests).

- From the examples: 118 results, all passing.
- From the tests: 332 results: 258 pass, 58 `tool-blocked` failures with their fix searches, 14 `encapsulation`,
  1 `bad-check-args` and 1 `bad-belt`.
- All 450 are identical in every field, with paths made relative.

**Every check.** `tools/compare_builds.py` over the 2026-10-08 corpus (every check result, diagnostic and geometry
fingerprint): the 50 part files built on master and on the branch differ in none (numbers within `compare`'s default 1e-6,
text exact). The router's build there took 118.0s on master and 54.1s on the branch, under the same load.

**Fast path against slow path.** `tests/reach/test_fuzz_reach.py` builds random small rigs and checks every result
on both paths. In the slow path, patched in with `mock`, `_any_of` words every position, every hit is named and
every try is a `_first_hit` in order. The rigs:

- a block's M3 holes, driven from its top, or up from its bottom with a foot and a desk under it;
- one to three boxes, the first perhaps on a slide;
- a random tool and grip;
- the check as built, at a position, at positions together, or at any of them, with a box perhaps left out.

The `ci` profile runs 25 rigs plus 4 fixed ones in about 12s; the `fuzz` profile passed 1000.

## Timings

Cold builds, interleaved master then branch, run in-process (`AICAD_TIMING=1 aicad build parts/X.py --no-skills
--timeout 0`). The M4 Max was shared with other agents' builds, at a load of 8 to 13.

| | master | branch |
|---|---|---|
| router: build | 107.3s, 107.8s | 49.3s, 54.3s |
| router: checks | 93.8s, 101.1s | 43.5s, 45.4s |
| router: `check.Reach` (40 calls) | 57.0s, 73.9s | 11.6s, 11.0s |
| plotter: build | 71.7s, 65.2s | 71.6s, 58.5s |
| plotter: `check.Reach` (21 calls) | 0.41s, 0.41s | 0.46s, 0.27s |

The plotter's `reach` uses no `any_of`, so it was already fast; its builds differ only by noise.

The CLI on the branch, at a load of about 7:

| | cold | cached | after a one-line edit |
|---|---|---|---|
| the router | 45.9s | 1.2s | 41.7s (the tray's standoffs widened) |
| `lib/stage.py` (one axis) | 6.4s, was about 12s | 1.0s | 5.7s |

`designing-an-object/resources/when-to-build.md` has these numbers. The router's checks are now mostly its slides'
sweeps: `check.Swept` about 25s and `check.RigidSweep` about 6s, against `reach` at about 11s.

**After merging master's W1 (2026-10-14).** The router now has its seven cables: 250 checks, 42 of them `reach`.
On the merged branch, at a load of about 7:

- in-process, the build takes 45.2s, of which the checks are 39.7s: `check.Swept` 26.7s, `check.RigidSweep` 3.8s,
  `check.Reach` 8.0s;
- through the CLI, the router takes 48.0s cold, 43.5s after the tray edit and 1.4s cached;
- `lib/stage.py` takes 5.5s cold and 5.0s after an edit.

The 887 tests of the reach-using files, the fuzz property and `test_m2c_practice` pass.
