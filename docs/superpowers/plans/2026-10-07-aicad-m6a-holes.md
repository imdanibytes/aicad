# M6a: holes that know what they are for — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give aicad a typed hole vocabulary, `from aicad import hole`, whose constructors (`clearance`, `tapped`, `pilot`, `insert`, `bore`, `panel`) take a fastener and an intent and return a `HoleSpec` that `Holes` cuts at the size the part's process builds, with its own checks, plus the catalog it needs (flat heads, pitches, counterbores, shafts, panel parts), `screw_fits`, `no_interference(allow=)`, per-piece print export and `aicad help holes`.

**Architecture:** The vocabulary is pure Python (`src/aicad/hole/`): a `HoleSpec` is a stack of nominal `Segment`s (circle, D, cone) with sources and check specs; `HoleSpec.resolve(process, profile)` applies the process once (FDM: `[fits] hole`, a bore fit's allowance, nothing for an as-printed pilot; any other process: nominal). `Holes(spec)` records the spec; the kernel (`src/aicad/kernel/holes.py`) resolves it at evaluation for the part's effective process and builds each hole's tool as one history-tagged revolve (circles and cones) or one prism (a D, a teardrop), with a new `seat` role. The checks are declarations in `aicad.checks` (`HoleCheck`, added automatically per spec-made `Holes`; `ScrewFits`), measured by rays in `src/aicad/kernel/hole_checks.py`, never by booleans. `export --each` poses each part's own body for printing.

**Tech Stack:** Python 3.14, build123d/OCP (kernel only: `BRepPrimAPI_MakeRevol` via `sweeps.revolve`, `BRepPrimAPI_MakePrism` via `ops._prism`, `IntCurvesFace_ShapeIntersector`, `BRepBuilderAPI_Transform`), the aicad CLI and MCP server, pytest.

**Spec:** `docs/superpowers/specs/2026-10-07-aicad-m6a-holes-design.md` (approved 2026-10-07; binding). Research: `docs/superpowers/research/2026-10-07-hole-features.md`; its notes in `docs/superpowers/research/research_notes/Hole features in CAD/` (`standards_and_printing.md` holds the cited tables). The first probe: `docs/superpowers/practice/m6a-probe/REPORT.md` and its project.

## Decisions made while planning

Where the spec is open, or conflicts with how the code works, this plan decides (each consistent with the spec's principles: fastener and intent in, refuse don't guess, the process applied once, every number explains itself, old helpers unchanged):

1. **A flat head is found by naming its head.** `lookup()` returns a `head="flat"` bolt only when a query word contains `flat`, `countersunk`, `csk` or `10642`; a bare size (`m3`) or `bolt`/`screw`/`nut` means the socket heads every existing bolt is. This keeps `aicad catalog m3` and the lookup tests exactly as they are, and `lookup("m3 flat")`, `lookup("countersunk")` find the new items.
2. **`aicad catalog` keeps every existing item's line.** A bolt's `pitch` and an insert's `min_wall`/`source` are not printed (the CLI test pins `aicad catalog m3` byte for byte); a flat head prints `head`, `head_angle` and `source`, and shafts and panel parts print all their fields. `hole.*.explain()` shows the rest.
3. **`Bolt` also gains `source`** (None for the existing bolts, ISO 10642's citation for the flat heads), as the spec asks every new value to cite its source.
4. **Hardware ports match by thread.** Two `Bolt`s on mated ports match when their `d` and `pitch` agree (a pitch of None matches any), so an `M3_FLAT` port mates an `M3_HEATSET` one; M3 against M4 is still `port-mismatch`.
5. **Panel parts follow their cited table where the spec's transcription differs** ("only sourced values ship"): `PANEL_M8` is `M8x0.5` with a 2 to 4mm wall (Pepperl+Fuchs's M8×0.5 row; the spec wrote M8x1, 2–4.5mm), `PANEL_M12` has no minimum wall (`panel_min=0mm`; the table gives only "< 4.5mm") and no flat (as the spec), `JACK_712A`'s thread is None (the research could not confirm it).
6. **Tap drills are d − P for every bolt with a pitch.** The metric table values the spec lists all equal d − P; the research has no inch chart, so the inch bolts use the same rule (6-32 gives 2.711mm, the #36 drill's 2.705mm). Inch counterbores are refused (no sourced table). `UNC6_32` keeps `head="socket"` as the spec says of every existing bolt; no seat is offered for it either way.
7. **`[fits] hole` is `Profile.hole_allowance`** (a field, like `gear_backlash`, kept out of `fits`, whose keys are `fit()` modes). The one existing test whose expected message lists the `[fits]` keys (`tests/test_profile.py::test_unknown_fits_key_is_bad_profile_listing_the_valid_ones`) gains `hole` in that list: the only edit to an existing test in this plan.
8. **`aicad.hole` is a package** (`__init__`, `spec`, `make`, `checks`, `help`), pure; its purity is asserted by a new test (`tests/holes/test_purity.py`) rather than by editing `tests/test_meta.py`'s `PURE` tuple.
9. **`free` means normal**, as the spec's alias table (BOSL2's) says, though Optimas labels its H14 column "Free"; `explain()` always names the ISO series (`normal (medium, H13)`), so the number is never ambiguous.
10. **A `HoleSpec` has no separate depth field:** its depth is the sum of its segments' lengths when the last has one (an insert's blind hole), else through (`HoleSpec.depth`).
11. **The kernel resolves a spec at evaluation**, for `process_of(feature's part, active profile)`, because the process is only certain once the tree is built. `Holes(spec)` reads the four profile fields the resolution uses (`hole_allowance`, `max_overhang`, `print_direction`, `process`) while recording, so the part's cache key holds them; the key's `process` entry is the part's *effective* process (its own, an ancestor's, or the project's) whenever its recording read `process`.
12. **A hole's tool is one solid from its builder's history.** A stack of circles and cones (a bore, a counterbore, a countersink) is one `sweeps.revolve` of its half-section; a D or a teardrop is one `ops._prism` of its section. Both were probed while planning (a 90deg countersink revolve: cone semi-angle 45deg, valid cut). A D's flat faces +v of the drilled face, as `Sketch.d_shape`.
13. **A teardrop's clip is a short bridge, not an overhang.** Its flat face is tagged `wall` with key `"clip"`; the `potential-overhang` lint and the `max_overhang()` check leave such faces out. Without this, every horizontal FDM spec hole would warn (the lint does not model bridges).
14. **A teardrop whose apex lies below 1.2·r** (a `max_overhang` of about 56.4deg or more) keeps its point: there is nothing to clip.
15. **Walls round a hole are read by rays.** `thin_walls` (the `min_wall` machinery) only sees opposite flat faces and cannot measure a round boss, so `insert wall` and `pilot wall` cast 36 radial rays at 25, 50 and 75% of the hole's depth from its axis and take the thinnest material run; `under seat` and `panel` cast 8 rays parallel to the axis just outside the hole.
16. **`screw_fits` reads the grip from the build's positions:** from where the head bears (a flat head's top, `recess` below the surface, ISO 10642's length being overall; a socket head's counterbore floor, or the surface) to the `into` hole's mouth, along the axis. It equals "the through hole's material length, seat excluded" when the parts touch, and also counts a gap between them.
17. **`screw_fits` pairs each through hole with its nearest `into` hole**, one to one, not index to index: a lid jointed upside down lists its corners in mirror order. Coaxiality (0.2mm) still fails a misplaced hole.
18. **The stock length a failure names** is the shortest of 4, 5, 6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50mm (ISO 4762's and ISO 10642's preferred lengths, typical) that fits; an inch screw is given the range of lengths that fits.
19. **`allow=` takes a volume through a new unit, `mm3`** (`8*mm3`): aicad has no products of lengths.
20. **`export --each` writes every part that has a body**, tools left out, under `<out>/print/` (`<root>/out/print/` by default); a part pattern whose instances have the same volume and size writes one file with its count. The reply gains `"each": true` and each file's `part`, `count` and `triangles`.
21. **`aicad test --root` and a positional DIR that differ** are refused (exit 2); either alone works.
22. **The `holes-available` hint fires on a bare diameter only**: the `Holes(...)` call's first argument, read from its source line, is a number literal (`3.7*mm`), it equals an ISO 273 clearance (any fit, with or without the profile's `[fits] clearance`) of a catalog screw, or an insert's `hole_d`, and the part's file names that screw or insert. All matches are named. A diameter from `clearance()` or `insert_hole()` is not bare.
23. **`HoleCheck` and `ScrewFits` are declarations in `aicad.checks`**; the automatic checks are appended in `kernel.measure._run_part` (`aicad.hole.checks.auto_checks(part)`), named `<feature>: <kind>` on the part's path (`case` / `inserts: insert wall`).
24. **`hole.tapped` under FDM is refused when the part is built** (`bad-hole` at the `Holes(...)` line), since that is when the process is known; `explain("fdm")` returns the refusal as text instead of raising.
25. **The example:** `examples/enclosure` takes the vocabulary (the knob example keeps `fit()`, which its tests pin): the board's holes `hole.clearance(M3, "close")` (bare 3.2mm, process none), standoffs widened from 7 to 8mm so the insert wall passes, corner bosses with `hole.insert` for the lid, a 3.2mm lid with `hole.clearance(M3_FLAT, seat="countersink")` (1.34mm left under each seat), a pot with a `D_SHAFT_6` shaft and a knob bored with `hole.bore(D_SHAFT_6, fit="press")`, jointed to the shaft's tip, the lid's shaft hole cut by a `Tool`, and `screw_fits` and `no_interference(knob, pcb)` among its checks.
26. **MCP parity:** `aicad://reference/holes` serves `aicad help holes`; the MCP `export` tool takes `each`, the `test` tool `root`.
27. **`Shaft` and `PanelPart` take `source` before their optional fields** (`Shaft(name, d, source, flat=None, length=None)`, `PanelPart(name, thread, hole_d, panel_min, panel_max, source, flat=None, also=())`): a dataclass's required fields come first. Construct them by keyword, as the catalog does.

## File structure

