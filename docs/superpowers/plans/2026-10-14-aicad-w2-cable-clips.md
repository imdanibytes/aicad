# W2: cable clips and their mounts — implementation plan

**Status:** done, merged 2026-10-14; see the spec's Outcome.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give clips what W1 gave cables: a sourced catalogue of clips and ties in eight families (`ClipSpec`, `TieSpec`), a `Clip` declared in one line on its host's face that draws itself, cuts its own mount by the host's process (a `Cut`) and holds the cable at its own height, straight across its width; several cables in one clip sized as a bundle (Glenair); W1's slack and bend radius corrected (still spans between supports taut, free spans at k·d + D/2); clip rules (`fits`, `tie`, `mount`, `adhesive`, `hold`) and span rules (`span` against the IET table capped at FAA's 610mm, `lead_in`) inside W1's `cables_ok`, each naming its source and its fix; clips proposed, each checked, where a still span runs too long; the chain's slots as ports; clips, ties and screws in the cut list's buy block; both machines held by catalogue clips.

**Architecture:** The catalogue and every rule's arithmetic are pure (`aicad.parts.clip_data`, `aicad.parts.clip_rules`). `Clip(Part)` (`aicad.parts.clips`) is placed `.on(ClipFrame(self))`, a lazy frame the kernel resolves once the host is placed (`aicad.kernel.clips.clip_frame`: the host's planar face whose outward normal is `face`, under `at`, read from the host's own body), as a meeting's edge frame is; assigned (`Assembly.__setattr__`'s new `_after_assign` hook), it registers `<name>_mount`, a `MountCut(Cut)` of its host, whose tool `kernel.boolean.apply_cut` replaces by the clip's mount (`kernel.clips.mount_solid`, from `clip_rules.mount_plan`: the row's family, the host's process, its wall at the clip). Its `cable` port is the cable's axis at its seat (H + D/2 over a base, a bore's centre), so W1's path (`parts.cables.plan_of`, `kernel.cables.solve_cable`) passes it as a straight piece (`Held`) and the seated rule holds by construction. The clip rules are measured in `kernel.clip_checks`, the span rules and proposals in `kernel.span_checks`, both yielded by `cables_ok` (`parts.cable_checks.ClipRule`, `CableRule("span" | "lead_in")`); the export's buy block reads the `mount` rule's record.

**Tech Stack:** Python 3.14, numpy (pure layers), build123d 0.13 / OCP 8.0.1 (kernel only: `IntCurvesFace_ShapeIntersector`, `BRepClass_FaceClassifier`, `BRepPrimAPI_MakeCylinder`/`MakeBox`, `BRepAlgoAPI_Fuse`), the aicad CLI and MCP server, pytest and Hypothesis (`tests/conftest.py`'s `ci` and `fuzz` profiles).

**Spec:** `docs/superpowers/specs/2026-10-14-aicad-w2-cable-clips-design.md` (binding; approved 2026-10-14 with the user's four answers). Research: `docs/superpowers/research/reports/Cable clips and their mounts.md` and its notes (`clip_catalogue.md`, `mount_features.md`, `support_spacing.md`, the Fact-check). W1: its spec and Outcome, its plan's Decisions (`docs/superpowers/plans/2026-10-13-aicad-w1-cable-runs.md`). The probes: cable after-probe b (`docs/superpowers/practice/cable-probe-after/b/project/REPORT.md`), `docs/superpowers/practice/probe-metrics/FINDINGS.md`, and the **W2 baseline** the after-probe compares with (`docs/superpowers/practice/cable-probe-baseline-w2/`: `BRIEF.md`, `metrics.md`, `project/REPORT.md`). Models for style: the W1 and R1 plans.

## Measured while planning (2026-10-14, OCCT 8.0.1, master at 03e713b5)

A prototype on branch `w2-proto` (worktree `.claude/worktrees/w2-proto`, head `350b89b1`, left unmerged), one commit per task, **every task of this plan except Task 10 run there as written here**: each code block and diff below is the prototype's, rebased on master `03e713b5` (the check cache, `DragChain(reverse=)`, `Nema(lead_at=)`, OCCT-052 and the W2 baseline probe merged), each task's tests passing at its own commit. Its last commit (after master's check cache landed) adds three tests this plan places in their tasks: the sheet's turns (Task 3), the reversed chain's slot places (Task 5) and the check cache's keys (Task 8). Timings vary with load (other agents ran Python beside it): comparisons below are back to back.

1. **The `Cut` reaches the exported part and its lints** (Task 1, on a proxy: a 100 x 60 x 12mm 6061 plate and a 60 x 40 x 6mm PETG one, each cut by a tool part, a push mount's hole and back pocket, through a `Cut`). The machined plate's `aicad export --format step --each` STEP is the plate less the tool, to the cubic millimetre (72000 less what the tool removes); the printed plate's `--each` STL likewise; the host's lints read the cut faces (a `potential-overhang` on the printed cut's roof names `rig.pcut.cut_by[pmount]`). So the spec's `Cut` route holds and `hole.clip` (the fallback) is not built (Decision 1).
2. **The timing budget's baseline moved.** The spec's budget is "at most 15s over W1's measured 85.5s median". Master has since sped `reach` up: the router's cold `aicad build parts/router.py --no-skills` (CLI, `AICAD_TIMING`) measured 89.69 and 89.09s before the reach speed-up and 45.91 and 46.38s after it (median 46.1s). Ten proxy clip bodies and two `Cut`s on the router added 0.1s before it and 0.5s after it (46.82, 46.53s). The budget is restated against master, back to back: **at most 15s over master's cold router build** (Decision 30). The prototype's router at its Task 9 against master, back to back: master 43.0, 43.6 and 43.5s (median 43.5s), the prototype 56.2, 56.4 and 56.6s (median 56.4s): **+12.9s, within the 15s** (`build.checks` 38.0s against 50.7s; the root's `turns`, `check.Swept`, 25.6s against 37.5s, re-solving the cables at more spans). Before Task 7's `_undrawn` fix the prototype took 62.7 and 63.3s (+20s): `getattr(part, "drawn", True)` on every unit at every step went through each part's `__getattr__`, which lists the part's roster and reads the caller's source to refuse the name. The next levers if a later change breaks the budget, both static once the tree is recorded: `clips_on` (177k calls in the root's sweep, from `Slide`'s `carrying` at every step) and `clip_lift`'s walk of the model's cables at every stop (30k).
3. **W1's router spans against the IET table** (250mm horizontal, 400mm vertical for d ≤ 9mm). With W1's bare clips: the chain cables' span from the chain's fixed end to the upright's top clip 263.2mm (Z's) and 262.7mm (the spindle's), over; X's run 288.5mm down the base's right side and 436.9mm along its front edge, over; the verticals down the upright 317 and 321mm, under 400. The plotter's spans are all within (its longest, 126.7mm, a moving span). So `span` fails the router as built and the showcase takes the proposals (Task 8).
4. **The inner-surface radius (R = k·d + D/2) breaks W1's routes where they are tight.** On the router: the spindle cable's span 1 (the mast's clip down to the chain, needing 134mm of room where 133.5 was), and Z's lead against Z's motor in `turns`; the plotter passed. 18 W1 tests pin numbers the radius moves (each re-pinned in Task 4 with its reason: the chain rules' R, the lead's needs, the carried posts' places recomputed at R52 by the method that reproduces the old values at R48.75).
5. **Fuzzing found two bugs**, both fixed in their tasks: Glenair's mean form is not monotonic (3 + 3 + 2mm gave 5.87mm, under the 6.0mm of its two 3mm cables: `bundle_d` takes the largest over the thickest m, Task 5); a push mount on a wall deeper than its panel plus its envelope behind got a pocket from the back as deep as the plate (fir trees now take a blind hole, as HT's 157-00169 says they fit; the others are refused, Task 6). "A clip only lengthens a path" held over 1,000 examples within a span's word (W1 Decision 33's caveat applies).
6. **Placing the router's clips** (Task 7) took a search with the pure solver for three of them, each a geometry fact: the spindle cable's mast clip turns its R49.5 up into the clip at every Z only 40mm off the spindle's axis, on a shelf 112mm long (Z's motor in the way nearer); X's cable into its first base clip needs the clip at y 20 (the right upright in the way further back); Y's lead cannot turn into the chain cables' foot clip from behind its motor plate, so its cable joins them at x -130. X's four base clips' 28mm footprints overhang the base's 6mm front strip, so the base is 10mm wider at the front. After Task 8's span rule, the chain cables' run from the chain's fixed end to the upright had no face under its middle (it leaves the beam over its back edge), so a clip on the beam's top (`beam_clip`) and the drop 15mm higher (z 285) fix it; X's front run took span's proposal as printed (`x_cable_c1`, x 46.2).
7. **Both machines with catalogue clips** (Tasks 7 and 8): the router 309 checks passing (one warning, `chain-separator`, allowed), nine clips (eight `HT_MB4A` tapped M3, one adhesive `HT_MB3A`), the chain cables sharing three as a 16mm bundle at R53, 49.5kg on its feet, cuts 1620 (spindle), 1260 (Z), 1040 (X) and 430mm (Y), to buy 1.72, 1.31 and 1.57m; the plotter 219 checks passing, its two clips printed `TIE_SLOT`s with `HT_T18R` ties. No bare clip is left on either.
8. **The check cache** (master `2fafacd3`, merged while planning) keys each check on its node's whole subtree by content: a clip is a child part whose state holds its host, face, point, row, tie and fix by value, its mount is a cut the host's digest holds, and the profile and inherited values (`process`, `material`, `service_temp`) are in every key. Tested (Task 8's `test_w2_check_cache.py`): every clip and cable check of a rig is keyed (none uncached), and an edit to each input a clip rule reads (the host's wall, the clip's place, its row, the host's process, the profile's `[fits] hole`) re-runs it, every cached result equal to an uncached build's. **A per-check cache must never replay a stale clip check**: it doesn't, for these; a later change that makes a clip rule read something outside its node's subtree (a part above the `cables_ok` call) must be keyed or listed as uncached (`check_cache.py`'s "Not cached").
9. **Merging master** (`DragChain(reverse=)`, `Nema(lead_at=)`, OCCT-052, the check cache, `--brief`): no conflict in code. One master test reads W2's new text: `test_cables_through_a_chain_laid_end_for_end_read_as_the_rig_turned` compares a turned rig's messages with the plain rig's word for word, and the stack line's slot places (Task 5) are points in the rig's axes, which turn with it (Task 5 compares them half turned). **Next free OCCT ID: OCCT-053** (052 is taken); W2's prototype found no OpenCascade misbehaviour.
10. **The W2 baseline** (`cable-probe-baseline-w2/`, a fresh Sonnet run of probe b's brief on master `bab36a7b`, the user's choice): 92 tool calls, 41 minutes wall, 246 checks passing, **about 35 clip ports made by hand on six parts with none in the bill of materials** (its stuck point 1), 12 `cables_ok` runs to place the spindle's clips (stuck point 7), 8 builds totalling 1m 19s and a cold `aicad test` of 58s, $7.73 API-equivalent (a floor: the analyser undercounts output tokens); probe b was 97 calls, about 2 hours, ~$25. Its stuck points 1, 7 (partly: proposals, not routing) and 8 (a cable round a beam's edge, partly) are W2's; 2 to 6 and 9 to 15 are not (carry-overs).
11. **Discovery.** `aicad help clips`' worked run (two cables sharing a screwed `HT_MB4A` on a 6061 plate) builds clean, 33 `cables_ok` lines; with one cable and no clip, `span` prints the page's proposal word for word. With two cables at a bundle's height and no clip, it offers none ("no face under it within its clip's axis height"): a proposal sizes its clip for its cable alone (Decision 26). *Amended by fix batch E (the page: fix batch F):* a span two or more cables already share (they pass both its end clips) now gets one clip sized for the bundle, the same text in every member's line (`PROPOSAL_SHARED`, built and compared by `tests/test_w2_discovery.py`); "No clip offered" stays for a cable whose ends sit above any base's axis, with its reason.

## Decisions made while planning

Where the spec is silent, or conflicts with the code or with what was measured, this plan decides. Each keeps the spec's principles.

*The mount (Tasks 1, 3)*

1. **The `Cut` route, no fallback.** Measured 1: a `Cut`'s removal reaches the machined STEP, the printed STL and the lints. `hole.clip` is not built; the carry-over the spec names stands ("reach for a clip's screws": `screw_fits` and `reach` don't see a mount, and the `mount` rule checks its engagement instead).
2. **The mount is a `MountCut(Cut)` whose tool is the clip, and `apply_cut` cuts the clip's mount solid in its place** (`kernel.clips.mount_solid`, its key `mount_key(clip, host)` in the cut's cache key), never the clip's body: the body is the bought part, the mount the feature it needs. A clip with no mount (adhesive, edge, T-slot) is skipped where a tool must have a body. Every through-feature runs `OVERSHOOT` (0.5mm) past both faces, as the hole vocabulary's do.
3. **A clip registers itself and its mount when assigned**, through a new `_after_assign(owner, name)` hook `Assembly.__setattr__` calls after registering a child part (`wood.butt_hinge` returns its cuts for the caller to assign; a clip is one line, so it assigns its own: `<name>_mount`).
4. **A clip goes on a direct child part of the assembly declaring it**, refused otherwise (`bad-clip`, naming where to declare it and the export to add): its mount is a cut, which an assembly applies only to its own children.
5. **The host's wall under a clip is read along −n from the face** (`kernel.clips._wall`: the first exit of a ray from 0.1µm inside the face, `IntCurvesFace_ShapeIntersector`), the host's own body before any cut; a push mount's pocket, a tie slot's bridge and a screw's thread depth are sized from it.
6. **The hole at the window's middle, `[fits] hole` added printed, the web at the panel's maximum** (the spec's), and where the wall is deeper than the panel plus the envelope behind it (aicad's 15mm: `AICAD_BEHIND`) a fir tree takes a blind hole (HT 157-00169: "the tree also fits threaded and blind holes") and any other push mount is refused, naming the pocket depth or a fir tree (Measured 5).
7. **The screw a base takes** is the maker's where its sheet names one, else the largest catalogue metric screw whose ISO 273 close clearance fits its fixing hole (an `HT_MB4A`'s 4.0mm takes M3, Richco's N-6 4.37mm an M4).
8. **A CNC wall of 3mm or under is sheet** (`SHEET_MAX`, aicad's reading of the research's thread table): a clearance hole and a nut behind, never a tap. Over it: tapped, d − P, 2·d deep where the wall gives it (Nord-Lock's aluminium figure), less warns `short-engagement`. Printed: a heat-set insert (`hole.insert`), FDM refusing threads under M5.
9. **A printed tie slot's bridge** is sized to pass: its legs' section (bridge × the span between the slots) at least 4 × the tie's loop strength over PETG's strength across layers or in plane (aicad's factor; Prusament's 18 and 47 MPa), never under 2mm (`BRIDGE_MIN`), capped by the wall (less the channel and 1mm under it, else refused). Its two slots are a bundle's width apart.
10. **Aicad's own envelope sizes where no drawing gives them**, each a labelled typical source: a push mount's head (the hole's maximum + 6mm across, 6mm high: `AICAD_HEAD`), its envelope behind the panel (hole max + 4mm across, 15mm long: `AICAD_BEHIND`), an edge clip's height and width (`AICAD_EDGE`), a P-clip's strap (Richco's 1.6mm: `AICAD_STRAP`), an HFCC's height (its HFCN twin's: `AICAD_HFCC`).
11. **A `TIE_SLOT` clip has no body** (`Clip.drawn` False): the slots are its host's cut and the tie is listed, not drawn (the spec's carry-over), so `turns`' units and leaves skip it. A clip's host counts as a part it sits on (`sits_on`), so `turns` never sweeps a clip against its own host.
12. **The lints skip a `MountCut`'s overhangs** (`kernel.lint._is_mount_roof`): a tie slot's channel and a push mount's back pocket are short bridges by design, as a teardrop's clip is (M6a Decision 13). Measured 1's lint reached the proxy's plain `Cut`, which stays pinned.

*The cable through a clip (Tasks 3, 4)*

13. **Seated by construction for catalogue clips, in Task 3** (the spec puts `seated` in Task 4): the cable's port is the clip's axis, so the rule says so and passes; a bare clip (a `Datum.frame` port) keeps W1's d/2 + 1mm. A clip is passed straight across its width as a `Held` piece (entry and exit at ±w/2 along its run), counted in the cut as "clips" (no slack on it).
14. **A clip's sense is chosen looking one clip ahead both ways** (W1 Decision 9 was greedy: with two catalogue clips in a row it chose the sense that turned the first span less and could not then turn into the second): each clip takes the sign that turns its two spans and the next clip's less, the clips before already decided.
15. **Slack on a cable's terminal spans and its moving spans; none on a still span between two supports** (the spec's). A span is "terminal" when one end is a terminal, a junction or a motor's own lead (not a clip or a chain's bracket), "moving" when a listed motion moves its ends apart. The slack line says where it stows and each taut span's sag (0 of FAA's 12.7mm). The length line keeps W1's words ("×1.05, typical") and adds the taut length.
16. **The radius, R = k·d + D/2 on free spans** (the user's answer 2); `turn` names it as "(k_fixed 5·9mm, source) + D/2 4.5mm (aicad's reading ...)". `life` reads the maker's k at the cable's inner surface ((R − d/2)/d). Chains keep igus's own R and k·d.
17. **The router's spindle clip moves 2mm up** (the mast's clip z 89 → 91) in Task 4 so its span turns at R49.5; Task 7 rebuilds the mast for the catalogue clip.

*Bundles and slots (Task 5)*

18. **A span is shared when the cables through both its end clips number two or more** (the intersection): those cables are its bundle, laid on one axis, turned at the bundle's radius (k·d + D/2 of the stiffest member) and swept and cleared at D/2 (`Free.rho`, `Plan.rhos`). A cable's other spans are its own. Each cable's cut carries its lane, (D − d)/2 at each end of each shared span ("lanes", never short).
19. **`DragChain.slot(cable, end)` takes the cable or its name** (a clip in a cable's `via` is declared before the cable, so `at=self.x.chain.slot("z_cable")` names it), returning a `SlotPort` resolved in the kernel once the model's cables are known (`kernel.clips.slot_way`: the chain's layout offset at the bracket). It is for reading and placing (`Clip(..., at=...)`), never a waypoint (the spec's): a cable naming it in `via` is refused. The stack line prints each slot's place in the checking assembly's axes.

*The rules (Tasks 6, 8)*

20. **The adhesive window reads the host's service temperature** (E1's `service_temp_of`: declared, 50°C on a stepper, else E1's 25°C room), not the spec's 20°C: E1 already decided room temperature, and one number serves both.
21. **An integral-tie row (a fir tree, an edge clip with its own tie) has no tie to choose** (`Clip(..., tie=)` refused); its bundle window is its own.
22. **The span rule's orientation**: vertical when the chord is steeper than 45° to the plane square to gravity (`cables_ok(..., down="-z")`, aicad's reading: the IET table gives no angle). A bundle span over FAA's 305mm warns (ties); a moving span over ALLPCB's 300mm or ending at a bare port warns.
23. **A proposal is offered only once checked**: the clip's mount (`mount_plan` not refused, its footprint on the face), each piece within its limit and turnable at its radius, and clear of the parts it passes (`_pieces_clear`). Where none passes it says why ("no face under it within its clip's axis height and 2mm: route it along a face, or give it a stand-off").
24. **Which face a proposal uses:** a part of the assembly declaring `cables_ok` before a deeper one, a face pointing up before a side one, then the nearest to the span's split point; `along` snapped to an axis within 1e-3 and printed as one (`"x"`), else a short vector.
25. **The proposal's row** is the smallest catalogue base whose window holds the cable on that host's process (`HT_MB4A` screwed on aluminium, an `HT_MB3A` adhesive where the face is too narrow for the MB4A's 28mm, a `TIE_SLOT` printed), the same rules `mount` checks.
26. **A proposal sizes its clip for its cable alone, at that cable's height.** Cables already at a bundle's height get none; the help says to share a clip there by hand. Proposing for a bundle is a carry-over. *Amended by fix batch E:* a span that two or more cables share (the intersection of the cables through both its end clips, Decision 18) gets ONE proposal: one clip sized for the bundle, named after its end clips, put in each member's via, its text identical in every member's line; where no one clip can be pasted (a member that passes both clips but not one after the other, a face on a part a member's via cannot name, no row, no face, no straight, a failing check) the line says "No clip offered ... share a clip by hand", never two overlapping offers. A single cable's proposal is as decided here.
27. **`Cable(span=)` past 610mm is refused** at the `Cable` line (`bad-cable`, FAA 11-146).

*Order and size (all)*

28. **The showcases come before the span rule** (spec §10 lists spans 7, showcases 8). With the span rule in, both machines' W1 bare-clip spans fail it (Measured 3), so the span task would have to rewire both machines first; with catalogue clips placed first, the span task fails the router's X run as built and the example takes the proposals, as spec §11 asks.
29. **No W2b split.** The plan is ten tasks; the families neither machine uses (edge, T-slot, P- and D-clips, the self-adhesive clip) are table rows and one mount branch each, covered by fixtures.
30. **The budget is restated against master** (Measured 2): the router's cold build grows by at most 15s over master's, back to back.
31. **No push mount on either machine.** The spec's plotter list allows one ("a push mount with its back pocket, or an HT_RB5 on a face that prints on the bed. The plan picks by the part's print pose and wall"). The inner post's toe is too thin for a push mount's barbs behind its panel without reaching the base under it, and its face prints up (an adhesive face off the bed warns `clip-face`), so both plotter clips are printed `TIE_SLOT`s with `HT_T18R` ties. The push mount and its pocket in a printed part are a fixture (`test_w2_clip.py`, `test_w2_clip_rules.py`), as the edge, T-slot, P- and self-adhesive clips are.
32. **The after-probe compares with the fresh baseline** (the user's answer 4): `cable-probe-baseline-w2/` (calls, stuck points, hand-made clips, build times, LLM cost), probe b's $25 beside it.

## File structure

- **Pure, new:**
  - `src/aicad/parts/clip_data.py`: `TieSpec`, `ClipSpec`, `FAMILIES`, `CLIPS`, `TIES`, `clip()`, `tie()`, `ITEMS`, the rows and their sources (Task 2).
  - `src/aicad/parts/clips.py`: `ClipError`, `ClipFrame`, `Clip`, `MountCut`, `is_clip`, `clips_on`, `clip_cables`, `clip_bundle` (Task 3; `drawn`: Task 7).
  - `src/aicad/parts/clip_rules.py`: `bundle_d`, `Cyl`, `Block`, `Mount`, `screw_for`, `tie_slot`, `leg_need`, `mount_plan` and their sources (Task 3); the fit, adhesive and surface thresholds (Task 6); the span table, `span_limit`, `lead_in`, `proposal_count`, `split_at` (Task 8).
- **Pure, modified:** `src/aicad/parts/__init__.py` (Tasks 2, 3, 5, 6); `src/aicad/parts/cables.py` (`via` takes clips, `held_ways`, `stop_port`, the look-ahead sense: Tasks 3, 4; `shared_bundle`, the lanes: Task 5; `span=`: Task 8); `src/aicad/parts/cable_rules.py` (`cut(clips=, taut=)`, `free_radius`, `sag`: Tasks 3, 4); `src/aicad/parts/cable_checks.py` (`ClipRule`, `CLIP_RULES`, `clips_below`, `cables_ok(down=)`: Task 6; `span`, `lead_in`: Task 8); `src/aicad/parts/frame.py` (`DragChain.slot`, `SlotPort`: Task 5); `src/aicad/core/part.py` (`_after_assign`, the `ClipFrame` placement: Task 3); `src/aicad/kits/mech/slide.py`, `swing.py`, `checks.py` (a clip carried with its host; skipped in `turns`: Tasks 3, 7); `src/aicad/catalog/__init__.py`, `catalog/kinds.py`, `src/aicad/replies.py` (Task 2); `src/aicad/diagnostics.py` (`bad-clip`: Task 3; the W2 warnings: Task 6); `src/aicad/parts/help.py`, `src/aicad/help_pages.py`, `src/aicad/mcp_server.py` (Task 9).
- **Kernel, new:** `src/aicad/kernel/clips.py` (Task 3; `slot_way`: Task 5); `src/aicad/kernel/clip_checks.py` (Task 6; the buy record: Task 7); `src/aicad/kernel/span_checks.py` (Task 8).
- **Kernel, modified:** `src/aicad/kernel/evaluate.py`, `boolean.py`, `connections.py`, `measure.py` (Task 3; `measure`'s clip-rule dispatch: Task 6); `src/aicad/kernel/cables.py` (`clip_lift`, `Held`: Task 3; the bundle's radius and sweep: Task 5); `src/aicad/kernel/cable_checks.py` (clips in the cut, seated, clear: Task 3; slack, taut, the radius: Task 4; shared spans, lanes, slot places: Task 5; clip marks: Task 7; the span rules' dispatch: Task 8); `src/aicad/kernel/cable_export.py` (the clips column and the buy block: Task 7); `src/aicad/kernel/lint.py` (`_is_mount_roof`: Task 7).
- **Examples:** `examples/router/` (Tasks 4, 7, 8), `examples/plotter/` (Tasks 4, 7, 8).
- **Tests, new:** `tests/mech/test_w2_mount_cut.py` (1); `tests/parts/test_w2_catalog.py`, `tests/parts/test_fuzz_w2_catalog.py` (2); `tests/mech/test_w2_clip.py`, `tests/parts/test_fuzz_w2_mount.py` (3); `tests/parts/test_w2_slack.py`, `tests/parts/test_fuzz_w2_slack.py` (4); `tests/mech/test_w2_bundle.py`, `tests/parts/test_fuzz_w2_bundle.py` (5); `tests/mech/test_w2_clip_rules.py`, `tests/parts/test_fuzz_w2_clip_rules.py` (6); `tests/test_fuzz_w2_buy.py` (7); `tests/mech/test_w2_spans.py`, `tests/parts/test_w2_spans_units.py`, `tests/parts/test_fuzz_w2_spans.py`, `tests/mech/test_fuzz_w2_spans.py`, `tests/mech/test_w2_check_cache.py` (8); `tests/test_w2_discovery.py`, `tests/parts/test_fuzz_w2_discovery.py` (9).
- **Tests, edited:** listed in each task, with the reason.
- **Docs:** main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §4.2 (`bad-clip`: Task 3; the W2 warnings: Task 6); `README.md` and `docs/guide/` (`cables.md`, `examples.md`, `router.md`, `claude-code.md`: Task 9); the W2 spec's Outcome, the roadmap and main spec §10 (Task 10).

## Global Constraints

From the spec (verbatim, its "Principles"):

- "**Few new concepts.** One part (`Clip`), two catalogue kinds (`ClipSpec`, `TieSpec`) and new rules inside W1's `cables_ok`. Everything else is reused:
  - `aicad.hole`'s sizes by process;
  - `Cut`, as `wood.butt_hinge` cuts its mortises;
  - W1's path, sampler and chain layout."
- "**Declared, not drawn.** You name the row, the host, its face, a point and the way the cable runs. aicad draws the clip, cuts its mount, picks its tie and lays the cable through it."
- "**aicad decides what has one right answer:** the hole's size for the process, the pocket, the tie, the cable's height in the clip, a bundle's diameter, where the slack goes. The agent never states them."
- "**Geometry with maker thresholds; strength as advice.** Fit windows and spans fail. Holding forces are reported. 3M's area rule warns. Anchor grip is refused: no maker publishes it."
- "**Every number names its source,** in W1's kinds: sourced (maker, standard, public), typical (labelled), parameter (the agent's) and refused. Where sources conflict, the conservative value is the default. Where one maker's sheet contradicts itself, the intersection is taken, citing both readings."
- "**Messages name the fix:** the row that fits, or the lines to paste."
- "**Never short.** A clip only lengthens a path, and a cable in a bundle carries its lane's bound."
- Out of scope (spec §12): torsion through hollow joints, routing search, limit switches, the electrical catalogue, anchor grip verdicts, the families and rows not seeded and the snap C-clip, the pass-through grommet rule, cable-to-cable chafe and EMC, drawn ties, reach for a clip's screws, lacing pitch, the 3·d service loop, the paywalled rules, vibration, fatigue, creep, drape and physics. `DragChain(reverse=)` and `Nema(lead_at=)` landed on master while planning (Measured 9).
- Success criteria (spec §13) are pinned by the tests in "Success criteria → their tests or evidence".

Project rules:

- **Purity.** `aicad.core`, `aicad.checks`, `aicad.access`, `aicad.kits`, `aicad.structure` and `aicad.parts` are pure Python: they never import OCP or `aicad.kernel` (`tests/test_meta.py`'s `PURE`), not even inside a function (the prototype's first `DragChain.slot` did, and `test_meta` caught it: the slot's point is resolved in `kernel.clips.slot_way`). All geometry is the kernel's. The kernel never reads `._owner` or `._name`: it reads `.owner`, `.name`, `.path`, `rel()`.
- **Sourced or labelled.** Every number a clip, a mount or a rule uses is a `Sourced` value or a `Factor` on a `Source` (kind `maker`, `public`, `standard` or `typical`) with its URL where it has one; an assumed value's note begins "assumed:"; a check's message or record names the source of every value it rests on. A task that finds a value missing from the research stops and reports it rather than inventing one.
- **Messages name a fix that works.** Every refusal, failure and warning says what to do, with the catalogue row or the call that passes (`HT_RB20`, `fix="adhesive"`, the lines to paste).
- **Values in messages.** No `!r` of a value in a model-layer message: `value_text` for a value of unknown kind, a Quantity's own `str()`; the kernel's clip and span messages format millimetres with their own `_mm`.
- **Quantities.** Lengths are `Quantity` in `mm`; internals compute in floats (mm, g, N, °C). Tests compare Quantities through their values with a tolerance, or by a message's text.
- **Old behaviour** is unchanged except where the spec changes it (the slack and the radius, Task 4). Every edit to an existing test is listed in its task with its reason; no other existing test may change. **If a test outside the task's list fails, stop and report it: the change is wrong, not the test.**
- **Errors.** Every refusal is an `AicadError` with a code (`ClipError` `bad-clip`, `CableError` `bad-cable`, `PartError` `bad-part`), at the user's line (`caller_source()`), naming the fix. A new code is in `aicad.diagnostics` and in main spec §4.2 in the same commit (`tests/test_codes.py`); a new warning code is in `ALLOWABLE` and in `tests/kernel/test_m2d_lints.py`'s pinned set.
- **Interfaces.** The CLI and MCP give the same text; the reply schema stays 1; JSON keys are only added.
- **OCCT.** Run OpenCascade probes with `uv run python tools/quiet.py probe.py`. Every OpenCascade misbehaviour found gets an entry in `docs/superpowers/occt-issues.md` (next free ID: **OCCT-053**) with its Index row **and** a standalone pure-OCP repro test `tests/occt/test_occt_0NN.py` asserting today's wrong behaviour, in the same commit as its guard.
- **The check cache.** Every check a task adds must be keyed by `check_cache.py` (its node's subtree holds everything it reads) or listed there as uncached with its reason; a rule that reads anything above its node is a stale replay waiting to happen (Measured 8).
- **TDD.** Each task writes its failing tests first, sees them fail, then implements, then sees them pass.
- **Tests.**
  - Run with `uv run pytest <files> -q -p no:randomly`, naming each test file explicitly: no globs, no braces, no directories (zsh: an unmatched glob empties the list and starts the full suite). **Check the command's file list before running it.**
  - **Never run the full suite** (about 37 minutes): the controller runs the only one, in Task 10. A task runs its own new test files plus the existing ones its "Files" list names.
  - **Each task commits its Hypothesis properties** under the `ci` profile (the default, about 25 examples, derandomised), each file at about 25s or less; the close runs them under `fuzz` (Task 10's list). Share built parts through module-scoped fixtures; a cold router build is about 50 to 60s.
  - At most two heavy processes at a time (a test run, a build). Sweep stray python processes of your own afterwards (`pgrep -fl python`, kill only those you started).
- **Scratch Python** (a probe, a timing) runs as `uv run python tools/quiet.py <script>`, in your scratchpad, never in the repository.
- **Size caps.** Each `SKILL.md` stays at 130 lines or fewer and 12 Check items or fewer (`tests/test_skills.py`).
- **Commits.** Local only, never push, on branch `w2` (from master). Every commit message ends with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Before Task 10, merge master into `w2` if it moved, and re-run Tasks 7 and 8's tests.
- **Size.** Build the product; once a feature is correct and tested, stop. Evaluation is one after-probe session (Task 10), with no scored harness.

## Names used in every task

| name | where | task |
|---|---|---|
| `TieSpec(name, width, thickness, bundle=None, loop=None, temp=None, material="nylon", source="")`; `ClipSpec(name, family, width=None, height=None, footprint=None, bundle=None, tie_max=None, tie=None, hole=None, panel=None, behind=None, fixing=None, screw=None, opening=None, strap=None, edge=None, edge_height=None, slot=None, head=None, loop=None, adhesive=None, adhesive_temp=None, temp=None, material="nylon", reopenable=False, source="")` (`.seat` "rests" or "bore", `.axis_fixed`, `.extra()`, `.source_text`); `FAMILIES`; `CLIPS`, `TIES`; `clip(name)`, `tie(name)`; `ITEMS`; the rows (`HT_157_04130` ... `TIE_SLOT`, `HT_T50R`, `HT_T18R`) and their sources (`HT_MB`, `HT_RB`, `AICAD_HEAD`, ...) | `aicad.parts.clip_data` | 2 |
| `Clip(spec="HT_MB4A", *, on, face, at, along, tie=None, fix=None)` (`.spec`, `.host`, `.face`, `.at`, `.along`, `.tie`, `.fix`, `.width`, `.axis()`, `.drawn` (Task 7), port `cable`); `ClipError` (`bad-clip`); `ClipFrame(clip)`; `MountCut(Cut)`; `FIXES`; `is_clip(part)`; `clips_on(part)`; `clip_cables(clip)`; `clip_bundle(clip)` | `aicad.parts.clips` | 3 |
| `bundle_d(ods)`, `GLENAIR_F`, `CLOSED`; `Cyl(d, top, bottom)`, `Block(centre, size)`, `Mount(shapes, words, buy, web, hole, engagement, screw, refused, warn, leg, extra)`; `screw_for(spec)`; `tie_slot(width, thickness)`; `leg_need(loop, across_layers)`; `mount_plan(spec, fix, tie, process, wall, *, slot=None, allowance=0.0, across_layers=True, bundle=0.0)`; `SHEET_MAX`, `SLOT_WIDE`, `SLOT_HIGH`, `BRIDGE_MIN`, `LEG_FACTOR`, `FIR_TREES` (Task 3); `FIT_NEAR`, `SNUG`, `AREA_PER_KG`, `ENGAGE_MIN`, `ENGAGE_ALU`, `SURFACES`, `fit_verdict`, `adhesive_capacity`, `surface_class` (Task 6); `IET_ROWS`, `SPAN_CAP`, `BUNDLE_TIES`, `MOVING_SPAN`, `LEAD_IN`, `STEEP`, `span_limit(d, vertical, stated=None)`, `lead_in(bundle)`, `proposal_count(length, limit)`, `split_at(length, limit)` (Task 8) | `aicad.parts.clip_rules` | 3, 5, 6, 8 |
| `Seat`, `seat_of`, `_wall`, `clip_frame(node, clip)`, `plan_of_mount(node, clip)`, `mount_solid(node, clip)`, `mount_key(clip, host)`, `OVERSHOOT` (Task 3); `slot_way(node, slot)` (Task 5) | `aicad.kernel.clips` | 3, 5 |
| `Cable(..., via=[..., clip, ...])`, `Cable.clips`; `stop_port(stop)`; `held_ways(way, sign, width)`; `Plan.held` (Task 3); the look-ahead sense in `plan_of` (Task 4); `shared_bundle(cable, a, b)`, `Plan.rhos`, `free_radius` (Task 5); `Cable(span=)` (Task 8) | `aicad.parts.cables` | 3, 4, 5, 8 |
| `clip_lift(clip, bundle)`; `Held`; `Solved.held`, `.held_length`; `Free.rho` (Task 5) | `aicad.kernel.cables` | 3, 5 |
| `cut(free, slack, chain, clamps, ends, loops, clips=0.0, taut=0.0)`; `free_radius(k, d, bundle=None)`; `sag(length, extra)`; `NEXANS_INNER`, `AICAD_INNER`, `FAA_SLACK`, `SAG_MAX` | `aicad.parts.cable_rules` | 3, 4 |
| `slacked(...)`, `slack_places(node, cable, f)` (Task 4); `lane_bound`, `slot_places(node, chain, lay)` (Task 5); `clip_marks` (Task 7) | `aicad.kernel.cable_checks` | 4, 5, 7 |
| `DragChain.slot(cable, end="fixed") -> SlotPort`; `SlotPort(chain, cable, end, source)` | `aicad.parts.frame` | 5 |
| `ClipRule(machine, clip, rule)`; `CLIP_RULES` ("fits", "tie", "mount", "adhesive", "hold"); `clips_below(machine)`; `cables_ok(machine, *, by=(), down="-z")`; `CableRule.down`; `RULES` + "span", "lead_in" (Task 8) | `aicad.parts.cable_checks` | 6, 8 |
| `CLIP_RULES`, `measure_clip_rule(node, decl)`, `clip_load`; the mount record's `clip`, `row`, `tie`, `buy` inputs (Task 7) | `aicad.kernel.clip_checks` | 6, 7 |
| `_span`, `_lead_in`, `Offer`, `propose`, `_check_offers`, `_pieces_clear`, `_fix_text` | `aicad.kernel.span_checks` | 8 |
| `clips_text()`, `CLIP_EXAMPLE`, `PROPOSAL`; the `clips` help topic; `CLIPS_URI` | `aicad.parts.help`, `aicad.help_pages`, `aicad.mcp_server` | 9 |

---

### Task 1: The `Cut` reaches the exported and linted host (model: standard)

Spec §10 task 1, §2's "unsure": before W2's mounts rest on a `Cut`, pin that an assembly's `Cut` reaches its target as exported (a machined plate's STEP, a printed plate's STL, each by `aicad export --each`) and as linted. These tests pass on master: they pin behaviour W2 rests on (Measured 1), so the "failing first" step is replaced by reading the numbers they assert. The task's other measurements (the spans against IET, the radius's knock-on, the timing) were made while planning (Measured 2 to 4): the tasks that act on them say so.

**Files:**
- Create: `tests/mech/test_w2_mount_cut.py`.

**Interfaces:**
- *Consumes:* `aicad.Cut`, `Tool`, `kernel.export.export(result, "step" | "stl", each=True)`, `build_file`.
- *Produces:* the pin Task 3's `MountCut` rests on; Decision 1.

- [ ] **Step 1: Write the tests.**

Create `tests/mech/test_w2_mount_cut.py`:

```python
"""W2 Task 1 (spec §2's "unsure", §10 task 1): an assembly's `Cut` reaches its target as exported and as linted, so a
clip's mount can be a `Cut` of its host, as `wood.butt_hinge`'s mortises are. Measured while planning: a machined
plate's STEP and a printed plate's STL, each written by `aicad export --each`, carry the cut, and the body lints read
it (a printed plate's back pocket is a 90deg overhang, its roof a bridge). Pinned here, so a change that cut only the
placed body, not the exported or linted one, fails before W2's mounts rest on it."""
import math
import struct
from pathlib import Path

import pytest

from aicad.kernel.export import export
from aicad.project import build_file

RIG = '''from aicad import *


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(100 * mm, 60 * mm, 12 * mm)


class PrintedPlate(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 6 * mm)


class Mount(Tool):
    """A push mount's hole and back pocket, its origin on the host's top face: a 6.5mm hole through, and a 10.9mm
    pocket from 12mm under the face up to a 3.5mm web (the fir tree's thickest panel)."""

    def build(self):
        self.hole = Cylinder(3.25 * mm, 20 * mm).at(0 * mm, 0 * mm, -19 * mm)
        self.pocket = Cylinder(5.45 * mm, 8.5 * mm).at(0 * mm, 0 * mm, -12 * mm)


class Rig(Assembly):
    def build(self):
        self.plate = Plate()
        self.mount = Mount().at(20 * mm, 0 * mm, 12 * mm)
        self.cut = Cut(self.plate, by=self.mount)
        self.pplate = PrintedPlate().at(0 * mm, 100 * mm, 0 * mm)
        self.pmount = Mount().at(0 * mm, 100 * mm, 6 * mm)
        self.pcut = Cut(self.pplate, by=self.pmount)


__main_part__ = Rig
'''
HOLE, POCKET = math.pi * 3.25 ** 2, math.pi * 5.45 ** 2  # mm²


@pytest.fixture(scope="module")
def rig(tmp_path_factory):
    root = tmp_path_factory.mktemp("w2cut")
    (root / "project.toml").write_text('[project]\nprocess = "cnc"\nmaterial = "aluminium_6061"\n')
    (root / "parts").mkdir()
    (root / "parts" / "rig.py").write_text(RIG)
    return root, build_file("parts/rig.py", root=root)


def _step_volume(path) -> float:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.STEPControl import STEPControl_Reader

    reader = STEPControl_Reader()
    reader.ReadFile(str(path))
    reader.TransferRoots()
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(reader.OneShape(), props)
    return props.Mass()


def _stl_volume(path) -> float:
    data = path.read_bytes()
    count = struct.unpack("<I", data[80:84])[0]
    total = 0.0
    for i in range(count):
        a, b, c = (struct.unpack("<3f", data[84 + i * 50 + 12 * k:96 + i * 50 + 12 * k]) for k in (1, 2, 3))
        total += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
                  + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
    return total


def test_a_machined_hosts_step_carries_its_cut(rig, tmp_path):
    """The 12mm plate: the hole through its 3.5mm web, the pocket the 8.5mm under it."""
    root, result = rig
    out = export(result, "stl", out_dir=tmp_path, each=True)
    [step] = [f for f in out["files"] if f["part"] == "rig.plate"]
    assert step["format"] == "step" and step["process"] == "cnc"
    removed = HOLE * 3.5 + POCKET * 8.5
    assert _step_volume(step["path"]) == pytest.approx(100 * 60 * 12 - removed, abs=0.01)


def test_a_printed_hosts_stl_carries_its_cut(rig, tmp_path):
    root, result = rig
    out = export(result, "stl", out_dir=tmp_path, each=True)
    [stl] = [f for f in out["files"] if f["part"] == "rig.pplate"]
    """The 6mm plate: the hole through its 3.5mm web, the pocket the 2.5mm under it (a mesh: within its chords)."""
    whole, removed = 60 * 40 * 6, HOLE * 3.5 + POCKET * 2.5
    got = _stl_volume(Path(stl["path"]))
    assert got == pytest.approx(whole - removed, abs=0.05 * removed), (got, whole - removed)


def test_the_hosts_lints_read_the_cut(rig):
    """A printed plate's back pocket, printed from its back, is a 90deg overhang: the lint reads the cut body."""
    _, result = rig
    [d] = [d for d in result.diagnostics if d.code == "potential-overhang"]
    assert d.path == "rig.pplate" and "rig.pcut.cut_by[pmount]" in d.message, d.message
```


- [ ] **Step 2: Run them.** `uv run pytest tests/mech/test_w2_mount_cut.py -q -p no:randomly`. Expected: 3 passed (on master as it is). If one fails, the `Cut` route is not sound: stop and report (the spec's fallback, `Holes(hole.clip(spec))`, replaces Task 3's `MountCut`).

- [ ] **Step 3: Commit.** `git add tests/mech/test_w2_mount_cut.py && git commit -m "W2 Task 1: the Cut reaches the exported and linted host (pinned before W2's mounts rest on it)"` (with the `Co-Authored-By` line).

---

### Task 2: The catalogue: `ClipSpec`, `TieSpec`, the rows, your own, `aicad catalog clip` and `tie` (model: standard)

Spec §1. Eight families (push, adhesive base, screw base, one-piece adhesive clip, P- and D-clip, edge, T-slot, tie slot), each a row of `FAMILIES` naming the fields a row of your own must give and how the cable sits ("rests": a tie draws it onto the seat, its axis H + D/2; "bore": held in the opening at `axis_fixed`). The rows and ties of the research's `clip_catalogue.md`, each value sourced; where HT's 150-15493 sheet contradicts itself (panel 1.0–3.5 in its fields, 0.6–3.0 in its text) the intersection, citing both; MB5A's adhesive window (−18 to +66 °C) kept apart from the product's (−40 to +85). aicad's own assumptions are labelled typical sources (Decision 10). A row's dimensions are flattened for the catalog line (`footprint_along`, `hole_min`, ...); `footprint` and `behind` are two sizes in no order, every other pair a window (min or None, max), its min at most its max. Lookups: `aicad catalog clip` lists the clips, `aicad catalog tie` the ties; the clip kind's multi-word names are phrases (`"tie mount"`, `"fir tree"`, `"push mount"`), so "tie" alone finds the ties, not every tie mount.

**Files:**
- Create: `src/aicad/parts/clip_data.py`.
- Modify: `src/aicad/parts/__init__.py` (export the kinds, `CLIPS`, `TIES`, `clip`, `tie` and every row), `src/aicad/catalog/__init__.py` (`all_items` takes `clip_data.ITEMS`), `src/aicad/catalog/kinds.py` (`KIND_QUERIES`: `"clip": "tie mount"`, `"tie": "cable tie"`), `src/aicad/replies.py` (the "your own" hints for the two kinds).
- Create (tests): `tests/parts/test_w2_catalog.py`, `tests/parts/test_fuzz_w2_catalog.py`.
- Run also: `tests/test_catalog.py`, `tests/test_catalog_discovery.py`, `tests/parts/test_catalog.py`, `tests/parts/test_w1_catalog.py`, `tests/test_meta.py`.

**Interfaces:**
- *Consumes:* `aicad.parts.data`'s `_BoughtIn`, `Source`, `sourced`, `Factor`; `aicad.catalog.data`'s screws (`M3`, `M4`).
- *Produces:* `TieSpec`, `ClipSpec` (`.seat`, `.axis_fixed`, `.extra()`, `.values()`), `FAMILIES`, `CLIPS`, `TIES`, `clip()`, `tie()`, `ITEMS`, the rows; Task 3's `Clip` and every rule read them.

A source's name and a row's name share `aicad.parts`' namespace (`globals().update`), so the sources that would collide with a row are named for their page (`HT_MB3A_PAGE`, `HT_MB5A_PAGE`, `HT_T50R_SHEET`, `HT_T18R_RS`).

- [ ] **Step 1: Write the failing tests.**

Create `tests/parts/test_fuzz_w2_catalog.py`:

```python
"""Fuzzing W2's catalogue (spec §1, pure): a clip or tie of your own.

- Any well-formed row of your own is taken, each of its lengths labelled given (a typical Source titled with your
  text), each window kept (min ≤ max, min None where you leave it unpublished), and its `values()` lists every half.
- Any malformed window (min over max, a length of 0 or under, a number with no unit) is refused at your line as a
  `PartError` naming the field, never another exception.
- Every seeded row: each value names a source of a known kind, each window min ≤ max, a bore's axis over its face."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.core.units import mm
from aicad.parts import CLIPS, TIES, ClipSpec, PartError, TieSpec
from aicad.parts import clip_data as cd

sizes = st.floats(0.1, 80, allow_nan=False)


@given(sizes, sizes, sizes, sizes, st.booleans())
def test_a_well_formed_base_of_your_own_is_taken_and_labelled(a, b, h, g, open_min):
    lo, hi = sorted((a, b))
    mine = ClipSpec(name="MINE", family="adhesive_base", footprint=(a * mm, b * mm), height=h * mm, tie_max=g * mm,
                    bundle=(None if open_min else lo * mm, hi * mm), source="my sheet")
    values = mine.values()
    assert {"footprint_along", "footprint_across", "height", "tie_max", "bundle_max", "width"} <= set(values)
    assert ("bundle_min" in values) is not open_min
    assert all(v.typical and v.source.title == "my sheet" for v in values.values())
    assert mine.width.value == pytest.approx(a) and mine.bundle[1].value == pytest.approx(hi)


bad = st.one_of(st.floats(-50, 0), st.just(float("nan")), st.just(float("inf")))


@given(st.sampled_from(["hole", "panel", "bundle", "edge"]), sizes, sizes,
       st.sampled_from(["swapped", "zero", "plain", "short"]))
def test_a_malformed_window_is_refused_naming_it(what, a, b, how):
    lo, hi = sorted((a, b))
    if how == "swapped" and lo == hi:
        hi += 1
    window = {"swapped": (hi * mm, lo * mm), "zero": (0 * mm, hi * mm), "plain": (lo, hi), "short": (hi * mm,)}[how]
    args = {"hole": (6 * mm, 7 * mm), "panel": (None, 3 * mm)}
    args[what] = window
    with pytest.raises(PartError, match=rf"ClipSpec X: {what} is \(min, max\)"):
        ClipSpec(name="X", family="push", **args)


@given(bad)
def test_a_bad_length_is_refused(value):
    with pytest.raises(PartError, match=r"TieSpec X: width is a length over 0"):
        TieSpec("X", value * mm, 1 * mm)
    with pytest.raises(PartError, match=r"ClipSpec X: footprint is \(along, across\), two lengths over 0"):
        ClipSpec(name="X", family="adhesive_base", footprint=(value * mm, 20 * mm), height=4 * mm, tie_max=4 * mm)


def test_every_seeded_row_names_its_sources_and_keeps_its_windows():
    for spec in (*CLIPS.values(), *TIES.values()):
        for name, value in spec.values().items():
            assert value.source.kind in ("maker", "public", "typical", "standard"), (spec.name, name)
        for what in cd._PAIRS:
            pair = getattr(spec, what, None)
            if pair is not None:
                assert pair[0] is None or pair[0].value <= pair[1].value, (spec.name, what)
        if isinstance(spec, ClipSpec) and spec.seat == "bore":
            assert spec.axis_fixed > 0, spec.name
```

Create `tests/parts/test_w2_catalog.py`:

```python
"""Clips and ties in the catalogue (W2 spec §1): each seeded row's windows as the research gives them, every value with
its source (a sheet that contradicts itself intersected, an unpublished value aicad's own and labelled assumed), the
families' seats, a clip or tie of your own (its plain values labelled given, a field its family needs refused at the
line), and `aicad catalog clip` and `tie`."""
import pytest

from aicad.catalog import lookup
from aicad.core.units import mm
from aicad.parts import CLIPS, TIES, ClipSpec, PartError, TieSpec, clip, clip_data as cd, tie

PUSH = [  # (row, hole min, hole max, panel min, panel max): the research's table (HT TDS; Panduit B2.18)
    ("HT_157_04130", 6.1, 6.9, 0.7, 3.5), ("HT_150_15493", 5.7, 6.3, 1.0, 3.0), ("HT_156_00235", 8.0, 8.5, 1.5, 4.0),
    ("HT_151_00229", 6.25, 6.55, 3.0, 3.0), ("PANDUIT_PBMS_H25", 6.4, 6.4, None, 3.2)]


@pytest.mark.parametrize("name, h0, h1, p0, p1", PUSH)
def test_the_push_mounts_windows(name, h0, h1, p0, p1):
    c = clip(name)
    assert c.family == "push" and (c.hole[0].value, c.hole[1].value) == (h0, h1)
    assert (None if c.panel[0] is None else c.panel[0].value, c.panel[1].value) == (p0, p1)
    assert c.hole[1].source.kind in ("maker", "public") and not c.hole[1].typical
    assert c.behind[0].value == pytest.approx(h1 + 4) and c.behind[1].value == 15  # aicad's own, assumed
    assert c.behind[0].typical and c.behind[0].source.note.startswith("assumed:")
    assert c.height.typical and c.seat == "rests"  # the head: aicad's own (no drawing read)


def test_a_sheet_that_contradicts_itself_is_intersected():
    """HT 150-15493 gives 1.0-3.5 in its fields and 0.6-3.0 in its text: 1.0-3.0, citing both (spec §1)."""
    c = clip("HT_150_15493")
    assert (c.panel[0].value, c.panel[1].value) == (1.0, 3.0)
    assert "intersection" in c.panel[1].source.where and "0.6-3.0" in c.panel[1].source.where
    assert clip("PANDUIT_PBMS_H25").panel[0] is None  # no lower limit published: unknown, never 0


BASES = [  # (row, family, W, L, H, G, fixing): HT MB catalogue, MB3A and MB4A3 pages; HT TDS for the screw bases
    ("HT_MB3A", "adhesive_base", 19, 19, 3.8, 4.1, 3.1), ("HT_MB4A", "adhesive_base", 28, 28, 4.7, 5.4, 4.0),
    ("HT_MB5A", "adhesive_base", 37.7, 37.7, 7.1, 8.9, None), ("HT_MB3APT_A", "adhesive_base", 19, 19, 3.8, 4.4, 3.1),
    ("HT_MB2", "screw_base", 12.5, 20.5, 3.3, None, 5.0), ("HT_MB4", "screw_base", 28, 28, 6.5, None, 4.2),
    ("HT_MB5", "screw_base", 38, 38, 8.0, None, 4.7)]


@pytest.mark.parametrize("name, family, w, l, h, g, fixing", BASES)
def test_the_bases(name, family, w, l, h, g, fixing):
    c = clip(name)
    assert c.family == family and (c.footprint[0].value, c.footprint[1].value, c.height.value) == (w, l, h)
    assert (c.tie_max is None and g is None) or c.tie_max.value == g
    assert (c.fixing is None and fixing is None) or c.fixing.value == fixing
    assert c.width.value == w and c.seat == "rests"  # along the cable: its footprint's first side
    assert c.screw == ("M4" if family == "screw_base" else None)


def test_the_adhesives_own_window_is_kept_apart_from_the_products():
    """MB5A: the product -40 to +85 °C, its adhesive -18 to +66 °C (HT's MB5A page; the fact-check's item 1)."""
    c = clip("HT_MB5A")
    assert [t.value for t in c.temp] == [-40, 85] and [t.value for t in c.adhesive_temp] == [-18, 66]
    assert c.adhesive_temp[0].source is cd.HT_MB5A_PAGE and clip("HT_MB3APT_A").adhesive == "acrylate"


@pytest.mark.parametrize("name, most, axis", [("HT_RB5", 5, 3.5), ("HT_RB8", 8, 7.5), ("HT_RB14", 14, 9),
                                              ("HT_RB20", 20, 15)])
def test_the_one_piece_clips_hold_their_bundle_in_their_opening(name, most, axis):
    c = clip(name)
    assert c.family == "adhesive_clip" and c.bundle[1].value == most and c.reopenable and c.seat == "bore"
    assert c.axis_fixed == pytest.approx(axis)  # its height less half its widest bundle (aicad's reading)


def test_the_p_clips():
    assert [clip(n).fixing.value for n in ("HT_4D15", "HT_6D15", "HT_8D15")] == [4.0, 6.0, 8.0]
    n6 = clip("RICHCO_N6")
    assert (n6.opening.value, n6.fixing.value, n6.strap.value) == (9.53, 4.37, 1.6)
    assert n6.axis_fixed == pytest.approx(1.6 + 9.53 / 2) and n6.opening.source.kind == "public"
    d = clip("HT_4D15")
    assert d.strap.typical and d.strap.source.note.startswith("assumed:")  # HT publishes no strap


def test_the_edge_and_t_slot_clips():
    assert [(clip(n).edge[0].value, clip(n).edge[1].value) for n in
            ("HT_151_00982", "HT_151_01699", "HT_156_01546", "HT_T50REC9SD", "HT_EC1640")] == \
        [(1.0, 3.0), (1.5, 2.0), (0.5, 2.5), (1.0, 3.0), (1.6, 4.0)]
    assert clip("HT_151_01699").edge_height.value == 9.0 and clip("HT_151_01699").edge_height.typical
    assert (clip("MISUMI_HFCN5").slot.value, clip("MISUMI_HFCN6").slot.value) == (6, 8)
    assert clip("MISUMI_HFCN5").seat == "rests" and clip("MISUMI_HFCC6").seat == "bore"
    assert clip("MISUMI_HFCC6").axis_fixed == 12.5


def test_the_ties():
    t50, t18 = tie("HT_T50R"), tie("HT_T18R")
    assert (t50.width.value, t50.thickness.value, t50.loop.value) == (4.6, 1.2, 225)
    assert (t50.bundle[0].value, t50.bundle[1].value) == (1.5, 50)
    assert (t18.width.value, t18.loop.value, t18.bundle) == (2.5, 80, None)
    assert "unverified" in t18.width.source.note and t18.thickness.source is cd.NOPSCAD


def test_every_family_has_a_row():
    assert {c.family for c in CLIPS.values()} == set(cd.FAMILIES)


def test_a_clip_and_a_tie_of_your_own():
    """Spec §1's example: its plain values labelled given; a field its family needs refused at the line, naming it."""
    mine = ClipSpec(name="MY_BASE", family="adhesive_base", footprint=(20 * mm, 20 * mm), height=4 * mm,
                    tie_max=4.8 * mm, width=20 * mm, source="its datasheet")
    assert mine.height.source.title == "its datasheet" and mine.height.typical and mine.footprint[0].typical
    assert mine.temp is None and mine.seat == "rests"  # a field only one rule needs: that rule says "not checked"
    with pytest.raises(PartError, match=r"ClipSpec MY_BASE: a adhesive_base clip needs tie_max= \(tie_max=5.4\*mm\): "
                                        r"its widest tie \(G\)"):
        ClipSpec(name="MY_BASE", family="adhesive_base", footprint=(20 * mm, 20 * mm), height=4 * mm)
    with pytest.raises(PartError, match=r"family is one of push, adhesive_base, .*, got 'glue'"):
        ClipSpec(name="X", family="glue")
    with pytest.raises(PartError, match=r"hole is \(min, max\), lengths over 0, min no more than max"):
        ClipSpec(name="X", family="push", hole=(7 * mm, 6 * mm), panel=(None, 3 * mm))
    t = TieSpec("MY_TIE", 3.6 * mm, 1.2 * mm, (1.5 * mm, 35 * mm), 180, source="its datasheet")
    assert t.loop.value == 180 and t.loop.source.title == "its datasheet" and t.bundle[1].typical


def test_unknown_names_list_the_rows_and_the_form():
    with pytest.raises(PartError, match=r"Clip 'MB4A': aicad.parts has HT_157_04130, .* \(aicad catalog clip\); a "
                                        r"part of your own is ClipSpec\(name="):
        clip("MB4A")
    with pytest.raises(PartError, match=r"Tie 'T50': aicad.parts has HT_T50R, HT_T18R \(aicad catalog tie\)"):
        tie("T50")


def test_the_catalog_finds_them():
    """`aicad catalog clip` lists the clips, `tie` the ties alone (a "tie mount" is a phrase: whole), `cable` no clip."""
    assert set(CLIPS) <= {getattr(i, "name", None) for i in lookup("clip")}
    assert {getattr(i, "name", None) for i in lookup("tie")} == {*TIES, "TIE_SLOT"}  # by name, the printed slot
    assert not any(isinstance(i, ClipSpec) for i in lookup("cable"))
    assert {i.name for i in lookup("fir tree") if isinstance(i, ClipSpec)} >= {"HT_157_04130"}
    assert {i.name for i in lookup("tie mount")} == set(CLIPS)
    values = clip("HT_MB4A").values()
    assert values["footprint_along"].value == 28 and values["height"].value == 4.7  # each window's half by name
```


- [ ] **Step 2: Run them.** `uv run pytest tests/parts/test_w2_catalog.py tests/parts/test_fuzz_w2_catalog.py -q -p no:randomly`. Expected: errors at collection (`ImportError: cannot import name 'ClipSpec'`).

- [ ] **Step 3: Implement.**

Create `src/aicad/parts/clip_data.py`:

```python
"""Cable clips and the ties that hold cables to them (W2 spec §1): eight families of bought clip, each a row of fit
windows (the bundle it holds, the tie it takes, the hole, panel, edge or slot it mounts in), its envelope, its
material and temperature window, every value with its source. Makers publish windows, not holding strengths, so a
clip is chosen and checked by geometry; strength is advice (`cables_ok`'s `hold`).

The numbers come from docs/superpowers/research/reports/Cable clips and their mounts.md and its notes
(clip_catalogue.md, mount_features.md, support_spacing.md), retrieved and fact-checked 2026-10-14.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field, fields
from typing import ClassVar

from aicad.cards._core import Source, Sourced, sourced
from aicad.core.units import Quantity, mm, value_text
from aicad.errors import caller_source
from aicad.parts.data import PartError, _BoughtIn, _refuse
from aicad.parts.drive_data import Factor

# --- sources --------------------------------------------------------------------------------------------------------


def _tds(article: str, what: str) -> Source:
    return Source(f"HellermannTyton TDS {article}", what, "maker",
                  url=f"https://www.hellermanntyton.com/shared/assets/TDS_{article}_com.pdf")


HT_04130 = _tds("157-04130", "T50SOSFT6E3 fir tree: hole 6.1-6.9, panel 0.7-3.5, bundle 1.0-35, tie 4.7, 150N, "
                "-40 to +105 °C")
HT_15493 = Source("HellermannTyton TDS 150-15493", "T80RSFT arrowhead: hole 5.7-6.3; panel 1.0-3.5 in its fields and "
                  "0.6-3.0 in its text (the intersection, 1.0-3.0, taken); bundle 7.0-45, tie 4.6, 355N", "maker",
                  url="https://www.hellermanntyton.com/shared/assets/TDS_150-15493_com.pdf",
                  note="the sheet contradicts itself: aicad takes the intersection of its two readings (spec §1)")
HT_00235 = _tds("156-00235", "T50RFT8GSD PA46 fir tree: hole 8.0-8.5, panel 1.5-4.0, bundle 1.0-45, tie 4.6, 225N, "
                "-40 to +130 °C")
HT_00229 = Source("HellermannTyton TDS 151-00229", "PBM push button: hole 6.25-6.55, panel 3.0 (also shown 3.2: the "
                  "lower, 3.0, both its minimum and maximum), 6.6 x 10.7 x 10.2, -40 to +85 °C", "maker",
                  url="https://www.hellermanntyton.com/shared/assets/TDS_151-00229_com.pdf",
                  note="its tie (up to 5.0mm, 0.2in) is from HT's US page title, not the TDS: unverified")
PANDUIT_B218 = Source("Panduit catalogue B2.18 (a distributor's copy)", "PBMS-H25 push button: a 0.250in (6.4mm) hole, "
                      "panel up to 0.125in (3.2mm), no lower limit; miniature to standard ties", "public",
                      url="https://www.expresselectrical.co.uk/files//f722647b-3877-4af7-8ab8-aac700d723f1/"
                          "Panduit%20Push%20Button%20Cable%20Tie%20Mounts.pdf",
                      note="a distributor's copy of the maker's page: no hole tolerance, no lower panel limit")
HT_MB = Source("HellermannTyton MB series catalogue page", "adhesive tie mounts: MB3A 19 x 19 x 3.8 G 4.1, MB4A 28 x "
               "28 x 4.7 G 5.4, MB5A 37.7 x 37.7 x 7.1 G 8.9; synthetic rubber on PE foam", "maker",
               url="https://www.hellermanntyton.com/shared/assets/PDP_PS_MB_Series__co_uk.pdf",
               note="'subject to technical changes'")
HT_MB3A_PAGE = Source("HellermannTyton UK, MB3A (151-28320)", "fixing hole 3.1, F 13.2; adhesive -40 to +60 °C",
                      "maker", url="https://www.hellermanntyton.co.uk/products/cable-tie-mounts/mb3a/151-28320")
HT_MB4A3 = Source("HellermannTyton UK, MB4A3 (151-28430)", "fixing hole 4.0, F 20.2 (the MB4A's footprint)", "maker",
                  url="https://www.hellermanntyton.co.uk/products/cable-tie-mounts/mb4a3/151-28430",
                  note="the MB4A's fixing hole is read from its acrylate twin's page, the same footprint")
HT_MB5A_PAGE = Source("HellermannTyton UK, MB5A (151-28602)", "product -40 to +85 °C; its adhesive -18 to +66 °C",
                      "maker", url="https://www.hellermanntyton.co.uk/products/cable-tie-mounts/mb5a/151-28602")
HT_MB3APT = Source("HellermannTyton UK, MB3APT-A SolidTack (151-02244)", "19 x 19 x 3.8, G 4.4, fixing hole 3.1, F "
                   "13.2; acrylate on acrylic foam, -40 to +85 °C", "maker",
                   url="https://www.hellermanntyton.co.uk/products/cable-tie-mounts/mb3apt-a/151-02244")
HT_SCREW = Source("HellermannTyton TDS 151-00858, 151-00564, 151-00567", "MB2 12.5 x 20.5 x 3.3, hole 5.0; MB4 28 x 28 "
                  "x 6.5, hole 4.2; MB5 38 x 38 x 8.0, hole 4.7; each an M4 screw; PA66, -40 to +85 °C; no G "
                  "published", "maker", url="https://www.hellermanntyton.com/shared/assets/TDS_151-00564_com.pdf")
HT_RB = Source("HellermannTyton RB series catalogue page", "self-adhesive clips: RB5 19 x 19 x 6 (bundle up to 5), RB8 "
               "25 x 25 x 11.5 (8), RB14 27.4 x 33.2 x 16 (14), RB20 27 x 33 x 25 (20); -40 to +60 °C; 'can be "
               "re-opened and reused easily'", "maker",
               url="https://www.hellermanntyton.com/shared/assets/PDP_PS_RB_Series_co_uk.pdf")
HT_DCLIP = Source("HellermannTyton TDS 211-70001, 211-70101, 211-70203", "4D15, 6D15, 8D15 D-clips: bundle 15, hole "
                  "4.0, 6.0, 8.0; 15 wide, 25 long; POM, -40 to +90 °C", "maker",
                  url="https://www.hellermanntyton.com/shared/assets/TDS_211-70001_com.pdf")
OLANDER = Source("Olander, Essentra (Richco) N-4, N-6, N-8B", "P-clamps: opening 6.35, 9.53, 12.70; hole 5.18, 4.37, "
                 "5.18; width 12.7, 9.53, 12.7; strap 1.6; nylon", "public", url="https://www.olander.com/items/N-4",
                 note="a distributor's pages: Essentra's own blocked a read")
HT_EDGE = Source("HellermannTyton edge clips", "the EdgeClip Mini works from a 6.0mm edge height, the two-part EC5 "
                 "from 9.0mm", "maker", url="https://www.hellermanntyton.co.uk/competences/cable-clips-for-edges")
HT_00982 = Source("HellermannTyton 151-00982 datasheet", "edge 1.0-3.0, bundle 5.0-7.59, 13 wide", "maker",
                  url="https://res.cloudinary.com/iwh/image/upload/q_auto,g_center/assets/1/26/"
                      "HellermannTyton_151-00982_Datasheet_0526.pdf")
HT_01699 = Source("HellermannTyton 151-01699 datasheet", "edge 1.5-2.0", "maker",
                  url="https://res.cloudinary.com/iwh/image/upload/q_auto,g_center/assets/1/26/"
                      "HellermannTyton_151-01699_Datasheet_0526.pdf")
HT_01546 = Source("HellermannTyton 156-01546 datasheet", "two-piece, edge 0.5-2.5, its own 3.4mm tie", "maker",
                  url="https://res.cloudinary.com/iwh/image/upload/q_auto,g_center/assets/1/26/"
                      "HellermannTyton_156-01546_Datasheet_0526.pdf")
HT_00551 = _tds("156-00551", "T50REC9SD two-piece edge clip: edge 1.0-3.0, bundle 5-50, tie 4.6 wide, 225N, foot 14.0")
HT_02866 = _tds("151-02866", "EC1640 edge clip: edge 1.6-4.0, 15 long, 13.3 high, -40 to +110 °C")
MISUMI = Source("Misumi FA catalogue 2014, p.2-781", "HFCN (tie anchor) and HFCC (cable clamp) push-in clips for HFS5 "
                "(slot 6) and HFS6 (slot 8): heads read from the drawing, HFCN5 18 across x 14, HFCN6 25 x 19; HFCC5 "
                "12 / 18, HFCC6 16 / 25", "maker", url="https://vn.misumi-ec.com/pdf/fa/2014/p2_781.pdf",
                note="sizes read off the drawing (the research's reading); HFCC's smaller circle taken as its bore")
HT_T50R_SHEET = Source("HellermannTyton T50R (111-04878) datasheet", "4.6 x 1.2mm, bundle 1.5-50, 225N minimum loop "
                 "strength", "maker", url="https://res.cloudinary.com/iwh/image/upload/q_auto,g_center/assets/1/26/"
                                          "HellermannTyton_111-04878_Datasheet_0526.pdf")
HT_T18R_RS = Source("RS listings of HellermannTyton T18R (a search summary)", "2.5mm wide, 80N", "public",
                 note="unverified: the Mouser page did not open; the listings were seen in a search summary only")
NOPSCAD = Source("NopSCADlib zipties.scad", "a 2.5mm tie modelled 2.5 x 1.0mm", "public",
                 url="https://github.com/nophead/NopSCADlib/blob/master/vitamins/zipties.scad",
                 note="a modelling library's figure, not a maker's: the T18R's thickness")
NELCO = Source("Nelco cable tie mounts", "a moulded mount's slot for a standard tie: 4.8 x 1.5mm (the tie plus 0.2mm "
               "wide and 0.3mm high)", "maker", url="https://www.nelcoproducts.com/product/cable-tie-mounts-8-screw/")
AICAD_HEAD = Source("aicad's own push-mount head", "a push mount's head above the panel: the hole's maximum plus 6mm "
                    "across, 6mm high, the cable resting on it", "typical",
                    note="assumed: no drawing of these heads was read (the research's gap); measure yours and give a "
                         "ClipSpec of your own")
AICAD_BEHIND = Source("aicad's own envelope behind the panel", "a cylinder the hole's maximum plus 4mm across and 15mm "
                      "long", "typical",
                      note="assumed: makers mostly publish no envelope behind the panel (spec §1)")
AICAD_EDGE = Source("aicad's own edge-clip sizes", "where a row's height or width is unpublished: 13.3mm high and 15mm "
                    "along the edge (EC1640's, the largest read), an edge height of 9.0mm (HT's larger published "
                    "minimum)", "typical",
                    note="assumed: the conservative of the published figures (spec §1: the conservative value)")
AICAD_STRAP = Source("aicad's own P-clip strap", "1.6mm, Richco's (the only strap published)", "typical",
                     note="assumed: HT publishes no strap for its D-clips")
AICAD_HFCC = Source("aicad's own HFCC height", "as its HFCN twin's (14mm, 19mm)", "typical",
                    note="assumed: the drawing gives no height for the clamp ring")
AICAD_TIE_SLOT = Source("aicad's own printed tie slot", "two slots the tie's section plus Nelco's margin and aicad's "
                        "0.2mm allowance (+0.4mm wide, +0.5mm high), a bundle's width apart, the bridge between them",
                        "typical", note="derived: Nelco's moulded margin plus `[fits] hole` (W2 spec §3)")

# --- the kinds ------------------------------------------------------------------------------------------------------

# Each family's mount window (W2 spec §1, §3): the fields a row of your own must give, and how its cable sits on it:
# "rests" (a tie draws the cable onto its seat: the axis H + D/2 over the face) or "bore" (the clip holds it in its
# opening, the axis fixed).
FAMILIES = {
    "push": (("hole", "panel"), "rests"),
    "adhesive_base": (("footprint", "height", "tie_max"), "rests"),
    "screw_base": (("footprint", "height", "fixing"), "rests"),
    "adhesive_clip": (("footprint", "height", "bundle"), "bore"),
    "p_clip": (("opening", "fixing", "width"), "bore"),
    "edge": (("edge",), "rests"),
    "t_slot": (("slot", "height", "head"), "rests"),
    "tie_slot": ((), "rests"),
}
_PAIRS = ("footprint", "bundle", "hole", "panel", "behind", "edge")  # (a, b) lengths; `values()` lists each half
_HALVES = {"footprint": ("along", "across"), "bundle": ("min", "max"), "hole": ("min", "max"),
           "panel": ("min", "max"), "behind": ("across", "long"), "edge": ("min", "max")}
_LENGTHS = ("width", "height", "tie_max", "fixing", "opening", "strap", "edge_height", "slot", "head")


@dataclass(frozen=True, repr=False)
class TieSpec(_BoughtIn):
    """A cable tie (W2 spec §1): `width` and `thickness` its strap's section, `bundle` (min, max) the bundles it closes
    round (None: unpublished, not checked), `loop` its minimum loop strength in N (a `Factor`; None: unpublished).
    Your own's plain values are labelled given (a typical Source titled with `source=`), as a `CableSpec`'s are."""

    kind: ClassVar[str] = "tie"
    aliases: ClassVar[tuple[str, ...]] = ("tie", "cable tie", "zip tie", "tie wrap")

    name: str
    width: Quantity
    thickness: Quantity
    bundle: tuple | None = None
    loop: Factor | float | None = None
    source: str = field(default="", compare=False)

    def __post_init__(self):
        source = caller_source()
        _name(self, "TieSpec", source)
        given = _given(self.source, "your own tie")
        for what in ("width", "thickness"):
            _length(self, "TieSpec", what, getattr(self, what), given, source, required=True)
        _pair(self, "TieSpec", "bundle", given, source)
        _loop(self, "TieSpec", given, source)

    def values(self) -> dict:
        return _flat(self)

    @property
    def part(self) -> str:
        return f'Clip(..., tie="{self.name}")'

    def extra(self) -> dict:
        out = {"loop": "unpublished" if self.loop is None else f"{self.loop.value:g}N ({self.loop.source.title})"}
        if self.bundle is None:
            out["bundle"] = "unpublished: not checked"
        return out


@dataclass(frozen=True, repr=False)
class ClipSpec(_BoughtIn):
    """A cable clip (W2 spec §1): its `family` (`FAMILIES`), `width` its length along the cable (the straight the cable
    keeps through it), `height` its seat over the mounting face (a tie over a base rests the cable on it: the axis is
    height + D/2), `footprint` (along, across) on the face; `bundle` (min, max) the bundle it holds (a tie-based row's
    comes from its tie unless it gives its own), `tie_max` (G, the widest tie), `tie` its own tie's name; a push mount's
    `hole` and `panel` windows ((min or None, max): None where unpublished) and its envelope `behind` the panel (across,
    long); a base's or a P-clip's `fixing` hole and `screw` (the maker's, else aicad's clearance table picks one); a
    P-clip's `opening` and `strap`; an edge clip's `edge` window and `edge_height`; a T-slot clip's `slot` (the
    extrusion's slot width) and `head` (its head across); `loop` an integral tie's loop strength (N); `adhesive`, its
    `adhesive_temp` window and the product's `temp` (°C, `Factor`s); `material`; `reopenable`; `source` your own's text.
    Your own's plain values are labelled given; a field its family needs is refused at your line if left out, naming
    it (`bad-part`); a field only one rule needs leaves that rule "not checked"."""

    kind: ClassVar[str] = "clip"
    aliases: ClassVar[tuple[str, ...]] = ("clip", "p-clip", "d-clip")
    # whole phrases only (as a collet nut's): "tie" alone is a tie, "cable" alone a cable, not every clip
    phrases: ClassVar[tuple[str, ...]] = ("cable clip", "tie mount", "tie base", "push mount", "fir tree", "edge clip",
                                          "cable tie mount", "p clip")

    name: str
    family: str
    width: Quantity | None = None
    height: Quantity | None = None
    footprint: tuple | None = None
    bundle: tuple | None = None
    tie_max: Quantity | None = None
    tie: str | None = None
    hole: tuple | None = None
    panel: tuple | None = None
    behind: tuple | None = None
    fixing: Quantity | None = None
    screw: str | None = None
    opening: Quantity | None = None
    strap: Quantity | None = None
    edge: tuple | None = None
    edge_height: Quantity | None = None
    slot: Quantity | None = None
    head: Quantity | None = None
    loop: Factor | float | None = None
    adhesive: str | None = None
    adhesive_temp: tuple | None = None
    temp: tuple | None = None
    material: str = "nylon"
    reopenable: bool = False
    source: str = field(default="", compare=False)

    def __post_init__(self):
        source = caller_source()
        _name(self, "ClipSpec", source)
        if self.family not in FAMILIES:
            raise PartError(f"ClipSpec {self.name}: family is one of {', '.join(FAMILIES)}, got "
                            f"{value_text(self.family)}", source=source)
        given = _given(self.source, "your own clip")
        for what in _LENGTHS:
            _length(self, "ClipSpec", what, getattr(self, what), given, source)
        for what in _PAIRS:
            _pair(self, "ClipSpec", what, given, source)
        _loop(self, "ClipSpec", given, source)
        for what in ("adhesive_temp", "temp"):
            value = getattr(self, what)
            if value is None:
                continue
            ok = isinstance(value, (tuple, list)) and len(value) == 2 and all(
                isinstance(getattr(v, "value", v), (int, float)) for v in value)
            if not ok:
                raise PartError(f"ClipSpec {self.name}: {what} is (lowest, highest) in °C, as numbers ({what}=(-40, "
                                f"60)), got {value_text(value)}", source=source)
            object.__setattr__(self, what, tuple(v if isinstance(v, Factor) else Factor(float(v), given)
                                                 for v in value))
        for what in ("tie", "screw", "adhesive"):
            value = getattr(self, what)
            if value is not None and not isinstance(value, str):
                raise PartError(f"ClipSpec {self.name}: {what} is a name, text, got {value_text(value)}",
                                source=source)
        needs, _ = FAMILIES[self.family]
        for what in needs:
            if getattr(self, what) is None:
                raise PartError(f"ClipSpec {self.name}: a {self.family} clip needs {what}= ({_EXAMPLES[what]}): "
                                f"its {_WORDS[what]}", source=source)
        if self.family in ("adhesive_base", "screw_base", "adhesive_clip") and self.width is None:
            object.__setattr__(self, "width", self.footprint[0])  # along the cable: its footprint's first side

    def values(self) -> dict:
        return _flat(self)

    @property
    def part(self) -> str:
        return f'Clip("{self.name}", on=self.<part>, face="+z", at=xyz(...), along="x")'

    @property
    def seat(self) -> str:
        """How the cable sits in it: "rests" (a tie draws it onto the seat: its axis `height` + D/2 over the face) or
        "bore" (held in the opening: the axis fixed, `axis_fixed`)."""
        if self.family == "t_slot" and self.bundle is not None and self.tie is None and self.tie_max is None:
            return "bore"  # a clamp ring (HFCC), not a tie anchor
        return FAMILIES[self.family][1]

    @property
    def axis_fixed(self) -> float | None:
        """mm: a bore's axis over the face (`seat` "bore"): a P-clip's strap plus half its opening, a one-piece clip's
        height less half its widest bundle (aicad's reading: the cable's top at its top), a clamp ring's half its
        head (a ring standing on the face); None for a clip the cable rests on."""
        if self.seat != "bore":
            return None
        if self.family == "p_clip":
            strap = self.strap.value if self.strap is not None else STRAP.value
            return strap + self.opening.value / 2
        if self.family == "t_slot":
            return self.head.value / 2  # a clamp ring standing on the slot's face (assumed: the drawing's reading)
        return self.height.value - self.bundle[1].value / 2

    def extra(self) -> dict:
        out = {"family": self.family, "seat": "the cable rests on it: axis height + D/2" if self.seat == "rests" else
               f"held in its opening: axis {self.axis_fixed:g}mm over the face"}
        for what in ("tie", "screw", "adhesive"):
            if getattr(self, what):
                out[what] = getattr(self, what)
        for what in ("adhesive_temp", "temp"):
            value = getattr(self, what)
            if value is not None:
                out[what] = f"{value[0].value:g} to {value[1].value:g} °C ({value[0].source.title})"
        if self.loop is not None:
            out["loop"] = f"{self.loop.value:g}N ({self.loop.source.title})"
        if self.reopenable:
            out["reopenable"] = True
        return out


STRAP = sourced(1.6 * mm, AICAD_STRAP)  # a P-clip's strap where its row gives none
_EXAMPLES = {"hole": "hole=(6.1*mm, 6.9*mm)", "panel": "panel=(0.7*mm, 3.5*mm)",
             "footprint": "footprint=(28*mm, 28*mm)", "height": "height=4.7*mm", "tie_max": "tie_max=5.4*mm",
             "fixing": "fixing=4.2*mm", "behind": "behind=(10.9*mm, 15*mm)",
             "bundle": "bundle=(None, 8*mm)", "opening": "opening=9.5*mm", "width": "width=12*mm",
             "edge": "edge=(1.0*mm, 3.0*mm)", "slot": "slot=6*mm", "head": "head=18*mm"}
_WORDS = {"hole": "hole window (min or None, max)", "panel": "panel window (min or None, max)",
          "footprint": "footprint on the face (along the cable, across)", "height": "seat's height over the face",
          "tie_max": "widest tie (G)", "fixing": "fixing hole", "bundle": "bundle window (min or None, max)",
          "opening": "opening (bore)", "width": "length along the cable", "edge": "edge window (min, max)",
          "slot": "extrusion's slot width", "head": "head across"}


def _name(spec, kind: str, source) -> None:
    if not isinstance(spec.name, str) or not spec.name.strip():
        raise PartError(f"a {kind}'s name is its catalogue name, text (name=\"MY_CLIP\"), got {value_text(spec.name)}",
                        source=source)
    if not isinstance(spec.source, str):
        raise PartError(f"{kind} {spec.name}: source is your text naming where its values come from (source=\"its "
                        f"datasheet\"), got {value_text(spec.source)}", source=source)


def _given(text: str, what: str) -> Source:
    return Source(text or f"{what} (no source given)", "given with its spec", "typical", note="given with its spec")


def _length(spec, kind, what, value, given, source, required=False) -> None:
    if value is None and not required:
        return
    if not (isinstance(value, Quantity) and value.dim == "length" and math.isfinite(value.value) and value.value > 0):
        raise PartError(f"{kind} {spec.name}: {what} is a length over 0 ({what}=4*mm), got {value_text(value)}",
                        source=source)
    if not isinstance(value, Sourced):
        object.__setattr__(spec, what, sourced(value, given))


_SIZES = ("footprint", "behind")  # two sizes, both given, in no order; the others are windows (min, max)


def _pair(spec, kind, what, given, source) -> None:
    value = getattr(spec, what)
    if value is None:
        return
    sizes = what in _SIZES
    ok = isinstance(value, (tuple, list)) and len(value) == 2 and all(
        v is None or (isinstance(v, Quantity) and v.dim == "length" and math.isfinite(v.value) and v.value > 0)
        for v in value) and value[1] is not None and (
        all(v is not None for v in value) if sizes else (value[0] is None or value[0].value <= value[1].value))
    if not ok:
        words = (f"{what} is ({_HALVES[what][0]}, {_HALVES[what][1]}), two lengths over 0 ({_EXAMPLES.get(what, '')})"
                 if sizes else f"{what} is (min, max), lengths over 0, min no more than max (min None where "
                               f"unpublished: {what}=(None, 3.2*mm))")
        raise PartError(f"{kind} {spec.name}: {words}, got {value_text(value)}", source=source)
    object.__setattr__(spec, what, tuple(None if v is None else v if isinstance(v, Sourced) else sourced(v, given)
                                         for v in value))


def _loop(spec, kind, given, source) -> None:
    value = spec.loop
    if value is None or isinstance(value, Factor):
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not (math.isfinite(value) and value > 0):
        raise PartError(f"{kind} {spec.name}: loop is its loop strength in N, a number over 0 (loop=225), got "
                        f"{value_text(value)}", source=source)
    object.__setattr__(spec, "loop", Factor(float(value), given))


def _flat(spec) -> dict:
    """Its dimensions by name, a window's halves each (`hole_min`, `hole_max`), in field order."""
    out = {}
    for f in fields(spec):
        value = getattr(spec, f.name)
        if isinstance(value, Quantity):
            out[f.name] = value
        elif f.name in _PAIRS and value is not None:
            for half, v in zip(_HALVES[f.name], value):
                if v is not None:
                    out[f"{f.name}_{half}"] = v
    return out


# --- the rows -------------------------------------------------------------------------------------------------------

def _q(v, src):
    return None if v is None else sourced(v * mm, src)


def _w(lo, hi, src, lo_src=None):
    return (None if lo is None else sourced(lo * mm, lo_src or src), sourced(hi * mm, src))


def _temp(lo, hi, src):
    return (Factor(float(lo), src), Factor(float(hi), src))


TIES = {t.name: t for t in (
    TieSpec("HT_T50R", sourced(4.6 * mm, HT_T50R_SHEET), sourced(1.2 * mm, HT_T50R_SHEET), _w(1.5, 50, HT_T50R_SHEET),
            Factor(225.0, HT_T50R_SHEET)),
    TieSpec("HT_T18R", sourced(2.5 * mm, HT_T18R_RS), sourced(1.0 * mm, NOPSCAD), None, Factor(80.0, HT_T18R_RS)),
)}


def _push(name, hole, panel, src, *, bundle=None, tie_w=None, loop=None, temp=None, tie=None, material="nylon",
          panel_src=None):
    """A push mount: its head and the envelope behind its panel aicad's own where no drawing gives them."""
    lo, hi = hole
    across = hi + 6.0
    return ClipSpec(name, "push", width=_q(across, AICAD_HEAD), height=_q(6.0, AICAD_HEAD),
                    footprint=(_q(across, AICAD_HEAD), _q(across, AICAD_HEAD)),
                    bundle=None if bundle is None else _w(*bundle, src), tie_max=_q(tie_w, src), tie=tie,
                    hole=_w(lo, hi, src), panel=_w(*panel, panel_src or src),
                    behind=(_q(hi + 4.0, AICAD_BEHIND), _q(15.0, AICAD_BEHIND)),
                    loop=None if loop is None else Factor(float(loop), src),
                    temp=None if temp is None else _temp(*temp, src), material=material)


def _base(name, family, w, l, h, src, *, g=None, fixing=None, screw=None, fix_src=None, adhesive=None,
          adhesive_temp=None, temp=None, ad_src=None, material="nylon"):
    return ClipSpec(name, family, height=_q(h, src), footprint=(_q(w, src), _q(l, src)), tie_max=_q(g, src),
                    fixing=_q(fixing, fix_src or src), screw=screw, adhesive=adhesive,
                    adhesive_temp=None if adhesive_temp is None else _temp(*adhesive_temp, ad_src or src),
                    temp=None if temp is None else _temp(*temp, src), material=material)


def _clip(name, w, l, h, most, src):
    return ClipSpec(name, "adhesive_clip", height=_q(h, src), footprint=(_q(w, src), _q(l, src)),
                    bundle=(None, _q(most, src)), adhesive="synthetic rubber", adhesive_temp=_temp(-40, 60, src),
                    temp=_temp(-40, 60, src), reopenable=True)


def _pclip(name, opening, fixing, width, src, strap=None, temp=None, material="nylon"):
    return ClipSpec(name, "p_clip", width=_q(width, src), footprint=(_q(width, src), _q(opening + 10, src)),
                    bundle=(None, _q(opening, src)), opening=_q(opening, src), fixing=_q(fixing, src),
                    strap=_q(strap, src) if strap is not None else STRAP,
                    temp=None if temp is None else _temp(*temp, src), material=material)


def _edge(name, edge, src, *, bundle=None, width=None, height=None, tie_w=None, tie=None, loop=None):
    return ClipSpec(name, "edge", width=_q(width, src) if width else _q(15.0, AICAD_EDGE),
                    height=_q(height, src) if height else _q(13.3, AICAD_EDGE),
                    bundle=None if bundle is None else _w(*bundle, src), tie_max=_q(tie_w, src), tie=tie,
                    edge=_w(*edge, src), edge_height=_q(9.0, AICAD_EDGE),
                    loop=None if loop is None else Factor(float(loop), src))


def _tslot(name, slot, head, h, src, *, bore=None, h_src=None):
    return ClipSpec(name, "t_slot", width=_q(head, src), height=_q(h, h_src or src),
                    footprint=(_q(head, src), _q(head, src)), slot=_q(slot, src), head=_q(head, src),
                    bundle=None if bore is None else (None, _q(bore, src)), material="polyamide")


CLIPS = {c.name: c for c in (
    _push("HT_157_04130", (6.1, 6.9), (0.7, 3.5), HT_04130, bundle=(1.0, 35), tie_w=4.7, loop=150, temp=(-40, 105)),
    _push("HT_150_15493", (5.7, 6.3), (1.0, 3.0), HT_15493, bundle=(7.0, 45), tie_w=4.6, loop=355, temp=(-40, 105)),
    _push("HT_156_00235", (8.0, 8.5), (1.5, 4.0), HT_00235, bundle=(1.0, 45), tie_w=4.6, loop=225, temp=(-40, 130),
          material="pa46"),
    _push("HT_151_00229", (6.25, 6.55), (3.0, 3.0), HT_00229, tie_w=5.0, temp=(-40, 85)),
    _push("PANDUIT_PBMS_H25", (6.4, 6.4), (None, 3.2), PANDUIT_B218, tie_w=4.8),
    _base("HT_MB3A", "adhesive_base", 19, 19, 3.8, HT_MB, g=4.1, fixing=3.1, fix_src=HT_MB3A_PAGE,
          adhesive="synthetic rubber", adhesive_temp=(-40, 60), temp=(-40, 60), ad_src=HT_MB3A_PAGE),
    _base("HT_MB4A", "adhesive_base", 28, 28, 4.7, HT_MB, g=5.4, fixing=4.0, fix_src=HT_MB4A3,
          adhesive="synthetic rubber", adhesive_temp=(-40, 60), temp=(-40, 60)),
    _base("HT_MB5A", "adhesive_base", 37.7, 37.7, 7.1, HT_MB, g=8.9, adhesive="synthetic rubber",
          adhesive_temp=(-18, 66), temp=(-40, 85), ad_src=HT_MB5A_PAGE),
    _base("HT_MB3APT_A", "adhesive_base", 19, 19, 3.8, HT_MB3APT, g=4.4, fixing=3.1, adhesive="acrylate",
          adhesive_temp=(-40, 85), temp=(-40, 85)),
    _base("HT_MB2", "screw_base", 12.5, 20.5, 3.3, HT_SCREW, fixing=5.0, screw="M4", temp=(-40, 85), material="pa66"),
    _base("HT_MB4", "screw_base", 28, 28, 6.5, HT_SCREW, fixing=4.2, screw="M4", temp=(-40, 85), material="pa66"),
    _base("HT_MB5", "screw_base", 38, 38, 8.0, HT_SCREW, fixing=4.7, screw="M4", temp=(-40, 85), material="pa66"),
    _clip("HT_RB5", 19, 19, 6, 5, HT_RB), _clip("HT_RB8", 25, 25, 11.5, 8, HT_RB),
    _clip("HT_RB14", 27.4, 33.2, 16, 14, HT_RB), _clip("HT_RB20", 27, 33, 25, 20, HT_RB),
    _pclip("HT_4D15", 15, 4.0, 15, HT_DCLIP, temp=(-40, 90), material="pom"),
    _pclip("HT_6D15", 15, 6.0, 15, HT_DCLIP, temp=(-40, 90), material="pom"),
    _pclip("HT_8D15", 15, 8.0, 15, HT_DCLIP, temp=(-40, 90), material="pom"),
    _pclip("RICHCO_N4", 6.35, 5.18, 12.7, OLANDER, strap=1.6),
    _pclip("RICHCO_N6", 9.53, 4.37, 9.53, OLANDER, strap=1.6),
    _pclip("RICHCO_N8B", 12.70, 5.18, 12.7, OLANDER, strap=1.6),
    _edge("HT_151_00982", (1.0, 3.0), HT_00982, bundle=(5.0, 7.59), width=13),
    _edge("HT_151_01699", (1.5, 2.0), HT_01699),
    _edge("HT_156_01546", (0.5, 2.5), HT_01546, tie_w=3.4),
    _edge("HT_T50REC9SD", (1.0, 3.0), HT_00551, bundle=(5, 50), tie_w=4.6, loop=225, width=14),
    _edge("HT_EC1640", (1.6, 4.0), HT_02866, width=15, height=13.3),
    _tslot("MISUMI_HFCN5", 6, 18, 14, MISUMI), _tslot("MISUMI_HFCN6", 8, 25, 19, MISUMI),
    _tslot("MISUMI_HFCC5", 6, 18, 14, MISUMI, bore=12, h_src=AICAD_HFCC),
    _tslot("MISUMI_HFCC6", 8, 25, 19, MISUMI, bore=16, h_src=AICAD_HFCC),
    ClipSpec("TIE_SLOT", "tie_slot", material="printed"),
)}


def clip(name: str = "HT_MB4A") -> ClipSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in CLIPS:
        _refuse("Clip", name, ", ".join(CLIPS) + " (aicad catalog clip)",
                'ClipSpec(name="MY_BASE", family="adhesive_base", footprint=(20*mm, 20*mm), height=4*mm, '
                'tie_max=4.8*mm, source="its datasheet")')
    return CLIPS[key]


def tie(name: str = "HT_T50R") -> TieSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in TIES:
        _refuse("Tie", name, ", ".join(TIES) + " (aicad catalog tie)",
                'TieSpec(name="MY_TIE", width=3.6*mm, thickness=1.2*mm, bundle=(1.5*mm, 35*mm), loop=180, '
                'source="its datasheet")')
    return TIES[key]


ITEMS = [*CLIPS.values(), *TIES.values()]  # the catalog's (`all_items`); not exported: aicad.parts' is data's
globals().update(CLIPS)
globals().update(TIES)
__all__ = ["CLIPS", "ClipSpec", "FAMILIES", "TIES", "TieSpec", "clip", "tie", *CLIPS, *TIES]
```

In `src/aicad/parts/__init__.py`:

```diff
diff --git a/src/aicad/parts/__init__.py b/src/aicad/parts/__init__.py
index 98165166..c49cde9c 100644
--- a/src/aicad/parts/__init__.py
+++ b/src/aicad/parts/__init__.py
@@ -12,6 +12,8 @@ from aicad.parts import frame_data  # R1: extrusions, T-nuts, brackets
 from aicad.parts.frame_data import *  # noqa: F403
 from aicad.parts import cable_data  # W1: cables (and Task 2: terminals)
 from aicad.parts.cable_data import *  # noqa: F403
+from aicad.parts import clip_data  # W2: clips and ties
+from aicad.parts.clip_data import *  # noqa: F403
 from aicad.parts.data import (ITEMS, PartError, ball_bearing, bearing_block, carriage, coupler, flange_nut, hex_key,
                               key_for, lead_screw, linear_bearing, nema, pillow_block, rail, rod, screwdriver,
                               shaft_support)
@@ -34,6 +36,7 @@ __all__ = [
     "EndMill", "Spindle", "cutting_force", "tool_data", *tool_data.__all__,
     "Bracket", "DragChain", "Extrusion", "TNut", "frame_data", *frame_data.__all__,
     "Cable", "CableError", "CableRule", "ChainRule", "cables_ok", "cable_data", *cable_data.__all__,
+    "clip_data", *clip_data.__all__,
     "COUPLER_SLIT_20_6_35X8", "COUPLER_SLIT_25_6_35X8", "COUPLER_SLIT_25_6_35X10", "COUPLER_SLIT_25_8X10",
     "COUPLER_OLDHAM_20_6_35X8", "COUPLER_OLDHAM_25_6_35X10", "COUPLER_JAW_20B_6_35X8", "COUPLER_JAW_20R_6_35X8",
     "BallBearing", "BearingBlock", "Board", "Carriage", "Coupler", "FlangeNut", "Foot", "Idler", "LeadScrew",
```

In `src/aicad/catalog/__init__.py`:

```diff
diff --git a/src/aicad/catalog/__init__.py b/src/aicad/catalog/__init__.py
index cead583c..906c00c8 100644
--- a/src/aicad/catalog/__init__.py
+++ b/src/aicad/catalog/__init__.py
@@ -585,15 +585,16 @@ def import_name(item: object) -> str | None:
 def all_items() -> list[object]:
     """The catalog's items, then the bought-in parts' (`aicad.parts.data.ITEMS`, D1; `aicad.parts.drive_data.ITEMS`,
     G2b; `aicad.parts.screw_data.ITEMS`, `aicad.parts.frame_data.ITEMS` and `aicad.parts.tool_data.ITEMS`, R1;
-    `aicad.parts.cable_data.ITEMS`, W1), read when called: the catalog never imports `aicad.parts` while it loads."""
+    `aicad.parts.cable_data.ITEMS`, W1; `aicad.parts.clip_data.ITEMS`, W2), read when called: the catalog never imports `aicad.parts` while it loads."""
     from aicad.parts.cable_data import ITEMS as CABLES_AND_TERMINALS
+    from aicad.parts.clip_data import ITEMS as CLIPS_AND_TIES
     from aicad.parts.data import ITEMS as BOUGHT_IN
     from aicad.parts.drive_data import ITEMS as DRIVES
     from aicad.parts.frame_data import ITEMS as FRAMES
     from aicad.parts.screw_data import ITEMS as SCREWS
     from aicad.parts.tool_data import ITEMS as TOOLS
 
-    return [*ITEMS, *BOUGHT_IN, *DRIVES, *SCREWS, *FRAMES, *TOOLS, *CABLES_AND_TERMINALS]
+    return [*ITEMS, *BOUGHT_IN, *DRIVES, *SCREWS, *FRAMES, *TOOLS, *CABLES_AND_TERMINALS, *CLIPS_AND_TIES]
 
 
 def lookup(query: str) -> list[object]:
```

In `src/aicad/catalog/kinds.py`:

```diff
diff --git a/src/aicad/catalog/kinds.py b/src/aicad/catalog/kinds.py
index 971620e5..756c2010 100644
--- a/src/aicad/catalog/kinds.py
+++ b/src/aicad/catalog/kinds.py
@@ -20,6 +20,7 @@ KIND_QUERIES = {
     "board": "board", "ball_screw": "sfu1204", "ball_nut": "ball nut", "end_support": "bk12",
     "extrusion": "2020", "t-nut": "t-nut", "bracket": "corner bracket", "drag_chain": "drag chain",
     "spindle": "spindle", "collet": "er11", "end_mill": "end mill", "cable": "chainflex", "terminal": "jst xh",
+    "clip": "tie mount", "tie": "cable tie",  # W2
 }
 
 _OWN = ('your own: class {cls}(Part), process = "none": its body from the maker\'s drawing ({body}), Holes for its '
```

In `src/aicad/replies.py`:

```diff
diff --git a/src/aicad/replies.py b/src/aicad/replies.py
index de99d08b..e417ad2e 100644
--- a/src/aicad/replies.py
+++ b/src/aicad/replies.py
@@ -562,6 +562,13 @@ CUSTOM_BY_KIND = {
               'no datasheet: 10 x d, aicad\'s choice, and cables_ok warns it is unrated)'],
     "terminal": ['your own: Terminal(name="MY_PLUG", allowance=12*mm, rating=4.0, pins=4, source="its datasheet")  '
                  '(a port\'s hardware=: its allowance is the cable length it takes, rating amps per contact)'],
+    # W2: a clip and a tie of your own
+    "clip": ['your own: ClipSpec(name="MY_BASE", family="adhesive_base", footprint=(20*mm, 20*mm), height=4*mm, '
+             'tie_max=4.8*mm, source="its datasheet"), then Clip(spec, on=self.<part>, face="+z", at=xyz(...), '
+             'along="x")  (families: push, adhesive_base, screw_base, adhesive_clip, p_clip, edge, t_slot, tie_slot; '
+             'aicad help clips)'],
+    "tie": ['your own: TieSpec(name="MY_TIE", width=3.6*mm, thickness=1.2*mm, bundle=(1.5*mm, 35*mm), loop=180, '
+            'source="its datasheet"), then Clip(..., tie=spec)'],
 }
 
 
```


- [ ] **Step 4: Run them and the run-also list.** `uv run pytest tests/parts/test_w2_catalog.py tests/parts/test_fuzz_w2_catalog.py tests/test_catalog.py tests/test_catalog_discovery.py tests/parts/test_catalog.py tests/parts/test_w1_catalog.py tests/test_meta.py -q -p no:randomly`. Expected: all pass. `uv run aicad catalog clip | head -3` and `uv run aicad catalog tie` print the rows, each with its source and `place it: Clip(...)`.

- [ ] **Step 5: Commit.** `W2 Task 2: the catalogue: ClipSpec and TieSpec, eight families, the seed rows, your own, aicad catalog clip and tie`.

---

### Task 3: `Clip`: placed on its host's face, drawn, its mount cut by the host's process, the cable straight through it at its axis (model: most capable)

Spec §2, §3, §4 and the seated part of §6. The largest task: the part, its lazy frame, its mount and the cable's path through it.

- **Declaring.** `Clip(spec, *, on, face, at, along, tie=None, fix=None)` checks its arguments at its line (`bad-clip`, each naming the fix: a direct child part, a planar face's normal, a point or a frame port, `along` in the face's plane, the tie within G, a fix the row takes) and places itself `.on(ClipFrame(self))`. Assigned, `Assembly.__setattr__` calls its `_after_assign(owner, name)`, which registers `<name>_mount = MountCut(host, by=self)` where its family or fixing makes a feature (a push mount, a screw base, a P-clip, a tie slot, or `fix="screw"`/`"both"`; Decision 3). `core.part`'s placement check takes a `ClipFrame` as a reference the kernel resolves.
- **Placing.** `kernel.evaluate` resolves a `ClipFrame` after its host is placed (`after_frame`, `_frame_in`), as it does a meeting's frame: `kernel.clips.clip_frame` projects `at` onto the host's planar face with outward normal `face` (in the host's axes; the coordinate along the normal left out of `at` starts `FAR` out), checks the point lies on that face (`BRepClass_FaceClassifier`), and returns the frame: origin on the face, +z out of it, +x along the run.
- **Drawing.** `Clip.build()` draws its row's envelope by family in its own frame: a base or a one-piece clip a box (footprint × height), a push mount its head and its stem behind the panel (down into the hole and pocket its mount cuts), a P-clip its tab and its ring with the bore (`Extrude(Sketch.circle(r).on(frame), w, cut=True)`), an edge clip a box over the edge, a T-slot clip its head or its clamp ring. Its material is its own (`clip_<row>`) and weighs nothing (`own_density` 0: the research records no clip masses). Its `cable` port is the seat: `(0, 0, axis)` along +x, `axis` the row's `axis_fixed` for a bore, else `height` (the cable's lift, D/2, is added when the cable is solved: `clip_lift`).
- **The mount.** `kernel.boolean.apply_cut` takes a `MountCut`'s tool as its clip: the solid it cuts is `kernel.clips.mount_solid(node, clip)` (`clip_rules.mount_plan`'s `Cyl`s and `Block`s placed in the clip's frame, fused, each through-feature `OVERSHOOT` past both faces), keyed by `mount_key(clip, host)`; a mount with no shapes cuts nothing. `mount_plan(spec, fix, tie, process, wall, ...)` is spec §3's table, a row per family and a column per process, from the wall `kernel.clips._wall` reads (Decision 5) and the profile's `[fits] hole` (Decisions 6 to 9).
- **The cable through it.** `Cable.via` takes clips beside frame ports and chains (W1's refusal keeps its words, adding "and its catalogue clips (Clip)"). `parts.cables.plan_of` puts each clip in the plan's sequence as a `"held"` entry: entry and exit `held_ways(way, sign, width)`, ±w/2 along its run from its port; `kernel.cables.solve_cable` lifts the port by `clip_lift` (D/2 for a resting seat, 0 for a bore) and solves the spans either side as before; the straight through the clip is a `Held` piece (`Solved.held`, `.held_length`), named `clip<k>` in `Solved.pieces`. W1's sign rule picks the sense (Task 4 makes it look ahead).
- **W1's rules see clips.** The cut's `clips` term (the straights, no slack: `cable_rules.cut(..., clips=)`); `seated` passes a catalogue clip by construction (Decision 13); `clear` never reads a span against its own clips; `reaches` counts the held straights. A clip moves with its host: `Slide(...)`'s `carrying()` adds the clips on its carried parts (`clips_on`), and a `Swing` or `Follower` likewise; `turns` never sweeps a cable against its own clips (`_belt_pairs`); `holds`' connection graph leaves clips out; `no_interference` passes a cable against its own clip.

**Files:**
- Create: `src/aicad/parts/clips.py`, `src/aicad/parts/clip_rules.py`, `src/aicad/kernel/clips.py`.
- Modify: `src/aicad/core/part.py` (`_after_assign`; a `ClipFrame` in `_check_placement`), `src/aicad/kernel/evaluate.py` (`after_frame`, `_frame_in`), `src/aicad/kernel/boolean.py` (`apply_cut`), `src/aicad/kernel/cables.py` (`clip_lift`, `Held`, `Solved.held`, `.held_length`, the pieces), `src/aicad/kernel/cable_checks.py` (the clips term, seated, clear, reaches), `src/aicad/parts/cables.py` (`via`, `clips`, `stop_port`, `held_ways`, the held entries), `src/aicad/parts/cable_rules.py` (`cut(clips=)`), `src/aicad/kernel/connections.py`, `src/aicad/kernel/measure.py` (`no_interference`), `src/aicad/kits/mech/slide.py`, `swing.py`, `checks.py` (`_belt_pairs`), `src/aicad/parts/__init__.py` (`Clip`, `ClipError`, `MountCut`), `src/aicad/diagnostics.py` (`bad-clip` in `STOPPING`), main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §4.2 (the `bad-clip` line).
- Create (tests): `tests/mech/test_w2_clip.py`, `tests/parts/test_fuzz_w2_mount.py`.
- Run also: `tests/mech/test_w2_mount_cut.py`, `tests/mech/test_w1_seated_clear.py`, `tests/mech/test_w1_declared.py`, `tests/mech/test_w1_cable_rules.py`, `tests/mech/test_w1_cable_turns.py`, `tests/mech/test_w1_depth.py`, `tests/mech/test_w1_body.py`, `tests/core/test_assembly.py`, `tests/test_meta.py`, `tests/test_codes.py`, `tests/test_errors.py`, `tests/test_project.py`.

**Interfaces:**
- *Consumes:* Task 2's catalogue; W1's `Cable`, `plan_of`, `solve_cable`, `cable_rules.cut`; `aicad.hole` (`clearance`, `insert`); `aicad.catalog.data`'s `CLEARANCE`, screws, heat-set inserts; E1's `process_of`.
- *Produces:* `Clip`, `ClipError`, `ClipFrame`, `MountCut`, `is_clip`, `clips_on`, `clip_cables`, `clip_bundle`; `clip_rules`' mount half (`Cyl`, `Block`, `Mount`, `screw_for`, `tie_slot`, `leg_need`, `mount_plan`, `bundle_d` and its sources); `kernel.clips`; `kernel.cables.Held`, `clip_lift`. Tasks 4 to 9 build on them.

- [ ] **Step 1: Write the failing tests.** Also add the sheet's turns test (written after master's check cache landed; it belongs here, beside `test_the_screw_mounts_by_process`):

```python
def test_sheet_holds_too_few_turns_for_a_tap():
    """W2 spec §13: M3 in 1 to 3mm sheet gets 2 to 6 turns and only 3mm reaches 1·d; M4 1.4 to 4.3. So a CNC wall of
    3mm or under (sheet) takes a clearance hole and a nut behind, never a tap; past it the screw is tapped."""
    from aicad.catalog import data as cat
    from aicad.parts import clip

    assert [t / cat.M3.pitch.value for t in (1, 3)] == [2, 6] and [t >= cat.M3.d.value for t in (1, 2, 3)] == \
        [False, False, True]
    assert [round(t / cat.M4.pitch.value, 1) for t in (1, 3)] == [1.4, 4.3]
    assert clr.SHEET_MAX.value == 3.0
    for wall in (1.0, 2.0, 3.0):
        assert "a nut behind" in clr.mount_plan(clip("HT_MB4A"), "screw", None, "cnc", wall).words
    assert clr.mount_plan(clip("HT_MB4A"), "screw", None, "cnc", 3.5).words.startswith("tapped M3")
```

Create `tests/mech/test_w2_clip.py`:

```python
"""`Clip` (W2 spec §2 to §4): a bought clip declared in one line on its host's face. It sits on the face under `at`, is
drawn as its row's envelope, cuts its mount in its host by the host's process (a tapped hole in machined aluminium, a
hole and a back pocket in a printed plate, nothing for an adhesive base), and gives the cable its height: the cable
passes straight across its width at its axis (H + D/2 on a tie base), the way that turns less. It moves with its host,
joins nothing in holds and is never paired with its cables. Its refusals are `bad-clip`, at its line.

The rig: a 12mm 6061 base (its top at z 0), a 6mm printed PETG plate beside it, an upright on the base; a CF9_4X05
(5.5mm) from a junction on the upright down to an HT_MB4A screwed to the base and along the base to a ferrule's
terminal; an HT_157_04130 on the printed plate."""
import math

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, mm, no_interference, xyz
from aicad.kernel.cables import solve_cable
from aicad.kernel.faces import volume
from aicad.kits import mech
from aicad.parts import FERRULE_05, JST_XH, Cable, Clip, ClipError, cables_ok
from aicad.parts import clip_rules as clr

R = 2.75  # the CF9_4X05's radius
AXIS = 4.7 + R  # its axis over the base on an HT_MB4A: H + D/2


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(400 * mm, 200 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.t_frame = Datum.frame(at=(-150 * mm, 0 * mm, AXIS * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_05)


class Plate(Part):
    process = "fdm"
    material = "petg"
    t: Length = 6 * mm

    def build(self):
        self.body = Box(60 * mm, 40 * mm, self.t).at(0 * mm, 0 * mm, -self.t)


class Upright(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 100 * mm, 150 * mm).at(105 * mm, 0 * mm, 0 * mm)
        self.j_frame = Datum.frame(at=(95 * mm, 0 * mm, 100 * mm), normal="-x")
        self.port("j", self.j_frame, hardware=JST_XH)


class Rig(Assembly):
    def build(self):
        self.base = Base()
        self.plate = Plate().at(0 * mm, 160 * mm, 0 * mm)
        self.upright = Upright()
        self.c1 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")
        self.c2 = Clip("HT_157_04130", on=self.plate, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x")
        self.c3 = Clip("HT_MB3A", on=self.base, face="+z", at=xyz(x=100 * mm, y=-60 * mm), along="y")
        self.cable = Cable("CF9_4X05", ends=(self.upright.j, self.base.t), via=[self.c1])

    def checks(self):
        yield from cables_ok(self, by=[])
        yield no_interference(self.cable, self.c1)


@pytest.fixture(scope="module")
def rig():
    result = build(Rig())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return result


def _box(built, name):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    box = Bnd_Box()
    BRepBndLib.Add_s(built.children[name].body.shape, box)
    lo, hi = box.CornerMin(), box.CornerMax()
    return (lo.X(), lo.Y(), lo.Z()), (hi.X(), hi.Y(), hi.Z())


def test_a_clip_sits_on_its_hosts_face_drawn_as_its_envelope(rig):
    lo, hi = _box(rig.built, "c1")
    assert lo == pytest.approx((-14, -14, 0), abs=1e-6) and hi == pytest.approx((14, 14, 4.7), abs=1e-6)
    lo, hi = _box(rig.built, "c2")  # its head on the plate's top, its envelope behind the panel 18.5mm down
    assert hi[2] == pytest.approx(6.0, abs=1e-6) and lo[2] == pytest.approx(-(3.5 + 15), abs=1e-6)
    assert (lo[1] + hi[1]) / 2 == pytest.approx(160, abs=1e-6)


def test_its_mount_is_cut_by_the_hosts_process(rig):
    """W2 spec §3, §13: tapped M3 in 6061 (a 2.5mm drill, 6mm of thread: 2·d); in the 6mm printed plate a 6.7mm hole
    (6.5, the window's middle, + 0.2mm [fits] hole) and a 10.9mm pocket from the back leaving a 3.5mm web; the
    adhesive MB3A cuts nothing (no c3_mount)."""
    base = volume(rig.built.children["base"].local_body.shape)
    assert 400 * 200 * 12 - base == pytest.approx(math.pi * 1.25 ** 2 * 6, rel=1e-6)
    plate = volume(rig.built.children["plate"].local_body.shape)
    assert 60 * 40 * 6 - plate == pytest.approx(math.pi * 3.35 ** 2 * 3.5 + math.pi * 5.45 ** 2 * 2.5, rel=1e-6)
    root = rig.built.part
    assert {"c1_mount", "c2_mount"} <= {f.name for f in root.cuts} and "c3_mount" not in vars(root)
    assert root.c1_mount.target is root.base and root.c1_mount.tools == (root.c1,)


def test_the_cable_runs_straight_through_the_clip_at_its_axis(rig):
    """It comes from the upright (+x) and goes on to the terminal (−x): it passes the clip along −x, straight across its
    28mm at H + D/2 over the base, the free spans' arcs outside it."""
    root = rig.built.part
    solved = solve_cable(rig.built, root.cable)
    [held] = solved.held
    assert held.length == pytest.approx(28) and held.way_in.direction == pytest.approx((-1, 0, 0))
    assert held.way_in.point == pytest.approx((14, 0, AXIS)) and held.way_out.point == pytest.approx((-14, 0, AXIS))
    assert [f.b for f in solved.free][0] == "c1.cable" and solved.free[1].way_a.point == pytest.approx((-14, 0, AXIS))


def test_cables_ok_passes_and_the_length_counts_the_straight(rig):
    rules = {c.name: c for c in rig.checks}
    assert all(c.passed for c in rules.values()), {k: c.message for k, c in rules.items() if not c.passed}
    seated = rules["cables_ok(cable): seated"].message
    assert "c1.cable in HT_MB4A on base (a catalogue clip: on its face by construction" in seated, seated
    length = rules["cables_ok(cable): length"].message
    assert "+ clips 28mm (straight through 1 clip)" in length, length
    near = rules["no_interference(cable, c1)"].message
    assert "c1 holds" in near and "fits rule" in near, near


class Carriage(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 10 * mm)


class Moving(Assembly):
    def build(self):
        self.carriage = Carriage()
        self.on_it = Clip("HT_MB3A", on=self.carriage, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x")
        self.slide = mech.Slide(self.carriage, along="+x", range=(-10 * mm, 10 * mm))


def test_it_moves_with_its_host():
    rig = Moving()
    rig.record()
    assert any(p is rig.on_it for p in rig.slide.moving)


def _refused(build_body) -> str:
    """The build's one error: `bad-clip`, at the Clip(...) line (a build reports a refusal, never raises it)."""
    cls = type("R", (Assembly,), {"build": build_body})
    [error] = [d for d in build(cls()).diagnostics if d.level == "error"]
    assert error.code == ClipError.code and error.source and "test_w2_clip.py" in error.source, error
    return error.message


def test_its_refusals_name_the_fix():
    def nested(self):
        self.inner = type("Inner", (Assembly,), {"build": lambda s: setattr(s, "base", Base())})()
        self.c = Clip("HT_MB4A", on=self.inner.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x")

    message = _refused(nested)
    assert "a clip goes on a direct child of the assembly declaring it (its mount is a Cut): inner.base is inside " \
           "inner: declare the clip in Inner's build(), and export it" in message, message

    def out_of_plane(self):
        self.base = Base()
        self.c = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="z")

    assert 'along=\'z\' is out of the +z face\'s plane: the cable runs along the face, "x" or "y"' in \
        _refused(out_of_plane)

    def wide_tie(self):
        self.base = Base()
        self.c = Clip("HT_MB3A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", tie="HT_T50R")

    assert "HT_T50R (4.6mm) is wider than HT_MB3A's 4.1mm (HellermannTyton MB series catalogue page): HT_T18R or " \
           "HT_MB4A" in _refused(wide_tie)

    def no_hole(self):
        self.base = Base()
        self.c = Clip("HT_MB5A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")

    assert 'Clip HT_MB5A has no fixing hole for fix="screw": fix="adhesive", or a row with one (HT_MB3A, HT_MB4A)' \
        in _refused(no_hole)

    def off_the_face(self):
        self.base = Base()
        self.c = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=300 * mm, y=0 * mm), along="x")

    assert "no planar face of" in _refused(off_the_face)

    def thin(self):
        self.plate = Plate(t=0.5 * mm)
        self.c = Clip("HT_157_04130", on=self.plate, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x")

    assert "the wall under HT_157_04130 is 0.5mm, under its 0.7mm panel minimum" in _refused(thin)


@pytest.mark.parametrize("name, process, wall, words", [
    ("HT_151_00229", "fdm", 6.0, "a 6.6mm hole (6.4, its window's middle, + 0.2mm [fits] hole) and a 10.55mm pocket "
                                 "printed into the back face, 3mm deep, leaving a 3mm web (its panel's maximum)"),
    ("HT_157_04130", "cnc", 12.0, "a 6.5mm hole (6.5, its window's middle) and a 10.9mm pocket counterbored up from "
                                  "the back face, 8.5mm deep, leaving a 3.5mm web (its panel's maximum)"),
    ("HT_157_04130", "cnc", 2.0, "a 6.5mm hole (6.5, its window's middle) through the 2mm wall"),
])
def test_the_push_mounts_hole_and_web(name, process, wall, words):
    """W2 spec §13: the push button on a 6mm printed plate a 6.6mm hole, a 3.0mm web and a 3.0mm pocket; the fir tree
    on 12mm 6061 a 6.5mm hole and a 3.5mm web."""
    from aicad.parts import clip

    plan = clr.mount_plan(clip(name), None, None, process, wall, allowance=0.2)
    assert plan.words == words and plan.refused is None


def test_the_screw_mounts_by_process():
    """W2 spec §13: an M3 screw base on a 2mm wall (sheet) a clearance hole and a nut behind; on 4mm 6061 tapped, 4mm
    of thread (its short engagement is the mount rule's warning); on FDM an M3 heat-set insert."""
    from aicad.parts import clip

    mb4a = clip("HT_MB4A")
    sheet = clr.mount_plan(mb4a, "screw", None, "cnc", 2.0)
    assert sheet.words.startswith("an 3.4mm clearance hole for an M3, a nut behind") and ("M3 nut", 1) in sheet.buy
    tapped = clr.mount_plan(mb4a, "screw", None, "cnc", 4.0)
    assert tapped.words == "tapped M3 (a 2.5mm drill, d - P), 4mm of thread" and tapped.engagement == 4.0
    printed = clr.mount_plan(mb4a, "screw", None, "fdm", 10.0)
    assert printed.words.startswith("an M3 heat-set insert's 4.2mm hole") and ("M3_HEATSET", 1) in printed.buy
    assert clr.screw_for(mb4a) == "M3" and clr.screw_for(clip("HT_MB4")) == "M4"  # the maker's where given
    assert clr.screw_for(clip("RICHCO_N6")) == "M4"  # 4.37mm takes an M4's 4.3mm close clearance


def test_the_tie_slot():
    """W2 spec §3, §13: slots 2.9 x 1.5 for a 2.5mm tie, 5.0 x 1.7 for the T50R; a leg needs 50mm² across layers and
    19.1mm² in plane at 4 x 225N."""
    assert clr.tie_slot(2.5, 1.0) == (2.9, 1.5) and clr.tie_slot(4.6, 1.2) == (5.0, 1.7)
    assert clr.leg_need(225, True) == pytest.approx(50.0) and clr.leg_need(225, False) == pytest.approx(19.15, abs=0.01)
    from aicad.parts import TIES, clip

    plan = clr.mount_plan(clip("TIE_SLOT"), None, TIES["HT_T50R"], "fdm", 10.0, across_layers=True, bundle=9.0)
    section, need = plan.leg
    assert section >= need - 1e-9 and plan.warn is None  # aicad sizes its bridge to pass
    assert clr.mount_plan(clip("TIE_SLOT"), None, TIES["HT_T50R"], "cnc", 10.0).refused.startswith("a TIE_SLOT is "
                                                                                                    "printed")
```

Create `tests/parts/test_fuzz_w2_mount.py`:

```python
"""Fuzzing W2's mounts and a clip's straight (spec §13.2, pure).

- Mounts: for any push mount and any wall at least its panel's minimum, the hole is its window's middle (plus the
  printed allowance on FDM) and the web it leaves lies inside its panel window; a wall under the minimum is refused.
  A screw mount's thread is never deeper than the wall, a tie slot's bridge never thinner than its floor.
- A clip only lengthens a path (never short): passing a clip straight across its width, the path from the stop before
  to the stop after is never shorter than through its centre as a bare port, while each span keeps its word (W1
  Decision 33: the shortest arc-line-arc's length jumps where its word changes)."""
import math

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.parts import CLIPS, TIES
from aicad.parts import clip_rules as clr
from aicad.parts.cable_path import Way, span
from aicad.parts.cables import held_ways

PUSH = sorted(n for n, c in CLIPS.items() if c.family == "push")


@given(st.sampled_from(PUSH), st.floats(0.0, 40.0), st.sampled_from(["fdm", "cnc"]), st.floats(0.0, 0.4))
def test_a_push_mounts_web_lies_in_its_window(name, extra, process, allowance):
    spec = CLIPS[name]
    lo, hi = spec.panel
    wall = (lo.value if lo is not None else 0.1) + extra
    plan = clr.mount_plan(spec, None, None, process, wall, allowance=allowance)
    assert plan.refused is None
    assert (lo.value if lo is not None else 0.0) - 1e-9 <= plan.web <= hi.value + 1e-9
    h0, h1 = spec.hole
    middle = h1.value if h0 is None else (h0.value + h1.value) / 2
    assert plan.hole == pytest.approx(middle + (allowance if process == "fdm" else 0.0))
    pockets = [s for s in plan.shapes if s.d == spec.behind[0].value and s.top < 0]
    assert bool(pockets) == (wall > hi.value + 1e-9)  # a pocket only where the wall is thicker than the panel


@given(st.sampled_from([n for n in PUSH if CLIPS[n].panel[0] is not None]), st.floats(0.01, 0.99))
def test_a_wall_under_the_panels_minimum_is_refused(name, share):
    spec = CLIPS[name]
    plan = clr.mount_plan(spec, None, None, "cnc", spec.panel[0].value * share)
    assert plan.refused is not None and "panel minimum" in plan.refused


@given(st.sampled_from(["HT_MB4A", "HT_MB3A", "HT_MB4", "HT_MB2", "RICHCO_N6", "HT_6D15"]),
       st.sampled_from(["fdm", "cnc"]), st.floats(0.5, 40.0))
def test_a_screw_mount_never_runs_past_the_wall(name, process, wall):
    plan = clr.mount_plan(CLIPS[name], "screw", None, process, wall)
    if plan.refused is not None:
        return
    for s in plan.shapes:
        assert s.bottom >= -wall - 1e-9
    assert plan.screw is not None and any(item == plan.screw for item, _ in plan.buy)


@given(st.sampled_from(sorted(TIES)), st.floats(4.0, 40.0), st.floats(1.0, 20.0), st.booleans())
def test_a_tie_slots_bridge_is_never_under_its_floor(tie, wall, bundle, up):
    plan = clr.mount_plan(CLIPS["TIE_SLOT"], None, TIES[tie], "fdm", wall, across_layers=up, bundle=bundle)
    if plan.refused is not None:
        assert wall < clr.BRIDGE_MIN.value + plan.extra.get("slot", (0, 1.7))[1] + 1.0 + 1e-9 or "wall" in plan.refused
        return
    assert plan.extra["bridge"] >= clr.BRIDGE_MIN.value - 1e-9
    section, need = plan.leg
    assert (plan.warn is None) == (need is None or section >= need - 1e-9)


coords = st.floats(-300, 300)
angles = st.floats(0, 2 * math.pi)


def _way(x, y, a):
    return Way((x, y, 0.0), (math.cos(a), math.sin(a), 0.0))


def _word(found) -> tuple:
    """A planar span's word: the side each of its arcs turns to (+1 left, -1 right), arcs turning under 1e-3 rad
    left out."""
    from aicad.parts.cable_path import Arc

    out = []
    for p in found.pieces:
        if isinstance(p, Arc) and p.angle > 1e-3:
            t, c, s0 = p.tangent, p.centre, p.start
            out.append(1 if t[0] * (c[1] - s0[1]) - t[1] * (c[0] - s0[0]) > 0 else -1)
    return tuple(out)


@given(coords, coords, angles, coords, coords, angles, coords, coords, angles, st.floats(5, 40), st.floats(10, 50),
       st.sampled_from([1, -1]))
def test_a_clip_only_lengthens_a_path(ax, ay, aa, cx, cy, ca, bx, by, ba, width, radius, sign):
    a, c, b = _way(ax, ay, aa), _way(cx, cy, ca), _way(bx, by, ba)
    entry, leave = held_ways(c, sign, width)
    centre = held_ways(c, sign, 0.0)[0]
    pieces = [span(a, entry, radius), span(leave, b, radius), span(a, centre, radius), span(centre, b, radius)]
    assume(all(p is not None for p in pieces))
    held_in, held_out, bare_in, bare_out = pieces
    assume(_word(held_in)[:1] == _word(bare_in)[:1] and _word(held_out)[-1:] == _word(bare_out)[-1:])
    assert held_in.length + width / 2 >= bare_in.length - 1e-6
    assert width / 2 + held_out.length >= bare_out.length - 1e-6
```


- [ ] **Step 2: Run them.** `uv run pytest tests/mech/test_w2_clip.py tests/parts/test_fuzz_w2_mount.py -q -p no:randomly`. Expected: errors at collection (`ImportError: cannot import name 'Clip'`).

- [ ] **Step 3: Implement.**

Create `src/aicad/parts/clip_rules.py`:

```python
"""The numbers a clip's mount and its checks rest on (W2 spec §3, §5 to §7), each with its source: the feature a host's
process makes of a clip's mount window (a hole at the window's middle, a back pocket leaving the panel's thickest web,
an insert, a tap, a nut behind sheet, a T-nut, a printed tie slot), the screw a clip's hole takes. Pure Python:
arithmetic only; the kernel draws the feature (`aicad.kernel.clips`)."""
import math
from dataclasses import dataclass, field

from aicad.cards._core import Source
from aicad.parts.drive_data import Factor

AICAD_MIDDLE = Source("aicad's own mount sizing", "a push mount's hole at its window's middle (a nominal where only "
                      "one is published), the web at the panel's maximum where the wall is thicker", "typical",
                      note="the middle leaves the most margin both ways in a window 0.3-0.9mm wide; the thickest web "
                           "the anchor takes makes the strongest printed host (W2 spec, Decisions)")
AICAD_SHEET = Source("aicad's reading of sheet", "a CNC part whose wall at the mount is 3mm or thinner is sheet: a "
                     "nut behind, not a thread (1-3mm holds 2 to 6 turns of M3, only 3mm reaches 1·d)", "typical",
                     note="aicad has no sheet process (W2 spec §3); the turns are derived at ISO coarse pitch")
NORD_LOCK = Source("Nord-Lock, thread engagement in a tapped hole", "about 1·d in steel, 2·d in aluminium", "public",
                   url="https://www.nord-lock.com/insights/bolting-tips/2015/the-experts-thread-engagement-in-a-tapped-"
                       "hole/", note="the repo's screw_fits asks 1·d: the steel figure, a floor in aluminium")
PRUSAMENT_PETG = Source("Prusament PETG TDS (2021-10)", "interlayer adhesion 18 ± 4 MPa, in the layer plane 47 MPa",
                        "maker", url="https://prusament.com/wp-content/uploads/2022/10/"
                                     "PETG_Prusament_TDS_2021_10_EN.pdf")
AICAD_LEG = Source("aicad's own tie-slot factor", "a printed tie slot's bridge holds 4 x its tie's loop strength",
                   "typical", note="assumed: no pull-out test of a printed tie slot is published (the research)")
AICAD_BRIDGE = Source("aicad's own bridge floor", "a printed tie slot's bridge at least 2mm thick", "typical",
                      note="assumed: five 0.4mm perimeters; thicker where its legs need it")

SHEET_MAX = Factor(3.0, AICAD_SHEET)  # mm: a CNC wall this thin or under is sheet
NELCO_SLOT = Source("Nelco cable tie mounts, with aicad's allowance", "a moulded slot the tie plus 0.2mm wide and 0.3mm "
                    "high (Nelco's 4.8 x 1.5 for a standard tie), plus `[fits] hole` 0.2mm each way", "maker",
                    url="https://www.nelcoproducts.com/product/cable-tie-mounts-8-screw/",
                    note="derived: Nelco's margin plus aicad's printed-hole allowance (W2 spec §3)")

SLOT_WIDE = Factor(0.4, NELCO_SLOT)  # mm: a printed tie slot is the tie's width plus this ...
SLOT_HIGH = Factor(0.5, NELCO_SLOT)  # ... and its thickness plus this
LEG_FACTOR = Factor(4.0, AICAD_LEG)
ACROSS_LAYERS = Factor(18.0, PRUSAMENT_PETG)  # MPa: a bridge pulled along the print's Z
IN_PLANE = Factor(47.0, PRUSAMENT_PETG)  # MPa: pulled in the layer plane
BRIDGE_MIN = Factor(2.0, AICAD_BRIDGE)  # mm
SCREW_SIZES = ("M2", "M2_5", "M3", "M4", "M5", "M6", "M8")  # the catalogue's metric screws, smallest first
GLENAIR = Source("Glenair wire bundle diameter calculator", "N equal wires make d·f(N): f 2.0 for 2, 2.2 for 3, 2.4 for "
                 "4, 3.0 for 7, 4.0 for 10; mixed sizes the count-weighted mean diameter times f(N)", "maker",
                 url="https://www.glenair.com/circular-connector-backshells-and-accessories/"
                     "wire-bundle-diameter-calculator/")
BUNDLE_FIT = Source("the research's fit to Glenair's table", "D = 1.25·√(Σd²): within 1.6% under and 10% over the "
                    "table for N ≥ 3, the conservative one when sizes differ widely", "typical",
                    note="derived (the research); for 3 to 10 cables the larger of it and the table is taken")
GLENAIR_F = {1: 1.0, 2: 2.0, 3: 2.2, 4: 2.4, 7: 3.0, 10: 4.0}
CLOSED = Factor(1.25, BUNDLE_FIT)


def bundle_d(ods) -> float:
    """mm: the diameter of cables of `ods` (mm) tied together (W2 spec §5, Glenair): one cable its own d; two side by
    side d̄·2.0; 3 to 10 the larger of Glenair's f(N)·d̄ (where its table gives N) and 1.25·√(Σd²); over 10 the
    closed form. 9.0 + 7.0 + 7.0mm make 16.9mm; 9.0 + 7.0 make 16.0mm."""
    ods = [float(d) for d in ods]
    n = len(ods)
    if n == 0:
        return 0.0
    mean = sum(ods) / n
    closed = CLOSED.value * math.sqrt(sum(d * d for d in ods))
    if n <= 2:
        return GLENAIR_F[n] * mean
    table = GLENAIR_F.get(n) if n <= 10 else None
    return max(table * mean, closed) if table is not None else closed


@dataclass(frozen=True)
class Cyl:
    """A cylinder in the clip's frame (its origin on the host's face, +z out of it): `d` across, from `top` down to
    `bottom` (z, mm), along z."""

    d: float
    top: float
    bottom: float


@dataclass(frozen=True)
class Block:
    """A box in the clip's frame: `centre` (x, y, z) and `size` (along x, y, z), mm."""

    centre: tuple
    size: tuple


@dataclass(frozen=True)
class Mount:
    """A clip's mount in its host (W2 spec §3): `shapes` to cut (`Cyl`s and `Block`s; none: no feature), `words` what it
    is ("a 6.6mm hole and a 10.9mm pocket from the back leaving a 3.5mm web"), `buy` ((item, count), ...) the screws,
    nuts and inserts it needs, `web` the panel it leaves (push: the wall at the hole), `engagement` a screw's thread
    (mm) and `screw` its name, `refused` why the host can't take it (a `bad-clip` message), `warn` a warning's code
    and words, `leg` a tie slot's (section mm², need mm²)."""

    shapes: tuple = ()
    words: str = ""
    buy: tuple = ()
    web: float | None = None
    hole: float | None = None
    engagement: float | None = None
    screw: str | None = None
    refused: str | None = None
    warn: tuple | None = None
    leg: tuple | None = None
    extra: dict = field(default_factory=dict)


def screw_for(spec) -> str | None:
    """The screw a clip's fixing hole takes: the maker's (`spec.screw`), else the largest catalogue metric screw whose
    ISO 273 close clearance fits in the hole (MB4A's 4.0mm takes M3; Richco N-6's 4.37mm an M4); None: no hole."""
    if spec.screw:
        return spec.screw
    if spec.fixing is None:
        return None
    from aicad.catalog.data import CLEARANCE

    fits = [n for n in SCREW_SIZES if CLEARANCE[n]["close"].value <= spec.fixing.value + 1e-9]
    return fits[-1] if fits else None


def tie_slot(width: float, thickness: float) -> tuple[float, float]:
    """A printed tie slot's drawn size (along the cable, across it), mm: the tie plus Nelco's margin and `[fits] hole`
    (+0.4mm wide, +0.5mm high): 2.9 x 1.5 for a 2.5 x 1.0 tie, 5.0 x 1.7 for the T50R's 4.6 x 1.2."""
    return round(width + SLOT_WIDE.value, 6), round(thickness + SLOT_HIGH.value, 6)


def leg_need(loop: float, across_layers: bool) -> float:
    """mm²: the section each leg of a printed tie slot's bridge needs, 4 x the tie's loop strength over PETG's strength
    (18 MPa across layers, 47 in the layer plane): 50 and 19.1mm² for the T50R's 225N."""
    sigma = (ACROSS_LAYERS if across_layers else IN_PLANE).value
    return LEG_FACTOR.value * loop / sigma


def mount_plan(spec, fix: str | None, tie, process: str, wall: float, *, slot: float | None = None,
               allowance: float = 0.0, across_layers: bool = True, bundle: float = 0.0) -> Mount:
    """The feature a clip of `spec` (fixed by `fix`, with `tie`, a `TieSpec` or None) makes in a host of `process`
    ("fdm", "cnc", "sls", "none") whose wall under the clip is `wall` mm (along −n); `slot` the host's slot width when
    it is a T-slot extrusion (else None); `allowance` the printed-hole allowance (`[fits] hole`); `across_layers`
    whether the face prints up (a tie slot's bridge is pulled across its layers); `bundle` the bundle's D (a tie slot's
    two slots sit that far apart). W2 spec §3's table, a row per family, a column per process."""
    from aicad.catalog import data as cat
    from aicad import hole

    family = spec.family
    fdm = process in ("fdm", "sls")
    sheet = process not in ("fdm", "sls") and slot is None and wall <= SHEET_MAX.value + 1e-9
    where = ("a T-slot extrusion" if slot is not None else "a printed part" if fdm else
             f"sheet ({wall:g}mm: 3mm or under)" if sheet else f"a {process} part")
    screwed = family in ("screw_base", "p_clip") or fix in ("screw", "both")
    if family == "push":
        if slot is not None:
            return Mount(refused=f"{spec.name} is a push mount, and {where} takes none: an MISUMI_HFCN5 or HFCN6 "
                                 f"(the extrusion's slot), or an adhesive base")
        lo, hi = spec.panel
        if lo is not None and wall < lo.value - 1e-9:
            return Mount(refused=f"the wall under {spec.name} is {wall:g}mm, under its {lo.value:g}mm panel minimum "
                                 f"({lo.source.title}): a thicker boss there, a push mount with a lower window "
                                 f"(HT_157_04130: 0.7mm), or an adhesive clip (HT_RB5)")
        h0, h1 = spec.hole
        middle = h1.value if h0 is None else (h0.value + h1.value) / 2
        d = middle + (allowance if fdm else 0.0)
        web = min(wall, hi.value)
        shapes = [Cyl(d, 0.0, -wall)]
        words = f"a {d:g}mm hole ({middle:g}, its window's middle{f', + {allowance:g}mm [fits] hole' if fdm else ''})"
        if wall > hi.value + 1e-9:
            across = spec.behind[0].value
            shapes.append(Cyl(across, -hi.value, -wall))
            words += (f" and a {across:g}mm pocket {'printed into' if fdm else 'counterbored up from'} the back face, "
                      f"{wall - hi.value:g}mm deep, leaving a {web:g}mm web (its panel's maximum)")
        else:
            words += f" through the {wall:g}mm wall"
        return Mount(tuple(shapes), words, web=web, hole=d)
    if family == "tie_slot":
        if not fdm:
            return Mount(refused=f"a TIE_SLOT is printed: {where} takes a bought clip (HT_MB4A screwed, "
                                 f"fix=\"screw\")")
        sw, st = tie_slot(tie.width.value, tie.thickness.value)
        need = leg_need(tie.loop.value, across_layers) if tie.loop is not None else None
        gap = bundle + sw  # the two slots' centres, across the cable: a bundle's width apart, edge to edge
        span = gap - st  # the bridge across, between the slots: held along its two sides by the host (its legs)
        bridge = max(BRIDGE_MIN.value, (need / span) if need is not None else 0.0)
        room = wall - st - 1.0
        if room < BRIDGE_MIN.value - 1e-9:
            return Mount(refused=f"the wall under the tie slot is {wall:g}mm: its {BRIDGE_MIN.value:g}mm bridge, "
                                 f"{st:g}mm channel and 1mm under it need {BRIDGE_MIN.value + st + 1:g}mm: a boss "
                                 f"there, or an adhesive clip (HT_RB5)")
        bridge = min(bridge, room)
        y = gap / 2
        shapes = (Block((0.0, -y, -(bridge + st) / 2), (sw, st, bridge + st)),
                  Block((0.0, y, -(bridge + st) / 2), (sw, st, bridge + st)),
                  Block((0.0, 0.0, -(bridge + st / 2)), (sw, gap + st, st)))
        section = bridge * span
        warn = None
        if need is not None and section < need - 1e-9:
            warn = ("clip-printed", f"its bridge's legs are {section:.3g}mm² each, under the {need:.3g}mm² 4 x "
                                    f"{tie.loop.value:g}N needs ({LEG_FACTOR.source.title}): a thicker host there")
        words = (f"two {sw:g} x {st:g}mm slots {gap:g}mm apart, a {bridge:.3g}mm bridge over a {st:g}mm channel")
        return Mount(shapes, words, leg=(section, need), warn=warn, extra={"slot": (sw, st), "bridge": bridge})
    if family == "t_slot":
        if slot is None:
            return Mount(refused=f"{spec.name} pushes into a T-slot extrusion's slot: {where} takes an adhesive base "
                                 f"(HT_MB4A) or a screwed one")
        return Mount((), f"pushed into the {slot:g}mm slot, no feature")
    if family == "edge":
        if slot is not None:
            return Mount(refused=f"{spec.name} grips a sheet's edge: {where} takes a T-slot clip (MISUMI_HFCN5)")
        warn = ("clip-printed", "an edge clip on a printed flange: its retention is untested (the research)") \
            if fdm else None
        return Mount((), "on the edge, no feature", warn=warn)
    if screwed:
        name = screw_for(spec)
        if name is None:
            return Mount(refused=f"{spec.name} has no fixing hole to screw through: fix=\"adhesive\", or a screw "
                                 f"base (HT_MB4)")
        bolt = getattr(cat, name)
        d, pitch = bolt.d.value, bolt.pitch.value
        if slot is not None:
            nut = next((n for n, t in _tnuts().items() if t.slot.value == slot and t.screw.name == name), None)
            if nut is None:
                return Mount(refused=f"no catalogue T-nut takes an {name} in a {slot:g}mm slot: a screw base whose "
                                     f"hole takes M5 (HT_MB2's 5.0mm), or a T-slot clip (MISUMI_HFCN5)")
            return Mount((), f"an {name} into a {nut} T-nut in the {slot:g}mm slot", buy=((name, 1), (nut, 1)),
                         screw=name, engagement=None)
        if fdm:
            insert = getattr(cat, f"{name}_HEATSET", None)
            if insert is None:
                return Mount(refused=f"FDM refuses threads under M5 and aicad has no {name} heat-set insert: a "
                                     f"screw base whose hole takes M3 or M4 (HT_MB4)")
            r = hole.insert(insert).resolve(process).segments[0]
            depth = min(r.length, wall)
            return Mount((Cyl(r.d, 0.0, -depth),), f"an {name} heat-set insert's {r.d:g}mm hole, {depth:g}mm deep",
                         buy=((name, 1), (insert.name, 1)), screw=name, engagement=insert.depth.value,
                         extra={"insert": insert, "insert_depth": r.length})
        if sheet:
            clear = hole.clearance(bolt).resolve(process).segments[0].d
            return Mount((Cyl(clear, 0.0, -wall),), f"an {clear:g}mm clearance hole for an {name}, a nut behind "
                                                    f"({AICAD_SHEET.title})", buy=((name, 1), (f"{name} nut", 1)),
                         screw=name, engagement=None)
        drill = d - pitch
        depth = min(2 * d, wall)
        return Mount((Cyl(drill, 0.0, -depth),), f"tapped {name} (a {drill:g}mm drill, d - P), {depth:g}mm of thread",
                     buy=((name, 1),), screw=name, engagement=depth)
    return Mount((), "adhesive, no feature")  # an adhesive base or clip


def _tnuts() -> dict:
    from aicad.parts.frame_data import TNUTS

    return TNUTS
```

Create `src/aicad/parts/clips.py`:

```python
"""Cable clips (W2 spec §2 to §4): `Clip(spec, on=, face=, at=, along=)`, a bought clip declared in one line on its
host's face. aicad places it on the face (`ClipFrame`, resolved by `aicad.kernel.clips` once the host is placed), draws
it as its row's envelope, cuts its mount in the host by the host's process (`MountCut`, a `Cut` whose tool is the
clip's mount, not its body: `parts.clip_rules.mount_plan`) and gives the cable its height in it (the `cable` port, the
cable's axis at the clip's seat, n along the run). Pure Python.

    self.drop = Clip("HT_MB4A", on=self.left, face="+x", at=xyz(y=225*mm, z=300*mm), along="z", fix="screw")
    self.z_cable = Cable("CF10_4X05C", ends=(...), via=[self.x.chain, self.drop, self.foot])

Assigned, it registers the clip (`drop`) and its mount (`drop_mount`, the host's cut), as `wood.butt_hinge` registers
its hinges and their cuts."""
import math
from dataclasses import dataclass

from aicad.core.boolean import Cut
from aicad.core.directions import direction, direction_name
from aicad.core.features import Box, Cylinder, Extrude
from aicad.core.datums import Datum
from aicad.core.part import Assembly, Part, PartPattern, Port, _recording
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, mm, value_text
from aicad.core.xyz import PartPoint
from aicad.errors import AicadError, caller_source
from aicad.parts.clip_data import CLIPS, TIES, ClipSpec, TieSpec, clip


class ClipError(AicadError):
    """A clip that cannot be declared or placed (W2 spec §2): a host that is not a direct child, no planar face with
    that normal under `at`, `along` out of the face's plane, a family the host's process refuses, `fix="screw"` on a
    row with no fixing hole, a tie wider than the row takes; at the `Clip(...)` line, naming the fix."""

    code = "bad-clip"


FIXES = ("adhesive", "screw", "both")
_AXES = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}


@dataclass(frozen=True, eq=False)
class ClipFrame:
    """Where a `Clip` sits (W2 spec §2): on its host's planar face whose outward normal is the clip's `face`, under its
    `at`, its +x along the run; resolved by the kernel once the host is placed (`kernel.clips.clip_frame`), as a
    meeting's edge frame is."""

    clip: "Clip"
    _aicad_clip_frame = True

    def __str__(self) -> str:
        c = self.clip
        return f"{c.host.path}'s {direction_name(c.face)} face at {_at_text(c.at)}"

    def code(self) -> str:
        return f"<{self}>"


def _at_text(at) -> str:
    if isinstance(at, PartPoint):
        return str(at)
    return str(at)


def _spec(spec, source) -> ClipSpec:
    if isinstance(spec, ClipSpec):
        return spec
    key = spec.strip().upper() if isinstance(spec, str) else None
    if key not in CLIPS:
        raise ClipError(f"Clip {value_text(spec)}: aicad.parts has {', '.join(CLIPS)} (aicad catalog clip); a clip of "
                        f"your own is ClipSpec(name=..., family=\"adhesive_base\", footprint=(20*mm, 20*mm), "
                        f"height=4*mm, tie_max=4.8*mm, source=\"its datasheet\")", source=source)
    return CLIPS[key]


def _tie(value, spec: ClipSpec, source) -> TieSpec | None:
    """The tie a tie-based row takes: `value` (a name or a `TieSpec`), else the row's own, else the widest catalogue
    tie within its G (W2 spec §2; a bundle that needs another is `cables_ok`'s tie rule). None for a clip that holds
    the cable itself (a one-piece clip, a P-clip, a clamp ring)."""
    if spec.seat == "bore":
        if value is not None:
            raise ClipError(f"Clip {spec.name} holds its cable in its opening: it takes no tie (leave tie= out)",
                            source=source)
        return None
    if value is None:
        value = spec.tie
    if value is None:
        g = spec.tie_max.value if spec.tie_max is not None else math.inf
        fits = sorted((t for t in TIES.values() if t.width.value <= g + 1e-9), key=lambda t: -t.width.value)
        if not fits:
            raise ClipError(f"no catalogue tie fits {spec.name}'s {g:g}mm: a tie of your own (TieSpec(name=..., "
                            f"width=..., thickness=..., source=...)) as tie=", source=source)
        return fits[0]
    if isinstance(value, TieSpec):
        found = value
    else:
        key = value.strip().upper() if isinstance(value, str) else None
        if key not in TIES:
            raise ClipError(f"tie {value_text(value)}: aicad.parts has {', '.join(TIES)} (aicad catalog tie); a tie of "
                            f"your own is TieSpec(name=..., width=3.6*mm, thickness=1.2*mm, source=\"its datasheet\")",
                            source=source)
        found = TIES[key]
    if spec.tie_max is not None and found.width.value > spec.tie_max.value + 1e-9:
        narrower = [t.name for t in TIES.values() if t.width.value <= spec.tie_max.value + 1e-9]
        wider = sorted((c for c in CLIPS.values() if c.family == spec.family and c.tie_max is not None
                        and c.tie_max.value >= found.width.value - 1e-9), key=lambda c: c.tie_max.value)
        fixes = " or ".join([*narrower[:1], *(c.name for c in wider[:1])]) or "a tie of your own"
        raise ClipError(f"{found.name} ({found.width.value:g}mm) is wider than {spec.name}'s {spec.tie_max.value:g}mm "
                        f"({spec.tie_max.source.title}): {fixes}", source=source)
    return found


def _fix(value, spec: ClipSpec, source) -> str | None:
    family = spec.family
    if value is None:
        return {"adhesive_base": "adhesive", "adhesive_clip": "adhesive", "screw_base": "screw",
                "p_clip": "screw"}.get(family)
    if value not in FIXES:
        raise ClipError(f"fix is one of {', '.join(FIXES)} (how a base is fixed), got {value_text(value)}",
                        source=source)
    if family not in ("adhesive_base", "adhesive_clip", "screw_base", "p_clip"):
        raise ClipError(f"Clip {spec.name} is a {family} clip: its mount is its family's, so it takes no fix= (leave it "
                        f"out)", source=source)
    if value in ("screw", "both") and spec.fixing is None:
        others = [c.name for c in CLIPS.values() if c.family == spec.family and c.fixing is not None]
        raise ClipError(f"Clip {spec.name} has no fixing hole for fix=\"{value}\": fix=\"adhesive\", or a row with one "
                        f"({', '.join(others[:2]) or 'HT_MB4A'})", source=source)
    if value in ("adhesive", "both") and spec.adhesive is None:
        raise ClipError(f"Clip {spec.name} has no adhesive (a screw base): fix=\"screw\"", source=source)
    return value


def _along(value, n, source) -> tuple:
    try:
        a = _AXES[value] if isinstance(value, str) and value in _AXES else direction(value, "Clip along", source)
    except AicadError:
        raise ClipError(f"along is the axis the cable runs on, in the host's axes and the face's plane (\"x\", \"y\", "
                        f"\"z\" or a vector), got {value_text(value)}", source=source) from None
    if abs(sum(x * y for x, y in zip(a, n))) > 1e-6:
        inplane = [k for k, v in _AXES.items() if abs(sum(x * y for x, y in zip(v, n))) < 1e-9]
        words = (f"\"{inplane[0]}\" or \"{inplane[1]}\"" if len(inplane) == 2 else "a vector in its plane")
        raise ClipError(f"along={value_text(value)} is out of the {direction_name(n)} face's plane: the cable runs "
                        f"along the face, {words}", source=source)
    return a


class Clip(Part):
    """`Clip(spec, *, on, face, at, along, tie=None, fix=None)` (W2 spec §2): a bought clip (`spec`, a catalogue name,
    `aicad catalog clip`, or a `ClipSpec`) on `on` (a direct child part of this assembly), on its planar face whose
    outward normal is `face` (in the host's axes: "+z"), under `at` (a point in the host's axes, `xyz(...)`, the one
    along the normal left out, or a frame port: projected onto that face), the cable running along `along` ("x", "y",
    "z" or a vector in the face's plane; the sense is whichever turns the cable less). `tie` a tie-based row's tie
    (default: its own, else the widest catalogue tie within its G); `fix` a base's fixing: "adhesive" (an adhesive
    row's default), "screw" (a screw through its fixing hole, the screw aicad's clearance table picks) or "both".
    Assigned (`self.drop = Clip(...)`), it registers its mount as `drop_mount`, a cut of its host. Its `cable` port is
    the cable's axis at its seat (`via=[self.drop]` passes the cable through it, straight across its width). It moves
    with its host (a motion carrying the host carries it), has no mass and joins nothing in `holds`. Errors are
    `bad-clip`, at this line."""

    process = "none"
    spec: ClipSpec = clip("HT_MB4A")

    def __init__(self, spec="HT_MB4A", *, on, face, at, along, tie=None, fix=None):
        source = caller_source()
        spec = _spec(spec, source)
        super().__init__(spec=spec)
        assembly = _recording.get()
        if isinstance(on, PartPattern) or not isinstance(on, Part):
            got = on.path if isinstance(on, PartPattern) else value_text(on)
            raise ClipError(f"on is the part the clip sits on, a direct child part (on=self.base), got {got}",
                            source=source)
        if isinstance(on, Assembly):
            raise ClipError(f"{on.path} is an assembly: put the clip on one of its parts, in {type(on).__name__}'s "
                            f"build(), and export it (self.port(\"drop\", self.drop))", source=source)
        if not isinstance(assembly, Assembly) or on._owner is not assembly:
            holder = on._owner
            inside = f"{_below_root(on.path)} is inside {_below_root(holder.path)}" if holder is not None else \
                f"{on.path} is not assigned yet"
            where = f"declare the clip in {type(holder).__name__}'s build(), and export it" if holder is not None \
                else "assign it to self.<name> first"
            raise ClipError(f"a clip goes on a direct child of the assembly declaring it (its mount is a Cut): {inside}: "
                            f"{where}", source=source)
        try:
            n = direction(face, "Clip face", source)
        except AicadError:
            raise ClipError(f"face names the host's face by its outward normal, in the host's axes (\"+z\", \"-x\"), got "
                            f"{value_text(face)}", source=source) from None
        if not isinstance(at, (PartPoint, Port)) and not getattr(at, "_aicad_slot_port", False):
            raise ClipError(f"at is a point in the host's axes (at=xyz(x=..., y=...), the one along the face's normal "
                            f"left out) or a frame port, got {value_text(at)}", source=source)
        a = _along(along, n, source)
        for name, value in (("_host", on), ("_face", n), ("_at", at), ("_along", a), ("_tie", _tie(tie, spec, source)),
                            ("_fix", _fix(fix, spec, source)), ("_clip_source", source)):
            object.__setattr__(self, name, value)
        self.on(ClipFrame(self))

    def build(self):
        s = self.spec
        family = s.family
        h = s.height.value * mm if s.height is not None else 0 * mm
        if family in ("adhesive_base", "screw_base", "adhesive_clip"):
            self.body = Box(s.footprint[0].value * mm, s.footprint[1].value * mm, h)
        elif family == "push":
            across, deep = s.behind[0].value, s.panel[1].value + s.behind[1].value
            self.head = Cylinder(s.footprint[0].value * mm / 2, h)
            self.stem = Cylinder(across * mm / 2, deep * mm).at(0 * mm, 0 * mm, -deep * mm)
        elif family == "p_clip":
            w, strap = s.width.value * mm, (s.strap.value if s.strap is not None else 1.6) * mm
            r = s.opening.value * mm / 2
            self.tab = Box(w, s.footprint[1].value * mm, strap)
            self.ring = Cylinder(r + strap, w).at(-w / 2, 0 * mm, strap + r, axis="+x")
            self.bore = Extrude(Sketch.circle(r), w, cut=True).at(w / 2, 0 * mm, strap + r, axis="+x")
        elif family == "edge":
            thick, deep = s.edge[1].value + 3.0, s.edge_height.value
            self.body = Box(s.width.value * mm, thick * mm, h + deep * mm).at(0 * mm, 0 * mm, -deep * mm)
        elif family == "t_slot":
            if s.seat == "bore":  # a clamp ring standing on the face
                r_out, r_in = s.head.value * mm / 2, s.bundle[1].value * mm / 2
                self.ring = Cylinder(r_out, s.width.value * mm).at(-s.width.value * mm / 2, 0 * mm, r_out, axis="+x")
                self.bore = Extrude(Sketch.circle(r_in), s.width.value * mm, cut=True).at(
                    s.width.value * mm / 2, 0 * mm, r_out, axis="+x")
            else:
                self.head = Cylinder(s.head.value * mm / 2, h)
        seat = s.axis_fixed if s.axis_fixed is not None else (s.height.value if s.height is not None else 0.0)
        self.cable_frame = Datum.frame(at=(0 * mm, 0 * mm, seat * mm), normal="+x")
        self.port("cable", self.cable_frame)

    def _after_assign(self, assembly, name: str) -> None:
        """Register its mount, `<name>_mount`, a cut of its host (`MountCut`), when its family or fixing makes one."""
        s = self.spec
        if s.family in ("push", "screw_base", "p_clip", "tie_slot") or self._fix in ("screw", "both"):
            setattr(assembly, f"{name}_mount", MountCut(self._host, by=self))

    @property
    def material(self) -> str:
        return f"clip_{self.spec.name.lower()}"

    def own_density(self, name: str):
        """None for any material but its own; its own weighs nothing (the research records no clip masses: W2 spec
        §1, as a cable with no published weight)."""
        return Quantity(0.0, "density") if name == self.material else None

    @property
    def host(self) -> Part:
        return self._host

    @property
    def face(self) -> tuple:
        return self._face

    @property
    def at(self):
        return self._at

    @property
    def along(self) -> tuple:
        return self._along

    @property
    def tie(self) -> TieSpec | None:
        return self._tie

    @property
    def fix(self) -> str | None:
        return self._fix

    @property
    def source(self) -> str | None:
        return self._clip_source

    @property
    def width(self) -> float:
        """mm: its length along the cable, the straight the cable keeps through it (a tie slot's: its slot's)."""
        if self.spec.family == "tie_slot":
            from aicad.parts.clip_rules import tie_slot

            return tie_slot(self._tie.width.value, self._tie.thickness.value)[0]
        return self.spec.width.value

    def axis(self, bundle: float) -> float:
        """mm: the cable's axis over the face for a bundle of `bundle` mm: its seat plus D/2 for a clip the cable
        rests on (W2 spec §4: H + D/2 on a tie base), its opening's centre for one that holds it."""
        s = self.spec
        if s.axis_fixed is not None:
            return s.axis_fixed
        return (s.height.value if s.height is not None else 0.0) + bundle / 2


class MountCut(Cut):
    """A clip's mount in its host (W2 spec §2, §3): a `Cut` of the host whose tool is the clip's mount, sized by
    `parts.clip_rules.mount_plan` for the host's process and its wall at the clip, not the clip's body
    (`kernel.boolean.apply_cut`). Registered by `Clip` as `<clip>_mount`; its faces are `<host>`'s
    `<mount>.cut_by[<clip>]`."""

    def code(self, counts: dict | None = None) -> str:
        clip_ = self.tools[0]
        return f"self.{self.name} = Cut(self.{self.target.name}, by=self.{clip_.name})  # {clip_.name}'s mount"


def is_clip(part) -> bool:
    return isinstance(part, Clip)


def clips_on(parts) -> tuple:
    """The clips whose host is one of `parts` (each a sibling of its host in the assembly that declares it), once each,
    and not among `parts` already."""
    seen = {id(p) for p in parts}
    out = []
    for p in parts:
        owner = p.__dict__.get("_owner")
        if owner is None or isinstance(p, Assembly):
            continue
        for child in owner.__dict__.get("_children", {}).values():
            if isinstance(child, Clip) and child.host is p and id(child) not in seen:
                seen.add(id(child))
                out.append(child)
    return tuple(out)


def clip_cables(clip_) -> tuple:
    """Every cable in the model through `clip_` (its `via` names it), in tree order: they share it as a bundle (W2 spec
    §5), as a chain's cables share it."""
    from aicad.parts.cables import model_cables

    return tuple(c for c in model_cables(clip_) if any(v is clip_ for v in c.via))


def clip_bundle(clip_) -> float:
    """mm: the diameter of the bundle through `clip_` (`clip_rules.bundle_d` of its cables' od), 0 with none."""
    from aicad.parts.clip_rules import bundle_d

    return bundle_d([c.spec.od.value for c in clip_cables(clip_)])


def _below_root(path: str) -> str:
    return path.split(".", 1)[-1]
```

Create `src/aicad/kernel/clips.py`:

```python
"""Clips in the kernel (W2 spec §2, §3): where a `Clip` sits (`clip_frame`: its host's planar face whose outward normal
is the clip's `face`, under its `at`, read from the host's own body once the host is placed) and the solid of its
mount (`mount_solid`: `parts.clip_rules.mount_plan`'s holes, pockets and slots, for the host's process and its wall
at the clip), which `kernel.boolean.apply_cut` cuts from the host in place of the clip's body.

All lengths mm. A frame is in the clip's assembly's frame; a host's local geometry in its own."""
import math
from dataclasses import dataclass

from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.TopAbs import TopAbs_OUT
from OCP.gp import gp_Ax2, gp_Dir, gp_Lin, gp_Pnt

from aicad.core.part import Port
from aicad.core.xyz import PartPoint
from aicad.kernel.faces import faces_of, is_planar, plane_normal
from aicad.kernel.frames import Frame
from aicad.parts.clips import ClipError

FAR = 1e5  # mm: a projection starts this far out along the face's normal when `at` leaves that coordinate out
SKIN = 1e-4  # mm: the wall is read from this far inside the face
FACE_TOL = 1e-6  # a planar face's normal this close to the clip's face direction is that face
OVERSHOOT = 0.5  # mm: a through feature runs this far past both faces (no coincident faces in the cut)


@dataclass(frozen=True)
class Seat:
    """A clip as placed on its host (`clip_frame`), in the host's own frame: `origin`, `u` (along the run), `v`, `n`
    (out of the face); `face` the planar face it sits on, `wall` the host's thickness under it along −n (inf: none
    behind)."""

    origin: tuple
    u: tuple
    v: tuple
    n: tuple
    face: object
    wall: float


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b) -> tuple:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _local(host_built, point) -> tuple:
    return host_built.to_local(point)


def _start(clip, built, host_built) -> tuple:
    """`(point, given)`: where the projection starts, in the host's own frame, and the coordinate along the face's
    normal `at` gives (None: left out, the outermost face is taken)."""
    n, at = clip.face, clip.at
    if isinstance(at, PartPoint):
        coords = [at.x, at.y, at.z]
        given = None
        axis = next((i for i in range(3) if abs(abs(n[i]) - 1) < 1e-12), None)
        if axis is not None and coords[axis] is not None:
            given = coords[axis] * n[axis]
        p = tuple(0.0 if c is None else c for c in coords)
        return p, given
    if isinstance(at, Port):
        from aicad.kernel.evaluate import port_frame

        p = _local(host_built, port_frame(built, at).origin)
        return p, _dot(p, n)
    point = at.point(built)  # a chain's slot (`DragChain.slot`, W2 Task 5): its point in the assembly's frame
    p = _local(host_built, point)
    return p, _dot(p, n)


def seat_of(built, clip) -> Seat:
    """Where `clip` sits on its host, read from the host's own body (before any cut) as placed in `built` (the clip's
    assembly, evaluated so far): its planar face whose outward normal is the clip's `face`, crossed by the line through
    `at` along that normal (the one `at` names along it, else the outermost), and the host's wall under it.
    `bad-clip` at the clip's line when no such face is there, naming the faces that face that way."""
    store = built.__dict__.setdefault("_seats", {})
    if id(clip) in store:
        return store[id(clip)]
    host_built = built.children[clip.host.name]
    shape = host_built.own.shape if host_built.own is not None else None
    if shape is None:
        raise ClipError(f"{clip.host.path} has no body for {clip.path} to sit on: put the clip on a part with one",
                        source=clip.source)
    n = clip.face
    p, given = _start(clip, built, host_built)
    base = tuple(c - _dot(p, n) * k for c, k in zip(p, n))  # the line's point on the plane through the origin
    hits, facing = [], []
    for face in faces_of(shape):
        if not is_planar(face):
            continue
        normal = plane_normal(face)
        if _dot(normal, n) < 1 - FACE_TOL:
            continue
        facing.append(face)
        from OCP.BRepAdaptor import BRepAdaptor_Surface

        location = BRepAdaptor_Surface(face).Plane().Location()
        height = _dot((location.X(), location.Y(), location.Z()), n)
        q = tuple(b + height * k for b, k in zip(base, n))
        if BRepClass_FaceClassifier(face, gp_Pnt(*q), 1e-6).State() != TopAbs_OUT:
            hits.append((height, q, face))
    if not hits:
        raise ClipError(_no_face(clip, facing, p, given), source=clip.source)
    height, q, face = (min(hits, key=lambda h: abs(h[0] - given)) if given is not None else max(hits,
                                                                                               key=lambda h: h[0]))
    u = clip.along
    v = _cross(n, u)
    seat = Seat(q, u, v, n, face, _wall(shape, q, n))
    store[id(clip)] = seat
    return seat


def _wall(shape, q, n) -> float:
    """The host's thickness from `q` (on its face) along −n: the nearest face the line meets inside it."""
    start = gp_Pnt(*(c - SKIN * k for c, k in zip(q, n)))
    found = IntCurvesFace_ShapeIntersector()
    found.Load(shape, 1e-7)
    found.Perform(gp_Lin(start, gp_Dir(*(-k for k in n))), 0.0, FAR)
    if not found.IsDone() or found.NbPnt() == 0:
        return math.inf
    return min(found.WParameter(i) for i in range(1, found.NbPnt() + 1)) + SKIN


def _no_face(clip, facing, p, given) -> str:
    from aicad.core.directions import direction_name

    name = direction_name(clip.face)
    where = ", ".join(f"{c:g}" for c in p)
    if not facing:
        return (f"{clip.host.path} has no planar face facing {name}: name one of its faces by its outward normal "
                f"(face=\"+z\"), in its own axes")
    return (f"no planar face of {clip.host.path} facing {name} lies under at ({where} in its axes): move at onto one "
            f"of its {len(facing)} faces facing {name}, or name another face")


def clip_frame(built, ref) -> Frame:
    """`ref` (a `ClipFrame`) as a frame in `built`'s frame (the clip's assembly): its seat (`seat_of`), its u along the
    run, its n out of the face, placed by its host's placement."""
    clip = ref.clip
    seat = seat_of(built, clip)
    host_built = built.children[clip.host.name]
    trsf = host_built.placement
    if trsf is None:
        return Frame(seat.origin, seat.u, seat.v, seat.n)
    o = gp_Pnt(*seat.origin).Transformed(trsf)
    axes = [gp_Dir(*a).Transformed(trsf) for a in (seat.u, seat.v, seat.n)]
    return Frame((o.X(), o.Y(), o.Z()), *((d.X(), d.Y(), d.Z()) for d in axes))


def plan_of_mount(built, clip):
    """`clip`'s `Mount` in its host as placed in `built` (`parts.clip_rules.mount_plan`): the host's process, its wall
    under the clip, a T-slot extrusion's slot, the printed-hole allowance, whether the face prints up, and the
    bundle's D (a tie slot's slots sit that far apart)."""
    from aicad.parts.clip_rules import mount_plan
    from aicad.parts.frame import Extrusion
    from aicad.process import print_direction_of, process_of
    from aicad.profile import active_profile

    store = built.__dict__.setdefault("_mounts", {})
    if id(clip) in store:
        return store[id(clip)]
    profile = active_profile()
    host = clip.host
    seat = seat_of(built, clip)
    process = process_of(host, profile).value
    up = print_direction_of(host, profile).value
    norm = math.sqrt(sum(c * c for c in up)) or 1.0
    slot = host.spec.slot.value if isinstance(host, Extrusion) else None
    from aicad.parts.clips import clip_bundle

    plan = mount_plan(clip.spec, clip.fix, clip.tie, process, seat.wall, slot=slot,
                      allowance=profile.hole_allowance.value, across_layers=abs(_dot(seat.n, up)) / norm > 0.7,
                      bundle=clip_bundle(clip))
    store[id(clip)] = plan
    return plan


def mount_solid(built, clip):
    """The solid `clip`'s mount cuts from its host, in the clip's own frame (z out of the face), or None (no feature:
    an adhesive mount, a T-slot clip). `bad-clip` at the clip's line when its host's process refuses its family."""
    plan = plan_of_mount(built, clip)
    if plan.refused:
        raise ClipError(plan.refused, source=clip.source)
    wall = seat_of(built, clip).wall
    solids = []
    for s in plan.shapes:
        if hasattr(s, "d"):
            top = s.top + (OVERSHOOT if s.top >= -1e-9 else 0.0)  # open at the face: past it
            bottom = s.bottom - (OVERSHOOT if s.bottom <= -wall + 1e-9 else 0.0)  # through the wall: past its back
            solids.append(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, bottom), gp_Dir(0, 0, 1)), s.d / 2,
                                                   top - bottom).Shape())
        else:
            (cx, cy, cz), (dx, dy, dz) = s.centre, s.size
            if cz + dz / 2 >= -1e-9:  # a slot open at the face: past it
                dz += OVERSHOOT
            solids.append(BRepPrimAPI_MakeBox(gp_Pnt(cx - s.size[0] / 2, cy - dy / 2, cz - s.size[2] / 2), dx, dy,
                                              dz).Shape())
    if not solids:
        return None
    shape = solids[0]
    for other in solids[1:]:
        fuse = BRepAlgoAPI_Fuse(shape, other)
        fuse.Build()
        shape = fuse.Shape()
    return shape


def mount_key(built, clip) -> str:
    """What a clip's mount depends on beyond its own body and place (the cut's cache key holds both): its row, its
    fixing and tie, the host's process, its wall, the printed-hole allowance, the bundle (a tie slot)."""
    plan = plan_of_mount(built, clip)
    return f"{clip.spec.name}:{clip.fix}:{getattr(clip.tie, 'name', None)}:{plan.words}"
```

In `src/aicad/core/part.py`:

```diff
diff --git a/src/aicad/core/part.py b/src/aicad/core/part.py
index 7f356340..6e051eb4 100644
--- a/src/aicad/core/part.py
+++ b/src/aicad/core/part.py
@@ -863,6 +863,13 @@ class Part(Node):
                 raise EncapsulationError(f"{what}, a meeting of {ref.meeting._assembly.path}; only a meeting of "
                                          f"{self.path} can place its child", path=child.path, source=source)
             return
+        if getattr(ref, "_aicad_clip_frame", False):  # W2: a clip's place on its host's face (aicad.parts.clips)
+            host = ref.clip.host
+            if host._owner is not self:
+                raise EncapsulationError(f"{what}: its host {host.path} is not a direct child of {self.path}: declare "
+                                         f"the clip in {type(host._owner).__name__}'s build()", path=child.path,
+                                         source=source)
+            return
         if isinstance(ref, Ref):
             owner = ref.node._owner
             if owner is self:
@@ -1180,6 +1187,11 @@ class Part(Node):
                 overrides = _overrides.get()
                 if overrides is not None:
                     overrides.apply(value)
+                after = getattr(type(value), "_after_assign", None)
+                if after is not None:  # W2: a part that registers its own nodes (a Clip, its mount's cut)
+                    object.__setattr__(self, name, value)
+                    after(value, self, name)
+                    return
         elif (not name.startswith("_") and name not in self._param_specs and not isinstance(value, Node)
               and _recording.get() is not self):
             self._external[name] = value
```

In `src/aicad/parts/__init__.py`:

```diff
diff --git a/src/aicad/parts/__init__.py b/src/aicad/parts/__init__.py
index c49cde9c..1db7a693 100644
--- a/src/aicad/parts/__init__.py
+++ b/src/aicad/parts/__init__.py
@@ -29,6 +29,7 @@ from aicad.parts.servos import Servo, ServoHorn
 from aicad.parts.tools import EndMill, Spindle
 from aicad.parts.cutting import cutting_force
 from aicad.parts.cables import Cable, CableError
+from aicad.parts.clips import Clip, ClipError, MountCut
 from aicad.parts.cable_checks import CableRule, ChainRule, cables_ok
 
 __all__ = [
@@ -36,7 +37,7 @@ __all__ = [
     "EndMill", "Spindle", "cutting_force", "tool_data", *tool_data.__all__,
     "Bracket", "DragChain", "Extrusion", "TNut", "frame_data", *frame_data.__all__,
     "Cable", "CableError", "CableRule", "ChainRule", "cables_ok", "cable_data", *cable_data.__all__,
-    "clip_data", *clip_data.__all__,
+    "Clip", "ClipError", "MountCut", "clip_data", *clip_data.__all__,
     "COUPLER_SLIT_20_6_35X8", "COUPLER_SLIT_25_6_35X8", "COUPLER_SLIT_25_6_35X10", "COUPLER_SLIT_25_8X10",
     "COUPLER_OLDHAM_20_6_35X8", "COUPLER_OLDHAM_25_6_35X10", "COUPLER_JAW_20B_6_35X8", "COUPLER_JAW_20R_6_35X8",
     "BallBearing", "BearingBlock", "Board", "Carriage", "Coupler", "FlangeNut", "Foot", "Idler", "LeadScrew",
```

In `src/aicad/parts/cable_rules.py`:

```diff
diff --git a/src/aicad/parts/cable_rules.py b/src/aicad/parts/cable_rules.py
index b18981ad..4ce79cd8 100644
--- a/src/aicad/parts/cable_rules.py
+++ b/src/aicad/parts/cable_rules.py
@@ -162,10 +162,12 @@ def band(length: float) -> float:
     return BEYOND * length
 
 
-def cut(free: float, slack: float, chain: float, clamps: float, ends: float, loops: float) -> tuple[float, float]:
-    """`(L_cut, L)`: L = free·(1 + slack) + chain + clamps + ends + loops (the harness tools' formula, slack on free
-    spans only), L_cut it rounded up to `ROUND` (A-620 is plus-only: never down)."""
-    exact = free * (1 + slack) + chain + clamps + ends + loops
+def cut(free: float, slack: float, chain: float, clamps: float, ends: float, loops: float,
+        clips: float = 0.0) -> tuple[float, float]:
+    """`(L_cut, L)`: L = free·(1 + slack) + chain + clamps + clips + ends + loops (the harness tools' formula, slack on
+    free spans only; W2: `clips` the straights through catalogue clips, no slack), L_cut it rounded up to `ROUND`
+    (A-620 is plus-only: never down)."""
+    exact = free * (1 + slack) + chain + clamps + clips + ends + loops
     return round_up(exact), exact
 
 
```

In `src/aicad/parts/cables.py`:

```diff
diff --git a/src/aicad/parts/cables.py b/src/aicad/parts/cables.py
index 494fd57d..87a6f482 100644
--- a/src/aicad/parts/cables.py
+++ b/src/aicad/parts/cables.py
@@ -162,11 +162,16 @@ class Cable(Part):
                                      f"other: list it once in via=", source=source)
                 seen.add(id(target))
                 made.append(target)
+            elif _is_clip(target):  # W2: a catalogue clip, passed straight across its width at its axis
+                if any(v is target for v in made):
+                    raise CableError(f"{item} is in via twice: a cable passes a clip once: list it once in via=",
+                                     source=source)
+                made.append(target)
             elif isinstance(item, Port):
                 made.append(_frame_port(item, "clip", source))
             else:
-                raise CableError(f"via lists the clips (frame ports) and drag chains (DragChain) the cable passes, in "
-                                 f"order from ends[0]; got {_got(item)}", source=source)
+                raise CableError(f"via lists the clips (frame ports) and drag chains (DragChain) the cable passes, and "
+                                 f"its catalogue clips (Clip), in order from ends[0]; got {_got(item)}", source=source)
         if spec.stock is not None and not spec.flex_rated and seen:  # fix batch 4 (m3): a rated one rides
             raise CableError(f"{spec.name} is not chain-rated ({spec.stock.source.title}: a plain lead): end it at a "
                              f"port on the carriage before the chain's moving bracket (a terminal, hardware=JST_XH), "
@@ -256,12 +261,17 @@ class Cable(Part):
         return tuple((c, end, p) for c in self.chains for end, p in zip(("fixed", "moving"), c.clamps)
                      if isinstance(p, Port))
 
+    @property
+    def clips(self) -> tuple:
+        """W2: its catalogue clips (`Clip`s in `via`), in order."""
+        return tuple(v for v in self._via if _is_clip(v))
+
     @property
     def stops(self) -> tuple:
-        """Its end, clip and external clamp ports (no chain): ends[0], the clips in order, the clamps, ends[1] (`route`
-        orders the clamps along it)."""
-        return (self._ends[0], *(v for v in self._via if isinstance(v, Port)), *(p for _, _, p in self.clamps),
-                self._ends[1])
+        """Its end, clip and external clamp ports (no chain): ends[0], the clips in order (a catalogue clip by its
+        `cable` port, W2), the clamps, ends[1] (`route` orders the clamps along it)."""
+        return (self._ends[0], *(stop_port(v) for v in self._via if isinstance(v, Port) or _is_clip(v)),
+                *(p for _, _, p in self.clamps), self._ends[1])
 
     @property
     def holders(self) -> tuple:
@@ -288,6 +298,17 @@ def model_cables(part) -> tuple:
     return tuple(out)
 
 
+def _is_clip(item) -> bool:
+    from aicad.parts.clips import Clip
+
+    return isinstance(item, Clip)
+
+
+def stop_port(item):
+    """The port a via item stops the cable at: a frame port itself, a catalogue clip's `cable` port (W2)."""
+    return item.ports["cable"] if _is_clip(item) else item
+
+
 def _same(p, q) -> bool:
     return port_origin(p) is port_origin(q)
 
@@ -389,7 +410,7 @@ def route(cable, enter: dict) -> tuple:
     `((item, chain), ...)`: `chain` the clamp's chain, None for a clip or a chain."""
     out = []
     for item in cable.via:
-        if isinstance(item, Port):
+        if isinstance(item, Port) or _is_clip(item):
             out.append((item, None))
             continue
         fixed, moving = item.clamps
@@ -400,6 +421,17 @@ def route(cable, enter: dict) -> tuple:
     return tuple(out)
 
 
+def held_ways(way, sign: int, width: float) -> tuple:
+    """`(entry, exit)`: a clip's two ways for a cable passing it `sign` (+1: along its run, −1: against it), `width`/2
+    either side of its axis point `way` (W2 spec §4: straight across the clip's width; 0 for a bare port)."""
+    from aicad.parts.cable_path import Way
+
+    d = tuple(sign * c for c in way.direction)
+    half = width / 2
+    return (Way(tuple(p - half * c for p, c in zip(way.point, d)), d),
+            Way(tuple(p + half * c for p, c in zip(way.point, d)), d))
+
+
 def plan_of(cable, ways: dict, brackets: dict, slots: dict | None = None) -> Plan:
     """`cable`'s plan from its stops' frames as built (`ways`: id(port) -> Way, its origin and n; a clamp's offset to
     the cable's slot) and its chains' brackets (`brackets`: id(chain) -> (the fixed bracket's Way, the moving one's),
@@ -409,8 +441,8 @@ def plan_of(cable, ways: dict, brackets: dict, slots: dict | None = None) -> Pla
     top, spec = cable.owner, cable.spec
     enter, prev = {}, ways[id(cable.ends[0])].point
     for item in cable.via:
-        if isinstance(item, Port):
-            prev = ways[id(item)].point
+        if isinstance(item, Port) or _is_clip(item):
+            prev = ways[id(stop_port(item))].point
             continue
         fixed, moving = brackets[id(item)]
         enter[id(item)] = "fixed" if math.dist(prev, fixed.point) <= math.dist(prev, moving.point) else "moving"
@@ -421,6 +453,9 @@ def plan_of(cable, ways: dict, brackets: dict, slots: dict | None = None) -> Pla
         if isinstance(item, Port):  # a clip, or a chain's external clamp
             seq.append(("clip", ways[id(item)], motions_of(port_origin(item).owner, top)[0]))
             continue
+        if _is_clip(item):  # W2: a catalogue clip, its way at its axis; passed straight across its width
+            seq.append(("held", ways[id(stop_port(item))], motions_of(item, top)[0], item.width))
+            continue
         fixed, moving = brackets[id(item)]
         rigid, rolled = motions_of(item, top)
         if enter[id(item)] == "fixed":
@@ -440,17 +475,19 @@ def plan_of(cable, ways: dict, brackets: dict, slots: dict | None = None) -> Pla
         radii.append((spec.radius(moved), moved))
         motions.append((seq[i][2], seq[i + 1][2]))
     signs = []
-    for i, (kind, way, _) in enumerate(seq):
-        if kind != "clip":
+    for i, (kind, way, *rest) in enumerate(seq):
+        if kind not in ("clip", "held"):
             continue
         before, after = seq[i - 1][1], seq[i + 1][1]
-        if seq[i - 1][0] == "clip":  # the clip before it, as it is passed
-            before = Way(before.point, tuple(signs[-1] * c for c in before.direction))
+        if seq[i - 1][0] in ("clip", "held"):  # the clip before it, as it is passed (a held one left at its exit)
+            w0 = seq[i - 1][3] / 2 if seq[i - 1][0] == "held" else 0.0
+            before = held_ways(before, signs[-1], 2 * w0)[1]
         r_in, r_out = radii[span_of[i - 1]][0], radii[span_of[i]][0]
+        width = rest[1] if kind == "held" else 0.0
 
         def turned(sign):
-            here = Way(way.point, tuple(sign * c for c in way.direction))
-            return _turns(before, here, r_in) + _turns(here, after, r_out)
+            entry, leave = held_ways(way, sign, width)
+            return _turns(before, entry, r_in) + _turns(leave, after, r_out)
 
         signs.append(min((1, -1), key=turned))
     return Plan(tuple(signs), enter, dict(slots or {id(c): 0.0 for c in cable.chains}), tuple(radii), tuple(motions),
```

In `src/aicad/kits/mech/checks.py`:

```diff
diff --git a/src/aicad/kits/mech/checks.py b/src/aicad/kits/mech/checks.py
index 45cb3a31..98eb40e3 100644
--- a/src/aicad/kits/mech/checks.py
+++ b/src/aicad/kits/mech/checks.py
@@ -358,6 +358,7 @@ def _belt_pairs(assembly, belts, rides) -> tuple:
         skip |= {id(b) for b in belts[:i]}
         if _is_cable(belt):
             skip |= {id(c) for c in units if _is_cable(c)}
+            skip |= {id(c) for c in belt.clips}  # W2: its clips hold it: their fit is cables_ok's, never a sweep's
         out += [(belt, c) for c in units if id(c) not in skip]
     return tuple(out)
 
```

In `src/aicad/kits/mech/slide.py`:

```diff
diff --git a/src/aicad/kits/mech/slide.py b/src/aicad/kits/mech/slide.py
index 42745b0a..e5972d7b 100644
--- a/src/aicad/kits/mech/slide.py
+++ b/src/aicad/kits/mech/slide.py
@@ -128,7 +128,7 @@ class Slide(Exported):
 
     @property
     def moving(self) -> tuple[Part, ...]:
-        return (self.part, *self.carried)
+        return carrying(self.part, self.carried)
 
     @property
     def stroke(self) -> Quantity:
@@ -386,3 +386,12 @@ class BallScrewPair(LeadScrewPair):
 
     def __repr__(self) -> str:
         return f"BallScrewPair({self.screw.name})"
+
+
+def carrying(part, carried) -> tuple:
+    """A motion's moving parts: its `part`, its `carried` and the clips on them (W2 spec §2: a clip moves with its host,
+    so a motion carrying the host carries it; a clip inside a carried sub-assembly moves with it already)."""
+    from aicad.parts.clips import clips_on
+
+    moved = (part, *carried)
+    return (*moved, *clips_on(moved))
```

In `src/aicad/kits/mech/swing.py`:

```diff
diff --git a/src/aicad/kits/mech/swing.py b/src/aicad/kits/mech/swing.py
index 0b25edb1..56f129c7 100644
--- a/src/aicad/kits/mech/swing.py
+++ b/src/aicad/kits/mech/swing.py
@@ -55,7 +55,9 @@ class Swing(Exported):
 
     @property
     def moving(self) -> tuple:
-        return (self.part, *self.carried)
+        from aicad.kits.mech.slide import carrying
+
+        return carrying(self.part, self.carried)
 
     @property
     def span(self) -> Quantity:
@@ -138,4 +140,6 @@ class Follower(Exported):
 
     @property
     def moving(self) -> tuple:
-        return (self.part, *self.carried)
+        from aicad.kits.mech.slide import carrying
+
+        return carrying(self.part, self.carried)
```

In `src/aicad/kernel/boolean.py`:

```diff
diff --git a/src/aicad/kernel/boolean.py b/src/aicad/kernel/boolean.py
index 4560e88c..97cecb53 100644
--- a/src/aicad/kernel/boolean.py
+++ b/src/aicad/kernel/boolean.py
@@ -138,8 +138,10 @@ def apply_cut(built, cut: Cut, cache=None, stats: dict | None = None) -> None:
     target's: its key holds the meeting's parts' own keys and their
     relative placement, and its faces are tagged with the region's key
     (`fl_meeting.slabs`)."""
+    from aicad.parts.clips import is_clip
+
     target = built.children[cut.target.name]
-    nodes = [built.children[t.name] for t in cut.parts]
+    nodes = [built.children[t.name] for t in cut.parts if not is_clip(t)]  # W2: a clip cuts with its mount, not a body
     for node in (target, *nodes):
         if node.local_body is None:
             raise ModelError(f"{cut.path}: {node.part.path} has no body", path=cut.path, code="needs-body",
@@ -161,6 +163,19 @@ def apply_cut(built, cut: Cut, cache=None, stats: dict | None = None) -> None:
                 owners.append(index)
             relative.append(rel)
             tool_keys.append(own)
+        elif is_clip(tool):  # W2: its mount (`kernel.clips.mount_solid`), keyed by what sizes it
+            from aicad.kernel.clips import mount_key, mount_solid
+
+            node = built.children[tool.name]
+            solid = mount_solid(built, tool)
+            if solid is None:  # no feature (an adhesive base, a T-slot clip): nothing to cut
+                continue
+            rel = _relative(inverse, node.placement)
+            shapes.append(solid.Moved(TopLoc_Location(rel)))
+            tags.append(Tag(cut, "cut_by", key=tool.name))
+            owners.append(index)
+            relative.append(rel)
+            tool_keys.append(None if node.key is None else f"{tool.name}:{node.key}:{mount_key(built, tool)}")
         else:
             node = built.children[tool.name]
             rel = _relative(inverse, node.placement)
@@ -169,6 +184,8 @@ def apply_cut(built, cut: Cut, cache=None, stats: dict | None = None) -> None:
             owners.append(index)
             relative.append(rel)
             tool_keys.append(None if node.key is None else f"{tool.name}:{node.key}")
+    if not shapes:  # W2: a clip whose mount makes no feature in this host
+        return
     key = None
     if cache is not None:
         key = cut_key(target.key, tool_keys, [_matrix(r) for r in relative], cut.clearance, name=cut.name)
```

In `src/aicad/kernel/cable_checks.py`:

```diff
diff --git a/src/aicad/kernel/cable_checks.py b/src/aicad/kernel/cable_checks.py
index 9d5360a4..deb9dc28 100644
--- a/src/aicad/kernel/cable_checks.py
+++ b/src/aicad/kernel/cable_checks.py
@@ -520,11 +520,18 @@ def _seated(node, decl, f: Facts):
         for stop, way in ((fr.stop_a, fr.way_a), (fr.stop_b, fr.way_b)):
             if stop[0] == "port":
                 points.setdefault(id(stop[1]), (stop[1], way.point))
+    from aicad.parts.clips import is_clip
+
     lines, bad = [], []
     for port in cable.stops:
         port, point = points.get(id(port), (port, None))
         if point is None:
             continue
+        if is_clip(port_origin(port).owner):  # W2 spec §4: a catalogue clip sits on its host by construction
+            clip_ = port_origin(port).owner
+            lines.append(f"{label(node, port)} in {clip_.spec.name} on {rel(node, clip_.host)} (a catalogue clip: "
+                         f"on its face by construction, the cable at its axis)")
+            continue
         on = seats(node, port)
         own = port_origin(port).owner
         if not on:
@@ -774,7 +781,7 @@ def _clear(node, decl, f: Facts):
     r = cable.spec.od.value / 2
     units: dict = {}
     obstacles = _obstacles(node)
-    own_chains = {id(c) for c in cable.chains}
+    own_chains = {id(c) for c in (*cable.chains, *cable.clips)}  # W2: nor its clips (their fit is cables_ok's)
     skipped, met, pairs, flexed = [], None, 0, []
     for fr in f.solved.free:
         if fr.span is None:  # drawn as its chord: the turn line's
@@ -957,10 +964,11 @@ def length_terms(cable, f: Facts) -> dict:
     clamped = clamp_spans(cable, f)
     clamps = sum(_worst(fr, s) for fr, s in zip(f.solved.free, f.sampled) if fr.index in clamped)
     ends = end_terms(cable)
+    clips = f.solved.held_length  # W2: straight through each catalogue clip, no slack
     cut, exact = cr.cut(f.free - clamps, cable.slack, f.solved.chain_length, clamps, sum(e[1] for e in ends),
-                        cable.loop.value)
+                        cable.loop.value, clips)
     return {"free": f.free - clamps, "slack": cable.slack, "chain": f.solved.chain_length, "clamps": clamps,
-            "ends": ends, "loop": cable.loop.value, "exact": exact, "cut": cut, "band": cr.band(cut)}
+            "clips": clips, "ends": ends, "loop": cable.loop.value, "exact": exact, "cut": cut, "band": cr.band(cut)}
 
 
 def extreme_pose(decl, f: Facts, shortest: bool = False) -> str | None:
@@ -1006,6 +1014,9 @@ def clamp_marks(node: Built, cable, f: Facts, terms: dict) -> list:
     worst = {fr.index: _worst(fr, s) for fr, s in zip(f.solved.free, f.sampled)}
     out, run = [], terms["ends"][0][1]
     for part in f.solved.parts:
+        if hasattr(part, "clip"):  # W2: straight through a catalogue clip
+            run += part.length
+            continue
         if hasattr(part, "span"):  # a free span
             if part.index in clamped:
                 first = part.stop_a[0] == "port"  # the clamp before its bracket
@@ -1059,7 +1070,7 @@ def _reaches(node, decl, f: Facts):
                       f"first"), None, ()
     ends = end_terms(cable)
     loop = cable.loop.value
-    need = f.free + f.solved.chain_length + sum(e[1] for e in ends) + loop
+    need = f.free + f.solved.chain_length + f.solved.held_length + sum(e[1] for e in ends) + loop
     have, words = _have(cable)
     pose = extreme_pose(decl, f)
     where = f"at {pose}" if pose else "as built (no listed motion moves its ends apart)"
@@ -1145,13 +1156,16 @@ def _length(node, decl, f: Facts):
     chains = "".join(f" + chain {_mm(s.length)} ({s.chain.links} links; ±{band:.0f}mm off its neutral line)"
                      for s, (_, band) in zip(f.solved.sections, bands))
     clamps = f" + clamps {_mm(t['clamps'])} (bracket to clamp)" if t["clamps"] else ""
+    n_held = len(f.solved.held)
+    clamps += (f" + clips {_mm(t['clips'])} (straight through {n_held} clip{'' if n_held == 1 else 's'})"
+               if n_held else "")
     ends = "".join(f" + {_end_words(n, a, p)}" for n, a, p, _, _ in t["ends"])
     loop = f" + loop {_mm(t['loop'])} (given)" if t["loop"] else ""
     if given is None:
         head = f"cut {t['cut']:g}mm +{t['band']:g}/−0 (A-620)"
     else:  # its run as reaches reads it: the path at its worst, its ends and its loop, no slack
         what = "its length=" if cable.length is not None else "a stock lead of"
-        run = f.free + t["chain"] + sum(e[1] for e in t["ends"]) + t["loop"]
+        run = f.free + t["chain"] + t["clips"] + sum(e[1] for e in t["ends"]) + t["loop"]
         head = f"not cut ({what} {_mm(given.value)}: the reaches line compares): its run {_mm(run)}"
     message = f"{rel(node, cable)}: {head}: free {_mm(t['free'])} {how}{chains}{clamps}{ends}{loop}"
     has = t["cut"] if given is None else given.value  # what it weighs: its cut, or the length it comes in
@@ -1175,6 +1189,8 @@ def _length(node, decl, f: Facts):
               Input("in_chain_band", ", ".join(f"±{band:.1f}mm" for _, band in bands), "derived",
                     "π·(hi − d)/2: not added (the installer sets it at the clamp marks)"),
               Input("clamps", Quantity(t["clamps"], "length"), "measured", "bracket to clamp"),
+              Input("clips", Quantity(t["clips"], "length"), "derived",
+                    "straight through each catalogue clip's width (W2 spec §4)"),
               *(Input(f"end {'ab'[i]}", Quantity(a, "length"), p, f"{n}: {src}")
                 for i, (n, a, p, src, _) in enumerate(t["ends"])),
               *(Input(f"terminal {'ab'[i]}", "" if term is None else term.name, "declared", "")
```

In `src/aicad/kernel/cables.py`:

```diff
diff --git a/src/aicad/kernel/cables.py b/src/aicad/kernel/cables.py
index 397f3e34..94798f06 100644
--- a/src/aicad/kernel/cables.py
+++ b/src/aicad/kernel/cables.py
@@ -22,7 +22,7 @@ from aicad.kernel.faces import FaceKey, faces_of, volume
 from aicad.kernel.tagged import TaggedShape
 from aicad.kernel.units import _below, rel
 from aicad.parts.cable_path import PIECE_TOL, Line, Way, chain_line, moved_piece, moved_spans, reversed_piece
-from aicad.parts.cables import CableError, plan_of, route
+from aicad.parts.cables import CableError, held_ways, plan_of, route, stop_port
 from aicad.refs.tags import Tag, TagTable
 
 # one run's cable plans: (id(node), id(cable)) -> Plan (`kernel.measure.run_checks` sets it: every sweep's bands
@@ -52,13 +52,35 @@ def _moved(point, direction, trsf):
 def stop_way(node: Built, port, moves=None) -> Way:
     """An end's or a clip's frame as an oriented point (its origin, its n), moved at `moves` by what holds it: the
     part of the port it forwards (`port_origin`), keyed by its path below `node` (a forwarded port's owner, the
-    forwarding assembly, is no unit, and no step moves it)."""
+    forwarding assembly, is no unit, and no step moves it). A catalogue clip's `cable` port (W2) is lifted to the
+    cable's axis: its seat plus half the bundle through it, for a clip the cable rests on (`clip_lift`)."""
     frame = port_frame(node, port)
-    trsf = None if moves is None else moves.get(rel(node, port_origin(port).owner))
-    point, n = _moved(frame.origin, frame.n, trsf)
+    owner = port_origin(port).owner
+    origin = frame.origin
+    lift = clip_lift(node, owner)
+    if lift is not None:
+        origin = tuple(o + lift[0] * z for o, z in zip(origin, lift[1]))
+    trsf = None if moves is None else moves.get(rel(node, owner))
+    point, n = _moved(origin, frame.n, trsf)
     return Way(point, n)
 
 
+def clip_lift(node: Built, part):
+    """`(mm, z)`: how far a catalogue clip's cable port is lifted to the cable's axis (half the bundle through it, a
+    clip the cable rests on: W2 spec §4; 0 for one that holds it in its opening) and its face's normal in `node`'s
+    frame; None for any other part."""
+    from aicad.parts.clips import clip_bundle, is_clip
+
+    if not is_clip(part):
+        return None
+    built = _below(node, part)
+    z = gp_Dir(0, 0, 1)
+    if built is not None and built.placement is not None:
+        z = z.Transformed(built.placement)
+    lift = 0.0 if part.spec.axis_fixed is not None else clip_bundle(part) / 2
+    return lift, (z.X(), z.Y(), z.Z())
+
+
 def label(node: Built, port) -> str:
     """A port as a cable's messages name it: its path below `node` (`x.plate.z_join`)."""
     return f"{rel(node, port.owner)}.{port.name}"
@@ -128,6 +150,21 @@ def section(node: Built, chain, enter: str, slot: float, moves=None, decl=None)
                    Way(pieces[-1].end, pieces[-1].end_tangent))
 
 
+@dataclass(frozen=True)
+class Held:
+    """A cable's straight through a catalogue clip (W2 spec §4): `clip`, its `label` and `port`, its `pieces` (one line
+    `width` long at the cable's axis), its `length`, `way_in` and `way_out` (the clip's entry and exit as the cable
+    passes it)."""
+
+    clip: object
+    label: str
+    port: object
+    pieces: tuple
+    length: float
+    way_in: Way
+    way_out: Way
+
+
 @dataclass(frozen=True)
 class Free:
     """A free span: its `index`, the stops it runs between (`a`, `b` their labels; `stop_a`, `stop_b`: ("port",
@@ -174,13 +211,28 @@ class Solved:
     def chain_length(self) -> float:
         return sum(s.length for s in self.sections)
 
+    @property
+    def held(self) -> tuple:
+        """W2: its straights through catalogue clips, in order."""
+        return tuple(p for p in self.parts if isinstance(p, Held))
+
+    @property
+    def held_length(self) -> float:
+        return sum(h.length for h in self.held)
+
     def pieces(self, free_only: bool = False) -> list:
-        """`(tag, piece)` in order: `span<i>` for a free span's, `chain<j>` for a chain section's."""
-        out, j = [], 0
+        """`(tag, piece)` in order: `span<i>` for a free span's, `chain<j>` for a chain section's, `clip<k>` for a clip's
+        straight (W2: with the chain sections, never swept: inside its clip)."""
+        out, j, k = [], 0, 0
         for p in self.parts:
             if isinstance(p, Free):
                 out += [(f"span{p.index}", q) for q in p.pieces]
                 continue
+            if isinstance(p, Held):
+                if not free_only:
+                    out += [(f"clip{k}", q) for q in p.pieces]
+                k += 1
+                continue
             if not free_only:
                 out += [(f"chain{j}", q) for q in p.pieces]
             j += 1
@@ -235,6 +287,13 @@ def _stops(node: Built, cable, moves, plan, decl) -> tuple:
     stops.append((label(node, a), stop_way(node, a, moves), ("port", a)))
     k = 0
     for item, chain in route(cable, plan.enter):
+        if _is_clip(item):  # W2: a catalogue clip, straight across its width at its axis
+            port = stop_port(item)
+            entry, leave = held_ways(stop_way(node, port, moves), plan.signs[k], item.width)
+            stops.append(Held(item, label(node, port), port, (Line(entry.point, leave.point),), item.width, entry,
+                              leave))
+            k += 1
+            continue
         if isinstance(item, Port):  # a clip, or a chain's external clamp
             w = stop_way(node, item, moves) if chain is None else clamp_way(node, chain, item, plan.slot[id(chain)],
                                                                              moves, decl)
@@ -247,8 +306,8 @@ def _stops(node: Built, cable, moves, plan, decl) -> tuple:
     stops.append((label(node, b), Way(w.point, tuple(plan.arrive * c for c in w.direction)), ("port", b)))
     problems = []
     for i, (here, there) in enumerate(zip(stops, stops[1:])):
-        wa = here.way_out if isinstance(here, Section) else here[1]
-        wb = there.way_in if isinstance(there, Section) else there[1]
+        wa = here.way_out if isinstance(here, (Section, Held)) else here[1]
+        wb = there.way_in if isinstance(there, (Section, Held)) else there[1]
         problems.append((wa, wb, plan.radii[i][0]))
     return stops, problems
 
@@ -261,10 +320,15 @@ def _parts(node: Built, stops, plan, found) -> list:
             out = "moving" if here.enter == "fixed" else "fixed"
             la, wa, sa = f"{rel(node, here.chain)}.{out}", here.way_out, (out, here.chain)
             parts.append(here)
+        elif isinstance(here, Held):  # W2: leaving a clip at its exit
+            la, wa, sa = here.label, here.way_out, ("port", here.port)
+            parts.append(here)
         else:
             la, wa, sa = here
         if isinstance(there, Section):
             lb, wb, sb = f"{rel(node, there.chain)}.{there.enter}", there.way_in, (there.enter, there.chain)
+        elif isinstance(there, Held):
+            lb, wb, sb = there.label, there.way_in, ("port", there.port)
         else:
             lb, wb, sb = there
         radius, moving = plan.radii[i]
@@ -275,6 +339,12 @@ def _parts(node: Built, stops, plan, found) -> list:
     return parts  # its last stop is always ends[1], never a chain
 
 
+def _is_clip(item) -> bool:
+    from aicad.parts.clips import is_clip
+
+    return is_clip(item)
+
+
 def _edge(piece):
     if isinstance(piece, Line):
         return BRepBuilderAPI_MakeEdge(gp_Pnt(*piece.start), gp_Pnt(*piece.end)).Edge()
```

In `src/aicad/kernel/connections.py`:

```diff
diff --git a/src/aicad/kernel/connections.py b/src/aicad/kernel/connections.py
index 88351b74..4323d0f7 100644
--- a/src/aicad/kernel/connections.py
+++ b/src/aicad/kernel/connections.py
@@ -570,10 +570,12 @@ class Graph:
     def __init__(self, node: Built):
         self.node = node
         from aicad.kernel.cables import is_cable
+        from aicad.parts.clips import is_clip
 
-        # W1: a cable joins nothing (its end cap on a port's face would read as a contact in compression)
+        # W1: a cable joins nothing (its end cap on a port's face would read as a contact in compression); W2: nor a
+        # clip (it carries no load between parts, and its mount is cut for it)
         self.kids = {name: c for name, c in node.children.items()
-                     if c.part.kind != "tool" and c.solids() and not is_cable(c.part)}
+                     if c.part.kind != "tool" and c.solids() and not is_cable(c.part) and not is_clip(c.part)}
         self.boxes = {name: _box(c.shape, TOUCH * 2) for name, c in self.kids.items()}
         self._links: dict = {}
         self._joints = _joined(node)
```

In `src/aicad/kernel/evaluate.py`:

```diff
diff --git a/src/aicad/kernel/evaluate.py b/src/aicad/kernel/evaluate.py
index cd0a0f86..8713b57c 100644
--- a/src/aicad/kernel/evaluate.py
+++ b/src/aicad/kernel/evaluate.py
@@ -1287,6 +1287,9 @@ def _placement_order(part: Part) -> list[Step]:
             return [cut_step[id(ref.node)]] if id(ref.node) in cut_step else []
         if isinstance(ref, MeetingFrame):  # a meeting's edge frame: after the meeting
             return [meeting_step[id(ref.meeting)]] if id(ref.meeting) in meeting_step else []
+        if getattr(ref, "_aicad_clip_frame", False):  # W2: a clip's seat on its host: after the host is placed
+            host = ref.clip.host
+            return [placing[id(host)]] if id(host) in placing else []
         return []
 
     def earlier_cuts(step: Step) -> list[Step]:
@@ -1394,6 +1397,10 @@ def _frame_in(built: Built, ref, owner) -> Frame:
         return built.frame_of(ref)
     if isinstance(ref, MeetingFrame):
         return edge_frame(built, ref)
+    if getattr(ref, "_aicad_clip_frame", False):  # W2: a clip on its host's face (`kernel.clips.clip_frame`)
+        from aicad.kernel.clips import clip_frame
+
+        return clip_frame(built, ref)
     (dref,) = frame_refs(ref, "on", None)
     if isinstance(dref.datum, Origin):
         return WORLD
```

In `src/aicad/kernel/measure.py`:

```diff
diff --git a/src/aicad/kernel/measure.py b/src/aicad/kernel/measure.py
index 9dd94aab..a9bc4284 100644
--- a/src/aicad/kernel/measure.py
+++ b/src/aicad/kernel/measure.py
@@ -1006,6 +1006,9 @@ def _no_interference(node: Built, decl: NoInterference, a: Built, b: Built) -> C
         if is_chain(chain) and _is_cable(cable) and any(chain is c for c in cable.chains):
             return _result(node, decl, PASS, f"{chain.path} carries {cable.path}: their fit is cables_ok's slot and "
                            f"width, not a clearance (the cable is drawn on the chain's neutral line)")
+        if _is_cable(cable) and any(chain is c for c in cable.clips):  # W2
+            return _result(node, decl, PASS, f"{chain.path} holds {cable.path}: their fit is cables_ok's fits rule, "
+                           f"not a clearance (the cable is drawn on the clip's axis)")
     ua, ub = _units(a), _units(b)
     pairs = _pairs(a, b)
     shapes = {id(u): _shape(u) for u in ua + ub}
```

In `src/aicad/diagnostics.py`:

```diff
diff --git a/src/aicad/diagnostics.py b/src/aicad/diagnostics.py
index de96f82f..257e3a07 100644
--- a/src/aicad/diagnostics.py
+++ b/src/aicad/diagnostics.py
@@ -137,6 +137,9 @@ STOPPING = frozenset({
     # is neither a port nor a chain, a waypoint behind an unexported child, a stock lead through a chain, a junction
     # two cables both start or both end at
     "bad-cable",
+    # a clip that cannot be declared or placed (W2, aicad.parts.Clip): a host that is not a direct child, no planar
+    # face under it, its run out of the face's plane, a family the host's process refuses, a tie wider than it takes
+    "bad-clip",
     # E1 (aicad.structure): a load on no port, a support on nothing, a path that is not connected
     "bad-load",
     # E1: a holds frame that is a mechanism under its loads, its joints rigid (a singular frame)
```

In `docs/superpowers/specs/2026-09-26-aicad-design.md`:

```diff
diff --git a/docs/superpowers/specs/2026-09-26-aicad-design.md b/docs/superpowers/specs/2026-09-26-aicad-design.md
index bf6e0e7d..ddcf8a09 100644
--- a/docs/superpowers/specs/2026-09-26-aicad-design.md
+++ b/docs/superpowers/specs/2026-09-26-aicad-design.md
@@ -512,6 +512,7 @@ With `hole_dx=45*mm` on the case only, the build stops with `port-mismatch`; wit
 - `bad-part` (error): a bought-in part (`aicad.parts`) of a size or variant the tables lack, naming the sizes they have: `Nema size 11: aicad.parts has NEMA 14, 17 and 23 (Nema(17)); a part of your own is ...` (*D1*)
 - `bad-belt` (error): a belt that cannot be solved: fewer than two wraps, crossing spans, a wrap or a clamp off the belt's plane, a toothed wrap on its back, ends that are not clamp frames, a closed loop with clamps (G2b)
 - `bad-cable` (error): a cable that cannot be declared or solved: an end or a clip that is not a frame port (no direction), a via that is neither a port nor a drag chain, or the same chain twice, a waypoint behind a child that does not export it, a stock lead through a chain, a junction two cables both start or both end at (W1)
+- `bad-clip` (error): a clip that cannot be declared or placed, at its `Clip(...)` line, naming the fix: a host that is not a direct child of the declaring assembly, no planar face with that normal under `at`, `along` out of the face's plane, a family the host's process refuses (a push mount on an extrusion, a printed tie slot on aluminium), a wall under the panel's minimum, `fix="screw"` on a row with no fixing hole, a tie wider than the row takes (W2)
 - `bad-load` (error): a load on no port, a support on nothing (or on a part of the path, which is held at a port), a path that is not connected, a `loads=` item that is not a load; at the line, or a failed `holds` with this code when found at measure time (E1)
 - `structure-unsolved` (error): a `holds` frame that is a mechanism under its loads with its joints rigid (a singular frame), naming the free motion ("b is free to move along y"): join it more stiffly, or hold it (`supports=`) (E1)
 - `bad-hole` (error): a hole spec (`aicad.hole`) misused, at its line: a seat that does not match the head (`seat="countersink"` needs a flat head, `"counterbore"` a socket head), `hole.tapped(..., modelled=False)` on an FDM part (a print cannot take a tap drill; *G2a: `hole.tapped` is modelled there otherwise*), a negative `recess`, a pilot `kind` other than forming or machine, a bore fit other than press, snug or slide, or a `Holes(spec, depth=)` no deeper than its seat *(M6a)*
```


- [ ] **Step 4: Run them and the run-also list.** `uv run pytest tests/mech/test_w2_clip.py tests/parts/test_fuzz_w2_mount.py tests/mech/test_w2_mount_cut.py tests/mech/test_w1_seated_clear.py tests/mech/test_w1_declared.py tests/mech/test_w1_cable_rules.py tests/mech/test_w1_cable_turns.py tests/mech/test_w1_depth.py tests/mech/test_w1_body.py tests/core/test_assembly.py tests/test_meta.py tests/test_codes.py tests/test_errors.py tests/test_project.py -q -p no:randomly`. Expected: all pass (W1's numbers unchanged: a cable with no catalogue clip takes W1's path).

- [ ] **Step 5: Commit.** `W2 Task 3: Clip: placed on its host's face, drawn, its mount cut by the host's process, the cable straight through it at its axis, carried with its host, bad-clip`.

---

### Task 4: W1's changes: slack where FAA puts it, free spans at k·d + D/2, a clip's sense looking ahead; the machines re-pinned (model: most capable)

Spec §6 (the user's answer 2). Three changes to W1, each moving numbers the machines and W1's tests pin (Measured 4):
- **Slack** goes on a cable's terminal spans and its moving spans only; a still span between two supports (two clips, a clip and a chain's bracket) is taut (Decision 15). `cable_rules.cut(free, slack, ..., taut=)` takes the taut spans apart; `kernel.cable_checks.slacked()` says which spans take slack; the `length` line keeps W1's words and adds "; Xmm taut between supports"; the `slack` rule says where it stows and each taut span's sag (`cable_rules.sag`: 0 of FAA's 12.7mm), keeping W1's "no free span changes length".
- **The radius**, R = k·d + D/2 on the centre line (`cable_rules.free_radius`, Decision 16); `plan_of`'s radii use it; `turn` says "(k_fixed 5·9mm, igus) + D/2 4.5mm (aicad's reading ...)"; `life` reads k at the inner surface. Chains keep igus's R.
- **The sense** of each clip looks one clip ahead both ways (Decision 14).

The machines: the router's spindle clip 2mm higher (Decision 17), the plotter's docstring (R22, R42); every pinned number recomputed, each edit carrying its reason.

**Files:**
- Modify: `src/aicad/parts/cable_rules.py` (`NEXANS_INNER`, `AICAD_INNER`, `FAA_SLACK`, `SAG_MAX`, `cut(taut=)`, `free_radius`, `sag`), `src/aicad/parts/cables.py` (`plan_of`'s radii and the look-ahead sense), `src/aicad/kernel/cable_checks.py` (`slacked`, the taut term, `slack_places`, the length, turn, life and slack lines), `examples/router/lib/router_parts.py`, `examples/router/parts/router.py`, `examples/plotter/parts/plotter.py` (docstrings and the mast's clip).
- Create (tests): `tests/parts/test_w2_slack.py`, `tests/parts/test_fuzz_w2_slack.py`; add `TwoClips` and its test to `tests/mech/test_w2_clip.py`.
- Edit (pins, W2 Task 4: the radius k·d + D/2 and the slack on terminal and moving spans): `tests/mech/test_w1_cable_rules.py` (`_lead_need` at R42: 158.0 and 340.4mm; the can't-turn line's R42), `tests/mech/test_w1_cable_turns.py` (38.5mm), `tests/mech/test_w1_chain_mounts.py` (65.3), `tests/mech/test_w1_chain_rules.py` (R49.5, R30.25), `tests/mech/test_w1_declared.py` (the radius printed `:g`), `tests/mech/test_w1_sweep_fixes.py` (`CARRIED` recomputed at R52: `{35: (-104.592, -95.52, -38.0), 45: (-117.908, -117.501, -52.396), 62: (-140.545, -154.869, -76.87)}`, 62% for 65%), `tests/test_router.py`, `tests/test_plotter.py` (the cuts, the radii, the spindle's slack 76.2mm).
- Run also: `tests/mech/test_w2_clip.py`, `tests/mech/test_w1_seated_clear.py`, `tests/mech/test_w1_span_seats.py`, `tests/parts/test_w1_rules.py`, `tests/test_w1_export.py`, `tests/test_w1_discovery.py`.

**Interfaces:**
- *Consumes:* Task 3.
- *Produces:* `free_radius(k, d, bundle=None)`, `sag`, `cut(..., taut=)`, `slacked`, `slack_places`; the machines at W2's radius. Task 5 passes a bundle's D to `free_radius`.

- [ ] **Step 1: Write the failing tests.**

Create `tests/parts/test_fuzz_w2_slack.py`:

```python
"""Fuzzing W2's slack and radius (spec §13.2, pure).

- Slack: none on a still span between supports: the cut's exact length is its terms with the slack on the terminal
  and moving spans alone; it is monotonic in the slack and in every term, never below their sum, rounded up under
  10mm over it.
- The radius: k·d + D/2 is at least k·d + d/2 for any bundle at least the cable, monotonic in k, d and D.
- Sag: monotonic in the span and the extra length, 0 with none."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.parts import cable_rules as cr

lengths = st.floats(0, 3000)


@given(lengths, st.floats(0, 0.5), lengths, lengths, st.floats(0, 300), st.floats(0, 60), st.floats(0, 500),
       st.floats(0, 200), st.sampled_from(["free", "slack", "taut", "chain", "clamps", "ends", "loops", "clips"]),
       st.floats(0, 100))
def test_the_cut_puts_slack_only_where_it_belongs(free, slack, taut, chain, clamps, ends, loops, clips, grow, more):
    terms = {"free": free, "slack": slack, "chain": chain, "clamps": clamps, "ends": ends, "loops": loops,
             "clips": clips, "taut": taut}
    cut, exact = cr.cut(**terms)
    assert exact == pytest.approx(free * (1 + slack) + taut + chain + clamps + clips + ends + loops)
    assert exact >= free + taut + chain + clamps + clips + ends + loops - 1e-9
    assert cut % cr.ROUND.value == 0 and exact - 1e-6 <= cut < exact + cr.ROUND.value
    terms[grow] += more / 100 if grow == "slack" else more
    assert cr.cut(**terms)[0] >= cut


@given(st.floats(1, 15), st.floats(1, 40), st.floats(0, 60), st.floats(0, 5))
def test_the_radius_reads_to_the_inner_surface(k, d, extra, more):
    alone, bundled = cr.free_radius(k, d), cr.free_radius(k, d, d + extra)
    assert alone == pytest.approx(k * d + d / 2) and bundled >= alone - 1e-9
    assert cr.free_radius(k + more, d) >= alone and cr.free_radius(k, d + more) >= alone


@given(st.floats(0, 2000), st.floats(0, 200), st.floats(0, 100), st.floats(0, 50))
def test_sag_grows_with_span_and_slack(length, extra, more_l, more_x):
    assert cr.sag(length, 0) == 0
    assert cr.sag(length + more_l, extra) >= cr.sag(length, extra) - 1e-12
    assert cr.sag(length, extra + more_x) >= cr.sag(length, extra) - 1e-12
```

Create `tests/parts/test_w2_slack.py`:

```python
"""W1's numbers W2 changes (spec §6), pure: where the slack goes, the sag it would make, the free spans' radius.

- Slack: 5% between two still clips sags 41mm on 300mm, and 1.4mm already sags FAA's 12.7mm, so a still span between
  supports is cut taut; the terminal and moving spans keep the 5%; the clips' straights take none.
- The radius: a free span's arcs at k·d + D/2 (the maker's radius to the cable's inner surface): R49.5 for the
  spindle's CF10_4G15C (R45 at k·d), R38.5, R30.25 and R42 for the router's Z, X and Y cables and its leads, R22 for
  the plotter's servo cable."""
import pytest

from aicad.parts import CABLES
from aicad.parts import cable_rules as cr


def test_the_sag_of_slack_between_two_still_clips():
    """W2 spec §6, §13: √(3·L·ΔL/8): 1.4mm on 300mm sags 12.7mm (FAA's limit); 5% (15mm) sags 41mm."""
    assert cr.sag(300, 1.4) == pytest.approx(12.55, abs=0.01) and cr.sag(300, 1.434) == pytest.approx(12.7, abs=0.01)
    assert cr.sag(300, 0.05 * 300) == pytest.approx(41.08, abs=0.01)
    assert cr.SAG_MAX.value == 12.7 and cr.SAG_MAX.source.kind == "standard"


def test_the_cut_takes_no_slack_on_still_spans_nor_clips():
    cut, exact = cr.cut(free=200, slack=0.05, chain=360, clamps=0, ends=21, loops=0, clips=56, taut=300)
    assert exact == pytest.approx(200 * 1.05 + 300 + 360 + 56 + 21) and cut == 950
    assert cr.cut(500, 0.05, 0, 0, 0, 0) == cr.cut(500, 0.05, 0, 0, 0, 0, clips=0, taut=0)  # W1's cut unchanged


@pytest.mark.parametrize("name, moving, radius", [
    ("CF10_4G15C", True, 49.5), ("CF10_4G15C", False, 49.5), ("CF10_4X05C", False, 38.5), ("CF9_4X05", False, 30.25),
    ("LEAD_23HS22", False, 42.0), ("CF9_3X014", True, 22.0)])
def test_free_spans_turn_at_kd_plus_half_d(name, moving, radius):
    spec = CABLES[name]
    k = (spec.k_moving if moving else spec.k_fixed).value
    assert cr.free_radius(k, spec.od.value) == pytest.approx(radius)
    assert spec.radius(moving) == pytest.approx(radius - spec.od.value / 2)  # a chain still pairs igus's k·d
    assert cr.AICAD_INNER.kind == "typical" and cr.NEXANS_INNER.kind == "maker"
```

In `tests/mech/test_w1_cable_rules.py`:

```diff
diff --git a/tests/mech/test_w1_cable_rules.py b/tests/mech/test_w1_cable_rules.py
index 2a7744e5..50846fe1 100644
--- a/tests/mech/test_w1_cable_rules.py
+++ b/tests/mech/test_w1_cable_rules.py
@@ -98,30 +98,33 @@ def _inputs(check) -> dict:
 
 
 def _lead_need(motor_y: float) -> float:
-    """The lead's path, out along -y and into the junction along +x 100mm on: two arcs at 10·4mm turning 90deg in
-    all and the tangent between their centres (LSL), and the JST_XH's 10mm (its exit takes none)."""
-    return 40 * math.pi / 2 + math.hypot(100 - 40, motor_y - 40) + 10
+    """The lead's path, out along -y and into the junction along +x 100mm on: two arcs at 10·4mm + 2mm (W2 spec §6:
+    k·d + d/2) turning 90deg in all and the tangent between their centres (LSL), and the JST_XH's 10mm (its exit takes
+    none)."""
+    r = 42
+    return r * math.pi / 2 + math.hypot(100 - r, motor_y - r) + 10
 
 
 def test_a_stock_lead_reaches_its_junction_with_a_coil_to_stow(rules):
     """Spec §6: the lead's path and its terminal, of the 23HS22's 300mm (no tolerance published)."""
     reaches = rules["lead:reaches"]
-    need = _lead_need(100)  # 20π + 60√2 + 10 = 157.7mm
-    assert reaches.passed and f"lead reaches as built (no listed motion moves its ends apart): {need:.1f}mm " \
+    need = _lead_need(100)  # 21π + 58√2 + 10 = 158.0mm (W2: R42)
+    assert reaches.passed and f"lead reaches as built (no listed motion moves its ends apart): {round(need, 1):g}mm " \
         f"needed of LEAD_23HS22's 300mm (no tolerance published: none taken off" in reaches.message, reaches.message
-    assert f"{300 - need:.1f}mm over: a coil to stow" in reaches.message
+    assert f"{round(300 - need, 1):g}mm over: a coil to stow" in reaches.message
 
 
 def test_a_stock_lead_too_short_names_the_shortfall_and_the_fix():
     reaches = _rules(motor_y=300.0)["lead:reaches"]
-    need = _lead_need(300)  # 20π + 266.8 + 10 = 339.7mm
+    need = _lead_need(300)  # 21π + 264.4 + 10 = 340.4mm (W2: R42)
     assert not reaches.passed and "lead is too short as built" in reaches.message and \
         f"{need:.1f}mm needed" in reaches.message and \
         "a junction nearer motor and an extension Cable from it" in reaches.message, reaches.message
 
 
 class TurnAllowed(Rig):
-    """The lead leaves 10mm to the junction's side: no span turns at its 10·d (R40) as built; cable-turn allowed."""
+    """The lead leaves 10mm to the junction's side: no span turns at its 10·d + d/2 (R42) as built; cable-turn
+    allowed."""
 
     motor_y = 10.0
 
@@ -138,7 +141,7 @@ def test_a_span_that_cant_turn_counts_no_chord():
     rules = {c.name.removeprefix("cables_ok(").replace("): ", ":"): c for c in result.checks}
     turn = rules["lead:turn"]
     assert turn.passed and turn.warns == "cable-turn" and "as built: 100.5mm between them" in turn.message
-    span = "its span 0 (motor.lead to carriage.j) can't turn at R40 as built"
+    span = "its span 0 (motor.lead to carriage.j) can't turn at R42 as built"  # W2: k·d + d/2
     for rule in ("reaches", "length"):
         line = rules[f"lead:{rule}"]
         assert not line.passed and span in line.message and "aicad never counts its chord" in line.message and \
@@ -174,7 +177,7 @@ def test_a_stock_lead_is_not_cut(rules):
     """A stock lead comes in its length: its length line gives the run, not a cut (the reaches line compares)."""
     length = rules["lead:length"]
     assert length.message.startswith("lead: not cut (a stock lead of 300mm: the reaches line compares): its run "
-                                     "157.7mm: free 147.7mm (one length: no listed motion moves its ends apart) + "
+                                     "158mm: free 148mm (one length: no listed motion moves its ends apart) + "
                                      "motor's exit 0 (its lead starts there) + JST_XH 10"), length.message
     assert _inputs(length)["given"].value == 300
 
@@ -216,7 +219,7 @@ def test_a_cable_given_a_length_must_reach_with_it():
 def test_a_cable_too_short_at_one_pose_fails_at_that_pose():
     """Spec §10: the side cable's span is longest at a stroke's end: 250mm reaches as built, not at -o pos=-150mm."""
     reaches = _rules(side_length=250.0)["side:reaches"]
-    assert not reaches.passed and "side is too short at -o pos=-150mm: 258.8mm needed" in reaches.message, \
+    assert not reaches.passed and "side is too short at -o pos=-150mm: 261.2mm needed" in reaches.message, \
         reaches.message
 
 
```

In `tests/mech/test_w1_cable_turns.py`:

```diff
diff --git a/tests/mech/test_w1_cable_turns.py b/tests/mech/test_w1_cable_turns.py
index 8050c8b3..fe8f6aa4 100644
--- a/tests/mech/test_w1_cable_turns.py
+++ b/tests/mech/test_w1_cable_turns.py
@@ -81,14 +81,15 @@ def bench():
 
 def test_a_cable_is_solved_once_its_assembly_is_placed(bench):
     """Spec §4: the junction's span into the moving bracket and the fixed bracket's to the clip are rigid (k_fixed,
-    5·7 = 35mm); the chain section is the chain's length, 320mm; the body is a circle of its od along it all."""
+    5·7 + 3.5 = 38.5mm: W2 spec §6, k·d + d/2); the chain section is the chain's length, 320mm; the body is a circle
+    of its od along it all."""
     from aicad.kernel.cables import solve_cable
 
     part, built = bench
     solved = solve_cable(built, part.cable)
     assert [(f.a, f.b, f.radius, f.moving) for f in solved.free] == [
-        ("carriage.join", "chain.moving", 35.0, False), ("chain.fixed", "base.clip", 35.0, False),
-        ("base.clip", "box.end", 35.0, False)]
+        ("carriage.join", "chain.moving", 38.5, False), ("chain.fixed", "base.clip", 38.5, False),
+        ("base.clip", "box.end", 38.5, False)]
     assert solved.chain_length == pytest.approx(320) and solved.sections[0].enter == "moving"
     assert solved.free[1].length == pytest.approx(100)  # out of the fixed bracket straight along -x to the clip
     body = built.children["cable"]
```

In `tests/mech/test_w1_chain_mounts.py`:

```diff
diff --git a/tests/mech/test_w1_chain_mounts.py b/tests/mech/test_w1_chain_mounts.py
index 1e44ac92..79015057 100644
--- a/tests/mech/test_w1_chain_mounts.py
+++ b/tests/mech/test_w1_chain_mounts.py
@@ -316,7 +316,7 @@ def test_a_cable_touching_a_bracket_is_no_mount_and_is_swept():
     assert _mount_end(chain, cable) is None
     assert not c.passed, c.message
     assert "cable holds" not in c.message, c.message
-    assert c.message.startswith("at carriage at 65.8"), c.message
+    assert c.message.startswith("at carriage at 65.3"), c.message  # W2: at k·d + d/2, 65.8 at k·d
     assert "tethered.cable and tethered.chain touch or overlap" in c.message, c.message
     assert "span 0 (post.t to carriage.j)" in c.message, c.message
 
```

In `tests/mech/test_w1_chain_rules.py`:

```diff
diff --git a/tests/mech/test_w1_chain_rules.py b/tests/mech/test_w1_chain_rules.py
index a6050347..d19d48e4 100644
--- a/tests/mech/test_w1_chain_rules.py
+++ b/tests/mech/test_w1_chain_rules.py
@@ -205,7 +205,7 @@ def test_a_span_that_cant_turn_is_named_with_the_room_it_needs():
     """Spec §4: the span, the pose and the room it needs, naming the end to move (a junction, not the bracket)."""
     result = build(Turned())
     turn = next(c for c in result.checks if c.name.endswith("c0): turn"))
-    assert not turn.passed and "its span 0 (carriage.u to chain.moving) can't turn at R45 (k_fixed 5·9mm" in \
+    assert not turn.passed and "its span 0 (carriage.u to chain.moving) can't turn at R49.5 (k_fixed 5·9mm" in \
         turn.message and "as built" in turn.message and "a turn this sharp needs" in turn.message and \
         "move carriage.u" in turn.message, turn.message
 
@@ -240,7 +240,7 @@ def test_a_span_that_cant_turn_at_a_sampled_pose_names_the_room_there(sided):
     ("102mm between them, ... needs 102mm: move 0mm" was the as-built gap): past some pose no distance along the line
     gives a span at R27.5, so the fix is to turn the port."""
     turn = sided["cside:turn"]
-    assert not turn.passed and "its span 0 (carriage.j0 to base.s) can't turn at R27.5 (k_moving" in turn.message and \
+    assert not turn.passed and "its span 0 (carriage.j0 to base.s) can't turn at R30.25 (k_moving" in turn.message and \
         "at -o pos=" in turn.message and "no distance along that line gives one: turn carriage.j0's port (its n) " \
         "toward base.s" in turn.message, turn.message
     assert "102mm between them" not in turn.message
@@ -270,7 +270,7 @@ def test_the_room_is_read_from_the_samplers_broken_poses_not_a_second_solve(monk
 def test_a_span_with_no_length_at_a_sampled_pose_has_no_cut(sided):
     """W1 fixes (soundness 4): the worst over the poses that solve is not the span's worst: no cut, no record."""
     length = sided["cside:length"]
-    assert not length.passed and "cside: no length where its span 0 (carriage.j0 to base.s) can't turn at R27.5 at " \
+    assert not length.passed and "cside: no length where its span 0 (carriage.j0 to base.s) can't turn at R30.25 at " \
         "-o pos=" in length.message and "the turn line's fix first" in length.message, length.message
     assert not length.inputs
     assert "cut to length" in sided["cside:reaches"].message  # no fixed length to reach: the length line fails
@@ -281,7 +281,7 @@ def test_a_span_across_the_slide_turns_at_k_moving_and_is_sampled():
     """Spec §4: a span whose ends the slide moves apart takes k_moving (5·d for CF9) and is checked at every pose."""
     rules, _ = _rules(cables=(), side="CF9_4X05")
     turn = rules["cside:turn"]
-    assert turn.passed and "R27.5 (k_moving: its ends move apart)" in turn.message, turn.message
+    assert turn.passed and "R30.25 (k_moving: its ends move apart)" in turn.message, turn.message
     assert rules["cside:rated"].passed and "CF9_4X05 is rated for a moving chain" in rules["cside:rated"].message
 
 
@@ -541,7 +541,7 @@ def test_a_span_a_swing_moves_is_sampled_in_degrees():
     5), and the length line says that step in degrees, not "1mm"."""
     result = build(ArmLift())
     rules = {c.name.removeprefix("cables_ok(").replace("): ", ":"): c for c in result.checks}
-    assert rules["c:turn"].passed and "R27.5 (k_moving: its ends move apart)" in rules["c:turn"].message
+    assert rules["c:turn"].passed and "R30.25 (k_moving: its ends move apart)" in rules["c:turn"].message
     length = rules["c:length"]
     assert length.passed and "deg, its " in length.message and "sampled at 1mm" not in length.message, length.message
 
@@ -581,7 +581,7 @@ def test_a_trains_carriage_is_sampled_through_its_slide(monkeypatch, keep):
     rules = [c for c in result.checks if c.name.startswith("cables_ok")]
     # W1 fix batch 3: twelve rules a cable (seated and clear joined)
     assert len(rules) == 12 and rules[1].name == "cables_ok(c): turn" and rules[1].passed, rules[1].message
-    assert "R27.5 (k_moving: its ends move apart)" in rules[1].message
+    assert "R30.25 (k_moving: its ends move apart)" in rules[1].message
 
 
 class NestedStage(Assembly):
```

In `tests/mech/test_w1_declared.py`:

```diff
diff --git a/tests/mech/test_w1_declared.py b/tests/mech/test_w1_declared.py
index 86b6504f..9da80f1b 100644
--- a/tests/mech/test_w1_declared.py
+++ b/tests/mech/test_w1_declared.py
@@ -43,8 +43,8 @@ def test_a_lead_of_your_own_long_enough_reaches_on_its_numbers():
     _clean(rules)
     reaches = rules["lead:reaches"]
     need = _lead_need(100)
-    assert reaches.passed and f"{need:.1f}mm needed of MY_LEAD's 300mm less its 15mm tolerance (its drawing)" in \
-        reaches.message and f"{285 - need:.1f}mm over" in reaches.message, reaches.message
+    assert reaches.passed and f"{round(need, 1):g}mm needed of MY_LEAD's 300mm less its 15mm tolerance (its drawing)" \
+        in reaches.message and f"{round(285 - need, 1):g}mm over" in reaches.message, reaches.message  # W2: 158mm
 
 
 def test_a_chain_cable_of_your_own_is_cut_on_its_numbers():
@@ -128,7 +128,7 @@ def test_a_terminal_of_your_own_is_read_as_given():
     rules = _rules(carriage_kind=type("Carriage", (Carriage,), {"junction": plug}))
     _clean(rules)
     need = _lead_need(100) - 10 + 12  # the path and MY_PLUG's 12mm (the exit takes none)
-    assert rules["lead:reaches"].passed and f"{need:.1f}mm needed of LEAD_23HS22's 300mm" in \
+    assert rules["lead:reaches"].passed and f"{round(need, 1):g}mm needed of LEAD_23HS22's 300mm" in \
         rules["lead:reaches"].message, rules["lead:reaches"].message
     length = rules["z:length"]
     assert "+ MY_PLUG 12 (typical) + FERRULE_05 11 (sourced)" in length.message, length.message
```

In `tests/mech/test_w1_sweep_fixes.py`:

```diff
diff --git a/tests/mech/test_w1_sweep_fixes.py b/tests/mech/test_w1_sweep_fixes.py
index a8f1366f..6fc03c0f 100644
--- a/tests/mech/test_w1_sweep_fixes.py
+++ b/tests/mech/test_w1_sweep_fixes.py
@@ -371,7 +371,9 @@ def _cells(message: str) -> int:
 # W1 fix batch 4 (fix 2 re-review minor 3): 45% pins the half-shift mutant (half the head's shift taken off the
 # cable's motion past the post, `_cable_box`), which passed 35% and 65% and was caught only by a budget failure; at
 # 45% it passes the box. Near the head's end (0.8 to 0.97, the re-review's guess) the mutant met all 15 islands found
-CARRIED = {35: (-103.364, -95.953, -38.946), 45: (-116.774, -117.66, -53.409), 65: (-143.595, -161.073, -82.334)}
+# W2 (spec §6): recomputed at the cable's k·d + d/2 (R52, 48.75 before): the same fractions of its length at x = y = 37.5mm,
+# but 62% for 65%: at R52 a post at 64% or more first meets the cable on the gantry's line (y 0) or past it
+CARRIED = {35: (-104.592, -95.52, -38.0), 45: (-117.908, -117.501, -52.396), 62: (-140.545, -154.869, -76.87)}
 
 
 class CarriedPost(Plotter):
```

In `tests/mech/test_w2_clip.py`:

```diff
diff --git a/tests/mech/test_w2_clip.py b/tests/mech/test_w2_clip.py
index 2fa1c635..3b51323a 100644
--- a/tests/mech/test_w2_clip.py
+++ b/tests/mech/test_w2_clip.py
@@ -242,3 +242,35 @@ def test_the_tie_slot():
     assert section >= need - 1e-9 and plan.warn is None  # aicad sizes its bridge to pass
     assert clr.mount_plan(clip("TIE_SLOT"), None, TIES["HT_T50R"], "cnc", 10.0).refused.startswith("a TIE_SLOT is "
                                                                                                     "printed")
+
+
+class TwoClips(Rig):
+    """W2 Task 4: a second HT_MB4A on the base 80mm on along the run: the span between the two clips is still and
+    between supports."""
+
+    def build(self):
+        self.base = Base()
+        self.plate = Plate().at(0 * mm, 160 * mm, 0 * mm)
+        self.upright = Upright()
+        self.c1 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")
+        self.c4 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-80 * mm, y=0 * mm), along="x", fix="screw")
+        self.cable = Cable("CF9_4X05", ends=(self.upright.j, self.base.t), via=[self.c1, self.c4])
+
+    def checks(self):
+        yield from cables_ok(self, by=[])
+
+
+def test_a_still_span_between_two_clips_is_cut_taut():
+    """W2 spec §6: the 52mm between the clips (their straights 28mm each) takes no slack; the terminal spans take the
+    5%, the slack line says where it stows and that the span between the clips sags 0 of FAA's 12.7mm."""
+    rules = {c.name: c for c in build(TwoClips()).checks}
+    assert all(c.passed for c in rules.values()), {k: c.message for k, c in rules.items() if not c.passed}
+    length = rules["cables_ok(cable): length"]
+    got = {i.name: i.value for i in length.inputs}
+    assert got["taut"].value == pytest.approx(52) and got["clips"].value == pytest.approx(56)
+    free = got["free"].value
+    assert got["cut"].value == 10 * math.ceil(((free - 52) * 1.05 + 52 + 56 + 10 + 11) / 10 - 1e-9)
+    slack = rules["cables_ok(cable): slack"].message
+    assert "slack 5% on its terminal and moving spans: " in slack and "at upright.j" in slack and "at base.t" in slack
+    assert "1 still span between supports taut, its sag 0 of 12.7mm (FAA AC 43.13-1B)" in slack, slack
+    assert "; 52mm taut between supports" in length.message, length.message
```

In `tests/test_plotter.py`:

```diff
diff --git a/tests/test_plotter.py b/tests/test_plotter.py
index 016e1d41..e8e13bdc 100644
--- a/tests/test_plotter.py
+++ b/tests/test_plotter.py
@@ -83,9 +83,9 @@ def _cable(result, name, rule):
 
 def test_the_servo_cable_spans_x_at_k_moving(result):
     """Decision 36: from the junction on the pen carriage to the left end block, a free span the stroke moves apart:
-    CF9_3X014 at k_moving (5 x 4mm), rated for it, its slack over the stroke named."""
+    CF9_3X014 at k_moving (5 x 4mm + 2: W2 spec §6), rated for it, its slack over the stroke named."""
     turn = _cable(result, "servo_cable", "turn")
-    assert turn.passed and "R20 (k_moving: its ends move apart)" in turn.message, turn.message
+    assert turn.passed and "R22 (k_moving: its ends move apart)" in turn.message, turn.message
     assert "CF9_3X014 is rated for a moving chain" in _cable(result, "servo_cable", "rated").message
     assert "at its shortest (-o x_travel=" in _cable(result, "servo_cable", "slack").message
 
```

In `tests/test_router.py`:

```diff
diff --git a/tests/test_router.py b/tests/test_router.py
index a8acb3ce..1a8419a6 100644
--- a/tests/test_router.py
+++ b/tests/test_router.py
@@ -216,12 +216,12 @@ def test_its_cables_pass_cables_ok(router):
 
 
 def test_the_spindle_span_rises_and_falls_with_z(router):
-    """Decision 29: straight up from the spindle's top to the mast's clip over it, at k_moving (5 x 9mm), its 80mm of
-    Z's travel the slack line's."""
+    """Decision 29: straight up from the spindle's top to the mast's clip over it, at k_moving (5 x 9mm + 4.5: W2 spec
+    §6), its 79.8mm of Z's travel the slack line's (W2: the clip 2mm further from the chain)."""
     turn = _cable(router, "sp_cable", "turn")
-    assert "R45 (k_moving: its ends move apart)" in turn.message, turn.message
+    assert "R49.5 (k_moving: its ends move apart)" in turn.message, turn.message
     slack = _cable(router, "sp_cable", "slack")
-    assert "its span 0 (x.z.spindle.lead to x.mast.clip): 80mm at its shortest (-o z_pos=40mm)" in slack.message, \
+    assert "its span 0 (x.z.spindle.lead to x.mast.clip): 79.8mm at its shortest (-o z_pos=40mm)" in slack.message, \
         slack.message
 
 
@@ -398,5 +398,5 @@ def test_x_and_y_motors_leads_reach_their_junctions(router):
             reaches.message, reaches.message
         current = _cable(router, cable, "current").message
         assert "2.8A" in current and "JST_XH rated 3A" in current, current
-        assert "R27.5 (k_fixed)" in _cable(router, cable, "turn").message
+        assert "R30.25 (k_fixed)" in _cable(router, cable, "turn").message  # W2 spec §6: k·d + d/2
     assert _cable(router, "sp_cable", "current").message.startswith("10.4A (sp_cable's current=)")
```


- [ ] **Step 2: Run them.** `uv run pytest tests/parts/test_w2_slack.py tests/parts/test_fuzz_w2_slack.py tests/mech/test_w2_clip.py -q -p no:randomly`. Expected: `free_radius` and `sag` missing; the taut test fails (the cut still slacks every span).

- [ ] **Step 3: Implement.**

In `src/aicad/parts/cable_rules.py`:

```diff
diff --git a/src/aicad/parts/cable_rules.py b/src/aicad/parts/cable_rules.py
index 4ce79cd8..dabd73ed 100644
--- a/src/aicad/parts/cable_rules.py
+++ b/src/aicad/parts/cable_rules.py
@@ -68,6 +68,20 @@ CHAIN_FILL_TYPICAL = Source("igus series 08", "the clearance over the bend H + 1
                             note="no weight per width is published: R1's envelope (about 0.61kg/m on an 08.20) "
                                  "counts the chain and a typical fill")
 
+NEXANS_INNER = Source("Nexans, bending radius", "the bending radius is measured at the inside of the curve", "maker",
+                      url="https://www.nexans.be/en/business/Building-Territories/Building/Distributors/"
+                          "Bending-radius.html",
+                      note="the one source the research found that states a convention; igus's is unstated "
+                           "(IGUS_RADIUS)")
+AICAD_INNER = Source("aicad's reading of a maker's bend radius", "a free span's arcs at k·d + D/2 on its centre line: "
+                     "the maker's radius to the cable's (or the bundle's) inner surface", "typical",
+                     note="the conservative reading: a run that passes it passes under either convention (W2 spec "
+                          "§6); a chain keeps igus's own pairing of its R and the cable's k·d")
+FAA_SLACK = Source("FAA AC 43.13-1B", "11-146c, 11-118: slack 'between the last clamp and the electrical equipment', "
+                   "and on spans to movable equipment; deflection between supports at most 1/2in (12.7mm)", "standard",
+                   url="https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_43.13-1B_w-chg1.pdf")
+SAG_MAX = Factor(12.7, FAA_SLACK)  # mm: the most a span may sag between supports
+
 CLEAR_FACTOR = Factor(0.1, IGUS_FILL)  # a slot's clearance: 10% of d ...
 CLEAR_FLOOR = Factor(1.0, IGUS_FILL)  # ... at least 1mm
 SEPARATE = Factor(1.2, IGUS_SEPARATE)  # a separator when d1 + d2 ≤ 1.2·hi
@@ -163,14 +177,27 @@ def band(length: float) -> float:
 
 
 def cut(free: float, slack: float, chain: float, clamps: float, ends: float, loops: float,
-        clips: float = 0.0) -> tuple[float, float]:
-    """`(L_cut, L)`: L = free·(1 + slack) + chain + clamps + clips + ends + loops (the harness tools' formula, slack on
-    free spans only; W2: `clips` the straights through catalogue clips, no slack), L_cut it rounded up to `ROUND`
-    (A-620 is plus-only: never down)."""
-    exact = free * (1 + slack) + chain + clamps + clips + ends + loops
+        clips: float = 0.0, taut: float = 0.0) -> tuple[float, float]:
+    """`(L_cut, L)`: L = free·(1 + slack) + taut + chain + clamps + clips + ends + loops (the harness tools' formula;
+    W2 spec §6: slack on the terminal and moving spans, `free`, none on `taut`, the still spans between supports, nor
+    on `clips`, the straights through catalogue clips), L_cut it rounded up to `ROUND` (A-620 is plus-only: never
+    down)."""
+    exact = free * (1 + slack) + taut + chain + clamps + clips + ends + loops
     return round_up(exact), exact
 
 
+def free_radius(k: float, d: float, bundle: float | None = None) -> float:
+    """mm: a free span's arc radius on its centre line (W2 spec §6): k·d + D/2, the maker's radius read to the
+    cable's inner surface (D = d alone, a bundle's D on a span its cables share): R49.5 for a 9mm cable at 5·d."""
+    return k * d + (d if bundle is None else bundle) / 2
+
+
+def sag(length: float, extra: float) -> float:
+    """mm: how far a shallow span `length` long holding `extra` mm of cable sags, √(3·L·ΔL/8) (derived, the research):
+    1.4mm on 300mm sags 12.7mm (FAA's limit), 5% (15mm) 41mm."""
+    return math.sqrt(3 * length * max(extra, 0.0) / 8)
+
+
 def round_up(length: float) -> float:
     """`length` (mm) rounded up to `ROUND`, never down."""
     return ROUND.value * math.ceil(length / ROUND.value - 1e-9)
```

In `src/aicad/parts/cables.py`:

```diff
diff --git a/src/aicad/parts/cables.py b/src/aicad/parts/cables.py
index 87a6f482..f4dc0cce 100644
--- a/src/aicad/parts/cables.py
+++ b/src/aicad/parts/cables.py
@@ -392,11 +392,17 @@ class Plan:
     signs: tuple
     enter: dict
     slot: dict
-    radii: tuple
+    radii: tuple  # W2: k·d + D/2 (`cable_rules.free_radius`)
     motions: tuple
     arrive: int = -1
 
 
+def free_radius(k: float, d: float, bundle: float | None = None) -> float:
+    from aicad.parts.cable_rules import free_radius as radius
+
+    return radius(k, d, bundle)
+
+
 def _turns(a, b, radius: float) -> float:
     from aicad.parts.cable_path import span
 
@@ -472,7 +478,7 @@ def plan_of(cable, ways: dict, brackets: dict, slots: dict | None = None) -> Pla
             continue  # inside the chain
         span_of[i] = len(radii)
         moved = seq[i][2] != seq[i + 1][2]
-        radii.append((spec.radius(moved), moved))
+        radii.append((free_radius((spec.k_moving if moved else spec.k_fixed).value, spec.od.value), moved))
         motions.append((seq[i][2], seq[i + 1][2]))
     signs = []
     for i, (kind, way, *rest) in enumerate(seq):
@@ -484,10 +490,14 @@ def plan_of(cable, ways: dict, brackets: dict, slots: dict | None = None) -> Pla
             before = held_ways(before, signs[-1], 2 * w0)[1]
         r_in, r_out = radii[span_of[i - 1]][0], radii[span_of[i]][0]
         width = rest[1] if kind == "held" else 0.0
+        # W2: the clip after it read either way it may be passed (the less turning), not as its n alone
+        nxt = seq[i + 1]
+        afters = ([held_ways(nxt[1], s, nxt[3] if nxt[0] == "held" else 0.0)[0] for s in (1, -1)]
+                  if nxt[0] in ("clip", "held") else [after])
 
         def turned(sign):
             entry, leave = held_ways(way, sign, width)
-            return _turns(before, entry, r_in) + _turns(leave, after, r_out)
+            return _turns(before, entry, r_in) + min(_turns(leave, a, r_out) for a in afters)
 
         signs.append(min((1, -1), key=turned))
     return Plan(tuple(signs), enter, dict(slots or {id(c): 0.0 for c in cable.chains}), tuple(radii), tuple(motions),
```

In `src/aicad/kernel/cable_checks.py`:

```diff
diff --git a/src/aicad/kernel/cable_checks.py b/src/aicad/kernel/cable_checks.py
index deb9dc28..83070c9d 100644
--- a/src/aicad/kernel/cable_checks.py
+++ b/src/aicad/kernel/cable_checks.py
@@ -349,8 +349,9 @@ def _turn(node, decl, f: Facts):
                    f"turn its port toward it" if need is not None else
                    f"no distance along that line gives one: turn {move}'s port (its n) toward {other}")
         message = (f"{_span_text(free)} can't turn at R{free.radius:g} "
-                   f"({'k_moving' if free.moving else 'k_fixed'} {k.value:g}·{spec.od.value:g}mm, "
-                   f"{k.source.title}) {where}: {_mm(have)} between them, {fix}")
+                   f"({'k_moving' if free.moving else 'k_fixed'} {k.value:g}·{spec.od.value:g}mm, {k.source.title}) "
+                   f"+ D/2 {_mm(free.radius - k.value * spec.od.value)} ({cr.AICAD_INNER.title}) {where}: "
+                   f"{_mm(have)} between them, {fix}")
         if spec.stock is not None and k.source is KABELSCHLEPP_10D:  # a stock lead's 10·d is aicad's choice: a
             # warning; its length and reach fail (fix batch 4, m3: only where the k is aicad's, not your datasheet's)
             return PASS, (message + f" (its {k.value:g}·d is aicad's choice, so this is a warning, cable-turn; but a "
@@ -359,7 +360,8 @@ def _turn(node, decl, f: Facts):
         return FAIL, message, None, ()
     radii = sorted({(fr.radius, fr.moving) for fr in f.solved.free})
     words = ", ".join(f"R{r:g} ({'k_moving: its ends move apart' if m else 'k_fixed'})" for r, m in radii)
-    return PASS, f"every free span turns at its radius as built and at every sampled pose: {words}", None, ()
+    return PASS, (f"every free span turns at its radius as built and at every sampled pose: {words} (k·d + D/2: "
+                  f"{cr.AICAD_INNER.title}, as {cr.NEXANS_INNER.title} measures it)"), None, ()
 
 
 def _rated(node, decl, f: Facts):
@@ -957,6 +959,14 @@ def clamp_spans(cable, f: Facts) -> dict:
     return out
 
 
+def slacked(cable, fr) -> bool:
+    """Whether a free span takes the slack (W2 spec §6, FAA 11-146c and 11-118): a terminal span (one end a cable's
+    end: a terminal, a junction, a part's exit) or a moving span (its ends move apart); a still span between two
+    supports (clips, a chain's bracket, an external clamp) is cut taut."""
+    ends = {id(p) for p in cable.ends}
+    return fr.moving or any(s[0] == "port" and id(s[1]) in ends for s in (fr.stop_a, fr.stop_b))
+
+
 def length_terms(cable, f: Facts) -> dict:
     """The cut length's terms (W1 spec §7): `free` (the free spans at their worst, the bound in, less the clamps'),
     `slack`, `chain` (its sections), `clamps` (bracket to clamp), `ends` (`end_terms`), `loop`, `exact`, `cut` (up to
@@ -965,10 +975,13 @@ def length_terms(cable, f: Facts) -> dict:
     clamps = sum(_worst(fr, s) for fr, s in zip(f.solved.free, f.sampled) if fr.index in clamped)
     ends = end_terms(cable)
     clips = f.solved.held_length  # W2: straight through each catalogue clip, no slack
-    cut, exact = cr.cut(f.free - clamps, cable.slack, f.solved.chain_length, clamps, sum(e[1] for e in ends),
-                        cable.loop.value, clips)
-    return {"free": f.free - clamps, "slack": cable.slack, "chain": f.solved.chain_length, "clamps": clamps,
-            "clips": clips, "ends": ends, "loop": cable.loop.value, "exact": exact, "cut": cut, "band": cr.band(cut)}
+    taut = sum(_worst(fr, s) for fr, s in zip(f.solved.free, f.sampled)
+               if fr.index not in clamped and not slacked(cable, fr))  # W2 spec §6: still spans between supports
+    cut, exact = cr.cut(f.free - clamps - taut, cable.slack, f.solved.chain_length, clamps, sum(e[1] for e in ends),
+                        cable.loop.value, clips, taut)
+    return {"free": f.free - clamps, "slack": cable.slack, "taut": taut, "chain": f.solved.chain_length,
+            "clamps": clamps, "clips": clips, "ends": ends, "loop": cable.loop.value, "exact": exact, "cut": cut,
+            "band": cr.band(cut)}
 
 
 def extreme_pose(decl, f: Facts, shortest: bool = False) -> str | None:
@@ -1025,7 +1038,7 @@ def clamp_marks(node: Built, cable, f: Facts, terms: dict) -> list:
                 run += worst[part.index]
                 out += [] if first else [(where, run)]
             else:
-                run += worst[part.index] * (1 + slack)
+                run += worst[part.index] * (1 + (slack if slacked(cable, part) else 0.0))
             continue
         relief = dict(zip(("fixed", "moving"), part.chain.clamps))
         leave = "moving" if part.enter == "fixed" else "fixed"
@@ -1142,6 +1155,10 @@ def _length(node, decl, f: Facts):
     slack = "typical" if cable.slack == cr.SLACK.value else "given"
     given = given_length(cable)  # a length it comes in: never cut
     times = "" if given is not None else f"; ×{1 + cable.slack:g}, {slack}"
+    # W2 spec §6: where the slack stows, and the still spans cut taut
+    stow = "" if given is not None else (
+        f"; the slack on its terminal and moving spans{slack_places(node, cable, f) or ': none'}"
+        + (f"; {_mm(t['taut'])} taut between supports" if t["taut"] else ""))
     from aicad.parts import cable_path
 
     fine = max((s.fine for s in f.sampled if s is not None), default=0.0)  # fix batch 5: the step reached
@@ -1167,7 +1184,7 @@ def _length(node, decl, f: Facts):
         what = "its length=" if cable.length is not None else "a stock lead of"
         run = f.free + t["chain"] + t["clips"] + sum(e[1] for e in t["ends"]) + t["loop"]
         head = f"not cut ({what} {_mm(given.value)}: the reaches line compares): its run {_mm(run)}"
-    message = f"{rel(node, cable)}: {head}: free {_mm(t['free'])} {how}{chains}{clamps}{ends}{loop}"
+    message = f"{rel(node, cable)}: {head}: free {_mm(t['free'])} {how}{chains}{clamps}{ends}{loop}{stow}"
     has = t["cut"] if given is None else given.value  # what it weighs: its cut, or the length it comes in
     grams = None if spec.g_per_m is None else spec.g_per_m.value * has / 1000
     row = _row(spec)  # the catalogue row's source, or your own CableSpec's
@@ -1184,6 +1201,8 @@ def _length(node, decl, f: Facts):
                     f"{SWING_BOUND.value:g}mm a swing's step; {refined})"),
               Input("slack", "" if given is not None else t["slack"], "typical" if slack == "typical" else "declared",
                     cr.SLACK_TYPICAL.title if slack == "typical" else "Cable(..., slack=)"),
+              Input("taut", Quantity(t["taut"], "length"), "derived",
+                    f"the still spans between supports, cut taut ({cr.FAA_SLACK.title})"),
               Input("chain", Quantity(t["chain"], "length"), "derived",
                     ", ".join(f"{s.chain.path}: {s.chain.links} links" for s in f.solved.sections)),
               Input("in_chain_band", ", ".join(f"±{band:.1f}mm" for _, band in bands), "derived",
@@ -1224,6 +1243,25 @@ def _length(node, decl, f: Facts):
     return PASS, message, None, tuple(inputs)
 
 
+def slack_places(node, cable, f: Facts) -> str:
+    """Where the slack stows (W2 spec §6): `": 12mm at tray.x_motor, 9mm on span 0 (moving)"`, a terminal span's at its
+    cable end, a moving span's in it; the cut's rounding goes to the terminals too."""
+    from aicad.kernel.cables import label
+
+    ends = {id(p) for p in cable.ends}
+    out = []
+    for fr, s in zip(f.solved.free, f.sampled):
+        if not slacked(cable, fr):
+            continue
+        extra = cable.slack * _worst(fr, s)
+        if fr.moving:
+            out.append(f"{_mm(extra)} on {_span_text(fr)} (its ends move apart)")
+            continue
+        stop = next(st for st in (fr.stop_b, fr.stop_a) if st[0] == "port" and id(st[1]) in ends)
+        out.append(f"{_mm(extra)} at {label(node, stop[1])}")
+    return (": " + ", ".join(out)) if out else ""
+
+
 def _row(spec) -> tuple:
     """`(provenance, source)` of a cable's row: a catalogue row's maker (a stock lead's drawing, else its bend factor's
     source: the row's), or your own `CableSpec`'s `source=` text, labelled given (Decision 38)."""
@@ -1248,9 +1286,17 @@ def _slack(node, decl, f: Facts):
         lines.append(f"{_span_text(free)}: {_mm(excess)} at its shortest "
                      f"({pose_text(decl.motions, s.motions, s.shortest_at)})")
     taken = "; ".join(lines) + ": a loop or a clip takes it up (drawn taut)" if lines else ""
+    still = [fr for fr in f.solved.free if not slacked(decl.cable, fr) and fr.index not in broken]
+    given = given_length(decl.cable)
+    placed = "" if given is not None else (
+        f"slack {100 * decl.cable.slack:g}% on its terminal and moving spans"
+        f"{slack_places(node, decl.cable, f) or ': none'}"
+        + (f"; {len(still)} still span{'' if len(still) == 1 else 's'} between supports taut, "
+           f"{'its' if len(still) == 1 else 'each'} sag 0 of {cr.SAG_MAX.value:g}mm ({cr.FAA_SLACK.title})"
+           if still else ""))
     if not lines and not unmeasured:
-        return PASS, "no free span changes length with the listed motions", None, ()
-    return PASS, "; ".join(x for x in (taken, *unmeasured) if x), None, ()
+        taken = "no free span changes length with the listed motions"
+    return PASS, "; ".join(x for x in (placed, taken, *unmeasured) if x), None, ()
 
 
 def _current(node, decl, f: Facts):
@@ -1309,7 +1355,9 @@ def _life(node, decl, f: Facts):
     if not spec.flex_rated or not spec.life:
         return PASS, f"{spec.name}: no guaranteed life (not chain-rated, or none published)", None, ()
     ks = [(c.spec.r.value / spec.od.value, f"in {rel(node, c)} (R{c.spec.r.value:g})") for c in cable.chains]
-    ks += [(fr.radius / spec.od.value, f"on {_span_text(fr)}") for fr in f.solved.free if fr.moving]
+    # W2: a free span's k is its radius less half its cable (k·d + d/2, `cable_rules.free_radius`)
+    ks += [((fr.radius - spec.od.value / 2) / spec.od.value, f"on {_span_text(fr)}") for fr in f.solved.free
+           if fr.moving]
     k, where = min(ks)
     n = cr.life(spec.life, k)
     if n is None:
```

In `examples/plotter/parts/plotter.py`:

```diff
diff --git a/examples/plotter/parts/plotter.py b/examples/plotter/parts/plotter.py
index 29fa78a7..ea1a06a3 100644
--- a/examples/plotter/parts/plotter.py
+++ b/examples/plotter/parts/plotter.py
@@ -16,9 +16,11 @@ aicad has no hardboard). W1, the wiring: the controller is the catalogue's EiBot
 a servo; 56.9mm square, its four M3 holes on a 48.26mm square, SparkFun's board file), on a printed tray screwed to
 the base. Each NEMA 17-40 states the 17HS19's lead (`Nema(17, 40*mm, lead="LEAD_17HS19")`, typical for a generic motor:
 StepperOnline's drawing gives 1000 ± 15mm and a Harwin 2.54mm 4-pin housing, its colours and pins), its 4mm bundle
-typical (no maker publishes one) and laid at 10 x d, R40 (Kabelschlepp's standard-flex figure, aicad's choice). The
+typical (no maker publishes one) and laid at 10 x d + d/2, R42 (Kabelschlepp's standard-flex figure, aicad's choice; W2:
+its inner surface). The
 SG90's lead is stated (`SG90_LEAD`: about 250mm, 3 cores, 4mm, not chain-rated; no maker publishes it). The servo's
-cable across X is igus' CF9_3X014 (3 x 0.14mm², 4mm, 15g/m, 5 x d moving and laid still: R20; its catalogue 2012).
+cable across X is igus' CF9_3X014 (3 x 0.14mm², 4mm, 15g/m, 5 x d moving and laid still: R22 with d/2; its catalogue
+2012).
 Every end is a terminal port with hardware=HARWIN_254 (the 17HS19 lead's own housing, which the EBB's 2.54mm headers
 take): the board's three on its tray, and the junction on the pen carriage, the catalogue's nearest to the SG90's own
 2.54mm plug (its 4 pins against the servo's 3 cores). Where the EBB's headers stand is this example's: no drawing in
@@ -37,12 +39,12 @@ chain on the gantry (the spec's IGUS_08_10_R25: 180mm, 9 links for X's 105mm, 69
 X (chosen). A chain needs a fixed member along X to lie on, and the gantry has none with room for 69mm: between the
 end blocks (x -128.5 to 96.5) the pen carriage fills y -70 to 20 and z 85.5 to 133, the belt runs over it to z
 132.5 and the pen stands to z 203. So the CF9_3X014 spans from the carriage to the left end block at its k_moving
-(R20), rated for it, 75mm of slack at the carriage's left end (drawn taut: a loop or a tie takes it up). (7) The
+(R22), rated for it, 71.6mm of slack at the carriage's left end (drawn taut: a loop or a tie takes it up). (7) The
 board on the front left tile (chosen) or the left rear one (the plan's first place: x -201 to -41, y 22 to 227,
 clear of both axes' travel too). In front, Y's motor, turned half round on its shaft, runs its lead straight along
 the base into the board and X's lead drops onto it from its connector; at the rear Y's lead would cross the machine
-under X's motor with clips, at R40 round the posts' toes, and X's motor would turn its lead round. The servo's cable,
-at R20, is the one that travels: down the left end block and through the gap between the posts' toes.
+under X's motor with clips, at R42 round the posts' toes, and X's motor would turn its lead round. The servo's cable,
+at R22, is the one that travels: down the left end block and through the gap between the posts' toes.
 
 Pieces. Per axis (lib/axis.py): two rod end blocks, the motor's bridge (the gantry's a plate on two posts), the
 idler's mount and its slider (a Slide the pull screw locks), the carriage; the gantry's carriage carries the pen
@@ -50,10 +52,11 @@ sleeve and the SG90, the bed's a deck under the paper bed. The base: four printe
 (`BoardTray`). Bought: two NEMA 17 and 20T pulleys, two 20T idlers, two GT2 6mm belts (cut 612 and 698mm), four 8mm
 rods, eight LM8UU, an SG90 and its horn, a pen, the hardboard bed, nine SJ5003 feet, M3 screws and inserts, an M3 nut
 in each tensioner and the seams' nuts; W1: an EiBotBoard and its cables, from `aicad export parts/plotter.py --format
-cables` (out/cables/plotter.cuts.tsv): 0.45m of CF9_3X014 (the servo's cable, cut 400mm +51/−0: its free spans 354.7mm
-at their worst, x_travel 52.5mm with the sampling's 0.5mm, x 1.05, and its two housings' 10mm each), five HARWIN_254
+cables` (out/cables/plotter.cuts.tsv): 0.45m of CF9_3X014 (the servo's cable, cut 400mm +51/−0: its free spans 359.3mm
+at their worst, x_travel 52.5mm with the sampling's 0.5mm, x 1.05 on its terminal and moving spans (W2: the span
+between its clips cut taut), and its two housings' 10mm each), five HARWIN_254
 housings (each cable end at a terminal or the junction), and the leads as they come, not cut: the two 17HS19 leads
-(1000mm; 87.7 and 101.8mm used, the rest a coil to stow) and the SG90's own (250mm; 19.2mm used to the junction).
+(1000mm; 88.5 and 101.8mm used, the rest a coil to stow) and the SG90's own (250mm; 19.2mm used to the junction).
 
 Layout (mm; x and y the world's, z up, the base's top at z 0). The gantry's frame at (-16, -40, 72.5), so the pen
 (x 16, y 40 on its carriage) stands over x 0, y 0 and the gantry's z 0 is the paper's level: its rods along x at y
@@ -99,7 +102,7 @@ against belt_ok's need under 8mm); drive-sizing (mech.drives and mech.sag in eac
 (mech.Swing on the horn, mech.Follower on the sleeve: 0 to 30deg lifts the pen 4.82mm; mech.lifts passes); cables
 (both motors' stock leads straight to the board, each reaching with a coil to stow; the SG90's own lead to a junction
 on the carriage, which it never leaves, so it never flexes; from there the chain-rated CF9_3X014 across X, the one
-span that moves, at R20, its 75mm of slack named, clipped down the left end block and the inner post's toe; every end
+span that moves, at R22, its 71.6mm of slack named, clipped down the left end block and the inner post's toe; every end
 at a terminal port; cables_ok(self, by=[x.travel, y.travel]) passes, the pen lift moving no end; the cut list
 exported).
 designing-for-fdm: each part's docstring names the face on the bed; the tiles print flat, the odd two upside down
```

In `examples/router/lib/router_parts.py`:

```diff
diff --git a/examples/router/lib/router_parts.py b/examples/router/lib/router_parts.py
index afb3a685..a3e77ac2 100644
--- a/examples/router/lib/router_parts.py
+++ b/examples/router/lib/router_parts.py
@@ -160,7 +160,8 @@ class ChainRiser(Part):
 class CableMast(Part):
     """W1: a 6061 post up X's plate's back face beside Z's motor (two M4 into the plate, their heads toward the
     beam) and a shelf over the motor, the spindle cable's clip under the shelf straight over the spindle (its span
-    rises and falls with Z, a straight line: 80mm of slack). In X's frame, placed at the plate's place."""
+    rises and falls with Z, a straight line: 79.8mm of slack; W2: 2mm further from the chain than W1 put it, so its span
+    on into the chain turns at R49.5, k·d + d/2). In X's frame, placed at the plate's place."""
 
     process = "cnc"
     material = "aluminium_6061"
@@ -170,7 +171,7 @@ class CableMast(Part):
         self.shelf = Box(75 * mm, 8 * mm, 98 * mm).at(22.5 * mm, 256.5 * mm, 1 * mm)
         self.back = Datum.frame(at=(0 * mm, 0 * mm, 1 * mm), normal="-z")
         self.screws = Holes(hole.clearance(M4), at=[xyz(x=MAST_X, y=y) for y in BACK_TAPS]).through(self.back)
-        self.clip_frame = Datum.frame(at=(0 * mm, 247.5 * mm, 89 * mm), normal="-z")
+        self.clip_frame = Datum.frame(at=(0 * mm, 247.5 * mm, 91 * mm), normal="-z")
         self.port("clip", self.clip_frame)
 
 
```

In `examples/router/parts/router.py`:

```diff
diff --git a/examples/router/parts/router.py b/examples/router/parts/router.py
index d3a535f0..a5515bac 100644
--- a/examples/router/parts/router.py
+++ b/examples/router/parts/router.py
@@ -37,7 +37,7 @@ The axes as one class placed three times (chosen: one design, checked once in it
 exported) or three copies. (5) Z held when unpowered by a counterbalance (chosen: a 35N gas strut, bought, not
 modelled) or a braked motor (the PKP268D28M-L: its 2.26N·m stalled on a 1204 pushes 3.2kN into a BK10 rated 3.1kN,
 and drives warns stall-thrust). (6) The spindle's cable across Z: a free span from the spindle's top to a clip on a
-mast over it, then X's chain (chosen: the span only lengthens and shortens with Z, 80mm of slack at its shortest) or a
+mast over it, then X's chain (chosen: the span only lengthens and shortens with Z, 79.8mm of slack at its shortest) or a
 chain of its own (no room near Z for an R48 chain's 115mm bend: W1 Decision 29). (7) Each motor turned on its shaft
 (its square of screws allows any quarter turn) so its lead leaves toward its junction: Z's half round (toward the
 riser behind the chain's moving bracket), X's a quarter (toward the front, down the right upright's front face), Y's
@@ -54,9 +54,9 @@ and 3 BF10, 3 slit couplers 6.35 to 8mm, 3 23HS22-2804S, 6 MGN12 rails (2 x 500,
 DC52 spindle and a #201, an igus 08.30.048 chain (18 links, 360mm) and its two mounting brackets (bought, not
 modelled: on the riser's shelf and the beam), 5 Newport M-SA2-FT-70, a 35N gas strut, M3 to M6 screws, M3 heat-set
 inserts. The cables (export's cut list, each cut plus its A-620 band, never short): the spindle's CF10_4G15C cut
-1600mm (+102), Z's CF10_4X05C 1310mm, X's CF9_4X05 1090mm and Y's 430mm (+51 each), the three motors' leads as they
-come (300mm; 169, 169.4 and 123.4mm used, the path and its housing's 10mm, the rest a coil to stow); to buy 1.7m of
-CF10_4G15C, 1.36m of CF10_4X05C and 1.62m of CF9_4X05, 6 JST_XH housings (a pair at each junction), 12 FERRULE_05
+1580mm (+102), Z's CF10_4X05C 1280mm, X's CF9_4X05 1060mm and Y's 420mm (+51 each), the three motors' leads as they
+come (300mm; 172.8, 171.2 and 123.6mm used, the path and its housing's 10mm, the rest a coil to stow); to buy 1.68m of
+CF10_4G15C, 1.33m of CF10_4X05C and 1.58m of CF9_4X05, 6 JST_XH housings (a pair at each junction), 12 FERRULE_05
 and 4 FERRULE_15.
 
 Layout (mm; the base's top at z 0, the axes built mid-travel, the spindle's axis on x 0, y 0). The Y bed's floor on
@@ -102,8 +102,9 @@ where the centre of mass is (64mm behind the middle): six would carry 6 to 10kg
 the three axes, twelve rules on each of the seven cables and six on the chain: every stop on its part (each clip
 its cable's radius off its face, the mast's 0.5mm more; each junction 2.75 to 5.15mm off its face; each terminal
 2mm off the board, jointed to its tray) and every still span clear of the still frame; the spindle's span over Z
-at k_moving (R45), 80mm of slack at its shortest (-o z_pos=40mm), its longest at -o z_pos=-40mm; every other span
-at k_fixed (R27.5 to R40), nothing moving its ends apart; each lead reaches (169, 169.4 and 123.4mm of its 300mm); 2.8A
+at k_moving (R49.5: k·d + d/2), 79.8mm of slack at its shortest (-o z_pos=40mm), its longest at -o z_pos=-40mm; every
+other span at k_fixed (R30.25 to R42), nothing moving its ends apart; each lead reaches (172.8, 171.2 and 123.6mm of its
+300mm); 2.8A
 through each junction's JST_XH (rated 3A), the spindle's 10.4A on unrated ferrules (not checked); the chain bends at
 R48 over the spindle cable's R45, | CF10_4G15C | sep | CF10_4X05C | across it, 23% full.
 
```


- [ ] **Step 4: Run them and the run-also list.** `uv run pytest tests/parts/test_w2_slack.py tests/parts/test_fuzz_w2_slack.py tests/mech/test_w2_clip.py tests/mech/test_w1_cable_rules.py tests/mech/test_w1_cable_turns.py tests/mech/test_w1_chain_mounts.py tests/mech/test_w1_chain_rules.py tests/mech/test_w1_declared.py tests/mech/test_w1_sweep_fixes.py tests/mech/test_w1_seated_clear.py tests/mech/test_w1_span_seats.py tests/parts/test_w1_rules.py tests/test_w1_export.py tests/test_w1_discovery.py -q -p no:randomly`, then `uv run pytest tests/test_router.py tests/test_plotter.py -q -p no:randomly` (about 3.5 minutes: each builds its machine once). Expected: all pass. `test_w1_discovery`'s "5%, on free spans only" still passes here: the page changes in Task 9.

- [ ] **Step 5: Commit.** `W2 Task 4: W1's changes: slack on the terminal and moving spans only, free spans at k·d + D/2, a clip's sense looking one clip ahead; the router and plotter re-pinned`.

---

### Task 5: Bundles and slots (model: most capable)

Spec §5 and the slots of §6. Cables through one clip are one bundle: `clip_rules.bundle_d` (Glenair: one cable its d; two side by side 2.0·d̄; three to ten the larger of f(N)·d̄ and 1.25·√Σd², over ten the closed form), taken at its largest over the thickest m members so a bundle is never thinner than part of it (Measured 5). The clip lifts the bundle's axis by D/2 (`clip_lift(clip, bundle)`); a span is shared where the cables through both its end clips number two or more (Decision 18): it turns at `free_radius(k, d, D)` and is swept and cleared at D/2 (`Plan.rhos`, `Free.rho`, `cable_shape`'s sweep radius); each cable's cut carries its lane (`lane_bound`: (D − d)/2 at each end of each shared span, the "lanes" input). `DragChain.slot(cable, end)` returns a `SlotPort` (Decision 19), resolved by `kernel.clips.slot_way`; a cable naming it in `via` is refused (`_got`); the chain's stack line prints each slot's place (`slot_places`).

**Files:**
- Modify: `src/aicad/parts/clip_rules.py` (`bundle_d`, `_bundle_of`, `GLENAIR`, `BUNDLE_FIT`, `GLENAIR_F`, `CLOSED`), `src/aicad/parts/cables.py` (`shared_bundle`, the radii and `rhos`, the slot refusal), `src/aicad/kernel/cables.py` (the bundle's lift and radius, `Free.rho`), `src/aicad/kernel/cable_checks.py` (`lane_bound`, the lanes term, clear at each span's radius, `slot_places`), `src/aicad/kernel/clips.py` (`slot_way`), `src/aicad/parts/frame.py` (`DragChain.slot`, `SlotPort`), `src/aicad/parts/__init__.py` (`SlotPort`).
- Create (tests): `tests/mech/test_w2_bundle.py`, `tests/parts/test_fuzz_w2_bundle.py`.
- Edit (W2 Task 5: the stack line's slot places are points in the rig's axes, which the turned rig turns half round; master's test, merged while planning, Measured 9): `tests/mech/test_w1_chain_rules.py` (`test_cables_through_a_chain_laid_end_for_end_read_as_the_rig_turned` compares them half turned):

In `tests/mech/test_w1_chain_rules.py`:

```diff
diff --git a/tests/mech/test_w1_chain_rules.py b/tests/mech/test_w1_chain_rules.py
index 70de585f..9469d2b6 100644
--- a/tests/mech/test_w1_chain_rules.py
+++ b/tests/mech/test_w1_chain_rules.py
@@ -743,6 +743,17 @@ def _readings(rules: dict, flip: bool = False) -> dict:
             for k, c in rules.items()}
 
 
+def _half_turned(text: str) -> str:
+    """`text`'s points `(x, y, z)` turned half round z: x and y negated."""
+    import re
+
+    def turned(m):
+        x, y, z = (float(v) for v in m.groups())
+        return f"({-x + 0.0:g}, {-y + 0.0:g}, {z:g})"
+
+    return re.sub(r"\((-?[\d.]+), (-?[\d.]+), (-?[\d.]+)\)", turned, text)
+
+
 @pytest.mark.parametrize("pos", [150, -100])
 def test_cables_through_a_chain_laid_end_for_end_read_as_the_rig_turned(pos):
     """The turned rig at pos is the rig at -pos seen from the other side: with reverse=True every rule reads the
@@ -752,7 +763,12 @@ def test_cables_through_a_chain_laid_end_for_end_read_as_the_rig_turned(pos):
     turned, result = _turned(pos)
     assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
     plain, _ = _rules(params={"pos": -pos * mm})
-    assert _readings(turned, flip=True) == _readings(plain)
+    readings, expected = _readings(turned, flip=True), _readings(plain)
+    # W2 Task 5: the stack line's slot places are points in the rig's axes, which the turned rig turns half round:
+    # each (x, y, z) read with x and y negated, the rest word for word
+    passed, stack = readings.pop("chain:stack")
+    assert (passed, _half_turned(stack)) == expected.pop("chain:stack")
+    assert readings == expected
     if pos == 150:
         assert "c0: cut 700mm" in turned["c0:length"].message and turned["c0:turn"].passed, \
             turned["c0:length"].message
```


- Run also: `tests/mech/test_w2_clip.py`, `tests/mech/test_w1_chain_rules.py`, `tests/mech/test_w1_cable_rules.py`, `tests/mech/test_w1_body.py`, `tests/test_meta.py`.

**Interfaces:**
- *Consumes:* Tasks 3 and 4.
- *Produces:* `bundle_d`, `shared_bundle`, `lane_bound`, `Free.rho`, `DragChain.slot`, `SlotPort`, `slot_way`, `slot_places`. Task 6's `fits` and `tie` read `clip_bundle`; Task 7's router shares three clips.

- [ ] **Step 1: Write the failing tests.**

Create `tests/mech/test_w2_bundle.py`:

```python
"""Several cables in one clip, and a chain's slots (W2 spec §5, §6).

- A clip in the via of several cables carries them as a bundle: its D is Glenair's (16.0mm for 9.0 + 7.0mm), each
  cable laid on its axis (H + D/2 on a tie base), the span between two clips they share laid at the bundle's radius
  (the stiffest k·d + D/2: R53) for all of them, swept and cleared as the bundle (D/2 round), and each cable's cut
  carries its lane, (D - d)/2 at each span end at a shared clip.
- A chain's slot (`chain.slot(cable)`) is where that cable leaves a bracket on its slot: the stack line gives each
  one's place, a clip can be placed in line with it, and it is no waypoint.

The rig: a 9mm CF10_4G15C and a 7mm CF10_4X05C from two junctions on an upright down onto a base, through two HT_MB4A
they share, then apart to two terminals."""
import math

import pytest

from aicad import Assembly, Box, Datum, Part, build, mm, xyz
from aicad.kernel.cables import cable_shape, solve_cable
from aicad.kernel.faces import volume
from aicad.parts import FERRULE_05, FERRULE_15, JST_XH, Cable, Clip, cables_ok, clip_rules as clr

D = 16.0  # Glenair: 2 x the mean of 9.0 and 7.0
AXIS = 4.7 + D / 2


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(500 * mm, 300 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.t1_frame = Datum.frame(at=(-220 * mm, 30 * mm, 4.5 * mm), normal="+x")
        self.port("t1", self.t1_frame, hardware=FERRULE_15)
        self.t2_frame = Datum.frame(at=(-220 * mm, -30 * mm, 3.5 * mm), normal="+x")
        self.port("t2", self.t2_frame, hardware=FERRULE_05)


class Upright(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 120 * mm, 200 * mm).at(205 * mm, 0 * mm, 0 * mm)
        for name, y in (("j1", 15), ("j2", -15)):
            setattr(self, f"{name}_frame", Datum.frame(at=(195 * mm, y * mm, 150 * mm), normal="-x"))
            self.port(name, getattr(self, f"{name}_frame"), hardware=JST_XH)


class Shared(Assembly):
    def build(self):
        self.base = Base()
        self.upright = Upright()
        self.a = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=60 * mm, y=0 * mm), along="x", fix="screw")
        self.b = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-60 * mm, y=0 * mm), along="x", fix="screw")
        self.sp = Cable("CF10_4G15C", ends=(self.upright.j1, self.base.t1), via=[self.a, self.b])
        self.z = Cable("CF10_4X05C", ends=(self.upright.j2, self.base.t2), via=[self.a, self.b])

    def checks(self):
        yield from cables_ok(self, by=[])


@pytest.fixture(scope="module")
def shared():
    result = build(Shared())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return result


def test_glenairs_bundle():
    """W2 spec §5, §13: 9.0 + 7.0 + 7.0mm make 16.9mm (16.7 by 1.25·√Σd²: the larger taken), 9.0 + 7.0 make 16.0mm."""
    assert clr.bundle_d([9.0, 7.0, 7.0]) == pytest.approx(16.87, abs=0.01)
    assert clr.CLOSED.value * math.sqrt(9 ** 2 + 7 ** 2 + 7 ** 2) == pytest.approx(16.72, abs=0.01)
    assert clr.bundle_d([9.0, 7.0]) == pytest.approx(16.0) and clr.bundle_d([5.5]) == 5.5
    from aicad.parts import cable_rules as cr

    assert cr.free_radius(5, 9.0, clr.bundle_d([9.0, 7.0, 7.0])) == pytest.approx(53.4, abs=0.05)  # the worked bundle
    assert cr.free_radius(5, 9.0) == pytest.approx(49.5)  # the spindle cable alone


def test_each_cable_is_laid_on_the_bundles_axis(shared):
    root = shared.built.part
    for cable in (root.sp, root.z):
        solved = solve_cable(shared.built, cable)
        for held in solved.held:
            assert held.way_in.point[2] == pytest.approx(AXIS) and held.way_in.point[1] == pytest.approx(0)


def test_the_span_they_share_is_laid_and_swept_as_their_bundle(shared):
    """The span between the clips at R53 (5·9 + 8) for both, swept 16mm round; their other spans each its own."""
    root = shared.built.part
    sp, z = (solve_cable(shared.built, c) for c in (root.sp, root.z))
    assert [f.radius for f in sp.free] == pytest.approx([49.5, 53.0, 49.5])
    assert [f.radius for f in z.free] == pytest.approx([38.5, 53.0, 38.5])
    assert sp.free[1].pieces == z.free[1].pieces and sp.free[1].rho == z.free[1].rho == D / 2
    _, tags, pipes = cable_shape(z, free_only=True)
    swept = sum(volume(p) for p in pipes)
    want = sum(math.pi * (D / 2 if f.index == 1 else 3.5) ** 2 * f.length for f in z.free)
    assert swept == pytest.approx(want, rel=1e-6)  # drawn 7mm round, swept as the bundle where they share


def test_each_cut_carries_its_lane(shared):
    """Four span ends at a shared clip (one into a, two between, one out of b): (16 - 9)/2 x 4 = 14mm for the
    spindle's, (16 - 7)/2 x 4 = 18mm for Z's."""
    rules = {c.name: c for c in shared.checks}
    assert all(c.passed for c in rules.values()), {k: c.message for k, c in rules.items() if not c.passed}
    for name, lane in (("sp", 14.0), ("z", 18.0)):
        length = rules[f"cables_ok({name}): length"]
        got = {i.name: i.value for i in length.inputs}
        assert got["lanes"].value == pytest.approx(lane), name
        assert f"+ lanes {lane:g}mm (its place in the bundles it shares a clip in" in length.message, length.message


def test_a_chains_slots_are_read_and_placed_on():
    """W2 spec §6: the stack line gives each cable's slot, offset and where it leaves each bracket; a clip at
    chain.slot("z") lands in line with it on the base's top; a slot in via is refused, naming the fix."""
    from tests.mech.test_w1_cable_rules import Rig

    class Slotted(Rig):
        def build(self):
            super().build()
            self.c = Clip("HT_MB4A", on=self.base, face="+z", at=self.chain.slot("z"), along="x", fix="screw")

    result = build(Slotted())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    [stack] = [c for c in result.checks if c.name == "cables_ok(chain): stack"]
    assert "; slots: CF10_4X05C " in stack.message and "leaving chain.fixed at (" in stack.message and \
        'chain.slot("z")' in stack.message, stack.message
    from aicad.kernel.clips import slot_way

    root = result.built.part
    way = slot_way(result.built, root.chain.slot("z"))
    clip = result.built.children["c"]
    origin = clip.to_world((0, 0, 0))
    assert origin[0] == pytest.approx(way.point[0]) and origin[1] == pytest.approx(way.point[1])
    assert origin[2] == pytest.approx(0.0)  # projected onto the base's top

    from aicad.parts import CableError, DragChain

    with pytest.raises(CableError, match=r"a chain's slot: no waypoint \(the chain section already ends there\)"):
        chain = DragChain("IGUS_08_30_R48", stroke=300 * mm)
        Cable("CF10_4X05C", ends=(chain.slot("z"), chain.slot("z")))
```

Create `tests/parts/test_fuzz_w2_bundle.py`:

```python
"""Fuzzing W2's bundles (spec §13.2, pure).

- Glenair's D is at least the largest member's d, d itself for one cable, and never shrinks as a cable joins or any
  member thickens.
- The radius: laid at the stiffest member's k·d + D/2, every member turns at R ≥ k·d + d/2 wherever it lies in the
  bundle (up to (D - d)/2 off its axis, on the inside of the turn).
- Never short: a member's lane is up to (D - d)/2 off the bundle's axis at each clip it shares; a span between two
  such clips, laid on the axis, is never shorter than the member's own lane by more than its lane bound (D - d)/2 at
  each end, while the span keeps its word (W1 Decision 33)."""
import math

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.parts import cable_rules as cr
from aicad.parts import clip_rules as clr
from aicad.parts.cable_path import Way, span

ods = st.lists(st.floats(2, 20), min_size=1, max_size=14)


@given(ods, st.floats(2, 20), st.integers(0, 13), st.floats(0, 5))
def test_glenairs_d_never_shrinks(ds, more, which, thicker):
    d = clr.bundle_d(ds)
    assert d >= max(ds) - 1e-9
    if len(ds) == 1:
        assert d == pytest.approx(ds[0])
    assert clr.bundle_d([*ds, more]) >= d - 1e-9
    grown = list(ds)
    grown[which % len(ds)] += thicker
    assert clr.bundle_d(grown) >= d - 1e-9


@given(st.lists(st.tuples(st.floats(3, 12), st.floats(2, 15)), min_size=2, max_size=8))
def test_every_member_turns_at_its_own_radius(members):
    D = clr.bundle_d([d for _, d in members])
    R = max(cr.free_radius(k, d, D) for k, d in members)
    for k, d in members:
        assert R - (D - d) / 2 >= cr.free_radius(k, d) - 1e-9


coords = st.floats(-200, 200)
angles = st.floats(0, 2 * math.pi)


def _word(found) -> tuple:
    from aicad.parts.cable_path import Arc

    return tuple(1 if p.tangent[0] * (p.centre[1] - p.start[1]) - p.tangent[1] * (p.centre[0] - p.start[0]) > 0
                 else -1 for p in found.pieces if isinstance(p, Arc) and p.angle > 1e-3)


@given(coords, coords, angles, coords, coords, angles, st.floats(5, 50), st.floats(0, 10), st.floats(-1, 1),
       st.floats(-1, 1))
def test_a_members_lane_is_within_its_bound(ax, ay, aa, bx, by, ba, radius, lane, sa, sb):
    """In a plane, each end of the axis span shifted across it by up to `lane` ((D - d)/2) either way."""
    ua, ub = (math.cos(aa), math.sin(aa)), (math.cos(ba), math.sin(ba))
    a, b = Way((ax, ay, 0.0), (*ua, 0.0)), Way((bx, by, 0.0), (*ub, 0.0))
    a2 = Way((ax - sa * lane * ua[1], ay + sa * lane * ua[0], 0.0), a.direction)
    b2 = Way((bx - sb * lane * ub[1], by + sb * lane * ub[0], 0.0), b.direction)
    axis, own = span(a, b, radius), span(a2, b2, radius)
    assume(axis is not None and own is not None and _word(axis) == _word(own))
    assert own.length <= axis.length + 2 * lane + 1e-6
```


- [ ] **Step 2: Run them.** `uv run pytest tests/mech/test_w2_bundle.py tests/parts/test_fuzz_w2_bundle.py -q -p no:randomly`. Expected: `bundle_d` and `DragChain.slot` missing.

- [ ] **Step 3: Implement.**

In `src/aicad/parts/__init__.py`:

```diff
diff --git a/src/aicad/parts/__init__.py b/src/aicad/parts/__init__.py
index 1db7a693..c726640c 100644
--- a/src/aicad/parts/__init__.py
+++ b/src/aicad/parts/__init__.py
@@ -20,7 +20,7 @@ from aicad.parts.data import (ITEMS, PartError, ball_bearing, bearing_block, car
 from aicad.parts.ballscrews import BallNut, BallScrew, EndSupport
 from aicad.parts.boards import Board, Foot
 from aicad.parts.drives import Idler, Pulley
-from aicad.parts.frame import Bracket, DragChain, Extrusion, TNut
+from aicad.parts.frame import Bracket, DragChain, Extrusion, SlotPort, TNut
 from aicad.parts.linear import BearingBlock, Carriage, LinearBearing, Rail, Rod, ShaftSupport
 from aicad.parts.motors import Coupler, Nema
 from aicad.parts.rotary import BallBearing, PillowBlock
@@ -35,7 +35,7 @@ from aicad.parts.cable_checks import CableRule, ChainRule, cables_ok
 __all__ = [
     "BallNut", "BallScrew", "EndSupport", "screw_data", *screw_data.__all__,
     "EndMill", "Spindle", "cutting_force", "tool_data", *tool_data.__all__,
-    "Bracket", "DragChain", "Extrusion", "TNut", "frame_data", *frame_data.__all__,
+    "Bracket", "DragChain", "Extrusion", "SlotPort", "TNut", "frame_data", *frame_data.__all__,
     "Cable", "CableError", "CableRule", "ChainRule", "cables_ok", "cable_data", *cable_data.__all__,
     "Clip", "ClipError", "MountCut", "clip_data", *clip_data.__all__,
     "COUPLER_SLIT_20_6_35X8", "COUPLER_SLIT_25_6_35X8", "COUPLER_SLIT_25_6_35X10", "COUPLER_SLIT_25_8X10",
```

In `src/aicad/parts/cables.py`:

```diff
diff --git a/src/aicad/parts/cables.py b/src/aicad/parts/cables.py
index f4dc0cce..e6bdef9b 100644
--- a/src/aicad/parts/cables.py
+++ b/src/aicad/parts/cables.py
@@ -66,6 +66,9 @@ def _got(value) -> str:
         where = f"{_below_root(owner.path)}." if owner is not None else ""
         return (f"{where}{getattr(value.node, '_name', '?')}.{value.role}, a face, not a port: give a Datum.frame port "
                 f"on that part")
+    if getattr(value, "_aicad_slot_port", False):  # W2: a chain's slot, for placing a clip in line with it
+        return (f"{value}, a chain's slot: no waypoint (the chain section already ends there): list the chain in via=, "
+                f"and place a clip in line with its slot by Clip(..., at={value.chain.name}.slot(...))")
     shadow = _shadowing(value)
     if shadow is not None:
         name, param = shadow
@@ -395,6 +398,7 @@ class Plan:
     radii: tuple  # W2: k·d + D/2 (`cable_rules.free_radius`)
     motions: tuple
     arrive: int = -1
+    rhos: tuple = ()  # W2: each free span's swept radius: d/2, or its bundle's D/2 on a span its clips' cables share
 
 
 def free_radius(k: float, d: float, bundle: float | None = None) -> float:
@@ -427,6 +431,19 @@ def route(cable, enter: dict) -> tuple:
     return tuple(out)
 
 
+def shared_bundle(here, there):
+    """`(D, cables)` when the span between two plan entries runs between two catalogue clips the same two or more
+    cables pass (W2 spec §5: they leave together, laid at the bundle's radius), else None."""
+    from aicad.parts.clips import clip_bundle, clip_cables
+
+    if here[0] != "held" or there[0] != "held":
+        return None
+    a, b = clip_cables(here[4]), clip_cables(there[4])
+    if len(a) < 2 or {id(c) for c in a} != {id(c) for c in b}:
+        return None
+    return clip_bundle(here[4]), a
+
+
 def held_ways(way, sign: int, width: float) -> tuple:
     """`(entry, exit)`: a clip's two ways for a cable passing it `sign` (+1: along its run, −1: against it), `width`/2
     either side of its axis point `way` (W2 spec §4: straight across the clip's width; 0 for a bare port)."""
@@ -460,7 +477,7 @@ def plan_of(cable, ways: dict, brackets: dict, slots: dict | None = None) -> Pla
             seq.append(("clip", ways[id(item)], motions_of(port_origin(item).owner, top)[0]))
             continue
         if _is_clip(item):  # W2: a catalogue clip, its way at its axis; passed straight across its width
-            seq.append(("held", ways[id(stop_port(item))], motions_of(item, top)[0], item.width))
+            seq.append(("held", ways[id(stop_port(item))], motions_of(item, top)[0], item.width, item))
             continue
         fixed, moving = brackets[id(item)]
         rigid, rolled = motions_of(item, top)
@@ -472,13 +489,21 @@ def plan_of(cable, ways: dict, brackets: dict, slots: dict | None = None) -> Pla
     last = ways[id(cable.ends[1])]
     seq.append(("end", Way(last.point, tuple(arrive * c for c in last.direction)),
                 motions_of(port_origin(cable.ends[1]).owner, top)[0]))
-    span_of, radii, motions = {}, [], []
+    span_of, radii, motions, rhos = {}, [], [], []
     for i in range(len(seq) - 1):
         if seq[i][0] == "in" and seq[i + 1][0] == "out":
             continue  # inside the chain
         span_of[i] = len(radii)
         moved = seq[i][2] != seq[i + 1][2]
-        radii.append((free_radius((spec.k_moving if moved else spec.k_fixed).value, spec.od.value), moved))
+        shared = shared_bundle(seq[i], seq[i + 1])
+        if shared is None:
+            radii.append((free_radius((spec.k_moving if moved else spec.k_fixed).value, spec.od.value), moved))
+            rhos.append(spec.od.value / 2)
+        else:  # W2 spec §5: a span two clips the same cables share is laid, swept and cleared as their bundle
+            bundle, members = shared
+            radii.append((max(free_radius((c.spec.k_moving if moved else c.spec.k_fixed).value, c.spec.od.value,
+                                          bundle) for c in members), moved))
+            rhos.append(bundle / 2)
         motions.append((seq[i][2], seq[i + 1][2]))
     signs = []
     for i, (kind, way, *rest) in enumerate(seq):
@@ -501,4 +526,4 @@ def plan_of(cable, ways: dict, brackets: dict, slots: dict | None = None) -> Pla
 
         signs.append(min((1, -1), key=turned))
     return Plan(tuple(signs), enter, dict(slots or {id(c): 0.0 for c in cable.chains}), tuple(radii), tuple(motions),
-                arrive)
+                arrive, tuple(rhos))
```

In `src/aicad/parts/clip_rules.py`:

```diff
diff --git a/src/aicad/parts/clip_rules.py b/src/aicad/parts/clip_rules.py
index b970f3bd..679e35f4 100644
--- a/src/aicad/parts/clip_rules.py
+++ b/src/aicad/parts/clip_rules.py
@@ -50,14 +50,10 @@ GLENAIR_F = {1: 1.0, 2: 2.0, 3: 2.2, 4: 2.4, 7: 3.0, 10: 4.0}
 CLOSED = Factor(1.25, BUNDLE_FIT)
 
 
-def bundle_d(ods) -> float:
-    """mm: the diameter of cables of `ods` (mm) tied together (W2 spec §5, Glenair): one cable its own d; two side by
-    side d̄·2.0; 3 to 10 the larger of Glenair's f(N)·d̄ (where its table gives N) and 1.25·√(Σd²); over 10 the
-    closed form. 9.0 + 7.0 + 7.0mm make 16.9mm; 9.0 + 7.0 make 16.0mm."""
-    ods = [float(d) for d in ods]
+def _bundle_of(ods: list) -> float:
+    """Glenair's form for exactly these cables: one its own d; two side by side d̄·2.0; 3 to 10 the larger of f(N)·d̄
+    (where the table gives N) and 1.25·√(Σd²); over 10 the closed form."""
     n = len(ods)
-    if n == 0:
-        return 0.0
     mean = sum(ods) / n
     closed = CLOSED.value * math.sqrt(sum(d * d for d in ods))
     if n <= 2:
@@ -66,6 +62,14 @@ def bundle_d(ods) -> float:
     return max(table * mean, closed) if table is not None else closed
 
 
+def bundle_d(ods) -> float:
+    """mm: the diameter of cables of `ods` (mm) tied together (W2 spec §5, Glenair): `_bundle_of` the thickest m of them
+    at its largest over m, so a bundle is never thinner than part of it (the fuzz profile: Glenair's mean form makes
+    3 + 3 + 2mm 5.87mm, under the 6.0mm of its two 3mm cables). 9.0 + 7.0 + 7.0mm make 16.9mm; 9.0 + 7.0 16.0mm."""
+    ods = sorted((float(d) for d in ods), reverse=True)
+    return max((_bundle_of(ods[:m]) for m in range(1, len(ods) + 1)), default=0.0)
+
+
 @dataclass(frozen=True)
 class Cyl:
     """A cylinder in the clip's frame (its origin on the host's face, +z out of it): `d` across, from `top` down to
```

In `src/aicad/parts/frame.py`:

```diff
diff --git a/src/aicad/parts/frame.py b/src/aicad/parts/frame.py
index de11da52..4cb11348 100644
--- a/src/aicad/parts/frame.py
+++ b/src/aicad/parts/frame.py
@@ -404,6 +404,23 @@ class DragChain(Part):
         bracket)."""
         return self._clamps
 
+    def slot(self, cable, end: str = "fixed") -> "SlotPort":
+        """W2 spec §6: where `cable` (a `Cable` riding this chain, or its name in the assembly that declares it, since
+        a clip in its `via` is declared before it) leaves this chain at its `end` bracket ("fixed" or "moving"), on
+        its slot (offset across the width by the chain's layout), n out of the chain along the run: for reading and for
+        placing a clip in line with it (`Clip(..., at=self.x.chain.slot("z_cable"))`), never a waypoint (the chain
+        section already ends there). Resolved once the model's cables are known, as the layout is."""
+        source = caller_source()
+        from aicad.parts.cables import Cable
+
+        if not (isinstance(cable, Cable) or (isinstance(cable, str) and cable.strip())):
+            raise PartError(f"DragChain.slot takes a Cable riding the chain, or its name (slot(\"z_cable\")), got "
+                            f"{value_text(cable)}", source=source)
+        if end not in ("fixed", "moving"):
+            raise PartError(f"DragChain.slot end is \"fixed\" or \"moving\" (the bracket), got {value_text(end)}",
+                            source=source)
+        return SlotPort(self, cable, end, source)
+
     def separator_t(self) -> Quantity | None:
         """A separator's thickness (W1): `separator=`, else its spec's, else None (unpublished)."""
         if self.separator.value > 0:
@@ -528,3 +545,35 @@ class ChainEnvelope(DragChain):
 
     def build(self):
         self._chain_body(closed=True)
+
+
+class SlotPort:
+    """`DragChain.slot(cable, end)` (W2 spec §6): where a cable leaves a chain's bracket on its slot, a place for
+    reading and for placing a clip (`Clip(at=)`); no waypoint. `cable` a `Cable` or its name; the kernel reads it in a
+    node's frame (`aicad.kernel.clips.slot_way`)."""
+
+    _aicad_slot_port = True
+
+    def __init__(self, chain, cable, end: str, source=None):
+        self.chain, self.cable, self.end, self.source = chain, cable, end, source
+
+    def resolved(self):
+        """The `Cable` it names: itself, or the cable of that name riding the chain (`bad-part` when none does)."""
+        from aicad.parts.cable_checks import chain_cables
+
+        riding = chain_cables(self.chain)
+        if not isinstance(self.cable, str):
+            if not any(c is self.cable for c in riding):
+                raise PartError(f"{self.cable.path} does not ride {self.chain.path}: a chain's slot is a cable's that "
+                                f"rides it (via=[..., chain, ...])", source=self.source)
+            return self.cable
+        found = [c for c in riding if c.name == self.cable.strip()]
+        if not found:
+            names = ", ".join(c.name for c in riding) or "none yet"
+            raise PartError(f"no cable named {self.cable} rides {self.chain.path} (its cables: {names})",
+                            source=self.source)
+        return found[0]
+
+    def __str__(self) -> str:
+        name = self.cable if isinstance(self.cable, str) else self.cable.name
+        return f"{self.chain.path}.slot({name}, {self.end})"
```

In `src/aicad/kernel/cable_checks.py`:

```diff
diff --git a/src/aicad/kernel/cable_checks.py b/src/aicad/kernel/cable_checks.py
index 83070c9d..efa893f4 100644
--- a/src/aicad/kernel/cable_checks.py
+++ b/src/aicad/kernel/cable_checks.py
@@ -14,6 +14,7 @@ from aicad.cards._core import Source
 from aicad.checks import FAIL, PASS, Input
 from aicad.core.part import port_origin
 from aicad.core.units import Quantity
+from aicad.errors import AicadError
 from aicad.kernel.cables import cable_plan, solve_cable
 from aicad.kernel.evaluate import Built, port_frame
 from aicad.kernel.units import rel
@@ -794,6 +795,7 @@ def _clear(node, decl, f: Facts):
         rigid = moved[0] if moved[0] == moved[1] else None
         sat = [{id(p) for p, _ in seats(node, s[1])} if s[0] == "port" else set() for s in ends]
         made = {}
+        r = fr.rho if fr.rho is not None else cable.spec.od.value / 2  # W2: a shared span read as its bundle
         for u, how in obstacles:
             part = u.part
             if id(part) in own_chains:
@@ -975,13 +977,31 @@ def length_terms(cable, f: Facts) -> dict:
     clamps = sum(_worst(fr, s) for fr, s in zip(f.solved.free, f.sampled) if fr.index in clamped)
     ends = end_terms(cable)
     clips = f.solved.held_length  # W2: straight through each catalogue clip, no slack
+    lanes = lane_bound(cable, f)  # W2 spec §5: its place in each bundle, (D - d)/2 a span end at a shared clip
     taut = sum(_worst(fr, s) for fr, s in zip(f.solved.free, f.sampled)
                if fr.index not in clamped and not slacked(cable, fr))  # W2 spec §6: still spans between supports
     cut, exact = cr.cut(f.free - clamps - taut, cable.slack, f.solved.chain_length, clamps, sum(e[1] for e in ends),
-                        cable.loop.value, clips, taut)
+                        cable.loop.value, clips + lanes, taut)
     return {"free": f.free - clamps, "slack": cable.slack, "taut": taut, "chain": f.solved.chain_length,
-            "clamps": clamps, "clips": clips, "ends": ends, "loop": cable.loop.value, "exact": exact, "cut": cut,
-            "band": cr.band(cut)}
+            "clamps": clamps, "clips": clips, "lanes": lanes, "ends": ends, "loop": cable.loop.value, "exact": exact,
+            "cut": cut, "band": cr.band(cut)}
+
+
+def lane_bound(cable, f: Facts) -> float:
+    """mm: how much longer `cable` may run for lying off its bundles' axes (W2 spec §5): each cable is laid on the
+    bundle's axis at a clip several cables share, and its real lane is up to (D - d)/2 off it, so each free span end
+    at such a clip adds that (W1's bound premise: a span changes length no faster than its ends move). Loose by
+    design: A-620 is plus-only."""
+    from aicad.parts.clips import clip_bundle, clip_cables, is_clip
+
+    d = cable.spec.od.value
+    out = 0.0
+    for fr in f.solved.free:
+        for stop in (fr.stop_a, fr.stop_b):
+            owner = port_origin(stop[1]).owner if stop[0] == "port" else None
+            if owner is not None and is_clip(owner) and len(clip_cables(owner)) > 1:
+                out += max(clip_bundle(owner) - d, 0.0) / 2
+    return out
 
 
 def extreme_pose(decl, f: Facts, shortest: bool = False) -> str | None:
@@ -1083,7 +1103,7 @@ def _reaches(node, decl, f: Facts):
                       f"first"), None, ()
     ends = end_terms(cable)
     loop = cable.loop.value
-    need = f.free + f.solved.chain_length + f.solved.held_length + sum(e[1] for e in ends) + loop
+    need = f.free + f.solved.chain_length + f.solved.held_length + lane_bound(cable, f) + sum(e[1] for e in ends) + loop
     have, words = _have(cable)
     pose = extreme_pose(decl, f)
     where = f"at {pose}" if pose else "as built (no listed motion moves its ends apart)"
@@ -1176,13 +1196,15 @@ def _length(node, decl, f: Facts):
     n_held = len(f.solved.held)
     clamps += (f" + clips {_mm(t['clips'])} (straight through {n_held} clip{'' if n_held == 1 else 's'})"
                if n_held else "")
+    clamps += (f" + lanes {_mm(t['lanes'])} (its place in the bundles it shares a clip in, up to (D - d)/2 off "
+               f"their axes at each)" if t["lanes"] else "")
     ends = "".join(f" + {_end_words(n, a, p)}" for n, a, p, _, _ in t["ends"])
     loop = f" + loop {_mm(t['loop'])} (given)" if t["loop"] else ""
     if given is None:
         head = f"cut {t['cut']:g}mm +{t['band']:g}/−0 (A-620)"
     else:  # its run as reaches reads it: the path at its worst, its ends and its loop, no slack
         what = "its length=" if cable.length is not None else "a stock lead of"
-        run = f.free + t["chain"] + t["clips"] + sum(e[1] for e in t["ends"]) + t["loop"]
+        run = f.free + t["chain"] + t["clips"] + t["lanes"] + sum(e[1] for e in t["ends"]) + t["loop"]
         head = f"not cut ({what} {_mm(given.value)}: the reaches line compares): its run {_mm(run)}"
     message = f"{rel(node, cable)}: {head}: free {_mm(t['free'])} {how}{chains}{clamps}{ends}{loop}{stow}"
     has = t["cut"] if given is None else given.value  # what it weighs: its cut, or the length it comes in
@@ -1210,6 +1232,8 @@ def _length(node, decl, f: Facts):
               Input("clamps", Quantity(t["clamps"], "length"), "measured", "bracket to clamp"),
               Input("clips", Quantity(t["clips"], "length"), "derived",
                     "straight through each catalogue clip's width (W2 spec §4)"),
+              Input("lanes", Quantity(t["lanes"], "length"), "derived",
+                    "(D - d)/2 at each span end at a clip it shares: its place in the bundle (W2 spec §5)"),
               *(Input(f"end {'ab'[i]}", Quantity(a, "length"), p, f"{n}: {src}")
                 for i, (n, a, p, src, _) in enumerate(t["ends"])),
               *(Input(f"terminal {'ab'[i]}", "" if term is None else term.name, "declared", "")
@@ -1383,6 +1407,29 @@ def measure_cable_rule(node: Built, decl):
 
 # --- the per-chain rules ----------------------------------------------------------------------------------------------
 
+def slot_places(node: Built, chain, lay) -> str:
+    """Each cable's slot (W2 spec §6): its offset across the chain from its middle and where it leaves each bracket,
+    in `node`'s axes (`CF10_4X05C +11mm, leaving x.chain.fixed at (-26.5, 216.5, 299) and x.chain.moving at (...):
+    x.chain.slot("z_cable")`); "" when a bracket can't be read."""
+    from aicad.kernel.cables import clamp_way
+    from aicad.parts.cables import model_cables
+
+    by_path = {c.path: c for c in model_cables(chain)}
+    out = []
+    try:
+        for name, offset in zip(lay.names, lay.offsets):
+            cable = by_path.get(name)
+            if cable is None:
+                continue
+            ends = [", ".join(f"{round(c, 1) + 0.0:g}" for c in clamp_way(node, chain, chain.ports[end], offset).point)
+                    for end in ("fixed", "moving")]
+            out.append(f"{cable.spec.name} {offset:+.3g}mm, leaving {rel(node, chain)}.fixed at ({ends[0]}) and "
+                       f".moving at ({ends[1]}): {rel(node, chain)}.slot(\"{cable.name}\")")
+    except AicadError:
+        return ""
+    return "; ".join(out)
+
+
 def measure_chain_rule(node: Built, decl):
     """`decl` (a `ChainRule`) on its chain and every cable in the model riding it (Decision 19)."""
     from aicad.kernel.measure import _result
@@ -1447,6 +1494,9 @@ def measure_chain_rule(node: Built, decl):
         else:
             status = PASS
             message = f"one row, the heaviest at the walls: {text} ({cr.IGUS_SEPARATE.title})"
+            places = slot_places(node, chain, lay)
+            if places:  # W2 spec §6: each slot's place, readable before any span fails on it
+                message += f"; slots: {places}"
         names, sep = _names(chain), chain.separator_t()
         inputs = (Input("chain", chain.path, "declared", s.name),  # the cut list's chains block reads this record
                   Input("layout", text, "derived", cr.IGUS_SEPARATE.title),
```

In `src/aicad/kernel/cables.py`:

```diff
diff --git a/src/aicad/kernel/cables.py b/src/aicad/kernel/cables.py
index 94798f06..f1f3ba7d 100644
--- a/src/aicad/kernel/cables.py
+++ b/src/aicad/kernel/cables.py
@@ -182,6 +182,7 @@ class Free:
     moving: bool
     span: object
     pieces: tuple
+    rho: float | None = None  # W2: its swept radius, the cable's or its bundle's (`Plan.rhos`); None: the cable's
 
     @property
     def length(self) -> float:
@@ -334,7 +335,8 @@ def _parts(node: Built, stops, plan, found) -> list:
         radius, moving = plan.radii[i]
         span_ = next(found)
         pieces = span_.pieces if span_ is not None else (Line(wa.point, wb.point),)
-        parts.append(Free(i, la, lb, sa, sb, wa, wb, radius, moving, span_, pieces))
+        rho = plan.rhos[i] if plan.rhos else None
+        parts.append(Free(i, la, lb, sa, sb, wa, wb, radius, moving, span_, pieces, rho))
         i += 1
     return parts  # its last stop is always ends[1], never a chain
 
@@ -376,13 +378,16 @@ def cable_shape(solved: Solved, free_only: bool = False) -> tuple:
     short or long."""
     cable = solved.cable
     r = cable.spec.od.value / 2
+    # W2 spec §5: a sweep (`free_only`) reads a span its clips' cables share as their bundle, D/2 round
+    swept = {f"span{f.index}": f.rho for f in solved.free if f.rho is not None} if free_only else {}
     builder, compound = BRep_Builder(), TopoDS_Compound()
     builder.MakeCompound(compound)
     tags, pipes = {}, []
     try:
         for tag, piece in drawn(solved, free_only):
-            pipe = _pipe(piece, r)
-            want, got = math.pi * r * r * piece.length, volume(pipe)
+            rho = swept.get(tag, r)
+            pipe = _pipe(piece, rho)
+            want, got = math.pi * rho * rho * piece.length, volume(pipe)
             if abs(got - want) > VOLUME_TOL * want:
                 raise CableError(f"OpenCascade swept {cable.path}'s {tag} {'short' if got < want else 'long'} "
                                  f"({got / want:.0%} of its volume, OCCT-049): report the layout (aicad build "
```

In `src/aicad/kernel/clips.py`:

```diff
diff --git a/src/aicad/kernel/clips.py b/src/aicad/kernel/clips.py
index 286f4e75..84520bcc 100644
--- a/src/aicad/kernel/clips.py
+++ b/src/aicad/kernel/clips.py
@@ -18,6 +18,7 @@ from aicad.core.part import Port
 from aicad.core.xyz import PartPoint
 from aicad.kernel.faces import faces_of, is_planar, plane_normal
 from aicad.kernel.frames import Frame
+from aicad.errors import AicadError
 from aicad.parts.clips import ClipError
 
 FAR = 1e5  # mm: a projection starts this far out along the face's normal when `at` leaves that coordinate out
@@ -69,7 +70,10 @@ def _start(clip, built, host_built) -> tuple:
 
         p = _local(host_built, port_frame(built, at).origin)
         return p, _dot(p, n)
-    point = at.point(built)  # a chain's slot (`DragChain.slot`, W2 Task 5): its point in the assembly's frame
+    try:
+        point = slot_way(built, at).point  # a chain's slot (`DragChain.slot`): its point in the assembly's frame
+    except AicadError as err:
+        raise ClipError(f"{clip.path}'s at, {at}: {err}", source=clip.source) from None
     p = _local(host_built, point)
     return p, _dot(p, n)
 
@@ -216,3 +220,22 @@ def mount_key(built, clip) -> str:
     fixing and tie, the host's process, its wall, the printed-hole allowance, the bundle (a tie slot)."""
     plan = plan_of_mount(built, clip)
     return f"{clip.spec.name}:{clip.fix}:{getattr(clip.tie, 'name', None)}:{plan.words}"
+
+
+def slot_way(node, slot):
+    """A chain's slot (`DragChain.slot`) in `node`'s frame, as built: its bracket's port origin offset across the
+    chain's width by the cable's place in the layout (`kernel.cable_checks.chain_layout`), n out of the chain along
+    the run (the bracket's n)."""
+    from aicad.kernel.cable_checks import chain_layout
+    from aicad.kernel.cables import clamp_way
+    from aicad.kernel.evaluate import port_frame
+    from aicad.parts.cable_path import Way
+
+    chain = slot.chain
+    cable = slot.resolved()
+    lay = chain_layout(chain)
+    offset = lay.offsets[lay.names.index(cable.path)]
+    port = chain.ports[slot.end]
+    frame = port_frame(node, port)
+    way = clamp_way(node, chain, port, offset)
+    return Way(way.point, tuple(frame.n))
```


- [ ] **Step 4: Run them and the run-also list.** `uv run pytest tests/mech/test_w2_bundle.py tests/parts/test_fuzz_w2_bundle.py tests/mech/test_w2_clip.py tests/mech/test_w1_chain_rules.py tests/mech/test_w1_cable_rules.py tests/mech/test_w1_body.py tests/test_meta.py -q -p no:randomly`. Expected: all pass (`test_meta`'s purity: `parts.frame` imports nothing of the kernel; the slot's point is the kernel's).

- [ ] **Step 5: Commit.** `W2 Task 5: bundles and slots: Glenair's D (never thinner than part of it), the bundle's axis, radius and sweep on shared spans, the lane bound; DragChain.slot and the slots' places`.

---

### Task 6: The clip rules: `fits`, `tie`, `mount`, `adhesive`, `hold` (model: standard)

Spec §7's clip rules, five per catalogue clip, yielded by `cables_ok` (`ClipRule`, `CLIP_RULES`, `clips_below`; a clip no cable passes is checked too, and says so) and measured in `kernel.clip_checks` (dispatched from `kernel.measure` as W1's chain rules are). Geometry with maker thresholds fails; strength advises:
- **`fits`**: the bundle's D (`clip_bundle`) within the clip's window, or its tie's for a tie-based row; over it fails naming the next row that fits ("HT_RB20 (20mm)"); over 95% of the window warns `clip-fit` (aicad's margin); a P-clip under 85% of its opening warns `clip-fit`, "wrap tape to make it snug" (FAA 11-146a, aicad's figure).
- **`tie`**: the tie within the row's G and the bundle within the tie's range; an unpublished range says "not checked".
- **`mount`**: the mount's words (`mount_plan`); a screw's engagement under 1·d fails, under 2·d in aluminium warns `short-engagement` (Nord-Lock); an adhesive footprint off its planar face fails ("will not flow to fill gaps", 3M), naming a smaller base; a printed host's adhesive face that does not print on the bed warns `clip-face`; a push mount's hole across the print warns `clip-printed`; a tie slot's legs under their need warn `clip-printed` (aicad sizes them to pass).
- **`adhesive`**: 3M's area rule (57cm² of tape per kg: 63, 138 and 249g for the 19, 28 and 37.7mm bases) against the steady load (`clip_load`: each cable's g/m over the clip's width and half of each span either side), its adhesive's own temperature window against the host's service temperature (Decision 20), a surface no source tests (`clip-adhesive`; PETG inferred from 3M's PET class), an adhesive mount hanging under its load (FAA: tape "not acceptable as a clamping means": `clip-adhesive`).
- **`hold`**: info: the steady load against the tie's loop strength; the anchor's grip refused, "not published, assumed no stronger than the tie".

Nine W2 codes are registered (`ALLOWABLE` for the warnings, main spec §4.2 lines): `clip-fit`, `clip-face`, `clip-printed`, `clip-adhesive`, `short-engagement`, and Task 8's `cable-moving-span`, `cable-unfixed`, `cable-lead-in`, `cable-bundle-ties` (registered here, used there). Mounts in deep walls: a fir tree takes a blind hole, other push mounts are refused (Decision 6; `clip_rules.HT_BLIND`, `FIR_TREES`); a row with an integral tie takes no `tie=` (Decision 21).

**Files:**
- Create: `src/aicad/kernel/clip_checks.py`.
- Modify: `src/aicad/parts/cable_checks.py` (`ClipRule`, `CLIP_RULES`, `clips_below`, `cables_ok(down=)`), `src/aicad/parts/clip_rules.py` (the thresholds and their sources, `fit_verdict`, `adhesive_capacity`, `surface_class`, the blind hole), `src/aicad/parts/clips.py` (`_tie`: an integral-tie row), `src/aicad/kernel/measure.py` (the clip-rule dispatch), `src/aicad/parts/__init__.py` (`ClipRule`, `clip_rules`), `src/aicad/diagnostics.py` (the nine codes), main spec §4.2 (their lines).
- Create (tests): `tests/mech/test_w2_clip_rules.py`, `tests/parts/test_fuzz_w2_clip_rules.py`.
- Edit: `tests/parts/test_fuzz_w2_mount.py` (Task 3's property: a wall deeper than the panel and the envelope behind it takes a fir tree's blind hole, or is refused), `tests/kernel/test_m2d_lints.py` (W2: the nine codes are `cables_ok`'s warnings, not lints, in its pinned allowable set).
- Run also: `tests/mech/test_w2_clip.py`, `tests/mech/test_w2_bundle.py`, `tests/test_codes.py`, `tests/core/test_m2d_allow.py`, `tests/test_meta.py`.

**Interfaces:**
- *Consumes:* Tasks 3 to 5; E1's `process_of`, `print_direction_of`, `service_temp_of`; `aicad.catalog.data` (screws, `CLEARANCE`).
- *Produces:* `ClipRule`, `CLIP_RULES`, `clips_below`, `cables_ok(down=)`, `measure_clip_rule`, `clip_load`; the `mount` record Task 7's buy block extends.

- [ ] **Step 1: Write the failing tests.**

Create `tests/mech/test_w2_clip_rules.py`:

```python
"""cables_ok's clip rules (W2 spec §7): fits, tie, mount, adhesive and hold, each naming its source and its fix.
Geometry with maker thresholds fails; strength advises.

- fits: the bundle's D against the clip's window (the row's, or its tie's): 16.9mm overflows HT_RB14 and HT_4D15 and
  names HT_RB20; over 95% of the window warns clip-fit; a P-clip under 85% of its opening warns "wrap tape".
- tie: within G, and the bundle within the tie's range; an unpublished range is "not checked".
- mount: a screw short of 2·d in aluminium warns short-engagement (an M3 base on 4mm 6061); an adhesive footprint off
  its face fails; a printed adhesive face off the bed warns clip-face; a push mount's hole across the print warns
  clip-printed.
- adhesive: 3M's area rule (63, 138, 249g), its adhesive's own window (MB5A's -18 to +66°C), a surface no source tests.
- hold: the steady load against the tie's loop strength, the anchor's grip refused."""
import math

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, mm, xyz
from aicad.parts import FERRULE_05, FERRULE_15, JST_XH, Cable, Clip, cables_ok, clip_rules as clr

CABLES = {"9": "CF10_4G15C", "7": "CF10_4X05C", "5.5": "CF9_4X05"}


class Plate(Part):
    """`t` thick, its top at z 0, of `material` made by `process`; three junctions on a post at its +x end and three
    terminals at its -x end, each 10mm apart across."""

    process = "cnc"
    material = "aluminium_6061"
    t: Length = 12 * mm

    def build(self):
        self.body = Box(400 * mm, 120 * mm, self.t).at(0 * mm, 0 * mm, -self.t)
        for i, y in enumerate((-10, 0, 10)):
            setattr(self, f"t{i}_frame", Datum.frame(at=(-190 * mm, y * mm, 20 * mm), normal="+x"))
            self.port(f"t{i}", getattr(self, f"t{i}_frame"), hardware=FERRULE_15)
            setattr(self, f"j{i}_frame", Datum.frame(at=(190 * mm, y * mm, 20 * mm), normal="-x"))
            self.port(f"j{i}", getattr(self, f"j{i}_frame"), hardware=JST_XH)


class Bench(Assembly):
    """A clip `row` on the plate's top at x 0 (`fix`), the cables `ods` from the junctions through it to the
    terminals."""

    row = "HT_MB4A"
    fix = "screw"
    ods = ("5.5",)
    plate = Plate
    face = "+z"

    def build(self):
        self.base = self.plate()
        self.c = Clip(self.row, on=self.base, face=self.face, at=xyz(x=0 * mm, y=0 * mm), along="x", fix=self.fix)
        for i, od in enumerate(self.ods):
            setattr(self, f"cable{i}", Cable(CABLES[od], ends=(getattr(self.base, f"j{i}"), getattr(self.base, f"t{i}")),
                                             via=[self.c]))

    def checks(self):
        yield from cables_ok(self, by=[])


def _rules(**attrs) -> dict:
    result = build(type("Bench", (Bench,), attrs)())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return {c.name.removeprefix("cables_ok(c): "): c for c in result.checks if c.name.startswith("cables_ok(c):")}


def test_a_bundle_over_a_clips_window_fails_naming_the_row_that_fits():
    """W2 spec §13: the research's bundle, 9.0 + 7.0 + 7.0mm (16.9mm, Glenair), overflows HT_RB14 and HT_4D15 and
    names HT_RB20."""
    for row, fix in (("HT_RB14", "adhesive"), ("HT_4D15", "screw")):
        fits = _rules(row=row, fix=fix, ods=("9", "7", "7"))["fits"]
        assert not fits.passed and "the 3 cables' 16.87mm bundle (9 + 7 + 7mm, Glenair" in fits.message and \
            f"overflows {row}'s" in fits.message and fits.message.endswith(": HT_RB20 (20mm)"), fits.message


def test_a_bundle_near_its_clips_limit_or_loose_in_a_p_clip_warns():
    near = _rules(row="HT_RB14", fix="adhesive", ods=("9", "5.5"))["fits"]  # 14.5mm? no: 2 x 7.25 = 14.5 > 14
    assert not near.passed  # over its 14mm
    near = _rules(row="HT_RB20", fix="adhesive", ods=("9", "9", "5.5"))["fits"]  # 2.2 x 7.83 = 17.2: 86%
    assert near.passed and near.warns is None, near.message
    loose = _rules(row="RICHCO_N8B", fix="screw", ods=("5.5",))["fits"]  # 5.5 of a 12.7mm opening: 43%
    assert loose.passed and loose.warns == "clip-fit" and "wrap tape to make it snug" in loose.message, loose.message


def test_the_tie_holds_the_bundle_or_says_it_is_not_checked():
    tie = _rules(row="HT_MB4A", ods=("9", "7"))["tie"]
    assert tie.passed and "HT_T50R 4.6mm within HT_MB4A's G 5.4mm" in tie.message and "the 16mm bundle within its " \
        "1.5mm to 50mm" in tie.message, tie.message
    t18 = _rules(row="HT_MB3A", fix="adhesive", ods=("5.5",))["tie"]  # MB3A takes the T18R (G 4.1)
    assert t18.passed and "HT_T18R 2.5mm within HT_MB3A's G 4.1mm" in t18.message and "its bundle range is " \
        "unpublished" in t18.message, t18.message


class Thin(Plate):
    t: Length = 4 * mm


def test_an_m3_tapped_into_4mm_aluminium_warns_short_engagement():
    """W2 spec §13: an M3 screw base on a 4mm 6061 wall is tapped and warns short-engagement (4mm under 2·d)."""
    mount = _rules(plate=Thin)["mount"]
    assert mount.passed and mount.warns == "short-engagement" and "tapped M3 (a 2.5mm drill, d - P), 4mm of " \
        "thread" in mount.message and "under 2·d (6mm) in aluminium (Nord-Lock" in mount.message, mount.message
    assert _rules()["mount"].warns is None  # 6mm of thread in 12mm: 2·d


class Narrow(Plate):
    def build(self):
        self.body = Box(400 * mm, 20 * mm, self.t).at(0 * mm, 0 * mm, -self.t)
        super_ports(self)


def super_ports(plate):
    for i, y in enumerate((-10, 0, 10)):
        setattr(plate, f"t{i}_frame", Datum.frame(at=(-190 * mm, y * mm, 20 * mm), normal="+x"))
        plate.port(f"t{i}", getattr(plate, f"t{i}_frame"), hardware=FERRULE_15)
        setattr(plate, f"j{i}_frame", Datum.frame(at=(190 * mm, y * mm, 20 * mm), normal="-x"))
        plate.port(f"j{i}", getattr(plate, f"j{i}_frame"), hardware=JST_XH)


def test_an_adhesive_footprint_off_its_face_fails():
    """HT_MB4A's 28 x 28mm on a 20mm-wide plate: the tape 'will not flow to fill gaps' (3M)."""
    mount = _rules(plate=Narrow, fix="adhesive")["mount"]
    assert not mount.passed and "HT_MB4A's 28mm x 28mm footprint runs off base's face" in mount.message and \
        "a smaller base" in mount.message, mount.message


class Printed(Plate):
    process = "fdm"
    material = "petg"
    t: Length = 6 * mm


class PrintedPla(Printed):
    material = "pla"


def test_a_printed_hosts_adhesive_face_and_surface():
    """The plate's top prints up, not on the bed: clip-face; on PETG the adhesive is inferred (3M's PET), on PLA no
    source tests it: clip-adhesive."""
    rules = _rules(plate=Printed, fix="adhesive", row="HT_MB4A")
    assert rules["mount"].warns == "clip-face" and "not printed on the bed" in rules["mount"].message
    assert rules["adhesive"].warns is None and "on petg: inferred (3M IATD brochure" in rules["adhesive"].message
    pla = _rules(plate=PrintedPla, fix="adhesive", row="HT_MB4A")["adhesive"]
    assert pla.warns == "clip-adhesive" and "no source tests its adhesive on pla" in pla.message, pla.message


def test_a_push_mounts_hole_across_the_print_warns():
    """A fir tree on the printed plate's side (its hole along x, across the print's z): clip-printed."""
    class Block(Printed):
        def build(self):
            self.body = Box(30 * mm, 30 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
            super_ports(self)

    class Side(Bench):
        plate = Block
        row = "HT_157_04130"
        fix = None
        ods = ("5.5",)

        def build(self):
            self.base = self.plate()
            self.c = Clip(self.row, on=self.base, face="+x", at=xyz(y=0 * mm, z=-10 * mm), along="y")
            self.cable0 = Cable(CABLES["5.5"], ends=(self.base.j0, self.base.t0), via=[self.c])

    rules = {c.name: c for c in build(Side()).checks}
    mount = rules["cables_ok(c): mount"]
    assert mount.warns == "clip-printed" and "its hole runs across the print" in mount.message, mount.message
    # 30mm of block behind it, past its 3.5mm panel and 15mm behind: a blind hole, as a fir tree takes (HT)
    assert "a 6.7mm hole (6.5, its window's middle, + 0.2mm [fits] hole), blind, 18.5mm deep" in mount.message


def test_adhesive_load_by_3ms_area_rule():
    """W2 spec §13: 63, 138 and 249g for the 19, 28 and 37.7mm bases; a 280 g/m bundle over 250mm (70g) is over the
    19mm's and within the 28mm's; the spindle cable alone over 250mm (36g) within the 19mm's."""
    assert [round(clr.adhesive_capacity(a * a)) for a in (19, 28, 37.7)] == [63, 138, 249]
    assert 280 * 0.25 > clr.adhesive_capacity(19 * 19) and 280 * 0.25 < clr.adhesive_capacity(28 * 28)
    assert 144 * 0.25 < clr.adhesive_capacity(19 * 19)


def test_the_steady_load_is_read_from_the_spans_either_side():
    """The 9mm spindle cable (144 g/m) through an HT_MB4A: its width and half of each span either side; hold says it
    against the T50R's 225N and refuses the anchor's grip."""
    rules = _rules(row="HT_MB4A", ods=("9",))
    hold = rules["hold"]
    assert "against the 225N loop strength of HT_T50R" in hold.message and "the anchor's grip on base: not published, " \
        "assumed no stronger than the tie" in hold.message, hold.message
    load = {i.name: i.value for i in hold.inputs}["load"].value
    from aicad.kernel.cables import solve_cable

    result = build(type("Bench", (Bench,), {"ods": ("9",)})())
    solved = solve_cable(result.built, result.built.part.cable0)
    run = 28 + sum(f.length for f in solved.free) / 2
    assert load == pytest.approx(144 * run / 1000 / 1000 * 9.80665, rel=1e-6)


class Warm(Plate):
    service_temp = 70.0


def test_an_adhesive_outside_its_own_window_warns():
    """W2 spec §13: MB5A read against its adhesive's -18 to +66°C (not the product's -40 to +85)."""
    adhesive = _rules(plate=Warm, row="HT_MB5A", fix="adhesive")["adhesive"]
    assert adhesive.warns == "clip-adhesive" and "base at 70°C (its service_temp) is outside its adhesive's -18 to " \
        "66°C (HellermannTyton UK, MB5A" in adhesive.message, adhesive.message
```

Create `tests/parts/test_fuzz_w2_clip_rules.py`:

```python
"""Fuzzing W2's clip rules' arithmetic (spec §13.2, pure).

- fits: a bundle fails exactly when it is outside its clip's window; it never fits again as it grows past the
  window's top; "near" only within 5% under the top, "loose" only in a P-clip under 85% of its opening.
- adhesive: 3M's capacity grows with the footprint's area, 57cm² a kilogram; every host material has a class.
- screws: the screw a clip's hole takes clears it (ISO 273 close)."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.parts import CLIPS
from aicad.parts import clip_rules as clr


@given(st.floats(0.5, 60), st.one_of(st.none(), st.floats(0.5, 30)), st.floats(1, 60), st.floats(0, 20),
       st.one_of(st.none(), st.floats(5, 60)))
def test_a_bundle_fails_exactly_outside_its_window(D, lo, hi, more, opening):
    if lo is not None and lo > hi:
        lo, hi = hi, lo
    verdict = clr.fit_verdict(D, lo, hi, opening)
    outside = D > hi + 1e-9 or (lo is not None and D < lo - 1e-9)
    assert (verdict in ("over", "under")) == outside
    if verdict == "over":
        assert clr.fit_verdict(D + more, lo, hi, opening) == "over"
    if verdict == "near":
        assert clr.FIT_NEAR.value * hi < D <= hi + 1e-9
    if verdict == "loose":
        assert opening is not None and D < clr.SNUG.value * opening


@given(st.floats(10, 5000), st.floats(0, 5000))
def test_adhesive_capacity_grows_with_area(area, more):
    assert clr.adhesive_capacity(area + more) >= clr.adhesive_capacity(area)
    assert clr.adhesive_capacity(area) == pytest.approx(area / 100 / 57 * 1000)


@given(st.text(max_size=12))
def test_every_material_has_a_surface_class(name):
    assert clr.surface_class(name) in ("fine", "inferred", "untested")


def test_each_rows_screw_clears_its_hole():
    from aicad.catalog.data import CLEARANCE

    for spec in CLIPS.values():
        name = clr.screw_for(spec)
        if name is not None and spec.screw is None:
            assert CLEARANCE[name]["close"].value <= spec.fixing.value + 1e-9, spec.name
```

In `tests/kernel/test_m2d_lints.py`:

```diff
diff --git a/tests/kernel/test_m2d_lints.py b/tests/kernel/test_m2d_lints.py
index a5b7aecb..86da13f0 100644
--- a/tests/kernel/test_m2d_lints.py
+++ b/tests/kernel/test_m2d_lints.py
@@ -454,6 +454,10 @@ def test_each_registered_lint_matches_its_implementation():
                                            # W1: cables_ok's warnings, not lints (spec §6; fix batch 2: unpinned)
                                            "cable-turn", "cable-unrated", "cable-clamp", "cable-current",
                                            "chain-separator", "chain-fill", "chain-narrow",
+                                           # W2: cables_ok's clip and span warnings, not lints (spec §7)
+                                           "clip-fit", "clip-face", "clip-adhesive", "clip-printed",
+                                           "short-engagement", "cable-moving-span", "cable-unfixed", "cable-lead-in",
+                                           "cable-bundle-ties",
                                            # a passing holds that carries nothing (probe FINDINGS quick fix 11)
                                            "holds-vacuous"}
 
```

In `tests/parts/test_fuzz_w2_mount.py`:

```diff
diff --git a/tests/parts/test_fuzz_w2_mount.py b/tests/parts/test_fuzz_w2_mount.py
index 012087ba..5c9e3524 100644
--- a/tests/parts/test_fuzz_w2_mount.py
+++ b/tests/parts/test_fuzz_w2_mount.py
@@ -22,17 +22,26 @@ PUSH = sorted(n for n, c in CLIPS.items() if c.family == "push")
 
 @given(st.sampled_from(PUSH), st.floats(0.0, 40.0), st.sampled_from(["fdm", "cnc"]), st.floats(0.0, 0.4))
 def test_a_push_mounts_web_lies_in_its_window(name, extra, process, allowance):
+    """W2 Task 6: past its panel and the envelope behind it, a fir tree takes a blind hole (HT) and a mount that snaps
+    behind a panel is refused, naming the fir tree."""
     spec = CLIPS[name]
     lo, hi = spec.panel
     wall = (lo.value if lo is not None else 0.1) + extra
     plan = clr.mount_plan(spec, None, None, process, wall, allowance=allowance)
+    deep = wall > hi.value + spec.behind[1].value + 1e-9
+    if deep and name not in clr.FIR_TREES:
+        assert plan.refused is not None and "HT_157_04130" in plan.refused
+        return
     assert plan.refused is None
     assert (lo.value if lo is not None else 0.0) - 1e-9 <= plan.web <= hi.value + 1e-9
     h0, h1 = spec.hole
     middle = h1.value if h0 is None else (h0.value + h1.value) / 2
     assert plan.hole == pytest.approx(middle + (allowance if process == "fdm" else 0.0))
     pockets = [s for s in plan.shapes if s.d == spec.behind[0].value and s.top < 0]
-    assert bool(pockets) == (wall > hi.value + 1e-9)  # a pocket only where the wall is thicker than the panel
+    assert bool(pockets) == (hi.value + 1e-9 < wall and not deep)  # a pocket where the wall is thicker than the panel
+    if deep:
+        [blind] = plan.shapes
+        assert blind.bottom == pytest.approx(-(hi.value + spec.behind[1].value)) and "blind" in plan.words
 
 
 @given(st.sampled_from([n for n in PUSH if CLIPS[n].panel[0] is not None]), st.floats(0.01, 0.99))
```


- [ ] **Step 2: Run them.** `uv run pytest tests/mech/test_w2_clip_rules.py tests/parts/test_fuzz_w2_clip_rules.py tests/parts/test_fuzz_w2_mount.py -q -p no:randomly`. Expected: no `cables_ok(c): fits` check (`KeyError`), `fit_verdict` missing.

- [ ] **Step 3: Implement.**

Create `src/aicad/kernel/clip_checks.py`:

```python
"""`cables_ok`'s clip rules measured (W2 spec §7): each catalogue clip's `fits` (the bundle through it against its
window), `tie` (the tie within its G and holding the bundle), `mount` (the clip on its host by family: a push mount's
web and hole, a screw's engagement, an adhesive footprint on a planar face, an edge in its window, a T-slot clip's
series, a printed tie slot's legs), `adhesive` (an adhesive mount's temperature, surface, load and hang: warnings) and
`hold` (the steady load against the tie: info). Geometry with maker thresholds; strength as advice. Each line names
its source and the fix.

All lengths mm."""
import math

from aicad.checks import FAIL, PASS, Input
from aicad.core.part import port_origin
from aicad.core.units import Quantity
from aicad.kernel.evaluate import Built
from aicad.kernel.units import _below, rel
from aicad.parts import clip_rules as clr
from aicad.parts.clip_data import CLIPS, TIES


def _mm(x: float) -> str:
    return f"{round(x, 2) + 0.0:g}mm"


def _holder(node: Built, clip) -> Built:
    """The clip's assembly as evaluated in `node`'s tree (the seat and the mount are read in it)."""
    return node if clip.owner is node.part else _below(node, clip.owner)


def _window(clip) -> tuple | None:
    """`(min or None, max, where)`: the bundle a clip holds: its row's window, else its tie's (a tie-based row), else
    None (unpublished)."""
    s = clip.spec
    if s.bundle is not None:
        lo, hi = s.bundle
        return (None if lo is None else lo.value), hi.value, f"{s.name}'s ({hi.source.title})"
    t = clip.tie
    if t is not None and t.bundle is not None:
        lo, hi = t.bundle
        return (None if lo is None else lo.value), hi.value, f"its tie {t.name}'s ({hi.source.title})"
    return None


def _next_fit(clip, D: float) -> str:
    """The row to use for a `D` bundle (W2 spec §7: the next row that fits): one of the same family whose own window
    holds it, else any holding it in its own window (a one-piece clip, a P-clip), else a tie base with a tie that
    closes round it."""
    own = [c for c in CLIPS.values() if c.bundle is not None and c.bundle[1].value >= D - 1e-9
           and (c.bundle[0] is None or c.bundle[0].value <= D + 1e-9)]
    own.sort(key=lambda c: (c.family != clip.spec.family, c.bundle[1].value))
    if own:
        return f"{own[0].name} ({_mm(own[0].bundle[1].value)})"
    ties = [t for t in TIES.values() if t.bundle is not None and t.bundle[1].value >= D - 1e-9]
    return f"HT_MB4A with {ties[0].name} ({_mm(ties[0].bundle[1].value)})" if ties else "a clip of your own"


def _fits(node, holder, decl):
    clip, cables = decl.clip, decl.cables
    if not cables:
        return PASS, f"no cable passes {clip.name} (info): list it in a cable's via=[...]", None, ()
    D = _bundle(clip)
    names = " + ".join(f"{c.spec.od.value:g}" for c in cables)
    what = (f"the {len(cables)} cables' {_mm(D)} bundle ({names}mm, {clr.GLENAIR.title})" if len(cables) > 1 else
            f"{cables[0].name}'s {_mm(D)}")
    window = _window(clip)
    inputs = (Input("bundle", Quantity(D, "length"), "derived", clr.GLENAIR.title if len(cables) > 1 else "its od"),)
    if window is None:
        return PASS, (f"{what} in {clip.spec.name}: not checked, its bundle window is unpublished (give bundle= on a "
                      f"ClipSpec of your own, or a TieSpec with bundle=)"), None, inputs
    lo, hi, where = window
    verdict = clr.fit_verdict(D, lo, hi, clip.spec.opening.value if clip.spec.family == "p_clip" else None)
    if verdict in ("over", "under"):
        side = f"overflows {where} {_mm(hi)}" if verdict == "over" else f"is under {where} {_mm(lo)} minimum"
        return FAIL, f"{what} {side}: {_next_fit(clip, D)}", None, inputs
    message = f"{what} within {where} {'' if lo is None else _mm(lo) + ' to '}{_mm(hi)}"
    if verdict == "near":
        return PASS, (message + f", over {100 * clr.FIT_NEAR.value:g}% of it ({clr.AICAD_NEAR.title}: Glenair advises "
                                f"the next size when a bundle almost exceeds the limit): {_next_fit(clip, D * 1.06)}, "
                                f"or allow('clip-fit', reason=...)"), "clip-fit", inputs
    if verdict == "loose":
        return PASS, (message + f", under {100 * clr.SNUG.value:g}% of its {_mm(clip.spec.opening.value)} opening "
                                f"({clr.AICAD_SNUG.title}): wrap tape to make it snug ({clr.FAA_CLAMP.title}), a "
                                f"smaller P-clip, or allow('clip-fit', reason=...)"), "clip-fit", inputs
    return PASS, message, None, inputs


def _bundle(clip) -> float:
    from aicad.parts.clips import clip_bundle

    return clip_bundle(clip)


def _tie(node, holder, decl):
    clip, t = decl.clip, decl.clip.tie
    if t is None:
        own = clip.spec.loop is not None
        return PASS, (f"{clip.spec.name} comes with its own {_mm(clip.spec.tie_max.value)} tie, its bundle window its "
                      f"own" if own else f"{clip.spec.name} holds its cable in its opening: no tie"), None, ()
    g = clip.spec.tie_max
    width = (f"{t.name} {_mm(t.width.value)} within {clip.spec.name}'s G {_mm(g.value)} ({g.source.title})"
             if g is not None else f"{t.name}: {clip.spec.name}'s G is unpublished ({clip.spec.name}'s TDS): not "
                                   f"checked")
    if not decl.cables:
        return PASS, width, None, ()
    D = _bundle(clip)
    if t.bundle is None:
        return PASS, width + f"; its bundle range is unpublished ({t.width.source.title}): {_mm(D)} not checked", \
            None, ()
    lo, hi = (None if t.bundle[0] is None else t.bundle[0].value), t.bundle[1].value
    if D > hi + 1e-9 or (lo is not None and D < lo - 1e-9):
        wider = [x.name for x in TIES.values() if x.bundle is not None and x.bundle[1].value >= D
                 and (g is None or x.width.value <= g.value + 1e-9)]
        fix = wider[0] if wider else "a clip whose tie closes round it (HT_MB5A)"
        return FAIL, (f"{width}; a {_mm(D)} bundle is beyond {t.name}'s {_mm(lo or 0)} to {_mm(hi)} "
                      f"({t.bundle[1].source.title}): {fix}"), None, ()
    return PASS, f"{width}; the {_mm(D)} bundle within its {_mm(lo or 0)} to {_mm(hi)}", None, ()


def _mount(node, holder, decl):
    from aicad.kernel.clips import plan_of_mount, seat_of
    from aicad.process import material_of, print_direction_of, process_of
    from aicad.profile import active_profile

    clip, s = decl.clip, decl.clip.spec
    seat = seat_of(holder, clip)
    plan = plan_of_mount(holder, clip)
    host = rel(node, clip.host)
    profile = active_profile()
    process = process_of(clip.host, profile).value
    up = print_direction_of(clip.host, profile).value
    n_up = sum(a * b for a, b in zip(seat.n, up)) / (math.sqrt(sum(c * c for c in up)) or 1.0)
    inputs = [Input("mount", plan.words, "derived", f"{s.family} on {process} ({clr.AICAD_MIDDLE.title})")]
    inputs += [Input(f"buy {item}", n, "derived", "its mount") for item, n in plan.buy]
    warn, lines = None, [f"{s.name} on {host}'s face: {plan.words}"]
    if s.family == "push":
        lo, hi = s.panel
        h0, h1 = s.hole
        margins = (f"its {_mm(h0.value)} to {_mm(h1.value)} hole window ({h1.source.title})" if h0 is not None and
                   h0.value != h1.value else f"its {_mm(h1.value)} nominal hole ({h1.source.title})")
        floor = f"unpublished lower limit ({h1.source.title})" if lo is None else _mm(lo.value)
        lines.append(f"the web {_mm(plan.web)} within its {floor} to {_mm(hi.value)} panel; {margins}")
        if process in ("fdm", "sls") and abs(n_up) < 0.7:
            warn = "clip-printed"
            lines.append("its hole runs across the print (a teardrop or a squashed ellipse, where barbs seat worse: "
                         "the research): turn the part so the face prints up or down, or allow('clip-printed', "
                         "reason=...)")
    elif plan.screw is not None:
        from aicad import catalog

        d = getattr(catalog, plan.screw).d.value
        if plan.engagement is not None:
            need = clr.ENGAGE_MIN.value * d
            if plan.engagement < need - 1e-9:
                return FAIL, (f"{s.name}'s {plan.screw} engages {_mm(plan.engagement)} of {host}, under 1·d "
                              f"({_mm(need)}, {clr.SCREW_FITS.title}): a thicker wall there, or fix=\"adhesive\""), \
                    None, tuple(inputs)
            alu = material_of(clip.host, profile, strict=False).value or ""
            insert = plan.extra.get("insert")
            if insert is None and alu.startswith("aluminium") and plan.engagement < clr.ENGAGE_ALU.value * d - 1e-9:
                warn = "short-engagement"
                lines.append(f"its {plan.screw} engages {_mm(plan.engagement)}, under 2·d ({_mm(2 * d)}) in "
                             f"aluminium ({clr.NORD_LOCK.title}): a thicker wall, or allow('short-engagement', "
                             f"reason=...)")
            if insert is not None and plan.extra["insert_depth"] > seat.wall + 1e-9:
                return FAIL, (f"{s.name}'s {insert.name} needs {_mm(plan.extra['insert_depth'])} of {host}, a "
                              f"{_mm(seat.wall)} wall there: a boss, or fix=\"adhesive\""), None, tuple(inputs)
    if s.family in ("adhesive_base", "adhesive_clip") and clip.fix in ("adhesive", "both"):
        bad = _footprint_off(holder, clip, seat)
        if bad:
            return FAIL, (f"{s.name}'s {_mm(s.footprint[0].value)} x {_mm(s.footprint[1].value)} footprint runs off "
                          f"{host}'s face ({bad}): the tape 'will not flow to fill gaps' ({clr.THREE_M.title}): move "
                          f"it onto the face, or a smaller base"), None, tuple(inputs)
        lines.append("its footprint on the planar face")
        if process in ("fdm", "sls") and n_up > -0.99:
            warn = warn or "clip-face"
            lines.append(f"its face is not printed on the bed (an adhesive wants a flat, smooth face: "
                         f"{clr.THREE_M.title}): turn the part so it prints face down, or allow('clip-face', "
                         f"reason=...)")
    if s.family == "edge":
        thick, along = _face_extent(seat)
        lo, hi = s.edge
        if not (lo.value - 1e-9 <= thick <= hi.value + 1e-9):
            return FAIL, (f"{host}'s edge is {_mm(thick)}, outside {s.name}'s {_mm(lo.value)} to {_mm(hi.value)} "
                          f"({hi.source.title}): another edge clip (HT_EC1640: 1.6 to 4mm)"), None, tuple(inputs)
        if seat.wall < s.edge_height.value - 1e-9 or along < s.width.value - 1e-9:
            return FAIL, (f"{host}'s edge stands {_mm(seat.wall)} and runs {_mm(along)} straight, under {s.name}'s "
                          f"{_mm(s.edge_height.value)} height or its {_mm(s.width.value)} width "
                          f"({s.edge_height.source.title}): a longer edge, or an adhesive clip"), None, tuple(inputs)
        lines.append(f"the edge {_mm(thick)} within {_mm(lo.value)} to {_mm(hi.value)}")
    if s.family == "t_slot":
        from aicad.parts.frame import Extrusion

        got = clip.host.spec.slot.value if isinstance(clip.host, Extrusion) else None
        if got is None or abs(got - s.slot.value) > 1e-9:
            return FAIL, (f"{s.name} fits a {_mm(s.slot.value)} slot ({s.slot.source.title}); {host}'s is "
                          f"{_mm(got) if got else 'none'}: {'MISUMI_HFCN6' if got == 8 else 'MISUMI_HFCN5'}"), None, \
                tuple(inputs)
    if plan.warn is not None:
        warn = warn or plan.warn[0]
        lines.append(plan.warn[1] + f", or allow('{plan.warn[0]}', reason=...)")
    if plan.leg is not None and plan.leg[1] is not None:
        lines.append(f"its bridge's legs {plan.leg[0]:.3g}mm² each of the {plan.leg[1]:.3g}mm² 4 x its tie's loop "
                     f"needs ({clr.PRUSAMENT_PETG.title}, {'across layers' if abs(n_up) > 0.7 else 'in plane'})")
    return PASS, "; ".join(lines), warn, tuple(inputs)


def _face_extent(seat) -> tuple:
    """`(across, along)`: the seat's face's extent along v and u through the seat's origin (an edge's thickness and its
    straight length)."""
    from OCP.BRepBndLib import BRepBndLib
    from OCP.Bnd import Bnd_Box

    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(seat.face, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    size = (hi.X() - lo.X(), hi.Y() - lo.Y(), hi.Z() - lo.Z())
    return (sum(abs(a) * b for a, b in zip(seat.v, size)), sum(abs(a) * b for a, b in zip(seat.u, size)))


def _footprint_off(holder, clip, seat) -> str | None:
    """Where an adhesive footprint's corners leave its planar face (in the host's own axes), or None: inside."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.TopAbs import TopAbs_OUT
    from OCP.gp import gp_Pnt

    a, b = clip.spec.footprint[0].value / 2, clip.spec.footprint[1].value / 2
    for su, sv in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        p = tuple(o + su * a * u + sv * b * v for o, u, v in zip(seat.origin, seat.u, seat.v))
        if BRepClass_FaceClassifier(seat.face, gp_Pnt(*p), 1e-6).State() == TopAbs_OUT:
            return "a corner at (" + ", ".join(f"{round(c, 1) + 0.0:g}" for c in p) + ")"
    return None


def clip_load(node, decl) -> float:
    """g: the steady load on a clip: each cable's g/m over its width and half of each free span either side of it
    (W2 spec §7); a cable with no published weight none."""
    from aicad.kernel.cable_checks import facts

    port = decl.clip.ports["cable"]
    grams = 0.0
    for cable in decl.cables:
        if cable.spec.g_per_m is None:
            continue
        f = facts(node, cable, decl.motions)
        run = decl.clip.width + sum(fr.length / 2 for fr in f.solved.free
                                    for st in (fr.stop_a, fr.stop_b) if st[0] == "port" and st[1] is port)
        grams += cable.spec.g_per_m.value * run / 1000
    return grams


def _adhesive(node, holder, decl):
    from aicad.process import material_of
    from aicad.profile import active_profile

    clip, s = decl.clip, decl.clip.spec
    if s.adhesive is None or clip.fix not in ("adhesive", "both"):
        return PASS, f"{s.name} is not stuck on ({clip.fix or s.family}): no adhesive to check", None, ()
    profile = active_profile()
    lines, warns = [], []
    temp, why = _host_temp(node, holder, clip, profile)
    lo, hi = s.adhesive_temp if s.adhesive_temp is not None else (None, None)
    if lo is None:
        lines.append(f"its adhesive's window is unpublished: {temp:g}°C not checked")
    elif not lo.value <= temp <= hi.value:
        warns.append(f"{rel(node, clip.host)} at {temp:g}°C ({why}) is outside its adhesive's {lo.value:g} to "
                     f"{hi.value:g}°C ({lo.source.title}): a screwed base (fix=\"screw\"), or HT_MB3APT_A (acrylate)")
    else:
        lines.append(f"{temp:g}°C ({why}) within its adhesive's {lo.value:g} to {hi.value:g}°C ({lo.source.title})")
    material = material_of(clip.host, profile, strict=False).value
    surface = clr.surface_class(material)
    if surface == "untested":
        warns.append(f"no source tests its adhesive on {material} ({clr.THREE_M_PET.title}): a screwed base, or test it")
    else:
        lines.append(f"on {material}: {'fine' if surface == 'fine' else 'inferred (' + clr.THREE_M_PET.title + ')'}")
    grams = clip_load(node, decl)
    area = s.footprint[0].value * s.footprint[1].value
    cap = clr.adhesive_capacity(area)
    if grams > cap + 1e-9:
        warns.append(f"its steady {grams:.3g}g is over the {cap:.3g}g its {area:g}mm² holds by 3M's rule "
                     f"({clr.AREA_PER_KG.value:g}cm² per kg, {clr.THREE_M.title}: a proxy): a larger base "
                     f"({'HT_MB4A' if area < 700 else 'HT_MB5A'}), or fix=\"both\"")
    else:
        lines.append(f"its steady {grams:.3g}g within the {cap:.3g}g its {area:g}mm² holds ({clr.THREE_M.title}, a "
                     f"proxy)")
    hang = _hangs(node, decl)
    if hang:
        warns.append(f"{hang} hangs from it: adhesive tapes 'are not acceptable as a clamping means' "
                     f"({clr.FAA_HANG.title}): fix=\"both\", or a screwed base")
    lines.append(f"full strength after 72h, load after 24h ({clr.THREE_M_CURE.title})")
    if warns:
        return PASS, "; ".join(warns) + " (or allow('clip-adhesive', reason=...)); " + "; ".join(lines), \
            "clip-adhesive", ()
    return PASS, "; ".join(lines), None, ()


def _host_temp(node, holder, clip, profile) -> tuple:
    """`(°C, why)`: the host's service temperature (E1's: declared, 50°C touching a stepper, else 25°C room)."""
    from aicad.kernel.connections import Graph
    from aicad.parts.motors import Nema
    from aicad.process import service_temp_of
    from aicad.structure import data as d

    got = service_temp_of(clip.host, profile)
    if got.origin != "project":
        return got.value, "its service_temp"
    g = Graph(holder)
    if clip.host.name in g.kids and any(isinstance(g.kids[nb].part, Nema) for nb in g.neighbours(clip.host.name)):
        return d.STEPPER_TEMP, "it touches a stepper (E1: 40-60°C, assumed 50)"
    return got.value, "room (E1's 25°C)"


def _hangs(node, decl) -> str | None:
    """A vertical free span (steeper than 45° to the checking assembly's down) whose top is this clip: its words."""
    from aicad.kernel.cable_checks import _span_text, facts

    port = decl.clip.ports["cable"]
    down = decl.down
    for cable in decl.cables:
        for fr in facts(node, cable, decl.motions).solved.free:
            for here, there, way in ((fr.stop_a, fr.way_b, fr.way_a), (fr.stop_b, fr.way_a, fr.way_b)):
                if here[0] != "port" or here[1] is not port:
                    continue
                chord = [b - a for a, b in zip(way.point, there.point)]
                length = math.sqrt(sum(c * c for c in chord)) or 1.0
                fall = sum(c * g for c, g in zip(chord, down)) / length
                if fall > math.sin(math.radians(45)):
                    return f"{cable.name}'s {_span_text(fr)}, falling {math.degrees(math.asin(min(fall, 1))):.0f}deg,"
    return None


def _hold(node, holder, decl):
    clip, t = decl.clip, decl.clip.tie
    if not decl.cables:
        return PASS, "no cable passes it: no load", None, ()
    grams = clip_load(node, decl)
    newtons = grams / 1000 * clr.GRAVITY
    loop = t.loop if t is not None and t.loop is not None else clip.spec.loop
    held = (f"{loop.value:g}N loop strength of {t.name if t is not None else clip.spec.name} ({loop.source.title})"
            if loop is not None else "a loop strength unpublished")
    return PASS, (f"{newtons:.2g}N steady on it ({grams:.3g}g: each cable's g/m over half of each span either side) "
                  f"against the {held}; the anchor's grip on {rel(node, clip.host)}: not published, assumed no "
                  f"stronger than the tie (strength is advice: makers rate the tie, not the anchor)"), None, \
        (Input("load", Quantity(newtons, "force"), "derived", "g/m x half of each span either side"),)


CLIP_RULES = {"fits": _fits, "tie": _tie, "mount": _mount, "adhesive": _adhesive, "hold": _hold}


def measure_clip_rule(node: Built, decl):
    """`decl` (a `ClipRule`) on its clip, in the clip's assembly as evaluated under `node`."""
    from aicad.kernel.measure import _result

    holder = _holder(node, decl.clip)
    status, message, warns, inputs = CLIP_RULES[decl.rule](node, holder, decl)
    return _result(node, decl, status, message, warns=warns, inputs=inputs)
```

In `src/aicad/parts/__init__.py`:

```diff
diff --git a/src/aicad/parts/__init__.py b/src/aicad/parts/__init__.py
index c726640c..e5c45085 100644
--- a/src/aicad/parts/__init__.py
+++ b/src/aicad/parts/__init__.py
@@ -30,13 +30,13 @@ from aicad.parts.tools import EndMill, Spindle
 from aicad.parts.cutting import cutting_force
 from aicad.parts.cables import Cable, CableError
 from aicad.parts.clips import Clip, ClipError, MountCut
-from aicad.parts.cable_checks import CableRule, ChainRule, cables_ok
+from aicad.parts.cable_checks import CableRule, ChainRule, ClipRule, cables_ok
 
 __all__ = [
     "BallNut", "BallScrew", "EndSupport", "screw_data", *screw_data.__all__,
     "EndMill", "Spindle", "cutting_force", "tool_data", *tool_data.__all__,
     "Bracket", "DragChain", "Extrusion", "SlotPort", "TNut", "frame_data", *frame_data.__all__,
-    "Cable", "CableError", "CableRule", "ChainRule", "cables_ok", "cable_data", *cable_data.__all__,
+    "Cable", "CableError", "CableRule", "ChainRule", "ClipRule", "cables_ok", "cable_data", *cable_data.__all__,
     "Clip", "ClipError", "MountCut", "clip_data", *clip_data.__all__,
     "COUPLER_SLIT_20_6_35X8", "COUPLER_SLIT_25_6_35X8", "COUPLER_SLIT_25_6_35X10", "COUPLER_SLIT_25_8X10",
     "COUPLER_OLDHAM_20_6_35X8", "COUPLER_OLDHAM_25_6_35X10", "COUPLER_JAW_20B_6_35X8", "COUPLER_JAW_20R_6_35X8",
```

In `src/aicad/parts/cable_checks.py`:

```diff
diff --git a/src/aicad/parts/cable_checks.py b/src/aicad/parts/cable_checks.py
index 0115ae0f..3dcf92f6 100644
--- a/src/aicad/parts/cable_checks.py
+++ b/src/aicad/parts/cable_checks.py
@@ -15,6 +15,7 @@ from aicad.errors import caller_source
 RULES = ("bend", "turn", "seated", "clear", "rated", "reaches", "strain", "length", "slack", "current", "resistance",
          "life")
 CHAIN_RULES = ("slot", "width", "stack", "fill", "narrow", "mass")
+CLIP_RULES = ("fits", "tie", "mount", "adhesive", "hold")  # W2 spec §7: per clip
 
 
 @dataclass(frozen=True, eq=False)
@@ -45,6 +46,40 @@ class ChainRule(Declaration):
         return f"cables_ok({short_name(self.chain)}): {self.rule}"
 
 
+@dataclass(frozen=True, eq=False)
+class ClipRule(Declaration):
+    """One of `cables_ok`'s per-clip rules (`CLIP_RULES`, W2 spec §7) for `clip` (a `Clip` below `machine`), the
+    `cables` through it, sampled over `motions`, gravity `down` (a direction in `machine`'s axes)."""
+
+    machine: object = None
+    clip: object = None
+    cables: tuple = ()
+    rule: str = ""
+    motions: tuple = ()
+    down: tuple = (0.0, 0.0, -1.0)
+
+    def default_name(self) -> str:
+        return f"cables_ok({short_name(self.clip)}): {self.rule}"
+
+
+def clips_below(machine) -> tuple:
+    """Every `Clip` below `machine`, at any depth, in tree order (W2: each is checked, a clip no cable passes said
+    so)."""
+    from aicad.parts.clips import Clip
+
+    out = []
+
+    def walk(part):
+        for child in part.children.values():
+            if isinstance(child, Clip):
+                out.append(child)
+            elif child.kind == "assembly":
+                walk(child)
+
+    walk(machine)
+    return tuple(out)
+
+
 def cables_below(machine) -> tuple:
     """Every `Cable` below `machine`, at any depth, in tree order."""
     from aicad.parts.cables import Cable
@@ -287,7 +322,7 @@ def override_of(motion) -> str | None:
 
 
 @declares(many=True)
-def cables_ok(machine, *, by=()) -> tuple:
+def cables_ok(machine, *, by=(), down="-z") -> tuple:
     """Each of `RULES` for every cable below `machine` (`self`, at any depth: the root's vouches for its
     sub-assemblies' cables) and each of `CHAIN_RULES` for every chain one rides (W1 spec §6), the poses over `by`:
     the motions (`mech.Slide`s and `mech.Swing`s, or a sub-assembly's exported travel) that move the cables' ends,
@@ -303,6 +338,13 @@ def cables_ok(machine, *, by=()) -> tuple:
     if not isinstance(machine, Assembly):
         raise ModelError(f"cables_ok takes the assembly whose cables it checks, cables_ok(self, by=[...]) in its "
                          f"checks(), got {value_text(machine)}", code="bad-check-args", source=source)
+    from aicad.core.directions import direction
+
+    try:  # W2: gravity in this assembly's axes, for the span table and an adhesive mount's hang
+        down_v = direction(down, "cables_ok down", source)
+    except ModelError:
+        raise ModelError(f"cables_ok down is gravity in this assembly's axes (\"-z\", or a vector), got "
+                         f"{value_text(down)}", code="bad-check-args", source=source) from None
     motions = tuple(motion_of(m, "cables_ok by", source) for m in (by if isinstance(by, (list, tuple)) else [by]))
     motions = tuple({id(m): m for m in motions}.values())  # once each: a slide listed twice is one axis, not two
     cables = cables_below(machine)
@@ -362,4 +404,9 @@ def cables_ok(machine, *, by=()) -> tuple:
     for chain in chains_of(cables):
         out += [ChainRule(machine, chain, chain_cables(chain), rule, name=f"cables_ok({short_name(chain)}): {rule}", source=source)
                 for rule in CHAIN_RULES]
+    from aicad.parts.clips import clip_cables
+
+    for clip_ in clips_below(machine):  # W2 spec §7
+        out += [ClipRule(machine, clip_, clip_cables(clip_), rule, motions, down_v,
+                         name=f"cables_ok({short_name(clip_)}): {rule}", source=source) for rule in CLIP_RULES]
     return tuple(out)
```

In `src/aicad/parts/clip_rules.py`:

```diff
diff --git a/src/aicad/parts/clip_rules.py b/src/aicad/parts/clip_rules.py
index 679e35f4..3bb59abb 100644
--- a/src/aicad/parts/clip_rules.py
+++ b/src/aicad/parts/clip_rules.py
@@ -21,6 +21,11 @@ NORD_LOCK = Source("Nord-Lock, thread engagement in a tapped hole", "about 1·d
 PRUSAMENT_PETG = Source("Prusament PETG TDS (2021-10)", "interlayer adhesion 18 ± 4 MPa, in the layer plane 47 MPa",
                         "maker", url="https://prusament.com/wp-content/uploads/2022/10/"
                                      "PETG_Prusament_TDS_2021_10_EN.pdf")
+HT_BLIND = Source("HellermannTyton 157-00169 fir tree spec sheet", "the disc covers the hole; the tree also fits threaded "
+                  "blind holes", "maker",
+                  url="https://assets.testequity.com/te1/Documents/pdf/hellermann_tyton/Hellermann_157-00169_Fir-Tree-"
+                      "Mount-Cable-Tie_Spec_Sheet.pdf",
+                  note="a fir tree grips the hole's wall; a push button or an arrowhead snaps behind a panel")
 AICAD_LEG = Source("aicad's own tie-slot factor", "a printed tie slot's bridge holds 4 x its tie's loop strength",
                    "typical", note="assumed: no pull-out test of a printed tie slot is published (the research)")
 AICAD_BRIDGE = Source("aicad's own bridge floor", "a printed tie slot's bridge at least 2mm thick", "typical",
@@ -39,6 +44,7 @@ ACROSS_LAYERS = Factor(18.0, PRUSAMENT_PETG)  # MPa: a bridge pulled along the p
 IN_PLANE = Factor(47.0, PRUSAMENT_PETG)  # MPa: pulled in the layer plane
 BRIDGE_MIN = Factor(2.0, AICAD_BRIDGE)  # mm
 SCREW_SIZES = ("M2", "M2_5", "M3", "M4", "M5", "M6", "M8")  # the catalogue's metric screws, smallest first
+FIR_TREES = ("HT_157_04130", "HT_156_00235")  # the push mounts that grip a hole's wall (a blind hole takes them)
 GLENAIR = Source("Glenair wire bundle diameter calculator", "N equal wires make d·f(N): f 2.0 for 2, 2.2 for 3, 2.4 for "
                  "4, 3.0 for 7, 4.0 for 10; mixed sizes the count-weighted mean diameter times f(N)", "maker",
                  url="https://www.glenair.com/circular-connector-backshells-and-accessories/"
@@ -164,8 +170,17 @@ def mount_plan(spec, fix: str | None, tie, process: str, wall: float, *, slot: f
         middle = h1.value if h0 is None else (h0.value + h1.value) / 2
         d = middle + (allowance if fdm else 0.0)
         web = min(wall, hi.value)
-        shapes = [Cyl(d, 0.0, -wall)]
         words = f"a {d:g}mm hole ({middle:g}, its window's middle{f', + {allowance:g}mm [fits] hole' if fdm else ''})"
+        reach = hi.value + spec.behind[1].value  # its envelope behind the face: a pocket deeper is a blind hole
+        if wall > reach + 1e-9:
+            if "fir tree" not in spec.name.lower() and spec.name not in FIR_TREES:
+                return Mount(refused=f"the wall under {spec.name} is {wall:g}mm, deeper than its {hi.value:g}mm panel "
+                                     f"and the {spec.behind[1].value:g}mm behind it: it snaps behind a panel, so a "
+                                     f"pocket from the back {wall - hi.value:g}mm deep, or a fir tree (HT_157_04130), "
+                                     f"which fits a blind hole ({HT_BLIND.title})")
+            return Mount((Cyl(d, 0.0, -reach),), words + f", blind, {reach:g}mm deep (a fir tree fits a blind hole: "
+                                                         f"{HT_BLIND.title})", web=hi.value, hole=d)
+        shapes = [Cyl(d, 0.0, -wall)]
         if wall > hi.value + 1e-9:
             across = spec.behind[0].value
             shapes.append(Cyl(across, -hi.value, -wall))
@@ -247,6 +262,68 @@ def mount_plan(spec, fix: str | None, tie, process: str, wall: float, *, slot: f
     return Mount((), "adhesive, no feature")  # an adhesive base or clip
 
 
+# --- the clip rules' thresholds (W2 spec §7) ------------------------------------------------------------------------
+
+AICAD_NEAR = Source("aicad's own fit margin", "a bundle over 95% of a clip's largest warns: the next size", "typical",
+                    note="Glenair advises the next size when a bundle 'almost exceeds' the limit; 95% is aicad's")
+FAA_CLAMP = Source("FAA AC 43.13-1B", "11-146a: a clamp snug, not pinching, the bundle not sliding through it; tape may "
+                   "be wrapped to reach that fit", "standard",
+                   url="https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_43.13-1B_w-chg1.pdf")
+AICAD_SNUG = Source("aicad's own P-clip fit", "a bundle under 85% of a P-clip's opening warns: wrap tape", "typical",
+                    note="FAA 11-146a accepts tape to make a clamp snug; 85% is aicad's own")
+THREE_M = Source("3M VHB 4941F technical data sheet", "static design: about 57 cm² of tape per kg; 'will not flow to "
+                 "fill gaps between the materials'", "typical",
+                 url="https://www.3market.cz/user/related_files/3m_vhb_tape_4941f.pdf",
+                 note="a proxy from another product: HT publishes no force for its adhesive mounts (the research)")
+THREE_M_CURE = Source("3M VHB surface preparation bulletin", "50% of full strength at 20 minutes, 90% at 24 hours, 100% "
+                      "at 72 hours; IPA and water to clean", "maker",
+                      url="https://multimedia.3m.com/mws/media/66019O/vhb-tm-tape-surface-preparation-technical-bulletin."
+                          "pdf")
+THREE_M_PET = Source("3M IATD brochure and Prusament PETG TDS", "3M classes PET as a medium-surface-energy plastic; Prusa "
+                     "calls PETG a PET copolymer", "typical",
+                     url="https://multimedia.3m.com/mws/media/1851597O/3m-iatd-best-seller-brochure-lock-function.pdf",
+                     note="inferred, not tested: no source read classes PLA, ASA or ABS")
+FAA_HANG = Source("FAA AC 43.13-1B", "11-146: adhesive tapes 'are not acceptable as a clamping means'", "standard",
+                  url="https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_43.13-1B_w-chg1.pdf")
+SCREW_FITS = Source("aicad's screw_fits", "a screw's thread engaged at least 1·d (the repo's rule, Nord-Lock's steel "
+                    "figure)", "typical", note="aicad.hole's help: its floor; Nord-Lock asks about 2·d in aluminium")
+
+FIT_NEAR = Factor(0.95, AICAD_NEAR)
+SNUG = Factor(0.85, AICAD_SNUG)
+AREA_PER_KG = Factor(57.0, THREE_M)  # cm² of tape per kg of steady load
+ENGAGE_MIN = Factor(1.0, SCREW_FITS)  # x d
+ENGAGE_ALU = Factor(2.0, NORD_LOCK)  # x d in aluminium
+GRAVITY = 9.80665  # m/s²
+SURFACES = {"aluminium": "fine", "steel": "fine", "petg": "inferred", "pet": "inferred"}  # else untested
+
+
+def fit_verdict(D: float, lo: float | None, hi: float, opening: float | None = None) -> str:
+    """A bundle `D` in a clip's window [lo, hi] (W2 spec §7): "over" or "under" it (an error), "near" (over 95% of hi:
+    clip-fit), "loose" (under 85% of a P-clip's `opening`: clip-fit, wrap tape), else "fits"."""
+    if D > hi + 1e-9:
+        return "over"
+    if lo is not None and D < lo - 1e-9:
+        return "under"
+    if D > FIT_NEAR.value * hi:
+        return "near"
+    if opening is not None and D < SNUG.value * opening:
+        return "loose"
+    return "fits"
+
+
+def adhesive_capacity(area_mm2: float) -> float:
+    """g: the steady load 3M's static rule allows an adhesive base of `area_mm2`: area ÷ 57 cm² per kg (typical, a
+    proxy): 63g for a 19mm base, 138g for 28mm, 249g for 37.7mm."""
+    return area_mm2 / 100 / AREA_PER_KG.value * 1000
+
+
+def surface_class(material: str | None) -> str:
+    """How well an adhesive base takes to a host of `material` (W2 spec §7): "fine" (metals), "inferred" (PETG, as
+    PET), "untested" (any other: PLA, ASA, ABS, no source classes them)."""
+    name = (material or "").lower()
+    return next((v for k, v in SURFACES.items() if name.startswith(k)), "untested")
+
+
 def _tnuts() -> dict:
     from aicad.parts.frame_data import TNUTS
 
```

In `src/aicad/parts/clips.py`:

```diff
diff --git a/src/aicad/parts/clips.py b/src/aicad/parts/clips.py
index c7d7ef65..82125521 100644
--- a/src/aicad/parts/clips.py
+++ b/src/aicad/parts/clips.py
@@ -79,6 +79,12 @@ def _tie(value, spec: ClipSpec, source) -> TieSpec | None:
             raise ClipError(f"Clip {spec.name} holds its cable in its opening: it takes no tie (leave tie= out)",
                             source=source)
         return None
+    if spec.loop is not None and spec.bundle is not None:  # its own tie, moulded on (a fir tree's T50S)
+        if value is not None:
+            raise ClipError(f"Clip {spec.name} comes with its own tie ({spec.tie_max.value:g}mm, "
+                            f"{spec.loop.value:g}N): leave tie= out, or a mount that takes one (PANDUIT_PBMS_H25)",
+                            source=source)
+        return None
     if value is None:
         value = spec.tie
     if value is None:
@@ -206,7 +212,8 @@ class Clip(Part):
             r = s.opening.value * mm / 2
             self.tab = Box(w, s.footprint[1].value * mm, strap)
             self.ring = Cylinder(r + strap, w).at(-w / 2, 0 * mm, strap + r, axis="+x")
-            self.bore = Extrude(Sketch.circle(r), w, cut=True).at(w / 2, 0 * mm, strap + r, axis="+x")
+            self.bore_frame = Datum.frame(at=(w / 2, 0 * mm, strap + r), normal="+x")
+            self.bore = Extrude(Sketch.circle(r).on(self.bore_frame), w, cut=True)
         elif family == "edge":
             thick, deep = s.edge[1].value + 3.0, s.edge_height.value
             self.body = Box(s.width.value * mm, thick * mm, h + deep * mm).at(0 * mm, 0 * mm, -deep * mm)
@@ -214,8 +221,8 @@ class Clip(Part):
             if s.seat == "bore":  # a clamp ring standing on the face
                 r_out, r_in = s.head.value * mm / 2, s.bundle[1].value * mm / 2
                 self.ring = Cylinder(r_out, s.width.value * mm).at(-s.width.value * mm / 2, 0 * mm, r_out, axis="+x")
-                self.bore = Extrude(Sketch.circle(r_in), s.width.value * mm, cut=True).at(
-                    s.width.value * mm / 2, 0 * mm, r_out, axis="+x")
+                self.bore_frame = Datum.frame(at=(s.width.value * mm / 2, 0 * mm, r_out), normal="+x")
+                self.bore = Extrude(Sketch.circle(r_in).on(self.bore_frame), s.width.value * mm, cut=True)
             else:
                 self.head = Cylinder(s.head.value * mm / 2, h)
         seat = s.axis_fixed if s.axis_fixed is not None else (s.height.value if s.height is not None else 0.0)
```

In `src/aicad/kernel/measure.py`:

```diff
diff --git a/src/aicad/kernel/measure.py b/src/aicad/kernel/measure.py
index a9bc4284..bf79fd6e 100644
--- a/src/aicad/kernel/measure.py
+++ b/src/aicad/kernel/measure.py
@@ -445,8 +445,12 @@ def _run_one(node: Built, decl: Declaration, profile: Profile, narrow: list | No
             from aicad.kernel.feet import measure_feet
 
             return measure_feet(node, decl, profile)
-        from aicad.parts.cable_checks import CableRule, ChainRule
+        from aicad.parts.cable_checks import CableRule, ChainRule, ClipRule
 
+        if isinstance(decl, ClipRule):  # W2: cables_ok's clip rules
+            from aicad.kernel.clip_checks import measure_clip_rule
+
+            return measure_clip_rule(node, decl)
         if isinstance(decl, (CableRule, ChainRule)):  # W1: cables_ok
             from aicad.kernel.cable_checks import measure_cable_rule, measure_chain_rule
 
```

In `src/aicad/diagnostics.py`:

```diff
diff --git a/src/aicad/diagnostics.py b/src/aicad/diagnostics.py
index 257e3a07..d1bff296 100644
--- a/src/aicad/diagnostics.py
+++ b/src/aicad/diagnostics.py
@@ -61,6 +61,12 @@ ALLOWABLE = ("thin-wall", "potential-overhang", "exceeds-build-volume", "fragile
              # unpublished, a compartment over 60%, a narrow chain with a large radius
              "cable-turn", "cable-unrated", "cable-clamp", "cable-current", "chain-separator", "chain-fill",
              "chain-narrow",
+             # W2: cables_ok's clip warnings: a bundle near its clip's limit (or loose in a P-clip), an adhesive face
+             # not printed on the bed, an adhesive mount past its temperature, surface, load or hanging a vertical run,
+             # a printed mount's untested retention, a screw short of 2·d in aluminium; a span's warnings: a moving
+             # span over 300mm, one ending at a bare port, a first clip too near its terminal, a bundle span over 305mm
+             "clip-fit", "clip-face", "clip-adhesive", "clip-printed", "short-engagement", "cable-moving-span",
+             "cable-unfixed", "cable-lead-in", "cable-bundle-ties",
              # a passing holds that carries nothing: its worst member under 1e-6 of its allowable, or the agent's
              # loads netting to zero with no supports= (probe FINDINGS quick fix 11)
              "holds-vacuous")
```

In `docs/superpowers/specs/2026-09-26-aicad-design.md`:

```diff
diff --git a/docs/superpowers/specs/2026-09-26-aicad-design.md b/docs/superpowers/specs/2026-09-26-aicad-design.md
index ddcf8a09..faf4355b 100644
--- a/docs/superpowers/specs/2026-09-26-aicad-design.md
+++ b/docs/superpowers/specs/2026-09-26-aicad-design.md
@@ -586,6 +586,15 @@ With `hole_dx=45*mm` on the case only, the build stops with `port-mismatch`; wit
 - `chain-separator` (warning, allowable: a passing `cables_ok` width rule (W1)): a chain's cables need separators of unpublished thickness; the bound they pass up to, and `DragChain(..., separator=)`.
 - `chain-fill` (warning, allowable: a passing `cables_ok` fill rule (W1)): a compartment over 60% full (Kabelschlepp p.2.05).
 - `chain-narrow` (warning, allowable: a passing `cables_ok` narrow rule (W1)): a chain narrower than twice its inner height whose radius exceeds three times its link's height (Kabelschlepp p.2.37: it "may become unstable").
+- `clip-fit` (warning, allowable: a passing `cables_ok` fits rule (W2)): a bundle over 95% of its clip's largest (Glenair: the next size when it almost exceeds), or under 85% of a P-clip's opening (FAA 11-146a: wrap tape); the row that fits.
+- `clip-face` (warning, allowable: a passing `cables_ok` mount rule (W2)): an adhesive clip on a printed face that is not printed on the bed (3M: the tape does not flow into gaps).
+- `clip-adhesive` (warning, allowable: a passing `cables_ok` adhesive rule (W2)): an adhesive mount outside its adhesive's own temperature window, on a surface no source tests, past 3M's 57cm²-per-kg rule (a proxy), or at the top of a vertical span (FAA 11-146).
+- `clip-printed` (warning, allowable: a passing `cables_ok` mount rule (W2)): a printed mount whose retention is untested: a push mount's hole across the print, an edge clip on a printed flange, a tie slot's bridge under its legs' need.
+- `short-engagement` (warning, allowable: a passing `cables_ok` mount rule (W2)): a clip's screw engaged under 2·d in aluminium (Nord-Lock), over the repo's 1·d.
+- `cable-moving-span` (warning, allowable: a passing `cables_ok` span rule (W2)): a free span across a motion over 300mm at its longest (one automotive article: typical): a clip on the moving part, or a chain.
+- `cable-unfixed` (warning, allowable: a passing `cables_ok` span rule (W2)): a moving span ending at a bare port, which declares no fixing (igus fixes a cable within 10-30·d of where its bending stops): a catalogue clip there.
+- `cable-lead-in` (warning, allowable: a passing `cables_ok` lead_in rule (W2)): a cable's first clip nearer its terminal than NASA-STD-8739.4A's first harness tie (25, 51 or 76mm by bundle).
+- `cable-bundle-ties` (warning, allowable: a passing `cables_ok` span rule (W2)): a bundle span over 305mm between supports (FAA 11-158b): tie it along its length.
 - `holds-vacuous` (warning, allowable: a passing `holds`): it passes carrying nothing: its worst member under 1e-6 of its allowable (a load where the frame is held goes straight into the support), or the agent's own loads netting to zero with no `supports=` (nothing holds against them); the message leads with it and suggests `supports=` where the frame is really held *(probe FINDINGS quick fix 11: the CoreXY's "worst member x1e-17" pass)*.
 - `draft-reduces` (warning): a `Draft` reduces a face's existing lean. A positive draft moves the face outward, because it already leaned further from the pull direction (a tapered or already drafted side, a loft side): `body.side[+u]: already leans 5deg from the pull direction; drafting to 2deg moves it outward (adds material). To lean 7deg in total, use 7deg.` Mirrored, a negative draft moves a face that already leaned further out inward (`... moves it inward (removes material)`; fix round 2). It builds; allow it when the reduction is meant (§3.4) *(M2b Task 6, fix round 1, controller decision)*
 
```


- [ ] **Step 4: Run them and the run-also list.** `uv run pytest tests/mech/test_w2_clip_rules.py tests/parts/test_fuzz_w2_clip_rules.py tests/parts/test_fuzz_w2_mount.py tests/mech/test_w2_clip.py tests/mech/test_w2_bundle.py tests/kernel/test_m2d_lints.py tests/test_codes.py tests/core/test_m2d_allow.py tests/test_meta.py -q -p no:randomly`. Expected: all pass.

- [ ] **Step 5: Commit.** `W2 Task 6: the clip rules: fits, tie, mount, adhesive and hold; a fir tree's blind hole in a deep wall; the W2 warnings registered`.

---

### Task 7: The showcases: both machines held by catalogue clips; the buy block (model: most capable)

Spec §11 and §9. Design work against the checks, prototyped whole (Measured 6, 7).
- **The router** (machined 6061): its ten bare clips become catalogue clips with mounts. The spindle cable's clip under the mast's shelf (an `HT_MB4A` on the shelf's `-y` face, 40mm off the spindle's axis, along z; the shelf 115 x 8 x 112mm, the post 182.5mm tall); the chain cables down the left upright (`drop`) and onto the base (`foot`), sharing both as a 16mm bundle on `HT_T50R` ties; X's cable on four `HT_MB4A` along the base's right side and front edge (`x_drop` at y 20, `x_corner`, `x_left`; the base 10mm wider at the front, `BASE_Y0` −272, for their footprints); Y's cable on an adhesive `HT_MB3A` along the base's back edge (its 9g over 250mm within the 63g its 19mm base carries), joining the chain cables at `foot` (its junction run to x −130: Y's lead can't turn into the foot from behind its motor plate). The `Upright`'s and the base's clip ports go. Every docstring number re-read from the build.
- **The plotter** (printed ASA): both clips are printed `TIE_SLOT`s with `HT_T18R` ties (Decision 31): `PenAxis`' `clip_in` on the left end block's `+y` face (x −3.5, z −8.5, along z) and `clip_toe` on the inner post's toe, `+z` face (x −13.5, y 37, along x: at −3.5 its slot left a 1.05mm wall, under `min_wall`), exported up to the machine; `XFixedEnd`'s and `XPostB`'s clip ports go.
- **Fixes the showcases found**, each with its test: a printed tie slot has no body (`Clip.drawn`, `kits.mech.checks._undrawn`; Decision 11; asked of the class, never `getattr(part, "drawn", True)`, which costs the router 16s: a part's `__getattr__` lists its roster to refuse a missing name); a clip's host is a part it sits on (`parts.cables`' `sits_on`); the lints skip a `MountCut`'s overhangs (`kernel.lint._is_mount_roof`, Decision 12).
- **The buy block** (spec §9): the `mount` record names its clip, its row and its tie (`clip_checks._row_source`); the cut list's to-buy block lists the clips by row (a `TIE_SLOT` buys none), a tie per tie-based clip and the mounts' screws, nuts and inserts (`cable_export._clips`); each cable's row gives its clips from end a (`clip_marks`, the "clip marks" input, the "clips from end a" column).

**Files:**
- Modify: `examples/router/parts/router.py`, `examples/router/lib/router_parts.py`, `examples/plotter/parts/plotter.py`, `examples/plotter/lib/axis.py`, `src/aicad/parts/clips.py` (`drawn`), `src/aicad/kits/mech/checks.py` (`_undrawn` in `_units` and `_leaves`), `src/aicad/parts/cables.py` (`sits_on`), `src/aicad/kernel/lint.py` (`_is_mount_roof`), `src/aicad/kernel/clip_checks.py` (the record), `src/aicad/kernel/cable_checks.py` (`clip_marks`), `src/aicad/kernel/cable_export.py` (`_clips`, `COLUMNS`, the to-buy block), `src/aicad/parts/cable_checks.py` (the clip marks' input).
- Create (tests): `tests/test_fuzz_w2_buy.py`.
- Edit (W2 Task 7: catalogue clips): `tests/test_router.py` (49.5kg on the feet, the base and the mast; five rules on each clip; nothing floating counts a clip on its host; the to-buy block's clips, ties and screws; each cable's clip marks), `tests/test_plotter.py` (its two tie slots buy no clip and an `HT_T18R` each).
- Run also: `tests/mech/test_w2_clip.py`, `tests/mech/test_w2_clip_rules.py`, `tests/mech/test_w2_mount_cut.py`, `tests/test_w1_export.py`, `tests/kernel/test_m2d_lints.py`.

**Interfaces:**
- *Consumes:* Tasks 3 to 6.
- *Produces:* both machines with catalogue clips; `Clip.drawn`; `clip_marks`; the buy block. Task 8 adds the span rule over them; Task 9's guide and Task 10's after-probe point to them.

- [ ] **Step 1: Write the failing tests.**

Create `tests/test_fuzz_w2_buy.py`:

```python
"""Fuzzing W2's to-buy block (spec §9): for any clips, the cut list's to-buy block lists each row once with how many
(a printed tie slot bought as none), a tie per tie-based clip by its row, and each mount's screws, nuts and inserts
summed by size."""
from collections import Counter

from hypothesis import given
from hypothesis import strategies as st

from aicad.checks import Input
from aicad.kernel.cable_export import cut_list

ROWS = ["HT_MB4A", "HT_MB3A", "HT_157_04130", "TIE_SLOT", "HT_RB5"]
TIES = ["", "HT_T50R", "HT_T18R"]
BUYS = [(), (("M3", 1),), (("M3", 1), ("M3_HEATSET", 1)), (("M3", 1), ("M3 nut", 1)), (("M4", 1), ("HNTT5-4", 1))]


def _record(i, row, tie, buy) -> dict:
    got = {"clip": Input("clip", f"rig.c{i}", "declared", row), "row": Input("row", row, "datasheet", ""),
           "tie": Input("tie", tie, "datasheet", ""), "mount": Input("mount", "", "derived", "")}
    got.update({f"buy {name}": Input(f"buy {name}", n, "derived", "") for name, n in buy})
    return got


@given(st.lists(st.tuples(st.sampled_from(ROWS), st.sampled_from(TIES), st.sampled_from(BUYS)), max_size=12))
def test_the_to_buy_block_counts_each_clip_tie_and_screw(clips):
    records = [_record(i, *c) for i, c in enumerate(clips)]
    text = cut_list("rig", {}, [], [], records)
    block = text.split("# to buy\n")[1].split("\n\n")[0].splitlines()[1:]
    got = {line.split("\t")[0]: (int(line.split("\t")[1]), line.split("\t")[2]) for line in block
           if line.count("\t") == 2}
    rows = Counter(r for r, _, _ in clips if r != "TIE_SLOT")
    ties = Counter(t for _, t, _ in clips if t)
    hardware = Counter()
    for _, _, buy in clips:
        for name, n in buy:
            hardware[name] += n
    for name, n in rows.items():
        assert got[name] == (n, "clips")
    for name, n in ties.items():
        assert got[name] == (n, "ties")
    for name, n in hardware.items():
        assert got[name][0] == n
    assert "TIE_SLOT" not in got
```

In `tests/test_plotter.py`:

```diff
diff --git a/tests/test_plotter.py b/tests/test_plotter.py
index e8e13bdc..93fd97f8 100644
--- a/tests/test_plotter.py
+++ b/tests/test_plotter.py
@@ -134,4 +134,6 @@ def test_its_cut_list_exports(result, tmp_path):
     assert said in doc, said
     # od with its provenance (the W1 fixes' export)
     assert "\nplotter.servo_cable\tCF9_3X014\t3\t0.14\t4 (sourced)\t" in text, text[:600]
+    # W2 Task 7: its two printed tie slots buy no clip, a tie each
+    assert buy["HT_T18R"] == "2" and "TIE_SLOT" not in buy, buy
     assert "# not bought by the metre: plotter.servo_lead" in text
```

In `tests/test_router.py`:

```diff
diff --git a/tests/test_router.py b/tests/test_router.py
index 1a8419a6..5eded972 100644
--- a/tests/test_router.py
+++ b/tests/test_router.py
@@ -134,8 +134,9 @@ def test_the_feet_carry_the_machine(router):
     [c] = _checks(router, "feet_ok")
     assert c.passed and c.warns is None, c.message
     # W1 Task 9: 49kg with its cables, the wider chain, the mast and the post (48.3 before). W1 Task 9b: 49.1kg with
-    # X's and Y's cables, the riser for the post and the mast down the plate's back face
-    assert c.message.startswith("49.1kg on 5 feet") and "within NEWPORT_M_SA2_FT_70's 8kg to 12kg per foot" in \
+    # X's and Y's cables, the riser for the post and the mast down the plate's back face. W2 Task 7: 49.5kg, the base
+    # 10mm wider at the front and the mast's shelf higher and longer for its clip
+    assert c.message.startswith("49.5kg on 5 feet") and "within NEWPORT_M_SA2_FT_70's 8kg to 12kg per foot" in \
         c.message, c.message
 
 
@@ -208,20 +209,20 @@ def test_its_cables_pass_cables_ok(router):
     rule passing; the chain's separator allowed, its bound 12mm."""
     rules = [c for c in router.checks if c.name.startswith("cables_ok(")]
     # W1 Task 9b (Step 7): X's and Y's motors' leads and extensions, 7 cables; W1 fix batch 3: twelve rules a cable
-    # (seated and clear joined)
-    assert len(rules) == 7 * 12 + 6 and all(c.passed for c in rules), [c.message for c in rules if not c.passed]
+    # (seated and clear joined); W2 Task 7: five rules on each of its seven catalogue clips
+    assert len(rules) == 7 * 12 + 6 + 7 * 5 and all(c.passed for c in rules), [c.message for c in rules if not c.passed]
     width = _cable(router, "x.chain", "width")
     assert width.warns == "chain-separator" and "passes for a separator up to 12mm" in width.message, width.message
     assert "| CF10_4G15C | sep | CF10_4X05C |" in _cable(router, "x.chain", "stack").message
 
 
 def test_the_spindle_span_rises_and_falls_with_z(router):
-    """Decision 29: straight up from the spindle's top to the mast's clip over it, at k_moving (5 x 9mm + 4.5: W2 spec
-    §6), its 79.8mm of Z's travel the slack line's (W2: the clip 2mm further from the chain)."""
+    """Decision 29: up from the spindle's top to the mast's clip over it, at k_moving (5 x 9mm + 4.5: W2 spec §6), its
+    76.2mm of Z's travel the slack line's (W2 Task 7: an HT_MB4A under the shelf, 40mm off the spindle's axis)."""
     turn = _cable(router, "sp_cable", "turn")
     assert "R49.5 (k_moving: its ends move apart)" in turn.message, turn.message
     slack = _cable(router, "sp_cable", "slack")
-    assert "its span 0 (x.z.spindle.lead to x.mast.clip): 79.8mm at its shortest (-o z_pos=40mm)" in slack.message, \
+    assert "its span 0 (x.z.spindle.lead to x.sp_clip.cable): 76.2mm at its shortest (-o z_pos=40mm)" in slack.message, \
         slack.message
 
 
@@ -300,6 +301,11 @@ def test_its_cut_list_exports(router, tmp_path):
     said = (f"to buy {buy['CF10_4G15C']}m of CF10_4G15C, {buy['CF10_4X05C']}m of CF10_4X05C and {buy['CF9_4X05']}m "
             f"of CF9_4X05")
     assert said in doc, said
+    # W2 Task 7 (spec §9): the clips by row, their ties and their mounts' screws in the to-buy block; each cable's
+    # clips from end a
+    assert (buy["HT_MB4A"], buy["HT_MB3A"], buy["HT_T50R"], buy["HT_T18R"], buy["M3"]) == ("6", "1", "6", "1", "6"), buy
+    marks = {r.split("\t")[0]: r.split("\t")[head.index("clips from end a")] for r in text.split("\n\n")[0].splitlines()[3:]}
+    assert re.fullmatch(r"x\.sp_clip [\d.]+mm; drop [\d.]+mm; foot [\d.]+mm", marks["router.sp_cable"]), marks
     needs = [re.search(r"([\d.]+)mm needed", c.message)[1] for n in ("z_lead", "x_lead", "y_lead")
              for c in _checks(router, f"cables_ok({n}): reaches")]
     said = f"come ({cuts['router.z_lead']:g}mm; {needs[0]}, {needs[1]} and {needs[2]}mm used"
@@ -353,12 +359,19 @@ def test_every_cable_starts_and_ends_on_material(router):
     bodies = {b.part.path: b for b in _leaves(top)}
     cables = [v for v in vars(top.part).values() if type(v).__name__ == "Cable"]
     assert len(cables) == 7, cables
+    from aicad.parts.clips import clip_bundle, is_clip
+
     for cable in cables:
         for stop in cable.stops:
             point = BRepBuilderAPI_MakeVertex(gp_Pnt(*stop_way(top, stop).point)).Vertex()
-            owner = port_origin(stop).owner.path
-            on = "router.board" if owner == "router.tray" else owner
+            owner = port_origin(stop).owner
+            on = "router.board" if owner.path == "router.tray" else owner.path
             gap = BRepExtrema_DistShapeShape(bodies[on].shape, point).Value()
+            if is_clip(owner):  # W2 Task 7: a catalogue clip, the cable resting on it at its axis, the clip on its host
+                assert gap == pytest.approx(clip_bundle(owner) / 2, abs=1e-6), (cable.path, str(stop), gap)
+                host = BRepExtrema_DistShapeShape(bodies[on].shape, bodies[owner.host.path].shape).Value()
+                assert host < 1e-6, (owner.path, owner.host.path, host)
+                continue
             assert gap <= 5.15 + 1e-6, (cable.path, str(stop), on, gap)
 
 
```


- [ ] **Step 2: Run them.** `uv run pytest tests/test_fuzz_w2_buy.py -q -p no:randomly` (fails: no clips in the to-buy block). The machine tests fail until Step 3's examples are in.

- [ ] **Step 3: Implement.**

In `src/aicad/parts/cable_checks.py`:

```diff
diff --git a/src/aicad/parts/cable_checks.py b/src/aicad/parts/cable_checks.py
index 3dcf92f6..3e4bd318 100644
--- a/src/aicad/parts/cable_checks.py
+++ b/src/aicad/parts/cable_checks.py
@@ -147,9 +147,12 @@ def sits_on(port, top, motions=None) -> tuple:
         def motions(p):
             return motions_of(p, top)[0]
 
+    from aicad.parts.clips import is_clip
+
     own = port_origin(port).owner
     moved = motions(own)
-    return (own, *(p for p in jointed(own) if motions(p) == moved))
+    host = (own.host,) if is_clip(own) else ()  # W2: a catalogue clip sits on its host (it moves with it)
+    return (own, *host, *(p for p in jointed(own) if motions(p) == moved))
 
 
 def span_stops(cable, enter) -> tuple:
```

In `src/aicad/parts/cables.py`:

```diff
diff --git a/src/aicad/parts/cables.py b/src/aicad/parts/cables.py
index e6bdef9b..09fd9055 100644
--- a/src/aicad/parts/cables.py
+++ b/src/aicad/parts/cables.py
@@ -432,16 +432,19 @@ def route(cable, enter: dict) -> tuple:
 
 
 def shared_bundle(here, there):
-    """`(D, cables)` when the span between two plan entries runs between two catalogue clips the same two or more
-    cables pass (W2 spec §5: they leave together, laid at the bundle's radius), else None."""
-    from aicad.parts.clips import clip_bundle, clip_cables
+    """`(D, cables)` when the span between two plan entries runs between two catalogue clips two or more cables pass
+    both of (W2 spec §5: they leave together, laid at their bundle's radius: the cables through both, so a cable
+    joining at one clip leaves the others' span theirs), else None."""
+    from aicad.parts.clip_rules import bundle_d
+    from aicad.parts.clips import clip_cables
 
     if here[0] != "held" or there[0] != "held":
         return None
-    a, b = clip_cables(here[4]), clip_cables(there[4])
-    if len(a) < 2 or {id(c) for c in a} != {id(c) for c in b}:
+    b = {id(c) for c in clip_cables(there[4])}
+    both = [c for c in clip_cables(here[4]) if id(c) in b]
+    if len(both) < 2:
         return None
-    return clip_bundle(here[4]), a
+    return bundle_d([c.spec.od.value for c in both]), both
 
 
 def held_ways(way, sign: int, width: float) -> tuple:
```

In `src/aicad/parts/clips.py`:

```diff
diff --git a/src/aicad/parts/clips.py b/src/aicad/parts/clips.py
index 82125521..65ab2602 100644
--- a/src/aicad/parts/clips.py
+++ b/src/aicad/parts/clips.py
@@ -235,6 +235,12 @@ class Clip(Part):
         if s.family in ("push", "screw_base", "p_clip", "tie_slot") or self._fix in ("screw", "both"):
             setattr(assembly, f"{name}_mount", MountCut(self._host, by=self))
 
+    @property
+    def drawn(self) -> bool:
+        """Whether it has a body: every row but a printed tie slot (its slots are its host's; a tie is listed, not
+        drawn)."""
+        return self.spec.family != "tie_slot"
+
     @property
     def material(self) -> str:
         return f"clip_{self.spec.name.lower()}"
```

In `src/aicad/kits/mech/checks.py`:

```diff
diff --git a/src/aicad/kits/mech/checks.py b/src/aicad/kits/mech/checks.py
index 98eb40e3..e5e4d11c 100644
--- a/src/aicad/kits/mech/checks.py
+++ b/src/aicad/kits/mech/checks.py
@@ -244,6 +244,16 @@ def _follow(motion, member):
     return Spin(motion.turn, motion.shift, carrier=motion.carrier if motion.carrier is not None else member)
 
 
+def _undrawn(part) -> bool:
+    """W2: a clip with no body (a printed tie slot: its slots are its host's cut, its tie listed, not drawn). Asked of
+    the class first, never as `getattr(part, "drawn", True)`: a part's `__getattr__` lists its whole roster and reads
+    the caller's source to refuse a missing name, and the sweep asks this of every unit at every step (+16s on the
+    router)."""
+    from aicad.parts.clips import Clip
+
+    return isinstance(part, Clip) and not part.drawn
+
+
 def _units(assembly) -> tuple:
     """What a sweep of `assembly` measures one by one (A1 spec §3): the leaf parts below it, a sub-assembly replaced
     by its own parts, recursively; `Tool`s left out. A direct child part is its own unit, as before."""
@@ -251,7 +261,7 @@ def _units(assembly) -> tuple:
 
     def walk(a):
         for c in a.children.values():
-            if c.kind == "tool":
+            if c.kind == "tool" or _undrawn(c):  # W2: a printed tie slot has no body
                 continue
             if c.kind == "assembly":
                 walk(c)
@@ -267,6 +277,8 @@ def _leaves(parts) -> tuple:
     `Slide(self.cover)` of a cover assembly moves the cover's parts, and a ride on one rides on its parts)."""
     out = []
     for p in parts:
+        if _undrawn(p):  # W2: a printed tie slot, carried with its host, has no body
+            continue
         out.extend(_units(p) if getattr(p, "kind", None) == "assembly" else (p,))
     return tuple(out)
 
```

In `src/aicad/kernel/cable_checks.py`:

```diff
diff --git a/src/aicad/kernel/cable_checks.py b/src/aicad/kernel/cable_checks.py
index efa893f4..362fa05a 100644
--- a/src/aicad/kernel/cable_checks.py
+++ b/src/aicad/kernel/cable_checks.py
@@ -1069,6 +1069,24 @@ def clamp_marks(node: Built, cable, f: Facts, terms: dict) -> list:
     return out
 
 
+def clip_marks(node: Built, cable, f: Facts, terms: dict) -> list:
+    """Each catalogue clip's middle's distance from end a along the cut cable (W2 spec §9, as `clamp_marks`): the free
+    spans at their worst with their slack (a terminal or moving span's), the chain sections and the clips' straights;
+    `[(clip, mm), ...]` in order."""
+    slack = 0.0 if given_length(cable) is not None else cable.slack
+    worst = {fr.index: _worst(fr, s) for fr, s in zip(f.solved.free, f.sampled)}
+    out, run = [], terms["ends"][0][1]
+    for part in f.solved.parts:
+        if hasattr(part, "clip"):
+            out.append((rel(node, part.clip), run + part.length / 2))
+            run += part.length
+        elif hasattr(part, "span"):
+            run += worst[part.index] * (1 + (slack if slacked(cable, part) else 0.0))
+        else:
+            run += part.length
+    return out
+
+
 def _have(cable) -> tuple:
     """`(mm, words)`: the length a stock lead or a cable given `length=` has to reach with, its tolerance off."""
     spec = cable.spec
@@ -1260,6 +1278,8 @@ def _length(node, decl, f: Facts):
               Input("band", Quantity(t["band"], "length"), "datasheet", cr.A620.title),
               Input("marks", "; ".join(f"{w} {_mm(at)}" for w, at in clamp_marks(node, cable, f, t)), "derived",
                     "each strain relief's distance from end a"),
+              Input("clip marks", "; ".join(f"{w} {_mm(at)}" for w, at in clip_marks(node, cable, f, t)), "derived",
+                    "each clip's middle from end a, where the installer ties it (W2 spec §9)"),
               Input("g_per_m", "" if spec.g_per_m is None else spec.g_per_m.value, _kind(spec.g_per_m),
                     "" if spec.g_per_m is None else _source(spec.g_per_m, spec.source)),
               Input("weight", "" if grams is None else Quantity(grams, "mass"), "derived",
```

In `src/aicad/kernel/cable_export.py`:

```diff
diff --git a/src/aicad/kernel/cable_export.py b/src/aicad/kernel/cable_export.py
index bc921d39..195aeb83 100644
--- a/src/aicad/kernel/cable_export.py
+++ b/src/aicad/kernel/cable_export.py
@@ -34,7 +34,7 @@ COLUMNS = (("cable", "cable"), ("spec", "spec"), ("cores", "cores"), ("mm2", "mm
            ("slack", "slack"), ("chain mm", "chain"), ("in-chain band", "in_chain_band"), ("clamps mm", "clamps"),
            ("end a", "terminal a"), ("end a mm", "end a"), ("end b", "terminal b"), ("end b mm", "end b"),
            ("loop mm", "loop"), ("cut mm", "cut"), ("band mm", "band"), ("clamp marks from end a", "marks"),
-           ("g/m", "g_per_m"), ("weight g", "weight"))
+           ("clips from end a", "clip marks"), ("g/m", "g_per_m"), ("weight g", "weight"))
 # how a record's provenance reads on the cut list
 SAID = {"datasheet": "sourced", "typical": "typical", "declared": "parameter", "measured": "measured",
         "derived": "derived", "refused": "refused"}
@@ -69,6 +69,17 @@ def _records(result) -> tuple[dict, list]:
     return out, list(chains.values())
 
 
+def _clips(result) -> list:
+    """Each catalogue clip's mount record (W2 spec §9: its row, its tie, its screws, nuts and inserts), once each, the
+    root-most declaring part's."""
+    found = {}
+    for check in sorted(result.checks, key=lambda c: c.path.count(".")):
+        got = {i.name: i for i in check.inputs}
+        if "row" in got and "mount" in got and "clip" in got:
+            found.setdefault(got["clip"].value, got)
+    return list(found.values())
+
+
 def _refusals(result, records: dict) -> None:
     """Refuse a model with no Cable, a failing `cables_ok` line (first: a `cables_ok` refused at its call, or a rule
     that fails with no record, leaves its cables unrecorded, and is to be fixed, not added again), and a cable no
@@ -110,8 +121,9 @@ def _warnings(result) -> list:
     return out
 
 
-def cut_list(root: str, records: dict, chains: list, warnings: list) -> str:
-    """The TSV: a header, a row per cable, the to-buy block and the chains block."""
+def cut_list(root: str, records: dict, chains: list, warnings: list, clips: list = ()) -> str:
+    """The TSV: a header, a row per cable, the to-buy block (W2: the clips by row, their ties, screws, nuts and
+    inserts) and the chains block."""
     lines = [f"# {root}: cut list: lengths from cables_ok's records; bands IPC/WHMA-A-620 (+, all -0)"]
     lines.append("# warnings: " + ("; ".join(warnings) if warnings else "none"))
     lines.append("\t".join(h for h, _ in COLUMNS))
@@ -149,6 +161,20 @@ def cut_list(root: str, records: dict, chains: list, warnings: list) -> str:
     lines += [f"{spec}\t{round(m, 2) + 0.0:g}\tm" for spec, m in sorted(metres.items())]
     lines += [f"{name}\t{n}\t{'ferrules' if name.startswith('FERRULE') else 'terminals'}"
               for name, n in sorted(terms.items())]
+    rows, ties, hardware = {}, {}, {}
+    for got in clips:  # W2 spec §9: clips by row, a tie per tie-based clip, the mounts' screws, nuts and inserts
+        row = got["row"].value
+        if row != "TIE_SLOT":
+            rows[row] = rows.get(row, 0) + 1
+        if got["tie"].value:
+            ties[got["tie"].value] = ties.get(got["tie"].value, 0) + 1
+        for name, item in got.items():
+            if name.startswith("buy "):
+                hardware[name[4:]] = hardware.get(name[4:], 0) + int(item.value)
+    lines += [f"{name}\t{n}\tclips" for name, n in sorted(rows.items())]
+    lines += [f"{name}\t{n}\tties" for name, n in sorted(ties.items())]
+    lines += [f"{name}\t{n}\t{'inserts' if 'HEATSET' in name else 'nuts' if 'nut' in name.lower() else 'screws'}"
+              for name, n in sorted(hardware.items())]
     if kept:
         lines.append("# not bought by the metre: " + "; ".join(kept))
     lines.append("# metres: each cut plus its A-620 band (a cut may come out that much long, never short); terminals "
@@ -252,7 +278,7 @@ def export_cables(result, part=None, out_dir=None, each: bool = False) -> dict:
     warnings = _warnings(result)
     folder = out / DIR
     files = []
-    for name, text in ((f"{root}.cuts.tsv", cut_list(root, records, chains, warnings)),
+    for name, text in ((f"{root}.cuts.tsv", cut_list(root, records, chains, warnings, _clips(result))),
                        (f"{root}.harness.yml", yaml_text(harness(root, records)) + "\n")):
         data = text.encode()
         _write(folder / name, data)
```

In `src/aicad/kernel/clip_checks.py`:

```diff
diff --git a/src/aicad/kernel/clip_checks.py b/src/aicad/kernel/clip_checks.py
index 07f40e6d..8575b97d 100644
--- a/src/aicad/kernel/clip_checks.py
+++ b/src/aicad/kernel/clip_checks.py
@@ -128,7 +128,11 @@ def _mount(node, holder, decl):
     process = process_of(clip.host, profile).value
     up = print_direction_of(clip.host, profile).value
     n_up = sum(a * b for a, b in zip(seat.n, up)) / (math.sqrt(sum(c * c for c in up)) or 1.0)
-    inputs = [Input("mount", plan.words, "derived", f"{s.family} on {process} ({clr.AICAD_MIDDLE.title})")]
+    # the cut list's to-buy block reads this record (W2 spec §9): the clip, its tie, its mount's screws and nuts
+    inputs = [Input("clip", clip.path, "declared", s.name), Input("row", s.name, *_row_source(s)),
+              Input("tie", "" if clip.tie is None else clip.tie.name, "declared" if clip.tie is None else "datasheet",
+                    "" if clip.tie is None else clip.tie.width.source.title),
+              Input("mount", plan.words, "derived", f"{s.family} on {process} ({clr.AICAD_MIDDLE.title})")]
     inputs += [Input(f"buy {item}", n, "derived", "its mount") for item, n in plan.buy]
     warn, lines = None, [f"{s.name} on {host}'s face: {plan.words}"]
     if s.family == "push":
@@ -203,6 +207,14 @@ def _mount(node, holder, decl):
     return PASS, "; ".join(lines), warn, tuple(inputs)
 
 
+def _row_source(spec) -> tuple:
+    """`(provenance, source)` of a clip's row: a catalogue row's maker, or your own's text, labelled given."""
+    if CLIPS.get(spec.name) is spec:
+        return "datasheet", (spec.hole[1] if spec.hole else spec.footprint[0] if spec.footprint else spec.width).source.title \
+            if spec.family != "tie_slot" else "aicad's own printed tie slot"
+    return "typical", spec.source or "your own clip (no source given)"
+
+
 def _face_extent(seat) -> tuple:
     """`(across, along)`: the seat's face's extent along v and u through the seat's origin (an edge's thickness and its
     straight length)."""
```

In `src/aicad/kernel/lint.py`:

```diff
diff --git a/src/aicad/kernel/lint.py b/src/aicad/kernel/lint.py
index 0fd1e1ed..eadc0902 100644
--- a/src/aicad/kernel/lint.py
+++ b/src/aicad/kernel/lint.py
@@ -222,6 +222,16 @@ def _is_clip_face(source, face) -> bool:
     return table is not None and any(is_clip(t) for t in table.get(FaceKey(face), ()))
 
 
+def _is_mount_roof(source, face) -> bool:
+    """Whether `face` is a clip's mount's (W2: `parts.clips.MountCut`, a printed tie slot's channel or a push mount's
+    pocket, each a short bridge by design), read from the body's face tags."""
+    from aicad.parts.clips import MountCut
+
+    table = getattr(source, "table", None)
+    return table is not None and any(isinstance(getattr(t, "feature", None), MountCut)
+                                     for t in table.get(FaceKey(face), ()))
+
+
 def _is_bridge_layer(source, a, b) -> bool:
     """Whether faces `a` and `b` bound a nut trap's sacrificial bridge (`kernel.holes.is_bridge_layer`, D1): one
     layer on purpose, drilled out after printing; read from the body's face tags."""
@@ -1174,6 +1184,8 @@ def _overhang(shape, part: Part, name, source, profile: Profile) -> list[Diagnos
                            plate=profile.layer_height.value):
         if _is_clip_face(source, found.face):
             continue  # M6a: a teardrop's clip is a short bridge (Decision 13)
+        if _is_mount_roof(source, found.face):
+            continue  # W2: a clip's mount's roof (a tie slot's channel, a push mount's pocket) is a short bridge
         measured = Quantity(found.angle, "angle")
         if found.width is None:
             what = f"(max {limit}; heuristic: ignores bridges/supports)"
```

In `examples/plotter/lib/axis.py`:

```diff
diff --git a/examples/plotter/lib/axis.py b/examples/plotter/lib/axis.py
index 24ebccce..0efe6d4f 100644
--- a/examples/plotter/lib/axis.py
+++ b/examples/plotter/lib/axis.py
@@ -22,7 +22,7 @@ from aicad import (M2, M3, M3_FLAT, M3_HEATSET, Angle, Assembly, Box, Cylinder,
 from aicad.cards import nema_motor
 from aicad.hole import clamp_pitch_offset
 from aicad.kits import mech
-from aicad.parts import HARWIN_254, LM8UU, Idler, LinearBearing, Nema, Pulley, Rod, Servo, ServoHorn, set_screw
+from aicad.parts import HARWIN_254, LM8UU, Clip, Idler, LinearBearing, Nema, Pulley, Rod, Servo, ServoHorn, set_screw
 
 MOTOR = nema_motor.face(17)
 PLANE = 57 * mm  # the belt's plane: the pulley 3mm up its shaft, its hub's grub screws clear of the motor bridge
@@ -523,35 +523,20 @@ class XEnd(RightEnd):
 
 
 class XFixedEnd(FixedEnd):
-    """The gantry's left block. W1: a clip on its back face (`clip_in`, 6.5mm in from its outer edge, 47.5mm under its
-    top) where the servo's cable from the carriage meets it: the free span X's stroke moves apart turns at R20
-    (CF9_3X014's k_moving) at every pose there, the carriage at its left end included (at z 90 or higher on the face
-    it can't, the junction too near). Its n points down the face, so the cable runs on down it toward the base: along
-    X, it would leave the 20mm face at its edge, turning down at R20."""
+    """The gantry's left block. W2: the servo cable's tie slot in its back face is the pen axis' (`clip_in`)."""
 
     geo = X_GEO
 
-    def build(self):
-        super().build()
-        self.clip_in_frame = Datum.frame(at=(-3.5 * mm, 37 * mm, -7.5 * mm), normal="-z")
-        self.port("clip_in", self.clip_in_frame)
-
 
 class XPostA(PostA):
     geo = X_GEO
 
 
 class XPostB(PostB):
-    """The gantry's inner post. W1: a clip on its toe's top behind the post (`clip_toe`, n -x), the servo's cable
-    laid on the toe from the left block's back face toward the gap between the two posts' toes, under the motor."""
+    """The gantry's inner post. W2: the servo cable's tie slot in its toe's top is the pen axis' (`clip_toe`)."""
 
     geo = X_GEO
 
-    def build(self):
-        super().build()
-        self.clip_toe_frame = Datum.frame(at=(-15.5 * mm, 37 * mm, -62.5 * mm), normal="-x")
-        self.port("clip_toe", self.clip_toe_frame)
-
 
 class XMount(IdlerMount):
     geo = X_GEO
@@ -599,10 +584,19 @@ class PenAxis(BeltAxis):
                                     stop=-self.raised())
         self.port("lift", self.swing)
         self.port("pen", self.follow)
-        # W1: the servo cable's junction and clips, for the machine's cables
+        # W1: the servo cable's junction and clips, for the machine's cables. W2: each clip a printed tie slot for an
+        # HT_T18R (2.9 x 1.5mm slots): in the left block's back face, 6.5mm in from its outer edge and 47.5mm under
+        # its top, where the cable from the carriage meets it (its span across X turns at R22 at every pose there),
+        # the cable on down the face; and in the inner post's toe behind the post, the cable laid along it toward the
+        # gap between the two posts' toes, under the motor. A push mount would stand its barbs in the base under the
+        # toe; an adhesive clip there would sit on a face printed up, not on the bed
         self.port("servo_join", self.carriage.servo_join)
-        self.port("clip_in", self.left_end.clip_in)
-        self.port("clip_toe", self.post_b.clip_toe)
+        self.clip_in = Clip("TIE_SLOT", on=self.left_end, face="+y", at=xyz(x=-3.5 * mm, z=-8.5 * mm), along="z",
+                            tie="HT_T18R")
+        self.clip_toe = Clip("TIE_SLOT", on=self.post_b, face="+z", at=xyz(x=-13.5 * mm, y=37 * mm), along="x",
+                             tie="HT_T18R")
+        self.port("clip_in", self.clip_in)
+        self.port("clip_toe", self.clip_toe)
 
     def raised(self) -> Length:
         """How far the horn's arm, at `up`, has raised the sleeve: its far top corner (12mm out, 2.1mm up) past the
```

In `examples/plotter/parts/plotter.py`:

```diff
diff --git a/examples/plotter/parts/plotter.py b/examples/plotter/parts/plotter.py
index ea1a06a3..78035f6d 100644
--- a/examples/plotter/parts/plotter.py
+++ b/examples/plotter/parts/plotter.py
@@ -51,8 +51,9 @@ idler's mount and its slider (a Slide the pull screw locks), the carriage; the g
 sleeve and the SG90, the bed's a deck under the paper bed. The base: four printed tiles. W1: the board's tray
 (`BoardTray`). Bought: two NEMA 17 and 20T pulleys, two 20T idlers, two GT2 6mm belts (cut 612 and 698mm), four 8mm
 rods, eight LM8UU, an SG90 and its horn, a pen, the hardboard bed, nine SJ5003 feet, M3 screws and inserts, an M3 nut
-in each tensioner and the seams' nuts; W1: an EiBotBoard and its cables, from `aicad export parts/plotter.py --format
-cables` (out/cables/plotter.cuts.tsv): 0.45m of CF9_3X014 (the servo's cable, cut 400mm +51/−0: its free spans 359.3mm
+in each tensioner and the seams' nuts, two HT_T18R ties (W2: through the servo cable's printed tie slots); W1: an
+EiBotBoard and its cables, from `aicad export parts/plotter.py --format
+cables` (out/cables/plotter.cuts.tsv): 0.45m of CF9_3X014 (the servo's cable, cut 400mm +51/−0: its free spans 356.3mm
 at their worst, x_travel 52.5mm with the sampling's 0.5mm, x 1.05 on its terminal and moving spans (W2: the span
 between its clips cut taut), and its two housings' 10mm each), five HARWIN_254
 housings (each cable end at a terminal or the junction), and the leads as they come, not cut: the two 17HS19 leads
@@ -74,9 +75,10 @@ X's lead from its motor's connector (y -68, z 80, n -y) down onto the board's ba
 motor's connector (turned to face -x: x -28, y -141, z 7.5) straight along the base into the board's +x edge; the
 servo's lead from its case's far end out through a slot in the pocket's back wall to the junction on the block's
 back face (y 18 at x_travel 0, n +y); the servo's cable from there, the free span across X, looping up behind the
-carriage and down to a clip on the left end block's back face (x -122, z 65, n down the face), down that face and
-over the inner post's toe (a clip on its top, z 10), through the 22mm gap between the posts' toes under X's motor
-and into the board's back edge.
+carriage and down to a tie slot in the left end block's back face (x -122, z 64, the cable on down the face; W2: two
+2.9 x 1.5mm slots and a 2mm bridge, printed in, for an HT_T18R), down that face and over the inner post's toe (a
+tie slot in its top, z 10, its bridge 3.3mm: the toe prints up, so its legs are pulled across their layers), through
+the 22mm gap between the posts' toes under X's motor and into the board's back edge.
 
 Loads. Each belt's tension (Gates' general 44.5N a span) pulls its motor's bridge and its idler's mount together;
 the rods, bearing on both, carry it between them, the towers' screws into the tiles hold them down, and the
@@ -85,7 +87,8 @@ the carriage) rides the Y carriage's four LM8UU on the rods, sliding joints that
 through the end blocks to the tiles and their feet. holds passes on both belt loops and on the bed's weight: the
 gantry's worst member at x0.56 of its allowable, the bed axis' x0.11, the weight's x0.024. The machine weighs 5.03kg
 (4.96kg before W1: the tray 44g, the board 13g, the servo's cable 5g; a stock lead's weight is unpublished, so it has
-no mass); it passes 201 checks (145 before W1: cables_ok's 48, the tray's and the board's screws).
+no mass); it passes 211 checks (145 before W1: cables_ok's 48, the tray's and the board's screws; W2: cables_ok's
+five on each of its two tie slots).
 
 Skills. building-mechanisms: bought-in (aicad.parts throughout; the pen, the bed's board and the horn's sizes are
 assumed, labelled); guide-rods (each axis' left end block presses its front rod, the rest slide; each LM8UU in a
@@ -102,7 +105,9 @@ against belt_ok's need under 8mm); drive-sizing (mech.drives and mech.sag in eac
 (mech.Swing on the horn, mech.Follower on the sleeve: 0 to 30deg lifts the pen 4.82mm; mech.lifts passes); cables
 (both motors' stock leads straight to the board, each reaching with a coil to stow; the SG90's own lead to a junction
 on the carriage, which it never leaves, so it never flexes; from there the chain-rated CF9_3X014 across X, the one
-span that moves, at R22, its 71.6mm of slack named, clipped down the left end block and the inner post's toe; every end
+span that moves, at R22, its 71.6mm of slack named, tied down the left end block and the inner post's toe in printed
+tie slots (W2: a push mount's barbs would stand in the base under the toe; an adhesive clip there would sit on a face
+printed up); every end
 at a terminal port; cables_ok(self, by=[x.travel, y.travel]) passes, the pen lift moving no end; the cut list
 exported).
 designing-for-fdm: each part's docstring names the face on the bed; the tiles print flat, the odd two upside down
```

In `examples/router/lib/router_parts.py`:

```diff
diff --git a/examples/router/lib/router_parts.py b/examples/router/lib/router_parts.py
index a3e77ac2..5205442f 100644
--- a/examples/router/lib/router_parts.py
+++ b/examples/router/lib/router_parts.py
@@ -159,32 +159,27 @@ class ChainRiser(Part):
 
 class CableMast(Part):
     """W1: a 6061 post up X's plate's back face beside Z's motor (two M4 into the plate, their heads toward the
-    beam) and a shelf over the motor, the spindle cable's clip under the shelf straight over the spindle (its span
-    rises and falls with Z, a straight line: 79.8mm of slack; W2: 2mm further from the chain than W1 put it, so its span
-    on into the chain turns at R49.5, k·d + d/2). In X's frame, placed at the plate's place."""
+    beam) and a shelf over the motor, 112mm deep, the spindle cable's clip under it straight over the spindle (W2: an
+    HT_MB4A screwed into its underside, XStage's `sp_clip`; its span rises and falls with Z, a straight line). In X's
+    frame, placed at the plate's place."""
 
     process = "cnc"
     material = "aluminium_6061"
 
     def build(self):
-        self.post = Box(15 * mm, 165 * mm, 12 * mm).at(MAST_X, 175 * mm, 1 * mm)  # X's y 92.5 to 257.5
-        self.shelf = Box(75 * mm, 8 * mm, 98 * mm).at(22.5 * mm, 256.5 * mm, 1 * mm)
+        self.post = Box(15 * mm, 182.5 * mm, 12 * mm).at(MAST_X, 183.75 * mm, 1 * mm)  # X's y 92.5 to 275
+        # W2: 14.5mm higher and 40mm further along -x than W1's, its clip 40mm off the spindle's axis: the cable turns
+        # its R49.5 up from the spindle into the clip's 28mm straight and on to the chain at every Z
+        self.shelf = Box(115 * mm, 8 * mm, 112 * mm).at(2.5 * mm, 271 * mm, 1 * mm)
         self.back = Datum.frame(at=(0 * mm, 0 * mm, 1 * mm), normal="-z")
         self.screws = Holes(hole.clearance(M4), at=[xyz(x=MAST_X, y=y) for y in BACK_TAPS]).through(self.back)
-        self.clip_frame = Datum.frame(at=(0 * mm, 247.5 * mm, 91 * mm), normal="-z")
-        self.port("clip", self.clip_frame)
-
-
-UPRIGHT_CLIPS = {"sp_top": (4.5 * mm, 205 * mm), "z_top": (3.5 * mm, 245 * mm)}  # each cable's radius and its y on
-# the upright's inner face: behind the beam (its back face at y 187: X_Y + the stage's DEPTH), 40mm apart
 
 
 class Upright(Part):
     """The left gantry upright, a 15 x 160 plate as tall as the beam's top (stock 15mm plate, one setup and a flip):
     four M5 counterbored from its outside into the beam's end, four M5 taps on its outside for the two foot brackets.
-    Its outer face at x = `x`; the beam's axis `axis_z` over the base. W1 Task 9b: a clip for each chain cable on its
-    inner face behind the beam (`UPRIGHT_CLIPS`: the cable's centre its radius off the face, n down the face: the
-    cable comes off the beam's top and drops down the face to the base)."""
+    Its outer face at x = `x`; the beam's axis `axis_z` over the base. W2: the chain cables' clip on its inner face
+    behind the beam is the router's (`drop`, an HT_MB4A screwed into it)."""
 
     process = "cnc"
     material = "aluminium_6061"
@@ -202,10 +197,6 @@ class Upright(Part):
             setattr(self, f"bracket_taps_{tag}", Holes(hole.tapped(M5), 12 * mm,
                                                       at=[xyz(y=y + 12 * mm, z=24 * mm), xyz(y=y - 12 * mm, z=24 * mm)]
                                                       ).through(self.face))
-        for name, (r, y) in UPRIGHT_CLIPS.items():
-            setattr(self, f"{name}_frame", Datum.frame(at=(self.x + 15 * mm + r, y, self.height - 42.5 * mm),
-                                                       normal="-z"))
-            self.port(name, getattr(self, f"{name}_frame"))
 
 
 class FootBracket(Part):
```

In `examples/router/parts/router.py`:

```diff
diff --git a/examples/router/parts/router.py b/examples/router/parts/router.py
index a5515bac..a78f152d 100644
--- a/examples/router/parts/router.py
+++ b/examples/router/parts/router.py
@@ -5,7 +5,8 @@ Z's travel, cutter and spindle). The plates are machined 6061 (`process = "cnc"`
 Misumi 25mm slit couplers, NEMA 23 motors (StepperOnline 23HS22-2804S) on 48V drivers, a 52mm 500W DC spindle with
 its ERM11 collet and a Carbide 3D #201 (1/4in, three flutes), an MDF spoilboard, an igus series 08 drag chain on X,
 five Newport rated feet. W1: its seven cables, declared and cut to length: Z's motor and the spindle through X's chain,
-X's and Y's motors along the frame, all to the controller's board.
+X's and Y's motors along the frame, all to the controller's board. W2: held by seven catalogue clips with their mounts
+cut (six HT_MB4A screwed into tapped M3, one adhesive HT_MB3A), the chain cables sharing two of them as a bundle.
 
     aicad build parts/router.py                    about 45s cold, a second cached (aicad build lib/stage.py: one axis)
     aicad build parts/router.py -o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm      the axes moved (±150, ±150, ±40)
@@ -37,7 +38,7 @@ The axes as one class placed three times (chosen: one design, checked once in it
 exported) or three copies. (5) Z held when unpowered by a counterbalance (chosen: a 35N gas strut, bought, not
 modelled) or a braked motor (the PKP268D28M-L: its 2.26N·m stalled on a 1204 pushes 3.2kN into a BK10 rated 3.1kN,
 and drives warns stall-thrust). (6) The spindle's cable across Z: a free span from the spindle's top to a clip on a
-mast over it, then X's chain (chosen: the span only lengthens and shortens with Z, 79.8mm of slack at its shortest) or a
+mast over it, then X's chain (chosen: the span only lengthens and shortens with Z, 76.2mm of slack at its shortest) or a
 chain of its own (no room near Z for an R48 chain's 115mm bend: W1 Decision 29). (7) Each motor turned on its shaft
 (its square of screws allows any quarter turn) so its lead leaves toward its junction: Z's half round (toward the
 riser behind the chain's moving bracket), X's a quarter (toward the front, down the right upright's front face), Y's
@@ -46,17 +47,19 @@ half round (toward -x, behind its motor plate); as built each lead left away fro
 Pieces. Per axis (lib/stage.py): the bed (a floor and two ribs, the screw's trench between them), the moving plate with
 its nut's boss, the motor's plate. Y's plate is the table (340 x 340, an M6 grid) under the spoilboard; X's bed is the
 gantry's beam and its motor plate the right upright; Z's plate carries the spindle's cradle and two caps. The router's
-own: the base (585 x 534 x 12), the left upright, four foot brackets, the controller's printed tray and its board;
+own: the base (585 x 544 x 12), the left upright, four foot brackets, the controller's printed tray and its board;
 W1: the chain's riser (a 6061 L, 124g: a shelf under the chain's moving bracket on a leg down X's plate's back face,
-two M4, a pad for Z's junction) and the cable mast (6061, 235g: a post up the plate's back face, two M4, a shelf over
-Z's motor with the spindle cable's clip under it). Bought: 3 SFU1204 (cut 428, 410 and 198mm) and their nuts, 3 BK10
+two M4, a pad for Z's junction) and the cable mast (6061, 362g: a post up the plate's back face, two M4, a shelf over
+Z's motor with the spindle cable's clip under it, W2's: 40mm off the spindle's axis, so the cable turns its R49.5 up
+into the clip at every Z). Bought: 3 SFU1204 (cut 428, 410 and 198mm) and their nuts, 3 BK10
 and 3 BF10, 3 slit couplers 6.35 to 8mm, 3 23HS22-2804S, 6 MGN12 rails (2 x 500, 2 x 450, 2 x 240) and 12 MGN12H, the
 DC52 spindle and a #201, an igus 08.30.048 chain (18 links, 360mm) and its two mounting brackets (bought, not
 modelled: on the riser's shelf and the beam), 5 Newport M-SA2-FT-70, a 35N gas strut, M3 to M6 screws, M3 heat-set
-inserts. The cables (export's cut list, each cut plus its A-620 band, never short): the spindle's CF10_4G15C cut
-1580mm (+102), Z's CF10_4X05C 1280mm, X's CF9_4X05 1060mm and Y's 420mm (+51 each), the three motors' leads as they
-come (300mm; 172.8, 171.2 and 123.6mm used, the path and its housing's 10mm, the rest a coil to stow); to buy 1.68m of
-CF10_4G15C, 1.33m of CF10_4X05C and 1.58m of CF9_4X05, 6 JST_XH housings (a pair at each junction), 12 FERRULE_05
+inserts; W2: 6 HT_MB4A and 1 HT_MB3A cable tie mounts, 6 HT_T50R and 1 HT_T18R ties, 6 M3 screws for the mounts (the
+cut list's to-buy block). The cables (export's cut list, each cut plus its A-620 band, never short): the spindle's CF10_4G15C cut
+1630mm (+102), Z's CF10_4X05C 1260mm, X's CF9_4X05 1040mm and Y's 430mm (+51 each), the three motors' leads as they
+come (300mm; 172.8, 171.2 and 123.6mm used, the path and its housing's 10mm, the rest a coil to stow); to buy 1.73m of
+CF10_4G15C, 1.31m of CF10_4X05C and 1.57m of CF9_4X05, 6 JST_XH housings (a pair at each junction), 12 FERRULE_05
 and 4 FERRULE_15.
 
 Layout (mm; the base's top at z 0, the axes built mid-travel, the spindle's axis on x 0, y 0). The Y bed's floor on
@@ -64,18 +67,19 @@ the base, its travel along +y; the table's top at z 78, the spoilboard's at 90.
 between the left upright (x -250 to -235) and the right (X's motor plate, 229.7 to 244.7), its rails' plane at y 134
 facing -y, their centre at z 272.5; Z's bed on X's plate, its travel along +z. The cutter's tip is at z 129, from 89
 (1mm into the spoilboard) to 169 over Z's travel; Z's bed ends at z 152.5, so work up to about 60mm thick passes
-under it. The machine is 596 x 580 x 570mm on its feet (Y's motor stands 46mm past the base at the back, the cable
-mast's shelf is its top) and 49.1kg. X's drag chain lies on the beam's top, its fixed end at mid-stroke, drawn whole
+under it. The machine is 596 x 590 x 585mm on its feet (Y's motor stands 46mm past the base at the back, the cable
+mast's shelf is its top) and 49.5kg. X's drag chain lies on the beam's top, its fixed end at mid-stroke, drawn whole
 (its lower run on the beam, its bend, its upper run back to its moving bracket on the riser, 33.5mm over X's plate).
-The cables (each clip a frame port its radius off the face it is tied to, n along it): Z's lead from its motor's side
-over to the junction on the riser's pad, 60mm behind the moving bracket, Z's cable straight on into the chain on its
-slot; the spindle's straight up from its top to the clip under the mast's shelf, back down into the chain. Both leave
-the fixed bracket along the beam's top, over its back edge, down the left upright's inner face behind the beam
-(clips at z 300, y 205 and 245), onto the base (clips at its foot) and along it to the board's back edge. Y's lead
-leaves its motor toward -x to a junction on the base behind the motor plate, its cable along the base's back edge
-and forward beside the chain cables to the board's back edge; X's lead leaves its motor toward the front to a
-junction on the right upright's front face, its cable down that face, along the base's right side and front edge,
-in front of Y's bed, and back up to the board's front edge. Every cable lies on the base where it runs along it.
+The cables (W2: each clip a catalogue clip, the cable at its axis: H + D/2 over its face, straight across it): Z's lead
+from its motor's side over to the junction on the riser's pad, 60mm behind the moving bracket, Z's cable straight on
+into the chain on its slot; the spindle's up from its top to its HT_MB4A under the mast's shelf, back down into the
+chain. Both leave the fixed bracket along the beam's top, over its back edge, down the left upright's inner face
+behind the beam into one HT_MB4A (`drop`, at z 300, y 225), onto the base into another (`foot`), as a 16mm bundle
+(Glenair) between them, and apart to the board's back edge. Y's lead leaves its motor toward -x to a junction on the
+base behind the motor plate, its cable along the base's back edge on an adhesive HT_MB3A and on into the chain cables'
+foot clip, then to the board's back edge; X's lead leaves its motor toward the front to a junction on the right
+upright's front face, its cable down that face onto HT_MB4As along the base's right side and front edge (the base 10mm
+wider at the front for them), in front of Y's bed, and back up to the board's front edge.
 
 The cutter and the floors. Z's cradle sits for the cutter chosen (`end_mill`, C3D_201 here): the cutter's stickout in
 the ERM11 less the #201's 45.5mm moves the cradle along Z's plate (lib/router_parts.py's `cradle_x`), so a #102
@@ -84,7 +88,7 @@ spoilboard at Z's low end as the #201 does. Y's and Z's beds bolt down with M5x1
 into the base's taps or X's plate's, and the same screw takes a 6mm T-nut in a 20-series slot (5.8mm of thread) if a
 copy stands its beds on extrusions.
 
-What it passes (250 checks; one warning, chain-separator, allowed). turns over the three axes, each pair along each
+What it passes (285 checks; one warning, chain-separator, allowed). turns over the three axes, each pair along each
 slide in turn, the cutter allowed 2mm into the spoilboard (closest: X's plate to its bed 2mm, Y's table over its
 motor 1.8mm; the cutter goes 1mm into the board), X's drag chain re-solved at every step, its lower run resting on the
 beam (its tray) and the riser holding its moving bracket (its mount: each proved clear of the chain's whole sweep
@@ -97,13 +101,16 @@ the thrust (a stalled 1.2N·m motor pushes 1.72kN into a BK10 rated 3.1kN, x1.8;
 the holding (Z's 34.9N weight, the strut's 35N within the guides' 2.4N friction of it: 32.5 to 37.2N holds it).
 screw_fits and reach on every bought part's screws (rails, carriages, nuts, BK10s, BF10s, motors, the couplers'
 clamp screws, the board) and the router's own (the riser's and the mast's M4 among them). The NEMA 23 card on each
-motor plate. feet_ok: 9.18 to 10.3kg on each of five feet, within their 8 to 12kg, three under the gantry at the back
+motor plate. feet_ok: 9.3 to 10.3kg on each of five feet, within their 8 to 12kg, three under the gantry at the back
 where the centre of mass is (64mm behind the middle): six would carry 6 to 10kg each, under the window. cables_ok over
-the three axes, twelve rules on each of the seven cables and six on the chain: every stop on its part (each clip
-its cable's radius off its face, the mast's 0.5mm more; each junction 2.75 to 5.15mm off its face; each terminal
-2mm off the board, jointed to its tray) and every still span clear of the still frame; the spindle's span over Z
-at k_moving (R49.5: k·d + d/2), 79.8mm of slack at its shortest (-o z_pos=40mm), its longest at -o z_pos=-40mm; every
-other span at k_fixed (R30.25 to R42), nothing moving its ends apart; each lead reaches (172.8, 171.2 and 123.6mm of its
+the three axes, twelve rules on each of the seven cables, six on the chain and W2's five on each of the seven clips:
+every stop on its part (each clip on its face by construction, the cable at its axis; each junction 2.75 to 5.15mm off
+its face; each terminal 2mm off the board, jointed to its tray) and every still span clear of the still frame; the
+spindle's span over Z at k_moving (R49.5: k·d + d/2), 76.2mm of slack at its shortest (-o z_pos=40mm), its longest at
+-o z_pos=-40mm; every other span at k_fixed (R30.25 to R42, the chain cables' shared span R53: 5·9 + 16/2), nothing
+moving its ends apart, the slack on the terminal and moving spans alone; each clip fits its bundle (16mm in the two
+the chain cables share, on HT_T50R ties), each MB4A tapped M3 6mm deep (2·d), the MB3A's few grams within the 63g
+3M's rule gives its 19mm base; each lead reaches (172.8, 171.2 and 123.6mm of its
 300mm); 2.8A
 through each junction's JST_XH (rated 3A), the spindle's 10.4A on unrated ferrules (not checked); the chain bends at
 R48 over the spindle cable's R45, | CF10_4G15C | sep | CF10_4X05C | across it, 23% full.
@@ -126,8 +133,9 @@ the carriages' and the supports' at the stroke's ends, the riser's and the mast'
 nut-traps (none: every screw goes into a tapped hole or a heat-set insert); load-path (feet_ok on rated feet; holds
 is R2's, with the tip's deflection); belt (none: ball screws); drive-sizing (drives on each axis at its stated cut
 and 48V, Z held by its 35N strut); pen-lift (none); cables (the motors' stock leads to JST_XH junctions by them, Z's
-on the chain's riser; the chain cables through X's chain on R48, their layout and separator its rules'; the clips on
-the left upright's inner face and on the base, each on the face it is tied to; cables_ok(self, by=[x, y, z])
+on the chain's riser; the chain cables through X's chain on R48, their layout and separator its rules'; catalogue
+clips, HT_MB4A screwed into tapped M3 and one adhesive HT_MB3A, the chain cables sharing two and Y's joining them at
+the base's foot clip; cables_ok(self, by=[x, y, z])
 passing; the cut list and harness exported).
 
 Not checked (R2): the tip's deflection under the cut (the cutter, the carriages, the screw and the frame in series);
@@ -137,7 +145,7 @@ has no hole for screw_fits).
 from aicad import *
 from aicad import hole
 from aicad.kits import mech
-from aicad.parts import C3D_201, JST_XH, Board, Cable, DragChain, EndMill, EndMillSpec, Foot, Spindle, cables_ok
+from aicad.parts import C3D_201, JST_XH, Board, Cable, Clip, DragChain, EndMill, EndMillSpec, Foot, Spindle, cables_ok
 
 from lib.router_parts import (BORE_Z, BRACKET_Y, CAP_X, CHAIN, CHAIN_SPEC, COLLET, CONTROLLER, RISER_TAPS_Y, SPOIL_T,
                               CableMast, ChainRiser, ClampCap, ControllerTray, FootBracket, Spoilboard, Table, Upright,
@@ -155,25 +163,14 @@ UP_R = 150 * mm + BK_SETBACK + MOTOR_FACE   # the right upright's outer face: X'
 CHAIN_Y = 60 * mm                  # the chain's lower run on the beam's top, its tray (X frame: the rib's face, y 60)
 CHAIN_Z = -26.5 * mm               # across the beam's 53mm top, in its middle
 BASE_X0, BASE_X1 = -295 * mm, 290 * mm
-BASE_Y0, BASE_Y1 = -262 * mm, 272 * mm
+BASE_Y0, BASE_Y1 = -272 * mm, 272 * mm  # W2: 10mm more at the front, for X's clips
 FEET = [(-270 * mm, -240 * mm), (266 * mm, -240 * mm), (-270 * mm, 250 * mm), (0 * mm, 250 * mm), (266 * mm, 250 * mm)]
 Y_MOUNTS = (120 * mm, 215 * mm)    # the Y bed's floor screws into the base, along the Y travel, ±60 across
 TRAY_AT = (-235 * mm, -100 * mm)
-# W1 Task 9b: the base's clips, where each chain cable comes off the left upright's inner face (UP_L + 15) onto the
-# base: the spindle's straight on toward its terminal, Z's moved 9.5mm in to lie beside it
 X_JOIN = (3.5 * mm, 150 * mm)  # X's junction on the right upright's front face: in from its outer edge, its height
 CF9_R = 2.75 * mm                  # a CF9_4X05's radius: its centre over the base where it lies on it
-FRONT_RUN = BASE_Y0 + 6 * mm       # X's cable along the base's front edge, between it and Y's bed's front end (y -250)
+FRONT_RUN = BASE_Y0 + 16 * mm      # X's cable along the base's front edge, between it and Y's bed's front end (y -250)
 BACK_RUN = BASE_Y1 - 5 * mm        # Y's along its back edge, behind Y's motor plate (y 262.2), under Y's motor (z 7.8)
-BASE_CLIPS = {"sp_low": ((UP_L + 15 * mm + 4.5 * mm, 150 * mm, 4.5 * mm), "-y"),
-              "z_low": ((UP_L + 28 * mm, 195 * mm, 3.5 * mm), "-y"),  # 9.5mm in, beside the spindle's
-              # W1 Step 7: X's extension down the right upright's front face, along the base's right side and its
-              # front edge (each turn at a clip R27.5 before it); Y's along its back edge and forward beside the
-              # chain cables
-              "x_drop": ((UP_R - X_JOIN[0], 60 * mm, CF9_R), "-y"),
-              "x_corner": ((UP_R - X_JOIN[0], FRONT_RUN + 27.5 * mm, CF9_R), "-y"),
-              "x_left": ((-180 * mm, FRONT_RUN, CF9_R), "-x"),
-              "y_back": ((-185 * mm, BACK_RUN, CF9_R), "-x"), "y_left": ((UP_L + 37 * mm, 200 * mm, CF9_R), "-y")}
 # W1 Step 7: the junction where Y's stock lead meets its extension, on the base (a JST_XH housing on it)
 BASE_JOINS = {"y_join": ((-130 * mm, BACK_RUN, CF9_R), "-x")}
 
@@ -319,6 +316,8 @@ class XStage(Stage):
         self.riser = ChainRiser(plate_v=CHAIN_Z - CARRIAGE_TOP, screw_w=RISER_TAPS_Y - CHAIN_Y - port_up)
         joint(self.chain.moving, self.riser.seat)
         self.mast = CableMast().at(self.pos, 0 * mm, 0 * mm)
+        # W2: the spindle cable's clip under the mast's shelf, straight over the spindle (screwed into the 8mm shelf)
+        self.sp_clip = Clip("HT_MB4A", on=self.mast, face="-y", at=xyz(x=-40 * mm, z=84 * mm), along="z", fix="screw")
 
     def extra_carried(self):
         return [self.z, self.riser, self.mast]
@@ -334,6 +333,7 @@ class XStage(Stage):
         self.port("chain", self.chain)
         self.port("riser", self.riser)
         self.port("mast", self.mast)
+        self.port("sp_clip", self.sp_clip)  # W2: the root's spindle cable passes it
         self.port("z_motor", self.z.motor)  # W1: its lead is a cable's end at the root (A1: exported level by level)
 
     def extra_checks(self):
@@ -357,7 +357,7 @@ class RightUpright(MotorPlate):
 
 
 class Base(Part):
-    """The base plate, 585 x 534 x 12 6061 (the biggest piece sent out): the Y bed's eight M5 taps, the foot brackets'
+    """The base plate, 585 x 544 x 12 6061 (the biggest piece sent out): the Y bed's eight M5 taps, the foot brackets'
     eight, the controller tray's four M4, and an M6 tap under each foot's stud."""
 
     process = "cnc"
@@ -381,11 +381,6 @@ class Base(Part):
                                ).through(self.top)
         self.under = Datum.frame(at=(0 * mm, 0 * mm, -12 * mm), normal="-z")
         self.foot_taps = Holes(hole.tapped(M6), 10 * mm, at=[xyz(x=x, y=y) for x, y in FEET]).through(self.under)
-        # W1 Task 9b: a clip for each cable where it comes off the left upright's inner face onto the base (its
-        # centre its radius over the base, n along the run toward the tray)
-        for name, (at, n) in BASE_CLIPS.items():
-            setattr(self, f"{name}_frame", Datum.frame(at=at, normal=n))
-            self.port(name, getattr(self, f"{name}_frame"))
         for name, (at, n) in BASE_JOINS.items():
             setattr(self, f"{name}_frame", Datum.frame(at=at, normal=n))
             self.port(name, getattr(self, f"{name}_frame"), hardware=JST_XH)
@@ -414,19 +409,33 @@ class Router(Assembly):
         # up to the mast's clip, through the chain (the DC52 draws about 10.4A: 500W in at 48V, derived); both off the
         # beam's top behind it, clipped down the left upright's inner face and on the base to the board's back edge
         self.z_lead = Cable("LEAD_23HS22", ends=(self.x.z_motor.lead, self.x.riser.z_join))
+        # W2: Z's and the spindle's cables share two HT_MB4A, down the left upright's inner face and on the base at
+        # its foot: a 16mm bundle (9 + 7mm, Glenair) on HT_T50R ties, their shared spans at R53
+        self.drop = Clip("HT_MB4A", on=self.left, face="+x", at=xyz(y=225 * mm, z=300 * mm), along="z", fix="screw")
+        self.foot = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=UP_L + 30 * mm, y=140 * mm), along="y",
+                         fix="screw")
         self.z_cable = Cable("CF10_4X05C", ends=(self.x.riser.z_join, self.tray.z_motor),
-                             via=[self.x.chain, self.left.z_top, self.base.z_low])
+                             via=[self.x.chain, self.drop, self.foot])
         self.sp_cable = Cable("CF10_4G15C", ends=(self.x.spindle.lead, self.tray.spindle), current=10.4 * A,
-                              via=[self.x.mast.clip, self.x.chain, self.left.sp_top, self.base.sp_low])
+                              via=[self.x.sp_clip, self.x.chain, self.drop, self.foot])
         # W1 Step 7: X's and Y's motors' stock leads to junctions by them, CF9_4X05 extensions on to the board: X's
         # from the right upright's front face along the base's right side and front edge to the board's front edge,
         # Y's along the base's back edge behind its motor plate and forward beside the chain cables
         self.x_lead = Cable("LEAD_23HS22", ends=(self.x.motor.lead, self.x.mplate.x_join))
+        # W2: X's extension on three HT_MB4A screwed to the base (its right side, its front corner, its front edge),
+        # Y's on an adhesive HT_MB3A along the back edge (its 36 g/m: a few grams a span, of the 63g 3M's rule gives a
+        # 19mm base), then into the chain cables' foot clip with them
+        self.x_drop = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=UP_R - X_JOIN[0], y=20 * mm), along="y",
+                           fix="screw")
+        self.x_corner = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=UP_R - X_JOIN[0], y=FRONT_RUN + 45 * mm),
+                             along="y", fix="screw")
+        self.x_left = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-180 * mm, y=FRONT_RUN), along="x",
+                           fix="screw")
         self.x_cable = Cable("CF9_4X05", ends=(self.x.mplate.x_join, self.tray.x_motor),
-                             via=[self.base.x_drop, self.base.x_corner, self.base.x_left])
+                             via=[self.x_drop, self.x_corner, self.x_left])
         self.y_lead = Cable("LEAD_23HS22", ends=(self.y.motor.lead, self.base.y_join))
-        self.y_cable = Cable("CF9_4X05", ends=(self.base.y_join, self.tray.y_motor),
-                             via=[self.base.y_back, self.base.y_left])
+        self.y_back = Clip("HT_MB3A", on=self.base, face="+z", at=xyz(x=-175 * mm, y=BACK_RUN - 4.5 * mm), along="x")
+        self.y_cable = Cable("CF9_4X05", ends=(self.base.y_join, self.tray.y_motor), via=[self.y_back, self.foot])
         self.allow("chain-separator", reason="igus series 08's separators are unpublished; this chain's 12mm bound "
                    "holds any of them")
 
```


- [ ] **Step 4: Run them and the run-also list.** `uv run pytest tests/test_fuzz_w2_buy.py tests/mech/test_w2_clip.py tests/mech/test_w2_clip_rules.py tests/mech/test_w2_mount_cut.py tests/test_w1_export.py tests/kernel/test_m2d_lints.py -q -p no:randomly`, then `uv run pytest tests/test_router.py tests/test_plotter.py -q -p no:randomly`. Expected: all pass; `uv run aicad build parts/router.py --brief` in `examples/router` reports its checks passing with the one allowed warning.

- [ ] **Step 5: Commit.** `W2 Task 7: the showcases: the router's catalogue clips (the chain cables sharing them, Y's joining the foot) and the plotter's printed tie slots; the cut list's clips, ties and screws and each cable's clip marks`.

---

### Task 8: Spans and proposals (model: most capable)

Spec §7's span rules and §8 (the user's answers 1 and 3), two more `CableRule`s per cable, measured in `kernel.span_checks`:
- **`span`**: each still span at most its IET row (`clip_rules.IET_ROWS`: up to 9mm 250mm horizontal and 400mm vertical, 15mm 300/400, 20mm 350/450, 40mm 400/550) for its smallest member's d and its orientation (Decision 22), capped at FAA's 610mm (`SPAN_CAP`); `Cable(..., span=)` states another limit, refused past 610mm (Decision 27). A span over its limit fails with its proposal; a bundle span over FAA's 305mm warns `cable-bundle-ties`; a moving span over ALLPCB's 300mm warns `cable-moving-span`, one ending at a bare port `cable-unfixed`.
- **`lead_in`**: a cable's first clip at least NASA's distance from its terminal (25mm for a bundle under 12.7mm, 51 under 25.4, else 76: `LEAD_IN`); nearer warns `cable-lead-in`.
- **Proposals** (`propose`): a span too long is split into the fewest pieces within its limit (`proposal_count`, `split_at`); at each split point aicad looks for a face under the span within the clip's axis height and 2mm (`_face_under`, on the assembly's own parts first, an up-facing face first, Decision 24), picks the row (Decision 25), and offers it only once checked (Decision 23: `_check_offers`, `_pieces_clear`), as lines to paste (`_fix_text`): "fix: add a clip on base's +z face: self.sp_c1 = Clip(...), then self.sp_c1 in sp's via after self.base.j (checked: its mount, the spans it makes, clear)."
- **The router takes them** (Measured 6): the chain cables' run from the chain's fixed end had no face under its middle, so `beam_clip` (an `HT_MB4A` on X's bed's `+y` face at x −100, exported) and the drop 15mm higher (z 285, y 205); X's front run pasted as offered (`x_cable_c1` at (46.2, −255.6)). The docstring keeps the before and after (spec §11). The plotter's spans pass as built.
- **The check cache** (Measured 8): `tests/mech/test_w2_check_cache.py` pins that every clip and cable check is keyed and re-runs when anything it reads changes.

**Files:**
- Create: `src/aicad/kernel/span_checks.py`.
- Modify: `src/aicad/parts/clip_rules.py` (the span sources and table, `span_limit`, `lead_in`, `proposal_count`, `split_at`), `src/aicad/parts/cables.py` (`Cable(span=)`), `src/aicad/parts/cable_checks.py` (`RULES` + "span", "lead_in"; `CableRule.down`), `src/aicad/kernel/cable_checks.py` (the dispatch), `examples/router/parts/router.py`, `examples/plotter/parts/plotter.py` (docstrings: 309 and 219 checks).
- Create (tests): `tests/mech/test_w2_spans.py`, `tests/parts/test_w2_spans_units.py`, `tests/parts/test_fuzz_w2_spans.py`, `tests/mech/test_fuzz_w2_spans.py`, `tests/mech/test_w2_check_cache.py`.
- Edit (W2 Task 8: two rules more a cable): `tests/mech/test_w1_chain_rules.py` (14 rules a cable), `tests/mech/test_w1_span_seats.py` (its rigs' 450mm spans test seats, not spacing: `span=500*mm` stated), `tests/test_router.py` (fourteen rules a cable; nine clips: span's two proposals taken), `tests/test_w1_discovery.py` (the worked axis's 34 `cables_ok` lines).
- Run also: `tests/mech/test_w2_clip.py`, `tests/mech/test_w2_clip_rules.py`, `tests/mech/test_w2_bundle.py`, `tests/test_check_cache.py`, `tests/test_plotter.py`.

**Interfaces:**
- *Consumes:* Tasks 3 to 7.
- *Produces:* `span`, `lead_in`, `propose`, `Cable(span=)`; the router's final layout. Task 9's help quotes a proposal word for word.

The check-cache test (written after master's check cache landed, Measured 8):

Create `tests/mech/test_w2_check_cache.py`:

```python
"""W2 and the check cache (master's per-check cache, merged into W2 while planning): a clip's checks and its cables'
are keyed on everything they read, so a rebuild never replays a stale clip check. A plate with a screwed HT_MB4A and
a cable through it, on disk, is built, edited and built again with one cache; each edit a clip rule reads (the
host's wall under the clip, the clip's place, its row, the profile's printed-hole allowance) re-runs the cable's and
the clip's checks, and every cached result equals an uncached build's."""
import pytest

from aicad.cache import BuildCache
from aicad.project import build_file

RUN = """\
from aicad import Assembly, Box, Datum, Part, mm, xyz
from aicad.parts import FERRULE_15, JST_XH, Cable, Clip, cables_ok

AXIS = {h} + 4.5


class Base(Part):
    process = "{process}"
    material = "{material}"

    def build(self):
        self.body = Box(500 * mm, 120 * mm, {t} * mm).at(0 * mm, 0 * mm, -{t} * mm)
        self.post = Box(10 * mm, 30 * mm, 30 * mm).at(205 * mm, 0 * mm, 0 * mm)
        self.block = Box(10 * mm, 30 * mm, 30 * mm).at(-205 * mm, 0 * mm, 0 * mm)
        self.j_frame = Datum.frame(at=(195 * mm, 0 * mm, AXIS * mm), normal="-x")
        self.port("j", self.j_frame, hardware=JST_XH)
        self.t_frame = Datum.frame(at=(-195 * mm, 0 * mm, AXIS * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_15)


class Run(Assembly):
    def build(self):
        self.base = Base()
        self.mid = Clip("{row}", on=self.base, face="+z", at=xyz(x={x} * mm, y=0 * mm), along="x", fix={fix})
        self.sp = Cable("CF10_4G15C", ends=(self.base.j, self.base.t), via=[self.mid])

    def checks(self):
        yield from cables_ok(self, by=[])


__main_part__ = Run
"""

START = {"process": "cnc", "material": "aluminium_6061", "t": 12, "row": "HT_MB4A", "h": 4.7, "x": 0, "fix": '"screw"',
         "allowance": 0.2}


def _write(root, state):
    (root / "parts").mkdir(parents=True, exist_ok=True)
    (root / "parts" / "run.py").write_text(RUN.format(**state))
    (root / "project.toml").write_text(f'[project]\nprocess = "fdm"\n\n[fits]\nhole = "{state["allowance"]}mm"\n')


def _results(result):
    return [[c.name, c.status, c.message, c.warns, [[i.name, repr(i.value)] for i in c.inputs]] for c in result.checks]


@pytest.fixture
def run(tmp_path):
    root, cache = tmp_path / "run", BuildCache(None)
    _write(root, START)
    first = build_file("parts/run.py", root=root, cache=cache)
    assert all(c.passed for c in first.checks), [(c.name, c.message) for c in first.checks if not c.passed]
    state = dict(START)

    def edit(**changes):
        state.update(changes)
        _write(root, state)
        cached, fresh = build_file("parts/run.py", root=root, cache=cache), build_file("parts/run.py", root=root)
        assert _results(cached) == _results(fresh)
        return cached

    return edit


def _measured(result) -> set:
    stats = result.check_cache
    return set() if stats is None else set(stats["misses"])


def test_the_clip_and_cable_checks_are_keyed(run):
    result = run(x=10)  # the whole verdicts miss: each check looked up on its own
    stats = result.check_cache
    assert stats["uncached"] == [], stats["uncached"]
    assert any(": cables_ok(mid): mount" in m for m in stats["misses"]), stats


@pytest.mark.parametrize("change, rule, words", [
    ({"t": 4}, "mount", "short-engagement"),  # the wall under the clip: 4mm of thread, under 2·d
    ({"x": 60}, "span", "of 250mm"),  # the clip's place: its spans
    ({"row": "HT_MB3A", "h": 3.8, "fix": '"adhesive"'}, "tie", "HT_T18R"),  # its row: its tie
    ({"process": "fdm", "material": "petg"}, "mount", "heat-set"),  # the host's process: its mount
])
def test_each_input_a_clip_rule_reads_reruns_it(run, change, rule, words):
    result = run(**change)
    checks = {c.name: c for c in result.checks}
    name = f"cables_ok(mid): {rule}" if rule in ("mount", "tie") else f"cables_ok(sp): {rule}"
    assert any(m.endswith(name) for m in _measured(result)), (name, _measured(result))
    message = checks[name].message + " " + str(checks[name].warns)
    assert words in message, message


def test_the_profiles_allowance_reruns_a_printed_mount(run):
    """The push mount's hole is its window's middle plus the profile's `[fits] hole`: a profile edit re-runs it."""
    first = run(process="fdm", material="petg", row="HT_157_04130", h=6.0, fix="None", t=3)
    mount = {c.name: c for c in first.checks}["cables_ok(mid): mount"]
    assert "6.7mm hole (6.5, its window's middle, + 0.2mm [fits] hole)" in mount.message, mount.message
    result = run(allowance=0.3)
    assert any(m.endswith("cables_ok(mid): mount") for m in _measured(result)), _measured(result)
    mount = {c.name: c for c in result.checks}["cables_ok(mid): mount"]
    assert "6.8mm hole (6.5, its window's middle, + 0.3mm [fits] hole)" in mount.message, mount.message
```


- [ ] **Step 1: Write the failing tests** (with `test_w2_check_cache.py` above).

Create `tests/mech/test_fuzz_w2_spans.py`:

```python
"""Fuzzing W2's proposals on a bench (spec §13.2): every offered proposal passes when applied. A still span of the
spindle's 9mm cable along a base, `run` mm long: over 250mm it fails with an offer (its clips on the base's top,
checked); pasted as offered, the span rule passes."""
import re

from hypothesis import given
from hypothesis import strategies as st

from aicad import build, mm, xyz
from aicad.parts import Cable, Clip

from tests.mech.test_w2_spans import Base, Run


@given(st.floats(255, 590))
def test_an_offered_proposal_passes_when_applied(run):
    rules = {c.name: c for c in build(type("Run", (Run,), {"run": run})()).checks}
    span = rules["cables_ok(sp): span"]
    assert not span.passed, span.message
    if not span.message.startswith("fix: add a clip"):
        return  # none offered, and the line says why
    xs = [float(x) for x in re.findall(r"at=xyz\(x=([-\d.]+)\*mm", span.message)]

    class Pasted(Run):
        def build(self):
            self.base = Base(run=self.run * mm)
            clips = []
            for k, x in enumerate(xs, start=1):
                setattr(self, f"sp_c{k}", Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=x * mm, y=0 * mm),
                                               along="x", fix="screw"))
                clips.append(getattr(self, f"sp_c{k}"))
            self.sp = Cable("CF10_4G15C", ends=(self.base.j, self.base.t), via=clips)

    after = {c.name: c for c in build(type("Pasted", (Pasted,), {"run": run})()).checks}
    assert after["cables_ok(sp): span"].passed, after["cables_ok(sp): span"].message
```

Create `tests/mech/test_w2_spans.py`:

```python
"""cables_ok's span rules (W2 spec §7, §8): each still span against the IET table for its smallest member and its
orientation, capped at FAA's 610mm; a span too long proposes clips, each checked, as lines to paste; a cable's first
clip at least NASA's 25mm from its terminal.

The rig: the spindle's 9mm CF10_4G15C along a 12mm 6061 base from a junction to a ferrule's terminal, `run`mm apart,
nothing between them, each at an HT_MB4A's axis height over the base (so a clip there keeps it straight); optionally a
clip `clip_at` mm from the terminal."""
import re

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, mm, xyz
from aicad.parts import FERRULE_15, JST_XH, Cable, CableError, Clip, cables_ok

AXIS = 4.7 + 4.5  # the CF10_4G15C's axis on an HT_MB4A over the base: H + d/2


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"
    run: Length = 450 * mm

    def build(self):
        self.body = Box(900 * mm, 200 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.j_frame = Datum.frame(at=(self.run - 150 * mm, 0 * mm, AXIS * mm), normal="-x")
        self.port("j", self.j_frame, hardware=JST_XH)
        self.t_frame = Datum.frame(at=(-150 * mm, 0 * mm, AXIS * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_15)


class Run(Assembly):
    run = 450.0  # mm
    span = None
    clip_at = None  # mm from the terminal to the clip's near edge

    def build(self):
        self.base = Base(run=self.run * mm)
        via = []
        if self.clip_at is not None:
            self.c = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=(-150 + self.clip_at + 14) * mm, y=0 * mm),
                          along="x", fix="screw")
            via = [self.c]
        self.sp = Cable("CF10_4G15C", ends=(self.base.j, self.base.t), via=via,
                        span=None if self.span is None else self.span * mm)

    def checks(self):
        yield from cables_ok(self, by=[])


def _rules(**attrs) -> dict:
    result = build(type("Run", (Run,), attrs)())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return {c.name.removeprefix("cables_ok(sp): "): c for c in result.checks if c.name.startswith("cables_ok(sp)")}


def test_a_long_still_span_fails_at_the_iet_row_with_a_checked_proposal():
    """W2 spec §13: a 450mm horizontal still span of 9mm cable fails at 250mm (1.8 times), its fix first: one clip near
    its middle on the base's top (no clip of its own: aluminium's default, an HT_MB4A screwed into M3), checked."""
    span = _rules()["span"]
    assert not span.passed, span.message
    assert span.message.startswith("fix: add a clip on base's +z face: self.sp_c1 = Clip(\"HT_MB4A\", on=self.base, "
                                   "face=\"+z\", at=xyz(x="), span.message
    assert "along=\"x\", fix=\"screw\"), then self.sp_c1 in sp's via after self.base.j (checked: its mount, the spans " \
        "it makes, clear)." in span.message, span.message
    assert span.message.endswith("Its span 0 (base.j to base.t) is 450mm, over 250mm (IET, horizontal, d ≤ 9mm: "
                                 "typical, extrapolated from flat cable).")
    x = float(re.search(r"at=xyz\(x=([-\d.]+)\*mm", span.message)[1])
    assert x == pytest.approx(75, abs=2)  # near its middle


def test_the_proposal_passes_when_pasted():
    span = _rules()["span"]
    x = float(re.search(r"at=xyz\(x=([-\d.]+)\*mm", span.message)[1])

    class Pasted(Run):
        def build(self):
            self.base = Base(run=self.run * mm)
            self.sp_c1 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=x * mm, y=0 * mm), along="x", fix="screw")
            self.sp = Cable("CF10_4G15C", ends=(self.base.j, self.base.t), via=[self.sp_c1])

    rules = {c.name: c for c in build(Pasted()).checks}
    assert all(c.passed for c in rules.values()), {k: c.message for k, c in rules.items() if not c.passed}
    assert "every still span within its spacing" in rules["cables_ok(sp): span"].message


def test_a_stated_span_is_never_past_faas_610mm():
    """W2 spec §13: span=450*mm passes; a 611mm span fails whatever is stated: span= past 610mm is refused."""
    assert _rules(span=450.0)["span"].passed
    assert "of 450mm (span= 450mm (stated; never past 610mm" in _rules(span=450.0)["span"].message
    over = _rules(run=611.0, span=610.0)["span"]
    assert not over.passed and "is 611mm, over 610mm (span= 610mm" in over.message, over.message
    with pytest.raises(CableError, match=r"span is the most a still span may run between its supports, over 0mm and "
                                         r"never past 610mm \(FAA AC 43.13-1B, 11-146\), got 611mm"):
        Cable("CF10_4G15C", ends=(Base().j, Base().t), span=611 * mm)


def test_a_first_clip_too_near_its_terminal_warns():
    """W2 spec §13: a clip 24mm from a terminal on a 9mm cable warns (NASA's 25mm); at 25mm it passes."""
    near = _rules(run=300.0, clip_at=24.0)["lead_in"]
    assert near.passed and near.warns == "cable-lead-in" and "its first clip c is 24mm from t, under 25mm for a " \
        "9mm bundle" in near.message, near.message
    far = _rules(run=300.0, clip_at=25.0)["lead_in"]
    assert far.passed and far.warns is None and "c 25mm from t (at least 25mm)" in far.message, far.message
```

Create `tests/parts/test_fuzz_w2_spans.py`:

```python
"""Fuzzing W2's proposals' arithmetic (spec §13.2, pure): a span split by its proposed clips has every piece within
its limit, with the fewest clips that do it, evenly spaced."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.parts import clip_rules as clr


@given(st.floats(1, 5000), st.floats(50, 610))
def test_every_piece_is_within_its_limit_with_the_fewest_clips(length, limit):
    places = clr.split_at(length, limit)
    edges = [0.0, *places, length]
    pieces = [b - a for a, b in zip(edges, edges[1:])]
    assert all(p <= limit + 1e-6 for p in pieces) and len(places) == clr.proposal_count(length, limit)
    if places:
        assert length / len(places) > limit - 1e-6  # one clip fewer would leave a piece over the limit
        assert max(pieces) - min(pieces) < 1e-6  # evenly
```

Create `tests/parts/test_w2_spans_units.py`:

```python
"""W2's span numbers (spec §7, §13), pure: the IET table by diameter and orientation (typical; its row up to 9mm
extrapolated from flat cable), FAA's 610mm cap and 305mm bundle ties, ALLPCB's 300mm moving span, NASA's lead-in
bands, and how many clips a span takes."""
import pytest

from aicad.parts import clip_rules as clr


@pytest.mark.parametrize("d, horizontal, vertical", [(4.0, 250, 400), (9.0, 250, 400), (9.1, 300, 400),
                                                     (16.0, 350, 450), (16.9, 350, 450), (40.0, 400, 550)])
def test_the_iet_rows(d, horizontal, vertical):
    assert clr.span_limit(d, False)[0] == horizontal and clr.span_limit(d, True)[0] == vertical
    assert clr.IET.kind == "typical" and "extrapolated" in clr.span_limit(4.0, False)[1]


def test_past_the_table_and_a_stated_limit():
    assert clr.span_limit(41.0, False) == (None, "no IET row past 40mm: give span=")
    assert clr.span_limit(9.0, False, 450.0)[0] == 450 and clr.span_limit(9.0, False, 700.0)[0] == 610
    assert clr.SPAN_CAP.value == 610 and clr.BUNDLE_TIES.value == 305 and clr.SPAN_CAP.source.kind == "standard"
    assert clr.MOVING_SPAN.value == 300 and clr.MOVING_SPAN.source.kind == "typical"


def test_a_450mm_span_is_18_times_its_limit_and_takes_one_clip():
    """W2 spec §13: 450mm of 9mm cable horizontal is 1.8 times its 250mm; a 437mm span takes one clip."""
    assert 450 / clr.span_limit(9.0, False)[0] == pytest.approx(1.8)
    assert clr.proposal_count(437, 250) == 1 and clr.proposal_count(450, 250) == 1
    assert clr.proposal_count(250, 250) == 0 and clr.proposal_count(501, 250) == 2


def test_the_lead_in_bands():
    """NASA Table 9-2's lower bounds, borrowed: 25mm under 12.7mm, 51mm to 25.4mm, 76mm above."""
    assert [clr.lead_in(b) for b in (9.0, 12.69, 12.7, 25.39, 25.4, 40.0)] == [25, 25, 51, 51, 76, 76]
```

In `tests/mech/test_w1_chain_rules.py`:

```diff
diff --git a/tests/mech/test_w1_chain_rules.py b/tests/mech/test_w1_chain_rules.py
index d19d48e4..70de585f 100644
--- a/tests/mech/test_w1_chain_rules.py
+++ b/tests/mech/test_w1_chain_rules.py
@@ -580,7 +580,7 @@ def test_a_trains_carriage_is_sampled_through_its_slide(monkeypatch, keep):
     result = build(Wired())
     rules = [c for c in result.checks if c.name.startswith("cables_ok")]
     # W1 fix batch 3: twelve rules a cable (seated and clear joined)
-    assert len(rules) == 12 and rules[1].name == "cables_ok(c): turn" and rules[1].passed, rules[1].message
+    assert len(rules) == 14 and rules[1].name == "cables_ok(c): turn" and rules[1].passed, rules[1].message  # W2: 14
     assert "R30.25 (k_moving: its ends move apart)" in rules[1].message
 
 
```

In `tests/mech/test_w1_span_seats.py`:

```diff
diff --git a/tests/mech/test_w1_span_seats.py b/tests/mech/test_w1_span_seats.py
index f3293160..a6c94655 100644
--- a/tests/mech/test_w1_span_seats.py
+++ b/tests/mech/test_w1_span_seats.py
@@ -76,7 +76,8 @@ class Rig(Assembly):
         self.base = Base()
         self.carriage = self.carriage_kind().at(100 * mm, 0 * mm, 0 * mm)
         self.slide = mech.Slide(self.carriage, along="+x", range=(-250 * mm, 50 * mm), at=0 * mm)
-        self.cable = Cable("CF9_4X05", ends=(self.carriage.j, self.base.t), via=[self.base.c])
+        # W2 Task 8: its 450mm span along the base is this rig's test of seats, not of spacing: its limit stated
+        self.cable = Cable("CF9_4X05", ends=(self.carriage.j, self.base.t), via=[self.base.c], span=500 * mm)
 
     def checks(self):
         yield mech.turns(self, self.slide)
@@ -94,7 +95,8 @@ class JointedRig(Assembly):
         joint(self.carriage.s, self.skirt.top)
         self.slide = mech.Slide(self.carriage, along="+x", range=(-250 * mm, 50 * mm), at=0 * mm,
                                 carried=[self.skirt])
-        self.cable = Cable("CF9_4X05", ends=(self.carriage.j, self.base.t), via=[self.base.c])
+        # W2 Task 8: its 450mm span along the base is this rig's test of seats, not of spacing: its limit stated
+        self.cable = Cable("CF9_4X05", ends=(self.carriage.j, self.base.t), via=[self.base.c], span=500 * mm)
 
     def checks(self):
         yield mech.turns(self, self.slide)
@@ -125,7 +127,8 @@ class BoxRig(Assembly):
         self.tower = Tower()
         self.sx = mech.Slide(self.carriage, along="+x", range=(-250 * mm, 50 * mm), at=0 * mm)
         self.sy = mech.Slide(self.tower, along="+y", range=(-20 * mm, 20 * mm), at=0 * mm)
-        self.cable = Cable("CF9_4X05", ends=(self.carriage.j, self.tower.t), via=[self.base.c])
+        # W2 Task 8: its 450mm span along the base is this rig's test of seats, not of spacing: its limit stated
+        self.cable = Cable("CF9_4X05", ends=(self.carriage.j, self.tower.t), via=[self.base.c], span=500 * mm)
 
     def checks(self):
         yield mech.turns(self, [self.sx, self.sy])
```

In `tests/test_router.py`:

```diff
diff --git a/tests/test_router.py b/tests/test_router.py
index 5eded972..9fde8375 100644
--- a/tests/test_router.py
+++ b/tests/test_router.py
@@ -209,8 +209,9 @@ def test_its_cables_pass_cables_ok(router):
     rule passing; the chain's separator allowed, its bound 12mm."""
     rules = [c for c in router.checks if c.name.startswith("cables_ok(")]
     # W1 Task 9b (Step 7): X's and Y's motors' leads and extensions, 7 cables; W1 fix batch 3: twelve rules a cable
-    # (seated and clear joined); W2 Task 7: five rules on each of its seven catalogue clips
-    assert len(rules) == 7 * 12 + 6 + 7 * 5 and all(c.passed for c in rules), [c.message for c in rules if not c.passed]
+    # (seated and clear joined); W2 Task 7: five rules on each of its catalogue clips; W2 Task 8: fourteen a cable
+    # (span and lead_in joined), and nine clips (span's two proposals taken)
+    assert len(rules) == 7 * 14 + 6 + 9 * 5 and all(c.passed for c in rules), [c.message for c in rules if not c.passed]
     width = _cable(router, "x.chain", "width")
     assert width.warns == "chain-separator" and "passes for a separator up to 12mm" in width.message, width.message
     assert "| CF10_4G15C | sep | CF10_4X05C |" in _cable(router, "x.chain", "stack").message
@@ -303,9 +304,10 @@ def test_its_cut_list_exports(router, tmp_path):
     assert said in doc, said
     # W2 Task 7 (spec §9): the clips by row, their ties and their mounts' screws in the to-buy block; each cable's
     # clips from end a
-    assert (buy["HT_MB4A"], buy["HT_MB3A"], buy["HT_T50R"], buy["HT_T18R"], buy["M3"]) == ("6", "1", "6", "1", "6"), buy
+    assert (buy["HT_MB4A"], buy["HT_MB3A"], buy["HT_T50R"], buy["HT_T18R"], buy["M3"]) == ("8", "1", "8", "1", "8"), buy
     marks = {r.split("\t")[0]: r.split("\t")[head.index("clips from end a")] for r in text.split("\n\n")[0].splitlines()[3:]}
-    assert re.fullmatch(r"x\.sp_clip [\d.]+mm; drop [\d.]+mm; foot [\d.]+mm", marks["router.sp_cable"]), marks
+    assert re.fullmatch(r"x\.sp_clip [\d.]+mm; x\.beam_clip [\d.]+mm; drop [\d.]+mm; foot [\d.]+mm",
+                        marks["router.sp_cable"]), marks
     needs = [re.search(r"([\d.]+)mm needed", c.message)[1] for n in ("z_lead", "x_lead", "y_lead")
              for c in _checks(router, f"cables_ok({n}): reaches")]
     said = f"come ({cuts['router.z_lead']:g}mm; {needs[0]}, {needs[1]} and {needs[2]}mm used"
```

In `tests/test_w1_discovery.py`:

```diff
diff --git a/tests/test_w1_discovery.py b/tests/test_w1_discovery.py
index e6130e8e..b7b9de92 100644
--- a/tests/test_w1_discovery.py
+++ b/tests/test_w1_discovery.py
@@ -62,12 +62,13 @@ def test_the_mcp_serves_the_page():
 
 def test_the_pages_worked_axis_builds_clean():
     """The page's example is a module's source: its Axis builds with turns and every cables_ok rule passing (two
-    cables, twelve rules each since W1 fix batch 3's seated and clear; one chain, six), and no warning."""
+    cables, twelve rules each since W1 fix batch 3's seated and clear, fourteen since W2's span and lead_in; one
+    chain, six), and no warning."""
     scope: dict = {}
     exec(compile(CABLE_EXAMPLE, "<cables help>", "exec"), scope)
     result = build(scope["Axis"]())
     names = [c.name for c in result.checks]
-    assert sum(n.startswith("cables_ok(") for n in names) == 30 and any(n.startswith("turns") for n in names), names
+    assert sum(n.startswith("cables_ok(") for n in names) == 34 and any(n.startswith("turns") for n in names), names
     assert all(c.passed and c.warns is None for c in result.checks), \
         [(c.name, c.message) for c in result.checks if not c.passed or c.warns]
     assert not [d for d in result.diagnostics if d.level in ("error", "warning")]
```


- [ ] **Step 2: Run them.** `uv run pytest tests/mech/test_w2_spans.py tests/parts/test_w2_spans_units.py tests/parts/test_fuzz_w2_spans.py tests/mech/test_fuzz_w2_spans.py tests/mech/test_w2_check_cache.py -q -p no:randomly`. Expected: `span_limit` missing; no `cables_ok(sp): span` check.

- [ ] **Step 3: Implement.**

Create `src/aicad/kernel/span_checks.py`:

```python
"""`cables_ok`'s span rules measured (W2 spec §7, §8): `span` (each still span against the IET table for its smallest
member and its orientation, capped at FAA's 610mm, a stated `span=` instead; a bundle span over 305mm, a moving span
over 300mm or ending at a bare port, warnings) and `lead_in` (a cable's first clip at least NASA's 25, 51 or 76mm from
its terminal); a still span too long proposes clips, each checked (its mount, the spans it makes, clear) before it is
offered, as lines to paste.

All lengths mm, in the checking node's frame."""
import math
from dataclasses import dataclass

import numpy as np

from aicad.checks import FAIL, PASS
from aicad.core.part import port_origin
from aicad.kernel.units import _below, rel
from aicad.parts import clip_rules as clr
from aicad.parts.cable_path import Line, Way, span


def _mm(x: float) -> str:
    return f"{round(x, 1) + 0.0:g}mm"


def _clip_of(stop):
    """The catalogue clip a free span's stop is, or None."""
    from aicad.parts.clips import is_clip

    if stop[0] != "port":
        return None
    owner = port_origin(stop[1]).owner
    return owner if is_clip(owner) else None


def _members(cable, fr) -> list:
    """The cables a free span carries: the cables through both its clips where its ends are two clips two or more
    cables pass (`parts.cables.shared_bundle`), else the cable alone."""
    from aicad.parts.clips import clip_cables

    a, b = _clip_of(fr.stop_a), _clip_of(fr.stop_b)
    if a is not None and b is not None:
        through = {id(c) for c in clip_cables(b)}
        both = [c for c in clip_cables(a) if id(c) in through]
        if len(both) > 1:
            return both
    return [cable]


def _vertical(fr, down) -> tuple:
    """`(vertical, deg)`: whether a span's chord is steeper than 45deg to the plane square to gravity."""
    chord = np.asarray(fr.way_b.point) - np.asarray(fr.way_a.point)
    length = float(np.linalg.norm(chord)) or 1.0
    deg = math.degrees(math.asin(min(abs(float(chord @ np.asarray(down))) / length, 1.0)))
    return deg > clr.STEEP.value, deg


def _span(node, decl, f):
    from aicad.kernel.cable_checks import _span_text, _worst

    cable = decl.cable
    down = getattr(decl, "down", (0.0, 0.0, -1.0))
    broken = {fr.index for fr, _ in f.unsolved}
    fails, warns, lines = [], [], []
    for fr, s in zip(f.solved.free, f.sampled):
        if fr.index in broken:
            lines.append(f"{_span_text(fr)}: not measured (it can't turn: the turn line)")
            continue
        length = _worst(fr, s)
        if fr.moving:
            if length > clr.MOVING_SPAN.value + 1e-9:
                warns.append(("cable-moving-span", f"{_span_text(fr)} moves, {_mm(length)} at its longest, over "
                              f"{clr.MOVING_SPAN.value:g}mm ({clr.ALLPCB.title}): a clip on the moving part, or a chain"))
            bare = [x for x in (fr.stop_a, fr.stop_b) if x[0] == "port" and _clip_of(x) is None
                    and not any(x[1] is p for p in cable.ends)]
            if bare:
                warns.append(("cable-unfixed", f"{_span_text(fr)} moves and ends at {bare[0][1].name}, a bare port that "
                              f"declares no fixing (igus fixes a cable within 10-30·d of where the bending stops: "
                              f"{clr.IGUS_FIX.title}): a catalogue clip there (Clip(...) in via)"))
            lines.append(f"{_span_text(fr)} moves ({_mm(length)} at its longest)")
            continue
        members = _members(cable, fr)
        d = min(c.spec.od.value for c in members)
        vertical, deg = _vertical(fr, down)
        limit, words = clr.span_limit(d, vertical, cable.span)
        if limit is None:
            fails.append(f"{_span_text(fr)} is {_mm(length)}, of a {d:g}mm cable: {words}")
            continue
        if length > limit + 1e-9:
            offer = propose(node, decl, f, fr, limit, members)
            fails.append(f"{offer} {_span_text(fr).capitalize()} is {_mm(length)}, over {limit:g}mm ({words}"
                         f"{'' if len(members) == 1 else ', its smallest member'}).")
            continue
        if len(members) > 1 and length > clr.BUNDLE_TIES.value + 1e-9:
            warns.append(("cable-bundle-ties", f"{_span_text(fr)} carries a bundle {_mm(length)} between supports, over "
                          f"{clr.BUNDLE_TIES.value:g}mm: tie it along its length ({clr.FAA_SPAN.title}, 11-158b)"))
        lines.append(f"{_span_text(fr)} {_mm(length)} of {limit:g}mm ({words}, {'vertical' if vertical else 'horizontal'}"
                     f" {deg:.0f}deg)")
    if fails:
        return FAIL, " ".join(fails), None, ()
    if warns:
        code = warns[0][0]
        return PASS, ("; ".join(w for _, w in warns) + f", or allow('{code}', reason=...); " + "; ".join(lines)), code, ()
    return PASS, "every still span within its spacing: " + "; ".join(lines), None, ()


def _lead_in(node, decl, f):
    from aicad.kernel.cable_checks import _span_text
    from aicad.parts.cables import is_exit
    from aicad.parts.clips import clip_bundle

    cable = decl.cable
    lines, warns = [], []
    for end in cable.ends:
        if is_exit(end):
            continue
        fr = next((x for x in f.solved.free if any(st[0] == "port" and st[1] is end for st in (x.stop_a, x.stop_b))),
                  None)
        if fr is None:
            continue
        other = fr.stop_b if fr.stop_a[1] is end else fr.stop_a
        clip = _clip_of(other)
        if other[0] != "port" or any(other[1] is p for p in cable.ends):
            continue  # into a chain's bracket, or to the other end: no clip
        bundle = clip_bundle(clip) if clip is not None else cable.spec.od.value
        need = clr.lead_in(bundle)
        name = clip.name if clip is not None else other[1].name
        if fr.length < need - 1e-9:
            warns.append(f"its first clip {name} is {_mm(fr.length)} from {end.name}, under {need:g}mm for a "
                         f"{bundle:g}mm bundle ({clr.NASA_LEAD.title}, borrowed by aicad): move it further from the "
                         f"terminal, leaving its slack room (FAA 11-146c)")
        else:
            lines.append(f"{name} {_mm(fr.length)} from {end.name} (at least {need:g}mm)")
    if warns:
        return PASS, "; ".join(warns) + ", or allow('cable-lead-in', reason=...)", "cable-lead-in", ()
    return PASS, ("each first clip far enough from its terminal: " + "; ".join(lines) if lines else
                  "no clip next to a terminal"), None, ()


# --- proposals (W2 spec §8) -------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Offer:
    """A proposed clip: its row, host, face, point and run in the host's axes, the fix, and its way in the node."""

    row: str
    fix: str | None
    host: object
    face: str
    at: tuple
    along: str
    way: Way


def _at_length(pieces, s: float) -> tuple | None:
    """`(point, tangent, piece)` at arc length `s` along `pieces`, on a straight only (a clip needs its width of
    straight), else None."""
    run = 0.0
    for p in pieces:
        if run + p.length >= s - 1e-9:
            if not isinstance(p, Line):
                return None
            u = (s - run) / p.length if p.length else 0.0
            point = np.asarray(p.start) + u * (np.asarray(p.end) - np.asarray(p.start))
            return point, np.asarray(p.tangent), p
        run += p.length
    return None


def _place_on_straight(pieces, s: float, half: float, slack: float):
    """The nearest place to arc length `s` within `slack` where a clip `2·half` wide lies on one straight piece."""
    run, best = 0.0, None
    for p in pieces:
        if isinstance(p, Line) and p.length >= 2 * half:
            lo, hi = run + half, run + p.length - half
            t = min(max(s, lo), hi)
            if abs(t - s) <= slack + 1e-9 and (best is None or abs(t - s) < abs(best - s)):
                best = t
        run += p.length
    return None if best is None else _at_length(pieces, best)


def _hosts(node, cable, motions):
    """Parts a proposed clip may sit on: every unit `cables_ok`'s clear reads that the span's own `motions` move (a
    still span's: the still frame), but chains and clips (no cable or tool is among them)."""
    from aicad.kernel.cable_checks import _obstacles
    from aicad.parts.clips import is_clip
    from aicad.parts.frame import DragChain

    return [u for u, how in _obstacles(node) if how == motions and not is_clip(u.part)
            and not isinstance(u.part, DragChain)]


def _face_under(node, u, point, tangent, reach: float):
    """`(distance, foot, n)`: the nearest planar face of unit `u` under `point` (the cable's axis), square to the run
    (its normal across `tangent`), the cable over it no more than `reach` off; None when there is none."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape, BRepExtrema_IsInFace
    from OCP.TopoDS import TopoDS
    from OCP.gp import gp_Pnt

    from aicad.kernel.faces import is_planar, plane_normal

    dist = BRepExtrema_DistShapeShape(u.shape, BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex())
    if not dist.IsDone() or dist.NbSolution() == 0 or dist.Value() > reach + 1e-6:
        return None
    for i in range(1, dist.NbSolution() + 1):
        if dist.SupportTypeShape1(i) != BRepExtrema_IsInFace:
            continue
        face = TopoDS.Face(dist.SupportOnShape1(i))
        if not is_planar(face):
            continue
        n = np.asarray(plane_normal(face))
        foot = dist.PointOnShape1(i)
        foot = np.asarray((foot.X(), foot.Y(), foot.Z()))
        if abs(float(n @ tangent)) > 0.05 or float((np.asarray(point) - foot) @ n) < -1e-6:
            continue
        return dist.Value(), foot, n
    return None


def _row_for(cable, process: str) -> tuple:
    """`(row, fix)`: the row the cable's nearest catalogue clip on a part of `process` uses, else the process's
    default: a TIE_SLOT printed, an HT_MB4A screwed into M3 elsewhere (W2 spec §8)."""
    from aicad.process import process_of
    from aicad.profile import active_profile

    for clip in cable.clips:
        if process_of(clip.host, active_profile()).value == process:
            return clip.spec.name, clip.fix
    return ("TIE_SLOT", None) if process in ("fdm", "sls") else ("HT_MB4A", "screw")


def _local_dir(host_built, v) -> np.ndarray:
    from OCP.gp import gp_Dir

    if host_built.placement is None:
        return np.asarray(v, dtype=float)
    d = gp_Dir(*v).Transformed(host_built.placement.Inverted())
    return np.asarray((d.X(), d.Y(), d.Z()))


def _axis_name(v) -> str | None:
    """"x", "y" or "z" for a direction within about 2.5deg of that axis (either way), else None."""
    for name, axis in (("x", (1, 0, 0)), ("y", (0, 1, 0)), ("z", (0, 0, 1))):
        if abs(abs(float(np.dot(v, axis))) - 1) < 1e-3:
            return name
    return None


def _vector_text(v) -> str:
    return "(" + ", ".join(f"{round(float(c), 3) + 0.0:g}" for c in v) + ")"


def _offer(node, cable, point, tangent, members, motions, down=(0.0, 0.0, -1.0)) -> tuple:
    """`(Offer, None)` for a clip under `point` on the run, or `(None, why)`."""
    from aicad.kernel.clips import _wall
    from aicad.parts.clip_data import CLIPS, TIES
    from aicad.parts.clip_rules import bundle_d, mount_plan
    from aicad.process import process_of
    from aicad.profile import active_profile

    D = bundle_d([c.spec.od.value for c in members])
    found = []
    for u in _hosts(node, cable, motions):
        from aicad.process import process_of as _p

        row, fix = _row_for(cable, _p(u.part, active_profile()).value)
        spec = CLIPS[row]
        tie = None if spec.seat == "bore" else next(t for t in sorted(TIES.values(), key=lambda t: -t.width.value)
                                                    if spec.tie_max is None or t.width.value <= spec.tie_max.value)
        reach = (spec.axis_fixed if spec.axis_fixed is not None else
                 (spec.height.value if spec.height is not None else 0.0) + D / 2) + 2.0
        hit = _face_under(node, u, point, tangent, reach)
        if hit is not None:
            found.append((hit, u, row, fix, spec, tie))
    if not found:
        return None, "no face under it within its clip's axis height and 2mm: route it along a face, or give it a stand-off"

    def preferred(item):  # a part of the cable's own assembly (no export), a face looking up (under it), the nearest
        (dist, _, n), u = item[0], item[1]
        return (u.part.owner is not cable.owner, float(np.dot(n, down)) > -0.7, dist)

    (dist, foot, n), u, row, fix, spec, tie = min(found, key=preferred)
    host_built = _below(node, u.part)
    process = process_of(u.part, active_profile()).value
    local_foot = np.asarray(host_built.to_local(tuple(foot)))
    ln = _local_dir(host_built, n)
    wall = _wall(host_built.own.shape, tuple(local_foot), tuple(ln))
    plan = mount_plan(spec, fix, tie, process, wall, allowance=active_profile().hole_allowance.value, bundle=D)
    if plan.refused:
        return None, f"no mount on {rel(node, u.part)} there: {plan.refused}"
    face = _axis_name(ln)
    face = (("+" if ln[["x", "y", "z"].index(face)] > 0 else "-") + face) if face else _vector_text(ln)
    along = _axis_name(_local_dir(host_built, tangent)) or _vector_text(_local_dir(host_built, tangent))
    axis = spec.axis_fixed if spec.axis_fixed is not None else (spec.height.value if spec.height is not None else 0) + D / 2
    way = Way(tuple(foot + axis * n), tuple(tangent))
    at = tuple(None if face.lstrip("+-") == k else round(float(c), 1) for k, c in zip("xyz", local_foot))
    return Offer(row, fix, u.part, face, at, along, way), None


def propose(node, decl, f, fr, limit: float, members) -> str:
    """The fix for a still span over `limit` (W2 spec §8): ⌈L ÷ limit⌉ − 1 clips evenly along its straight (each moved
    up to a quarter of the spacing onto a straight it fits), each on the face under it, its row the cable's nearest
    clip's on that process (else the process's default), each checked (its mount, the spans it makes within the limit
    and turning, those spans clear) before it is offered: "fix: add ..." ready to paste, or why none is offered."""
    from aicad.kernel.cable_checks import _span_text, _worst
    from aicad.parts.clip_data import CLIPS

    from aicad.kernel.cable_checks import _stop_motions

    cable = decl.cable
    motions = _stop_motions(node, fr.stop_a)  # a still span: its ends' (and so its hosts') motions
    length = _worst(fr, f.sampled[fr.index])
    places = clr.split_at(length, limit)
    width = max(CLIPS[_row_for(cable, "cnc")[0]].width.value, 5.0)
    spacing = length / (len(places) + 1)
    offers = []
    for s_ in places:
        at = _place_on_straight(fr.pieces, s_, width / 2, spacing / 4)
        if at is None:
            return (f"No clip offered for {_span_text(fr)}: no straight {_mm(width)} long near {_mm(s_)} along it: "
                    f"route it straighter, or give span= with a reason.")
        offer, why = _offer(node, cable, at[0], at[1], members, motions, getattr(decl, "down", (0.0, 0.0, -1.0)))
        if offer is None:
            return f"No clip offered for {_span_text(fr)} at {_mm(s_)} along it: {why}."
        offers.append(offer)
    why = _check_offers(node, decl, fr, offers, limit, motions)
    if why:
        return f"No clip offered for {_span_text(fr)}: {why}."
    return " ".join(_fix_text(node, decl, fr, k, o) for k, o in enumerate(offers, start=1))


def _check_offers(node, decl, fr, offers, limit, motions) -> str | None:
    """Why the offered clips fail (the spans they make over the limit or unable to turn, or not clear), or None."""
    from aicad.kernel.cables import held_ways
    from aicad.parts.clip_data import CLIPS

    cable = decl.cable
    ways = [fr.way_a]
    for o in offers:
        entry, leave = held_ways(o.way, 1, CLIPS[o.row].width.value if o.row != "TIE_SLOT" else 5.0)
        ways += [entry, leave]
    ways.append(fr.way_b)
    pieces = []
    for a, b in zip(ways[0::2], ways[1::2]):
        found = span(a, b, fr.radius)
        if found is None:
            return f"a span it makes can't turn at R{fr.radius:g}: move it"
        if found.length > limit + 1e-9:
            return f"a span it makes is {_mm(found.length)}, still over {limit:g}mm"
        pieces += list(found.pieces)
    blocked = _pieces_clear(node, cable, pieces, fr.rho if fr.rho is not None else cable.spec.od.value / 2, motions)
    return f"its spans pass into {blocked}" if blocked else None


def _pieces_clear(node, cable, pieces, r: float, motions) -> str | None:
    """The part the same `motions` move that `pieces` (at radius `r`) reach more than `CONTACT` into, or None."""
    from aicad.kernel.cable_checks import _obstacles, _pipes
    from aicad.kernel.measure import _EPS, _box_gap, _unit
    from aicad.parts import cable_rules as cr
    from aicad.parts.frame import DragChain

    swept = _pipes(cable, pieces, r - cr.CONTACT.value)
    if swept is None:
        return None
    units: dict = {}
    own = {id(c) for c in (*cable.chains, *cable.clips)}
    for u, how in _obstacles(node):
        if id(u.part) in own or isinstance(u.part, DragChain) or how != motions:
            continue
        other = _unit(units, u)
        if _box_gap(swept, other, None, None) > 0:
            continue
        value, _ = swept.distance(other)
        if value <= _EPS:
            return rel(node, u.part)
    return None


def _via_text(node, stop) -> str:
    """A span's stop as the cable's via names it: `self.x_corner` (a catalogue clip), `self.base.x_corner` (a frame
    port), `self.x.chain` (a chain's bracket)."""
    kind, what = stop
    if kind != "port":
        return f"self.{rel(node, what)}"
    clip = _clip_of(stop)
    if clip is not None:
        return f"self.{rel(node, clip)}"
    return f"self.{rel(node, what.owner)}.{what.name}"


def _fix_text(node, decl, fr, k: int, o: Offer) -> str:
    """One offered clip as a line to paste (W2 spec §8)."""
    cable = decl.cable
    name = f"{cable.name}_c{k}"
    at = ", ".join(f"{a}={v:g}*mm" for a, v in zip("xyz", o.at) if v is not None)
    fix = f", fix=\"{o.fix}\"" if o.fix else ""
    host = rel(node, o.host)
    after = _via_text(node, fr.stop_a) if k == 1 else f"self.{cable.name}_c{k - 1}"
    holder = o.host.owner
    where = "" if holder is cable.owner else (f" (declare it in {type(holder).__name__}'s build() and export it: "
                                              f"{host} is inside {rel(node, holder)})")
    face = f'"{o.face}"' if not o.face.startswith("(") else o.face
    along = f'"{o.along}"' if not o.along.startswith("(") else o.along
    return (f"fix: add a clip on {host}'s {o.face} face: self.{name} = Clip(\"{o.row}\", on=self.{o.host.name}, "
            f"face={face}, at=xyz({at}), along={along}{fix}), then self.{name} in {cable.name}'s via after "
            f"{after}{where} (checked: its mount, the spans it makes, clear).")
```

In `src/aicad/parts/cable_checks.py`:

```diff
diff --git a/src/aicad/parts/cable_checks.py b/src/aicad/parts/cable_checks.py
index 3e4bd318..277e6ef4 100644
--- a/src/aicad/parts/cable_checks.py
+++ b/src/aicad/parts/cable_checks.py
@@ -13,7 +13,7 @@ from aicad.core.units import value_text
 from aicad.errors import caller_source
 
 RULES = ("bend", "turn", "seated", "clear", "rated", "reaches", "strain", "length", "slack", "current", "resistance",
-         "life")
+         "life", "span", "lead_in")  # W2: span and lead_in
 CHAIN_RULES = ("slot", "width", "stack", "fill", "narrow", "mass")
 CLIP_RULES = ("fits", "tie", "mount", "adhesive", "hold")  # W2 spec §7: per clip
 
@@ -27,6 +27,7 @@ class CableRule(Declaration):
     cable: object = None
     rule: str = ""
     motions: tuple = ()
+    down: tuple = (0.0, 0.0, -1.0)  # W2: gravity in `machine`'s axes (the span table's orientation)
 
     def default_name(self) -> str:
         return f"cables_ok({short_name(self.cable)}): {self.rule}"
@@ -402,7 +403,7 @@ def cables_ok(machine, *, by=(), down="-z") -> tuple:
                                  f"{short_name(m.part)}'s motion, which by= does not list: add its travel (exported: "
                                  f"self.<child>.travel) to cables_ok(self, by=[...])", code="bad-check-args",
                                  source=source)
-    out = [CableRule(machine, c, rule, motions, name=f"cables_ok({short_name(c)}): {rule}", source=source)
+    out = [CableRule(machine, c, rule, motions, down_v, name=f"cables_ok({short_name(c)}): {rule}", source=source)
            for c in cables for rule in RULES]
     for chain in chains_of(cables):
         out += [ChainRule(machine, chain, chain_cables(chain), rule, name=f"cables_ok({short_name(chain)}): {rule}", source=source)
```

In `src/aicad/parts/cables.py`:

```diff
diff --git a/src/aicad/parts/cables.py b/src/aicad/parts/cables.py
index 09fd9055..c6633fc7 100644
--- a/src/aicad/parts/cables.py
+++ b/src/aicad/parts/cables.py
@@ -135,18 +135,19 @@ def _spec(spec, source):
 
 
 class Cable(Part):
-    """`Cable(spec, *, ends, via=(), slack=0.05, loop=0*mm, length=None, current=None)` (W1 spec §3): a cable
+    """`Cable(spec, *, ends, via=(), slack=0.05, loop=0*mm, length=None, current=None, span=None)` (W1 spec §3): a cable
     `spec` (a catalogue name, `aicad catalog cable`, or a `CableSpec`) from `ends[0]` to `ends[1]` (frame ports: it
     leaves each along its n; a port's `hardware=` is the terminal there) through `via` in order (frame ports it is
     clipped to, n the way it runs; `DragChain`s it rides). `slack` the share added to its free spans (Solid Edge's
     5%), `loop` a service loop's length, `length` a length it is already cut to (a stock lead's is its spec's),
-    `current` the current through it (`2.8*A`; else a motor's winding current at its ends, Decision 20). A child part
+    `current` the current through it (`2.8*A`; else a motor's winding current at its ends, Decision 20); `span` a support
+    spacing of your own (W2: up to 610mm; else the IET table's for its diameter). A child part
     (`process = "none"`); its body is the kernel's, at every pose. Errors are `bad-cable`, at this line."""
 
     process = "none"
     solved_by_owner = True  # the kernel builds its body after its assembly's placements (`kernel.cables.cable_step`)
 
-    def __init__(self, spec, *, ends, via=(), slack=0.05, loop=0 * mm, length=None, current=None):
+    def __init__(self, spec, *, ends, via=(), slack=0.05, loop=0 * mm, length=None, current=None, span=None):
         from aicad.parts.frame import DragChain
 
         source = caller_source()
@@ -199,8 +200,17 @@ class Cable(Part):
                 raise CableError(f"current is the current through it, a finite one (current=2.8*A), got "
                                  f"{value_text(current)}", source=source)
             current = current.value
+        if span is not None:  # W2 spec §7: a support spacing of your own, never past FAA's 610mm
+            from aicad.parts.clip_rules import SPAN_CAP
+
+            span = require(span, "length", "Cable span", source)
+            if not (math.isfinite(span.value) and 0 < span.value <= SPAN_CAP.value + 1e-9):
+                raise CableError(f"span is the most a still span may run between its supports, over 0mm and never past "
+                                 f"{SPAN_CAP.value:g}mm ({SPAN_CAP.source.title}, 11-146), got {span}", source=source)
+            span = span.value
         for name, value in (("_spec", spec), ("_ends", ends), ("_via", tuple(made)), ("_slack", float(slack)),
-                            ("_loop", loop), ("_length", length), ("_current", current), ("_cable_source", source)):
+                            ("_loop", loop), ("_length", length), ("_current", current), ("_cable_source", source),
+                            ("_span", span)):
             object.__setattr__(self, name, value)
 
     def build(self):
@@ -251,6 +261,11 @@ class Cable(Part):
     def source(self) -> str | None:
         return self._cable_source
 
+    @property
+    def span(self) -> float | None:
+        """mm: the support spacing stated with `span=` (W2), else None (the IET table's)."""
+        return self.__dict__.get("_span")
+
     @property
     def chains(self) -> tuple:
         from aicad.parts.frame import DragChain
```

In `src/aicad/parts/clip_rules.py`:

```diff
diff --git a/src/aicad/parts/clip_rules.py b/src/aicad/parts/clip_rules.py
index 3bb59abb..c7f62a16 100644
--- a/src/aicad/parts/clip_rules.py
+++ b/src/aicad/parts/clip_rules.py
@@ -324,6 +324,67 @@ def surface_class(material: str | None) -> str:
     return next((v for k, v in SURFACES.items() if name.startswith(k)), "untested")
 
 
+# --- spans (W2 spec §7, §8) -----------------------------------------------------------------------------------------
+
+IET = Source("IET On-Site Guide, Appendix E, as squote reproduces it", "mm between clips by overall diameter: up to 9mm "
+             "250 horizontal, 400 vertical (squote's flat-cable row, extrapolated); 9-15mm 300 / 400; 15-20mm 350 / 450; "
+             "20-40mm 400 / 550", "typical", url="https://squote.app/knowledge/electrical/cable-clipping-and-fixings",
+             note="the guide itself is paywalled and was not opened; its round-cable row up to 9mm extrapolates the "
+                  "flat-cable figures (the research)")
+FAA_SPAN = Source("FAA AC 43.13-1B", "11-146: clamps at intervals not exceeding 24in (610mm); 11-158b: bundle ties where "
+                  "supports are more than 12in (305mm) apart", "standard",
+                  url="https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_43.13-1B_w-chg1.pdf")
+ALLPCB = Source("ALLPCB, wheel speed sensor harnesses", "at most 300mm between moving fixing points", "typical",
+                url="https://www.allpcb.com/allelectrohub/wheel-speed-sensor-harness-function-and-common-structures",
+                note="one automotive article")
+NASA_LEAD = Source("NASA-STD-8739.4A, Table 9-2", "the first harness tie from a connector: 25-51mm for bundles under "
+                   "12.7mm, 51-76mm up to 25.4mm, 76-102mm above", "standard",
+                   url="https://nepp.nasa.gov/files/27631/nstd87394a.pdf",
+                   note="borrowed by aicad for a clip: the lower bound, as 'no closer than'")
+IGUS_FIX = Source("igus assembly manual", "fix the cable no more than 10-30 x d from the end of the bending motion",
+                  "maker", url="https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf")
+AICAD_VERTICAL = Source("aicad's own span orientation", "a span is vertical when its chord is steeper than 45deg to "
+                        "gravity's plane", "typical", note="the IET table splits on orientation; 45deg is aicad's")
+IET_ROWS = ((9.0, 250.0, 400.0), (15.0, 300.0, 400.0), (20.0, 350.0, 450.0), (40.0, 400.0, 550.0))
+SPAN_CAP = Factor(610.0, FAA_SPAN)
+BUNDLE_TIES = Factor(305.0, FAA_SPAN)
+MOVING_SPAN = Factor(300.0, ALLPCB)
+LEAD_IN = ((12.7, 25.0), (25.4, 51.0), (math.inf, 76.0))  # NASA_LEAD: (bundle under, first clip at least)
+STEEP = Factor(45.0, AICAD_VERTICAL)  # deg
+
+
+def span_limit(d: float, vertical: bool, stated: float | None = None) -> tuple:
+    """`(mm or None, words)`: the most a still span of cable `d` (its smallest member's) may run between supports
+    (W2 spec §7): the agent's `stated` limit (never past FAA's 610mm), else the IET row for its diameter and
+    orientation; None past the table's 40mm (give span=)."""
+    if stated is not None:
+        return min(stated, SPAN_CAP.value), f"span= {stated:g}mm (stated; never past {SPAN_CAP.value:g}mm, FAA 11-146)"
+    for top, horizontal, upright in IET_ROWS:
+        if d <= top + 1e-9:
+            way = "vertical" if vertical else "horizontal"
+            ext = ", extrapolated from flat cable" if top == 9.0 else ""
+            return (upright if vertical else horizontal), (f"IET, {way}, d ≤ {top:g}mm: typical{ext}")
+    return None, f"no IET row past 40mm: give span="
+
+
+def lead_in(bundle: float) -> float:
+    """mm: how far from a terminal its first clip should be at least (NASA Table 9-2's lower bound): 25mm for a bundle
+    under 12.7mm, 51mm up to 25.4mm, 76mm above."""
+    return next(at for under, at in LEAD_IN if bundle < under)
+
+
+def proposal_count(length: float, limit: float) -> int:
+    """How many clips split a span `length` long into pieces no longer than `limit`: ⌈L ÷ limit⌉ − 1."""
+    return max(math.ceil(length / limit - 1e-9) - 1, 0)
+
+
+def split_at(length: float, limit: float) -> list:
+    """mm along a span `length` long where its proposed clips go (W2 spec §8): `proposal_count` of them, evenly: each
+    piece `length` ÷ (n + 1), no longer than `limit`, with the fewest clips that do it."""
+    n = proposal_count(length, limit)
+    return [length * i / (n + 1) for i in range(1, n + 1)]
+
+
 def _tnuts() -> dict:
     from aicad.parts.frame_data import TNUTS
 
```

In `src/aicad/kernel/cable_checks.py`:

```diff
diff --git a/src/aicad/kernel/cable_checks.py b/src/aicad/kernel/cable_checks.py
index 362fa05a..e28fcc02 100644
--- a/src/aicad/kernel/cable_checks.py
+++ b/src/aicad/kernel/cable_checks.py
@@ -1411,9 +1411,11 @@ def _life(node, decl, f: Facts):
                   f"({spec.life_source.title})"), None, ()
 
 
+from aicad.kernel.span_checks import _lead_in, _span  # noqa: E402 (W2: the span rules, which read this module's)
+
 CABLE_RULES = {"bend": _bend, "turn": _turn, "seated": _seated, "clear": _clear, "rated": _rated, "reaches": _reaches,
                "strain": _strain, "length": _length, "slack": _slack, "current": _current, "resistance": _resistance,
-               "life": _life}
+               "life": _life, "span": _span, "lead_in": _lead_in}
 
 
 def measure_cable_rule(node: Built, decl):
```

In `examples/plotter/parts/plotter.py`:

```diff
diff --git a/examples/plotter/parts/plotter.py b/examples/plotter/parts/plotter.py
index 78035f6d..91c570b4 100644
--- a/examples/plotter/parts/plotter.py
+++ b/examples/plotter/parts/plotter.py
@@ -87,8 +87,8 @@ the carriage) rides the Y carriage's four LM8UU on the rods, sliding joints that
 through the end blocks to the tiles and their feet. holds passes on both belt loops and on the bed's weight: the
 gantry's worst member at x0.56 of its allowable, the bed axis' x0.11, the weight's x0.024. The machine weighs 5.03kg
 (4.96kg before W1: the tray 44g, the board 13g, the servo's cable 5g; a stock lead's weight is unpublished, so it has
-no mass); it passes 211 checks (145 before W1: cables_ok's 48, the tray's and the board's screws; W2: cables_ok's
-five on each of its two tie slots).
+no mass); it passes 219 checks (145 before W1: cables_ok's 48, the tray's and the board's screws; W2: cables_ok's
+five on each of its two tie slots, span and lead_in on each of its four cables, every still span within its 250mm).
 
 Skills. building-mechanisms: bought-in (aicad.parts throughout; the pen, the bed's board and the horn's sizes are
 assumed, labelled); guide-rods (each axis' left end block presses its front rod, the rest slide; each LM8UU in a
```

In `examples/router/parts/router.py`:

```diff
diff --git a/examples/router/parts/router.py b/examples/router/parts/router.py
index a78f152d..34cb7cd9 100644
--- a/examples/router/parts/router.py
+++ b/examples/router/parts/router.py
@@ -5,8 +5,9 @@ Z's travel, cutter and spindle). The plates are machined 6061 (`process = "cnc"`
 Misumi 25mm slit couplers, NEMA 23 motors (StepperOnline 23HS22-2804S) on 48V drivers, a 52mm 500W DC spindle with
 its ERM11 collet and a Carbide 3D #201 (1/4in, three flutes), an MDF spoilboard, an igus series 08 drag chain on X,
 five Newport rated feet. W1: its seven cables, declared and cut to length: Z's motor and the spindle through X's chain,
-X's and Y's motors along the frame, all to the controller's board. W2: held by seven catalogue clips with their mounts
-cut (six HT_MB4A screwed into tapped M3, one adhesive HT_MB3A), the chain cables sharing two of them as a bundle.
+X's and Y's motors along the frame, all to the controller's board. W2: held by nine catalogue clips with their mounts
+cut (eight HT_MB4A screwed into tapped M3, one adhesive HT_MB3A), the chain cables sharing three of them as a bundle,
+no still span over its 250mm (two placed by span's proposals: the docstring's Layout).
 
     aicad build parts/router.py                    about 45s cold, a second cached (aicad build lib/stage.py: one axis)
     aicad build parts/router.py -o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm      the axes moved (±150, ±150, ±40)
@@ -55,10 +56,10 @@ into the clip at every Z). Bought: 3 SFU1204 (cut 428, 410 and 198mm) and their
 and 3 BF10, 3 slit couplers 6.35 to 8mm, 3 23HS22-2804S, 6 MGN12 rails (2 x 500, 2 x 450, 2 x 240) and 12 MGN12H, the
 DC52 spindle and a #201, an igus 08.30.048 chain (18 links, 360mm) and its two mounting brackets (bought, not
 modelled: on the riser's shelf and the beam), 5 Newport M-SA2-FT-70, a 35N gas strut, M3 to M6 screws, M3 heat-set
-inserts; W2: 6 HT_MB4A and 1 HT_MB3A cable tie mounts, 6 HT_T50R and 1 HT_T18R ties, 6 M3 screws for the mounts (the
+inserts; W2: 8 HT_MB4A and 1 HT_MB3A cable tie mounts, 8 HT_T50R and 1 HT_T18R ties, 8 M3 screws for the mounts (the
 cut list's to-buy block). The cables (export's cut list, each cut plus its A-620 band, never short): the spindle's CF10_4G15C cut
-1630mm (+102), Z's CF10_4X05C 1260mm, X's CF9_4X05 1040mm and Y's 430mm (+51 each), the three motors' leads as they
-come (300mm; 172.8, 171.2 and 123.6mm used, the path and its housing's 10mm, the rest a coil to stow); to buy 1.73m of
+1620mm (+102), Z's CF10_4X05C 1260mm, X's CF9_4X05 1040mm and Y's 430mm (+51 each), the three motors' leads as they
+come (300mm; 172.8, 171.2 and 123.6mm used, the path and its housing's 10mm, the rest a coil to stow); to buy 1.72m of
 CF10_4G15C, 1.31m of CF10_4X05C and 1.57m of CF9_4X05, 6 JST_XH housings (a pair at each junction), 12 FERRULE_05
 and 4 FERRULE_15.
 
@@ -73,13 +74,18 @@ mast's shelf is its top) and 49.5kg. X's drag chain lies on the beam's top, its
 The cables (W2: each clip a catalogue clip, the cable at its axis: H + D/2 over its face, straight across it): Z's lead
 from its motor's side over to the junction on the riser's pad, 60mm behind the moving bracket, Z's cable straight on
 into the chain on its slot; the spindle's up from its top to its HT_MB4A under the mast's shelf, back down into the
-chain. Both leave the fixed bracket along the beam's top, over its back edge, down the left upright's inner face
-behind the beam into one HT_MB4A (`drop`, at z 300, y 225), onto the base into another (`foot`), as a 16mm bundle
-(Glenair) between them, and apart to the board's back edge. Y's lead leaves its motor toward -x to a junction on the
+chain. Both leave the fixed bracket along the beam's top into one HT_MB4A screwed to it (X's `beam_clip`, 100mm
+toward the left upright), over its back edge, down the left upright's inner face behind the beam into another (`drop`,
+at z 285, y 205), onto the base into a third (`foot`), a 16mm bundle (Glenair) all the way, and apart to the board's
+back edge. span's proposals placed two of these: as W2 first wired it, the chain cables ran 251 and 264.3mm from the
+chain's fixed end to the upright, over 250mm (IET, d ≤ 9mm) with no face under the span's middle (it left the beam
+over its back edge), so the beam clip went on the beam's top and the drop 15mm higher; and X's run along the base's
+front edge ran 424.5mm between its corner and left clips, for which span offered an HT_MB4A at x 46.2, pasted as
+offered (`x_cable_c1`). Y's lead leaves its motor toward -x to a junction on the
 base behind the motor plate, its cable along the base's back edge on an adhesive HT_MB3A and on into the chain cables'
 foot clip, then to the board's back edge; X's lead leaves its motor toward the front to a junction on the right
-upright's front face, its cable down that face onto HT_MB4As along the base's right side and front edge (the base 10mm
-wider at the front for them), in front of Y's bed, and back up to the board's front edge.
+upright's front face, its cable down that face onto four HT_MB4A along the base's right side and front edge (the base
+10mm wider at the front for them), in front of Y's bed, and back up to the board's front edge.
 
 The cutter and the floors. Z's cradle sits for the cutter chosen (`end_mill`, C3D_201 here): the cutter's stickout in
 the ERM11 less the #201's 45.5mm moves the cradle along Z's plate (lib/router_parts.py's `cradle_x`), so a #102
@@ -88,7 +94,7 @@ spoilboard at Z's low end as the #201 does. Y's and Z's beds bolt down with M5x1
 into the base's taps or X's plate's, and the same screw takes a 6mm T-nut in a 20-series slot (5.8mm of thread) if a
 copy stands its beds on extrusions.
 
-What it passes (285 checks; one warning, chain-separator, allowed). turns over the three axes, each pair along each
+What it passes (309 checks; one warning, chain-separator, allowed). turns over the three axes, each pair along each
 slide in turn, the cutter allowed 2mm into the spoilboard (closest: X's plate to its bed 2mm, Y's table over its
 motor 1.8mm; the cutter goes 1mm into the board), X's drag chain re-solved at every step, its lower run resting on the
 beam (its tray) and the riser holding its moving bracket (its mount: each proved clear of the chain's whole sweep
@@ -103,12 +109,13 @@ screw_fits and reach on every bought part's screws (rails, carriages, nuts, BK10
 clamp screws, the board) and the router's own (the riser's and the mast's M4 among them). The NEMA 23 card on each
 motor plate. feet_ok: 9.3 to 10.3kg on each of five feet, within their 8 to 12kg, three under the gantry at the back
 where the centre of mass is (64mm behind the middle): six would carry 6 to 10kg each, under the window. cables_ok over
-the three axes, twelve rules on each of the seven cables, six on the chain and W2's five on each of the seven clips:
+the three axes, fourteen rules on each of the seven cables, six on the chain and five on each of the nine clips (W2):
 every stop on its part (each clip on its face by construction, the cable at its axis; each junction 2.75 to 5.15mm off
 its face; each terminal 2mm off the board, jointed to its tray) and every still span clear of the still frame; the
 spindle's span over Z at k_moving (R49.5: k·d + d/2), 76.2mm of slack at its shortest (-o z_pos=40mm), its longest at
--o z_pos=-40mm; every other span at k_fixed (R30.25 to R42, the chain cables' shared span R53: 5·9 + 16/2), nothing
-moving its ends apart, the slack on the terminal and moving spans alone; each clip fits its bundle (16mm in the two
+-o z_pos=-40mm; every other span at k_fixed (R30.25 to R42, the chain cables' shared spans R53: 5·9 + 16/2), nothing
+moving its ends apart, the slack on the terminal and moving spans alone; every still span within the IET's 250mm
+horizontal or 400mm vertical (d ≤ 9mm), each first clip at least 25mm from its terminal (NASA); each clip fits its bundle (16mm in the two
 the chain cables share, on HT_T50R ties), each MB4A tapped M3 6mm deep (2·d), the MB3A's few grams within the 63g
 3M's rule gives its 19mm base; each lead reaches (172.8, 171.2 and 123.6mm of its
 300mm); 2.8A
@@ -318,6 +325,11 @@ class XStage(Stage):
         self.mast = CableMast().at(self.pos, 0 * mm, 0 * mm)
         # W2: the spindle cable's clip under the mast's shelf, straight over the spindle (screwed into the 8mm shelf)
         self.sp_clip = Clip("HT_MB4A", on=self.mast, face="-y", at=xyz(x=-40 * mm, z=84 * mm), along="z", fix="screw")
+        # W2 Task 8: the chain cables' first shared clip, on the beam's top between the chain's fixed end and the left
+        # upright, so neither span from the chain to the upright runs over 250mm (span's proposal had no face under
+        # the span's middle, off the beam's back edge)
+        self.beam_clip = Clip("HT_MB4A", on=self.bed, face="+y", at=xyz(x=-100 * mm, z=CHAIN_Z), along="x",
+                              fix="screw")
 
     def extra_carried(self):
         return [self.z, self.riser, self.mast]
@@ -334,6 +346,7 @@ class XStage(Stage):
         self.port("riser", self.riser)
         self.port("mast", self.mast)
         self.port("sp_clip", self.sp_clip)  # W2: the root's spindle cable passes it
+        self.port("beam_clip", self.beam_clip)  # W2 Task 8: and both chain cables this one
         self.port("z_motor", self.z.motor)  # W1: its lead is a cable's end at the root (A1: exported level by level)
 
     def extra_checks(self):
@@ -411,13 +424,13 @@ class Router(Assembly):
         self.z_lead = Cable("LEAD_23HS22", ends=(self.x.z_motor.lead, self.x.riser.z_join))
         # W2: Z's and the spindle's cables share two HT_MB4A, down the left upright's inner face and on the base at
         # its foot: a 16mm bundle (9 + 7mm, Glenair) on HT_T50R ties, their shared spans at R53
-        self.drop = Clip("HT_MB4A", on=self.left, face="+x", at=xyz(y=225 * mm, z=300 * mm), along="z", fix="screw")
+        self.drop = Clip("HT_MB4A", on=self.left, face="+x", at=xyz(y=205 * mm, z=285 * mm), along="z", fix="screw")
         self.foot = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=UP_L + 30 * mm, y=140 * mm), along="y",
                          fix="screw")
         self.z_cable = Cable("CF10_4X05C", ends=(self.x.riser.z_join, self.tray.z_motor),
-                             via=[self.x.chain, self.drop, self.foot])
+                             via=[self.x.chain, self.x.beam_clip, self.drop, self.foot])
         self.sp_cable = Cable("CF10_4G15C", ends=(self.x.spindle.lead, self.tray.spindle), current=10.4 * A,
-                              via=[self.x.sp_clip, self.x.chain, self.drop, self.foot])
+                              via=[self.x.sp_clip, self.x.chain, self.x.beam_clip, self.drop, self.foot])
         # W1 Step 7: X's and Y's motors' stock leads to junctions by them, CF9_4X05 extensions on to the board: X's
         # from the right upright's front face along the base's right side and front edge to the board's front edge,
         # Y's along the base's back edge behind its motor plate and forward beside the chain cables
@@ -431,8 +444,11 @@ class Router(Assembly):
                              along="y", fix="screw")
         self.x_left = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-180 * mm, y=FRONT_RUN), along="x",
                            fix="screw")
+        # W2 Task 8: span's proposal, pasted as offered (its span from x_corner to x_left 424.5mm, over 250mm)
+        self.x_cable_c1 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=46.2 * mm, y=-255.6 * mm), along="x",
+                               fix="screw")
         self.x_cable = Cable("CF9_4X05", ends=(self.x.mplate.x_join, self.tray.x_motor),
-                             via=[self.x_drop, self.x_corner, self.x_left])
+                             via=[self.x_drop, self.x_corner, self.x_cable_c1, self.x_left])
         self.y_lead = Cable("LEAD_23HS22", ends=(self.y.motor.lead, self.base.y_join))
         self.y_back = Clip("HT_MB3A", on=self.base, face="+z", at=xyz(x=-175 * mm, y=BACK_RUN - 4.5 * mm), along="x")
         self.y_cable = Cable("CF9_4X05", ends=(self.base.y_join, self.tray.y_motor), via=[self.y_back, self.foot])
```


- [ ] **Step 4: Run them and the run-also list.** `uv run pytest tests/mech/test_w2_spans.py tests/parts/test_w2_spans_units.py tests/parts/test_fuzz_w2_spans.py tests/mech/test_fuzz_w2_spans.py tests/mech/test_w2_check_cache.py tests/mech/test_w1_chain_rules.py tests/mech/test_w1_span_seats.py tests/test_w1_discovery.py tests/mech/test_w2_clip.py tests/mech/test_w2_clip_rules.py tests/mech/test_w2_bundle.py tests/test_check_cache.py -q -p no:randomly`, then `uv run pytest tests/test_router.py tests/test_plotter.py -q -p no:randomly`. Expected: all pass.

- [ ] **Step 5: The budget, back to back.** In `examples/router`, with `rm -rf .aicad/cache` before each: `AICAD_TIMING=1 uv run aicad build parts/router.py --no-skills --brief` on this branch and on master (a detached worktree), alternating, twice each. Expected: within 15s of master's median (Measured 2: master 43.5s, the prototype 56.4s, +12.9s). Over it: profile the root's `turns` (`check.Swept`'s self time is the cables' re-solving) before going on.

- [ ] **Step 6: Commit.** `W2 Task 8: spans and proposals: span against the IET table capped at FAA's 610mm, lead_in, the proposals checked and pasteable; the router takes them (a clip on the beam's top, one on the front edge)`.

---

### Task 9: Help, the skill, the guide and discovery (model: standard)

Spec §11's help and skill, §13.4.
- **`aicad help clips`** (`aicad.parts.help.clips_text`, a topic after `cables`; MCP `aicad://reference/clips`, named in the server's instructions): the families and their rows, `Clip(...)`'s arguments, the mount by process (its numbers `mount_plan`'s own), the cable's height and its path (R = k·d + D/2, the slack), bundles and slots, the checks and their thresholds, proposals (`PROPOSAL`, what `span` prints for the worked run with one cable, word for word; a bundle gets none: Decision 26), the export, the cheapest missing measurement (print a 6.4mm hole over a 3mm web and a tie slot each way up, pull a fir tree and a T50R out of each), and a worked run (`CLIP_EXAMPLE`: two cables sharing a screwed `HT_MB4A`, built clean by the tests).
- **`aicad help cables`** points to it: via takes catalogue clips; the seated paragraph says a catalogue clip sits by construction and a bare clip's port is d/2 off its face because aicad knows no clip there to lift it; the slack on terminal and moving spans; `span=`; k·d + d/2 on the centre line; the cut's taut, clips and lanes terms.
- **The skill**: `building-mechanisms`' `cables` item holds every cable with catalogue clips, `along` the way the cable runs, cables that run together sharing a clip, span's proposals pasted; its table and "sounds like" rows; its router line (49.5kg, nine clips, 309 checks). `resources/sounds-like.md` gains a row.
- **The guides**: `docs/guide/cables.md` gains a Clips section and its example drops W1's bare clips (`self.left.z_top` is gone from the router); `examples.md`, `router.md`, `claude-code.md` (the resource), `README.md`'s guide line.
- **The catalogue line of a row with no dimensions** (`TIE_SLOT`) names its source (`ClipSpec.source_text` falls back to its own `source`).

**Files:**
- Modify: `src/aicad/parts/help.py` (`clips_text`, `CLIP_EXAMPLE`, `PROPOSAL`, `_rows`, `_clips`; `cables_text`'s paragraphs), `src/aicad/help_pages.py` (the topic), `src/aicad/mcp_server.py` (`CLIPS_URI`, the resource, the instructions), `src/aicad/parts/clip_data.py` (`ClipSpec.source_text`, `TIE_SLOT`'s source), `src/aicad/skills/building-mechanisms/SKILL.md`, `src/aicad/skills/building-mechanisms/resources/sounds-like.md`, `docs/guide/cables.md`, `docs/guide/examples.md`, `docs/guide/router.md`, `docs/guide/claude-code.md`, `README.md`.
- Create (tests): `tests/test_w2_discovery.py`, `tests/parts/test_fuzz_w2_discovery.py`.
- Edit (W2 Task 9): `tests/test_w1_discovery.py` (the slack's words, "5%, on its terminal and moving spans"; the d/2 seat is a bare clip's).
- Run also: `tests/test_skills.py`, `tests/test_help_discovery.py`, `tests/test_help_find_discovery.py`, `tests/test_help_names_discovery.py`, `tests/test_mcp.py`, `tests/test_guides.py`, `tests/test_guide_pointers.py`, `tests/test_skill_pointers.py`, `tests/test_catalog_discovery.py`, `tests/parts/test_w2_catalog.py`.

**Interfaces:**
- *Consumes:* Tasks 2 to 8.
- *Produces:* the `clips` topic and resource; the skill's item. Task 10's after-probe agent finds W2 through them.

- [ ] **Step 1: Write the failing tests.**

Create `tests/parts/test_fuzz_w2_discovery.py`:

```python
"""Fuzzing W2's discovery (spec §13.4, pure): every refusal names its fix.

- A mount aicad refuses (any row, fixing, process, wall and slot) says why and names what to do instead: a catalogue row
  that takes it, a fix= to give, or the feature to add (a thicker boss, a pocket); never a bare "no".
- Every catalogue row says where its sizes come from (TIE_SLOT, with none of its own, too)."""
import re

from hypothesis import given
from hypothesis import strategies as st

from aicad.parts import CLIPS, TIES
from aicad.parts import clip_rules as clr

FIXES = re.compile("|".join([*map(re.escape, CLIPS), r"fix=", r"boss", r"thicker", r"pocket", r"a screw base",
                             r"an adhesive", r"a T-slot clip", r"a bought clip"]))


@given(st.sampled_from(sorted(CLIPS)), st.sampled_from([None, "adhesive", "screw", "both"]),
       st.sampled_from(["fdm", "cnc", "sls"]), st.floats(0.0, 40.0), st.sampled_from([None, 6.0, 8.0, 10.0]),
       st.sampled_from(sorted(TIES)))
def test_every_refused_mount_names_its_fix(name, fix, process, wall, slot, tie):
    spec = CLIPS[name]
    plan = clr.mount_plan(spec, fix, TIES[tie] if spec.family == "tie_slot" else None, process, wall, slot=slot,
                          allowance=0.2, bundle=9.0)
    if plan.refused is None:
        assert plan.words, (name, fix, process, wall, slot)  # what it cut, said
        return
    reason, _, fix_text = plan.refused.rpartition(": ")
    assert reason and FIXES.search(fix_text), plan.refused


@given(st.sampled_from(sorted([*CLIPS, *TIES])))
def test_every_catalogue_row_names_its_source(name):
    item = CLIPS.get(name) or TIES[name]
    assert item.source_text, name
```

Create `tests/test_w2_discovery.py`:

```python
"""W2's discovery (spec §11, §13.4): `aicad help clips` and its MCP resource, its numbers the code's and its worked run
built clean, its proposal what span prints; the catalogue finds clips and ties by an agent's words; `aicad help
cables`, the skill and the guides point to it."""
import contextlib
import io
from pathlib import Path

import pytest

from aicad import build
from aicad.cli import main
from aicad.help_pages import TOPICS, topic_text
from aicad.parts import cable_rules as cr
from aicad.parts import clip_rules as clr
from aicad.parts.help import CLIP_EXAMPLE, PROPOSAL, cables_text, clips_text

REPO = Path(__file__).parent.parent
GUIDE = REPO / "docs" / "guide"


def _cli(*argv) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert main(list(argv)) == 0
    return out.getvalue()


def _flat(text: str) -> str:
    return " ".join(text.split())


def _run(source: str = CLIP_EXAMPLE):
    scope: dict = {}
    exec(compile(source, "<clips help>", "exec"), scope)
    return scope["Run"]()


def test_help_clips_is_a_topic_after_cables():
    names = [name for name, _, _ in TOPICS]
    assert names.index("clips") == names.index("cables") + 1
    assert _cli("help", "clips").rstrip("\n") == clips_text() == topic_text("clips")
    assert all(len(line) <= 120 for line in clips_text().splitlines())


def test_the_pages_numbers_are_the_codes():
    """The research's numbers, each read from the code: Glenair's 16.9 and 16.0mm, R49.5 and R53, the 3M area rule's
    63 and 138g, the tie slots' 2.9 x 1.5 and 5 x 1.7mm, IET's rows and FAA's 610mm, NASA's 25mm, the sag."""
    text = _flat(clips_text())
    for words in ("9 + 7 + 7mm make 16.9mm, 9 + 7mm 16.0mm", "R53 for the 9mm cable at 5·d in the 16mm bundle",
                  "R49.5 for a 9mm cable at 5·d", "63g on a 19mm base, 138g on 28mm", "57cm² per kg",
                  "2.9 x 1.5mm for HT_T18R, 5 x 1.7mm for HT_T50R", "9mm 250/400", "capped at FAA's 610mm",
                  "under 12.7mm 25mm", "5% of 300mm sags 41mm against FAA's 12.7mm", "over 95% warns clip-fit",
                  "a 6.5mm hole (6.5, its window's middle) and a 10.9mm pocket counterbored up from the back face, "
                  "8.5mm deep, leaving a 3.5mm web", "a 6.6mm hole (6.4, its window's middle, + 0.2mm [fits] hole)",
                  "3mm or under"):
        assert words in text, words
    assert f"{clr.bundle_d([9, 7, 7]):.1f}" == "16.9" and cr.free_radius(5, 9) == 49.5


def test_the_page_names_every_family_and_row():
    from aicad.parts.clip_data import CLIPS, FAMILIES

    text = _flat(clips_text())
    for family in FAMILIES:
        assert f"{family} " in text or f"{family}:" in text, family
    for name in CLIPS:
        assert name in text, name


def test_the_page_offers_the_cheapest_missing_measurement():
    text = _flat(clips_text())
    assert "Print a 6.4mm hole over a 3mm web, and a tie slot, each way up" in text
    assert "pull a fir tree (HT_157_04130) and a T50R out of each" in text


def test_the_mcp_serves_the_page():
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import CLIPS_URI, INSTRUCTIONS, create_server

    [served] = list(anyio.run(create_server().read_resource, CLIPS_URI))
    assert served.content == clips_text() and CLIPS_URI in INSTRUCTIONS


def test_the_pages_worked_run_builds_clean():
    """Two cables sharing one screwed HT_MB4A: every cables_ok rule passes (fourteen each, five on the clip), no
    warning; each span is within IET's 250mm."""
    result = build(_run())
    names = [c.name for c in result.checks]
    assert sum(n.startswith("cables_ok(") for n in names) == 33, names
    assert all(c.passed and c.warns is None for c in result.checks), \
        [(c.name, c.message) for c in result.checks if not c.passed or c.warns]
    assert not [d for d in result.diagnostics if d.level in ("error", "warning")]
    spans = {c.name: c.message for c in result.checks if c.name.endswith(": span")}
    assert all("211.1mm of 250mm" in m for m in spans.values()), spans


def test_the_pages_proposal_is_what_span_prints():
    """The run with one cable (its motor cable and clip left out, its ports at 4.7 + 9/2) fails span with the page's
    lines, word for word; and with its two cables at the bundle's height it gets none, as the page says."""
    lines = [line for line in CLIP_EXAMPLE.splitlines() if "self.mid = Clip" not in line
             and "self.motor = Cable" not in line]
    one = "\n".join(lines).replace(", via=[self.mid]", "").replace("AXIS = 4.7 + 16.0 / 2", "AXIS = 4.7 + 9.0 / 2")
    span = {c.name: c for c in build(_run(one)).checks}["cables_ok(spindle): span"]
    assert not span.passed and span.message.startswith(" ".join(line.strip() for line in PROPOSAL)), span.message
    both = "\n".join(line for line in CLIP_EXAMPLE.splitlines() if "self.mid = Clip" not in line)
    span = {c.name: c for c in build(_run(both.replace("via=[self.mid]", "via=[]"))).checks}["cables_ok(spindle): span"]
    assert not span.passed and "no face under it within its clip's axis height" in span.message, span.message
    assert "no face under it within its clip's axis height" in _flat(clips_text())


@pytest.mark.parametrize("query, words", [
    ("clip", ("HT_MB4A", "HT_157_04130", "RICHCO_N6", "TIE_SLOT")),
    ("tie mount", ("HT_MB3A", "HT_MB4A")),
    ("tie", ("HT_T50R", "HT_T18R")),
    ("fir tree", ("HT_157_04130",)),
])
def test_the_catalogue_finds_them(query, words):
    text = _cli("catalog", query)
    for word in words:
        assert word in text, (query, word)


def test_every_catalogue_line_names_its_source():
    """A row with no dimensions of its own (TIE_SLOT: sized from its tie) still says where its sizes come from."""
    text = _cli("catalog", "clip", "TIE_SLOT")
    assert "source aicad's own printed tie slot" in text, text


def test_help_cables_points_to_it():
    text = _flat(cables_text())
    assert "catalogue Clips, aicad help clips" in text and "k_fixed·d + d/2 on its centre line" in text
    assert "for aicad knows no clip there to lift it: the cable lies on the face" in text
    assert "span= the most a still span may run between supports" in text


def test_the_skill_and_the_guides_point_to_it():
    skill = _flat(_cli("skill", "building-mechanisms"))
    assert "every cable held by catalogue clips" in skill and "aicad help clips" in skill
    assert "span's proposals pasted" in skill and "sharing a clip" in skill
    assert len(_cli("skill", "building-mechanisms").splitlines()) <= 130
    cables = (GUIDE / "cables.md").read_text(encoding="utf-8")
    assert "\n## Clips\n" in cables and "`uv run aicad help clips`" in cables
    assert "self.left.z_top" not in cables  # W1's bare clips, gone from the router
    assert "aicad://reference/clips" in (GUIDE / "claude-code.md").read_text(encoding="utf-8")
```

In `tests/test_w1_discovery.py`:

```diff
diff --git a/tests/test_w1_discovery.py b/tests/test_w1_discovery.py
index b7b9de92..d22e278e 100644
--- a/tests/test_w1_discovery.py
+++ b/tests/test_w1_discovery.py
@@ -43,7 +43,8 @@ def test_the_pages_numbers_are_the_codes():
     # W1 fix batch 3 (Task 11 review, minor 3): the whole table, as the cut list gives it
     assert "+25 to 305mm, +51 to 1524mm, +102 to 3048mm, +152 to 7620mm, +5% beyond, all -0" in text
     assert f"within {cr.CLAMP_MAX.value:g}·d of the bracket" in text and f"over {100 * cr.FILL_MAX.value:g}%" in text
-    assert "d + max(0.1·d, 1mm)" in text and "slack=0.05" in text and "5%, on free spans only" in text
+    # W2 Task 9: slack on a cable's terminal and moving spans only (W2 spec §6: a still span between supports is taut)
+    assert "d + max(0.1·d, 1mm)" in text and "slack=0.05" in text and "5%, on its terminal and moving spans" in text
     for words in ("Cable(\"CF10_4X05C\"", "Cable(\"LEAD_23HS22\"", "yield from cables_ok(self, by=[x, y, z])",
                   "clamps=(fixed, moving)", "self.allow(\"chain-separator\"", "--format cables", "--no-checks",
                   "pipx install wireviz", "A worked axis"):
@@ -99,7 +100,8 @@ CHAIN_CABLE = 'Cable("CF10_4X05C", ends=(self.carriage.join, self.base.terminal)
 
 def test_the_page_says_what_seated_and_clear_ask():
     text = _flat(cables_text())
-    for words in ("seated (every stop on its part, above)", "a clip's port is the cable's centre, d/2 off the face",
+    # W2 Task 9: the d/2 seat is a bare clip's (a catalogue clip gives the cable its own height, W2 spec §4)
+    for words in ("seated (every stop on its part, above)", "a bare clip's port is the cable's centre, d/2 off the face",
                   f"up to {cr.SEAT_CLIP.value:g}mm more, aicad's own", "within its allowance of the part it sits on",
                   "the board, jointed to the tray, counts as their part", "clear (each free span, as built, no more "
                   f"than {cr.CONTACT.value:g}mm", "a cable lying on a face passes, one through the frame fails",
```


- [ ] **Step 2: Run them.** `uv run pytest tests/test_w2_discovery.py tests/parts/test_fuzz_w2_discovery.py tests/test_w1_discovery.py -q -p no:randomly`. Expected: `clips_text` missing; the W1 page's new words absent.

- [ ] **Step 3: Implement.**

In `src/aicad/parts/clip_data.py`:

```diff
diff --git a/src/aicad/parts/clip_data.py b/src/aicad/parts/clip_data.py
index ceca2aef..75b46c9c 100644
--- a/src/aicad/parts/clip_data.py
+++ b/src/aicad/parts/clip_data.py
@@ -222,6 +222,11 @@ class ClipSpec(_BoughtIn):
     reopenable: bool = False
     source: str = field(default="", compare=False)
 
+    @property
+    def source_text(self) -> str:
+        """Its values' sources; a row with none (TIE_SLOT: sized from its tie) its own `source`."""
+        return super().source_text or self.source
+
     def __post_init__(self):
         source = caller_source()
         _name(self, "ClipSpec", source)
@@ -489,7 +494,7 @@ CLIPS = {c.name: c for c in (
     _tslot("MISUMI_HFCN5", 6, 18, 14, MISUMI), _tslot("MISUMI_HFCN6", 8, 25, 19, MISUMI),
     _tslot("MISUMI_HFCC5", 6, 18, 14, MISUMI, bore=12, h_src=AICAD_HFCC),
     _tslot("MISUMI_HFCC6", 8, 25, 19, MISUMI, bore=16, h_src=AICAD_HFCC),
-    ClipSpec("TIE_SLOT", "tie_slot", material="printed"),
+    ClipSpec("TIE_SLOT", "tie_slot", material="printed", source=f"{AICAD_TIE_SLOT} (typical)"),
 )}
 
 
```

In `src/aicad/parts/help.py`:

```diff
diff --git a/src/aicad/parts/help.py b/src/aicad/parts/help.py
index ad8b5d75..e9d191c6 100644
--- a/src/aicad/parts/help.py
+++ b/src/aicad/parts/help.py
@@ -248,14 +248,19 @@ _CABLES = (
         "the terminal there (JST_XH, FERRULE_05: aicad catalog terminal), its allowance in the cut; a motor's, a "
         "spindle's or a servo's own lead port takes none, and a port with no hardware= takes "
         f"{cable_data.PLAIN_END.value:g}mm (typical).", more="    "),
-    "  via: clips (frame ports, n the way the cable runs: aicad passes each the way that turns it less) and the",
-    "    DragChains it rides, in order from ends[0]. A chain's own brackets (chain.moving, chain.fixed) are no end or",
-    "    clip: they roll with the chain. Ride it with via=[chain], and end the cable beside the bracket (a junction on",
-    "    the carriage, a terminal on the frame). A port at any depth, exported level by level (aicad help addressing):",
-    "    a waypoint behind a child that does not export it is bad-cable, naming the export to add.",
     *_wrapped(
-        "Each stop sits on its part (the seated rule): a clip's port is the cable's centre, d/2 off the face the "
-        f"cable is tied to (and up to {cr.SEAT_CLIP.value:g}mm more, aicad's own); a terminal's port is where the "
+        "via: clips (catalogue Clips, aicad help clips; or bare frame ports, n the way the cable runs: aicad passes "
+        "each the way that turns it less) and the DragChains it rides, in order from ends[0]. Hold a cable with "
+        "catalogue clips: each draws itself, cuts its mount and knows its height. A chain's own brackets "
+        "(chain.moving, chain.fixed) are no end or clip: they roll with the chain. Ride it with via=[chain], and end "
+        "the cable beside the bracket (a junction on the carriage, a terminal on the frame). A port at any depth, "
+        "exported level by level (aicad help addressing): a waypoint behind a child that does not export it is "
+        "bad-cable, naming the export to add.", more="    "),
+    *_wrapped(
+        "Each stop sits on its part (the seated rule): a catalogue clip holds the cable at its own height (H + D/2 "
+        "over a base, a bore's centre), so it sits by construction; a bare clip's port is the cable's centre, d/2 off "
+        "the face the cable is tied to, for aicad knows no clip there to lift it: the cable lies on the face (and up "
+        f"to {cr.SEAT_CLIP.value:g}mm more, aicad's own); a terminal's port is where the "
         "cable enters it, within its allowance of the part it sits on; a junction's likewise. A board's terminals "
         "are ports of its tray: the board, jointed to the tray, counts as their part. The parts a stop sits on (its "
         "own and those jointed to it that the same motions move) are one rule for every check: turns never sweeps "
@@ -264,10 +269,13 @@ _CABLES = (
         "swept against them where they move apart (a carriage holding a junction that runs into the same cable's "
         "span along the base fails turns), and read by clear as built where they never do (a span lying along "
         "another clip's upright passes).", more="    "),
-    f"  slack={cr.SLACK.value:g} ({cr.SLACK_TYPICAL.title}'s {100 * cr.SLACK.value:g}%, on free spans only), "
-    "loop= a service loop (none by",
-    "    default: no standard gives one), length= a cable already cut, current= its current in amps (10.4*A: aicad's",
-    "    A) where no motor at its ends, or at a cable joined to it through a junction, gives them.",
+    *_wrapped(
+        f"slack={cr.SLACK.value:g} ({cr.SLACK_TYPICAL.title}'s {100 * cr.SLACK.value:g}%, on its terminal and moving "
+        "spans: a still span between two supports is taut, as FAA puts it, since 5% there sags past its 12.7mm), "
+        "span= the most a still span may run between supports where you know better than IET's row (never past "
+        "FAA's 610mm: aicad help clips), loop= a service loop (none by default: no standard gives one), length= a "
+        "cable already cut, current= its current in amps (10.4*A: aicad's A) where no motor at its ends, or at a "
+        "cable joined to it through a junction, gives them.", more="    "),
     "  The cables (aicad catalog cable): igus chainflex CF9, CF10, CF5, CF130.UL and LAPP's FD, each with its od, its",
     "    bend factors moving and fixed and its g/m; a stepper's stock lead (LEAD_17HS19, LEAD_23HS22: Nema(...,",
     "    lead=)). Your own: CableSpec(name=\"MY_CABLE\", od=6*mm, cores=4, k_moving=7.5, k_fixed=4, source=\"its",
@@ -275,8 +283,10 @@ _CABLES = (
     "",
     "The path",
     *_wrapped(
-        "Each free span (between two stops) is the shortest arc-line-arc at the cable's bend radius: k_fixed·d where "
-        "no motion moves its ends apart, k_moving·d where one does (it flexes every stroke). A span that can't turn "
+        "Each free span (between two stops) is the shortest arc-line-arc at the cable's bend radius: k_fixed·d + d/2 "
+        "on its centre line where no motion moves its ends apart, k_moving·d + d/2 where one does (it flexes every "
+        "stroke): the maker's k·d read to the cable's inner surface (Nexans), D/2 a bundle's on a span cables share "
+        "(aicad help clips). A span that can't turn "
         "there is the turn rule's error, naming the span, the pose and the room it needs (a stock lead's 10·d is "
         "aicad's choice, so its turn only warns, cable-turn). Such a span has no length, for aicad never counts its "
         "chord: length fails on it, and reaches for a stock lead or a cable with length=, whatever is allowed. In a "
@@ -339,7 +349,9 @@ _CABLES = (
     "  A warning is allowed by its code, in build(): self.allow(\"chain-separator\", reason=\"...\").",
     "",
     *_wrapped(
-        "The cut: L_cut = ceil10(L_free,max·(1 + s) + L_chain + bracket to clamp + the ends' allowances + loops), "
+        "The cut: L_cut = ceil10(L_free,max·(1 + s) + L_taut + L_chain + bracket to clamp + the straights through "
+        "clips and lanes in shared ones + the ends' allowances + loops), L_free the terminal and moving spans, "
+        "L_taut the still spans between supports, "
         f"never rounded down, with IPC/WHMA-A-620's band ({_bands()}, all -0).", indent=""),
     f"The research's run (550mm of free span at its worst, a 500mm chain, a JST_XH's {_ENDS[0]:g} and a FERRULE_05's "
     f"{_ENDS[1]:g}):",
@@ -377,3 +389,197 @@ def cutting_text() -> str:
 def cables_text() -> str:
     """`aicad help cables` (W1; no trailing newline)."""
     return "\n".join(_CABLES)
+
+
+# W2: `aicad help clips`, its worked run built by tests/test_w2_discovery.py
+CLIP_EXAMPLE = '''from aicad import Assembly, Box, Datum, Part, mm, xyz
+from aicad.parts import FERRULE_15, JST_XH, Cable, Clip, cables_ok
+
+AXIS = 4.7 + 16.0 / 2  # the two cables' axis in an HT_MB4A: its height H + their bundle's D / 2 (aicad lays it there)
+
+
+class Base(Part):
+    """A 12mm 6061 plate: two junctions on a post at its +x end and two ferrules into a block at its -x end, 450mm
+    apart, each port 5mm off its post and at the clip's axis height, so the run stays level."""
+
+    process = "cnc"
+    material = "aluminium_6061"
+
+    def build(self):
+        self.body = Box(600 * mm, 160 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
+        self.post = Box(10 * mm, 40 * mm, 30 * mm).at(235 * mm, 0 * mm, 0 * mm)
+        self.block = Box(10 * mm, 40 * mm, 30 * mm).at(-235 * mm, 0 * mm, 0 * mm)
+        for i, y in enumerate((-6, 6)):
+            setattr(self, f"j{i}_frame", Datum.frame(at=(225 * mm, y * mm, AXIS * mm), normal="-x"))
+            self.port(f"j{i}", getattr(self, f"j{i}_frame"), hardware=JST_XH)
+            setattr(self, f"t{i}_frame", Datum.frame(at=(-225 * mm, y * mm, AXIS * mm), normal="+x"))
+            self.port(f"t{i}", getattr(self, f"t{i}_frame"), hardware=FERRULE_15)
+
+
+class Run(Assembly):
+    def build(self):
+        self.base = Base()
+        # without it each cable's one span runs 450mm, over the 250mm of IET's row: span fails
+        self.mid = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")
+        self.spindle = Cable("CF10_4G15C", ends=(self.base.j0, self.base.t0), via=[self.mid])
+        self.motor = Cable("CF10_4X05C", ends=(self.base.j1, self.base.t1), via=[self.mid])
+
+    def checks(self):
+        yield from cables_ok(self, by=[])
+
+
+__main_part__ = Run
+'''
+
+
+# What span prints for the worked run with one cable (tests/test_w2_discovery.py builds it and compares)
+PROPOSAL = (
+    "  fix: add a clip on base's +z face: self.spindle_c1 = Clip(\"HT_MB4A\", on=self.base, face=\"+z\",",
+    "  at=xyz(x=0*mm, y=-6*mm), along=\"x\", fix=\"screw\"), then self.spindle_c1 in spindle's via after self.base.j0",
+    "  (checked: its mount, the spans it makes, clear).",
+)
+
+
+def _rows(family: str) -> str:
+    """The catalogue's rows of `family`, by name."""
+    from aicad.parts.clip_data import CLIPS
+
+    return ", ".join(c.name for c in CLIPS.values() if c.family == family)
+
+
+def _clips() -> tuple:
+    """The page's lines: built on first use, so `aicad help` lists topics without importing the clip modules."""
+    from aicad.parts import clip_rules as clr
+    from aicad.parts.clip_data import CLIPS, HT_157_04130, HT_T18R, HT_T50R
+
+    m = clr.mount_plan(HT_157_04130, None, None, "cnc", 12.0)
+    printed = clr.mount_plan(CLIPS["HT_151_00229"], None, None, "fdm", 6.0, allowance=0.2)
+    t50, t18 = clr.tie_slot(HT_T50R.width.value, HT_T50R.thickness.value), \
+        clr.tie_slot(HT_T18R.width.value, HT_T18R.thickness.value)
+    rows = ", ".join(f"{d:g}mm {h:g}/{v:g}" for d, h, v in clr.IET_ROWS)
+    lead = ", ".join(f"under {u:g}mm {a:g}mm" for u, a in clr.LEAD_IN[:-1]) + f", else {clr.LEAD_IN[-1][1]:g}mm"
+    return (
+        "aicad clips: cable clips and their mounts (aicad.parts.Clip; aicad catalog clip, aicad catalog tie)",
+        "",
+        "A clip is a bought part declared in one line on its host's face: name its row, its host, the face, a point",
+        "on it and the way the cable runs. aicad draws it, cuts its mount in the host by the host's process, picks its",
+        "tie and lays the cable through it at its own height. Hold every cable with catalogue clips, never a part of",
+        "your own with a port.",
+        "  self.mid = Clip(\"HT_MB4A\", on=self.base, face=\"+z\", at=xyz(x=0*mm, y=0*mm), along=\"x\", fix=\"screw\")",
+        "  self.spindle = Cable(\"CF10_4G15C\", ends=(self.base.j0, self.base.t0), via=[self.mid])",
+        *_wrapped(
+            "on: a direct child part of the assembly declaring the clip (its mount is a Cut of that part); a clip for "
+            "a sub-assembly's part goes in its build(), exported (self.port(\"drop\", self.drop)). face: the host's "
+            "planar face by its outward normal, in the host's axes (\"+z\", \"-y\"). at: a point in the host's axes "
+            "(xyz(x=..., y=...), the one along the normal left out), or a frame port, projected onto the face. along: "
+            "the axis the cable runs on, in the face's plane (\"x\", \"y\", \"z\" or a vector); the sense is "
+            "whichever turns the cable less. tie: a tie-based row's tie (default its own, else the widest catalogue "
+            "tie within its G). fix: a base's fixing, \"adhesive\" (an adhesive row's default), \"screw\" (through "
+            "its fixing hole, the screw from aicad's clearance table) or \"both\". Assigned as self.mid, it registers "
+            "its mount as mid_mount, a cut of its host. It moves with its host, has no mass and joins nothing in "
+            "holds. A refusal is bad-clip, at the Clip line, naming the fix.", more="    "),
+        "",
+        "The families (aicad catalog clip; aicad catalog tie for the ties):",
+        *(line for family, words in (
+            ("push", " (a fir tree, an arrowhead, a push button into a hole)"),
+            ("adhesive_base", " (a tie mount on tape, with a fixing hole)"), ("screw_base", ""),
+            ("adhesive_clip", " (a one-piece clip on tape, no tie)"), ("p_clip", " (a P- or D-clip, screwed)"),
+            ("edge", " (on a sheet's edge)"), ("t_slot", " (into an extrusion's slot)"))
+          for line in _wrapped(f"{family}{words}: {_rows(family)}", more="    ")),
+        "  tie_slot (two slots printed into the part, a tie through them): TIE_SLOT",
+        "  Your own: ClipSpec(name=\"MY_BASE\", family=\"adhesive_base\", footprint=(20*mm, 20*mm), height=4*mm,",
+        "    tie_max=4.8*mm, source=\"its datasheet\"): a field its family needs is refused if left out, naming it.",
+        "",
+        "The mount, by the host's process (aicad decides it; you never state a hole):",
+        *_wrapped(
+            "push: a hole at its window's middle (+ the [fits] hole allowance printed), and where the wall is thicker "
+            "than the anchor's panel a pocket from the back, leaving a web at the panel's maximum: "
+            f"{HT_157_04130.name} on 12mm 6061 gets {m.words}; HT_151_00229 on a 6mm printed plate {printed.words}. A wall under the "
+            "panel's minimum is refused; a fir tree in a wall deeper than its panel and envelope takes a blind hole.",
+            more="    "),
+        *_wrapped(
+            "screw: tapped in aluminium (d - P, 2·d of thread where the wall gives it; less warns short-engagement, "
+            f"Nord-Lock's 2·d), a clearance hole and a nut behind on sheet ({clr.SHEET_MAX.value:g}mm or under: one "
+            "diameter of thread can't be held), a heat-set insert printed (FDM refuses threads under M5), a T-nut in a "
+            "T-slot. The screws, nuts and inserts go in the cut list's buy block.", more="    "),
+        *_wrapped(
+            "adhesive: no feature; its footprint must lie on its face (3M: the tape \"will not flow to fill gaps\"). "
+            f"tie_slot: printed only, two slots the tie plus {clr.SLOT_WIDE.value:g} x {clr.SLOT_HIGH.value:g}mm "
+            f"({t18[0]:g} x {t18[1]:g}mm for HT_T18R, {t50[0]:g} x {t50[1]:g}mm for HT_T50R), a bundle's width apart, "
+            f"a bridge at least {clr.BRIDGE_MIN.value:g}mm over the channel. t_slot and edge: no feature.",
+            more="    "),
+        "",
+        "The cable's height and its path",
+        *_wrapped(
+            "A clip gives the cable its height: its cable port is the axis at its seat, H + D/2 over the face for a "
+            "row the cable rests on (a base, a push mount, a tie slot: the tie draws it down), the bore's centre for "
+            "one that holds it (a one-piece clip, a P-clip). The cable runs straight across the clip's width, so the "
+            "seated rule holds by construction and a clip only lengthens the path. A bare clip (a Datum.frame port in "
+            f"via) still works, but aicad knows no height for it: its port is d/2 off the face (the cable lying on it) "
+            f"and up to {cr.SEAT_CLIP.value:g}mm more, which seated checks; a catalogue clip knows its own.",
+            indent=""),
+        *_wrapped(
+            "Arcs on free spans are laid at R = k·d + D/2 on the centre line (the maker's radius to the cable's inner "
+            "surface, Nexans' convention; a chain keeps igus's own): R49.5 for a 9mm cable at 5·d. Slack goes where "
+            f"FAA puts it, on a cable's terminal spans and its moving spans ({100 * cr.SLACK.value:g}%); a still span "
+            f"between two supports is taut, since {100 * cr.SLACK.value:g}% of 300mm sags "
+            f"{cr.sag(300, 300 * cr.SLACK.value):.0f}mm against FAA's {cr.SAG_MAX.value:g}mm.", indent=""),
+        "",
+        *_wrapped(
+            "Bundles: cables that run together share a clip (list it in each one's via). aicad sizes them as one "
+            f"bundle, D by Glenair (9 + 7 + 7mm make {clr.bundle_d([9, 7, 7]):.1f}mm, 9 + 7mm "
+            f"{clr.bundle_d([9, 7]):.1f}mm), on one axis; a span they share turns at the bundle's radius (k·d + D/2: "
+            f"R{cr.free_radius(5, 9, clr.bundle_d([9, 7])):g} for the 9mm cable at 5·d in the 16mm bundle) and is "
+            "swept at D/2, and each cable's cut carries its lane, up to (D - d)/2 off the axis at each shared clip, so "
+            "it is never short. A chain's slots are read, not guessed: the chain's stack line gives each cable's slot "
+            "and where it leaves each bracket, and DragChain.slot(cable, end) is that place as a port, to set a clip "
+            "in line with it "
+            "(Clip(..., at=self.x.chain.slot(\"z_cable\"))); it is never a waypoint.", indent=""),
+        "",
+        "The checks (in cables_ok, per clip and per cable; each names its source and its fix):",
+        *_wrapped(
+            "fits: the bundle within the clip's window, or its tie's (over it fails naming the row that fits; over "
+            f"{100 * clr.FIT_NEAR.value:g}% warns clip-fit; under {100 * clr.SNUG.value:g}% of a P-clip's opening "
+            "warns: wrap tape). tie: the tie within the row's G and the bundle within the tie's range. mount: the "
+            "screw's engagement, the footprint on its face, a printed face off the bed (clip-face) or a push mount's "
+            f"hole across the print (clip-printed). adhesive: 3M's area rule ({clr.AREA_PER_KG.value:g}cm² per kg: "
+            f"{clr.adhesive_capacity(19 * 19):.0f}g on a 19mm base, {clr.adhesive_capacity(28 * 28):.0f}g on 28mm), "
+            "its adhesive's own temperature window, a surface no source tests (clip-adhesive). hold: the steady load "
+            "against the tie's loop strength, as advice; an anchor's grip is refused (no maker publishes one).",
+            more="    "),
+        *_wrapped(
+            f"span: each still span at most its IET row for its smallest member and its orientation ({rows}: d up to, "
+            f"horizontal/vertical mm; a span steeper than {clr.STEEP.value:g}° is vertical), capped at FAA's "
+            f"{clr.SPAN_CAP.value:g}mm; Cable(..., span=400*mm) states another limit, never past "
+            f"{clr.SPAN_CAP.value:g}mm. lead_in: a cable's first clip at least NASA's distance from its terminal "
+            f"({lead}; nearer warns cable-lead-in).", more="    "),
+        "",
+        *_wrapped(
+            "Proposals: a span too long fails with the clips that fix it, each checked (its mount, the spans it makes "
+            "within their limit and turnable, clear) before it is offered, on a face of the assembly's own parts, an "
+            "upward one first, as lines to paste. The worked run below with one cable (its motor cable and its clip "
+            "left out, its ports at 4.7 + 9/2) fails span with:", indent=""),
+        *PROPOSAL,
+        *_wrapped(
+            "Paste it as printed, then list it in the via of each cable running beside it. A proposal sizes its clip "
+            "for its cable alone, at that cable's height: cables already at a bundle's height get none (\"no face "
+            "under it within its clip's axis height\"), so share a clip there by hand.", indent=""),
+        "",
+        *_wrapped(
+            "The export: aicad export --format cables gives each cable's clips from end a, and the buy block lists the "
+            "clips by row, the ties and the screws, nuts and inserts their mounts take.", indent=""),
+        "",
+        *_wrapped(
+            "Not measured yet (the research's cheapest missing measurement): how well a printed part holds a push "
+            "mount or a tie. Print a 6.4mm hole over a 3mm web, and a tie slot, each way up (the hole along the "
+            "layers and across them), then pull a fir tree (HT_157_04130) and a T50R out of each; until then aicad "
+            "warns where a printed mount is pulled across its layers.", indent=""),
+        "",
+        "A worked run (aicad builds it in its tests):",
+        *("  " + line if line else "" for line in CLIP_EXAMPLE.splitlines()),
+    )
+
+
+def clips_text() -> str:
+    """`aicad help clips` (W2; no trailing newline)."""
+    return "\n".join(_clips())
```

In `src/aicad/help_pages.py`:

```diff
diff --git a/src/aicad/help_pages.py b/src/aicad/help_pages.py
index f6c44610..ef2aca70 100644
--- a/src/aicad/help_pages.py
+++ b/src/aicad/help_pages.py
@@ -310,6 +310,8 @@ TOPICS = (
      "a router's tip and cut: Spindle, EndMill, cutting_force, turns(allow=), covers, chains, feet_ok, extrusions"),
     ("cables", "aicad.parts.help:cables_text",
      "cable runs: Cable, junctions, clamps, cables_ok, the cut list and the WireViz harness"),
+    ("clips", "aicad.parts.help:clips_text",
+     "cable clips and their mounts: Clip, the families, the mount by process, bundles, spans and proposals"),
     ("holes", "aicad.hole:holes_text", "the hole vocabulary: specs, the process rule, checks and refusals"),
     ("layout", "aicad.layout_help:layout_text",
      "Stack, xyz, what measures and checks take, and a part's print direction"),
```

In `src/aicad/mcp_server.py`:

```diff
diff --git a/src/aicad/mcp_server.py b/src/aicad/mcp_server.py
index e573b821..f6e9cdc9 100644
--- a/src/aicad/mcp_server.py
+++ b/src/aicad/mcp_server.py
@@ -70,6 +70,7 @@ help lints` (`aicad.lints`, M2d), `aicad://reference/gears` that of
 `aicad help gears` (`aicad.kits.mech.gears_text`, G1), `aicad://reference/belts` that of `aicad help belts`
 (`aicad.kits.mech.belts_text`, G2b), `aicad://reference/screws` and `/cutting` those of `aicad help screws` and
 `cutting` (`aicad.parts.help`, R1), `aicad://reference/cables` that of `aicad help cables` (`aicad.parts.help`, W1),
+`aicad://reference/clips` that of `aicad help clips` (`aicad.parts.help`, W2),
 `aicad://reference/holes` that of
 `aicad help holes` (`aicad.hole.holes_text`, M6a), `aicad://reference/layout` that of
 `aicad help layout` (`aicad.layout_help.layout_text`, L1), `aicad://reference/threads` that of
@@ -139,7 +140,7 @@ from aicad.thread import threads_text
 from aicad.help_pages import addressing_text, api_text, help_index_text, materials_text, project_text
 from aicad.kits.fdm import fdm_text
 from aicad.structure import structure_text
-from aicad.parts.help import cables_text, cutting_text, screws_text
+from aicad.parts.help import cables_text, clips_text, cutting_text, screws_text
 from aicad.compare import sheet_text as compare_sheet_text
 from aicad.cards import CardError
 from aicad.replies import (build_status, build_summary, card_index_text, card_text, cards_lines, catalog_text,
@@ -180,7 +181,9 @@ For a ball-screw drive (an SFU on BK/BF supports, a NEMA 23 by model and supply)
 mech.BallScrewPair and drives' speed, thrust and holding. For a router's spindle, cutter, cut, travel and feet,
 aicad://reference/cutting: cutting_force (state the force you design to), turns(allow=), covers, feet_ok.
 For the cables (a motor's or a spindle's to its controller, through a drag chain), aicad://reference/cables: Cable,
-junctions before the chain, yield from cables_ok(self, by=[...]), aicad export --format cables.
+junctions before the chain, yield from cables_ok(self, by=[...]), aicad export --format cables. To hold them,
+aicad://reference/clips: Clip("HT_MB4A", on=self.base, face="+z", at=xyz(...), along="x"), a catalogue clip that cuts
+its own mount; span's proposals to paste; cables that run together sharing a clip.
 For a screw, insert, shaft or panel-part hole, aicad://reference/holes is the vocabulary: hole.clearance(M3) and
 the rest.
 For heights, offsets and measures, aicad://reference/layout: Stack, xyz, measuring a feature, gap() to a datum.
@@ -851,6 +854,7 @@ BELTS_URI = "aicad://reference/belts"  # aicad help belts (G2b)
 SCREWS_URI = "aicad://reference/screws"  # aicad help screws (R1)
 CUTTING_URI = "aicad://reference/cutting"  # aicad help cutting (R1)
 CABLES_URI = "aicad://reference/cables"  # aicad help cables (W1)
+CLIPS_URI = "aicad://reference/clips"  # aicad help clips (W2)
 FDM_URI = "aicad://reference/fdm"  # aicad help fdm (E1)
 STRUCTURE_URI = "aicad://reference/structure"  # aicad help structure (E1)
 PROJECT_URI = "aicad://reference/project"  # aicad help project
@@ -1007,6 +1011,9 @@ def create_server(tools: AicadTools | None = None) -> MCPServer:
     server.resource(CABLES_URI, name="cables", mime_type="text/plain",
                     description="cable runs: Cable, junctions, clamps, cables_ok's rules, the cut and its WireViz "
                                 "harness (the text of aicad help cables)")(cables_text)
+    server.resource(CLIPS_URI, name="clips", mime_type="text/plain",
+                    description="cable clips and their mounts: Clip, the families, the mount by process, bundles, "
+                                "the clip and span rules, proposals (the text of aicad help clips)")(clips_text)
     server.resource(FDM_URI, name="fdm", mime_type="text/plain",
                     description="FDM printing: print direction, fdm.split and its seams, the across-layer rule (the "
                                 "text of aicad help fdm)")(fdm_text)
```

In `src/aicad/skills/building-mechanisms/SKILL.md`:

```diff
diff --git a/src/aicad/skills/building-mechanisms/SKILL.md b/src/aicad/skills/building-mechanisms/SKILL.md
index c36d7493..83bafb35 100644
--- a/src/aicad/skills/building-mechanisms/SKILL.md
+++ b/src/aicad/skills/building-mechanisms/SKILL.md
@@ -24,7 +24,7 @@ the motion over its whole stroke, and that every screw can be reached once the p
 - [ ] belt: An open belt clamped at the carriage (mech.Belt(..., ends=(clamp_a, clamp_b)), hole.belt_clamp()), its wraps from aicad.parts (Pulley, Idler, or a stack of F695s on its back), belt_ok(belt, slide=...) passing; its tensioner a Slide on its idler (tensioner=), locked by a screw (never a free spring on an axis that reverses), its range at least belt_ok's travel (2mm + stretch + installation slack); a closed loop only between shafts, its stock length reached.
 - [ ] drive-sizing: Each motor passes mech.drives(motor, train, accel=, speed=) with no inertia-ratio warning, or the docstring says why (a closed-loop driver); each guide rod passes mech.sag; no mass typed as a constant (mass(part) reads it). A NEMA 23 states its supply (supply=48); a ball screw is a mech.BallScrewPair with its supports and coupler, its speed, thrust and holding results pass with no stall-thrust or backdrives warning (a vertical axis held by a brake or counter=); a cutting force is stated (force=), from cutting_force, never assumed.
 - [ ] pen-lift: A servo lifts the pen and gravity lowers it: mech.Swing on the horn plus mech.Follower on the sleeve, turns over the swing (the lift's travel in its message), mech.lifts passing with no servo-preload warning.
-- [ ] cables: Each motor's and the spindle's cable is a Cable (aicad help cables), the cable chosen first and the chain by bend's message; a stock lead ends at a junction on the carriage before the chain (a port both cables share, hardware=JST_XH), never in it; each clip's n points the way the cable runs, its port d/2 off the face the cable is tied to, and each terminal sits on its part (seated); yield from cables_ok(self, by=[...]) passes, every motion that moves an end, a clip or a chain listed; aicad export --format cables writes the cut list and the harness.
+- [ ] cables: Each motor's and the spindle's cable is a Cable (aicad help cables), the cable chosen first and the chain by bend's message; a stock lead ends at a junction on the carriage before the chain (a port both cables share, hardware=JST_XH), never in it; every cable held by catalogue clips (Clip("HT_MB4A", on=self.base, face="+z", at=xyz(...), along="x"): aicad help clips), along= the way the cable runs, cables that run together sharing a clip, no part of your own with a port; span's proposals pasted where a still span runs too long; each terminal sits on its part (seated); yield from cables_ok(self, by=[...]) passes, every motion that moves an end, a clip or a chain listed; aicad export --format cables writes the cut list and the harness.
 
 ## Steps
 
@@ -60,7 +60,8 @@ the motion over its whole stroke, and that every screw can be reached once the p
 | a nut held in a printed part | `hole.nut_trap(M3)`, `screw_fits(..., into=<the trap>)` |
 | a belt axis | `Pulley(20)` on the motor, `Idler(20)`, `mech.Belt([...], ends=...)`, `hole.belt_clamp()` on the carriage |
 | a pen lift | `Servo("SG90")`, `ServoHorn`, `mech.Swing` + `mech.Follower`, `mech.lifts` |
-| a cable to the controller | `Cable("CF10_4X05C", ends=(junction, terminal), via=[self.chain, clip])`, the motor's stock lead a `Cable` to the junction, `yield from cables_ok(self, by=[...])` (aicad help cables) |
+| a cable to the controller | `Cable("CF10_4X05C", ends=(junction, terminal), via=[self.chain, self.clip])`, the motor's stock lead a `Cable` to the junction, `yield from cables_ok(self, by=[...])` (aicad help cables) |
+| a cable held to a face | `self.clip = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=..., y=...), along="x", fix="screw")`, in each cable's via; span's proposals as printed (aicad help clips) |
 | a rod or a motor lying down | `.at(x, y, z, axis="+y")` |
 
 ## Sounds like
@@ -73,6 +74,7 @@ the motion over its whole stroke, and that every screw can be reached once the p
 | "a CNC router", "a mill" | one ball-screw stage placed three times, turns(..., allow=), covers, drives with a stated cut |
 | "GT2", "a timing belt" | mech.Belt and belt_ok (aicad help belts) |
 | "wiring", "a cable chain", "cut list for the harness" | Cable, cables_ok, aicad export --format cables (aicad help cables) |
+| "cable clips", "tie mounts", "zip-tie the wires down" | Clip from the catalogue (aicad catalog clip), its mount cut for you (aicad help clips) |
 
 More in `resources/sounds-like.md`.
 
@@ -103,7 +105,8 @@ More in `resources/sounds-like.md`.
 - `aicad help screws`: a ball-screw drive's parts and drives' speed, thrust and holding; `aicad help cutting`: the
   tip, the cut, turns(allow=), covers, drag chains, feet_ok.
 - `aicad help cables`: a cable run: Cable, junctions before the chain, clamps, cables_ok's rules, the cut list and
-  the harness (aicad export --format cables).
+  the harness (aicad export --format cables); `aicad help clips`: catalogue clips, their mounts, bundles, spans and
+  proposals.
 - `examples/router` (in aicad's repository): a desktop router, one ball-screw stage placed three times: 300 x 300
-  x 80mm of travel on a moving table, Z counterbalanced, 49.1kg on five rated feet, seven cables cut to length,
-  250 checks.
+  x 80mm of travel on a moving table, Z counterbalanced, 49.5kg on five rated feet, seven cables cut to length
+  and held by nine catalogue clips, 309 checks.
```

In `src/aicad/skills/building-mechanisms/resources/sounds-like.md`:

```diff
diff --git a/src/aicad/skills/building-mechanisms/resources/sounds-like.md b/src/aicad/skills/building-mechanisms/resources/sounds-like.md
index 870880e5..f8b75bfa 100644
--- a/src/aicad/skills/building-mechanisms/resources/sounds-like.md
+++ b/src/aicad/skills/building-mechanisms/resources/sounds-like.md
@@ -15,5 +15,6 @@ What a user says about a mechanism, and what it points to.
 | "a pen lift", "a servo" | Servo, ServoHorn, mech.Swing + mech.Follower, mech.lifts |
 | "will the motor cope?" | mech.drives (torque at speed and the inertia ratio) |
 | "wiring", "a cable chain", "how long do I cut the cables?" | Cable through a DragChain (junctions before it), cables_ok, aicad export --format cables (aicad help cables) |
+| "cable clips", "tie mounts", "push pins", "stick-on clips" | Clip("HT_MB4A", on=..., face=..., at=..., along=...) from aicad catalog clip, its mount cut by the host's process (aicad help clips) |
 | "the chain is turned round", "it fails only at the far end of the stroke" | DragChain(..., reverse=True): a chain laid end for end (turn=180*deg) takes the slide's position as is |
 | "the motor's wire comes out the wrong side" | Nema(..., lead_at="+x"): its lead leaves that side, as turning the motor on its square of screws does |
```

In `README.md`:

```diff
diff --git a/README.md b/README.md
index 4ac5692b..5662d267 100644
--- a/README.md
+++ b/README.md
@@ -130,7 +130,7 @@ Each is an aicad project built clean in CI; [The examples](docs/guide/examples.m
 - [Belts and drives](docs/guide/belts-and-drives.md): GT2 belts, sizing the motor, rod sag, a servo pen lift.
 - [Frame strength](docs/guide/frame-strength.md): `holds()`, a printed frame's loads as a frame of beams; `fdm.split`.
 - [Ball screws and a router](docs/guide/router.md): ball-screw axes, spindles, the cut force, the working area, feet.
-- [Cable runs](docs/guide/cables.md): a machine's cables through its drag chains, checked, cut to length and drawn as a harness.
+- [Cable runs](docs/guide/cables.md): a machine's cables through its drag chains and catalogue clips, checked, cut to length and drawn as a harness.
 - [Skills](docs/guide/skills.md): the skills, the Check items a build lists, and reading them from the CLI and over MCP.
 - [The CLI](docs/guide/cli.md): every command and the options they share; the spec cards.
 - [Use with Claude Code](docs/guide/claude-code.md): the plugin, the MCP server, its tools, resources and prompts.
```

In `docs/guide/cables.md`:

````diff
diff --git a/docs/guide/cables.md b/docs/guide/cables.md
index 3dcf17ed..61641c83 100644
--- a/docs/guide/cables.md
+++ b/docs/guide/cables.md
@@ -2,22 +2,36 @@
 
 A machine's cables, from each motor and the spindle to the controller, through its drag chains: declared as parts, routed by aicad at every pose, checked against the cable makers' and chain makers' rules, cut to length and drawn as a harness. The full reference is `uv run aicad help cables`. [Back to the README](../../README.md#documentation)
 
-A cable is a `Cable`: its spec (`aicad catalog cable`: igus chainflex and LAPP's flexible cables, each value sourced, and the steppers' stock leads), its two ends and what it runs through, in order. Its ends and clips are frame ports (`Datum.frame`): the cable leaves its first end and passes each clip along the port's n, and arrives at its last end against it (n points out of the terminal, toward the cable); a junction's n is the way the run goes on through it. A port's `hardware=` is the terminal there (`aicad catalog terminal`: JST XH and PH, Micro-Fit, a GX16 plug, ferrules). Each stop sits on its part: a clip's port is the cable's centre, half the cable's diameter off the face it is tied to, and a terminal's port is where the cable enters it, within the terminal's allowance of the part it sits on (a board's terminals are ports of its tray, the board jointed to it). A chain goes in `via` and is never an end or a clip itself: its brackets roll with it, so a cable ends on a port beside the bracket (a junction on the carriage, a terminal on the frame). A chain laid end for end on its slide (`.at(..., turn=180*deg)`, its runs along the slide's -x) takes `reverse=True`, so its `position=` is the slide's position as is. A motor's stock lead leaves one side of it (-y in its own axes); `Nema(..., lead_at="+x")` puts it on another of the four, as turning the motor on its square of screws does, so the junction can go where the route wants it. The part that holds a bracket (a riser under the moving bracket, carried with the carriage) is the chain's mount: joint it to the bracket's port (`joint(self.chain.moving, self.riser.seat)`), or let it touch the bracket's end as built (within 1mm of the chain's section at the port) and move with it; `turns` then proves it clear of the chain's whole sweep once, where a part held 0.01mm off the chain would cost a rebuild of the chain at every bisection. A mount that reaches under or over a run, or that the bracket does not carry, is swept as any part (`uv run aicad help cutting`). A cable or belt is never a mount, though it touch a bracket: it bends, re-solved at every step, so it is always swept, and one that runs into the chain at some step fails there. aicad lays each free span between two stops as the shortest arc and line at the cable's bend radius, and the section in a chain on the chain's neutral line, at the cable's place in igus' layout. A sweep (`mech.turns`) re-solves the cables at every step, so a cable that would snag on a moving part fails there.
+A cable is a `Cable`: its spec (`aicad catalog cable`: igus chainflex and LAPP's flexible cables, each value sourced, and the steppers' stock leads), its two ends and what it runs through, in order. Its ends are frame ports (`Datum.frame`): the cable leaves its first end along the port's n and arrives at its last end against it (n points out of the terminal, toward the cable); a junction's n is the way the run goes on through it. Its clips are catalogue clips (`Clip`, below), or bare frame ports it passes along their n. A port's `hardware=` is the terminal there (`aicad catalog terminal`: JST XH and PH, Micro-Fit, a GX16 plug, ferrules). Each stop sits on its part: a catalogue clip holds the cable at its own height, so it sits by construction; a bare clip's port is the cable's centre, half the cable's diameter off the face it is tied to (aicad knows no clip there to lift it, so the cable lies on the face), and a terminal's port is where the cable enters it, within the terminal's allowance of the part it sits on (a board's terminals are ports of its tray, the board jointed to it). A chain goes in `via` and is never an end or a clip itself: its brackets roll with it, so a cable ends on a port beside the bracket (a junction on the carriage, a terminal on the frame). A chain laid end for end on its slide (`.at(..., turn=180*deg)`, its runs along the slide's -x) takes `reverse=True`, so its `position=` is the slide's position as is. A motor's stock lead leaves one side of it (-y in its own axes); `Nema(..., lead_at="+x")` puts it on another of the four, as turning the motor on its square of screws does, so the junction can go where the route wants it. The part that holds a bracket (a riser under the moving bracket, carried with the carriage) is the chain's mount: joint it to the bracket's port (`joint(self.chain.moving, self.riser.seat)`), or let it touch the bracket's end as built (within 1mm of the chain's section at the port) and move with it; `turns` then proves it clear of the chain's whole sweep once, where a part held 0.01mm off the chain would cost a rebuild of the chain at every bisection. A mount that reaches under or over a run, or that the bracket does not carry, is swept as any part (`uv run aicad help cutting`). A cable or belt is never a mount, though it touch a bracket: it bends, re-solved at every step, so it is always swept, and one that runs into the chain at some step fails there. aicad lays each free span between two stops as the shortest arc and line at the cable's bend radius read to its inner surface (k·d + d/2 on its centre line, a bundle's D/2 where cables share the span), and the section in a chain on the chain's neutral line, at the cable's place in igus' layout. A sweep (`mech.turns`) re-solves the cables at every step, so a cable that would snag on a moving part fails there.
 
 ```python fragment
-from aicad.parts import Cable, cables_ok
+from aicad.parts import Cable, Clip, cables_ok
 
 class Router(Assembly):
     def build(self):
         ...  # the axes, the chain on X (self.x.chain), the controller's tray with its terminals
         # a stock lead is not chain-rated: it ends at a junction on X's riser, a chain cable runs on from there
         self.z_lead = Cable("LEAD_23HS22", ends=(self.x.z_motor.lead, self.x.riser.z_join))
+        # catalogue clips, each cutting its own mount: one down the left upright, one on the base
+        self.drop = Clip("HT_MB4A", on=self.left, face="+x", at=xyz(y=205 * mm, z=285 * mm), along="z", fix="screw")
+        self.foot = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=UP_L + 30 * mm, y=140 * mm), along="y", fix="screw")
         self.z_cable = Cable("CF10_4X05C", ends=(self.x.riser.z_join, self.tray.z_motor),
-                             via=[self.x.chain, self.left.z_top, self.base.z_low])
+                             via=[self.x.chain, self.drop, self.foot])
 
     def checks(self):
         x, y, z = self.x.travel, self.y.travel, self.x.ztravel
         yield from cables_ok(self, by=[x, y, z])
 ```
 
-`cables_ok` is one call for every cable below the assembly and every chain that carries one, a check per rule: the chain's bend radius against each cable's, each free span's turn at the cable's radius at every pose, each stop seated on its part, each still span clear of the parts that never move apart from it (`turns` sweeps the ones that do, so a still cable through the frame, or a clip floating off its part, fails here), a stock lead's reach, the strain relief, the cut length, the slack, each terminal's current rating, the loop resistance and the guaranteed life; and per chain, each cable's slot, the width with its separators, the fill and the chain's mass. `by=` lists every motion that moves an end, a clip or a chain, each kept by a `build()` (a `Slide` or a `Swing`, or a sub-assembly's exported travel); one left out is refused, naming it, and so is a cable ended on a part that a `Follower` moves, or a `Train` that no kept `Slide` also moves: `cables_ok` samples a `Slide`'s travel and a `Swing`'s turn only. A failing rule names its fix: the next catalogue chain that bends tight enough, the junction to add, the room a turn needs. `uv run aicad export parts/router.py --format cables` writes the cut list (`out/cables/router.cuts.tsv`: each cable's terms with their sources, its IPC/WHMA-A-620 band, its clamp marks, the metres to buy) and a [WireViz](https://github.com/wireviz/WireViz) harness (`router.harness.yml`: each connector with its terminal's pins, else one per core used; a 3-pin JST XH is `hardware=replace(JST_XH, pins=3)`, and a 4-core cable on it has its 4th core cut back), which `wireviz` draws when it is installed. [examples/router/](../../examples/router/) routes Z's motor and the spindle through X's chain; [examples/plotter/](../../examples/plotter/) runs its two motors' leads and its pen-lift servo's cable to its board.
+`cables_ok` is one call for every cable below the assembly and every chain that carries one, a check per rule: the chain's bend radius against each cable's, each free span's turn at the cable's radius at every pose, each stop seated on its part, each still span clear of the parts that never move apart from it (`turns` sweeps the ones that do, so a still cable through the frame, or a clip floating off its part, fails here), a stock lead's reach, the strain relief, the cut length, the slack, each terminal's current rating, the loop resistance and the guaranteed life; and per chain, each cable's slot, the width with its separators, the fill and the chain's mass. `by=` lists every motion that moves an end, a clip or a chain, each kept by a `build()` (a `Slide` or a `Swing`, or a sub-assembly's exported travel); one left out is refused, naming it, and so is a cable ended on a part that a `Follower` moves, or a `Train` that no kept `Slide` also moves: `cables_ok` samples a `Slide`'s travel and a `Swing`'s turn only. A failing rule names its fix: the next catalogue chain that bends tight enough, the junction to add, the room a turn needs. `uv run aicad export parts/router.py --format cables` writes the cut list (`out/cables/router.cuts.tsv`: each cable's terms with their sources, its IPC/WHMA-A-620 band, its clamp marks and clips from end a, the metres to buy, and the clips, ties and screws to buy) and a [WireViz](https://github.com/wireviz/WireViz) harness (`router.harness.yml`: each connector with its terminal's pins, else one per core used; a 3-pin JST XH is `hardware=replace(JST_XH, pins=3)`, and a 4-core cable on it has its 4th core cut back), which `wireviz` draws when it is installed. [examples/router/](../../examples/router/) routes Z's motor and the spindle through X's chain; [examples/plotter/](../../examples/plotter/) runs its two motors' leads and its pen-lift servo's cable to its board.
+
+## Clips
+
+A clip is a bought part declared in one line on its host's face, and the full reference is `uv run aicad help clips`. You name its row (`aicad catalog clip`: HellermannTyton's tie mounts, push mounts and one-piece clips, P- and D-clips, edge clips, Misumi's T-slot clips, and a tie slot printed into the part), its host (a direct child part of the assembly declaring it), the face by its outward normal, a point on it and the axis the cable runs along. aicad draws the clip, cuts its mount in the host by the host's process (a tapped hole in aluminium, a clearance hole and a nut in sheet, a heat-set insert or a push mount's hole and back pocket in a printed part, nothing for an adhesive base), picks its tie (`aicad catalog tie`) and lays the cable straight through it at its own height. Cables that run together share a clip: aicad sizes them as one bundle (Glenair's method) and turns their shared spans at its radius. A chain's stack line gives each cable's slot, and `chain.slot("z_cable")` is that place, to set a clip in line with it.
+
+```python fragment
+self.foot = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=UP_L + 30 * mm, y=140 * mm), along="y", fix="screw")
+self.y_back = Clip("HT_MB3A", on=self.base, face="+z", at=xyz(x=-175 * mm, y=BACK_RUN - 4.5 * mm), along="x")  # adhesive
+```
+
+`cables_ok` checks each clip (the bundle within its window, the tie within its slot, the mount: a screw's engagement, the footprint on its face, a printed face's pose; 3M's area rule for an adhesive base; the tie's loop strength, as advice) and each cable's still spans against the IET table for its diameter (250mm horizontal for cables up to 9mm), capped at FAA's 610mm; `Cable(..., span=400*mm)` states another limit. A span too long fails with the clip that fixes it, checked, as lines to paste. Slack goes on a cable's terminal and moving spans: a still span between two clips is taut, as FAA asks. [examples/router/](../../examples/router/) holds its cables with nine catalogue clips (eight HT_MB4A tapped into its plates, one adhesive HT_MB3A, the chain cables sharing three); [examples/plotter/](../../examples/plotter/) ties its servo's cable into tie slots printed into its frame.
````

In `docs/guide/claude-code.md`:

````diff
diff --git a/docs/guide/claude-code.md b/docs/guide/claude-code.md
index 387c811c..6976abd8 100644
--- a/docs/guide/claude-code.md
+++ b/docs/guide/claude-code.md
@@ -28,7 +28,7 @@ Run this from your CAD project, or pass `root` to the tools. The server finds th
 }
 ```
 
-The server has one tool per CLI command (`build`, `inspect`, `measure`, `query`, `render`, `export`, `catalog`, `test`, `compare`), and `find`, the search of `aicad help --find` over every reference page, exported name, skill, guide and example. Each tool returns the CLI's text form and its JSON as structured content, and `render` also returns PNG images; `compare` builds two or more options of a design side by side (`aicad compare`). Its resources are `aicad://reference` (`aicad help`, the topics' index), `aicad://reference/features` (`aicad help features`), `aicad://reference/frames` (`aicad help frames`), `aicad://reference/lints` (`aicad help lints`), `aicad://reference/layout` (`aicad help layout`), `aicad://reference/gears` (`aicad help gears`), `aicad://reference/belts` (`aicad help belts`), `aicad://reference/screws` (`aicad help screws`), `aicad://reference/cutting` (`aicad help cutting`), `aicad://reference/cables` (`aicad help cables`), `aicad://reference/holes` (`aicad help holes`), `aicad://reference/threads` (`aicad help threads`), `aicad://reference/fdm` (`aicad help fdm`), `aicad://reference/structure` (`aicad help structure`), `aicad://reference/addressing` (`aicad help addressing`), `aicad://reference/api` (`aicad help api`), `aicad://reference/materials` (`aicad help materials`), `aicad://reference/project` (`aicad help project`), `aicad://skills` (`aicad skill`), `aicad://skills/<name>` (`aicad skill NAME`), `aicad://skills/<name>/resources/<file>` (`aicad skill NAME FILE`), `aicad://skills/<name>/example` (`aicad skill NAME --example`), `aicad://cards` (`aicad card`) and `aicad://cards/<name>` (`aicad card NAME`), and the deprecated `aicad://guides` (`aicad guide`) and `aicad://guides/<name>` (`aicad guide NAME`); its prompts are `design` and `review-structure`.
+The server has one tool per CLI command (`build`, `inspect`, `measure`, `query`, `render`, `export`, `catalog`, `test`, `compare`), and `find`, the search of `aicad help --find` over every reference page, exported name, skill, guide and example. Each tool returns the CLI's text form and its JSON as structured content, and `render` also returns PNG images; `compare` builds two or more options of a design side by side (`aicad compare`). Its resources are `aicad://reference` (`aicad help`, the topics' index), `aicad://reference/features` (`aicad help features`), `aicad://reference/frames` (`aicad help frames`), `aicad://reference/lints` (`aicad help lints`), `aicad://reference/layout` (`aicad help layout`), `aicad://reference/gears` (`aicad help gears`), `aicad://reference/belts` (`aicad help belts`), `aicad://reference/screws` (`aicad help screws`), `aicad://reference/cutting` (`aicad help cutting`), `aicad://reference/cables` (`aicad help cables`), `aicad://reference/clips` (`aicad help clips`), `aicad://reference/holes` (`aicad help holes`), `aicad://reference/threads` (`aicad help threads`), `aicad://reference/fdm` (`aicad help fdm`), `aicad://reference/structure` (`aicad help structure`), `aicad://reference/addressing` (`aicad help addressing`), `aicad://reference/api` (`aicad help api`), `aicad://reference/materials` (`aicad help materials`), `aicad://reference/project` (`aicad help project`), `aicad://skills` (`aicad skill`), `aicad://skills/<name>` (`aicad skill NAME`), `aicad://skills/<name>/resources/<file>` (`aicad skill NAME FILE`), `aicad://skills/<name>/example` (`aicad skill NAME --example`), `aicad://cards` (`aicad card`) and `aicad://cards/<name>` (`aicad card NAME`), and the deprecated `aicad://guides` (`aicad guide`) and `aicad://guides/<name>` (`aicad guide NAME`); its prompts are `design` and `review-structure`.
 
 ## The shell: zsh on macOS
 
````

In `docs/guide/examples.md`:

```diff
diff --git a/docs/guide/examples.md b/docs/guide/examples.md
index 62affdf6..48ec60ab 100644
--- a/docs/guide/examples.md
+++ b/docs/guide/examples.md
@@ -13,6 +13,6 @@ Each is built clean in CI (`tests/test_m2c_examples.py`, `tests/test_m2d_example
 - [examples/stage/](../../examples/stage/): a motorised focus stage for a USB microscope, printed in PETG (D1). Every bought-in part is an `aicad.parts` part: a NEMA 17 on a plate made to the `nema_motor` card, a helical coupler, a Tr8x2 lead screw fixed at the coupler only, its T8 nut's flange under the carriage, two 8mm rods (one pressed, one sliding) and four LM8UU pressed against lips (`hole.bore(LM8UU, fit="press", shoulder=True)`); the frame screws down to a base plate's nut traps (`hole.nut_trap(M3)`). `mech.turns(self, train)`, the screw driving a `mech.Slide`, proves the 70mm stroke, `screw_fits` every screw's length and `reach` the key of every screw driven in place (the frame's, the plate's, the coupler's set screws and the motor's, these with the carriage lowered, `at=slide.to(0*mm)`: raised, the carriage blocks them); the T8 nut's four M3 are driven at the bench, before the lead screw goes through it. Follows `building-mechanisms`, `designing-for-fdm`, `fitting-parts` and `working-to-a-standard`.
 - [examples/plotter_axis/](../../examples/plotter_axis/): one X axis of a pen plotter, printed in PETG and ASA (G2b). A NEMA 17 under a bridge made to the `nema_motor` card drives an open GT2 belt (`mech.Belt`) over a 20T pulley and a 20T idler, its two ends pressed into printed tooth clamps (`hole.belt_clamp()`) on a carriage that runs on two 8mm rods and four LM8UU; the idler rides a slider locked by an M3 pull screw into a captive nut, the belt's tensioner. An SG90 on the carriage lifts the pen: a `mech.Swing` on its horn and a `mech.Follower` on the pen's sleeve, gravity lowering it. `mech.belt_ok` (its frame rule too), `mech.drives`, `mech.sag`, `mech.lifts` and `mech.turns` (the band re-solved at every step) pass, `holds` on its belt loop (the rods bearing on the motor's bridge and the idler's mount, both screwed down to the board, their screws rated as the board's support), and every screw's length and reach. `-o travel=60mm` moves the carriage (-60 to 60mm), `-o lift=30deg` lifts the pen. Follows `building-mechanisms`, `designing-for-fdm`, `fitting-parts` and `working-to-a-standard`.
 - [examples/plotter/](../../examples/plotter/): an A6 pen plotter printed in PETG (A1), the first whole machine. One `BeltAxis` sub-assembly (a NEMA 17 driving a GT2 belt round an idler on a tensioner, a carriage on two rods and four LM8UU) placed twice, the bed's turned 90deg, each exporting its travel, belt, carriage and the parts the machine checks; an SG90 pen lift on X's carriage; a printed base split in four tiles (`fdm.split`) on rubber feet. `mech.turns` over both axes' rectangle and over the pen lift, `belt_ok` on both belts, `drives`, `holds` on both belt loops and on the bed's weight through its bearings (sliding joints), and every screw's `reach` on the desk pass. Follows `building-mechanisms`, `designing-for-fdm` and `fitting-parts`.
-- [examples/router/](../../examples/router/): a desktop CNC router of 6061 plates, machined (R1): 300 x 300 x 80mm of travel, a moving table on Y under a fixed gantry. One ball-screw `Stage` (an SFU1204 on a BK10 and a BF10, MGN12H blocks, a NEMA 23 at 48V through a slit coupler) placed three times, Z on X's plate; a 52mm DC spindle with a 1/4in cutter in its ERM11 collet, an MDF spoilboard, a drag chain on X, its seven cables declared and cut to length, and five rated feet under its 49.1kg. Its 250 checks pass, one warning allowed (chain-separator: series 08's separators are unpublished), in about 45s cold: `mech.turns` over the three axes with the cutter allowed 2mm into the spoilboard, `mech.covers` on the 300 x 300 working area, `mech.drives` on each axis against a stated 30N cut (Z held by a 35N counterbalance), every bought part's screws fitted and reached, `feet_ok`, and `cables_ok` on every cable and the chain. Follows `building-mechanisms` and `machining-parts`.
+- [examples/router/](../../examples/router/): a desktop CNC router of 6061 plates, machined (R1): 300 x 300 x 80mm of travel, a moving table on Y under a fixed gantry. One ball-screw `Stage` (an SFU1204 on a BK10 and a BF10, MGN12H blocks, a NEMA 23 at 48V through a slit coupler) placed three times, Z on X's plate; a 52mm DC spindle with a 1/4in cutter in its ERM11 collet, an MDF spoilboard, a drag chain on X, its seven cables declared, cut to length and held by nine catalogue clips (W2: eight HT_MB4A tapped into the plates, one adhesive HT_MB3A, the chain cables sharing three as a bundle), and five rated feet under its 49.5kg. Its 309 checks pass, one warning allowed (chain-separator: series 08's separators are unpublished), in about 45s cold: `mech.turns` over the three axes with the cutter allowed 2mm into the spoilboard, `mech.covers` on the 300 x 300 working area, `mech.drives` on each axis against a stated 30N cut (Z held by a 35N counterbalance), every bought part's screws fitted and reached, `feet_ok`, and `cables_ok` on every cable and the chain. Follows `building-mechanisms` and `machining-parts`.
 
 Each skill's example builds a piece of its own, none of them one of these (`aicad skill NAME --example`): a lead-screw stand (`building-mechanisms`), a printed wall hook (`designing-an-object`), a pine drawer (`making-joints`), a headphone hanger (`mounting-and-bracing`), a flange block for a 608 bearing (`fitting-parts`), a sensor box with a USB-C socket (`housing-electronics`), a phone stand printed on its side (`designing-for-fdm`), an aluminium adapter plate (`machining-parts`) and a plate for a NEMA 17 stepper (`working-to-a-standard`). [renders](../images/m2d/skills/)
```

In `docs/guide/router.md`:

````diff
diff --git a/docs/guide/router.md b/docs/guide/router.md
index c80bf986..fcb2dcf5 100644
--- a/docs/guide/router.md
+++ b/docs/guide/router.md
@@ -31,6 +31,6 @@ class Axis(Assembly):
         yield mech.drives(self.motor, slide, via=pair, accel=1000*mm/s**2, speed=100*mm/s, supply=48, force=30*N)
 ```
 
-`building-mechanisms`' recipe "A router's ball-screw axis" builds this axis whole. [examples/router/](../../examples/router/) is a desktop router built from one such axis placed three times: 300 x 300 x 80mm of travel, 49.1kg on five rated feet, its seven cables declared and cut to length (Z's motor and the spindle through X's drag chain, X's and Y's motors along the frame), its 250 checks passing in about 45s cold.
+`building-mechanisms`' recipe "A router's ball-screw axis" builds this axis whole. [examples/router/](../../examples/router/) is a desktop router built from one such axis placed three times: 300 x 300 x 80mm of travel, 49.5kg on five rated feet, its seven cables declared, cut to length and held by nine catalogue clips (Z's motor and the spindle through X's drag chain, X's and Y's motors along the frame), its 309 checks passing in about 45s cold.
 
 How the cables are declared, checked and cut is in [Cable runs](cables.md).
````


- [ ] **Step 4: Run them and the run-also list.** `uv run pytest tests/test_w2_discovery.py tests/parts/test_fuzz_w2_discovery.py tests/test_w1_discovery.py tests/test_skills.py tests/test_help_discovery.py tests/test_help_find_discovery.py tests/test_help_names_discovery.py tests/test_mcp.py tests/test_guides.py tests/test_guide_pointers.py tests/test_skill_pointers.py tests/test_catalog_discovery.py tests/parts/test_w2_catalog.py -q -p no:randomly`. Expected: all pass; the skill at 130 lines or fewer, 12 items.

- [ ] **Step 5: Commit.** `W2 Task 9: help, skill, guide and discovery: aicad help clips and aicad://reference/clips, help cables pointing to it, the skill's cables item, the guide's clips; TIE_SLOT names its source`.

---

### Task 10: The after-probe, the final review, the fuzz run, the suite, the budget and the close (controller-run)

No implementer: the controller runs it, as W1's Task 12.

1. **Merge master into `w2`** if it moved (other agents work in this checkout). Resolve, then run Tasks 7 to 9's test files and `tests/mech/test_w2_check_cache.py`. If master changed the check cache, re-read Measured 8: no clip check may replay stale.
2. **The fuzz run before the merge** (spec §13.2), nothing else heavy running: `uv run pytest tests/parts/test_fuzz_w2_catalog.py tests/parts/test_fuzz_w2_mount.py tests/parts/test_fuzz_w2_slack.py tests/parts/test_fuzz_w2_bundle.py tests/parts/test_fuzz_w2_clip_rules.py tests/parts/test_fuzz_w2_spans.py tests/mech/test_fuzz_w2_spans.py tests/test_fuzz_w2_buy.py tests/parts/test_fuzz_w2_discovery.py -q -p no:randomly --hypothesis-profile=fuzz`. A falsifying example is a bug: fix it with a regression test before going on (Measured 5 found two).
3. **The full suite, once** (about 37 minutes; `pgrep -fl python` first, nothing else running): `uv run pytest -q -p no:randomly`. Every failure is W2's to fix (no test outside the tasks' lists may change).
4. **The router's budget** (spec §10, Decision 30): its cold build against master's, back to back, twice each (Task 8's Step 5), the medians in the close; the router docstring's "about 45s cold" and `docs/guide/examples.md`'s and `router.md`'s timings updated to the measured W2 figure.
5. **The after-probe** (spec §13.5, the user's answer 4): one fresh Sonnet agent on `docs/superpowers/practice/cable-probe-baseline-w2/BRIEF.md` (probe b's task word for word), unchanged, from the same starting project (`examples/router` at `bc1ceddf^1`, no cables: copy `cable-probe-baseline-w2/`'s starting point, not its finished project), on this branch, with `examples/router`, `docs/superpowers/practice/` and the earlier probes off limits (and note, as the baseline did, whether `aicad help --find` listed `examples/router` lines). Write `docs/superpowers/practice/cable-probe-after-w2/` (its `BRIEF.md`, project, `REPORT.md`, `metrics.md` from `uv run python evals/probe_runs.py` on its transcript, and a `COMPARISON.md` against the baseline) and score it against §13.5, each beside the baseline's figure:
   - catalogue clips used, no clip modelled as a part of its own (baseline: about 35 bare clip ports on six parts, none in the BOM);
   - no still span over its limit, or `span=` stated with a reason (baseline: unchecked; probe b's 450mm span);
   - clips shared where cables run together (baseline: "lanes" 8 to 11mm apart, unsized);
   - the slots learned from aicad (the stack line, `chain.slot`), not from errors;
   - fewer tool calls than the baseline's 92, with no clip, slot or span stuck point (limit switches aside), its build times beside the baseline's (8 builds, 1m 19s; a cold `aicad test` of 58s);
   - its tokens by kind and its API-equivalent cost (the analyser's Sonnet-class prices, stated) beside the baseline's $7.73 (a floor) and probe b's $25.
   A stuck point that is W2's gets fixed (with its test) before the merge, or named a carry-over with its reason.
6. **The final review**: the branch's whole diff against master (`git diff master...w2`), read against the spec's principles and this plan's Global Constraints: every number sourced, every message naming a fix, no `!r` of a value, purity (`tests/test_meta.py`), the check cache's keys, the Decisions here honoured or changed with a reason.
7. **The close**: the W2 spec's Outcome section (what shipped, the measured budget, the after-probe's score against the baseline, the carry-overs below and any new), the roadmap's W2 row (`docs/superpowers/roadmap-backcast-cnc-router.md`), main spec §10's milestone row (Milestone W2: done), the full suite's count in the close commit's message, and the memory note for W2. Merge `w2` into master locally, then push master (`git push gitea master`).

## Success criteria → their tests or evidence

| Spec §13 | Where |
|---|---|
| 1. Bundles: 9 + 7 + 7mm make 16.9mm (16.7 by 1.25·√Σd²), 9 + 7 make 16.0mm | Task 5 `tests/mech/test_w2_bundle.py::test_glenairs_bundle` |
| 1. 16.9mm fails `HT_4D15` and `HT_RB14` and names `HT_RB20` | Task 6 `tests/mech/test_w2_clip_rules.py::test_a_bundle_over_a_clips_window_fails_naming_the_row_that_fits` |
| 1. Bend: the worked bundle at 5·d needs R53.4; the spindle cable alone R49.5 | Task 5 `test_w2_bundle.py::test_glenairs_bundle`; Task 4 `tests/parts/test_w2_slack.py::test_free_spans_turn_at_kd_plus_half_d` |
| 1. Spans: 450mm of 9mm cable fails at 250mm (1.8 times), passes with `span=450*mm`, 611mm fails whatever is stated; a vertical span fails over 400mm | Task 8 `tests/mech/test_w2_spans.py::test_a_long_still_span_fails_at_the_iet_row_with_a_checked_proposal`, `::test_a_stated_span_is_never_past_faas_610mm`; `tests/parts/test_w2_spans_units.py::test_the_iet_rows`, `::test_a_450mm_span_is_18_times_its_limit_and_takes_one_clip` |
| 1. Sag: 1.4mm of extra length sags 12.7mm on 300mm, 5% sags 41mm; a still span between two clips takes no slack | Task 4 `test_w2_slack.py::test_the_sag_of_slack_between_two_still_clips`, `::test_the_cut_takes_no_slack_on_still_spans_nor_clips`; `tests/mech/test_w2_clip.py::test_a_still_span_between_two_clips_is_cut_taut` |
| 1. Adhesive: 63, 138, 249g; 70g over the 19mm's and within the 28mm's; 36g within the 19mm's; MB5A against −18 to +66 °C | Task 6 `test_w2_clip_rules.py::test_adhesive_load_by_3ms_area_rule`, `::test_an_adhesive_outside_its_own_window_warns` |
| 1. Mounts: `HT_151_00229` on 6mm printed a 6.6mm hole, 3.0mm web, 3.0mm pocket; `HT_157_04130` on 12mm 6061 a 6.5mm hole, 3.5mm web; a wall under the minimum refused | Task 3 `test_w2_clip.py::test_the_push_mounts_hole_and_web`, `tests/parts/test_fuzz_w2_mount.py::test_a_wall_under_the_panels_minimum_is_refused` |
| 1. Ties: `HT_MB3A` refuses `HT_T50R`, takes `HT_T18R`; slots 2.9 × 1.5 and 5.0 × 1.7mm; a leg 12.5mm² across layers, 4.8mm² in plane (50 and 19.1 at ×4) | Task 3 `test_w2_clip.py::test_its_refusals_name_the_fix`, `::test_the_tie_slot`; Task 6 `test_w2_clip_rules.py::test_the_tie_holds_the_bundle_or_says_it_is_not_checked` |
| 1. Threads: M3 in 1–3mm sheet 2 to 6 turns, only 3mm at 1·d; M4 1.4 to 4.3; an M3 base on 2mm sheet a clearance hole and a nut; on 4mm 6061 tapped, `short-engagement` | Task 3 `test_w2_clip.py::test_sheet_holds_too_few_turns_for_a_tap`, `::test_the_screw_mounts_by_process`; Task 6 `test_w2_clip_rules.py::test_an_m3_tapped_into_4mm_aluminium_warns_short_engagement` |
| 1. Lead-in: 24mm warns, 25mm passes | Task 8 `test_w2_spans.py::test_a_first_clip_too_near_its_terminal_warns` |
| 1. Proposals: a 437mm span gets one clip near its middle, both halves under 250mm, and passes when pasted | Task 8 `test_w2_spans_units.py::test_a_450mm_span_is_18_times_its_limit_and_takes_one_clip`, `test_w2_spans.py::test_the_proposal_passes_when_pasted` |
| 2. Glenair's D ≥ the largest d, monotonic in N and each d, d for one | Task 5 `tests/parts/test_fuzz_w2_bundle.py::test_glenairs_d_never_shrinks` |
| 2. Never short: a cut at least any lane's path; a clip only lengthens | Task 5 `test_fuzz_w2_bundle.py::test_a_members_lane_is_within_its_bound`; Task 3 `test_fuzz_w2_mount.py::test_a_clip_only_lengthens_a_path` |
| 2. Every member turns at R ≥ k·d + d/2 | Task 5 `test_fuzz_w2_bundle.py::test_every_member_turns_at_its_own_radius`; Task 4 `tests/parts/test_fuzz_w2_slack.py::test_the_radius_reads_to_the_inner_surface` |
| 2. Proposals: every piece within its limit; every offered proposal passes when applied | Task 8 `tests/parts/test_fuzz_w2_spans.py::test_every_piece_is_within_its_limit_with_the_fewest_clips`, `tests/mech/test_fuzz_w2_spans.py::test_an_offered_proposal_passes_when_applied` |
| 2. Mounts: the web inside the window for any wall at least its minimum | Task 3 `test_fuzz_w2_mount.py::test_a_push_mounts_web_lies_in_its_window` |
| 2. Slack: none on a still span between supports; the cut monotonic in slack, never below the sum of its terms | Task 4 `test_fuzz_w2_slack.py::test_the_cut_puts_slack_only_where_it_belongs` |
| 3. Both machines build clean with catalogue clips, no bare clip left | Task 7/8 `tests/test_router.py`, `tests/test_plotter.py` (all) |
| 3. `cables_ok` passes with the new rules, `turns` with the clips | the same |
| 3. The router within the budget | Task 8 Step 5, Task 10 step 4 (Measured 2) |
| 3. Both cut lists list the clips, ties and screws | Task 7 `test_router.py` (the to-buy block), `test_plotter.py`; `tests/test_fuzz_w2_buy.py` |
| 4. Discovery: `aicad help clips`, `catalog clip`, `catalog tie`; every refusal names its fix; a proposal pastes as printed | Task 9 `tests/test_w2_discovery.py` (all), `tests/parts/test_fuzz_w2_discovery.py::test_every_refused_mount_names_its_fix`; Task 2 `tests/parts/test_w2_catalog.py::test_the_catalog_finds_them`, `::test_unknown_names_list_the_rows_and_the_form`; Task 3 `test_w2_clip.py::test_its_refusals_name_the_fix`; Task 8 `test_w2_spans.py::test_the_proposal_passes_when_pasted` |
| 5. The after-probe against the fresh baseline | Task 10 step 5 |

## Carry-overs

Found while planning, not in W2 (each for the controller's next milestones):

1. **Proposals for a bundle** (Decision 26): cables already at a bundle's height get no offer; a proposal sized for the cables that would share the clip.
2. **Placing on request** (`Cable(..., clips=)`; the user's answer 1): waits until an after-probe still spends calls placing clips.
3. **Reach for a clip's screws** (spec §12): the mount is a `Cut`, so `screw_fits` and `reach` don't see it; F1's build order may want it.
4. **A push mount on a machine** (Decision 31): both machines' clips are bases and tie slots; a printed frame with a flat panel would show one.
5. **Routing search** and an obstacle-aware span (the baseline's stuck point 7, spec §12): W2 proposes clips along a declared route; it finds none.
6. **A cable round a beam's edge** (the baseline's stuck point 8): a cable can't hug an edge at its radius; stand-off clips cost length.
7. **The motor's and spindle's lead ports take no connector** (the baseline's stuck point 2) and **junction direction** (its stuck point 3): W1's.
8. **Limit switches, a spindle controller, board connector ports, a 3-core 1.5mm² chainflex** (the baseline's stuck points 4, 5, 6, 9): spec §12's electrical catalogue and limit switches.
9. **`reach(without=)` defaulting cables out** (the baseline's stuck point 13): cables fitted after the board is screwed down.
10. **`aicad help --find` lists `examples/router` lines** (the baseline's stuck point 15): an off-limits example leaks into a probe; a flag to leave examples out.
11. **Drawn ties, anchor grip, the pass-through grommet, torsion, cable-to-cable chafe and EMC, lacing pitch, the 3·d service loop, the paywalled rules** (spec §12).
12. **Performance** (the user's "perf later"): the router's root `turns` re-solves every cable at every grid pose; W2's clips add spans to it (Measured 2).

## Self-review

- **Spec coverage.** §1 the catalogue: Task 2. §2 declaring: Task 3. §3 the mount: Tasks 1, 3, 6. §4 a cable through a clip: Task 3. §5 bundles: Task 5. §6 W1's changes: Tasks 3 (seated), 4 (slack, radius), 5 (slots). §7 the checks: Tasks 6, 8. §8 proposals: Task 8. §9 outputs: Task 7. §10 sequencing: the tasks (Decision 28 moves the showcases before spans), the budget (Decision 30). §11 showcase and help: Tasks 7, 8, 9 (Decision 31 on the push mount). §12 is out of scope, and nothing here builds it. §13: the table above. The user's answers: 1 (propose) Task 8; 2 (k·d + D/2) Tasks 4, 5; 3 (250mm, `span=` to 610mm) Task 8; 4 (the fresh baseline) Task 10.
- **Placeholders.** Tasks 1 to 9 give their code whole (the prototype's, rebased on master `03e713b5`, each task's tests passing at its own commit; the three tests written after the merge placed in Tasks 3, 5 and 8). Task 10 is the controller's.
- **Types and names.** One spelling throughout: `Clip`, `ClipSpec`, `TieSpec`, `MountCut`, `ClipFrame`, `ClipRule`, `mount_plan`, `bundle_d`, `free_radius`, `span_limit`, `propose`; the `mount` record's inputs (`clip`, `row`, `tie`, `buy <item>`) read by name in Task 7. The Names table lists each with its task.
- **Order.** Each task stands on the ones before it: the pin (1), the data (2), the part and its mount (3), W1's corrections (4), bundles (5), the clip rules (6), the machines (7), the span rules and proposals over them (8), the words (9).
- **Which tasks hang on the user's answers.** All four are answered as the plan is written: had answer 1 been "place on request", Task 8 would grow `Cable(clips=)`; had answer 2 kept the centre-line convention, Task 4's radius change and its 18 re-pinned W1 tests and Task 5's bundle radius would go (Measured 4); had answer 3 failed only at 610mm, Task 8's router changes would not be needed (Measured 3); answer 4 sets Task 10's comparison.
- **What could go wrong.** The budget (Measured 2: within it after Task 7's `_undrawn` fix, with little margin; Task 8 Step 5 and Task 10 step 4 measure it); the machines' geometry (Tasks 7 and 8 are design against the checks, prototyped whole); a falsifying example in the fuzz profile; master moving under the branch (the check cache's keys: Task 10 step 1).
