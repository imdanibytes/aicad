# W1: cable runs — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give cables what G2b gave belts: sourced cable and terminal data (`CableSpec`, `Terminal`), a `Cable` declared in one line through ports and drag chains, solved and drawn at every pose (free spans as arc-line-arc at k·d, the chain section the chain's own length), seen inside an open-channel chain, swept by `turns`, checked by `cables_ok(self, by=[...])` (one sourced rule per line, the worst pose sampled with a bound so the cut is never short), and written out by `aicad export --format cables` as a cut list and a WireViz harness; then the router and the plotter wired with them.

**Architecture:** The path is pure arithmetic (`aicad.parts.cable_path`, numpy): a free span is the shortest arc-line-arc between two oriented points (exact in a plane, Newton's method off it), a chain section the drag chain's neutral line, and the worst pose a 1mm grid over the slides that move a span's ends apart plus half a step per slide. The kernel (`aicad.kernel.cables`) reads the waypoints' frames once the cable's assembly is placed (the evaluate step G2b's belt uses), keyed at a moved pose by what holds each (`port_origin`'s owner; a chain's brackets through `moves.rolls`), and sweeps a circle along each piece of the path on its own (`MakePipe`; OCCT-049). `turns` re-solves a cable wherever a belt is re-solved (`kits.mech.checks`' belt paths, `kernel.measure._Bands`), measuring it piece by piece against the others (`_Pieces`). `cables_ok` is one declaration call yielding a `CableRule` per cable per rule and a `ChainRule` per chain per rule, measured in `aicad.kernel.cable_checks` from one solve and one sample per cable per run; the `length` rule's record (`CheckResult.inputs`) is what `aicad.kernel.cable_export` writes.

**Tech Stack:** Python 3.14, numpy (the path, pure), build123d 0.13 / OCP 8.0.1 (kernel only: `BRepOffsetAPI_MakePipe`, `GC_MakeArcOfCircle`), the aicad CLI and MCP server, pytest and Hypothesis (`tests/conftest.py`'s `ci` and `fuzz` profiles). WireViz 0.4.1 (GPL-3.0) is run when installed, never imported.

**Spec:** `docs/superpowers/specs/2026-10-13-aicad-w1-cable-runs-design.md` (binding; a draft the controller approves with this plan). Research: `docs/superpowers/research/reports/Cable runs through drag chains.md`, its notes in `docs/superpowers/research/research_notes/Cable runs through drag chains/` (`cable_data.md`, `chain_fill_rules.md`, `harness_length_methods.md`, `w1_feasibility.md`, `probes/`). The baseline probe: `docs/superpowers/practice/cable-probe/` (`BRIEF.md`, `project/REPORT.md`). Model for style: `docs/superpowers/plans/2026-10-12-aicad-r1-router-drives.md`.

## Measured while planning (2026-10-13, OCCT 8.0.1, master at 09de6b39)

A prototype checkout in the planner's scratchpad (`git clone --shared`, run with the main venv and `PYTHONPATH=src`), not kept. **Tasks 1 to 9 and 11 ran there as written here**: every code block and diff below is the prototype's, rebased on master `09de6b39` (the README restructure), each task's tests passing at its own commit, and the tests each task lists as "run also" passing with it. Task 9 there is the router's chain cables (its Step 7, X's and Y's motors, was not built), and Task 10 was not prototyped. Timings on this machine vary with load (other agents ran Python beside it): comparisons below are back to back.

1. **The budget's baseline.** The router's cold `aicad build parts/router.py` (CLI, `--no-skills`, `AICAD_TIMING`): **73.7s** wall, 156 checks; of `build.checks`' 68.8s, `reach` 47.0s, the root's `turns` (`check.Swept`) 16.6s, `check.distance` 8.4s over 6,514 calls. (The spec's "about 65s" is the same build on a quieter run.)
2. **One cable on the router** (`z_cable`: CF10_4X05C from a junction on X's plate through X's chain to three clips and a port on the controller's tray; five free spans, the chain section):
   - swept as one unit: **84.6s, +10.9s**. `check.distance` 16.3s over 7,879 calls: the cable's box holds half the machine, so the sweep measured it against units 200mm away at every step, each 18 to 94ms (`_nearest` widening its reach);
   - swept piece by piece, each pair pruned by its nearest piece's box (`kernel.measure._Pieces`, `_box_gap`, Task 1): **75.6s, +1.9s**; `check.distance` 8.6s over 6,738 calls;
   - with a second cable (X's `LEAD_23HS22` from Z's motor into the junction) and `cables_ok` (26 more checks): **79.5s, +5.8s** (X's own `turns` re-solves the lead and the chain: 4.1 to 7.5s).
3. **The pure solver** (`parts.cable_path.solve`): 20,000 planar spans in 22ms, equal to the research probe's four-word solver (`probes/spec/csc2d.py`) to 2e-13mm, the same spans feasible; 20,000 random 3D spans in 1.28s (64µs each), equal to the feasibility's fixed-point solver (`csc3d.py`) on all 2,838 it solved, and 49 more solved; over 19,297 random pairs |ΔL|/|ΔQ| at most 0.99994 (the bound's premise); no span under its chord.
4. **Sampling.** 1,015 random strokes, planar and 3D, feasible throughout: the 1mm sample plus 0.5mm never under a 0.1mm sweep's maximum, never more than 0.5mm over it. 2 of 1,892 strokes had poses where the span can't turn strictly between two 1mm samples (Decision 3). A 301 x 81 grid (X's 300mm by Z's 80mm, 3D): 24,381 poses in 0.2s.
5. **The worked numbers,** each reproduced: the quarter turn 219.978mm ("220.0"); the 60mm U-turn at R45 none, its room 90.0mm; IGUS_08_30_R48 over 600mm 500mm, 25 links, its section 500mm at every q; the cut 550 x 1.05 + 500 + 21 = 1098.5, cut 1100mm, +51; A-620 +25, +51, +102 at 300, 1500, 3000mm; X's two cables `| CF10_4G15C | sep | CF10_4X05C |`, 18mm of slots, a separator up to 2mm in an 08.20 and 12mm in an 08.30; the gantry's four cables 32mm of slots, three separators, 160.2 of 600mm² (26.7%); two 6mm leads in the 10 x 15: 14mm of slots, a 1mm bound; 2m of 0.5mm² out and back 0.156Ω, 17.3% of 0.9Ω; π·e for 5.5mm in 15mm ±14.92mm; d_max at 5·d 3.6, 5.0, 5.6, 7.6, 9.6mm.
6. **OCCT-049.** A circle (r 3.5) along two 100mm lines at 90deg: `BRepOffsetAPI_MakePipeShell` and `BRepOffsetAPI_MakePipe` both return a valid solid of **0.500** of πr²L (the feasibility's 9-edge cable path: 8%); `RightCorner` sweeps it whole (1.000, 7.3ms), `RoundCorner` nearly (0.998, 2.1ms). On a line and a tangent arc neither mode threw (the feasibility saw both throw on its G1 path: not reproduced here, so not pinned). One `MakePipe` per piece is always full.
7. **The open channel** (Task 4): IGUS_08_20_R38 at -300 and 0, IGUS_08_30_R48, IGUS_08_10_R25: one solid each, R1's bounds exactly, the mass R1's envelope's to the gram (280.39g for a 300mm-stroke 08.20: 0.61kg/m).
8. **`-o` overrides by identity.** `Router(x_pos=)` passes `self.x_pos` to `XStage(pos=)`, whose `Slide(at=self.pos)`: the three are one object (`vars(x)["pos"] is router.x_pos`), as are `z_pos` down to Z's slide, so a pose is named `-o x_pos=150mm` (Decision 21).
9. **The baseline probe** (`cable-probe/project/REPORT.md`): ten cables as cylinders and 63 `no_interference` checks took the router from 72 to about 370s cold; `aicad export` re-ran every check (6 minutes for a STEP). Its stuck points 1, 2, 4, 6, 10, 11, 12 are W1's; 5 is Task 1's gate and Task 7's `--no-checks`; 3, 7 (endstops), 8, 9, 13, 14 and 15 are carry-overs.
10. **Next free OCCT ID: OCCT-049** (OCCT-050 is taken).
11. **The router wired with its chain cables** (Task 9's Steps 3 to 5: Z's lead, Z's chain cable, the spindle's cable through `IGUS_08_30_R48`, `cables_ok` over the three axes), cold, step by step:
    - with a riser block 0.5mm under the chain's moving end: **223s** (`feature.Box` 8,108 calls, `guard.sound` 13,583: the sweep bisected the chain against the riser between steps, rebuilding the chain at every probe; Decision 30);
    - the riser replaced by a post 60mm behind the bracket: **125.9s** (`feature.Box` 908);
    - each cable's plan read once a run, not once a sweep's bands (`kernel.cables._PLANS`: 658 `cable_plan` calls had cost 28.6s, its clip signs solving 6,936 spans) and a span shifted whole solved once (`cable_path.moved_span`): **105.1s**;
    - the chain built from three features, not eleven (two extrusions and a revolve, Decision 13; unwired, the 11-feature chain had cost the router 8.7s over master, the three 3.5s): **98.2s** against **78.6s** unwired and **75.1s** for master;
    - each piece's reading kept on the unit it was read against and reused where both are where they were, or shifted alike (`_Pieces.keys`; `sp_cable` against Z's motor plate had cost 8.0s over 90 readings of 89ms): `check.distance` **6,790 calls** against master's 6,514. Under the same load (5.4 to 6.1), back to back: master **110.7s**, wired **106.8s**.
12. **FUZZ** (Task 8's three files): `ci` 10 passed in 2.8s; `fuzz` (1,000 examples each) 10 passed in 108s. They found that a half turn (an arc of exactly 180deg, which the planar words allow) was drawn with NaN points, u + d = 0 giving no side (fixed in Task 1: `_solve` returns each arc's side from its word); and that the length jumps where a span changes the way it turns (an end 1mm behind the other, both along +y: 0 long, then 2πR + 1), so the bound's premise holds within a word only (Decision 33): 1.55% of random one-slide strokes change word, none sampled short.
13. **The router's two hard runs, solved before building** (the pure solver, each path sampled against the boxes it must clear, the cable's radius added): the spindle's top (0, 0, 374.5 ± 40) up to a clip at (0, 45, 520) running +y clears Z's motor, its plate, Z's bed and X's plate at every 10mm of Z (211.2mm at most), and the clip to the chain's moving bracket (176.2mm) clears them; to a clip beside the motor instead it met the motor or its plate at every Z. Z's lead to a junction 60mm behind the bracket: no span at R40 with the motor as built (its lead leaves +x, away from it); turned half round on its shaft (its lead leaving -x), 164.5mm (Decision 34).
14. **The wired router's checks** (Task 9's prototype): 192 passed, the one warning `chain-separator` allowed; 49kg on five feet, 9.14 to 10.3kg each (48.3 before); at the docstring's moved pose feet[2] 7.95kg (its foot-load warning as before); `x.chain` 115.3mm tall; the cut list `z_cable` 1290mm, `sp_cable` 1680mm +102/-0, `z_lead` not cut (a stock 300mm, 169mm of run).

## Decisions made while planning

Where the spec is silent, or conflicts with the code or with what was measured, this plan decides. Each keeps the spec's principles: few new concepts, declared not drawn, aicad decides what has one right answer, every number sourced, messages name the fix, never short.

*The path (Task 1)*

1. **Off a plane, the span is Newton's method from five seeds** (the chord and the four planar words of the problem laid into the plane of u and b − a), the shortest that converges; in a plane, the four words exactly. The spec says "the shortest arc-line-arc" without a method; this one is deterministic (no warm start), so the length is a function of the pose and the sampler's bound applies to it; and it matches the planar words wherever the span is planar.
2. **A span whose arcs would turn past 180deg has no solution** (the spec's cap), and is the `turn` rule's "can't turn". `room` says how far apart its ends must be along their bearing (the least distance, to 0.5mm, up to |ab| + 4R), or that a port must turn.
3. **The sampled grid can miss a can't-turn window narrower than a step.** Measured: 2 of 1,892 random strokes (Measured 4). The `turn` rule says "at every sampled pose", and the length bound is unaffected (a missed window is one where the span has no length). Refining a 3D grid for it is not worth its cost. W1 fix batch 4 refines it after all, where it costs little (Decision 33): a window wider than 0.01mm between two samples near a word's end is found, and the span breaks there. Fix batch 5 (its re-review's N1): off a plane a word whose arcs turn in nearly square planes read as outer, but ended where its straight reached 0, about 5x faster than the margin read, so a window up to about a step wide was missed (the re-review's 3D grazing harness `h7`: 4 of 82 narrow windows; seed 1, 300 strokes: 6 of 297). Off a plane the margin is now also the straight's own reach, s/|∇s| from the closing equation's Jacobian (`cable_path._straight_reach`): 0 of 297 missed, and the widening harness `h12` 0 of 25 grid phases at every width from 0.22 to 2.0mm (20, 12 and 6 of 25 at 0.22, 0.50 and 0.74mm before). What is left: off a plane the margins are first-order estimates taken at half (`SAFETY`), so a window narrower than a step can still be missed where a straight or a turn ends faster than twice its first-order rate; none was found.
4. **The grid is capped at 100,000 poses** (a span three slides move apart: 301 x 301 x 81 would be 7.3 million): past it every motion's step widens together, the bound grows with it and the `length` line reports it. No showcase span has more than one motion.
5. **A swing's step** is 1mm/(r + 2R) radians, so its bound, (r + 2R)·Δφ/2, is 0.5mm, as a slide's is (the spec's "the same bound under 1mm").

*The cable (Tasks 1, 3)*

6. **"Rigid" is read from the motions build() declares** (`parts.cables.declared_motions`: the `Slide`s, `Swing`s and `Follower`s an assembly keeps as attributes or motion ports), not from `cables_ok(by=)`: the body is drawn, and `turns` re-solves it, before any check runs. `cables_ok` then refuses a motion that moves a waypoint and is missing from `by=` (the spec's "a waypoint moved by a motion not listed is refused"). A motion made inside `checks()` is not seen (the help says to keep it in build(), as every example does).
7. **A junction's n is the way the run goes on through it.** The spec says "the cable leaves each along its n" and "a junction is a port shared by two cables", which together would send both cables out of a junction on one side. So the cable ending there (its `ends[1]`) arrives along +n, the one starting there leaves along +n; two cables both starting, or both ending, at one port are `bad-cable`.
8. **Ends and clips are `Datum.frame` ports** (kind `frame`, or an export forwarding one), as the spec says; a face port is refused with the spec's words (its n is out of the face: wrong for a clip).
9. **Clip sense:** each clip in order takes the sign (n or −n) that turns its two spans less as built, the clip before it as already decided (greedy). A chain is entered by the bracket nearer the stop before it (the spec's), entering against the bracket's n and leaving along it.
10. **Messages name stops by their path below the solving node** (`x.plate.z_join`, `chain.moving`), and a span that can't turn names the end to move: the one that is a clip, a junction or a plain port, never a chain's bracket or a part's own exit, "further from" the other (no axis words: an assembly's axes are not the root's).

*Drawing and sweeping (Tasks 1, 4)*

11. **A sweep measures a cable piece by piece** (`_Pieces`: one `_Unit` per arc or line; a pair is pruned by its nearest piece's box, and measured nearest piece first), its free spans only (the in-chain section is inside its chain, which is swept). Measured 2: as one unit a cable cost 10.9s on the router, piece by piece 1.9s. Every free span of a cable whose holders move apart is re-solved at each step; a cable whose holders all move together is solved once and moved (the belt's memo by relative translation). Three caches make the re-solving cheap (Measured 11): a cable's plan is read once a run (`_PLANS`), a span whose ends a step shifts alike is the one solved before, shifted (`moved_span`), and a piece's reading against a unit is kept on that unit and reused wherever the two are where they were, or shifted alike (`_Pieces.keys`). The spec's "a rigid span is swept with its motion's rigid set" is met in effect: a rigid span's pieces are read once.
12. **The body is one `MakePipe` per piece, always** (OCCT-049): the spec's single pipe with a volume check and a per-piece fallback needs the pieces anyway for the sweep, and a filleted kink would draw a cable that can't turn as if it could. A span that can't turn is drawn as its chord (kinks at both ends), and the body's volume is checked against πr²L within 1% (`bad-cable` if short: never a silent stub). 1.2ms against 0.32ms a cable.
13. **The chain is an open channel keeping R1's mass exactly:** side plates (outer − inner width)/2 thick, the web (outer − inner height)/2 on the bend's inside, open along the outside; its density PA's 1.12g/cm³ times R1's envelope volume over the channel's, per chain (`DragChain.own_density`). Series 08 publishes only 0.21 to 0.37kg/m over its widths, not one per width, so the spec's "if not" applies: the chain keeps R1's figure and the `mass` line names the double count. It is built from three features, the lower run's U section extruded, turned half round the bend's axis (`Revolve`) and the upper run's extruded back: a sweep rebuilds the chain at every step, and eleven features (plates, webs, a ring cut in half) cost the router 8.7s against three's 3.5s (Measured 11).
14. **Cables join nothing in `holds`** (out of `Graph.kids`, so out of its weight case too) and count in `mass()` through an effective density, g/m over the section: no g/m, no mass (density 0).

*Data (Task 2)*

15. **A stock lead's OD is 4mm, labelled typical** (aicad's assumption: no maker publishes a lead's bundle; four UL1007 cores), its k 10·d moving and fixed (Kabelschlepp's standard-flex figure, aicad's choice), its core section unpublished (`mm2=None`: `resistance` not checked, WireViz given no gauge). The 23HS22's 300mm lead has no published tolerance: none is taken off it, and `reaches` says so.
16. **`NemaSpec.lead` is a name** (`"LEAD_23HS22"`), not the spec: `parts.data` loads before `parts.cable_data`. The 23HS22 and 23HS30 models take `LEAD_23HS22` (the spec), `nema(..., lead=)` and `Nema(..., lead=)` take a stock lead's name, any other is refused naming them.
17. **A part's own cable exit takes no allowance** (a `lead` port of a `Nema`, `Spindle` or `Servo`: the lead starts there); a port with a `Terminal` takes its allowance; any other end (no terminal, a panel `Connector`) 10mm typical, as the spec says.
18. **Board connectors stay out** (spec §9), though the baseline probe invented its board's plug positions (its stuck point 4): no board's connector positions are in the research. A cable ends at a `Datum.frame` port on the board's tray with `hardware=` its terminal; the help and the skill show it. Carry-over.

*cables_ok (Tasks 5, 6)*

19. **`Cable` and `cables_ok` are `from aicad.parts import Cable, cables_ok`**, `cables_ok` also `from aicad import cables_ok` (as `feet_ok`). A sub-assembly's `cables_ok` checks its own cables; a chain's rules read every cable in the model that rides it (they share the chain), and its layout draws them all.
20. **The current through a cable** is its `current=`, else the largest winding current of a motor at an end of it or of a cable joined to it through a junction (so the Z motor's 2.8A reaches the junction's JST_XH through the lead and the chain cable through it). Fix batch 5 (cable-probe b): `current=` is a current, `10.4*A` (`aicad.A`, a fifth exponent in `core.units`, kept apart as angle is); a bare number is refused, naming that form.
21. **A pose is named as `-o` overrides** where the slide's `at=` is a parameter's own value (by identity, the highest assembly's: `-o x_pos=150mm` at the root, `-o router.x.pos=150mm` below it), else as the slide's label (`x.plate at 150mm`). `Slide` and `Swing` keep the `at=` value given (`at_value`).
22. **`bend` names the smallest catalogue chain** (by R, then inner width) whose R holds the stiffest cable's k_moving·d and whose inner width and height hold the chain's slots (separators unknown, not counted); `width` and `stack` name a wider one the same way.
23. **The layout** sorts by g/m (an unknown weight last, then by od), places them alternately at the left and right walls working inward, and leaves the spare width in the middle, an odd one out (the lightest) centred in it, so a lone cable lies on the chain's centre line (with it at a wall, a cable alone in its chain sat off the neutral line the spec draws it on); a separator between neighbours whose diameters sum to 1.2·hi or less. `stack` fails when the slots alone overflow the width (a second row: no shelves), `width` when slots and known separators do, and warns `chain-separator` with the bound when the separator is unpublished. `fill`'s compartments are split at the separators, each with its share of the spare width.
24. **External clamps** (`DragChain(clamps=(fixed, moving))`, each `"bracket"` by default, `None` removed, or a frame port): a clamp port is passed as a clip just outside its bracket; its span from the bracket is the cut list's bracket-to-clamp term (no slack: both ends rigid) and is measured against 30·d. The moving end's clamp removed fails; the fixed end's warns `cable-clamp` (igus: "ideally at both ends ... at least the moving end").
25. **Clamp marks** are distances from end a along the cut cable (its free spans at their worst, with slack, and its chain sections); a service loop is left at end b, so it moves no mark.
26. **Allowable warnings:** `cable-turn` (a stock lead that can't turn at its typical 10·d; allowing it keeps the `turn` line a warning and nothing more: a span that can't turn has no length, never its chord, so `reaches` and `length` fail whatever is allowed, as review soundness 4 decided), `cable-unrated`, `cable-clamp`, `cable-current`, `chain-separator`, `chain-fill`, `chain-narrow`; `bad-cable` is a stopping error. All seven warnings and `bad-cable` join `diagnostics.ALLOWABLE`/`STOPPING` and main spec §4.2.

*Outputs (Task 7)*

27. **The harness is written as indented JSON in `<root>.harness.yml`**, which is YAML 1.2 and which WireViz's PyYAML reads: aicad carries no YAML library, and adding one for a file WireViz parses is not worth a dependency. WireViz is GPL-3.0 (its PyPI metadata: 0.4.1, 2024-07-13, "GPLv3"): aicad runs `wireviz` when it is on PATH and never imports it. Fix batch 5 (cable-probe b, stuck point 10: every connector was written 4 pins, a 3-pin JST XH too): a connector's `pincount` is its terminal's `pins` where it gives them, else one per core landed there, said in its `notes`; a cable lands the cores both its ends take, pin i to wire i, and the rest are cut back at both ends, said in the cable's `notes` (WireViz 0.4.1 documents both). A 3-pin housing is `replace(JST_XH, pins=3)`.
28. **`aicad export --no-checks`** for the geometry formats (the baseline probe's 6-minute STEP, its stuck point 5): `export` takes `checks` as `render` does, default on; `--format cables` refuses `--no-checks` (it reads `cables_ok`'s records).

*Showcases and help (Tasks 9 to 11)*

29. **The router's spindle cable crosses Z as a free span**, from the spindle's `lead` (its top, n up) to a clip on a bracket over it on X's plate, then X's chain: the baseline probe found no room near Z for an R48 chain's 115mm bend (its stuck point 11). Where the span can't turn, `turn`'s room message moves the clip. The `slack` line names the 80mm it takes up.
30. **X's chain's moving end floats over X's plate, as R1's did** (33.5mm with R48, 13.5 with R38: the baseline probe's stuck point 10), and the docstring says a spacer under the bracket is bought, not modelled. A riser block within a millimetre of the chain made the sweep rebuild the chain at every bisection between its steps: 223s cold (Measured 11). The junction stands on a post 60mm behind the bracket, clear of the chain. A drag chain's mounts, left out of `turns`' pairs as its tray is, are a carry-over. Fix batch 5 (cable-probe b's 6.5 to 7.5 minute build): its riser held the moving bracket 0.01mm off the chain's end but was placed by `.at()`, not jointed, so it was no mount and the root's `turns` rebuilt the chain's envelope 10,305 times (420.8s in-process cold). A part within 1mm of a bracket's end section as built (`kernel.chains.bracket_box`, `MOUNT_TOUCH`, aicad's own) is a mount too, proved once while it moves with that bracket; and between two steps a part that moves with one of the brackets is proved apart against the chain's sweep over that interval as the bracket sees it (`measure._chain_bound`, `bracket_envelope`'s boxes) before any bisection rebuilds the chain. Probe b: 149.6s (86 rebuilds); the example router 86.6s to 84.2s. A part near the chain away from its brackets, moving otherwise, is still bisected. Fix batch 7 (the fix 5-6 re-review's I1): the touch rule took a cable for the fixed bracket's mount (a re-solved band has no transform in a step's moves, and None matched the still bracket's None), proved it once as built and never swept it, so `turns` passed a CF9_4X05 943mm³ into the lower run. A cable or belt is never a mount (`_mount_end`), and a band the sweep re-solves never moves as a bracket (`_rigid_of`, `_same_rigid`): it is always swept (`tests/mech/test_w1_chain_mounts.py`, and a property over cables and belts by either bracket).
31. **The skill's Check list stays at 12:** `bearing-retention` folds into `guide-rods` and a `cables` item joins (the cap is `tests/test_skills.py`'s; G2b folded its tensioner into `belt` the same way). The mechanism examples' Skills paragraphs follow: `bearing-retention`'s words under `guide-rods`, `cables` answered (n/a, saying why, where no cable is modelled).

*Found while planning*

32. **A stock lead or a `length=` cable comes in its length:** its `length` line gives its run (the path at its worst and its ends, no slack) against that length, not a cut, and the cut list shows "1000 (stock: not cut)", no band, and leaves it out of the metres to buy (listed as not bought by the metre); the harness gives WireViz the wire as it is. Each cable and port is named by its full path in the export (`router.x.z_cable`, `router.x.post.z_join`), as export names parts, so a junction shared by a root's cable and a sub-assembly's is one connector.
33. **The bound's premise holds while a span keeps its word** (spec §10.2 states it for every span and step). The shortest arc-line-arc's length is not continuous: where the shortest word changes (an end crossing the other's turning circle, or passing behind it) the length jumps (Measured 12: 0 to 2πR + 1 for 1mm). The FUZZ property is tested within a word, held along the whole move (W1 fix batch 4: the fuzz profile's falsifying example read one S-word at both ends of a 1mm move with none in between). The sampler refines between two neighbouring samples that differ in word or sit within half a step of a word's end (a turn reaching 180deg, or an inner word's circles meeting), bisecting down to 0.01mm (`cable_path._refine`, `FINE`, aicad's own sampling), the refined lengths counted and the bound kept on top; a pose found there that can't turn breaks the span, as one on the grid does. Only a jump or a can't-turn window narrower than 0.01mm, or one inside a box cell crossing none of its edges, can still be missed in a plane; off a plane, where a word's end is a first-order estimate (fix batch 5: its straight's reach too, Decision 3), a window narrower than a step where a straight or a turn ends faster than twice its first-order rate. Past 50,000 refined solves a span's refinement stops a level short, and the length line and its record's bound give the step it reached (`Sampled.fine`; fix batch 5, the re-review's minor 1: the record had said 0.01mm regardless). The help page says so.
34. **The router's Z motor is turned half round on its shaft** (`Stage.motor_turn`, 180deg for Z: the flange's square of screws allows it), so its lead leaves toward the junction: as built its lead leaves +x, away from the chain, and no span at R40 reaches a junction behind the moving bracket in 300mm (Measured 13). The spindle's clip hangs under a shelf on a mast over Z's motor, straight over the spindle (Decision 29's "bracket over it"), so the span across Z only lengthens and shortens.
35. **A cable's ends and clips are used ports** (`unused-port`): the router's prototype listed its tray's terminals and the upright's clips as joined by nothing. A belt's ports already count (`kernel.lint._belt_ports`); a cable's `stops` join them.
36. **The plotter has no drag chain** (spec §8's "if none fits"): no fixed member of the gantry runs along X where a 69mm-tall `IGUS_08_10_R25` fits (Task 10 gives the boxes). The servo's cable crosses X as a clipped free span at k_moving.
37. **Export's refusals:** a model with no `Cable`, a cable no `cables_ok` checks, `--format cables` with `--no-checks`, `--part` or `--each` are `bad-export-args` (each a request the model can't answer); a failing `cables_ok` line is `export-blocked`, as a build error is, the lines listed.
38. **A `CableSpec` of your own's plain values** (od, section, weight, stock, tolerance) are labelled given (a `typical` source titled with your `source=` text), as its plain bend factors are: every rule reads a value's source, and a plain `stock=` crashed the `reaches` line in the prototype.

*Decided in review*

39. **A chain's own bracket port is no cable end or clip** (Task 1 review I2; the data fix, 735d16bb): read as a waypoint it was moved by the chain's roll, half the travel (75mm off at 150mm), so its span took the wrong k and was cut about 300mm wrong. `Cable(...)` refuses it, a port forwarded from a bracket too, `bad-cable` at its line, naming `via=[chain]` and a port on the part beside the bracket. The brackets stay the chain section's own stops, which `route()` adds. Spec §3 amended.
40. **A chain is swept and measured as its closed envelope, and drawn as its open channel** (soundness review 3): `kernel.chains.chain_at` builds R1's solid (`parts.frame.ChainEnvelope`, which its crossbars and cables fill) at every sweep step and probe, and every pair check reads it (`no_interference`, `part_distance`, `fits`, reach's obstacles), for a chain unit and for an assembly measured whole that holds one (fix batch 2). The chain is drawn, weighs and renders as the open channel (Decision 13), so a part dipping into its open side is met as R1 met it.
41. **A separator of unpublished thickness is at least 1mm, aicad's own floor** (rules re-review M2): `width` passed three 8.8mm cables in an 08_30 "for a separator up to 0.3mm", allowable. The research has no sourced thickness for series 08 or the generic chain (its one figure is Kabelschlepp's 0.30in dividers, `chain_fill_rules.md:119`; fix batch 4, final review m1: the message had said no maker publishes one). The floor is an assumption too, but it cuts one way: it can only fail a layout that leaves under 1mm per separator, never pass one, and a thinner separator is given with separator=. So under 1mm a separator `width` fails as a slot overflow, saying the floor is aicad's (`cable_rules.SEPARATOR_FLOOR`, a `typical` source marked assumed), and names a wider chain or `separator=`; a chain a fix names (`_holds`) leaves 1mm for each. The generic chain's two 6mm leads (a 1mm bound) still warn.

*Decided in fix batch 3* (Task 9b's concern 1: `turns` pairs only parts that move apart, so a clip floating 40mm off its part, or a still cable through the frame, passed every check)

42. **`seated`: a clip's port is at most d/2 and 1mm off its part** (`cable_rules.SEAT_CLIP`, a `typical` source titled "aicad's own seat", marked assumed). The port is the cable's centre, so lying on its face it is d/2 off it; a cable tie draws it onto the face, and a modelled port rounds, so a little more is still on it. No maker publishes a figure. 1mm still fails both slips an agent makes (the port on the face, d/2 short of the centre, which `clear` catches as the run sunk into the face; the port d off it, d/2 too far), each 2mm or more on every catalogue cable, and it passes the router's mast clip as built (0.5mm over its 4.5mm). The measure is the port's distance to the part's body (0 inside it): one-sided, as the brief has it; a port sunk into the face is `clear`'s.
43. **`seated`: a terminal's port is at most its allowance off its part, a part's own exit on it, and a stop's part includes the parts jointed to it that the same motions move.** A terminal (a housing, a ferrule) sits on its part and the cable enters it at the port, then runs its allowance on into it (strip and embedded: `end_terms`, the terminal's sourced or typical figure, a plain end's 10mm typical), so the port lies at most that far off the part: the router's junctions are 5 to 5.15mm off their faces (JST_XH's 10mm), its ferrules over the board 10mm off the tray (FERRULE_05's 11mm, FERRULE_15's 15mm). Decision 18 puts a board's terminals on its tray's ports, so the plotter's X terminal stands 15.1mm over its tray and 2mm over its board: a stop is seated on its own part or on one jointed to it (`parts.cable_checks.jointed`, the joint graph of every assembly above it, as `DragChain.mounts` reads it) that the same motions move (a joint at a slide's carriage seats nothing on the rail). A chain, a belt or a cable is never a seat. A part's own exit (`is_exit`) takes no allowance, so it must lie on its part (it always does: aicad places it). Fix batch 5 (cable-probe b, stuck point 4): `turns` leaves out the same parts, one rule (`parts.cable_checks.sits_on`, which `seats` and `turns` both call, with the assembly each runs in as the motions' top; since fix batch 6 `turns` calls it per span, Decision 44). It had left out each stop's own part only, so a terminal port exactly on its board's edge, the cable leaving along n, passed `seated` and `clear` (the board is its part, read less d/2 there) and failed `turns` ("z_cable and board touch or overlap"). Now it is clear in both (`tests/mech/test_w1_seated_clear.py`).
44. **`clear`: a still span reaches no more than 0.01mm into a still part, nor into what its stops sit on away from them** (`cable_rules.CONTACT`, "aicad's own contact", as `TRAY_LIFT` and the mount's `END_GAP`, 0.01mm). Pairs, as built: each free span against every unit the same motions move (`parts.cables.motions_of` from the checking assembly down: they never move apart, so the built pose is every pose), and against the parts its own stops sit on (`seats`), whatever moves them (`turns` leaves those out of that span's sweep). Fix batch 6 (fix batch 5's concern 1): `turns` had left every stop's parts out of the whole cable's sweep, so a span against another stop's part that moves apart from it was read by neither check: a carriage holding the cable's junction ran its skirt through the same cable's still span along the base, and every check passed (`tests/mech/test_w1_span_seats.py`; batch 5's `sits_on` widened it to the parts jointed to a stop's part). Now `turns` leaves a stop's parts out per span, exactly where `clear` reads them: the kernel measures a cable's pair with a stop's part against its pieces less the spans `clear` reads against that part, those one of whose own two stops sits on it and those whose two ends the same motions move as move it (`_Bands.cleared`, with `clear`'s own `_stop_motions` and `_motions`; `_Pieces.without`; `_cable_box` skips those spans, and the bisection's motion bound reads the spans kept), and `turns` drops the pair only for a part every span has a stop on, whichever bracket each chain is entered by (`parts.cable_checks.seated_by_every_span`). So every span and stop's part is read by one of the two checks: its own stops' parts and a stop's part that never moves apart from it by `clear`, a stop's part that moves apart from it by `turns`. A part no stop sits on is swept against the whole cable, as before. The controller's brief said a span skips only its own stops' parts; read so, the example router failed `turns` (the spindle cable's last span, from its clip on the base to the board, lies along the left upright, d/2 off its face: the upright is its clip's part up the face, not that span's, and a sweep reads lying on a face as touching, which `clear` passes). `tests/mech/test_w1_span_seats.py` pins both: the skirt fails `turns`, and a span lying along another stop's still part passes; `tests/mech/test_fuzz_w1_span_seats.py` fuzzes the skirt and a post on a small bench. A span whose ends move apart is read against those parts at its sampled poses too (fix batch 4, the final review's I1: as built only, a cable ran 1,255 to 1,677mm³ into the wall its clip was on at x -150 to -50mm while every check passed): `_flexing` re-solves it at each pose of its sampler's grid (`_clear_grid`: every pose up to `CLEAR_POSES`, 1,000, spread evenly past it, each motion's ends and its worst and shortest kept), places each part where its stop's motions put it, and reads the span less d/2 at that stop, pruned by the pieces' boxes. Only those poses are read, not between them (a sweep can't prove a cable lying along its clip's face, 0.01mm off it, apart between steps without bisecting each one); the pass line gives the count. The router reads its one such span at 81 poses, the plotter its at 106. Left out: its chains, every cable, a `Tool`, a chain a slide rolls and a belt whose holders move apart (`turns` sweeps those). A span is read at its radius less 0.01mm, so a cable lying on a face (exactly d/2 off it) is clear of it and one through it is not, and less its first and last d/2 where a stop sits on that part (the stop's own contact: an exit's end face lies on its motor's). It reuses the sweep's machinery: the pieces' boxes prune (`_box_gap`), and a pair near enough is measured piece by piece (`_Pieces`), against the run's shared `_Unit`s. A failure names the span, the part, the overlap's volume and its centre (`render --highlight diagnostics`), and says to add a clip; against a stop's own part, also to put that stop's port d/2 off the face. A span that can't turn (drawn as its chord) is the turn line's, not read.
45. **The sampler stops at its first confirmed broken pose** (fix batch 2's concern 1; the controller's decision): a span that can't turn at a sampled pose has no length there, so `length` and `reaches` fail whatever the rest of its grid reads. `sample` solves chunk by chunk; `solve(..., stop=True)` reads no off-plane span of a chunk once a planar one has no word, and stops the fallback fan at its first batch with a span no seed closes, the rest left unread (inf). The pose found, and those confirmed with it, are kept (`broken`, `broken_at`) for `turn`'s message and its room; `worst` and `shortest` are nan and `poses` counts what was read. A span that turns everywhere is solved on its whole grid, as before ("never short"). The three-slide grid that can't turn on most of its 99,400 poses: 19.1s, now 1.7s (fix batch 2's `fan_cost.py` probe; `tests/parts/test_w1_path_fixes.py` pins one fan batch).

## File structure

- **Pure, new:**
  - `src/aicad/parts/cable_path.py`: `Way`, `Arc`, `Line`, `Span`, `solve`, `span`, `moved_span`, `room`, `chain_line`, `reversed_piece`, `moved_piece`, `Motion`, `Sampled`, `sample` (Task 1).
  - `src/aicad/parts/cable_data.py`: `CableSpec`, `CABLES`, `cable()` and the sources (Task 1); `Terminal`, `TERMINALS`, `terminal()`, `PLAIN_END`, `ITEMS` (Task 2).
  - `src/aicad/parts/cables.py`: `Cable`, `CableError`, `model_cables`, `end_sense`, `declared_motions`, `motions_of`, `Plan`, `plan_of` (Task 1); `Cable.material`, `own_density` (Task 4); `is_exit` (Task 5); `Cable.clamps`, `route` (Task 6).
  - `src/aicad/parts/cable_rules.py`: `slot`, `Layout`, `layout`, `fill`, `band`, `cut`, `loop_resistance`, `in_chain_band`, `life` and their sources (Task 5).
  - `src/aicad/parts/cable_checks.py`: `cables_ok`, `CableRule`, `ChainRule`, `RULES`, `CHAIN_RULES`, `cables_below`, `chains_of`, `waypoint_motions`, `override_of` (Task 5).
- **Pure, modified:** `src/aicad/parts/__init__.py` (Tasks 1, 2, 5); `src/aicad/parts/data.py` (`NemaSpec.lead`, `nema(lead=)`: Task 2); `src/aicad/parts/drive_data.py` (`Nema23Model.lead`: Task 2); `src/aicad/parts/frame_data.py` (`ChainSpec.separator`: Task 2); `src/aicad/parts/frame.py` (`DragChain(separator=, clamps=)`: Task 2; the open channel: Task 4); `src/aicad/parts/motors.py`, `tools.py`, `servos.py` (`lead` ports: Task 2); `src/aicad/kits/mech/checks.py` (cables in `turns`: Tasks 1, 3); `src/aicad/kits/mech/slide.py`, `swing.py` (`at_value`: Task 5); `src/aicad/kits/electronics.py` (`Plug` refuses a `Terminal`: Task 2); `src/aicad/catalog/__init__.py` (`all_items`: Task 2); `src/aicad/replies.py` (the "your own" hints: Task 2); `src/aicad/diagnostics.py` (`bad-cable`: Task 1; the warnings: Task 5); `src/aicad/__init__.py` (`cables_ok`: Task 5); `src/aicad/actions.py`, `cli.py`, `mcp_server.py` (`--format cables`, `--no-checks`: Task 7); `src/aicad/help_pages.py`, `src/aicad/parts/help.py`, the `building-mechanisms` skill and its example (Task 11).
- **Kernel, new:** `src/aicad/kernel/cables.py` (Task 1; the gate: Task 3; the volume guard: Task 4; the slots: Task 5; the clamps: Task 6); `src/aicad/kernel/cable_checks.py` (Tasks 5, 6); `src/aicad/kernel/cable_export.py` (Task 7).
- **Kernel, modified:** `src/aicad/kernel/evaluate.py` (`_belt_steps` dispatches a cable: Task 1); `src/aicad/kernel/measure.py` (`_Bands`, `_Pieces`, `_shift`, `_box_gap`, `_PLANS` in `run_checks`: Task 1; `no_interference` of a chain and its cable: Task 4; the `cables_ok` dispatch, `_FACTS`: Task 5); `src/aicad/kernel/access.py` (`reach(at=)`: Task 3); `src/aicad/kernel/lint.py` (a cable's ports used: Task 3); `src/aicad/kernel/connections.py` (`Graph.kids`: Task 4); `src/aicad/kernel/export.py` (`out_root`, `blocked`, the `cables` dispatch: Task 7).
- **Examples:** `examples/router/` (Task 9), `examples/plotter/` (Task 10); the Skills paragraphs of `examples/gearbox`, `slide`, `stage`, `plotter_axis` (Task 11).
- **Tests, new:** `tests/parts/test_w1_path.py`, `tests/mech/test_w1_cable_turns.py` (1); `tests/parts/test_w1_catalog.py` (2); `tests/mech/test_w1_depth.py` (3); `tests/occt/test_occt_049.py`, `tests/mech/test_w1_body.py` (4); `tests/parts/test_w1_rules.py`, `tests/mech/test_w1_chain_rules.py` (5); `tests/mech/test_w1_cable_rules.py` (6); `tests/test_w1_export.py` (7); `tests/parts/test_fuzz_w1_path.py`, `tests/parts/test_fuzz_w1_rules.py`, `tests/mech/test_fuzz_w1_body.py` (8); `tests/test_w1_discovery.py` (11). The router's and the plotter's cable tests join `tests/test_router.py` (9) and `tests/test_plotter.py` (10), which build each machine once.
- **Tests, edited:** listed in each task, with the reason.
- **Docs:** `docs/superpowers/occt-issues.md` (OCCT-049: Task 4); main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §4.2 (Tasks 1, 5) and its export codes and MCP table (Task 7); `README.md` and `docs/guide/` (`cables.md` new; `router.md`, `claude-code.md`, `gears.md`: Tasks 9, 11); the W1 spec's Outcome, the roadmap and main spec §10 (Task 12).

## Global Constraints

From the spec (verbatim, its "Principles"):

- "**Few new concepts.** W1 adds one part (`Cable`), two catalogue kinds (`CableSpec` and `Terminal`), one check call (`cables_ok`) and one export format. Everything else is reused:
  - ports are the waypoints, and a port's `hardware=` is the terminal at that end;
  - R1's `DragChain` is the chain section;
  - the poses come from the declared `Slide`, `Swing` and `Train`."
- "**Declared, not drawn,** as a belt is. You name where the cable starts, what it passes, and where it ends. aicad solves the path at every pose and builds the body."
- "**aicad decides what has one right answer.** The layout across the chain, the worst pose, the turn at each end, clip and bracket, the clamps at the brackets and the rounding are rules, not choices. The agent never states them, so it can't get them wrong."
- "**Every number names its source,** in the research's four kinds: *sourced*, *typical* (labelled), *parameter* (the agent gives it) and *refused* (no verdict, saying why). Where makers conflict, the conservative value is the default."
- "**Messages name the fix,** with the catalogue entry that would pass: "IGUS_08_30_R48", not "radius too small"."
- "**Never short.** A-620 is plus-only, so a cut that comes out long is safe and one that comes out short is scrap. The path is never shortened by its model, the worst pose carries its sampling bound, and the cut rounds up."
- Out of scope (spec §9): a hanging cable's shape (free spans are drawn taut), paths other than arc-line-arc, a convexity proof, renderer transparency, merging `Terminal` and `Connector`, a rolling loop without a chain, board connectors as ports, limit switches, the enclosure, pinouts beyond straight through, EMC, ampacity and derating, speed and acceleration ratings, a flex-life verdict at a duty, branching harnesses, shelves and stacked layouts, gliding chains, travel over 5m, sizing a chain from scratch.
- Success criteria (spec §10) are pinned by the tests in "Success criteria → their tests or evidence".

Project rules:

- **Purity.** `aicad.core`, `aicad.checks`, `aicad.access`, `aicad.kits`, `aicad.structure` and `aicad.parts` are pure Python: they never import OCP or `aicad.kernel` (`tests/test_meta.py`'s `PURE`). numpy is allowed there (`aicad.structure` uses it). All geometry is the kernel's (`src/aicad/kernel/`). The kernel never reads `._owner` or `._name` (`tests/test_project.py`): it reads `.owner`, `.name`, `.path`, `rel()`.
- **Sourced or labelled.** Every number a part or a check uses is a `Sourced` value or a `Factor` on a `Source` (kind `maker`, `public`, `standard` or `typical`) with its URL; an assumed value's note begins "assumed:"; a check's message or its record (`inputs`) names the source of every value it rests on. The research's "Defaults for every conflict and gap" table decides each conflict; a task that finds a value missing from the research stops and reports it rather than inventing one.
- **Messages name a fix that works.** User-facing messages are read by AI agents: every refusal, failure and warning says what to do, with the catalogue entry or the call that passes ("IGUS_08_20_R48", "Cable(..., current=)", "add yield from cables_ok(self, by=[...])").
- **Values in messages.** No `!r` of a value in a model-layer message: `aicad.core.units.value_text` for a value of unknown kind, a Quantity's own `str()`, forces through `force_text`; the kernel's cable messages format millimetres with their own `_mm` (one decimal).
- **Quantities.** Lengths are `Quantity` in `mm`; internals compute in floats (mm, g, A, ohm). Tests compare Quantities through their values with a tolerance (`assert q.value == pytest.approx(x)`), or by a message's text, never `==` on computed Quantities.
- **Old behaviour** is unchanged except where the spec changes it. Every edit to an existing test is listed in its task with its reason; no other existing test may change. **If a test outside the task's list fails, stop and report it: the change is wrong, not the test.**
- **Errors.** Every refusal is an `AicadError` with a code (`CableError` `bad-cable`, `PartError` `bad-part`, `ModelError` `bad-check-args` or `encapsulation`), at the user's line (`caller_source()`), naming the fix. No stray built-in exceptions (`tests/test_errors.py`).
- **Interfaces.** The CLI and MCP give the same text; the reply schema stays 1; JSON keys are only added.
- **OCCT.** Run OpenCascade probes with `uv run python tools/quiet.py probe.py`. Every OpenCascade misbehaviour found gets an entry in `docs/superpowers/occt-issues.md` (next free ID: **OCCT-049**) with its Index row **and** a standalone pure-OCP repro test `tests/occt/test_occt_0NN.py` asserting today's wrong behaviour, in the same commit as its guard.
- **TDD.** Each task writes its failing tests first, sees them fail, then implements, then sees them pass.
- **Tests.**
  - Run with `uv run pytest <files> -q -p no:randomly`, naming each test file explicitly: no globs, no braces, no directories (zsh: an unmatched glob empties the list and starts the full suite). **Check the command's file list before running it.**
  - **No full-suite run inside a task** (about 33 minutes): the controller runs the only one, in Task 12. A task runs its own new test files plus the existing ones its "Files" list names.
  - Keep new tests fast: ci-profile Hypothesis files at about 25s or less each; share built parts through module-scoped fixtures; build the router once per test file (a cold router build is about 75s).
  - Never run two suites at once. Sweep stray python processes of your own afterwards (`pgrep -fl python`, kill only those you started).
- **Scratch Python** (a probe, a timing) runs as `uv run python tools/quiet.py <script>`, in your scratchpad, never in the repository.
- **Size caps.** Each `SKILL.md` stays at 130 lines or fewer and 12 Check items or fewer (`tests/test_skills.py`).
- **Commits.** Local only, never push, on branch `w1`. Every commit message ends with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Size.** Build the product; once a feature is correct and tested, stop. Evaluation is one after-probe session (Task 12), with no scored harness.

## Names used in every task

| name | where | task |
|---|---|---|
| `Way(point, direction)`, `Arc(start, mid, end, centre, angle, radius, tangent)` (`.length`, `.end_tangent`), `Line(start, end)` (`.length`, `.tangent`, `.end_tangent`), `Span(a, b, radius, turns, straight, direction, pieces)` (`.length`); `solve(P, U, Q, V, R) -> (lengths, d)` (`_solve` adds each arc's side; `WORDS`); `span(a, b, radius) -> Span \| None`; `moved_span(a, b, radius)` (a shifted span solved once); `room(a, b, radius) -> float \| None`; `chain_line(length, r, h, q, y=0) -> pieces`; `reversed_piece`, `moved_piece`; `Motion(lo, hi, at, turn=False)`; `Sampled(motions, worst, worst_at, shortest, shortest_at, bound, poses, steps, broken)`; `sample(a, b, radius, moves_a, moves_b, motions) -> Sampled`; `PIECE_TOL`, `STEP`, `SWING_BOUND`, `MAX_POSES` | `aicad.parts.cable_path` | 1 |
| `CableSpec(name, od, cores, k_moving=None, k_fixed=None, mm2=None, g_per_m=None, flex_rated=True, shielded=False, stock=None, tolerance=None, colors=(), pins=(), life=(), life_source=None, source="")` (`.radius(moving)`, `.extra()`); `CABLES`; `cable(name)`; the sources (`IGUS_2012`, `IGUS_FIXED`, `IGUS_CF130`, `IGUS_CF5`, `IGUS_LIFE`, `LAPP_FD796`, `LAPP_UNITRONIC`, `KABELSCHLEPP_10D`, `STEPPERONLINE_LEAD`, `OZ_LEAD`, `LEAD_OD`) | `aicad.parts.cable_data` | 1 |
| `Terminal(name, allowance, rating=None, rating_source=None, pins=None, what="", source="")`; `TERMINALS`; `terminal(name)`; `PLAIN_END`; `ITEMS`; `DIGIKEY_XH`, `JST_PH_SOURCE`, `RS_MICROFIT`, `GX16_TYPICAL`, `PHOENIX_AI`, `STRIP_TYPICAL` | `aicad.parts.cable_data` | 2 |
| `Cable(spec, *, ends, via=(), slack=0.05, loop=0*mm, length=None, current=None)` (`.spec`, `.ends`, `.via`, `.slack`, `.loop`, `.length`, `.current`, `.source`, `.chains`, `.stops`, `.holders`; Task 4 `.material`, `.own_density(name)`; Task 6 `.clamps`); `CableError` (`bad-cable`); `model_cables(part)`; `end_sense(cable) -> -1 \| 1`; `declared_motions(assembly)`; `motions_of(part, top) -> (moving ids, rolling ids)`; `Plan(signs, enter, slot, radii, motions, arrive)`; `plan_of(cable, ways, brackets, slots=None) -> Plan`; Task 5 `is_exit(port)`; Task 6 `route(cable, enter)` | `aicad.parts.cables` | 1, 4, 5, 6 |
| `is_cable(part)`; `stop_way(node, port, moves=None) -> Way`; `label(node, port)`; `chain_at(node, chain, moves, decl) -> (q, rigid, built)`; `Section`, `section(...)`; `Free(index, a, b, stop_a, stop_b, way_a, way_b, radius, moving, span, pieces)` (`.length`); `Solved(cable, parts)` (`.free`, `.sections`, `.free_length`, `.chain_length`, `.pieces(free_only)`); `_PLANS`; `cable_plan(node, cable)` (once a run); `solve_cable(node, cable, moves=None, plan=None, decl=None) -> Solved`; `cable_shape(solved, free_only=False) -> (shape, tags, pipes)`; `cable_built(cable, shape, tags, key=None)`; `cable_step(built, cable)`; Task 3 `gate(built, cable)`; Task 4 `VOLUME_TOL`; Task 6 `clamp_way(node, chain, port, slot, moves=None, decl=None)` | `aicad.kernel.cables` | 1, 3, 4, 5, 6 |
| `_Pieces(built, pieces, keys)` (each piece's reading kept on the other unit, `_piece_memo`); `_shift(trsf)`; `_box_gap(ux, uy, tx, ty)`; `_Bands` with cables (`_plans`, `_signature`); `_is_cable`; `run_checks` sets `_PLANS` (Task 5: `_FACTS`) | `aicad.kernel.measure` | 1, 5 |
| `_is_cable`, `_deformable`, `_held_by`, `_sits_on`, `_cable_deform(cable, slides)`, `_owners(part)` | `aicad.kits.mech.checks` | 1 (Task 3: swings) |
| `_belt_ports(part)` reads a `Cable`'s `stops` (used ports) | `aicad.kernel.lint` | 3 |
| `NemaSpec.lead`, `nema(..., lead=)`, `Nema(..., lead=)`, `Nema23Model.lead`; `lead` ports on `Nema`, `Spindle`, `Servo`; `ChainSpec.separator`; `DragChain(separator=, clamps=)` (`.separator_t()`, `.clamps`) | `aicad.parts.data`, `.drive_data`, `.motors`, `.tools`, `.servos`, `.frame_data`, `.frame` | 2 |
| `PA_DENSITY`, `DragChain._walls()`, `DragChain.material`, `DragChain.own_density(name)`; `Cable.material`, `Cable.own_density(name)`; `VOLUME_TOL` | `aicad.parts.frame`, `.cables`, `aicad.kernel.cables` | 4 |
| `slot(d)`, `Layout(names, ods, slots, separators, offsets, used)` (`.count`, `.text()`), `layout(cables, inner_w, inner_h, separator=None)`, `fill(ods, inner_w, inner_h)`, `band(length)`, `cut(free, slack, chain, clamps, ends, loops) -> (L_cut, L)`, `loop_resistance(mm2, length_mm)`, `in_chain_band(inner_h, d)`, `life(steps, k)`; `SLACK`, `CLAMP_MAX`, `FILL_MAX`, `SEPARATE`, `FILL_TYPICAL` and the sources | `aicad.parts.cable_rules` | 5 |
| `cables_ok(machine, *, by=())`; `CableRule(machine, cable, rule, motions)`, `ChainRule(machine, chain, cables, rule)`; `RULES`, `CHAIN_RULES`; `cables_below`, `chains_of`, `waypoint_motions`, `override_of(motion)`; `Slide.at_value`, `Swing.at_value` | `aicad.parts.cable_checks`, `aicad.kits.mech.slide`, `.swing` | 5 |
| `_FACTS`; `Facts(solved, sampled, free, bound)`; `facts(node, cable, motions)`; `stop_moves(node, stop, motions)`; `pose_text(motions, keys, positions)`; `chain_cables(chain)`, `chain_layout(chain)`; `CABLE_RULES`; `measure_cable_rule(node, decl)`, `measure_chain_rule(node, decl)` (Task 5); `end_terms(cable)`, `cable_current(node, cable)`, `clamp_spans(cable, facts)`, `length_terms(cable, facts)`, `extreme_pose(decl, facts, shortest=False)`, `clamp_marks(node, cable, facts, terms)` (Task 6) | `aicad.kernel.cable_checks` | 5, 6 |
| `export_cables(result, part=None, out_dir=None, each=False) -> dict`; `cut_list(root, records, chains, warnings)`, `harness(root, records) -> dict`, `yaml_text(value)`, `COLUMNS`, `WARNINGS`; `kernel.export.out_root(result, out_dir)`, `blocked(result)` (`FORMATS` stays the geometry's: `export` hands `"cables"` on); the `export` action's `checks` (`runs_checks`) | `aicad.kernel.cable_export`, `aicad.kernel.export`, `aicad.actions`, `aicad.cli`, `aicad.mcp_server` | 7 |
| `Stage.motor_turn`; `JunctionPost`, `CableMast`, `CHAIN_SPEC`, `RUN_Y`, `SLOT_SP`, `SLOT_Z` | `examples/router/lib/stage.py`, `lib/router_parts.py` | 9 |
| `cables_text()`, `CABLE_EXAMPLE`; the `cables` help topic; `CABLES_URI` | `aicad.parts.help`, `aicad.help_pages`, `aicad.mcp_server` | 11 |

---

### Task 1: The path, the cable, and one cable on the router, timed (model: most capable)

The spec's measuring task (§5: "The plan's first task wires one cable on the router through `turns` and `cables_ok` and times it. Over the budget, it stops and reports before building the rest"). It builds what the timing needs and every later task stands on: the pure path and its sampler, the cable's data rows, the `Cable` part, the kernel's solve and body, and the cable in `turns` (one slide's stroke, a box of slides). `cables_ok`'s cost is its sampler's, timed here on the pure function; the check itself is Tasks 5 and 6.

**Files:**
- Create: `src/aicad/parts/cable_path.py`, `src/aicad/parts/cable_data.py` (the cables; Task 2 adds the terminals), `src/aicad/parts/cables.py`, `src/aicad/kernel/cables.py`.
- Modify: `src/aicad/kernel/evaluate.py` (`_belt_steps` dispatches a `Cable`), `src/aicad/kits/mech/checks.py` (a cable wherever a belt is re-solved), `src/aicad/kernel/measure.py` (`_Bands` solves a cable; `_Pieces`, `_box_gap`), `src/aicad/parts/__init__.py` (the exports), `src/aicad/diagnostics.py` (`bad-cable` in `STOPPING`), main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §4.2 (`bad-cable`, after `bad-belt`'s line: `tests/test_meta.py` reads it).
- Create: `tests/parts/test_w1_path.py`, `tests/mech/test_w1_cable_turns.py`.
- Run also: `tests/mech/test_belt.py`, `tests/mech/test_belt_motion.py`, `tests/mech/test_belt_ok.py`, `tests/mech/test_r1_belt_ports.py`, `tests/mech/test_r1_chains.py`, `tests/mech/test_r1_turns.py`, `tests/mech/test_r1_nested_slide.py`, `tests/mech/test_turns.py`, `tests/mech/test_two_axes.py`, `tests/mech/test_a1_turns.py`, `tests/mech/test_swing.py`, `tests/mech/test_slide.py`, `tests/kernel/test_chains.py`, `tests/kernel/test_rigid_sweep.py`, `tests/test_meta.py`, `tests/test_errors.py`, `tests/test_project.py` (measured while planning: all pass with this task's changes).

**Interfaces:**
- *Consumes:* `aicad.core.part.port_origin`, `export_target`; `aicad.kernel.evaluate.port_frame`; `aicad.kernel.units.rel`, `_below`; `aicad.kernel.chains.travel_of`; `aicad.parts.drive_data.Factor`; the belt paths of `kits.mech.checks` and `kernel.measure._Bands` (R1 batch 9's `port_origin` keying and `moves.rolls`).
- *Produces:* every name in the table's Task 1 rows. Later tasks rely on: `Cable.stops`, `.holders`, `.chains`, `.spec`; `CableSpec.radius(moving)`; `plan_of`'s `slots=` (Task 5 passes the layout's offsets); `solve_cable(node, cable, moves, plan, decl)`'s `Solved` with each `Free`'s `stop_a`/`stop_b` (Task 5's sampler moves them); `cable_shape(...) -> (shape, tags, pipes)`; `sample(...)`.

Decisions 1 to 12 hold the why; Measured 1 to 6 the evidence.

- [ ] **Step 1: Write the failing tests.** `tests/parts/test_w1_path.py`:

````python
"""A cable's path (W1 spec §4): a free span is the shortest arc-line-arc between two oriented points at its radius,
never shorter than the straight line between them; a chain section is the chain's own length at every pose; the
worst pose is sampled with a bound that makes the sample never short. Pure: no OpenCascade."""
import math

import numpy as np
import pytest

from aicad import mm
from aicad.parts import DragChain
from aicad.parts.cable_path import (Arc, Line, Motion, Way, chain_line, moved_span, reversed_piece, room, sample,
                                    solve, span)


def test_a_quarter_turn_off_an_end_is_an_arc_and_a_line():
    """Spec §10: an end leaving +x and a clip 35mm ahead and 200mm to its side running +y, at R35: a quarter arc and
    165mm of line, 220.0mm (the draft's filleted polyline gave 193.1, 27mm short)."""
    s = span(Way((0, 0, 0), (1, 0, 0)), Way((35, 200, 0), (0, 1, 0)), 35)
    assert [type(p) for p in s.pieces] == [Arc, Line]
    assert s.pieces[0].length == pytest.approx(35 * math.pi / 2) and s.pieces[1].length == pytest.approx(165)
    assert round(s.length, 1) == 220.0
    assert s.pieces[-1].end == pytest.approx((35, 200, 0))  # through the clip, along it
    assert s.pieces[0].end_tangent == pytest.approx((0, 1, 0)) and s.pieces[1].tangent == pytest.approx((0, 1, 0))


def test_a_u_turn_with_too_little_room_has_no_span_and_says_how_much_it_needs():
    """Spec §10: two points 60mm apart that need a U-turn at R45: none; it needs 2R, 90mm."""
    a, b = Way((0, 0, 0), (1, 0, 0)), Way((0, 60, 0), (-1, 0, 0))
    assert span(a, b, 45) is None
    assert room(a, b, 45) == 90.0
    half = span(Way((0, 0, 0), (1, 0, 0)), Way((0, 90, 0), (-1, 0, 0)), 45)  # at 2R: a half turn, drawn
    assert half.length == pytest.approx(45 * math.pi) and [type(p) for p in half.pieces] == [Arc]
    assert half.pieces[0].mid == pytest.approx((45, 45, 0)) and half.pieces[0].end == pytest.approx((0, 90, 0))


def test_a_half_turn_each_way_is_drawn_round_its_own_centres():
    """Found by the FUZZ task's path property: an end 1mm behind the other, both along +x, at R5: two half turns and
    the 1mm between (LSL, 2πR + 1); u + d = 0 says no side, the word does."""
    s = span(Way((1, 0, 0), (1, 0, 0)), Way((0, 0, 0), (1, 0, 0)), 5)
    assert s.length == pytest.approx(10 * math.pi + 1) and [type(p) for p in s.pieces] == [Arc, Line, Arc]
    assert all(np.isfinite(p.end).all() for p in s.pieces) and s.pieces[-1].end == pytest.approx((0, 0, 0))
    assert s.pieces[0].end_tangent == pytest.approx((-1, 0, 0)) and s.pieces[-1].end_tangent == pytest.approx((1, 0, 0))


def test_a_span_is_never_shorter_than_its_chord_and_is_smooth():
    rng = np.random.default_rng(1)
    for _ in range(200):
        u, v = rng.normal(size=3), rng.normal(size=3)
        q = rng.uniform(-300, 300, size=3)
        s = span(Way((0, 0, 0), tuple(u / np.linalg.norm(u))), Way(tuple(q), tuple(v / np.linalg.norm(v))), 35)
        if s is None:
            continue
        assert s.length >= np.linalg.norm(q) - 1e-6
        assert sum(p.length for p in s.pieces) == pytest.approx(s.length, abs=1e-6)
        for x, y in zip(s.pieces, s.pieces[1:]):
            assert x.end == pytest.approx(y.start, abs=1e-6) and x.end_tangent == pytest.approx(y.tangent, abs=1e-6)
        assert s.pieces[-1].end == pytest.approx(tuple(q), abs=1e-6)
        assert s.pieces[-1].end_tangent == pytest.approx(tuple(v / np.linalg.norm(v)), abs=1e-6)


def test_the_planar_words_and_the_solver_agree_in_any_plane():
    """The same quarter turn laid in a tilted plane: the same 220.0mm, through the solver's planar path."""
    c, s = math.cos(0.7), math.sin(0.7)
    turn = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    a = Way((0, 0, 0), tuple(turn @ [1, 0, 0]))
    b = Way(tuple(turn @ [35, 200, 0]), tuple(turn @ [0, 1, 0]))
    assert span(a, b, 35).length == pytest.approx(219.978, abs=1e-3)


def test_the_chain_section_is_the_chains_length_at_every_pose():
    """Spec §7, §10: a 600mm stroke on R48: igus' 300 + 195 = 495mm, 25 links, 500mm; the section through it the
    same 500mm wherever its moving end is."""
    chain = DragChain("IGUS_08_30_R48", stroke=600 * mm)
    assert chain.length.value == pytest.approx(500) and chain.links == 25
    for q in (-300, -120, 0, 150, 300):
        pieces = chain_line(chain.length.value, 48, chain.spec.outer_h.value, q, 5.0)
        assert sum(p.length for p in pieces) == pytest.approx(500)
        assert pieces[0].start == pytest.approx((0, 5, 9.65)) and pieces[-1].end == pytest.approx((q, 5, 105.65))
    back = [reversed_piece(p) for p in reversed(chain_line(500, 48, 19.3, 0))]
    assert back[0].start == pytest.approx((0, 0, 105.65)) and back[-1].end == pytest.approx((0, 0, 9.65))
    assert back[1].tangent == pytest.approx((1, 0, 0)) and back[1].end_tangent == pytest.approx((-1, 0, 0))


def test_the_worst_pose_is_sampled_at_1mm_never_short():
    """A clip moved 300mm along y past an end: 301 poses, a 0.5mm bound; the reported worst is never under a 0.1mm
    sweep's, and at most the bound over it."""
    a, b = Way((0, 0, 0), (1, 0, 0)), Way((200, 100, 0), (0, 1, 0))
    s = sample(a, b, 35, {}, {0: ("shift", (0, 1, 0))}, [Motion(-150, 150, 0)])
    assert (s.poses, s.steps, s.bound, s.broken) == (301, (1.0,), 0.5, None)
    ys = np.linspace(-150, 150, 3001)
    fine, _ = solve(np.zeros((3001, 3)), np.tile([1, 0, 0], (3001, 1)),
                    np.stack([np.full(3001, 200), 100 + ys, np.zeros(3001)], 1), np.tile([0, 1, 0], (3001, 1)), 35)
    assert np.nanmax(fine) <= s.worst <= np.nanmax(fine) + s.bound
    assert s.worst_at == (150.0,) and s.shortest == pytest.approx(219.978, abs=1e-3)


def test_two_slides_make_a_grid_and_a_bound_each():
    """Spec §4: a span on X's 300mm and Z's 80mm: 301 x 81 poses, 0.5mm a slide."""
    s = sample(Way((0, 0, 0), (0.6, 0.8, 0)), Way((150, 80, 60), (0, 0.6, 0.8)), 45, {0: ("shift", (1, 0, 0))},
               {1: ("shift", (0, 0, 1))}, [Motion(-150, 150, 0), Motion(-40, 40, 0)])
    assert (s.poses, s.bound, s.motions) == (301 * 81, 1.0, (0, 1))


def test_a_swing_is_sampled_at_the_step_that_keeps_its_bound():
    """Spec §4: (r + 2R)·Δφ/2 at most 0.5mm."""
    s = sample(Way((0, 0, 0), (1, 0, 0)), Way((100, 50, 0), (0, 1, 0)), 20, {},
               {0: ("turn", (100, 0, 0), (0, 0, 1))}, [Motion(-20, 20, 0, turn=True)])
    assert s.bound <= 0.5 and math.radians(s.steps[0]) * (50 + 40) / 2 <= 0.5 + 1e-9


def test_a_span_both_ends_of_which_move_together_is_one_length():
    a, b = Way((0, 0, 0), (1, 0, 0)), Way((35, 200, 0), (0, 1, 0))
    same = ("shift", (1, 0, 0))
    s = sample(a, b, 35, {0: same}, {0: same}, [Motion(-150, 150, 0)])
    assert s.motions == () and s.poses == 1 and round(s.worst, 1) == 220.0 and s.bound == 0.0


def test_a_pose_where_it_cant_turn_is_named():
    """The clip slides until the U-turn has under 2R: the first such pose."""
    s = sample(Way((0, 0, 0), (1, 0, 0)), Way((0, 100, 0), (-1, 0, 0)), 45, {}, {0: ("shift", (0, -1, 0))},
               [Motion(0, 30, 0)])
    assert s.broken == (11.0,)


def test_a_span_shifted_whole_is_solved_once():
    """Measured 11: a sweep re-solves a cable at every step; a span both of whose ends a step shifts alike is the
    span solved before, shifted (to 1e-9mm)."""
    a, b = Way((0, 0, 0), (1, 0, 0)), Way((35, 200, 10), (0, 1, 0))
    first = moved_span(a, b, 35)
    shifted = moved_span(Way((150, -20, 5), a.direction), Way((185, 180, 15), b.direction), 35)
    assert shifted.length == pytest.approx(first.length) == pytest.approx(span(a, b, 35).length)
    for p, q in zip(first.pieces, shifted.pieces):
        assert np.subtract(q.end, p.end) == pytest.approx((150, -20, 5), abs=1e-9)
````

  `tests/mech/test_w1_cable_turns.py` (a bench: a carriage over a 300mm stroke, an IGUS_08_20_R38 under it on its tray, a CF10_4X05C from a junction on the carriage through the chain to a clip and a box's port):

````python
"""One cable through a drag chain (W1 spec §3, §4, §5): declared once its assembly is placed, solved as free spans
(arc-line-arc at k·d) and the chain's own length, drawn as a circle swept along each piece, and re-solved by `turns`
at every step: a free span that meets a part fails there, and nothing it sits on, nor its chain, is swept against it.
The bench: a carriage over a 300mm stroke, an IGUS_08_20_R38 under it on its tray (the base), a CF10_4X05C from a
junction on the carriage into the chain's moving bracket, out of its fixed one along the base to a clip and on to a
box's terminal."""
import math

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, evaluate, mm
from aicad.kernel.faces import volume
from aicad.kits import mech
from aicad.parts import DragChain
from aicad.parts.cables import Cable

LIFT = 20 * mm  # the chain's tray's top


class Base(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(700 * mm, 200 * mm, 20 * mm)
        self.clip_frame = Datum.frame(at=(-100 * mm, 0 * mm, LIFT + 9.65 * mm), normal="-x")
        self.port("clip", self.clip_frame)


class Terminal(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 40 * mm)
        self.end_frame = Datum.frame(at=(20 * mm, 0 * mm, 9.65 * mm), normal="+x")
        self.port("end", self.end_frame)


class Carriage(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 10 * mm)
        # the junction 120mm short of the chain's moving bracket, level with it, the run going on along +x
        self.join_frame = Datum.frame(at=(-120 * mm, 0 * mm, -94.35 * mm), normal="+x")
        self.port("join", self.join_frame)


class Post(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 60 * mm)


class Bench(Assembly):
    post_y: Length = 200 * mm  # a post far off the cable; 60mm puts it across the clip-to-box span

    def build(self):
        self.base = Base()
        self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm, tray=self.base).at(0 * mm, 0 * mm, LIFT)
        self.carriage = Carriage().at(0 * mm, 0 * mm, 200 * mm)
        self.box = Terminal().at(-240 * mm, 60 * mm, LIFT)
        self.post = Post().at(-160 * mm, self.post_y, LIFT)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                chains=[self.chain])
        self.cable = Cable("CF10_4X05C", ends=(self.carriage.join, self.box.end), via=[self.chain, self.base.clip])

    def checks(self):
        yield mech.turns(self, self.slide)


@pytest.fixture(scope="module")
def bench():
    part = Bench()
    return part, evaluate(part)


def test_a_cable_is_solved_once_its_assembly_is_placed(bench):
    """Spec §4: the junction's span into the moving bracket and the fixed bracket's to the clip are rigid (k_fixed,
    5·7 = 35mm); the chain section is the chain's length, 320mm; the body is a circle of its od along it all."""
    from aicad.kernel.cables import solve_cable

    part, built = bench
    solved = solve_cable(built, part.cable)
    assert [(f.a, f.b, f.radius, f.moving) for f in solved.free] == [
        ("carriage.join", "chain.moving", 35.0, False), ("chain.fixed", "base.clip", 35.0, False),
        ("base.clip", "box.end", 35.0, False)]
    assert solved.chain_length == pytest.approx(320) and solved.sections[0].enter == "moving"
    assert solved.free[1].length == pytest.approx(100)  # out of the fixed bracket straight along -x to the clip
    body = built.children["cable"]
    total = solved.free_length + solved.chain_length
    assert volume(body.shape) == pytest.approx(math.pi * 3.5 ** 2 * total, rel=1e-6)
    assert {t.role for t in body.body.table.all_tags()} == {"span0", "span1", "span2", "chain0"}


def test_turns_re_solves_it_at_every_step(bench):
    [check] = build(Bench()).checks
    assert check.passed and "(cable, chain re-solved at every step)" in check.message, check.message


def test_a_free_span_that_meets_a_part_fails_where_it_meets_it():
    """Spec §4: swept against everything but what it sits on and its chain: a post across the clip-to-box span."""
    [check] = build(Bench(post_y=40 * mm)).checks
    assert not check.passed and "bench.cable and bench.post touch or overlap" in check.message, check.message


def test_the_chain_section_keeps_its_length_at_every_step(bench):
    """Spec §4, §10: the in-chain length is DragChain.length at every step; the junction's span rides with the
    carriage."""
    from aicad.kernel.cables import solve_cable
    from aicad.kernel.measure import _step_moves

    part, built = bench
    sweep = mech.turns(part, part.slide)
    lengths = set()
    for _, motions in sweep.steps:
        solved = solve_cable(built, part.cable, _step_moves(built, sweep, motions))
        assert solved.chain_length == pytest.approx(320)
        lengths.add(round(solved.free[0].length, 6))
    assert len(lengths) == 1


def test_a_cable_on_one_carriage_is_solved_once_and_moved(monkeypatch):
    """Spec §5: a cable whose ends one motion moves is moved whole, solved once for the stroke (the memo by its
    holders' relative translations), and a junction joins it to the chain's cable (the run goes on through it)."""
    from aicad.kernel import cables

    class Riding(Bench):
        def build(self):
            super().build()
            self.carriage_b = Carriage().at(0 * mm, 0 * mm, 260 * mm)
            self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm,
                                    carried=[self.carriage_b], chains=[self.chain])
            self.hop = Cable("CF9_4X05", ends=(self.carriage_b.join, self.carriage.join))

    calls = []
    real = cables.solve_cable
    monkeypatch.setattr(cables, "solve_cable", lambda node, cable, *a, **k: calls.append(cable.name) or
                        real(node, cable, *a, **k))
    [check] = build(Riding()).checks
    assert check.passed, check.message
    assert calls.count("hop") == 2, calls.count("hop")  # the build's, then one for every step of the stroke
````

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/parts/test_w1_path.py tests/mech/test_w1_cable_turns.py -q -p no:randomly`
Expected: FAIL at collection (`ModuleNotFoundError: No module named 'aicad.parts.cable_path'`).

- [ ] **Step 3: The path.** Create `src/aicad/parts/cable_path.py`:

````python
"""A cable's path (W1 spec §4): free spans between oriented points, each the shortest arc-line-arc at its radius,
and the in-chain section on a drag chain's neutral line. Pure Python (numpy): the kernel reads the waypoints' frames
and draws the pieces; everything here is arithmetic, so the worst pose is sampled without OpenCascade.

A free span runs from `a` (a point and the direction the cable runs there) to `b`: an arc leaving along `a`'s
direction, a straight tangent, an arc arriving along `b`'s. Each arc lies in the plane of its direction and the
tangent and turns at most 180deg. Its length is R·θ₁ + s + R·θ₂, never less than the straight line between its ends.

The tangent's direction d solves  b − a = R·tan(θ₁/2)·(u + d) + s·d + R·tan(θ₂/2)·(d + v)  (u, v the ends'
directions, θ₁ = ∠(u, d), θ₂ = ∠(d, v), s ≥ 0). In a plane it is exact: the four words LSL, RSR, LSR, RSL. Off a
plane, Newton's method on the sphere from the chord and from the four planar words of the problem laid into the plane
of u and b − a; the shortest that converges. Where none exists the span can't turn at R (`room` says how far apart
its ends must be).

The worst pose is sampled (`sample`): every slide that moves a span's ends apart at 1mm steps, its stroke's ends
included, a swing at the step that keeps the same bound; a span's length changes no faster than its ends' relative
position, so half a step per motion, added, makes the sampled worst never short of the true one.

All lengths mm, angles radians (a swing's positions degrees)."""
import functools
import math
from dataclasses import dataclass

import numpy as np

TURN_TOL = 1e-9   # rad: a planar word's turn this close to 180deg (or to 0) is taken as it
SOLVE_TOL = 1e-9  # mm (per mm of span): the span's closing error that counts as solved
COPLANAR = 1e-9   # |v·n| under this, n the normal of the plane of u and b − a: the span is planar, solved exactly
NEWTON_STEPS = 40
PIECE_TOL = 1e-6  # mm: a piece shorter than this is left out of the path


@dataclass(frozen=True)
class Way:
    """An oriented point: `point` (mm) and `direction` (a unit vector), the way the cable runs there."""

    point: tuple
    direction: tuple


@dataclass(frozen=True)
class Arc:
    """A circular arc from `start` to `end` round `centre`, through `mid`, turning `angle` (rad) at `radius`; it
    leaves `start` along `tangent` (a unit vector)."""

    start: tuple
    mid: tuple
    end: tuple
    centre: tuple
    angle: float
    radius: float
    tangent: tuple

    @property
    def length(self) -> float:
        return self.radius * self.angle

    @property
    def end_tangent(self) -> tuple:
        """The direction it arrives at `end` along."""
        side = np.subtract(self.centre, self.start) / self.radius
        t = math.cos(self.angle) * np.asarray(self.tangent) + math.sin(self.angle) * side
        return tuple(float(c) for c in t / np.linalg.norm(t))


@dataclass(frozen=True)
class Line:
    """A straight piece from `start` to `end`."""

    start: tuple
    end: tuple

    @property
    def length(self) -> float:
        return math.dist(self.start, self.end)

    @property
    def tangent(self) -> tuple:
        d = np.subtract(self.end, self.start)
        n = float(np.linalg.norm(d))
        return tuple(float(c) for c in d / n) if n > 0 else (1.0, 0.0, 0.0)

    @property
    def end_tangent(self) -> tuple:
        return self.tangent


@dataclass(frozen=True)
class Span:
    """A free span solved: `a` and `b` its ends, `radius`, `turns` its two arcs' angles (rad), `straight` its
    tangent's length and `direction` its unit direction, its `pieces` in order (an `Arc`, a `Line`, an `Arc`, each
    left out when shorter than `PIECE_TOL`)."""

    a: Way
    b: Way
    radius: float
    turns: tuple
    straight: float
    direction: tuple
    pieces: tuple

    @property
    def length(self) -> float:
        return self.radius * (self.turns[0] + self.turns[1]) + self.straight


def _unit(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.where(n > 0, n, 1.0)


def _left(u2):
    return np.stack([-u2[..., 1], u2[..., 0]], axis=-1)


def _rot(u2, a):
    c, s = np.cos(a), np.sin(a)
    return np.stack([c * u2[..., 0] - s * u2[..., 1], s * u2[..., 0] + c * u2[..., 1]], axis=-1)


def _ccw(a2, b2):
    """The angle turning left from direction a2 to b2, in [0, 2π)."""
    t = np.mod(np.arctan2(b2[..., 1], b2[..., 0]) - np.arctan2(a2[..., 1], a2[..., 0]), 2 * math.pi)
    return np.where(t > 2 * math.pi - TURN_TOL, 0.0, t)


def _words(q2, u2, v2, R):
    """The four planar words from (0, 0) along u2 to q2 along v2 at R (arrays of N): `(lengths, d2)`, (4, N) and
    (4, N, 2), nan where a word has no span with both arcs turning at most 180deg."""
    zero = np.zeros_like(q2)
    out_l, out_d = [], []
    for s1, s2 in ((1, 1), (-1, -1), (1, -1), (-1, 1)):  # L = +1 (turning left), R = -1
        c1 = zero + s1 * R[..., None] * _left(u2)
        c2 = q2 + s2 * R[..., None] * _left(v2)
        D = c2 - c1
        n = np.linalg.norm(D, axis=-1)
        if s1 == s2:  # an outer tangent: parallel to the centres' line
            ok = n > 1e-12
            d, s = _unit(D), n
        else:  # an inner tangent, crossing it
            ok = n >= 2 * R - 1e-12
            s = np.sqrt(np.maximum(n * n - 4 * R * R, 0.0))
            d = _rot(_unit(D), s1 * np.arctan2(2 * R, s))
        t1 = _ccw(u2, d) if s1 > 0 else _ccw(d, u2)
        t2 = _ccw(d, v2) if s2 > 0 else _ccw(v2, d)
        ok &= (t1 <= math.pi + TURN_TOL) & (t2 <= math.pi + TURN_TOL)
        out_l.append(np.where(ok, R * (t1 + t2) + s, np.nan))
        out_d.append(np.where(ok[..., None], d, np.nan))
    return np.array(out_l), np.array(out_d)


def _residual(w, u, v, R, d):
    """`(r, s, t1, t2)`: what is left of w once the arcs toward and from d are taken (a solution's r lies along d),
    s = r·d, and the arcs' angles."""
    t1 = np.arccos(np.clip(np.sum(u * d, axis=-1), -1.0, 1.0))
    t2 = np.arccos(np.clip(np.sum(d * v, axis=-1), -1.0, 1.0))
    k1 = R * np.tan(np.minimum(t1, math.pi - 1e-6) / 2)
    k2 = R * np.tan(np.minimum(t2, math.pi - 1e-6) / 2)
    r = w - k1[..., None] * (u + d) - k2[..., None] * (d + v)
    return r, np.sum(r * d, axis=-1), t1, t2


def _basis(d):
    """Two unit vectors square to d and to each other (arrays of N)."""
    pick = np.where(np.abs(d[..., :1]) < 0.9, np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]))
    e1 = _unit(np.cross(d, pick))
    return e1, np.cross(d, e1)


def _newton(w, u, v, R, d):
    """Newton's method on the sphere for d from the seeds `d` (N, 3): `(d, ok)`, ok where the span closes within
    `SOLVE_TOL` with s ≥ 0 and both arcs under 180deg. Its residual: the direction of what the arcs leave of w, less
    d, in two coordinates square to d."""
    h = 1e-7
    zero = np.zeros(d.shape[0])

    def gap(d0, e1, e2, a, b):
        d1 = _unit(d0 + a[..., None] * e1 + b[..., None] * e2)
        r, *_ = _residual(w, u, v, R, d1)
        g = _unit(r) - d1
        return np.stack([np.sum(g * e1, axis=-1), np.sum(g * e2, axis=-1)], axis=-1)

    for _ in range(NEWTON_STEPS):
        e1, e2 = _basis(d)
        f = gap(d, e1, e2, zero, zero)
        if np.all(np.abs(f) < 1e-13):
            break
        J = np.stack([(gap(d, e1, e2, zero + h, zero) - f) / h, (gap(d, e1, e2, zero, zero + h) - f) / h], axis=-1)
        det = J[..., 0, 0] * J[..., 1, 1] - J[..., 0, 1] * J[..., 1, 0]
        det = np.where(np.abs(det) > 1e-30, det, 1e-30)
        x = -(J[..., 1, 1] * f[..., 0] - J[..., 0, 1] * f[..., 1]) / det
        y = -(-J[..., 1, 0] * f[..., 0] + J[..., 0, 0] * f[..., 1]) / det
        step = np.stack([x, y], axis=-1)
        big = np.linalg.norm(step, axis=-1, keepdims=True)
        step = np.where(big > 0.5, step * 0.5 / np.where(big > 0, big, 1.0), step)  # at most 0.5 rad a step
        d = _unit(d + step[..., :1] * e1 + step[..., 1:] * e2)
    r, s, t1, t2 = _residual(w, u, v, R, d)
    closed = np.linalg.norm(r - s[..., None] * d, axis=-1) <= SOLVE_TOL * np.maximum(1.0, np.linalg.norm(w, axis=-1))
    return d, closed & (s >= -SOLVE_TOL) & (t1 <= math.pi - 1e-6) & (t2 <= math.pi - 1e-6)


WORDS = ((1, 1), (-1, -1), (1, -1), (-1, 1))  # each planar word's two turns: L = +1 (turning left), R = -1


def solve(P, U, Q, V, R):
    """The shortest arc-line-arc from (P, U) to (Q, V) at R for N spans at once (arrays (N, 3); R (N,) or a number):
    `(length, d)`, length (N,) nan where none exists, d (N, 3) its tangent's direction."""
    length, d, _, _ = _solve(P, U, Q, V, R)
    return length, d


def _solve(P, U, Q, V, R):
    """`solve`'s work, and the side each arc turns toward: `(length, d, side1, side2)`, side1 the unit vector from P
    to the first arc's centre (square to u), side2 from the line's end to the second's (square to d). A half turn's
    side is the word's, since u and d alone can't say it (u + d = 0)."""
    P, U, Q, V = (np.atleast_2d(np.asarray(x, dtype=float)) for x in (P, U, Q, V))
    U, V = _unit(U), _unit(V)
    R = np.broadcast_to(np.asarray(R, dtype=float), P.shape[:1]).copy()
    w = Q - P
    # the plane through P holding u and w (u and v when w lies along u; any plane holding u when v does too)
    n = np.cross(U, w)
    weak = np.linalg.norm(n, axis=-1) < 1e-9 * np.maximum(1.0, np.linalg.norm(w, axis=-1))
    n = np.where(weak[..., None], np.cross(U, V), n)
    weak = np.linalg.norm(n, axis=-1) < 1e-12
    n = _unit(np.where(weak[..., None], _basis(U)[0], n))
    e2 = np.cross(n, U)
    q2 = np.stack([np.sum(w * U, axis=-1), np.sum(w * e2, axis=-1)], axis=-1)
    v2 = _unit(np.stack([np.sum(V * U, axis=-1), np.sum(V * e2, axis=-1)], axis=-1))
    u2 = np.broadcast_to(np.array([1.0, 0.0]), q2.shape)
    lengths, d2s = _words(q2, u2, v2, R)
    flat = np.abs(np.sum(V * n, axis=-1)) < COPLANAR
    best_l, best_d = np.full(P.shape[0], np.nan), np.full(P.shape, np.nan)
    best_s = np.zeros((P.shape[0], 2))
    for k in range(4):  # in a plane the words are exact
        d3 = d2s[k][..., :1] * U + d2s[k][..., 1:] * e2
        better = flat & ~np.isnan(lengths[k]) & ~(lengths[k] >= best_l)
        best_l = np.where(better, lengths[k], best_l)
        best_d = np.where(better[..., None], d3, best_d)
        best_s = np.where(better[..., None], np.array(WORDS[k], dtype=float), best_s)
    idx = np.nonzero(~flat)[0]
    if len(idx):
        w_, u_, v_, R_ = w[idx], U[idx], V[idx], R[idx]
        seeds = [_unit(w_)]
        for k in range(4):
            d3 = d2s[k][idx][..., :1] * u_ + d2s[k][idx][..., 1:] * e2[idx]
            seeds.append(np.where(np.isnan(d3), _unit(w_), d3))
        sub_l, sub_d = np.full(len(idx), np.nan), np.full((len(idx), 3), np.nan)
        for seed in seeds:
            d, ok = _newton(w_, u_, v_, R_, seed)
            _, s, t1, t2 = _residual(w_, u_, v_, R_, d)
            length = R_ * (t1 + t2) + s
            better = ok & ~(length >= sub_l - 1e-9)
            sub_l = np.where(better, length, sub_l)
            sub_d = np.where(better[..., None], d, sub_d)
        best_l[idx], best_d[idx] = sub_l, sub_d
    # in a plane, each arc's centre is left of its tangent (n × t) for an L, right for an R; off it, toward d (from
    # u) and toward v (from d), each arc under 180deg there; a turn of 0 takes any square side (it is no piece)
    side1 = np.where(flat[..., None], best_s[..., :1] * np.cross(n, U), best_d - np.sum(best_d * U, axis=-1,
                                                                                         keepdims=True) * U)
    side2 = np.where(flat[..., None], best_s[..., 1:] * np.cross(n, best_d), V - np.sum(V * best_d, axis=-1,
                                                                                         keepdims=True) * best_d)
    side1 = np.where(np.linalg.norm(side1, axis=-1, keepdims=True) > 1e-12, side1, _basis(U)[0])
    side2 = np.where(np.linalg.norm(side2, axis=-1, keepdims=True) > 1e-12, side2, _basis(U)[0])
    return best_l, best_d, _unit(side1), _unit(side2)


def _floats(v) -> tuple:
    return tuple(float(c) for c in v)


def _arc(start, tangent, side, angle, R) -> Arc:
    """The arc leaving `start` along `tangent`, turning `angle` round the centre at R along `side` (a unit vector
    square to `tangent`)."""
    t, side = np.asarray(tangent, dtype=float), np.asarray(side, dtype=float)
    centre = np.asarray(start, dtype=float) + R * side

    def at(a):
        return _floats(centre - R * math.cos(a) * side + R * math.sin(a) * t)

    return Arc(_floats(start), at(angle / 2), at(angle), _floats(centre), angle, R, _floats(t))


def span(a: Way, b: Way, radius: float) -> Span | None:
    """The free span from `a` to `b` at `radius`, its pieces in order; None when none turns at it. Drawn forward from
    `a`, each arc round its own centre (a half turn too), the line between."""
    length, d, side1, side2 = _solve([a.point], [a.direction], [b.point], [b.direction], radius)
    if np.isnan(length[0]):
        return None
    d = d[0]
    u = np.asarray(a.direction, dtype=float) / np.linalg.norm(a.direction)
    v = np.asarray(b.direction, dtype=float) / np.linalg.norm(b.direction)
    t1 = math.acos(max(-1.0, min(1.0, float(np.dot(u, d)))))
    t2 = math.acos(max(-1.0, min(1.0, float(np.dot(d, v)))))
    s = max(float(length[0]) - radius * (t1 + t2), 0.0)
    pieces, here = [], np.asarray(a.point, dtype=float)
    if radius * t1 > PIECE_TOL:
        pieces.append(_arc(here, u, side1[0], t1, radius))
        here = np.asarray(pieces[-1].end)
    there = here + s * d
    if s > PIECE_TOL:
        pieces.append(Line(_floats(here), _floats(there)))
    if radius * t2 > PIECE_TOL:
        pieces.append(_arc(there, d, side2[0], t2, radius))
    return Span(a, b, radius, (t1, t2), s, _floats(d), tuple(pieces))


@functools.lru_cache(maxsize=8192)
def _span_from_origin(rel: tuple, u: tuple, v: tuple, radius: float) -> Span | None:
    return span(Way((0.0, 0.0, 0.0), u), Way(rel, v), radius)


def moved_span(a: Way, b: Way, radius: float) -> Span | None:
    """`span(a, b, radius)`, solved once for `b`'s place relative to `a` and the two directions (rounded to 1e-9mm and
    1e-12) and moved to `a`: a sweep re-solves a cable at every step, and a span whose two ends a step shifts alike
    (both on one carriage, or both still) is then the same span shifted (Measured 11)."""
    rel = tuple(round(q - p, 9) + 0.0 for p, q in zip(a.point, b.point))
    found = _span_from_origin(rel, tuple(round(c, 12) + 0.0 for c in a.direction),
                              tuple(round(c, 12) + 0.0 for c in b.direction), radius)
    if found is None:
        return None
    shift = np.asarray(a.point, dtype=float)

    def move(p):
        return _floats(np.add(p, shift))

    return Span(a, b, radius, found.turns, found.straight, found.direction,
                tuple(moved_piece(p, move) for p in found.pieces))


def room(a: Way, b: Way, radius: float, reach: float = 4.0) -> float | None:
    """How far apart `a` and `b` must be, along the line from `a` to `b` with their directions kept, for a span at
    `radius` (the least at which one exists, to 0.5mm); None when no distance up to |ab| + `reach`·radius gives one
    (a port must turn instead)."""
    P, Q = np.asarray(a.point, dtype=float), np.asarray(b.point, dtype=float)
    gap = float(np.linalg.norm(Q - P))
    bearing = (Q - P) / gap if gap > 0 else np.asarray(a.direction, dtype=float)
    ds = np.arange(math.ceil(gap * 2) / 2, gap + reach * radius + 0.5, 0.5)
    if not len(ds):
        return None
    n = len(ds)
    lengths, _ = solve(np.broadcast_to(P, (n, 3)), np.broadcast_to(a.direction, (n, 3)), P + ds[:, None] * bearing,
                       np.broadcast_to(b.direction, (n, 3)), radius)
    ok = np.nonzero(~np.isnan(lengths))[0]
    return None if not len(ok) else float(ds[ok[0]])


# --- the chain section ------------------------------------------------------------------------------------------------

def chain_line(length: float, r: float, h: float, q: float, y: float = 0.0) -> tuple:
    """The in-chain section on a drag chain's neutral line, in the chain's own frame (`aicad.parts.DragChain`: its
    fixed end at the origin, its runs along +x, its lower run on z = 0): from the fixed bracket (0, y, h/2) along the
    lower run to the bend b = (L − π·r + q)/2, round the half ring of radius r, back along the upper run to the moving
    bracket (q, y, 2r + h/2); `y` the cable's slot across the width. Its length is `length` at every q."""
    b = (length - math.pi * r + q) / 2
    low, top = h / 2, h / 2 + 2 * r
    pieces = []
    if b > PIECE_TOL:
        pieces.append(Line((0.0, y, low), (b, y, low)))
    pieces.append(Arc((b, y, low), (b + r, y, low + r), (b, y, top), (b, y, low + r), math.pi, r, (1.0, 0.0, 0.0)))
    if b - q > PIECE_TOL:
        pieces.append(Line((b, y, top), (q, y, top)))
    return tuple(pieces)


def reversed_piece(piece):
    """`piece` run the other way."""
    if isinstance(piece, Line):
        return Line(piece.end, piece.start)
    return Arc(piece.end, piece.mid, piece.start, piece.centre, piece.angle, piece.radius,
               tuple(-c for c in piece.end_tangent))


def moved_piece(piece, move):
    """`piece` with its points mapped by `move` (a rigid motion, as a function of a point)."""
    if isinstance(piece, Line):
        return Line(move(piece.start), move(piece.end))
    t = np.subtract(move(tuple(np.add(piece.start, piece.tangent))), move(piece.start))
    return Arc(move(piece.start), move(piece.mid), move(piece.end), move(piece.centre), piece.angle, piece.radius,
               _floats(t / np.linalg.norm(t)))


# --- the worst pose, sampled with a bound -----------------------------------------------------------------------------

STEP = 1.0  # mm: a slide's sampling step (fitted to its stroke, both ends sampled)
SWING_BOUND = 0.5  # mm: a swing's step keeps its bound at this, as a slide's 1mm step does
MAX_POSES = 100_000  # past this every motion's step widens together; the bound grows with it and is reported
CHUNK = 20_000  # poses solved at once


@dataclass(frozen=True)
class Motion:
    """A motion as the sampler reads it: `lo`, `hi`, `at` (its range and where it is built: mm along a slide, deg of
    a swing), `turn` (a swing)."""

    lo: float
    hi: float
    at: float
    turn: bool = False


@dataclass(frozen=True)
class Sampled:
    """A free span sampled over the motions that move its ends apart (`motions`, their indices): `worst` its longest
    sampled length plus `bound`, at `worst_at` (a position per motion, in `motions`' order), `shortest` its shortest
    at `shortest_at`, `poses` how many were solved, `steps` each motion's step, `broken` the first pose at which it
    can't turn at its radius (None: none)."""

    motions: tuple
    worst: float
    worst_at: tuple
    shortest: float
    shortest_at: tuple
    bound: float
    poses: int
    steps: tuple
    broken: tuple | None


def _rotate(points, dirs, origin, axis, degrees):
    """Points and directions (N, 3) turned about the line through `origin` along `axis` by `degrees` (N,)."""
    k = np.asarray(axis, dtype=float)
    k = k / np.linalg.norm(k)
    t = np.radians(degrees)[:, None]
    c, s = np.cos(t), np.sin(t)

    def turn(v):
        return v * c + np.cross(k, v) * s + k * (v @ k)[:, None] * (1 - c)

    o = np.asarray(origin, dtype=float)
    return turn(points - o) + o, turn(dirs)


def _place(way: Way, moves: dict, keys, ats, grid):
    """`way` at each pose of `grid` (N, m: a position per sampled motion, `keys` their indices, `ats` where each is
    built): its turns first, then its shifts (as `aicad.checks.combine` moves a unit)."""
    n = grid.shape[0]
    p = np.broadcast_to(np.asarray(way.point, dtype=float), (n, 3)).copy()
    d = np.broadcast_to(np.asarray(way.direction, dtype=float), (n, 3)).copy()
    for j, k in enumerate(keys):
        move = moves.get(k)
        if move is not None and move[0] == "turn":
            p, d = _rotate(p, d, move[1], move[2], grid[:, j] - ats[j])
    for j, k in enumerate(keys):
        move = moves.get(k)
        if move is not None and move[0] == "shift":
            p = p + np.outer(grid[:, j] - ats[j], np.asarray(move[1], dtype=float))
    return p, d


def _relative(moves_a: dict, moves_b: dict, k) -> float:
    """How fast motion `k` (a slide) moves the two ends apart, mm per mm."""
    va = np.asarray(moves_a[k][1] if k in moves_a else (0.0, 0.0, 0.0), dtype=float)
    vb = np.asarray(moves_b[k][1] if k in moves_b else (0.0, 0.0, 0.0), dtype=float)
    return float(np.linalg.norm(va - vb))


def sample(a: Way, b: Way, radius: float, moves_a: dict, moves_b: dict, motions: list) -> Sampled:
    """The free span from `a` to `b` at `radius` over every pose of the motions that move its ends apart. `moves_a`,
    `moves_b`: motion index -> ("shift", world vector per mm) or ("turn", axis origin, axis direction), per degree;
    `motions`: each index's `Motion`. A slide is sampled at `STEP` (its stroke's ends included), a swing at the step
    that keeps its bound `SWING_BOUND`, (r + 2R)·Δφ/2, r its moved end's farthest from the axis. The bound is half a
    step's change of the ends' relative position on each sampled motion, added: the true worst is never above
    `worst`, and at most `bound` under it."""
    keys = tuple(k for k in range(len(motions)) if moves_a.get(k) != moves_b.get(k))
    if not keys:
        found = span(a, b, radius)
        length = math.nan if found is None else found.length
        return Sampled((), length, (), length, (), 0.0, 1, (), None if found is not None else ())
    counts, steps, rates = [], [], []
    for k in keys:
        m = motions[k]
        if m.turn:
            r = 0.0
            for way, moves in ((a, moves_a), (b, moves_b)):
                move = moves.get(k)
                if move is not None and move[0] == "turn":
                    o, ax = np.asarray(move[1], dtype=float), np.asarray(move[2], dtype=float)
                    ax = ax / np.linalg.norm(ax)
                    rel = np.asarray(way.point, dtype=float) - o
                    r = max(r, float(np.linalg.norm(rel - (rel @ ax) * ax)))
            rate = math.radians(1.0) * (r + 2 * radius)  # mm of length per degree, at most
            step = 2 * SWING_BOUND / rate
        else:
            rate = _relative(moves_a, moves_b, k)
            step = STEP / max(rate, 1e-12)
        counts.append(max(1, math.ceil((m.hi - m.lo) / step - 1e-9)) + 1)
        steps.append(step)
        rates.append(rate)
    while math.prod(counts) > MAX_POSES:
        counts = [max(2, math.ceil(c / 2)) for c in counts]
    spacing = [(motions[k].hi - motions[k].lo) / (n - 1) for k, n in zip(keys, counts)]
    bound = sum(h / 2 * rate for h, rate in zip(spacing, rates))
    axes = [np.linspace(motions[k].lo, motions[k].hi, n) for k, n in zip(keys, counts)]
    grid = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, len(keys))
    ats = [motions[k].at for k in keys]
    lengths = np.empty(grid.shape[0])
    for i in range(0, grid.shape[0], CHUNK):
        g = grid[i:i + CHUNK]
        pa, da = _place(a, moves_a, keys, ats, g)
        pb, db = _place(b, moves_b, keys, ats, g)
        lengths[i:i + CHUNK], _ = solve(pa, da, pb, db, radius)
    bad = np.nonzero(np.isnan(lengths))[0]
    broken = None if not len(bad) else _floats(grid[bad[0]])
    if len(bad) == len(lengths):
        return Sampled(keys, math.nan, (), math.nan, (), bound, len(lengths), tuple(spacing), broken)
    hi, lo = int(np.nanargmax(lengths)), int(np.nanargmin(lengths))
    return Sampled(keys, float(lengths[hi]) + bound, _floats(grid[hi]), float(lengths[lo]), _floats(grid[lo]), bound,
                   len(lengths), tuple(spacing), broken)
````

- [ ] **Step 4: The cables' data.** Create `src/aicad/parts/cable_data.py` (each row the research's table: `cable_data.md` §1 and §3, the report's table; CF130.UL at the 2012 values; `k_fixed` 5·d for igus, the conservative end of its 3 to 5·d, 4·d for LAPP; the leads' od and k labelled, Decision 15):

````python
"""Cables (W1 spec §1): chain-rated cables (igus chainflex CF9, CF10, CF130.UL, CF5; LAPP's FD range) and the
stepper motors' stock leads, each value with its source. A `CableSpec` of your own takes your cable's datasheet; a cable with none is
`CableSpec(..., flex_rated=False)` at 10·d (aicad's choice: Kabelschlepp's figure for standard continuous-flex cable).

The numbers come from docs/superpowers/research/reports/Cable runs through drag chains.md and its notes
(cable_data.md, chain_fill_rules.md, harness_length_methods.md), retrieved 2026-10-13.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.core.units import Quantity, mm, mm2, require, value_text
from aicad.errors import caller_source
from aicad.parts.data import PartError, _BoughtIn, _refuse
from aicad.parts.drive_data import Factor

# --- sources --------------------------------------------------------------------------------------------------------

_IGUS_2012 = "https://static.chipdip.ru/lib/505/DOC027505847.pdf"
IGUS_2012 = Source("igus chainflex catalogue 2012-06 (mirror)", "CF9 and CF10 delivery programmes: maximum outer "
                   "diameter, weight; e-chain bend radius 5 x d", "maker", url=_IGUS_2012,
                   note="igus calls its diameters maxima (not its weights); values drift up to 0.5mm between "
                        "editions: the larger is kept")
IGUS_FIXED = Source("igus chainflex catalogue 2012-06 (mirror)", "fixed-installation bend radius: CF9, CF10 3 x d; "
                    "CF5 4 x d; CF130.UL 5 x d", "maker", url=_IGUS_2012,
                    note="W1 takes 5 x d, the conservative end of igus' 3 to 5 x d, for every igus row")
IGUS_CF130 = Source("igus CF130.UL datasheet (2014, mirror) and catalogue 2012", "4G0,5: 6.5mm, 60g/m (2012); e-chain "
                    "7.5 x d at 5 million double strokes (+15/+60 °C, travel under 10m)", "maker",
                    url="https://static.chipdip.ru/lib/158/DOC011158721.pdf",
                    note="the 2014 datasheet's 6.0mm and 48g/m were not verified: the 2012 values, the larger, are kept")
IGUS_CF5 = Source("igus CF5 datasheet (2015, mirror)", "4G0,75: 7.0mm, 68g/m; e-chain 6.8 x d at 5 million double "
                  "strokes, 7.8 x d at 7.5 million, 8.8 x d at 10 million (+15/+60 °C, travel under 10m)", "maker",
                  url="https://static.chipdip.ru/lib/237/DOC028237898.pdf")
IGUS_LIFE = Source("igus chainflex guarantee", "36 months or 10 million double strokes, whichever comes first; the "
                   "base factor 5 million double strokes at room temperature under 10m of travel", "maker",
                   url="https://www.igus.co.uk/info/chainflex-guarantee")
LAPP_FD796 = Source("LAPP e-shop, ÖLFLEX SERVO FD 796 CP 4G1.5 (0027950)", "9.1mm; continuous flexing 7.5 x d, fixed "
                    "4 x d; up to 10 million bending cycles", "maker",
                    url="https://e.lapp.com/apac/p/servo-and-motor-cables/oelflex-servo-fd-796-cp-4g1-5-0027950",
                    note="unchecked: not in the research's fact-check round; no weight published")
LAPP_UNITRONIC = Source("stex24, LAPP UNITRONIC FD CP (TP) plus A 2x2x0.25 (0034806)", "6.6mm; flexing 7.5 x d, fixed "
                        "4 x d; up to 5 million cycles", "public",
                        url="https://stex24.com/11139508-lapp-unitronic-fd-cptpplus-a-2x2x0.25-mmqm-awg24-ad-6.6-mm-"
                            "105633",
                        note="unchecked: a reseller's page, not in the fact-check round; no weight published")
KABELSCHLEPP_10D = Source("Tsubaki Kabelschlepp technical handbook", "p. 2.08: standard continuous-flex cable, 10 x d "
                          "where the maker gives none", "typical",
                          url="https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-"
                              "canada.pdf",
                          note="aicad's choice for a cable with no datasheet (Kabelschlepp gives no figure for "
                               "non-flex cable and says to avoid it)")
STEPPERONLINE_LEAD = Source("StepperOnline 17HS19-2004S1 drawing (A0842 rev 0, 2025, via Maritex)", "lead 1000 ± "
                            "15mm, a Harwin 2.54mm 4-pin housing; pins 1 A+ black, 2 A- green, 3 B+ red, 4 B- blue",
                            "maker", url="https://static.maritex.eu/file/display/5sXxpHH1SP-JwnhJEZ0lhfX-xdYKZRi3/"
                                         "17HS19-2004S1_Full_Datasheet.pdf")
OZ_LEAD = Source("Oz Robotics, NEMA 23 23HS22-2804S (a reseller copy of StepperOnline's specs)", "lead wire length "
                 "300mm", "public", url="https://ozrobotics.com/shop/nema-23-bipolar-1-8deg-1-26nm-and-2-8a-with-4-wires/",
                 note="its tolerance is unpublished: none is taken off it")
LEAD_OD = Source("a stepper motor's stock lead's outside", "4mm: four UL1007 cores side by side", "typical",
                 note="assumed: no maker publishes a stock lead's bundle; it draws the lead and sets its 10 x d turn, "
                      "nothing else")


@dataclass(frozen=True, repr=False)
class CableSpec(_BoughtIn):
    """A cable: `od` its outer diameter (the maker's maximum), `cores`, `k_moving` and `k_fixed` its least bend
    radius in a moving chain and laid still, as multiples of `od` (`Factor`s; a plain number of your own's is
    labelled given), `mm2` each core's section (None: unpublished), `g_per_m` its weight (None: unpublished, no mass),
    `flex_rated` (rated for a moving chain), `shielded`; a stock lead's `stock` length and `tolerance` (None:
    unpublished), its `colors` and `pins` where sourced; `life` ((k, double strokes), ...) the maker's guaranteed life
    at each bend factor, lowest first, and its `life_source`; `source` your own's text. A cable with no datasheet is `flex_rated=False`
    with no k: 10·d both (Kabelschlepp's standard continuous-flex figure, aicad's choice)."""

    kind: ClassVar[str] = "cable"
    aliases: ClassVar[tuple[str, ...]] = ("cable", "wire", "lead", "chainflex")

    name: str
    od: Quantity
    cores: int
    k_moving: Factor | float | None = None
    k_fixed: Factor | float | None = None
    mm2: Quantity | None = None
    g_per_m: Quantity | None = None
    flex_rated: bool = True
    shielded: bool = False
    stock: Quantity | None = None
    tolerance: Quantity | None = None
    colors: tuple = ()
    pins: tuple = ()
    life: tuple = ()
    life_source: Source | None = None
    source: str = field(default="", compare=False)

    def __post_init__(self):
        source = caller_source()
        od = require(self.od, "length", f"CableSpec {self.name} od", source)
        if not (math.isfinite(od.value) and 0 < od.value < 1000):
            raise PartError(f"CableSpec {self.name}: od is its outer diameter, a length over 0 (od=6*mm), got {od}",
                            source=source)
        if isinstance(self.cores, bool) or not isinstance(self.cores, int) or self.cores < 1:
            raise PartError(f"CableSpec {self.name}: cores is how many conductors it has, a whole number (cores=4), "
                            f"got {value_text(self.cores)}", source=source)
        for what in ("k_moving", "k_fixed"):
            k = getattr(self, what)
            if k is None and not self.flex_rated:
                object.__setattr__(self, what, Factor(10.0, KABELSCHLEPP_10D))
                continue
            if k is None:
                raise PartError(f"CableSpec {self.name}: give {what}= from its datasheet (its least bend radius as a "
                                f"multiple of its od: CF9 5, LAPP FD 7.5), or flex_rated=False for a cable with none "
                                f"(10 x d, aicad's choice)", source=source)
            value = k.value if isinstance(k, Factor) else k
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not (math.isfinite(value) and value > 0):
                raise PartError(f"CableSpec {self.name}: {what} is a multiple of its od, a number over 0 ({what}=7.5), "
                                f"got {value_text(value)}", source=source)
            if not isinstance(k, Factor):  # your own: labelled given, its source your text
                object.__setattr__(self, what, Factor(float(value), Source(
                    self.source or "your own cable (no source given)", f"{what} {value:g} x d", "typical",
                    note="given with CableSpec(...)")))

    @property
    def part(self) -> str:
        return f'Cable("{self.name}", ends=(..., ...), via=[...])'

    def radius(self, moving: bool) -> float:
        """Its least bend radius (mm): k_moving·od on a span that flexes (in a chain, across motions), else
        k_fixed·od."""
        return (self.k_moving if moving else self.k_fixed).value * self.od.value

    def extra(self) -> dict:
        out = {"cores": self.cores, "k_moving": f"{self.k_moving.value:g} x d ({self.k_moving.source.title})",
               "k_fixed": f"{self.k_fixed.value:g} x d ({self.k_fixed.source.title})",
               "needs": f"R{self.radius(True):g} in a chain", "flex_rated": self.flex_rated,
               "shielded": self.shielded}
        if self.g_per_m is None:
            out["weight"] = "unpublished: no mass"
        if self.mm2 is None:
            out["section"] = "unpublished"
        if self.colors:
            out["colors"] = ", ".join(self.colors)
        if self.pins:
            out["pins"] = ", ".join(self.pins)
        return out


def _cable(name, od, cores, mm2_, g_m, k, src, *, od_src=None, k_src=None, k_fixed=None, fixed_src=IGUS_FIXED,
           flex=True, shielded=False, life=(), life_src=None, stock=None, tolerance=None, stock_src=None, colors=(),
           pins=()) -> CableSpec:
    return CableSpec(name, sourced(od * mm, od_src or src), cores, Factor(k, k_src or src),
                     Factor(5.0 if k_fixed is None else k_fixed, fixed_src),
                     None if mm2_ is None else sourced(mm2_ * mm2, src),
                     None if g_m is None else sourced(Quantity(g_m, "linear density"), src), flex, shielded,
                     None if stock is None else sourced(stock * mm, stock_src),
                     None if tolerance is None else sourced(tolerance * mm, stock_src), colors, pins, life, life_src)


_BASE = ((5.0, 5_000_000),)  # igus' base factor: 5 million double strokes at 5·d (IGUS_LIFE)
CABLES = {c.name: c for c in (
    _cable("CF9_3X014", 4.0, 3, 0.14, 15, 5.0, IGUS_2012, life=_BASE, life_src=IGUS_LIFE),
    _cable("CF9_INI_4X034", 5.0, 4, 0.34, 31, 5.0, IGUS_2012, life=_BASE, life_src=IGUS_LIFE),
    _cable("CF9_4X05", 5.5, 4, 0.5, 36, 5.0, IGUS_2012, life=_BASE, life_src=IGUS_LIFE),
    _cable("CF10_4X025C", 6.5, 4, 0.25, 52, 5.0, IGUS_2012, shielded=True, life=_BASE, life_src=IGUS_LIFE),
    _cable("CF10_4X05C", 7.0, 4, 0.5, 68, 5.0, IGUS_2012, shielded=True, life=_BASE, life_src=IGUS_LIFE),
    _cable("CF130UL_4G05", 6.5, 4, 0.5, 60, 7.5, IGUS_CF130,
           life=((7.5, 5_000_000), (8.5, 7_500_000), (9.5, 10_000_000)), life_src=IGUS_CF130),
    _cable("CF5_4G075", 7.0, 4, 0.75, 68, 6.8, IGUS_CF5,
           life=((6.8, 5_000_000), (7.8, 7_500_000), (8.8, 10_000_000)), life_src=IGUS_CF5),
    _cable("CF10_4G15C", 9.0, 4, 1.5, 144, 5.0, IGUS_2012, shielded=True, life=_BASE, life_src=IGUS_LIFE),
    _cable("LAPP_SERVO_FD796CP_4G15", 9.1, 4, 1.5, None, 7.5, LAPP_FD796, k_fixed=4.0, fixed_src=LAPP_FD796,
           shielded=True, life=((7.5, 10_000_000),), life_src=LAPP_FD796),
    _cable("LAPP_UNITRONIC_FDCP_2X2X025", 6.6, 4, 0.25, None, 7.5, LAPP_UNITRONIC, k_fixed=4.0,
           fixed_src=LAPP_UNITRONIC, shielded=True, life=((7.5, 5_000_000),), life_src=LAPP_UNITRONIC),
    _cable("LEAD_17HS19", 4.0, 4, None, None, 10.0, STEPPERONLINE_LEAD, od_src=LEAD_OD, k_src=KABELSCHLEPP_10D,
           k_fixed=10.0, fixed_src=KABELSCHLEPP_10D, flex=False, stock=1000, tolerance=15,
           stock_src=STEPPERONLINE_LEAD, colors=("BK", "GN", "RD", "BU"), pins=("A+", "A-", "B+", "B-")),
    _cable("LEAD_23HS22", 4.0, 4, None, None, 10.0, OZ_LEAD, od_src=LEAD_OD, k_src=KABELSCHLEPP_10D, k_fixed=10.0,
           fixed_src=KABELSCHLEPP_10D, flex=False, stock=300, stock_src=OZ_LEAD),
)}


def cable(name: str = "CF10_4X05C") -> CableSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in CABLES:
        _refuse("Cable", name, ", ".join(CABLES) + " (aicad catalog cable)",
                'CableSpec(name="MY_CABLE", od=6*mm, cores=4, k_moving=7.5, k_fixed=4, source="its datasheet") '
                "(flex_rated=False at 10 x d for a cable with no datasheet)")
    return CABLES[key]


globals().update(CABLES)
__all__ = ["CABLES", "CableSpec", "cable", *CABLES]
````

- [ ] **Step 5: The part.** Create `src/aicad/parts/cables.py`:

````python
"""Cables (W1 spec §3): `Cable(spec, ends=(a, b), via=[...])`, declared as a belt is, never drawn: the kernel solves its
path at every pose once its assembly has placed its other children (`aicad.kernel.cables`) and builds its body, a
circle of its od swept along the path. Pure Python.

    self.z_cable = Cable("CF10_4X05C", ends=(self.x.plate.z_join, self.tray.z_motor),
                         via=[self.x.chain, self.left.clip_a])

`ends` are two frame ports: the cable leaves each along its n (a junction, a port one cable ends at and another
starts at, joins the two: the run goes on through it along its n). `via` lists, in order from `ends[0]`, the clips it
is tied to (frame ports, n the way it runs through them: it passes along n or −n, whichever turns less as built) and
the drag chains it rides (`aicad.parts.DragChain`: entered by the bracket nearer the stop before it)."""
import math
from dataclasses import dataclass

from aicad.core.part import Part, Port, export_target, port_origin
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import AicadError, caller_source

FRAME_KINDS = ("frame",)


class CableError(AicadError):
    """A cable that cannot be declared or solved (W1 spec §3): an end or a clip that is not a frame port, a via that
    is neither a port nor a drag chain, a waypoint behind an unexported child, a stock lead through a chain, a
    junction two cables both start or both end at; at the cable's line, naming the fix."""

    code = "bad-cable"


def _frame_port(port, what: str, source) -> Port:
    if isinstance(port, Port) and port.kind in FRAME_KINDS:
        return port
    got = f"{port} (a {port.kind} port)" if isinstance(port, Port) else value_text(port)
    raise CableError(f"a cable's {what} is a frame port, with the direction the cable runs there: a Datum.point has "
                     f"none, a Datum.frame does (self.port(\"clip\", Datum.frame(at=..., normal=\"+x\")), n the way "
                     f"the cable runs); got {got}", source=source)


def _spec(spec, source):
    from aicad.parts.cable_data import CABLES, CableSpec

    if isinstance(spec, CableSpec):
        return spec
    key = spec.strip().upper() if isinstance(spec, str) else None
    if key not in CABLES:
        raise CableError(f"Cable {value_text(spec)}: aicad.parts has {', '.join(CABLES)} (aicad catalog cable); a cable "
                         f"of your own is CableSpec(name=..., od=6*mm, cores=4, k_moving=7.5, k_fixed=4, "
                         f"source=\"its datasheet\"), or flex_rated=False at 10 x d for one with none", source=source)
    return CABLES[key]


class Cable(Part):
    """`Cable(spec, *, ends, via=(), slack=0.05, loop=0*mm, length=None, current=None)` (W1 spec §3): a cable
    `spec` (a catalogue name, `aicad catalog cable`, or a `CableSpec`) from `ends[0]` to `ends[1]` (frame ports: it
    leaves each along its n; a port's `hardware=` is the terminal there) through `via` in order (frame ports it is
    clipped to, n the way it runs; `DragChain`s it rides). `slack` the share added to its free spans (Solid Edge's
    5%), `loop` a service loop's length, `length` a length it is already cut to (a stock lead's is its spec's),
    `current` the amps through it where no motor at its ends gives them. A child part (`process = "none"`); its body
    is the kernel's, at every pose. Errors are `bad-cable`, at this line."""

    process = "none"
    solved_by_owner = True  # the kernel builds its body after its assembly's placements (`kernel.cables.cable_step`)

    def __init__(self, spec, *, ends, via=(), slack=0.05, loop=0 * mm, length=None, current=None):
        from aicad.parts.frame import DragChain

        source = caller_source()
        super().__init__()
        spec = _spec(spec, source)
        if not isinstance(ends, (list, tuple)) or len(ends) != 2:
            raise CableError(f"ends is (a, b): the two frame ports the cable runs between, got {value_text(ends)}",
                             source=source)
        ends = tuple(_frame_port(p, f"end {i}", source) for i, p in enumerate(ends))
        made, seen = [], set()
        for item in (via if isinstance(via, (list, tuple)) else (via,)):
            target = export_target(item)
            if isinstance(target, DragChain):
                if id(target) in seen:
                    raise CableError(f"{item} is in via twice: a cable rides a chain once, from one bracket to the "
                                     f"other", source=source)
                seen.add(id(target))
                made.append(target)
            elif isinstance(item, Port):
                made.append(_frame_port(item, "clip", source))
            else:
                raise CableError(f"via lists the clips (frame ports) and drag chains (DragChain) the cable passes, in "
                                 f"order from ends[0]; got {value_text(item)}", source=source)
        if spec.stock is not None and seen:
            raise CableError(f"{spec.name} is not chain-rated ({spec.stock.source.title}: a plain lead): end it at a "
                             f"port on the carriage before the chain's moving bracket (a terminal, hardware=JST_XH), "
                             f"and run a chain cable (CF10_4X05C) from there through the chain: two Cables",
                             source=source)
        if not isinstance(slack, (int, float)) or isinstance(slack, bool) or not 0 <= slack < 1:
            raise CableError(f"slack is the share added to the free spans, 0 to under 1 (0.05: 5%), got "
                             f"{value_text(slack)}", source=source)
        loop = require(loop, "length", "Cable loop", source)
        if not (math.isfinite(loop.value) and loop.value >= 0):
            raise CableError(f"loop is a service loop's length, 0mm or more, got {loop}", source=source)
        if length is not None:
            length = require(length, "length", "Cable length", source)
            if not (math.isfinite(length.value) and length.value > 0):
                raise CableError(f"length is the length it is cut to, over 0mm, got {length}", source=source)
        if current is not None and (not isinstance(current, (int, float)) or isinstance(current, bool)
                                    or not current >= 0):
            raise CableError(f"current is the amps through it, a number (current=2.8), got {value_text(current)}",
                             source=source)
        for name, value in (("_spec", spec), ("_ends", ends), ("_via", tuple(made)), ("_slack", float(slack)),
                            ("_loop", loop), ("_length", length), ("_current", current), ("_cable_source", source)):
            object.__setattr__(self, name, value)

    def build(self):
        """Nothing: the body is built by the kernel, after the assembly's placements."""

    @property
    def spec(self):
        return self._spec

    @property
    def ends(self) -> tuple:
        return self._ends

    @property
    def via(self) -> tuple:
        return self._via

    @property
    def slack(self) -> float:
        return self._slack

    @property
    def loop(self) -> Quantity:
        return self._loop

    @property
    def length(self) -> Quantity | None:
        return self._length

    @property
    def current(self) -> float | None:
        return self._current

    @property
    def source(self) -> str | None:
        return self._cable_source

    @property
    def chains(self) -> tuple:
        from aicad.parts.frame import DragChain

        return tuple(v for v in self._via if isinstance(v, DragChain))

    @property
    def stops(self) -> tuple:
        """Its end and clip ports, in order along it (no chain)."""
        return (self._ends[0], *(v for v in self._via if isinstance(v, Port)), self._ends[1])

    @property
    def holders(self) -> tuple:
        """What moves it: the parts its ends and clips sit on (a forwarded port followed down, `port_origin`) and its
        chains, once each."""
        return tuple({id(p): p for p in (*(port_origin(s).owner for s in self.stops), *self.chains)}.values())


def model_cables(part) -> tuple:
    """Every `Cable` in the model `part` belongs to, from its root down, in tree order."""
    root = part
    while root.owner is not None:
        root = root.owner
    out = []

    def walk(p):
        for child in p.children.values():
            if isinstance(child, Cable):
                out.append(child)
            elif child.kind == "assembly":
                walk(child)

    walk(root)
    return tuple(out)


def _same(p, q) -> bool:
    return port_origin(p) is port_origin(q)


def end_sense(cable) -> int:
    """How the cable arrives at its `ends[1]`: −1, along −n (it leaves that port along n, as at any end), or +1 at a
    junction where another cable starts (its `ends[0]`): the run goes on through it along n. `bad-cable` for a port
    two cables both start or both end at."""
    others = [c for c in model_cables(cable) if c is not cable]
    for i, port in enumerate(cable.ends):
        for other in others:
            if _same(port, other.ends[i]):
                both = "start" if i == 0 else "end"
                raise CableError(f"{port} joins {cable.path} and {other.path}, which both {both} there: a junction "
                                 f"joins the end of one (its ends[1]) to the start of the other (its ends[0]), its n "
                                 f"the way the run goes on through it", source=cable.source)
    return 1 if any(_same(cable.ends[1], other.ends[0]) for other in others) else -1


# --- what moves a waypoint -----------------------------------------------------------------------------------------

def declared_motions(assembly) -> tuple:
    """The `mech` motions with parts to move (`Slide`, `Swing`, `Follower`) that `assembly`'s build() keeps: in its
    attributes (and lists of them) and its motion ports, once each."""
    from aicad.kits.mech.slide import Exported

    found = []
    for value in vars(assembly).values():
        found += [m for m in (value if isinstance(value, (list, tuple)) else (value,)) if isinstance(m, Exported)]
    found += [export_target(p) for p in assembly.ports.values() if getattr(p, "kind", None) == "motion"]
    return tuple({id(m): m for m in found if hasattr(m, "moving")}.values())


def motions_of(part, top) -> tuple[frozenset, frozenset]:
    """`(moving, rolling)`: the ids of the motions declared in `top` or below it on `part`'s line that move `part`
    (or a sub-assembly holding it), and, for a `DragChain`, those that roll it (its slide's `chains`: they move its
    moving bracket, not its fixed one)."""
    line = [part]
    while line[-1] is not top and line[-1].owner is not None:
        line.append(line[-1].owner)
    moving, rolling = set(), set()
    for k, holder in enumerate(line[1:], start=1):
        below = line[:k]
        for m in declared_motions(holder):
            if any(any(x is y for y in m.moving) for x in below):
                moving.add(id(m))
            if any(part is c for c in getattr(m, "chains", ())):
                rolling.add(id(m))
    return frozenset(moving), frozenset(rolling)


# --- the plan: what a solve reads once, as built --------------------------------------------------------------------

@dataclass(frozen=True)
class Plan:
    """What a cable's solve reads once, as built (W1 spec §3, §4): `signs` (+1 or −1 per clip: the sense it passes it,
    whichever turns less), `enter` (per chain id: "fixed" or "moving", the bracket nearer the stop before it), `slot`
    (per chain id: its slot's offset across the chain's width, mm), `radii` ((mm, moving) per free span: k_moving·d
    where its ends are moved by different motions, else k_fixed·d), `motions` (per free span, its two ends' motion
    ids), `arrive` (`end_sense`)."""

    signs: tuple
    enter: dict
    slot: dict
    radii: tuple
    motions: tuple
    arrive: int = -1


def _turns(a, b, radius: float) -> float:
    from aicad.parts.cable_path import span

    found = span(a, b, radius)
    return math.inf if found is None else found.turns[0] + found.turns[1]


def plan_of(cable, ways: dict, brackets: dict, slots: dict | None = None) -> Plan:
    """`cable`'s plan from its stops' frames as built (`ways`: id(port) -> Way, its origin and n) and its chains'
    brackets (`brackets`: id(chain) -> (the fixed bracket's Way, the moving one's), each its n)."""
    from aicad.parts.cable_path import Way

    top, spec = cable.owner, cable.spec
    enter, prev = {}, ways[id(cable.ends[0])].point
    for item in cable.via:
        if isinstance(item, Port):
            prev = ways[id(item)].point
            continue
        fixed, moving = brackets[id(item)]
        enter[id(item)] = "fixed" if math.dist(prev, fixed.point) <= math.dist(prev, moving.point) else "moving"
        prev = (moving if enter[id(item)] == "fixed" else fixed).point
    # the waypoints in order: (kind, the Way the cable passes it along, the ids of the motions that move it)
    seq = [("end", ways[id(cable.ends[0])], motions_of(port_origin(cable.ends[0]).owner, top)[0])]
    for item in cable.via:
        if isinstance(item, Port):
            seq.append(("clip", ways[id(item)], motions_of(port_origin(item).owner, top)[0]))
            continue
        fixed, moving = brackets[id(item)]
        rigid, rolled = motions_of(item, top)
        if enter[id(item)] == "fixed":
            seq += [("in", Way(fixed.point, tuple(-c for c in fixed.direction)), rigid), ("out", moving, rigid | rolled)]
        else:
            seq += [("in", Way(moving.point, tuple(-c for c in moving.direction)), rigid | rolled), ("out", fixed, rigid)]
    arrive = end_sense(cable)
    last = ways[id(cable.ends[1])]
    seq.append(("end", Way(last.point, tuple(arrive * c for c in last.direction)),
                motions_of(port_origin(cable.ends[1]).owner, top)[0]))
    span_of, radii, motions = {}, [], []
    for i in range(len(seq) - 1):
        if seq[i][0] == "in" and seq[i + 1][0] == "out":
            continue  # inside the chain
        span_of[i] = len(radii)
        moved = seq[i][2] != seq[i + 1][2]
        radii.append((spec.radius(moved), moved))
        motions.append((seq[i][2], seq[i + 1][2]))
    signs = []
    for i, (kind, way, _) in enumerate(seq):
        if kind != "clip":
            continue
        before, after = seq[i - 1][1], seq[i + 1][1]
        if seq[i - 1][0] == "clip":  # the clip before it, as it is passed
            before = Way(before.point, tuple(signs[-1] * c for c in before.direction))
        r_in, r_out = radii[span_of[i - 1]][0], radii[span_of[i]][0]

        def turned(sign):
            here = Way(way.point, tuple(sign * c for c in way.direction))
            return _turns(before, here, r_in) + _turns(here, after, r_out)

        signs.append(min((1, -1), key=turned))
    return Plan(tuple(signs), enter, dict(slots or {id(c): 0.0 for c in cable.chains}), tuple(radii), tuple(motions),
                arrive)
````

- [ ] **Step 6: The kernel's solve and body.** Create `src/aicad/kernel/cables.py`:

````python
"""Cables in the kernel (W1 spec §4, §5): a `Cable`'s waypoints read once its assembly has placed its other children
(`port_frame`), moved at a sweep's step by what holds each (`port_origin`'s owner; a chain's brackets through
`moves.rolls`), solved as free spans (`aicad.parts.cable_path.span`) and chain sections, and its body: a circle of its
od swept along each piece of the path on its own (`BRepOffsetAPI_MakePipe`).

All lengths mm, in the solving node's frame (the declaring assembly's while it is evaluated; the world in a check)."""
import math
from contextvars import ContextVar
from dataclasses import dataclass

from OCP.BRep import BRep_Builder
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe
from OCP.GC import GC_MakeArcOfCircle
from OCP.Standard import Standard_Failure
from OCP.TopoDS import TopoDS_Compound
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt

from aicad.core.part import Port, port_origin
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.faces import FaceKey, faces_of
from aicad.kernel.tagged import TaggedShape
from aicad.kernel.units import _below, rel
from aicad.parts.cable_path import PIECE_TOL, Line, Way, chain_line, moved_piece, moved_span, reversed_piece
from aicad.parts.cables import CableError, plan_of
from aicad.refs.tags import Tag, TagTable

# one run's cable plans: (id(node), id(cable)) -> Plan (`kernel.measure.run_checks` sets it: every sweep's bands
# read a cable's plan once a run, as built; Measured 11)
_PLANS: ContextVar[dict | None] = ContextVar("aicad_cable_plans", default=None)


def is_cable(part) -> bool:
    from aicad.parts.cables import Cable

    return isinstance(part, Cable)


def _moved(point, direction, trsf):
    """A point and a direction moved by a step's `trsf` (None: as placed)."""
    if trsf is None:
        return tuple(point), tuple(direction)
    p = gp_Pnt(*point).Transformed(trsf)
    d = gp_Dir(*direction).Transformed(trsf)
    return (p.X(), p.Y(), p.Z()), (d.X(), d.Y(), d.Z())


def stop_way(node: Built, port, moves=None) -> Way:
    """An end's or a clip's frame as an oriented point (its origin, its n), moved at `moves` by what holds it: the
    part of the port it forwards (`port_origin`), keyed by its path below `node` (a forwarded port's owner, the
    forwarding assembly, is no unit, and no step moves it)."""
    frame = port_frame(node, port)
    trsf = None if moves is None else moves.get(rel(node, port_origin(port).owner))
    point, n = _moved(frame.origin, frame.n, trsf)
    return Way(point, n)


def label(node: Built, port) -> str:
    """A port as a cable's messages name it: its path below `node` (`x.plate.z_join`)."""
    return f"{rel(node, port.owner)}.{port.name}"


def chain_at(node: Built, chain, moves=None, decl=None) -> tuple:
    """`(q, rigid, built)`: the chain's moving end's place at `moves` (mm from mid-stroke, as `kernel.chains` reads
    it: its slide's roll, `moves.rolls`), the rigid move another motion gives the whole chain (None), its placed
    node. The moving bracket goes with the carriage; `moves.get(chain)` alone is the roll's half travel (R1)."""
    from aicad.kernel.chains import travel_of

    built = _below(node, chain)
    key = rel(node, chain)
    rolled = None if moves is None else getattr(moves, "rolls", {}).get(key)
    if rolled is None:
        return chain.position.value, None if moves is None else moves.get(key), built
    rigid, travel = rolled
    return chain.position.value + travel_of(built, travel, decl), rigid, built


@dataclass(frozen=True)
class Section:
    """A cable's section through a chain: `chain`, its `pieces` in the cable's order, its `length` (the chain's
    own), `enter` ("fixed" or "moving": the bracket it enters by), `way_in` and `way_out` (the brackets as the cable
    passes them)."""

    chain: object
    pieces: tuple
    length: float
    enter: str
    way_in: Way
    way_out: Way


def section(node: Built, chain, enter: str, slot: float, moves=None, decl=None) -> Section:
    """The cable's section through `chain` at `moves`, on the neutral line offset `slot` across the width, entering
    by `enter`."""
    q, rigid, built = chain_at(node, chain, moves, decl)
    s = chain.spec

    def move(p):
        out = gp_Pnt(*p)
        if built.placement is not None:
            out = out.Transformed(built.placement)
        if rigid is not None:
            out = out.Transformed(rigid)
        return (out.X(), out.Y(), out.Z())

    pieces = [moved_piece(p, move) for p in chain_line(chain.length.value, s.r.value, s.outer_h.value, q, slot)]
    if enter == "moving":
        pieces = [reversed_piece(p) for p in reversed(pieces)]
    return Section(chain, tuple(pieces), chain.length.value, enter, Way(pieces[0].start, pieces[0].tangent),
                   Way(pieces[-1].end, pieces[-1].end_tangent))


@dataclass(frozen=True)
class Free:
    """A free span: its `index`, the stops it runs between (`a`, `b` their labels; `stop_a`, `stop_b`: ("port",
    port) or ("fixed" | "moving", chain)), `way_a`, `way_b`, `radius`, `moving` (k_moving: its ends move apart), its
    `span` (None: it can't turn at `radius`) and `pieces` (the chord when it can't, so the failure shows where)."""

    index: int
    a: str
    b: str
    stop_a: tuple
    stop_b: tuple
    way_a: Way
    way_b: Way
    radius: float
    moving: bool
    span: object
    pieces: tuple

    @property
    def length(self) -> float:
        return self.span.length if self.span is not None else math.dist(self.way_a.point, self.way_b.point)


@dataclass(frozen=True)
class Solved:
    """A cable solved at a pose: its `parts`, each a `Free` span or a chain `Section`, in order along it."""

    cable: object
    parts: tuple

    @property
    def free(self) -> tuple:
        return tuple(p for p in self.parts if isinstance(p, Free))

    @property
    def sections(self) -> tuple:
        return tuple(p for p in self.parts if isinstance(p, Section))

    @property
    def free_length(self) -> float:
        return sum(f.length for f in self.free)

    @property
    def chain_length(self) -> float:
        return sum(s.length for s in self.sections)

    def pieces(self, free_only: bool = False) -> list:
        """`(tag, piece)` in order: `span<i>` for a free span's, `chain<j>` for a chain section's."""
        out, j = [], 0
        for p in self.parts:
            if isinstance(p, Free):
                out += [(f"span{p.index}", q) for q in p.pieces]
                continue
            if not free_only:
                out += [(f"chain{j}", q) for q in p.pieces]
            j += 1
        return out


def cable_plan(node: Built, cable):
    """`cable`'s plan (`aicad.parts.cables.plan_of`) from its stops' and its chains' brackets' frames as built, once
    a run (`_PLANS`)."""
    store = _PLANS.get()
    if store is not None and (id(node), id(cable)) in store:
        return store[(id(node), id(cable))]
    ways = {id(p): stop_way(node, p) for p in cable.stops}
    brackets = {}
    for c in cable.chains:
        fixed, moving = port_frame(node, c.fixed), port_frame(node, c.moving)
        brackets[id(c)] = (Way(tuple(fixed.origin), tuple(fixed.n)), Way(tuple(moving.origin), tuple(moving.n)))
    plan = plan_of(cable, ways, brackets)
    if store is not None:
        store[(id(node), id(cable))] = plan
    return plan


def solve_cable(node: Built, cable, moves=None, plan=None, decl=None) -> Solved:
    """`cable` (below `node`'s part) solved at `moves` (a step's; None: as placed) under `plan` (`cable_plan`, read as
    built; computed when None): each free span between two stops at its radius, each chain section the chain's own
    length on its neutral line."""
    plan = cable_plan(node, cable) if plan is None else plan
    stops = []  # (label, Way, stop) for an end or a clip; a Section for a chain
    a, b = cable.ends
    stops.append((label(node, a), stop_way(node, a, moves), ("port", a)))
    k = 0
    for item in cable.via:
        if isinstance(item, Port):
            w = stop_way(node, item, moves)
            stops.append((label(node, item), Way(w.point, tuple(plan.signs[k] * c for c in w.direction)),
                          ("port", item)))
            k += 1
        else:
            stops.append(section(node, item, plan.enter[id(item)], plan.slot[id(item)], moves, decl))
    w = stop_way(node, b, moves)
    stops.append((label(node, b), Way(w.point, tuple(plan.arrive * c for c in w.direction)), ("port", b)))
    parts, i = [], 0
    for here, there in zip(stops, stops[1:]):
        if isinstance(here, Section):
            out = "moving" if here.enter == "fixed" else "fixed"
            la, wa, sa = f"{rel(node, here.chain)}.{out}", here.way_out, (out, here.chain)
            parts.append(here)
        else:
            la, wa, sa = here
        if isinstance(there, Section):
            lb, wb, sb = f"{rel(node, there.chain)}.{there.enter}", there.way_in, (there.enter, there.chain)
        else:
            lb, wb, sb = there
        radius, moving = plan.radii[i]
        found = moved_span(wa, wb, radius)
        pieces = found.pieces if found is not None else (Line(wa.point, wb.point),)
        parts.append(Free(i, la, lb, sa, sb, wa, wb, radius, moving, found, pieces))
        i += 1
    if isinstance(stops[-1], Section):
        parts.append(stops[-1])
    return Solved(cable, tuple(parts))


def _edge(piece):
    if isinstance(piece, Line):
        return BRepBuilderAPI_MakeEdge(gp_Pnt(*piece.start), gp_Pnt(*piece.end)).Edge()
    arc = GC_MakeArcOfCircle(gp_Pnt(*piece.start), gp_Pnt(*piece.mid), gp_Pnt(*piece.end)).Value()
    return BRepBuilderAPI_MakeEdge(arc).Edge()


def _pipe(piece, r: float):
    """A circle of radius `r` swept along one piece, a line or an arc (one smooth edge: OCCT-049 never applies)."""
    circle = gp_Circ(gp_Ax2(gp_Pnt(*piece.start), gp_Dir(*piece.tangent)), r)
    face = BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circle).Edge()).Wire()).Face()
    maker = BRepOffsetAPI_MakePipe(BRepBuilderAPI_MakeWire(_edge(piece)).Wire(), face)
    maker.Build()
    return maker.Shape()


def cable_shape(solved: Solved, free_only: bool = False) -> tuple:
    """`(shape, tags, pipes)`: a circle of the cable's od swept along each piece of its path on its own (a compound of
    one `MakePipe` per piece), each face's tag (`span<i>`, `chain<j>`), and each piece's pipe (a sweep measures them
    one by one, `kernel.measure._Pieces`). `free_only`: its free spans alone (a sweep's: the in-chain section is the
    chain's to sweep). `bad-cable`, naming the cable, when OpenCascade cannot sweep it."""
    cable = solved.cable
    r = cable.spec.od.value / 2
    builder, compound = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(compound)
    tags, pipes = {}, []
    try:
        for tag, piece in solved.pieces(free_only):
            if piece.length < PIECE_TOL:
                continue
            pipe = _pipe(piece, r)
            builder.Add(compound, pipe)
            pipes.append(pipe)
            for f in faces_of(pipe):
                tags[FaceKey(f)] = tag
    except Standard_Failure:
        raise CableError(f"OpenCascade could not sweep {cable.path}: report the layout (aicad build --debug)",
                         source=cable.source) from None
    return compound, tags, pipes


def cable_built(cable, shape, tags: dict, key=None) -> Built:
    """`cable`'s evaluated child: its body, each face tagged by its piece (`render --highlight diagnostics` colours
    the span that fails)."""
    table = TagTable({k: frozenset({Tag(cable, t)}) for k, t in tags.items()})
    return Built(cable, TaggedShape(shape, table), key=key)


def cable_step(built: Built, cable) -> None:
    """Give `cable` (a child of `built`'s part) its body, solved from the placed frames (W1 spec §4). It keeps the
    empty part's cache key, as a belt's band does (`kernel.belts.band_step`)."""
    shape, tags, _ = cable_shape(solve_cable(built, cable))
    old = built.children[cable.name]
    built.children[cable.name] = cable_built(cable, shape, tags, key=old.key)
````

- [ ] **Step 7: The solve stage.** In `src/aicad/kernel/evaluate.py`, `_belt_steps` gives a cable its body as it gives a belt its band:

````diff
diff --git a/src/aicad/kernel/evaluate.py b/src/aicad/kernel/evaluate.py
--- a/src/aicad/kernel/evaluate.py
+++ b/src/aicad/kernel/evaluate.py
@@ -1970,18 +1970,24 @@ def evaluate(part: Part, cache=None, *, stats: dict | None = None, _memo: dict |
 
 def _belt_steps(part: Part, built: Built) -> None:
     """G2b: give each child `mech.Belt` its band, once every other child is placed (`kernel.belts.band_step`); a
-    belt in a Part that is not an Assembly is `bad-belt`."""
+    belt in a Part that is not an Assembly is `bad-belt`. W1: a `Cable` its body (`kernel.cables.cable_step`)."""
     belts = [c for c in part.children.values() if getattr(type(c), "solved_by_owner", False)]
     if not belts:
         return
     from aicad.kernel.belts import band_step
+    from aicad.kernel.cables import cable_step, is_cable
     from aicad.kits.mech.belt import BeltError
+    from aicad.parts.cables import CableError
 
     for belt in belts:
         if not isinstance(part, Assembly):
-            raise BeltError(f"{belt.path} belongs in an Assembly's build(), beside the parts it wraps",
-                            source=belt.source)
-        band_step(built, belt)
+            error = CableError if is_cable(belt) else BeltError
+            raise error(f"{belt.path} belongs in an Assembly's build(), beside the parts it "
+                        f"{'runs between' if is_cable(belt) else 'wraps'}", source=belt.source)
+        if is_cable(belt):
+            cable_step(built, belt)
+        else:
+            band_step(built, belt)
 
 
 def _cut_step(built: Built, cut: Cut, cache, stats: dict | None) -> None:
````

- [ ] **Step 8: `turns`' kit side.** In `src/aicad/kits/mech/checks.py`, a cable joins every path a belt is re-solved in (`_moving_belts`, `_belt_pairs`, `_grid_turns`' deformables and its pairs): what moves it is its holders, what it is never swept against is what it sits on, its chains and every other cable; in a box of slides, a cable is moved whole by a slide that moves all its waypoints (a chain's moving bracket with the chain's own slide) and bent by one that moves some (Decision 11):

````diff
diff --git a/src/aicad/kits/mech/checks.py b/src/aicad/kits/mech/checks.py
--- a/src/aicad/kits/mech/checks.py
+++ b/src/aicad/kits/mech/checks.py
@@ -302,24 +302,51 @@ def _still(assembly, moving, rides) -> tuple:
     return tuple(c for c in _units(assembly) if id(c) not in skip)
 
 
-def _moving_belts(assembly, moving) -> tuple:
-    """The belts among `assembly`'s units a stroke moves (G2b): one of whose wraps or clamps' owners moves; each is
-    re-solved at every step (its band deforms)."""
+def _is_cable(part) -> bool:
+    from aicad.parts.cables import Cable
+
+    return isinstance(part, Cable)
+
+
+def _deformable(part) -> bool:
+    """A belt or a cable (W1): a unit the kernel re-solves at every step its holders move apart."""
     from aicad.kits.mech.belt import Belt
 
+    return isinstance(part, Belt) or _is_cable(part)
+
+
+def _held_by(part) -> tuple:
+    """What moves a belt (its wraps' parts and what holds its clamps) or a cable (W1: what holds its ends and clips,
+    and its chains)."""
+    return part.holders if _is_cable(part) else (*part.wrap_parts, *part.clamp_owners)
+
+
+def _sits_on(part) -> tuple:
+    """What a belt or a cable is never swept against: a belt's wraps and its clamps' parts; a cable's (W1) the parts
+    its ends and clips sit on and its chains (their fit is cables_ok's slot and width), parts only."""
+    if _is_cable(part):
+        return tuple(p for p in part.holders if getattr(p, "kind", None) != "assembly")
+    return (*part.wrap_parts, *_clamp_parts(part))
+
+
+def _moving_belts(assembly, moving) -> tuple:
+    """The belts and cables among `assembly`'s units a stroke moves (G2b; W1): one of whose holders moves (a wrap,
+    what holds a clamp, an end or a clip, a chain); each is re-solved at every step (its body deforms)."""
     ids = {id(p) for p in (*_leaves(moving), *_assemblies(moving))}  # R1 batch 9: a clamp an assembly holds
-    return tuple(c for c in _units(assembly) if isinstance(c, Belt)
-                 and any(id(p) in ids for p in (*c.wrap_parts, *c.clamp_owners)))
+    return tuple(c for c in _units(assembly) if _deformable(c) and any(id(p) in ids for p in _held_by(c)))
 
 
 def _belt_pairs(assembly, belts, rides) -> tuple:
     """Each re-solved belt against every unit but itself, its wraps, its clamps' owners, the rides and `Tool`s (G2b
-    Decision 17); two re-solved belts once."""
+    Decision 17); two re-solved belts once. A cable (W1) against none of what it sits on, nor any other cable
+    (cables lie together by design)."""
     out = []
     units = _units(assembly)
     for i, belt in enumerate(belts):
-        skip = {id(p) for p in (belt, *belt.wrap_parts, *_clamp_parts(belt), *_leaves(rides))}
+        skip = {id(p) for p in (belt, *_sits_on(belt), *_leaves(rides))}
         skip |= {id(b) for b in belts[:i]}
+        if _is_cable(belt):
+            skip |= {id(c) for c in units if _is_cable(c)}
         out += [(belt, c) for c in units if id(c) not in skip]
     return tuple(out)
 
@@ -773,6 +800,36 @@ def _relative(a, b, slides, deform) -> frozenset:
     return (moved(a) ^ moved(b)) | bent(a) | bent(b) | halves
 
 
+def _cable_deform(cable, slides) -> tuple:
+    """`(rigid, bend)` of a cable (W1) over `slides`: the slides that move all its waypoints (its ends' and clips'
+    parts; a chain's fixed bracket with the chain, its moving one with the chain or the chain's own slide), and those
+    that move some but not all."""
+    from aicad.core.part import port_origin
+
+    def moved(k, s):
+        leaves = {id(p) for p in (*_leaves(s.moving), *_assemblies(s.moving))}
+        out = []
+        for p in cable.stops:
+            holder = port_origin(p).owner
+            out.append(id(holder) in leaves or any(id(a) in leaves for a in _owners(holder)))
+        for c in cable.chains:
+            rigid = id(c) in leaves or any(id(a) in leaves for a in _owners(c))
+            out += [rigid, rigid or any(c is x for x in s.chains)]
+        return out
+
+    rigid = frozenset(k for k, s in enumerate(slides) if all(moved(k, s)))
+    bend = frozenset(k for k, s in enumerate(slides) if any(moved(k, s))) - rigid
+    return rigid, bend
+
+
+def _owners(part) -> list:
+    out, p = [], part.owner
+    while p is not None:
+        out.append(p)
+        p = p.owner
+    return out
+
+
 class _Grid:
     """Several slides' box (G2b Task 9 fix round 1, overriding Decision 31's lines at a fixed spacing; R1: N slides;
     batch 5, overriding Decision 29; batch 6: two slides too): `slides` the slides that move a class of pairs apart,
@@ -902,8 +959,6 @@ def _grid_turns(assembly, slides, steps, also, name, source, allow=()) -> Swept:
     rides on and swept along the others. `also` pairs join the class of their own relative motion, swept along every
     slide that moves them apart, a ride's too (batch 6, B5-I1: they asked for it). `allow` (R1): (cutter, part,
     depth) pairs whose cutter may enter the part up to `depth`."""
-    from aicad.kits.mech.belt import Belt
-
     for s in slides:
         _children(assembly, (*s.moving, *s.chains), "slide", source, motion=s)
     label = name if name is not None else f"turns({', '.join(short_name(s.part) for s in slides)})"
@@ -916,9 +971,12 @@ def _grid_turns(assembly, slides, steps, also, name, source, allow=()) -> Swept:
     ridden = [s.ride_pairs() if isinstance(s, _Together) else
               {(id(m), id(r)) for m in _leaves(s.moving) for r in _leaves(s.rides)} for s in slides]
     units = _units(assembly)
-    belts = [c for c in units if isinstance(c, Belt)]
+    belts = [c for c in units if _deformable(c)]
     deform = {}
     for belt in belts:
+        if _is_cable(belt):  # W1: a chain's moving bracket goes with its slide, its fixed one with the chain
+            deform[belt] = _cable_deform(belt, slides)
+            continue
         own = (*belt.wrap_parts, *_leaves(belt.clamp_owners))  # R1 batch 9: the parts holding its clamps
         rigid = frozenset(k for k, s in enumerate(slides) if all(p in _leaves(s.moving) for p in own))
         bend = frozenset(k for k, s in enumerate(slides) if any(p in _leaves(s.moving) for p in own)) - rigid
@@ -930,7 +988,7 @@ def _grid_turns(assembly, slides, steps, also, name, source, allow=()) -> Swept:
     classes: dict = {}
     for i, a in enumerate(children):
         for b in children[i + 1:]:
-            if any(isinstance(x, Belt) and y in (*x.wrap_parts, *_clamp_parts(x)) for x, y in ((a, b), (b, a))):
+            if any(_deformable(x) and (y in _sits_on(x) or (_is_cable(x) and _is_cable(y))) for x, y in ((a, b), (b, a))):
                 continue
             if frozenset((id(a), id(b))) in asked:  # also=: its own class, below, along every slide that moves it
                 continue
````

- [ ] **Step 9: `turns`' kernel side.** In `src/aicad/kernel/measure.py`: `run_checks` keeps one run's plans (`kernel.cables._PLANS`: every sweep's bands read a cable's plan once a run); `_Bands.solved` solves a cable under its plan, memoised by its holders' translations (a chain's moving bracket one more holder, moved by the chain's own move and its slide's travel); `_Bands.placed` builds its free spans piece by piece as a `_Pieces`, each piece keyed by its geometry so a reading against a unit is kept on that unit and reused wherever both are where they were, or shifted alike; `_Unit.distance` hands a `_Pieces` the measuring; a sweep's box gaps read a cable's nearest piece (`_box_gap`). Measured 11 has what each saves on the wired router:

````diff
diff --git a/src/aicad/kernel/measure.py b/src/aicad/kernel/measure.py
--- a/src/aicad/kernel/measure.py
+++ b/src/aicad/kernel/measure.py
@@ -123,11 +123,13 @@ def run_checks(built: Built, profile: Profile, on_error: OnError = aicad_errors_
 
     from aicad.kernel.connections import _GRAPHS  # E1: one connection graph per assembly per run
     from aicad.kernel.units import _VIEWS  # A1: one flat view per checking node per run
+    from aicad.kernel.cables import _PLANS  # W1: each cable's plan read once per run
 
     results: list[CheckResult] = []
     token = _UNITS.set({})
     graphs_token = _GRAPHS.set({})
     views_token = _VIEWS.set({})
+    plans_token = _PLANS.set({})
     mass_token = _MASS.set(MassReader(built, profile))  # G2b: mass() and part.mass inside checks()
     try:
         for node in _walk(built):
@@ -138,6 +140,7 @@ def run_checks(built: Built, profile: Profile, on_error: OnError = aicad_errors_
         _MASS.reset(mass_token)
         _GRAPHS.reset(graphs_token)
         _VIEWS.reset(views_token)
+        _PLANS.reset(plans_token)
     return results
 
 
@@ -1357,6 +1360,9 @@ class _Unit:
         its section, halfway up the shared heights) lies inside the other. A
         reading set to 0 so (by the classifier, not the faces' distance) puts
         True in `held` when given: OCCT-045's path, which a sweep confirms."""
+        if isinstance(other, _Pieces):  # W1: a cable's pieces, measured one by one
+            value, pairs = other.distance(self, theirs, mine, axis, held)
+            return value, [(q, p) for p, q in pairs]
         found = None if axis is None else self._across(other, mine, theirs, axis)
         if found is None:
             fx, points_x, _ = self.at(mine)
@@ -1386,6 +1392,81 @@ class _Unit:
         return self.origin if trsf is None else self.origin.Transformed(trsf)
 
 
+class _Pieces(_Unit):
+    """A cable's free spans at a step (W1): one `_Unit` per piece of its path (an arc's or a line's pipe), so a pair
+    is measured against the pieces near it, nearest box first, and a piece whose box lies farther than the best
+    distance found is never measured (a long cable's box holds half the machine). Exact: a box's distance is a lower
+    bound on its piece's. A piece measured before against the same unit, both where they were or both shifted alike,
+    is not measured again (`keys`: each piece's geometry; the memo is the other unit's): a cable is re-solved at every
+    step, and most of its spans (the ones on the frame, the ones on one carriage) are where they were."""
+
+    def __init__(self, built: Built, pieces: list, keys: list):
+        self.built, self.shape = built, _outward(_shape(built))
+        self.parts = [_Unit(p, divide=False) for p in pieces]
+        self.keys = keys  # per piece, its points (start, end, an arc's middle) and the pipe's radius, as solved
+        self.faces = [fb for u in self.parts for fb in u.faces]
+        self.solids = [s for u in self.parts for s in u.solids]
+        self.points = [p for u in self.parts for p in u.points]
+        self.origin = gp_Pnt(*built.to_world((0.0, 0.0, 0.0)))
+        self._classifiers = None
+        self._prisms: dict = {}
+        self._box = None
+
+    def prism(self, axis):
+        return None
+
+    def distance(self, other, mine=None, theirs=None, axis=None, held=None):
+        around = other.box_at(theirs)
+        a, b = _shift(mine), _shift(theirs)
+        memo = None if a is None or b is None else other.__dict__.setdefault("_piece_memo", {})
+        best = None
+        for gap, i, u in sorted(((u.box_at(mine).Distance(around), i, u) for i, u in enumerate(self.parts)),
+                                key=lambda g: g[:2]):
+            if best is not None and gap > best[0]:
+                break
+            key = None if memo is None else (self.keys[i][-1], tuple(
+                tuple(round(c + a[k] - b[k], 6) + 0.0 for k, c in enumerate(p)) for p in self.keys[i][:-1]))
+            hit = None if key is None else memo.get(key)
+            if hit is not None:  # where it was against the other, up to a common shift: the same reading, shifted
+                value, pairs, was_held = hit
+                found = (value, [(tuple(c + d for c, d in zip(p, b)), tuple(c + d for c, d in zip(q, b)))
+                                 for p, q in pairs])
+                if was_held and held is not None:
+                    held.append(True)
+            else:
+                mark = [] if held is not None else None
+                found = u.distance(other, mine, theirs, None, mark)
+                if held is not None and mark:
+                    held.append(True)
+                if key is not None:
+                    memo[key] = (found[0], [(tuple(c - d for c, d in zip(p, b)), tuple(c - d for c, d in zip(q, b)))
+                                            for p, q in found[1]], bool(mark))
+            if best is None or found[0] < best[0]:
+                best = found
+        return best
+
+
+def _shift(trsf) -> tuple | None:
+    """`trsf`'s translation when it is one (None: as placed, no shift), else None (it turns: no memo)."""
+    if trsf is None:
+        return (0.0, 0.0, 0.0)
+    for i in (1, 2, 3):
+        for j in (1, 2, 3):
+            if abs(trsf.Value(i, j) - (1.0 if i == j else 0.0)) > 1e-12:
+                return None
+    return (trsf.Value(1, 4), trsf.Value(2, 4), trsf.Value(3, 4))
+
+
+def _box_gap(ux: _Unit, uy: _Unit, tx, ty) -> float:
+    """The distance between two units' moved boxes, a lower bound on theirs; a cable's (W1, `_Pieces`) its nearest
+    piece's box's."""
+    for a, b, ta, tb in ((ux, uy, tx, ty), (uy, ux, ty, tx)):
+        if isinstance(a, _Pieces):
+            around = b.box_at(tb)
+            return min(u.box_at(ta).Distance(around) for u in a.parts)
+    return ux.box_at(tx).Distance(uy.box_at(ty))
+
+
 def _outward(shape):
     """`shape` with each inside-out solid (a negative volume: its faces turned in) reversed to the solid it bounds
     (OCCT-045, R1 batch 9): a classifier reads an inside-out solid as a hole in space, everything outside it IN, and
@@ -1634,6 +1715,12 @@ def _turns(motion) -> bool:
     return abs(motion[0]) > 1e-12
 
 
+def _is_cable(part) -> bool:
+    from aicad.kernel.cables import is_cable
+
+    return is_cable(part)
+
+
 class _BandBroken(Exception):
     """A re-solved belt that cannot be where a step puts its clamps and wraps (G2b Task 6 fix round 1 I2), or a drag
     chain whose moving end a step takes past its stroke (R1 batch 7): the stroke fails at `label` with `message`
@@ -1680,6 +1767,7 @@ class _Bands:
         self._chain_units = store.setdefault("chain_units", {})  # (path, place) -> its _Unit
         self._memo: dict = {}
         self._solved: dict = {}
+        self._plans: dict = {}  # W1: each cable's plan, read once as built
         self.allowed: dict = {}  # R1 (`_allowed`): (id(x part), id(y part)) -> (side, shift) or None
         self.trayed: dict = {}  # R1 batch 7 (`_trayed`): the same, for a drag chain and its tray
         self._shapes = store.setdefault("shapes", {})  # (belt path, owners' moves less the first's) -> [its
@@ -1747,7 +1835,22 @@ class _Bands:
         return self.decl.steps[at][0] if kind == "step" else self.decl.between(at)[0]
 
     def solved(self, name: str, moves: dict, key):
-        """The belt `name` solved at `moves` (`key` names the step or probe), checked."""
+        """The belt `name` solved at `moves` (`key` names the step or probe), checked. A cable (W1) solved under its
+        plan, read once as built (`kernel.cables.cable_plan`): a span that can't turn is drawn as its chord, for
+        cables_ok's turn rule to name; a chain's moving end past its stroke is the chain's own failure."""
+        if (name, key) not in self._solved and _is_cable(self.belts[name]):
+            from aicad.kernel.cables import cable_plan, solve_cable
+
+            cable = self.belts[name]
+            if name not in self._plans:
+                self._plans[name] = cable_plan(self.node, cable)
+            sig = self._signature(cable, moves)
+            entry = None if sig is None else self._shapes.get((name, sig[0]))
+            solved = entry[1] if entry is not None else solve_cable(self.node, cable, moves, self._plans[name],
+                                                                     self.decl)
+            if sig is not None and entry is None:
+                self._shapes[(name, sig[0])] = [sig[1], solved, None]
+            self._solved[(name, key)] = solved
         if (name, key) not in self._solved:
             from aicad.kernel.belts import solve_belt
             from aicad.kits.mech.belt import BeltError
@@ -1856,17 +1959,25 @@ class _Bands:
 
     def _signature(self, belt, moves: dict) -> tuple | None:
         """`(each owner's translation less the first's, the first's)` for the belt's wraps and clamps' owners at
-        `moves`, rounded to 1e-9mm; None when one of them turns (only a translation moves a solve rigidly)."""
+        `moves`, rounded to 1e-9mm; None when one of them turns (only a translation moves a solve rigidly). A cable's
+        (W1): what holds its ends and clips, and each chain it rides, its moving bracket one more (the chain's own move
+        and its slide's travel, `moves.rolls`)."""
         found = []
-        for part in (*belt.wrap_parts, *belt.clamp_owners):  # R1 batch 9: what holds each clamp, as it moves
-            trsf = moves.get(rel(self.node, part))
+        holders = belt.holders if _is_cable(belt) else (*belt.wrap_parts, *belt.clamp_owners)
+        rolls = getattr(moves, "rolls", {})
+        for part in holders:  # R1 batch 9: what holds each clamp, as it moves
+            key = rel(self.node, part)
+            rolled = rolls.get(key)
+            trsf = rolled[0] if rolled is not None else moves.get(key)
             if trsf is None:
                 found.append((0.0, 0.0, 0.0))
-                continue
-            if any(abs(trsf.Value(i, j) - (1.0 if i == j else 0.0)) > 1e-12 for i in (1, 2, 3) for j in (1, 2, 3)):
+            elif any(abs(trsf.Value(i, j) - (1.0 if i == j else 0.0)) > 1e-12 for i in (1, 2, 3) for j in (1, 2, 3)):
                 return None
-            v = trsf.TranslationPart()
-            found.append((v.X(), v.Y(), v.Z()))
+            else:
+                v = trsf.TranslationPart()
+                found.append((v.X(), v.Y(), v.Z()))
+            if rolled is not None:  # W1: the chain's moving bracket goes with its slide's whole travel
+                found.append(tuple(a + b for a, b in zip(found[-1], rolled[1])))
         base = found[0]
         return tuple(round(c - b, 9) for t in found for c, b in zip(t, base)), base
 
@@ -1882,14 +1993,28 @@ class _Bands:
         if (name, key) not in self._memo:
             from aicad.kernel.belts import band_built, band_shape
 
+            def body(belt, solved) -> _Unit:
+                if _is_cable(belt):  # W1: its free spans, piece by piece; the in-chain section is never swept
+                    from aicad.kernel.cables import cable_built, cable_shape
+                    from aicad.kernel.tagged import TaggedShape, TagTable
+                    from aicad.parts.cable_path import PIECE_TOL
+
+                    shape, tags, pipes = cable_shape(solved, free_only=True)
+                    r = belt.spec.od.value / 2
+                    keys = [(p.start, p.end, *((p.mid,) if hasattr(p, "mid") else ()), r)
+                            for _, p in solved.pieces(free_only=True) if p.length >= PIECE_TOL]
+                    return _Pieces(cable_built(belt, shape, tags),
+                                   [Built(belt, TaggedShape(p, TagTable({}))) for p in pipes], keys)
+                return _Unit(band_built(belt, band_shape(solved)), divide=False)
+
             solved = self.solved(name, moves, key)
             sig = self._signature(self.belts[name], moves)
             entry = None if sig is None else self._shapes.get((name, sig[0]))
             if entry is None:
-                self._memo[(name, key)] = (_Unit(band_built(self.belts[name], band_shape(solved)), divide=False), None)
+                self._memo[(name, key)] = (body(self.belts[name], solved), None)
             else:
                 if entry[2] is None:
-                    entry[2] = _Unit(band_built(self.belts[name], band_shape(entry[1])), divide=False)
+                    entry[2] = body(self.belts[name], entry[1])
                 shift = tuple(a - b for a, b in zip(sig[1], entry[0]))
                 trsf = None
                 if any(abs(c) > 1e-12 for c in shift):
@@ -2215,7 +2340,7 @@ def sweep_samples(node: Built, decl: RigidSweep, skipped: list | None = None, *,
             gap = []
             for k, (_, moves) in enumerate(steps):
                 ux, uy, tx, ty = _pair_units(units, bands, x, y, moves, ("step", k))
-                gap.append(ux.box_at(tx).Distance(uy.box_at(ty)))
+                gap.append(_box_gap(ux, uy, tx, ty))
             gaps[(id(x), id(y))] = gap
             if min(gap) <= SWEEP_MARGIN:
                 continue
````

- [ ] **Step 10: The exports and the code.** `src/aicad/parts/__init__.py`, `src/aicad/diagnostics.py`, main spec §4.2:

````diff
diff --git a/src/aicad/parts/__init__.py b/src/aicad/parts/__init__.py
--- a/src/aicad/parts/__init__.py
+++ b/src/aicad/parts/__init__.py
@@ -10,6 +10,8 @@ from aicad.parts import tool_data  # R1: spindles, collets and cutters
 from aicad.parts.tool_data import *  # noqa: F403
 from aicad.parts import frame_data  # R1: extrusions, T-nuts, brackets
 from aicad.parts.frame_data import *  # noqa: F403
+from aicad.parts import cable_data  # W1: cables (and Task 2: terminals)
+from aicad.parts.cable_data import *  # noqa: F403
 from aicad.parts.data import (ITEMS, PartError, ball_bearing, bearing_block, carriage, coupler, flange_nut, hex_key,
                               key_for, lead_screw, linear_bearing, nema, pillow_block, rail, rod, screwdriver,
                               shaft_support)
@@ -24,11 +26,13 @@ from aicad.parts.screws import FlangeNut, LeadScrew
 from aicad.parts.servos import Servo, ServoHorn
 from aicad.parts.tools import EndMill, Spindle
 from aicad.parts.cutting import cutting_force
+from aicad.parts.cables import Cable, CableError
 
 __all__ = [
     "BallNut", "BallScrew", "EndSupport", "screw_data", *screw_data.__all__,
     "EndMill", "Spindle", "cutting_force", "tool_data", *tool_data.__all__,
     "Bracket", "DragChain", "Extrusion", "TNut", "frame_data", *frame_data.__all__,
+    "Cable", "CableError", "cable_data", *cable_data.__all__,
     "COUPLER_SLIT_20_6_35X8", "COUPLER_SLIT_25_6_35X8", "COUPLER_SLIT_25_6_35X10", "COUPLER_SLIT_25_8X10",
     "COUPLER_OLDHAM_20_6_35X8", "COUPLER_OLDHAM_25_6_35X10", "COUPLER_JAW_20B_6_35X8", "COUPLER_JAW_20R_6_35X8",
     "BallBearing", "BearingBlock", "Board", "Carriage", "Coupler", "FlangeNut", "Foot", "Idler", "LeadScrew",
````

````diff
diff --git a/src/aicad/diagnostics.py b/src/aicad/diagnostics.py
--- a/src/aicad/diagnostics.py
+++ b/src/aicad/diagnostics.py
@@ -123,6 +123,10 @@ STOPPING = frozenset({
     # a belt that cannot be solved (G2b, aicad.kits.mech.Belt): fewer than two wraps, crossing spans, a wrap or a clamp
     # off its plane, a toothed wrap on its back, ends that are not clamp frames, a closed loop with clamps
     "bad-belt",
+    # a cable that cannot be declared or solved (W1, aicad.parts.Cable): an end or a clip with no direction, a via that
+    # is neither a port nor a chain, a waypoint behind an unexported child, a stock lead through a chain, a junction
+    # two cables both start or both end at
+    "bad-cable",
     # E1 (aicad.structure): a load on no port, a support on nothing, a path that is not connected
     "bad-load",
     # E1: a holds frame that is a mechanism under its loads, its joints rigid (a singular frame)
````

````diff
diff --git a/docs/superpowers/specs/2026-09-26-aicad-design.md b/docs/superpowers/specs/2026-09-26-aicad-design.md
--- a/docs/superpowers/specs/2026-09-26-aicad-design.md
+++ b/docs/superpowers/specs/2026-09-26-aicad-design.md
@@ -510,6 +510,7 @@ With `hole_dx=45*mm` on the case only, the build stops with `port-mismatch`; wit
 - `bad-thread` (error): a thread (`aicad.thread`, `Thread`, a modelled `hole.tapped`) refused at its line: an unknown designation, a metric size below M5 on FDM (`hole.tapped(M3)` there: `M3x0.5: printed threads below M5 do not hold; use hole.insert(M3_HEATSET) or a pilot, hole.pilot(M3, kind='machine')`), an inch screw modelled, a thread that does not fit its stock (a `Thread` under two pitches long, a tapped hole with under two pitches of material along it) (*G2a*)
 - `bad-part` (error): a bought-in part (`aicad.parts`) of a size or variant the tables lack, naming the sizes they have: `Nema size 11: aicad.parts has NEMA 14, 17 and 23 (Nema(17)); a part of your own is ...` (*D1*)
 - `bad-belt` (error): a belt that cannot be solved: fewer than two wraps, crossing spans, a wrap or a clamp off the belt's plane, a toothed wrap on its back, ends that are not clamp frames, a closed loop with clamps (G2b)
+- `bad-cable` (error): a cable that cannot be declared or solved: an end or a clip that is not a frame port (no direction), a via that is neither a port nor a drag chain, or the same chain twice, a waypoint behind a child that does not export it, a stock lead through a chain, a junction two cables both start or both end at (W1)
 - `bad-load` (error): a load on no port, a support on nothing (or on a part of the path, which is held at a port), a path that is not connected, a `loads=` item that is not a load; at the line, or a failed `holds` with this code when found at measure time (E1)
 - `structure-unsolved` (error): a `holds` frame that is a mechanism under its loads with its joints rigid (a singular frame), naming the free motion ("b is free to move along y"): join it more stiffly, or hold it (`supports=`) (E1)
 - `bad-hole` (error): a hole spec (`aicad.hole`) misused, at its line: a seat that does not match the head (`seat="countersink"` needs a flat head, `"counterbore"` a socket head), `hole.tapped(..., modelled=False)` on an FDM part (a print cannot take a tap drill; *G2a: `hole.tapped` is modelled there otherwise*), a negative `recess`, a pilot `kind` other than forming or machine, a bore fit other than press, snug or slide, or a `Holes(spec, depth=)` no deeper than its seat *(M6a)*
````

- [ ] **Step 11: Run the tests.**

Run: `uv run pytest tests/parts/test_w1_path.py tests/mech/test_w1_cable_turns.py -q -p no:randomly`
Expected: 17 passed (about 4s).

Run: `uv run pytest tests/mech/test_belt.py tests/mech/test_belt_motion.py tests/mech/test_belt_ok.py tests/mech/test_r1_belt_ports.py tests/mech/test_r1_chains.py tests/mech/test_r1_turns.py tests/mech/test_r1_nested_slide.py tests/mech/test_turns.py tests/mech/test_two_axes.py tests/mech/test_a1_turns.py tests/mech/test_swing.py tests/mech/test_slide.py tests/kernel/test_chains.py tests/kernel/test_rigid_sweep.py tests/test_meta.py tests/test_errors.py tests/test_project.py -q -p no:randomly`
Expected: all pass (about 3 minutes); none of these files changes in this task.

- [ ] **Step 12: The gate: one cable on the router, timed.** Save this script in your scratchpad as `w1_time.py` (not in the repository). It copies `examples/router` twice, gives the copy to wire a junction on X's plate, three clips on the left upright and a terminal port on the controller's tray, declares Z's cable through X's chain, and builds each cold twice:

````python
"""W1 Task 1's gate: the router's cold build, as it is and with Z's cable wired through X's chain, each built twice
(the median kept). Run from the repository root, its scratch folder the argument:
    uv run python tools/quiet.py <scratchpad>/w1_time.py <scratchpad>"""
import os
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

REPO = Path.cwd()
WORK = Path(sys.argv[1])
PORTS = {  # the parts' own frames: the junction on X's plate, three clips on the left upright, the tray's terminal
    "lib/router_parts.py": [
        ('''                            at=[xyz(x=sx * 24 * mm, y=sy * 112 * mm) for sx in (-1, 1) for sy in (-1, 1)]
                            ).through(self.plane)
''', '''                            at=[xyz(x=sx * 24 * mm, y=sy * 112 * mm) for sx in (-1, 1) for sy in (-1, 1)]
                            ).through(self.plane)
        self.z_join_frame = Datum.frame(at=(-60 * mm, 145.65 * mm, -26.5 * mm), normal=(1, 0, 0))
        self.port("z_join", self.z_join_frame)
'''),
        ('''                                                      ).through(self.face))
''', '''                                                      ).through(self.face))
        self.clip_a_frame = Datum.frame(at=(-180 * mm, 160.5 * mm, 342.15 * mm), normal="-x")
        self.clip_b_frame = Datum.frame(at=(-215 * mm, 210 * mm, 342.15 * mm), normal="+y")
        self.clip_c_frame = Datum.frame(at=(-215 * mm, 210 * mm, 60 * mm), normal="-z")
        self.port("clip_a", self.clip_a_frame)
        self.port("clip_b", self.clip_b_frame)
        self.port("clip_c", self.clip_c_frame)
'''),
        ('''        self.port("standoffs", self.inserts)''', '''        self.port("standoffs", self.inserts)
        self.z_motor_frame = Datum.frame(at=(65 * mm, -20 * mm, 25 * mm), normal="+x")
        self.port("z_motor", self.z_motor_frame)''')],
    "parts/router.py": [
        ('''from aicad.parts import C3D_201, Board, DragChain, EndMill, EndMillSpec, Foot, Spindle''',
         '''from aicad.parts import C3D_201, Board, Cable, DragChain, EndMill, EndMillSpec, Foot, Spindle'''),
        ('''        joint(self.tray.standoffs, self.board.mounting, turn=0 * deg)
''', '''        joint(self.tray.standoffs, self.board.mounting, turn=0 * deg)
        self.z_cable = Cable("CF10_4X05C", ends=(self.x.plate.z_join, self.tray.z_motor),
                             via=[self.x.chain, self.left.clip_a, self.left.clip_b, self.left.clip_c])
''')],
}


def copy(name: str, wired: bool) -> Path:
    root = WORK / name
    shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(REPO / "examples" / "router", root, ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__"))
    for rel, edits in PORTS.items() if wired else ():
        path = root / rel
        text = path.read_text()
        for old, new in edits:
            assert text.count(old) == 1, (rel, old[:60])
            text = text.replace(old, new)
        path.write_text(text)
    return root


def cold(root: Path) -> tuple[float, str]:
    shutil.rmtree(root / ".aicad", ignore_errors=True)
    start = time.perf_counter()
    env = {**os.environ, "PYTHONPATH": str(REPO / "src")}  # this checkout's aicad, whichever venv runs it
    done = subprocess.run([sys.executable, "-c", "import sys; from aicad.cli import main; sys.exit(main())", "build",
                           "parts/router.py", "--timeout", "0", "--no-skills", "--checks"], cwd=root,
                          capture_output=True, text=True, env=env)
    return time.perf_counter() - start, done.stdout


base, wired = copy("router_base", False), copy("router_cable", True)
runs = {"base": [], "cable": []}
for _ in range(2):
    for name, root in (("base", base), ("cable", wired)):
        seconds, out = cold(root)
        runs[name].append(seconds)
        if name == "cable":
            sweep = next((line for line in out.splitlines() if "turns(x.plate, y.plate, x.z.plate)" in line), "")
            assert "z_cable" in sweep and "re-solved at every step" in sweep, sweep[:400]
            assert "checks passed" in out, out[-2000:]
b, c = statistics.median(runs["base"]), statistics.median(runs["cable"])
print(f"router cold build: {b:.1f}s; with Z's cable: {c:.1f}s; one cable adds {c - b:+.1f}s "
      f"(runs {runs}); the gate: at most +3.0s")
````

Run (from the repository root): `uv run python tools/quiet.py <scratchpad>/w1_time.py <scratchpad>`
Expected (measured while planning: 73.7s and 75.6s): the cable's build passes every check, its root `turns` says `z_cable ... re-solved at every step`, and the line ends `one cable adds +1.9s` or so.

**The budget** (spec §5): the router's cold build may grow by at most 20s with all its cables (about six), `cables_ok` and its sampling. So **one cable may add at most 3.0s** (the median of two cold builds each), and a cable's re-solve stays under 2ms a step. Also time the sampler on the 301 x 81 grid of `tests/parts/test_w1_path.py::test_two_slides_make_a_grid_and_a_bound_each` (`time.perf_counter()` around `sample(...)`: 0.2s measured; the gate is 2s).

**Over the gate, stop.** Commit nothing further, and report: both medians, the `AICAD_TIMING` table of each (`AICAD_TIMING=<file.jsonl>` on the build; `check.distance`, `check.Swept` and `check.RigidSweep` against the base), and which pairs of the cable cost most. The controller decides before Task 2.

- [ ] **Step 13: Commit.**

```bash
git add src/aicad/parts/cable_path.py src/aicad/parts/cable_data.py src/aicad/parts/cables.py src/aicad/kernel/cables.py \
  src/aicad/kernel/evaluate.py src/aicad/kits/mech/checks.py src/aicad/kernel/measure.py src/aicad/parts/__init__.py \
  src/aicad/diagnostics.py docs/superpowers/specs/2026-09-26-aicad-design.md tests/parts/test_w1_path.py \
  tests/mech/test_w1_cable_turns.py
git commit -m "W1 Task 1: the cable's path (arc-line-arc at k·d, the chain's section, the bounded worst pose), the Cable part, its solve and body, and the cable in turns; one cable on the router: <base>s to <with>s cold

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 2: Terminals, the catalogue, lead ports, and the chain's separator and clamps (model: standard)

**Files:**
- Modify: `src/aicad/parts/cable_data.py` (the terminals' sources, `Terminal`, `TERMINALS`, `terminal()`, `PLAIN_END`, `ITEMS`), `src/aicad/catalog/__init__.py` (`all_items` reads `cable_data.ITEMS`), `src/aicad/replies.py` (`CUSTOM_BY_KIND`'s `cable` and `terminal` lines), `src/aicad/kits/electronics.py` (`Plug` refuses a `Terminal`), `src/aicad/parts/data.py` (`NemaSpec.lead`, `nema(lead=)`, `_lead`), `src/aicad/parts/drive_data.py` (`Nema23Model.lead`: the 23HS22 and 23HS30 take `LEAD_23HS22`), `src/aicad/parts/motors.py` (`Nema(lead=)`, its `lead` port), `src/aicad/parts/tools.py` (`Spindle`'s `lead` port), `src/aicad/parts/servos.py` (`Servo`'s `lead` port), `src/aicad/parts/frame_data.py` (`ChainSpec.separator`), `src/aicad/parts/frame.py` (`DragChain(separator=, clamps=)`, `.separator_t()`, `.clamps`).
- Create: `tests/parts/test_w1_catalog.py`.
- Run also: `tests/parts/test_bodies.py`, `tests/parts/test_catalog.py`, `tests/parts/test_data.py`, `tests/parts/test_drive_bodies.py`, `tests/parts/test_drive_catalog.py`, `tests/parts/test_drive_data.py`, `tests/parts/test_r1_dash_ports.py`, `tests/parts/test_r1_frame.py`, `tests/parts/test_r1_nema23.py`, `tests/parts/test_r1_tools.py`, `tests/test_catalog.py`, `tests/test_r1_discovery.py`, `tests/kernel/test_m2d_plug.py`, `tests/cards/test_nema_motor.py`, `tests/mech/test_r1_chains.py`, `tests/mech/test_fuzz_covers_feet_chains.py`, `tests/test_meta.py` (none changes).

**Interfaces:**
- *Consumes:* Task 1's `cable_data` (`CABLES`, `CableSpec`, `cable()`), `_BoughtIn`, `Factor`, `catalog.lookup`.
- *Produces:* `Terminal` (`.allowance` a `Sourced` length, `.rating` amps or None, `.rating_source`, `.pins`), `TERMINALS`, `terminal(name)`, `PLAIN_END` (a 10mm typical allowance), `ITEMS`; `NemaSpec.lead` (a stock lead's catalogue name, "" for none); the `lead` ports (`Nema`: the connector keep-out's face, n −y; `Spindle`: its top, n +z; `Servo`: the case's far end, n +x), each typical; `ChainSpec.separator` (None for every catalogue chain); `DragChain.separator_t()` (a Quantity or None), `DragChain.clamps` (`(fixed, moving)`, each `"bracket"`, None or a frame port). Task 6 reads `clamps`, Task 5 `separator_t()`, Task 6 the terminals.

Decisions 15 to 18 and 38 hold the why. `CableSpec.__post_init__` (Task 1's) gains Decision 38's labelling of your own plain values.

- [ ] **Step 1: Write the failing tests.** `tests/parts/test_w1_catalog.py`:

````python
"""Cables and terminals in the catalogue (W1 spec §1, §2): each cable row the research's (od, g/m, k, the radius it
needs), each terminal's allowance and rating with its source, the stock leads, a cable or terminal of your own; the
`lead` ports where a bought part's cable leaves; a chain's separator and clamps; a Plug refuses a Terminal."""
import re

import pytest

from aicad import Assembly, Datum, Part, build, evaluate, mm
from aicad.catalog import lookup
from aicad.core.graph import ModelError
from aicad.parts import (CABLES, TERMINALS, CableSpec, DragChain, Nema, PartError, Servo, Spindle, Terminal, cable,
                         cable_data as cd, frame_data as fd, terminal)

RESEARCH = [  # the spec's table (the research's): od mm, g/m, k moving, the chain radius it needs
    ("CF9_3X014", 4.0, 15, 5, 20), ("CF9_INI_4X034", 5.0, 31, 5, 25), ("CF9_4X05", 5.5, 36, 5, 27.5),
    ("CF10_4X025C", 6.5, 52, 5, 32.5), ("CF10_4X05C", 7.0, 68, 5, 35), ("CF130UL_4G05", 6.5, 60, 7.5, 48.75),
    ("CF5_4G075", 7.0, 68, 6.8, 47.6), ("CF10_4G15C", 9.0, 144, 5, 45),
    ("LAPP_SERVO_FD796CP_4G15", 9.1, None, 7.5, 68.25), ("LAPP_UNITRONIC_FDCP_2X2X025", 6.6, None, 7.5, 49.5)]


@pytest.mark.parametrize("name, od, gm, k, need", RESEARCH)
def test_the_rows_are_the_researchs(name, od, gm, k, need):
    c = cable(name)
    assert c.od.value == od and c.k_moving.value == k and c.radius(True) == pytest.approx(need) and c.flex_rated
    assert (c.g_per_m is None) == (gm is None) and (gm is None or c.g_per_m.value == gm)
    assert c.k_fixed.value == (4.0 if name.startswith("LAPP") else 5.0)  # igus' conservative 5·d, LAPP's 4·d
    assert c.od.source.kind in ("maker", "public") and not c.typical


def test_cf130ul_keeps_the_2012_values_and_says_why():
    c = cable("CF130UL_4G05")
    assert (c.od.value, c.g_per_m.value) == (6.5, 60) and "6.0mm and 48g/m were not verified" in c.od.source.note


def test_the_stock_leads():
    a, b = cable("LEAD_17HS19"), cable("LEAD_23HS22")
    assert (a.stock.value, a.tolerance.value, b.stock.value, b.tolerance) == (1000, 15, 300, None)
    assert a.pins == ("A+", "A-", "B+", "B-") and a.colors == ("BK", "GN", "RD", "BU")
    assert not a.flex_rated and a.typical and a.od.source is cd.LEAD_OD and a.mm2 is None
    assert a.radius(True) == a.radius(False) == 40.0 and a.k_moving.source is cd.KABELSCHLEPP_10D


def test_a_chain_takes_cables_up_to_its_radius_over_k():
    """Spec §10: d_max = R/k at 5·d: 3.6, 5.0, 5.6, 7.6 and 9.6mm at R18, R25, R28, R38 and R48."""
    radii = sorted({c.r.value for c in fd.CHAINS.values()})
    assert radii == [18, 25, 28, 38, 48]
    assert [r / 5 for r in radii] == pytest.approx([3.6, 5.0, 5.6, 7.6, 9.6])
    fits = [n for n, c in CABLES.items() if c.flex_rated and c.radius(True) <= 18]
    assert fits == []  # the generic R18 carries no catalogued chain cable


def test_a_cable_of_your_own():
    plain = CableSpec("MY_LEAD", od=6 * mm, cores=4, flex_rated=False)
    assert plain.radius(True) == 60 and plain.k_moving.source is cd.KABELSCHLEPP_10D
    mine = CableSpec("MINE", od=6 * mm, cores=4, k_moving=7.5, k_fixed=4, source="its datasheet")
    assert mine.radius(False) == 24 and mine.k_moving.source.title == "its datasheet"
    assert mine.od.source.title == "its datasheet" and mine.od.typical  # every value of your own says where from
    lead = CableSpec("SG90_LEAD", od=3 * mm, cores=3, flex_rated=False, stock=250 * mm, source="stated: the servo's")
    assert lead.stock.value == 250 and lead.stock.source.title == "stated: the servo's" and lead.radius(False) == 30
    with pytest.raises(PartError, match=r"give k_moving= from its datasheet .* or flex_rated=False"):
        CableSpec("BAD", od=6 * mm, cores=4)
    with pytest.raises(PartError, match="od is its outer diameter, a length over 0"):
        CableSpec("BAD", od=0 * mm, cores=4, k_moving=5, k_fixed=5)


@pytest.mark.parametrize("name, allowance, rating, by", [
    ("JST_XH", 10, 3.0, "Digi-Key"), ("JST_PH", 10, 2.0, "JST ePH"), ("MICROFIT_3", 10, 5.0, "RS"),
    ("HARWIN_254", 10, None, None), ("GX16", 10, 5.0, "GX16"), ("FERRULE_05", 11, None, None),
    ("FERRULE_15", 15, None, None)])
def test_the_terminals(name, allowance, rating, by):
    t = terminal(name)
    assert t.allowance.value == allowance and t.rating == rating
    assert by is None or t.rating_source.title.startswith(by)
    assert t.allowance.typical == (name not in ("FERRULE_05", "FERRULE_15"))  # a crimp housing's 10mm is typical
    assert TERMINALS["GX16"].rating_source.kind == "typical" and "4 to 7A" in TERMINALS["GX16"].rating_source.note


def test_the_catalog_finds_them():
    names = lambda query: {getattr(i, "name", None) for i in lookup(query)}  # noqa: E731
    assert {"CF10_4X05C", "LEAD_17HS19"} <= names("cable") and "CF9_3X014" in names("chainflex")
    assert {"JST_XH", "FERRULE_05"} <= names("terminal") and "FERRULE_15" in names("ferrule")
    assert {"USB_C", "JST_XH", "GX16"} <= names("connector")  # both kinds
    assert "CF10_4X05C" in names("cf10")


def test_a_cables_catalog_line():
    from aicad.actions import catalog_item
    from aicad.profile import Profile

    out = catalog_item(cable("CF10_4G15C"), Profile())
    assert out["kind"] == "cable" and out["part"].startswith('Cable("CF10_4G15C", ends=')
    assert out["k_moving"] == "5 x d (igus chainflex catalogue 2012-06 (mirror))" and out["needs"] == "R45 in a chain"
    assert out["values"] == "datasheet" and out["import"] == "CF10_4G15C"
    lead = catalog_item(cable("LEAD_23HS22"), Profile())
    assert lead["values"] == "typical" and lead["section"] == "unpublished" and lead["weight"] == "unpublished: no mass"


def test_your_own_lines_make_one():
    from aicad.core.units import mm2
    from aicad.replies import CUSTOM_BY_KIND

    for kind, call in (("cable", "CableSpec"), ("terminal", "Terminal")):
        line = CUSTOM_BY_KIND[kind][0]
        start, depth = line.index(call + "("), 0
        for i in range(start, len(line)):
            depth += 1 if line[i] == "(" else -1 if line[i] == ")" else 0
            if depth == 0 and line[i] == ")":
                made = eval(line[start:i + 1], {"CableSpec": CableSpec, "Terminal": Terminal, "mm": mm, "mm2": mm2})
                break
        assert made.name.startswith("MY_"), line


def test_a_plug_cuts_a_connector_not_a_terminal():
    """Spec §1: Plug(connector=JST_XH) is refused, naming the difference."""
    from aicad.core.part import ParamError
    from aicad.kits.electronics import Plug

    with pytest.raises(ParamError) as err:
        Plug(connector=cd.JST_XH)
    assert "JST_XH is a Terminal (a cable's end: a crimp housing or a ferrule, no envelope): a Plug cuts a " \
           "Connector's envelope, like USB_C" in err.value.message, err.value.message


def test_a_nemas_cable_leaves_its_connector():
    """Spec §2: the lead port on the connector keep-out's face (rear, -y), n out of the motor."""
    motor = Nema(17, 40 * mm)
    frame = evaluate(motor).frame_of(motor.ports["lead"].ref)
    assert tuple(frame.origin) == pytest.approx((0, -(42.3 / 2 + 7), -40 + 11 / 2)) and \
        tuple(frame.n) == pytest.approx((0, -1, 0))
    assert Nema(23, model="23HS22-2804S").spec.lead == "LEAD_23HS22" and Nema(17, 40 * mm).spec.lead == ""
    assert Nema(17, 40 * mm, lead="LEAD_17HS19").spec.lead == "LEAD_17HS19"
    with pytest.raises(PartError, match=r"Nema lead 'CF9_4X05'.*stock leads LEAD_17HS19, LEAD_23HS22"):
        Nema(17, 40 * mm, lead="CF9_4X05")


def test_a_spindles_and_a_servos_cable_leave_them():
    spindle = Spindle("DC52_500W", nose=45 * mm)
    top = evaluate(spindle).frame_of(spindle.ports["lead"].ref)
    assert tuple(top.n) == pytest.approx((0, 0, 1)) and top.origin[2] == pytest.approx(spindle.spec.body_l.value)
    servo = Servo("SG90")
    side = evaluate(servo).frame_of(servo.ports["lead"].ref)
    assert tuple(side.n) == pytest.approx((1, 0, 0))


def test_a_chain_names_its_separator_and_its_clamps():
    assert fd.IGUS_08_CHAINS["IGUS_08_20_R38"].separator is None and fd.CHAIN_10X15.separator is None
    chain = DragChain("IGUS_08_20_R38", stroke=300 * mm, separator=1.5 * mm)
    assert chain.separator_t().value == 1.5 and DragChain("IGUS_08_20_R38").separator_t() is None
    assert chain.clamps == ("bracket", "bracket")
    with pytest.raises(PartError, match=r"clamps is \(fixed, moving\), each end's strain relief"):
        DragChain("IGUS_08_20_R38", clamps=("bracket",))
````

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/parts/test_w1_catalog.py -q -p no:randomly`
Expected: FAIL at collection (`ImportError: cannot import name 'TERMINALS' from 'aicad.parts'`).

- [ ] **Step 3: The terminals.** In `src/aicad/parts/cable_data.py`: the terminals' sources after `LEAD_OD`, the `Terminal` kind before `_cable`, its rows and lookups after `CABLES`, `ITEMS` and the exports (each rating the research's: Digi-Key's JST XH 3A, JST's PH 2A, RS's Micro-Fit 5A, the 43031 terminal's 8.5A noted, GX16's 5A typical; the ferrules' strip lengths Phoenix's; a housing's 10mm typical, SolidWorks' example):

````diff
diff --git a/src/aicad/parts/cable_data.py b/src/aicad/parts/cable_data.py
--- a/src/aicad/parts/cable_data.py
+++ b/src/aicad/parts/cable_data.py
@@ -1,5 +1,6 @@
-"""Cables (W1 spec §1): chain-rated cables (igus chainflex CF9, CF10, CF130.UL, CF5; LAPP's FD range) and the
-stepper motors' stock leads, each value with its source. A `CableSpec` of your own takes your cable's datasheet; a cable with none is
+"""Cables and what they end in (W1 spec §1): chain-rated cables (igus chainflex CF9, CF10, CF130.UL, CF5; LAPP's FD
+range), the stepper motors' stock leads, and the terminals at a cable's ends (crimp housings, a circular plug,
+ferrules), each value with its source. A `CableSpec` of your own takes your cable's datasheet; a cable with none is
 `CableSpec(..., flex_rated=False)` at 10·d (aicad's choice: Kabelschlepp's figure for standard continuous-flex cable).
 
 The numbers come from docs/superpowers/research/reports/Cable runs through drag chains.md and its notes
@@ -10,7 +11,7 @@ import math
 from dataclasses import dataclass, field
 from typing import ClassVar
 
-from aicad.cards._core import Source, sourced
+from aicad.cards._core import Source, Sourced, sourced
 from aicad.core.units import Quantity, mm, mm2, require, value_text
 from aicad.errors import caller_source
 from aicad.parts.data import PartError, _BoughtIn, _refuse
@@ -61,6 +62,25 @@ OZ_LEAD = Source("Oz Robotics, NEMA 23 23HS22-2804S (a reseller copy of StepperO
 LEAD_OD = Source("a stepper motor's stock lead's outside", "4mm: four UL1007 cores side by side", "typical",
                  note="assumed: no maker publishes a stock lead's bundle; it draws the lead and sets its 10 x d turn, "
                       "nothing else")
+DIGIKEY_XH = Source("Digi-Key, JST XH series", "2.5mm pitch, 3A AC/DC, 250V, 22 to 30 AWG", "public",
+                    url="https://www.digikey.ch/en/product-highlight/j/jst/xh-series-connectors")
+JST_PH_SOURCE = Source("JST ePH datasheet", "2.0mm pitch, 2A (AWG 24), 100V", "maker",
+                       url="https://www.jst.co.uk/downloads/series/ePH-H_(19-04-02).pdf",
+                       note="as summarised in the research's search, not opened")
+RS_MICROFIT = Source("RS, Molex Micro-Fit 3.0 headers (1671680)", "3.0mm pitch, up to 5A, 250V", "public",
+                     url="https://uk.rs-online.com/web/p/pcb-headers/1671680?gb=s",
+                     note="the 43031 crimp terminal is rated 8.5A (RS 6701863): the lower, the housing's, is taken")
+GX16_TYPICAL = Source("GX16 aviation connectors (sellers' listings)", "4-pin 5A/125V; GX16-2 7A; some 4A", "typical",
+                      url="https://www.olimex.com/Products/Components/Connectors/CONNECTOR-GX16-4/",
+                      note="no maker standard: sellers give 4 to 7A; 5A taken")
+PHOENIX_AI = Source("Phoenix Contact AI insulated ferrules (1200104 and the 1.5mm² size)", "0.5mm²: 11mm strip; "
+                    "1.5mm²: 15mm strip", "maker", url="https://www.phoenixcontact.com/us/products/1200104/pdf")
+STRIP_TYPICAL = Source("a crimp housing's cable allowance", "10mm per end (SolidWorks' 'Additional Internal Wire' in "
+                       "Solid Solutions' worked example)", "typical",
+                       url="https://www.solidsolutions.co.uk/how-to-calculate-wire-lengths-in-solidworks-electrical-"
+                           "routing/",
+                       note="no maker publishes a crimp housing's strip length (JST, Molex, Dupont): the research's "
+                            "default")
 
 
 @dataclass(frozen=True, repr=False)
@@ -99,6 +119,14 @@ class CableSpec(_BoughtIn):
         if not (math.isfinite(od.value) and 0 < od.value < 1000):
             raise PartError(f"CableSpec {self.name}: od is its outer diameter, a length over 0 (od=6*mm), got {od}",
                             source=source)
+        given = Source(self.source or "your own cable (no source given)", "given with CableSpec(...)", "typical",
+                       note="given with CableSpec(...)")
+        for what, dim in (("od", "length"), ("mm2", "area"), ("g_per_m", "linear density"), ("stock", "length"),
+                          ("tolerance", "length")):  # your own values: labelled given, their source your text
+            value = getattr(self, what)
+            if value is not None and not isinstance(value, Sourced):
+                object.__setattr__(self, what, sourced(require(value, dim, f"CableSpec {self.name} {what}", source),
+                                                       given))
         if isinstance(self.cores, bool) or not isinstance(self.cores, int) or self.cores < 1:
             raise PartError(f"CableSpec {self.name}: cores is how many conductors it has, a whole number (cores=4), "
                             f"got {value_text(self.cores)}", source=source)
@@ -145,6 +173,39 @@ class CableSpec(_BoughtIn):
         return out
 
 
+@dataclass(frozen=True, repr=False)
+class Terminal(_BoughtIn):
+    """What a cable ends in (W1): a crimp housing, a circular plug, a ferrule. `allowance` the cable length it takes
+    (strip and embedded, a `Sourced` length), `rating` amps per contact (a plain number, None: unpublished) and
+    `rating_source` its `Source`, `pins` (None: any count). A port names it as its hardware (`hardware=JST_XH`)."""
+
+    kind: ClassVar[str] = "terminal"
+    aliases: ClassVar[tuple[str, ...]] = ("terminal", "crimp", "housing", "ferrule", "connector")
+
+    name: str
+    allowance: Quantity
+    rating: float | None = None
+    rating_source: Source | None = None
+    pins: int | None = None
+    what: str = ""
+    source: str = field(default="", compare=False)
+
+    @property
+    def part(self) -> str:
+        return f'self.port("end", Datum.frame(...), hardware={self.name})'
+
+    def extra(self) -> dict:
+        out = {"what": self.what} if self.what else {}
+        if self.rating is None:
+            out["rating"] = "unpublished: not checked"
+        else:
+            out["rating"] = f"{self.rating:g}A per contact ({self.rating_source.title}"
+            out["rating"] += ", typical)" if self.rating_source.kind == "typical" else ")"
+        if self.pins is not None:
+            out["pins"] = self.pins
+        return out
+
+
 def _cable(name, od, cores, mm2_, g_m, k, src, *, od_src=None, k_src=None, k_fixed=None, fixed_src=IGUS_FIXED,
            flex=True, shielded=False, life=(), life_src=None, stock=None, tolerance=None, stock_src=None, colors=(),
            pins=()) -> CableSpec:
@@ -180,6 +241,23 @@ CABLES = {c.name: c for c in (
 )}
 
 
+def _terminal(name, allowance, src, rating=None, rating_src=None, pins=None, what="") -> Terminal:
+    return Terminal(name, sourced(allowance * mm, src), rating, rating_src, pins, what)
+
+
+TERMINALS = {t.name: t for t in (
+    _terminal("JST_XH", 10, STRIP_TYPICAL, 3.0, DIGIKEY_XH, what="a 2.5mm crimp housing (boards' motor sockets)"),
+    _terminal("JST_PH", 10, STRIP_TYPICAL, 2.0, JST_PH_SOURCE, what="a 2.0mm crimp housing"),
+    _terminal("MICROFIT_3", 10, STRIP_TYPICAL, 5.0, RS_MICROFIT, what="a Molex Micro-Fit 3.0 crimp housing"),
+    _terminal("HARWIN_254", 10, STRIP_TYPICAL, pins=4,
+              what="the 17HS19's lead's 2.54mm 4-pin housing (StepperOnline drawing); no rating published"),
+    _terminal("GX16", 10, STRIP_TYPICAL, 5.0, GX16_TYPICAL, what="a GX16 aviation plug"),
+    _terminal("FERRULE_05", 11, PHOENIX_AI, what="a Phoenix AI ferrule for 0.5mm², into a screw terminal"),
+    _terminal("FERRULE_15", 15, PHOENIX_AI, what="a Phoenix AI ferrule for 1.5mm², into a screw terminal"),
+)}
+PLAIN_END = sourced(10 * mm, STRIP_TYPICAL)  # a port with no terminal, or a panel Connector (USB_C): its allowance
+
+
 def cable(name: str = "CF10_4X05C") -> CableSpec:
     key = name.strip().upper() if isinstance(name, str) else None
     if key not in CABLES:
@@ -189,5 +267,16 @@ def cable(name: str = "CF10_4X05C") -> CableSpec:
     return CABLES[key]
 
 
+def terminal(name: str = "JST_XH") -> Terminal:
+    key = name.strip().upper() if isinstance(name, str) else None
+    if key not in TERMINALS:
+        _refuse("Terminal", name, ", ".join(TERMINALS) + " (aicad catalog terminal)",
+                'Terminal("MY_PLUG", allowance=12*mm, rating=4.0, rating_source=Source(...), pins=4)')
+    return TERMINALS[key]
+
+
+ITEMS = [*CABLES.values(), *TERMINALS.values()]
 globals().update(CABLES)
-__all__ = ["CABLES", "CableSpec", "cable", *CABLES]
+globals().update(TERMINALS)
+__all__ = ["CABLES", "CableSpec", "ITEMS", "PLAIN_END", "TERMINALS", "Terminal", "cable", "terminal", *CABLES,
+           *TERMINALS]
````

- [ ] **Step 4: The catalogue, the hints and the Plug.**

````diff
diff --git a/src/aicad/catalog/__init__.py b/src/aicad/catalog/__init__.py
--- a/src/aicad/catalog/__init__.py
+++ b/src/aicad/catalog/__init__.py
@@ -584,15 +584,16 @@ def import_name(item: object) -> str | None:
 
 def all_items() -> list[object]:
     """The catalog's items, then the bought-in parts' (`aicad.parts.data.ITEMS`, D1; `aicad.parts.drive_data.ITEMS`,
-    G2b; `aicad.parts.screw_data.ITEMS`, `aicad.parts.frame_data.ITEMS` and `aicad.parts.tool_data.ITEMS`, R1), read
-    when called: the catalog never imports `aicad.parts` while it loads."""
+    G2b; `aicad.parts.screw_data.ITEMS`, `aicad.parts.frame_data.ITEMS` and `aicad.parts.tool_data.ITEMS`, R1;
+    `aicad.parts.cable_data.ITEMS`, W1), read when called: the catalog never imports `aicad.parts` while it loads."""
+    from aicad.parts.cable_data import ITEMS as CABLES
     from aicad.parts.data import ITEMS as BOUGHT_IN
     from aicad.parts.drive_data import ITEMS as DRIVES
     from aicad.parts.frame_data import ITEMS as FRAMES
     from aicad.parts.screw_data import ITEMS as SCREWS
     from aicad.parts.tool_data import ITEMS as TOOLS
 
-    return [*ITEMS, *BOUGHT_IN, *DRIVES, *SCREWS, *FRAMES, *TOOLS]
+    return [*ITEMS, *BOUGHT_IN, *DRIVES, *SCREWS, *FRAMES, *TOOLS, *CABLES]
 
 
 def lookup(query: str) -> list[object]:
````

````diff
diff --git a/src/aicad/replies.py b/src/aicad/replies.py
--- a/src/aicad/replies.py
+++ b/src/aicad/replies.py
@@ -546,6 +546,12 @@ CUSTOM_BY_KIND = {
                    'half the travel; tray= the part its lower run rests on)'],
     "board": ['your own: Board(spec=BoardSpec(name="my_board", length=60*mm, width=55*mm, thickness=1.6*mm, '
               'hole_d=3.2*mm, screw=M3, parts_h=14*mm, holes=((3.5*mm, 3.5*mm), ...), source="your board\'s drawing"))'],
+    # W1: a cable and a terminal of your own
+    "cable": ['your own: CableSpec(name="MY_CABLE", od=6*mm, cores=4, k_moving=7.5, k_fixed=4, mm2=0.5*mm2, '
+              'source="its datasheet"), then Cable(spec, ends=(a, b))  (flex_rated=False with no k for a cable with '
+              'no datasheet: 10 x d, aicad\'s choice, and cables_ok warns it is unrated)'],
+    "terminal": ['your own: Terminal(name="MY_PLUG", allowance=12*mm, rating=4.0, pins=4, source="its datasheet")  '
+                 '(a port\'s hardware=: its allowance is the cable length it takes, rating amps per contact)'],
 }
 
 
````

````diff
diff --git a/src/aicad/kits/electronics.py b/src/aicad/kits/electronics.py
--- a/src/aicad/kits/electronics.py
+++ b/src/aicad/kits/electronics.py
@@ -55,6 +55,19 @@ class Plug(Tool):
     counterbore: Length = 0 * mm  # how far the overmold's box runs on over the tip; its tip_length: to the mouth
     approach = "-z"
 
+    def __init__(self, **params):
+        given = params.get("connector")
+        if given is not None and not isinstance(given, Connector):  # W1: a Terminal has no envelope to cut
+            from aicad.core.part import ParamError
+            from aicad.core.units import value_text
+            from aicad.errors import caller_source
+
+            what = f"{given.name} is a {type(given).__name__}" if hasattr(given, "name") else value_text(given)
+            raise ParamError(f"Plug connector: {what} (a cable's end: a crimp housing or a ferrule, no envelope): a "
+                             f"Plug cuts a Connector's envelope, like USB_C (aicad catalog connector lists both kinds)",
+                             source=caller_source())
+        super().__init__(**params)
+
     def build(self):
         c = self.connector
         source = self.__dict__.get("_call_source") or type(self)._source  # the Plug(...) line
````

- [ ] **Step 5: The motors' leads and the lead ports.**

````diff
diff --git a/src/aicad/parts/data.py b/src/aicad/parts/data.py
--- a/src/aicad/parts/data.py
+++ b/src/aicad/parts/data.py
@@ -347,6 +347,7 @@ class NemaSpec(_BoughtIn):
     screw_source: Source | None = None  # why `screw` is the one it is, where its drawing does not name it (assumed)
     model: str = ""  # R1: a NEMA 23's catalogue model (drive_data.NEMA23_MODELS)
     brake: Quantity | None = None  # R1: a power-off brake's static torque (None: none)
+    lead: str = ""  # W1: its stock lead's catalogue name (aicad.parts.cable_data: LEAD_23HS22), "" for none
 
     @property
     def name(self) -> str:
@@ -390,6 +391,8 @@ class NemaSpec(_BoughtIn):
                     f" ({self.torque.twin}'s curves)" if self.torque.twin else "")
         if self.brake is not None:
             out["brake"] = f"{self.brake}"
+        if self.lead:
+            out["lead"] = self.lead
         return out
 
 
@@ -405,16 +408,20 @@ _DEFAULT_LENGTH = {14: 36, 17: 40, 23: 55}
 
 
 def nema(size: int = 17, length: Quantity | None = None, torque: Quantity | None = None,
-         inertia: Quantity | None = None, *, model: str | None = None, brake: Quantity | None = None) -> NemaSpec:
+         inertia: Quantity | None = None, *, model: str | None = None, brake: Quantity | None = None,
+         lead: str | None = None) -> NemaSpec:
     """A NEMA 14, 17 or 23 stepper of body `length` (one of the drawings' families; default 36, 40 and 55mm): at its
     default length the module's `NEMA14`, `NEMA17` or `NEMA23` itself. `torque` (holding, N·m) and `inertia` (rotor,
     g·cm²) from your motor's datasheet replace the table's (G2b: NEMA 17 at 34, 40 and 48mm has one). R1: a NEMA 23
     `model` ("23HS22-2804S", ...: `drive_data.NEMA23_MODELS`) brings its length, shaft, torque and pull-out curves by
-    supply (and a braked model its brake); `brake` a power-off brake's static torque from your datasheet."""
+    supply (and a braked model its brake); `brake` a power-off brake's static torque from your datasheet. W1: `lead` its
+    stock lead's catalogue name (`"LEAD_17HS19"`; a NEMA 23 model names its own)."""
     if model is not None:
         spec = _model23(size, model, length)
     else:
         spec = _nema(size, length)
+    if lead is not None:
+        spec = dataclasses.replace(spec, lead=_lead(lead))
     if brake is not None:
         brake = require(brake, "torque", "Nema brake", caller_source())
         if brake.value < 0:  # batch 7 (audit m10)
@@ -423,12 +430,24 @@ def nema(size: int = 17, length: Quantity | None = None, torque: Quantity | None
         spec = dataclasses.replace(spec, brake=brake)
     if torque is not None or inertia is not None:
         return dataclasses.replace(spec, torque=_torque(spec, torque, inertia))
-    if model is not None or brake is not None:
+    if model is not None or brake is not None or lead is not None:
         return spec
     constant = _NEMA.get(size) if isinstance(size, int) else None
     return constant if constant is not None and spec == constant else spec
 
 
+def _lead(name) -> str:
+    """A stock lead's catalogue name (W1: a `CableSpec` with a `stock` length), else `bad-part` naming them."""
+    from aicad.parts.cable_data import CABLES
+
+    key = name.strip().upper() if isinstance(name, str) else None
+    if key not in CABLES or CABLES[key].stock is None:
+        leads = ", ".join(k for k, c in CABLES.items() if c.stock is not None)
+        _refuse("Nema lead", name, f"stock leads {leads}", 'CableSpec(name="MY_LEAD", od=4*mm, cores=4, flex_rated=False, '
+                'stock=500*mm, source="its drawing") registered as your own, or no lead=')
+    return key
+
+
 def _model23(size, model, length=None) -> NemaSpec:
     """A NEMA 23 catalogue model's spec (R1): NEMA 23's face, the model's length, shaft, torque and brake."""
     from aicad.parts.drive_data import NEMA23_MODELS, nema23_model
@@ -450,7 +469,7 @@ def _model23(size, model, length=None) -> NemaSpec:
                 f"with no model")
     base = _nema(23, None)
     return dataclasses.replace(base, length=found.length, lengths=(found.length,), shaft=found.shaft,
-                               torque=found.torque, model=found.name, brake=found.brake)
+                               torque=found.torque, model=found.name, brake=found.brake, lead=found.lead)
 
 
 def _torque(spec, torque, inertia):
````

````diff
diff --git a/src/aicad/parts/drive_data.py b/src/aicad/parts/drive_data.py
--- a/src/aicad/parts/drive_data.py
+++ b/src/aicad/parts/drive_data.py
@@ -1011,21 +1011,22 @@ class Nema23Model:
     shaft: Quantity
     torque: MotorTorque
     brake: Quantity | None = None
+    lead: str = ""  # W1: its stock lead's catalogue name (aicad.parts.cable_data), "" for none published
 
 
-def _model(name, length, shaft, holding, amps, ohm, mh, rotor, src, rotor_src, curves, twin="", brake=False):
+def _model(name, length, shaft, holding, amps, ohm, mh, rotor, src, rotor_src, curves, twin="", brake=False, lead=""):
     curve_src = NOVANTA_23 if not twin else TWIN
     torque = MotorTorque(sourced(holding * N * m, src), sourced(rotor * g * CM2, rotor_src), amps, ohm, mh, None,
                          curve_src, curves=curves, twin=twin)
     return Nema23Model(name, sourced(length * mm, src), sourced(shaft * mm, src), torque,
-                       sourced(holding * N * m, BRAKE_TYPICAL) if brake else None)
+                       sourced(holding * N * m, BRAKE_TYPICAL) if brake else None, lead)
 
 
 NEMA23_MODELS = {m.name: m for m in (
     _model("23HS22-2804S", 56, 6.35, 1.2, 2.8, 0.9, 2.5, 260, STEPPERONLINE, ROTOR_23_TYPICAL, M2222_CURVES,
-           "M-2222-3.0"),
+           "M-2222-3.0", lead="LEAD_23HS22"),
     _model("23HS30-2804S", 76.5, 6.35, 1.9, 2.8, 1.17, 4.36, 500, STEPPERONLINE, STEPPERONLINE, M2231_CURVES,
-           "M-2231-3.0"),
+           "M-2231-3.0", lead="LEAD_23HS22"),
     _model("PKP268D28AA", 76, 8, 2.26, 2.8, 1.23, 4.4, 494, ORIENTAL_PKP_AA, ORIENTAL_PKP_AA, M2231_CURVES,
            "M-2231-3.0"),
     _model("PKP268D28M-L", 112.5, 8, 2.26, 2.8, 1.23, 4.4, 640, ORIENTAL_PKP, ORIENTAL_PKP, M2231_CURVES,
````

````diff
diff --git a/src/aicad/parts/motors.py b/src/aicad/parts/motors.py
--- a/src/aicad/parts/motors.py
+++ b/src/aicad/parts/motors.py
@@ -22,7 +22,8 @@ class Nema(Part):
     the D-flat the shaft's last `flat_length` facing +y, the connector's keep-out at the rear on −y. Ports: `face`
     (the flange face, n +z: `joint(self.plate.seat, self.motor.face)`), `shaft` (the boss face on the axis, n along the
     shaft), `shaft_tip`, `screws` (the tapped holes, the Holes `screw_holes`: `screw_fits(M3, 8*mm, through=plate.holes,
-    into=motor.screw_holes)`).
+    into=motor.screw_holes)`), `lead` (W1: where its cable leaves, the connector keep-out's face, n out of the motor:
+    a `Cable`'s end). `lead=` names its stock lead (`Nema(17, 40*mm, lead="LEAD_17HS19")`; a NEMA 23 model's own).
     R1: a NEMA 23 `model` (`Nema(23, model="23HS22-2804S")`, `Nema(23, model="PKP268D28M-L")`: `aicad catalog
     nema23`) brings its length, shaft, holding torque, rotor inertia and Novanta's pull-out curves by supply (read by
     `drives(..., supply=)`), a braked model its `spec.brake`; `brake=` a power-off brake's static torque from your
@@ -38,11 +39,12 @@ class Nema(Part):
     material = "stepper_motor"
     spec: NemaSpec = nema(17)
 
-    def __init__(self, size=None, length=None, torque=None, inertia=None, *, model=None, brake=None, **params):
-        if any(v is not None for v in (size, length, torque, inertia, model, brake)):
+    def __init__(self, size=None, length=None, torque=None, inertia=None, *, model=None, brake=None, lead=None,
+                 **params):
+        if any(v is not None for v in (size, length, torque, inertia, model, brake, lead)):
             # a model with no size is refused naming Nema(23, model=...): the models are NEMA 23s
             params["spec"] = nema(17 if size is None and model is None else size, length, torque, inertia,
-                                  model=model, brake=brake)
+                                  model=model, brake=brake, lead=lead)
         super().__init__(**params)
 
     def build(self):
@@ -66,6 +68,9 @@ class Nema(Part):
                                   _plain(s.flat_length))
         w, h, proud = (_plain(c) for c in s.connector)
         self.connector = Box(w, proud, h).at(0 * mm, -(f / 2 + proud / 2), -L)
+        # W1: where its cable leaves, the connector keep-out's outer face, n out of the motor (typical: MOONS' callouts
+        # put the exit there; no drawing gives the spot)
+        self.lead_frame = Datum.frame(at=(0 * mm, -(f / 2 + proud), -L + h / 2), normal="-y")
         if s.tapped is not None:
             self.screw_holes = Holes(tapped(s.screw), _plain(s.tapped), at=s.pattern()).through(self.body.top)
         else:  # NEMA 23 (R1): the drawing's Ø5.0 for its screw (M4), from the flange's back: the bolt's head behind
@@ -78,6 +83,7 @@ class Nema(Part):
         self.port("shaft", self.shaft_frame)
         self.port("shaft_tip", self.tip_frame)
         self.port("screws", self.screw_holes, **_screw_hardware(s.screw))
+        self.port("lead", self.lead_frame)
 
 
 class Coupler(Part):
````

````diff
diff --git a/src/aicad/parts/tools.py b/src/aicad/parts/tools.py
--- a/src/aicad/parts/tools.py
+++ b/src/aicad/parts/tools.py
@@ -85,9 +85,11 @@ class Spindle(Part):
         self.clamp_frame = Datum.frame(normal="+z")
         self.nut_frame = Datum.frame(at=(0 * mm, 0 * mm, -nose), normal="-z")
         self.top_frame = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.body_l)), normal="+z")
+        self.lead_frame = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.body_l)), normal="+z")  # W1 (typical)
         self.port("clamp", self.clamp_frame, hardware=s)
         self.port("nut", self.nut_frame)
         self.port("top", self.top_frame)
+        self.port("lead", self.lead_frame)
 
 
 class EndMill(Part):
````

````diff
diff --git a/src/aicad/parts/servos.py b/src/aicad/parts/servos.py
--- a/src/aicad/parts/servos.py
+++ b/src/aicad/parts/servos.py
@@ -54,9 +54,13 @@ class Servo(Part):
         self.tab_holes = Holes(clearance(drawn, "close"), at=[xyz(x=xc - half, y=0 * mm), xyz(x=xc + half, y=0 * mm)]
                                ).through(self.tab_plane)
         self.shaft_frame = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.shaft_h)), normal="+z")
+        # W1: where its lead leaves, the case's far end from the shaft, 4mm over its base, n out (typical: no drawing
+        # places it)
+        self.lead_frame = Datum.frame(at=(L - end, 0 * mm, 4 * mm), normal="+x")
         self.port("tabs", self.tab_holes, hardware=M2)
         self.port("shaft", self.shaft_frame, hardware=s)
         self.port("base", self.body.bottom)
+        self.port("lead", self.lead_frame)
 
 
 class ServoHorn(Part):
````

- [ ] **Step 6: The chain's separator and clamps.**

````diff
diff --git a/src/aicad/parts/frame_data.py b/src/aicad/parts/frame_data.py
--- a/src/aicad/parts/frame_data.py
+++ b/src/aicad/parts/frame_data.py
@@ -339,7 +339,8 @@ GENERIC_CHAIN = Source("a generic 10 x 15mm drag chain (VXB)", "inner 10 x 15, o
 class ChainSpec(_BoughtIn):
     """A cable drag chain: inner `inner_h` x `inner_w`, outer `outer_h` x `outer_w`, `pitch` per link (None:
     unpublished, a parameter), bend radius `r` (to its pitch line), bend height `bend_h` (outer to outer), `k` the
-    length's add-on for its bend (None: π·R + 2·pitch); its clearance over the bend `clearance`."""
+    length's add-on for its bend (None: π·R + 2·pitch); its clearance over the bend `clearance`; W1: `separator` a
+    separator's thickness (None: unpublished, as series 08's is: cables_ok's width rule then gives its bound)."""
 
     kind: ClassVar[str] = "drag_chain"
     aliases: ClassVar[tuple[str, ...]] = ("drag chain", "cable chain", "energy chain", "e-chain", "cable carrier")
@@ -354,6 +355,7 @@ class ChainSpec(_BoughtIn):
     clearance: Quantity
     pitch: Quantity | None = None
     k: Quantity | None = None
+    separator: Quantity | None = None  # W1: a separator's thickness; None: unpublished (series 08, the generic chain)
     source: str = field(default="", compare=False)
 
     @property
````

````diff
diff --git a/src/aicad/parts/frame.py b/src/aicad/parts/frame.py
--- a/src/aicad/parts/frame.py
+++ b/src/aicad/parts/frame.py
@@ -203,6 +203,19 @@ END_GAP = 0.01 * mm  # a chain's ends stop this short of its ports: a bracket th
 MIN_PITCH = 1 * mm  # batch 10 (fuzz B17): aicad's bound on a generic chain's link, not a maker's number
 
 
+def _clamps(name: str, clamps, source) -> tuple:
+    """`DragChain(clamps=(fixed, moving))` (W1): each "bracket", None or a frame port, else `bad-part`."""
+    from aicad.core.part import Port
+
+    ok = isinstance(clamps, (tuple, list)) and len(clamps) == 2 and all(
+        c == "bracket" or c is None or (isinstance(c, Port) and c.kind == "frame") for c in clamps)
+    if not ok:
+        raise PartError(f"DragChain(\"{name}\") clamps is (fixed, moving), each end's strain relief: \"bracket\" (the "
+                        f"bracket's own clamp, the default), None (none) or a frame port of an external clamp, got "
+                        f"{value_text(clamps)}", source=source)
+    return tuple(clamps)
+
+
 class DragChain(Part):
     """A cable drag chain, whole (`DragChain("IGUS_08_20_R38", stroke=300*mm, position=0*mm, tray=self.beam)`, R1
     batch 7): its lower run from its fixed end along +x, resting on z = 0 (its tray), its bend, a half ring of its
@@ -216,8 +229,10 @@ class DragChain(Part):
     child part: the beam or the trough under it) is what the lower run rests on: their contact is not a collision
     (swept with the chain lifted 0.01mm off it); every other contact is. Its ends stop 0.01mm short of its ports, so a
     bracket on a port does not touch it. Ports `fixed` (the fixed end, at its section's middle, n -x) and `moving`
-    (the moving end's, as built, n -x). An envelope: solid PA, about 0.61kg/m on an 08.20, near igus' 0.21 to
-    0.37kg/m plus its 0.3kg/m cable fill."""
+    (the moving end's, as built, n -x); a `Cable` rides the chain from one to the other (W1). W1: `separator=` a
+    separator's thickness (0: its spec's, None for series 08); `clamps=(fixed, moving)` each end's strain relief,
+    "bracket" (the bracket's own clamp, the default), None or an external clamp's frame port. An envelope: solid PA,
+    about 0.61kg/m on an 08.20, near igus' 0.21 to 0.37kg/m plus its 0.3kg/m cable fill."""
 
     process = "none"
     material = "pa"  # igus PA: a solid envelope of its outer section (about the chain plus a typical cable fill)
@@ -225,8 +240,9 @@ class DragChain(Part):
     stroke: Length = 300 * mm
     pitch: Length = 0 * mm  # 0: the spec's
     position: Length = 0 * mm  # the moving end as built, from mid-stroke (the fixed end's x)
+    separator: Length = 0 * mm  # W1: a separator's thickness; 0: the spec's (series 08's is unpublished)
 
-    def __init__(self, name=None, *, tray=None, **params):
+    def __init__(self, name=None, *, tray=None, clamps=("bracket", "bracket"), **params):
         source = caller_source()
         if name is not None:
             params["spec"] = drag_chain(name)
@@ -235,7 +251,8 @@ class DragChain(Part):
             raise PartError(f"DragChain(\"{self.spec.name}\") tray is the part its lower run rests on, a child part "
                             f"like tray=self.beam, got {value_text(tray)}", source=source)
         object.__setattr__(self, "_tray", tray)
-        for what in ("stroke", "pitch", "position"):  # batch 10 (fuzz B17, B18, B21): finite, and a sane size
+        object.__setattr__(self, "_clamps", _clamps(self.spec.name, clamps, source))
+        for what in ("stroke", "pitch", "position", "separator"):  # batch 10 (fuzz B17, B18, B21): a sane size
             check_size(getattr(self, what), f"DragChain(\"{self.spec.name}\") {what}", source)
         if not self.stroke.value > 0:  # batch 7 (m10)
             raise PartError(f"DragChain(\"{self.spec.name}\") stroke is its moving end's travel, a length over 0: "
@@ -270,6 +287,19 @@ class DragChain(Part):
         """The part its lower run rests on (`tray=`), or None."""
         return self._tray
 
+    @property
+    def clamps(self) -> tuple:
+        """`(fixed, moving)` (W1): each end's strain relief, "bracket" (the bracket's integrated clamp: igus' chainflex
+        practice, the default), None (removed) or a frame port (an external clamp the cables pass just outside the
+        bracket)."""
+        return self._clamps
+
+    def separator_t(self) -> Quantity | None:
+        """A separator's thickness (W1): `separator=`, else its spec's, else None (unpublished)."""
+        if self.separator.value > 0:
+            return self.separator
+        return self.spec.separator
+
     def _within(self, p: float, what: str, source) -> None:
         """Refuse a moving end's place outside ±stroke/2 from mid-stroke (batch 7, m15): igus' length covers that."""
         half = self.stroke.value / 2
````

- [ ] **Step 7: Run the tests.**

Run: `uv run pytest tests/parts/test_w1_catalog.py -q -p no:randomly`
Expected: 28 passed.

Run: `uv run pytest tests/parts/test_bodies.py tests/parts/test_catalog.py tests/parts/test_data.py tests/parts/test_drive_bodies.py tests/parts/test_drive_catalog.py tests/parts/test_drive_data.py tests/parts/test_r1_dash_ports.py tests/parts/test_r1_frame.py tests/parts/test_r1_nema23.py tests/parts/test_r1_tools.py tests/test_catalog.py tests/test_r1_discovery.py tests/kernel/test_m2d_plug.py tests/cards/test_nema_motor.py tests/mech/test_r1_chains.py tests/mech/test_fuzz_covers_feet_chains.py tests/test_meta.py -q -p no:randomly`
Expected: all pass.

- [ ] **Step 8: Commit.**

```bash
git add src/aicad/parts/cable_data.py src/aicad/catalog/__init__.py src/aicad/replies.py src/aicad/kits/electronics.py \
  src/aicad/parts/data.py src/aicad/parts/drive_data.py src/aicad/parts/motors.py src/aicad/parts/tools.py \
  src/aicad/parts/servos.py src/aicad/parts/frame_data.py src/aicad/parts/frame.py tests/parts/test_w1_catalog.py
git commit -m "W1 Task 2: terminals (JST XH and PH, Micro-Fit, Harwin, GX16, ferrules) in the catalogue, lead ports on motors, spindles and servos, a NEMA's stock lead, a chain's separator and clamps; Plug refuses a Terminal

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 3: Waypoints at any depth: the gate, junctions, the refusals, reach at a pose, a swing (model: most capable)

**Files:**
- Modify: `src/aicad/kernel/cables.py` (`gate`: A1's export rule at the cable, before its body is built), `src/aicad/kernel/access.py` (`_moved_belts`: a cable whose holders a `reach(at=)` pose moves is placed there), `src/aicad/kits/mech/checks.py` (`_swing_turns` re-solves a cable on the swing's parts), `src/aicad/kernel/lint.py` (`_belt_ports`: a cable's ends and clips are used ports, Decision 35).
- Create: `tests/mech/test_w1_depth.py`.
- Run also: `tests/mech/test_w1_cable_turns.py`, `tests/mech/test_swing.py`, `tests/mech/test_r1_belt_ports.py`, `tests/reach/test_reach.py`, `tests/reach/test_g2b_reach.py`, `tests/reach/test_a1_reach.py`, `tests/reach/test_r1_reach.py`, `tests/test_gap_check.py`, `tests/test_compare.py`, `tests/kernel/test_lint.py` (none changes).

**Interfaces:**
- *Consumes:* Task 1's `solve_cable`, `cable_plan`, `stop_way`, `_deformable`, `_held_by`, `_moving_belts`, `_belt_pairs`; `aicad.core.part.export_gap`, `export_hint` (A1).
- *Produces:* `kernel.cables.gate(built, cable)` (raises `bad-cable` with A1's words); `turns` over a swing with cables; `reach(at=)` with cables posed. The refusals of `Cable(...)` and `end_sense` (Task 1's code) pinned.

Spec §3's four rules for waypoints at depth, and Decisions 7 to 10. The spec's "an assembly's own port": R1 batch 9 made `turns` move it (`_assemblies`, `_leaf_keys`), so a cable takes it with no refusal.

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_w1_depth.py` (the feasibility's machine, `probes/feasibility/probe_frames.py`, as fixtures):

````python
"""A cable's waypoints at any depth (W1 spec §3): the feasibility's machine as a test. The root holds X (placed
axis="-y"), X holds Z (turned 90deg on X's plate) and a drag chain on its bed; a cable runs from a port Z's plate
forwards up through X to a board on the root, through X's chain. At the root's `turns` steps and at `Slide.to()`
poses its waypoints land where a rebuild with those positions puts them; keyed by the forwarding assembly the
forwarded port would stay put, and read through its Roll the chain's moving bracket would be 75mm off (both pinned
as the bugs they were). The gate: a waypoint behind an unexported child is `bad-cable` in A1's words; a frame port
forwarded level by level passes. Junctions, the declaration's refusals, reach at a pose, and a swing."""
import math

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, deg, evaluate, mm, reach
from aicad.checks import combine
from aicad.core.part import port_origin
from aicad.kernel.cables import solve_cable, stop_way
from aicad.kernel.measure import _step_moves
from aicad.kernel.units import rel
from aicad.kits import mech
from aicad.kits.mech.checks import _grid_step
from aicad.parts import Cable, CableError, DragChain


class Block(Part):
    process = "none"
    material = "aluminium_6061"
    l: Length = 50 * mm
    w: Length = 50 * mm
    h: Length = 10 * mm

    def build(self):
        self.body = Box(self.l, self.w, self.h)
        self.lead_frame = Datum.frame(at=(0 * mm, self.w / 2, self.h / 2), normal="+y")
        self.port("lead", self.lead_frame)


class Inner(Assembly):
    pos: Length = 0 * mm

    def build(self):
        self.bed = Block(l=200 * mm, w=60 * mm, h=10 * mm)
        self.plate = Block(l=60 * mm, w=60 * mm, h=10 * mm).at(self.pos, 0 * mm, 10 * mm)
        self.slide = mech.Slide(self.plate, along="+x", range=(-40 * mm, 40 * mm), at=self.pos)
        self.port("travel", self.slide)
        self.port("plate", self.plate)
        self.port("bed", self.bed)
        self.port("lead_fwd", self.plate.lead)


class Outer(Assembly):
    pos: Length = 0 * mm
    z_pos: Length = 0 * mm
    private = False  # a cable of its own reading Z's bed (Inner exports it)

    def build(self):
        self.bed = Block(l=500 * mm, w=80 * mm, h=20 * mm)
        self.plate = Block(l=120 * mm, w=120 * mm, h=10 * mm).at(self.pos, 0 * mm, 20 * mm)
        self.z = Inner(pos=self.z_pos).at(self.pos, 0 * mm, 30 * mm, turn=90 * deg)
        self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm, position=self.pos, tray=self.bed).at(
            0 * mm, -60 * mm, 20 * mm)
        self.slide = mech.Slide(self.plate, along="+x", range=(-150 * mm, 150 * mm), at=self.pos,
                                carried=[self.z], chains=[self.chain])
        self.port("travel", self.slide)
        self.port("ztravel", self.z.travel)
        self.port("plate", self.plate)
        self.port("z", self.z)
        self.port("chain", self.chain)
        self.port("lead_fwd", self.z.lead_fwd)
        if self.private:
            self.hop = Cable("CF9_4X05", ends=(self.z.bed.lead, self.plate.lead))


class Root(Assembly):
    x_pos: Length = 0 * mm
    z_pos: Length = 0 * mm
    deep = False  # the cable starts at x.z.bed.lead, which X does not export
    outer = Outer

    def build(self):
        self.base = Block(l=600 * mm, w=600 * mm, h=10 * mm)
        self.x = self.outer(pos=self.x_pos, z_pos=self.z_pos).at(10 * mm, 50 * mm, 100 * mm, axis="-y")
        self.board = Block(l=80 * mm, w=60 * mm, h=5 * mm).at(-200 * mm, -200 * mm, 10 * mm)
        start = self.x.z.bed.lead if self.deep else self.x.lead_fwd
        self.cable = Cable("CF10_4X05C", ends=(start, self.board.lead), via=[self.x.chain])


@pytest.fixture(scope="module")
def machine():
    root = Root()
    return root, evaluate(root)


POSES = [(-150.0, -40.0), (150.0, 40.0), (75.0, -10.0)]


def _rebuilt(root, x, z, plan):
    """The machine rebuilt at x, z (the `-o` way), its cable solved under the built machine's plan (the bracket it
    enters by is read as built, Decision 9: a rebuild elsewhere would read its own)."""
    import dataclasses

    again = Root(x_pos=x * mm, z_pos=z * mm)
    built = evaluate(again)
    old, new = id(root.x.chain), id(again.x.chain)
    same = dataclasses.replace(plan, enter={new: plan.enter[old]}, slot={new: plan.slot[old]})
    return solve_cable(built, again.cable, None, same)


def _ways(solved) -> list:
    out = []
    for f in solved.free:
        out += [f.way_a, f.way_b]
    return out


@pytest.mark.parametrize("x, z", POSES)
def test_at_turns_steps_the_waypoints_land_where_a_rebuild_puts_them(machine, x, z):
    """Spec §3, §10: a forwarded port (twice), X's chain's brackets, the board's port, at the root's grid steps."""
    from aicad.kernel.cables import cable_plan

    root, built = machine
    sweep = mech.turns(root, [root.x.travel, root.x.ztravel])
    slides = [root.x.travel.ref, root.x.ztravel.ref]
    moves = _step_moves(built, sweep.sweeps[0], _grid_step(slides, (x, z))[1])
    plan = cable_plan(built, root.cable)
    swept = solve_cable(built, root.cable, moves, plan)
    rebuilt = _rebuilt(root, x, z, plan)
    for got, want in zip(_ways(swept), _ways(rebuilt)):
        assert got.point == pytest.approx(want.point, abs=1e-6) and got.direction == pytest.approx(want.direction)
    assert swept.chain_length == pytest.approx(rebuilt.chain_length) == pytest.approx(320)


def test_at_slide_to_poses_too(machine):
    from aicad.kernel.cables import cable_plan

    root, built = machine
    moved = combine([root.x.travel.to(150 * mm), root.x.ztravel.to(40 * mm)])
    sweep = mech.turns(root, [root.x.travel, root.x.ztravel])
    swept = solve_cable(built, root.cable, _step_moves(built, sweep.sweeps[0], moved.moves),
                        cable_plan(built, root.cable))
    rebuilt = _rebuilt(root, 150, 40, cable_plan(built, root.cable))
    for got, want in zip(_ways(swept), _ways(rebuilt)):
        assert got.point == pytest.approx(want.point, abs=1e-6)


def test_keyed_by_its_owner_a_forwarded_port_would_not_move(machine):
    """The bug W1 avoids (R1 batch 9's for belts): a forwarded port's owner is the assembly forwarding it, which no
    step moves; its origin's part is what moves."""
    root, built = machine
    sweep = mech.turns(root, [root.x.travel, root.x.ztravel])
    moves = _step_moves(built, sweep.sweeps[0], _grid_step([root.x.travel.ref, root.x.ztravel.ref], (150.0, 40.0))[1])
    port = root.x.lead_fwd
    assert moves.get(rel(built, port.owner)) is None
    assert moves.get(rel(built, port_origin(port).owner)) is not None


def test_read_through_its_roll_a_chains_moving_bracket_would_be_75mm_off(machine):
    """The bug W1 avoids: `moves.get(chain)` is the chain's Roll, half the travel; the bracket goes with the
    carriage, `moves.rolls`' whole travel."""
    root, built = machine
    sweep = mech.turns(root, [root.x.travel, root.x.ztravel])
    moves = _step_moves(built, sweep.sweeps[0], _grid_step([root.x.travel.ref, root.x.ztravel.ref], (150.0, 0.0))[1])
    half = moves.get("x.chain").TranslationPart()
    rigid, travel = moves.rolls["x.chain"]
    assert math.hypot(half.X(), half.Y(), half.Z()) == pytest.approx(75)
    assert math.hypot(*travel) == pytest.approx(150)


def test_a_cables_ends_and_clips_are_used_ports():
    """A port a cable runs from, to or through is used, as a belt's are (the unused-port lint: the router's prototype
    reported its tray's terminals and the upright's clips as joined by nothing)."""
    from aicad import build

    result = build(Root())
    unused = {d.path for d in result.diagnostics if d.code == "unused-port"}
    assert not unused & {"root.board.lead", "root.x.lead_fwd"}, unused  # the cable's two ends


def test_the_gate_refuses_a_waypoint_behind_an_unexported_child():
    """Spec §3: A1's exact refusal, at the Cable's line."""
    result = build(type("Deep", (Root,), {"deep": True})())
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "bad-cable" and "x.z.bed is inside x, which does not export it: add " \
        "self.port(\"z_bed\", self.z.bed) in Outer.build()" in error.message, error.message


def test_the_gate_passes_a_port_forwarded_level_by_level_and_a_childs_own_export():
    """x.lead_fwd (Inner forwards plate.lead, Outer forwards z.lead_fwd) passes at the root; a cable of X's own reads
    z.bed, which Inner exports."""
    private = type("PrivateOuter", (Outer,), {"private": True})
    result = build(type("Private", (Root,), {"outer": private})())
    assert not [d for d in result.diagnostics if d.level == "error"], result.diagnostics
    inner = build(private())
    assert not [d for d in inner.diagnostics if d.level == "error"], inner.diagnostics


@pytest.mark.parametrize("make, words", [
    (lambda s: Cable("CF9_4X05", ends=(s.a.lead, s.a.body.top)), "a cable's end 1 is a frame port"),
    (lambda s: Cable("CF9_4X05", ends=(s.a.lead, s.b.lead), via=[s.a]), "via lists the clips (frame ports) and drag "
                                                                         "chains"),
    (lambda s: Cable("CF9_4X05", ends=(s.a.lead, s.b.lead), via=[s.chain, s.chain]), "is in via twice"),
    (lambda s: Cable("LEAD_23HS22", ends=(s.a.lead, s.b.lead), via=[s.chain]),
     "LEAD_23HS22 is not chain-rated (Oz Robotics, NEMA 23 23HS22-2804S (a reseller copy of StepperOnline's specs): a "
     "plain lead): end it at a port on the carriage before the chain's moving bracket (a terminal, hardware=JST_XH), "
     "and run a chain cable (CF10_4X05C) from there through the chain: two Cables"),
    (lambda s: Cable("NOPE", ends=(s.a.lead, s.b.lead)), "Cable 'NOPE': aicad.parts has CF9_3X014"),
    (lambda s: Cable("CF9_4X05", ends=(s.a.lead, s.b.lead), slack=1.5), "slack is the share added to the free spans"),
])
def test_the_declarations_refusals(make, words):
    class Bench(Assembly):
        def build(self):
            self.a = Block()
            self.b = Block().at(200 * mm, 0 * mm, 0 * mm)
            self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm).at(0 * mm, 200 * mm, 0 * mm)
            self.cable = make(self)

    result = build(Bench())
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "bad-cable" and words in error.message, error.message


def test_a_junction_joins_one_cables_end_to_anothers_start():
    """Decision 7: the run goes on through a junction along its n; two cables both starting there are refused."""
    class Joined(Assembly):
        both = False

        def build(self):
            self.a, self.b, self.c = Block(), Block().at(200 * mm, 0 * mm, 0 * mm), Block().at(400 * mm, 0 * mm, 0 * mm)
            self.lead = Cable("CF9_4X05", ends=(self.a.lead, self.b.lead))
            self.ext = Cable("CF9_4X05", ends=(self.b.lead if not self.both else self.a.lead, self.c.lead))

    from aicad.kernel.cables import cable_plan

    part = Joined()
    built = evaluate(part)
    assert cable_plan(built, part.lead).arrive == 1 and cable_plan(built, part.ext).arrive == -1
    result = build(type("Both", (Joined,), {"both": True})())
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert "joins both.lead and both.ext, which both start there: a junction joins the end of one" in error.message


class Arm(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(80 * mm, 10 * mm, 10 * mm).at(40 * mm, 0 * mm, 0 * mm)
        self.pivot_frame = Datum.frame(at=(0 * mm, 0 * mm, 5 * mm), normal="+z")
        self.tip_frame = Datum.frame(at=(80 * mm, 0 * mm, 5 * mm), normal="+x")
        self.port("pivot", self.pivot_frame)
        self.port("tip", self.tip_frame)


class Swinging(Assembly):
    def build(self):
        self.base = Block(l=40 * mm, w=40 * mm, h=10 * mm).at(0 * mm, -100 * mm, 0 * mm)
        self.arm = Arm().at(0 * mm, 0 * mm, 20 * mm)
        self.swing = mech.Swing(self.arm, about=self.arm.pivot, range=(0 * deg, 30 * deg))
        self.cable = Cable("CF9_4X05", ends=(self.arm.tip, self.base.lead))

    def checks(self):
        yield mech.turns(self, self.swing)


def test_a_swing_re_solves_a_cable_on_its_part():
    """Spec §4: a cable whose end a swing turns is re-solved at every step of its sweep."""
    [check] = build(Swinging()).checks
    assert check.passed and "cable re-solved at every step" in check.message, check.message


def test_reach_at_a_pose_poses_the_cable(machine):
    """Spec §4: `reach(at=)` builds a cable whose holders the pose moves where they put it."""
    from types import SimpleNamespace

    from aicad.kernel.access import _moved_belts
    from aicad.kernel.measure import _Bands
    from aicad.kernel.faces import bounds

    root, built = machine
    moved = root.x.travel.to(150 * mm)
    moves = _step_moves(built, SimpleNamespace(label="pose", source=None), moved.moves)
    cables = _moved_belts(built, moves)
    assert [c.path for c in cables] == ["root.cable"]
    pose = SimpleNamespace(belts=cables, steps=[("pose", ())], between=None, source=None)
    unit, _ = _Bands(built, pose, hold=False).placed("cable", moves, ("step", 0))
    still, _ = _Bands(built, pose, hold=False).placed("cable", {}, ("step", 0))
    assert bounds(unit.shape) != pytest.approx(bounds(still.shape))
````

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/mech/test_w1_depth.py -q -p no:randomly`
Expected: FAIL: `test_the_gate_refuses_a_waypoint_behind_an_unexported_child` (no error: no gate yet), `test_a_swing_re_solves_a_cable_on_its_part` (the cable swept as built), `test_reach_at_a_pose_poses_the_cable` (`_moved_belts` returns no cable), `test_a_cables_ends_and_clips_are_used_ports` (`unused-port` on both ends); the others pass already (Task 1's keying).

- [ ] **Step 3: The gate.**

````diff
diff --git a/src/aicad/kernel/cables.py b/src/aicad/kernel/cables.py
--- a/src/aicad/kernel/cables.py
+++ b/src/aicad/kernel/cables.py
@@ -275,9 +275,23 @@ def cable_built(cable, shape, tags: dict, key=None) -> Built:
     return Built(cable, TaggedShape(shape, table), key=key)
 
 
+def gate(built: Built, cable) -> None:
+    """Refuse a waypoint reached through a child that does not export it (W1 spec §3, A1's refusal in its own words):
+    each end's and clip's part (`port.owner`, so a frame port forwarded level by level passes, as A1's ports do) and
+    each chain must be the cable's assembly's own child, or exported up to one. `bad-cable`, at the cable's line."""
+    from aicad.core.part import export_gap, export_hint
+
+    for target in (*(p.owner for p in cable.stops), *cable.chains):
+        missing = export_gap(cable.owner, target)
+        if missing:
+            raise CableError(f"{rel(built, target)} is inside {rel(built, missing[0][0])}, which does not export it: "
+                             f"{export_hint(missing)}", source=cable.source)
+
+
 def cable_step(built: Built, cable) -> None:
-    """Give `cable` (a child of `built`'s part) its body, solved from the placed frames (W1 spec §4). It keeps the
-    empty part's cache key, as a belt's band does (`kernel.belts.band_step`)."""
+    """Give `cable` (a child of `built`'s part) its body, solved from the placed frames (W1 spec §4), once its
+    waypoints pass the gate. It keeps the empty part's cache key, as a belt's band does (`kernel.belts.band_step`)."""
+    gate(built, cable)
     shape, tags, _ = cable_shape(solve_cable(built, cable))
     old = built.children[cable.name]
     built.children[cable.name] = cable_built(cable, shape, tags, key=old.key)
````

- [ ] **Step 4: Reach at a pose, a swing, and the ports a cable uses.**

````diff
diff --git a/src/aicad/kernel/access.py b/src/aicad/kernel/access.py
--- a/src/aicad/kernel/access.py
+++ b/src/aicad/kernel/access.py
@@ -395,12 +395,12 @@ def _bodies(node, moves, bands=None, without=frozenset()) -> list:
 
 
 def _moved_belts(node, moves) -> list:
-    """The belts among the units below `node` (A1, by path) whose wraps or clamps' parts `moves` moves (G2b): their
-    bands change."""
-    from aicad.kits.mech.belt import Belt
+    """The belts and cables among the units below `node` (A1, by path) whose holders `moves` moves (G2b: a belt's
+    wraps and clamps' parts; W1: a cable's ends' and clips' parts and its chains): their bodies change."""
+    from aicad.kits.mech.checks import _deformable, _held_by
 
-    return [u.part for u in _units_of(node).values() if isinstance(u.part, Belt)
-            and any(rel(node, p) in moves for p in (*u.part.wrap_parts, *u.part.clamp_owners))]
+    return [u.part for u in _units_of(node).values() if _deformable(u.part)
+            and any(rel(node, p) in moves for p in _held_by(u.part))]
 
 
 def positions_named(node, decl) -> None:
````

````diff
diff --git a/src/aicad/kits/mech/checks.py b/src/aicad/kits/mech/checks.py
--- a/src/aicad/kits/mech/checks.py
+++ b/src/aicad/kits/mech/checks.py
@@ -748,7 +748,8 @@ def _swing_turns(assembly, swing, followers, steps, also, name, source) -> Rigid
     """`turns(self, swing)` or `turns(self, [swing, follower, ...])` (G2b): the swing's part and carried parts turned
     from its range's low end to its high, each follower solved at each sample (the kernel), against every still unit
     (`_units`) but the rides; a follower never against what it rides on. Continuous: the kernel bounds the bisection by
-    the moving parts' farthest reach from the axis."""
+    the moving parts' farthest reach from the axis. W1: a cable (or a belt) the swing moves a holder of is re-solved
+    at every step, swept as at a stroke (`_belt_pairs`)."""
     moving = tuple(swing.moving)
     lifted = tuple(p for f in followers for p in f.moving)
     _children(assembly, moving, "swing", source, motion=swing)
@@ -767,9 +768,10 @@ def _swing_turns(assembly, swing, followers, steps, also, name, source) -> Rigid
         return swing.label(round(a, 6)), tuple((m, move) for m in moving)
 
     ts = tuple(k / n for k in range(n + 1))
-    still = _still(assembly, moving + lifted, swing.rides)
+    belts = _moving_belts(assembly, moving + lifted)  # W1: a cable (or a belt) on the swing's parts, re-solved
+    still = tuple(c for c in _still(assembly, moving + lifted, swing.rides) if c not in belts)
     moving, lifted, ridden = _leaves(moving), _leaves(lifted), _leaves(swing.rides)  # A1: a sub-assembly's parts
-    pairs = tuple((m, s) for m in moving for s in still)
+    pairs = tuple((m, s) for m in moving for s in still) + _belt_pairs(assembly, belts, swing.rides)
     # a follower rides only on its swing's part: it is swept against the swing's rides too (a pen's sleeve beside the
     # servo whose spline the horn sits on)
     pairs += tuple((m, s) for f in followers for m in _leaves(f.moving) for s in still + ridden + moving
@@ -779,7 +781,7 @@ def _swing_turns(assembly, swing, followers, steps, also, name, source) -> Rigid
     if not pairs:
         raise _bad("turns: nothing still to sweep the swing against", source)
     return RigidSweep(steps=tuple(at(t) for t in ts), pairs=pairs, between=at, ts=ts, stroke=0.0, fix=SWING_FIX,
-                      source=source, swing=(swing.about, hi - lo, moving), followers=tuple(followers),
+                      source=source, swing=(swing.about, hi - lo, moving), followers=tuple(followers), belts=belts,
                       named=own_axis(assembly, swing) + _named(extra),
                       name=name if name is not None else f"turns({short_name(swing.part)})")
 
````

````diff
diff --git a/src/aicad/kernel/lint.py b/src/aicad/kernel/lint.py
--- a/src/aicad/kernel/lint.py
+++ b/src/aicad/kernel/lint.py
@@ -2730,10 +2730,13 @@ def _parts(part: Part):
 
 
 def _belt_ports(part) -> tuple:
-    """The ports a `mech.Belt` child reads (its `ends`, each wrap's `belt` port or a bearing stack's `centre`s), else
-    ()."""
+    """The ports a `mech.Belt` child reads (its `ends`, each wrap's `belt` port or a bearing stack's `centre`s), or a
+    `Cable` (W1: its ends and clips, `Cable.stops`), else ()."""
     from aicad.kits.mech.belt import Belt
+    from aicad.parts.cables import Cable
 
+    if isinstance(part, Cable):
+        return part.stops
     if not isinstance(part, Belt):
         return ()
     wraps = tuple(getattr(p, "belt" if w.spec.kind != "bearing" else "centre", None) for w in part.wraps
@@ -2756,7 +2759,7 @@ def _unused_ports(built: Built) -> list[Diagnostic]:
     judged by the class that defines `build()`; `mech.SpurGear`'s `bottom`, `top` and
     `axis` are the kit's interface, offered whether or not this design
     joins by them; G1 Task 7, fix rounds 1 and 2), nor a port a `mech.Belt`
-    reads (its clamps' `ends`, its wraps' ports; G2b).
+    reads (its clamps' `ends`, its wraps' ports; G2b) or a `Cable` runs through (its ends and clips; W1).
     A port that is only forwarded is left to the forwarding port's own
     report, so one unused chain yields one diagnostic. A part placed with
     `.on()` hears that `joint()` would place it by the port."""
@@ -2771,7 +2774,8 @@ def _unused_ports(built: Built) -> list[Diagnostic]:
     # a port a spec card's role is bound to (`self.follows(spec, holes=self.side.screws)`): its rules read it
     mated |= {id(v) for part in parts for record in part.follows_records for v in record.roles.values()
               if isinstance(v, Port)}
-    # a port a mech.Belt reads (G2b Task 6 fix round 1): its clamps' ends and its wraps' belt or centre ports
+    # a port a mech.Belt reads (G2b Task 6 fix round 1): its clamps' ends and its wraps' belt or centre ports; a
+    # Cable's ends and clips (W1)
     mated |= {id(p) for part in parts for p in _belt_ports(part)}
     forwarded_by: dict[int, list[Port]] = {}
     for part in parts:
````

- [ ] **Step 5: Run the tests.**

Run: `uv run pytest tests/mech/test_w1_depth.py tests/mech/test_w1_cable_turns.py tests/mech/test_swing.py tests/mech/test_r1_belt_ports.py tests/reach/test_reach.py tests/reach/test_g2b_reach.py tests/reach/test_a1_reach.py tests/reach/test_r1_reach.py tests/test_gap_check.py tests/test_compare.py tests/kernel/test_lint.py -q -p no:randomly`
Expected: all pass (about 40s).

- [ ] **Step 6: Commit.**

```bash
git add src/aicad/kernel/cables.py src/aicad/kernel/access.py src/aicad/kits/mech/checks.py src/aicad/kernel/lint.py \
  tests/mech/test_w1_depth.py
git commit -m "W1 Task 3: a cable's waypoints at any depth: A1's export gate at the cable, reach(at=) and swings pose it, junctions, its ports used; the feasibility's machine as a test

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 4: Drawn and seen: OCCT-049 and its guard, the open-channel chain, a cable's mass, interference and holds (model: standard)

**Files:**
- Create: `tests/occt/test_occt_049.py` (the pure-OCP repro), `tests/mech/test_w1_body.py`.
- Modify: `docs/superpowers/occt-issues.md` (the OCCT-049 entry, in section G after OCCT-046, and its Index row before OCCT-050's), `src/aicad/kernel/cables.py` (`VOLUME_TOL`: each piece's volume checked in `cable_shape`), `src/aicad/parts/frame.py` (`PA_DENSITY`; `DragChain` drawn as an open channel: `_walls`, `material`, `own_density`), `src/aicad/parts/cables.py` (`Cable.material`, `Cable.own_density`: its g/m), `src/aicad/kernel/measure.py` (`no_interference` of a chain and a cable it carries passes, saying why), `src/aicad/kernel/connections.py` (`Graph.kids` leaves cables out: `holds` and its weight case).
- Edit (pins; W1 Task 4: the chain is an open channel weighing what R1's envelope did, so its volume is no longer the envelope's; its mass is): `tests/mech/test_r1_chains.py:62` (`test_the_runs_at_both_stroke_ends_and_mid`: the volume times the chain's own density equals PA's density times the envelope's volume), `tests/mech/test_fuzz_covers_feet_chains.py:690` (`test_a_built_chain_is_its_runs_and_its_bend_whole`: the same); `tests/test_router.py:183-184` and `examples/router/parts/router.py:72` (its docstring): at the moved pose the back left foot carries 7.83kg, not 7.82 (the channel's mass sits a little nearer the bend's centre than the solid envelope's: measured while planning).
- Run also: `tests/mech/test_w1_cable_turns.py`, `tests/mech/test_w1_depth.py`, `tests/mech/test_r1_chains.py`, `tests/mech/test_fuzz_covers_feet_chains.py`, `tests/kernel/test_chains.py`, `tests/structure/test_holds.py`, `tests/structure/test_joints.py`, `tests/kernel/test_render.py`, `tests/test_router.py` (the router's mass, feet and chain unchanged), `tests/test_meta.py`.

**Interfaces:**
- *Consumes:* Task 1's `cable_shape`, `Cable`, `kernel.chains.is_chain`, `kernel.faces.volume`, `MassReader`.
- *Produces:* `VOLUME_TOL`; `PA_DENSITY`; `DragChain._walls() -> (side, web, inner)` (lengths), `DragChain.material` (`chain_<name>`), `DragChain.own_density(name)`; `Cable.material` (`cable_<name>`), `Cable.own_density(name)`. The chain's ports, outer faces, bounds and tray contact are R1's.

Decisions 12 to 14 hold the why; Measured 6 and 7 the evidence.

- [ ] **Step 1: Write the failing tests.** `tests/occt/test_occt_049.py` (asserts today's wrong behaviour, so it fails when OCCT fixes it):

````python
"""OCCT-049: `BRepOffsetAPI_MakePipeShell` and `BRepOffsetAPI_MakePipe`, sweeping a circle along a wire with a joint
that is not tangent, return a valid solid that stops at the joint.

What: a circle of radius 3.5 swept along a wire of two 100mm lines meeting at 90deg ((0,0,0) to (100,0,0) to
(100,100,0)), the circle at the wire's start, square to it: `MakePipeShell(wire).Add(profile)` (default transition)
and `MakePipe(wire, face)`.
Expected: a pipe along the whole wire, about πr²·200 (a little less or more at the corner).
Actual: a valid solid (`BRepCheck_Analyzer` passes) of half that volume, the first line's pipe alone: the sweep stops at
the kink and says nothing. With `BRepBuilderAPI_RightCorner` the sweep is whole (planning: 7.3ms against 0.3).

Pure OCP; no aicad imports.
"""
import math

import OCP
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire,
                                BRepBuilderAPI_RightCorner)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe, BRepOffsetAPI_MakePipeShell
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-049 appears fixed in this OCCT version ({OCCT}): re-check the guard at "
         "src/aicad/kernel/cables.py:cable_shape (one MakePipe per piece, the volume checked) and the catalog entry")

R = 3.5
POINTS = [(0, 0, 0), (100, 0, 0), (100, 100, 0)]
FULL = math.pi * R * R * 200


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def _wire():
    wire = BRepBuilderAPI_MakeWire()
    for a, b in zip(POINTS, POINTS[1:]):
        wire.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*a), gp_Pnt(*b)).Edge())
    return wire.Wire()


def _circle():
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(1, 0, 0)),
                                                                   R)).Edge()).Wire()


def test_a_pipe_shell_along_a_kinked_wire_stops_at_the_kink():
    pipe = BRepOffsetAPI_MakePipeShell(_wire())
    pipe.Add(_circle())
    pipe.Build()
    assert pipe.IsDone() and pipe.MakeSolid()
    shape = pipe.Shape()
    assert BRepCheck_Analyzer(shape).IsValid()
    assert abs(_volume(shape) / FULL - 0.5) < 0.01, FIXED + f" (its share {_volume(shape) / FULL:.3f})"


def test_a_pipe_along_a_kinked_wire_stops_at_the_kink():
    maker = BRepOffsetAPI_MakePipe(_wire(), BRepBuilderAPI_MakeFace(_circle()).Face())
    maker.Build()
    shape = maker.Shape()
    assert BRepCheck_Analyzer(shape).IsValid()
    assert abs(_volume(shape) / FULL - 0.5) < 0.01, FIXED + f" (its share {_volume(shape) / FULL:.3f})"


def test_a_right_corner_transition_sweeps_it_whole():
    """The control: the same wire and profile with `RightCorner` (which aicad does not use: it sweeps each piece)."""
    pipe = BRepOffsetAPI_MakePipeShell(_wire())
    pipe.SetTransitionMode(BRepBuilderAPI_RightCorner)
    pipe.Add(_circle())
    pipe.Build()
    assert pipe.IsDone() and pipe.MakeSolid()
    assert abs(_volume(pipe.Shape()) / FULL - 1.0) < 0.02
````

  `tests/mech/test_w1_body.py`:

````python
"""A cable's body (W1 spec §5): a circle of its od swept along each piece of its path on its own, its volume checked
(OCCT-049); it weighs its g/m; seen inside an open-channel drag chain that weighs what R1's envelope did; a chain and
the cable it carries never interfere; a cable joins nothing in `holds`."""
import math

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, evaluate, mm, no_interference
from aicad.kernel.faces import bounds, volume
from aicad.kernel.mass import MassReader
from aicad.parts import Cable, DragChain
from aicad.parts.frame import PA_DENSITY
from aicad.profile import Profile


class Stub(Part):
    """A small block with a frame port `end` at its origin, n along `n`."""

    process = "none"
    material = "aluminium_6061"
    n = "+x"

    def build(self):
        self.body = Box(4 * mm, 4 * mm, 4 * mm).at(-6 * mm, 0 * mm, -2 * mm)
        self.end_frame = Datum.frame(normal=self.n)
        self.port("end", self.end_frame)


class InChain(Assembly):
    """A cable whose free spans have no length: its ends at the chain's brackets, along its runs: all of it inside
    the chain, so a render shows it only through the chain's open side."""

    chain_kind = DragChain

    def build(self):
        self.chain = self.chain_kind("IGUS_08_20_R38", stroke=300 * mm)
        self.a = Stub().at(0 * mm, 0 * mm, 85.65 * mm)  # the moving bracket, built mid-stroke
        self.b = Stub().at(0 * mm, 0 * mm, 9.65 * mm)  # the fixed bracket
        self.cable = Cable("CF10_4X05C", ends=(self.a.end, self.b.end), via=[self.chain])

    def checks(self):
        yield no_interference(self.chain, self.cable)


class Tight(Assembly):
    """A cable from one stub to another `gap` beside it, facing back: a U-turn at R27.5 (5·5.5mm) needs 55mm, so at
    40mm the span can't turn and is drawn as its chord."""

    gap: Length = 40 * mm

    def build(self):
        self.a = Stub()
        self.b = type("Back", (Stub,), {"n": "-x"})().at(0 * mm, self.gap, 0 * mm)
        self.cable = Cable("CF9_4X05", ends=(self.a.end, self.b.end))


def test_a_span_that_cant_turn_is_drawn_whole_along_its_chord():
    """OCCT-049's guard: the chord kinks at both ends, and each piece is swept on its own, so the body is whole."""
    from aicad.kernel.cables import solve_cable

    part = Tight()
    built = evaluate(part)
    solved = solve_cable(built, part.cable)
    assert solved.free[0].span is None and solved.free[0].length == pytest.approx(40)
    body = built.children["cable"].shape
    assert volume(body) == pytest.approx(math.pi * 2.75 ** 2 * 40, rel=0.01)


def test_a_short_sweep_is_refused_naming_the_cable(monkeypatch):
    """The guard's check: a piece's pipe more than 1% short of πr²·its length is `bad-cable` (never a silent stub)."""
    from aicad.kernel import cables
    from aicad.parts.cable_path import Line

    real = cables._pipe
    monkeypatch.setattr(cables, "_pipe", lambda piece, r: real(Line(piece.start, tuple(
        (a + b) / 2 for a, b in zip(piece.start, piece.end))) if isinstance(piece, Line) else piece, r))
    result = build(Tight())
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "bad-cable" and "OpenCascade swept tight.cable's span0 short (50% of its volume, OCCT-049)" \
        in error.message, error.message


def test_a_cable_weighs_its_g_per_m_and_one_with_none_nothing():
    """Spec §1: its body weighs its g/m (CF9 4x0,5: 36g/m); a cable with no published weight has no mass."""
    from aicad.kernel.cables import solve_cable

    part = Tight(gap=100 * mm)
    built = evaluate(part)
    length = solve_cable(built, part.cable).free_length
    assert MassReader(built, Profile())(part.cable) == pytest.approx(36 * length / 1000, rel=1e-6)
    lapp = Cable("LAPP_SERVO_FD796CP_4G15", ends=(part.a.end, part.b.end))
    assert lapp.own_density(lapp.material).value == 0.0


def test_the_open_channel_weighs_r1s_envelope_and_keeps_its_outside():
    """Spec §5: R1's numbers don't move: 0.61kg/m on an 08.20, its bounds, one solid."""
    chain = DragChain("IGUS_08_20_R38", stroke=300 * mm)
    built = evaluate(chain)
    s = chain.spec
    envelope = (chain.length.value - math.pi * 38 - 0.02) * 28.2 * 19.3 + math.pi * 38 * 19.3 * 28.2
    assert MassReader(built, Profile())(chain) == pytest.approx(PA_DENSITY * envelope / 1000, rel=1e-6)
    assert MassReader(built, Profile())(chain) / chain.length.value == pytest.approx(0.6095, abs=1e-4)  # kg/m
    assert bounds(built.shape) == pytest.approx((0.01, -14.1, 0.0, chain.bend(0 * mm).value + 47.65, 14.1, 95.3),
                                                abs=1e-6)
    assert len(built.solids()) == 1 and volume(built.shape) < 0.5 * envelope  # open: its inside is no keep-out
    assert s.inner_w.value == 20 and s.inner_h.value == 15


def test_a_cable_shows_inside_its_open_chain():
    """Spec §5, §10: the top view of a cable that lies wholly inside its chain shows it (the highlight changes the
    picture); inside R1's solid envelope it did not."""
    from aicad.actions import _render

    def picture(part, highlight):
        return _render(build(part), {"views": ["top"], "size": [160, 120], "highlight": highlight, "labels": False,
                                     "section": None, "print_pose": False, "part": None})["views"][0]["png"]

    assert picture(InChain(), ["in_chain.cable"]) != picture(InChain(), None)

    class Solid(DragChain):
        """R1's envelope, for the comparison: its runs and ring solid."""

        def build(self):
            from aicad import Cylinder, Extrude, Holes, Sketch

            s = self.spec
            r, h, w = s.r.value * mm, s.outer_h.value * mm, s.outer_w.value * mm
            q, gap = self.position, 0.01 * mm
            b = self.bend(q)
            mid = h / 2 + r
            self.ring = Cylinder(r + h / 2, w).at(b, -w / 2, mid, axis="+y")
            self.ring_frame = Datum.frame(at=(b, w / 2, mid), normal="+y")
            self.inner = Holes(2 * r - h).through(self.ring_frame)
            self.half_frame = Datum.frame(at=(b - (r + h), 0 * mm, 2 * r + 3 * h / 2), normal="+z")
            self.half = Extrude(Sketch.rect(2 * (r + h), 2 * w).on(self.half_frame), 2 * r + 2 * h, cut=True)
            self.lower = Box(b - gap, w, h).at((b + gap) / 2, 0 * mm, 0 * mm)
            self.upper = Box(b - q - gap, w, h).at((b + q + gap) / 2, 0 * mm, 2 * r)
            self.fixed_frame = Datum.frame(at=(0 * mm, 0 * mm, h / 2), normal="-x")
            self.moving_frame = Datum.frame(at=(q, 0 * mm, 2 * r + h / 2), normal="-x")
            self.port("fixed", self.fixed_frame, hardware=s)
            self.port("moving", self.moving_frame)

    hidden = type("Hidden", (InChain,), {"chain_kind": Solid})
    assert picture(hidden(), ["hidden.cable"]) == picture(hidden(), None)


def test_a_chain_and_its_cable_never_interfere_by_design():
    [check] = build(InChain()).checks
    assert check.passed and "in_chain.chain carries in_chain.cable: their fit is cables_ok's slot and width" in \
        check.message, check.message


def test_a_cable_joins_nothing_in_holds():
    """Spec §4: its end cap on a port's face would read as a contact in compression; it is left out of the finder."""
    from aicad.kernel.connections import Graph
    from aicad.kernel.units import view

    part = Tight(gap=100 * mm)
    graph = Graph(view(evaluate(part)))
    assert set(graph.kids) == {"a", "b"}
````

- [ ] **Step 2: Run them.**

Run: `uv run pytest tests/occt/test_occt_049.py tests/mech/test_w1_body.py -q -p no:randomly`
Expected: `test_occt_049.py` passes (3: it pins OCCT's behaviour, not aicad's); `test_w1_body.py` fails: the short sweep is not refused, the closed envelope hides the cable from the top view, the chain is one material `pa` with no `own_density`, `no_interference` measures the chain and its cable's overlap, `holds`' graph holds the cable, and a cable's material is unknown.

- [ ] **Step 3: The catalog entry.** In `docs/superpowers/occt-issues.md`, in section G after OCCT-046's entry (before `## H. Curves`), and its row in the Index before OCCT-050's:

````diff
diff --git a/docs/superpowers/occt-issues.md b/docs/superpowers/occt-issues.md
--- a/docs/superpowers/occt-issues.md
+++ b/docs/superpowers/occt-issues.md
@@ -686,6 +686,19 @@ Spec §3.4, §5.2 Draft; `faceops.draft`, `sweeps.tapered_prism`. (The native cr
 - **Upstream:** candidate, once a raw repro shows the input changed by an abandoned merge (not yet written).
 - **Repro test:** `tests/occt/test_occt_046.py`: a new raw repro (Trigger said none reproduced): `MakeCylinder(3, 6)` fused with a D-section prism (r3 arc, flat at y = 1.5) on its top is valid; after `ShapeUpgrade_UnifySameDomain(union, True, True, True).Build()` the merge is invalid and the input union is invalid too, while a `BRepBuilderAPI_Copy` taken before stays valid. `UnifyFaces` is the trigger; a stem made by `MakePrism` of a circle does not reproduce.
 
+### OCCT-049: `BRepOffsetAPI_MakePipeShell` and `MakePipe` stop at a kink in the spine and return a valid, short solid
+
+- **Operation / API:** `BRepOffsetAPI_MakePipeShell(wire).Add(profile)` (its default transition) and `BRepOffsetAPI_MakePipe(wire, face)`, sweeping a circle along a wire whose edges meet at a joint that is not tangent (W1: a cable's path, its pieces lines and arcs).
+- **Class:** wrong geometry (silent): OCCT returns a valid solid (`BRepCheck_Analyzer` passes) and says nothing.
+- **Symptom:** the solid is the pipe along the edges before the first kink alone: 0.500 of πr²L for two 100mm lines at 90deg (r 3.5); 8% for the W1 feasibility's 9-edge cable path. `BRepBuilderAPI_RightCorner` sweeps the two lines whole (1.000, 7.3ms against 0.3ms), `RoundCorner` nearly (0.998, 2.1ms). The feasibility saw both corner modes throw `Standard_Failure` on its G1 path; on a line and a tangent arc they did not throw (W1 planning): not pinned.
+- **Trigger:** `tests/occt/test_occt_049.py`; a cable whose span can't turn is drawn as its chord, kinked at both ends: `tests/mech/test_w1_body.py::test_a_span_that_cant_turn_is_drawn_whole_along_its_chord`.
+- **Cause:** unknown (the sweep's trihedron law is not defined across a C0 vertex; not investigated).
+- **aicad's handling:** `kernel/cables.py` `cable_shape` never sweeps along more than one piece: one `MakePipe` per line or arc (each a single smooth edge), the pieces a compound, about 1.2ms a cable; each piece's volume is then checked against πr²·its length (within `VOLUME_TOL`, 1%), and a short one is `bad-cable` naming the cable ("report the layout"), never a silent stub.
+- **Status:** handled.
+- **Found:** the W1 feasibility study (2026-10-12), pinned in W1 planning (2026-10-13).
+- **Upstream:** candidate for upstream report (two lines and a circle are a minimal repro).
+- **Repro test:** `tests/occt/test_occt_049.py`: the shell and the pipe along the two lines are valid and 0.500 of πr²L; `RightCorner` sweeps it whole (the control).
+
 ## H. Curves
 
 ### OCCT-040: `GeomAPI_Interpolate::Load(..., Scale=True)` rescales unit end tangents unevenly
@@ -789,4 +802,5 @@ Behaviours that read like bugs but are documented OCCT semantics aicad had to le
 | OCCT-046 | `UnifySameDomain` changes the union it merges in place (a D on a round end of its diameter) | wrong geometry (detected) | handled | `test_occt_046.py` |
 | OCCT-047 | `GC_MakeArcOfCircle` raises a bare `Standard_Failure` for an arc under `Precision::Confusion` (a belt's barely-touching wrap) | misleading error | handled | `test_occt_047.py` |
 | OCCT-048 | `BRepOffsetAPI_MakeOffset` is not done on a face whose hole is concentric with its outline (a round or square tube's slice) | wrong geometry (silent) | handled | `test_occt_048.py` |
+| OCCT-049 | `MakePipeShell` and `MakePipe` stop at a kink in the spine, returning a valid, short solid (a cable's path) | wrong geometry (silent) | handled | `test_occt_049.py` (aicad's guard: `tests/mech/test_w1_body.py`) |
 | OCCT-050 | `MakeFace(plane, wire, True)` segfaults on a small circle 1e200mm out (a DragChain of a 2e291mm stroke) | native crash | handled (avoided) | `test_occt_050.py` (aicad's guard: `tests/kernel/test_far_sketch.py`) |
````

- [ ] **Step 4: The guard.**

````diff
diff --git a/src/aicad/kernel/cables.py b/src/aicad/kernel/cables.py
--- a/src/aicad/kernel/cables.py
+++ b/src/aicad/kernel/cables.py
@@ -18,7 +18,7 @@ from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt
 
 from aicad.core.part import Port, port_origin
 from aicad.kernel.evaluate import Built, port_frame
-from aicad.kernel.faces import FaceKey, faces_of
+from aicad.kernel.faces import FaceKey, faces_of, volume
 from aicad.kernel.tagged import TaggedShape
 from aicad.kernel.units import _below, rel
 from aicad.parts.cable_path import PIECE_TOL, Line, Way, chain_line, moved_piece, moved_span, reversed_piece
@@ -28,7 +28,7 @@ from aicad.refs.tags import Tag, TagTable
 # one run's cable plans: (id(node), id(cable)) -> Plan (`kernel.measure.run_checks` sets it: every sweep's bands
 # read a cable's plan once a run, as built; Measured 11)
 _PLANS: ContextVar[dict | None] = ContextVar("aicad_cable_plans", default=None)
-
+VOLUME_TOL = 0.01  # each piece's pipe within 1% of πr²·its length (OCCT-049: a pipe that stopped at a kink is short)
 
 def is_cable(part) -> bool:
     from aicad.parts.cables import Cable
@@ -245,9 +245,11 @@ def _pipe(piece, r: float):
 
 def cable_shape(solved: Solved, free_only: bool = False) -> tuple:
     """`(shape, tags, pipes)`: a circle of the cable's od swept along each piece of its path on its own (a compound of
-    one `MakePipe` per piece), each face's tag (`span<i>`, `chain<j>`), and each piece's pipe (a sweep measures them
-    one by one, `kernel.measure._Pieces`). `free_only`: its free spans alone (a sweep's: the in-chain section is the
-    chain's to sweep). `bad-cable`, naming the cable, when OpenCascade cannot sweep it."""
+    one `MakePipe` per piece: OCCT-049, a pipe along a wire stops silently at a joint that is not tangent, and a
+    span that can't turn is drawn as its chord), each piece's volume checked against πr²·its length; each face's tag
+    (`span<i>`, `chain<j>`), and each piece's pipe (a sweep measures them one by one, `kernel.measure._Pieces`).
+    `free_only`: its free spans alone (a sweep's: the in-chain section is the chain's to sweep). `bad-cable`, naming
+    the cable, when OpenCascade cannot sweep it or sweeps it short."""
     cable = solved.cable
     r = cable.spec.od.value / 2
     builder, compound = BRep_Builder(), TopoDS_Compound()
@@ -258,6 +260,10 @@ def cable_shape(solved: Solved, free_only: bool = False) -> tuple:
             if piece.length < PIECE_TOL:
                 continue
             pipe = _pipe(piece, r)
+            want = math.pi * r * r * piece.length
+            if abs(volume(pipe) - want) > VOLUME_TOL * want:
+                raise CableError(f"OpenCascade swept {cable.path}'s {tag} short ({volume(pipe) / want:.0%} of its "
+                                 f"volume, OCCT-049): report the layout (aicad build --debug)", source=cable.source)
             builder.Add(compound, pipe)
             pipes.append(pipe)
             for f in faces_of(pipe):
````

- [ ] **Step 5: The open channel,** three features (Decision 13: the lower run's U section extruded, turned half round the bend's axis, the upper run's extruded back; 11 features cost the router's sweep 8.7s, three 3.5s, Measured 11):

````diff
diff --git a/src/aicad/parts/frame.py b/src/aicad/parts/frame.py
--- a/src/aicad/parts/frame.py
+++ b/src/aicad/parts/frame.py
@@ -4,10 +4,10 @@ T-nut's core sits in, its tapped ends; in `holds` its catalog section, never a s
 import math
 
 from aicad.core.datums import Datum
-from aicad.core.features import Box, Cylinder, Extrude, Holes
+from aicad.core.features import Box, Extrude, Holes, Revolve
 from aicad.core.part import Part, PartPattern
 from aicad.core.sketch import Sketch
-from aicad.core.units import Length, Quantity, mm, require, value_text
+from aicad.core.units import Length, Quantity, deg, mm, require, value_text
 from aicad.core.xyz import xyz
 from aicad.errors import caller_source
 from aicad.hole import tapped
@@ -216,6 +216,9 @@ def _clamps(name: str, clamps, source) -> tuple:
     return tuple(clamps)
 
 
+PA_DENSITY = 1.12  # g/cm³: igus' PA, R1's envelope (`aicad.process.MATERIALS["pa"]`)
+
+
 class DragChain(Part):
     """A cable drag chain, whole (`DragChain("IGUS_08_20_R38", stroke=300*mm, position=0*mm, tray=self.beam)`, R1
     batch 7): its lower run from its fixed end along +x, resting on z = 0 (its tray), its bend, a half ring of its
@@ -228,14 +231,15 @@ class DragChain(Part):
     re-solves the whole chain at every step and probe (one slide, several, a Train), as a belt's band is. `tray` (a
     child part: the beam or the trough under it) is what the lower run rests on: their contact is not a collision
     (swept with the chain lifted 0.01mm off it); every other contact is. Its ends stop 0.01mm short of its ports, so a
-    bracket on a port does not touch it. Ports `fixed` (the fixed end, at its section's middle, n -x) and `moving`
-    (the moving end's, as built, n -x); a `Cable` rides the chain from one to the other (W1). W1: `separator=` a
-    separator's thickness (0: its spec's, None for series 08); `clamps=(fixed, moving)` each end's strain relief,
-    "bracket" (the bracket's own clamp, the default), None or an external clamp's frame port. An envelope: solid PA,
-    about 0.61kg/m on an 08.20, near igus' 0.21 to 0.37kg/m plus its 0.3kg/m cable fill."""
+    bracket on a port does not touch it. W1: drawn as an open channel, its side plates and its web on the bend's
+    inside, open along its outside (its lower run's underside on its tray, the ring's outside, its upper run's top),
+    so the cables in it show. Ports `fixed` (the fixed end, at its section's middle, n -x) and `moving` (the moving
+    end's, as built, n -x); a `Cable` rides the chain from one to the other (W1). W1: `separator=` a separator's
+    thickness (0: its spec's, None for series 08); `clamps=(fixed, moving)` each end's strain relief, "bracket" (the
+    bracket's own clamp, the default), None or an external clamp's frame port. It weighs what R1's solid envelope
+    did: PA, about 0.61kg/m on an 08.20, near igus' 0.21 to 0.37kg/m plus its 0.3kg/m cable fill."""
 
     process = "none"
-    material = "pa"  # igus PA: a solid envelope of its outer section (about the chain plus a typical cable fill)
     spec: ChainSpec = IGUS_08_CHAINS["IGUS_08_20_R38"]
     stroke: Length = 300 * mm
     pitch: Length = 0 * mm  # 0: the spec's
@@ -282,6 +286,33 @@ class DragChain(Part):
                         f"({Quantity(pr + 2 * END_GAP.value, 'length')}), or k=None for the default π·R + 2·pitch "
                         f"({Quantity(pr + 2 * self._pitch.value, 'length')})", source=source)
 
+    def _walls(self) -> tuple:
+        """`(side, web, inner)`: a side plate's thickness ((outer − inner width)/2), the web's on the bend's inside
+        ((outer − inner height)/2), the inner width."""
+        s = self.spec
+        side = (_plain(s.outer_w) - _plain(s.inner_w)) / 2
+        web = (_plain(s.outer_h) - _plain(s.inner_h)) / 2
+        return side, web, _plain(s.inner_w)
+
+    @property
+    def material(self) -> str:
+        return f"chain_{self.spec.name.lower()}"
+
+    def own_density(self, name: str):
+        """R1's mass in W1's open channel (W1 spec §5): PA's density times the solid envelope's volume over the
+        channel's, so the chain weighs what R1's envelope did (about 0.61kg/m on an 08.20: the chain and a typical
+        fill, `cable_rules.FILL_TYPICAL`)."""
+        if name != self.material:
+            return None
+        s = self.spec
+        r, h, w = s.r.value, s.outer_h.value, s.outer_w.value
+        side, web, inner = (v.value for v in self._walls())
+        runs = self.length.value - math.pi * r - 2 * END_GAP.value
+        envelope = runs * w * h + math.pi * r * h * w
+        channel = (runs * (2 * side * h + inner * web) + 2 * side * math.pi * r * h
+                   + inner * math.pi * ((r - h / 2 + web) ** 2 - (r - h / 2) ** 2) / 2)
+        return Quantity(PA_DENSITY * envelope / channel, "density")
+
     @property
     def tray(self):
         """The part its lower run rests on (`tray=`), or None."""
@@ -344,16 +375,30 @@ class DragChain(Part):
     def build(self):
         s = self.spec
         r, h, w = _plain(s.r), _plain(s.outer_h), _plain(s.outer_w)
+        side, web, inner = self._walls()
         q, gap = self.position, END_GAP
         b = self.bend(q)  # each run over END_GAP long: `_runs_fit`, at its stroke's ends, where they are shortest
         mid = h / 2 + r  # the bend's centre over the tray
-        self.ring = Cylinder(r + h / 2, w).at(b, -w / 2, mid, axis="+y")
-        self.ring_frame = Datum.frame(at=(b, w / 2, mid), normal="+y")
-        self.inner = Holes(2 * r - h).through(self.ring_frame)
-        self.half_frame = Datum.frame(at=(b - (r + h), 0 * mm, 2 * r + 3 * h / 2), normal="+z")
-        self.half = Extrude(Sketch.rect(2 * (r + h), 2 * w).on(self.half_frame), 2 * r + 2 * h, cut=True)
-        self.lower = Box(b - gap, w, h).at((b + gap) / 2, 0 * mm, 0 * mm)
-        self.upper = Box(b - q - gap, w, h).at((b + q + gap) / 2, 0 * mm, 2 * r)
+        # W1: an open channel, its two side plates and its web on the bend's inside; open along its outside (the lower
+        # run's underside on its tray, the ring's outside, the upper run's top), so the cables in it show. Three
+        # features (a sweep rebuilds it at every step): the lower run's U section extruded, turned half round the
+        # bend's axis, the upper run's extruded back to the moving end
+        def section(z0, web_top: bool):
+            """The channel's U across the width (u along y, v up), its base at z0, its web on top or at the bottom."""
+            if web_top:  # the lower run's: open below, on its tray
+                return Sketch.polygon(points=[(-w / 2, z0), (-w / 2 + side, z0), (-w / 2 + side, z0 + h - web),
+                                              (w / 2 - side, z0 + h - web), (w / 2 - side, z0), (w / 2, z0),
+                                              (w / 2, z0 + h), (-w / 2, z0 + h)])
+            return Sketch.polygon(points=[(-w / 2, z0), (w / 2, z0), (w / 2, z0 + h), (w / 2 - side, z0 + h),
+                                          (w / 2 - side, z0 + web), (-w / 2 + side, z0 + web), (-w / 2 + side, z0 + h),
+                                          (-w / 2, z0 + h)])
+
+        self.lower_frame = Datum.frame(at=(gap, 0 * mm, 0 * mm), normal="+x")
+        self.lower = Extrude(section(0 * mm, True).on(self.lower_frame), b - gap)
+        self.ring_frame = Datum.frame(at=(b, 0 * mm, 0 * mm), normal="-x")  # u along -y: a turn about it goes over +x
+        self.ring = Revolve(section(0 * mm, True).on(self.ring_frame), 180 * deg, axis="u", offset=mid)
+        self.upper_frame = Datum.frame(at=(q + gap, 0 * mm, 0 * mm), normal="+x")
+        self.upper = Extrude(section(2 * r, False).on(self.upper_frame), b - q - gap)
         self.fixed_frame = Datum.frame(at=(0 * mm, 0 * mm, h / 2), normal="-x")
         self.moving_frame = Datum.frame(at=(q, 0 * mm, 2 * r + h / 2), normal="-x")
         self.port("fixed", self.fixed_frame, hardware=s)
````

- [ ] **Step 6: A cable's mass, a chain and its cable, holds.**

````diff
diff --git a/src/aicad/parts/cables.py b/src/aicad/parts/cables.py
--- a/src/aicad/parts/cables.py
+++ b/src/aicad/parts/cables.py
@@ -111,6 +111,19 @@ class Cable(Part):
     def build(self):
         """Nothing: the body is built by the kernel, after the assembly's placements."""
 
+    @property
+    def material(self) -> str:
+        return f"cable_{self._spec.name.lower()}"
+
+    def own_density(self, name: str):
+        """Its g/m over its section (W1 spec §1: its body weighs what the maker's table says a metre does; g/m over
+        mm² is g/cm³), 0 when its weight is unpublished (no mass); None for any other material."""
+        if name != self.material:
+            return None
+        spec = self._spec
+        per_m = spec.g_per_m.value if spec.g_per_m is not None else 0.0
+        return Quantity(per_m / (math.pi * (spec.od.value / 2) ** 2), "density")
+
     @property
     def spec(self):
         return self._spec
````

````diff
diff --git a/src/aicad/kernel/measure.py b/src/aicad/kernel/measure.py
--- a/src/aicad/kernel/measure.py
+++ b/src/aicad/kernel/measure.py
@@ -872,7 +872,14 @@ def _no_interference(node: Built, decl: NoInterference, a: Built, b: Built) -> C
     instances; the pairs of one pattern against itself). The measured
     volume is the total overlap, the location the first overlap's centroid,
     else the closest point. Each clash names its overlap's box, centre and
-    bounding faces (`_overlap`, L1); a failure marks the first's faces."""
+    bounding faces (`_overlap`, L1); a failure marks the first's faces. A drag chain and a cable it carries (W1) pass
+    unmeasured: the cable's body is idealised on the neutral line, and their fit is `cables_ok`'s slot and width."""
+    from aicad.kernel.chains import is_chain
+
+    for chain, cable in ((a.part, b.part), (b.part, a.part)):
+        if is_chain(chain) and _is_cable(cable) and any(chain is c for c in cable.chains):
+            return _result(node, decl, PASS, f"{chain.path} carries {cable.path}: their fit is cables_ok's slot and "
+                           f"width, not a clearance (the cable is drawn on the chain's neutral line)")
     ua, ub = _units(a), _units(b)
     pairs = _pairs(a, b)
     shapes = {id(u): _shape(u) for u in ua + ub}
````

````diff
diff --git a/src/aicad/kernel/connections.py b/src/aicad/kernel/connections.py
--- a/src/aicad/kernel/connections.py
+++ b/src/aicad/kernel/connections.py
@@ -563,12 +563,15 @@ class Link:
 
 class Graph:
     """The children of an evaluated assembly `node` and what joins them, found pair by pair on demand (boxes first)
-    and kept: `link(a, b)`, `neighbours(a)`."""
+    and kept: `link(a, b)`, `neighbours(a)`. A cable is none of them (W1): it carries no load between parts."""
 
     def __init__(self, node: Built):
         self.node = node
+        from aicad.kernel.cables import is_cable
+
+        # W1: a cable joins nothing (its end cap on a port's face would read as a contact in compression)
         self.kids = {name: c for name, c in node.children.items()
-                     if c.part.kind != "tool" and c.solids()}
+                     if c.part.kind != "tool" and c.solids() and not is_cable(c.part)}
         self.boxes = {name: _box(c.shape, TOUCH * 2) for name, c in self.kids.items()}
         self._links: dict = {}
         self._joints = _joined(node)
````

- [ ] **Step 7: The R1 pins.**

````diff
diff --git a/tests/mech/test_r1_chains.py b/tests/mech/test_r1_chains.py
--- a/tests/mech/test_r1_chains.py
+++ b/tests/mech/test_r1_chains.py
@@ -59,7 +59,9 @@ def test_the_runs_at_both_stroke_ends_and_mid(position, lower, upper):
     x0, y0, z0, x1, y1, z1 = bounds(built.shape)
     assert x0 == pytest.approx(min(0, position) + 0.01, abs=1e-6) and x1 == pytest.approx(lower + 47.65, abs=0.01)
     assert (z0, z1) == pytest.approx((0.0, 95.3), abs=1e-6) and y1 - y0 == pytest.approx(28.2)
-    assert volume(built.shape) == pytest.approx((low.value + up.value - 0.02) * SECTION + HALF_RING, rel=1e-6)
+    # W1 Task 4: an open channel now, weighing what this envelope did (its density PA's times envelope over channel)
+    assert volume(built.shape) * chain.own_density(chain.material).value == pytest.approx(
+        1.12 * ((low.value + up.value - 0.02) * SECTION + HALF_RING), rel=1e-6)
     assert len(built.solids()) == 1
 
 
````

````diff
diff --git a/tests/mech/test_fuzz_covers_feet_chains.py b/tests/mech/test_fuzz_covers_feet_chains.py
--- a/tests/mech/test_fuzz_covers_feet_chains.py
+++ b/tests/mech/test_fuzz_covers_feet_chains.py
@@ -687,7 +687,9 @@ def test_a_built_chain_is_its_runs_and_its_bend_whole(case):
     b = chain.bend(q * mm).value
     assert (x0, x1) == pytest.approx((min(0.0, q) + GAP, b + r + h / 2), abs=1e-6)
     assert (y0, y1, z0, z1) == pytest.approx((-w / 2, w / 2, 0.0, 2 * r + h), abs=1e-6)
-    assert volume(shape) == pytest.approx(w * h * (chain.length.value - 2 * GAP), rel=1e-6)
+    # W1 Task 4: an open channel now, weighing what the envelope did (PA's density times envelope over channel)
+    assert volume(shape) * chain.own_density(chain.material).value == pytest.approx(
+        1.12 * w * h * (chain.length.value - 2 * GAP), rel=1e-6)
     assert len(evaluate(chain).solids()) == 1
 
 
````

````diff
diff --git a/tests/test_router.py b/tests/test_router.py
--- a/tests/test_router.py
+++ b/tests/test_router.py
@@ -179,6 +179,7 @@ def test_the_documented_moved_pose_builds_and_covers_its_area(moved):
     others = [c for c in moved.checks if not c.passed or c.warns]
     assert [(c.name, c.passed, c.warns) for c in others] == [("feet_ok", True, "foot-load")], \
         [c.message for c in others]
-    # R1 batch 9: was 7.83kg; the beds' floor counterbores are deeper (7.5mm, so a stock M5x12 takes a T-nut)
-    assert "feet[2] 7.82kg under NEWPORT_M_SA2_FT_70's 8kg to 12kg per foot" in others[0].message, others[0].message
-    assert "feet[2] carries 7.82kg" in _flat(DOC)
+    # R1 batch 9: was 7.83kg; the beds' floor counterbores are deeper (7.5mm, so a stock M5x12 takes a T-nut). W1
+    # Task 4: 7.83kg again: the open-channel chain weighs what the envelope did, its web on the bend's inside
+    assert "feet[2] 7.83kg under NEWPORT_M_SA2_FT_70's 8kg to 12kg per foot" in others[0].message, others[0].message
+    assert "feet[2] carries 7.83kg" in _flat(DOC)
````

````diff
diff --git a/examples/router/parts/router.py b/examples/router/parts/router.py
--- a/examples/router/parts/router.py
+++ b/examples/router/parts/router.py
@@ -69,7 +69,7 @@ the middle): six would carry 6 to 10kg each, under the window.
 
 The axes moved (the second command: X and Y at a corner of their travel, Z 40mm down). The working area goes with the
 table (its corners are read where the parts are built: y offset by y_pos), and every check passes as above but one:
-feet_ok reads the built pose, and there feet[2] carries 7.82kg (the back left), under its 8kg: a foot-load
+feet_ok reads the built pose, and there feet[2] carries 7.83kg (the back left), under its 8kg: a foot-load
 warning. The table's 5.3kg and X's 10.3kg move the centre of mass 63 x 33mm over the travel, more than five of these
 feet under this base can keep within 8 to 12kg at every corner (estimated, placing them for it): the feet are placed
 for the machine built mid-travel, the first command, where each is within its window.
````

- [ ] **Step 8: Run the tests.**

Run: `uv run pytest tests/occt/test_occt_049.py tests/mech/test_w1_body.py tests/mech/test_w1_cable_turns.py tests/mech/test_w1_depth.py tests/mech/test_r1_chains.py tests/mech/test_fuzz_covers_feet_chains.py tests/kernel/test_chains.py tests/structure/test_holds.py tests/structure/test_joints.py tests/kernel/test_render.py tests/test_router.py tests/test_meta.py -q -p no:randomly`
Expected: all pass (339; the router builds twice, as built and at the docstring's moved pose: about 5 minutes).

- [ ] **Step 9: Commit.**

```bash
git add tests/occt/test_occt_049.py tests/mech/test_w1_body.py docs/superpowers/occt-issues.md src/aicad/kernel/cables.py \
  src/aicad/parts/frame.py src/aicad/parts/cables.py src/aicad/kernel/measure.py src/aicad/kernel/connections.py \
  tests/mech/test_r1_chains.py tests/mech/test_fuzz_covers_feet_chains.py tests/test_router.py examples/router/parts/router.py
git commit -m "W1 Task 4: OCCT-049 (a pipe stops silently at a kink) and its guard, the drag chain an open channel at R1's mass, a cable's g/m, a chain and its cable never interfere, cables join nothing in holds

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 5: `cables_ok`: the declaration, the rules' numbers, the chain's rules, and bend, turn and rated (model: most capable)

**Files:**
- Create: `src/aicad/parts/cable_rules.py` (pure: the sources and factors, `slot`, `layout`, `fill`, `band`, `cut`, `loop_resistance`, `in_chain_band`, `life`; Task 6 reads the last five), `src/aicad/parts/cable_checks.py` (pure: `CableRule`, `ChainRule`, `cables_ok`, `cables_below`, `chains_of`, `waypoint_motions`, `override_of`), `src/aicad/kernel/cable_checks.py` (`_FACTS`, `facts`, `chain_layout`, `measure_cable_rule`, `measure_chain_rule`).
- Modify: `src/aicad/kernel/cables.py` (`cable_plan` takes each chain's slot from its layout), `src/aicad/kernel/measure.py` (`run_checks` sets `_FACTS`; `_run_one` dispatches the two rules), `src/aicad/kits/mech/slide.py` and `src/aicad/kits/mech/swing.py` (`at_value`: the value given), `src/aicad/parts/cables.py` (`is_exit`), `src/aicad/parts/__init__.py` and `src/aicad/__init__.py` (the exports), `src/aicad/diagnostics.py` (the seven warnings in `ALLOWABLE`), main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §4.2 (their lines, after `foot-load`'s: `tests/test_meta.py` reads them).
- Create: `tests/parts/test_w1_rules.py`, `tests/mech/test_w1_chain_rules.py`.
- Run also: `tests/parts/test_w1_path.py`, `tests/parts/test_w1_catalog.py`, `tests/mech/test_w1_cable_turns.py` (a lone cable lies on its chain's centre line: Task 1's pins hold), `tests/mech/test_w1_depth.py`, `tests/mech/test_w1_body.py`, `tests/mech/test_slide.py`, `tests/mech/test_swing.py`, `tests/mech/test_r1_nested_slide.py`, `tests/test_meta.py`, `tests/test_codes.py`, `tests/test_errors.py`, `tests/test_message_values.py`, `tests/test_build.py`, `tests/test_catalog.py`, `tests/test_process.py` (none changes).

**Interfaces:**
- *Consumes:* Task 1's `solve_cable`, `Solved`, `Free`, `sample`, `Motion`, `room`, `CableSpec.radius`, `cable_data.CABLES`; Task 2's `separator_t()`; Task 3's `stop_way` keying; `aicad.checks.Declaration`, `declares(many=True)`, `short_name`; `kits.mech.checks.motion_of`, `unexported` (the `turns`/`covers` path for `by=`).
- *Produces:* `cables_ok(machine, *, by=())` (a tuple of declarations: one `CableRule` per cable per rule in `RULES`, one `ChainRule` per chain per rule in `CHAIN_RULES`), `RULES` (this task: `bend`, `turn`, `rated`; Task 6 appends `reaches`, `strain`, `length`, `slack`, `current`, `resistance`, `life`), `CHAIN_RULES`; `kernel.cable_checks.facts(node, cable, motions) -> Facts` (the cable solved as built and sampled over `by=`, once per run per cable: `.solved`, `.sampled` per free span, `.motions`), `pose_text(node, facts, where)`, `chain_layout(chain) -> Layout`; `override_of(motion)`; `Slide.at_value`, `Swing.at_value`; `is_exit(port)`; the `cable_rules` functions; the `stack` rule's record (`CheckResult.inputs`: `chain`, `layout`, `slots`, `separator`, `fill`), which Task 7's chains block reads. Task 6 adds rule bodies to `CABLE_RULES` (a dict, rule name to function) without touching the dispatch.

Spec §6, Decisions 19 to 23 and 26. The layout puts an odd one out (the lightest) in the middle of the spare width, so one cable alone is on the chain's centre line (Decision 23): with it at a wall, Task 1's bench cable would sit 6mm off centre and its pinned 100mm span be 100.18.

- [ ] **Step 1: Write the failing tests.** `tests/parts/test_w1_rules.py` (pure: each of the research's worked numbers):

````python
"""The numbers cables_ok checks against (W1 spec §6, §7, §10): a cable's slot, the layout across a chain, the fill,
the cut length and IPC/WHMA-A-620's band, loop resistance, the band off the neutral line, the guaranteed life; each
against the research's worked examples. Pure."""
import math

import pytest

from aicad.parts import cable_rules as cr


def test_a_slot_is_d_plus_a_tenth_at_least_1mm():
    assert (cr.slot(4.0), cr.slot(7.0), cr.slot(9.0), cr.slot(15.0)) == pytest.approx((5.0, 8.0, 10.0, 16.5))


def test_the_routers_x_chain():
    """Spec §8: a spindle cable and Z's motor cable: 9 + 7 ≤ 1.2·15 needs a separator; 18mm of slots; an 08.20 passes
    for a separator up to 2mm, an 08.30 up to 12mm; the heavier at the wall."""
    lay = cr.layout([("z", 7.0, 68, 1), ("spindle", 9.0, 144, 2)], 20, 15)
    assert lay.text() == "| spindle | sep | z |" and lay.slots == (10.0, 8.0) and lay.count == 1
    assert 20 - sum(lay.slots) == pytest.approx(2) and 30 - sum(lay.slots) == pytest.approx(12)
    assert lay.offsets == pytest.approx((-5.0, 6.0))  # each against its wall


def test_the_researchs_gantry_chain():
    """Spec §10: two CF10 4x0,5, a CF9 INI and a CF10 4G1,5: 32mm of slots, a separator between every pair, 27% of an
    08.40's 600mm²."""
    lay = cr.layout([("a", 7.0, 68, 1), ("b", 7.0, 68, 2), ("ini", 5.0, 31, 3), ("sp", 9.0, 144, 4)], 40, 15)
    assert sum(lay.slots) == pytest.approx(32) and lay.count == 3 and lay.names[0] == "sp"
    assert sum(math.pi * d * d / 4 for d in lay.ods) == pytest.approx(160.2, abs=0.1)
    assert cr.fill(lay.ods, 40, 15) == pytest.approx(0.267, abs=1e-3)


def test_the_generic_chain_with_two_6mm_leads():
    """Spec §10: 14mm of slots in its 15mm, and 6 + 6 ≤ 1.2·10 demands a separator: a 1mm bound."""
    lay = cr.layout([("a", 6.0, None, 1), ("b", 6.0, None, 2)], 15, 10)
    assert sum(lay.slots) == pytest.approx(14) and lay.count == 1 and 15 - sum(lay.slots) == pytest.approx(1)


def test_the_layout_is_symmetric_with_the_heaviest_at_the_walls():
    lay = cr.layout([(n, d, g, n) for n, d, g in (("a", 5, 30), ("b", 9, 140), ("c", 7, 68), ("d", 6, 50),
                                                  ("e", 4, 15))], 50, 15)
    assert lay.names[0] == "b" and lay.names[-1] == "c"  # the two heaviest, one at each wall
    assert lay.names[1] == "d" and lay.names[-2] == "a"
    # e, the lightest and odd one out, centred in the gap the wall groups leave: slots b 10, d 7 | a 6, c 8
    assert lay.names[2] == "e" and lay.offsets[2] == pytest.approx((-25 + 10 + 7 + 25 - 8 - 6) / 2)


def test_a_lone_cable_lies_on_the_centre_line():
    """Decision 23: an odd one out is centred in the spare width; one cable alone is the chain's centre line."""
    assert cr.layout([("a", 7, 68, "a")], 30, 15).offsets == (0.0,)
    three = cr.layout([("a", 9, 140, "a"), ("b", 7, 68, "b"), ("c", 5, 31, "c")], 50, 15, separator=2)
    assert three.names == ("a", "c", "b") and three.offsets[0] == pytest.approx(-25 + 10 / 2)  # slot(9) = 10
    assert three.offsets[2] == pytest.approx(25 - 8 / 2)
    assert three.offsets[1] == pytest.approx((-25 + 10 + 2 + 25 - 8 - 2) / 2)  # between the two separators


def test_the_researchs_cut():
    """Spec §7, §10: 550 x 1.05 + 500 + 21 = 1098.5, cut 1100mm, +51/-0."""
    L_cut, exact = cr.cut(550, 0.05, 500, 0, 10 + 11, 0)
    assert (L_cut, exact) == pytest.approx((1100, 1098.5)) and cr.band(L_cut) == 51


@pytest.mark.parametrize("length, plus", [(300, 25), (305, 25), (306, 51), (1500, 51), (1524, 51), (3000, 102),
                                          (7000, 152), (10000, 500)])
def test_the_a620_bands(length, plus):
    assert cr.band(length) == pytest.approx(plus)


def test_loop_resistance_and_the_band_off_the_neutral_line():
    """Spec §10: a 2m run in 0.5mm² adds 0.156Ω, 17% of a 0.9Ω winding; ±15mm for 5.5mm in series 08."""
    ohm = cr.loop_resistance(0.5, 2000)
    assert ohm == pytest.approx(0.156) and round(100 * ohm / 0.9) == 17
    assert cr.loop_resistance(0.34, 2000) is None
    assert cr.in_chain_band(15, 5.5) == pytest.approx(14.92, abs=0.01)


def test_life_by_bend_factor():
    steps = ((6.8, 5_000_000), (7.8, 7_500_000), (8.8, 10_000_000))  # CF5's
    assert (cr.life(steps, 6.0), cr.life(steps, 6.8), cr.life(steps, 8.0), cr.life(steps, 9.6)) == \
        (None, 5_000_000, 7_500_000, 10_000_000)
````

  `tests/mech/test_w1_chain_rules.py` (a rig: a carriage over a 300mm stroke, its chain on the base, each cable from a junction on the carriage through the chain to a terminal on the base):

````python
"""cables_ok's chain rules and its bend, turn and rated rules (W1 spec §6, §10): one call, a check per rule, each
naming its source and the catalogue entry that passes. A rig: a carriage over a 300mm stroke with its chain on the
base; each cable from a port on the carriage through the chain to a port on the base."""
import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, mm
from aicad.core.graph import ModelError
from aicad.kits import mech
from aicad.parts import Cable, CableSpec, DragChain, cables_ok, frame_data as fd


class Base(Part):
    process = "none"
    material = "aluminium_6061"
    count = 3

    def build(self):
        self.body = Box(700 * mm, 300 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        for i in range(self.count):  # terminals 150mm behind the fixed bracket, 30mm apart across
            setattr(self, f"t{i}_frame", Datum.frame(at=(-150 * mm, (30 * i - 30) * mm, 30 * mm), normal="+x"))
            self.port(f"t{i}", getattr(self, f"t{i}_frame"))
        self.side_frame = Datum.frame(at=(0 * mm, 120 * mm, 30 * mm), normal="-y")
        self.port("side", self.side_frame)


class Carriage(Part):
    process = "none"
    material = "aluminium_6061"
    count = 3

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 10 * mm).at(0 * mm, 0 * mm, 200 * mm)
        for i in range(self.count):  # junctions 150mm short of the moving bracket, the run going on along +x
            setattr(self, f"j{i}_frame", Datum.frame(at=(-150 * mm, (30 * i - 30) * mm, 160 * mm), normal="+x"))
            self.port(f"j{i}", getattr(self, f"j{i}_frame"))


class Rig(Assembly):
    """`chain` its chain's catalogue name (or a ChainSpec), `cables` the specs through it, `pos` the carriage's place."""

    chain_name = "IGUS_08_30_R48"
    cables = ("CF10_4G15C", "CF10_4X05C")
    separator: Length = 0 * mm
    pos: Length = 0 * mm
    side = None  # a cable straight from the carriage to the base's side: a span across the slide
    carriage_kind = Carriage

    def build(self):
        self.base = Base()
        spec = self.chain_name if isinstance(self.chain_name, fd.ChainSpec) else fd.drag_chain(self.chain_name)
        h = spec.outer_h.value
        self.chain = DragChain(spec=spec, stroke=300 * mm, position=self.pos, separator=self.separator,
                               pitch=0 * mm if spec.pitch is not None else 15 * mm, tray=self.base)
        self.carriage = self.carriage_kind().at(self.pos, 0 * mm, 2 * spec.r + h / 2 * mm - 160 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=self.pos,
                                chains=[self.chain])
        for i, name in enumerate(self.cables):
            setattr(self, f"c{i}", Cable(name, ends=(getattr(self.carriage, f"j{i}"), getattr(self.base, f"t{i}")),
                                         via=[self.chain]))
        if self.side is not None:
            self.cside = Cable(self.side, ends=(self.carriage.j0, self.base.side))

    def checks(self):
        yield from cables_ok(self, by=[self.slide])


def _rules(params=None, **attrs) -> dict:
    """The rig with `attrs` its class attributes and `params` its parameters, built: its checks by rule."""
    result = build(type("Rig", (Rig,), attrs)(**(params or {})))
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return {c.name.removeprefix("cables_ok(").replace("): ", ":"): c for c in result.checks}, result


def test_the_generic_chain_carries_no_catalogued_chain_cable():
    """Spec §10: CHAIN_10X15_R18 fails bend with CF9_3X014, naming R20 and IGUS_08_10_R25 (the research's "the
    plotter moves from R18 to R25")."""
    rules, _ = _rules(chain_name="CHAIN_10X15_R18", cables=("CF9_3X014",))
    bend = rules["c0:bend"]
    assert not bend.passed and "chain bends at R18 (CHAIN_10X15_R18): CF9_3X014 needs R20 (5·4mm, igus" in \
        bend.message and "IGUS_08_10_R25, the smallest catalogue chain that bends at R20" in bend.message, bend.message


def test_the_generic_chain_with_two_6mm_cables():
    """Spec §10: R18 under the 30 they need; 14mm of slots in its 15 and 6 + 6 ≤ 1.2·10: a separator up to 1mm."""
    six = CableSpec("SIX", od=6 * mm, cores=4, k_moving=5, k_fixed=5, source="the research's example")
    rules, result = _rules(chain_name="CHAIN_10X15_R18", cables=(six, six))
    assert not rules["c0:bend"].passed and "SIX needs R30" in rules["c0:bend"].message
    width = rules["chain:width"]
    assert width.warns == "chain-separator" and "| SIX | sep | SIX |: 14mm of slots and 1 separator in 15mm: passes " \
        "for a separator up to 1mm" in width.message, width.message
    assert any(d.code == "chain-separator" and d.level == "warning" for d in result.diagnostics)


def test_r38_carries_no_spindle_cable_and_names_r48():
    """Spec §8: the router's old chain fails bend on the spindle cable (R45 needed), naming IGUS_08_20_R48."""
    rules, _ = _rules(chain_name="IGUS_08_20_R38")
    bend = rules["c0:bend"]
    assert not bend.passed and "CF10_4G15C needs R45 (5·9mm" in bend.message and \
        "IGUS_08_20_R48, the smallest catalogue chain that bends at R45 or more (its stiffest cable, CF10_4G15C) " \
        "and holds its cables' 18mm of slots" in bend.message, bend.message
    assert rules["c1:bend"].passed  # CF10_4X05C needs R35


def test_an_08_30_r48_carries_both_with_its_separator_unknown_or_given():
    rules, _ = _rules()
    assert rules["c0:bend"].passed and "its inner wall at R45 (R − (hi − d)/2)" in rules["c0:bend"].message
    assert rules["chain:width"].warns == "chain-separator" and "a separator up to 12mm" in rules["chain:width"].message
    assert rules["chain:stack"].passed and "| CF10_4G15C | sep | CF10_4X05C |" in rules["chain:stack"].message
    assert rules["chain:slot"].passed and "CF10_4G15C 10mm, CF10_4X05C 8mm" in rules["chain:slot"].message
    assert "23% of chain's 30 x 15mm section" in rules["chain:fill"].message  # 102mm² of 450
    assert "at least 2·hi" in rules["chain:narrow"].message
    assert "its cables weigh 0.21kg/m against the 0.3kg/m fill" in rules["chain:mass"].message
    given, _ = _rules(params={"separator": 1.5 * mm})
    assert given["chain:width"].warns is None and "19.5mm of 30mm" in given["chain:width"].message


def test_a_slot_over_the_inner_height_and_a_second_row_fail():
    big = CableSpec("BIG", od=14.5 * mm, cores=4, k_moving=3, k_fixed=3, source="a test")
    rules, _ = _rules(cables=(big,))
    assert not rules["chain:slot"].passed and "BIG's slot is 15.9mm" in rules["chain:slot"].message
    many, _ = _rules(chain_name="IGUS_08_30_R48", cables=("CF10_4G15C",) * 3)
    assert many["chain:stack"].passed  # 30mm of slots in 30
    rules, _ = _rules(chain_name="IGUS_08_20_R48", cables=("CF10_4G15C",) * 3)
    stack = rules["chain:stack"]
    assert not stack.passed and "need a second row (30mm of slots in 20mm)" in stack.message and \
        "a wider chain (IGUS_08_30_R48)" in stack.message, stack.message


def test_a_compartment_over_60_percent_warns():
    """Kabelschlepp p.2.05: a 9mm cable alone in a chain of your own 10mm square inside: 64%."""
    tight = fd.ChainSpec("MY_10X10", *(v * mm for v in (10, 10, 14, 16, 48, 110, 125)), pitch=20 * mm)
    rules, _ = _rules(chain_name=tight, cables=("CF10_4G15C",))
    fill = rules["chain:fill"]
    assert fill.warns == "chain-fill" and "a compartment is 64% full, over 60%" in fill.message, fill.message
    assert rules["chain:narrow"].warns == "chain-narrow"  # 10 < 2·10 and R48 > 3·14


class Back(Carriage):
    """The carriage with a port `u` 30mm short of the chain's moving bracket and 70mm over it, facing away from it:
    the cable must turn back into the bracket."""

    def build(self):
        super().build()
        self.u_frame = Datum.frame(at=(-30 * mm, 0 * mm, 230 * mm), normal="-x")
        self.port("u", self.u_frame)


class Turned(Rig):
    cables = ()
    carriage_kind = Back

    def build(self):
        super().build()
        self.c0 = Cable("CF10_4G15C", ends=(self.carriage.u, self.base.t0), via=[self.chain])


def test_a_span_that_cant_turn_is_named_with_the_room_it_needs():
    """Spec §4: the span, the pose and the room it needs, naming the end to move (a junction, not the bracket)."""
    result = build(Turned())
    turn = next(c for c in result.checks if c.name.endswith("c0): turn"))
    assert not turn.passed and "its span 0 (carriage.u to chain.moving) can't turn at R45 (k_fixed 5·9mm" in \
        turn.message and "as built" in turn.message and "a turn this sharp needs" in turn.message and \
        "move carriage.u" in turn.message, turn.message


def test_a_span_across_the_slide_turns_at_k_moving_and_is_sampled():
    """Spec §4: a span whose ends the slide moves apart takes k_moving (5·d for CF9) and is checked at every pose."""
    rules, _ = _rules(cables=(), side="CF9_4X05")
    turn = rules["cside:turn"]
    assert turn.passed and "R27.5 (k_moving: its ends move apart)" in turn.message, turn.message
    assert rules["cside:rated"].passed and "CF9_4X05 is rated for a moving chain" in rules["cside:rated"].message


def test_an_unrated_cable_in_a_chain_warns_naming_a_rated_one():
    plain = CableSpec("PLAIN4", od=5 * mm, cores=4, flex_rated=False)
    rules, _ = _rules(cables=(plain,))
    rated = rules["c0:rated"]
    assert rated.warns == "cable-unrated" and "PLAIN4 is not rated for a moving chain or span" in rated.message and \
        "CF9_INI_4X034" in rated.message, rated.message
    assert not rules["c0:bend"].passed  # its 10·d is 50: R48 too tight


def test_a_motion_left_out_of_by_is_refused():
    class Bare(Rig):
        def checks(self):
            yield from cables_ok(self, by=[])

    result = build(Bare())
    [check] = [c for c in result.checks if c.name.startswith("cables_ok")]
    assert not check.passed and "c0's j0 moves with carriage's motion, which by= does not list" in check.message


def test_a_pose_is_named_as_its_override():
    """Decision 21: `-o pos=...` (the root's own parameter), a slide given a plain number has none."""
    from aicad.parts.cable_checks import override_of

    rig = Rig()
    rig.record()
    assert override_of(rig.slide) == "pos"
    loose = mech.Slide(rig.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm)
    assert override_of(loose) is None
````

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/parts/test_w1_rules.py tests/mech/test_w1_chain_rules.py -q -p no:randomly`
Expected: FAIL at collection (`ImportError: cannot import name 'cable_rules' from 'aicad.parts'`, `cannot import name 'cables_ok'`).

- [ ] **Step 3: The numbers.** Create `src/aicad/parts/cable_rules.py` (each source the research's, each factor a `Factor` with its source):

````python
"""The numbers `cables_ok` checks against (W1 spec §6, §7), each with its source: a cable's slot in a chain, the layout
across the chain's width, the cut length and its IPC/WHMA-A-620 band, loop resistance (IEC 60228 class 5), the
maker's guaranteed life, and the catalogue chain or cable that passes. Pure Python: arithmetic only."""
import math
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.parts.drive_data import Factor

IGUS_FILL = Source("igus e-chain wiki, filling rule", "round electrical cables: at least 10% clearance all round, "
                   "'The minimum distance is always 1 mm'", "maker",
                   url="https://www.igus.eu/energy-chain/wiki/filling-rule",
                   note="Kabelschlepp p.2.04 the same (+10%, > 1.0mm)")
IGUS_SEPARATE = Source("igus designing/filling", "a separator between two cables when d1 + d2 ≤ 1.2·hi; heavy cables "
                       "at the outer walls, symmetric (assembly manual p.9-10)", "maker",
                       url="https://www.igus.com/wpck/3821/designing_filling")
IGUS_SHELF = Source("igus assembly manual", "p.13-14: stacked cables need a shelf above 0.5 m/s and 10,000 double "
                    "strokes a year; no more than two stacked", "maker",
                    url="https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf")
KABEL_FILL = Source("Tsubaki Kabelschlepp technical handbook", "p.2.05: cavity fill at most 60% of each cavity's area; "
                    "p.2.37: a carrier 'may become unstable' when Bi < 2·hi, especially when KR exceeds 3x the link "
                    "height", "maker",
                    url="https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-canada.pdf",
                    note="Dynatect gives the same 60%")
IGUS_STRAIN = Source("igus assembly manual", "p.11-12, 17, 19: strain relief at both ends (at least the moving end), "
                     "no more than 10-30·d from the end of the bend, or integrated in the bracket for chainflex",
                     "maker", url=IGUS_SHELF.url,
                     note="Kabelschlepp p.2.13, 2.36-2.37, 2.39: clamps at both ends")
IGUS_RADIUS = Source("igus assembly manual and bend-radius wiki", "the chain's bend radius 'is always determined by the "
                     "largest or stiffest cable' and 'should always be ≥ the minimum bend radius of the cable'", "maker",
                     url="https://www.igus.eu/flexible-cable/wiki/structure-and-shielding/bend-radius",
                     note="whether igus' R is to the centre line or the inner wall is unstated: the catalogue R is "
                          "compared with k·d (industry practice), the inner-wall radius reported")
A620 = Source("IPC/WHMA-A-620 cable length tolerance, as on Fairview Microwave's drawing FM1016-16", "+25mm up to "
              "305mm, +51mm to 1524mm, +102mm to 3048mm, +152mm to 7620mm, +5% beyond; all -0", "public",
              url="https://www.fairviewmicrowave.com/content/dam/infinite-electronics/product-assets/"
                  "fairview-microwave/2d-drawings/FM1016-16_2D.pdf",
              note="the standard itself is paywalled: vendor drawings reproduce its table")
SLACK_TYPICAL = Source("Solid Edge Harness", "slack 5% of the wire's true length by default (SolidWorks' is 0%)",
                       "typical", url="https://soliddna.com/SEHelp/ST5/EN/w_z/wireprod1d.htm",
                       note="on free spans only: slack inside a clamped chain is a fault")
IEC_60228 = Source("IEC 60228 class 5 (flexible) copper, maximum at 20 °C (mycableengineering's table)",
                   "0.5mm² 39.0, 0.75mm² 26.0, 1.5mm² 13.3 ohm/km", "standard",
                   url="https://mycableengineering.com/knowledge-base/iec-60228-dc-resistance",
                   note="unchecked: not in the research's fact-check round")
CHAIN_FILL_TYPICAL = Source("igus series 08", "the clearance over the bend H + 15 counts a 0.3kg/m fill; the chain "
                            "itself 0.21 to 0.37kg/m over its widths", "maker",
                            url="https://static.chipdip.ru/lib/417/DOC038417326.pdf",
                            note="no weight per width is published: R1's envelope (about 0.61kg/m on an 08.20) "
                                 "counts the chain and a typical fill")

CLEAR_FACTOR = Factor(0.1, IGUS_FILL)  # a slot's clearance: 10% of d ...
CLEAR_FLOOR = Factor(1.0, IGUS_FILL)  # ... at least 1mm
SEPARATE = Factor(1.2, IGUS_SEPARATE)  # a separator when d1 + d2 ≤ 1.2·hi
FILL_MAX = Factor(0.6, KABEL_FILL)
NARROW = Factor(2.0, KABEL_FILL)  # Bi < 2·hi
NARROW_R = Factor(3.0, KABEL_FILL)  # ... and R over 3x the link's height
CLAMP_MAX = Factor(30.0, IGUS_STRAIN)  # an external clamp within 30·d of the bend
SLACK = Factor(0.05, SLACK_TYPICAL)
ROUND = 10.0  # mm: the cut rounds up to this (harness tools: Inventor's 'Adjusted Length Round Up')
RESISTANCE = {0.5: 39.0, 0.75: 26.0, 1.5: 13.3}  # ohm/km by mm², IEC_60228
FILL_TYPICAL = Factor(0.3, CHAIN_FILL_TYPICAL)  # kg/m: the fill R1's chain envelope counts


def slot(d: float) -> float:
    """A cable's slot in a chain (mm): d + max(0.1·d, 1mm) (igus, Kabelschlepp)."""
    return d + max(CLEAR_FACTOR.value * d, CLEAR_FLOOR.value)


@dataclass(frozen=True)
class Layout:
    """A chain's cables across its width, as aicad lays them (W1 spec §6): `names` left to right, `ods`, `slots`,
    `separators` (between neighbours: True where d1 + d2 ≤ 1.2·hi), `offsets` (each cable's centre across the width,
    mm from the chain's middle), `used` the slots and known separators' width."""

    names: tuple
    ods: tuple
    slots: tuple
    separators: tuple
    offsets: tuple
    used: float

    @property
    def count(self) -> int:
        return sum(self.separators)

    def text(self) -> str:
        """`| CF10_4G15C | sep | CF10_4X05C |`."""
        out = []
        for i, name in enumerate(self.names):
            out.append(name)
            if i < len(self.separators) and self.separators[i]:
                out.append("sep")
        return "| " + " | ".join(out) + " |"


def layout(cables, inner_w: float, inner_h: float, separator: float | None = None) -> Layout:
    """`cables` ((name, od mm, g/m or None, key), ...) laid in one row: heaviest at the walls, alternately left and
    right, working inward (igus), a separator between neighbours whose diameters sum to 1.2·hi or less; each wall's
    group packed from its wall, the spare width in the middle, and an odd one out (the lightest) centred in it, so a
    lone cable lies on the chain's centre line. `separator` its thickness, or None (unknown: counted 0 in `used`)."""
    order = sorted(cables, key=lambda c: (-(c[2] if c[2] is not None else -1.0), -c[1], str(c[0])))
    left, right = order[0::2], order[1::2]
    row = left + right[::-1]
    ods = tuple(c[1] for c in row)
    slots = tuple(slot(d) for d in ods)
    seps = tuple(ods[i] + ods[i + 1] <= SEPARATE.value * inner_h + 1e-9 for i in range(len(row) - 1))
    t = separator or 0.0
    middle = len(left) - 1 if len(row) % 2 else None
    offsets = [0.0] * len(row)
    lo = -inner_w / 2
    for i in range(len(left) - (middle is not None)):  # the left group from the left wall
        offsets[i] = lo + slots[i] / 2
        lo += slots[i] + (t if i < len(seps) and seps[i] else 0.0)
    hi = inner_w / 2
    for i in range(len(row) - 1, len(left) - 1, -1):  # the right group from the right wall
        offsets[i] = hi - slots[i] / 2
        hi -= slots[i] + (t if i - 1 >= 0 and seps[i - 1] else 0.0)
    if middle is not None:
        offsets[middle] = (lo + hi) / 2
    used = sum(slots) + t * sum(seps)
    return Layout(tuple(c[0] for c in row), ods, slots, seps, tuple(offsets), used)


def fill(ods, inner_w: float, inner_h: float) -> float:
    """The cables' share of the chain's inner section: Σπd²/4 over Bi·hi."""
    return sum(math.pi * d * d / 4 for d in ods) / (inner_w * inner_h)


def band(length: float) -> float:
    """IPC/WHMA-A-620's plus tolerance for a cut `length` (mm; all -0)."""
    for upto, plus in ((305.0, 25.0), (1524.0, 51.0), (3048.0, 102.0), (7620.0, 152.0)):
        if length <= upto + 1e-9:
            return plus
    return 0.05 * length


def cut(free: float, slack: float, chain: float, clamps: float, ends: float, loops: float) -> tuple[float, float]:
    """`(L_cut, L)`: L = free·(1 + slack) + chain + clamps + ends + loops (the harness tools' formula, slack on free
    spans only), L_cut it rounded up to `ROUND` (A-620 is plus-only: never down)."""
    exact = free * (1 + slack) + chain + clamps + ends + loops
    return ROUND * math.ceil(exact / ROUND - 1e-9), exact


def loop_resistance(mm2: float, length_mm: float) -> float | None:
    """Ohms of a core out and back over `length_mm` at IEC 60228 class 5 (None: a section aicad has no value for)."""
    per_km = next((v for k, v in RESISTANCE.items() if abs(k - mm2) < 1e-9), None)
    return None if per_km is None else 2 * length_mm / 1e6 * per_km


def in_chain_band(inner_h: float, d: float) -> float:
    """±π·e (mm), e = (hi − d)/2: how much longer or shorter a cable lying off the neutral line is through the bend."""
    return math.pi * max(inner_h - d, 0.0) / 2


def life(steps, k: float) -> int | None:
    """The guaranteed double strokes at bend factor `k` from a cable's `life` ((k, strokes), ...): the highest step at
    or under k; None below the first (or none given)."""
    found = [n for f, n in steps if f <= k + 1e-9]
    return found[-1] if found else None
````

- [ ] **Step 4: The declaration.** Create `src/aicad/parts/cable_checks.py`:

````python
"""`cables_ok(self, by=[...])` (W1 spec §6): one call checking every cable below this assembly and every chain that
carries one, each rule a check of its own, named, sourced and measured on the solved cables
(`aicad.kernel.cable_checks`). `by` names the motions, as `turns` takes them: the poses the worst and the shortest
lengths are sampled over. Pure Python.

    yield from cables_ok(self, by=[self.x.travel, self.y.travel, self.x.ztravel])"""
from dataclasses import dataclass

from aicad.checks import Declaration, declares, short_name
from aicad.core.graph import ModelError
from aicad.core.part import Assembly, port_origin
from aicad.core.units import value_text
from aicad.errors import caller_source

RULES = ("bend", "turn", "rated")
CHAIN_RULES = ("slot", "width", "stack", "fill", "narrow", "mass")


@dataclass(frozen=True, eq=False)
class CableRule(Declaration):
    """One of `cables_ok`'s per-cable rules (`RULES`) for `cable` (a `Cable` below `machine`), sampled over
    `motions` (`by=`)."""

    machine: object = None
    cable: object = None
    rule: str = ""
    motions: tuple = ()

    def default_name(self) -> str:
        return f"cables_ok({short_name(self.cable)}): {self.rule}"


@dataclass(frozen=True, eq=False)
class ChainRule(Declaration):
    """One of `cables_ok`'s per-chain rules (`CHAIN_RULES`) for `chain` (a `DragChain`) and the `cables` in the model
    riding it."""

    machine: object = None
    chain: object = None
    cables: tuple = ()
    rule: str = ""

    def default_name(self) -> str:
        return f"cables_ok({short_name(self.chain)}): {self.rule}"


def cables_below(machine) -> tuple:
    """Every `Cable` below `machine`, at any depth, in tree order."""
    from aicad.parts.cables import Cable

    out = []

    def walk(part):
        for child in part.children.values():
            if isinstance(child, Cable):
                out.append(child)
            elif child.kind == "assembly":
                walk(child)

    walk(machine)
    return tuple(out)


def chains_of(cables) -> tuple:
    """The drag chains `cables` ride, once each, in order."""
    return tuple({id(c): c for cable in cables for c in cable.chains}.values())


def _assemblies(top) -> list:
    out = [top]
    for c in top.children.values():
        if c.kind == "assembly":
            out += _assemblies(c)
    return out


def waypoint_motions(cable) -> list:
    """`[(what, motion), ...]`: each motion its build() declares (`parts.cables.declared_motions`, at or below the
    cable's assembly) that moves one of the cable's ends, clips or chains, with the port or chain it moves."""
    from aicad.parts.cables import declared_motions, motions_of

    first = {}
    for what, part in [(p, port_origin(p).owner) for p in cable.stops] + [(c, c) for c in cable.chains]:
        moving, rolling = motions_of(part, cable.owner)
        for k in moving | rolling:
            first.setdefault(k, what)
    found = {}
    for holder in _assemblies(cable.owner):
        for m in declared_motions(holder):
            if id(m) in first and id(m) not in found:
                found[id(m)] = (first[id(m)], m)
    return list(found.values())


def override_of(motion) -> str | None:
    """The `-o` override that sets where `motion` is (W1 spec §5, Decision 21): the parameter, at its own assembly or
    the highest above it, holding the very value given as its `at=` (`Slide(..., at=self.pos)` in an assembly built
    `XStage(pos=self.x_pos)`): a root's bare (`x_pos`), another's by its path (`router.x.pos`); None when no parameter
    holds it."""
    value = getattr(motion, "at_value", None)
    if value is None:
        return None
    found, holder = None, motion.part.owner
    while holder is not None:
        for name in type(holder)._param_specs:
            if vars(holder).get(name) is value:
                found = (holder, name)
        holder = holder.owner
    if found is None:
        return None
    part, name = found
    return name if part.owner is None else f"{part.path}.{name}"


@declares(many=True)
def cables_ok(machine, *, by=()) -> tuple:
    """Each of `RULES` for every cable below `machine` (`self`, at any depth: the root's vouches for its
    sub-assemblies' cables) and each of `CHAIN_RULES` for every chain one rides (W1 spec §6), the poses over `by`:
    the motions (`mech.Slide`s and `mech.Swing`s, or a sub-assembly's exported travel) that move the cables' ends,
    clips and chains, every one of them listed. A tuple of declarations; refused at the call for a motion left out."""
    from aicad.kits.mech.checks import motion_of, unexported
    from aicad.kits.mech.slide import Slide
    from aicad.kits.mech.swing import Swing
    from aicad.parts.cables import model_cables

    source = caller_source()
    if not isinstance(machine, Assembly):
        raise ModelError(f"cables_ok takes the assembly whose cables it checks, cables_ok(self, by=[...]) in its "
                         f"checks(), got {value_text(machine)}", code="bad-check-args", source=source)
    motions = tuple(motion_of(m, "cables_ok by", source) for m in (by if isinstance(by, (list, tuple)) else [by]))
    for m in motions:
        if not isinstance(m, (Slide, Swing)):
            raise ModelError(f"cables_ok by= lists the motions that move the cables' ends (mech.Slide, mech.Swing, or "
                             f"a sub-assembly's exported travel: self.x.travel), got {value_text(m)}",
                             code="bad-check-args", source=source)
        fix = unexported(machine, m)
        if fix is not None:
            raise ModelError(f"cables_ok by: {short_name(m.part)}'s motion is inside a sub-assembly that does not "
                             f"export it: {fix}", code="encapsulation", source=source)
    cables = cables_below(machine)
    if not cables:
        raise ModelError(f"cables_ok: {machine.path} has no Cable below it: declare one in build(), "
                         f"Cable(\"CF10_4X05C\", ends=(a, b), via=[...])", code="bad-check-args", source=source)
    listed = {id(m) for m in motions}
    for cable in cables:
        for what, m in waypoint_motions(cable):
            if id(m) not in listed:
                raise ModelError(f"cables_ok: {short_name(cable)}'s {getattr(what, 'name', what)} moves with "
                                 f"{short_name(m.part)}'s motion, which by= does not list: add its travel (exported: "
                                 f"self.<child>.travel) to cables_ok(self, by=[...])", code="bad-check-args",
                                 source=source)
    out = [CableRule(machine, c, rule, motions, name=f"cables_ok({short_name(c)}): {rule}", source=source)
           for c in cables for rule in RULES]
    for chain in chains_of(cables):
        riding = tuple(c for c in model_cables(chain) if any(chain is x for x in c.chains))
        out += [ChainRule(machine, chain, riding, rule, name=f"cables_ok({short_name(chain)}): {rule}", source=source)
                for rule in CHAIN_RULES]
    return tuple(out)
````

````diff
diff --git a/src/aicad/kits/mech/slide.py b/src/aicad/kits/mech/slide.py
--- a/src/aicad/kits/mech/slide.py
+++ b/src/aicad/kits/mech/slide.py
@@ -98,6 +98,7 @@ class Slide(Exported):
         position = lo if at is None else require(at, "length", "Slide at", source).value
         self.check(position, "Slide at", source)
         self.part, self.vector, self.at = part, vector, position
+        self.at_value = at  # W1: the value given (a parameter's own), so a pose is named as its -o override
         # R1 batch 9 (probe c): a part of a sub-assembly the slide already moves (its part, or one carried) moves with
         # it as a unit: taken, once (it was refused "inside gantry, which does not export this motion")
         listed = expand(carried, "Slide carried", source)
````

````diff
diff --git a/src/aicad/kits/mech/swing.py b/src/aicad/kits/mech/swing.py
--- a/src/aicad/kits/mech/swing.py
+++ b/src/aicad/kits/mech/swing.py
@@ -42,6 +42,7 @@ class Swing(Exported):
         if not lo - 1e-9 <= position <= hi + 1e-9:
             raise GearError(f"Swing at {position:g}deg lies outside its range {lo:g} to {hi:g}deg", source=source)
         self.part, self.about, self.at = part, about, position
+        self.at_value = at  # W1: the value given (a parameter's own), so a pose is named as its -o override
         self.carried = expand(carried, "Swing carried", source)
         self.rides = expand(rides, "Swing rides", source)
 
````

````diff
diff --git a/src/aicad/parts/cables.py b/src/aicad/parts/cables.py
--- a/src/aicad/parts/cables.py
+++ b/src/aicad/parts/cables.py
@@ -211,6 +211,17 @@ def end_sense(cable) -> int:
     return 1 if any(_same(cable.ends[1], other.ends[0]) for other in others) else -1
 
 
+def is_exit(port) -> bool:
+    """Whether `port` is a part's own cable exit (the `lead` of a `Nema`, `Spindle` or `Servo`): the lead starts there,
+    so it takes no allowance, and a span that can't turn moves its other end (Decisions 10, 17)."""
+    from aicad.parts.motors import Nema
+    from aicad.parts.servos import Servo
+    from aicad.parts.tools import Spindle
+
+    origin = port_origin(port)
+    return origin.name == "lead" and isinstance(origin.owner, (Nema, Servo, Spindle))
+
+
 # --- what moves a waypoint -----------------------------------------------------------------------------------------
 
 def declared_motions(assembly) -> tuple:
````

````diff
diff --git a/src/aicad/parts/__init__.py b/src/aicad/parts/__init__.py
--- a/src/aicad/parts/__init__.py
+++ b/src/aicad/parts/__init__.py
@@ -27,12 +27,13 @@ from aicad.parts.servos import Servo, ServoHorn
 from aicad.parts.tools import EndMill, Spindle
 from aicad.parts.cutting import cutting_force
 from aicad.parts.cables import Cable, CableError
+from aicad.parts.cable_checks import CableRule, ChainRule, cables_ok
 
 __all__ = [
     "BallNut", "BallScrew", "EndSupport", "screw_data", *screw_data.__all__,
     "EndMill", "Spindle", "cutting_force", "tool_data", *tool_data.__all__,
     "Bracket", "DragChain", "Extrusion", "TNut", "frame_data", *frame_data.__all__,
-    "Cable", "CableError", "cable_data", *cable_data.__all__,
+    "Cable", "CableError", "CableRule", "ChainRule", "cables_ok", "cable_data", *cable_data.__all__,
     "COUPLER_SLIT_20_6_35X8", "COUPLER_SLIT_25_6_35X8", "COUPLER_SLIT_25_6_35X10", "COUPLER_SLIT_25_8X10",
     "COUPLER_OLDHAM_20_6_35X8", "COUPLER_OLDHAM_25_6_35X10", "COUPLER_JAW_20B_6_35X8", "COUPLER_JAW_20R_6_35X8",
     "BallBearing", "BearingBlock", "Board", "Carriage", "Coupler", "FlangeNut", "Foot", "Idler", "LeadScrew",
````

````diff
diff --git a/src/aicad/__init__.py b/src/aicad/__init__.py
--- a/src/aicad/__init__.py
+++ b/src/aicad/__init__.py
@@ -39,6 +39,7 @@ _LAZY = {
     **dict.fromkeys(("Built", "evaluate"), "aicad.kernel.evaluate"),
     **dict.fromkeys(("build_file", "find_root", "load_part_class", "read_project_file"), "aicad.project"),
     **dict.fromkeys(("Load", "Support", "feet_ok", "holds"), "aicad.structure"),
+    **dict.fromkeys(("cables_ok",), "aicad.parts.cable_checks"),  # W1
 }
 
 __all__ = [
@@ -46,7 +47,7 @@ __all__ = [
     "D_SHAFT_6", "Datum", "Diagnostic", "Draft", "Extrude", "Fillet", "HelicalSweep", "Holes", "Hz", "Insert", "JACK_712A", "KEYSTONE_204", "KEYSTONE_209", "KEYSTONE_228", "KEYSTONE_238",
     "KEYSTONE_290", "KEYSTONE_291", "KEYSTONE_5240", "KEYSTONE_5241", "KEYSTONE_5250", "KEYSTONE_5251", "Length", "Load", "Loft", "M2", "M2_5", "M2_5_HEATSET", "M2_HEATSET", "M3", "M3_FLAT", "M3_HEATSET", "M4", "M4_FLAT", "M4_HEATSET", "M5", "M5_FLAT", "M6", "M6_FLAT", "M8", "Moved", "N", "PANEL_M8", "PANEL_M12", "Part",
     "PanelPart", "Pose", "Revolve", "SHAFT_1_4", "Shaft", "Shell", "Shift", "Sketch", "Split", "Stack", "Support", "Thread", "Tool", "UNC1_4_20", "UNC3_8_16", "UNC6_32", "USB_C", "WOOD_10", "WOOD_10_PAN", "WOOD_12", "WOOD_12_PAN", "WOOD_6", "WOOD_6_PAN",
-    "WOOD_8", "WOOD_8_PAN", "WoodScrew", "any_of", "ball_key", "build", "check", "clearance", "cards", "cm", "deg", "evaluate", "feet_ok", "fit", "fits", "format_result", "g", "gap", "grid", "hex_key", "holds", "hole", "hypot", "inch",
+    "WOOD_8", "WOOD_8_PAN", "WoodScrew", "any_of", "ball_key", "build", "cables_ok", "check", "clearance", "cards", "cm", "deg", "evaluate", "feet_ok", "fit", "fits", "format_result", "g", "gap", "grid", "hex_key", "holds", "hole", "hypot", "inch",
     "insert_hole", "joint", "kg", "lookup", "m", "mass", "mate", "max_overhang", "meeting", "min_wall", "mm", "mm2", "mm3", "no_interference", "polar", "reach", "read_project_file", "rpm", "s", "screw_fits", "W", "screwdriver", "sqrt", "thread", "threads_mate", "thumb_screw", "xyz",
 ]
 
````

- [ ] **Step 5: The measuring.** Create `src/aicad/kernel/cable_checks.py` (a cable's facts once per run: solved as built, each free span sampled over `by=`; the chain's rules on its layout):

````python
"""`cables_ok`'s rules measured (W1 spec §6, §7): each cable solved at the built pose (`kernel.cables`), each free
span whose ends the `by=` motions move apart sampled over their ranges with its bound (`parts.cable_path.sample`),
each chain's cables laid out by igus' rules (`parts.cable_rules.layout`). Each rule's message names its source and
the fix.

All lengths mm."""
import math
from contextvars import ContextVar
from dataclasses import dataclass

from aicad.checks import FAIL, PASS, Input
from aicad.core.part import port_origin
from aicad.kernel.cables import cable_plan, solve_cable
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.units import rel
from aicad.parts import cable_rules as cr
from aicad.parts.cable_path import Motion, room, sample

# one run's solved and sampled cables: (id(node), id(cable), the motions' ids) -> Facts (`run_checks` sets it)
_FACTS: ContextVar[dict | None] = ContextVar("aicad_cable_facts", default=None)


def _mm(x: float) -> str:
    return f"{round(x, 1) + 0.0:g}mm"


@dataclass
class Facts:
    """A cable as `cables_ok` reads it: `solved` at the built pose; each free span's `sampled` (None: no listed
    motion moves its ends apart: one length); `free` its worst free length (each span's worst, its bound in);
    `bound` the bounds summed."""

    solved: object
    sampled: list
    free: float
    bound: float


def _moved_by(motion, part) -> bool:
    """Whether `motion` moves `part`: it, or an assembly holding it, is among the motion's moving parts."""
    p = part
    while p is not None:
        if any(p is x for x in motion.moving):
            return True
        p = p.owner
    return False


def _move(node: Built, motion):
    """How `motion` moves a waypoint, in the world: a slide's ("shift", the world vector of 1mm along it), a swing's
    ("turn", its axis' origin, its axis), per degree."""
    from aicad.kernel.measure import _motion_trsf
    from aicad.kits.mech.swing import Swing

    if isinstance(motion, Swing):
        frame = port_frame(node, motion.about)
        return "turn", tuple(frame.origin), tuple(frame.n)
    v = _motion_trsf(node, motion.shift(motion.at + 1.0)).TranslationPart()
    return "shift", (v.X(), v.Y(), v.Z())


def stop_moves(node: Built, stop, motions) -> dict:
    """The motions (by index into `motions`) that move a free span's end `stop` (("port", port), ("fixed", chain) or
    ("moving", chain)), and how: a chain's fixed bracket moves as the chain does, its moving one with its slide too."""
    kind, what = stop
    out = {}
    for k, m in enumerate(motions):
        if kind == "port":
            moved = _moved_by(m, port_origin(what).owner)
        else:
            moved = _moved_by(m, what) or (kind == "moving" and any(what is c for c in getattr(m, "chains", ())))
        if moved:
            out[k] = _move(node, m)
    return out


def facts(node: Built, cable, motions) -> Facts:
    """`cable` solved as built and each of its free spans sampled over `motions` (W1 spec §4), once per run."""
    from aicad.kits.mech.swing import Swing

    store = _FACTS.get()
    key = (id(node), id(cable), tuple(id(m) for m in motions))
    if store is not None and key in store:
        return store[key]
    solved = solve_cable(node, cable, None, cable_plan(node, cable))
    ranges = [Motion(m.lo, m.hi, m.at, turn=isinstance(m, Swing)) for m in motions]
    sampled, free, bound = [], 0.0, 0.0
    for f in solved.free:
        moves_a, moves_b = stop_moves(node, f.stop_a, motions), stop_moves(node, f.stop_b, motions)
        if moves_a == moves_b:  # moved together, or not at all: one length
            sampled.append(None)
            free += f.length
            continue
        s = sample(f.way_a, f.way_b, f.radius, moves_a, moves_b, ranges)
        sampled.append(s)
        free += s.worst if not math.isnan(s.worst) else f.length
        bound += s.bound
    out = Facts(solved, sampled, free, bound)
    if store is not None:
        store[key] = out
    return out


def pose_text(motions, keys, positions) -> str:
    """A sampled pose as `-o` overrides where each motion's place is a parameter's own value (`-o x_pos=150mm`,
    `aicad.parts.cable_checks.override_of`), else as the motions' labels (`x.plate at 150mm`)."""
    from aicad.kits.mech.swing import Swing
    from aicad.parts.cable_checks import override_of

    out = []
    for k, p in zip(keys, positions):
        m = motions[k]
        name = override_of(m)
        value = round(p, 3) + 0.0
        out.append(f"-o {name}={value:g}{'deg' if isinstance(m, Swing) else 'mm'}" if name else m.label(value))
    return " ".join(out) if all(t.startswith("-o ") for t in out) else ", ".join(out)


# --- chains -----------------------------------------------------------------------------------------------------------

def chain_cables(chain) -> tuple:
    """Every cable in the model that rides `chain`, in tree order (Decision 19)."""
    from aicad.parts.cables import model_cables

    return tuple(c for c in model_cables(chain) if any(chain is x for x in c.chains))


def chain_layout(chain) -> "cr.Layout":
    """`chain`'s cables laid across its width (`cable_rules.layout`), each named by its path."""
    s = chain.spec
    items = [(c.path, c.spec.od.value, None if c.spec.g_per_m is None else c.spec.g_per_m.value, c.path)
             for c in chain_cables(chain)]
    sep = chain.separator_t()
    return cr.layout(items, s.inner_w.value, s.inner_h.value, None if sep is None else sep.value)


def _passing_chain(need_r: float, need_w: float, need_h: float) -> str:
    """The smallest catalogue chain (by R, then inner width) whose R, inner width and height hold `need_*`
    (Decision 22)."""
    from aicad.parts.frame_data import CHAINS

    found = sorted((c for c in CHAINS.values() if c.r.value >= need_r - 1e-9 and c.inner_w.value >= need_w - 1e-9
                    and c.inner_h.value >= need_h - 1e-9), key=lambda c: (c.r.value, c.inner_w.value))
    return found[0].name if found else "none in the catalogue: a chain of your own (DragChain(spec=ChainSpec(...)))"


def _names(chain) -> dict:
    """Each cable's spec name by its path, for a layout's line."""
    return {c.path: c.spec.name for c in chain_cables(chain)}


def _layout_text(chain, lay) -> str:
    names = _names(chain)
    out = []
    for i, path in enumerate(lay.names):
        out.append(names.get(path, path))
        if i < len(lay.separators) and lay.separators[i]:
            out.append("sep")
    return "| " + " | ".join(out) + " |"


# --- the per-cable rules ----------------------------------------------------------------------------------------------

def _span_text(free) -> str:
    return f"its span {free.index} ({free.a} to {free.b})"


def _bend(node, decl, f: Facts):
    cable, spec = decl.cable, decl.cable.spec
    if not cable.chains:
        return PASS, "rides no chain: its free spans' turns are the turn rule's", None, ()
    lines, failed = [], []
    for chain in cable.chains:
        s = chain.spec
        need = spec.radius(True)
        inner = s.r.value - (s.inner_h.value - spec.od.value) / 2
        line = (f"{rel(node, chain)} bends at R{s.r.value:g} ({s.name}): {spec.name} needs R{need:g} "
                f"({spec.k_moving.value:g}·{spec.od.value:g}mm, {spec.k_moving.source.title}); its inner wall at "
                f"R{inner:g} (R − (hi − d)/2)")
        if s.r.value < need - 1e-9:
            stiff = max(chain_cables(chain), key=lambda c: c.spec.radius(True))
            lay = chain_layout(chain)
            failed.append(f"{line}: too tight ({cr.IGUS_RADIUS.title}): "
                          f"{_passing_chain(stiff.spec.radius(True), sum(lay.slots), max(lay.slots))}, the smallest "
                          f"catalogue chain that bends at R{stiff.spec.radius(True):g} or more (its stiffest cable, "
                          f"{stiff.spec.name}) and holds its cables' {_mm(sum(lay.slots))} of slots")
        else:
            lines.append(line)
    if failed:
        return FAIL, "; ".join(failed), None, ()
    return PASS, "; ".join(lines), None, ()


def _movable(free):
    """The end of a span to move (Decision 10): a clip, a junction or a plain port, never a chain's bracket or a
    part's own cable exit; `(label, other's label)`."""
    from aicad.parts.cables import is_exit

    a_ok = free.stop_a[0] == "port" and not is_exit(free.stop_a[1])
    return (free.a, free.b) if a_ok else (free.b, free.a)


def _turn(node, decl, f: Facts):
    cable, spec = decl.cable, decl.cable.spec
    for free, s in zip(f.solved.free, f.sampled):
        at_pose = None if s is None else s.broken
        if free.span is None or at_pose is not None:
            k = spec.k_moving if free.moving else spec.k_fixed
            where = "as built" if free.span is None else f"at {pose_text(decl.motions, s.motions, at_pose)}"
            need = room(free.way_a, free.way_b, free.radius)
            have = math.dist(free.way_a.point, free.way_b.point)
            move, other = _movable(free)
            fix = (f"a turn this sharp needs {_mm(need)}: move {move} {_mm(need - have)} further from {other}, or turn "
                   f"its port toward it" if need is not None else
                   f"no distance along that line gives one: turn {move}'s port (its n) toward {other}")
            message = (f"{_span_text(free)} can't turn at R{free.radius:g} "
                       f"({'k_moving' if free.moving else 'k_fixed'} {k.value:g}·{spec.od.value:g}mm, "
                       f"{k.source.title}) {where}: {_mm(have)} between them, {fix}")
            if spec.stock is not None:  # a stock lead's 10·d is aicad's choice: a warning
                return PASS, message + ", or allow('cable-turn', reason=...)", "cable-turn", ()
            return FAIL, message, None, ()
    radii = sorted({(fr.radius, fr.moving) for fr in f.solved.free})
    words = ", ".join(f"R{r:g} ({'k_moving: its ends move apart' if m else 'k_fixed'})" for r, m in radii)
    return PASS, f"every free span turns at its radius as built and at every sampled pose: {words}", None, ()


def _rated(node, decl, f: Facts):
    from aicad.parts.cable_data import CABLES

    cable, spec = decl.cable, decl.cable.spec
    if not cable.chains and not any(fr.moving for fr in f.solved.free):
        return PASS, "flexes nowhere (no chain, no span across motions): any cable serves", None, ()
    if spec.flex_rated:
        return PASS, f"{spec.name} is rated for a moving chain ({spec.k_moving.source.title})", None, ()
    radius = min((c.spec.r.value for c in cable.chains), default=None)
    fits = sorted((c for c in CABLES.values() if c.flex_rated and c.cores >= spec.cores
                   and (radius is None or c.radius(True) <= radius + 1e-9)), key=lambda c: c.od.value)
    use = fits[0].name if fits else "a chain-rated cable (none in the catalogue bends that tight: a larger chain)"
    return PASS, (f"{spec.name} is not rated for a moving chain or span (igus' failure modes: strands fatigue, cores "
                  f"corkscrew, the jacket wears; Kabelschlepp p.2.08): laid at 10·d, its life refused: {use}, or "
                  f"allow('cable-unrated', reason=...)"), "cable-unrated", ()


CABLE_RULES = {"bend": _bend, "turn": _turn, "rated": _rated}


def measure_cable_rule(node: Built, decl):
    """`decl` (a `CableRule`) on its cable, solved and sampled once per run (`facts`)."""
    from aicad.kernel.measure import _result

    f = facts(node, decl.cable, decl.motions)
    status, message, warns, inputs = CABLE_RULES[decl.rule](node, decl, f)
    return _result(node, decl, status, message, warns=warns, inputs=inputs)


# --- the per-chain rules ----------------------------------------------------------------------------------------------

def measure_chain_rule(node: Built, decl):
    """`decl` (a `ChainRule`) on its chain and every cable in the model riding it (Decision 19)."""
    from aicad.kernel.measure import _result

    chain, s = decl.chain, decl.chain.spec
    lay = chain_layout(chain)
    text = _layout_text(chain, lay)
    hi, bi, slots = s.inner_h.value, s.inner_w.value, sum(lay.slots)
    name = rel(node, chain)
    warns, inputs = None, ()
    if decl.rule == "slot":
        names = _names(chain)
        over = [(names.get(n, n), sl) for n, sl in zip(lay.names, lay.slots) if sl > hi + 1e-9]
        if over:
            n, sl = over[0]
            status = FAIL
            message = (f"{n}'s slot is {_mm(sl)} (d + max(0.1·d, 1mm), {cr.IGUS_FILL.title}), over {name}'s {_mm(hi)} "
                       f"inner height: a taller chain ({_passing_chain(s.r.value, bi, sl)})")
        else:
            status = PASS
            message = (f"each slot fits the {_mm(hi)} inner height: " + ", ".join(
                f"{names.get(n, n)} {_mm(sl)}" for n, sl in zip(lay.names, lay.slots)) + f" ({cr.IGUS_FILL.title})")
    elif decl.rule == "width":
        sep = chain.separator_t()
        if slots > bi + 1e-9:
            status = FAIL
            message = (f"{text}: {_mm(slots)} of slots in {_mm(bi)}: a wider chain "
                       f"({_passing_chain(s.r.value, slots, max(lay.slots))})")
        elif sep is not None and slots + lay.count * sep.value > bi + 1e-9:
            used = slots + lay.count * sep.value
            status = FAIL
            wider = _passing_chain(s.r.value, used, max(lay.slots))
            message = (f"{text}: {_mm(slots)} of slots and {lay.count} separator{'s' if lay.count != 1 else ''} of "
                       f"{_mm(sep.value)} in {_mm(bi)}: a wider chain ({wider})")
        elif sep is not None or not lay.count:
            status = PASS
            message = (f"{text}: {_mm(lay.used)} of {_mm(bi)}" + ("" if lay.count else ", no separator needed")
                       + f" ({cr.KABEL_FILL.title})")
        else:
            bound = (bi - slots) / lay.count
            status, warns = PASS, "chain-separator"
            message = (f"{text}: {_mm(slots)} of slots and {lay.count} separator{'s' if lay.count != 1 else ''} in "
                       f"{_mm(bi)}: passes for a separator up to {_mm(bound)}; its thickness is unpublished: give "
                       f"DragChain(..., separator=), or allow('chain-separator', reason=...)")
    elif decl.rule == "stack":
        if slots > bi + 1e-9:
            status = FAIL
            message = (f"{name}'s cables need a second row ({_mm(slots)} of slots in {_mm(bi)}): stacked cables need "
                       f"a shelf above 0.5 m/s and 10,000 strokes a year ({cr.IGUS_SHELF.title}), and aicad lays none: "
                       f"a wider chain ({_passing_chain(s.r.value, slots, max(lay.slots))})")
        else:
            status = PASS
            message = f"one row, the heaviest at the walls: {text} ({cr.IGUS_SEPARATE.title})"
        names, sep = _names(chain), chain.separator_t()
        inputs = (Input("chain", chain.path, "declared", s.name),  # the cut list's chains block reads this record
                  Input("layout", text, "derived", cr.IGUS_SEPARATE.title),
                  Input("slots", ", ".join(f"{names.get(n, n)} {_mm(sl)}" for n, sl in zip(lay.names, lay.slots)),
                        "derived", cr.IGUS_FILL.title),
                  Input("separator", "unpublished" if sep is None else _mm(sep.value),
                        "typical" if sep is None else "declared", ""),
                  Input("fill", f"{100 * cr.fill(lay.ods, bi, hi):.0f}%", "derived", cr.KABEL_FILL.title))
    elif decl.rule == "fill":
        share = cr.fill(lay.ods, bi, hi)
        compartments, start = [], 0
        spare = max(bi - slots, 0.0) / max(len(lay.ods), 1)
        for i in range(len(lay.ods)):
            if i == len(lay.ods) - 1 or lay.separators[i]:
                group = lay.ods[start:i + 1]
                width = sum(lay.slots[start:i + 1]) + spare * len(group)
                compartments.append(sum(math.pi * d * d / 4 for d in group) / (width * hi))
                start = i + 1
        status = PASS
        message = f"{100 * share:.0f}% of {name}'s {bi:g} x {hi:g}mm section"
        if max(compartments) > cr.FILL_MAX.value + 1e-9:
            warns = "chain-fill"
            message += (f"; a compartment is {100 * max(compartments):.0f}% full, over {100 * cr.FILL_MAX.value:.0f}% "
                        f"({cr.KABEL_FILL.title}): a wider chain, or allow('chain-fill', reason=...)")
        else:
            message += f"; each compartment under 60% ({cr.KABEL_FILL.title})"
    elif decl.rule == "narrow":
        status = PASS
        if bi < cr.NARROW.value * hi:
            message = f"{_mm(bi)} wide, under 2·hi ({_mm(2 * hi)}): Kabelschlepp says it 'may become unstable'"
            if s.r.value > cr.NARROW_R.value * s.outer_h.value:
                warns = "chain-narrow"
                message += (f", and its R{s.r.value:g} is over 3x its link's {_mm(s.outer_h.value)}: a wider chain, or "
                            f"allow('chain-narrow', reason=...)")
            else:
                message += f" (its R{s.r.value:g} under 3x its link's height: info)"
        else:
            message = f"{_mm(bi)} wide, at least 2·hi"
    else:  # mass
        cables = chain_cables(chain)
        per_m = sum(c.spec.g_per_m.value for c in cables if c.spec.g_per_m is not None) / 1000
        unknown = [c.spec.name for c in cables if c.spec.g_per_m is None]
        status = PASS
        unweighed = f" (no weight published for {', '.join(unknown)})" if unknown else ""
        message = (f"its cables weigh {per_m:.2g}kg/m{unweighed}"
                   f" against the {cr.FILL_TYPICAL.value:g}kg/m fill its body counts ({cr.CHAIN_FILL_TYPICAL.title}: "
                   f"R1's envelope): mass() counts them twice")
    return _result(node, decl, status, message, warns=warns, inputs=inputs)
````

````diff
diff --git a/src/aicad/kernel/cables.py b/src/aicad/kernel/cables.py
--- a/src/aicad/kernel/cables.py
+++ b/src/aicad/kernel/cables.py
@@ -170,17 +170,22 @@ class Solved:
 
 
 def cable_plan(node: Built, cable):
-    """`cable`'s plan (`aicad.parts.cables.plan_of`) from its stops' and its chains' brackets' frames as built, once
-    a run (`_PLANS`)."""
+    """`cable`'s plan (`aicad.parts.cables.plan_of`) from its stops' and its chains' brackets' frames as built, each
+    chain's slot the offset its layout gives the cable (`kernel.cable_checks.chain_layout`: every cable riding it);
+    once a run (`_PLANS`)."""
+    from aicad.kernel.cable_checks import chain_layout
+
     store = _PLANS.get()
     if store is not None and (id(node), id(cable)) in store:
         return store[(id(node), id(cable))]
     ways = {id(p): stop_way(node, p) for p in cable.stops}
-    brackets = {}
+    brackets, slots = {}, {}
     for c in cable.chains:
         fixed, moving = port_frame(node, c.fixed), port_frame(node, c.moving)
         brackets[id(c)] = (Way(tuple(fixed.origin), tuple(fixed.n)), Way(tuple(moving.origin), tuple(moving.n)))
-    plan = plan_of(cable, ways, brackets)
+        lay = chain_layout(c)
+        slots[id(c)] = lay.offsets[lay.names.index(cable.path)]
+    plan = plan_of(cable, ways, brackets, slots)
     if store is not None:
         store[(id(node), id(cable))] = plan
     return plan
````

````diff
diff --git a/src/aicad/kernel/measure.py b/src/aicad/kernel/measure.py
--- a/src/aicad/kernel/measure.py
+++ b/src/aicad/kernel/measure.py
@@ -124,12 +124,14 @@ def run_checks(built: Built, profile: Profile, on_error: OnError = aicad_errors_
     from aicad.kernel.connections import _GRAPHS  # E1: one connection graph per assembly per run
     from aicad.kernel.units import _VIEWS  # A1: one flat view per checking node per run
     from aicad.kernel.cables import _PLANS  # W1: each cable's plan read once per run
+    from aicad.kernel.cable_checks import _FACTS  # W1: each cable solved and sampled once per run
 
     results: list[CheckResult] = []
     token = _UNITS.set({})
     graphs_token = _GRAPHS.set({})
     views_token = _VIEWS.set({})
     plans_token = _PLANS.set({})
+    facts_token = _FACTS.set({})
     mass_token = _MASS.set(MassReader(built, profile))  # G2b: mass() and part.mass inside checks()
     try:
         for node in _walk(built):
@@ -141,6 +143,7 @@ def run_checks(built: Built, profile: Profile, on_error: OnError = aicad_errors_
         _GRAPHS.reset(graphs_token)
         _VIEWS.reset(views_token)
         _PLANS.reset(plans_token)
+        _FACTS.reset(facts_token)
     return results
 
 
@@ -372,6 +375,12 @@ def _run_one(node: Built, decl: Declaration, profile: Profile, narrow: list | No
             from aicad.kernel.feet import measure_feet
 
             return measure_feet(node, decl, profile)
+        from aicad.parts.cable_checks import CableRule, ChainRule
+
+        if isinstance(decl, (CableRule, ChainRule)):  # W1: cables_ok
+            from aicad.kernel.cable_checks import measure_cable_rule, measure_chain_rule
+
+            return (measure_cable_rule if isinstance(decl, CableRule) else measure_chain_rule)(node, decl)
         if isinstance(decl, BeltRule):  # G2b
             from aicad.checks import _MASS
             from aicad.kernel.belt_checks import measure_belt_rule
````

- [ ] **Step 6: The codes.**

````diff
diff --git a/src/aicad/diagnostics.py b/src/aicad/diagnostics.py
--- a/src/aicad/diagnostics.py
+++ b/src/aicad/diagnostics.py
@@ -55,7 +55,12 @@ ALLOWABLE = ("thin-wall", "potential-overhang", "exceeds-build-volume", "fragile
              # coupler's rating
              "backdrives", "stall-thrust",
              # R1: a foot loaded under its window (it isolates poorly)
-             "foot-load")
+             "foot-load",
+             # W1: cables_ok's warnings: a stock lead that can't turn at its typical 10·d, a cable not rated for a
+             # moving chain, a clamp past 30·d or the fixed end's removed, a terminal over its rating, separators
+             # unpublished, a compartment over 60%, a narrow chain with a large radius
+             "cable-turn", "cable-unrated", "cable-clamp", "cable-current", "chain-separator", "chain-fill",
+             "chain-narrow")
 # The allowable codes whose diagnostics carry `flags` (what they flagged), so `allow(code, on=x)` can narrow
 # them to one feature, instance, face or port (M2d Task 3). The rest flag nothing narrower than their part
 # (`exceeds-build-volume` measures the whole body): `on=` is refused for them, and they are allowed whole.
````

````diff
diff --git a/docs/superpowers/specs/2026-09-26-aicad-design.md b/docs/superpowers/specs/2026-09-26-aicad-design.md
--- a/docs/superpowers/specs/2026-09-26-aicad-design.md
+++ b/docs/superpowers/specs/2026-09-26-aicad-design.md
@@ -577,6 +577,13 @@ With `hole_dx=45*mm` on the case only, the build stops with `port-mismatch`; wit
 - `backdrives` (warning, allowable: a passing `drives` holding rule (R1)): a lead or ball screw axis off level that falls when unpowered: its load's back-driving torque at the motor, F·l·η2/(2π) (Hiwin M20; no credit for the nut's drag or the motor's detent), held by no brake of at least twice it (`Nema(..., brake=)`, or a braked model), not by the guides' friction (the weight along the slide less any counterbalance, `drives(..., counter=)`, either way, at most the friction drives reads for the guides: μ·m·g·cosθ and the seals' drag, or `friction=`) and by no self-locking lead screw; the message names the torque, the imbalance, the band of counterbalances the friction holds (the weight ± the friction) and both fixes. A counterbalance over the weight by more than the friction lifts the axis when unpowered and warns the same way, naming the over-balance; the torque and thrust rules count the weight less the counterbalance either way (an over-balance is a load the motor pushes down), and the torque rule names an over-balance only past the band, as the holding rule does. A counterbalance on a level slide is refused (`bad-check-args`: it acts against the weight along the slide) *(R1 batch 4, T8-I1; batch 5: the friction band, overriding batch 4's equality to the three figures printed)*.
 - `stall-thrust` (warning, allowable: a passing `drives` thrust rule (R1)): a stalled motor's holding torque, as thrust through the screw (2π·T·η1/l), over its fixed support's permissible axial load (THK), or the torque over its coupler's rating (Misumi): the crash case; a smaller motor, a driver current limit, a larger screw and its unit (a unit fits only the screw machined for it), or a stronger coupler.
 - `foot-load` (warning, allowable: a passing `feet_ok` (R1)): a foot loaded under its maker's load window (Sorbothane: 20 to 30% deflection under load), so it isolates poorly; a smaller or softer foot, or fewer feet.
+- `cable-turn` (warning, allowable: a passing `cables_ok` turn rule (W1)): a stock lead's free span can't turn at the 10·d aicad takes for a lead (its od typical, no maker's k): its span, its pose and the room it needs.
+- `cable-unrated` (warning, allowable: a passing `cables_ok` rated rule (W1)): a cable not rated for a moving chain rides one, or a span across motions; laid at 10·d (Kabelschlepp p.2.08), its life refused; the chain-rated catalogue cable that would pass.
+- `cable-clamp` (warning, allowable: a passing `cables_ok` strain rule (W1)): an external clamp more than 30·d from its bracket (igus manual p.11-12), or the fixed end's clamp removed.
+- `cable-current` (warning, allowable: a passing `cables_ok` current rule (W1)): the current through a cable over its terminal's rating per contact (2.8A on a JST PH, rated 2A).
+- `chain-separator` (warning, allowable: a passing `cables_ok` width rule (W1)): a chain's cables need separators of unpublished thickness; the bound they pass up to, and `DragChain(..., separator=)`.
+- `chain-fill` (warning, allowable: a passing `cables_ok` fill rule (W1)): a compartment over 60% full (Kabelschlepp p.2.05).
+- `chain-narrow` (warning, allowable: a passing `cables_ok` narrow rule (W1)): a chain narrower than twice its inner height whose radius exceeds three times its link's height (Kabelschlepp p.2.37: it "may become unstable").
 - `draft-reduces` (warning): a `Draft` reduces a face's existing lean. A positive draft moves the face outward, because it already leaned further from the pull direction (a tapered or already drafted side, a loft side): `body.side[+u]: already leans 5deg from the pull direction; drafting to 2deg moves it outward (adds material). To lean 7deg in total, use 7deg.` Mirrored, a negative draft moves a face that already leaned further out inward (`... moves it inward (removes material)`; fix round 2). It builds; allow it when the reduction is meant (§3.4) *(M2b Task 6, fix round 1, controller decision)*
 
 *Advisory* (never stops the build, and cannot itself be allowed):
````

- [ ] **Step 7: Run the tests.**

Run: `uv run pytest tests/parts/test_w1_rules.py tests/mech/test_w1_chain_rules.py -q -p no:randomly`
Expected: 28 passed (about 2s).

Run: `uv run pytest tests/parts/test_w1_path.py tests/parts/test_w1_catalog.py tests/mech/test_w1_cable_turns.py tests/mech/test_w1_depth.py tests/mech/test_w1_body.py tests/mech/test_slide.py tests/mech/test_swing.py tests/mech/test_r1_nested_slide.py tests/test_meta.py tests/test_codes.py tests/test_errors.py tests/test_message_values.py tests/test_build.py tests/test_catalog.py tests/test_process.py -q -p no:randomly`
Expected: all pass (about 20s).

- [ ] **Step 8: Commit.**

```bash
git add src/aicad/parts/cable_rules.py src/aicad/parts/cable_checks.py src/aicad/kernel/cable_checks.py \
  src/aicad/kernel/cables.py src/aicad/kernel/measure.py src/aicad/kits/mech/slide.py src/aicad/kits/mech/swing.py \
  src/aicad/parts/cables.py src/aicad/parts/__init__.py src/aicad/__init__.py src/aicad/diagnostics.py \
  docs/superpowers/specs/2026-09-26-aicad-design.md tests/parts/test_w1_rules.py tests/mech/test_w1_chain_rules.py
git commit -m "W1 Task 5: cables_ok: one call, a check per rule; the chain's slot, width, stack, fill, narrow and mass on igus' layout; bend, turn and rated sampled over by=; poses named as -o overrides

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 6: `cables_ok`'s other cable rules: reaches, strain, length, slack, current, resistance, life; external clamps (model: most capable)

**Files:**
- Modify: `src/aicad/parts/cables.py` (`Cable.clamps`, `stops` takes them; `route`: the via with each chain's external clamps in place; `plan_of` follows it), `src/aicad/kernel/cables.py` (`clamp_way`: a clamp passed at the cable's slot; `cable_plan` and `solve_cable` follow `route`), `src/aicad/kernel/cable_checks.py` (`end_terms`, `cable_current`, `clamp_spans`, `length_terms`, `extreme_pose`, `clamp_marks`, the seven rules), `src/aicad/parts/cable_checks.py` (`RULES` gains them).
- Create: `tests/mech/test_w1_cable_rules.py`.
- Run also: `tests/mech/test_w1_chain_rules.py`, `tests/parts/test_w1_rules.py`, `tests/parts/test_w1_path.py`, `tests/parts/test_w1_catalog.py`, `tests/mech/test_w1_cable_turns.py`, `tests/mech/test_w1_depth.py`, `tests/mech/test_w1_body.py`, `tests/occt/test_occt_049.py`, `tests/mech/test_belt.py`, `tests/mech/test_belt_ok.py`, `tests/mech/test_r1_chains.py`, `tests/kernel/test_chains.py`, `tests/test_meta.py`, `tests/test_errors.py` (none changes).

**Interfaces:**
- *Consumes:* Task 5's `facts`, `Facts` (`solved`, `sampled`, `free`, `bound`), `pose_text`, `CABLE_RULES`, `_span_text`, `_mm`; Task 2's `Terminal`, `TERMINALS`, `PLAIN_END`, `DragChain.clamps`, `NemaSpec.lead`; Task 1's `CableSpec.stock`, `.tolerance`, `.life`, `.life_source`; `MotorTorque.current`, `.resistance` (R1).
- *Produces:* `Cable.clamps` (`((chain, end, port), ...)`), `parts.cables.route(cable, enter)`, `kernel.cables.clamp_way(...)`; `kernel.cable_checks.end_terms(cable)` (each end's `(name, allowance, provenance, source, terminal)`), `cable_current(node, cable)`, `length_terms(cable, facts)` (the cut's terms: `free`, `slack`, `chain`, `clamps`, `ends`, `loop`, `exact`, `cut`, `band`), `extreme_pose(decl, facts, shortest=False)`, `clamp_marks(node, cable, facts, terms)`. The `length` rule's record (`CheckResult.inputs`), which Task 7's cut list reads by name: `cable`, `spec`, `cores`, `mm2`, `od`, `free`, `worst`, `shortest`, `bound`, `slack`, `chain`, `in_chain_band`, `clamps`, `end a`, `end b`, `terminal a`, `terminal b`, `port a`, `port b`, `shielded`, `colors`, `pins`, `loop`, `cut`, `given` (a stock lead's or `length=`'s length: not cut, not bought), `band`, `marks`, `g_per_m`, `weight`; and the chain's `stack` record (Task 5): `chain`, `layout`, `slots`, `separator`, `fill`.

Spec §6's per-cable table and §7; Decisions 17, 20, 24 and 25. Two readings worth knowing: a cable's name in a message is its path below the checking assembly (`z`, `x.z_cable`), as the chain rules' are; and the lead's shortest path into a junction 100mm on and 100mm aside is not a quarter turn and two straights (182.8mm) but two 45deg arcs and the diagonal between (20π + 60√2 = 147.7mm), which the test's arithmetic says.

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_w1_cable_rules.py`:

````python
"""cables_ok's per-cable rules past the turn (W1 spec §6, §7): reaches, strain, length, slack, current, resistance and
life. A rig: a NEMA 23 (23HS22, 2.8A, 0.9Ω) on a carriage over a 300mm stroke, its stock 300mm lead to a junction
on the carriage (a JST_XH), a CF10_4X05C from there through an IGUS_08_30_R48 to a ferrule on the base, and a
CF9_4X05 straight from the carriage's side to the base: a span the slide moves apart."""
import math

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, mm
from aicad.kits import mech
from aicad.parts import FERRULE_05, JST_PH, JST_XH, Cable, DragChain, Nema, cables_ok, frame_data as fd

SPEC = fd.drag_chain("IGUS_08_30_R48")
H = 2 * SPEC.r.value + SPEC.outer_h.value / 2  # the moving bracket's height over the fixed one's base: 105.65mm
LEAD_AT = (0.0, -35.2, -50.5)  # a 23HS22's lead port in its own frame (W1 Task 2: the connector keep-out's face)


class Base(Part):
    process = "none"
    material = "aluminium_6061"
    t_x = -150.0  # the ferrule's terminal, 150mm behind the fixed bracket
    clamp_x = -40.0  # an external clamp's port, 40mm outside the fixed bracket

    def build(self):
        self.body = Box(700 * mm, 300 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.t_frame = Datum.frame(at=(self.t_x * mm, 0 * mm, 30 * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_05)
        self.clamp_frame = Datum.frame(at=(self.clamp_x * mm, 0 * mm, SPEC.outer_h / 2), normal="-x")
        self.port("clamp", self.clamp_frame)
        self.k_frame = Datum.frame(at=(50 * mm, 140 * mm, 30 * mm), normal="+z")
        self.port("k", self.k_frame)


class Carriage(Part):
    process = "none"
    material = "aluminium_6061"
    junction = JST_XH

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 10 * mm).at(0 * mm, 0 * mm, 200 * mm)
        self.j_frame = Datum.frame(at=(-150 * mm, 0 * mm, 160 * mm), normal="+x")  # in line with the moving bracket
        self.port("j", self.j_frame, hardware=self.junction)
        self.k_frame = Datum.frame(at=(0 * mm, 100 * mm, 160 * mm), normal="+y")
        self.port("k", self.k_frame)


class Rig(Assembly):
    """`motor_y` how far to the side of the junction the motor's lead leaves; `lead_spec` its lead; `clamps` the
    chain's (each "bracket", None or "clamp": the base's port); `z_length`, `side_length` lengths the cables are
    already cut to."""

    pos: Length = 0 * mm
    motor_y = 100.0
    clamps = ("bracket", "bracket")
    lead_spec = "LEAD_23HS22"
    z_length = None
    side_length = None
    base_kind = Base
    carriage_kind = Carriage

    def build(self):
        self.base = self.base_kind()
        clamps = tuple(self.base.clamp if c == "clamp" else c for c in self.clamps)
        self.chain = DragChain(spec=SPEC, stroke=300 * mm, position=self.pos, separator=1.5 * mm, tray=self.base,
                               clamps=clamps)
        self.carriage = self.carriage_kind().at(self.pos, 0 * mm, (H - 160) * mm)
        # the lead leaves 100mm behind the junction and motor_y to its side, at its height, heading away (-y)
        x, y, z = (-250.0 - LEAD_AT[0], self.motor_y - LEAD_AT[1], H - LEAD_AT[2])
        self.motor = Nema(23, model="23HS22-2804S").at(self.pos + x * mm, y * mm, z * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=self.pos,
                                chains=[self.chain], carried=[self.motor])
        self.lead = Cable(self.lead_spec, ends=(self.motor.lead, self.carriage.j))
        self.z = Cable("CF10_4X05C", ends=(self.carriage.j, self.base.t), via=[self.chain],
                       length=None if self.z_length is None else self.z_length * mm)
        self.side = Cable("CF9_4X05", ends=(self.carriage.k, self.base.k),
                          length=None if self.side_length is None else self.side_length * mm)

    def checks(self):
        yield from cables_ok(self, by=[self.slide])


def _rules(**attrs) -> dict:
    result = build(type("Rig", (Rig,), attrs)())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return {c.name.removeprefix("cables_ok(").replace("): ", ":"): c for c in result.checks}


@pytest.fixture(scope="module")
def rules():
    return _rules()


def _inputs(check) -> dict:
    return {i.name: i.value for i in check.inputs}


def _lead_need(motor_y: float) -> float:
    """The lead's path, out along -y and into the junction along +x 100mm on: two arcs at 10·4mm turning 90deg in
    all and the tangent between their centres (LSL), and the JST_XH's 10mm (its exit takes none)."""
    return 40 * math.pi / 2 + math.hypot(100 - 40, motor_y - 40) + 10


def test_a_stock_lead_reaches_its_junction_with_a_coil_to_stow(rules):
    """Spec §6: the lead's path and its terminal, of the 23HS22's 300mm (no tolerance published)."""
    reaches = rules["lead:reaches"]
    need = _lead_need(100)  # 20π + 60√2 + 10 = 157.7mm
    assert reaches.passed and f"lead reaches as built (no listed motion moves its ends apart): {need:.1f}mm " \
        f"needed of LEAD_23HS22's 300mm (no tolerance published: none taken off" in reaches.message, reaches.message
    assert f"{300 - need:.1f}mm over: a coil to stow" in reaches.message


def test_a_stock_lead_too_short_names_the_shortfall_and_the_fix():
    reaches = _rules(motor_y=300.0)["lead:reaches"]
    need = _lead_need(300)  # 20π + 266.8 + 10 = 339.7mm
    assert not reaches.passed and "lead is too short as built" in reaches.message and \
        f"{need:.1f}mm needed" in reaches.message and \
        "a junction nearer motor and an extension Cable from it" in reaches.message, reaches.message


def test_a_stock_lead_is_not_cut(rules):
    """A stock lead comes in its length: its length line gives the run, not a cut (the reaches line compares)."""
    length = rules["lead:length"]
    assert length.message.startswith("lead: not cut (a stock lead of 300mm: the reaches line compares): its run "
                                     "157.7mm: free 147.7mm (one length: no listed motion moves its ends apart) + "
                                     "motor's exit 0 (its lead starts there) + JST_XH 10"), length.message
    assert _inputs(length)["given"].value == 300


def test_a_lead_of_your_own_is_read_as_given():
    """A stock length and od of your own (the plotter's SG90 lead: stated, no maker's): reaches and length read them,
    their source your text."""
    from aicad.parts import CableSpec

    sg90 = CableSpec("SG90_LEAD", od=4 * mm, cores=3, flex_rated=False, stock=150 * mm, source="stated: a typical lead")
    rules = _rules(lead_spec=sg90)
    reaches = rules["lead:reaches"]
    assert not reaches.passed and "SG90_LEAD's 150mm (no tolerance published: none taken off; stated: a typical lead)" \
        in reaches.message, reaches.message
    assert rules["lead:length"].message.startswith("lead: not cut (a stock lead of 150mm"), rules["lead:length"].message


def test_a_cable_given_a_length_must_reach_with_it():
    reaches = _rules(z_length=300.0)["z:reaches"]
    assert not reaches.passed and "its length= 300mm" in reaches.message, reaches.message
    assert _rules(z_length=2000.0)["z:reaches"].passed


def test_a_cable_too_short_at_one_pose_fails_at_that_pose():
    """Spec §10: the side cable's span is longest at a stroke's end: 250mm reaches as built, not at -o pos=-150mm."""
    reaches = _rules(side_length=250.0)["side:reaches"]
    assert not reaches.passed and "side is too short at -o pos=-150mm: 258.8mm needed" in reaches.message, \
        reaches.message


def test_a_chain_cable_with_no_fixed_length_is_cut_to_it(rules):
    assert "cut to length (its length line): no fixed length to reach" in rules["z:reaches"].message


def test_the_cut_length_is_its_terms_rounded_up(rules):
    """Spec §7: L_cut = ceil10(free·1.05 + chain + clamps + ends + loop), each term in the record; the chain section
    is DragChain.length in whole links; the marks are along the cut cable from end a."""
    length = rules["z:length"]
    got = _inputs(length)
    free, chain, cut = got["free"].value, got["chain"].value, got["cut"].value
    exact = free * 1.05 + chain + 10 + 11
    assert cut == 10 * math.ceil(exact / 10 - 1e-9) and cut - exact < 10 and got["band"].value == 51
    assert f"z: cut {cut:g}mm +51/−0 (A-620): free {free:.1f}mm (one length: no listed motion moves its ends " \
        f"apart; ×1.05, typical) + chain {chain:g}mm (" in length.message, length.message
    assert "links; ±13mm off its neutral line) + JST_XH 10 (typical) + FERRULE_05 11 (sourced)" in length.message
    assert got["marks"] == f"chain.moving {10 + 150 * 1.05:g}mm; chain.fixed {10 + 150 * 1.05 + chain:g}mm"
    assert got["terminal a"] == "JST_XH" and got["terminal b"] == "FERRULE_05" and got["g_per_m"] == 68
    assert got["weight"].value == pytest.approx(68 * cut / 1000)


def test_a_span_across_the_slide_is_sampled_with_its_worst_and_shortest_poses(rules):
    """Spec §4, §7: the side cable's span changes with the slide: its worst at a stroke end (the base's port is 50mm
    along +x), named as -o pos=..., its 0.5mm bound included; the slack line names the excess at the shortest."""
    length, slack = rules["side:length"], rules["side:slack"]
    got = _inputs(length)
    assert got["worst"] == "-o pos=-150mm" and got["shortest"].startswith("-o pos=") and got["bound"].value == 0.5
    assert "at -o pos=-150mm (sampled at 1mm, its 0.5mm bound included; ×1.05, typical)" in length.message
    assert slack.passed and "its span 0 (carriage.k to base.k): " in slack.message and "at its shortest (-o pos=" in \
        slack.message and "a loop or a clip takes it up (drawn taut)" in slack.message, slack.message
    assert "no free span changes length" in rules["z:slack"].message


def test_the_motors_current_reaches_the_chain_cable_through_the_junction(rules):
    """Decision 20: the 23HS22's 2.8A on the lead and, through the junction, on the chain cable."""
    current = rules["z:current"]
    assert current.passed and current.warns is None and "2.8A (motor's winding): JST_XH rated 3A" in \
        current.message and "FERRULE_05: no rating published, not checked" in current.message, current.message
    assert "2.8A (motor's winding)" in rules["lead:current"].message


def test_a_terminal_under_its_current_warns():
    """Spec §6: "2.8A on JST_PH, rated 2A (JST)", naming one rated for it."""
    xh_less = type("Carriage", (Carriage,), {"junction": JST_PH})
    current = _rules(carriage_kind=xh_less)["z:current"]
    assert current.warns == "cable-current" and "on JST_PH, rated 2A (JST" in current.message and \
        "JST_XH (3A), or allow('cable-current', reason=...)" in current.message, current.message


def test_resistance_is_a_share_of_the_winding(rules):
    """Spec §6: IEC 60228's 39.0Ω/km at 0.5mm², out and back over the cut, against the 23HS22's 0.9Ω."""
    cut = _inputs(rules["z:length"])["cut"].value
    ohm = 2 * cut / 1e6 * 39.0
    resistance = rules["z:resistance"]
    assert f"{ohm:.3g}Ω out and back over {cut:g}mm of 0.5mm²" in resistance.message and \
        f"{100 * ohm / 0.9:.0f}% of motor's 0.9Ω winding" in resistance.message, resistance.message
    assert "core section is unpublished: not checked" in rules["lead:resistance"].message


def test_life_at_the_k_used(rules):
    """igus: 5 million double strokes at 5·d; the chain bends CF10_4X05C at 48/7 = 6.86·d."""
    assert "CF10_4X05C bends at 6.86·d in chain (R48): 5 million double strokes guaranteed" in rules["z:life"].message
    assert "CF9_4X05 bends at 5·d on its span 0" in rules["side:life"].message
    assert "flexes nowhere" in rules["lead:life"].message


def test_both_brackets_clamp_by_default(rules):
    strain = rules["z:strain"]
    assert strain.passed and strain.warns is None and "chain.fixed at its bracket's own clamp; chain.moving at its " \
        "bracket's own clamp" in strain.message, strain.message
    assert "rides no chain" in rules["side:strain"].message


def test_an_external_clamp_is_a_stop_and_a_term():
    """Decision 24: the clamp port is passed just outside its bracket; its span is the cut's bracket-to-clamp term
    (no slack), within 30·d; the marks put the fixed end's at the clamp."""
    rules = _rules(clamps=("clamp", "bracket"))
    strain, got = rules["z:strain"], _inputs(rules["z:length"])
    assert strain.passed and "chain.fixed at base.clamp, 40mm from the bracket (within 30·d, 210mm)" in \
        strain.message, strain.message
    assert got["clamps"].value == pytest.approx(40) and "+ clamps 40mm (bracket to clamp)" in rules["z:length"].message
    assert got["marks"].endswith(f"base.clamp {10 + 150 * 1.05 + got['chain'].value + 40:g}mm"), got["marks"]


def test_a_clamp_at_31d_warns():
    """Spec §10: an external clamp at 31·d (217mm for 7mm) warns."""
    far = type("Base", (Base,), {"clamp_x": -217.0, "t_x": -400.0})
    strain = _rules(clamps=("clamp", "bracket"), base_kind=far)["z:strain"]
    assert strain.warns == "cable-clamp" and "chain.fixed's clamp base.clamp is 217mm from the bracket, over 30·d " \
        "(210mm" in strain.message, strain.message


def test_removed_clamps():
    """igus: 'at least the moving end': its clamp removed fails; the fixed end's warns."""
    moving = _rules(clamps=("bracket", None))["z:strain"]
    assert not moving.passed and "chain's moving end has no strain relief" in moving.message, moving.message
    fixed = _rules(clamps=(None, "bracket"))["z:strain"]
    assert fixed.warns == "cable-clamp" and "chain's fixed end has no strain relief" in fixed.message
````

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/mech/test_w1_cable_rules.py -q -p no:randomly`
Expected: FAIL: `KeyError: 'lead:reaches'` and the like (only `bend`, `turn` and `rated` are declared), and `DragChain(clamps=(base.clamp, ...))`'s port is never passed.

- [ ] **Step 3: External clamps in the route.**

````diff
diff --git a/src/aicad/parts/cables.py b/src/aicad/parts/cables.py
--- a/src/aicad/parts/cables.py
+++ b/src/aicad/parts/cables.py
@@ -162,10 +162,19 @@ class Cable(Part):
 
         return tuple(v for v in self._via if isinstance(v, DragChain))
 
+    @property
+    def clamps(self) -> tuple:
+        """`((chain, end, port), ...)`: its chains' external clamps (`DragChain(clamps=)`'s frame ports), each passed as
+        a clip just outside its bracket (Decision 24); a bracket's own clamp is no stop."""
+        return tuple((c, end, p) for c in self.chains for end, p in zip(("fixed", "moving"), c.clamps)
+                     if isinstance(p, Port))
+
     @property
     def stops(self) -> tuple:
-        """Its end and clip ports, in order along it (no chain)."""
-        return (self._ends[0], *(v for v in self._via if isinstance(v, Port)), self._ends[1])
+        """Its end, clip and external clamp ports (no chain): ends[0], the clips in order, the clamps, ends[1] (`route`
+        orders the clamps along it)."""
+        return (self._ends[0], *(v for v in self._via if isinstance(v, Port)), *(p for _, _, p in self.clamps),
+                self._ends[1])
 
     @property
     def holders(self) -> tuple:
@@ -279,9 +288,27 @@ def _turns(a, b, radius: float) -> float:
     return math.inf if found is None else found.turns[0] + found.turns[1]
 
 
+def route(cable, enter: dict) -> tuple:
+    """`cable.via` with its chains' external clamps in place (Decision 24): a chain's clamp at the bracket it enters by
+    just before it, the one at the bracket it leaves by just after (`enter`: id(chain) -> "fixed" or "moving").
+    `((item, chain), ...)`: `chain` the clamp's chain, None for a clip or a chain."""
+    out = []
+    for item in cable.via:
+        if isinstance(item, Port):
+            out.append((item, None))
+            continue
+        fixed, moving = item.clamps
+        first, last = (fixed, moving) if enter[id(item)] == "fixed" else (moving, fixed)
+        out += [(first, item)] if isinstance(first, Port) else []
+        out.append((item, None))
+        out += [(last, item)] if isinstance(last, Port) else []
+    return tuple(out)
+
+
 def plan_of(cable, ways: dict, brackets: dict, slots: dict | None = None) -> Plan:
-    """`cable`'s plan from its stops' frames as built (`ways`: id(port) -> Way, its origin and n) and its chains'
-    brackets (`brackets`: id(chain) -> (the fixed bracket's Way, the moving one's), each its n)."""
+    """`cable`'s plan from its stops' frames as built (`ways`: id(port) -> Way, its origin and n; a clamp's offset to
+    the cable's slot) and its chains' brackets (`brackets`: id(chain) -> (the fixed bracket's Way, the moving one's),
+    each its n). A chain's external clamp is a clip in `signs` (`route`'s order)."""
     from aicad.parts.cable_path import Way
 
     top, spec = cable.owner, cable.spec
@@ -295,8 +322,8 @@ def plan_of(cable, ways: dict, brackets: dict, slots: dict | None = None) -> Pla
         prev = (moving if enter[id(item)] == "fixed" else fixed).point
     # the waypoints in order: (kind, the Way the cable passes it along, the ids of the motions that move it)
     seq = [("end", ways[id(cable.ends[0])], motions_of(port_origin(cable.ends[0]).owner, top)[0])]
-    for item in cable.via:
-        if isinstance(item, Port):
+    for item, _ in route(cable, enter):
+        if isinstance(item, Port):  # a clip, or a chain's external clamp
             seq.append(("clip", ways[id(item)], motions_of(port_origin(item).owner, top)[0]))
             continue
         fixed, moving = brackets[id(item)]
````

````diff
diff --git a/src/aicad/kernel/cables.py b/src/aicad/kernel/cables.py
--- a/src/aicad/kernel/cables.py
+++ b/src/aicad/kernel/cables.py
@@ -22,7 +22,7 @@ from aicad.kernel.faces import FaceKey, faces_of, volume
 from aicad.kernel.tagged import TaggedShape
 from aicad.kernel.units import _below, rel
 from aicad.parts.cable_path import PIECE_TOL, Line, Way, chain_line, moved_piece, moved_span, reversed_piece
-from aicad.parts.cables import CableError, plan_of
+from aicad.parts.cables import CableError, plan_of, route
 from aicad.refs.tags import Tag, TagTable
 
 # one run's cable plans: (id(node), id(cable)) -> Plan (`kernel.measure.run_checks` sets it: every sweep's bands
@@ -75,6 +75,20 @@ def chain_at(node: Built, chain, moves=None, decl=None) -> tuple:
     return chain.position.value + travel_of(built, travel, decl), rigid, built
 
 
+def clamp_way(node: Built, chain, port, slot: float, moves=None, decl=None) -> Way:
+    """A chain's external clamp as the cable passes it (Decision 24): the clamp port's frame (`stop_way`), its origin
+    offset `slot` across the chain's width (the cable's place in the layout, as it leaves the bracket)."""
+    way = stop_way(node, port, moves)
+    _, rigid, built = chain_at(node, chain, moves, decl)
+    across = gp_Dir(0, 1, 0)
+    if built.placement is not None:
+        across = across.Transformed(built.placement)
+    if rigid is not None:
+        across = across.Transformed(rigid)
+    point = tuple(p + slot * c for p, c in zip(way.point, (across.X(), across.Y(), across.Z())))
+    return Way(point, way.direction)
+
+
 @dataclass(frozen=True)
 class Section:
     """A cable's section through a chain: `chain`, its `pieces` in the cable's order, its `length` (the chain's
@@ -178,13 +192,15 @@ def cable_plan(node: Built, cable):
     store = _PLANS.get()
     if store is not None and (id(node), id(cable)) in store:
         return store[(id(node), id(cable))]
-    ways = {id(p): stop_way(node, p) for p in cable.stops}
     brackets, slots = {}, {}
     for c in cable.chains:
         fixed, moving = port_frame(node, c.fixed), port_frame(node, c.moving)
         brackets[id(c)] = (Way(tuple(fixed.origin), tuple(fixed.n)), Way(tuple(moving.origin), tuple(moving.n)))
         lay = chain_layout(c)
         slots[id(c)] = lay.offsets[lay.names.index(cable.path)]
+    ways = {id(p): stop_way(node, p) for p in cable.stops}
+    for c, _, p in cable.clamps:
+        ways[id(p)] = clamp_way(node, c, p, slots[id(c)])
     plan = plan_of(cable, ways, brackets, slots)
     if store is not None:
         store[(id(node), id(cable))] = plan
@@ -200,9 +216,10 @@ def solve_cable(node: Built, cable, moves=None, plan=None, decl=None) -> Solved:
     a, b = cable.ends
     stops.append((label(node, a), stop_way(node, a, moves), ("port", a)))
     k = 0
-    for item in cable.via:
-        if isinstance(item, Port):
-            w = stop_way(node, item, moves)
+    for item, chain in route(cable, plan.enter):
+        if isinstance(item, Port):  # a clip, or a chain's external clamp
+            w = stop_way(node, item, moves) if chain is None else clamp_way(node, chain, item, plan.slot[id(chain)],
+                                                                             moves, decl)
             stops.append((label(node, item), Way(w.point, tuple(plan.signs[k] * c for c in w.direction)),
                           ("port", item)))
             k += 1
@@ -288,8 +305,9 @@ def cable_built(cable, shape, tags: dict, key=None) -> Built:
 
 def gate(built: Built, cable) -> None:
     """Refuse a waypoint reached through a child that does not export it (W1 spec §3, A1's refusal in its own words):
-    each end's and clip's part (`port.owner`, so a frame port forwarded level by level passes, as A1's ports do) and
-    each chain must be the cable's assembly's own child, or exported up to one. `bad-cable`, at the cable's line."""
+    each end's, clip's and external clamp's part (`port.owner`, so a frame port forwarded level by level passes, as
+    A1's ports do) and each chain must be the cable's assembly's own child, or exported up to one. `bad-cable`, at the
+    cable's line."""
     from aicad.core.part import export_gap, export_hint
 
     for target in (*(p.owner for p in cable.stops), *cable.chains):
````

- [ ] **Step 4: The rules.** After `_rated` in `src/aicad/kernel/cable_checks.py` (replacing Task 5's three-rule `CABLE_RULES`), and `RULES` in `src/aicad/parts/cable_checks.py`:

````diff
diff --git a/src/aicad/kernel/cable_checks.py b/src/aicad/kernel/cable_checks.py
--- a/src/aicad/kernel/cable_checks.py
+++ b/src/aicad/kernel/cable_checks.py
@@ -10,6 +10,7 @@ from dataclasses import dataclass
 
 from aicad.checks import FAIL, PASS, Input
 from aicad.core.part import port_origin
+from aicad.core.units import Quantity
 from aicad.kernel.cables import cable_plan, solve_cable
 from aicad.kernel.evaluate import Built, port_frame
 from aicad.kernel.units import rel
@@ -241,7 +242,358 @@ def _rated(node, decl, f: Facts):
                   f"allow('cable-unrated', reason=...)"), "cable-unrated", ()
 
 
-CABLE_RULES = {"bend": _bend, "turn": _turn, "rated": _rated}
+# --- the ends: terminals, allowances, currents ------------------------------------------------------------------------
+
+def end_terms(cable) -> list:
+    """Each end's `(name, allowance mm, provenance, source, terminal or None)` (W1 spec §1, Decision 17): a part's
+    own exit 0 (its lead starts there), a `Terminal`'s allowance, any other end (no terminal, a panel `Connector`)
+    10mm typical."""
+    from aicad.parts.cable_data import PLAIN_END, Terminal
+    from aicad.parts.cables import is_exit
+
+    out = []
+    for port in cable.ends:
+        hw = port.hardware
+        if is_exit(port):
+            out.append((f"{port_origin(port).owner.name}'s exit", 0.0, "measured", "its lead starts there", None))
+        elif isinstance(hw, Terminal):
+            out.append((hw.name, hw.allowance.value, "typical" if hw.allowance.typical else "datasheet",
+                        hw.allowance.source.title, hw))
+        else:
+            what = f"{hw.name} (a panel connector)" if getattr(hw, "name", None) else "a plain end"
+            out.append((what, PLAIN_END.value, "typical", PLAIN_END.source.title, None))
+    return out
+
+
+def _joined(cable) -> tuple:
+    """`cable` and every cable in the model joined to it through junctions (ports two cables end at), in turn."""
+    from aicad.parts.cables import _same, model_cables
+
+    others = model_cables(cable)
+    group, todo = {id(cable): cable}, [cable]
+    while todo:
+        c = todo.pop()
+        for other in others:
+            if id(other) not in group and any(_same(p, q) for p in c.ends for q in other.ends):
+                group[id(other)] = other
+                todo.append(other)
+    return tuple(group.values())
+
+
+def _motors(cable) -> list:
+    """The steppers at an end of `cable` or of a cable joined to it, once each, with their torque data."""
+    from aicad.parts.motors import Nema
+
+    found = {}
+    for c in _joined(cable):
+        for p in c.ends:
+            part = port_origin(p).owner
+            if isinstance(part, Nema) and part.spec.torque is not None:
+                found[id(part)] = part
+    return list(found.values())
+
+
+def cable_current(node: Built, cable) -> tuple:
+    """`(amps, where from)` (Decision 20): the largest of the `current=` of `cable` and of each cable joined to it,
+    and the winding current of a motor at an end of any of them, named below `node`; `(None, "")` when none is
+    known."""
+    best = (None, "")
+    for c in _joined(cable):
+        if c.current is not None and (best[0] is None or c.current > best[0]):
+            best = (c.current, f"{rel(node, c)}'s current=")
+    for motor in _motors(cable):
+        amps = motor.spec.torque.current
+        if amps is not None and (best[0] is None or amps > best[0]):
+            best = (amps, f"{rel(node, motor)}'s winding")
+    return best
+
+
+# --- what the cut length is made of -----------------------------------------------------------------------------------
+
+def _worst(free, s) -> float:
+    """A free span's worst length: its sample's (the bound in), else its one length."""
+    return free.length if s is None or math.isnan(s.worst) else s.worst
+
+
+def clamp_spans(cable, f: Facts) -> dict:
+    """`{span index: the clamp port}`: the spans from a chain's bracket to its external clamp (Decision 24: the cut
+    list's bracket-to-clamp term, no slack)."""
+    out = {}
+    for free in f.solved.free:
+        stops = {free.stop_a[0]: free.stop_a[1], free.stop_b[0]: free.stop_b[1]}
+        for chain, end, port in cable.clamps:
+            if stops.get(end) is chain and stops.get("port") is port:
+                out[free.index] = port
+    return out
+
+
+def length_terms(cable, f: Facts) -> dict:
+    """The cut length's terms (W1 spec §7): `free` (the free spans at their worst, the bound in, less the clamps'),
+    `slack`, `chain` (its sections), `clamps` (bracket to clamp), `ends` (`end_terms`), `loop`, `exact`, `cut` (up to
+    10mm) and `band` (A-620's plus)."""
+    clamped = clamp_spans(cable, f)
+    clamps = sum(_worst(fr, s) for fr, s in zip(f.solved.free, f.sampled) if fr.index in clamped)
+    ends = end_terms(cable)
+    cut, exact = cr.cut(f.free - clamps, cable.slack, f.solved.chain_length, clamps, sum(e[1] for e in ends),
+                        cable.loop.value)
+    return {"free": f.free - clamps, "slack": cable.slack, "chain": f.solved.chain_length, "clamps": clamps,
+            "ends": ends, "loop": cable.loop.value, "exact": exact, "cut": cut, "band": cr.band(cut)}
+
+
+def extreme_pose(decl, f: Facts, shortest: bool = False) -> str | None:
+    """The pose at which the cable's most changing span is longest (or shortest), as `-o` overrides (`pose_text`);
+    None when no listed motion moves a span's ends apart."""
+    moving = [s for s in f.sampled if s is not None and s.motions and not math.isnan(s.worst)]
+    if not moving:
+        return None
+    s = max(moving, key=lambda s: s.worst - s.bound - s.shortest)
+    return pose_text(decl.motions, s.motions, s.shortest_at if shortest else s.worst_at)
+
+
+def clamp_marks(node: Built, cable, f: Facts, terms: dict) -> list:
+    """Each strain relief's distance from end a along the cut cable (Decision 25): `[(where, mm), ...]`, the free
+    spans at their worst with slack (a bracket-to-clamp span without), each chain section its length; a bracket's own
+    clamp at the bracket, an external one at its port, none where a clamp is removed. A service loop is at end b."""
+    clamped = clamp_spans(cable, f)
+    worst = {fr.index: _worst(fr, s) for fr, s in zip(f.solved.free, f.sampled)}
+    out, run = [], terms["ends"][0][1]
+    for part in f.solved.parts:
+        if hasattr(part, "span"):  # a free span
+            if part.index in clamped:
+                first = part.stop_a[0] == "port"  # the clamp before its bracket
+                where = part.a if first else part.b
+                out += [(where, run)] if first else []
+                run += worst[part.index]
+                out += [] if first else [(where, run)]
+            else:
+                run += worst[part.index] * (1 + cable.slack)
+            continue
+        relief = dict(zip(("fixed", "moving"), part.chain.clamps))
+        leave = "moving" if part.enter == "fixed" else "fixed"
+        for end, at in ((part.enter, run), (leave, run + part.length)):
+            if relief[end] == "bracket":
+                out.append((f"{rel(node, part.chain)}.{end}", at))
+        run += part.length
+    return out
+
+
+def _have(cable) -> tuple:
+    """`(mm, words)`: the length a stock lead or a cable given `length=` has to reach with, its tolerance off."""
+    spec = cable.spec
+    if cable.length is not None:
+        return cable.length.value, f"its length= {_mm(cable.length.value)}"
+    if spec.tolerance is None:
+        return spec.stock.value, (f"{spec.name}'s {_mm(spec.stock.value)} (no tolerance published: none taken off; "
+                                  f"{spec.stock.source.title})")
+    return spec.stock.value - spec.tolerance.value, (f"{spec.name}'s {_mm(spec.stock.value)} less its "
+                                                     f"{_mm(spec.tolerance.value)} tolerance "
+                                                     f"({spec.stock.source.title})")
+
+
+# --- the per-cable rules, continued (Task 6) --------------------------------------------------------------------------
+
+def _reaches(node, decl, f: Facts):
+    from aicad.parts.cables import is_exit
+
+    cable, spec = decl.cable, decl.cable.spec
+    if cable.length is None and spec.stock is None:
+        exits = [port_origin(p).owner for p in cable.ends if is_exit(p)]
+        lead = getattr(exits[0].spec, "lead", "") if exits else ""
+        if lead:
+            return PASS, (f"{rel(node, cable)} starts at {rel(node, exits[0])}'s exit, where its {lead} leaves: as if "
+                          f"the lead were cut off; to keep it, end the lead at a junction (Cable(\"{lead}\", "
+                          f"ends=(motor.lead, junction))) and run this cable from there"), None, ()
+        return PASS, f"{rel(node, cable)} is cut to length (its length line): no fixed length to reach", None, ()
+    ends = end_terms(cable)
+    need = f.free + f.solved.chain_length + sum(e[1] for e in ends)
+    have, words = _have(cable)
+    pose = extreme_pose(decl, f)
+    where = f"at {pose}" if pose else "as built (no listed motion moves its ends apart)"
+    if need > have + 1e-9:
+        near = next((port_origin(p).owner for p in cable.ends if is_exit(p)), port_origin(cable.ends[0]).owner)
+        return FAIL, (f"{rel(node, cable)} is too short {where}: {_mm(need)} needed (its path at its worst, the "
+                      f"sampling bound in, and its ends' {_mm(sum(e[1] for e in ends))}), {words}: a junction nearer "
+                      f"{rel(node, near)} and an extension Cable from it"), None, ()
+    return PASS, (f"{rel(node, cable)} reaches {where}: {_mm(need)} needed of {words}; {_mm(have - need)} over: a coil "
+                  f"to stow"), None, ()
+
+
+def _strain(node, decl, f: Facts):
+    cable, d = decl.cable, decl.cable.spec.od.value
+    if not cable.chains:
+        return PASS, "rides no chain: no strain relief to check", None, ()
+    clamped = {id(port): i for i, port in clamp_spans(cable, f).items()}
+    worst = {fr.index: _worst(fr, s) for fr, s in zip(f.solved.free, f.sampled)}
+    lines, warn = [], None
+    for chain in cable.chains:
+        name = rel(node, chain)
+        for end, clamp in zip(("fixed", "moving"), chain.clamps):
+            if clamp is None and end == "moving":
+                return FAIL, (f"{name}'s moving end has no strain relief (clamps=(..., None)): igus fixes a cable at "
+                              f"least at the moving end ({cr.IGUS_STRAIN.title}, {cr.IGUS_STRAIN.where.split(':')[0]}):"
+                              f" keep its bracket's clamp (the default) or give an external clamp's port"), None, ()
+            if clamp is None:
+                warn = warn or (f"{name}'s fixed end has no strain relief (clamps=(None, ...)): igus and Kabelschlepp "
+                                f"clamp both ends ({cr.IGUS_STRAIN.title}): keep its bracket's clamp, or "
+                                f"allow('cable-clamp', reason=...)")
+                continue
+            if clamp == "bracket":
+                lines.append(f"{name}.{end} at its bracket's own clamp")
+                continue
+            run = worst[clamped[id(clamp)]]
+            limit = cr.CLAMP_MAX.value * d
+            if run > limit + 1e-9:
+                warn = warn or (f"{name}.{end}'s clamp {rel(node, clamp.owner)}.{clamp.name} is {_mm(run)} from the "
+                                f"bracket, over 30·d ({_mm(limit)}, {cr.IGUS_STRAIN.title}): move it nearer, or "
+                                f"allow('cable-clamp', reason=...)")
+                continue
+            lines.append(f"{name}.{end} at {rel(node, clamp.owner)}.{clamp.name}, {_mm(run)} from the bracket "
+                         f"(within 30·d, {_mm(limit)})")
+    if warn:
+        return PASS, warn, "cable-clamp", ()
+    return PASS, "clamped " + "; ".join(lines) + f" ({cr.IGUS_STRAIN.title})", None, ()
+
+
+def _end_words(name: str, allowance: float, provenance: str) -> str:
+    said = {"datasheet": "sourced", "typical": "typical"}.get(provenance, "its lead starts there")
+    return f"{name} {allowance:g} ({said})"
+
+
+def _length(node, decl, f: Facts):
+    cable, spec = decl.cable, decl.cable.spec
+    t = length_terms(cable, f)
+    worst, shortest = extreme_pose(decl, f), extreme_pose(decl, f, shortest=True)
+    slack = "typical" if cable.slack == cr.SLACK.value else "given"
+    given = cable.length if cable.length is not None else spec.stock  # a length it comes in: never cut
+    times = "" if given is not None else f"; ×{1 + cable.slack:g}, {slack}"
+    how = (f"at {worst} (sampled at 1mm, its {_mm(f.bound)} bound included{times})" if worst
+           else f"(one length: no listed motion moves its ends apart{times})")
+    bands = [(s.chain, cr.in_chain_band(s.chain.spec.inner_h.value, spec.od.value)) for s in f.solved.sections]
+    chains = "".join(f" + chain {_mm(s.length)} ({s.chain.links} links; ±{band:.0f}mm off its neutral line)"
+                     for s, (_, band) in zip(f.solved.sections, bands))
+    clamps = f" + clamps {_mm(t['clamps'])} (bracket to clamp)" if t["clamps"] else ""
+    ends = "".join(f" + {_end_words(n, a, p)}" for n, a, p, _, _ in t["ends"])
+    loop = f" + loop {_mm(t['loop'])} (given)" if t["loop"] else ""
+    if given is None:
+        head = f"cut {t['cut']:g}mm +{t['band']:g}/−0 (A-620)"
+    else:  # its run as reaches reads it: the path at its worst and its ends, no slack
+        what = "its length=" if cable.length is not None else "a stock lead of"
+        run = f.free + t["chain"] + sum(e[1] for e in t["ends"])
+        head = f"not cut ({what} {_mm(given.value)}: the reaches line compares): its run {_mm(run)}"
+    message = f"{rel(node, cable)}: {head}: free {_mm(t['free'])} {how}{chains}{clamps}{ends}{loop}"
+    grams = None if spec.g_per_m is None else spec.g_per_m.value * t["cut"] / 1000
+    inputs = [Input("cable", cable.path, "declared", cable.source or ""),
+              Input("spec", spec.name, "datasheet" if spec.flex_rated else "typical", spec.source),
+              Input("cores", spec.cores, "datasheet", spec.source),
+              Input("mm2", "" if spec.mm2 is None else spec.mm2.value, "datasheet", spec.source),
+              Input("od", Quantity(spec.od.value, "length"), "typical" if getattr(spec.od, "typical", False)
+                    else "datasheet", spec.od.source.title),
+              Input("free", Quantity(t["free"], "length"), "derived", "the free spans at their worst, the bound in"),
+              Input("worst", worst or "", "derived", "the longest pose sampled"),
+              Input("shortest", shortest or "", "derived", "the shortest pose sampled"),
+              Input("bound", Quantity(f.bound, "length"), "derived", "half a sampling step per motion"),
+              Input("slack", t["slack"], "typical" if slack == "typical" else "declared", cr.SLACK_TYPICAL.title),
+              Input("chain", Quantity(t["chain"], "length"), "derived",
+                    ", ".join(f"{s.chain.path}: {s.chain.links} links" for s in f.solved.sections)),
+              Input("in_chain_band", ", ".join(f"±{band:.1f}mm" for _, band in bands), "derived",
+                    "π·(hi − d)/2: not added (the installer sets it at the clamp marks)"),
+              Input("clamps", Quantity(t["clamps"], "length"), "measured", "bracket to clamp"),
+              *(Input(f"end {'ab'[i]}", Quantity(a, "length"), p, f"{n}: {src}")
+                for i, (n, a, p, src, _) in enumerate(t["ends"])),
+              *(Input(f"terminal {'ab'[i]}", "" if term is None else term.name, "declared", "")
+                for i, (_, _, _, _, term) in enumerate(t["ends"])),
+              *(Input(f"port {'ab'[i]}", f"{port.owner.path}.{port.name}", "declared", "")
+                for i, port in enumerate(cable.ends)),
+              Input("shielded", spec.shielded, "datasheet", spec.source),
+              Input("colors", " ".join(spec.colors), "datasheet", spec.source),
+              Input("pins", " ".join(spec.pins), "datasheet", spec.source),
+              Input("loop", Quantity(t["loop"], "length"), "declared", ""),
+              Input("cut", Quantity(t["cut"], "length"), "derived", "rounded up to 10mm"),
+              Input("given", "" if given is None else Quantity(given.value, "length"),
+                    "declared" if cable.length is not None else "datasheet",
+                    "" if given is None or cable.length is not None else given.source.title),
+              Input("band", Quantity(t["band"], "length"), "datasheet", cr.A620.title),
+              Input("marks", "; ".join(f"{w} {_mm(at)}" for w, at in clamp_marks(node, cable, f, t)), "derived",
+                    "each strain relief's distance from end a"),
+              Input("g_per_m", "" if spec.g_per_m is None else spec.g_per_m.value, "datasheet", spec.source),
+              Input("weight", "" if grams is None else Quantity(grams, "mass"), "derived", "the cut times its g/m")]
+    return PASS, message, None, tuple(inputs)
+
+
+def _slack(node, decl, f: Facts):
+    cable = decl.cable
+    lines = []
+    for free, s in zip(f.solved.free, f.sampled):
+        if s is None or not s.motions or math.isnan(s.worst):
+            continue
+        excess = s.worst - s.bound - s.shortest
+        lines.append(f"{_span_text(free)}: {_mm(excess)} at its shortest "
+                     f"({pose_text(decl.motions, s.motions, s.shortest_at)})")
+    if not lines:
+        return PASS, "no free span changes length with the listed motions", None, ()
+    return PASS, "; ".join(lines) + ": a loop or a clip takes it up (drawn taut)", None, ()
+
+
+def _current(node, decl, f: Facts):
+    from aicad.parts.cable_data import TERMINALS
+
+    cable = decl.cable
+    amps, origin = cable_current(node, cable)
+    if amps is None:
+        return PASS, ("no current known (no motor at its ends or through a junction): not checked; give "
+                      "Cable(..., current=)"), None, ()
+    lines = []
+    for name, _, _, _, term in end_terms(cable):
+        if term is None:
+            lines.append(f"{name}: no terminal, not checked")
+        elif term.rating is None:
+            lines.append(f"{term.name}: no rating published, not checked")
+        elif amps > term.rating + 1e-9:
+            fits = sorted((t for t in TERMINALS.values() if t.rating is not None and t.rating >= amps - 1e-9
+                           and (t.pins is None or t.pins >= cable.spec.cores)), key=lambda t: t.rating)
+            use = f"{fits[0].name} ({fits[0].rating:g}A)" if fits else "a terminal rated for it"
+            return PASS, (f"{amps:g}A ({origin}) on {term.name}, rated {term.rating:g}A ({term.rating_source.title}): "
+                          f"{use}, or allow('cable-current', reason=...)"), "cable-current", ()
+        else:
+            lines.append(f"{term.name} rated {term.rating:g}A ({term.rating_source.title})")
+    return PASS, f"{amps:g}A ({origin}): " + "; ".join(lines), None, ()
+
+
+def _resistance(node, decl, f: Facts):
+    cable, spec = decl.cable, decl.cable.spec
+    if spec.mm2 is None:
+        return PASS, f"{spec.name}'s core section is unpublished: not checked", None, ()
+    cut = length_terms(cable, f)["cut"]
+    ohm = cr.loop_resistance(spec.mm2.value, cut)
+    if ohm is None:
+        return PASS, (f"{spec.mm2.value:g}mm²: aicad has IEC 60228's class 5 values for 0.5, 0.75 and 1.5mm² only: "
+                      f"not checked"), None, ()
+    motors = [m for m in _motors(cable) if m.spec.torque.resistance]
+    share = "" if not motors else (f", {100 * ohm / motors[0].spec.torque.resistance:.0f}% of "
+                                   f"{rel(node, motors[0])}'s {motors[0].spec.torque.resistance:g}Ω winding")
+    return PASS, (f"{ohm:.3g}Ω out and back over {cut:g}mm of {spec.mm2.value:g}mm² ({cr.IEC_60228.title}, "
+                  f"unchecked){share}"), None, ()
+
+
+def _life(node, decl, f: Facts):
+    cable, spec = decl.cable, decl.cable.spec
+    if not cable.chains and not any(fr.moving for fr in f.solved.free):
+        return PASS, "flexes nowhere (no chain, no span across motions): no life to state", None, ()
+    if not spec.flex_rated or not spec.life:
+        return PASS, f"{spec.name}: no guaranteed life (not chain-rated, or none published)", None, ()
+    ks = [(c.spec.r.value / spec.od.value, f"in {rel(node, c)} (R{c.spec.r.value:g})") for c in cable.chains]
+    ks += [(fr.radius / spec.od.value, f"on {_span_text(fr)}") for fr in f.solved.free if fr.moving]
+    k, where = min(ks)
+    n = cr.life(spec.life, k)
+    if n is None:
+        return PASS, f"{spec.name} bends at {k:.3g}·d {where}, under its rated {spec.k_moving.value:g}·d: no life " \
+                     f"given", None, ()
+    return PASS, (f"{spec.name} bends at {k:.3g}·d {where}: {n / 1e6:g} million double strokes guaranteed "
+                  f"({spec.life_source.title})"), None, ()
+
+
+CABLE_RULES = {"bend": _bend, "turn": _turn, "rated": _rated, "reaches": _reaches, "strain": _strain,
+               "length": _length, "slack": _slack, "current": _current, "resistance": _resistance, "life": _life}
 
 
 def measure_cable_rule(node: Built, decl):
````

````diff
diff --git a/src/aicad/parts/cable_checks.py b/src/aicad/parts/cable_checks.py
--- a/src/aicad/parts/cable_checks.py
+++ b/src/aicad/parts/cable_checks.py
@@ -12,7 +12,7 @@ from aicad.core.part import Assembly, port_origin
 from aicad.core.units import value_text
 from aicad.errors import caller_source
 
-RULES = ("bend", "turn", "rated")
+RULES = ("bend", "turn", "rated", "reaches", "strain", "length", "slack", "current", "resistance", "life")
 CHAIN_RULES = ("slot", "width", "stack", "fill", "narrow", "mass")
 
 
````

- [ ] **Step 5: Run the tests.**

Run: `uv run pytest tests/mech/test_w1_cable_rules.py -q -p no:randomly`
Expected: 17 passed (about 2s).

Run: `uv run pytest tests/mech/test_w1_chain_rules.py tests/parts/test_w1_rules.py tests/parts/test_w1_path.py tests/parts/test_w1_catalog.py tests/mech/test_w1_cable_turns.py tests/mech/test_w1_depth.py tests/mech/test_w1_body.py tests/occt/test_occt_049.py tests/mech/test_belt.py tests/mech/test_belt_ok.py tests/mech/test_r1_chains.py tests/kernel/test_chains.py tests/test_meta.py tests/test_errors.py -q -p no:randomly`
Expected: all pass (about 90s).

- [ ] **Step 6: Commit.**

```bash
git add src/aicad/parts/cables.py src/aicad/kernel/cables.py src/aicad/kernel/cable_checks.py \
  src/aicad/parts/cable_checks.py tests/mech/test_w1_cable_rules.py
git commit -m "W1 Task 6: cables_ok's reaches, strain, length (the cut and its record), slack, current, resistance and life; a chain's external clamps passed as stops

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 7: `aicad export --format cables` and `export --no-checks` (model: standard)

**Files:**
- Create: `src/aicad/kernel/cable_export.py` (`export_cables`, `cut_list`, `harness`, `yaml_text`, `COLUMNS`, `_wireviz`), `tests/test_w1_export.py`.
- Modify: `src/aicad/kernel/export.py` (`export` hands `cables` to `export_cables`; `out_root` and `blocked` drawn out of `_prepared` for it to share), `src/aicad/actions.py` (`export` takes `checks`; `runs_checks` honours `checks=false` for it; `cables` refuses it; the table and the docstring), `src/aicad/cli.py` (`--format cables`, `--checks/--no-checks`, the usage and docstring), `src/aicad/mcp_server.py` (the export tool's `format` gains `cables`, and `checks`), `src/aicad/replies.py` (`export_text` adds WireViz's line), main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` (`export-blocked`, `bad-export-args` and the MCP table's `export` row).
- Edit (a pin): `tests/test_mcp.py:540` (`test_the_tool_schemas_carry_enums_and_bounds`, the export format's enum gains `cables`: W1 Task 7).
- Run also: `tests/test_cli.py`, `tests/test_mcp.py`, `tests/kernel/test_export.py`, `tests/test_skipped_checks.py` (`export` still runs the checks by default), `tests/test_worker_actions.py`, `tests/test_meta.py`, `tests/mech/test_w1_cable_rules.py`.

**Interfaces:**
- *Consumes:* Task 6's `length` record and Task 5's `stack` record (by input name: the list in Task 6's Interfaces); `kernel.export._tail`, `_write`, `ExportBlocked`, `ExportFailed`, `BAD_ARGS_CODE`; `parts.cables.model_cables`.
- *Produces:* `export(result, "cables", out_dir=)` -> `{"format": "cables", "files": [{"path", "bytes", "format", "part"}], "warnings", "failed_checks", "wireviz": {"ran", "message"}}`; `<out>/cables/<root>.cuts.tsv` and `<root>.harness.yml`; `kernel.export.out_root(result, out_dir)`, `blocked(result)`; `runs_checks("export", {"checks": False}) is False`. Task 9 and 10 export their showcases with it; Task 11's help names it.

Spec §7 and Decisions 27, 28 and 32: a stock lead or a `length=` cable comes in its length, so its row gives that length ("1000 (stock: not cut)"), no band, and it stays out of the metres to buy (listed as not bought by the metre); the harness gives WireViz the wire as it is. Each cable is named by its full path (`router.x.z_cable`), as export names parts, and so is each port (a junction shared by a root's cable and a sub-assembly's is one connector). The keys written are WireViz 0.4.1's `docs/syntax.md` (fetched while planning: `metadata` takes any key, `title` and `notes` among the typical; a connector's `type`, `pincount`, `pinlabels`; a cable's `wirecount`, `gauge` as `"0.5 mm2"`, `length` in metres, `shield`, `type`, `colors`; connections alternate connectors and cables with pin lists). `wireviz` is not installed here: its test skips.

- [ ] **Step 1: Write the failing tests.** `tests/test_w1_export.py` (a project in a temporary directory: `parts/rig.py` with the rig, a version with no `cables_ok`, one whose `bend` fails and a part with no cable):

````python
"""`aicad export --format cables` (W1 spec §7) and `export --no-checks` (Decision 28): the cut list and the WireViz
harness read from `cables_ok`'s records, the refusals, and the CLI and MCP surface. A project: a NEMA 17 on a
carriage, its stock lead (LEAD_17HS19: 1000mm, its colours and pins sourced) to a junction, a CF10_4X05C from there
through an IGUS_08_30_R48 to a ferrule on the base."""
import json
import shutil

import pytest

from aicad.cli import main
from aicad.kernel.cable_export import yaml_text
from aicad.kernel.export import export
from aicad.project import build_file

RIG = '''from aicad import Assembly, Box, Datum, Length, Part, mm
from aicad.kits import mech
from aicad.parts import FERRULE_05, JST_XH, Cable, DragChain, Nema, cables_ok, frame_data as fd

LEAD = Nema(17, lead="LEAD_17HS19").record().lead_frame.at  # the lead port in the motor's own frame


class Base(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(700 * mm, 300 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.t_frame = Datum.frame(at=(-150 * mm, 0 * mm, 30 * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_05)


class Carriage(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 10 * mm).at(0 * mm, 0 * mm, 200 * mm)
        self.j_frame = Datum.frame(at=(-150 * mm, 0 * mm, 160 * mm), normal="+x")
        self.port("j", self.j_frame, hardware=JST_XH)


class Unchecked(Assembly):
    pos: Length = 0 * mm
    chain_name = "IGUS_08_30_R48"

    def build(self):
        spec = fd.drag_chain(self.chain_name)
        h = 2 * spec.r.value + spec.outer_h.value / 2
        self.base = Base()
        self.chain = DragChain(spec=spec, stroke=300 * mm, position=self.pos, separator=1.5 * mm, tray=self.base)
        self.carriage = Carriage().at(self.pos, 0 * mm, (h - 160) * mm)
        self.motor = Nema(17, lead="LEAD_17HS19").at(self.pos + (-250 - LEAD[0]) * mm, (100 - LEAD[1]) * mm,
                                                     (h - LEAD[2]) * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=self.pos,
                                chains=[self.chain], carried=[self.motor])
        self.lead = Cable("LEAD_17HS19", ends=(self.motor.lead, self.carriage.j))
        self.z = Cable("CF10_4X05C", ends=(self.carriage.j, self.base.t), via=[self.chain])


class Rig(Unchecked):
    def checks(self):
        yield from cables_ok(self, by=[self.slide])


class Tight(Rig):
    chain_name = "IGUS_08_10_R25"  # CF10_4X05C needs R35: bend fails


class Bare(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
'''
# WireViz 0.4.1's syntax.md (2024-07-13): the keys aicad writes, each documented there
WIREVIZ_KEYS = {"top": {"metadata", "connectors", "cables", "connections"},
                "metadata": {"title", "notes"},
                "connector": {"type", "pincount", "pinlabels"},
                "cable": {"wirecount", "gauge", "length", "shield", "type", "colors"}}


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = tmp_path_factory.mktemp("w1_export")
    (root / "project.toml").write_text("")
    (root / "parts").mkdir()
    (root / "parts" / "rig.py").write_text(RIG)
    return root


@pytest.fixture(scope="module")
def written(project):
    result = build_file("parts/rig.py:Rig", root=project)
    out = export(result, "cables")
    assert "error" not in out, out
    return result, out, project / "out" / "cables"


def _records(result) -> dict:
    return {i["value"]: {j.name: j.value for j in c.inputs} for c in result.checks
            for i in [x.to_dict() for x in c.inputs if x.name == "cable"] if any(x.name == "cut" for x in c.inputs)}


def test_it_writes_the_cut_list_and_the_harness(written):
    result, out, folder = written
    assert [f["path"] for f in out["files"]] == [str(folder / "rig.cuts.tsv"), str(folder / "rig.harness.yml")]
    assert out["format"] == "cables" and out["failed_checks"] == [] and "wireviz" in out


def test_a_row_per_cable_with_its_terms(written):
    """Spec §7: each term with its provenance, L_cut and its band, the poses, the marks, g/m and weight."""
    result, _, folder = written
    lines = (folder / "rig.cuts.tsv").read_text().splitlines()
    assert lines[0].startswith("# rig: cut list (aicad W1)") and lines[1] == "# warnings: none"
    head = lines[2].split("\t")
    rows = {r.split("\t")[0]: dict(zip(head, r.split("\t"))) for r in lines[3:5]}
    records = _records(result)
    assert rows["rig.z"]["cut mm"] == f"{records['rig.z']['cut'].value:g}"  # each by its full path, as export's
    z = rows["rig.z"]
    assert (z["spec"], z["cores"], z["mm2"], z["od mm"]) == ("CF10_4X05C", "4", "0.5", "7")
    assert z["end a"] == "JST_XH" and z["end a mm"] == "10 (typical)" and z["end b mm"] == "11 (sourced)"
    assert z["slack"] == "0.05 (typical)" and z["band mm"] == "51" and z["g/m"] == "68"
    assert z["clamp marks from end a"].startswith("chain.moving 167.5mm; chain.fixed ")
    lead = rows["rig.lead"]  # the 17HS19's own 1000mm lead: not cut
    assert lead["end a mm"] == "0 (measured)" and lead["chain mm"] == "0" and lead["worst pose"] == "as built"
    assert lead["cut mm"] == "1000 (stock: not cut)" and lead["band mm"] == ""


def test_the_to_buy_and_chains_blocks(written):
    result, _, folder = written
    text = (folder / "rig.cuts.tsv").read_text()
    records = _records(result)
    buy = text.split("# to buy\n")[1].split("\n\n")[0].splitlines()
    assert buy[0] == "item\tquantity\tunit"
    assert f"CF10_4X05C\t{round(records['rig.z']['cut'].value / 1000, 2):g}\tm" in buy
    assert "JST_XH\t2\tterminals" in buy and "FERRULE_05\t1\tferrules" in buy
    assert not any(b.startswith("LEAD_17HS19") for b in buy)
    assert "# not bought by the metre: rig.lead (LEAD_17HS19, 1000mm stock lead)" in text
    chains = text.split("# chains\n")[1].splitlines()
    assert chains[1] == "rig.chain\tIGUS_08_30_R48\t| CF10_4X05C |\tCF10_4X05C 8mm\t1.5mm\t9%"


def test_the_harness_is_wirevizs_keys_straight_through(written):
    """Spec §7: a connector per end port (the junction one, with two cables), a cable per Cable, pin i to wire i;
    the 17HS19's lead with its sourced colours and pin labels; only keys WireViz 0.4.1 documents."""
    result, _, folder = written
    harness = json.loads((folder / "rig.harness.yml").read_text())
    assert set(harness) == WIREVIZ_KEYS["top"] and set(harness["metadata"]) <= WIREVIZ_KEYS["metadata"]
    assert set(harness["connectors"]) == {"rig.motor.lead", "rig.carriage.j", "rig.base.t"}
    assert all(set(c) <= WIREVIZ_KEYS["connector"] for c in harness["connectors"].values())
    assert all(set(c) <= WIREVIZ_KEYS["cable"] for c in harness["cables"].values())
    assert harness["connectors"]["rig.carriage.j"] == {"pincount": 4, "type": "JST_XH", "pinlabels": ["A+", "A-", "B+", "B-"]}
    lead, z = harness["cables"]["rig.lead"], harness["cables"]["rig.z"]
    assert lead["colors"] == ["BK", "GN", "RD", "BU"] and "gauge" not in lead and lead["length"] == 1.0
    assert z == {"wirecount": 4, "length": _records(result)["rig.z"]["cut"].value / 1000, "type": "CF10_4X05C",
                 "shield": True, "gauge": "0.5 mm2"}
    assert harness["connections"][1] == [{"rig.carriage.j": [1, 2, 3, 4]}, {"rig.z": [1, 2, 3, 4]},
                                         {"rig.base.t": [1, 2, 3, 4]}]
    assert '"connections": [\n    [\n      {\n        "rig.motor.lead": [1, 2, 3, 4]' in \
        (folder / "rig.harness.yml").read_text()  # a list of numbers on one line


@pytest.mark.skipif(shutil.which("wireviz") is None, reason="wireviz is not on PATH (pipx install wireviz)")
def test_wireviz_draws_it(written):
    _, out, folder = written
    assert out["wireviz"]["ran"], out["wireviz"]["message"]
    assert (folder / "rig.harness.svg").is_file() and (folder / "rig.harness.bom.tsv").is_file()


def test_yaml_text_is_json():
    value = {"a": [1, 2], "b": [[{"c": [3]}]], "d": {}}
    assert json.loads(yaml_text(value)) == value


@pytest.mark.parametrize("target, words", [
    ("Bare", "no Cable to cut: bare declares none"),
    ("Unchecked", "unchecked declares 2 Cables and checks none: add yield from cables_ok(self, by=[...]) (the "
                  "motions that move them) in Unchecked.checks()"),
])
def test_refusals(project, target, words):
    out = export(build_file(f"parts/rig.py:{target}", root=project), "cables")
    assert out["error"]["code"] == "bad-export-args" and words in out["error"]["message"], out


def test_a_failing_cables_ok_writes_nothing(project, tmp_path):
    out = export(build_file("parts/rig.py:Tight", root=project), "cables", out_dir=tmp_path)
    assert out["error"]["code"] == "export-blocked" and "cables_ok fails, so no cut list" in out["error"]["message"]
    assert "tight.cables_ok(z): bend" in out["error"]["message"] and not (tmp_path / "cables").exists()


def test_the_cli(project, monkeypatch, capsys):
    monkeypatch.chdir(project)
    assert main(["export", "parts/rig.py:Rig", "--format", "cables"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith(f"wrote {project / 'out' / 'cables' / 'rig.cuts.tsv'}  ")
    assert lines[-1].startswith("wireviz ")
    assert main(["export", "parts/rig.py:Rig", "--format", "cables", "--no-checks"]) == 1
    assert "error: bad-export-args: --format cables reads cables_ok's records" in capsys.readouterr().out


def test_no_checks_skips_them_for_a_geometry_format(project, monkeypatch, capsys):
    """Decision 28: the baseline probe's STEP waited six minutes on the router's checks."""
    monkeypatch.chdir(project)
    assert main(["export", "parts/rig.py:Rig", "--format", "step", "--no-checks", "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert reply["build"]["checked"] is False and reply["files"][0]["path"].endswith("rig.step")
    assert main(["export", "parts/rig.py:Rig", "--format", "step", "--json"]) == 0
    assert "checked" not in json.loads(capsys.readouterr().out)["build"]  # said only when they did not run
````

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/test_w1_export.py -q -p no:randomly`
Expected: FAIL at collection (`ModuleNotFoundError: No module named 'aicad.kernel.cable_export'`).

- [ ] **Step 3: The writer.** Create `src/aicad/kernel/cable_export.py`:

````python
"""`aicad export --format cables` (W1 spec §7): a model's cut list and its WireViz harness, written under
`<out>/cables/`, read from `cables_ok`'s records: each cable's `length` line (`CheckResult.inputs`: every term with its
provenance, the poses, the clamp marks) and each chain's `stack` line (its layout). It solves nothing again.

- `<root>.cuts.tsv`: a row per cable (`COLUMNS`), then two blocks: to buy (metres per cable type, terminals per type,
  ferrules per size; no reel rounding: no source gives reel steps) and the chains as laid out. Its header names the
  warnings the cables' checks raised.
- `<root>.harness.yml`: a WireViz harness (its 0.4.1 `syntax.md`: `connectors`, `cables`, `connections`,
  `metadata`), written as indented JSON, which is YAML 1.2 (Decision 27). A connector per end port, named by its path
  (a junction is one connector with two cables); a cable per `Cable`, pin i to wire i. When a `wireviz` command is on
  PATH it is run on the file (its `.svg`, `.html` and `.bom.tsv` land beside it); aicad never imports it (GPL-3.0).

Refused (`bad-export-args`): a model with no `Cable` ("no Cable to cut"), or a cable no `cables_ok` checks (the worst
pose needs the motions `by=` names). A failing `cables_ok` line blocks it (`export-blocked`, the lines listed): a cut
list from a failing check is a list of wrong lengths. A cable two `cables_ok` calls check is written once, from the
root-most."""
import json
import shutil
import subprocess
from pathlib import Path

from aicad.diagnostics import WARNING
from aicad.errors import AicadError
from aicad.kernel.export import BAD_ARGS_CODE, ExportFailed, _tail, _write, blocked, out_root

DIR = "cables"
WARNINGS = ("cable-turn", "cable-unrated", "cable-clamp", "cable-current", "chain-separator", "chain-fill",
            "chain-narrow")
# the cut list's columns: (heading, the record's input, how it is shown)
COLUMNS = (("cable", "cable"), ("spec", "spec"), ("cores", "cores"), ("mm2", "mm2"), ("od mm", "od"),
           ("free mm", "free"), ("worst pose", "worst"), ("bound mm", "bound"), ("shortest pose", "shortest"),
           ("slack", "slack"), ("chain mm", "chain"), ("in-chain band", "in_chain_band"), ("clamps mm", "clamps"),
           ("end a", "terminal a"), ("end a mm", "end a"), ("end b", "terminal b"), ("end b mm", "end b"),
           ("loop mm", "loop"), ("cut mm", "cut"), ("band mm", "band"), ("clamp marks from end a", "marks"),
           ("g/m", "g_per_m"), ("weight g", "weight"))
# how a record's provenance reads on the cut list
SAID = {"datasheet": "sourced", "typical": "typical", "declared": "parameter", "measured": "measured",
        "derived": "derived"}


class CableExportBlocked(AicadError):
    code = "export-blocked"


def _plain(value) -> str:
    """A record's value as the cut list shows it: a quantity's number (mm, g) to 0.1, a number as it is, text."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if hasattr(value, "dim"):
        return f"{round(value.value, 1) + 0.0:g}"
    if isinstance(value, float):
        return f"{value:g}"
    return "" if value is None else str(value)


def _records(result) -> tuple[dict, list]:
    """`({cable path: {name: Input}}, [chain stack records])` from the `cables_ok` lines, the root-most declaring
    part's record for a cable two calls check."""
    out, chains = {}, {}
    for check in sorted(result.checks, key=lambda c: c.path.count(".")):
        got = {i.name: i for i in check.inputs}
        if "cut" in got and "cable" in got:
            out.setdefault(got["cable"].value, got)
        elif "layout" in got and "chain" in got:
            chains.setdefault(got["chain"].value, got)
    return out, list(chains.values())


def _refusals(result, records: dict) -> None:
    """Refuse a model with no Cable, a cable no `cables_ok` checks, and a failing `cables_ok` line."""
    from aicad.parts.cables import model_cables

    root = result.built.part
    cables = model_cables(root)
    if not cables:
        raise AicadError(f"no Cable to cut: {root.path} declares none (Cable(\"CF10_4X05C\", ends=(a, b), via=[...]) "
                         f"in build())", code=BAD_ARGS_CODE)
    missing = [c.path for c in cables if c.path not in records]
    if len(missing) == len(cables):
        raise AicadError(f"{root.path} declares {len(cables)} Cable{'s' if len(cables) != 1 else ''} and checks none: "
                         f"add yield from cables_ok(self, by=[...]) (the motions that move them) in "
                         f"{type(root).__name__}.checks()", code=BAD_ARGS_CODE)
    if missing:
        raise AicadError(f"no cables_ok checks {', '.join(missing)}: the worst pose needs the motions its by= names; "
                         f"call cables_ok(self, by=[...]) in the assembly that holds them, or one above it",
                         code=BAD_ARGS_CODE)
    failed = [f"{c.path}.{c.name}: {c.message}" for c in result.checks
              if c.name.startswith("cables_ok") and not c.passed]
    if failed:
        raise CableExportBlocked(f"cables_ok fails, so no cut list (a cut list from a failing check is a list of "
                                 f"wrong lengths): {'; '.join(failed)}")


def cut_list(root: str, records: dict, chains: list, warnings: list) -> str:
    """The TSV: a header, a row per cable, the to-buy block and the chains block."""
    lines = [f"# {root}: cut list (aicad W1): lengths from cables_ok's records; bands IPC/WHMA-A-620 (+, all -0)"]
    lines.append("# warnings: " + ("; ".join(warnings) if warnings else "none"))
    lines.append("\t".join(h for h, _ in COLUMNS))
    for path in sorted(records):
        got = records[path]
        given = got["given"].value
        cells = []
        for _, name in COLUMNS:
            item = got.get(name)
            text = "" if item is None else _plain(item.value)
            if name in ("end a", "end b", "slack") and item is not None:
                text += f" ({SAID.get(item.provenance, item.provenance)})"
            if name in ("worst", "shortest") and not text:
                text = "as built"
            if name == "cut" and given != "":  # a stock lead, or a length= cable: it comes in its length
                text = f"{_plain(given)} ({'stock' if got['given'].provenance == 'datasheet' else 'given'}: not cut)"
            if name == "band" and given != "":
                text = ""
            cells.append(text.replace("\t", " "))
        lines.append("\t".join(cells))
    lines += ["", "# to buy", "item\tquantity\tunit"]
    metres, terms, kept = {}, {}, []
    for path, got in sorted(records.items()):
        spec = got["spec"].value
        if got["given"].value != "":  # never bought by the metre: a motor's own lead, or a cable already cut
            kept.append(f"{path} ({spec}, {_plain(got['given'].value)}mm "
                        f"{'stock lead' if got['given'].provenance == 'datasheet' else 'given length='})")
        else:
            metres[spec] = metres.get(spec, 0.0) + got["cut"].value.value / 1000
        for end in ("terminal a", "terminal b"):
            name = got[end].value
            if name:
                terms[name] = terms.get(name, 0) + 1
    lines += [f"{spec}\t{round(m, 2) + 0.0:g}\tm" for spec, m in sorted(metres.items())]
    lines += [f"{name}\t{n}\t{'ferrules' if name.startswith('FERRULE') else 'terminals'}"
              for name, n in sorted(terms.items())]
    if kept:
        lines.append("# not bought by the metre: " + "; ".join(kept))
    lines += ["", "# chains", "chain\tspec\tlayout\tslots\tseparator\tfill"]
    for got in sorted(chains, key=lambda g: g["chain"].value):
        lines.append("\t".join((got["chain"].value, got["chain"].source, got["layout"].value, got["slots"].value,
                                got["separator"].value, got["fill"].value)))
    return "\n".join(lines) + "\n"


def harness(root: str, records: dict) -> dict:
    """The WireViz harness (0.4.1's keys): a connector per end port, a cable per `Cable`, straight through."""
    connectors, cables, connections = {}, {}, []
    for path in sorted(records):
        got = records[path]
        cores = int(got["cores"].value)
        pins = got["pins"].value.split() if got["pins"].value else []
        for end in "ab":
            port, term = got[f"port {end}"].value, got[f"terminal {end}"].value
            entry = connectors.setdefault(port, {"pincount": cores})
            entry["pincount"] = max(entry["pincount"], cores)
            if term:
                entry["type"] = term
            if pins:
                entry["pinlabels"] = pins
        length = got["given"].value if got["given"].value != "" else got["cut"].value  # the wire as it is
        cable = {"wirecount": cores, "length": round(length.value / 1000, 3), "type": got["spec"].value,
                 "shield": bool(got["shielded"].value)}
        if got["mm2"].value != "":
            cable["gauge"] = f"{got['mm2'].value:g} mm2"
        if got["colors"].value:
            cable["colors"] = got["colors"].value.split()
        cables[path] = cable
        wires = list(range(1, cores + 1))
        connections.append([{got["port a"].value: wires}, {path: wires}, {got["port b"].value: wires}])
    return {"metadata": {"title": root, "notes": "lengths computed by aicad (W1): each cable's cut length"},
            "connectors": connectors, "cables": cables, "connections": connections}


def yaml_text(value, depth: int = 0) -> str:
    """`value` as indented JSON, which is YAML 1.2 (Decision 27), a list of plain values on one line (`[1, 2, 3]`)."""
    pad, end = "  " * (depth + 1), "  " * depth
    if isinstance(value, dict):
        items = [f"{pad}{json.dumps(k)}: {yaml_text(v, depth + 1)}" for k, v in value.items()]
        return "{\n" + ",\n".join(items) + f"\n{end}}}" if items else "{}"
    if isinstance(value, list) and any(isinstance(v, (dict, list)) for v in value):
        return "[\n" + ",\n".join(f"{pad}{yaml_text(v, depth + 1)}" for v in value) + f"\n{end}]"
    return json.dumps(value)


def _wireviz(path: Path) -> dict:
    """Run `wireviz` on `path` when it is on PATH: `{"ran": bool, "message"}`."""
    command = shutil.which("wireviz")
    if command is None:
        return {"ran": False, "message": f"wireviz is not on PATH: pipx install wireviz (GPL-3.0; aicad runs it, never "
                                         f"imports it), then wireviz {path}"}
    done = subprocess.run([command, str(path)], capture_output=True, text=True, timeout=120)
    if done.returncode != 0:
        return {"ran": False, "message": f"wireviz failed on {path}: {(done.stderr or done.stdout).strip()[-400:]}"}
    return {"ran": True, "message": f"wireviz drew {path.with_suffix('.svg').name} and its .html and .bom.tsv"}


def export_cables(result, part=None, out_dir=None, each: bool = False) -> dict:
    """Write `result`'s cut list and harness under `<out_dir>/cables/` (see the module docstring); the reply is
    export's: `{"format": "cables", "files": [...], "warnings", "failed_checks", "wireviz"}`."""
    if part is not None or each:
        raise AicadError("--format cables writes the whole model's cables: drop --part and --each",
                         code=BAD_ARGS_CODE)
    blocked(result)
    records, chains = _records(result)
    _refusals(result, records)
    root, out = result.built.part.path, out_root(result, out_dir)
    warnings = [f"{d.code} at {d.path}" + (f" (allowed: {d.suppressed_reason})" if d.suppressed_reason else "")
                for d in result.diagnostics if d.code in WARNINGS and d.level == WARNING]
    folder = out / DIR
    files = []
    for name, text in ((f"{root}.cuts.tsv", cut_list(root, records, chains, warnings)),
                       (f"{root}.harness.yml", yaml_text(harness(root, records)) + "\n")):
        data = text.encode()
        _write(folder / name, data)
        files.append({"path": str(folder / name), "bytes": len(data), "format": "cables", "part": root})
    try:
        drawn = _wireviz(folder / f"{root}.harness.yml")
    except (OSError, subprocess.TimeoutExpired) as err:
        raise ExportFailed(f"wireviz could not run: {err}") from None
    return _tail(result, {"format": "cables", "files": files, "wireviz": drawn})
````

- [ ] **Step 4: Export hands it on.**

````diff
diff --git a/src/aicad/kernel/export.py b/src/aicad/kernel/export.py
--- a/src/aicad/kernel/export.py
+++ b/src/aicad/kernel/export.py
@@ -86,7 +86,7 @@ from aicad.kernel.query import part_node
 from aicad.profile import Profile, find_root
 from aicad.timing import timed
 
-FORMATS = ("stl", "3mf", "step")
+FORMATS = ("stl", "3mf", "step")  # the geometry formats; W1's "cables" is `kernel.cable_export`'s
 BAD_ARGS_CODE = "bad-export-args"
 ANGULAR_DEFLECTION = 0.2  # rad
 STEP_TIME_STAMP = "2000-01-01T00:00:00"  # fixed, so the file is byte-reproducible
@@ -140,6 +140,10 @@ def export(result, fmt: str, *, part=None, out_dir=None, profile: Profile | None
     With `each` (M6a), one file per part with a body, in its print pose.
     Never raises for a user mistake."""
     try:
+        if isinstance(fmt, str) and fmt.lower() == "cables":  # W1: the cut list and harness, from cables_ok's records
+            from aicad.kernel.cable_export import export_cables
+
+            return export_cables(result, part=part, out_dir=out_dir, each=each)
         out = (_export_each if each else _export)(result, fmt, part, out_dir, profile)
     except AicadError as err:
         if err.code in INTERNAL:  # an aicad bug, not the user's mistake
@@ -156,21 +160,32 @@ def _prepared(result, fmt, part, out_dir, profile):
     share: an unknown format, a build with errors or no geometry, a Tool."""
     name = fmt.lower() if isinstance(fmt, str) else fmt
     if name not in FORMATS:
-        raise AicadError(f"unknown export format {fmt!r}; use one of {', '.join(FORMATS)}", code=BAD_ARGS_CODE)
-    errors = [d for d in result.diagnostics if d.level == ERROR and d.suppressed_reason is None]
-    if errors:
-        raise ExportBlocked(errors)
-    if result.built is None:
-        raise AicadError("nothing to export: the build made no geometry", code="needs-body")
+        raise AicadError(f"unknown export format {fmt!r}; use one of {', '.join(FORMATS)}, or cables",
+                         code=BAD_ARGS_CODE)
+    blocked(result)
     node = result.built if part is None else part_node(result.built, part)
     if node.part.kind == "tool":
         raise AicadError(f"{node.part.path}: nothing to export: it is a Tool, which only cuts and carries no "
                          "material; export the part it cuts", code="needs-body")
     profile = profile or getattr(result, "profile", None) or Profile()
+    return name, node, profile, out_root(result, out_dir)
+
+
+def out_root(result, out_dir) -> Path:
+    """Where an export writes: `out_dir`, else `out/` under the project root (W1: `--format cables` shares it)."""
     if out_dir is None:
         root = Path(result.root) if getattr(result, "root", None) is not None else find_root(Path.cwd())
         out_dir = root / "out"
-    return name, node, profile, Path(out_dir).resolve()
+    return Path(out_dir).resolve()
+
+
+def blocked(result) -> None:
+    """Refuse a build with unsuppressed errors (`export-blocked`) or no geometry (`needs-body`): every format's."""
+    errors = [d for d in result.diagnostics if d.level == ERROR and d.suppressed_reason is None]
+    if errors:
+        raise ExportBlocked(errors)
+    if result.built is None:
+        raise AicadError("nothing to export: the build made no geometry", code="needs-body")
 
 
 def _tail(result, out: dict) -> dict:
````

- [ ] **Step 5: `checks` and the format through the actions, the CLI and the MCP tool.**

````diff
diff --git a/src/aicad/actions.py b/src/aicad/actions.py
--- a/src/aicad/actions.py
+++ b/src/aicad/actions.py
@@ -26,7 +26,7 @@ flat)`:
 | `measure` | `expr` (a string, or a list of them: M2d Task 8), `checks?` | `aicad.kernel.measure_expr.measure`: `{"expr", "value", "location"?}`; for a list, `{"results": [...]}` |
 | `query` | `selector`, `render?`, `view?`, `size?`, `checks?` | `aicad.kernel.query.query`, `png` base64 |
 | `render` | `part?` (full, or relative to the root), `views?`, `size?`, `highlight?` (paths, full or relative to the root), `labels?`, `section?`, `checks?` | `{"views": [{"view", "width", "height", "png", "markers", "legend"}]}` |
-| `export` | `format`, `part?`, `out_dir?` | `aicad.kernel.export.export`: `{"format", "files", ...}` |
+| `export` | `format` (`stl`, `3mf`, `step`, or W1's `cables`), `part?`, `out_dir?`, `each?`, `checks?` (W1: false skips them for a geometry format) | `aicad.kernel.export.export`: `{"format", "files", ...}` |
 | `catalog` | `query`, `root?` | `{"query", "items": [...], "fits", "cards": [{"name", "title"}]}` |
 | `card` | `name?` | `{"cards": [{"name", "title", "keywords", "summary"}]}` (and `"broken": [{"name", "error"}]` when a card module does not import), or `{"card": ...}` (`aicad.cards.card_data`) |
 | `test` | `dir`, `debug?`, `determinism?`, `checks?` (L1) | `run_tests()` |
@@ -38,8 +38,10 @@ model's checks unless `checks` is true (`runs_checks`): they read the tree
 and the geometry, the checks are `build`'s verdict and most of a cold
 build, and a pose given by override fails checks by design. `render` with
 `highlight=["diagnostics"]` runs them, since it marks the failed checks,
-unless `checks` is false. `export` always runs them: it reports the failed
-checks of what it writes.
+unless `checks` is false. `export` runs them unless `checks` is false (W1:
+a STEP of the router waited six minutes on them): it reports the failed
+checks of what it writes; `format="cables"` reads `cables_ok`'s records, so
+it refuses `checks=false`.
 
 `run_tests(dir)` is the directory runner behind `aicad test`: it builds the
 main part of every `parts/*.py` under `dir` (the project root), skips
@@ -144,9 +146,9 @@ def runs_checks(name: str, params: dict) -> bool:
     """Whether the build behind action `name` runs the model's checks: every
     action's does but those in `READS`, which do when `checks` is true, and
     `render`'s with `highlight=["diagnostics"]` (it marks the failed checks)
-    unless `checks` is false."""
+    unless `checks` is false; `export`'s unless `checks` is false (W1)."""
     if name not in READS:
-        return True
+        return name != "export" or params.get("checks") is not False
     if params.get("checks") is not None:
         return params["checks"]
     return name == "render" and params.get("highlight") == ["diagnostics"]
@@ -390,6 +392,10 @@ def _export(result, params) -> dict:
     from aicad.kernel.query import part_node
     from aicad.paths import UnknownPathError
 
+    if params["format"] == "cables" and params.get("checks") is False:  # W1: the cut list is cables_ok's records
+        return {"format": "cables", "error": {"code": "bad-export-args", "message": (
+            "--format cables reads cables_ok's records (each cable's worst pose and cut length), so it runs the "
+            "checks: drop --no-checks")}}
     out = export(result, params["format"], part=params["part"], out_dir=params["out_dir"], each=params["each"])
     error = out.get("error") if isinstance(out, dict) else None
     if error and error.get("code") == "unknown-path" and params["part"] is not None and result.built is not None:
@@ -793,7 +799,7 @@ ACTIONS: dict[str, Action] = {
     }, needs_build=True),
     "export": Action(_export, {
         **BUILD_PARAMS, "format": REQUIRED_STRING, "part": STRING_OR_NULL, "out_dir": STRING_OR_NULL,
-        "each": BOOL,
+        "each": BOOL, "checks": CHECKS,
     }, needs_build=True),
     "catalog": Action(_catalog, {"query": REQUIRED_STRING, "root": STRING_OR_NULL}, needs_build=False),
     "card": Action(_card, {"name": STRING_OR_NULL}, needs_build=False),
````

````diff
diff --git a/src/aicad/cli.py b/src/aicad/cli.py
--- a/src/aicad/cli.py
+++ b/src/aicad/cli.py
@@ -10,7 +10,7 @@
                                               the matching faces
     aicad render  TARGET [--views iso,top] [--checks]
                                               PNGs written to <root>/out/
-    aicad export  TARGET --format stl|3mf|step
+    aicad export  TARGET --format stl|3mf|step|cables [--no-checks]
     aicad compare FILE [FILE ...] [--option "NAME FILE [-o K=V ...]"]
                                               two or more options side by side: one sheet of
                                               renders, numbers, checks, lints and differences
@@ -76,8 +76,10 @@ which buried the one line asked for (plotter after-probe 3, stuck point
 follow the output, as before; `--no-checks` is the default spelled out;
 `render --highlight diagnostics` runs them, since it marks the failed
 checks. Without them the JSON's `build` block says `"checked": false` and
-a failed build's counts line `checks not run`. `build`, `test`,
-`export` and `compare` always run them.
+a failed build's counts line `checks not run`. `build`, `test` and
+`compare` always run them; `export` does unless `--no-checks` (W1: a
+geometry format's file does not need them), and `--format cables` (the cut
+list and harness, read from `cables_ok`'s records) refuses `--no-checks`.
 
 `aicad build`'s text ends, after the rows, with the skills block
 (`replies.skills_lines`): `skills: <name>, ... (aicad skill NAME,
@@ -414,7 +416,7 @@ def cmd_render(args) -> int:
 
 def cmd_export(args) -> int:
     built = _build(args, "export", format=args.format, part=args.part,
-                   out_dir=str(Path(args.out).resolve()) if args.out else None, each=args.each)
+                   out_dir=str(Path(args.out).resolve()) if args.out else None, each=args.each, checks=args.checks)
     if isinstance(built, int):
         return built
     result, out, root, _ = built
@@ -687,8 +689,14 @@ def parser() -> argparse.ArgumentParser:
                      "print_direction up, on z = 0), as <part>-print-<view>.png; a machined (cnc) part has none")
     cmd.add_argument("--checks", action=argparse.BooleanOptionalAction, help=CHECKS_HELP)
 
-    cmd = add("export", cmd_export, "write STL, 3MF or STEP to <root>/out", [builds, limit, writes])
-    cmd.add_argument("--format", required=True, choices=("stl", "3mf", "step"))
+    cmd = add("export", cmd_export, "write STL, 3MF or STEP to <root>/out, or the cables' cut list and harness",
+              [builds, limit, writes])
+    cmd.add_argument("--format", required=True, choices=("stl", "3mf", "step", "cables"),
+                     help="cables (W1): <out>/cables/<root>.cuts.tsv and <root>.harness.yml (WireViz), from "
+                     "cables_ok's records; wireviz runs on the harness when it is on PATH")
+    cmd.add_argument("--checks", action=argparse.BooleanOptionalAction,
+                     help="run the model's checks (the default): --no-checks skips them for stl, 3mf or step (a "
+                     "large model's checks are most of its build); --format cables refuses it")
     cmd.add_argument("--part", help="export this part's subtree only: its path, full or relative to the root part")
     cmd.add_argument("--each", action="store_true", help="one file per part with a body, each in its print pose "
                      "(print_direction up, its lowest point on z = 0, centred), under <out>/print/; a machined part "
````

````diff
diff --git a/src/aicad/mcp_server.py b/src/aicad/mcp_server.py
--- a/src/aicad/mcp_server.py
+++ b/src/aicad/mcp_server.py
@@ -620,8 +620,9 @@ class AicadTools:
 
         return await self._building("render", file, root, params, text, images=images, out_arg=out)
 
-    async def export(self, file: File, format: Annotated[Literal["stl", "3mf", "step"], Field(
-            description="the file format")],
+    async def export(self, file: File, format: Annotated[Literal["stl", "3mf", "step", "cables"], Field(
+            description="the file format; cables (W1): the cut list and WireViz harness, under <out>/cables/, from "
+                        "cables_ok's records")],
                      part: Part = None, out: Out = None, overrides: Overrides = None, root: Root = None,
                      debug: Debug = False,
                      each: Annotated[bool, Field(description="one file per part with a body, each in its print "
@@ -629,10 +630,14 @@ class AicadTools:
                                                              "(process cnc) its STEP as modelled, under "
                                                              "<root>/out/machine/, whatever the format; alike "
                                                              "pattern instances are one file; bought-in parts "
-                                                             "(process none) beside made ones skipped")] = False
+                                                             "(process none) beside made ones skipped")] = False,
+                     checks: Annotated[bool | None, Field(
+                         description="false skips the model's checks for stl, 3mf or step (a large model's checks "
+                                     "are most of its build); cables refuses it (it reads cables_ok's records)")] = None
                      ) -> CallToolResult:
-        """Write the part as STL, 3MF or STEP to <root>/out/ (or `out`). Refused (`export-blocked`) while the
-        build has errors. `each`: per-piece print files, and a machined part's STEP.
+        """Write the part as STL, 3MF or STEP to <root>/out/ (or `out`), or (`cables`, W1) its cables' cut list
+        and WireViz harness under <root>/out/cables/. Refused (`export-blocked`) while the build has errors, and for
+        `cables` while a `cables_ok` line fails. `each`: per-piece print files, and a machined part's STEP.
 
         Returns `wrote /abs/out/enclosure.stl  27484 bytes`, then triangles, warnings and failed checks; with
         `each`, a line per file naming its part, count and triangles. Structured: `{"format", "files": [{"path"
@@ -641,7 +646,8 @@ class AicadTools:
         a bought-in part (process none) beside parts that are made is not written."""
         project = project_root(root, file)
         out_dir = str(self._out_dir(out, root, project)) if out else None
-        params = self._params(file, overrides, root, debug, format=format, part=part, out_dir=out_dir, each=each)
+        params = self._params(file, overrides, root, debug, format=format, part=part, out_dir=out_dir, each=each,
+                              checks=checks)
         return await self._building("export", file, root, params, lambda output, _: export_text(output),
                                     out_arg=out)
 
````

````diff
diff --git a/src/aicad/replies.py b/src/aicad/replies.py
--- a/src/aicad/replies.py
+++ b/src/aicad/replies.py
@@ -700,6 +700,8 @@ def export_text(out: dict) -> list[str]:
         notes.append(out["note"])
     if notes:
         lines.append(", ".join(notes))
+    if out.get("wireviz"):  # W1: --format cables, whether wireviz drew the harness
+        lines.append(out["wireviz"]["message"])
     return lines
 
 
````

````diff
diff --git a/tests/test_mcp.py b/tests/test_mcp.py
--- a/tests/test_mcp.py
+++ b/tests/test_mcp.py
@@ -537,7 +537,7 @@ def test_the_schemas_enumerate_formats_and_views_and_bound_sizes():
     views = ["iso", "front", "back", "left", "right", "top", "bottom",
              "along+x", "along-x", "along+y", "along-y", "along+z", "along-z",
              *(f"from{x}x{y}y{z}z" for x in "+-" for y in "+-" for z in "+-")]
-    assert prop("export", "format")["enum"] == ["stl", "3mf", "step"]
+    assert prop("export", "format")["enum"] == ["stl", "3mf", "step", "cables"]  # W1: the cut list and harness
     assert prop("query", "view")["enum"] == views
     assert prop("render", "views")["items"]["enum"] == views
     size = prop("render", "size")
````

````diff
diff --git a/docs/superpowers/specs/2026-09-26-aicad-design.md b/docs/superpowers/specs/2026-09-26-aicad-design.md
--- a/docs/superpowers/specs/2026-09-26-aicad-design.md
+++ b/docs/superpowers/specs/2026-09-26-aicad-design.md
@@ -466,8 +466,8 @@ With `hole_dx=45*mm` on the case only, the build stops with `port-mismatch`; wit
 - `bad-expression` (error): a `measure` expression that does not parse (`distance(a.top`), names an unknown function, or passes a function something other than a path; the reply carries the 1-based column
 - `not-measurable` (error): a `measure` expression asks for a measure its target does not have: the diameter of a planar face whose outline is not a circle, the normal of a curved one, the volume of a face set, the angle between a plane and a cylinder, anything of a failed build
 - `ambiguous-measure` (error): a `measure` face set whose faces disagree: `.diameter` of cylinders with different radii (listed), `.normal` of planes facing different ways
-- `export-blocked` (error): `export` refused because the build has unsuppressed errors, which the reply lists; failed checks and warnings do not block an export
-- `bad-export-args` (error): `export` given an unknown format (`stl`, `3mf`, `step`) or a `part` that is not a part of the build
+- `export-blocked` (error): `export` refused because the build has unsuppressed errors, which the reply lists; failed checks and warnings do not block an export, except `--format cables`, which a failing `cables_ok` line blocks (W1: a cut list from a failing check is a list of wrong lengths)
+- `bad-export-args` (error): `export` given an unknown format (`stl`, `3mf`, `step`, `cables`) or a `part` that is not a part of the build; `--format cables` (W1) with `--no-checks`, `--part` or `--each`, on a model with no `Cable`, or with a cable no `cables_ok` checks
 - `export-failed` (error): the kernel failed to mesh or write the export file
 - `bad-query` (error): a `query` selector that does not parse (`faces(a.plate, normal=+q)`), names an unknown filter, or passes `faces()` something other than a part
 - `duplicate-name` (error): a name assigned twice, or a node assigned under two names. A part's features, child parts, params and ports share one namespace, so a port cannot take a feature's, child's or param's name, nor the reverse
@@ -907,7 +907,7 @@ As built in milestone 1d, the tools and commands are:
 | `measure(file, expr)` | a value with units and where it was measured: `enclosure.lid.volume`, `enclosure.case.standoff1.top.center`, `distance(a.bottom, b.top)`, `angle(a, b)`, `bbox(x)`, `mass(x)` (per part material, §4.4); a bare part path also gives its process and material. From M2a, paths take instances, keyed sides, selectors and datums (`case.standoffs[2].top.center`, `bookshelf.posts[0].stock.face(-z)`, `distance(bookshelf.levels[0], bookshelf.levels[1])`). *(M2 decision, 2026-10-01, M2c Task 1)* A set of planar faces each bounded outside by one circle measures that circle's `.diameter` and `.radius` (`pipe_flange.hub.end.diameter`, whatever holes it has; located at its centre; different radii `ambiguous-measure`; a planar outline that is not a circle `not-measurable`); `bbox(x)` also takes a feature, a feature-pattern instance or a whole feature pattern (what it contributes: a face tagged only with it, or that instance, counts in full; a face also carried by another feature or instance, merged by a fuse, counts only inside its own tool, the solid it added or removed before the boolean, kept per feature and instance by evaluation, one per tool (a `Holes` with several `at` points has one per hole; `LocalBody.tools`): a tool that fills its axis-aligned box (a `Box`, an untapered rect) is kept as that box, and clipping to it is exact; one that does not (its volume short of its box's: a turned rect, a circle, a taper, a revolve) also keeps its solid, and the shared face is clipped to the solid itself, never to the box, so a 45deg diamond, a round boss or a tapered boss merged with a neighbour's face claims none of the neighbour's face in its box's corners *(M2 decision, 2026-10-01, harden 3: clip exactly rather than to the box; the solid is kept only for a tool that shares a face, zlib-compressed in cache entry format 7)*, so a rib whose start fused into the barrel's bottom spans only its own 2mm of that bottom and two stacked boxes measure 0..10mm and 10..20mm; a face region shared by two features and inside both their tools counts for each: a feature's contribution is the final faces inside its tool, not the material it newly removed (a 45deg diamond pocket over an earlier square pocket reads x ±10); only another feature or instance that added or removed solid makes a face shared: the tags of a feature with no tool (a draft, split, fillet, chamfer or shell) never do, so a drafted pocket's walls, which keep `pocket.side` and add `<draft>.faces`, count in full and `bbox(tray.pocket)` is its tilted walls and floor *(fix round 2)*; a shared face that a draft also moved (two stacked boxes' merged front, tilted whole) is `not-measurable`, "a face it shares with <feature> was moved by <draft>", since the tool from before the draft no longer says which part of it is whose: measure one of its faces *(fix round 2)*; a whole feature pattern is the union of its instances; a feature with no tool, a fillet, chamfer, draft, split or shell, is its faces when they are its own, else `not-measurable`, "the box of a <kind> is not defined"; none left is `not-measurable` with the cause; *M2c Task 1 fix rounds 1 and 2*) and a whole part pattern (`bbox(bookshelf.posts)`, its instances' bodies) |
 | `query(file, selector, render?)` | the faces a selector (`faces(enclosure.lid, normal=-z)`) matches, with their tags; with `render`, a highlighted picture |
 | `render(file, part?, views?, section?, highlight?, labels?, flip?)` | PNGs (default views: iso, front, top), diagnostics highlightable, optional numbered face labels with a legend, and section cuts. Views: the seven named ones, `along+x` … `along-z` (looking along an axis) and `from+x-y+z` (an iso from that corner, any signs: `from+x-y-z` sees the underside). A section's view removes the half on its camera's side, so every view looks at the cut (a view along the plane removes the + side); `flip` removes the other half; a plane that misses every body is `bad-render-args` naming their extent, each body checked on its own, so a plane in the gap between two parts is refused too, naming the nearest (fix round 1); a section is written as `<part>-<view>-section-<plane>[-<offset>mm][-flip].png` (a negative offset with an `m`: `-m5mm`, fix round 1), so the plain views are kept *(M2 decision, 2026-10-03, M2d Task 8)* |
-| `export(file, format, part?, out?)` | STL, 3MF or STEP files under `out/`; refused (`export-blocked`) while any unsuppressed `error` remains |
+| `export(file, format, part?, out?, checks?)` | STL, 3MF or STEP files under `out/`; refused (`export-blocked`) while any unsuppressed `error` remains; `checks=false` skips the model's checks (W1); `cables` (W1) the cut list and WireViz harness under `out/cables/` |
 | `catalog(query)` | hardware dimensions and the hole sizes to model under the project's profile; `lookup()` also matches aliases (`nut`, `screw`, `bolt`, `insert`, `heat-set`, `bearing`) |
 
 **Added in milestone 2** (M2a unless marked):
````

- [ ] **Step 6: Run the tests.**

Run: `uv run pytest tests/test_w1_export.py -q -p no:randomly`
Expected: 10 passed, 1 skipped (`wireviz` not on PATH), about 2s.

Run: `uv run pytest tests/test_cli.py tests/test_mcp.py tests/kernel/test_export.py tests/test_skipped_checks.py tests/test_worker_actions.py tests/test_meta.py tests/mech/test_w1_cable_rules.py -q -p no:randomly`
Expected: all pass (about 55s).

- [ ] **Step 7: Commit.**

```bash
git add src/aicad/kernel/cable_export.py src/aicad/kernel/export.py src/aicad/actions.py src/aicad/cli.py \
  src/aicad/mcp_server.py src/aicad/replies.py docs/superpowers/specs/2026-09-26-aicad-design.md \
  tests/test_w1_export.py tests/test_mcp.py
git commit -m "W1 Task 7: aicad export --format cables: the cut list and a WireViz harness from cables_ok's records; export --no-checks for the geometry formats

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 8: FUZZ: the path, the sampler, the chain section, the cut, the layout and the body as Hypothesis properties (model: standard)

Spec §10.2's properties, each a Hypothesis test, small and derandomised under `ci` (`tests/conftest.py`: 25 examples), run under `fuzz` (1,000) before the merge. Tests only: the code they hold is Tasks 1 to 6's. While planning they ran under both: `ci` 10 passed in 2.8s; `fuzz` 10 passed in 108s. They found one bug, fixed in Task 1 before this plan was written (its regression test is Task 1's `test_a_half_turn_each_way_is_drawn_round_its_own_centres`): a half turn (an arc of exactly 180deg, which the planar words allow) was drawn with NaN points, since u + d = 0 gives no side. And they showed the spec's "bound's premise" holds only while a span keeps its word (Decision 33).

**Files:**
- Create: `tests/parts/test_fuzz_w1_path.py`, `tests/parts/test_fuzz_w1_rules.py`, `tests/mech/test_fuzz_w1_body.py`.
- Run also: `tests/parts/test_w1_path.py`, `tests/parts/test_w1_rules.py`, `tests/mech/test_w1_body.py`.

**Interfaces:**
- *Consumes:* `parts.cable_path` (`span`, `solve`, `sample`, `Motion`, `Way`, `Arc`, `chain_line`, `_rotate`, `PIECE_TOL`), `parts.cable_rules` (`cut`, `band`, `layout`, `slot`, `ROUND`), `kernel.cables` (`cable_shape`, `Free`, `Solved`, `VOLUME_TOL`), `DragChain`, `frame_data.CHAINS`, `cable_data.CABLES`.
- *Produces:* nothing new.

- [ ] **Step 1: The path and the sampler.** `tests/parts/test_fuzz_w1_path.py`:

````python
"""Fuzzing W1's cable path (W1 spec §10.2, pure Python): random oriented ends, radii and motions.

- The path (`parts.cable_path.span`): never shorter than the straight line between its ends; it leaves its first end
  and arrives at its last along their directions; tangent and continuous at every joint; every arc at R (nowhere
  tighter than 1/R) and at most a half turn.
- The bound's premise: moving one end by δ changes the span's length by at most |δ|.
- Never short (`sample`): over one slide, the reported worst is at least a 0.1mm sweep's maximum and at most that plus
  its bound, the shortest at most the sweep's minimum plus the bound; over a box of two or three slides, at least
  every random pose's length, and the worst less its bound is the length at its own pose. A swing the same, swept
  at a tenth of its step.
- The chain (`chain_line`): the in-chain section is `DragChain.length` long at any place of its moving end, for any
  catalogue chain and stroke, tangent throughout.
"""
import math

import numpy as np
import pytest
from hypothesis import assume, event, given
from hypothesis import strategies as st

from aicad.core.units import mm
from aicad.parts import DragChain, frame_data as fd
from aicad.parts.cable_path import PIECE_TOL, Arc, Motion, Way, _rotate, chain_line, sample, solve, span

TOL = 1e-6

coords = st.floats(-300, 300, allow_nan=False)
points = st.tuples(coords, coords, coords)
radii = st.floats(5, 60)


@st.composite
def directions(draw):
    """A unit vector, uniform on the sphere (shrinking to +x)."""
    z, t = draw(st.floats(-1, 1)), draw(st.floats(0, 2 * math.pi))
    return (math.sqrt(1 - z * z) * math.cos(t), math.sqrt(1 - z * z) * math.sin(t), z)


@st.composite
def planar_directions(draw):
    t = draw(st.floats(0, 2 * math.pi))
    return (math.cos(t), math.sin(t), 0.0)


@st.composite
def ways(draw, planar=False):
    p = draw(points)
    d = draw(planar_directions() if planar else directions())
    return Way((p[0], p[1], 0.0) if planar else p, d)


def _close(a, b, tol=TOL) -> bool:
    return math.dist(a, b) <= tol * max(1.0, math.hypot(*a))


@given(st.one_of(st.tuples(ways(), ways()), st.tuples(ways(planar=True), ways(planar=True))), radii)
def test_the_path_is_tangent_at_r_and_never_under_its_chord(ends, radius):
    a, b = ends
    found = span(a, b, radius)
    assume(found is not None)
    pieces = found.pieces
    assert found.length >= math.dist(a.point, b.point) - TOL
    if not pieces:  # its ends one oriented point: nothing to draw
        assert found.length <= 3 * PIECE_TOL
        return
    assert found.length == pytest.approx(sum(p.length for p in pieces), abs=1e-6)
    assert _close(pieces[0].start, a.point, 1e-6) and _close(pieces[-1].end, b.point, 1e-6)
    assert _close(pieces[0].tangent, a.direction, 1e-6) and _close(pieces[-1].end_tangent, b.direction, 1e-6)
    for p, q in zip(pieces, pieces[1:]):
        assert _close(p.end, q.start, 1e-6) and _close(p.end_tangent, q.tangent, 1e-6)
    for p in pieces:
        if isinstance(p, Arc):
            assert p.radius == pytest.approx(radius) and 0 <= p.angle <= math.pi + 1e-9
            assert math.dist(p.start, p.centre) == pytest.approx(radius, abs=1e-6)
            assert math.dist(p.end, p.centre) == pytest.approx(radius, abs=1e-6)


@given(ways(), ways(), radii, st.tuples(*[st.floats(-1, 1)] * 3))
def test_an_end_moved_by_delta_changes_the_length_by_at_most_delta(a, b, radius, delta):
    """The bound's premise (Measured 3: |ΔL|/|ΔQ| at most 0.99994 over 19,297 random pairs), while the span keeps its
    shape: where the shortest word changes, the length jumps (Decision 33: an end 1mm behind the other, both along
    +y, is a loop of 2πR + 1 where it was 0 long), and no step bounds that."""
    moved = Way(tuple(p + d for p, d in zip(b.point, delta)), b.direction)
    before, after = span(a, b, radius), span(a, moved, radius)
    assume(before is not None and after is not None)
    assume(abs(after.turns[0] - before.turns[0]) + abs(after.turns[1] - before.turns[1]) < 0.3)  # one word
    assert abs(after.length - before.length) <= math.hypot(*delta) + 1e-6


def _lengths(a, b, radius, moves_a, moves_b, motions, poses) -> np.ndarray:
    """The span's length at each of `poses` (N, len(motions)), slides only: each end shifted along its moves."""
    pa = np.tile(np.asarray(a.point, dtype=float), (len(poses), 1))
    pb = np.tile(np.asarray(b.point, dtype=float), (len(poses), 1))
    for k, m in enumerate(motions):
        if k in moves_a:
            pa += np.outer(poses[:, k] - m.at, moves_a[k][1])
        if k in moves_b:
            pb += np.outer(poses[:, k] - m.at, moves_b[k][1])
    da = np.tile(np.asarray(a.direction, dtype=float), (len(poses), 1))
    db = np.tile(np.asarray(b.direction, dtype=float), (len(poses), 1))
    lengths, _ = solve(pa, da, pb, db, radius)
    return lengths


@st.composite
def slides(draw, count, span_max):
    """`count` slides, each moving end a, end b or both (differently), over up to `span_max` mm."""
    moves_a, moves_b, motions = {}, {}, []
    for k in range(count):
        lo = draw(st.floats(-span_max, 0))
        hi = draw(st.floats(lo + 1, lo + span_max))
        motions.append(Motion(lo, hi, draw(st.floats(lo, hi))))
        which = draw(st.sampled_from(["a", "b", "both"]))
        va, vb = draw(directions()), draw(directions())
        if which in ("a", "both"):
            moves_a[k] = ("shift", va)
        if which in ("b", "both"):
            moves_b[k] = ("shift", vb)
    return moves_a, moves_b, motions


@given(ways(), ways(), radii, slides(1, 200))
def test_one_slide_is_never_short_of_a_fine_sweep(a, b, radius, moves):
    moves_a, moves_b, motions = moves
    s = sample(a, b, radius, moves_a, moves_b, motions)
    assume(s.motions and s.broken is None)
    m = motions[0]
    fine = np.linspace(m.lo, m.hi, max(2, math.ceil((m.hi - m.lo) / 0.1)) + 1)[:, None]
    lengths = _lengths(a, b, radius, moves_a, moves_b, motions, fine)
    assume(not np.isnan(lengths).any())
    assert s.worst >= lengths.max() - 1e-6  # never short, whatever the span does between samples
    rate = s.bound / (s.steps[0] / 2)  # mm of length per mm of the slide, at most
    finer = (fine[1, 0] - fine[0, 0]) / 2 * rate  # the sweep's own bound
    if np.abs(np.diff(lengths)).max() > 2 * finer + 1e-6:  # a jump: the word changed (Decision 33)
        event("the span's word changes within the stroke")
        return
    assert s.worst <= lengths.max() + finer + s.bound + 1e-6
    assert lengths.min() - finer - 1e-6 <= s.shortest <= lengths.min() + s.bound + 1e-6


@given(ways(), ways(), radii, st.integers(2, 3).flatmap(lambda n: slides(n, 20)), st.integers(0, 2 ** 32 - 1))
def test_a_box_of_slides_is_never_short_of_any_pose(a, b, radius, moves, seed):
    moves_a, moves_b, motions = moves
    s = sample(a, b, radius, moves_a, moves_b, motions)
    assume(s.motions and s.broken is None)
    rng = np.random.default_rng(seed)
    poses = np.stack([rng.uniform(m.lo, m.hi, 500) for m in motions], axis=-1)
    lengths = _lengths(a, b, radius, moves_a, moves_b, motions, poses)
    assume(not np.isnan(lengths).any())
    assert s.worst >= lengths.max() - 1e-6
    at = np.array([[m.at for m in motions]])
    for j, k in enumerate(s.motions):
        at[0, k] = s.worst_at[j]
    assert _lengths(a, b, radius, moves_a, moves_b, motions, at)[0] + s.bound == pytest.approx(s.worst, abs=1e-6)


near = st.tuples(*[st.floats(-100, 100)] * 3)


@given(st.tuples(near, directions()).map(lambda x: Way(*x)), ways(), radii, near, directions(), st.floats(-45, 0),
       st.floats(1, 45))
def test_a_swing_is_never_short_of_a_fine_sweep(a, b, radius, origin, axis, lo, width):
    """Decision 5: a swing's step keeps its bound at 0.5mm; swept at a tenth of it."""
    motion = Motion(lo, lo + width, lo, turn=True)
    s = sample(a, b, radius, {0: ("turn", origin, axis)}, {}, [motion])
    assume(s.motions and s.broken is None)
    fine = np.linspace(motion.lo, motion.hi, 10 * round(width / s.steps[0]) + 1)
    pa, da = _rotate(np.tile(a.point, (len(fine), 1)), np.tile(a.direction, (len(fine), 1)), origin, axis,
                     fine - motion.at)
    lengths, _ = solve(pa, da, np.tile(b.point, (len(fine), 1)), np.tile(b.direction, (len(fine), 1)), radius)
    assume(not np.isnan(lengths).any())
    assert lengths.max() - 1e-6 <= s.worst <= lengths.max() + s.bound + 1e-6


@given(st.sampled_from(sorted(n for n, c in fd.CHAINS.items() if c.pitch is not None)), st.integers(100, 1200),
       st.floats(-0.5, 0.5), st.floats(-10, 10))
def test_the_in_chain_section_is_the_chains_length_at_any_place(name, stroke, where, slot):
    chain = DragChain(name, stroke=stroke * mm, position=where * stroke * mm)
    s = chain.spec
    pieces = chain_line(chain.length.value, s.r.value, s.outer_h.value, where * stroke, slot)
    assert sum(p.length for p in pieces) == pytest.approx(chain.length.value, abs=1e-6)
    assert pieces[0].start == pytest.approx((0, slot, s.outer_h.value / 2))
    assert pieces[-1].end == pytest.approx((where * stroke, slot, 2 * s.r.value + s.outer_h.value / 2))
    for p, q in zip(pieces, pieces[1:]):
        assert _close(p.end, q.start) and _close(p.end_tangent, q.tangent)
````

- [ ] **Step 2: The cut and the layout.** `tests/parts/test_fuzz_w1_rules.py`:

````python
"""Fuzzing W1's rules' arithmetic (W1 spec §10.2, pure Python): the cut and the layout.

- The cut (`cable_rules.cut`): a multiple of 10mm, never below the sum of its terms and under 10mm above it, and never
  shorter when any allowance, the slack or a loop grows; its A-620 band never shrinks as it grows.
- The layout (`cable_rules.layout`): the heaviest two at the walls, a separator between neighbours exactly where
  d1 + d2 ≤ 1.2·hi, each slot d + max(0.1·d, 1mm), the slots in order across the width without overlapping (with
  the separators' thickness between) and inside the walls whenever they fit, and the same cables listed in any
  order laid out the same.
"""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.parts import cable_rules as cr

lengths = st.floats(0, 3000)


@given(lengths, st.floats(0, 0.5), lengths, st.floats(0, 300), st.floats(0, 60), st.floats(0, 500),
       st.sampled_from(["ends", "slack", "loops", "clamps", "free", "chain"]), st.floats(0, 100))
def test_the_cut_is_rounded_up_and_monotonic(free, slack, chain, clamps, ends, loops, grow, more):
    terms = {"free": free, "slack": slack, "chain": chain, "clamps": clamps, "ends": ends, "loops": loops}
    cut, exact = cr.cut(**terms)
    assert cut % cr.ROUND == 0 and exact - 1e-6 <= cut < exact + cr.ROUND
    assert exact == pytest.approx(free * (1 + slack) + chain + clamps + ends + loops)
    terms[grow] += more / 100 if grow == "slack" else more
    longer, _ = cr.cut(**terms)
    assert longer >= cut and cr.band(longer) >= cr.band(cut)


cables = st.lists(st.tuples(st.floats(3, 14), st.one_of(st.none(), st.floats(10, 300))), min_size=1, max_size=6)


@given(cables, st.floats(10, 120), st.floats(8, 30), st.one_of(st.none(), st.floats(0.5, 3)), st.randoms())
def test_the_layout_follows_igus(items, inner_w, inner_h, separator, rnd):
    named = [(f"c{i}", d, g, f"c{i}") for i, (d, g) in enumerate(items)]
    lay = cr.layout(named, inner_w, inner_h, separator)
    weight = {n: (-1.0 if g is None else g) for n, _, g, _ in named}
    ranked = sorted(weight.values(), reverse=True)
    assert weight[lay.names[0]] == ranked[0]
    if len(named) > 1:
        assert weight[lay.names[-1]] == ranked[1]
    assert lay.slots == pytest.approx([cr.slot(d) for d in lay.ods])
    assert lay.separators == tuple(a + b <= 1.2 * inner_h + 1e-9 for a, b in zip(lay.ods, lay.ods[1:]))
    t = separator or 0.0
    for i in range(len(lay.names) - 1):
        gap = lay.offsets[i + 1] - lay.offsets[i]
        assert gap >= (lay.slots[i] + lay.slots[i + 1]) / 2 + (t if lay.separators[i] else 0) - 1e-6 or \
            lay.used > inner_w
    if lay.used <= inner_w:
        assert lay.offsets[0] - lay.slots[0] / 2 >= -inner_w / 2 - 1e-6
        assert lay.offsets[-1] + lay.slots[-1] / 2 <= inner_w / 2 + 1e-6
    shuffled = list(named)
    rnd.shuffle(shuffled)
    assert cr.layout(shuffled, inner_w, inner_h, separator) == lay
````

- [ ] **Step 3: The body.** `tests/mech/test_fuzz_w1_body.py`:

````python
"""Fuzzing W1's cable body (W1 spec §10.2, the kernel): the sweep is checked, not trusted (OCCT-049).

- On random tangent paths (solved spans at random ends and radii) the body is one pipe per piece, every face tagged
  by its span, its volume πr²·L within 1% (`VOLUME_TOL`), never refused.
- On paths with a kink (spans that can't turn drawn as their chords, end to end at random angles), the same: the
  guard sweeps each piece on its own, so no pipe stops at a joint.
"""
import math
from types import SimpleNamespace

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.kernel.cables import VOLUME_TOL, Free, Solved, cable_shape
from aicad.kernel.faces import faces_of, volume
from aicad.parts.cable_data import CABLES
from aicad.parts.cable_path import Line, Way, span

coords = st.floats(-200, 200, allow_nan=False)
points = st.tuples(coords, coords, coords)


@st.composite
def directions(draw):
    """A unit vector, uniform on the sphere (shrinking to +x)."""
    z, t = draw(st.floats(-1, 1)), draw(st.floats(0, 2 * math.pi))
    return (math.sqrt(1 - z * z) * math.cos(t), math.sqrt(1 - z * z) * math.sin(t), z)


def _cable(name: str):
    return SimpleNamespace(spec=CABLES[name], path="fuzz.cable", source=None)


def _free(i, pieces, a, b, radius=35.0, found=None):
    return Free(i, f"s{i}", f"s{i + 1}", ("port", None), ("port", None), a, b, radius, False, found, tuple(pieces))


def _check(solved):
    shape, tags, pipes = cable_shape(solved)
    r = solved.cable.spec.od.value / 2
    total = sum(p.length for f in solved.free for p in f.pieces)
    assert len(pipes) == sum(1 for f in solved.free for p in f.pieces if p.length >= 1e-6)
    assert volume(shape) == pytest.approx(math.pi * r * r * total, rel=VOLUME_TOL)
    assert set(tags.values()) <= {f"span{f.index}" for f in solved.free}
    assert len(tags) == len(faces_of(shape))


@given(st.lists(st.tuples(points, directions()), min_size=2, max_size=4), st.floats(15, 60),
       st.sampled_from(["CF9_3X014", "CF10_4X05C", "CF10_4G15C"]))
def test_a_tangent_path_sweeps_whole(stops, radius, name):
    ways = [Way(p, d) for p, d in stops]
    spans = [span(a, b, radius) for a, b in zip(ways, ways[1:])]
    assume(all(s is not None and s.length > 1 for s in spans))
    frees = [_free(i, s.pieces, a, b, radius, s) for i, (s, a, b) in enumerate(zip(spans, ways, ways[1:]))]
    _check(Solved(_cable(name), tuple(frees)))


@given(st.lists(points, min_size=3, max_size=6, unique=True), st.sampled_from(["CF9_3X014", "CF10_4G15C"]))
def test_a_kinked_path_sweeps_whole(corners, name):
    """Each span that can't turn is its chord: kinks at every corner, at whatever angle."""
    assume(all(math.dist(a, b) > 1 for a, b in zip(corners, corners[1:])))
    frees = [_free(i, [Line(a, b)], Way(a, (1.0, 0.0, 0.0)), Way(b, (1.0, 0.0, 0.0)))
             for i, (a, b) in enumerate(zip(corners, corners[1:]))]
    _check(Solved(_cable(name), tuple(frees)))
````

- [ ] **Step 4: Run them under `ci`.**

Run: `uv run pytest tests/parts/test_fuzz_w1_path.py tests/parts/test_fuzz_w1_rules.py tests/mech/test_fuzz_w1_body.py -q -p no:randomly`
Expected: 10 passed (about 3s). A failure here is a bug in Tasks 1 to 6, not in the property: report it with Hypothesis' falsifying example and fix the code (the controller decides if it is the spec's).

- [ ] **Step 5: Run them under `fuzz`.**

Run: `uv run pytest tests/parts/test_fuzz_w1_path.py tests/parts/test_fuzz_w1_rules.py tests/mech/test_fuzz_w1_body.py -q -p no:randomly --hypothesis-profile=fuzz`
Expected: 10 passed (about 2 minutes). `--hypothesis-show-statistics` shows about 1.5% of the one-slide strokes changing word within the stroke (`event`), never short all the same.

Run: `uv run pytest tests/parts/test_w1_path.py tests/parts/test_w1_rules.py tests/mech/test_w1_body.py -q -p no:randomly`
Expected: all pass.

- [ ] **Step 6: Commit.**

```bash
git add tests/parts/test_fuzz_w1_path.py tests/parts/test_fuzz_w1_rules.py tests/mech/test_fuzz_w1_body.py
git commit -m "W1 Task 8: FUZZ: the path (tangent, at R, never under its chord), the bound's premise within a word, never short over slides, boxes and swings, the chain section's length, the cut, the layout, the body's volume on tangent and kinked paths

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 9: examples/router wired (model: most capable)

Spec §8's router: Z's motor and the spindle through X's chain to the controller, X's and Y's motors along the frame, `cables_ok` and `turns` over the three axes, the cut list exported, within §5's budget. **Prototyped while planning** for the chain cables (Steps 3 to 5's code: it built with every check passing, Measured 11 and 14); X's and Y's motors' runs (Step 7) were not, and are this task's design work. **When a check fails, change the design until it passes and say so in the docstring; if aicad is wrong, stop and report it.**

**Files:**
- Modify: `examples/router/lib/stage.py` (`Stage.motor_turn`), `examples/router/lib/router_parts.py` (`CHAIN_SPEC`, `RUN_Y`, `SLOT_SP`, `SLOT_Z`; `JunctionPost`, `CableMast`; the left upright's clips; the tray's terminals; Step 7's ports), `examples/router/parts/router.py` (X's chain `IGUS_08_30_R48`, its post and mast; Z's motor turned; the cables, `cables_ok`, the allowed `chain-separator`; the docstring), `docs/guide/router.md` (its numbers: the mass, the checks, the time).
- Edit (pins and new tests; W1 Task 9: the router carries cables, a wider chain, a post and a mast): `tests/test_router.py`: `test_it_builds_clean` (its allowed `chain-separator` warning), `test_xs_drag_chain_lies_on_the_beam_whole` (R48: 115.3mm, not 95.3), `test_the_feet_carry_the_machine` (the machine's mass), `test_the_documented_moved_pose_builds_and_covers_its_area` (the allowed warning; feet[2]'s load); and five new tests at its end (the cables).
- Run also: `tests/test_m2c_examples.py` (`test_each_project_tests_clean[router]` only: `-k router`), `tests/mech/test_w1_chain_rules.py`, `tests/test_w1_export.py`.

**Interfaces:**
- *Consumes:* everything of Tasks 1 to 8.
- *Produces:* `examples/router`'s `Router` with `z_lead`, `z_cable`, `sp_cable` and Step 7's four cables; `XStage` exporting `post`, `mast`, `z_motor`; `Stage.motor_turn`; `lib.router_parts`' `JunctionPost`, `CableMast`, `CHAIN_SPEC`. Task 11's guide and Task 12's after-probe point to it.

Decisions 29, 30 and 34 hold the why; Measured 11, 13 and 14 the evidence. In short: the spindle's cable rises straight from the spindle's top to a clip under a shelf over Z's motor (a span that only lengthens and shortens with Z: k_moving, 80mm of slack), then to X's chain; Z's motor is turned half round on its shaft so its 300mm lead reaches a junction on a post 60mm behind the chain's moving bracket; the chain's moving end floats over X's plate as R1's did (a part within a millimetre of it made the sweep rebuild the chain at every bisection); both chain cables leave the fixed bracket along the beam's top, turn up behind the left upright, drop down it and run along the base to the controller's tray.

- [ ] **Step 1: Write the failing tests.** In `tests/test_router.py` (the pins with their reasons as comments, and the cable tests at its end):

````diff
diff --git a/tests/test_router.py b/tests/test_router.py
--- a/tests/test_router.py
+++ b/tests/test_router.py
@@ -33,9 +33,11 @@ def _input(check, name):
 
 
 def test_it_builds_clean(router):
-    assert router.ok and not [d for d in router.diagnostics if d.level in ("error", "warning")], \
-        [d.message for d in router.diagnostics if d.level != "info"]
-    assert all(c.passed and c.warns is None for c in router.checks), \
+    """W1 Task 9: its one warning, chain-separator, is allowed (series 08's separators are unpublished)."""
+    assert router.ok and not [d for d in router.diagnostics if d.level in ("error", "warning")
+                              and d.suppressed_reason is None], [d.message for d in router.diagnostics
+                                                                 if d.level != "info"]
+    assert all(c.passed and c.warns in (None, "chain-separator") for c in router.checks), \
         [c.message for c in router.checks if not c.passed or c.warns]
 
 
@@ -114,7 +116,8 @@ def test_xs_drag_chain_lies_on_the_beam_whole(router):
     x = router.built.children["x"]
     chain, bed = x.children["chain"], x.children["bed"]
     box = bounds(chain.shape)
-    assert any(box[i + 3] - box[i] == pytest.approx(95.3, abs=1e-6) for i in range(3)), box  # 2·R + its section
+    # W1 Task 9: IGUS_08_30_R48 (the spindle cable's 5 x 9mm), not R38: 2·R + its section 115.3mm
+    assert any(box[i + 3] - box[i] == pytest.approx(115.3, abs=1e-6) for i in range(3)), box
     assert chain.part.tray is bed.part and BRepExtrema_DistShapeShape(chain.shape, bed.shape).Value() < 1e-6
     [box] = _checks(router, "turns(x.plate, y.plate, x.z.plate)")
     [own] = [c for c in router.checks if c.path == "router.x" and c.name.startswith("turns")]
@@ -127,7 +130,8 @@ def test_xs_drag_chain_lies_on_the_beam_whole(router):
 def test_the_feet_carry_the_machine(router):
     [c] = _checks(router, "feet_ok")
     assert c.passed and c.warns is None, c.message
-    assert c.message.startswith("48.3kg on 5 feet") and "within NEWPORT_M_SA2_FT_70's 8kg to 12kg per foot" in \
+    # W1 Task 9: 49kg with its cables, the wider chain, the mast and the post (48.3 before)
+    assert c.message.startswith("49kg on 5 feet") and "within NEWPORT_M_SA2_FT_70's 8kg to 12kg per foot" in \
         c.message, c.message
 
 
@@ -176,10 +180,64 @@ def test_the_documented_moved_pose_builds_and_covers_its_area(moved):
     [c] = _checks(moved, "covers")
     assert c.passed and "x.z.cutter.tip reaches all of" in c.message and "(300mm x 300mm)" in c.message, c.message
     assert "to spare 0mm on -x, 0mm on +x, 0mm on -y, 0mm on +y" in c.message, c.message
-    others = [c for c in moved.checks if not c.passed or c.warns]
+    others = [c for c in moved.checks if (not c.passed or c.warns) and c.warns != "chain-separator"]  # W1: allowed
     assert [(c.name, c.passed, c.warns) for c in others] == [("feet_ok", True, "foot-load")], \
         [c.message for c in others]
     # R1 batch 9: was 7.83kg; the beds' floor counterbores are deeper (7.5mm, so a stock M5x12 takes a T-nut). W1
-    # Task 4: 7.83kg again: the open-channel chain weighs what the envelope did, its web on the bend's inside
-    assert "feet[2] 7.83kg under NEWPORT_M_SA2_FT_70's 8kg to 12kg per foot" in others[0].message, others[0].message
-    assert "feet[2] carries 7.83kg" in _flat(DOC)
+    # Task 4: 7.83kg again: the open-channel chain weighs what the envelope did, its web on the bend's inside. W1
+    # Task 9: 7.95kg with the cables, the wider chain, the mast and the post
+    assert "feet[2] 7.95kg under NEWPORT_M_SA2_FT_70's 8kg to 12kg per foot" in others[0].message, others[0].message
+    assert "feet[2] carries 7.95kg" in _flat(DOC)
+
+
+# --- W1 Task 9: the cables ---------------------------------------------------------------------------------------
+
+
+def _cable(result, name, rule):
+    [c] = [c for c in result.checks if c.name == f"cables_ok({name}): {rule}"]
+    return c
+
+
+def test_its_cables_pass_cables_ok(router):
+    """W1 spec §8: Z's stock lead to a junction behind X's chain, Z's chain cable and the spindle's through it, every
+    rule passing; the chain's separator allowed, its bound 12mm."""
+    rules = [c for c in router.checks if c.name.startswith("cables_ok(")]
+    assert len(rules) == 3 * 10 + 6 and all(c.passed for c in rules), [c.message for c in rules if not c.passed]
+    width = _cable(router, "x.chain", "width")
+    assert width.warns == "chain-separator" and "passes for a separator up to 12mm" in width.message, width.message
+    assert "| CF10_4G15C | sep | CF10_4X05C |" in _cable(router, "x.chain", "stack").message
+
+
+def test_the_spindle_span_rises_and_falls_with_z(router):
+    """Decision 29: straight up from the spindle's top to the mast's clip over it, at k_moving (5 x 9mm), its 80mm of
+    Z's travel the slack line's."""
+    turn = _cable(router, "sp_cable", "turn")
+    assert "R45 (k_moving: its ends move apart)" in turn.message, turn.message
+    slack = _cable(router, "sp_cable", "slack")
+    assert "its span 0 (x.z.spindle.lead to x.mast.clip): 80mm at its shortest (-o z_pos=40mm)" in slack.message, \
+        slack.message
+
+
+def test_zs_lead_reaches_its_junction(router):
+    """Decision 34: Z's motor turned half round on its shaft, its lead leaves toward the post; 300mm reaches."""
+    reaches = _cable(router, "z_lead", "reaches")
+    assert reaches.passed and "of LEAD_23HS22's 300mm" in reaches.message and "a coil to stow" in reaches.message, \
+        reaches.message
+    assert "2.8A (x.z.motor's winding): JST_XH rated 3A" in _cable(router, "z_cable", "current").message
+
+
+def test_the_sweep_re_solves_its_cables(router):
+    """Along X alone the cables X bends (Z's lead and chain cable) are re-solved; the spindle's, which Z bends too, is
+    swept over X and Z together (the grid's lines), re-solved at every point of them."""
+    [c] = _checks(router, "turns(x.plate, y.plate, x.z.plate)")
+    assert "(z_lead, z_cable, x.chain re-solved at every step)" in c.message, c.message
+
+
+def test_its_cut_list_exports(router, tmp_path):
+    from aicad.kernel.export import export
+
+    out = export(router, "cables", out_dir=tmp_path)
+    assert "error" not in out, out
+    rows = (tmp_path / "cables" / "router.cuts.tsv").read_text().splitlines()
+    assert {r.split("\t")[0] for r in rows[3:6]} == {"router.z_lead", "router.z_cable", "router.sp_cable"}
+    assert "chain-separator at router (allowed:" in rows[1]
````

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/test_router.py -q -p no:randomly`
Expected: FAIL: the five new tests (no `cables_ok` line, no `post`), `test_xs_drag_chain_lies_on_the_beam_whole` (95.3, not 115.3), `test_the_feet_carry_the_machine` (48.3kg) and the moved pose's 7.83kg; the rest pass (about 3 minutes: two router builds).

- [ ] **Step 3: The motor's turn.** `lib/stage.py`:

````diff
diff --git a/examples/router/lib/stage.py b/examples/router/lib/stage.py
--- a/examples/router/lib/stage.py
+++ b/examples/router/lib/stage.py
@@ -242,6 +242,8 @@ class Stage(Assembly):
     def chains(self):
         return ()
 
+    motor_turn = 0 * deg  # W1: the motor turned about its shaft, its lead's exit with it
+
     def build(self):
         lay = self.layout()
         self.bed = self.make_bed(lay)
@@ -261,7 +263,7 @@ class Stage(Assembly):
         self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
         joint(self.screw.motor_tip, self.coupler.seat_b, turn=COUPLER_TURN)
         self.motor = Nema(23, model=self.model)
-        joint(self.coupler.seat_a, self.motor.shaft_tip)
+        joint(self.coupler.seat_a, self.motor.shaft_tip, turn=self.motor_turn)
         self.extras(lay)
         self.slide = mech.Slide(self.plate, along="+x", range=(-self.stroke / 2, self.stroke / 2), at=self.pos,
                                 carried=[self.carriages, self.nut, *self.extra_carried()],
````

- [ ] **Step 4: The parts.** `lib/router_parts.py` (each port in its part's own frame: the post's and the mast's in X's, the upright's and the tray's in the world's and the tray's):

````diff
diff --git a/examples/router/lib/router_parts.py b/examples/router/lib/router_parts.py
--- a/examples/router/lib/router_parts.py
+++ b/examples/router/lib/router_parts.py
@@ -4,7 +4,7 @@ from dataclasses import replace
 
 from aicad import *
 from aicad import hole
-from aicad.parts import C3D_201, MKS_DLC32, collet, stickout
+from aicad.parts import C3D_201, FERRULE_05, FERRULE_15, JST_XH, MKS_DLC32, collet, stickout
 
 from lib.stage import TOP, Plate
 
@@ -109,6 +109,40 @@ class XPlate(Plate):
                             ).through(self.plane)
 
 
+CHAIN_SPEC = "IGUS_08_30_R48"  # X's chain: R48 for the spindle cable's 5 x 9mm, 30mm wide for both cables
+RUN_Y = 165.65 * mm         # the chain's upper run's neutral line over X's rails' centre (X's frame): 60 + 2·48 + 9.65
+SLOT_SP, SLOT_Z = -16.5 * mm, -37.5 * mm  # each cable's slot across the chain, in X's frame (its layout's offsets)
+
+
+class JunctionPost(Part):
+    """W1: a 6061 post on X's plate's top edge 60mm behind the chain's moving end, the junction for Z's motor cable
+    (a JST_XH pair) over it on the CF10_4X05C's slot, so the cable runs straight into the moving bracket. Clear of
+    the chain: a part within a millimetre of a chain re-solved at every step costs the sweep a chain rebuild at
+    every bisection. In X's frame, placed at the plate's place."""
+
+    process = "cnc"
+    material = "aluminium_6061"
+
+    def build(self):
+        self.block = Box(12 * mm, 38 * mm, 12 * mm).at(-60 * mm, 141.5 * mm, -43.5 * mm)  # 122.5 to 160.5 up X's y
+        self.z_join_frame = Datum.frame(at=(-60 * mm, RUN_Y, SLOT_Z), normal="+x")
+        self.port("z_join", self.z_join_frame, hardware=JST_XH)
+
+
+class CableMast(Part):
+    """W1: a 6061 post on X's plate's top beside Z's motor and a shelf over it, the spindle cable's clip under the
+    shelf straight over the spindle (its span rises and falls with Z, a straight line: 80mm of slack). In X's frame."""
+
+    process = "cnc"
+    material = "aluminium_6061"
+
+    def build(self):
+        self.post = Box(15 * mm, 135 * mm, 12 * mm).at(52.5 * mm, 190 * mm, 13 * mm)
+        self.shelf = Box(75 * mm, 8 * mm, 86 * mm).at(22.5 * mm, 256.5 * mm, 13 * mm)
+        self.clip_frame = Datum.frame(at=(0 * mm, 247.5 * mm, 89 * mm), normal="-z")
+        self.port("clip", self.clip_frame)
+
+
 class Upright(Part):
     """The left gantry upright, a 15 x 160 plate as tall as the beam's top (stock 15mm plate, one setup and a flip):
     four M5 counterbored from its outside into the beam's end, four M5 taps on its outside for the two foot brackets.
@@ -130,6 +164,11 @@ class Upright(Part):
             setattr(self, f"bracket_taps_{tag}", Holes(hole.tapped(M5), 12 * mm,
                                                       at=[xyz(y=y + 12 * mm, z=24 * mm), xyz(y=y - 12 * mm, z=24 * mm)]
                                                       ).through(self.face))
+        # W1: the chain cables' clips, off the beam's top to behind it, then down to the base (world axes)
+        for name, at, n in (("z_top", (-195, 215, 342.15), "+y"), ("z_low", (-195, 250, 90), "-z"),
+                            ("sp_top", (-215, 215, 342.15), "+y"), ("sp_low", (-215, 260, 90), "-z")):
+            setattr(self, f"{name}_frame", Datum.frame(at=tuple(v * mm for v in at), normal=n))
+            self.port(name, getattr(self, f"{name}_frame"))
 
 
 class FootBracket(Part):
@@ -169,3 +208,9 @@ class ControllerTray(Part):
                             at=[xyz(x=sx * 55 * mm, y=sy * 42 * mm) for sx in (-1, 1) for sy in (-1, 1)]
                             ).through(self.plate.top)
         self.port("standoffs", self.inserts)
+        # W1: the board's terminals for the chain cables, over its back edge (the tray's +x), each cable arriving
+        # along -x of the tray (the world's -y)
+        self.z_motor_frame = Datum.frame(at=(55 * mm, -30 * mm, 40 * mm), normal="+x")
+        self.port("z_motor", self.z_motor_frame, hardware=FERRULE_05)
+        self.spindle_frame = Datum.frame(at=(55 * mm, -10 * mm, 40 * mm), normal="+x")
+        self.port("spindle", self.spindle_frame, hardware=FERRULE_15)
````

- [ ] **Step 5: The router.** `parts/router.py` (X's chain, post and mast; Z's motor turned; the three cables; `cables_ok` over the three axes; the separator allowed: series 08 publishes none, and the 12mm bound holds any):

````diff
diff --git a/examples/router/parts/router.py b/examples/router/parts/router.py
--- a/examples/router/parts/router.py
+++ b/examples/router/parts/router.py
@@ -36,14 +36,14 @@ gantry's beam and its motor plate the right upright; Z's plate carries the spind
 own: the base (585 x 534 x 12), the left upright, four foot brackets, the controller's printed tray and its board.
 Bought: 3 SFU1204 (cut 428, 410 and 198mm) and their nuts, 3 BK10 and 3 BF10, 3 slit couplers 6.35 to 8mm, 3
 23HS22-2804S, 6 MGN12 rails (2 x 500, 2 x 450, 2 x 240) and 12 MGN12H, the DC52 spindle and a #201, an igus
-08.20.038 chain, 5 Newport M-SA2-FT-70, a 35N gas strut, M3 to M6 screws, M3 heat-set inserts.
+08.30.048 chain, 5 Newport M-SA2-FT-70, a 35N gas strut, M3 to M6 screws, M3 heat-set inserts.
 
 Layout (mm; the base's top at z 0, the axes built mid-travel, the spindle's axis on x 0, y 0). The Y bed's floor on
 the base, its travel along +y; the table's top at z 78, the spoilboard's at 90. The gantry's beam (X's bed) along x
 between the left upright (x -250 to -235) and the right (X's motor plate, 229.7 to 244.7), its rails' plane at y 134
 facing -y, their centre at z 272.5; Z's bed on X's plate, its travel along +z. The cutter's tip is at z 129, from 89
 (1mm into the spoilboard) to 169 over Z's travel; Z's bed ends at z 152.5, so work up to about 60mm thick passes
-under it. The machine is 596 x 580 x 509mm on its feet (Y's motor stands 46mm past the base at the back) and 48.3kg.
+under it. The machine is 596 x 580 x 509mm on its feet (Y's motor stands 46mm past the base at the back) and 49kg.
 X's drag chain lies on the beam's top, its fixed end at mid-stroke, drawn whole (its lower run on the beam, its bend,
 its upper run back to the plate).
 
@@ -54,22 +54,22 @@ spoilboard at Z's low end as the #201 does. Y's and Z's beds bolt down with M5x1
 into the base's taps or X's plate's, and the same screw takes a 6mm T-nut in a 20-series slot (5.8mm of thread) if a
 copy stands its beds on extrusions.
 
-What it passes (156 checks, no warnings). turns over the three axes, each pair along each slide in turn, the cutter
-allowed 2mm into the spoilboard (closest: X's plate to its bed 2mm, Y's table over its motor 1.8mm; the cutter goes
-1mm into the board), X's drag chain re-solved at every step, its lower run resting on the beam (its tray). covers on
+What it passes (192 checks; one warning, chain-separator, allowed). turns over the three axes, each pair along
+each slide in turn, the cutter allowed 2mm into the spoilboard (closest: X's plate to its bed 2mm, Y's table over its
+motor 1.8mm; the cutter goes 1mm into the board), X's drag chain re-solved at every step, its lower run resting on the beam (its tray). covers on
 the 300 x 300 working area (0mm to spare: the travel is the area). drives on each axis, four results each: the
 torque (Y 155mN·m needed at 1500rpm against 169 available at 48V, x1.1; X 161, x1.1, its 10.3kg moving mass carrying
 Z; Z 93.1 against 894 at 300rpm), the speed (critical speeds 9,556 to 56,157rpm and the DN limit 4,082rpm: x2.7),
 the thrust (a stalled 1.2N·m motor pushes 1.72kN into a BK10 rated 3.1kN, x1.8; under the coupler's 2N·m, x1.7) and
 the holding (Z's 34.9N weight, the strut's 35N within the guides' 2.4N friction of it: 32.5 to 37.2N holds it).
 screw_fits and reach on every bought part's screws (rails, carriages, nuts, BK10s, BF10s, motors, the couplers'
-clamp screws, the board) and the router's own. The NEMA 23 card on each motor plate. feet_ok: 9.06 to 10.1kg on each
-of five feet, within their 8 to 12kg, three under the gantry at the back where the centre of mass is (63.1mm behind
+clamp screws, the board) and the router's own. The NEMA 23 card on each motor plate. feet_ok: 9.14 to 10.3kg on each
+of five feet, within their 8 to 12kg, three under the gantry at the back where the centre of mass is (64mm behind
 the middle): six would carry 6 to 10kg each, under the window.
 
 The axes moved (the second command: X and Y at a corner of their travel, Z 40mm down). The working area goes with the
 table (its corners are read where the parts are built: y offset by y_pos), and every check passes as above but one:
-feet_ok reads the built pose, and there feet[2] carries 7.83kg (the back left), under its 8kg: a foot-load
+feet_ok reads the built pose, and there feet[2] carries 7.95kg (the back left), under its 8kg: a foot-load
 warning. The table's 5.3kg and X's 10.3kg move the centre of mass 63 x 33mm over the travel, more than five of these
 feet under this base can keep within 8 to 12kg at every corner (estimated, placing them for it): the feet are placed
 for the machine built mid-travel, the first command, where each is within its window.
@@ -81,10 +81,11 @@ has no hole for screw_fits).
 from aicad import *
 from aicad import hole
 from aicad.kits import mech
-from aicad.parts import C3D_201, Board, DragChain, EndMill, EndMillSpec, Foot, Spindle
+from aicad.parts import C3D_201, Board, Cable, DragChain, EndMill, EndMillSpec, Foot, Spindle, cables_ok
 
-from lib.router_parts import (BORE_Z, BRACKET_Y, CAP_X, COLLET, CONTROLLER, SPOIL_T, ClampCap, ControllerTray,
-                              FootBracket, Spoilboard, Table, Upright, XPlate, ZPlate, cradle_x)
+from lib.router_parts import (BORE_Z, BRACKET_Y, CAP_X, CHAIN_SPEC, COLLET, CONTROLLER, SPOIL_T, CableMast,
+                              ClampCap, ControllerTray, FootBracket, JunctionPost, Spoilboard, Table, Upright, XPlate,
+                              ZPlate, cradle_x)
 from lib.stage import BK_SETBACK, DEPTH, MOTOR_FACE, TOP, Bed, MotorPlate, Stage
 
 CUT = 30 * N                       # the cut each axis is driven against (stated: see the docstring)
@@ -163,6 +164,7 @@ class ZStage(Stage):
     speed = 20 * mm / s
     cut = CUT
     counter = 35 * N
+    motor_turn = 180 * deg  # W1: its lead leaves toward -x, over X's plate to the junction behind the chain
 
     def make_bed(self, lay):
         return Bed(x0=-self.rail_len / 2, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
@@ -233,11 +235,13 @@ class XStage(Stage):
 
     def extras(self, lay):
         self.z = ZStage(pos=self.z_pos, end_mill=self.end_mill).at(self.pos, 0 * mm, TOP + DEPTH, turn=90 * deg)
-        self.chain = DragChain("IGUS_08_20_R38", stroke=self.stroke, position=self.pos, tray=self.bed).at(
+        self.chain = DragChain(CHAIN_SPEC, stroke=self.stroke, position=self.pos, tray=self.bed).at(
             0 * mm, CHAIN_Y, CHAIN_Z, axis="+y")
+        self.post = JunctionPost().at(self.pos, 0 * mm, 0 * mm)
+        self.mast = CableMast().at(self.pos, 0 * mm, 0 * mm)
 
     def extra_carried(self):
-        return [self.z]
+        return [self.z, self.post, self.mast]
 
     def chains(self):
         return [self.chain]
@@ -248,6 +252,9 @@ class XStage(Stage):
         self.port("cutter", self.z.cutter)
         self.port("spindle", self.z.spindle)
         self.port("chain", self.chain)
+        self.port("post", self.post)
+        self.port("mast", self.mast)
+        self.port("z_motor", self.z.motor)  # W1: its lead is a cable's end at the root (A1: exported level by level)
 
     def extra_checks(self):
         yield screw_fits(M5, 12 * mm, through=self.z.bed.mount_taps, into=self.plate.z_taps)
@@ -300,6 +307,15 @@ class Router(Assembly):
         self.tray = ControllerTray().at(*TRAY_AT, 0 * mm, turn=90 * deg)
         self.board = Board(spec=CONTROLLER)
         joint(self.tray.standoffs, self.board.mounting, turn=0 * deg)
+        # W1: Z's motor's stock lead to a junction behind X's chain, a chain cable from there; the spindle's cable
+        # up to the mast's clip, through the chain; both clipped down the left upright to the controller's tray
+        self.z_lead = Cable("LEAD_23HS22", ends=(self.x.z_motor.lead, self.x.post.z_join))
+        self.z_cable = Cable("CF10_4X05C", ends=(self.x.post.z_join, self.tray.z_motor),
+                             via=[self.x.chain, self.left.z_top, self.left.z_low])
+        self.sp_cable = Cable("CF10_4G15C", ends=(self.x.spindle.lead, self.tray.spindle),
+                              via=[self.x.mast.clip, self.x.chain, self.left.sp_top, self.left.sp_low])
+        self.allow("chain-separator", reason="igus series 08's separators are unpublished; this chain's 12mm bound "
+                   "holds any of them")
 
     def checks(self):
         x, y, z = self.x.travel, self.y.travel, self.x.ztravel
@@ -310,6 +326,7 @@ class Router(Assembly):
                 xyz(x=150 * mm, y=self.y_pos + 150 * mm, z=SPOIL_TOP))
         yield mech.covers(self.x.cutter.tip, area, by=[x, y, z], on=self.y.spoil)
         yield feet_ok(self)
+        yield from cables_ok(self, by=[x, y, z])
         yield screw_fits(M5, 20 * mm, through=self.left.bed_screws, into=self.x.bed.left_taps)
         yield reach(self.left.bed_screws)
         for i, tag in enumerate("ab"):  # each foot bracket: two M5 across into its upright, two down into the base
````

- [ ] **Step 6: Build it, time it.** In your scratchpad, a copy of the router as it was before this task (`git show HEAD:examples/router/...` into a folder, or `git stash`) and the wired one; build each cold (`rm -rf .aicad`) with `AICAD_TIMING=1 uv run aicad build parts/router.py --checks --no-skills`, back to back, twice, and take the medians.
Expected: every check passes (192 with the three cables); the wired router within 20s of the unwired one (measured while planning, under the same load: 106.8s wired against 110.7s for master). **Over 20s, stop and report** the two medians and both timing tables (`check.distance` calls, `check.Swept`, `check.RigidSweep`, `feature.*`), and which pairs cost most (the planner's script is in Measured 11: a counter on `_Unit.distance` by the pair's paths).

- [ ] **Step 7: X's and Y's motors.** Both still (spec §8). Each motor's `lead` (X's leaves its rear end downward at about (295, 151, 237) in the world, past the base's +x edge; Y's leaves +x at about (35, 313, 36), behind the base): a `Cable("LEAD_23HS22", ends=(motor.lead, <junction>))` to a junction port (`hardware=JST_XH`) on the frame by it (the base, a foot bracket or the upright: a `Datum.frame` port on that part, exported where it is a sub-assembly's), then a `Cable("CF9_4X05", ends=(<junction>, <terminal>), via=[<clips>])` clipped along the frame to a `FERRULE_05` terminal on the controller's tray (two more ports beside Z's and the spindle's). Let the checks place them:
  - `reaches` on each lead (300mm, no tolerance published): over it, it names the shortfall; move the junction nearer the motor.
  - `turn` on every span (5 x 5.5mm = 27.5mm for CF9, k_fixed: nothing moves either end): it names the room a turn needs and the end to move.
  - `turns` over the three axes: a run along the base must stay clear of Y's table at every pose (the table's underside is 16mm over the base; the Y bed's front end is at y -250 and the base's edge at -262: a cable at y -256, z 5 clears both), and of the left foot brackets and the tray.
  - Then `test_its_cables_pass_cables_ok`' count is 7 cables x 10 rules + 6 (edit its `3 * 10 + 6` to `7 * 10 + 6`) and `test_its_cut_list_exports`' row names gain the four (`router.x_lead`, `router.x_cable`, `router.y_lead`, `router.y_cable`, or the names you give them).

- [ ] **Step 8: The docstring and the guide.** `parts/router.py`'s docstring, from the build's output: the Intake (the cables and the controller's terminals, the separator allowed and why), the Options (the spindle's cable over Z on a clip, or a chain of its own: no room near Z for an R48's 115mm bend, Decision 29), the Pieces and their bill of materials (the post, the mast, the 08.30.048 chain, each cable's cut length and the metres to buy, from `aicad export parts/router.py --format cables`'s `out/cables/router.cuts.tsv`), the Layout (the cables' routes), What it passes (the check count, the one allowed warning, the cables' lines worth reading: the slack over Z, the reaches, the currents) and the moved pose's feet; the router guide's sentence (`docs/guide/router.md`: its mass, check count and cold time). Update `test_router.py`'s mass and feet pins to the build's (they are the design's, not aicad's).

- [ ] **Step 9: Run the tests.**

Run: `uv run pytest tests/test_router.py -q -p no:randomly`
Expected: all pass (17 tests; about 3 minutes).

Run: `uv run pytest tests/test_m2c_examples.py -q -p no:randomly -k router` and `uv run pytest tests/mech/test_w1_chain_rules.py tests/test_w1_export.py -q -p no:randomly`
Expected: all pass.

- [ ] **Step 10: Commit.**

```bash
git add examples/router docs/guide/router.md tests/test_router.py
git commit -m "W1 Task 9: examples/router wired: Z's motor and the spindle through X's chain (now IGUS_08_30_R48), X's and Y's motors along the frame, cables_ok over the three axes, the cut list; <unwired>s to <wired>s cold

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 10: examples/plotter wired (model: most capable)

Spec §8's plotter: a board on a printed tray, both motors' stock leads to it, the SG90's lead to a junction on the pen carriage and a chain-rated cable from there to the board, `cables_ok` over both axes, the cut list exported. **Not prototyped while planning**: the board's place, the ports and the routes are this task's design work, guided by the checks. **When a check fails, change the design until it passes and say so in the docstring; if aicad is wrong, stop and report it.**

Decision 36: **no drag chain on the plotter.** The spec's `IGUS_08_10_R25` for the servo cable (105mm stroke: 180mm, 9 links, 69.3mm tall) needs a fixed member along X to lie on, and the gantry has none where 69mm fits: between the end blocks (x -128.5 to 96.5) the pen carriage fills y -70 to 20 and z 85.5 to 133, the belt runs over it to z 132.5 and the pen stands to z 203 (the plotter's boxes, read while planning). So the spec's fallback: the servo cable runs from the carriage to a clip on the gantry's left end block as a free span across X, at k_moving (CF9_3X014: 5 x 4mm = R20), and the showcase exercises `turn` at k_moving, `rated` and `slack` (about 105mm over the stroke) instead of the chain rules. The research's "the plotter moves from R18 to R25" stays pinned as Task 5's `test_the_generic_chain_carries_no_catalogued_chain_cable`.

**Files:**
- Modify: `examples/plotter/lib/axis.py` (each `BeltAxis`' NEMA 17 states its lead, `Nema(17, 40 * mm, lead="LEAD_17HS19")`, labelled typical for a generic motor in the docstring; the pen carriage's junction port for the servo's lead; the gantry's clip ports; the exports the root's cables need: the motor, the servo, the junction, the clips, level by level), `examples/plotter/parts/plotter.py` (the board's tray, the board, the cables, `cables_ok`, the docstring: the Skills paragraph's `bearing-retention` words under `guide-rods` and a `cables` answer, Decision 31).
- Edit (pins; W1 Task 10: the plotter carries cables and a board): `tests/test_plotter.py`: `test_it_passes_each_kind_of_check`' prefixes gain `"cables_ok("`; any mass, count or foot pin the board and its tray change (the build's numbers); three new tests at its end (below).
- Run also: `tests/test_plotter_axis.py`, `tests/test_m2c_examples.py -k plotter`, `tests/test_w1_export.py`.

**Interfaces:**
- *Consumes:* everything of Tasks 1 to 8; `aicad.parts.EIBOTBOARD` (56.9 x 56.9mm, its M3 holes), `Board`, `Servo`'s `lead` port (Task 2: its case's far end, n +x, typical).
- *Produces:* `examples/plotter`'s `Plotter` with `x_lead`, `y_lead`, `servo_lead`, `servo_cable` (or names of your choosing, the tests' with them) and a `BoardTray`. Task 11's guide points to it.

- [ ] **Step 1: Write the failing tests.** At the end of `tests/test_plotter.py` (and `"cables_ok("` in `test_it_passes_each_kind_of_check`' list, with the comment `# W1 Task 10`):

```python
# --- W1 Task 10: the cables ---------------------------------------------------------------------------------------


def _cable(result, name, rule):
    [c] = [c for c in result.checks if c.name == f"cables_ok({name}): {rule}"]
    return c


def test_the_servo_cable_spans_x_at_k_moving(result):
    """Decision 36: from the junction on the pen carriage to the left end block, a free span the stroke moves apart:
    CF9_3X014 at k_moving (5 x 4mm), rated for it, its slack over the stroke named."""
    turn = _cable(result, "servo_cable", "turn")
    assert turn.passed and "R20 (k_moving: its ends move apart)" in turn.message, turn.message
    assert "CF9_3X014 is rated for a moving chain" in _cable(result, "servo_cable", "rated").message
    assert "at its shortest (-o x_travel=" in _cable(result, "servo_cable", "slack").message


def test_the_motors_stock_leads_reach_the_board(result):
    """LEAD_17HS19: 1000mm less its 15mm tolerance (StepperOnline's drawing), a coil to stow; the servo's own lead
    stated, its reach checked to the junction."""
    for name in ("x_lead", "y_lead"):
        reaches = _cable(result, name, "reaches")
        assert reaches.passed and "LEAD_17HS19's 1000mm less its 15mm tolerance" in reaches.message, reaches.message
    assert _cable(result, "servo_lead", "reaches").passed


def test_its_cut_list_exports(result, tmp_path):
    from aicad.kernel.export import export

    out = export(result, "cables", out_dir=tmp_path)
    assert "error" not in out, out
    text = (tmp_path / "cables" / "plotter.cuts.tsv").read_text()
    assert "\nplotter.servo_cable\tCF9_3X014\t3\t0.14\t4\t" in text, text[:600]
    assert "# not bought by the metre: plotter.servo_lead" in text
```

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/test_plotter.py -q -p no:randomly`
Expected: FAIL: the three new tests, and `test_it_passes_each_kind_of_check[cables_ok(]` (no such check yet).

- [ ] **Step 3: The board and its tray.** In `parts/plotter.py`, a printed `BoardTray` (PETG, a plate about 70 x 70 x 4mm with four posts and `hole.insert(M3_HEATSET)` at the EiBotBoard's holes, four M3 counterbored into one tile's inserts, as `ControllerTray` in `examples/router/lib/router_parts.py` does for its board), `Board(spec=EIBOTBOARD)` jointed on its standoffs, `screw_fits` and `reach` for both screw sets. Its place: a tile clear of both axes' travel, the left rear tile (`base_0_1`, x -201 to -41, y 22 to 227) clear of the gantry's posts (y up to 16) and of the bed axis (x -62.5 to 62.5), around (-135, 130); its screws land in that tile's inserts (the tile's own `Holes`, as each tower's do). The tray's terminal ports (`Datum.frame`, `hardware=HARWIN_254`: the EiBotBoard's 2.54mm motor and servo headers take the 17HS19 lead's own housing, StepperOnline's drawing), each n the way its cable arrives, against it.

- [ ] **Step 4: The leads and the servo's cable.** In `lib/axis.py`, each motor `Nema(17, 40 * mm, lead="LEAD_17HS19")`; a junction port on the pen carriage near the servo's `lead` (`hardware=HARWIN_254`: a 2.54mm housing, the pitch of the SG90's own plug and the catalogue's nearest; its 4 pins against the servo's 3 cores, said in the docstring), clip ports on the gantry's left end block (one where the servo cable meets it from the carriage, its n along X toward the block, and those that take it down to the base), exported level by level to the root. In `parts/plotter.py`:

```python
SG90_LEAD = CableSpec("SG90_LEAD", od=4 * mm, cores=3, flex_rated=False, stock=250 * mm,
                      source="stated: the SG90's lead, about 250mm; no maker publishes it")
...
        self.x_lead = Cable("LEAD_17HS19", ends=(self.x.motor.lead, self.tray.x_motor))
        self.y_lead = Cable("LEAD_17HS19", ends=(self.y.motor.lead, self.tray.y_motor), via=[...])  # clips by the bed
        self.servo_lead = Cable(SG90_LEAD, ends=(self.x.servo.lead, self.x.servo_join))
        self.servo_cable = Cable("CF9_3X014", ends=(self.x.servo_join, self.tray.servo), via=[self.x.clip_in, ...])
...
    def checks(self):
        ...
        yield from cables_ok(self, by=[self.x.travel, self.y.travel])
```

  Let the checks place them: `turn` names a span that can't turn and the room it needs (R40 for a lead, R20 for the CF9 laid still and moving); `reaches` a lead that can't reach (the 17HS19's 1000mm is ample; the SG90's 250mm decides the junction's place); `turns` over both axes and the pen lift a cable that snags (the servo cable's span sweeps over the gantry's rod line as the carriage runs; keep it clear of the belt and the marker); `cables_ok` refuses a motion left out of `by=` (the pen lift moves no stop: the servo's case rides the carriage).

- [ ] **Step 5: The docstring.** The Intake (the board, its tray and terminals, the leads stated or sourced), the Options (Decision 36: a chain where none fits, or the servo cable as a free span), the Pieces and the bill of materials (each cable's cut or stock length, from `aicad export parts/plotter.py --format cables`), the Layout (each run), the Skills paragraph (`bearing-retention`'s words under `guide-rods`; `cables`: the leads to the board, the junction, the span across X, `cables_ok`), the numbers that changed (mass, feet) from the build.

- [ ] **Step 6: Run the tests.**

Run: `uv run pytest tests/test_plotter.py tests/test_plotter_axis.py tests/test_w1_export.py -q -p no:randomly`
Expected: all pass.

Run: `uv run pytest tests/test_m2c_examples.py -q -p no:randomly -k plotter`
Expected: all pass.

- [ ] **Step 7: Commit.**

```bash
git add examples/plotter tests/test_plotter.py
git commit -m "W1 Task 10: examples/plotter wired: an EiBotBoard on a printed tray, both motors' stock leads to it, the pen lift's servo through a junction and a free span across X; cables_ok and the cut list

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 11: Help, the skill, the guides and discovery (model: standard)

Spec §8's help and skill, §10.4's discovery. `aicad help cables` (its numbers read from `cable_rules`, its worked axis built by the test), its MCP resource, the cutting page's chain paragraph pointing to it, a guide in `docs/guide/` and its README line, `building-mechanisms`' `cables` item (the Check list stays at 12, Decision 31), and each mechanism example's Skills paragraph answering the new item.

**Files:**
- Modify: `src/aicad/parts/help.py` (`CABLE_EXAMPLE`, `_CABLES`, `cables_text`; the cutting page's chain paragraph), `src/aicad/help_pages.py` (`TOPICS` gains `cables` after `cutting`), `src/aicad/mcp_server.py` (`CABLES_URI`, its resource, the instructions' line, the docstring's list), `src/aicad/skills/building-mechanisms/SKILL.md` (`bearing-retention` folds into `guide-rods`; the `cables` item; the description and the "Decide first" row), `src/aicad/skills/building-mechanisms/example/parts/slide.py` (its item list), `README.md` (the guides' list), `docs/guide/claude-code.md` (the resources' list), `docs/guide/router.md` (a pointer), `docs/guide/gears.md` and `examples/gearbox/parts/gearbox.py`, `examples/slide/parts/slide.py`, `examples/stage/parts/stage.py`, `examples/plotter_axis/parts/axis.py` (each Skills paragraph: `bearing-retention`'s words under `guide-rods`, `cables` answered; `gears.md` quotes the gearbox's).
- Create: `docs/guide/cables.md`, `tests/test_w1_discovery.py`.
- Edit (pins; W1 Task 11, Decision 31: `bearing-retention` folds into `guide-rods`, `cables` joins, the list at 12): `tests/skill_blocks.py:24` and `tests/test_skills.py:45` (`building-mechanisms`' ids).
- Run also: `tests/test_skills.py`, `tests/test_r1_discovery.py`, `tests/test_mcp.py`, `tests/test_a1_discovery.py`, `tests/test_reference.py`, `tests/test_g2b_discovery.py`, `tests/test_help_discovery.py`, `tests/test_d1_discovery.py`, `tests/test_e1_discovery.py`, `tests/skills/test_r1_recipes.py`, and in `tests/test_m2c_examples.py` `test_every_doc_fragment_compiles`, `test_the_readme_and_its_guides_speak_m2`, `test_the_readmes_examples_are_the_guides`, `test_the_projects_docstrings_point_to_their_guides`; `tests/test_m2d_examples.py`.

**Interfaces:**
- *Consumes:* `cable_rules` (`cut`, `band`, `SLACK`, `CLAMP_MAX`, `FILL_MAX`, `CLEAR_FACTOR`, `CLEAR_FLOOR`, `SLACK_TYPICAL`); the catalogue (Task 2); Tasks 9's and 10's examples (the guide points to them).
- *Produces:* `aicad.parts.help.cables_text()`, `CABLE_EXAMPLE`; `aicad.mcp_server.CABLES_URI`; the `cables` topic.

- [ ] **Step 1: Write the failing tests.** `tests/test_w1_discovery.py`:

````python
"""W1's discovery (spec §8, §10.4): `aicad help cables` and its MCP resource, its numbers the code's and its worked
axis built clean; the catalogue finds cables, terminals and connectors by an agent's words; the skill, the README's
guides and the cutting page point to it."""
import contextlib
import io
from pathlib import Path

import pytest

from aicad import build
from aicad.cli import main
from aicad.help_pages import TOPICS, topic_text
from aicad.parts import cable_rules as cr
from aicad.parts.help import CABLE_EXAMPLE, cables_text

REPO = Path(__file__).parent.parent
GUIDE = REPO / "docs" / "guide"


def _cli(*argv) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert main(list(argv)) == 0
    return out.getvalue()


def _flat(text: str) -> str:
    return " ".join(text.split())


def test_help_cables_is_a_topic_after_cutting():
    names = [name for name, _, _ in TOPICS]
    assert names.index("cables") == names.index("cutting") + 1
    assert _cli("help", "cables").rstrip("\n") == cables_text() == topic_text("cables")


def test_the_pages_numbers_are_the_codes():
    """The cut's worked run (550 x 1.05 + 500 + 21 = 1098.5, cut 1100mm +51/-0), A-620's bands, the clamp's 30·d,
    the fill's 60%, the slot's clearance and the slack's 5%, each read from `cable_rules`."""
    text = _flat(cables_text())
    cut, exact = cr.cut(550, 0.05, 500, 0, 21, 0)
    assert (cut, exact) == (1100, 1098.5) and f"= {exact:g}, cut {cut:g}mm +{cr.band(cut):g}/-0" in text
    assert "+25 to 305mm, +51 to 1524mm, +102 to 3048mm, all -0" in text
    assert f"within {cr.CLAMP_MAX.value:g}·d of the bracket" in text and f"over {100 * cr.FILL_MAX.value:g}%" in text
    assert "d + max(0.1·d, 1mm)" in text and "slack=0.05" in text and "5%, on free spans only" in text
    for words in ("Cable(\"CF10_4X05C\"", "Cable(\"LEAD_23HS22\"", "yield from cables_ok(self, by=[x, y, z])",
                  "clamps=(fixed, moving)", "self.allow(\"chain-separator\"", "--format cables", "--no-checks",
                  "pipx install wireviz", "A worked axis"):
        assert words in text, words


def test_the_mcp_serves_the_page():
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import CABLES_URI, INSTRUCTIONS, create_server

    [served] = list(anyio.run(create_server().read_resource, CABLES_URI))
    assert served.content == cables_text() and CABLES_URI in INSTRUCTIONS


def test_the_pages_worked_axis_builds_clean():
    """The page's example is a module's source: its Axis builds with turns and every cables_ok rule passing (two
    cables, ten rules each; one chain, six), and no warning."""
    scope: dict = {}
    exec(compile(CABLE_EXAMPLE, "<cables help>", "exec"), scope)
    result = build(scope["Axis"]())
    names = [c.name for c in result.checks]
    assert sum(n.startswith("cables_ok(") for n in names) == 26 and any(n.startswith("turns") for n in names), names
    assert all(c.passed and c.warns is None for c in result.checks), \
        [(c.name, c.message) for c in result.checks if not c.passed or c.warns]
    assert not [d for d in result.diagnostics if d.level in ("error", "warning")]


@pytest.mark.parametrize("query, words", [
    ("cable", ("CF10_4X05C", "CF9_3X014", "LEAD_23HS22")),
    ("terminal", ("JST_XH", "FERRULE_05", "GX16")),
    ("connector", ("JST_XH", "USB_C")),  # a connector query lists both kinds (spec §8)
])
def test_the_catalogue_finds_them(query, words):
    text = _cli("catalog", query)
    for word in words:
        assert word in text, (query, word)


def test_the_skill_has_a_cables_item():
    """Decision 31: building-mechanisms keeps 12 items: bearing-retention folds into guide-rods, cables joins."""
    text = _cli("skill", "building-mechanisms")
    assert "[ ] cables: Each motor's and the spindle's cable is a Cable (aicad help cables)" in text
    assert "a junction on the carriage before the chain" in text and "yield from cables_ok(self, by=[...])" in text
    assert "[ ] bearing-retention" not in text and "Each LM8UU is held in a press pocket with a shoulder" in text


def test_the_guides_point_to_it():
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "[Cable runs](docs/guide/cables.md)" in readme
    cables = (GUIDE / "cables.md").read_text(encoding="utf-8")
    assert cables.startswith("# Cable runs\n") and "`uv run aicad help cables`" in cables
    assert "](../../examples/router/)" in cables and "--format cables" in cables
    assert "[Cable runs](cables.md)" in (GUIDE / "router.md").read_text(encoding="utf-8")
    assert "aicad help cables" in _flat(topic_text("cutting"))
````

- [ ] **Step 2: Run them to see them fail.**

Run: `uv run pytest tests/test_w1_discovery.py -q -p no:randomly`
Expected: FAIL at collection (`ImportError: cannot import name 'CABLE_EXAMPLE' from 'aicad.parts.help'`).

- [ ] **Step 3: The page.** `src/aicad/parts/help.py` (the page and its worked axis; the cutting page's chain paragraph):

````diff
diff --git a/src/aicad/parts/help.py b/src/aicad/parts/help.py
--- a/src/aicad/parts/help.py
+++ b/src/aicad/parts/help.py
@@ -1,8 +1,10 @@
 """`aicad help screws` and `aicad help cutting` (R1 spec §5): a ball-screw drive's parts and checks, and the tool tip,
-the cut and the travel a router's checks read. The numbers in the text are the parts' and the checks' own, each with
-its source (`tests/test_r1_discovery.py` holds them to the code). Pure Python."""
+the cut and the travel a router's checks read; `aicad help cables` (W1 spec §8): a cable run, its checks, its cut and
+its export. The numbers in the text are the parts' and the checks' own, each with its source
+(`tests/test_r1_discovery.py` and `tests/test_w1_discovery.py` hold them to the code). Pure Python."""
 import textwrap
 
+from aicad.parts import cable_rules as cr
 from aicad.parts import screw_data
 from aicad.parts.data import _maker_holes
 
@@ -128,7 +130,7 @@ _CUTTING = (
     "    the runs along its +x) to its bend at chain.bend(position), the bend, and its upper run back to its moving",
     "    end, `position` from mid-stroke as built. turns re-solves it at every step: the moving end goes with the",
     "    carriage, the bend at half its speed. Its lower run may rest on its tray (tray=); anything else it meets",
-    "    fails.",
+    "    fails. The cables it carries are Cables through it (via=[self.chain]): aicad help cables (W1).",
     "",
     "The stance",
     "  Foot(\"SORBOTHANE_150_70\") (6.35 to 13.6kg each), Foot(\"NEWPORT_M_SA2_FT_70\") (8 to 12kg, an M6 stud): rated",
@@ -149,6 +151,135 @@ _CUTTING = (
 )
 
 
+# W1: `aicad help cables`, its worked axis built by tests/test_w1_discovery.py
+CABLE_EXAMPLE = '''from aicad import Assembly, Box, Datum, Length, Part, mm
+from aicad.kits import mech
+from aicad.parts import FERRULE_05, JST_XH, Cable, DragChain, Nema, cables_ok
+
+H = 2 * 38 + 19.3 / 2  # IGUS_08_20_R38's moving bracket over its tray: 2·R + its link's height / 2
+
+
+class Base(Part):
+    """The frame under the axis: the chain's tray; a ferrule into the controller, 150mm behind the chain."""
+
+    process = "cnc"
+    material = "aluminium_6061"
+
+    def build(self):
+        self.body = Box(700 * mm, 300 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
+        self.terminal_frame = Datum.frame(at=(-150 * mm, 0 * mm, 30 * mm), normal="+x")
+        self.port("terminal", self.terminal_frame, hardware=FERRULE_05)
+
+
+class Carriage(Part):
+    """The moving plate; a junction (a JST XH pair) 150mm behind the chain's moving bracket, in line with it."""
+
+    process = "cnc"
+    material = "aluminium_6061"
+
+    def build(self):
+        self.body = Box(120 * mm, 80 * mm, 10 * mm).at(0 * mm, 0 * mm, 200 * mm)
+        self.join_frame = Datum.frame(at=(-150 * mm, 0 * mm, 160 * mm), normal="+x")
+        self.port("join", self.join_frame, hardware=JST_XH)
+
+
+class Axis(Assembly):
+    pos: Length = 0 * mm
+
+    def build(self):
+        self.base = Base()
+        self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm, position=self.pos, tray=self.base)
+        self.carriage = Carriage().at(self.pos, 0 * mm, (H - 160) * mm)
+        # the motor rides the carriage, its lead 100mm behind the junction and 100mm aside, leaving away from it
+        self.motor = Nema(17, lead="LEAD_17HS19").at(self.pos - 250 * mm, 128.15 * mm, (H + 34.5) * mm)
+        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=self.pos,
+                                chains=[self.chain], carried=[self.motor])
+        self.lead = Cable("LEAD_17HS19", ends=(self.motor.lead, self.carriage.join))
+        self.cable = Cable("CF10_4X05C", ends=(self.carriage.join, self.base.terminal), via=[self.chain])
+
+    def checks(self):
+        yield mech.turns(self, self.slide)
+        yield from cables_ok(self, by=[self.slide])
+'''
+
+
+def _bands() -> str:
+    """A-620's bands as the cut list gives them (`cable_rules.band`)."""
+    return ", ".join(f"+{cr.band(upto):g} to {upto:g}mm" for upto in (305.0, 1524.0, 3048.0))
+
+
+_EXAMPLE_CUT = cr.cut(550, cr.SLACK.value, 500, 0, 10 + 11, 0)  # the research's run: (1100, 1098.5)
+_CABLES = (
+    "aicad cables: cable runs (aicad.parts.Cable, cables_ok; aicad export --format cables)",
+    "",
+    "A cable is declared, not drawn: name its ends and what it runs through, in order; aicad solves its path once the",
+    "assembly is placed and at every pose a sweep moves it to, and builds its body (a child part, process none).",
+    "  self.z = Cable(\"CF10_4X05C\", ends=(self.carriage.join, self.tray.z_motor), via=[self.chain, self.frame.clip])",
+    "  ends: two frame ports (Datum.frame: a point and the way the cable runs there): it leaves ends[0] along its n and",
+    "    arrives at ends[1] against its n. A port's hardware= is the terminal there (JST_XH, FERRULE_05: aicad catalog",
+    "    terminal), its allowance in the cut; a motor's or a spindle's own lead port takes none.",
+    "  via: clips (frame ports, n the way the cable runs: aicad passes each the way that turns it less) and the",
+    "    DragChains it rides, in order from ends[0]. A port at any depth, exported level by level (aicad help",
+    "    addressing): a waypoint behind a child that does not export it is bad-cable, naming the export to add.",
+    f"  slack={cr.SLACK.value:g} ({cr.SLACK_TYPICAL.title}'s {100 * cr.SLACK.value:g}%, on free spans only), "
+    "loop= a service loop (none by",
+    "    default: no standard gives one), length= a cable already cut, current= the amps where no motor at its ends",
+    "    gives them.",
+    "  The cables (aicad catalog cable): igus chainflex CF9, CF10, CF5, CF130.UL and LAPP's FD, each with its od, its",
+    "    bend factors moving and fixed and its g/m; a stepper's stock lead (LEAD_17HS19, LEAD_23HS22: Nema(...,",
+    "    lead=)). Your own: CableSpec(name=\"MY_CABLE\", od=6*mm, cores=4, k_moving=7.5, k_fixed=4, source=\"its",
+    "    datasheet\"), or flex_rated=False for one with none (10·d, Kabelschlepp's figure).",
+    "",
+    "The path",
+    "  Each free span (between two stops) is the shortest arc-line-arc at the cable's bend radius: k_fixed·d where no",
+    "  motion moves its ends apart, k_moving·d where one does (it flexes every stroke). A span that can't turn there is",
+    "  the turn rule's error, naming the span, the pose and the room it needs. In a chain the cable is the chain's own",
+    "  length on its neutral line, at its slot in igus' layout (the heaviest at the walls). Never short: a span's",
+    "  length moves no faster than its ends while it turns the same way, so every motion sampled at 1mm with half a",
+    "  step added per motion is never under the true worst (where a span flips the way it turns, its length jumps:",
+    "  a jump narrower than a step can be missed, as can a pose too tight to turn at). Drawn taut: the slack line",
+    "  says how much a span gains at its shortest.",
+    "",
+    "Junctions: a stock lead is not chain-rated (a lead through a chain is bad-cable). End it at a port on the",
+    "carriage before the chain, shared with the chain cable's start (its terminal a JST XH pair), and run the chain",
+    "cable from there:",
+    "  self.lead = Cable(\"LEAD_23HS22\", ends=(self.motor.lead, self.carriage.join))",
+    "  self.z = Cable(\"CF10_4X05C\", ends=(self.carriage.join, self.tray.z_motor), via=[self.chain])",
+    "",
+    "Clamps: a chain clamps its cables at both brackets (igus' integrated clamp, the default). DragChain(...,",
+    f"clamps=(fixed, moving)) takes a frame port for an external clamp (within {cr.CLAMP_MAX.value:g}·d of the "
+    "bracket, else the warning",
+    "cable-clamp) or None: the moving end's removed fails, the fixed end's warns.",
+    "",
+    "The checks: yield from cables_ok(self, by=[x, y, z]), the motions that move the cables (each one listed: one",
+    "left out is refused, naming it). Every cable below the assembly and every chain carrying one, a check per rule:",
+    "  each cable: bend (the chain's R at least k_moving·d, else the smallest catalogue chain that bends at it), turn,",
+    "    rated (cable-unrated), reaches (a stock lead or length=: else a junction nearer the motor and an extension),",
+    "    strain (cable-clamp), length (the cut, below), slack, current (a terminal's rating: cable-current), resistance",
+    "    (IEC 60228's class 5, unchecked) and life (igus' guaranteed strokes at the k used).",
+    f"  each chain: slot (d + max({cr.CLEAR_FACTOR.value:g}·d, {cr.CLEAR_FLOOR.value:g}mm) at most its inner "
+    "height), width (chain-separator when",
+    "    its separator's thickness is unpublished: the bound it passes up to; DragChain(..., separator=)), stack (no",
+    f"    second row), fill (chain-fill over {100 * cr.FILL_MAX.value:g}% a compartment), narrow (chain-narrow), mass.",
+    "  A warning is allowed by its code: self.allow(\"chain-separator\", reason=\"...\").",
+    "",
+    "The cut: L_cut = ceil10(L_free,max·(1 + s) + L_chain + bracket to clamp + the ends' allowances + loops), never",
+    f"rounded down, with IPC/WHMA-A-620's band ({_bands()}, all -0). The research's run:",
+    f"550 x {1 + cr.SLACK.value:g} + 500 + 21 = {_EXAMPLE_CUT[1]:g}, cut {_EXAMPLE_CUT[0]:g}mm "
+    f"+{cr.band(_EXAMPLE_CUT[0]):g}/-0. A stock lead is not cut: its reaches line compares",
+    "its run with its length.",
+    "",
+    "The export: aicad export parts/machine.py --format cables writes out/cables/<root>.cuts.tsv (a row per cable",
+    "with each term and its provenance, the clamp marks from end a, the metres to buy, each chain's layout) and",
+    "<root>.harness.yml (a WireViz harness; aicad runs wireviz on it when it is on PATH: pipx install wireviz). It",
+    "reads cables_ok's records, so a failing cables_ok writes nothing. --no-checks skips the checks for stl, 3mf and",
+    "step (a large model's checks are most of its build).",
+    "",
+    "A worked axis (aicad builds it in its tests):",
+    *("  " + line if line else "" for line in CABLE_EXAMPLE.splitlines()),
+)
+
+
 def screws_text() -> str:
     """`aicad help screws` (no trailing newline)."""
     return "\n".join(_SCREWS)
@@ -157,3 +288,8 @@ def screws_text() -> str:
 def cutting_text() -> str:
     """`aicad help cutting` (no trailing newline)."""
     return "\n".join(_CUTTING)
+
+
+def cables_text() -> str:
+    """`aicad help cables` (W1; no trailing newline)."""
+    return "\n".join(_CABLES)
````

- [ ] **Step 4: The topic and the MCP resource.**

````diff
diff --git a/src/aicad/help_pages.py b/src/aicad/help_pages.py
--- a/src/aicad/help_pages.py
+++ b/src/aicad/help_pages.py
@@ -306,6 +306,8 @@ TOPICS = (
      "ball and lead screw drives: BallScrew, BallNut, EndSupport, mech.BallScrewPair, drives' speed, thrust, holding"),
     ("cutting", "aicad.parts.help:cutting_text",
      "a router's tip and cut: Spindle, EndMill, cutting_force, turns(allow=), covers, chains, feet_ok, extrusions"),
+    ("cables", "aicad.parts.help:cables_text",
+     "cable runs: Cable, junctions, clamps, cables_ok, the cut list and the WireViz harness (W1)"),
     ("holes", "aicad.hole:holes_text", "the hole vocabulary: specs, the process rule, checks and refusals"),
     ("layout", "aicad.layout_help:layout_text",
      "Stack, xyz, what measures and checks take, and a part's print direction"),
````

````diff
diff --git a/src/aicad/mcp_server.py b/src/aicad/mcp_server.py
--- a/src/aicad/mcp_server.py
+++ b/src/aicad/mcp_server.py
@@ -67,7 +67,8 @@ features`, `aicad://reference/frames` that of `aicad help frames`
 help lints` (`aicad.lints`, M2d), `aicad://reference/gears` that of
 `aicad help gears` (`aicad.kits.mech.gears_text`, G1), `aicad://reference/belts` that of `aicad help belts`
 (`aicad.kits.mech.belts_text`, G2b), `aicad://reference/screws` and `/cutting` those of `aicad help screws` and
-`cutting` (`aicad.parts.help`, R1), `aicad://reference/holes` that of
+`cutting` (`aicad.parts.help`, R1), `aicad://reference/cables` that of `aicad help cables` (`aicad.parts.help`, W1),
+`aicad://reference/holes` that of
 `aicad help holes` (`aicad.hole.holes_text`, M6a), `aicad://reference/layout` that of
 `aicad help layout` (`aicad.layout_help.layout_text`, L1), `aicad://reference/threads` that of
 `aicad help threads` (`aicad.thread.threads_text`, G2a), `aicad://reference/fdm` that of `aicad help fdm`
@@ -136,7 +137,7 @@ from aicad.thread import threads_text
 from aicad.help_pages import addressing_text, api_text, help_index_text, materials_text, project_text
 from aicad.kits.fdm import fdm_text
 from aicad.structure import structure_text
-from aicad.parts.help import cutting_text, screws_text
+from aicad.parts.help import cables_text, cutting_text, screws_text
 from aicad.compare import sheet_text as compare_sheet_text
 from aicad.cards import CardError
 from aicad.replies import (build_status, build_summary, card_index_text, card_text, cards_lines, catalog_text,
@@ -175,6 +176,8 @@ aicad://reference/belts: mech.Belt, belt_ok, hole.belt_clamp, drives, sag and li
 For a ball-screw drive (an SFU on BK/BF supports, a NEMA 23 by model and supply), aicad://reference/screws:
 mech.BallScrewPair and drives' speed, thrust and holding. For a router's spindle, cutter, cut, travel and feet,
 aicad://reference/cutting: cutting_force (state the force you design to), turns(allow=), covers, feet_ok.
+For the cables (a motor's or a spindle's to its controller, through a drag chain), aicad://reference/cables: Cable,
+junctions before the chain, yield from cables_ok(self, by=[...]), aicad export --format cables.
 For a screw, insert, shaft or panel-part hole, aicad://reference/holes is the vocabulary: hole.clearance(M3) and
 the rest.
 For heights, offsets and measures, aicad://reference/layout: Stack, xyz, measuring a feature, gap() to a datum.
@@ -792,6 +795,7 @@ MATERIALS_URI = "aicad://reference/materials"  # aicad help materials (D1)
 BELTS_URI = "aicad://reference/belts"  # aicad help belts (G2b)
 SCREWS_URI = "aicad://reference/screws"  # aicad help screws (R1)
 CUTTING_URI = "aicad://reference/cutting"  # aicad help cutting (R1)
+CABLES_URI = "aicad://reference/cables"  # aicad help cables (W1)
 FDM_URI = "aicad://reference/fdm"  # aicad help fdm (E1)
 STRUCTURE_URI = "aicad://reference/structure"  # aicad help structure (E1)
 PROJECT_URI = "aicad://reference/project"  # aicad help project
@@ -945,6 +949,9 @@ def create_server(tools: AicadTools | None = None) -> MCPServer:
     server.resource(CUTTING_URI, name="cutting", mime_type="text/plain",
                     description="a router's tip and cut: Spindle, EndMill, cutting_force, turns(allow=), covers, "
                                 "drag chains, feet_ok (the text of aicad help cutting)")(cutting_text)
+    server.resource(CABLES_URI, name="cables", mime_type="text/plain",
+                    description="cable runs: Cable, junctions, clamps, cables_ok's rules, the cut and its WireViz "
+                                "harness (the text of aicad help cables)")(cables_text)
     server.resource(FDM_URI, name="fdm", mime_type="text/plain",
                     description="FDM printing: print direction, fdm.split and its seams, the across-layer rule (the "
                                 "text of aicad help fdm)")(fdm_text)
````

- [ ] **Step 5: The skill.** `SKILL.md` and its example, and the two id lists:

````diff
diff --git a/src/aicad/skills/building-mechanisms/SKILL.md b/src/aicad/skills/building-mechanisms/SKILL.md
--- a/src/aicad/skills/building-mechanisms/SKILL.md
+++ b/src/aicad/skills/building-mechanisms/SKILL.md
@@ -1,6 +1,6 @@
 ---
 name: building-mechanisms
-description: Use when a design moves (a carriage on rods or a rail, a lead or ball screw, a motor driving a shaft, a stage, a slide, a belt drive (GT2 pulleys, a belt clamped at a carriage, a tensioner), a servo pen lift, a plotter's axis, a CNC router's axes, its spindle and cutter) or takes bought-in motion parts (a stepper, a coupler, LM8UU bearings, rods, a flange nut, a ball screw and its BK/BF supports, MGN rails, 608s, pulleys, idlers, a servo, a spindle, a drag chain, rated feet): place the bought-in parts from aicad.parts, declare a belt with mech.Belt and prove it with belt_ok, size the motor with drives, prove the stroke with mech.Slide or a Train, and every screw's reach.
+description: Use when a design moves (a carriage on rods or a rail, a lead or ball screw, a motor driving a shaft, a stage, a slide, a belt drive (GT2 pulleys, a belt clamped at a carriage, a tensioner), a servo pen lift, a plotter's axis, a CNC router's axes, its spindle and cutter) or takes bought-in motion parts (a stepper, a coupler, LM8UU bearings, rods, a flange nut, a ball screw and its BK/BF supports, MGN rails, 608s, pulleys, idlers, a servo, a spindle, a drag chain, its cables, rated feet): place the bought-in parts from aicad.parts, declare a belt with mech.Belt and prove it with belt_ok, size the motor with drives, prove the stroke with mech.Slide or a Train, route the cables with Cable and cables_ok, and every screw's reach.
 ---
 
 # Building mechanisms
@@ -14,8 +14,7 @@ the motion over its whole stroke, and that every screw can be reached once the p
 ## Check
 
 - [ ] bought-in: Every bought-in part is an aicad.parts part (or its spec), placed by its ports; no bought-in size is typed from memory (aicad catalog lm8uu); a typical value (a coupler, a T8 nut) is labelled so in the docstring; a parameter no maker publishes (a spindle's nose=) is measured, and says so.
-- [ ] guide-rods: Two parallel rods: one fixed, pressed (or clamped) at one end, its other end and the other rod in slide bores (floating), so the pair never binds; no rod pressed or clamped at both ends.
-- [ ] bearing-retention: Each LM8UU is held: a press pocket with a shoulder (hole.bore(LM8UU, fit="press", shoulder=True)), two from either end with a lip between; its under-seat check passes.
+- [ ] guide-rods: Two parallel rods: one fixed, pressed (or clamped) at one end, its other end and the other rod in slide bores (floating), so the pair never binds; no rod pressed or clamped at both ends. Each LM8UU is held in a press pocket with a shoulder (hole.bore(LM8UU, fit="press", shoulder=True)), two from either end with a lip between; its under-seat check passes.
 - [ ] lead-screw: The lead screw is fixed at one end only (the motor's coupler), its other end free or in a loose guide; the nut floats or the coupler is flexible.
 - [ ] motor-mount: The motor's plate follows the nema_motor card (self.follows); its screws pass screw_fits into the motor's threads (into=self.motor.screw_holes: at most their 4.5mm); the plate is PETG or ABS, never PLA.
 - [ ] stroke: The stroke is proved over its whole range: mech.turns(self, slide), or mech.turns(self, train) with the lead screw driving the Slide (over=stroke when it drives the nut), the carried parts with it: everything that rides on the carriage (bearings, the nut, a clamped tool) is in carried=, since only the Slide's part and carried= move; range= and at= are on one scale you choose, at= where the part is built on it (not offsets from its placement); no parameter-sweep builds. Two axes of one design are one sub-assembly class exporting its motion (self.port("travel", slide)), placed twice and swept from the machine: mech.turns(self, [self.x.travel, self.y.travel]); a router's three with its cutter allowed into the spoilboard, mech.turns(self, [x, y, z], allow=[(cutter, spoilboard, 2*mm)]), and its area by mech.covers(cutter.tip, area, by=[x, y, z]) (every slide that moves the tip, Z included).
@@ -25,6 +24,7 @@ the motion over its whole stroke, and that every screw can be reached once the p
 - [ ] belt: An open belt clamped at the carriage (mech.Belt(..., ends=(clamp_a, clamp_b)), hole.belt_clamp()), its wraps from aicad.parts (Pulley, Idler, or a stack of F695s on its back), belt_ok(belt, slide=...) passing; its tensioner a Slide on its idler (tensioner=), locked by a screw (never a free spring on an axis that reverses), its range at least belt_ok's travel (2mm + stretch + installation slack); a closed loop only between shafts, its stock length reached.
 - [ ] drive-sizing: Each motor passes mech.drives(motor, train, accel=, speed=) with no inertia-ratio warning, or the docstring says why (a closed-loop driver); each guide rod passes mech.sag; no mass typed as a constant (mass(part) reads it). A NEMA 23 states its supply (supply=48); a ball screw is a mech.BallScrewPair with its supports and coupler, its speed, thrust and holding results pass with no stall-thrust or backdrives warning (a vertical axis held by a brake or counter=); a cutting force is stated (force=), from cutting_force, never assumed.
 - [ ] pen-lift: A servo lifts the pen and gravity lowers it: mech.Swing on the horn plus mech.Follower on the sleeve, turns over the swing (the lift's travel in its message), mech.lifts passing with no servo-preload warning.
+- [ ] cables: Each motor's and the spindle's cable is a Cable (aicad help cables), the cable chosen first and the chain by bend's message; a stock lead ends at a junction on the carriage before the chain (a port both cables share, hardware=JST_XH), never in it; each clip's n points the way the cable runs; yield from cables_ok(self, by=[...]) passes, every motion that moves an end, a clip or a chain listed; aicad export --format cables writes the cut list and the harness.
 
 ## Steps
 
@@ -60,6 +60,7 @@ the motion over its whole stroke, and that every screw can be reached once the p
 | a nut held in a printed part | `hole.nut_trap(M3)`, `screw_fits(..., into=<the trap>)` |
 | a belt axis | `Pulley(20)` on the motor, `Idler(20)`, `mech.Belt([...], ends=...)`, `hole.belt_clamp()` on the carriage |
 | a pen lift | `Servo("SG90")`, `ServoHorn`, `mech.Swing` + `mech.Follower`, `mech.lifts` |
+| a cable to the controller | `Cable("CF10_4X05C", ends=(junction, terminal), via=[self.chain, clip])`, the motor's stock lead a `Cable` to the junction, `yield from cables_ok(self, by=[...])` (aicad help cables) |
 | a rod or a motor lying down | `.at(x, y, z, axis="+y")` |
 
 ## Sounds like
````

````diff
diff --git a/src/aicad/skills/building-mechanisms/example/parts/slide.py b/src/aicad/skills/building-mechanisms/example/parts/slide.py
--- a/src/aicad/skills/building-mechanisms/example/parts/slide.py
+++ b/src/aicad/skills/building-mechanisms/example/parts/slide.py
@@ -11,9 +11,9 @@ building-mechanisms:
 - bought-in: the rods, the LM8UU, the Tr8x2 screw and the T8 nut are aicad.parts parts (Rod, LinearBearing,
   LeadScrew, FlangeNut), their sizes from aicad catalog; the T8 nut's are vendor-typical.
 - guide-rods: the left rod pressed into the base (fixed: hole.bore(8 * mm, fit="press")), the right one in slide
-  bores (floating: hole.bore(8 * mm, fit="slide")), the top's bores both sliding, so the pair never binds.
-- bearing-retention: each LM8UU pressed into its pocket from the top against a 4mm lip at the bottom
-  (hole.bore(LM8UU, fit="press", shoulder=True)); its under-seat check passes.
+  bores (floating: hole.bore(8 * mm, fit="slide")), the top's bores both sliding, so the pair never binds; each
+  LM8UU pressed into its pocket from the top against a 4mm lip at the bottom (hole.bore(LM8UU, fit="press",
+  shoulder=True)), its under-seat check passing.
 - lead-screw: the screw stands free of the base (its lower end 4mm above it) and runs up through the top's clearance
   hole to the motor's coupler above it (the motor and coupler left out): fixed at that end only.
 - motor-mount: not applicable: the motor is left out.
@@ -23,6 +23,7 @@ building-mechanisms:
   screws it drives in place).
 - nut-traps: not applicable: the nut's screws form their own thread in pilots.
 - load-path: the T8 nut's flange is under the carriage, its body up through it: the carriage bears on the flange.
+- cables: not applicable: the motor is left out.
 Printing: each plate and the carriage flat on the bed, their holes upright, so none needs a pointed top; the
 carriage's pockets open upward, their lips on the bed."""
 from aicad import (M3, Assembly, Box, Datum, Holes, Part, Pose, hole, joint, min_wall, mm, no_interference,
````

````diff
diff --git a/tests/skill_blocks.py b/tests/skill_blocks.py
--- a/tests/skill_blocks.py
+++ b/tests/skill_blocks.py
@@ -21,9 +21,10 @@ IDS = {
     "machining-parts": ["stock", "setups", "inside-corners", "pocket-depth", "walls", "holes", "heads", "tolerances",
                         "edges", "turned", "standard"],
     # D1 Task 9
-    "building-mechanisms": ["bought-in", "guide-rods", "bearing-retention", "lead-screw", "motor-mount", "stroke",
+    "building-mechanisms": ["bought-in", "guide-rods", "lead-screw", "motor-mount", "stroke",
                             "reach", "nut-traps", "load-path",
-                            "belt", "drive-sizing", "pen-lift"],  # G2b Task 11: the tensioner in belt (at most 12)
+                            "belt", "drive-sizing", "pen-lift",  # G2b Task 11: the tensioner in belt (at most 12)
+                            "cables"],  # W1 Task 11: bearing-retention in guide-rods, the cables their own
 }
 
 FDM = ("designing-for-fdm", "process fdm")  # M2d Task 9: every fdm build
````

````diff
diff --git a/tests/test_skills.py b/tests/test_skills.py
--- a/tests/test_skills.py
+++ b/tests/test_skills.py
@@ -42,9 +42,10 @@ CHECK_IDS = {
     "machining-parts": ["stock", "setups", "inside-corners", "pocket-depth", "walls", "holes", "heads", "tolerances",
                         "edges", "turned", "standard"],
     # D1 Task 9
-    "building-mechanisms": ["bought-in", "guide-rods", "bearing-retention", "lead-screw", "motor-mount", "stroke",
+    "building-mechanisms": ["bought-in", "guide-rods", "lead-screw", "motor-mount", "stroke",
                             "reach", "nut-traps", "load-path",
-                            "belt", "drive-sizing", "pen-lift"],  # G2b Task 11: the tensioner in belt (at most 12)
+                            "belt", "drive-sizing", "pen-lift",  # G2b Task 11: the tensioner in belt (at most 12)
+                            "cables"],  # W1 Task 11: bearing-retention in guide-rods, the cables their own
     "working-to-a-standard": ["named", "constants", "every-dimension", "type", "mating-side", "pattern", "measured",
                               "thin-feature"],
 }
````

- [ ] **Step 6: The guides and the examples' Skills paragraphs.** `docs/guide/cables.md`:

````markdown
# Cable runs

A machine's cables, from each motor and the spindle to the controller, through its drag chains: declared as parts, routed by aicad at every pose, checked against the cable makers' and chain makers' rules, cut to length and drawn as a harness. The full reference is `uv run aicad help cables`. [Back to the README](../../README.md#documentation)

A cable is a `Cable`: its spec (`aicad catalog cable`: igus chainflex and LAPP's flexible cables, each value sourced, and the steppers' stock leads), its two ends and what it runs through, in order. Its ends and clips are frame ports (`Datum.frame`), each pointing the way the cable runs; a port's `hardware=` is the terminal there (`aicad catalog terminal`: JST XH and PH, Micro-Fit, a GX16 plug, ferrules). aicad lays each free span between two stops as the shortest arc and line at the cable's bend radius, and the section in a chain on the chain's neutral line, at the cable's place in igus' layout. A sweep (`mech.turns`) re-solves the cables at every step, so a cable that would snag on a moving part fails there.

```python fragment
from aicad.parts import Cable, cables_ok

class Router(Assembly):
    def build(self):
        ...  # the axes, the chain on X (self.x.chain), the controller's tray with its terminals
        # a stock lead is not chain-rated: it ends at a junction on X's plate, a chain cable runs on from there
        self.z_lead = Cable("LEAD_23HS22", ends=(self.x.z_motor.lead, self.x.post.z_join))
        self.z_cable = Cable("CF10_4X05C", ends=(self.x.post.z_join, self.tray.z_motor),
                             via=[self.x.chain, self.left.z_top, self.left.z_low])

    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        yield from cables_ok(self, by=[x, y, z])
```

`cables_ok` is one call for every cable below the assembly and every chain that carries one, a check per rule: the chain's bend radius against each cable's, each free span's turn at the cable's radius at every pose, a stock lead's reach, the strain relief, the cut length, the slack, each terminal's current rating, the loop resistance and the guaranteed life; and per chain, each cable's slot, the width with its separators, the fill and the chain's mass. A failing rule names its fix: the next catalogue chain that bends tight enough, the junction to add, the room a turn needs. `uv run aicad export parts/router.py --format cables` writes the cut list (`out/cables/router.cuts.tsv`: each cable's terms with their sources, its IPC/WHMA-A-620 band, its clamp marks, the metres to buy) and a [WireViz](https://github.com/wireviz/WireViz) harness (`router.harness.yml`), which `wireviz` draws when it is installed. [examples/router/](../../examples/router/) routes Z's motor and the spindle through X's chain; [examples/plotter/](../../examples/plotter/) its two motors and its pen-lift servo to its board.
````

````diff
diff --git a/README.md b/README.md
--- a/README.md
+++ b/README.md
@@ -130,6 +130,7 @@ Each is an aicad project built clean in CI; [The examples](docs/guide/examples.m
 - [Belts and drives](docs/guide/belts-and-drives.md): GT2 belts, sizing the motor, rod sag, a servo pen lift.
 - [Frame strength](docs/guide/frame-strength.md): `holds()`, a printed frame's loads as a frame of beams; `fdm.split`.
 - [Ball screws and a router](docs/guide/router.md): ball-screw axes, spindles, the cut force, the working area, feet.
+- [Cable runs](docs/guide/cables.md): a machine's cables through its drag chains, checked, cut to length and drawn as a harness.
 - [Skills](docs/guide/skills.md): the skills, the Check items a build lists, and reading them from the CLI and over MCP.
 - [The CLI](docs/guide/cli.md): every command and the options they share; the spec cards.
 - [Use with Claude Code](docs/guide/claude-code.md): the plugin, the MCP server, its tools, resources and prompts.
````

````diff
diff --git a/docs/guide/claude-code.md b/docs/guide/claude-code.md
--- a/docs/guide/claude-code.md
+++ b/docs/guide/claude-code.md
@@ -28,4 +28,4 @@ Run this from your CAD project, or pass `root` to the tools. The server finds th
 }
 ```
 
-The server has one tool per CLI command (`build`, `inspect`, `measure`, `query`, `render`, `export`, `catalog`, `test`, `compare`). Each tool returns the CLI's text form and its JSON as structured content, and `render` also returns PNG images; `compare` builds two or more options of a design side by side (`aicad compare`). Its resources are `aicad://reference` (`aicad help`, the topics' index), `aicad://reference/features` (`aicad help features`), `aicad://reference/frames` (`aicad help frames`), `aicad://reference/lints` (`aicad help lints`), `aicad://reference/layout` (`aicad help layout`), `aicad://reference/gears` (`aicad help gears`), `aicad://reference/belts` (`aicad help belts`), `aicad://reference/screws` (`aicad help screws`), `aicad://reference/cutting` (`aicad help cutting`), `aicad://reference/holes` (`aicad help holes`), `aicad://reference/threads` (`aicad help threads`), `aicad://reference/fdm` (`aicad help fdm`), `aicad://reference/structure` (`aicad help structure`), `aicad://reference/addressing` (`aicad help addressing`), `aicad://reference/api` (`aicad help api`), `aicad://reference/materials` (`aicad help materials`), `aicad://reference/project` (`aicad help project`), `aicad://skills` (`aicad skill`), `aicad://skills/<name>` (`aicad skill NAME`), `aicad://skills/<name>/resources/<file>` (`aicad skill NAME FILE`), `aicad://skills/<name>/example` (`aicad skill NAME --example`), `aicad://cards` (`aicad card`) and `aicad://cards/<name>` (`aicad card NAME`), and the deprecated `aicad://guides` (`aicad guide`) and `aicad://guides/<name>` (`aicad guide NAME`); its prompts are `design` and `review-structure`.
+The server has one tool per CLI command (`build`, `inspect`, `measure`, `query`, `render`, `export`, `catalog`, `test`, `compare`). Each tool returns the CLI's text form and its JSON as structured content, and `render` also returns PNG images; `compare` builds two or more options of a design side by side (`aicad compare`). Its resources are `aicad://reference` (`aicad help`, the topics' index), `aicad://reference/features` (`aicad help features`), `aicad://reference/frames` (`aicad help frames`), `aicad://reference/lints` (`aicad help lints`), `aicad://reference/layout` (`aicad help layout`), `aicad://reference/gears` (`aicad help gears`), `aicad://reference/belts` (`aicad help belts`), `aicad://reference/screws` (`aicad help screws`), `aicad://reference/cutting` (`aicad help cutting`), `aicad://reference/cables` (`aicad help cables`), `aicad://reference/holes` (`aicad help holes`), `aicad://reference/threads` (`aicad help threads`), `aicad://reference/fdm` (`aicad help fdm`), `aicad://reference/structure` (`aicad help structure`), `aicad://reference/addressing` (`aicad help addressing`), `aicad://reference/api` (`aicad help api`), `aicad://reference/materials` (`aicad help materials`), `aicad://reference/project` (`aicad help project`), `aicad://skills` (`aicad skill`), `aicad://skills/<name>` (`aicad skill NAME`), `aicad://skills/<name>/resources/<file>` (`aicad skill NAME FILE`), `aicad://skills/<name>/example` (`aicad skill NAME --example`), `aicad://cards` (`aicad card`) and `aicad://cards/<name>` (`aicad card NAME`), and the deprecated `aicad://guides` (`aicad guide`) and `aicad://guides/<name>` (`aicad guide NAME`); its prompts are `design` and `review-structure`.
````

````diff
diff --git a/docs/guide/router.md b/docs/guide/router.md
--- a/docs/guide/router.md
+++ b/docs/guide/router.md
@@ -31,4 +31,4 @@ class Axis(Assembly):
         yield mech.drives(self.motor, slide, via=pair, accel=1000*mm/s**2, speed=100*mm/s, supply=48, force=30*N)
 ```
 
-`building-mechanisms`' recipe "A router's ball-screw axis" builds this axis whole. [examples/router/](../../examples/router/) is a desktop router built from one such axis placed three times: 300 x 300 x 80mm of travel, 48.3kg on five rated feet, its 156 checks passing in about 65s cold.
+`building-mechanisms`' recipe "A router's ball-screw axis" builds this axis whole. Its motor's and spindle's cables run through the drag chain to the controller: [Cable runs](cables.md). [examples/router/](../../examples/router/) is a desktop router built from one such axis placed three times: 300 x 300 x 80mm of travel, 48.3kg on five rated feet, its 156 checks passing in about 65s cold.
````

````diff
diff --git a/docs/guide/gears.md b/docs/guide/gears.md
--- a/docs/guide/gears.md
+++ b/docs/guide/gears.md
@@ -26,9 +26,9 @@ Printing: each gear flat on its face (its axis along Z, the teeth along the laye
 its pins up. No bed chamfer on the gears: at module 1mm a 0.4mm chamfer would take most of a tooth's top land (0.48mm
 at the smallest) at the first layer; tune the first layer, or raise [fits] gear_backlash if the bottom layer binds.
 building-mechanisms: bought-in (the 5mm D-shaft, modelled here: aicad.parts has no D-shaft; its flat typical);
-stroke (mech.turns over the carrier's turn, every gear at its pose); n/a: guide-rods, bearing-retention,
-lead-screw, motor-mount, reach, nut-traps and load-path (no rods, linear bearings, lead screw, motor plate, screws,
-nuts or hung load here)."""
+stroke (mech.turns over the carrier's turn, every gear at its pose); n/a: guide-rods, lead-screw, motor-mount,
+reach, nut-traps, load-path and cables (no rods, linear bearings, lead screw, motor plate, screws, nuts, hung load or
+cable here)."""
 from aicad import Angle, Assembly, Extrude, Part, Sketch, deg, fit, mm, no_interference
 from aicad.kits import mech
 
````

````diff
diff --git a/examples/gearbox/parts/gearbox.py b/examples/gearbox/parts/gearbox.py
--- a/examples/gearbox/parts/gearbox.py
+++ b/examples/gearbox/parts/gearbox.py
@@ -13,9 +13,9 @@ Printing: each gear flat on its face (its axis along Z, the teeth along the laye
 its pins up. No bed chamfer on the gears: at module 1mm a 0.4mm chamfer would take most of a tooth's top land (0.48mm
 at the smallest) at the first layer; tune the first layer, or raise [fits] gear_backlash if the bottom layer binds.
 building-mechanisms: bought-in (the 5mm D-shaft, modelled here: aicad.parts has no D-shaft; its flat typical);
-stroke (mech.turns over the carrier's turn, every gear at its pose); n/a: guide-rods, bearing-retention,
-lead-screw, motor-mount, reach, nut-traps and load-path (no rods, linear bearings, lead screw, motor plate, screws,
-nuts or hung load here)."""
+stroke (mech.turns over the carrier's turn, every gear at its pose); n/a: guide-rods, lead-screw, motor-mount,
+reach, nut-traps, load-path and cables (no rods, linear bearings, lead screw, motor plate, screws, nuts, hung load or
+cable here)."""
 from aicad import Angle, Assembly, Extrude, Part, Sketch, deg, fit, mm, no_interference
 from aicad.kits import mech
 
````

````diff
diff --git a/examples/slide/parts/slide.py b/examples/slide/parts/slide.py
--- a/examples/slide/parts/slide.py
+++ b/examples/slide/parts/slide.py
@@ -22,9 +22,9 @@ Printing: the wheel and the pinion flat; the rack on its side; the worm on its e
 the carriage on its face, its tapped hole vertical; the thumb screw knob down, its thread vertical.
 building-mechanisms: stroke (mech.turns(self, train) over the whole 80mm stroke, the carriage carried past the rail
 and the wheel); bought-in (the stepper is left out: its 5mm D-shaft only, typical, not an aicad.parts Nema); n/a:
-guide-rods (one fixed rail, no rods), bearing-retention (no linear bearings), lead-screw (a rack and pinion),
-motor-mount (the motor is left out), reach (the only screw is the M10 thumb screw, turned by its knob), nut-traps
-(the clamp's thread is tapped in the carriage) and load-path (nothing hangs from a screw)."""
+guide-rods (one fixed rail, no rods or linear bearings), lead-screw (a rack and pinion), motor-mount (the motor is
+left out), reach (the only screw is the M10 thumb screw, turned by its knob), nut-traps (the clamp's thread is tapped
+in the carriage), load-path (nothing hangs from a screw) and cables (the motor is left out)."""
 from aicad import (Assembly, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch, Thread, deg, fit, hole, joint,
                    mm, no_interference, thread, threads_mate)
 from aicad.kits import mech
````

````diff
diff --git a/examples/stage/parts/stage.py b/examples/stage/parts/stage.py
--- a/examples/stage/parts/stage.py
+++ b/examples/stage/parts/stage.py
@@ -14,14 +14,14 @@ Printing: the frame on its foot, the motor plate motor face down, the carriage u
 its pilots' roofs short bridges, allowed on those features), the base plate flat: every hole upright.
 
 building-mechanisms: bought-in (aicad.parts throughout; the coupler and the T8 nut are vendor-typical); guide-rods
-(the left rod pressed, the right sliding); bearing-retention (shouldered pockets, under seat 4mm); lead-screw (fixed
+(the left rod pressed, the right sliding; the bearings in shouldered pockets, under seat 4mm); lead-screw (fixed
 at the coupler only, its free end in a loose guide); motor-mount (the nema_motor card, M3x8 into 4.5mm threads,
 PETG); stroke (the screw drives a mech.Slide: turns over its 70mm range); reach (the foot, spine and motor screws
 and the coupler's set screws, turned to the front, clear of the rods and the spine; the motor's screws come up from
 below, reached with the carriage lowered, at=slide.to(0): raised, the carriage blocks them; the nut's four M3 are
 driven at the bench, before the lead screw goes through the nut: in place the screw and the foot block the key);
 nut-traps (the base plate's, top-loaded, opening away from the bed); load-path (the nut's flange under the
-carriage)."""
+carriage); cables (none modelled: the stage stands alone, its motor's lead to a driver beside it)."""
 from aicad import (M3, Assembly, Box, Holes, Length, Part, Pose, deg, hole, joint, mm, no_interference, reach,
                    screw_fits)
 from aicad.kits import mech
````

````diff
diff --git a/examples/plotter_axis/parts/axis.py b/examples/plotter_axis/parts/axis.py
--- a/examples/plotter_axis/parts/axis.py
+++ b/examples/plotter_axis/parts/axis.py
@@ -30,8 +30,8 @@ the bridge's plate).
 building-mechanisms: bought-in (aicad.parts throughout: Nema, Pulley, Idler, Rod, LinearBearing, Servo, ServoHorn,
 Foot; the horn's sizes and the pen are assumed, labelled so; the servo's pocket takes the tabs' 15.9 to 17mm
 spread, the tabs bearing on its face: on a 15.9mm servo the horn sits 1.1mm further in, its arm still under the
-collar); guide-rods (the front rod pressed in the left end block, the rest in slide bores: one fixed, one floating);
-bearing-retention (shouldered press pockets, two from either end of each rod's bore; under seat 12mm); lead-screw
+collar); guide-rods (the front rod pressed in the left end block, the rest in slide bores: one fixed, one floating;
+the bearings in shouldered press pockets, two from either end of each rod's bore, under seat 12mm); lead-screw
 (none: a belt axis); motor-mount (the nema_motor card: the pilot through the bridge's 5mm plate, four M3x8 through
 it, 3mm into the motor's 4.5mm threads; ASA); stroke (mech.Slide over -60 to 60mm, the bearings, the servo, the
 horn, the sleeve and the pen carried, the rods riding: turns re-solves the belt at every step); reach (the motor's
@@ -50,7 +50,7 @@ M3x25 pull screw, its 12mm of range taking up 24mm of belt against belt_ok's 7.6
 needed at 300rpm against 331 available, inertia ratio 1.8, no warning; sag 0.00708mm on each rod; every mass read
 from the parts, none typed); pen-lift (mech.Swing on the horn over 0 to 30deg, mech.Follower on the sleeve: the pen
 rises 4.82mm and rests just over the paper at 0deg, clear of the horn, so lifts passes with no servo-preload
-warning)."""
+warning); cables (none modelled: one axis alone; examples/plotter routes the machine's)."""
 import math
 
 from aicad import (M2, M3, Angle, Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, Part, Pose, Sketch, deg,
````

  (`examples/plotter`'s paragraph is Task 10's.)

- [ ] **Step 7: Run the tests.**

Run: `uv run pytest tests/test_w1_discovery.py -q -p no:randomly`
Expected: 9 passed (about 2s).

Run: `uv run pytest tests/test_skills.py tests/test_r1_discovery.py tests/test_mcp.py tests/test_a1_discovery.py tests/test_reference.py tests/test_g2b_discovery.py tests/test_help_discovery.py tests/test_d1_discovery.py tests/test_e1_discovery.py tests/skills/test_r1_recipes.py tests/test_m2d_examples.py -q -p no:randomly`
Expected: all pass (about 40s).

Run: `uv run pytest "tests/test_m2c_examples.py::test_every_doc_fragment_compiles" "tests/test_m2c_examples.py::test_the_readme_and_its_guides_speak_m2" "tests/test_m2c_examples.py::test_the_readmes_examples_are_the_guides" "tests/test_m2c_examples.py::test_the_projects_docstrings_point_to_their_guides" -q -p no:randomly`
Expected: all pass.

- [ ] **Step 8: Commit.**

```bash
git add src/aicad/parts/help.py src/aicad/help_pages.py src/aicad/mcp_server.py \
  src/aicad/skills/building-mechanisms/SKILL.md src/aicad/skills/building-mechanisms/example/parts/slide.py \
  README.md docs/guide/cables.md docs/guide/claude-code.md docs/guide/router.md docs/guide/gears.md \
  examples/gearbox/parts/gearbox.py examples/slide/parts/slide.py examples/stage/parts/stage.py \
  examples/plotter_axis/parts/axis.py tests/skill_blocks.py tests/test_skills.py tests/test_w1_discovery.py
git commit -m "W1 Task 11: aicad help cables and its MCP resource, its worked axis built clean; the building-mechanisms cables item; the cable runs guide

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

### Task 12: The after-probe, the final review, the suite and the close (controller-run)

No implementer: the controller runs it, as R1's Task 13.

1. **Merge master into `w1`** if it moved while W1 ran (other agents work in this checkout: the README restructure merged at `09de6b39` before W1 began; anything since). Resolve, then run Tasks 9 to 11's test files.
2. **The FUZZ run before the merge** (spec §10.2): `uv run pytest tests/parts/test_fuzz_w1_path.py tests/parts/test_fuzz_w1_rules.py tests/mech/test_fuzz_w1_body.py -q -p no:randomly --hypothesis-profile=fuzz` (about 2 minutes; Measured 12). A falsifying example is a bug: fix it with a regression test before going on.
3. **The full suite, once** (about 35 minutes; nothing else running: `pgrep -fl python` first): `uv run pytest -q -p no:randomly`. Every failure is W1's to fix (no test outside the tasks' lists may change).
4. **The router's budget** (spec §5, §10.3): its cold `uv run aicad build parts/router.py --checks --no-skills` against master's, back to back, twice each, the medians in the close (Task 9's Step 6 measured it with three cables; the close measures all of them).
5. **The after-probe** (spec §10.5): a fresh agent on `docs/superpowers/practice/cable-probe/BRIEF.md` (the router brief with its added cable line) on this branch, in a copy of the project, as the baseline ran on master (`cable-probe/project/REPORT.md`: ten cables as cylinders, 63 `no_interference` checks, 72 to about 370s cold, its 15 stuck points). Write `docs/superpowers/practice/cable-probe-after/` (its `BRIEF.md`, its project and `REPORT.md`, and a `COMPARISON.md` against the baseline, as R1's `router-probe-after/`) and score it against §10.5's six points: every cable a `Cable` with no hand-written length sums or assumed ODs; stock leads joined before the chain; a passing chain reached by following `bend`'s message; the cables swept by `turns`; the cut list and the WireViz YAML exported; fewer calls than the baseline and no cable stuck point. A stuck point that is W1's gets fixed (with its test) before the close; one that is not becomes a carry-over.
6. **The final review**: the branch's whole diff against master (`git diff master...w1`), read against the spec's principles and this plan's Global Constraints: every number sourced, every message naming a fix, no `!r` of a value, purity (`tests/test_meta.py`), the OCCT-049 entry and its repro, the Decisions here honoured or changed with a reason.
7. **The close** (as R1's `0aef96b9`): the W1 spec's Outcome section (what shipped, the measured budget, the after-probe's score, the carry-overs below and any new), the roadmap's W1 row (`docs/superpowers/roadmap-backcast-cnc-router.md`), main spec §10's milestone row (Milestone W1: done), `docs/superpowers/occt-issues.md`'s Index (OCCT-049), the full suite's count in the close commit's message, and the memory note for W1. Merge `w1` into master locally (no push).

## Success criteria → their tests or evidence

| Spec §10 | Where |
|---|---|
| 1. Data: each `CableSpec` and `Terminal` row the research's, each rating sourced; CF130UL 6.5mm and 60g/m | Task 2 `tests/parts/test_w1_catalog.py::test_the_rows_are_the_researchs`, `::test_cf130ul_keeps_the_2012_values_and_says_why`, `::test_the_stock_leads`, `::test_the_terminals` |
| 1. The largest cable per chain: 3.6, 5.0, 5.6, 7.6, 9.6mm at R18 to R48 | Task 2 `test_w1_catalog.py::test_a_chain_takes_cables_up_to_its_radius_over_k` |
| 1. The generic chain: CF9_3X014 fails `bend` naming R20 and IGUS_08_10_R25; two 6mm cables fail `bend` (30) and `width` warns with a 1mm bound | Task 5 `tests/mech/test_w1_chain_rules.py::test_the_generic_chain_carries_no_catalogued_chain_cable`, `::test_the_generic_chain_with_two_6mm_cables`; `tests/parts/test_w1_rules.py::test_the_generic_chain_with_two_6mm_leads` |
| 1. The gantry chain: 32mm of slots, a separator between every pair, 27% of an 08.40, R48 | Task 5 `test_w1_rules.py::test_the_researchs_gantry_chain`; `test_w1_chain_rules.py::test_r38_carries_no_spindle_cable_and_names_r48` (R48 for the 9mm cable) |
| 1. The cut: 1098.5, cut 1100mm +51/−0; a 600mm stroke's R48 at 25 links; A-620 at 300, 1500, 3000mm | Task 5 `test_w1_rules.py::test_the_researchs_cut`, `::test_the_a620_bands`; Task 1 `tests/parts/test_w1_path.py::test_the_chain_section_is_the_chains_length_at_every_pose` |
| 1. Turns: the quarter turn 220.0mm through its clip; the U-turn at R45 an error naming 90mm | Task 1 `test_w1_path.py::test_a_quarter_turn_off_an_end_is_an_arc_and_a_line`, `::test_a_u_turn_with_too_little_room_has_no_span_and_says_how_much_it_needs`; Task 5 `test_w1_chain_rules.py::test_a_span_that_cant_turn_is_named_with_the_room_it_needs` |
| 1. The chain section `DragChain.length` at every pose of `turns`; ±15mm for 5.5mm in series 08 | Task 1 `tests/mech/test_w1_cable_turns.py::test_the_chain_section_keeps_its_length_at_every_step` (fix batch 4: its drawn pieces summed against igus' S/2 + K in whole links, its ends at the brackets' places at each step, more than one place seen); `test_fuzz_w1_path.py::test_the_in_chain_section_is_the_chains_length_at_any_place` (fix batch 4: the length against the research's link arithmetic); Task 5 `test_w1_rules.py::test_loop_resistance_and_the_band_off_the_neutral_line` |
| 1. Waypoints across sub-assemblies: the feasibility's machine; owner keying and the roll pinned as bugs | Task 3 `tests/mech/test_w1_depth.py::test_at_turns_steps_the_waypoints_land_where_a_rebuild_puts_them`, `::test_at_slide_to_poses_too`, `::test_keyed_by_its_owner_a_forwarded_port_would_not_move`, `::test_read_through_its_roll_a_chains_moving_bracket_would_be_75mm_off` |
| 1. The gate: A1's words; a level-by-level forward passes; the root's `cables_ok` over X's cable | Task 3 `test_w1_depth.py::test_the_gate_refuses_a_waypoint_behind_an_unexported_child`, `::test_the_gate_passes_a_port_forwarded_level_by_level_and_a_childs_own_export` |
| 1. Junctions: a stock lead through a chain is `bad-cable`, naming the junction and the chain cable | Task 3 `test_w1_depth.py::test_the_declarations_refusals`, `::test_a_junction_joins_one_cables_end_to_anothers_start` |
| 1. Strain relief: the moving end's clamp removed is an error; an external clamp at 31·d warns | Task 6 `tests/mech/test_w1_cable_rules.py::test_removed_clamps`, `::test_a_clamp_at_31d_warns`, `::test_an_external_clamp_is_a_stop_and_a_term` |
| 1. Electrical: 0.156Ω, 17% of 0.9Ω; 2.8A on JST_PH warns, on JST_XH passes; `Plug(connector=JST_XH)` refused | Task 5 `test_w1_rules.py::test_loop_resistance_and_the_band_off_the_neutral_line`; Task 6 `test_w1_cable_rules.py::test_a_terminal_under_its_current_warns`, `::test_the_motors_current_reaches_the_chain_cable_through_the_junction`, `::test_resistance_is_a_share_of_the_winding`; Task 2 `test_w1_catalog.py::test_a_plug_cuts_a_connector_not_a_terminal` |
| 1. OCCT-049: the trigger short of πr²L; the guard's full body | Task 4 `tests/occt/test_occt_049.py` (3); `tests/mech/test_w1_body.py::test_a_span_that_cant_turn_is_drawn_whole_along_its_chord`, `::test_the_guard_sweeps_occt_049s_own_kinked_path_whole` (fix batch 4: the trigger's own spine through `cable_shape`), `::test_a_short_sweep_is_refused_naming_the_cable` |
| 1. Seen: a cable in an open chain in the top view; the chain's kg/m R1's; `no_interference(chain, its cable)` passes saying why; `turns` never pairs them | Task 4 `test_w1_body.py::test_a_cable_shows_inside_its_open_chain`, `::test_the_open_channel_weighs_r1s_envelope_and_keeps_its_outside`, `::test_a_chain_and_its_cable_never_interfere_by_design`; Task 1 `test_w1_cable_turns.py::test_turns_re_solves_it_at_every_step` (a cable inside its chain, swept clean) |
| 1. `holds`: a cable adds no joint and no load path | Task 4 `test_w1_body.py::test_a_cable_joins_nothing_in_holds` |
| 1. Export: no `cables_ok` refused naming the call; a failing one writes nothing | Task 7 `tests/test_w1_export.py::test_refusals`, `::test_a_failing_cables_ok_writes_nothing` |
| 1. WireViz: the YAML loads, its sections, each cut length in metres; the pinned keys; run when installed | Task 7 `test_w1_export.py::test_the_harness_is_wirevizs_keys_straight_through`, `::test_wireviz_draws_it` (skips without `wireviz`) |
| 2. Never short; the bound's premise; the path; the chain; the cut; the sweep; the layout | Task 8 `tests/parts/test_fuzz_w1_path.py` (6), `tests/parts/test_fuzz_w1_rules.py` (2), `tests/mech/test_fuzz_w1_body.py` (2), `ci` in the suite and `fuzz` in Task 12 (the premise within a word: Decision 33) |
| 3. The router and the plotter build clean, wired, with `cables_ok` and `turns` | Task 9 `tests/test_router.py` (all, 17); Task 10 `tests/test_plotter.py` (all) |
| 3. The router within §5's budget | Task 9 Step 6 (three cables: within the noise of master, Measured 11), Task 12 step 4 (all of them) |
| 3. A cable under a moving part snags in `turns` | `test_w1_cable_turns.py::test_a_moving_table_snags_a_still_cable_where_its_leg_crosses_it` (fix batch 4: a table's leg on a slide over a still cable fails at -13.48mm, 5.5mm higher passes); Task 1 `::test_a_free_span_that_meets_a_part_fails_where_it_meets_it` (a still post across a re-solved span) |
| 3. A `length=` cable too short at one pose fails at that pose, naming it | Task 6 `test_w1_cable_rules.py::test_a_cable_too_short_at_one_pose_fails_at_that_pose` |
| 3. `aicad export --format cables` for both | Task 9 `test_router.py::test_its_cut_list_exports`; Task 10 `test_plotter.py::test_its_cut_list_exports` (fix batch 4: each reads the harness too, its sections, a cable per `Cable` and each one's cut in metres) |
| 4. Discovery: `aicad help cables`, `catalog cable`, `terminal`, `connector`; every refusal names its fix | Task 11 `tests/test_w1_discovery.py` (9); each refusal's test in its task (the chain that passes: Task 5; the junction: Task 3; the room: Task 5; the field: Tasks 2, 6, 7) |
| 5. The after-probe | Task 12 step 5 |

## Carry-overs

Found while planning, not in W1 (each for the controller's next milestones):

1. **A drag chain's mounts** (`DragChain(mount=)`, or its moving bracket's carrier left out of `turns`' pairs as its tray is): the router's chain end floats 33.5mm over X's plate (Decision 30). A part within a millimetre of a chain costs the sweep a chain rebuild per bisection.
2. **Board connectors as ports** (spec §9; the baseline probe's stuck point 4): a cable ends at a tray port with its terminal as hardware (Decision 18).
3. **Limit switches and an endstop check** (the baseline probe's stuck point 7): no switch in the catalogue; a switch cable can end on a `Datum.frame` port.
4. **An electrical catalogue** (drivers, power supplies, the controller's terminals' ratings) and **nets** (which core goes where beyond straight through).
5. **Cable clips with a support spacing** (the baseline probe's): clips are frame ports; nothing checks the spacing between them on a long run.
6. **`measure` on a cable**: `.bbox` and a length read by `aicad measure` (the probe measured cables by hand).
7. **Boolean parameters** for `-o` (the probe's stuck point 9: a cable switched on and off by an override).
8. **The sampler at word changes** (Decision 33): done in W1 fix batch 4 (`cable_path._refine`); a box cell's interior is still read at its corners and edges only.
9. **The plotter's chain** (Decision 36): a gantry with a member along X for a chain, if a later plotter wants one.

## Self-review

- **Spec coverage.** §1 data: Tasks 1, 2. §2 principles: the Global Constraints, verbatim. §3 the declaration and its refusals: Tasks 1, 3. §4 the path, the chain section, the sampler, `turns`: Tasks 1, 3, 4 and 8. §5 the body, OCCT-049, the open channel, mass, `holds`, the budget: Tasks 1, 4, 9 and 12. §6 `cables_ok`, every rule: Tasks 5, 6. §7 the cut and the export: Tasks 6, 7. §8 the showcases, help and skill: Tasks 9, 10, 11. §10 the success criteria: the table above. §9 is out of scope, and nothing here builds it.
- **Placeholders.** Tasks 1 to 9 and 11 give their code whole (the prototype's, each task's tests passing at its own commit). Task 9's Step 7 (X's and Y's motors) and Task 10 are design work against the checks, as R1's Task 11 was: their tests are written, their acceptance is the checks passing, and the numbers their pins hold are the build's.
- **Types and names.** One spelling throughout: `Cable`, `CableSpec`, `Terminal`, `cables_ok`, `CableRule`, `ChainRule`, `solve_cable`, `cable_shape`, `facts`, `length_terms`, `export_cables`, the `length` record's inputs (Task 6's Interfaces) read by name in Task 7. The Names table lists each with its task.
- **Order.** Each task stands on the ones before it: the path and the part (1), the data at the ends (2), depth (3), the body (4), the rules (5, 6), the export (7), the properties (8), the machines (9, 10), the words (11).
- **What could go wrong.** The budget (Task 1 gates one cable, Task 9 three, Task 12 all of them: stop and report over it); Task 9's X and Y runs and Task 10 (design against the checks); a falsifying example in the fuzz profile (a bug to fix first); other agents in this checkout (Task 12 merges master in before the suite).