- `src/aicad/catalog/__init__.py`: `Bolt` gains `head`, `head_angle`, `pitch`, `source` and `words`; `Insert` gains `min_wall`, `source`; new `Shaft`, `PanelPart`; `counterbore()`; `lookup()`'s flat-head rule; exports.
- `src/aicad/catalog/data.py`: pitches; `M3_FLAT`..`M6_FLAT`; `COUNTERBORE`; inserts' `min_wall`/`source`; `D_SHAFT_6`, `SHAFT_1_4`; `PANEL_M8`, `PANEL_M12`, `JACK_712A`; `ITEMS`.
- `src/aicad/core/part.py`: `_same_hardware` (thread match) in the joint's hardware check.
- `src/aicad/actions.py`: `catalog_item` for flat heads, shafts, panel parts; `_export` passes `each`; `ACTIONS["export"]` takes `each`.
- `src/aicad/profile.py`: `Profile.hole_allowance`, `[fits] hole`.
- `src/aicad/hole/` (pure): `__init__.py` (the public surface), `spec.py` (`Segment`, `CheckSpec`, `HoleSpec`, `Resolved`, `ResolvedSegment`, `HoleError`, `note_profile_reads`), `make.py` (the six constructors, `tap_drill`, `designation`), `checks.py` (`auto_checks`, the screw-stack numbers), `help.py` (`holes_text`).
- `src/aicad/core/features.py`: `Holes` takes a `HoleSpec`, `teardrop=`, role `seat`.
- `src/aicad/core/units.py`: `mm3`; `require`'s volume example.
- `src/aicad/kernel/holes.py`: `spec_holes` and the tool builders.
- `src/aicad/kernel/ops.py`: `DERIVED_ROLES["holes"]` gains `seat`.
- `src/aicad/kernel/evaluate.py`: `_apply` dispatches spec holes; `_why_no_face` for `seat`; `drilled_frames`.
- `src/aicad/kernel/lint.py`, `src/aicad/kernel/measure.py`: the clip exemption; `HoleCheck`, `ScrewFits`, `no_interference(allow=)` dispatch; `_run_part` appends the automatic checks.
- `src/aicad/kernel/hole_checks.py`: `hole_axes`, the ray readings, `measure_hole_check`, `measure_screw_fits`.
- `src/aicad/checks.py`: `HoleCheck`, `ScrewFits`, `screw_fits()`, `NoInterference.allow`.
- `src/aicad/cache.py`: the effective process in the key.
- `src/aicad/tree.py`: a spec hole's `"hole"` in its feature record.
- `src/aicad/kernel/export.py`, `src/aicad/replies.py`, `src/aicad/cli.py`, `src/aicad/mcp_server.py`: `--each`, `test --root`, `help holes`, `aicad://reference/holes`.
- `src/aicad/_build.py`: the `holes-available` hint.
- `src/aicad/diagnostics.py`: `bad-hole` (STOPPING), `holes-available` (ADVISORY).
- `src/aicad/reference.py`: the `Holes` notes; `README.md`'s generated features section.
- `src/aicad/__init__.py`: `hole`, `screw_fits`, `mm3` and the new catalog items.
- Docs and examples: the skills (`fitting-parts`, `designing-for-fdm`, `housing-electronics`, `machining-parts`, `working-to-a-standard`), `src/aicad/guides/fdm-enclosures.md`, `examples/enclosure/`, `README.md`, the main spec (§4.2, §6, §10), the roadmap, `docs/superpowers/occt-issues.md` when OCCT misbehaves.
- Tests: `tests/holes/` (new, as G1's `tests/mech/`): `__init__.py`, `test_catalog.py`, `test_profile_hole.py`, `test_spec.py`, `test_purity.py`, `test_kernel.py`, `test_cache_key.py`, `test_checks.py`, `test_screw_fits.py`, `test_interference.py`, `test_export_each.py`, `test_discovery.py`, `test_example.py`.

## Global Constraints

From the spec (verbatim):

- "**Fastener and intent in, resolved hole out.** The agent names the screw, insert, shaft or panel part and what the hole is for; aicad resolves every number."
- "**Refuse, don't guess.** A head, size or fit with no table data is an error naming what exists and how to give your own (the Onshape 2017 lesson: a silent wrong countersink)."
- "**The process is applied once, per part.** Specs store nominal (standard) values; the part's process decides the printed size and shape when it is built."
- "**Every number can explain itself.** A resolved hole prints its own derivation with sources."
- "**Old helpers keep working.** `clearance()`, `insert_hole()`, `fit()` and `Holes(diameter, ...)` are unchanged."
- Fit aliases: "`close|fine|H12`, `normal|medium|free|H13`, `loose|coarse|H14`. An unknown name is `unknown-hardware`, listing them."
- "**`recess`** is how far below the surface the head's top sits (default 0.2mm, the shop's "just below flush", 0.13–0.25mm). It deepens a counterbore by `recess` and widens a countersink's mouth by 2·recess·tan(angle/2)."
- "`hole.pilot(screw, kind)` | a screw cuts or forms its own thread in a print | `kind="forming"`: 0.8·d; `kind="machine"`: the tap drill + 0.1mm"; "`hole.insert(insert)` | a heat-set insert | the insert's `hole_d`, blind, `depth` + 1mm".
- "**`hole.tapped` on an FDM part** is refused with the advice: "printed threads below M6 fail; use hole.insert(M3_HEATSET) or hole.pilot(M3, kind='machine')"." *(Changed at the final review: "aicad models no printed threads yet; use hole.insert(M3_HEATSET) or hole.pilot(M3, kind='machine')", true at every size.)*
- "Flat heads, ISO 10642 (90°, theoretical sharp dk = 2.24·d, k = 0.62·d)": `M3_FLAT` 6.72 / 1.86, `M4_FLAT` 8.96 / 2.48, `M5_FLAT` 11.2 / 3.1, `M6_FLAT` 13.44 / 3.72. "The build123d countersink default of 82° (the US angle) is never inherited: every cone takes the head's own angle."
- "Counterbores for socket heads. DIN 974-1 diameters (DIN 373 tooling) M3 6.0, M4 8.0, M5 10.0, M6 11.0; M2.5 5.4 (Machinery's Handbook). Depth = the head height k (= d for ISO 4762) + `recess`."
- "Tap drills (coarse, d − P): M2.5 2.05, M3 2.5, M4 3.3, M5 4.2, M6 5.0". Coarse pitches: "M2.5 0.45, M3 0.5, M4 0.7, M5 0.8, M6 1.0, 6-32 32 TPI, 1/4-20 20 TPI, 3/8-16 16 TPI".
- "`Insert` gains `min_wall` (Ruthex: M3 1.6, M4 2.1; M2.5 takes M3's 1.6, conservatively ...) and `source`. Existing hole sizes are unchanged."
- "`D_SHAFT_6`: 6.0mm with a 4.5mm flat (Bourns PTV09 "F"); `SHAFT_1_4`: a 1/4in round shaft (Alpha 16mm pots)"; "`PANEL_M12`: 12.2mm hole"; "`JACK_712A`: Switchcraft 712A barrel jack, 0.313in hole, panel up to 0.125in"; `PANEL_M8`: "8.2mm hole, 7.1mm flat" (thread and wall per Decision 5).
- "**FDM.** Every circle and D in a spec-made hole gets the printed-hole allowance `[fits] hole` (new key; default 0.2mm ...), and every countersink mouth the same." "**pilots:** EJOT/BT3 0.8·d; the machine-screw pilot, tap drill + 0.1mm"; "**bores:** ... press +0.1mm (QIDI 0.05mm per side), snug +0.25mm (0.1–0.15mm per side), slide +0.4mm (0.3–0.4mm on the diameter). A D's flat gets the same allowance on the across-flat size." "`[fits] hole = 0mm` is the setting for a slicer that compensates holes itself."
- "**Any other process** (`none`, `cnc`, `sls`): nominal values with no allowance. A machined bore is the shaft's nominal diameter, and its fit names an ISO 286 class in the metadata: H7 for snug/slide, "press: give the interference on the drawing"."
- "**Teardrop.** On an FDM part, a plain circular bore whose axis lies within 1° of horizontal (perpendicular to `print_direction`, in the part's own frame, as the print lints judge) is cut as a teardrop. Its two sides rise tangent to the circle at the profile's `max_overhang` (45° default). Its point is clipped flat at 1.2·r above the centre ... `Holes(..., teardrop=False)` turns it off. Seats and D-bores are never teardropped." *(Changed at the final review, P2: a D across a horizontal FDM axis turns flat up and is the teardrop clipped at its flat.)*
- *(Changed at the final review, P1: a spec hole with no depth stops where it first comes out.)* "**Depth** defaults to the spec's (an insert: blind, the insert's length + 1mm; everything else: through). An explicit `depth=` overrides it; for a seated hole it is the depth of the whole hole, seat included." "**Faces:** `wall`, `bottom` and `start` keep their meaning. A seated hole adds `seat`." "**Diameter holes:** `Holes(3.4*mm, ...)` is exactly today's hole: no allowance, no teardrop."
- Checks: "`insert wall` ... ≥ the insert's `min_wall`"; "`pilot wall` ... ≥ 0.5·d"; "`under seat` ... ≥ the profile's `min_wall`"; "`panel` ... within the part's `panel_min`…`panel_max`". "A failing check names its fix".
- `screw_fits`: "coaxial in the assembly pose, within 0.2mm"; engagement minimum "an insert's length − 1mm ..., a pilot's 2·d ..., or a tapped hole's 1·d"; "the screw does not bottom out: engagement ≤ the blind depth below the face"; "Its failure names the stock length that fits".
- "`no_interference(a, b, allow=None)` gains `allow`, a volume. The check passes when the overlap is at most that volume, and it always reports the measured overlap volume".
- "`aicad export TARGET --each [--format stl|3mf|step]` writes one file per part that has a body, to `out/print/<part path>.<ext>`." Pose: "rotated so `print_direction` is +z and moved so its lowest point sits on z = 0 with its footprint centred on the origin." "A pattern of identical instances writes one file, and the reply gives its count." "Tools and parts without a body are not written." "`--each` and `--part` together export each part in that subtree."
- "`aicad test` takes `--root` like every other command; the positional form keeps working."
- Codes: "`unknown-hardware`: an unknown fit name, or a screw, head or size with no table data. Existing code, new messages." "`bad-hole`: a spec misused. Covers a seat that doesn't match the head, `hole.tapped` under FDM, `recess` < 0, `kind` not forming/machine, a bore fit not press/snug/slide, or `depth=` shorter than a seat." "`holes-available`: the info hint".
- Out of scope (spec §8): modelled threads; ISO 7046, pan and button heads; bridged counterbores; drawing callouts; calibration coupons; machined fit classes beyond H7; changing `fit()`'s `press` or `insert_hole()`'s default; Shell after Chamfer.

Project rules:

- **Purity:** `aicad.catalog` and `aicad.hole` are pure Python and never import OCP or `aicad.kernel` (`tests/test_meta.py` covers `aicad.catalog`; `tests/holes/test_purity.py` covers `aicad.hole`). `aicad.core` imports `aicad.hole` lazily, inside `Holes.__init__`.
- **Old behaviour:** `clearance()`, `insert_hole()`, `fit()` and `Holes(diameter, ...)` keep their exact behaviour, and every existing test passes unchanged (the single exception is Decision 7's key list).
- **Errors:** every refusal is an `AicadError` with a code, reported at the user's source line (`caller_source()`), naming the fix. No stray built-in exceptions (`tests/test_errors.py`). Every new code goes in a set in `aicad.diagnostics` and in main spec §4.2 (`tests/test_meta.py`).
- **Units:** lengths are `Quantity` (`mm`), angles `deg`, volumes `mm3`; internals compute in floats (mm, degrees) and return Quantities.
- **Interfaces:** the CLI and MCP give the same answers; the reply schema stays 1; new keys are additive.
- **OCCT:** run crash-prone OpenCascade probes with `uv run python tools/quiet.py probe.py`. Every OpenCascade misbehaviour found gets an entry in `docs/superpowers/occt-issues.md` (next free ID after OCCT-040), in the same commit as its guard.
- **Tests:** run with `uv run pytest`. Only one full suite at a time (it takes about 20 minutes, and parallel suites overload the machine): each task runs its own targeted test files, never the full suite; the full suite runs once, in Task 10. Sweep stray python processes of your own afterwards (`pgrep -fl python`).
- **Commits:** local only, never push, on branch `m6a`. Every commit message ends with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Size:** build the product; once a feature is correct and tested, stop. Evaluation is one probe session (Task 10), no scored harness.

## Names used in every task

| name | where | what |
|---|---|---|
| `Bolt(..., head="socket", head_angle=None, pitch=None, source=None)`, `Bolt.words` | `aicad.catalog` | `head` `"socket"`/`"flat"` |
| `Insert(..., min_wall=None, source=None)` | `aicad.catalog` | |
| `Shaft(name, d, source, flat=None, length=None)`, `PanelPart(name, thread, hole_d, panel_min, panel_max, source, flat=None, also=())` | `aicad.catalog` | kinds `shaft`, `panel_part` |
| `counterbore(bolt) -> (Quantity, str) \| None`, `COUNTERBORE`, `FLAT_WORDS` | `aicad.catalog`, `catalog.data` | |
| `M3_FLAT`..`M6_FLAT`, `D_SHAFT_6`, `SHAFT_1_4`, `PANEL_M8`, `PANEL_M12`, `JACK_712A` | `aicad.catalog.data`, `aicad` | |
| `Profile.hole_allowance` (`[fits] hole`, 0.2mm) | `aicad.profile` | |
| `HoleError` (`bad-hole`), `Segment`, `CheckSpec`, `HoleSpec`, `ResolvedSegment`, `Resolved`, `note_profile_reads()`, `BORE_FITS`, `TEARDROP_WITHIN`, `TEARDROP_CLIP` | `aicad.hole.spec` | |
| `clearance(screw, fit="normal", seat=None, recess=0.2*mm)`, `tapped(screw)`, `pilot(screw, kind)`, `insert(insert)`, `bore(shaft, fit="snug")`, `panel(part)`, `tap_drill(bolt, what, source)`, `designation(bolt)`, `FIT_ALIASES` | `aicad.hole.make`, `aicad.hole` | |
| `auto_checks(part) -> list[HoleCheck]`, `bearing_depth(spec)`, `min_engagement(spec) -> (Quantity, str)`, `STOCK_MM`, `fitting_length(screw, grip, lo, hi)`, `size_name(bolt)` | `aicad.hole.checks` | |
| `holes_text()` | `aicad.hole.help` | `aicad help holes` |
| `Holes(diameter, depth=None, at=None, *, teardrop=True)`: `.spec`, `.teardrop`, `ROLES` + `"seat"` | `aicad.core.features` | `diameter` takes a `HoleSpec` |
| `spec_holes(target, frame, feature, profile)` | `aicad.kernel.holes` | |
| `drilled_frames(owner: Built, holes) -> list[Frame]` | `aicad.kernel.evaluate` | |
| `HoleAxis`, `hole_axes(owner, holes)`, `measure_hole_check(node, decl, profile)`, `measure_screw_fits(node, decl, profile)`, `Outcome` | `aicad.kernel.hole_checks` | |
| `HoleCheck(holes, kind)`, `ScrewFits(screw, length, through, into)`, `screw_fits(screw, length, *, through, into, name=None)`, `NoInterference.allow` | `aicad.checks` | |
| `mm3` | `aicad.core.units`, `aicad` | |
| `export(result, fmt, *, part=None, out_dir=None, profile=None, each=False)` | `aicad.kernel.export` | |
| codes `bad-hole`, `holes-available` | `aicad.diagnostics` | |
| `HOLES_URI = "aicad://reference/holes"` | `aicad.mcp_server` | |

## The numbers (shared by Tasks 1, 3, 4, 5, 6)

Nominal, then FDM with the default `[fits] hole` of 0.2mm (spec §9 criterion 1):

| spec | nominal (none, cnc, sls) | FDM |
|---|---|---|
| `hole.clearance(M3)` | bore 3.4 | 3.6 |
| `hole.clearance(M3_FLAT, seat="countersink")` | mouth 7.12 (6.72 + 2·0.2·tan45°), cone 90° 1.86 deep, bore 3.4 | mouth 7.32, bore 3.6, cone still 1.86 deep |
| `hole.clearance(M3, seat="counterbore")` | 6.0 × 3.2 (k 3.0 + 0.2), bore 3.4 | 6.2 × 3.2, bore 3.6 |
| `hole.insert(M3_HEATSET)` | 4.0 × 6.7 blind | 4.2 × 6.7 |
| `hole.pilot(M3, kind="forming")` | 2.4 | 2.4 (as printed) |
| `hole.pilot(M3, kind="machine")` | 2.6 (2.5 + 0.1) | 2.6 |
| `hole.bore(D_SHAFT_6)` (snug) | 6.0, flat 4.5, H7 | 6.25, flat 4.75 |
| `hole.bore(D_SHAFT_6, fit="press")` / `"slide"` | 6.0, flat 4.5 | 6.1 / 6.4 |
| `hole.tapped(M3)` | 2.5, thread `M3x0.5` | refused (`bad-hole`) |
| `hole.panel(PANEL_M8)` | 8.2, flat 7.1 | 8.4, flat 7.3 |

Countersink cone length: (mouth − bore)/(2·tan(angle/2)) = (7.12 − 3.4)/2 = 1.86mm; FDM adds the same to both, so the length holds. Teardrop (FDM, r the resolved radius, α = `max_overhang`): tangent points (±r·cos α, r·sin α) along the print direction, apex r/sin α, clip at h = 1.2·r of half-width (r/sin α − h)·tan α (0.214·r at 45°).

---

### Task 1: The catalog grows (heads, pitches, counterbores, inserts, shafts, panel parts)

**Files:**
- Modify: `src/aicad/catalog/__init__.py` (`Bolt` at :24-58, `Insert` at :61-80, new `Shaft` and `PanelPart` after `WoodScrew`, the `data` import at :324-359, new `counterbore()` after `clearance_table()` at :385-394, `lookup()` at :433-470, `__all__` at :473-479), `src/aicad/catalog/data.py` (module docstring, bolts at :29-50, inserts at :71-75, `ITEMS` at :187-188), `src/aicad/core/part.py` (`_bolt` at :1620 and the hardware check at :1786), `src/aicad/actions.py` (`catalog_item` at :350-394), `src/aicad/__init__.py` (`_LAZY`, `__all__`).
- Create: `tests/holes/__init__.py` (empty), `tests/holes/test_catalog.py`.

**Interfaces:**
- *Consumes:* `CatalogError`, `require`, `value_text`, `lookup`'s token rules (`aicad.catalog`).
- *Produces:*
  - `Bolt` fields, after `clearances`: `head: str = "socket"`, `head_angle: Quantity | None = None`, `pitch: Quantity | None = None`, `source: str | None = field(default=None, compare=False)`; `BOLT_HEADS = ("socket", "flat")`; `Bolt.words` (a flat head's `("flat", "countersunk", "csk", "10642")`, else `()`).
  - `Insert` fields: `min_wall: Quantity | None = None`, `source: str | None = field(default=None, compare=False)`.
  - `Shaft(name, d, source, flat=None, length=None)`, kind `"shaft"`, `words` (`("d", "d-shaft", "flatted")` with a flat, else `("round",)`).
  - `PanelPart(name, thread, hole_d, panel_min, panel_max, source, flat=None, also=())`, kind `"panel_part"`, `words` = `also`.
  - `counterbore(bolt) -> tuple[Quantity, str] | None`: a socket head's counterbore diameter and its source, by name, else a catalog socket bolt's of the same `d`; None otherwise.
  - `FLAT_WORDS = ("flat", "countersunk", "csk", "10642")`.
  - Items `M3_FLAT`, `M4_FLAT`, `M5_FLAT`, `M6_FLAT`, `D_SHAFT_6`, `SHAFT_1_4`, `PANEL_M8`, `PANEL_M12`, `JACK_712A`, importable from `aicad` and `aicad.catalog`; `COUNTERBORE` in `aicad.catalog.data`.

- [ ] **Step 1: Write the failing tests** in `tests/holes/test_catalog.py`:

```python
"""The catalog for the hole vocabulary (M6a Task 1, spec §2): head types and pitches on Bolt, ISO 10642 flat
heads, counterbores, inserts' minimum walls, shafts and panel parts, each value from its cited source, and lookup()
finding them while a bare size still means the socket head."""
import json
import re

import pytest

import aicad
from aicad import (BEARING_608, D_SHAFT_6, JACK_712A, M2_5, M2_5_HEATSET, M3, M3_FLAT, M3_HEATSET, M4, M4_FLAT,
                   M4_HEATSET, M5, M5_FLAT, M6, M6_FLAT, PANEL_M8, PANEL_M12, SHAFT_1_4, UNC1_4_20, UNC3_8_16,
                   UNC6_32, Bolt, Box, Holes, Insert, Part, PanelPart, Shaft, clearance, deg, inch, mm)
from aicad.catalog import CatalogError, counterbore, lookup
from aicad.catalog.data import WOOD_SCREWS
from aicad.core.graph import ModelError
from aicad.core.part import mate
from aicad.profile import Profile


def test_every_existing_bolt_is_a_socket_head_with_its_coarse_pitch():
    pitches = {M2_5: 0.45 * mm, M3: 0.5 * mm, M4: 0.7 * mm, M5: 0.8 * mm, M6: 1.0 * mm,
               UNC6_32: inch / 32, UNC1_4_20: inch / 20, UNC3_8_16: inch / 16}
    for bolt, pitch in pitches.items():
        assert bolt.head == "socket" and bolt.head_angle is None, bolt
        assert bolt.pitch.value == pytest.approx(pitch.value), bolt


@pytest.mark.parametrize("bolt, d, dk, k, pitch", [
    (M3_FLAT, 3, 6.72, 1.86, 0.5), (M4_FLAT, 4, 8.96, 2.48, 0.7), (M5_FLAT, 5, 11.2, 3.1, 0.8),
    (M6_FLAT, 6, 13.44, 3.72, 1.0),
])
def test_the_iso_10642_flat_heads(bolt, d, dk, k, pitch):
    assert (bolt.d, bolt.head_d, bolt.head_h, bolt.pitch) == (d * mm, dk * mm, k * mm, pitch * mm)
    assert bolt.head == "flat" and bolt.head_angle == 90 * deg
    assert "engineersedge.com/hardware/bs_en_iso_10642_14583.htm" in bolt.source


def test_a_flat_head_takes_its_sizes_clearances():
    assert clearance(M3_FLAT, "normal", Profile()) == clearance(M3, "normal", Profile())


@pytest.mark.parametrize("args, message", [
    (dict(head="pan"), "head must be one of socket, flat"),
    (dict(head="flat"), "a flat head gives head_angle"),
    (dict(head_angle=90 * deg), "a flat head gives head_angle"),
    (dict(head="flat", head_angle=200 * deg), "between 0 and 180deg"),
    (dict(pitch=0 * mm), "pitch must be positive"),
])
def test_a_bolt_of_your_own_is_checked(args, message):
    given = dict(name="M2", d=2 * mm, head_d=3.8 * mm, head_h=2 * mm, nut_af=4 * mm, nut_h=1.6 * mm)
    with pytest.raises(CatalogError, match=re.escape(message)) as exc:
        Bolt(**{**given, **args})
    assert exc.value.code == "bad-feature-args"


def test_counterbores_are_din_974_and_machinerys_handbook():
    for bolt, d in ((M2_5, 5.4), (M3, 6.0), (M4, 8.0), (M5, 10.0), (M6, 11.0)):
        diameter, source = counterbore(bolt)
        assert diameter == d * mm, bolt
        assert ("amesweb.info" in source) if bolt is M2_5 else ("ruko.de" in source)
    low = Bolt(name="M3_LOW", d=3 * mm, head_d=5.5 * mm, head_h=1.65 * mm, nut_af=5.5 * mm, nut_h=2.4 * mm)
    assert counterbore(low)[0] == 6.0 * mm  # a socket head of a catalog size
    assert counterbore(M3_FLAT) is None and counterbore(UNC1_4_20) is None and counterbore(UNC6_32) is None


def test_inserts_carry_their_minimum_wall_and_source_with_their_holes_unchanged():
    assert (M3_HEATSET.hole_d, M3_HEATSET.depth, M3_HEATSET.min_wall) == (4.0 * mm, 5.7 * mm, 1.6 * mm)
    assert (M4_HEATSET.hole_d, M4_HEATSET.depth, M4_HEATSET.min_wall) == (5.6 * mm, 8.1 * mm, 2.1 * mm)
    assert (M2_5_HEATSET.hole_d, M2_5_HEATSET.depth, M2_5_HEATSET.min_wall) == (3.5 * mm, 4.0 * mm, 1.6 * mm)
    assert "3djake" in M3_HEATSET.source and "3djake" in M4_HEATSET.source
    assert Insert(name="M2_HEATSET", bolt=M2_5, hole_d=3.2 * mm, depth=4 * mm).min_wall is None


def test_the_shafts():
    assert (D_SHAFT_6.d, D_SHAFT_6.flat) == (6 * mm, 4.5 * mm) and "PTV09" in D_SHAFT_6.source
    assert (SHAFT_1_4.d, SHAFT_1_4.flat) == (0.25 * inch, None) and "amplifiedparts" in SHAFT_1_4.source
    with pytest.raises(CatalogError, match="flat must be between 0 and d"):
        Shaft(name="BAD", d=5 * mm, flat=5 * mm, source="mine")


def test_the_panel_parts():
    assert (PANEL_M8.thread, PANEL_M8.hole_d, PANEL_M8.flat) == ("M8x0.5", 8.2 * mm, 7.1 * mm)
    assert (PANEL_M8.panel_min, PANEL_M8.panel_max) == (2 * mm, 4 * mm)
    assert (PANEL_M12.thread, PANEL_M12.hole_d, PANEL_M12.flat) == ("M12x1", 12.2 * mm, None)
    assert (PANEL_M12.panel_min, PANEL_M12.panel_max) == (0 * mm, 4.5 * mm)
    assert (JACK_712A.thread, JACK_712A.hole_d, JACK_712A.panel_max) == (None, 0.313 * inch, 0.125 * inch)
    assert "pepperl-fuchs" in PANEL_M8.source and "digikey" in JACK_712A.source
    with pytest.raises(CatalogError, match="panel_min is over panel_max"):
        PanelPart(name="BAD", thread=None, hole_d=8 * mm, panel_min=3 * mm, panel_max=2 * mm, source="mine")


def test_lookup_finds_the_new_items():
    assert lookup("m3 flat") == [M3_FLAT]
    assert lookup("M3_FLAT") == [M3_FLAT]
    assert lookup("countersunk") == [M3_FLAT, M4_FLAT, M5_FLAT, M6_FLAT,
                                     *[w for w in WOOD_SCREWS if w.head == "countersunk"]]
    assert lookup("d shaft") == [D_SHAFT_6]
    assert lookup("shaft") == [D_SHAFT_6, SHAFT_1_4]
    assert lookup("panel") == [PANEL_M8, PANEL_M12, JACK_712A]
    assert lookup("jack") == [JACK_712A]


def test_a_bare_size_and_bolt_still_mean_the_socket_heads():
    assert lookup("m3") == [M3, M3_HEATSET]
    assert not {M3_FLAT, M4_FLAT} & set(lookup("bolt") + lookup("screw") + lookup("nut"))


def test_aicad_catalog_prints_the_new_fields_of_the_new_items(capsys):
    from aicad.cli import main

    assert main(["catalog", "m3 flat"]) == 0
    line = capsys.readouterr().out.splitlines()[0]
    assert line.startswith("bolt M3_FLAT  d=3mm head_d=6.72mm head_h=1.86mm nut_af=5.5mm nut_h=2.4mm head=flat "
                           "head_angle=90deg source=")
    assert main(["catalog", "D_SHAFT_6", "--json"]) == 0
    [item] = json.loads(capsys.readouterr().out)["items"]
    assert item["kind"] == "shaft" and item["d"] == {"value": 6.0, "unit": "mm"} and item["flat"]["value"] == 4.5
    assert main(["catalog", "PANEL_M8", "--json"]) == 0
    [item] = json.loads(capsys.readouterr().out)["items"]
    assert item["kind"] == "panel_part" and item["thread"] == "M8x0.5" and item["panel_max"]["value"] == 4.0


def test_the_new_items_are_exported_from_aicad():
    for name in ("M3_FLAT", "M4_FLAT", "M5_FLAT", "M6_FLAT", "D_SHAFT_6", "SHAFT_1_4", "PANEL_M8", "PANEL_M12",
                 "JACK_712A", "Shaft", "PanelPart"):
        assert name in aicad.__all__ and getattr(aicad, name) is not None, name


class Lid(Part):
    bolt: Bolt = M3_FLAT

    def build(self):
        self.base = Box(20 * mm, 20 * mm, 3 * mm)
        self.holes = Holes(3.4 * mm).through(self.base.top)
        self.port("mount", self.base.top, hardware=self.bolt)


class Boss(Part):
    def build(self):
        self.base = Box(20 * mm, 20 * mm, 5 * mm)
        self.port("mount", self.base.top, hardware=M3_HEATSET)


def test_a_flat_head_mates_the_insert_of_its_thread():
    class Assy(Part):
        def build(self):
            self.boss = Boss()
            self.lid = Lid()
            mate(self.boss.mount, self.lid.mount)

    assert len(Assy().record().mates) == 1


def test_a_flat_head_of_another_thread_is_still_a_port_mismatch():
    class Assy(Part):
        def build(self):
            self.boss = Boss()
            self.lid = Lid(bolt=M4_FLAT)
            mate(self.boss.mount, self.lid.mount)

    with pytest.raises(ModelError) as exc:
        Assy().record()
    assert exc.value.code == "port-mismatch"
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/holes/test_catalog.py -q` fails at import (`cannot import name 'D_SHAFT_6' from 'aicad'`).

- [ ] **Step 3: Extend the classes** in `src/aicad/catalog/__init__.py`.
  - `Bolt`: the docstring gains "`head` is `"socket"` (ISO 4762, every bolt before M6a) or `"flat"` (a countersunk head, ISO 10642's for the catalog's `M3_FLAT` to `M6_FLAT`), `head_angle` a flat head's cone (included), `pitch` its coarse thread pitch (a tapped hole's drill is d − P), `source` the head's table. A flat head of your own: `Bolt(name="M3_FLAT_MINE", d=3*mm, head_d=6.72*mm, head_h=1.86*mm, nut_af=5.5*mm, nut_h=2.4*mm, head="flat", head_angle=90*deg, pitch=0.5*mm)`". Fields after `clearances`, before `kind`:

```python
    head: str = "socket"
    head_angle: Quantity | None = None
    pitch: Quantity | None = None
    source: str | None = field(default=None, compare=False)
```

    `__post_init__` checks the head first, then (unchanged) the clearances:

```python
    def __post_init__(self):
        if self.head not in BOLT_HEADS:
            raise CatalogError(f"Bolt {self.name} head must be one of {', '.join(BOLT_HEADS)}, got "
                               f"{value_text(self.head)}", code="bad-feature-args")
        if (self.head_angle is None) == (self.head == "flat"):
            raise CatalogError(f"Bolt {self.name}: a flat head gives head_angle (its cone, 90*deg for ISO 10642), "
                               "a socket head none", code="bad-feature-args")
        if self.head_angle is not None:
            angle = require(self.head_angle, "angle", f"Bolt {self.name} head_angle")
            if not 0 < angle.value < 180:
                raise CatalogError(f"Bolt {self.name} head_angle must be between 0 and 180deg, got {angle}",
                                   code="bad-feature-args")
        if self.pitch is not None:
            pitch = require(self.pitch, "length", f"Bolt {self.name} pitch")
            if not pitch.value > 0:
                raise CatalogError(f"Bolt {self.name} pitch must be positive, got {pitch}", code="bad-feature-args")
        if self.clearances is None:
            return
        # ... the existing clearances checks, unchanged

    @property
    def words(self) -> tuple[str, ...]:
        """Its own words for `lookup()`: a flat head's (`FLAT_WORDS`), which a query must name to find it; a socket
        head has none."""
        return FLAT_WORDS if self.head == "flat" else ()
```

    with, above the class, `BOLT_HEADS = ("socket", "flat")` and `FLAT_WORDS = ("flat", "countersunk", "csk", "10642")  # the words that find a flat head (M6a)`.
  - `Insert`: docstring gains "`min_wall` the least wall round its hole (the maker's; the `insert wall` check of `hole.insert`), `source` its datasheet"; fields after `depth`: `min_wall: Quantity | None = None` and `source: str | None = field(default=None, compare=False)`.
  - After `WoodScrew`:

```python
@dataclass(frozen=True)
class Shaft:
    """A shaft a hole fits round (M6a): `d` its diameter, `flat` the size across a D-shaft's flat (from the flat to
    the far side; None: round), `length` its length where the maker gives one, `source` its drawing. One the
    catalog lacks is your own, which `hole.bore()` takes: `Shaft(name="MY_SHAFT", d=5*mm, flat=4.5*mm,
    source="the motor's datasheet")`."""

    name: str
    d: Quantity
    source: str
    flat: Quantity | None = None
    length: Quantity | None = None
    kind: str = field(default="shaft", init=False, repr=False)
    # Words `lookup()` also matches (with each shaft's own `words`: a D's "d", a round one's "round").
    aliases: ClassVar[tuple[str, ...]] = ("shaft", "pot shaft", "knob shaft")

    def __post_init__(self):
        d = require(self.d, "length", f"Shaft {self.name} d")
        if not d.value > 0:
            raise CatalogError(f"Shaft {self.name} d must be positive, got {d}", code="bad-feature-args")
        if self.flat is not None:
            flat = require(self.flat, "length", f"Shaft {self.name} flat")
            if not 0 < flat.value < d.value:
                raise CatalogError(f"Shaft {self.name} flat must be between 0 and d ({d}), got {flat}",
                                   code="bad-feature-args")
        if self.length is not None and not require(self.length, "length", f"Shaft {self.name} length").value > 0:
            raise CatalogError(f"Shaft {self.name} length must be positive, got {self.length}", code="bad-feature-args")

    @property
    def words(self) -> tuple[str, ...]:
        """Its own words for `lookup()`, each matched whole: `"d shaft"` finds a D-shaft, not a round one."""
        return ("d", "d-shaft", "flatted") if self.flat is not None else ("round",)

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"Shaft({self.name})"


@dataclass(frozen=True)
class PanelPart:
    """A panel-mount part (M6a): its `thread` (a designation; None where no source confirms it), the panel hole
    `hole_d` its maker draws, `flat` the width across its anti-rotation flat (None: a round hole), and the panel it
    clamps, `panel_min` to `panel_max` thick. `source` cites the drawing; `also` are more words `lookup()` matches
    (`"jack"`). Your own, which `hole.panel()` takes: `PanelPart(name="MY_JACK", thread="M8x0.75",
    hole_d=8.2*mm, panel_min=1*mm, panel_max=3*mm, source="the jack's datasheet")`."""

    name: str
    thread: str | None
    hole_d: Quantity
    panel_min: Quantity
    panel_max: Quantity
    source: str
    flat: Quantity | None = None
    also: tuple[str, ...] = ()
    kind: str = field(default="panel_part", init=False, repr=False)
    # Words `lookup()` also matches (with each part's `also`).
    aliases: ClassVar[tuple[str, ...]] = ("panel", "panel mount", "panel-mount", "bushing")

    def __post_init__(self):
        hole = require(self.hole_d, "length", f"PanelPart {self.name} hole_d")
        if not hole.value > 0:
            raise CatalogError(f"PanelPart {self.name} hole_d must be positive, got {hole}", code="bad-feature-args")
        if self.flat is not None:
            flat = require(self.flat, "length", f"PanelPart {self.name} flat")
            if not 0 < flat.value < hole.value:
                raise CatalogError(f"PanelPart {self.name} flat must be between 0 and hole_d ({hole}), got {flat}",
                                   code="bad-feature-args")
        lo = require(self.panel_min, "length", f"PanelPart {self.name} panel_min")
        hi = require(self.panel_max, "length", f"PanelPart {self.name} panel_max")
        if lo.value < 0 or not hi.value > 0:
            raise CatalogError(f"PanelPart {self.name}: panel_min is 0mm or more and panel_max over 0mm, got {lo} "
                               f"and {hi}", code="bad-feature-args")
        if lo.value > hi.value:
            raise CatalogError(f"PanelPart {self.name}: panel_min is over panel_max", code="bad-feature-args")

    @property
    def words(self) -> tuple[str, ...]:
        return tuple(self.also)

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"PanelPart({self.name})"
```

- [ ] **Step 4: The values** in `src/aicad/catalog/data.py`. The module docstring gains: "Pitches: ISO 261's coarse series (Optimas' tap-drill table), and the inch screws' threads per inch. Flat heads (M6a): ISO 10642's theoretical sharp dk and k max (Engineers Edge). Counterbores (M6a): DIN 974-1 as DIN 373 tooling cuts them (RUKO), M2.5 Machinery's Handbook's (AmesWeb). Inserts' minimum walls: Ruthex's (3DJake's listing). Shafts and panel parts (M6a): their makers' drawings, cited in `source`." Then:
  - each existing bolt gains its pitch (and nothing else): `M2_5 ... pitch=0.45 * mm`, `M3 ... pitch=0.5 * mm`, `M4 ... pitch=0.7 * mm`, `M5 ... pitch=0.8 * mm`, `M6 ... pitch=1.0 * mm`, `UNC6_32 ... pitch=inch / 32`, `UNC1_4_20 ... pitch=inch / 20`, `UNC3_8_16 ... pitch=inch / 16`, with a comment above `M2_5`: `# coarse pitches: ISO 261's, as Optimas' tap-drill table lists them (https://optimas.com/technical-resources/tapping-sizes/); the inch screws' threads per inch (32, 20, 16)`;
  - after `UNC3_8_16`:

```python
# ISO 10642 hexagon socket countersunk (flat) heads, 90deg: the theoretical sharp head diameter dk (2.24·d) and the
# head height k max (0.62·d), per Engineers Edge's BS EN ISO 10642 table; their nuts are ISO 4032's, as the cap
# screws'. ISO 10642 has no M2.5; ISO 7046's cross-recessed heads are not verified (M6a spec §2).
_ISO_10642 = ("ISO 10642 socket countersunk head, theoretical sharp dk and k max (Engineers Edge): "
              "https://engineersedge.com/hardware/bs_en_iso_10642_14583.htm")
M3_FLAT = Bolt(name="M3_FLAT", d=3 * mm, head_d=6.72 * mm, head_h=1.86 * mm, nut_af=5.5 * mm, nut_h=2.4 * mm,
               head="flat", head_angle=90 * deg, pitch=0.5 * mm, source=_ISO_10642)
M4_FLAT = Bolt(name="M4_FLAT", d=4 * mm, head_d=8.96 * mm, head_h=2.48 * mm, nut_af=7.0 * mm, nut_h=3.2 * mm,
               head="flat", head_angle=90 * deg, pitch=0.7 * mm, source=_ISO_10642)
M5_FLAT = Bolt(name="M5_FLAT", d=5 * mm, head_d=11.2 * mm, head_h=3.1 * mm, nut_af=8.0 * mm, nut_h=4.7 * mm,
               head="flat", head_angle=90 * deg, pitch=0.8 * mm, source=_ISO_10642)
M6_FLAT = Bolt(name="M6_FLAT", d=6 * mm, head_d=13.44 * mm, head_h=3.72 * mm, nut_af=10.0 * mm, nut_h=5.2 * mm,
               head="flat", head_angle=90 * deg, pitch=1.0 * mm, source=_ISO_10642)

# Counterbores for ISO 4762 socket heads, by bolt name: (diameter, source). The depth is the head height k plus the
# hole's recess (`hole.clearance`). No sourced inch table: an inch counterbore is refused.
_DIN_974 = ("DIN 974-1 counterbore diameters, as DIN 373 counterbores cut them (RUKO): "
            "https://ruko.de/de/produkte/senker/flachsenker-din373-hss-zylinderschaft-guetegrad-fein-dgl")
_MH = ("Machinery's Handbook counterbore diameters (AmesWeb): "
       "https://amesweb.info/Screws/Metric-Counterbore-Hole-Dimensions-Chart.aspx")
COUNTERBORE = {"M2_5": (5.4 * mm, _MH), "M3": (6.0 * mm, _DIN_974), "M4": (8.0 * mm, _DIN_974),
               "M5": (10.0 * mm, _DIN_974), "M6": (11.0 * mm, _DIN_974)}
```

  - the inserts gain their walls and sources (hole sizes unchanged):

```python
_RUTHEX = ("Ruthex standard inserts (3DJake's listing): M3 hole 4.0mm, 5.7mm long, wall 1.6mm; M4 5.6mm, 8.1mm, "
           "2.1mm: https://www.3djake.ch/de-CH/ruthex/m2-m3-m4-m5-gewindeeinsatz-sortimentskasten")
M2_5_HEATSET = Insert(name="M2_5_HEATSET", bolt=M2_5, hole_d=3.5 * mm, depth=4.0 * mm, min_wall=1.6 * mm,
                      source="typical: a short M2.5 insert's 3.5mm hole, 4mm deep; its wall M3's 1.6mm, "
                             "conservatively (no M2.5 figure found); " + _RUTHEX)
M3_HEATSET = Insert(name="M3_HEATSET", bolt=M3, hole_d=4.0 * mm, depth=5.7 * mm, min_wall=1.6 * mm, source=_RUTHEX)
M4_HEATSET = Insert(name="M4_HEATSET", bolt=M4, hole_d=5.6 * mm, depth=8.1 * mm, min_wall=2.1 * mm, source=_RUTHEX)
```

  - after the wood screws:

```python
# Shafts and panel-mount parts (M6a): the makers' drawings. Items whose limits the research only inferred (the M7
# pot bushing) are left out.
D_SHAFT_6 = Shaft(name="D_SHAFT_6", d=6 * mm, flat=4.5 * mm,
                  source="Bourns PTV09 'F' shaft: 6.0mm, 4.5mm across the flat: "
                         "https://www.bourns.com/docs/Product-Datasheets/PTV09.pdf")
SHAFT_1_4 = Shaft(name="SHAFT_1_4", d=0.25 * inch,
                  source="Alpha 16mm pots: a 1/4in (6.35mm) solid shaft (Amplified Parts): "
                         "https://www.amplifiedparts.com/node/9608")
_PF = "https://files.pepperl-fuchs.com/webcat/navi/productInfo/pds/124355_eng.pdf"
PANEL_M8 = PanelPart(name="PANEL_M8", thread="M8x0.5", hole_d=8.2 * mm, flat=7.1 * mm, panel_min=2 * mm,
                     panel_max=4 * mm, source=f"Pepperl+Fuchs panel cutout, M8x0.5 row: hole 8.2mm, 7.1mm across "
                                              f"the anti-rotation flat, a 2 to 4mm wall: {_PF}")
PANEL_M12 = PanelPart(name="PANEL_M12", thread="M12x1", hole_d=12.2 * mm, panel_min=0 * mm, panel_max=4.5 * mm,
                      source=f"Pepperl+Fuchs panel cutout, M12x1 row: hole 12.2mm, a wall under 4.5mm (no minimum "
                             f"given): {_PF}")
JACK_712A = PanelPart(name="JACK_712A", thread=None, hole_d=0.313 * inch, panel_min=0 * mm, panel_max=0.125 * inch,
                      also=("jack", "barrel", "dc", "switchcraft"),
                      source="Switchcraft 712A barrel jack: a 0.313in hole, panels up to 0.125in (Digi-Key); its "
                             "thread is unconfirmed: https://digikey.cn/en/products/detail/switchcraft-inc/712A/109407")
```

  - `ITEMS` (the flat heads after the inch screws, the new kinds last):

```python
ITEMS = [M2_5, M3, M4, M5, M6, UNC6_32, UNC1_4_20, UNC3_8_16, M3_FLAT, M4_FLAT, M5_FLAT, M6_FLAT, M2_5_HEATSET,
         M3_HEATSET, M4_HEATSET, BEARING_608, USB_C, *CONTACTS, *WOOD_SCREWS, D_SHAFT_6, SHAFT_1_4, PANEL_M8,
         PANEL_M12, JACK_712A]
```

  - `from aicad.catalog import Bearing, Bolt, Connector, Contact, Insert, PanelPart, Shaft, WoodScrew`.

- [ ] **Step 5: `counterbore()`, `lookup()` and the exports** in `src/aicad/catalog/__init__.py`. The `data` import adds `COUNTERBORE, D_SHAFT_6, JACK_712A, M3_FLAT, M4_FLAT, M5_FLAT, M6_FLAT, PANEL_M8, PANEL_M12, SHAFT_1_4`. After `clearance_table()`:

```python
def counterbore(bolt: Bolt) -> tuple[Quantity, str] | None:
    """The counterbore diameter for a socket head and its source (DIN 974-1, M2.5 Machinery's Handbook): by the
    bolt's name, else a catalog socket bolt's of the same `d`; None for a flat head or a size with no table."""
    if bolt.head != "socket":
        return None
    if bolt.name in COUNTERBORE:
        return COUNTERBORE[bolt.name]
    same = next((b for b in ITEMS if isinstance(b, Bolt) and b.head == "socket" and b.d == bolt.d
                 and b.name in COUNTERBORE), None)
    return COUNTERBORE[same.name] if same is not None else None
```

  In `lookup()`, first thing in the loop over `ITEMS`:

```python
        if getattr(item, "head", None) == "flat" and not any(f in w for w in words for f in FLAT_WORDS):
            continue  # M6a: a flat head is found by naming its head; a bare size or "bolt" means the socket head
```

  and the docstring gains: "A flat-head bolt (`M3_FLAT`) is found only when a query word names its head (`flat`, `countersunk`, `csk`, `10642`): `"m3"` stays the socket head. A shaft's own words are `d` for a D-shaft (`"d shaft"`), a panel part's its `also` (`"jack"`)." `__all__` gains `"D_SHAFT_6", "JACK_712A", "M3_FLAT", "M4_FLAT", "M5_FLAT", "M6_FLAT", "PANEL_M8", "PANEL_M12", "SHAFT_1_4", "PanelPart", "Shaft", "counterbore"`.

- [ ] **Step 6: Hardware ports match by thread** in `src/aicad/core/part.py`. After `_bolt` (:1620):

```python
def _same_hardware(a: object, b: object) -> bool:
    """Whether two ports' hardware take the same bolt (`_bolt` of each): two bolts match by thread, their `d` and
    `pitch` (a pitch of None matches any), so a flat head mates the insert its socket-head twin takes (M6a);
    anything else by equality."""
    a, b = _bolt(a), _bolt(b)
    if getattr(a, "kind", None) == "bolt" and getattr(b, "kind", None) == "bolt":
        return a.d == b.d and (a.pitch is None or b.pitch is None or a.pitch == b.pitch)
    return a == b
```

  and the check at :1786 becomes `if anchor_hw is not None and moving.hardware is not None and not _same_hardware(anchor_hw, moving.hardware):`.

- [ ] **Step 7: `aicad catalog` shows the new items** in `src/aicad/actions.py` `catalog_item` (imports `PanelPart, Shaft` too). The `Bolt` branch, between the five sizes and `clearance`:

```python
        if item.head != "socket":  # M6a: a flat head says so; a socket head's line is as before
            out["head"] = item.head
            out["head_angle"] = _plain(item.head_angle)
            if item.source is not None:
                out["source"] = item.source
```

  and two branches after `WoodScrew`:

```python
    elif isinstance(item, Shaft):
        out.update({k: _plain(getattr(item, k)) for k in ("d", "flat", "length") if getattr(item, k) is not None})
        out["source"] = item.source
    elif isinstance(item, PanelPart):
        if item.thread is not None:
            out["thread"] = item.thread
        out.update({k: _plain(getattr(item, k)) for k in ("hole_d", "flat", "panel_min", "panel_max")
                    if getattr(item, k) is not None})
        out["source"] = item.source
```

  The docstring gains "a flat head's head, angle and source; a shaft's sizes and source; a panel part's thread, hole, flat, panel range and source (M6a)".

- [ ] **Step 8: Export from `aicad`** (`src/aicad/__init__.py`): the `aicad.catalog` names gain `"D_SHAFT_6", "JACK_712A", "M3_FLAT", "M4_FLAT", "M5_FLAT", "M6_FLAT", "PANEL_M8", "PANEL_M12", "SHAFT_1_4", "PanelPart", "Shaft"`, and `__all__` the same names (alphabetical among their neighbours).

- [ ] **Step 9: Run** `uv run pytest tests/holes/test_catalog.py tests/test_catalog.py tests/test_cli.py -k "catalog or lookup or mate or hardware or flat or shaft or panel" -q` and then `uv run pytest tests/test_catalog.py tests/test_skills.py tests/test_project.py tests/cards/test_wood_screws.py tests/cards/test_cells.py -q`; expect PASS (the existing catalog, skill-match and override tests unchanged).

- [ ] **Step 10: Commit:**

```bash
git add src/aicad/catalog/ src/aicad/core/part.py src/aicad/actions.py src/aicad/__init__.py tests/holes/
git commit -m "M6a Task 1: the catalog for holes: head types and pitches, ISO 10642 flat heads, counterbores, insert walls, shafts and panel parts

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: `[fits] hole`, the printed-hole allowance

**Files:**
- Modify: `src/aicad/profile.py` (module docstring's `[fits]` bullet, `Profile` fields at :71-75 and `__post_init__` at :80-92, `_KNOWN_PRINTER_KEYS` at :160-161, the fits loop at :350-366), `tests/test_profile.py:287` (Decision 7: the listed keys gain `hole`).
- Create: `tests/holes/test_profile_hole.py`.

**Interfaces:**
- *Produces:* `Profile.hole_allowance: Quantity = 0.2 * mm`, read from `[fits] hole`; `ProfileError` at path `fits.hole` for a negative value or one that is not a length.

- [ ] **Step 1: Write the failing tests** in `tests/holes/test_profile_hole.py`:

```python
"""`[fits] hole` (M6a Task 2, spec §3): the printed-hole allowance a spec-made hole adds on FDM, 0.2mm by default
(CNC Kitchen's measured ~0.25mm undersize), 0mm for a slicer that compensates holes itself; kept out of `fits`,
whose keys are fit() modes."""
import pytest

from aicad.core.units import mm
from aicad.profile import Profile, ProfileError, load_profile


def _load(tmp_path, text):
    (tmp_path / "project.toml").write_text(text)
    return load_profile(tmp_path / "project.toml")


def test_the_default_is_0_2mm_and_not_a_fit_mode():
    assert Profile().hole_allowance == 0.2 * mm
    assert "hole" not in Profile().fits


def test_fits_hole_is_read(tmp_path):
    p = _load(tmp_path, '[project]\nprocess = "fdm"\n[fits]\nhole = "0mm"\n')
    assert p.hole_allowance == 0 * mm and p.fits == Profile().fits


@pytest.mark.parametrize("raw", ['"-0.1mm"', '"5deg"', '"0.2"'])
def test_a_bad_hole_allowance_is_bad_profile(tmp_path, raw):
    with pytest.raises(ProfileError) as exc:
        _load(tmp_path, f"[fits]\nhole = {raw}\n")
    assert exc.value.code == "bad-profile" and exc.value.path == "fits.hole"


def test_a_profile_refuses_a_negative_hole_allowance():
    with pytest.raises(ProfileError) as exc:
        Profile(hole_allowance=-0.1 * mm)
    assert exc.value.path == "fits.hole"


def test_it_is_no_printer_key(tmp_path):
    with pytest.raises(ProfileError) as exc:
        _load(tmp_path, '[fdm]\nhole_allowance = "0.2mm"\n')
    assert exc.value.path == "fdm.hole_allowance"
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/holes/test_profile_hole.py -q` (`Profile` has no `hole_allowance`).

- [ ] **Step 3: Implement** in `src/aicad/profile.py`:
  - after `gear_backlash`:

```python
    # `[fits] hole` (M6a): the printed-hole allowance a spec-made hole (`aicad.hole`) adds on FDM to every circle,
    # D and countersink mouth (CNC Kitchen: printed holes come out ~0.25mm small); 0mm for a slicer that
    # compensates holes itself. Not in `fits`, whose keys are fit() modes.
    hole_allowance: Quantity = 0.2 * mm
```

  - in `__post_init__`, after the gear check: `problem = _bad_hole_allowance(get("hole_allowance"))`, raising `ProfileError(problem, path="fits.hole")`;
  - beside `_bad_gear_backlash`:

```python
def _bad_hole_allowance(allowance: object) -> str | None:
    """Why `allowance` is not a printed-hole allowance (a length of 0mm or more), or None."""
    if not isinstance(allowance, Quantity) or allowance.dim != "length":
        return f"expected a length like 0.2mm, got {allowance!r}"
    if allowance.value >= 0 and math.isfinite(allowance.value):
        return None
    return f"the printed-hole allowance is 0mm or more (0.2mm suits FDM; 0mm when the slicer compensates holes), " \
           f"got {allowance}"
```

  - `_KNOWN_PRINTER_KEYS` leaves out `"hole_allowance"` too;
  - in the fits loop, before the unknown-key check:

```python
            if key == "hole":
                allowance = _parse_quantity(raw, "length", filename, "fits.hole")
                problem = _bad_hole_allowance(allowance)
                if problem is not None:
                    raise _bad(filename, "fits.hole", problem)
                kwargs["hole_allowance"] = allowance
                continue
```

    and the unknown-key message lists `sorted([*defaults, "gear_backlash", "hole"])`;
  - the docstring's `[fits]` bullet gains "and `hole`, the printed-hole allowance the hole vocabulary adds on FDM (default 0.2mm; M6a)".
- [ ] **Step 4: Decision 7's edit:** `tests/test_profile.py:287` expects `"unknown key (keys: clearance, close, gear_backlash, hole, press)"`.
- [ ] **Step 5: Run** `uv run pytest tests/holes/test_profile_hole.py tests/test_profile.py tests/test_cache.py -q`; expect PASS.
- [ ] **Step 6: Commit:**

```bash
git add src/aicad/profile.py tests/test_profile.py tests/holes/test_profile_hole.py
git commit -m "M6a Task 2: [fits] hole, the printed-hole allowance (0.2mm), kept out of the fit modes

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: `aicad.hole`: `HoleSpec`, the six constructors, resolution and `explain()`

**Files:**
- Create: `src/aicad/hole/__init__.py`, `src/aicad/hole/spec.py`, `src/aicad/hole/make.py`, `tests/holes/test_spec.py`, `tests/holes/test_purity.py`.
- Modify: `src/aicad/diagnostics.py` (`bad-hole` in `STOPPING`, after the G1 codes), `src/aicad/__init__.py` (`hole` as a lazily imported subpackage, as `cards`), main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §4.2 (the `bad-hole` line, after `bad-gear`).

**Interfaces:**
- *Consumes:* Task 1's `Bolt.head`/`head_angle`/`pitch`/`source`, `Insert.min_wall`/`source`, `Shaft`, `PanelPart`, `counterbore()`, `clearance_table()`, `import_name()`; Task 2's `Profile.hole_allowance`.
- *Produces:*
  - `HoleError(AicadError)`, code `bad-hole`.
  - `Segment(shape, d, length, role="wall", flat=None, d_end=None, angle=None, allowance="hole", label="bore", note="")` (frozen; `label`, `note` not compared): `shape` in `("circle", "d", "cone")`; `length` None means "to the hole's depth" (the last segment only); `allowance` in `("hole", "none", "press", "snug", "slide")`.
  - `CheckSpec(kind, minimum=None, maximum=None, why="")`: `kind` in `("insert wall", "pilot wall", "under seat", "panel")`.
  - `HoleSpec(purpose, item, fit, segments, thread=None, checks=(), sources=(), seat=None, recess=None, call="")`; properties `depth -> Quantity | None`, `seat_length -> Quantity`, `bore_d -> Quantity`; `resolve(process: str, profile: Profile | None = None) -> Resolved`; `explain(process="fdm", profile=None) -> str`; `str(spec)` is `call` (`hole.clearance(M3_FLAT, seat='countersink')`).
  - `ResolvedSegment(shape, d, length, role="wall", flat=None, d_end=None, angle=None)` in mm and deg; `Resolved(process, segments, teardrop, max_overhang, fit_class, lines)`.
  - `note_profile_reads(profile=None) -> None`: reads `hole_allowance`, `max_overhang`, `print_direction`, `process` (Task 4 calls it while a `Holes(spec)` records).
  - `BORE_FITS = {"press": 0.1*mm, "snug": 0.25*mm, "slide": 0.4*mm}`, `MACHINED_FITS`, `TEARDROP_WITHIN = 1.0` (deg), `TEARDROP_CLIP = 1.2`.
  - `aicad.hole.clearance(screw, fit="normal", seat=None, recess=0.2*mm)`, `tapped(screw)`, `pilot(screw, kind)`, `insert(insert)`, `bore(shaft, fit="snug")`, `panel(part)`, each a `HoleSpec`; `tap_drill(bolt, what, source) -> Quantity`; `designation(bolt) -> str`; `FIT_ALIASES`; `DEFAULT_RECESS = 0.2*mm`.
  - `from aicad import hole` works; `"hole"` is in `aicad.__all__` and `dir(aicad)`.

- [ ] **Step 1: Write the failing tests** in `tests/holes/test_spec.py` (each spec §9 criterion-1 number pinned, FDM and none):

```python
"""The hole vocabulary as values (M6a Task 3, spec §1, §2, §3, §7, §9 criterion 1): each constructor's nominal
segments, their resolution for FDM and for any other process, the checks they carry, explain(), and every refusal
at the caller's line. Pure: no geometry here (tests/holes/test_kernel.py builds them)."""
import pytest

from aicad import (BEARING_608, D_SHAFT_6, M3, M3_FLAT, M3_HEATSET, M4_FLAT, M4_HEATSET, PANEL_M8, PANEL_M12,
                   SHAFT_1_4, UNC1_4_20, UNC6_32, Bolt, Insert, deg, hole, inch, mm)
from aicad.catalog import CatalogError
from aicad.hole import CheckSpec, HoleError, HoleSpec
from aicad.profile import Profile

FDM, NONE = Profile(process="fdm"), Profile()


def sizes(spec, process="fdm", profile=None):
    """`(shape, d, length or None, flat or None)` of each resolved segment, rounded to 1e-6mm."""
    p = profile or (FDM if process == "fdm" else NONE)
    return [(s.shape, round(s.d, 6), None if s.length is None else round(s.length, 6),
             None if s.flat is None else round(s.flat, 6)) for s in spec.resolve(process, p).segments]


def test_m3_clearance_is_3_6_printed_and_3_4_drilled():
    spec = hole.clearance(M3)
    assert isinstance(spec, HoleSpec) and spec.purpose == "clearance" and spec.fit == "normal"
    assert sizes(spec, "fdm") == [("circle", 3.6, None, None)]
    assert sizes(spec, "none") == sizes(spec, "cnc") == sizes(spec, "sls") == [("circle", 3.4, None, None)]
    assert spec.depth is None and str(spec) == "hole.clearance(M3)"


def test_m3_flat_countersink_mouth_is_7_32_printed_and_7_12_drilled():
    spec = hole.clearance(M3_FLAT, seat="countersink")
    cone, bore = spec.resolve("fdm", FDM).segments
    assert (cone.shape, cone.role, cone.angle) == ("cone", "seat", 90.0)
    assert (cone.d, cone.d_end, cone.length) == pytest.approx((7.32, 3.6, 1.86))
    assert (bore.shape, bore.d, bore.length) == ("circle", pytest.approx(3.6), None)
    cone, bore = spec.resolve("none", NONE).segments
    assert (cone.d, cone.d_end, cone.length, bore.d) == pytest.approx((7.12, 3.4, 1.86, 3.4))
    assert spec.seat_length.value == pytest.approx(1.86)
    assert str(spec) == "hole.clearance(M3_FLAT, seat='countersink')"


def test_the_recess_widens_the_mouth_by_twice_its_tangent():
    cone = hole.clearance(M4_FLAT, seat="countersink", recess=0.3 * mm).resolve("none", NONE).segments[0]
    assert cone.d == pytest.approx(8.96 + 2 * 0.3)  # tan(45deg) = 1


def test_m3_counterbore_is_6_2_by_3_2_printed_and_6_0_by_3_2_drilled():
    spec = hole.clearance(M3, seat="counterbore")
    assert sizes(spec, "fdm") == [("circle", 6.2, 3.2, None), ("circle", 3.6, None, None)]
    assert sizes(spec, "none") == [("circle", 6.0, 3.2, None), ("circle", 3.4, None, None)]
    assert [s.role for s in spec.segments] == ["seat", "wall"]
    assert hole.clearance(M3, seat="counterbore", recess=0 * mm).seat_length == 3 * mm


def test_m3_heatset_is_4_2_by_6_7_printed_and_4_0_by_6_7_drilled():
    spec = hole.insert(M3_HEATSET)
    assert sizes(spec, "fdm") == [("circle", 4.2, 6.7, None)]
    assert sizes(spec, "none") == [("circle", 4.0, 6.7, None)]
    assert spec.depth.value == pytest.approx(6.7)
    assert spec.checks == (CheckSpec("insert wall", 1.6 * mm, why="M3_HEATSET's min wall"),)


def test_pilots_are_as_printed():
    assert sizes(hole.pilot(M3, kind="forming"), "fdm") == sizes(hole.pilot(M3, kind="forming"), "none") == [
        ("circle", 2.4, None, None)]
    assert sizes(hole.pilot(M3, kind="machine"), "fdm") == [("circle", 2.6, None, None)]  # the tap drill + 0.1mm
    assert hole.pilot(M3, kind="forming").checks[0].kind == "pilot wall"
    assert hole.pilot(M3, kind="forming").checks[0].minimum == 1.5 * mm  # 0.5·d


def test_d_shaft_6_snug_is_6_25_with_a_4_75_flat_printed():
    spec = hole.bore(D_SHAFT_6)
    assert spec.fit == "snug"
    assert sizes(spec, "fdm") == [("d", 6.25, None, 4.75)]
    assert sizes(spec, "none") == [("d", 6.0, None, 4.5)]
    assert spec.resolve("cnc", NONE).fit_class == "H7" and spec.resolve("fdm", FDM).fit_class is None


@pytest.mark.parametrize("fit, printed", [("press", 6.1), ("snug", 6.25), ("slide", 6.4)])
def test_a_printed_bore_is_never_smaller_than_its_shaft(fit, printed):
    assert sizes(hole.bore(6 * mm, fit=fit), "fdm") == [("circle", printed, None, None)]
    assert sizes(hole.bore(SHAFT_1_4, fit=fit), "none") == [("circle", 6.35, None, None)]


def test_a_bearing_bore_is_its_outside():
    assert sizes(hole.bore(BEARING_608, fit="press"), "fdm") == [("circle", 22.1, None, None)]
    assert hole.bore(BEARING_608, fit="press").resolve("cnc", NONE).fit_class == \
        "press: give the interference on the drawing"


def test_a_tapped_hole_is_its_tap_drill_with_a_cosmetic_thread():
    spec = hole.tapped(M3)
    assert sizes(spec, "cnc") == [("circle", 2.5, None, None)] and spec.thread == "M3x0.5"
    assert hole.tapped(UNC6_32).thread == "6-32 UNC"
    assert hole.tapped(UNC6_32).resolve("cnc", NONE).segments[0].d == pytest.approx(0.138 * 25.4 - 25.4 / 32)


def test_a_tapped_hole_is_refused_on_fdm():
    with pytest.raises(HoleError) as exc:
        hole.tapped(M3).resolve("fdm", FDM)
    assert exc.value.code == "bad-hole"
    assert "printed threads below M6 fail; use hole.insert(M3_HEATSET) or hole.pilot(M3, kind='machine')" in \
        exc.value.message


def test_a_panel_hole_is_its_makers_with_the_allowance_on_fdm():
    assert sizes(hole.panel(PANEL_M8), "fdm") == [("d", 8.4, None, 7.3)]
    assert sizes(hole.panel(PANEL_M12), "none") == [("circle", 12.2, None, None)]
    assert hole.panel(PANEL_M8).checks == (CheckSpec("panel", 2 * mm, 4 * mm, why="PANEL_M8's panel"),)


@pytest.mark.parametrize("alias, fit", [("fine", "close"), ("H12", "close"), ("medium", "normal"),
                                        ("free", "normal"), ("h13", "normal"), ("coarse", "loose"),
                                        ("H14", "loose")])
def test_fit_aliases_normalise(alias, fit):
    assert hole.clearance(M3, alias).fit == fit


def test_fits_hole_0mm_leaves_the_slicer_to_compensate():
    assert sizes(hole.clearance(M3), "fdm", Profile(process="fdm", hole_allowance=0 * mm)) == [
        ("circle", 3.4, None, None)]


def test_only_a_plain_round_bore_may_teardrop():
    assert hole.clearance(M3).resolve("fdm", FDM).teardrop is True
    assert hole.clearance(M3).resolve("none", NONE).teardrop is False
    assert hole.clearance(M3, seat="counterbore").resolve("fdm", FDM).teardrop is False
    assert hole.bore(D_SHAFT_6).resolve("fdm", FDM).teardrop is False


def _refused(error, make, words):
    with pytest.raises(error) as exc:
        make()
    assert words in exc.value.message, exc.value.message
    assert exc.value.source is not None and exc.value.source.startswith(__file__)
    return exc.value


@pytest.mark.parametrize("make, words", [
    (lambda: hole.clearance(M3, seat="countersink"), "M3 is a socket head: seat='counterbore', or M3_FLAT for a "
                                                     "countersink"),
    (lambda: hole.clearance(M3_FLAT, seat="counterbore"), "M3_FLAT is a flat head: seat='countersink', or M3 for a "
                                                          "counterbore"),
    (lambda: hole.clearance(M3, seat="spotface"), "seat is None, 'counterbore' or 'countersink'"),
    (lambda: hole.clearance(M3, recess=-0.1 * mm), "0mm or more"),
    (lambda: hole.pilot(M3, kind="wood"), "kind is 'forming'"),
    (lambda: hole.bore(D_SHAFT_6, fit="tight"), "fit is 'press', 'snug' or 'slide'"),
])
def test_a_misused_spec_is_bad_hole_at_its_line(make, words):
    assert _refused(HoleError, make, words).code == "bad-hole"


@pytest.mark.parametrize("make, words", [
    (lambda: hole.clearance(M3, "snug"), "unknown fit 'snug' (fits: close|fine|H12, normal|medium|free|H13, "
                                         "loose|coarse|H14)"),
    (lambda: hole.clearance(UNC1_4_20, seat="counterbore"), "no counterbore data for UNC1_4_20"),
    (lambda: hole.clearance(Bolt(name="M7", d=7 * mm, head_d=11 * mm, head_h=7 * mm, nut_af=11 * mm, nut_h=5.5 * mm)),
     "no ISO 273 data for M7"),
    (lambda: hole.tapped(Bolt(name="M2", d=2 * mm, head_d=3.8 * mm, head_h=2 * mm, nut_af=4 * mm, nut_h=1.6 * mm,
                              clearances={"normal": 2.4 * mm})), "M2 has no pitch: give it, Bolt(..., pitch="),
    (lambda: hole.insert(M3), "expected an insert like M3_HEATSET"),
    (lambda: hole.clearance(M3_HEATSET), "expected a screw like M3 or M3_FLAT"),
])
def test_missing_table_data_is_unknown_hardware_at_its_line(make, words):
    assert _refused(CatalogError, make, words).code == "unknown-hardware"


def test_an_insert_of_your_own_without_a_wall_brings_no_wall_check():
    mine = Insert(name="M2_HEATSET", bolt=M3, hole_d=3.2 * mm, depth=4 * mm)
    assert hole.insert(mine).checks == ()


def test_a_seated_hole_checks_what_is_left_under_its_seat():
    assert [c.kind for c in hole.clearance(M3_FLAT, seat="countersink").checks] == ["under seat"]
    assert hole.clearance(M3).checks == ()


def test_explain_gives_each_number_its_derivation_and_source():
    text = hole.clearance(M3_FLAT, seat="countersink").explain()
    assert text.splitlines()[0] == "hole.clearance(M3_FLAT, seat='countersink') under fdm:"
    assert ("countersink mouth (M3_FLAT, ISO 10642, 90deg): head 6.72mm + recess 2 x 0.2mm x tan(45deg) = 7.12mm, "
            "+ FDM hole allowance ([fits] hole) 0.2mm = 7.32mm") in text
    assert "bore: ISO 273 normal (medium, H13) = 3.4mm, + FDM hole allowance ([fits] hole) 0.2mm = 3.6mm" in text
    assert "engineersedge.com/hardware/bs_en_iso_10642_14583.htm" in text and "optimas.com" in text
    assert "check under seat: the profile's min_wall" in text
    drilled = hole.clearance(M3).explain("none", NONE)
    assert "bore: ISO 273 normal (medium, H13) = 3.4mm (none: nominal, no allowance)" in drilled


def test_explain_says_a_refusal_instead_of_raising():
    assert "refused (bad-hole): printed threads below M6 fail" in hole.tapped(M3).explain("fdm")


def test_from_aicad_import_hole():
    import aicad

    assert "hole" in aicad.__all__ and "hole" in dir(aicad) and aicad.hole.clearance is hole.clearance
```

  And `tests/holes/test_purity.py`:

```python
"""aicad.hole is pure Python (M6a Task 3): no module of it imports OCP or aicad.kernel, as tests/test_meta.py holds
for the other pure layers."""
import ast

import pytest

from tests.test_meta import _imports, _modules

HOLE = [(name, path) for name, path in _modules() if name == "aicad.hole" or name.startswith("aicad.hole.")]


def test_aicad_hole_has_modules():
    assert {name for name, _ in HOLE} >= {"aicad.hole", "aicad.hole.spec", "aicad.hole.make"}


@pytest.mark.parametrize("module, path", HOLE, ids=[name for name, _ in HOLE])
def test_aicad_hole_never_imports_ocp_or_the_kernel(module, path):
    imported = _imports(ast.parse(path.read_text()), module)
    assert not {m for m in imported if m == "OCP" or m.startswith(("OCP.", "aicad.kernel"))}, module
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/holes/test_spec.py tests/holes/test_purity.py -q` (`cannot import name 'hole' from 'aicad'`).

- [ ] **Step 3: `src/aicad/hole/spec.py`:**

```python
"""`HoleSpec` (M6a spec §1, §3): what a hole is for, its cross-sections from the surface down (`Segment`s) at their
nominal (standard) sizes, the checks it brings and a source per number. `resolve(process, profile)` gives the sizes
a part of that process builds, applying the process once: on FDM a segment's allowance (`[fits] hole`, a bore fit's
own, or none for an as-printed pilot); under any other process the nominal sizes. `explain()` says how each number
came about.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field

from aicad.core.units import Quantity, mm
from aicad.errors import AicadError
from aicad.profile import Profile, active_profile


class HoleError(AicadError):
    """A hole spec misused (M6a spec §7): a seat that does not match the head, `hole.tapped` under FDM, a negative
    recess, a pilot kind or a bore fit aicad has no value for, or a `depth=` no deeper than the seat."""

    code = "bad-hole"


# What FDM adds to a segment, by its `allowance`: "hole" the profile's `[fits] hole`; "none" nothing (an as-printed
# value measured on prints: a pilot); a bore fit its own allowance on the diameter, added to the shaft (QIDI's knob
# guide: press 0.05mm a side, snug 0.1 to 0.15mm a side, slide 0.3 to 0.4mm on the diameter).
BORE_FITS = {"press": 0.1 * mm, "snug": 0.25 * mm, "slide": 0.4 * mm}
ALLOWANCES = ("hole", "none", *BORE_FITS)
# A machined bore's fit, named for the drawing (ISO 286): metadata only.
MACHINED_FITS = {"press": "press: give the interference on the drawing", "snug": "H7", "slide": "H7"}
SHAPES = ("circle", "d", "cone")
CHECK_KINDS = ("insert wall", "pilot wall", "under seat", "panel")
TEARDROP_WITHIN = 1.0  # deg: on FDM, a plain round bore whose axis is this close to horizontal is a teardrop
TEARDROP_CLIP = 1.2  # its point is clipped flat this many radii above its centre


def mm_text(x: float) -> str:
    """`7.32mm`: a length in mm, to 1e-6mm."""
    return f"{round(x, 6):g}mm"


@dataclass(frozen=True)
class Segment:
    """One cross-section of a hole, from the surface down, at its nominal size: a `"circle"` of diameter `d`; a
    `"d"`, a circle of `d` cut by a flat facing +v of the drilled face, `flat` from the far side (as
    `Sketch.d_shape`); or a `"cone"` from `d` (its mouth) to `d_end` over `length`, `angle` included. `length`
    None runs to the hole's depth (the last segment only). `role` is the face role it cuts (`"wall"`; `"seat"` for
    a counterbore or countersink), `allowance` what FDM adds (`ALLOWANCES`), `label` and `note` (the nominal size's
    derivation) what `explain()` says."""

    shape: str
    d: Quantity
    length: Quantity | None
    role: str = "wall"
    flat: Quantity | None = None
    d_end: Quantity | None = None
    angle: Quantity | None = None
    allowance: str = "hole"
    label: str = field(default="bore", compare=False)
    note: str = field(default="", compare=False)


@dataclass(frozen=True)
class CheckSpec:
    """A check a spec-made `Holes` brings (M6a spec §4): `kind` (`CHECK_KINDS`), the least and most it allows
    (`minimum` None for `"under seat"`: the profile's `min_wall`) and `why`, the rule's source in a few words."""

    kind: str
    minimum: Quantity | None = None
    maximum: Quantity | None = None
    why: str = ""


@dataclass(frozen=True)
class ResolvedSegment:
    """A `Segment` at the size a process builds: lengths in mm, `angle` in deg."""

    shape: str
    d: float
    length: float | None
    role: str = "wall"
    flat: float | None = None
    d_end: float | None = None
    angle: float | None = None


@dataclass(frozen=True)
class Resolved:
    """A `HoleSpec` for one process: its `segments`; `teardrop` True for a plain round bore on FDM (the kernel cuts
    it as a teardrop when its axis lies horizontal); `max_overhang` the profile's (deg), at which its sides rise;
    `fit_class` a machined bore's ISO 286 class; `lines`, the explanation."""

    process: str
    segments: tuple[ResolvedSegment, ...]
    teardrop: bool
    max_overhang: float
    fit_class: str | None
    lines: tuple[str, ...]


@dataclass(frozen=True)
class HoleSpec:
    """A hole and what it is for (M6a spec §1), made by `hole.clearance`, `hole.tapped`, `hole.pilot`,
    `hole.insert`, `hole.bore` or `hole.panel`; `Holes(spec, at=...).through(face)` cuts it. `purpose` names the
    constructor; `item` the screw, insert, shaft, bearing, diameter or panel part; `fit` the fit's canonical name;
    `segments` from the surface down, nominal; `thread` a tapped hole's designation (a cosmetic thread); `checks`
    the checks it brings; `sources` a citation per number; `seat`, `recess` a seated clearance hole's; `call`
    how it was made (`str(spec)`)."""

    purpose: str
    item: object
    fit: str | None
    segments: tuple[Segment, ...]
    thread: str | None = None
    checks: tuple[CheckSpec, ...] = ()
    sources: tuple[str, ...] = ()
    seat: str | None = None
    recess: Quantity | None = None
    call: str = field(default="", compare=False)

    def __str__(self) -> str:
        return self.call or f"hole.{self.purpose}({self.item})"

    @property
    def depth(self) -> Quantity | None:
        """The hole's own depth, seat included: its segments' lengths when the last has one (an insert's blind
        hole); None (through) otherwise."""
        if self.segments[-1].length is None:
            return None
        return sum((s.length for s in self.segments), 0 * mm)

    @property
    def seat_length(self) -> Quantity:
        """How deep its seat goes (a counterbore's depth, a countersink's cone); 0mm without one."""
        return sum((s.length for s in self.segments if s.role == "seat"), 0 * mm)

    @property
    def bore_d(self) -> Quantity:
        """Its deepest segment's nominal diameter: the bore the screw or shaft passes."""
        return self.segments[-1].d

    def resolve(self, process: str, profile: Profile | None = None) -> Resolved:
        """The sizes a part of `process` builds (M6a spec §3), the allowances read from `profile` (default: the
        active one): on FDM each segment plus its allowance, and `hole.tapped` refused (`bad-hole`); under any
        other process the nominal sizes."""
        p = profile if profile is not None else active_profile()
        fdm = process == "fdm"
        if fdm and self.purpose == "tapped":
            raise HoleError(_tapped_on_fdm(self.item))
        segments, lines = [], [f"{self} under {process}:"]
        for s in self.segments:
            add, why = _fdm_allowance(s, p) if fdm else (0.0, f"{process}: nominal, no allowance")
            r = ResolvedSegment(s.shape, s.d.value + add, None if s.length is None else s.length.value, s.role,
                                None if s.flat is None else s.flat.value + add,
                                None if s.d_end is None else s.d_end.value + add,
                                None if s.angle is None else s.angle.value)
            segments.append(r)
            lines.append(_line(s, r, add, why))
        depth = self.depth
        lines.append(f"  depth: {'through' if depth is None else mm_text(depth.value) + ', blind'}")
        fit_class = MACHINED_FITS.get(self.fit) if self.purpose == "bore" and not fdm else None
        if fit_class is not None:
            lines.append(f"  fit: {fit_class} (ISO 286)")
        if self.thread is not None:
            lines.append(f"  thread: {self.thread} (cosmetic: the tap drill is modelled, not the thread)")
        lines += [f"  check {c.kind}: {_bounds(c)}" for c in self.checks]
        teardrop = fdm and len(segments) == 1 and segments[0].shape == "circle"
        if teardrop:
            lines.append("  across a horizontal axis on FDM: cut as a teardrop (Holes(..., teardrop=False) keeps it "
                         "round)")
        lines += ["  sources:", *(f"    {source}" for source in self.sources)]
        return Resolved(process, tuple(segments), teardrop, p.max_overhang.value, fit_class, tuple(lines))

    def explain(self, process: str = "fdm", profile: Profile | None = None) -> str:
        """The resolution as text (M6a spec §1): each segment's nominal size and its derivation, what `process`
        adds and why, the depth, the fit or thread, the checks and the sources. A refusal is returned as text."""
        try:
            return "\n".join(self.resolve(process, profile).lines)
        except HoleError as err:
            return f"{self} under {process}: refused (bad-hole): {err.message}"


def note_profile_reads(profile: Profile | None = None) -> None:
    """Read the profile fields a spec hole's evaluation uses (`[fits] hole`, `max_overhang`, `print_direction`, the
    process), so a part recording one holds them in its cache key (`aicad.cache`): its geometry depends on them."""
    p = profile if profile is not None else active_profile()
    p.hole_allowance, p.max_overhang, p.print_direction, p.process  # noqa: B018 (the reads are the point)


def _fdm_allowance(s: Segment, p: Profile) -> tuple[float, str]:
    if s.allowance == "hole":
        return p.hole_allowance.value, "FDM hole allowance ([fits] hole)"
    if s.allowance in BORE_FITS:
        return BORE_FITS[s.allowance].value, f"FDM {s.allowance} fit"
    return 0.0, "as printed, no allowance"


def _line(s: Segment, r: ResolvedSegment, add: float, why: str) -> str:
    """One segment's line: `  countersink mouth (M3_FLAT, ISO 10642, 90deg): head 6.72mm + recess 2 x 0.2mm x
    tan(45deg) = 7.12mm, + FDM hole allowance ([fits] hole) 0.2mm = 7.32mm; to 3.6mm at 90deg, 1.86mm deep`."""
    nominal = f"{s.note} = {mm_text(s.d.value)}" if s.note else mm_text(s.d.value)
    text = f"  {s.label}: {nominal}" + (f", + {why} {mm_text(add)} = {mm_text(r.d)}" if add else f" ({why})")
    if s.flat is not None:
        text += f"; across the flat {mm_text(s.flat.value)}" + (f" + {mm_text(add)} = {mm_text(r.flat)}" if add else "")
    if s.shape == "cone":
        text += f"; to {mm_text(r.d_end)} at {s.angle.value:g}deg, {mm_text(s.length.value)} deep"
    elif s.length is not None:
        text += f", {mm_text(s.length.value)} deep"
    return text


def _bounds(c: CheckSpec) -> str:
    if c.minimum is None:
        return "the profile's min_wall"
    if c.maximum is None:
        return f">= {c.minimum} ({c.why})"
    return f"{c.minimum} to {c.maximum} ({c.why})"


def _tapped_on_fdm(bolt) -> str:
    """The refusal of a tapped hole on FDM, naming the insert of the bolt's thread when the catalog has one."""
    from aicad.catalog import Insert, import_name
    from aicad.catalog.data import ITEMS

    name = import_name(bolt) or bolt.name
    insert = next((i for i in ITEMS if isinstance(i, Insert) and i.bolt.d == bolt.d), None)
    use = f"hole.insert({import_name(insert) or insert.name})" if insert is not None else "a heat-set insert"
    return (f"printed threads below M6 fail; use {use} or hole.pilot({name}, kind='machine') (hole.tapped is for a "
            "machined part: aicad models no threads)")
```

- [ ] **Step 4: `src/aicad/hole/make.py`:**

```python
"""The hole vocabulary's constructors (M6a spec §1): fastener and intent in, `HoleSpec` out, every number from a
table with its source. What has no table data is `unknown-hardware`, a misuse `bad-hole`, each at the caller's line
and naming the fix.

Pure Python: never imports OCP or `aicad.kernel`."""
import math

from aicad.catalog import (Bearing, Bolt, CatalogError, Insert, PanelPart, Shaft, clearance_table, counterbore,
                           import_name)
from aicad.catalog.data import CLEARANCE, ITEMS
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import caller_source
from aicad.hole.spec import BORE_FITS, CheckSpec, HoleError, HoleSpec, Segment, mm_text

# ISO 273's fine, medium and coarse series and their aliases (BOSL2's), matched case-insensitively.
FIT_ALIASES = {"close": "close", "fine": "close", "h12": "close", "normal": "normal", "medium": "normal",
               "free": "normal", "h13": "normal", "loose": "loose", "coarse": "loose", "h14": "loose"}
_SERIES = {"close": "close (fine, H12)", "normal": "normal (medium, H13)", "loose": "loose (coarse, H14)"}
PILOT_KINDS = ("forming", "machine")
DEFAULT_RECESS = 0.2 * mm  # the shop's "just below flush" (0.13 to 0.25mm, Baetro CNC)

ISO_273 = ("ISO 273 clearance holes, close/normal/loose = fine/medium/coarse (H12/H13/H14), Optimas' table: "
           "https://optimas.com/technical-resources/tapping-sizes/")
M3_5_ROW = ("ISO 273's M3.5 row for #6-32, the nearest metric size (Engineering Hardware): "
            "https://engineeringhardware.com/fastener/clearance-hole-sizes/")
INCH = "ASME B18.2.8's inch clearances (AMESweb): https://amesweb.info/screws/Clearance-Hole-Chart.aspx"
RECESS = ("a countersink 0.13 to 0.25mm over the head so it sits just below flush (Baetro CNC): "
          "https://baetrocnc.com/resources/countersink-size-chart/")
FDM_HOLE = ("printed holes come out ~0.25mm small; add 0.2 to 0.3mm in CAD (CNC Kitchen): "
            "https://cnckitchen.com/blog/are-our-heat-set-insert-datasheets-wrong")
TAP = ("tap drill d - P, ISO 2306's coarse series (Optimas' table): "
       "https://optimas.com/technical-resources/tapping-sizes/")
EJOT = ("EJOT DELTA PT: pilot 0.8·d, a boss about 2·d: https://www.ejot.de/medias/sys_master/Industry_Flyer/"
        "Industry_Flyer/h11/hc7/9331662782494/EJOT-DELTA-PT-Flyer-08.23-en.pdf")
BAMBU = ("a machine screw into a print: a hole a bit under the pitch diameter, PETG M3 2.60mm (Bambu forum): "
         "https://forum.bambulab.com/t/how-to-design-screw-holes-for-3d-printing/217352")
INSERT_DEPTH = ("a blind insert hole about 1mm deeper than the insert (CNC Kitchen): "
                "https://cnckitchen.com/blog/tips-and-tricks-for-heat-set-inserts")
QIDI = ("printed bores on a 6mm shaft: snug 0.1 to 0.15mm a side, press 0.05mm, with a grub screw 0.3 to 0.4mm "
        "(QIDI): https://qidi3d.com/blogs/print-lab/design-print-replacement-knobs")


def _name(item) -> str:
    """How the user imports `item` (`UNC6_32` for the bolt `6-32`), else its own name."""
    return import_name(item) or getattr(item, "name", str(item))


def _bolt(screw, what: str, source: str | None) -> Bolt:
    if not isinstance(screw, Bolt):
        raise CatalogError(f"{what}: expected a screw like M3 or M3_FLAT, got {value_text(screw)}", source=source)
    return screw


def _twin(bolt: Bolt, head: str) -> str:
    """The catalog bolt of `bolt`'s thread with `head`, by import name, or how to make one."""
    found = next((b for b in ITEMS if isinstance(b, Bolt) and b.head == head and b.d == bolt.d), None)
    if found is not None:
        return _name(found)
    return "a flat head of your own (Bolt(..., head='flat', head_angle=90*deg))" if head == "flat" else \
        "a socket head of your own"


def tap_drill(bolt: Bolt, what: str, source: str | None) -> Quantity:
    """`bolt`'s tap drill, d − P (ISO 2306's coarse series: M3 2.5mm); `unknown-hardware` without a pitch."""
    if bolt.pitch is None:
        raise CatalogError(f"{what}: {_name(bolt)} has no pitch: give it, Bolt(..., pitch=0.5*mm)", source=source)
    return bolt.d - bolt.pitch


def designation(bolt: Bolt) -> str:
    """A thread's designation: `M3x0.5` for a metric screw, `6-32 UNC` for an inch one."""
    if bolt.name.upper().startswith("M"):
        return f"M{bolt.d.value:g}x{bolt.pitch.value:g}"
    return f"{bolt.name} UNC"


def clearance(screw: Bolt, fit: str = "normal", seat: str | None = None, recess: Quantity = DEFAULT_RECESS) -> HoleSpec:
    """A hole a screw passes through (M6a spec §1): ISO 273's bore for `fit` (close|fine|H12,
    normal|medium|free|H13, loose|coarse|H14) and, with `seat="counterbore"` (a socket head), DIN 974-1's
    counterbore `head_h + recess` deep, or with `seat="countersink"` (a flat head), a cone of the head's own angle
    whose mouth is the head widened by 2·recess·tan(angle/2), so the head sits `recess` below the surface. Checks:
    `under seat`, the material left under a seat."""
    source = caller_source()
    bolt = _bolt(screw, "hole.clearance", source)
    key = fit.lower() if isinstance(fit, str) else None
    if key not in FIT_ALIASES:
        raise CatalogError(f"hole.clearance: unknown fit {value_text(fit)} (fits: close|fine|H12, "
                           "normal|medium|free|H13, loose|coarse|H14)", source=source)
    name = FIT_ALIASES[key]
    who = _name(bolt)
    table = clearance_table(bolt)
    if table is None:
        raise CatalogError(f"hole.clearance: no ISO 273 data for {who} (d {value_text(bolt.d)}): give its holes, "
                           "Bolt(..., clearances={\"normal\": ...})", source=source)
    if name not in table:
        raise CatalogError(f"hole.clearance: no {name} fit for {who} (fits: {', '.join(sorted(table))})",
                           source=source)
    recess = require(recess, "length", "hole.clearance recess", source)
    if recess.value < 0:
        raise HoleError(f"hole.clearance recess is how far the head sits below the surface, 0mm or more, got "
                        f"{recess}", source=source)
    if bolt.clearances is not None:
        bore_source, note = f"{who}'s own clearances", f"{who}'s {name} clearance"
    elif bolt.name.upper().startswith("M"):
        bore_source, note = ISO_273, f"ISO 273 {_SERIES[name]}"
    else:
        bore_source = M3_5_ROW if table is CLEARANCE["6-32"] else INCH
        note = f"{_SERIES[name]} clearance"
    bore = Segment("circle", table[name], None, label="bore", note=note)
    sources, checks = [bore_source], ()
    if seat is None:
        segments = (bore,)
    elif seat == "counterbore":
        if bolt.head != "socket":
            raise HoleError(f"{who} is a flat head: seat='countersink', or {_twin(bolt, 'socket')} for a counterbore",
                            source=source)
        found = counterbore(bolt)
        if found is None:
            raise CatalogError(f"hole.clearance: no counterbore data for {who} (DIN 974-1 gives M3 to M6, "
                               f"Machinery's Handbook M2.5): cut your own, Holes(<its counterbore>, <its depth>) then "
                               f"Holes(hole.clearance({who})) at the same at=", source=source)
        cb_d, cb_source = found
        depth = bolt.head_h + recess
        segments = (Segment("circle", cb_d, depth, role="seat",
                            label=f"counterbore ({who}, head {bolt.head_h} + recess {recess} deep)"), bore)
        sources.append(cb_source)
        checks = (CheckSpec("under seat", why="the profile's min_wall"),)
    elif seat == "countersink":
        if bolt.head != "flat":
            raise HoleError(f"{who} is a socket head: seat='counterbore', or {_twin(bolt, 'flat')} for a countersink",
                            source=source)
        half = bolt.head_angle.value / 2
        t = math.tan(math.radians(half))
        mouth = bolt.head_d.value + 2 * recess.value * t
        length = (mouth - table[name].value) / (2 * t)
        standard = "ISO 10642, " if bolt.source and "10642" in bolt.source else ""
        segments = (Segment("cone", mouth * mm, length * mm, role="seat", d_end=table[name], angle=bolt.head_angle,
                            label=f"countersink mouth ({who}, {standard}{bolt.head_angle.value:g}deg)",
                            note=f"head {bolt.head_d} + recess 2 x {recess} x tan({half:g}deg)"), bore)
        sources += [s for s in (bolt.source, RECESS) if s]
        checks = (CheckSpec("under seat", why="the profile's min_wall"),)
    else:
        raise HoleError(f"hole.clearance seat is None, 'counterbore' or 'countersink', got {value_text(seat)}",
                        source=source)
    sources.append(FDM_HOLE)
    call = f"hole.clearance({who}" + (f", {fit!r}" if fit != "normal" else "") + \
        (f", seat={seat!r}" if seat else "") + (f", recess={recess}" if recess != DEFAULT_RECESS else "") + ")"
    return HoleSpec("clearance", bolt, name, segments, checks=checks, sources=tuple(sources), seat=seat,
                    recess=recess, call=call)


def tapped(screw: Bolt) -> HoleSpec:
    """A thread cut in a machined part (M6a spec §1): the tap drill, d − P, and the thread's designation as
    metadata (a cosmetic thread: aicad models none). On an FDM part it is refused when the part is built
    (`bad-hole`: printed threads below M6 fail; an insert or a pilot instead)."""
    source = caller_source()
    bolt = _bolt(screw, "hole.tapped", source)
    drill = tap_drill(bolt, "hole.tapped", source)
    segment = Segment("circle", drill, None, allowance="none", label="tap drill",
                      note=f"d {bolt.d} - pitch {mm_text(bolt.pitch.value)}")
    return HoleSpec("tapped", bolt, None, (segment,), thread=designation(bolt), sources=(TAP,),
                    call=f"hole.tapped({_name(bolt)})")


def pilot(screw: Bolt, kind: str) -> HoleSpec:
    """A hole a screw cuts or forms its own thread in, in a print (M6a spec §1): `kind="forming"`, a thread-forming
    screw for plastic, 0.8·d (EJOT DELTA PT); `kind="machine"`, a machine screw, the tap drill + 0.1mm (the Bambu
    community's PETG figure). Both are as-printed values: FDM adds nothing. Checks: `pilot wall`, at least 0.5·d
    of material round it (EJOT's boss is about 2·d)."""
    source = caller_source()
    bolt = _bolt(screw, "hole.pilot", source)
    if kind not in PILOT_KINDS:
        raise HoleError(f"hole.pilot kind is 'forming' (a thread-forming screw for plastic) or 'machine' (a machine "
                        f"screw), got {value_text(kind)}", source=source)
    if kind == "forming":
        segment = Segment("circle", bolt.d * 0.8, None, allowance="none", label="pilot (forming)",
                          note=f"0.8 x {bolt.d} (EJOT DELTA PT)")
        sources = (EJOT,)
    else:
        drill = tap_drill(bolt, "hole.pilot", source)
        segment = Segment("circle", drill + 0.1 * mm, None, allowance="none", label="pilot (machine screw)",
                          note=f"tap drill {mm_text(drill.value)} + 0.1mm")
        sources = (TAP, BAMBU, EJOT)
    wall = CheckSpec("pilot wall", bolt.d * 0.5, why="EJOT: a boss about 2·d")
    return HoleSpec("pilot", bolt, None, (segment,), checks=(wall,), sources=sources,
                    call=f"hole.pilot({_name(bolt)}, kind={kind!r})")


def insert(item: Insert) -> HoleSpec:
    """A heat-set insert's hole (M6a spec §1): the insert's `hole_d`, blind, its `depth` + 1mm (room for the
    plastic it displaces); on FDM plus `[fits] hole` (an M3: 4.2mm, CNC Kitchen's best). Checks: `insert wall`,
    the insert's `min_wall` of material round it (Ruthex), when it has one."""
    source = caller_source()
    if not isinstance(item, Insert):
        raise CatalogError(f"hole.insert: expected an insert like M3_HEATSET, got {value_text(item)}", source=source)
    who = _name(item)
    segment = Segment("circle", item.hole_d, item.depth + 1 * mm,
                      label=f"insert hole ({who}, its {item.depth} + 1mm deep)")
    checks = () if item.min_wall is None else (CheckSpec("insert wall", item.min_wall, why=f"{who}'s min wall"),)
    sources = tuple(s for s in (item.source, INSERT_DEPTH, FDM_HOLE) if s)
    return HoleSpec("insert", item, None, (segment,), checks=checks, sources=sources, call=f"hole.insert({who})")


def bore(shaft, fit: str = "snug") -> HoleSpec:
    """A hole a shaft or bearing fits in (M6a spec §1): a `Shaft` (a D-shaft's flat too), a `Bearing` (its OD) or
    a diameter (`6*mm`), at `fit` `"press"`, `"snug"` or `"slide"`. On FDM the bore is the shaft plus the fit's own
    allowance (0.1, 0.25, 0.4mm), on the flat too: never smaller than the shaft, so `no_interference` passes.
    Machined, the shaft's nominal size, the fit an ISO 286 class (H7) in the metadata."""
    source = caller_source()
    if fit not in BORE_FITS:
        raise HoleError(f"hole.bore fit is 'press', 'snug' or 'slide', got {value_text(fit)}", source=source)
    if isinstance(shaft, Shaft):
        d, flat, who, sources = shaft.d, shaft.flat, _name(shaft), (shaft.source, QIDI)
    elif isinstance(shaft, Bearing):
        d, flat, who, sources = shaft.od, None, f"{_name(shaft)}'s outside", (QIDI,)
    elif isinstance(shaft, Quantity):
        d = require(shaft, "length", "hole.bore diameter", source)
        if not d.value > 0:
            raise HoleError(f"hole.bore diameter must be positive, got {d}", source=source)
        flat, who, sources = None, str(d), (QIDI,)
    else:
        raise CatalogError(f"hole.bore: expected a shaft like D_SHAFT_6, a bearing like BEARING_608 or a diameter "
                           f"like 6*mm, got {value_text(shaft)}", source=source)
    segment = Segment("d" if flat is not None else "circle", d, None, flat=flat, allowance=fit,
                      label=f"{'D-bore' if flat is not None else 'bore'} ({who}, {fit})")
    call = f"hole.bore({who if not isinstance(shaft, Bearing) else _name(shaft)}" + \
        (f", fit={fit!r}" if fit != "snug" else "") + ")"
    return HoleSpec("bore", shaft, fit, (segment,), sources=sources, call=call)


def panel(part: PanelPart) -> HoleSpec:
    """A panel-mount part's hole (M6a spec §1): its maker's `hole_d` (with its anti-rotation flat, a D), through;
    on FDM plus `[fits] hole`. Checks: `panel`, the wall's thickness at the hole within `panel_min` to
    `panel_max`."""
    source = caller_source()
    if not isinstance(part, PanelPart):
        raise CatalogError(f"hole.panel: expected a panel part like PANEL_M8, got {value_text(part)}", source=source)
    who = _name(part)
    segment = Segment("d" if part.flat is not None else "circle", part.hole_d, None, flat=part.flat,
                      label=f"panel hole ({who})")
    check = CheckSpec("panel", part.panel_min, part.panel_max, why=f"{who}'s panel")
    return HoleSpec("panel", part, None, (segment,), checks=(check,), sources=(part.source, FDM_HOLE),
                    call=f"hole.panel({who})")
```


- [ ] **Step 5: `src/aicad/hole/__init__.py`:**

```python
"""The hole vocabulary (M6a): `from aicad import hole`, then `hole.clearance(M3_FLAT, seat="countersink")`,
`hole.tapped(M5)`, `hole.pilot(M3, kind="forming")`, `hole.insert(M3_HEATSET)`, `hole.bore(D_SHAFT_6)` or
`hole.panel(PANEL_M8)`: each a `HoleSpec`, which `Holes(spec, at=...).through(face)` cuts at the size the part's
process builds, with its own checks. `spec.explain()` says how each number came about; `aicad help holes` has the
rest. Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.hole.make import (DEFAULT_RECESS, FIT_ALIASES, PILOT_KINDS, bore, clearance, designation, insert, panel,
                             pilot, tap_drill, tapped)
from aicad.hole.spec import (BORE_FITS, CheckSpec, HoleError, HoleSpec, Resolved, ResolvedSegment, Segment,
                             note_profile_reads)

__all__ = ["BORE_FITS", "DEFAULT_RECESS", "FIT_ALIASES", "PILOT_KINDS", "CheckSpec", "HoleError", "HoleSpec",
           "Resolved", "ResolvedSegment", "Segment", "bore", "clearance", "designation", "insert",
           "note_profile_reads", "panel", "pilot", "tap_drill", "tapped"]
```

- [ ] **Step 6: Wire it in.**
  - `src/aicad/__init__.py`: `__getattr__` handles `"hole"` as it does `"cards"`: `if name in ("cards", "hole"): value = globals()[name] = import_module(f"aicad.{name}"); return value`; `__dir__` adds `"hole"`; `__all__` gains `"hole"`.
  - `src/aicad/diagnostics.py` `STOPPING`, after the gear codes: `# a hole spec misused (M6a, aicad.hole): a seat that does not match the head, hole.tapped on FDM, a negative recess, an unknown pilot kind or bore fit, a depth= no deeper than the seat` then `"bad-hole",`.
  - Main spec §4.2, after the `bad-gear` line: `` - `bad-hole` (error): a hole spec (`aicad.hole`) misused, at its line: a seat that does not match the head (`seat="countersink"` needs a flat head, `"counterbore"` a socket head), `hole.tapped` on an FDM part, a negative `recess`, a pilot `kind` other than forming or machine, a bore fit other than press, snug or slide, or a `Holes(spec, depth=)` no deeper than its seat *(M6a)* ``.
- [ ] **Step 7: Run** `uv run pytest tests/holes/test_spec.py tests/holes/test_purity.py tests/test_meta.py tests/test_errors.py tests/test_project.py -q`; expect PASS.
- [ ] **Step 8: Commit:**

```bash
git add src/aicad/hole/ src/aicad/__init__.py src/aicad/diagnostics.py docs/superpowers/specs/2026-09-26-aicad-design.md tests/holes/
git commit -m "M6a Task 3: aicad.hole: HoleSpec, clearance/tapped/pilot/insert/bore/panel, resolution per process, explain(), bad-hole

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: `Holes` cuts a `HoleSpec`: seats, D-bores and teardrops, resolved for the part's process

**Files:**
- Modify: `src/aicad/core/features.py` (`Holes` at :121-178), `src/aicad/kernel/ops.py` (`DERIVED_ROLES["holes"]` at :61), `src/aicad/kernel/evaluate.py` (`_apply` at :1030-1034, `_why_no_face` at :257-261), `src/aicad/kernel/lint.py` (`_overhang` at :1076), `src/aicad/kernel/measure.py` (`_max_overhang` at :319), `src/aicad/cache.py` (`_profile_dump` at :308, `key_material` at :483), `src/aicad/tree.py` (`feature_args` at :121), `src/aicad/reference.py` (`METHODS[Holes]` at :47), `README.md` (the generated features section).
- Create: `src/aicad/kernel/holes.py`, `tests/holes/test_kernel.py`, `tests/holes/test_cache_key.py`.

**Interfaces:**
- *Consumes:* Task 3's `HoleSpec`, `Resolved`, `ResolvedSegment`, `HoleError`, `note_profile_reads`, `TEARDROP_WITHIN`, `TEARDROP_CLIP`; `sweeps.revolve(feature, sf, "v", 360)` (tags `side[key]`); `ops._prism(feature, sf, vector, index, head) -> (shape, {FaceKey: Tag})`; `ops._ceiling`, `_fuse_tools`, `_overlapping_groups`, `_note_tool`, `compound`, `cut`; `kernel.sketch.SketchFace`, `_line`, `_arc`; `process_of`.
- *Produces:*
  - `Holes(diameter, depth=None, at=None, *, teardrop=True)`: `diameter` a length (unchanged) or a `HoleSpec`; attributes `spec` (None for a diameter hole), `teardrop`, `r` (a spec hole's nominal bore radius), `depth` (mm float or None: explicit, else the spec's). `Holes.ROLES = ("wall", "bottom", "start", "seat")`.
  - `kernel.holes.spec_holes(target, frame, feature, profile) -> TaggedShape` (`frame` one `Frame`, or a list for a pattern).
  - Tags: `Tag(holes, "start"|"wall"|"seat"|"bottom", index=i)`; a teardrop's clip `Tag(holes, "wall", key="clip", index=i)`.
  - `kernel.holes.is_clip(tag) -> bool`.
  - The tree's feature record of a spec hole has `"hole": str(spec)`.

- [ ] **Step 1: Write the failing kernel tests** in `tests/holes/test_kernel.py`:

```python
"""Holes cut from a HoleSpec (M6a Task 4, spec §3, §9 criterion 2): the built bore and seat match the resolution,
FDM and none; the countersink's cone is 90deg; a horizontal FDM bore is a teardrop clipped at 1.2r, with no
overhang warning; a D-bore keeps its flat on +v; a diameter hole is today's; tapped on FDM is refused at its line."""
import math

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane

from aicad import (D_SHAFT_6, M3, M3_FLAT, M3_HEATSET, Box, Cylinder, Holes, Part, build, hole, max_overhang, mm)
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds, centroid, edges_of, is_valid, plane_normal
from aicad.tree import part_tree


def plate(spec, process="fdm", depth=None, face="top", **kw):
    """A 30 x 30 x 10mm block of `process` with `spec` drilled into its `face` (top: down, front: along +y)."""

    class Block(Part):
        def build(self):
            self.body = Box(30 * mm, 30 * mm, 10 * mm)
            self.h = Holes(spec, depth, **kw).through(getattr(self.body, face))

    Block.process = process
    return Block()


def faces(built, ref) -> list:
    return [key.face for key in built.faces(ref)]


def kinds(built, ref) -> list:
    return sorted(BRepAdaptor_Surface(f).GetType().name for f in faces(built, ref))


def radii(built, ref) -> list:
    """Each cylindrical face's radius, rounded to 1e-6mm."""
    return sorted(round(BRepAdaptor_Surface(f).Cylinder().Radius(), 6) for f in faces(built, ref)
                  if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder)


def circles(face) -> list:
    return sorted({round(BRepAdaptor_Curve(e).Circle().Radius(), 6) for e in edges_of(face)
                   if BRepAdaptor_Curve(e).GetType() == GeomAbs_Circle})


@pytest.mark.parametrize("process, r", [("fdm", 1.8), ("none", 1.7)])
def test_a_clearance_bore_is_built_at_its_resolution(process, r):
    p = plate(hole.clearance(M3), process)
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert radii(built, p.h.wall) == [r]


@pytest.mark.parametrize("process, mouth, bore", [("fdm", 3.66, 1.8), ("none", 3.56, 1.7)])
def test_a_countersink_is_a_90deg_cone_of_the_heads_mouth(process, mouth, bore):
    p = plate(hole.clearance(M3_FLAT, seat="countersink"), process)
    built = evaluate(p)
    [cone] = faces(built, p.h.seat)
    surface = BRepAdaptor_Surface(cone)
    assert surface.GetType() == GeomAbs_Cone
    assert abs(math.degrees(surface.Cone().SemiAngle())) == pytest.approx(45)
    assert circles(cone) == pytest.approx([bore, mouth])
    assert radii(built, p.h.wall) == [bore]


@pytest.mark.parametrize("process, cb", [("fdm", 3.1), ("none", 3.0)])
def test_a_counterbore_is_its_din_974_diameter_head_plus_recess_deep(process, cb):
    p = plate(hole.clearance(M3, seat="counterbore"), process)
    built = evaluate(p)
    assert kinds(built, p.h.seat) == ["GeomAbs_Cylinder", "GeomAbs_Plane"]
    assert radii(built, p.h.seat) == [cb]
    [floor] = [f for f in faces(built, p.h.seat) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane]
    assert bounds(floor)[2] == pytest.approx(10 - 3.2)


@pytest.mark.parametrize("process, r", [("fdm", 2.1), ("none", 2.0)])
def test_an_insert_hole_is_blind_its_length_plus_1mm(process, r):
    p = plate(hole.insert(M3_HEATSET), process)
    built = evaluate(p)
    assert radii(built, p.h.wall) == [r]
    [bottom] = faces(built, p.h.bottom)
    assert bounds(bottom)[2] == pytest.approx(10 - 6.7)


@pytest.mark.parametrize("process, r, flat", [("fdm", 3.125, 4.75), ("none", 3.0, 4.5)])
def test_a_d_bore_keeps_its_flat_on_plus_v(process, r, flat):
    p = plate(hole.bore(D_SHAFT_6), process, depth=8 * mm)
    built = evaluate(p)
    assert radii(built, p.h.wall) == [r]
    [plane] = [f for f in faces(built, p.h.wall) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane]
    top = built.frame_of(p.body.top)
    axis = top.origin
    off = sum((c - a) * v for c, a, v in zip(centroid(plane), axis, top.v))
    assert off == pytest.approx(flat - r)  # the flat stands `flat` from the far side, on +v


def test_a_horizontal_fdm_bore_is_a_teardrop_clipped_at_1_2r():
    p = plate(hole.clearance(M3), "fdm", face="front")
    result = build(p)
    assert result.ok, str(result)
    built = result.built
    [cylinder] = [f for f in faces(built, p.h.wall) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cylinder]
    r = BRepAdaptor_Surface(cylinder).Cylinder().Radius()
    centre = BRepAdaptor_Surface(cylinder).Cylinder().Axis().Location().Z()
    planes = [f for f in faces(built, p.h.wall) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane]
    [clip] = [f for f in planes if plane_normal(f)[2] == pytest.approx(-1)]
    assert r == pytest.approx(1.8) and bounds(clip)[2] - centre == pytest.approx(1.2 * r)
    sides = [f for f in planes if f is not clip]
    assert len(sides) == 2 and all(abs(plane_normal(f)[2]) == pytest.approx(math.sin(math.pi / 4)) for f in sides)
    assert not [d for d in result.diagnostics if d.code == "potential-overhang"]


def test_the_teardrop_passes_max_overhang():
    class Checked(Part):
        process = "fdm"

        def build(self):
            self.body = Box(30 * mm, 30 * mm, 10 * mm)
            self.h = Holes(hole.clearance(M3)).through(self.body.front)

        def checks(self):
            yield max_overhang()

    result = build(Checked())
    assert all(c.passed for c in result.checks), [c.message for c in result.checks]


@pytest.mark.parametrize("make", [
    lambda: plate(hole.clearance(M3), "fdm", face="front", teardrop=False),
    lambda: plate(hole.clearance(M3), "none", face="front"),
    lambda: plate(3.4 * mm, "fdm", face="front"),
])
def test_a_round_horizontal_bore(make):
    p = make()
    built = evaluate(p)
    assert kinds(built, p.h.wall) == ["GeomAbs_Cylinder"]


def test_a_seated_horizontal_hole_is_not_teardropped():
    p = plate(hole.clearance(M3, seat="counterbore"), "fdm", face="front")
    assert kinds(evaluate(p), p.h.wall) == ["GeomAbs_Cylinder"]


def test_a_diameter_hole_is_todays_on_fdm():
    p = plate(3.4 * mm, "fdm")
    assert radii(evaluate(p), p.h.wall) == [1.7]


def test_a_tapped_hole_on_fdm_is_bad_hole_at_its_line():
    result = build(plate(hole.tapped(M3), "fdm"))
    [d] = [d for d in result.diagnostics if d.code == "bad-hole"]
    assert "printed threads below M6 fail; use hole.insert(M3_HEATSET) or hole.pilot(M3, kind='machine')" in d.message
    assert d.source is not None and d.source.startswith(__file__)


def test_a_tapped_hole_on_cnc_is_its_tap_drill():
    p = plate(hole.tapped(M3), "cnc")
    assert radii(evaluate(p), p.h.wall) == [1.25]


def test_a_depth_no_deeper_than_the_seat_is_bad_hole():
    result = build(plate(hole.clearance(M3, seat="counterbore"), "fdm", depth=3 * mm))
    [d] = [d for d in result.diagnostics if d.code == "bad-hole"]
    assert "no deeper than" in d.message and d.source.startswith(__file__)


def test_an_explicit_depth_is_the_whole_hole_seat_included():
    p = plate(hole.clearance(M3, seat="counterbore"), "none", depth=6 * mm)
    [bottom] = faces(evaluate(p), p.h.bottom)
    assert bounds(bottom)[2] == pytest.approx(10 - 6)


def test_a_plain_hole_has_no_seat_and_says_why():
    p = plate(hole.clearance(M3), "fdm")
    built = evaluate(p)
    assert "the hole has no seat" in built.why_no_face(p.h.seat)


def test_a_pattern_of_spec_holes_tags_each_instance():
    class Bosses(Part):
        process = "fdm"

        def build(self):
            self.base = Box(40 * mm, 20 * mm, 3 * mm)
            self.bosses = Cylinder(4 * mm, 8 * mm).on(self.base.top).at_each([(-10 * mm, 0 * mm), (10 * mm, 0 * mm)])
            self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.bosses.top)

    p = Bosses()
    built = evaluate(p)
    assert radii(built, p.inserts[1].wall) == [2.1] and len(faces(built, p.inserts.bottom)) == 2


def test_the_tree_records_the_spec():
    p = plate(hole.clearance(M3_FLAT, seat="countersink"), "fdm")
    tree = part_tree(p.record())
    [record] = [f for f in tree["features"] if f["name"] == "h"]
    assert record["hole"] == "hole.clearance(M3_FLAT, seat='countersink')" and "seat" in record["roles"]
```

  And `tests/holes/test_cache_key.py`:

```python
"""A spec hole's part keys what its geometry depends on (M6a Task 4, Decision 11): the profile fields the
resolution reads, and its effective process, an ancestor's included."""
from aicad import M3, Assembly, Box, Holes, Part, hole, mm
from aicad.cache import key_material
from aicad.profile import Profile


class Plate(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 4 * mm)
        self.h = Holes(hole.clearance(M3)).through(self.body.top)


class Fdm(Assembly):
    process = "fdm"

    def build(self):
        self.p = Plate()


class Cnc(Assembly):
    process = "cnc"

    def build(self):
        self.p = Plate()


def _profile(part) -> dict:
    return dict(key_material(part, Profile())["profile"])


def test_the_effective_process_and_the_resolutions_fields_are_keyed():
    a, b = Fdm().record(), Cnc().record()
    ka, kb = _profile(a.p), _profile(b.p)
    assert ka["process"] == "'fdm'" and kb["process"] == "'cnc'"
    assert {"hole_allowance", "max_overhang", "print_direction"} <= set(ka)


def test_a_diameter_hole_keys_nothing_new():
    class Bare(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 4 * mm)
            self.h = Holes(3.4 * mm).through(self.body.top)

    assert key_material(Bare(), Profile())["profile"] == []
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/holes/test_kernel.py tests/holes/test_cache_key.py -q` (`Holes diameter: expected a length like 40*mm, got HoleSpec(...)`).

- [ ] **Step 3: `Holes` takes a spec** (`src/aicad/core/features.py`). The docstring gains a paragraph: "`diameter` may be a `HoleSpec` (`aicad.hole`: `Holes(hole.clearance(M3_FLAT, seat="countersink"), at=corners)`): the kernel then cuts the spec at the size the part's process builds (its own `process`, else an ancestor's, else the project's: on FDM `[fits] hole` and the bore fits; elsewhere the nominal sizes). Its depth defaults to the spec's (an insert's: blind, the insert's length + 1mm; else through), and an explicit `depth` is the whole hole's, seat included. A seated hole adds the role `seat` (a counterbore's floor and wall, a countersink's cone). On FDM a plain round bore whose axis lies within 1deg of horizontal is a teardrop; `teardrop=False` keeps it round. A diameter hole is unchanged: no allowance, no teardrop. A spec-made hole brings its own checks (`aicad help holes`)." Then:

```python
    ROLES = ("wall", "bottom", "start", "seat")

    def __init__(self, diameter: "Quantity | HoleSpec", depth: Quantity | None = None,
                 at: list[Offset] | None = None, *, teardrop: bool = True):
        super().__init__()
        src = self._source
        from aicad.hole.spec import HoleError, HoleSpec, note_profile_reads  # aicad.hole imports the catalog

        if isinstance(diameter, HoleSpec):
            self.spec = diameter
            self.r = diameter.bore_d.value / 2
            seat = diameter.seat_length.value
            if depth is not None:
                given = positive(depth, "Holes depth", src)
                if given <= seat + 1e-9:
                    raise HoleError(f"Holes depth {depth} is no deeper than {diameter}'s seat "
                                    f"({diameter.seat_length}): depth= is the whole hole's, seat included",
                                    source=src)
                self.depth = given
            else:
                self.depth = None if diameter.depth is None else diameter.depth.value
            note_profile_reads()  # the kernel resolves the spec with these: the part's cache key holds them
        else:
            self.spec = None
            self.r = positive(diameter, "Holes diameter", src) / 2
            self.depth = None if depth is None else positive(depth, "Holes depth", src)
        if not isinstance(teardrop, bool):
            raise ModelError(f"Holes teardrop= must be True or False, got {value_text(teardrop)}",
                             code="bad-feature-args", source=src)
        self.teardrop = teardrop
        self.at = [_hole_offset(item, src) for item in (at or [(0 * mm, 0 * mm)])]
        self.target: Ref | list | None = None
        self.faces: tuple = ()
        self.pattern = False
```

  (`HoleSpec` in the annotation is a string, so the module still imports nothing from `aicad.hole` at load.)

- [ ] **Step 4: The kernel**, `src/aicad/kernel/holes.py`:

```python
"""Holes cut from a `HoleSpec` (M6a spec §3). The spec is resolved once, for its part's effective process; each
hole's tool is one solid named from its builder's history: a stack of circles and cones (a bore, a counterbore, a
countersink) is one revolve of its half-section about the hole's axis (`sweeps.revolve`), a D or a teardrop one
prism of its section (`ops._prism`). Faces: `start` (the opening), `seat` (a counterbore's wall and floor, a
countersink's cone), `wall`, `bottom` (blind only), each with its pattern `index`. The tools are cut as
`ops.holes` cuts its cylinders: overlapping tools fused first, and the opening's ceiling kept where material stands
over it.

On FDM a plain round bore whose axis lies within `TEARDROP_WITHIN` of horizontal (perpendicular to the profile's
`print_direction`, in the part's own frame, as the lints judge) is a teardrop: two sides tangent to the circle,
`max_overhang` off the print direction, and its point clipped flat `TEARDROP_CLIP` radii above the centre, a short
bridge whose face is tagged `wall` with key `"clip"` (`is_clip`): the overhang lint and check leave it out."""
import dataclasses
import math

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.gp import gp_Pln

from aicad.hole.spec import TEARDROP_CLIP, TEARDROP_WITHIN, HoleError, ResolvedSegment
from aicad.kernel.faces import bounds
from aicad.kernel.frames import Frame
from aicad.kernel.ops import _ceiling, _fuse_tools, _note_tool, _overlapping_groups, _prism, compound, cut
from aicad.kernel.sketch import SketchFace, _arc, _line
from aicad.kernel.sweeps import revolve
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.process import process_of
from aicad.refs.tags import Tag, TagTable

Vec = tuple[float, float, float]
CLIP = "clip"  # the key of a teardrop's clip face


def is_clip(tag: Tag) -> bool:
    """Whether `tag` is a teardrop's clip: a spec hole's `wall` keyed `"clip"`."""
    return tag.role == "wall" and tag.key == CLIP and getattr(tag.feature, "spec", None) is not None


def spec_holes(target: TaggedShape, frame, feature, profile) -> TaggedShape:
    """`target` with `feature` (a `Holes` whose `spec` is set) cut at each of its `at` offsets on `frame` (a list of
    frames for a pattern, instance i tagged `index=i`), the spec resolved for the part's effective process under
    `profile`. A refusal (`hole.tapped` on FDM) is `bad-hole` at the feature's line."""
    process = process_of(feature._owner, profile).value
    try:
        resolved = feature.spec.resolve(process, profile)
    except HoleError as err:
        raise HoleError(err.message, path=feature.path, source=feature._source) from None
    drilled = [(f, i) for i, f in enumerate(frame)] if isinstance(frame, (list, tuple)) else [(frame, None)]
    if feature.depth is None:
        x0, y0, z0, x1, y1, z1 = bounds(target.shape)
        length, blind = math.dist((x0, y0, z0), (x1, y1, z1)) + 2, False
    else:
        length, blind = feature.depth, True
    segments = _fitted(list(resolved.segments), length, feature)
    tools = []
    for f, i in drilled:
        point = _teardrop_toward(f, profile.print_direction) if resolved.teardrop and feature.teardrop else None
        for u, v in feature.at:
            centre = f.point(u, v)
            if point is not None or segments[0].shape == "d":
                tool = _prism_tool(feature, f, centre, segments, blind, i, point, resolved.max_overhang)
            else:
                tool = _revolved_tool(feature, f, centre, segments, blind, i)
            tools.append(tool)
            _note_tool(feature, i, tool.shape)
    tool = compound([_fuse_tools(group, feature) for group in _overlapping_groups(tools)])
    result = cut(target, tool, feature)
    for f, i in drilled:
        result = _ceiling(result, Tag(feature, "start", index=i), f)
    return result


def _fitted(segments: list[ResolvedSegment], length: float, feature) -> list[ResolvedSegment]:
    """`segments` with the last running to `length`, the whole hole's depth (a through hole's: past the body)."""
    fixed = sum(s.length for s in segments[:-1])
    if not length - fixed > 1e-9:
        raise KernelOpError(feature, f"the hole is {length:g}mm deep, no deeper than its seat ({fixed:g}mm)")
    return [*segments[:-1], dataclasses.replace(segments[-1], length=length - fixed)]


def _unit(v) -> Vec:
    n = math.sqrt(sum(float(c) ** 2 for c in v))
    return tuple(float(c) / n for c in v)


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _teardrop_toward(f: Frame, direction) -> tuple[float, float] | None:
    """The teardrop's point as a unit (u, v) on `f` when the hole's axis (-n) lies within `TEARDROP_WITHIN` of
    horizontal (perpendicular to the print `direction`), else None: the print direction, in the face's plane."""
    d = _unit(direction)
    if abs(_dot(f.n, d)) > math.sin(math.radians(TEARDROP_WITHIN)):
        return None
    pu, pv = _dot(d, f.u), _dot(d, f.v)
    n = math.hypot(pu, pv)
    return pu / n, pv / n


def _section(frame: Frame, keyed: list) -> SketchFace:
    """A planar face in `frame` bounded by `keyed` `(key, edge)` in order, its edges by key (as the wire holds
    them, which a sweep's history is asked about)."""
    wire, edges = BRepBuilderAPI_MakeWire(), {}
    for key, edge in keyed:
        wire.Add(edge)
        if not wire.IsDone():
            raise KernelOpError("hole", f"hole section: edge {key!r} does not join the wire")
        edges[key] = wire.Edge()
    maker = BRepBuilderAPI_MakeFace(gp_Pln(frame.ax3()), wire.Wire(), True)
    if not maker.IsDone():
        raise KernelOpError("hole", "hole section: the wire bounds no face")
    return SketchFace(maker.Face(), edges, frame)


def _revolved_tool(feature, f: Frame, centre: Vec, segments: list, blind: bool, index) -> TaggedShape:
    """A stack of circles and cones as one revolve of its half-section, drawn in a frame on the hole's axis: u the
    face's u (the radius), v into the material (the axis); keys `top`, `seg<k>`, `step<k>` (a counterbore's floor),
    `bottom`, `axis`."""
    section = Frame(centre, f.u, tuple(-c for c in f.n), f.v)
    edges, roles = [("top", (0.0, 0.0), (segments[0].d / 2, 0.0))], {"top": "start"}
    z, r_prev = 0.0, segments[0].d / 2
    for k, s in enumerate(segments):
        r0 = s.d / 2
        if abs(r0 - r_prev) > 1e-9:  # a step between two segments: a counterbore's floor
            edges.append((f"step{k}", (r_prev, z), (r0, z)))
            roles[f"step{k}"] = segments[k - 1].role
        r1 = s.d_end / 2 if s.shape == "cone" else r0
        edges.append((f"seg{k}", (r0, z), (r1, z + s.length)))
        roles[f"seg{k}"] = s.role
        z, r_prev = z + s.length, r1
    edges += [("bottom", (r_prev, z), (0.0, z)), ("axis", (0.0, z), (0.0, 0.0))]
    roles["bottom"] = "bottom" if blind else None
    swept = revolve(feature, _section(section, [(key, _line(section, a, b)) for key, a, b in edges]), "v", 360)
    faces = {}
    for key, tags in swept.table.faces.items():
        role = next((roles.get(t.key) for t in tags if t.role == "side"), None)
        faces[key] = frozenset() if role is None else frozenset({Tag(feature, role, index=index)})
    return TaggedShape(swept.shape, TagTable(faces))


def _prism_tool(feature, f: Frame, centre: Vec, segments: list, blind: bool, index, point, overhang) -> TaggedShape:
    """A D or a teardrop (one segment): its section on the drilled face at the hole's centre, swept into the
    material."""
    if len(segments) != 1:
        raise KernelOpError(feature, "a D-bore or teardrop is one segment; a seat is never one")
    s = segments[0]
    frame = Frame(centre, f.u, f.v, f.n)
    keyed = _d_section(frame, s.d / 2, s.flat) if s.shape == "d" else \
        _teardrop_section(frame, s.d / 2, point, overhang)
    shape, roles = _prism(feature, _section(frame, keyed), tuple(-c * s.length for c in f.n), None, "hole")
    faces = {}
    for key, tag in roles.items():
        if tag.role == "start":
            new = Tag(feature, "start", index=index)
        elif tag.role == "end":
            new = Tag(feature, "bottom", index=index) if blind else None
        else:
            new = Tag(feature, "wall", key=CLIP if tag.key == CLIP else None, index=index)
        faces[key] = frozenset() if new is None else frozenset({new})
    return TaggedShape(shape, TagTable(faces))


def _d_section(frame: Frame, r: float, flat: float) -> list:
    """A circle of radius `r` cut by a flat facing +v, `flat` from the far side (as `Sketch.d_shape`)."""
    c = flat - r  # the flat's v
    x = math.sqrt(r * r - c * c)
    return [("arc", _arc(frame, (x, c), (0.0, -r), (-x, c))), ("flat", _line(frame, (-x, c), (x, c)))]


def _teardrop_section(frame: Frame, r: float, point: tuple[float, float], overhang: float) -> list:
    """A circle of radius `r` whose top, toward `point` (a unit (u, v)), rises in two tangent sides `overhang`
    degrees off it, clipped flat `TEARDROP_CLIP`·r above the centre (an apex below that stays a point)."""
    pu, pv = point

    def at(a: float, b: float) -> tuple[float, float]:  # `a` across the point, `b` along it
        return a * pv + b * pu, -a * pu + b * pv

    alpha = math.radians(overhang)
    ta, tb = r * math.cos(alpha), r * math.sin(alpha)  # the tangent points (±ta, tb)
    apex, h = r / math.sin(alpha), TEARDROP_CLIP * r
    if apex <= h + 1e-9:
        top = [("side_r", _line(frame, at(ta, tb), at(0.0, apex))), ("side_l", _line(frame, at(0.0, apex), at(-ta, tb)))]
    else:
        w = (apex - h) * math.tan(alpha)
        top = [("side_r", _line(frame, at(ta, tb), at(w, h))), (CLIP, _line(frame, at(w, h), at(-w, h))),
               ("side_l", _line(frame, at(-w, h), at(-ta, tb)))]
    return [*top, ("arc", _arc(frame, at(-ta, tb), at(0.0, -r), at(ta, tb)))]
```

  Probe the two tool kinds once with `uv run python tools/quiet.py` on a scratch script before the tests (a countersink revolve and a teardrop prism cut from a box; `is_valid`); an OCCT failure found goes to `docs/superpowers/occt-issues.md` as OCCT-041 with its guard.

- [ ] **Step 5: Wire it in.**
  - `src/aicad/kernel/ops.py` `DERIVED_ROLES`: `"holes": frozenset({"wall", "bottom", "start", "seat"}),` and its comment gains "; a seated hole's counterbore or countersink (M6a)".
  - `src/aicad/kernel/evaluate.py` `_apply`:

```python
    if isinstance(feature, Holes):
        frames = [_flat_frame_on(body, face, feature, roles) for face in feature.faces]
        if feature.spec is not None:  # M6a: a HoleSpec, resolved for the part's process
            from aicad.kernel.holes import spec_holes

            return spec_holes(body, frames if feature.pattern else frames[0], feature, active_profile())
        if not feature.pattern:
            return holes(body, frames[0], feature.r, feature.at, feature, depth=feature.depth)
        return holes(body, frames, feature.r, feature.at, feature, depth=feature.depth)
```

    and in `_why_no_face`, beside the other `Holes` reasons in the `UnknownReferenceError` branch: `if isinstance(feature, Holes) and ref.role == "seat": return "never produced (the hole has no seat: hole.clearance(..., seat='counterbore' or 'countersink') makes one)"`.
  - The clip is a short bridge: in `src/aicad/kernel/lint.py` `_overhang`, skip a face whose tags hold a clip:

```python
    for found in overhangs(shape, profile.print_direction, limit.value, max_round.value,
                           plate=profile.layer_height.value):
        if _is_clip_face(source, found.face):
            continue  # M6a: a teardrop's clip is a short bridge (Decision 13)
        # ... the existing body of the loop, unchanged
```

    with `_face_sources` also setting `source.table = table` (the local body's face table) and

```python
def _is_clip_face(source, face) -> bool:
    """Whether `face` is a teardrop's clip (`kernel.holes.is_clip`), read from the body's face tags."""
    from aicad.kernel.holes import is_clip

    table = getattr(source, "table", None)
    return table is not None and any(is_clip(t) for t in table.get(FaceKey(face), ()))
```

    In `src/aicad/kernel/measure.py` `_max_overhang`, read the same: `source = _face_sources(built)` per body and `if _is_clip_face(source, found.face): continue` (import `_is_clip_face` from `kernel.lint`).
  - `src/aicad/cache.py`: `_profile_dump(profile, read=None, part=None)`: when `part` is given and `"process"` is among the names, the value is `_canonical(process_of(part, profile, strict=False).value)` (import `process_of` from `aicad.process`); `key_material` passes `part`. Its docstring and the module docstring's `profile` bullet gain: "its `process` is the part's effective one (its own, an ancestor's or the project's), so a spec hole, which resolves for it, misses when an ancestor's process changes (M6a)".
  - `src/aicad/tree.py` `feature_args`: before `return {}`: `if isinstance(feature, Holes) and feature.spec is not None: return {"hole": str(feature.spec)}` (import `Holes`); the docstring gains "a `Holes` made from a `HoleSpec`'s `hole` (`str(spec)`, M6a)".
  - `src/aicad/reference.py` `METHODS[Holes]` gains, at its end: `"; a HoleSpec in place of the diameter (aicad help holes): the size the part's process builds, its depth (an insert's blind, else through), role seat (a counterbore or countersink), a teardrop across a horizontal FDM axis (teardrop=False keeps it round), and its own checks"`.
  - Regenerate README's features section:

```bash
uv run python - <<'EOF'
import re
from pathlib import Path
from aicad.reference import features_markdown
path = Path("README.md")
text = path.read_text()
text = re.sub(r"(<!-- features:start -->\n).*(<!-- features:end -->)",
              lambda m: m.group(1) + features_markdown() + m.group(2), text, flags=re.DOTALL)
path.write_text(text)
EOF
```

- [ ] **Step 6: Run** `uv run pytest tests/holes/test_kernel.py tests/holes/test_cache_key.py -q`, then the neighbours: `uv run pytest tests/kernel/test_blind_holes.py tests/kernel/test_derived_roles.py tests/kernel/test_lint.py tests/kernel/test_lint_round_overhang.py tests/kernel/test_patterns.py tests/test_catalog.py tests/test_cache.py tests/test_worker_actions.py tests/test_reference.py tests/test_tree.py -q`; expect PASS.
- [ ] **Step 7: Commit:**

```bash
git add src/aicad/core/features.py src/aicad/kernel/holes.py src/aicad/kernel/ops.py src/aicad/kernel/evaluate.py \
  src/aicad/kernel/lint.py src/aicad/kernel/measure.py src/aicad/cache.py src/aicad/tree.py src/aicad/reference.py \
  README.md tests/holes/
git commit -m "M6a Task 4: Holes cuts a HoleSpec for its part's process: seats, D-bores, clipped teardrops, the seat role

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: Holes bring their own checks: insert wall, pilot wall, under seat, panel

**Files:**
- Create: `src/aicad/hole/checks.py`, `src/aicad/kernel/hole_checks.py`, `tests/holes/test_checks.py`.
- Modify: `src/aicad/checks.py` (`HoleCheck`, after `RigidSweep`; the module docstring's kit-declarations paragraph), `src/aicad/kernel/evaluate.py` (`drilled_frames`, after `_pattern_frame`, which then uses it), `src/aicad/kernel/measure.py` (`_run_part` at :109-138 appends the automatic checks; `_run_one` at :150-182 dispatches `HoleCheck`; the module docstring).

**Interfaces:**
- *Consumes:* Task 3's `HoleSpec.checks` (`CheckSpec`), `HoleSpec.resolve`; Task 4's `Holes.spec`, `Holes.depth`, `Holes.pattern`; `Built.local_body`, `Built.selected`, `Built.to_world`, `_flat_frame`, `resolve` (`kernel.evaluate`); `_result` (`kernel.measure`).
- *Produces:*
  - `aicad.checks.HoleCheck(Declaration)`: fields `holes` (a spec-made `Holes`), `kind` (a `CheckSpec.kind`); `default_name()` is `f"{holes.name}: {kind}"`.
  - `aicad.hole.checks.auto_checks(part) -> list[HoleCheck]`: one per `CheckSpec` of each spec-made `Holes` among `part.features`, sourced at the feature's line.
  - `kernel.evaluate.drilled_frames(owner: Built, holes) -> list[Frame]`: the frame of each face `holes` is drilled through, on the body as modelled, in `holes.faces` order.
  - `kernel.hole_checks.HoleAxis(index, number, point, direction, u, v)` (local, mm, unit direction into the material); `hole_axes(owner, holes) -> list[HoleAxis]`; `Rays(shape)` with `.params(start, direction) -> list[float]`, `.run(start, direction) -> float | None` (the material run from a point inside), `.inside(point) -> bool`; `Outcome(status, message, measured, expected, location)`; `measure_hole_check(node, decl, profile) -> Outcome`.
  - Messages: fail `"insert wall 0.9mm < 1.6mm (M3_HEATSET's min wall): add material round the hole: ≥ 1.6mm all round (a round boss ≥ 7.4mm across)"` (as shipped; `, or use M2_5_HEATSET` only when the smaller insert's hole would pass), `"pilot wall 1.3mm < 1.5mm (EJOT: a boss about 2·d): widen the boss to ≥ 5.4mm"`, `"under seat 0.14mm < 0.8mm (the profile's min_wall): thicken the part to ≥ 2.66mm at the hole"`, `"panel 5mm > 4mm (PANEL_M8's panel, 2mm to 4mm): thin the wall at the hole to 4mm or less (a counterbore from inside)"`; pass `"insert wall 1.9mm ≥ 1.6mm (M3_HEATSET's min wall)"` and so on. The worst hole is named when there are several (`in boss.inserts[2]`).

- [ ] **Step 1: Write the failing tests** in `tests/holes/test_checks.py`:

```python
"""A spec-made Holes adds its own checks to its part's results (M6a Task 5, spec §4, §9 criterion 3): insert wall,
pilot wall, under seat and panel, named after the feature, passing and failing on real models with measured and
expected values and a fix."""
import pytest

from aicad import (M3, M3_FLAT, M3_HEATSET, PANEL_M8, PANEL_M12, Box, Cylinder, Holes, Length, Part, build, hole,
                   mm)


def checks(result, kind) -> list:
    return [c for c in result.checks if c.name.endswith(f": {kind}")]


class Boss(Part):
    process = "fdm"
    boss_d: Length = 8 * mm

    def build(self):
        self.base = Box(30 * mm, 30 * mm, 3 * mm)
        self.boss = Cylinder(self.boss_d / 2, 10 * mm).on(self.base.top)
        self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.boss.top)


def test_an_insert_boss_wide_enough_passes():
    result = build(Boss())
    [c] = checks(result, "insert wall")
    assert (c.name, c.path, c.passed) == ("inserts: insert wall", "boss", True)
    assert c.measured.value == pytest.approx((8 - 4.2) / 2, abs=1e-3) and c.expected.value == 1.6 * mm
    assert c.message.startswith("insert wall 1.9mm ≥ 1.6mm (M3_HEATSET's min wall)")


def test_a_thin_insert_boss_fails_naming_its_fix():
    result = build(Boss(boss_d=6 * mm))
    [c] = checks(result, "insert wall")
    assert not c.passed and c.measured.value == pytest.approx(0.9, abs=1e-3)
    assert c.message == ("insert wall 0.9mm < 1.6mm (M3_HEATSET's min wall): add material round the hole: ≥ 1.6mm "
                         "all round (a round boss ≥ 7.4mm across)")  # as shipped (final review)
    assert c.source is not None and c.source.startswith(__file__) and c.location is not None


@pytest.mark.parametrize("boss_d, passed, wall", [(6, True, 1.8), (5, False, 1.3)])
def test_a_pilot_wall_is_half_the_screw(boss_d, passed, wall):
    class Pilot(Part):
        process = "fdm"

        def build(self):
            self.base = Box(30 * mm, 30 * mm, 3 * mm)
            self.boss = Cylinder(boss_d / 2 * mm, 10 * mm).on(self.base.top)
            self.pilot = Holes(hole.pilot(M3, kind="forming"), 8 * mm).through(self.boss.top)

    [c] = checks(build(Pilot()), "pilot wall")
    assert c.passed is passed and c.measured.value == pytest.approx(wall, abs=1e-3)
    if not passed:
        assert c.message == "pilot wall 1.3mm < 1.5mm (EJOT: a boss about 2·d): widen the boss to ≥ 5.4mm"


def lid(spec, thickness):
    class Lid(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(30 * mm, 30 * mm, thickness * mm)
            self.screws = Holes(spec, at=[(-8 * mm, 0 * mm), (8 * mm, 0 * mm)]).through(self.plate.bottom)

    return Lid()


@pytest.mark.parametrize("thickness, passed, left", [(3, True, 1.14), (2, False, 0.14)])
def test_under_a_countersink(thickness, passed, left):
    [c] = checks(build(lid(hole.clearance(M3_FLAT, seat="countersink"), thickness)), "under seat")
    assert c.name == "screws: under seat" and c.passed is passed
    assert c.measured.value == pytest.approx(left, abs=2e-3)
    if not passed:  # two holes: the worst is named
        assert c.message.startswith("under seat 0.14mm < 0.8mm (the profile's min_wall) (in lid.screws[")
        assert "thicken the part to ≥ 2.66mm at the hole" in c.message


@pytest.mark.parametrize("thickness, passed", [(4, True), (3.5, False)])
def test_under_a_counterbore(thickness, passed):
    [c] = checks(build(lid(hole.clearance(M3, seat="counterbore"), thickness)), "under seat")
    assert c.passed is passed and c.measured.value == pytest.approx(thickness - 3.2, abs=2e-3)


def panel(part, wall):
    class Panel(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(40 * mm, 40 * mm, wall * mm)
            self.mount = Holes(hole.panel(part)).through(self.plate.top)

    return Panel()


@pytest.mark.parametrize("part, wall, passed", [(PANEL_M8, 3, True), (PANEL_M8, 5, False), (PANEL_M8, 1.5, False),
                                                (PANEL_M12, 4.5, True), (PANEL_M12, 1, True)])
def test_a_panel_parts_wall(part, wall, passed):
    [c] = checks(build(panel(part, wall)), "panel")
    assert c.passed is passed and c.measured.value == pytest.approx(wall, abs=2e-3)
    if part is PANEL_M8 and wall == 5:
        assert c.message.startswith("panel 5mm > 4mm (PANEL_M8's panel, 2mm to 4mm): thin the wall at the hole to "
                                    "4mm or less")


def test_a_diameter_hole_brings_no_checks():
    class Plain(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.h = Holes(4 * mm).through(self.body.top)

    assert build(Plain()).checks == []


def test_the_automatic_checks_run_even_when_checks_raises():
    class Raising(Boss):
        def checks(self):
            raise RuntimeError("boom")

    result = build(Raising())
    assert checks(result, "insert wall") and any(c.name == "checks" and not c.passed for c in result.checks)
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/holes/test_checks.py -q` (no `insert wall` results).

- [ ] **Step 3: The declaration and the automatic list.**
  - `src/aicad/checks.py`, after `RigidSweep`:

```python
@dataclass(frozen=True, eq=False)
class HoleCheck(Declaration):
    """A spec-made `Holes`' own check (M6a spec §4; not exported): `kind` one of its spec's `CheckSpec` kinds
    (`insert wall`, `pilot wall`, `under seat`, `panel`), added to its part's checks automatically
    (`aicad.hole.checks.auto_checks`) and named `<feature>: <kind>`."""

    holes: object = None
    kind: str = ""

    def default_name(self) -> str:
        return f"{self.holes.name}: {self.kind}"
```

    The module docstring's kit paragraph gains: "`HoleCheck` (M6a) is added for each check a spec-made `Holes` brings."
  - `src/aicad/hole/checks.py`:

```python
"""The checks a spec-made `Holes` brings (M6a spec §4), and the screw stack's numbers (`screw_fits`, Task 6).
Pure Python: never imports OCP or `aicad.kernel`."""


def auto_checks(part) -> list:
    """A `HoleCheck` per `CheckSpec` of each spec-made `Holes` among `part`'s own features, in timeline order,
    each sourced at its feature's line: what `kernel.measure` appends to the part's own `checks()`."""
    from aicad.checks import HoleCheck
    from aicad.core.features import Holes

    return [HoleCheck(holes=f, kind=c.kind, source=f._source) for f in part.features
            if isinstance(f, Holes) and f.spec is not None for c in f.spec.checks]
```

- [ ] **Step 4: `drilled_frames`** in `src/aicad/kernel/evaluate.py`, after `_pattern_frame`:

```python
def drilled_frames(owner: Built, holes: Holes) -> list[Frame]:
    """The frame of each face `holes` is drilled through (`holes.faces`, in order: a pattern's instance i is the
    i-th), on its part's body as modelled (`local_body`), as the hole-pattern ports read them (M6a: the hole
    checks and `screw_fits`)."""
    local = owner.local_body
    out = []
    for face in holes.faces:
        ref = owner.selected(face)
        out.append(_flat_frame(local, resolve(local.table, ref.tag), ref, holes, holes._source))
    return out
```

- [ ] **Step 5: The measuring**, `src/aicad/kernel/hole_checks.py`:

```python
"""The hole vocabulary's checks, measured (M6a spec §4): a spec-made `Holes`' own checks (`HoleCheck`) on its
part's body as modelled, and `screw_fits` (`ScrewFits`, Task 6) on the placed assembly. Walls are read along rays
(`IntCurvesFace_ShapeIntersector`, Decision 15), never by a boolean: `insert wall` and `pilot wall` from the hole's
axis outward, 36 rays at 25, 50 and 75% of its depth, the thinnest run of material outside the hole; `under seat`
and `panel` along the axis, 8 rays just outside the hole's widest radius."""
import math
from dataclasses import dataclass

from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.TopAbs import TopAbs_IN
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt

from aicad.checks import FAIL, PASS
from aicad.core.units import Bound, mm
from aicad.kernel.evaluate import Built, drilled_frames
from aicad.process import process_of

RAY_ANGLES = 36  # radial rays round a hole, every 10deg
RAY_DEPTHS = (0.25, 0.5, 0.75)  # of its depth
ACROSS = 8  # axial rays round a hole
OFF = 0.05  # mm: how far outside the bore an axial ray starts
WIDEST = 1.25  # a hole's widest radius, as a share of its bore's (a clipped teardrop reaches 1.22·r)
STEP = 1e-3  # mm: how far past a face an axial ray starts, so it starts in the material


@dataclass(frozen=True)
class HoleAxis:
    """One hole of a `Holes` on its part's body as modelled (mm, local): its pattern `index` (None: not a
    pattern), its `number` in `at`, the `point` on the drilled face, the unit `direction` into the material, and
    the face's `u` and `v` (the radial basis)."""

    index: int | None
    number: int
    point: tuple
    direction: tuple
    u: tuple
    v: tuple

    def at(self, depth: float, radius: float = 0.0, angle: float = 0.0) -> tuple:
        """The point `depth` along the axis and `radius` out from it at `angle` (rad) from u."""
        c, s = math.cos(angle), math.sin(angle)
        return tuple(p + depth * d + radius * (c * a + s * b)
                     for p, d, a, b in zip(self.point, self.direction, self.u, self.v))

    def radial(self, angle: float) -> tuple:
        c, s = math.cos(angle), math.sin(angle)
        return tuple(c * a + s * b for a, b in zip(self.u, self.v))

    def name(self, holes) -> str:
        if self.index is None:
            return holes.path if len(holes.at) == 1 else f"{holes.path}[{self.number}]"
        return f"{holes.path}[{self.index}]" if len(holes.at) == 1 else f"{holes.path}[{self.index}] hole {self.number}"


def hole_axes(owner: Built, holes) -> list[HoleAxis]:
    """Each hole of `holes` on `owner`'s body as modelled, instance by instance, each in `at` order."""
    out = []
    for i, frame in enumerate(drilled_frames(owner, holes)):
        for number, (u, v) in enumerate(holes.at):
            out.append(HoleAxis(i if holes.pattern else None, number, frame.point(u, v),
                                tuple(-c for c in frame.n), frame.u, frame.v))
    return out


class Rays:
    """Rays through one body (`IntCurvesFace_ShapeIntersector`, loaded once)."""

    def __init__(self, shape):
        self.shape = shape
        self.hits = IntCurvesFace_ShapeIntersector()
        self.hits.Load(shape, 1e-6)

    def params(self, start, direction) -> list[float]:
        """Where the ray from `start` along `direction` crosses the body's faces, in order, each once."""
        self.hits.Perform(gp_Lin(gp_Pnt(*start), gp_Dir(*direction)), 1e-9, 1e7)
        out: list[float] = []
        for t in sorted(self.hits.WParameter(k) for k in range(1, self.hits.NbPnt() + 1)):
            if not out or t - out[-1] > 1e-7:
                out.append(t)
        return out

    def inside(self, point) -> bool:
        return BRepClass3d_SolidClassifier(self.shape, gp_Pnt(*point), 1e-6).State() == TopAbs_IN

    def run(self, start, direction) -> float | None:
        """The material from `start` (inside the body) to where the ray leaves it; None from outside."""
        if not self.inside(start):
            return None
        found = self.params(start, direction)
        return found[0] if found else None


@dataclass(frozen=True)
class Outcome:
    """What a hole check measured, for `kernel.measure._result`."""

    status: str
    message: str
    measured: object
    expected: object
    location: tuple | None


def _radial_wall(rays: Rays, a: HoleAxis, depth: float):
    """`(thinnest material run outward from the hole, its midpoint)` over `RAY_ANGLES` × `RAY_DEPTHS`, or None."""
    best = None
    for share in RAY_DEPTHS:
        centre = a.at(depth * share)
        for k in range(RAY_ANGLES):
            d = a.radial(2 * math.pi * k / RAY_ANGLES)
            found = rays.params(centre, d)
            if len(found) < 2:
                continue
            wall = found[1] - found[0]
            if best is None or wall < best[0]:
                mid = tuple(c + (found[0] + found[1]) / 2 * x for c, x in zip(centre, d))
                best = (wall, mid)
    return best


def _axial_runs(rays: Rays, a: HoleAxis, depth: float, radius: float) -> list[tuple[float, tuple]]:
    """`(material run along the axis, start)` from `depth` (plus `STEP`) at `radius` off the axis, `ACROSS`
    rays round it, those that start in the material."""
    out = []
    for k in range(ACROSS):
        start = a.at(depth + STEP, radius, 2 * math.pi * k / ACROSS)
        run = rays.run(start, a.direction)
        if run is not None:
            out.append((run + STEP, start))
    return out


def _through_depth(rays: Rays, a: HoleAxis, radius: float) -> float:
    """A through hole's depth in the part: the thinnest material run beside it, along its axis."""
    runs = _axial_runs(rays, a, 0.0, radius)
    return min(r for r, _ in runs) if runs else 0.0


def measure_hole_check(node: Built, decl, profile) -> Outcome:
    """`decl` (a `HoleCheck`) on its `Holes`' part (`node`), as modelled: the worst hole of all its instances
    against its spec's `CheckSpec` (`under seat`: the profile's `min_wall`)."""
    holes = decl.holes
    spec = next(c for c in holes.spec.checks if c.kind == decl.kind)
    resolved = holes.spec.resolve(process_of(node.part, profile).value, profile)
    r = resolved.segments[-1].d / 2
    seat = sum(s.length for s in resolved.segments if s.role == "seat")
    rays = Rays(node.local_body.shape)
    axes = hole_axes(node, holes)
    several = len(axes) > 1
    if decl.kind in ("insert wall", "pilot wall"):
        worst = None
        for a in axes:
            depth = holes.depth if holes.depth is not None else _through_depth(rays, a, WIDEST * r + OFF)
            found = _radial_wall(rays, a, depth)
            if found is not None and (worst is None or found[0] < worst[0]):
                worst = (found[0], found[1], a)
        return _wall_outcome(node, decl, spec, resolved, worst, holes, several)
    if decl.kind == "under seat":
        runs = [(run, start, a) for a in axes for run, start in _axial_runs(rays, a, seat, r + OFF)]
        worst = min(runs, key=lambda x: x[0], default=None)
        return _under_seat_outcome(node, decl, profile, seat, worst, holes, several)
    runs = [(run, start, a) for a in axes for run, start in _axial_runs(rays, a, 0.0, WIDEST * r + OFF)]
    return _panel_outcome(node, decl, spec, runs, holes, several)


def _where(a: HoleAxis, holes, several: bool) -> str:
    return f" (in {a.name(holes)})" if several else ""


def _wall_outcome(node, decl, spec, resolved, worst, holes, several) -> Outcome:
    minimum = spec.minimum
    expected = Bound(">=", minimum)
    if worst is None:
        return Outcome(FAIL, f"{decl.kind}: nothing was measured round {holes.path}: no material round the hole",
                       None, expected, None)
    wall, mid, a = worst
    measured = round(wall, 6) * mm
    head = f"{decl.kind} {measured}"
    if wall >= minimum.value - 1e-6:
        return Outcome(PASS, f"{head} ≥ {minimum} ({spec.why}){_where(a, holes, several)}", measured, expected,
                       node.to_world(mid))
    boss = round(resolved.segments[-1].d + 2 * minimum.value, 2)
    fix = f"widen the boss to ≥ {boss:g}mm"
    if decl.kind == "insert wall":
        smaller = _smaller_insert(holes.spec.item)
        if smaller is not None:
            fix += f", or use {smaller}"
    return Outcome(FAIL, f"{head} < {minimum} ({spec.why}){_where(a, holes, several)}: {fix}", measured, expected,
                   node.to_world(mid))


def _smaller_insert(item) -> str | None:
    """The catalog insert for the next smaller thread than `item`'s, by import name, or None."""
    from aicad.catalog import Insert, import_name
    from aicad.catalog.data import ITEMS

    smaller = [i for i in ITEMS if isinstance(i, Insert) and i.bolt.d.value < item.bolt.d.value]
    best = max(smaller, key=lambda i: i.bolt.d.value, default=None)
    return None if best is None else (import_name(best) or best.name)


def _under_seat_outcome(node, decl, profile, seat, worst, holes, several) -> Outcome:
    minimum = profile.min_wall
    expected = Bound(">=", minimum)
    if worst is None:  # the seat breaks through: nothing under it
        return Outcome(FAIL, f"under seat 0mm < {minimum} (the profile's min_wall): the seat breaks through; thicken "
                             f"the part to ≥ {round(seat + minimum.value, 2):g}mm at the hole", 0 * mm, expected, None)
    left, start, a = worst
    measured = round(left, 6) * mm
    if left >= minimum.value - 1e-6:
        return Outcome(PASS, f"under seat {measured} ≥ {minimum} (the profile's min_wall){_where(a, holes, several)}",
                       measured, expected, node.to_world(start))
    return Outcome(FAIL, f"under seat {measured} < {minimum} (the profile's min_wall){_where(a, holes, several)}: "
                         f"thicken the part to ≥ {round(seat + minimum.value, 2):g}mm at the hole, or use a shallower "
                         f"seat", measured, expected, node.to_world(start))


def _panel_outcome(node, decl, spec, runs, holes, several) -> Outcome:
    lo, hi = spec.minimum, spec.maximum
    expected = f"{lo} to {hi}"
    if not runs:
        return Outcome(FAIL, f"panel: nothing was measured round {holes.path}", None, expected, None)
    thin, thick = min(runs, key=lambda x: x[0]), max(runs, key=lambda x: x[0])
    if thick[0] > hi.value + 1e-6:
        measured = round(thick[0], 6) * mm
        return Outcome(FAIL, f"panel {measured} > {hi} ({spec.why}, {expected}){_where(thick[2], holes, several)}: "
                             f"thin the wall at the hole to {hi} or less (a counterbore from inside)", measured,
                       expected, node.to_world(thick[1]))
    if thin[0] < lo.value - 1e-6:
        measured = round(thin[0], 6) * mm
        return Outcome(FAIL, f"panel {measured} < {lo} ({spec.why}, {expected}){_where(thin[2], holes, several)}: "
                             f"thicken the wall at the hole to {lo} or more", measured, expected,
                       node.to_world(thin[1]))
    measured = round(thick[0], 6) * mm
    return Outcome(PASS, f"panel {measured}, within {expected} ({spec.why})", measured, expected,
                   node.to_world(thick[1]))
```

- [ ] **Step 6: Run them from `measure`.** In `src/aicad/kernel/measure.py`:
  - import `HoleCheck` from `aicad.checks`;
  - in `_run_part`, right after the `try/except` that collects `declared` (so it runs even when `checks()` raised):

```python
    from aicad.hole.checks import auto_checks  # M6a: a spec-made Holes brings its own checks

    declared += auto_checks(part)
```

  - in `_run_one`'s `try`, before the `RigidSweep` branch:

```python
        if isinstance(decl, HoleCheck):
            from aicad.kernel.hole_checks import measure_hole_check

            o = measure_hole_check(node, decl, profile)
            return _result(node, decl, o.status, o.message, o.measured, o.expected, location=o.location)
```

  - the module docstring gains: "A spec-made `Holes` adds its own checks (`HoleCheck`, M6a: insert wall, pilot wall, under seat, panel) to its part's, after the part's own; they read its body as modelled, along rays (`kernel.hole_checks`)."
- [ ] **Step 7: Run** `uv run pytest tests/holes/test_checks.py tests/holes/test_kernel.py tests/kernel/test_checks.py tests/test_measure.py tests/kernel/test_pattern_port_layout.py -q`; expect PASS. If a ray grazes an edge and reads double (`params` dedupes within 1e-7mm), say so in the test that found it; an OCCT misbehaviour goes to `docs/superpowers/occt-issues.md` with its guard.
- [ ] **Step 8: Commit:**

```bash
git add src/aicad/checks.py src/aicad/hole/checks.py src/aicad/kernel/hole_checks.py src/aicad/kernel/evaluate.py \
  src/aicad/kernel/measure.py tests/holes/test_checks.py
git commit -m "M6a Task 5: spec-made holes check themselves: insert wall, pilot wall, under seat, panel, each naming its fix

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: The screw stack (`screw_fits`) and declared overlap (`no_interference(allow=)`)

**Files:**
- Modify: `src/aicad/checks.py` (`NoInterference` at :123-128 gains `allow`; `no_interference` at :285-296; new `ScrewFits` and `screw_fits`; the module docstring's example), `src/aicad/hole/checks.py` (the screw-stack numbers), `src/aicad/kernel/hole_checks.py` (`measure_screw_fits`), `src/aicad/kernel/measure.py` (`_no_interference` at :458-482; `_run_one` dispatches `ScrewFits`), `src/aicad/core/units.py` (`mm3`; `require`'s example at :178), `src/aicad/__init__.py` (`screw_fits`, `mm3`).
- Create: `tests/holes/test_screw_fits.py`, `tests/holes/test_interference.py`.

**Interfaces:**
- *Consumes:* Task 5's `hole_axes`, `HoleAxis`, `Outcome`, `Built.to_world`, `Built.placement`; Task 3's `HoleSpec.purpose`/`seat`/`recess`/`seat_length`/`item`; Task 4's `Holes.depth`.
- *Produces:*
  - `mm3 = Quantity(1.0, "volume")` (`aicad.core.units`, `aicad`); `str(8*mm3) == "8mm³"`.
  - `NoInterference(a, b, allow=None)`; `no_interference(a, b, *, allow=None, name=None)`: `allow` a volume of 0mm³ or more.
  - `ScrewFits(Declaration)`: `screw`, `length`, `through`, `into`; `default_name()` `f"screw_fits({size}x{length:g})"` (`screw_fits(M3x8)`).
  - `screw_fits(screw, length, *, through, into, name=None) -> ScrewFits`, exported from `aicad`.
  - `aicad.hole.checks`: `STOCK_MM`, `size_name(bolt) -> str` (`"M3"` for `M3_FLAT`), `bearing_depth(spec) -> float`, `min_engagement(spec) -> tuple[Quantity, str]`, `fitting_length(screw, grip, lo, hi) -> float | None`.
  - `kernel.hole_checks.measure_screw_fits(node, decl, profile) -> Outcome`.

- [ ] **Step 1: Write the failing tests.** `tests/holes/test_screw_fits.py`:

```python
"""screw_fits (M6a Task 6, spec §4, §9 criterion 3): the through and into holes coaxial within 0.2mm, the screw
engaging at least the minimum and not bottoming out, a failure naming the stock length that fits; the grip read
from the build (Decision 16), the holes paired nearest first (Decision 17)."""
import pytest

from aicad import M3, M3_FLAT, M3_HEATSET, M4, Assembly, Box, Holes, Part, build, hole, mm, screw_fits

POINTS = [(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]


class Base(Part):
    """A 40 x 20 x 20mm block with two M3 insert holes in its top (4.2 x 6.7mm printed)."""

    process = "fdm"

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 20 * mm)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=POINTS).through(self.block.top)


def stack(screw, length, spec=None, thickness=3, shift=0 * mm, points=POINTS, swap=False):
    """The base with a `thickness` lid on it, `spec` through the lid's top at `points`, the lid moved `shift`
    along x."""
    spec = spec or hole.clearance(M3_FLAT, seat="countersink")

    class Lid(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(40 * mm, 20 * mm, thickness * mm)
            self.screws = Holes(spec, at=points).through(self.plate.top)

    class Stack(Assembly):
        def build(self):
            self.base = Base()
            self.lid = Lid().at(shift, 0 * mm, 20 * mm)

        def checks(self):
            through, into = (self.base.inserts, self.lid.screws) if swap else (self.lid.screws, self.base.inserts)
            yield screw_fits(screw, length, through=through, into=into)

    return Stack()


def result_of(assembly):
    result = build(assembly)
    [c] = [c for c in result.checks if c.name.startswith("screw_fits") or c.name == "checks"]
    return c


def test_an_m3x8_flat_head_engages_5_2mm_of_the_6_7mm_insert_hole():
    c = result_of(stack(M3_FLAT, 8 * mm))
    assert c.passed, c.message
    assert c.name == "screw_fits(M3x8)" and c.measured.value == pytest.approx(5.2)
    assert c.message == "M3x8 engages 5.2mm in the 6.7mm insert hole (needs 4.7mm), coaxial within 0.00mm"


def test_too_short_a_screw_fails_naming_the_stock_length_that_fits():
    c = result_of(stack(M3_FLAT, 6 * mm))
    assert not c.passed
    assert c.message == ("M3x6 engages only 3.2mm < 4.7mm (the insert's length less 1mm, aicad's judgment: its "
                         "thread runs its whole length); M3x8 engages 5.2mm in the 6.7mm insert hole")


def test_too_long_a_screw_bottoms_out():
    c = result_of(stack(M3_FLAT, 10 * mm))
    assert not c.passed
    assert c.message == ("M3x10 engages 7.2mm, deeper than the 6.7mm insert hole: it bottoms out; M3x8 engages "
                         "5.2mm in the 6.7mm insert hole")


def test_a_socket_head_bears_on_its_counterbore_floor():
    c = result_of(stack(M3, 6 * mm, hole.clearance(M3, seat="counterbore"), thickness=5))
    assert not c.passed and c.measured.value == pytest.approx(6 - (5 - 3.2))
    assert c.message.endswith("; M3x8 engages 6.2mm in the 6.7mm insert hole")


def test_holes_off_axis_fail():
    c = result_of(stack(M3_FLAT, 8 * mm, shift=0.5 * mm))
    assert not c.passed and "0.50mm off-axis" in c.message and "at most 0.2mm" in c.message


def test_each_screw_needs_one_hole_of_each():
    c = result_of(stack(M3_FLAT, 8 * mm, points=POINTS[:1]))
    assert not c.passed
    assert c.message.startswith("1 through hole (stack.lid.screws) and 2 into holes (stack.base.inserts)")


def test_a_through_hole_that_is_no_clearance_hole_is_bad_check_args():
    c = result_of(stack(M3_FLAT, 8 * mm, swap=True))
    assert c.name == "checks" and c.code == "bad-check-args" and "through= takes a Holes made from hole.clearance" \
        in c.message


def test_a_screw_of_another_thread_is_bad_check_args():
    c = result_of(stack(M4, 8 * mm))
    assert c.code == "bad-check-args" and "the through hole is for M3_FLAT, not M4" in c.message
```

  `tests/holes/test_interference.py`:

```python
"""no_interference(allow=) (M6a Task 6, spec §4, §9 criterion 3): an intended overlap passes up to its declared
volume and always reports the measured one; a printed press fit needs none, since its bore is never smaller than
its shaft."""
import math

import pytest

from aicad import Assembly, Box, Cylinder, Holes, Part, build, hole, mm, mm3, no_interference
from aicad.core.units import UnitError

OVERLAP = math.pi * (3 ** 2 - 2.95 ** 2) * 10  # a 6mm pin in a 5.9mm bore, 10mm long: 9.346mm³


class Pin(Part):
    def build(self):
        self.body = Cylinder(3 * mm, 10 * mm)


def pressed(bore, process="none", allow=None):
    class Sleeve(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.bore = Holes(bore).through(self.body.top)

    Sleeve.process = process

    class Press(Assembly):
        def build(self):
            self.pin = Pin()
            self.sleeve = Sleeve()

        def checks(self):
            yield no_interference(self.pin, self.sleeve) if allow is None else \
                no_interference(self.pin, self.sleeve, allow=allow)

    [c] = build(Press()).checks
    return c


def test_without_allow_an_overlap_fails_as_before():
    c = pressed(5.9 * mm)
    assert not c.passed and c.measured.value == pytest.approx(OVERLAP, rel=1e-4) and "allowed" not in c.message


def test_an_overlap_within_allow_passes_reporting_its_volume():
    c = pressed(5.9 * mm, allow=10 * mm3)
    assert c.passed and c.measured.value == pytest.approx(OVERLAP, rel=1e-4)
    assert "within the allowed 10mm³" in c.message and c.expected.value == 10 * mm3


def test_an_overlap_over_allow_fails():
    c = pressed(5.9 * mm, allow=5 * mm3)
    assert not c.passed and "over the allowed 5mm³" in c.message


def test_a_printed_press_bore_passes_with_no_allow():
    c = pressed(hole.bore(6 * mm, fit="press"), "fdm")
    assert c.passed and c.measured.value == 0


def test_allow_is_a_volume():
    with pytest.raises(UnitError, match=r"expected a volume like 8\*mm3"):
        no_interference(Pin(), Pin(), allow=1 * mm)
    assert str(8 * mm3) == "8mm³"
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/holes/test_screw_fits.py tests/holes/test_interference.py -q` (`cannot import name 'screw_fits'`).

- [ ] **Step 3: `mm3`** in `src/aicad/core/units.py`: after `deg`, `mm3 = Quantity(1.0, "volume")  # M6a: an overlap volume, no_interference(allow=8*mm3)`; `require`'s example becomes `example = {"length": "40*mm", "volume": "8*mm3"}.get(dim, "30*deg")` (a length's and an angle's messages are unchanged). Export `mm3` from `aicad` (`aicad.core.units` names and `__all__`).

- [ ] **Step 4: The stack's numbers**, appended to `src/aicad/hole/checks.py` (its import, `from aicad.core.units import Quantity, mm`, at the module's top):

```python
# The stock lengths a screw_fits failure suggests: ISO 4762's and ISO 10642's preferred lengths, mm (typical stock).
STOCK_MM = (4, 5, 6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50)


def size_name(bolt) -> str:
    """`M3` for a metric screw, whatever its head (`M3_FLAT`); an inch screw's name (`6-32`)."""
    return f"M{bolt.d.value:g}" if bolt.name.upper().startswith("M") else bolt.name


def bearing_depth(spec) -> float:
    """How far below a clearance hole's mouth (mm) a screw's length is counted from (Decision 16): a flat head's top
    sits `recess` below the surface (ISO 10642's length is overall); a socket head bears on its counterbore's
    floor, or on the surface; a flat head with no countersink rests on the surface, its top a head height above."""
    bolt = spec.item
    if bolt.head == "flat":
        return spec.recess.value if spec.seat == "countersink" else -bolt.head_h.value
    return spec.seat_length.value if spec.seat == "counterbore" else 0.0


def min_engagement(spec) -> tuple[Quantity, str]:
    """The least thread a screw must engage in an `into` hole, and why (M6a spec §4)."""
    if spec.purpose == "insert":
        return spec.item.depth - 1 * mm, "the insert's length less 1mm, aicad's judgment: its thread runs its " \
                                         "whole length"
    if spec.purpose == "pilot":
        return spec.item.d * 2, "EJOT: 2·d in plastic"
    return spec.item.d * 1, "Nord-Lock: 1·d in steel"


def fitting_length(screw, grip: float, lo: float, hi: float | None) -> float | None:
    """The shortest stock length (mm) of a metric `screw` that engages `lo` to `hi` (None: no limit) past `grip`;
    None for an inch screw, or when none does."""
    if not screw.name.upper().startswith("M"):
        return None
    for length in STOCK_MM:
        engaged = length - grip
        if engaged >= lo - 1e-9 and (hi is None or engaged <= hi + 1e-9):
            return float(length)
    return None
```

- [ ] **Step 5: The declarations** in `src/aicad/checks.py`:
  - `NoInterference` gains `allow: Quantity | None = None` (after `b`);
  - `no_interference`:

```python
def no_interference(a: Part, b: Part, *, allow: Quantity | None = None, name: str | None = None) -> NoInterference:
    """Direct children `a` and `b`, as placed, share no volume (touching is fine), or, with `allow` (a volume,
    `8*mm3`), at most that much: an intended overlap, a machined press fit, passes without deleting the check. The
    measured overlap is always reported. Either may be an `Assembly` (all its bodies), a part pattern
    (`self.posts`: every instance against the other side; a pattern against itself checks each pair of its
    instances) or a `Tool`, whose envelope is checked (a lid clear of a plug's: `no_interference(self.lid,
    self.plug)`; round 2 revisions). A printed press bore (`hole.bore(..., fit="press")`) is never smaller than
    its shaft, so it needs no `allow` (M6a)."""
    source = caller_source()
    if allow is not None:
        allow = require(allow, "volume", "no_interference allow", source)
        if allow.value < 0:
            raise ModelError(f"no_interference allow is an overlap volume, 0mm³ or more, got {allow}",
                             code="bad-check-args", source=source)
    return NoInterference(
        check_part(a, "no_interference a", source, tool=True), check_part(b, "no_interference b", source, tool=True),
        allow, name=name, source=source
    )
```

  - after `HoleCheck`:

```python
@dataclass(frozen=True, eq=False)
class ScrewFits(Declaration):
    """`screw_fits(...)`'s declaration (M6a spec §4), measured on the placed assembly (`kernel.hole_checks`)."""

    screw: object = None
    length: Quantity | None = None
    through: object = None
    into: object = None

    def default_name(self) -> str:
        from aicad.hole.checks import size_name

        return f"screw_fits({size_name(self.screw)}x{self.length.value:g})"


def screw_fits(screw, length: Quantity, *, through, into, name: str | None = None) -> ScrewFits:
    """A screw of `length` (a socket head's under its head, ISO 4762; a flat head's overall, ISO 10642) through
    `through`, a `hole.clearance` `Holes` of one direct child, into `into`, a `hole.insert`, `hole.pilot` or
    `hole.tapped` `Holes` of another (M6a spec §4): each through hole is coaxial with its nearest into hole within
    0.2mm, in the assembly's pose; the screw engages at least the minimum (an insert's length less 1mm, a pilot's
    2·d, a tapped hole's 1·d) past the grip, read from the build; and it does not bottom out in a blind hole. A
    failure names the stock length that fits."""
    from aicad.catalog import Bolt
    from aicad.core.features import Holes

    source = caller_source()
    if not isinstance(screw, Bolt):
        raise ModelError(f"screw_fits: expected a screw like M3_FLAT, got {value_text(screw)}", code="bad-check-args",
                         source=source)
    length = require(length, "length", "screw_fits length", source)
    if not length.value > 0:
        raise ModelError(f"screw_fits length must be positive, got {length}", code="bad-check-args", source=source)
    for what, holes, purposes in (("through", through, ("clearance",)), ("into", into, ("insert", "pilot", "tapped"))):
        if not isinstance(holes, Holes) or holes.spec is None or holes.spec.purpose not in purposes:
            raise ModelError(f"screw_fits {what}= takes a Holes made from "
                             f"{' or '.join('hole.' + p for p in purposes)}, got {value_text(holes)}",
                             code="bad-check-args", source=source)
        item = holes.spec.item
        bolt = item.bolt if holes.spec.purpose == "insert" else item
        if bolt.d != screw.d:
            raise ModelError(f"screw_fits: the {what} hole is for {bolt.name}, not {screw.name}",
                             code="bad-check-args", source=source)
    return ScrewFits(screw, length, through, into, name=name, source=source)
```

    (`value_text` from `aicad.core.units`, `ModelError` already imported.) Export `screw_fits` from `aicad` (`aicad.checks` names, `__all__`). The module docstring's example gains `yield screw_fits(M3_FLAT, 8 * mm, through=self.lid.screws, into=self.case.inserts)`.

- [ ] **Step 6: The measuring**, appended to `src/aicad/kernel/hole_checks.py` (imports `gp_Vec`; `EncapsulationError`, `ModelError` from `aicad.core.graph`; `bearing_depth`, `fitting_length`, `min_engagement`, `size_name` from `aicad.hole.checks`):

```python
COAXIAL = 0.2  # mm: the most a screw's two holes may lie off one axis (M6a spec §4)
PARALLEL = math.cos(math.radians(1.0))


def _holder(node: Built, holes, what: str, decl) -> Built:
    """The direct child of `node` whose own feature `holes` is."""
    part = holes._owner
    child = node.children.get(part.name) if part is not None and part._owner is node.part else None
    if child is None:
        raise EncapsulationError(f"{decl.label}: the {what} hole {holes.path} is not a hole of a direct child of "
                                 f"{node.part.path}; name a child's Holes, as self.lid.screws", path=node.part.path,
                                 source=decl.source)
    return child


def _world(b: Built, a: HoleAxis) -> tuple[tuple, tuple]:
    """A hole's mouth and its unit direction into the material, as placed."""
    d = a.direction
    if b.placement is not None:
        v = gp_Vec(*d).Transformed(b.placement)
        d = (v.X(), v.Y(), v.Z())
    return b.to_world(a.point), d


def _off_axis(tp: tuple, td: tuple, ip: tuple) -> float:
    """How far the point `ip` lies off the line through `tp` along `td`."""
    v = tuple(i - t for i, t in zip(ip, tp))
    along = sum(x * y for x, y in zip(v, td))
    return math.sqrt(max(sum(x * x for x in v) - along * along, 0.0))


def _paired(through: list, into: list) -> list:
    """Each through hole with its nearest into hole, one to one (Decision 17)."""
    found = sorted((_off_axis(tp, td, ip), i, j) for i, (tp, td) in enumerate(through)
                   for j, (ip, _) in enumerate(into))
    taken_t, taken_i, pairs = set(), set(), {}
    for _, i, j in found:
        if i not in taken_t and j not in taken_i:
            taken_t.add(i), taken_i.add(j)
            pairs[i] = j
    return [(through[i], into[pairs[i]]) for i in range(len(through))]


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def measure_screw_fits(node: Built, decl, profile) -> Outcome:
    """`decl` (a `ScrewFits`) on `node`'s placed children: coaxial pairs, the engagement past the grip read from the
    build (Decision 16), the blind depth; the worst pair reported."""
    through, into = decl.through, decl.into
    t_built, i_built = _holder(node, through, "through", decl), _holder(node, into, "into", decl)
    if t_built is i_built:
        raise ModelError(f"{decl.label}: the through and into holes are both {t_built.part.path}'s: a screw joins "
                         "two parts", path=node.part.path, code="bad-check-args", source=decl.source)
    t_holes = [_world(t_built, a) for a in hole_axes(t_built, through)]
    i_holes = [_world(i_built, a) for a in hole_axes(i_built, into)]
    if len(t_holes) != len(i_holes):
        return Outcome(FAIL, f"{_count(len(t_holes), 'through hole')} ({through.path}) and "
                             f"{_count(len(i_holes), 'into hole')} ({into.path}): each screw needs one of each",
                       None, None, None)
    bear = bearing_depth(through.spec)
    lo_q, why = min_engagement(into.spec)
    lo, hi, length = lo_q.value, into.depth, decl.length.value
    size, kind = size_name(decl.screw), into.spec.purpose
    expected = f"{lo:g}mm to {hi:g}mm" if hi is not None else Bound(">=", lo_q)
    hole_text = f"the {hi:g}mm {kind} hole" if hi is not None else f"the {kind} hole"
    worst = None
    for (tp, td), (ip, idir) in _paired(t_holes, i_holes):
        if sum(x * y for x, y in zip(td, idir)) < PARALLEL:
            return Outcome(FAIL, f"{through.path} and {into.path} are not parallel at {_shown(ip)}: the screw "
                                 "cannot pass straight from one into the other", None, None, ip)
        off = _off_axis(tp, td, ip)
        if off > COAXIAL + 1e-9:
            return Outcome(FAIL, f"{through.path} and {into.path} are {off:.2f}mm off-axis at {_shown(ip)}, at most "
                                 f"{COAXIAL:g}mm: line the holes up", round(off, 6) * mm, Bound("<=", COAXIAL * mm),
                           ip)
        grip = sum((i - t) * d for i, t, d in zip(ip, tp, td)) - bear
        engaged = length - grip
        margin = min(engaged - lo, (hi - engaged) if hi is not None else math.inf)
        if worst is None or margin < worst[0]:
            worst = (margin, engaged, grip, off, ip)
    margin, engaged, grip, off, where = worst
    measured = round(engaged, 6) * mm
    if margin >= -1e-6:
        return Outcome(PASS, f"{size}x{length:g} engages {engaged:.1f}mm in {hole_text} (needs {lo:g}mm), coaxial "
                             f"within {off:.2f}mm", measured, expected, where)
    best = fitting_length(decl.screw, grip, lo, hi)
    if best is not None:
        fits = f"; {size}x{best:g} engages {best - grip:.1f}mm in {hole_text}"
    else:
        fits = f"; a length from {grip + lo:.1f}mm" + (f" to {grip + hi:.1f}mm" if hi is not None else "") + " fits"
    if engaged < lo - 1e-6:
        message = f"{size}x{length:g} engages only {engaged:.1f}mm < {lo:g}mm ({why}){fits}"
    else:
        message = f"{size}x{length:g} engages {engaged:.1f}mm, deeper than {hole_text}: it bottoms out{fits}"
    return Outcome(FAIL, message, measured, expected, where)


def _shown(p: tuple) -> str:
    return "(" + ", ".join(f"{round(c, 3):g}" for c in p) + ")mm"
```

- [ ] **Step 7: `measure`.** In `src/aicad/kernel/measure.py`:
  - import `ScrewFits`; in `_run_one`'s `try`, beside the `HoleCheck` branch:

```python
        if isinstance(decl, ScrewFits):
            from aicad.kernel.hole_checks import measure_screw_fits

            o = measure_screw_fits(node, decl, profile)
            return _result(node, decl, o.status, o.message, o.measured, o.expected, location=o.location)
```

  - `_no_interference`, after the loop (the `allow=None` path keeps today's messages and expected value exactly):

```python
    measured = _volume(total)
    if decl.allow is not None:  # M6a: a declared overlap
        expected = Bound("<=", decl.allow)
        pair = f"{a.part.path} and {b.part.path}"
        if total > decl.allow.value + _EPS:
            message = clashes[0] if len(pairs) == 1 else f"{'; '.join(clashes)} ({measured} in all)"
            return _result(node, decl, FAIL, f"{message}, over the allowed {decl.allow}", measured, expected,
                           location=where)
        message = (f"{pair} overlap by {measured}, within the allowed {decl.allow}" if clashes
                   else f"{pair} do not overlap (allowed {decl.allow})")
        return _result(node, decl, PASS, message, measured, expected,
                       location=where or (closest[1] if closest is not None else None))
    expected = Quantity(0.0, "volume")
    # ... the existing fail and pass returns, unchanged
```

  - The module docstring gains: "`no_interference(allow=)` (M6a) passes an overlap up to the declared volume; `screw_fits` (`ScrewFits`) reads the screw stack from the placed holes (`kernel.hole_checks`)."
- [ ] **Step 8: Run** `uv run pytest tests/holes/test_screw_fits.py tests/holes/test_interference.py tests/holes/test_checks.py tests/kernel/test_checks.py tests/test_measure.py tests/core/test_units.py -q`; expect PASS.
- [ ] **Step 9: Commit:**

```bash
git add src/aicad/checks.py src/aicad/hole/checks.py src/aicad/kernel/hole_checks.py src/aicad/kernel/measure.py \
  src/aicad/core/units.py src/aicad/__init__.py tests/holes/test_screw_fits.py tests/holes/test_interference.py
git commit -m "M6a Task 6: screw_fits (coaxial, engagement, bottoming, the stock length that fits) and no_interference(allow=) with mm3

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Per-piece print export (`export --each`) and `aicad test --root`

**Files:**
- Modify: `src/aicad/kernel/export.py` (module docstring, `export` at :113-126, `_export` at :129-173 split so `_export_each` shares its checks and tail), `src/aicad/actions.py` (`_export` at :344-347, `ACTIONS["export"]` at :656-658), `src/aicad/replies.py` (`export_text` at :557-570), `src/aicad/cli.py` (`cmd_export` at :349-356, `cmd_test` at :391-400, `_trace_call` at :221-222, the parser at :609-611 and :642-645), `src/aicad/mcp_server.py` (`export` at :537-550, `test` at :563-572), main spec §6 (the `export` and `test` rows at :978 and :985).
- Create: `tests/holes/test_export_each.py`.

**Interfaces:**
- *Consumes:* `_bodies`-style walking of `Built` (`kernel.render`), `part_node`, `_stl`, `_3mf`, `_step`, `_write`, `ExportBlocked`; `Built.local_body`, `Part.__dict__["_pattern"]` (`(PartPattern, i)` on an instance); `Profile.print_direction`.
- *Produces:*
  - `export(result, fmt, *, part=None, out_dir=None, profile=None, each=False) -> dict`; with `each`, the reply is `{"format", "each": true, "files": [{"path", "bytes", "format", "part", "count", "triangles"?}], "triangles"? (stl, 3mf), "warnings", "failed_checks", "note"?}`, each file at `<out_dir>/print/<part path>.<ext>` (`out_dir` default `<root>/out`).
  - `kernel.export.print_pose(shape, direction) -> TopoDS_Shape`: turned so `direction` is +z, lowest point on z = 0, footprint centred on the origin.
  - `kernel.export.pieces(node) -> list[tuple[str, int, Built]]`.
  - CLI `aicad export TARGET --format F --each [--part P] [--out DIR]`; `aicad test [DIR] [--root DIR]` (both, differing: exit 2). MCP `export(..., each=False)`, `test(dir=None, ..., root=None)`.

- [ ] **Step 1: Write the failing tests** in `tests/holes/test_export_each.py`:

```python
"""`aicad export --each` (M6a Task 7, spec §5, §9 criterion 4): one file per part with a body, each in its print
pose (print_direction up, its lowest point on z = 0, its footprint centred), a pattern of identical parts one file
with its count, tools and bodiless parts left out; and `aicad test --root`."""
import struct
from pathlib import Path

import pytest

from aicad import Assembly, Box, Cylinder, Holes, Part, Pose, build, joint, mm
from aicad.cli import main
from aicad.core.boolean import Tool
from aicad.kernel.export import export
from aicad.profile import Profile


def stl_points(path: Path) -> list[tuple[float, float, float]]:
    data = path.read_bytes()
    (n,) = struct.unpack_from("<I", data, 80)
    return [struct.unpack_from("<3f", data, 84 + 50 * i + 12 + 12 * k) for i in range(n) for k in range(3)]


def extent(points) -> tuple:
    return tuple(min(p[i] for p in points) for i in range(3)) + tuple(max(p[i] for p in points) for i in range(3))


class Case(Part):
    """A 40 x 30 x 15mm tub, floor on the bed, its rim the port."""

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 15 * mm)
        self.port("rim", self.body.top)


class Lid(Part):
    """A 40 x 30 x 2mm plate with a 3mm lip, modelled plate down: in the assembly it lies on the rim, upside down."""

    def build(self):
        self.plate = Box(40 * mm, 30 * mm, 2 * mm)
        self.lip = Box(30 * mm, 20 * mm, 3 * mm).on(self.plate.top)
        self.port("seat", self.plate.top)


class Post(Part):
    def build(self):
        self.body = Cylinder(2 * mm, 6 * mm)


class Cutter(Tool):
    def build(self):
        self.body = Box(5 * mm, 5 * mm, 5 * mm)


class Kit(Assembly):
    def build(self):
        self.case = Case()
        self.lid = Lid()
        joint(self.case.rim, self.lid.seat)
        self.posts = Post().at_each([Pose(30 * mm, 0 * mm), Pose(40 * mm, 0 * mm), Pose(50 * mm, 0 * mm)])
        self.cutter = Cutter().at(100 * mm, 0 * mm, 0 * mm)


def test_each_part_is_written_in_its_print_pose(tmp_path):
    out = export(build(Kit()), "stl", out_dir=tmp_path, each=True)
    assert out["each"] is True and "error" not in out, out
    files = {f["part"]: f for f in out["files"]}
    assert set(files) == {"kit.case", "kit.lid", "kit.posts"}  # the tool is left out
    assert files["kit.posts"]["count"] == 3 and files["kit.case"]["count"] == 1
    for name, f in files.items():
        assert f["path"] == str((tmp_path / "print" / f"{name}.stl").resolve()) and f["triangles"] > 0
    x0, y0, z0, x1, y1, z1 = extent(stl_points(tmp_path / "print" / "kit.lid.stl"))
    assert z0 == pytest.approx(0, abs=1e-5) and z1 == pytest.approx(5, abs=1e-5)  # plate on the bed, lip up
    assert (x0 + x1) / 2 == pytest.approx(0, abs=1e-5) and (y0 + y1) / 2 == pytest.approx(0, abs=1e-5)
    assert out["triangles"] == sum(f["triangles"] for f in out["files"])


def test_the_print_direction_turns_each_part(tmp_path):
    result = build(Kit(), Profile(print_direction=(0, 0, -1)))
    export(result, "stl", out_dir=tmp_path, each=True)
    x0, y0, z0, x1, y1, z1 = extent(stl_points(tmp_path / "print" / "kit.lid.stl"))
    assert (z0, z1) == (pytest.approx(0, abs=1e-5), pytest.approx(5, abs=1e-5))
    # printed lip down: the lip, 30 x 20mm, is now the bottom layer
    bottom = [p for p in stl_points(tmp_path / "print" / "kit.lid.stl") if abs(p[2]) < 1e-5]
    assert max(abs(p[0]) for p in bottom) == pytest.approx(15, abs=1e-5)


def test_part_and_each_export_that_subtree(tmp_path):
    out = export(build(Kit()), "3mf", part="kit.lid", out_dir=tmp_path, each=True)
    assert [f["part"] for f in out["files"]] == ["kit.lid"] and out["files"][0]["path"].endswith("print/kit.lid.3mf")


def test_step_each_writes_one_file_per_part(tmp_path):
    out = export(build(Kit()), "step", out_dir=tmp_path, each=True)
    assert sorted(f["part"] for f in out["files"]) == ["kit.case", "kit.lid", "kit.posts"] and "triangles" not in out


PROJECT = '''from aicad import Assembly, Box, Part, joint, mm


class Case(Part):
    def build(self):
        self.body = Box(40 * mm, 30 * mm, 15 * mm)
        self.port("rim", self.body.top)


class Lid(Part):
    def build(self):
        self.plate = Box(40 * mm, 30 * mm, 2 * mm)
        self.port("seat", self.plate.top)


class Kit(Assembly):
    def build(self):
        self.case = Case()
        self.lid = Lid()
        joint(self.case.rim, self.lid.seat)


__main_part__ = Kit
'''


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "kit"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (root / "parts" / "kit.py").write_text(PROJECT)
    monkeypatch.chdir(tmp_path)
    return root


def test_the_cli_lists_each_file_with_its_part(project, capsys):
    assert main(["export", "parts/kit.py", "--root", str(project), "--format", "stl", "--each"]) == 0
    lines = capsys.readouterr().out.splitlines()
    [lid] = [line for line in lines if line.startswith("wrote ") and "print/kit.lid.stl" in line]
    assert lid.split("  ")[2] == "kit.lid" and lid.endswith("triangles"), lid


def test_test_takes_root_as_its_dir_does(project, capsys):
    assert main(["test", "--root", str(project)]) == 0
    by_root = capsys.readouterr().out.splitlines()
    assert main(["test", str(project)]) == 0
    by_dir = capsys.readouterr().out.splitlines()
    assert by_root[0].startswith("parts/kit.py  ok") and by_root[-1] == by_dir[-1] == "ok — 1 part passed"


def test_test_refuses_two_different_projects(project, tmp_path, capsys):
    assert main(["test", str(project), "--root", str(tmp_path)]) == 2
    assert "give the project as DIR or --root, not both" in capsys.readouterr().err
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/holes/test_export_each.py -q` (`export() got an unexpected keyword argument 'each'`).

- [ ] **Step 3: The kernel**, `src/aicad/kernel/export.py`. Imports gain `math`, `SimpleNamespace` (`types`), `Bnd_Box` (`OCP.Bnd`), `BRepBndLib` (`OCP.BRepBndLib`), `BRepBuilderAPI_Transform` (`OCP.BRepBuilderAPI`), `gp_Ax1, gp_Dir, gp_Pnt, gp_Quaternion, gp_Trsf, gp_Vec` (`OCP.gp`), `volume` (`aicad.kernel.faces`). Split `_export` into a checking head and a tail both paths share, then add the `each` path:

```python
def export(result, fmt: str, *, part=None, out_dir=None, profile: Profile | None = None, each: bool = False) -> dict:
    """Write `result`'s solids (a `BuildResult`) as `fmt`; see the module docstring. `profile` sets the mesh
    tolerance (default: the build's). With `each` (M6a), one file per part with a body, in its print pose. Never
    raises for a user mistake."""
    try:
        out = _export_each(result, fmt, part, out_dir, profile) if each else _export(result, fmt, part, out_dir,
                                                                                     profile)
    except AicadError as err:
        # ... unchanged


def _prepared(result, fmt, part, out_dir, profile):
    """`(format, node, profile, out_dir)` after the refusals both paths share: an unknown format, a build with
    errors or no geometry, a Tool."""
    name = fmt.lower() if isinstance(fmt, str) else fmt
    if name not in FORMATS:
        raise AicadError(f"unknown export format {fmt!r}; use one of {', '.join(FORMATS)}", code=BAD_ARGS_CODE)
    errors = [d for d in result.diagnostics if d.level == ERROR and d.suppressed_reason is None]
    if errors:
        raise ExportBlocked(errors)
    if result.built is None:
        raise AicadError("nothing to export: the build made no geometry", code="needs-body")
    node = result.built if part is None else part_node(result.built, part)
    if node.part.kind == "tool":
        raise AicadError(f"{node.part.path}: nothing to export: it is a Tool, which only cuts and carries no "
                         "material; export the part it cuts", code="needs-body")
    profile = profile or getattr(result, "profile", None) or Profile()
    if out_dir is None:
        root = Path(result.root) if getattr(result, "root", None) is not None else find_root(Path.cwd())
        out_dir = root / "out"
    return name, node, profile, Path(out_dir).resolve()


def _tail(result, out: dict) -> dict:
    """The warnings, failed checks and their note, which never block an export."""
    out["warnings"] = sum(1 for d in result.diagnostics if d.level == WARNING and d.suppressed_reason is None)
    failed = [f"{c.path}.{c.name}" for c in result.checks if not c.passed]
    out["failed_checks"] = failed
    if failed:
        n = len(failed)
        out["note"] = (f"exported with {n} failed check{'s' if n != 1 else ''} ({', '.join(failed)}): "
                       "failed checks do not block export")
    return out


def _write_format(name: str, bodies, profile: Profile, path_name: str) -> tuple[bytes, int | None]:
    if name == "stl":
        return _stl(bodies, profile)
    if name == "3mf":
        return _3mf(bodies, profile)
    return _step(bodies, path_name), None
```

  `_export` becomes `name, node, profile, out_dir = _prepared(...)`, its own `_bodies(node)` / `needs-body` check, `path = out_dir / f"{node.part.path}.{name}"`, `data, triangles = _write_format(name, bodies, profile, node.part.path)` inside the existing `Standard_Failure` guard, `_write`, the `files`/`triangles` keys as before, then `return _tail(result, out)` (its reply byte for byte as before). Then:

```python
PRINT_DIR = "print"  # `--each` writes under <out>/print/ (M6a spec §5)


def print_pose(shape, direction):
    """`shape` (a part's body as modelled) turned so `direction` (the profile's print direction, in the part's own
    axes, as the print lints judge) is +z, then moved so its lowest point is on z = 0 and its footprint is centred
    on the origin (M6a spec §5). A copy: the build's shape is never moved."""
    n = math.sqrt(sum(float(c) ** 2 for c in direction))
    d = tuple(float(c) / n for c in direction)
    turn = gp_Trsf()
    if d[2] < -1 + 1e-12:  # straight down: half a turn about x
        turn.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(1, 0, 0)), math.pi)
    elif d[2] < 1 - 1e-12:
        turn.SetRotation(gp_Quaternion(gp_Vec(*d), gp_Vec(0, 0, 1)))
    turned = BRepBuilderAPI_Transform(shape, turn, True).Shape()
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(turned, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(-(lo.X() + hi.X()) / 2, -(lo.Y() + hi.Y()) / 2, -lo.Z()))
    return BRepBuilderAPI_Transform(turned, move, True).Shape()


def _with_bodies(node):
    """Every node in `node`'s subtree with a body of its own, in tree order; a Tool's subtree left out."""
    if node.part.kind == "tool":
        return
    if node.local_body is not None:
        yield node
    for child in node.children.values():
        yield from _with_bodies(child)


def _same_body(a, b) -> bool:
    """Whether two pattern instances' bodies are alike: equal volume and equal box sizes, to 1e-6mm."""
    va, vb = volume(a.local_body.shape), volume(b.local_body.shape)
    if abs(va - vb) > 1e-6 * max(1.0, abs(va)):
        return False
    sizes = []
    for n in (a, b):
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(n.local_body.shape, box, False, False)
        lo, hi = box.CornerMin(), box.CornerMax()
        sizes.append((hi.X() - lo.X(), hi.Y() - lo.Y(), hi.Z() - lo.Z()))
    return all(abs(x - y) <= 1e-6 for x, y in zip(*sizes))


def pieces(node) -> list[tuple[str, int, object]]:
    """`(path, count, node)` of each part with a body in `node`'s subtree (M6a spec §5): a part pattern's alike
    instances are one piece named by the pattern (`case.posts`), counted; an instance unlike the first is its own."""
    out, firsts = [], {}
    for b in _with_bodies(node):
        made = b.part.__dict__.get("_pattern")
        if made is None:
            out.append([b.part.path, 1, b])
            continue
        pattern = made[0]
        first = firsts.get(id(pattern))
        if first is None:
            firsts[id(pattern)] = entry = [pattern.path, 1, b]
            out.append(entry)
        elif _same_body(first[2], b):
            first[1] += 1
        else:
            out.append([b.part.path, 1, b])
    return [tuple(e) for e in out]


def _export_each(result, fmt, part, out_dir, profile) -> dict:
    """`export(..., each=True)`: a file per piece (`pieces`), its body in its print pose (`print_pose`), at
    `<out_dir>/print/<path>.<ext>`."""
    name, node, profile, out_dir = _prepared(result, fmt, part, out_dir, profile)
    found = pieces(node)
    if not found:
        raise AicadError(f"{node.part.path}: nothing to export: no part in it has a body", code="needs-body")
    files, total = [], 0
    for path, count, built in found:
        posed = print_pose(built.local_body.shape, profile.print_direction)
        bodies = [(SimpleNamespace(part=SimpleNamespace(path=path)), SimpleNamespace(shape=posed))]
        try:
            data, triangles = _write_format(name, bodies, profile, path)
        except Standard_Failure as err:
            raise ExportFailed(f"{path}: the kernel failed to write {name} ({err})") from None
        target = out_dir / PRINT_DIR / f"{path}.{name}"
        _write(target, data)
        entry = {"path": str(target), "bytes": len(data), "format": name, "part": path, "count": count}
        if triangles is not None:
            entry["triangles"] = triangles
            total += triangles
        files.append(entry)
    out: dict = {"format": name, "each": True, "files": files}
    if name != "step":
        out["triangles"] = total
    return _tail(result, out)
```

  The module docstring gains a paragraph: "With `each` (M6a spec §5) every part with a body in the subtree is its own file, `<out_dir>/print/<part path>.<ext>`, in its print pose (`print_pose`: the part's own body, as the print lints judge it, turned so `print_direction` is +z, its lowest point on z = 0, its footprint centred on the origin); a part pattern whose instances are alike is one file, and its reply entry says how many (`count`). Tools and bodiless parts are not written. The reply gains `"each": true` and each file's `part`, `count` and (stl, 3mf) `triangles`."

- [ ] **Step 4: The surfaces.**
  - `src/aicad/actions.py`: `_export` passes `each=params["each"]`; `ACTIONS["export"]` gains `"each": BOOL`.
  - `src/aicad/replies.py` `export_text`:

```python
def export_text(out: dict) -> list[str]:
    if out.get("each"):  # M6a: a line per part, with its count and triangles
        lines = [f"wrote {f['path']}  {f['bytes']} bytes  {f['part']}" + (f" ×{f['count']}" if f["count"] > 1 else "")
                 + (f"  {f['triangles']} triangles" if "triangles" in f else "") for f in out["files"]]
    else:
        lines = [f"wrote {f['path']}  {f['bytes']} bytes" for f in out["files"]]
    # ... the notes, unchanged
```

  - `src/aicad/cli.py`: the export parser gains `cmd.add_argument("--each", action="store_true", help="one file per part with a body, each in its print pose (print_direction up, its lowest point on z = 0, centred), under <out>/print/; alike pattern instances are one file")`; `cmd_export` passes `each=args.each`. The test parser gains `cmd.add_argument("--root", help="the project root, as DIR (either one)")`, and:

```python
def cmd_test(args) -> int:
    if args.dir is not None and args.root is not None and Path(args.dir).resolve() != Path(args.root).resolve():
        print("aicad test: give the project as DIR or --root, not both", file=sys.stderr)
        return 2
    directory = test_dir(args.root if args.root is not None else args.dir)
    # ... unchanged
```

    and `_trace_call` reads `test_dir(args.root if args.root is not None else args.dir)`.
  - `src/aicad/mcp_server.py`: `export` gains `each: Annotated[bool, Field(description="one file per part with a body, each in its print pose, under <root>/out/print/; alike pattern instances are one file")] = False`, passed as `each=each` to `_params`; its docstring gains "`each`: per-piece print files". `test` gains `root: Root = None`; when both `dir` and `root` are given and differ it returns `self._refused("give the project as dir or root, not both")`; otherwise `test_dir(root if root is not None else dir)`.
  - Main spec §6: the export row reads `` | `aicad export TARGET --format stl\|3mf\|step` | `--part`, `--out DIR`, `--each` | `wrote /abs/out/enclosure.stl  27484 bytes`, then triangles, warnings, failed checks; with `--each` (M6a) a file per part with a body in its print pose, `<out>/print/<part path>.<ext>`, each line naming its part, count and triangles | `` and the test row's options read `` `--determinism`, `--root DIR` (the same as DIR; M6a) ``.
- [ ] **Step 5: Run** `uv run pytest tests/holes/test_export_each.py tests/kernel/test_export.py tests/test_cli.py tests/test_mcp.py tests/test_worker_actions.py -q`; expect PASS.
- [ ] **Step 6: Commit:**

```bash
git add src/aicad/kernel/export.py src/aicad/actions.py src/aicad/replies.py src/aicad/cli.py src/aicad/mcp_server.py \
  docs/superpowers/specs/2026-09-26-aicad-design.md tests/holes/test_export_each.py
git commit -m "M6a Task 7: export --each writes each part in its print pose under out/print/; aicad test --root

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 8: Discovery: `aicad help holes`, `aicad://reference/holes` and the `holes-available` hint

**Files:**
- Create: `src/aicad/hole/help.py`, `tests/holes/test_discovery.py`.
- Modify: `src/aicad/hole/__init__.py` (export `holes_text`), `src/aicad/cli.py` (`cmd_help` at :448-458, the help parser at :648-650), `src/aicad/mcp_server.py` (`HOLES_URI` beside `GEARS_URI` at :677, the resource beside the gears one at :799-801, a line in `INSTRUCTIONS` after the gears line at :141, the module docstring's resources sentence at :55-59), `src/aicad/_build.py` (`_hole_hints`, called from `_with_guides` at :298-300), `src/aicad/diagnostics.py` (`holes-available` in `ADVISORY` and its comment), main spec §4.2 (the advisory list, after `gears-available`) and §6 (the commands table after `aicad help gears`, the MCP resources sentence at :926).

**Interfaces:**
- *Consumes:* Tasks 1–7's names (the text documents them); `clearance_table`, `ITEMS`, `import_name` (`aicad.catalog`); `_source_files`-style reading of the user's files (`_build.py`).
- *Produces:* `aicad.hole.holes_text() -> str` (no trailing newline); CLI `aicad help holes`; MCP resource `aicad://reference/holes` (`text/plain`, `HOLES_URI`); the info diagnostic `holes-available`, at the `Holes(...)` line, path the part's, message `"Holes(3.7mm): hole.clearance(M3) knows the screw, the process and its checks (aicad help holes, aicad://reference/holes)"`.

- [ ] **Step 1: Write the failing tests** in `tests/holes/test_discovery.py`:

```python
"""Finding the hole vocabulary (M6a Task 8, spec §6): aicad help holes and its MCP resource, equal; the
holes-available hint on a bare diameter that is a named catalog screw's clearance or an insert's hole, and on
nothing else (Decision 22)."""
import pytest

from aicad import build_file, hole
from aicad.cli import main


def test_help_holes_is_the_text_the_mcp_resource_serves(capsys):
    assert main(["help", "holes"], supervise=False) == 0
    assert capsys.readouterr().out.rstrip("\n") == hole.holes_text()
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import HOLES_URI, INSTRUCTIONS, create_server

    assert HOLES_URI == "aicad://reference/holes" and HOLES_URI in INSTRUCTIONS
    [content] = list(anyio.run(create_server().read_resource, HOLES_URI))
    assert content.content == hole.holes_text()


def test_help_holes_covers_the_vocabulary_the_process_the_checks_and_an_example():
    text = hole.holes_text()
    for words in ("hole.clearance(screw", "hole.tapped(screw)", "hole.pilot(screw, kind)", "hole.insert(insert)",
                  "hole.bore(shaft", "hole.panel(part)", "[fits] hole", "teardrop", "insert wall", "pilot wall",
                  "under seat", "panel", "screw_fits", "allow=", "export --each", "explain()", "bad-hole",
                  "unknown-hardware", "M3_FLAT", "D_SHAFT_6", "PANEL_M8"):
        assert words in text, words


def _project(tmp_path, body: str):
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "p.py").write_text(
        "from aicad import M3, M3_HEATSET, Box, Holes, Part, clearance, hole, insert_hole, mm\n\n\n"
        "class Plate(Part):\n    def build(self):\n        self.body = Box(30 * mm, 30 * mm, 10 * mm)\n" + body)
    return build_file("parts/p.py", root=tmp_path)


def hints(result) -> list:
    return [d for d in result.diagnostics if d.code == "holes-available"]


def test_a_bare_clearance_with_the_old_allowance_gets_the_hint(tmp_path):
    [hint] = hints(_project(tmp_path, "        self.h = Holes(3.7 * mm).through(self.body.top)\n"))
    assert hint.level == "info" and hint.source.endswith("p.py:7") and hint.path == "plate"
    assert hint.message == ("Holes(3.7mm): hole.clearance(M3) knows the screw, the process and its checks (aicad "
                            "help holes, aicad://reference/holes)")


def test_a_bare_close_fit_and_an_insert_hole_get_it(tmp_path):
    [hint] = hints(_project(tmp_path, "        self.h = Holes(3.2 * mm).through(self.body.top)\n"))
    assert "hole.clearance(M3, 'close')" in hint.message
    (tmp_path / "b").mkdir()
    [hint] = hints(_project(tmp_path / "b", "        self.h = Holes(4.0 * mm, 6.7 * mm).through(self.body.top)\n"))
    assert "hole.insert(M3_HEATSET)" in hint.message


@pytest.mark.parametrize("body", [
    "        self.h = Holes(clearance(M3)).through(self.body.top)\n",  # computed, not bare
    "        self.h = Holes(*insert_hole(M3_HEATSET)).through(self.body.top)\n",
    "        self.h = Holes(hole.clearance(M3)).through(self.body.top)\n",
    "        self.h = Holes(5 * mm).through(self.body.top)\n",  # no catalog size
])
def test_no_hint_otherwise(tmp_path, body):
    assert hints(_project(tmp_path, body)) == []


def test_a_size_whose_screw_the_file_never_names_gets_no_hint(tmp_path):
    (tmp_path / "project.toml").write_text("")
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "p.py").write_text(
        "from aicad import Box, Holes, Part, mm\n\n\nclass Plate(Part):\n    def build(self):\n"
        "        self.body = Box(30 * mm, 30 * mm, 10 * mm)\n        self.h = Holes(5.5 * mm).through(self.body.top)\n")
    assert hints(build_file("parts/p.py", root=tmp_path)) == []  # M5's normal clearance, but no M5 in the file
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/holes/test_discovery.py -q` (`module 'aicad.hole' has no attribute 'holes_text'`).

- [ ] **Step 3: The reference text**, `src/aicad/hole/help.py`:

```python
"""`aicad help holes` (M6a spec §6): the hole vocabulary's reference, the text the CLI prints and the MCP resource
`aicad://reference/holes` serves. Pure Python: never imports OCP or `aicad.kernel`."""

_LINES = (
    "aicad holes: name the screw, insert, shaft or panel part and what the hole is for; aicad resolves every number "
    "(from aicad import hole)",
    "",
    "The vocabulary (each a HoleSpec; Holes(spec, at=...).through(face) cuts it)",
    "  hole.clearance(screw, fit=\"normal\", seat=None, recess=0.2*mm)  a screw passes: ISO 273 (fits close|fine|H12, "
    "normal|medium|free|H13, loose|coarse|H14)",
    "    seat=\"counterbore\": a socket head (M3), DIN 974-1 (M3 6.0mm), head height + recess deep",
    "    seat=\"countersink\": a flat head (M3_FLAT, M4_FLAT, M5_FLAT, M6_FLAT: ISO 10642, 90deg), its own cone, the "
    "mouth widened so the head sits recess below the surface",
    "  hole.tapped(screw)  a machined part's thread: the tap drill d - P (M3 2.5mm), the thread (M3x0.5) as "
    "metadata; refused on FDM",
    "  hole.pilot(screw, kind)  a screw makes its own thread in a print: kind=\"forming\" 0.8·d (EJOT), "
    "kind=\"machine\" the tap drill + 0.1mm",
    "  hole.insert(insert)  a heat-set insert (M3_HEATSET): its hole, blind, its length + 1mm",
    "  hole.bore(shaft, fit=\"snug\")  a Shaft (D_SHAFT_6, SHAFT_1_4), a Bearing's OD or a diameter; fit press, snug "
    "or slide",
    "  hole.panel(part)  a panel-mount part's hole (PANEL_M8 with its anti-rotation flat, PANEL_M12, JACK_712A)",
    "  spec.explain() prints each number's derivation and sources: hole.clearance(M3_FLAT, "
    "seat=\"countersink\").explain()",
    "  your own hardware: Bolt(..., head=\"flat\", head_angle=90*deg, pitch=0.5*mm), Insert(..., min_wall=1.6*mm), "
    "Shaft(...), PanelPart(...) (aicad catalog)",
    "",
    "The process is applied once, per part (its process, else an ancestor's, else [project] process)",
    "  fdm: every circle, D and countersink mouth + [fits] hole (0.2mm; 0mm when the slicer compensates holes); "
    "pilots as printed; bores + their fit (press 0.1, snug 0.25, slide 0.4mm): never smaller than the shaft",
    "    a plain round bore across a horizontal axis is a teardrop, its sides at max_overhang, its point clipped at "
    "1.2·r (Holes(..., teardrop=False) keeps it round); seats and D-bores never are",
    "  none, cnc, sls: the nominal sizes (a board's M3 holes: 3.4mm normal, 3.2mm close); a machined bore names "
    "H7",
    "  M3 normal 3.6 printed / 3.4 drilled; M3_FLAT mouth 7.32 / 7.12; M3 counterbore 6.2 x 3.2 / 6.0 x 3.2; "
    "M3_HEATSET 4.2 x 6.7 / 4.0 x 6.7; D_SHAFT_6 snug 6.25, flat 4.75 / 6.0, 4.5",
    "  depth: an insert's blind; everything else through; depth= is the whole hole's, seat included; faces wall, "
    "bottom, start and seat",
    "  Holes(3.4*mm) is today's hole: no allowance, no teardrop",
    "",
    "Checks (automatic, named after the feature: case.inserts: insert wall)",
    "  insert wall  material round an insert's hole >= the insert's min_wall (Ruthex: M3 1.6mm)",
    "  pilot wall  material round a pilot >= 0.5·d",
    "  under seat  material under a counterbore or countersink >= the profile's min_wall",
    "  panel  the wall at a panel part's hole within its panel_min to panel_max",
    "  yield screw_fits(M3_FLAT, 8*mm, through=self.lid.screws, into=self.case.inserts)  coaxial within 0.2mm, "
    "engages at least the insert's length - 1mm (a pilot 2·d, a tapped hole 1·d), does not bottom out; a failure "
    "names the stock length that fits",
    "  yield no_interference(a, b, allow=8*mm3)  an intended (machined) overlap up to a volume; a printed press bore "
    "needs none",
    "",
    "Refusals: unknown-hardware (an unknown fit, a size with no table: the inch counterbores, a bolt with no pitch); "
    "bad-hole (a seat that does not match the head, hole.tapped on FDM, recess < 0, a pilot kind or bore fit "
    "aicad has none of, depth= no deeper than the seat)",
    "",
    "An enclosure (examples/enclosure)",
    "  self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.bosses.top)",
    "  self.screws = Holes(hole.clearance(M3_FLAT, seat=\"countersink\"), at=corners).through(self.plate.bottom)",
    "  self.mounting = Holes(hole.clearance(M3, \"close\"), at=pattern).through(self.board.top)  # a board: process "
    "none",
    "  self.bore = Holes(hole.bore(D_SHAFT_6, fit=\"press\"), 10*mm).through(self.body.bottom)  # a knob",
    "  self.jack = Holes(hole.panel(PANEL_M12)).through(self.body.back)  # a teardrop in an upright FDM wall",
    "  print files, each part in its print pose: aicad export parts/enclosure.py --format stl --each "
    "(out/print/<part>.stl)",
)


def holes_text() -> str:
    """The text of `aicad help holes` and of `aicad://reference/holes` (no trailing newline): the vocabulary, the
    process rule, the checks, the refusals and a worked enclosure."""
    return "\n".join(_LINES)
```

  `src/aicad/hole/__init__.py` exports `holes_text` (`from aicad.hole.help import holes_text`, and in `__all__`).

- [ ] **Step 4: CLI and MCP.**
  - `cmd_help`: `from aicad.hole import holes_text`; `texts` gains `"holes": holes_text`. The help parser's description gains `; 'holes' the hole vocabulary: specs, the process rule, checks and refusals`, and `choices=("features", "frames", "lints", "gears", "holes")`.
  - `mcp_server.py`: `HOLES_URI = "aicad://reference/holes"  # aicad help holes (M6a)`; in `create_server`, after the gears resource: `server.resource(HOLES_URI, name="holes", mime_type="text/plain", description="the hole vocabulary (aicad.hole): the specs, the process rule, the checks and refusals (the text of aicad help holes)")(holes_text)`; `INSTRUCTIONS` gains, after the gears line: `For a screw, insert, shaft or panel-part hole, aicad://reference/holes is the vocabulary: hole.clearance(M3) and the rest.`; the docstring's resources sentence names `aicad://reference/holes` (`aicad help holes`, M6a).

- [ ] **Step 5: The hint**, in `src/aicad/_build.py` (after the gears hint; `ast` is already imported):

```python
# --- the holes-available hint (M6a Task 8) -------------------------------------------------------------------------

_UNITS = {"mm": 1.0, "cm": 10.0, "inch": 25.4}


def _bare_number(node) -> bool:
    """Whether an expression is a number literal, or one times a unit name (`3.7 * mm`, `mm * 3.7`): what a
    diameter typed by hand looks like."""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, (int, float)) and not isinstance(node.value, bool)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        sides = (node.left, node.right)
        return any(isinstance(s, ast.Constant) and isinstance(s.value, (int, float)) for s in sides) and any(
            isinstance(s, (ast.Name, ast.Attribute)) and getattr(s, "id", getattr(s, "attr", None)) in _UNITS
            for s in sides)
    return False


def _bare_diameter(source: str) -> bool:
    """Whether the `Holes(...)` call at `source` (`file:LINE`) takes a bare diameter as its first argument."""
    file, _, line = source.rpartition(":")
    try:
        tree = ast.parse(Path(file).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and node.lineno == int(line) and node.args and getattr(
                node.func, "id", getattr(node.func, "attr", None)) == "Holes":
            return _bare_number(node.args[0])
    return False


def _named(file: str, item) -> bool:
    """Whether the user's `file` names the catalog `item` as a whole word (its name or import name)."""
    from aicad.catalog import import_name

    try:
        text = Path(file).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    names = {item.name, import_name(item) or item.name}
    return any(re.search(rf"(?<![\w.]){re.escape(n)}(?![\w])", text) for n in names)


def _hole_calls(d: float, file: str, profile) -> list[str]:
    """The spec constructors whose number a bare diameter `d` (mm) is: a named catalog screw's ISO 273 clearance,
    any fit, with or without the profile's `[fits] clearance`, or a named insert's `hole_d`."""
    from aicad.catalog import Bolt, Insert, clearance_table, import_name
    from aicad.catalog.data import ITEMS

    extra = profile.fits["clearance"].value if profile is not None else 0.3
    calls = []
    for item in ITEMS:
        if isinstance(item, Bolt) and item.head == "socket" and _named(file, item):
            for fit, size in (clearance_table(item) or {}).items():
                if any(abs(d - (size.value + a)) <= 1e-6 for a in (0.0, extra)):
                    name = import_name(item) or item.name
                    calls.append(f"hole.clearance({name})" if fit == "normal" else f"hole.clearance({name}, {fit!r})")
        elif isinstance(item, Insert) and _named(file, item) and abs(d - item.hole_d.value) <= 1e-6:
            calls.append(f"hole.insert({import_name(item) or item.name})")
    return calls


def _hole_hints(part: Part, profile) -> list[Diagnostic]:
    """The `holes-available` hint (M6a spec §6, Decision 22): an info at each `Holes(...)` line of the recorded
    tree that takes a bare diameter equal to a clearance or insert hole of hardware its file names, naming the
    spec constructors that know the screw, the process and the checks. Never breaks a build."""
    from aicad.core.features import Holes

    out, seen = [], set()
    try:
        for node in _recorded_parts(part):
            for feature in node.__dict__.get("_features", ()):
                source = getattr(feature, "_source", None)
                if not isinstance(feature, Holes) or feature.spec is not None or not source or source in seen:
                    continue
                seen.add(source)
                file = source.rpartition(":")[0]
                if _kind(file) != "user" or not _bare_diameter(source):
                    continue
                d = 2 * feature.r
                calls = _hole_calls(d, file, profile)
                if calls:
                    out.append(Diagnostic(INFO, "holes-available", node.path,
                                          f"Holes({d:g}mm): {' or '.join(calls)} knows the screw, the process and its "
                                          "checks (aicad help holes, aicad://reference/holes)", source=source))
    except Exception:  # builtin-ok: the hint is advice, never a fault of the build
        return []
    return out


def _recorded_parts(part: Part):
    """`part` and every recorded part below it, parents first."""
    yield part
    for child in part.__dict__.get("_children", {}).values():
        yield from _recorded_parts(child)
```

  `_with_guides` calls it beside the gears hint: `result.diagnostics += _hole_hints(part, result.profile)`. (`_kind`, `re`, `Path`, `INFO`, `Diagnostic` are already imported by `_build.py`; add whichever is not.)
  - `src/aicad/diagnostics.py`: `ADVISORY` gains `"holes-available"`, and the comment above it: "and the info `holes-available` (a `Holes(...)` takes a bare diameter that is the clearance of a catalog screw, with or without `[fits] clearance`, or an insert's hole, of hardware its file names: it names the `aicad.hole` constructor; `aicad._build`, M6a)".
  - Main spec §4.2, after `gears-available`: `` - `holes-available` (info): a `Holes(...)` takes a bare diameter (a number literal times a unit) equal to an ISO 273 clearance, with or without `[fits] clearance`, of a catalog screw its file names, or to such an insert's hole: it names the spec constructor (`hole.clearance(M3)`, `hole.insert(M3_HEATSET)`) and `aicad help holes` *(M6a)* ``. §6's commands table gains, after the gears row: `` | `aicad help holes` | | the hole vocabulary's reference (`aicad.hole.holes_text()`): the specs, the process rule, the checks and refusals, an enclosure; the MCP resource `aicad://reference/holes` (`text/plain`) serves the same text (M6a) | ``; the MCP resources sentence at :926 adds "and, from M6a, `aicad://reference/holes` (`aicad help holes`)".
- [ ] **Step 6: Run** `uv run pytest tests/holes/test_discovery.py tests/mech/test_discovery.py tests/test_meta.py tests/test_mcp_skills.py tests/test_mcp_guides.py tests/cards/test_card_cli.py tests/test_reference.py -q`; then, since the hint can reach builds that existing tests pin, `uv run pytest tests/test_m2a_examples.py tests/test_examples.py tests/test_m2c_examples.py tests/test_guides.py tests/test_m2d_friction.py tests/test_skills.py tests/cards/test_vesa.py tests/kernel/test_m2d_post_loop_lints.py tests/test_m2d_lint_criterion.py -q`; expect PASS. If one of them now sees a `holes-available` it does not expect, narrow the hint (never the test).
- [ ] **Step 7: Commit:**

```bash
git add src/aicad/hole/ src/aicad/cli.py src/aicad/mcp_server.py src/aicad/_build.py src/aicad/diagnostics.py \
  docs/superpowers/specs/2026-09-26-aicad-design.md tests/holes/test_discovery.py
git commit -m "M6a Task 8: aicad help holes and aicad://reference/holes, and the holes-available hint on a bare catalog diameter

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 9: The skills, the guide, `examples/enclosure` and the README use the vocabulary

**Files:**
- Modify: `src/aicad/skills/fitting-parts/SKILL.md` (Check items at :16, :20, :21; the "Decide first" table at :26-33; Steps 3 and 6), `src/aicad/skills/fitting-parts/resources/numbers.md` (rows at :13-15 and the printed press fit row), `src/aicad/skills/fitting-parts/resources/decisions.md` (the Screws and bolts bullets at :9-26 and the `[fits]` bullet), `src/aicad/skills/designing-for-fdm/SKILL.md` (the round-tops table row at :36, the Shafts bullet at :90), `src/aicad/skills/housing-electronics/SKILL.md` (Steps 1 and 2 at :42-53), `src/aicad/skills/housing-electronics/example/parts/sensor_box.py:62`, `src/aicad/skills/machining-parts/SKILL.md` (the heads Check item at :23, the table rows at :37-39, Step 4 at :64-67), `src/aicad/skills/working-to-a-standard/SKILL.md` (table rows at :55 and :58), `src/aicad/guides/fdm-enclosures.md` (Joinery and fasteners at :40-58, the rules at :77-82, the enclosure and holder blocks at :160-330), `examples/enclosure/parts/enclosure.py`, `examples/enclosure/parts/pcb.py`, `README.md` (a "## Holes" section after "## Gears"; the enclosure's line under "## The examples").
- Create: `tests/holes/test_example.py`.

**Interfaces:**
- *Consumes:* every name of Tasks 1–8. Each `SKILL.md` stays within 130 lines (`tests/test_skills.py`) and keeps its Check ids; every number in a `numbers.md` row stays cited or "typical"; every README and guide block builds clean (`tests/test_m2c_examples.py`); `examples/enclosure` keeps none of the lengths `tests/test_m2d_rerun.py` forbids (84, 45, 76, 37, 14mm) and keeps "fdm-enclosures" in both docstrings.
- *Produces:* nothing new in code; `examples/enclosure` as Decision 25 describes.

- [ ] **Step 1: Write the failing example test** in `tests/holes/test_example.py`:

```python
"""examples/enclosure takes the hole vocabulary (M6a Task 9, spec §6, §9 criteria 3 and 4): countersunk M3_FLAT lid
screws into heat-set inserts, a press-fit knob on a D_SHAFT_6, the screw stack checked, every check passing, and
each printed piece exported on its bed face."""
import shutil
import struct
from pathlib import Path

import pytest

from aicad import build_file
from aicad.kernel.export import export

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "enclosure"


def stl_points(path: Path) -> list:
    data = path.read_bytes()
    (n,) = struct.unpack_from("<I", data, 80)
    return [struct.unpack_from("<3f", data, 84 + 50 * i + 12 + 12 * k) for i in range(n) for k in range(3)]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = Path(shutil.copytree(EXAMPLE, tmp_path_factory.mktemp("example") / "enclosure",
                                ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__")))
    result = build_file("parts/enclosure.py", root=root)
    assert result.ok, str(result)
    return result


def test_the_enclosure_names_its_hardware_not_its_numbers():
    text = (EXAMPLE / "parts" / "enclosure.py").read_text() + (EXAMPLE / "parts" / "pcb.py").read_text()
    for words in ('hole.clearance(self.screw, seat="countersink")', "hole.insert(self.insert)",
                  'hole.bore(D_SHAFT_6, fit="press")', 'hole.clearance(self.bolt, "close")', "screw_fits(M3_FLAT",
                  "--each"):
        assert words in text, words
    assert "insert_hole(" not in text


def test_every_check_passes_the_holes_own_among_them(built):
    names = {c.name for c in built.checks}
    assert {"inserts: insert wall", "lid_inserts: insert wall", "screws: under seat", "screw_fits(M3x8)",
            "no_interference(knob, pcb)"} <= names
    assert all(c.passed for c in built.checks), [c.message for c in built.checks if not c.passed]
    assert not [d for d in built.diagnostics if d.code == "holes-available"]


def test_each_printed_piece_lies_on_its_bed_face(built, tmp_path):
    out = export(built, "stl", out_dir=tmp_path, each=True)
    parts = {f["part"] for f in out["files"]}
    assert {"enclosure.case", "enclosure.lid", "enclosure.knob", "enclosure.pcb"} == parts  # the tools left out
    for name in ("enclosure.case", "enclosure.lid", "enclosure.knob"):
        assert min(p[2] for p in stl_points(tmp_path / "print" / f"{name}.stl")) == pytest.approx(0, abs=1e-5)
```

- [ ] **Step 2: Run it; see it fail:** `uv run pytest tests/holes/test_example.py -q` (the example still uses `insert_hole`).

- [ ] **Step 3: `examples/enclosure/parts/pcb.py`.** The docstring gains a paragraph: "Near its right end the board carries a potentiometer, its 6mm D-shaft (`D_SHAFT_6`, Bourns PTV09's) standing up through the lid for a knob; the port `shaft_tip`, a frame at the shaft's top, n up, places the knob and the room the lid leaves round the shaft. The pot's body and shaft length are assumed (typical of a PTV09-class pot). Its mounting holes are `hole.clearance(M3, "close")`: drilled in FR4 (`process = "none"`), so bare ISO 273, 3.2mm." Imports become `from aicad import D_SHAFT_6, M3, USB_C, Bolt, Box, Datum, Extrude, Holes, Length, Part, Sketch, hole, mm`. `Pcb` gains params and features:

```python
    pot_x: Length = 12 * mm  # the pot's centre along the board, from its centre (clear of the right-hand holes)
    pot_h: Length = 7 * mm  # its body above the board (assumed: a PTV09-class pot)
    shaft_l: Length = 20 * mm  # its shaft above the body (assumed)

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        # drilled, not printed (process "none"): ISO 273's close fit, bare: hole.clearance knows the process
        self.mounting = Holes(hole.clearance(self.bolt, "close"),
                              at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        # ... the socket, unchanged
        # the pot on top (u +x, v +y), and its D-shaft, the flat facing +y as a knob's D-bore faces it
        self.pot = Box(10 * mm, 10 * mm, self.pot_h).on(self.board.top, offset=(self.pot_x, 0 * mm))
        self.shaft = Extrude(Sketch.d_shape(D_SHAFT_6.d, D_SHAFT_6.flat).on(self.pot.top), self.shaft_l)
        # ... the ports mount, underside, usb and socket_face, unchanged
        self.tip = Datum.frame(at=(self.pot_x, 0 * mm, self.thickness + self.pot_h + self.shaft_l), normal="+z")
        self.port("shaft_tip", self.tip)  # where a knob, and the lid's room round the shaft, are jointed
```

- [ ] **Step 4: `examples/enclosure/parts/enclosure.py`.** The docstring gains, after its first paragraph: "The lid is screwed down with four countersunk M3 screws (`M3_FLAT`, ISO 10642) into heat-set inserts in corner bosses that rise to the rim: `hole.clearance(M3_FLAT, seat="countersink")` cuts each seat at the head's own 90deg cone, 0.2mm below flush, and `hole.insert(M3_HEATSET)` each insert's hole, printed 0.2mm over; each brings its check (the insert's wall, the material under the seat), and `screw_fits` proves an M3x8 engages the inserts without bottoming out. A knob sits on the board's pot: `hole.bore(D_SHAFT_6, fit="press")` makes its printed D-bore 0.1mm over the shaft, never under it, so `no_interference(knob, pcb)` holds; a `Tool` on the shaft cuts the lid's room for it. Print files, each piece on its bed face: `aicad export parts/enclosure.py --format stl --each` (`out/print/`)." Then the code:

```python
from aicad import (
    D_SHAFT_6, M3_FLAT, M3_HEATSET, USB_C, Assembly, Bolt, Box, Cut, Cylinder, Datum, Extrude, Holes, Insert, Length,
    Part, Shell, Sketch, Tool, check, deg, gap, hole, joint, min_wall, mm, no_interference, screw_fits,
)
from aicad.kits.electronics import Plug
from parts.pcb import Pcb, corners


def pointed(width, height):
    # ... unchanged


def boss_inset(wall, boss_d):
    """How far a corner boss's centre sits in from the outside: 1.5mm into both walls, so no crevice is left."""
    return wall + boss_d / 2 - 1.5 * mm


class Case(Part):
    """An open box, floor on the bed, with the standoffs on its floor and a boss in each corner for the lid."""

    width: Length = 60 * mm
    depth: Length = 40 * mm
    height: Length = 25 * mm
    wall: Length = 2 * mm
    web: Length = 1.2 * mm  # the wall left in front of the socket: three perimeters
    standoff: Length = 6 * mm  # the board's height above the floor
    boss_d: Length = 8 * mm  # 1.9mm round each insert's printed 4.2mm hole: the insert's 1.6mm and more
    hole_dx: Length = 43 * mm
    hole_dy: Length = 23 * mm
    board_x: Length = 0 * mm  # the board's centre along x
    socket_at: Length = 11 * mm  # the socket's middle above the bed
    insert: Insert = M3_HEATSET

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.boss_d / 2, self.standoff).on(floor).at_each(
            corners(self.hole_dx, self.hole_dy, self.board_x))
        self.inserts = Holes(hole.insert(self.insert)).through(self.standoffs.top)  # blind, 1mm deeper, wall checked
        inset = boss_inset(self.wall, self.boss_d)
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(
            corners(self.width - 2 * inset, self.depth - 2 * inset))  # up to the rim
        self.lid_inserts = Holes(hole.insert(self.insert)).through(self.bosses.top)
        # ... the recess and the ports board, rim and outside, unchanged

    def checks(self):
        yield min_wall()


class Lid(Part):
    """A plate with a lip that drops into the opening, its corners cut back round the case's bosses, screwed into
    them with countersunk M3 screws; printed plate down, so each countersink opens onto the bed (a 45deg cone)."""

    width: Length = 60 * mm
    depth: Length = 40 * mm
    thickness: Length = 3.2 * mm  # 1.34mm left under each countersink: the project's 1.2mm min_wall and more
    wall: Length = 2 * mm  # the case wall the lip sits inside
    gap: Length = 0.3 * mm  # lip to wall, each side
    lip_height: Length = 3 * mm
    boss_d: Length = 8 * mm  # the case's corner bosses
    screw: Bolt = M3_FLAT

    def build(self):
        inset = 2 * (self.wall + self.gap)
        at = corners(self.width - 2 * boss_inset(self.wall, self.boss_d), self.depth - 2 * boss_inset(self.wall, self.boss_d))
        self.plate = Box(self.width, self.depth, self.thickness)
        self.lip = Box(self.width - inset, self.depth - inset, self.lip_height).on(self.plate.top)
        self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(at),
                               self.lip_height, cut=True)  # the lip clears the bosses
        self.screws = Holes(hole.clearance(self.screw, seat="countersink"), at=at).through(self.plate.bottom)
        # the notches split plate.top, and a port names one face: the lid seats on a datum at its level
        self.top_plane = Datum.offset(self.origin, self.thickness)
        self.port("seat", self.top_plane)


class Knob(Part):
    """A knob for the pot's D-shaft, printed bore down: its D-bore is hole.bore(D_SHAFT_6, fit="press"), 6.1mm with a
    4.6mm flat on FDM (aicad help holes)."""

    radius: Length = 10 * mm
    height: Length = 15 * mm
    bore_depth: Length = 10 * mm

    def build(self):
        self.body = Cylinder(self.radius, self.height)
        self.bore = Holes(hole.bore(D_SHAFT_6, fit="press"), self.bore_depth).through(self.body.bottom)
        # the blind bore's roof is a 6mm flat bridge (under the typical 10mm): allowed on the bore alone
        self.allow("potential-overhang", on=self.bore, reason="the blind bore's roof prints as a 6mm bridge")
        self.port("mouth", self.body.bottom)  # the bore's mouth, on its axis

    def checks(self):
        yield min_wall()


class ShaftRoom(Tool):
    """The room the pot's shaft needs through the lid: a 7mm cylinder, 0.5mm round the 6mm shaft, on its axis."""

    def build(self):
        self.body = Cylinder(3.5 * mm, 30 * mm)
        self.port("base", self.body.bottom)


class Enclosure(Assembly):
    """Everything is sized from the board: change Pcb and the case follows."""

    wall: Length = 2 * mm
    web: Length = 1.2 * mm  # the wall left in front of the socket: three perimeters, the project's min_wall
    usb_gap: Length = 0.5 * mm  # the board's socket end to the inner wall
    end_gap: Length = 3 * mm  # its other end to the inner wall
    side_gap: Length = 8 * mm  # its long edges to the inner wall: room for the corner bosses
    standoff: Length = 6 * mm
    headroom: Length = 15 * mm  # above the board, for its components and the pot
    engage: Length = 7.5 * mm  # how far the shaft goes into the knob's 10mm bore

    def build(self):
        self.pcb = Pcb(overhang=self.usb_gap + self.wall - self.web)  # the socket reaches the web
        width = self.pcb.width + self.usb_gap + self.end_gap + 2 * self.wall
        depth = self.pcb.depth + 2 * (self.side_gap + self.wall)
        board_top = self.wall + self.standoff + self.pcb.thickness
        self.case = Case(
            width=width, depth=depth, height=board_top + self.headroom, wall=self.wall, web=self.web,
            standoff=self.standoff, hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy,
            board_x=self.wall + self.usb_gap + self.pcb.width / 2 - width / 2,  # placed by its socket end
            socket_at=board_top + self.pcb.socket_h / 2,
        )
        self.lid = Lid(width=width, depth=depth, wall=self.wall)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)  # 43 x 23mm fits at 0 or 180deg: say which
        joint(self.case.rim, self.lid.seat)
        clear = 0.3 * mm  # round the plug's tip and overmold, each side
        self.plug = Plug(connector=USB_C, clearance=clear, point=USB_C.tip_w / 2 + clear)
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.case, by=self.plug)  # the opening: the plug's envelope, through the 1.2mm web
        self.knob = Knob()
        joint(self.pcb.shaft_tip, self.knob.mouth, offset=(0 * mm, 0 * mm, -self.engage))
        self.shaft_room = ShaftRoom()
        joint(self.pcb.shaft_tip, self.shaft_room.base, offset=(0 * mm, 0 * mm, -20 * mm))
        self.shaft_hole = Cut(self.lid, by=self.shaft_room)  # the lid's room round the shaft

    def checks(self):
        yield no_interference(self.pcb, self.case)  # the socket stands in the recess, clear of the wall
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)
        yield no_interference(self.knob, self.pcb)  # the printed press bore is never smaller than the shaft
        yield no_interference(self.knob, self.lid)
        yield screw_fits(M3_FLAT, 8 * mm, through=self.lid.screws, into=self.case.lid_inserts)
        yield check("the board is 0.5mm or more from every inner wall (typical)",
                    min(self.usb_gap, self.end_gap, self.side_gap) >= 0.5 * mm)
        yield gap(self.pcb.socket_face, self.case.outside, at_most=max(USB_C.max_recess, self.web),
                  name="the socket's mouth within about 1mm of the outside (USB_C.max_recess, typical) or at a "
                       "min_wall web")
