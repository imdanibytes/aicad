# After-probe P9: does the kit system scale? (master 34dc0a9, 2026-11-16)

Brief 6 of `/mnt/project-files/analysis-layer/BRIEFS.md`. Two measures: how many core files the four kit threads
touched, and a fresh agent building a board enclosure (a regulator, a patch antenna, a lid with a lip) on master
against a baseline at 99fe87b, before the analysis layer (P1). Briefs: `../kits-{after,baseline}-probe/BRIEF.md`
(same text, same `HOWTO.md` as the depth probes); reports beside them; metrics `metrics.md` (`evals/probe_runs.py`,
Sonnet-class list prices; both probes ran on claude-opus-5-5).

## Verdict

**The kit contract holds for kits that add analyses, and it pays off in the product.** Two of four kit threads
touched no core `src` file at all; the other two touched 4 and 7, and those were the contract's planned or found gaps,
each landed generic with its own tests. With the layer, the probe agent got the regulator's temperature, the warm lip
clearance and the antenna's beam and warm detune from aicad's own checks (11 analysis checks), where the baseline agent
wrote ~60 lines of hand physics with assumed constants, at the same cost ($4.19 vs $4.25) and time (14 vs 17 min).
What does not yet scale is **everything around the code**: shared doc lists and contract tests each kit edits, and the
help index, which does not see what a kit adds later.

## Core files touched by the kit threads

"Core" is any `src` file outside the thread's own kit package and `.kit` file.

| Thread | Merge | Core `src` files | Which | Shared non-kit files also edited |
|---|---|---|---|---|
| 1 Growth (P5) | 854bfa5 | **0** | (the pre-kit attempt edited 9) | spec §4, main spec codes, `claude-code.md`, `test_kit_contract.py`, 3 tests with literal kit lists |
| 2 RF (P6) | 7a7602e | **0** | | spec §4, main spec codes, `claude-code.md`, `test_kit_contract.py`, `test_m2c_examples.py` |
| 3 Coupled loops + heat 2 (P7) | 0b3b1eb | **7** | `scheduler.py` (coupling groups, planned core), `compose.py`, `backbone.py`, `fallbacks.py`, `help.py`, `analyse.py`, `diagnostics.py` | spec §4, main spec codes, `test_kit_contract.py`, `test_p1_layer.py`; and 3 other kits' `src` (thermal, electrics_facets, cnc) |
| 4 Vibration (P8) | 34dc0a9 | **4** | `kits.py` + `compose.py` (`Solver(declared=True)`), `stiffness_report.py` + `stiffness_measured.py` (a public first-mode query) | spec §4, main spec codes, `claude-code.md`, `test_kit_contract.py` |

**Total: 10 distinct core `src` files** (11 edits; `compose.py` twice), of which 7 are P7's, the one brief that was
core by design. The two pure-analysis kits that grew the most code (growth 1.9k lines, rf 2.4k) needed none. Before the
contract, thermal was named in about 20 core files and the first growth attempt in 9.

**Every one of the four merges** edited `tests/analysis/test_kit_contract.py`, the layer spec's §4 and the main
spec's diagnostic-code list; three edited `docs/guide/claude-code.md`'s MCP list. These are the conflict points
between parallel threads, and the merges show them (renumbered sections, re-recorded goldens after rebases).

## The probe

| | Baseline (99fe87b) | After (34dc0a9) |
|---|---|---|
| Result | ok, 36 checks + its own hand `check()`s | ok, 20 checks; `--only thermal,growth,rf` 11 of 11 |
| Tool calls | 64 | 71 |
| Wall time (agent clock) | 17m | 14m |
| Failed builds | 4 | 12 |
| Lookups, missed | 49, 5 | 41, 6 |
| API-equivalent cost | $4.25 | $4.19 |
| Regulator temperature | hand: sealed 131°C junction → vents cut | `thermal.temps_ok`: 234°C with a clip-on sink → outside heatsink, 62.9°C (53-80) |
| Warm lip clearance | hand: 0.275mm, one assumed ΔT | `growth.gap_hot_ok`: 0.29mm (0.24-0.33), from the network's temperatures |
| Antenna | hand Balanis: 2.450GHz, assumed radome shift | `rf.PatchArray`/`rf.patch`/`rf.beam_ok`/`rf.detune_ok`: 2.446GHz warm, 6.0-6.1dBi |

The after agent's extra failed builds were geometry and kit-API fumbles (see below), not analysis failures. The
baseline's design decision (cut vents) came from its own physics; the after agent's (move the heatsink outside, no
vents in an outdoor box) came from a check failing in aicad and being re-run. Both reports name the radome's detuning
as the antenna's biggest real error; neither aicad models it.

## What to fix, ranked by what it costs scaling

1. **The help index doesn't see what a kit adds.** `aicad help rf.PatchArray` and `aicad help --find PatchArray`/
   `--find thermal.enclosure` all miss, though `aicad help thermal.network` works. And the thermal topic still says
   "an enclosure's inside air … not modelled" after P7 added `thermal.enclosure`: the agent believed it, did the air
   rise by hand and ran a wrong design path for ~6 calls. Fix: help's name index and `--find` built from each kit's
   exports (classes too), and a test that every kit export has a help hit. This is the probe's most costly stuck point.
2. **Shared lists every kit edits:** the spec's diagnostic codes, `claude-code.md`'s MCP resources, the kit-contract
   test, the examples list in `test_m2c_examples.py`. Generate the code and resource lists from the kit registry (as
   `.kit` discovery already does for the kit list) and keep each kit's prose in its own file. Then two kits share no
   file at all, docs included.
3. **A whole build says "ok" with analysis checks declared but not run** (one line notes it). With kits growing, more of
   a design's checks live behind `--only`; the summary should say "ok, 20 passed, 11 analysis checks not run" or offer
   `--all`.
4. **Kit classes with silent params:** `rf.PatchArray`'s `thickness = 1.6*mm` without an annotation was ignored (stayed
   0.813mm), while `freq` and `margin` worked unannotated. A kit's Part should refuse an unannotated attribute that
   shadows a param, or accept it like the others.
5. **Kits don't build on each other's parts:** the kit's antenna board had no mounting holes or way to add them (four
   tries via `build()` override and a Tool). A kit part should take holes or a mount pattern.
6. **Physics gaps the probe hit** (kit-side, no core change): solar load and vent airflow in `thermal`; a radome in
   `rf`; the default fin `h` looks pessimistic (implied 40 K/W against makers' 20-25); a single patch's E-plane width of
   170-175° and a "-300 dB" sidelobe line for one element.
7. **A flaky store fuzz test under parallel load** (reported by the kit threads; not reproduced here) and
   `evals/probe_runs.py` measuring a subagent's wall time from the spawning message (7h45m here): small, but both cost
   every thread a re-run or a wrong number.

## Not measured

The enclosure thread (brief 5) is still running; it is the integration proof and should be read beside this.