```

  The geometry, for checking: the board's top is at 9.6mm, the rim at 24.6mm, the lid's top at 27.8mm, the pot's top at 16.6mm (under the lip's 21.6mm), the shaft's tip at 36.6mm, the knob from 29.1mm (1.3mm over the lid) to 44.1mm; the bosses' centres lie 4.5mm in from the outside, at y ±20.5mm, 1.5mm clear of the board's long edges and clear of the socket's ±6mm recess; the screw's grip is 3.2 − 0.2 = 3.0mm, so an M3x8 engages 5.0mm (4.7 to 6.7mm wanted). If a check fails, fix the example's numbers, never the check, and say why in its docstring.

- [ ] **Step 5: The skills** (wording; each `SKILL.md` within 130 lines):
  - `fitting-parts/SKILL.md`:
    - from-mating-part: `- [ ] from-mating-part: Every hole and opening is sized from its mating part: a hole spec (hole.clearance, hole.insert, hole.pilot, hole.bore, hole.panel; aicad help holes), clearance(), fit() or a Plug, never a bare round number.`
    - insert-boss: `- [ ] insert-boss: A boss round a heat-set insert passes its hole's insert wall check (hole.insert: the insert's min wall, an M3's 1.6mm, so an 8mm boss), and its hole stays blind; a pilot's boss passes its pilot wall check (0.5·d).`
    - press-stated: `- [ ] press-stated: Each printed press fit is hole.bore(..., fit="press"), never smaller than the part pressed in, so no_interference holds; a machined overlap is declared with no_interference(a, b, allow=...).`
    - the table's first three rows become:

```markdown
| a screw or bolt passing through | clearance hole, ISO 273 normal, plus [fits] hole when printed | `Holes(hole.clearance(M3))` |
| a flat head flush (countersunk) | its own cone (ISO 10642: 90deg), 0.2mm below the surface | `Holes(hole.clearance(M3_FLAT, seat="countersink"))` |
| a socket head below the surface | a DIN 974-1 counterbore, the head + 0.2mm deep | `Holes(hole.clearance(M3, seat="counterbore"))` |
| a screw forming or cutting its own thread in plastic | a pilot: 0.8·d (thread-forming), the tap drill + 0.1mm (a machine screw), in a boss | `Holes(hole.pilot(M3, kind="forming"), depth)` |
| a heat-set insert | the insert's hole, 1mm deeper than the insert, blind | `Holes(hole.insert(M3_HEATSET))` |
```

      and the shaft rows: `| a shaft or pin pressed in | a press bore, printed 0.1mm over | `hole.bore(8*mm, fit="press")` |`, `| a shaft that turns, a pin that slides | a slide bore | `hole.bore(8*mm, fit="slide")` |`, plus `| a D-shaft (a knob) | a D-bore, flat and round both | `hole.bore(D_SHAFT_6)` |` and `| a panel-mount jack or connector | its maker's hole and flat | `hole.panel(PANEL_M8)` |`; the bearing row is unchanged.
    - Step 3 ends: "`hole.insert` and `hole.pilot` check their own walls."; Step 6 reads "**State what aicad cannot check**: a bearing's chamfer, as a `check()` with the rule in its name; a screw's length is `screw_fits(screw, length, through=, into=)`."
  - `fitting-parts/resources/numbers.md`: the rows "screw clearance hole", "self-tap hole" and "self-tap boss wall" become:

```markdown
| screw clearance hole | ISO 273 normal (M3 3.4mm), from the standard; printed, plus [fits] hole (0.2mm) | hole.clearance; https://optimas.com/technical-resources/tapping-sizes/; https://cnckitchen.com/blog/are-our-heat-set-insert-datasheets-wrong |
| thread-forming pilot | 0.8·d (M3 2.4mm), as printed | EJOT DELTA PT: https://www.ejot.de/medias/sys_master/Industry_Flyer/Industry_Flyer/h11/hc7/9331662782494/EJOT-DELTA-PT-Flyer-08.23-en.pdf |
| machine-screw pilot | the tap drill + 0.1mm (M3 2.6mm), typical | https://forum.bambulab.com/t/how-to-design-screw-holes-for-3d-printing/217352 |
| pilot boss wall | at least 0.5·d round the pilot (a boss about 2·d) | EJOT (above) |
```

    and "printed press fit": `| printed press fit | the bore 0.1mm over the pin in CAD (0.05mm a side): the print shrinks onto it; hole.bore(..., fit="press") | https://qidi3d.com/blogs/print-lab/design-print-replacement-knobs |`.
  - `fitting-parts/resources/decisions.md`: "Into plastic, few times" becomes "a pilot the screw makes its thread in: `hole.pilot(M3, kind="forming")` (a thread-forming screw for plastic, 0.8·d) or `kind="machine"` (a machine screw, the tap drill + 0.1mm), in a boss whose `pilot wall` check passes (0.5·d of wall)"; "Into plastic, many times" names `hole.insert(M3_HEATSET)` (the hole, 1mm deeper, printed 0.2mm over, its `insert wall` checked); "Countersunk heads" becomes "`hole.clearance(M3_FLAT, seat="countersink")`: the head's own cone (ISO 10642's 90deg, never the US 82deg), 0.2mm below flush, the material under it checked"; "A recessed head" becomes "`hole.clearance(M3, seat="counterbore")`: DIN 974-1's diameter, the head height + 0.2mm deep. The part must keep the profile's `min_wall` under it (the `under seat` check): a 2mm lid cannot recess a 3mm head; use a flat head, or thicken the part locally." The `[fits]` bullet gains: "The hole vocabulary reads `[fits] hole` instead (0.2mm, printed holes only); a drilled part's spec holes are nominal whatever `[fits]` says."
  - `designing-for-fdm/SKILL.md`: the table row reads `| a hole across an upright wall, over 5mm | a teardrop or pointed top, pointing up the print | a spec hole (`Holes(hole.clearance(...))`, `hole.panel(...)`) is a teardrop already; else a `Sketch.path` teardrop (the example) |`; the Shafts bullet reads "**Shafts** go in a D-shaft bore, not a round one, for torque: `Holes(hole.bore(D_SHAFT_6), depth)` sizes the D and its flat from the shaft and the process. Model the bought-in shaft (`process = "none"`) and check `no_interference` against it."
  - `housing-electronics/SKILL.md` Step 1: "its own holes (their real size, no printing allowance)" becomes "its own holes (`hole.clearance(M3, "close")`: drilled, so the bare ISO 273 size)"; Step 2: "inserts with `insert_hole()` 1mm deeper, corner bosses up to the rim for the lid" becomes "inserts with `hole.insert(M3_HEATSET)` (blind, 1mm deeper, their walls checked), corner bosses up to the rim for the lid, its screws `hole.clearance(M3_FLAT, seat="countersink")` and `screw_fits(...)`". Its example's board holes (`sensor_box.py:62`) become `Holes(hole.clearance(self.bolt, "close"), at=...)` (the same 3.2mm; import `hole`; the board's `bolt` param if it has one, else `M3`).
  - `machining-parts/SKILL.md`: the heads item reads `- [ ] heads: A screw head that must sit flush or below is hole.clearance(screw, seat="counterbore") (DIN 974-1: M3 6, M4 8, M5 10, M6 11mm, from the standard) or seat="countersink" with a flat head (ISO 10642, 90deg), with about 3mm or more of material left under it.`; the table's tapped row `| a screw into the part | a tapped hole: the tap drill, the thread named, the entry chamfered | `Holes(hole.tapped(M4))` (the thread M4x0.7 in its spec), `port(..., hardware=M4)` |`, clearance row `| a screw through the part | a clearance hole, ISO 273, no printing allowance | `Holes(hole.clearance(M5))`: a cnc part's holes are nominal |`, head row `| a head below the surface | a counterbore, DIN 974-1 (M5 cap screw: 10mm) | `Holes(hole.clearance(M5, seat="counterbore"))` |`; Step 4 reads "**Holes.** Clearance holes `hole.clearance(M5)` (nominal on a cnc part: a drill cuts true; `clearance()` with `[fits] clearance = "0mm"` too). Tapped holes `hole.tapped(M4)`: the tap drill, the thread named in the spec and on the port's `hardware=`, the entry chamfered. Heads below the surface: `seat="counterbore"`."
  - `working-to-a-standard/SKILL.md`: the D-shaft row's last cell becomes `` `hole.bore(D_SHAFT_6)`, or `Shaft(...)` of your own with the maker's sizes ``; the screws row's last cell `` `hole.clearance()`, `hole.insert()`, `hole.pilot()`, `fit()`, `Plug` (`fitting-parts`, `aicad help holes`) ``.
- [ ] **Step 6: The guide**, `src/aicad/guides/fdm-enclosures.md`:
  - Joinery and fasteners: "Heat-set inserts": "the hole is `hole.insert(M3_HEATSET)`: the insert's hole, blind, 1mm deeper, printed 0.2mm over, its wall checked"; "Screws through clearance holes": "`hole.clearance(M3)` is the ISO 273 hole plus the project's `[fits] hole` on a printed part (nominal on a drilled one)"; "Press fits": "`hole.bore(8*mm, fit="press")`: the bore 0.1mm over the pin in CAD, so the print shrinks onto it"; "Countersinks for flat-head screws": "`hole.clearance(M3_FLAT, seat="countersink")`: the head's own 90deg cone, 0.2mm below the surface".
  - Rules of thumb: "Holes print undersize ... `clearance()` absorbs this" becomes "... the hole vocabulary adds `[fits] hole` (0.2mm) on FDM; `clearance()` adds `[fits] clearance`"; the boss bullet: "the insert's hole checks its own wall (an M3: 1.6mm, so an 8mm boss)".
  - The enclosure block: imports gain `hole` and drop `insert_hole` and `clearance`; the board's holes `self.holes = Holes(hole.clearance(self.bolt, "close"), at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)` with the comment "drilled, not printed: the bare ISO 273 close size"; the case's two insert lines `self.inserts = Holes(hole.insert(self.insert)).through(self.standoffs.top)` and `self.lid_inserts = Holes(hole.insert(self.insert)).through(self.bosses.top)` (drop `d, length = insert_hole(...)`); the case's check reads `self.wall + self.standoff - (self.insert.depth + 1 * mm) >= self.wall` unchanged; the lid's screws `Holes(hole.clearance(self.bolt), at=at).through(self.plate.bottom)`.
  - The holder block: `wall: Length = 4 * mm` (a countersunk M4 takes 2.43mm of it, the `under seat` check wants 1.2mm left); `self.screws = Holes(hole.clearance(M4_FLAT, seat="countersink"), at=[...]).through(back)`; drop the `Chamfer` countersinks and its check; imports `M4_FLAT`, `hole` instead of `M4`, `clearance`; the text above it says "two countersunk holes, each `hole.clearance(M4_FLAT, seat="countersink")`, go through the back wall from inside".
  - "## Checks" gains a bullet: "A spec hole's own checks run by themselves: `insert wall`, `under seat` (named `case.inserts: insert wall`)".
- [ ] **Step 7: The README.** After "## Gears", a section:

````markdown
## Holes

Name the screw, the insert, the shaft or the panel part and what the hole is for; aicad resolves every number for the part's process, and the hole checks itself (`aicad help holes`). `from aicad import hole`: `hole.clearance(screw, fit=, seat=)` (a counterbore for a socket head, a countersink at a flat head's own angle), `hole.tapped`, `hole.pilot(screw, kind=)`, `hole.insert`, `hole.bore(shaft, fit=)` and `hole.panel`. On FDM each printed hole gains `[fits] hole` (0.2mm), a bore its fit's allowance, and a round bore across a horizontal axis becomes a teardrop; a drilled or machined part gets the standard's nominal size. `spec.explain()` prints each number's derivation and its sources.

```python
"""A 3mm printed plate with two countersunk M3 screw holes and an M3 heat-set insert in a boss: every hole size
comes from the screw, the insert and the part's process (FDM: 3.6mm bores, 7.32mm countersink mouths, a
4.2 x 6.7mm insert hole), and each hole checks what is left round or under it."""
from aicad import M3_FLAT, M3_HEATSET, Box, Cylinder, Holes, Part, hole, mm


class Plate(Part):
    process = "fdm"

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 3 * mm)
        self.screws = Holes(hole.clearance(M3_FLAT, seat="countersink"),
                            at=[(-12 * mm, 0 * mm), (12 * mm, 0 * mm)]).through(self.body.bottom)
        self.boss = Cylinder(4 * mm, 8 * mm).on(self.body.top)
        self.insert_hole = Holes(hole.insert(M3_HEATSET)).through(self.boss.top)


__main_part__ = Plate
```

`screw_fits(M3_FLAT, 8*mm, through=self.lid.screws, into=self.case.inserts)` checks a screw's length in an assembly, `no_interference(a, b, allow=8*mm3)` an intended overlap, and `aicad export FILE --format stl --each` writes each part in its print pose under `out/print/`. [examples/enclosure/](examples/enclosure/) uses them all.
````

  The enclosure's line under "## The examples" gains, after "a lid with a lip": "screwed down with countersunk `M3_FLAT` screws (`hole.clearance(..., seat="countersink")`) into `hole.insert` bosses, `screw_fits` checking their length, a knob press-fitted on the board's D-shaft (`hole.bore(D_SHAFT_6, fit="press")`), print files from `export --each`".
- [ ] **Step 8: Run** `uv run pytest tests/holes/test_example.py tests/test_m2c_examples.py tests/test_skills.py tests/test_m2d_skill_numbers.py tests/test_guides.py tests/test_m2d_rerun.py tests/test_m2d_lint_criterion.py tests/kernel/test_m2d_lints.py tests/kernel/test_m2d_post_loop_lints.py tests/test_determinism.py -q`; expect PASS. Render the example once (`uv run aicad render parts/enclosure.py --root examples/enclosure --views iso,front`) and look at it: the knob on its shaft above the lid, the countersinks in the lid's corners.
- [ ] **Step 9: Commit:**

```bash
git add src/aicad/skills/ src/aicad/guides/fdm-enclosures.md examples/enclosure/ README.md tests/holes/test_example.py
git commit -m "M6a Task 9: the skills, the fdm-enclosures guide, examples/enclosure and the README speak the hole vocabulary

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 10: The after-probe, the probe's export and the close (controller-run)

**Files:**
- Create: `docs/superpowers/practice/m6a-probe-after/BRIEF.md`, `docs/superpowers/practice/m6a-probe-after/project/` (the session's work), `docs/superpowers/practice/m6a-probe-after/REPORT.md` (the session's report, then the controller's comparison).
- Modify: the M6a spec (`docs/superpowers/specs/2026-10-07-aicad-m6a-holes-design.md`: status and an `## Outcome` section), `docs/superpowers/roadmap-backcast-cnc-router.md` (the M6a row at :916), main spec §10 (a milestone row after G1's at :1244, "Milestone M6a: done" and its carry-overs).

- [ ] **Step 1: Criterion 4 on the first probe's own enclosure.** Copy `docs/superpowers/practice/m6a-probe/project` to a scratch directory (it is the record; leave it unchanged) and run `uv run aicad export parts/enclosure.py --root <copy> --format stl --each`. Read each written STL's z range back (the binary STL reader of `tests/holes/test_export_each.py`). Expect the case, the lid and the knob each with z min 0, the lid plate down and the knob bore down, as the probe's own hand exports were; the board and the jack are written too (they have bodies). Record the reply's lines and the three z ranges for the report (Step 4). Delete the scratch copy afterwards.
- [ ] **Step 2: The brief.** Write `BRIEF.md`, the first probe's "given" intake as a user would ask it:

  > Design a 3D-printed PETG enclosure for a 50 x 70 x 1.6mm circuit board, printed on an FDM printer with a 0.4mm nozzle. The board sits on four standoffs, fixed with M2.5 screws through its 2.7mm holes, 3.5mm in from each corner. A potentiometer on the board, 15mm from its centre, has a 6mm D-shaft that pokes up through the lid and takes a push-on knob, which you design too. A panel-mount DC barrel jack with an M8 thread and nut goes in one side wall. The lid is held by four M3 screws into brass heat-set inserts in the base, their heads flush with the lid. Work in `docs/superpowers/practice/m6a-probe-after/project/` (an aicad project; `project.toml` is there). When you are done, write `REPORT.md` there with four sections, as before: 1. What I built; 2. Stuck points (each: wanted, had to, what would have helped); 3. Commands that failed; 4. Renders and exports (with print files for each printed piece).

  Create `project/project.toml` with `[project]` `process = "fdm"`, `material = "petg"`, as the first probe's.
- [ ] **Step 3: One session.** Dispatch one fresh agent (model sonnet, as the first probe), with only the brief and the checkout at the M6a head: nothing about the spec, this plan or the vocabulary's internals. Its working directory is the project; it may use the CLI, `aicad help`, the skills and the README. Keep its commands and timings in the report. If it ends without an enclosure that builds, record that; do not rescue it.
- [ ] **Step 4: Compare.** Append to `REPORT.md` a section "Against the first probe":
  - a table of the first probe's nine stuck points (`docs/superpowers/practice/m6a-probe/REPORT.md`), each marked gone, reduced or remaining, with the evidence;
  - the new stuck points;
  - spec §9 criterion 5, item by item: any hand-typed hole number (a bare `Holes(<number>)` for a screw, insert, shaft or panel part); the countersink against ISO 10642 (`explain()` of its spec, or `aicad measure` of its mouth); any deleted or missing interference check; the print files' poses (z min 0, each on its bed face); the number of stuck points against the first nine;
  - Step 1's export of the first probe's enclosure (criterion 4);
  - build times.

  No scoring.
- [ ] **Step 5: Close.**
  - The M6a spec: `**Status:** done (<date>, branch m6a)` and an `## Outcome` section: each §9 criterion with its test or evidence (the table below), the probe's result, and the carry-overs.
  - The roadmap's M6a row: status `done (<date>)`, and its scope cell notes what M6a shipped (the six specs, flat heads, seats, D-bores, teardrops, the hole checks, `screw_fits`, `export --each`) and what stays for later (modelled threads after G2, UNF/BSP/NPT/trapezoidal, ISO 7046 heads).
  - Main spec §10: a row after G1's, `` | **M6a Hole vocabulary** | `docs/superpowers/specs/2026-10-07-aicad-m6a-holes-design.md`: `aicad.hole` (`clearance`, `tapped`, `pilot`, `insert`, `bore`, `panel` → `HoleSpec`, resolved per process), flat heads, counterbores, shafts and panel parts in the catalog, `[fits] hole`, seats, D-bores and teardrops in `Holes`, the hole checks, `screw_fits`, `no_interference(allow=)`, `export --each`, `aicad help holes` | an agent sizes every hole from its hardware and intent, and prints each piece in its pose. **Done** (<date>; "Milestone M6a: done", below) | ``; a "**Milestone M6a: done**" paragraph after G1's, and "**Milestone M6a carry-overs:**" for what the probe and the review left.
- [ ] **Step 6: Review and the suite.**
  - The final whole-branch review (opus) against the spec and this plan; each fix committed.
  - Then one full suite, the only one in this milestone: `uv run pytest -q` (about 20 minutes); expect all to pass. Sweep any stray python processes of your own afterwards (`pgrep -fl python`).
- [ ] **Step 7: Commit:**

```bash
git add docs/superpowers/practice/m6a-probe-after/ docs/superpowers/specs/2026-10-07-aicad-m6a-holes-design.md \
  docs/superpowers/roadmap-backcast-cnc-router.md docs/superpowers/specs/2026-09-26-aicad-design.md
git commit -m "M6a close: the probe after (report against the first probe), the probe's export --each, spec outcome, roadmap and Milestone M6a: done

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

## Success criteria → their tests or evidence

| Spec §9 | Where |
|---|---|
| 1. Unit tests pin each table value and each resolution, FDM and none (M3 normal 3.6/3.4; M3_FLAT mouth 7.32/7.12; M3 counterbore 6.2×3.2 / 6.0×3.2; M3_HEATSET 4.2×6.7; forming pilot 2.4; D_SHAFT_6 snug 6.25 with a 4.75 flat) | Task 1 `tests/holes/test_catalog.py` (the tables); Task 3 `tests/holes/test_spec.py` (each resolution) |
| 2. Built geometry matches the resolution; the cone is 90°; a horizontal FDM bore is a teardrop clipped at 1.2·r; a none-process hole is the nominal circle | Task 4 `tests/holes/test_kernel.py` |
| 3. A thin insert boss fails `insert wall`; a too-short screw fails `screw_fits` naming a length that fits; an FDM press-fit knob passes `no_interference` | Task 5 `tests/holes/test_checks.py`; Task 6 `tests/holes/test_screw_fits.py`, `tests/holes/test_interference.py`; Task 9 `tests/holes/test_example.py` |
| 4. `export --each` on the probe's enclosure writes the case, the lid and the knob each on its bed face, z min 0 | Task 7 `tests/holes/test_export_each.py`; Task 9 `tests/holes/test_example.py`; Task 10 Step 1 on the first probe's own project |
| 5. The after-probe | Task 10 `m6a-probe-after/REPORT.md` |

## Self-review

- **Spec coverage.**
  - §1 the vocabulary (six constructors, fit aliases, seat/head pairing, `recess`, tapped on FDM, `bore` of a shaft/bearing/diameter, `HoleSpec` fields, `explain()`): Task 3.
  - §2 the catalog (head, head_angle, pitch on `Bolt`; the flat heads; counterbores; tap drills; inserts' `min_wall` and `source`; `Shaft`; `PanelPart`; `lookup()`): Task 1 (tap drills as d − P in Task 3).
  - §3 the process (FDM allowances, pilots and bores as printed, other processes nominal with H7, the teardrop, `Holes(spec)` with depth, faces and the `seat` role, diameter holes unchanged): Tasks 2 (`[fits] hole`), 3 (resolution), 4 (geometry).
  - §4 the checks (insert wall, pilot wall, under seat, panel; `screw_fits`; `no_interference(allow=)`): Tasks 5 and 6.
  - §5 per-piece export and `aicad test --root`: Task 7. `aicad help holes`: Task 8.
  - §6 discovery (help, the hint, the skill and guide, the example): Tasks 8 and 9.
  - §7 codes: `unknown-hardware` messages (Tasks 1, 3), `bad-hole` (Task 3, raised in Tasks 3 and 4), `holes-available` (Task 8).
  - §8 out of scope: nothing here models threads, cross-recessed or pan heads, bridged counterbores, callouts, coupons, fit classes beyond H7, or changes `fit()`/`insert_hole()`.
  - §9 criteria: the table above.
- **Placeholders.** Code, messages, signatures and test values are given in full. What is measured during execution (the probe's result, the review's fixes) is measured in Task 10, by design. Where the example's numbers might need a nudge if a check disagrees (Task 9 Step 4), the rule is stated: fix the example, never the check.
- **Type consistency.** These names are the same in every task: `Bolt.head`/`head_angle`/`pitch`/`source`/`words`, `Insert.min_wall`/`source`, `Shaft`, `PanelPart`, `counterbore`, `FLAT_WORDS`, `Profile.hole_allowance`, `HoleError`, `Segment`, `CheckSpec`, `HoleSpec.depth`/`seat_length`/`bore_d`/`resolve`/`explain`, `ResolvedSegment`, `Resolved.teardrop`/`max_overhang`/`fit_class`/`lines`, `note_profile_reads`, `BORE_FITS`, `TEARDROP_WITHIN`, `TEARDROP_CLIP`, `hole.clearance`/`tapped`/`pilot`/`insert`/`bore`/`panel`, `tap_drill`, `designation`, `Holes.spec`/`teardrop`, `spec_holes`, `is_clip`, `drilled_frames`, `HoleAxis`, `hole_axes`, `Rays`, `Outcome`, `measure_hole_check`, `measure_screw_fits`, `HoleCheck`, `ScrewFits`, `screw_fits`, `auto_checks`, `bearing_depth`, `min_engagement`, `fitting_length`, `size_name`, `STOCK_MM`, `NoInterference.allow`, `mm3`, `print_pose`, `pieces`, `holes_text`, `HOLES_URI`, `holes-available`, `bad-hole`.
