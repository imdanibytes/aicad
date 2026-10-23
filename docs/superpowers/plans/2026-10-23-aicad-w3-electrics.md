# W3: Electrics, the machine's power and its switches — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a machine's electrical side is modelled, sourced and checked like its mechanics:
- limit switches, power supplies, stepper drivers, speed controllers and the device side of a connection (`Socket`) are catalogue parts, every value from the research with its source;
- a port carries its electrical role (`power=`), and the cables that join ports make circuits, each cable's current found once by walking its circuit from its source;
- `cables_ok`'s `current` rule holds every link a current passes (the conductor, each terminal, each socket, the terminal's fit to its core) to that current;
- `electrics_ok` sizes each supply against its loads at its derated rating, checks each load's volts, that every load is fed and every switch wired, and counts the links nobody rated;
- `mech.trips` measures where each switch trips on its slide and holds it to the research's four inequalities at the axis's speed;
- the fab pack buys it all, the cables export writes the power table, and `GAPS.md` lists every link left unrated.

`examples/router` gets an electronics bay, three drivers, two supplies, the spindle's governor and three switches that each pass `trips` at rapid, every link rated (`electrics_ok(self, rated="all")`). `examples/plotter` gets a supply for its EiBotBoard. A fresh agent with the baseline's brief finishes the electrics with aicad's numbers.

**Architecture:**
- **Pure, new:**
  - `aicad.core.power`: `Power` (a port's electrical role) and its refusals;
  - `aicad.parts.elec_data`: `SwitchSpec`, `SupplySpec`, `DriverSpec`, `ControllerSpec`, `Socket`, their rows and the derating tables;
  - `aicad.parts.elec`: the parts `LimitSwitch` (an assembly: `SwitchCase` and `SwitchActuator`), `PowerSupply`, `StepperDriver`, `SpeedController`;
  - `aicad.parts.circuits`: the circuit walk over the recorded tree (ports and cables only, no geometry), each cable's current, each supply's draw;
  - `aicad.parts.links`: every link a cable's current passes, with its rating at the cable's conditions (`cables_ok`'s `current` and `electrics_ok`'s `rated` read the same list);
  - `aicad.parts.electrics`: `electrics_ok` and its `ElectricsRule`;
  - `aicad.kits.mech.trips`: `trips` and its `Trips` declaration.
- **Kernel, new:** `kernel/electrics.py` (the rules measured: thin, the walk is pure) and `kernel/trips.py` (the depression by ray, the hard stop by the existing stroke sweep past the range's end).
- **Kernel, changed:** `kernel/cable_checks.py` (`_current` reads `links`; `_resistance` adds the drop), `kernel/measure.py` (dispatch; `turns`' pressed pairs), `kernel/cable_export.py` (the power table, sockets' poles), `kernel/fab_bom.py` and `kernel/fab_export.py` (rows, `GAPS`).
- **The circuit is walked once per run,** memoised by root in a `ContextVar` that `run_checks` sets, as `_FACTS` and `_PLANS` are.

**Tech Stack:**
- Python 3.14 and build123d 0.13 / OCP 8.0.1, in the kernel only. The OCP classes used:
  - `BRepIntCurveSurface_Inter` (the trip's depression by line, Measured 2);
  - `BRepExtrema_DistShapeShape` (how far off the line a striker lies, for "not struck");
  - the existing stroke sweep (`kernel/measure.py` `_sweep_with_bands`, `_probe`) for the hard stop.
- The aicad CLI and MCP server.
- pytest and Hypothesis: `tests/conftest.py`'s `ci` and `fuzz` profiles.

**Spec:** `docs/superpowers/specs/2026-10-23-aicad-w3-electrics-design.md`. It is binding, with this plan's "Decisions made while planning" where they refine it. Also read:
- the two research reports, `docs/superpowers/research/reports/Limit switches and homing.md` and `Power and wiring ratings.md`, and their notes in `docs/superpowers/research/research_notes/Electrical parts/` (`switches.md`, `power.md`). **Every catalogue value in this plan comes from them, with its URL;** a value they could not source is fetched by the task that adds its row (Global Constraints, "Fetching a maker's figure");
- the baseline probe, `docs/superpowers/practice/electrical-probe-baseline/` (`BRIEF.md`, `project/REPORT.md` when it lands; spec §11 maps its 13 stuck points);
- `CLAUDE.md`;
- F1's plan (`docs/superpowers/plans/2026-10-23-aicad-f1-fab-pack.md`), whose format this plan follows.

## Measured while planning (2026-10-23, OCCT 8.0.1, branch `claude/project-thread-ysdlkx` on master `2e53f0f`, Linux x86_64, 4 cores)

Scratch scripts are in this session's scratchpad (`proto/raycast.py`, `proto/circuits.py`), never committed. Each task re-measures what it rests on and stops if a figure is off by more than its stated margin.

1. **The router's cold build on this machine** (`aicad build parts/router.py`, a fresh copy of `examples/router` with no `.aicad`, from the copy's own folder):

   | run | wall | load (1 min) at start, end | beside it |
   |---|---|---|---|
   | 1 (`--checks --no-skills`) | 199.3s | 0.93, 1.96 | a probe agent's `--only screw_fits,reach,cables_ok` build of its own router copy for part of it |
   | 2 (`--json`) | 203.3s | 1.59, 2.16 | nothing else building |
   | 3 (`--brief`) | 192.8s | 0.64, 1.51 | the probe's own full router build, started a minute before |

   - All three: `ok — 332 checks passed, 63 info`. The slowest groups (run 2's JSON): `turns` 120.5s, `tip_ok` 36.8s, `reach` 23.4s.
   - `--only feet_ok` (evaluate, nearly no checks): 17.4s. `--only cables_ok`: 23.8s, so `cables_ok`'s 138 checks (7 cables x 14 rules, 6 on the chain, 54 on the 9 clips, and the clear rules) cost about 6.4s, **about 0.9s a cable** with its clips.
   - **This machine runs the router 2.6x slower than CLAUDE.md's 78s** (the Mac's). The spec's "+8s against master" is 10% of the Mac's build and 4% of this one's. Decision 30 states the budget both ways.
   - `~/.cache/aicad/plates` and `sections` (R3's superelement caches, outside the project) were warm for every run: a first-ever build is slower still. The budgets are measured warm there, as master's are.
2. **`trips`' depression by line** (`proto/raycast.py`). A switch's actuator tip at T, its stroke n (out of the switch); the striker moves; at each pose the line through T along n is moved by the inverse of the striker's pose (no shape copied) and intersected with the striker; the depression is `max(0, -w_lo)`, `w_lo` the lowest hit parameter:

   | striker | faces | `BRepIntCurveSurface_Inter` | `IntCurvesFace_ShapeIntersector` (loaded once) | `BRepExtrema_DistShapeShape` (an edge 200mm long to the shape) |
   |---|---|---|---|---|
   | a 20 x 20 x 10 box | 6 | 47µs a pose | 0.03ms load, 10µs a pose | 0.50ms |
   | a 200 x 120 x 12 plate with 40 holes | 46 | 253µs | 0.19ms, 92µs | 0.80ms |
   | the box turned 30° | 6 | 77µs | 0.07ms, 7µs | 0.48ms |
   | a dog with a 30° ramp and a flat, passing a lever whose stroke is across the motion | 7 | 28µs | | |

   - Both intersectors agree to 1e-6mm at all 400 poses of each case.
   - Head-on, the depression rises 1:1 with the slide and the trip (a 4.8mm pretravel, SS-5GL's FP − OP) falls at the expected pose. Across a ramp it rises at tan 30° (1.15mm over 2mm) and holds the flat's 3mm over the dwell: one line covers a head-on lever, a sliding dog and a slanted face.
   - **Cost:** the whole travel and 30mm past its end at 0.1mm is about 3300 poses, under 1s even on a 46-face plate with the classified intersector; at 0.5mm then bisected to 0.01mm near each change, under 0.1s. So the depression costs nothing next to the hard-stop sweep (item 3).
   - A roller's radius is not modelled by one line: the line is the roller's contact line through its tip (Decision 22).
3. **How `turns` sweeps a slide, and where the actuator's exemption goes.**
   - `mech.turns(self, slide)` is `kits/mech/checks.py:485` `_slide_turns`, which builds a `RigidSweep` (`checks.py:595`) through `_stroke` (`kits/mech/checks.py:378`): every translating unit (`_leaves`) against every still unit `_still(assembly, moving, rides)` (`:310`), the units being `_units(assembly)` (`:257`): leaf parts, a sub-assembly replaced by its parts. `turns(self, [x, y, z])` (the router's) is `_grid_turns` (`:975`): pairs from every two units with a relative motion, classed by the slides that move them, each class a `RigidSweep` with a `grid`, in one `Swept`.
   - The pairs are fixed when `checks()` declares, in pure code. The kernel measures them in `kernel/measure.py:3385` `_rigid_sweep` → `_sweep_with_bands` → `_probe` (`:2476`), bisecting translating pairs by the 1-Lipschitz bound.
   - **So the exemption goes in the pure pair builders:** a pair with a `SwitchActuator` unit and a unit that moves relative to it is set aside into a new `RigidSweep.pressed` field instead of `pairs` (`_stroke` and `_grid_turns`'s class loop). The kernel sweeps `pressed` pairs too, and a contact there is a collision unless a `Trips` declared in the same `checks()` names that switch (`declared`, which `_run_one` already passes in): then it is the switch pressed by design, named in the pass. `check_cache._siblings` (`check_cache.py:625`) must key `RigidSweep` and `Swept` on those `Trips` (Decision 24).
   - `slide.shift(p)` (`kits/mech/slide.py:137`) moves to any p; only `slide.to()` (`:150`) and `outside` refuse a position past the range. So the kernel can pose the slide past its end for the hard stop without a new motion type.
   - A stand-in for the hard-stop sweep's cost: `--only "turns(plate)"` (each stage's own 300, 300 and 80mm stroke, each in its own frame, "3 of 336 checks") took 28.6s cold against `--only feet_ok`'s 17.4s, so the three strokes cost about 11.2s, **about 16ms a millimetre of stroke**. `trips` sweeps 10 to 30mm past one end of one slide, against the root's still units (more of them than a stage's, most culled by box), so each should cost 0.3 to 2s here. Task 8 measures one on the router, and Task 11 holds the three under 6s here (Decision 30).
4. **The circuit walk over the router's cables** (`proto/circuits.py`, the tree recorded, nothing built):
   - importing the router 1.05s, recording 0.04s, `model_cables` under 0.1ms (7 cables), the walk and `end_sense` 0.2ms;
   - nodes are `port_origin(port)` (a forwarded port is its origin); edges are cables; a junction (one cable's `ends[1]` the next one's `ends[0]`) falls out as a shared node. The router's 7 cables make 4 components, each a motor's or the spindle's lead to one of the tray's four ferrule ports (`ControllerTray`, `lib/router_parts.py:254`), through a JST_XH junction for the motors;
   - `end_sense` (`parts/cables.py:346`) refuses a port two cables both start at or both end at: a supply's one output port with three cables on it is refused today (Decision 9);
   - none of the 4 components has a source today, so the walk changes nothing on the router until Task 11 gives it one;
   - **the walk is pure and costs nothing,** so it lives in `aicad.parts.circuits`, not the kernel (Decision 8).
5. **Today's code, read for this plan** (every name is used as written here):
   - **Units:** `core/units.py:42` `_DIMS`, `"power"` `((2, 1, -3, 0), 1e9, "W", "W")`; `"current"` appended at `:63` with a fifth exponent; `W` and `A` at `:368`; `_EXAMPLE` at `:385`.
   - **Ports:** `core/part.py:64` `Port(owner, name, ref, via, hardware, kind, face, load, own_load)`; `Part.port(name, ref, *, face=None, hardware=None, load=None)` at `:1349`; a forwarded port keeps its child's `hardware` unless given (`:1408`); `_export` (`:1433`) refuses `face=`, `hardware=` and `load=` on a part or motion port.
   - **Cables:** `parts/cable_data.py`: `CableSpec` at `:107` (no `amps`), `Terminal` at `:252` (`rating`, `rating_source`, `pins`, `per_core`, `contact`; no `wire`), `CABLES` at `:359`, `TERMINALS` at `:386`; `DIGIKEY_XH` gives the XH's "22 to 30 AWG"; `PHOENIX_AI`'s note says "not opened"; `GX16_TYPICAL` takes 5A; `OZ_LEAD`'s URL. `parts/cables.py`: `Cable(spec, *, ends, via=(), slack, loop, length, current, span)`; `model_cables` `:313`, `_same` `:342`, `end_sense` `:346`, `is_exit` `:361`. `parts/cable_checks.py`: `RULES` (14), `cables_ok(machine, *, by=(), down="-z")` at `:354`, `alongside` at `:108`. `parts/cable_rules.py`: `RESISTANCE = {0.5: 39.0, 0.75: 26.0, 1.5: 13.3}` at `:95`, `loop_resistance` at `:206`, `IEC_60228` at `:42`.
   - **The current rule today** (`kernel/cable_checks.py:1256` `_current`): `cable_current` (`:828`: `current=`, then the largest `current=` through junctions, then a `Nema`'s winding current) against each end's `Terminal.rating`; over it passes with the `cable-current` warning; an unrated terminal reads "not checked". `_joined` (`:800`), `_motors` (`:815`), `end_terms` (`:778`).
   - **Parts:** `parts/boards.py` `Board` (ports `mounting`, `top`, `bottom`; no electrical ports); `parts/drive_data.py:765` `BoardSpec(name, length, width, thickness, hole_d, parts_h, holes, own_words, screw, source)`; `MKS_DLC32` at `:819` (90 x 70, holes from `MKS_HOLES`); the router's `CONTROLLER = replace(MKS_DLC32, name="CTRL_100x75", length=100*mm, width=75*mm, ...)` (`lib/router_parts.py:228`). `parts/tool_data.py:417` `ToolSpec` (no volts), `DC52_500W` at `:512` on `DC52` (whose note says "12,000rpm at 48V"). `Spindle`, `Nema` and `Servo` each have a `lead` port with no hardware (`parts/tools.py:119`, `parts/motors.py:128`, `parts/servos.py:67`).
   - **Declarations measured by the kernel:** `kernel/measure.py:430` `_run_one` dispatches by type name (`FeetOk` at `:561`, `measure_feet`), and passes `declared` (the same `checks()`'s declarations) to the checks that read their siblings. `structure/feet.py` is the pattern for a one-declaration check (`FeetOk(Declaration)`, `@declares def feet_ok`), `parts/cable_checks.py` for a check that yields one declaration per rule (`CableRule`).
   - **The check cache:** `check_cache.py:625` `_siblings(decl, declared)` lists what each check reads of its `checks()`; `CheckStore.key` (`:686`).
   - **The catalogue:** `catalog/kinds.py` `KIND_QUERIES` and `NOT_YET` (whose first entry is the limit switch); `catalog/__init__.py:585` `all_items()` reads each data module's `ITEMS`; `lookup` matches a query as a substring of a name or alias, so `"driver"` also finds the screwdrivers (`Screwdriver`'s aliases).
   - **Codes:** `diagnostics.py` `ALLOWABLE` (`cable-current` is there), `ADVISORY`; the main spec §4.2 lists each code.
   - **The router:** `parts/router.py` `Router.build()` (`:569`): 7 cables, the spindle's with `current=10.4*A` (`:602`); `checks()` at `:652`; its stages' `drives(..., accel=1000*mm/s**2, speed=100*mm/s, supply=48)` in `lib/stage.py:303` (Z's 20mm/s at 500mm/s²), so the root's `checks()` does not declare them (Decision 23). The docstring's "332 checks", "49.5kg" and "nine catalogue clips" are pinned by `tests/test_w2_discovery.py:315` to `:327`; `tests/test_router.py` pins `ALLOWED` at `:35`, the current messages at `:315`, `:508` and `:511`, the cut list and the docstring's cut lengths at `:360` to `:404`, and the feet at `:210`.
   - **Skills:** `building-mechanisms/SKILL.md` is 128 lines and `housing-electronics/SKILL.md` 130 (the cap is 130, `tests/test_skills.py`).
6. **The baseline probe** (spec §11): a partial Sonnet run on master `2e53f0f`, 13 stuck points. It placed a supply, a speed controller and a roller-lever switch on each axis with a dog on each plate, wrote its own `psu_margin`, and widened the base for its bay (a fifth foot). Its brief is `/home/claude/probe-base/docs/superpowers/practice/electrical-probe-baseline/BRIEF.md` until it lands on master; Task 13 uses it unchanged.


## Decisions made while planning

Where the spec is silent, or conflicts with the code or with what was measured, this plan decides. Each decision keeps the spec's principles. A decision that changes the spec's sketch says so ("changes the spec") and is listed in the close's Outcome.

*Units and ports (Task 1)*

1. **`V` is a unit.** `_DIMS` gains `"voltage": ((2, 1, -3, 0, -1), 1e9, "V", "V")`, after `"current"`, so `48 * V * (7.3 * A)` is a power and `350 * W / (48 * V)` a current. `V` is exported from `aicad` beside `W` and `A`. `drives(supply=)` takes `48 * V` as well as today's plain `48`, read as the same number, so no model changes. Temperatures stay plain °C numbers (spec Decision 6).
2. **`Power` lives in `aicad.core.power`,** not in `aicad.parts`, because `core/part.py`'s `Port` carries it and `aicad.core` imports nothing from `aicad.parts`. It is a frozen dataclass `Power(role, volts, amps, watts, feeds, efficiency, share, set_by, form, rating, supply, residual, shared, ac, source)`, made only through its constructors:
   - `Power.out(volts, amps, *, set_by=None, peak=None, source=None)`: a source. `volts` is a `V` quantity or `None` (a driver's motor output, whose volts are not a rail). `set_by="motor"` makes the current the load's own (a driver's), checked within `amps`, the range's top.
   - `Power.into(volts, *, amps=None, watts=None, feeds=(), efficiency=None, share=None, ac=False, source=None)`: a load or a pass-through. `volts` is one value, a `(low, high)` pair, or `None` for a load whose volts its source sets (a motor's lead on a driver's output: its current is what counts).
   - `Power.signal(direction, *, volts=None, rating=None, form="contact", supply=None, residual=None, shared=False, source=None)`: see Decision 4.

   Each refusal names its field and an example, with the new code `bad-power` (a `ModelError` at the user's line).
3. **What a load draws** (changes the spec: `share=` is new). A `Power.into` port draws, at its circuit's volts `U`:
   - `amps`, when given;
   - else `watts / U`;
   - else, for a pass-through, `share × Σ` its feeds' currents when `share` is given (a chopper driver: Gecko's 0.67, spec §3.3), or `Σ` its feeds' watts `/ (efficiency × U)` when `efficiency` is given;
   - else nothing can be found: the `fed` rule names the port and the argument to give.

   A driver's draw is not its motor's watts over an efficiency: Gecko's rule is a current ratio, so `share` is the honest form of it. The `StepperDriver` rows set `share=0.67` with Gecko's source and quote Leadshine's 50 to 70% in the note.
4. **A signal carries its form and fit facts** (changes the spec: the fields after `rating` are new). `form` is `"contact"` (a mechanical switch), `"npn"`, `"pnp"`, `"two_wire"` (a 2-wire sensor), `"logic"`, `"pwm"` or `"analog"`. `volts` is an input's pull-up level or an output's level; `supply` a powered sensor's window (LJ12A3's 6 to 36V) or a header's feed (the DLC32's 5V pin); `residual` a 2-wire sensor's on-state volts (E2E-X4MD1's 3V); `shared=True` an input that may take two signals (two NC switches in series). `wired` (Decision 29) reads exactly these, so each research fit fact has one field.
5. **`Port.power` is forwarded like `hardware`.** `Part.port(name, ref, *, face=None, hardware=None, load=None, power=None)`: a port forwarded from a child keeps the child's `power` unless given; an export (a part or motion port) refuses `power=` as it refuses `hardware=` today (`core/part.py:1433`). `Port` gains a `power` field at the end, defaulting to `None`, so every existing `Port(...)` call is unchanged.

*Cable ratings (Tasks 2, 6)*

6. **Where a conductor's rating comes from,** in this order, each labelled in the link's record (changes the spec for sections under 0.75mm²):
   1. the maker's own table for the family, at its base temperature: igus CF5 and CF130.UL from the research (30°C); CF9 and CF10, the router's families, from their igus datasheets, fetched by Task 2 (the research names the datasheet page, "Electrical values (resistance & max. load)", but read only CF5, CF130.UL and CF30);
   2. where no maker table was read, **VDE 0298-4 group 2** (multicore cable, ≤ 30°C), from the DESY mirror's catalogue page: 0.14mm² 2A, 0.25mm² 4.5A, 0.34mm² 6A, 0.5mm² 9A, 0.75mm² 12A, 1.0mm² 15A, 1.5mm² 18A, 2.5mm² 26A. CF5 matches group 2 exactly (the research), which is why it stands in for a multicore with no table. The spec said "not rated" below 0.75mm², where IEC 60204-1's column stops; group 2 covers those sizes from a sourced table, and the router's 0.14 and 0.34mm² signal cores need it;
   3. a stepper's lead (`LEAD_*`, no `mm2` today): its AWG from StepperOnline's drawing (Task 2 fetches it), then group 2 at that section.
   IEC 60204-1's B2 column (Kollmorgen, 40°C) is kept as the record's second figure where the section is 0.75mm² or more, not used for the verdict: group 2 is the same table family as the maker's, and B2 is installation method B2 (a multicore in conduit), which a drag chain is not.
7. **Derating, multiplied** (`aicad.parts.ampacity`, pure):
   - **ambient:** Kollmorgen's PVC factors (base 40°C: 30°C 1.15, 35°C 1.08, 40°C 1.00, 45°C 0.91, 50°C 0.82, 55°C 0.71, 60°C 0.58), linear between points. A table at 30°C is scaled by `f(ambient) / f(30) = f(ambient) / 1.15`, the research's own arithmetic (CF5 0.75mm² at 40°C is 12 × 1/1.15 = 10.4A). Below 30°C no credit is taken (the 30°C figure); above 60°C the conductor is "not rated: past Kollmorgen's table";
   - **loaded cores:** VDE 0298-4 Table 26 (Bayka) from 5 loaded cores; up to 4 the factor is 1, the tables' own basis (inferred, labelled). A cable's loaded cores are its `cores`, less one where its name marks a protective earth (`G` in igus' `4G`), so a `4G1.5` carries 3 loaded at most and 2 for a DC load;
   - **grouped:** 0.8 when the cable shares a chain (`via=` the same `DragChain`) with another cable that carries current (Kollmorgen's "two similar loaded cables in a duct"). Kollmorgen gives two; for three or more the research has nothing, so 0.8 is applied and the record says "two given; more not sourced" (a carry-over).

   The rating is monotone non-increasing in ambient, cores and grouping (the fuzz property).

*Circuits (Task 5)*

8. **The circuit walk is pure and lives in `aicad.parts.circuits`,** not `aicad.kernel.circuits` as the spec sketches (changes the spec). Measured 4: it needs ports and cables only, costs 0.2ms on the router, and is read by `cables_ok`, `electrics_ok`, the power table and `aicad help`'s examples alike. `circuits(root) -> Circuits` walks the recorded tree. The kernel memoises it per root for a run in a `ContextVar` that `run_checks` sets, as `_FACTS` and `_PLANS` are, so each run walks once.
9. **A `Socket` port takes several cables, and is never a junction** (changes `end_sense`). A device's terminal block takes several conductors: a supply's three V+ screws, a 5.08mm block's two poles. A port whose `hardware` is a `Socket` may be an end of any number of cables, in either sense; `end_sense` and `_joined` skip it. A junction stays what W1 made it: a port with a `Terminal` (or no) hardware that one cable ends at and the next starts at. The socket's conductors are counted: the cables' cores at the port (each cable's loaded cores, Decision 7) must not exceed `poles × per_pole`, or `cable-fit` fails naming the socket with enough poles.
10. **`Cable(terminals=(a, b))` names what each end is crimped with where the port is a `Socket`** (new). The device's side is the port's `Socket`; the cable's side is the cable's own. Each entry is a `Terminal`, a name, or `None`:
    - `None` at a `Socket` port takes the socket's `mate` for a header (a JST VH header's `JST_VH` housing), or the ferrule of the core's own section for a block that takes ferrules (`FERRULE_05`, `_075`, `_10`, `_15`), recorded "chosen by its core";
    - at a `Terminal` port (W1's form) the entry must be `None` or the port's own terminal, or `bad-cable` names the port.

    The allowance and the cut list read the resolved terminal, so a cable that ends at a socket is cut as one that ends at a ferrule port is today.
11. **One circuit per cable.** A cable belongs to exactly one circuit, so its current is one figure. A cable carrying two circuits on separate cores (a switch pair with a sensor's feed, a motor's phases with its brake) is refused by the walk naming both sources, and the per-core split is a carry-over (spec §11 item 7: the plan decides it is not needed for W3, since no router or plotter cable carries two circuits).
12. **A given `current=` wins.** It stays the figure every link is held to; the record states the circuit's own figure beside it ("given 10.4A; the circuit's 5.0A"). The router's `current=10.4*A` goes (Task 11), its spindle now found at 5.0A.
13. **A signal circuit carries 5mA and is fit-checked, not rated.** Its current is the input's pull-up current, 5mA: 5V over grbl's least pull-up, 1kΩ (`Limit switches and homing.md`, the grbl wiring wiki; derived). Its links are held to fit (Decision 15), and are not counted by `rated` (Decision 29): no maker rates a header at milliamps, and the spec's principle 1 is about current a link carries.

*Links (Task 6)*

14. **A device's own terminals carry the device's rating at that port** where the maker rates the port and not its block (changes the spec's "unrated" reading of Mean Well's barrier strip). Mean Well rates the LRS-350-48's output at 7.3A through its own terminal strip, and publishes no rating for the strip itself; Leadshine rates the DM556's motor output at 5.6A peak through its own block. The socket's rating is then the port's (`Socket(rating=None)` with `Power.out(..., amps=)` on the port), the link's record reads "the maker's rating of this port (its terminals unrated apart)", and it counts as rated. A socket with neither is "not rated" and counted.
15. **Fit is a failure, rating a warning.** Over its current a link passes with the `cable-current` warning, allowable, as today (spec §4). A terminal that does not hold its core (`Terminal.wire`), or a socket that does not take the terminal or the section (`Socket.takes`, `Socket.wire`), fails with the new code `cable-fit`: a crimp that does not hold is not a judgement call. The router's three JST_XH junctions fail it (0.5mm² is AWG 20; XH takes AWG 22 to 30), so Task 6 moves them to `JST_VH` (AWG 22 to 16, 7A shrouded with AWG 18) and re-pins.
16. **The volt drop is an info with no threshold** (changes the spec). The spec's 3% is not in the research, and IEC 60204-1 13.5's 5% was not read either. `resistance` adds the loop's drop at the cable's current and its share of the circuit's volts ("0.21V, 0.4% of 48V"). A threshold is a carry-over until a source is read.
17. **More IEC 60228 class 5 sizes:** 0.14, 0.25, 0.34, 1.0 and 2.5mm² join `RESISTANCE` (`cable_rules.py:95`), from mycableengineering's IEC 60228 table, fetched by Task 2 and labelled with its URL.

*Parts (Tasks 3, 4)*

18. **A `SwitchSpec` stores Omron's positions as Omron gives them:** from the mounting-hole centre, along the stroke. `fp` (free position, max), `op` and `op_tol`, `ot` (min), `md` (max), `of` (max operating force); the pretravel is `fp − op` (Omron's FAQ E20006). A row without `fp` (D2F, V-15's plunger) takes `pt` (pretravel) where Omron tables it, and `fp = op + pt`. An inductive row carries `sn`, `sa` (0.81·sn unless published), `hysteresis` (≤ 0.2·sn by IEC 60947-5-2 where unpublished, labelled), `factors` (target material: aluminium 0.4, copper 0.3, brass 0.4, stainless 0.7; where ifm and P+F differ the lower is kept), `thread`, `length`. A slot row carries its `gap` and `aperture`. Every row has its contact rating split AC and DC, with "no DC rating" stated where Omron gives none (SS-5GL).
19. **`LimitSwitch(name, *, wiring="nc", adjusted=False)` is an `Assembly`** of two parts (changes the spec's "two solids"): `SwitchCase` (the BOM row, `process = "none"`) and, for a lever, roller or plunger, `SwitchActuator`, whose body is the actuator's swept envelope from free position to total travel and whose `supplied_with = "SwitchCase"`, so F1's BOM reads it as coming with the case (`kernel/fab_bom.py`). Two parts, not one part with two solids, because a part must be one connected solid (the baseline's stuck point 12) and `turns` pairs parts, not solids. Ports: `mount` (the case's holes, its screw as hardware, `reach`able), `actuator` (a frame at the actuator's contact point at its free position, +z along its stroke, out of the switch), `contacts` (`Power.signal("out", form=..., rating=...)`, a `Socket` of its terminals). An inductive or slot sensor has no `SwitchActuator`: its face must never be touched, so nothing of it is exempt from `turns`.
20. **`PowerSupply(name)`, `StepperDriver(name)` and `SpeedController(name)` are parts** with a `mount` port per hole pattern, each a tapped hole in the device with its screw as hardware (the LRS-350's 4-M4 L=3 on its base: so the router's mount screws pass `screw_fits` against a 3mm thread, and the short engagement is the maker's, Task 11). Their outlines and holes are the maker's; where the drawing came out as unlabelled callouts the value is "inferred from callouts" (the LRS-350's 150 x 50mm), and where it was not read Task 3 fetches it (the DM556's outline and holes) or labels it "read by eye" or "assumed:" with its basis.
21. **`BoardSpec.ports`** for the MKS DLC32 and the EiBotBoard: `BoardPort(name, at, facing, socket, power, source)`. The DLC32's `dc_in` (12 to 24V), `x_limit`, `y_limit`, `z_limit` (3-pin, 5V/GND/signal, the signal pulled to 3.3V: `Power.signal("in", volts=3.3*V, supply=5*V, form="logic")`), its spindle output, and its step/dir outputs for external drivers, each from the makerbase GitHub pin sheet and schematic (Task 4 fetches the BOM or the PCB file for the header family and positions; where the family is not named the header is labelled "assumed: a 2.54mm 3-pin header, the research found no family"). The BTT SKR and the Arduino Uno keep no ports: a carry-over.

*`trips` (Task 8)*

22. **One line per switch: the actuator's contact line.** For a lever or plunger the line runs through the actuator's contact point along its stroke; for a roller lever, through the roller's lowest point at its free position. A roller's radius is not modelled: on a ramp of angle θ the contact point moves by at most `r(1 − cos θ)` (0.12mm for a 4.8mm roller at 30°), which the record states. Measured 2: one line covers a head-on lever, a sliding dog and a slanted face, at 7 to 253µs a pose.
23. **The speed and acceleration** are `speed=` and `accel=` when given; else the `drives` declared in the same `checks()` whose load is the slide; else `trips` refuses (`bad-check-args`), naming `speed=self.x.speed, accel=self.x.accel`. The router's drives are declared by each stage (`lib/stage.py:303`), not by the root, so the root passes the stage's class attributes (`Stage.speed`, `Stage.accel`, already there at `:223`). `seek_only=True` reads grbl's 500mm/min (`DEFAULT_HOMING_SEEK`, sourced) unless `speed=` is given.
24. **`turns` sets an actuator's pairs apart.** `_stroke` and `_grid_turns`' class loop put a pair with a `SwitchActuator` on one side and a unit moving relative to it on the other into a new `RigidSweep.pressed` field instead of `pairs`. The kernel sweeps `pressed` pairs as it sweeps `pairs`. A contact on a pressed pair passes, named "pressed by design (trips(x_switch))", only if a `Trips` in the same `checks()` names that switch; otherwise it is a collision like any. `check_cache._siblings` keys `RigidSweep` and `Swept` on those `Trips` declarations. The case is never set apart, so a striker hitting the switch's body still fails `turns`.
25. **The trip tolerance `t`** is the row's `op_tol` plus the mount's:
    - a host made by `fdm` or anything else not machined: Omron's ±0.4mm general tolerance (the research);
    - a `cnc` host: ISO 2768-m's linear tolerance for the mount hole's distance from the host's datum (±0.2mm from 6 to 30mm, ±0.3mm from 30 to 120mm, ±0.5mm from 120 to 400mm; Task 8 fetches the table and labels it);
    - `LimitSwitch(adjusted=True)`: 0, the switch set at assembly. The fab pack's build order gets a step note under the step that fits the switch ("set x_switch to trip 1.0mm past the travel's end; check with a meter"), made by the fab export from the `Trips` declaration (Task 9), since F1's `step_note` is a record a model writes, and this one is aicad's.
26. **The four rules are held as depressions along the line,** since the line's depression is what `trips` measures. At pose `s` (positive toward `end`), `dep(s)` is the actuator's depression; the mount tolerance moves the switch along its stroke, so it shifts `dep` by ±`t_mount`. With `op_lo = fp − op − op_tol` and `op_hi = fp − op + op_tol` (the depressions at which the switch may operate) and `limit = fp − (op + op_tol) + 0.9·ot`:
    1. **struck:** the line meets the striker somewhere in the search; if never, "not struck" with the striker's nearest distance off the line (`BRepExtrema_DistShapeShape`);
    2. **no false trip:** `dep(s) + t_mount < op_lo` for every `s ≤ s_end`;
    3. **in time:** the first `s_trip` with `dep(s) − t_mount ≥ op_hi` satisfies `s_trip + d ≤ s_hs`;
    4. **not crushed:** `dep(s) + t_mount ≤ limit` for every `s` up to `min(s_hs, s_trip + d)`;
    5. **pull-off:** `pull_off > md`.

    Head-on, rules 3 and 4 reduce to the research's inequalities (2) and (3) exactly; across a dog, rule 4 is the flat's dwell. `s_hs` is the first contact of the slide's moving units with a still unit other than the actuator, found by the existing stroke sweep (`_sweep_with_bands`) from `s_end` to `s_trip + d + 10mm`; none: "room past the trip" is recorded and `s_hs` is that bound. The sampling is 0.25mm, bisected to 0.01mm at each crossing (Measured 2: under 0.1s).
27. **An inductive sensor** is held to its gap: the target must pass within `sa × factor(material)` of the face (the striker part's `material`, mapped to the row's `factors`; an unmapped material fails naming `factors=`), it operates where the gap first falls within it, and the face is never touched (the gap stays over 0 up to `min(s_hs, s_trip + d)`). Its `t` is `0.1·sn` (IEC 60947-5-2's repeat bound, labelled) plus the mount's; its release band is its hysteresis. **A slot sensor** operates where its beam segment (across the slot, between the two walls) first meets the flag, and the flag must never meet the walls.
28. **The pull-off** defaults to `1*mm`, grbl's `DEFAULT_HOMING_PULLOFF` and FluidNC's `pulloff_mm`; failing, the message names the firmware setting ("set $27 to 1.6 or more (grbl) or pulloff_mm (FluidNC)").

*`electrics_ok` (Task 7)*

29. **The rules,** one `ElectricsRule` declaration per rule per subject, as `cables_ok`'s `CableRule`:
    - `supply` per source: the draw (Decision 3, all loads at once) against `amps × derate(ambient)` with `margin` (default 0.2, Jameco's "at least 10% to 20%"; Mean Well's 70% quoted as the stricter reading). The derating is the supply's own curve, its points "read by eye" from Mean Well's graphic (Task 3); a supply row without a curve passes with the line "derating not read: rated at 25°C". A supply whose draw exceeds it fails naming the catalogue supply that carries it at the same volts, or "a second supply";
    - `volts` per load: its circuit's volts within its window;
    - `fed` per load: a source reaches it;
    - `wired` per signal output: it reaches an input; the input's `supply` lies within a powered sensor's window; a 2-wire sensor's `residual` is under the input's logic threshold (taken as half its pull-up level, labelled assumed); no input takes two signals unless `shared=True`; a `LimitSwitch(wiring="no")` warns `limit-no` (grbl's wiring wiki). `wired` also holds a driver's motor current within its `Power.out(set_by="motor")` range: over it warns `driver-current` (the plotter's 2A motor on the EiBotBoard);
    - `rated`: the links (conductor, terminal, socket) on power circuits with no rating, each listed. `rated="all"` fails while any remains; the default lists them and passes.

    The AC input of a supply (`Power.into(..., ac=True)`) has no cable and is recorded "not checked: mains" (spec §9). The router's spindle governor carries its 5.0A on a 6A output, 83%: it fails a 20% margin. The governor is the maker's own pairing for this spindle, so the router states `margin=0.1`, Jameco's lower bound, with the reason in its `checks()`; its LRS-350-48 at 77% passes either way.

*Budgets and the close (Tasks 11, 13)*

30. **The build budget, stated both ways** (changes the spec's wording). The spec's "+8s against master" is 10% of the Mac's 78s. This machine builds the router in 193 to 203s (Measured 1), so +8s here is 4%, inside the noise of one run. The budget is: **the median of two back-to-back cold builds on one machine at most master's median plus 10%, and at most +8s when measured on the Mac.** The pieces: about 11 new cables at about 0.9s each here (Measured 1); three `trips`, held under 6s together here (Measured 3); `electrics_ok`, pure, under 0.5s. Task 11 measures it before Task 13 and, over budget, makes the signal cables `cables_ok(by=)`-cheap (fewer motions sampled) before anything else.
31. **The power table and `GAPS.md`** read one list: `aicad.parts.links`' records for every cable, and `circuits(root)`'s draws. The power table is `<root>.power.tsv`, written by `--format cables` and copied into the fab pack.
32. **OCCT IDs 080 to 089** are W3's. Planning found no misbehaviour (Measured 2: both intersectors agreed at every pose), so none is used up front; each one a task finds gets its entry and its repro test in the same commit.
33. **Parallel work.** Master may move (R3's close-out docs, PR #7). Spec §10, the roadmap, CLAUDE.md's Done/Next lines and project memory change only in the merge, after a rebase on master (the spec's parallel rule).
34. **The after-probe's brief** is the baseline's `BRIEF.md` with two lines changed: the SHA line, and "How to work"'s project folder line (`electrical-probe-after/project/`). Its starting project is the baseline's.
35. **The router's own choices** (spec Decision 10, recorded here and in the Outcome): an electronics bay on the base beside the tray, inside the base's footprint (no fifth foot); the drivers on an LRS-350-48, the DLC32 on an LRS-50-24 (Task 3 fetches it), the spindle on its kit governor; X and Y on Omron D2HW simulated-roller levers struck by a dog with a flat (IP67, the only sealed row, M3 taps), Z on a D2HW long hinge head-on on machined holes. `trips` decides: a switch that fails takes `adjusted=True` (a slotted bracket) before a different switch, and the Outcome records each first failure.
36. **The plotter's supply** is an LRS-50-12 for its EiBotBoard (its input window fetched by Task 12); its 2A motors on the board's drivers (about 1.25A, Task 12 fetches the figure) warn `driver-current`. The warning is allowed with its reason in the plotter's `checks()` (the board's own current limit runs the motor below its rating, at less torque), and Task 12 states what `drives` reads at the lower current.

## File structure

- **Pure, new:**
  - `src/aicad/core/power.py`: `Power`, its constructors and refusals (Task 1);
  - `src/aicad/parts/ampacity.py`: `Rating`, `rated_amps`, the ambient, core and grouping tables (Task 2);
  - `src/aicad/parts/elec_data.py`: `Socket`, `SwitchSpec`, `SupplySpec`, `DriverSpec`, `ControllerSpec`, their rows, sources and lookups (Tasks 2, 3);
  - `src/aicad/parts/elec.py`: `LimitSwitch`, `SwitchCase`, `SwitchActuator`, `PowerSupply`, `StepperDriver`, `SpeedController` (Task 4);
  - `src/aicad/parts/circuits.py`: `Circuits`, `Circuit`, `Load`, `Current`, `Draw`, `circuits(root)` (Task 5);
  - `src/aicad/parts/links.py`: `Link`, `links(cable, circ, *, ambient)` (Task 6);
  - `src/aicad/parts/electrics.py`: `ElectricsOk`, `ElectricsRule`, `electrics_ok` (Task 7);
  - `src/aicad/kits/mech/trips.py`: `Trips`, `trips` (Task 8);
  - `src/aicad/parts/elec_help.py`: `electrics_text()` (Task 10).
- **Pure, modified:**
  - `core/units.py`, `core/part.py` (`Port.power`, `port(power=)`), `__init__.py` (`V`, `Power`), `kits/mech/sizing.py` (`drives(supply=48*V)`), `diagnostics.py` (`bad-power`), Task 1;
  - `parts/cable_data.py` (`CableSpec.amps`, `amps_base`, `amps_source`; `Terminal.wire`, `wire_source`; `JST_VH`, `FERRULE_075`, `FERRULE_10`; the W1 notes), `parts/cable_rules.py` (`RESISTANCE`, `IEC_60228`), `catalog/kinds.py` (`socket`), Task 2;
  - `parts/tool_data.py` (`ToolSpec.volts`, `DC52_500W`, `DC52_500W_48V`), `catalog/kinds.py` (`limit_switch`, `power_supply`, `stepper_driver`, `speed_controller`; `NOT_YET`), `catalog/__init__.py` (the new `ITEMS`), Task 3;
  - `parts/drive_data.py` (`BoardSpec.ports`, `BoardPort`; `MKS_DLC32`, `EIBOTBOARD`), `parts/boards.py`, `parts/motors.py`, `parts/tools.py`, `parts/servos.py` (each `lead`'s `power=`), `parts/__init__.py`, Task 4;
  - `parts/cables.py` (`Cable(terminals=)`, `end_sense`, `_same`), Task 5;
  - `parts/cable_checks.py` (`cables_ok(..., ambient=40)`), `diagnostics.py` (`cable-fit`), Task 6;
  - `diagnostics.py` (`limit-no`, `driver-current`), Task 7;
  - `kits/mech/checks.py` (`RigidSweep.pressed`, `_stroke`, `_grid_turns`), `kits/mech/__init__.py` (`trips`), `check_cache.py` (`_siblings`), Task 8;
  - `help_pages.py`, `mcp_server.py`, `catalog/kinds.py` (queries), the two skills, Task 10.
- **Kernel, new:** `kernel/electrics.py` (Task 7), `kernel/trips.py` (Task 8).
- **Kernel, modified:** `kernel/measure.py` (the `circuits` memo, Task 5; dispatch, Tasks 7 and 8; the pressed pairs, Task 8), `kernel/cable_checks.py` (`_current`, `_resistance`, `cable_current`, `end_terms`, Tasks 5 and 6), `kernel/cable_export.py` (the power table, sockets' poles, Task 9), `kernel/fab_bom.py` and `kernel/fab_export.py` (rows, `GAPS`, the step notes, Task 9).
- **Examples:** `examples/router/parts/router.py`, `examples/router/lib/router_parts.py`, `examples/router/lib/stage.py` (Tasks 6, 11); `examples/plotter/parts/plotter.py` (Task 12).
- **OCCT:** `docs/superpowers/occt-issues.md` and `tests/occt/test_occt_080.py` up, only as found.
- **Tests:** each task's, listed in it. Every new test file is under `tests/`, flat: `tests/test_w3_<area>.py`, the fuzz files `tests/test_fuzz_w3_<area>.py`.
- **Docs:**
  - main spec `docs/superpowers/specs/2026-09-26-aicad-design.md` §4.2: each task's new codes, in the task that adds them;
  - `docs/guide/electrics.md`, new (Task 10); `docs/guide/cables.md` (Tasks 6, 10);
  - `docs/guide/router.md` and `examples.md` (Task 11);
  - the W3 spec's Outcome (Task 13); the roadmap's row, main spec §10, CLAUDE.md's Done/Next lines only in the merge (Decision 33).

## Global Constraints

From the spec's principles:

- **Ratings are the maker's, each with its source.** Every amp, volt, watt and millimetre in a row is a `Source`-backed value. A value the research did not give is fetched by the task that adds the row (below), or labelled "assumed:" with its basis, or the row is left out and named in the task's report. **No figure is invented,** and no value is fitted to make a check pass: a mismatch between the model and a source is reported (the user's standing rule).
- **An unrated link is named, never passed silently.** Every link with no rating says "not rated" with what to fit instead, and `rated` counts it.
- **Facts sit on ports.** A check reads `power=`, the ports' hardware and the cables; nothing reads a part's class to find its electrics.
- **Geometry decides a switch.** `trips` measures; no position, gap or hard stop is declared.
- **General, not router-shaped.** No W3 module names the router, a router part or its numbers. Its tests use fixtures; the router's pins live in `tests/test_w3_router.py` and `tests/test_router.py`.
- Out of scope (spec §9): mains wiring and electrical safety, VFDs and AC motors, signal integrity, thermal modelling, fuses as a check, firmware files.

Fetching a maker's figure:

- **Plain HTTP only:** the `WebFetch` tool, never browser tools (CLAUDE.md). The session proxy refuses `curl` to maker hosts (the research found the same), so do not try it. A PDF that WebFetch returns as text is read from its text.
- **Labels:** a value read from text is the maker's (tier `maker`); a value read off a plotted curve is "read by eye" (as R1's pull-out curves are) with its grid; a value derived from unlabelled drawing callouts is "inferred from callouts" with the arithmetic; anything else is "assumed:" with its basis. The `Source` carries the URL and the date read.
- **A fetch that fails** (404, blocked, unreadable): try the maker's other URL and one reseller's copy at most, then label the value assumed or leave the row out, and say which in the task's report. Never type credentials; never sign in.
- The fetches the tasks make: igus CF9 and CF10 tables (Task 2), mycableengineering's IEC 60228 table (Task 2), StepperOnline's 23HS22 and 17HS19 lead AWG (Task 2), JST's ePH and Molex's Micro-Fit wire ranges (Task 2), Phoenix's AI 0,75 and AI 1 ferrules (Task 2), Mean Well's LRS-350, LRS-50 and LRS-600 derating curves and the LRS-50's sheet (Task 3), Leadshine's DM556 and DM542 outline (Task 3), makerbase's DLC32 BOM or PCB file (Task 4), ISO 2768-m's table (Task 8), the EiBotBoard's input window and driver current (Task 12).

Project rules (as F1's):

- **Purity.** `aicad.core.power`, `aicad.parts.*` and `aicad.kits.mech.trips` never import OCP or `aicad.kernel`, not even inside a function (`tests/test_meta.py`'s `PURE` covers their packages already).
- **Messages name a fix that works:** the argument to give (`margin=0.3`, `terminals=(FERRULE_15, None)`, `speed=`), the catalogue row that carries it, the move or shim that makes a switch trip. No `!r` of a value in a model-layer message: use `value_text` or a Quantity's own `str()`.
- **Errors.** Every refusal is an `AicadError` with a code, at the user's line (`caller_source()`). A new code goes in `aicad.diagnostics` and in main spec §4.2 in the same commit (`tests/test_codes.py`). A new warning code goes in `ALLOWABLE` and in `tests/kernel/test_m2d_lints.py`'s pinned set. W3's codes:
  - `bad-power`: a refusal (Task 1);
  - `cable-fit`: a check failure's code, a terminal or socket that does not hold its conductor (Task 6);
  - `limit-no`, `driver-current`: warnings, allowable (Task 7);
  - reused: `bad-cable` (`terminals=`), `bad-check-args` (`trips`, `electrics_ok`), `cable-current`.
- **The check cache.** `ElectricsRule` is keyed on its machine's subtree (the walk reads every port and cable below it); `Trips` on the slide's assembly and the switch; `RigidSweep` and `Swept` on the `Trips` they read (Decision 24). Each task that adds a declaration adds its key and a test in `tests/test_check_cache.py`'s style.
- **OCCT.** Run OpenCascade probes with `uv run python tools/quiet.py probe.py`. Every misbehaviour gets an entry in `docs/superpowers/occt-issues.md` with its Index row, and a pure-OCP repro test `tests/occt/test_occt_0NN.py` asserting today's behaviour, in the same commit as its guard (a crash repro in a subprocess with the `crash` marker). W3 takes **OCCT-080 to 089 only**.
- **Old behaviour** is unchanged except where the spec or a Decision changes it. **Never loosen an existing test.** A pinned router number that W3 changes (the check count, the mass, the cut lengths, the current messages) is re-pinned in the task that changes it, with the reason in the commit message. **If a test outside the task's list fails, stop and report it: the change is wrong, not the test.**
- **TDD.** Each task writes its failing tests first, sees them fail, then implements, then sees them pass.
- **Tests.**
  - Run them with `uv run pytest <files> -q -p no:randomly`, naming each test file explicitly: no globs, no directories. Check the command's file list before running it.
  - **Never run the full suite inside a task** (over 2 hours on this Linux machine). The controller runs it, in two halves, in Task 13.
  - **Each task commits its Hypothesis properties** as `tests/test_fuzz_w3_<area>.py`, under the `ci` profile (the default), each file at about 25s or less. Task 13 runs them all under `--hypothesis-profile=fuzz`.
  - Share built models through module-scoped fixtures. A router build with `checks=False` takes about 50s here and a cold checked build about 200s (Measured 1): only Task 11's files build the checked router, once per module.
  - **At most two heavy processes at a time** (a test run, a build), and one full suite at a time. Sweep up stray python processes of your own afterwards (`pgrep -fl python`, and kill only those you started).
- **Scratch Python** (a probe, a timing) runs as `uv run python tools/quiet.py <script>` in your scratchpad, never in the repository.
- **Size caps.** Each `SKILL.md` stays at 130 lines or fewer, with 12 Check items or fewer (`tests/test_skills.py`). `housing-electronics` is at 130 today: a line added is a line taken.
- **Commits.**
  - Commits are local only: never push until Task 13's merge. They go on branch `w3`, made from master.
  - Every commit message ends with:
    ```
    Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>
    Claude-Session: https://claude.ai/code/session_01W5GvxX9hMyaz8kzLZ44iCc
    ```
- **Size.** Build the product, and once a feature is correct and tested, stop. Evaluation is one after-probe (Task 13), with no scored harness. No physics sim and no MuJoCo export.

## Names used in every task

| name | where | task |
|---|---|---|
| `V`; `_DIMS["voltage"]`; `drives(supply=48*V)` | `aicad`, `aicad.core.units`, `aicad.kits.mech.sizing` | 1 |
| `Power(role, volts, amps, watts, feeds, efficiency, share, set_by, form, rating, supply, residual, shared, ac, source)`; `Power.out(volts, amps, *, set_by=None, peak=None, source=None)`, `Power.into(volts, *, amps=None, watts=None, feeds=(), efficiency=None, share=None, ac=False, source=None)`, `Power.signal(direction, *, volts=None, rating=None, form="contact", supply=None, residual=None, shared=False, source=None)`; `Power.window` (low, high); code `bad-power` | `aicad.core.power` | 1 |
| `Port.power`; `Part.port(name, ref, *, face=None, hardware=None, load=None, power=None)` | `aicad.core.part` | 1 |
| `Rating(amps, base, source, basis)`; `rated_amps(spec, *, ambient=40, loaded=None, grouped=1.0) -> Rating \| None`; `AMBIENT_FACTORS`, `CORE_FACTORS`, `GROUPED_TWO`, `VDE_GROUP2` | `aicad.parts.ampacity` | 2 |
| `CableSpec.amps`, `.amps_base`, `.amps_source`, `.loaded_cores()`; `Terminal.wire`, `.wire_source`; `JST_VH`, `FERRULE_075`, `FERRULE_10`; `awg_mm2(awg)` | `aicad.parts.cable_data` | 2 |
| `Socket(name, rating, volts, wire, takes, mate, pitch, poles, per_pole, at, rating_source, source, what)`; `Socket.holds(terminal, mm2) -> str \| None`; `SOCKETS`, `socket(name)` | `aicad.parts.elec_data` | 2 |
| `SwitchSpec`, `SupplySpec`, `DriverSpec`, `ControllerSpec`; `SWITCHES`, `SUPPLIES`, `DRIVERS`, `CONTROLLERS`; `switch()`, `supply()`, `driver()`, `controller()`; `SupplySpec.derate(ambient)` | `aicad.parts.elec_data` | 3 |
| `ToolSpec.volts`; `DC52_500W` (100V), `DC52_500W_48V` | `aicad.parts.tool_data` | 3 |
| `LimitSwitch(name, *, wiring="nc", adjusted=False)`, `SwitchCase`, `SwitchActuator`; `PowerSupply(name)`, `StepperDriver(name)`, `SpeedController(name)`; `BoardPort(name, at, facing, socket, power, source)`, `BoardSpec.ports` | `aicad.parts.elec`, `aicad.parts.drive_data` | 4 |
| `Cable(..., terminals=(None, None))`; `Cable.terminal_at(i)` | `aicad.parts.cables` | 5 |
| `Circuits`, `Circuit(source, cables, loads, volts, kind)`, `Load(port, amps, rule, source)`, `Current(amps, rule, source, given)`, `Draw(port, amps, watts, loads)`; `circuits(root) -> Circuits`; `Circuits.current(cable)`, `.draw(port)`, `.of(cable)`, `.signals()`; `SIGNAL_AMPS` | `aicad.parts.circuits` | 5 |
| `circuits_for(root)` (the per-run memo) | `aicad.kernel.measure` | 5 |
| `Link(cable, end, kind, name, rating, amps, fits, source, why)`; `links(cable, circ, *, ambient=40) -> list[Link]`; `cables_ok(machine, *, by=(), down="-z", ambient=40)`; code `cable-fit` | `aicad.parts.links`, `aicad.parts.cable_checks` | 6 |
| `ElectricsOk`, `ElectricsRule(machine, rule, subject, ambient, margin, rated)`; `electrics_ok(machine, *, ambient=40, margin=None, rated="list")`; `RULES = ("supply", "volts", "fed", "wired", "rated")`; codes `limit-no`, `driver-current`; `measure_electrics` | `aicad.parts.electrics`, `aicad.kernel.electrics` | 7 |
| `Trips(switch, slide, end, striker, speed, accel, pull_off, seek_only)`; `mech.trips(switch, slide, end, *, striker=None, speed=None, accel=None, pull_off=1*mm, seek_only=False)`; `RigidSweep.pressed`; `measure_trips`, `depression(line, shapes, poses)` | `aicad.kits.mech.trips`, `aicad.kits.mech.checks`, `aicad.kernel.trips` | 8 |
| `power_table(root, circ, records) -> str`; `<root>.power.tsv` | `aicad.kernel.cable_export` | 9 |
| `electrics_text()`; topic `electrics`, `ELECTRICS_URI = "aicad://reference/electrics"` | `aicad.parts.elec_help`, `aicad.help_pages`, `aicad.mcp_server` | 10 |

---

### Task 1: Volts, `Power` and `port(power=)` (model: sonnet)

Spec §1 (units), §2; Decisions 1 to 5. Nothing reads `power=` yet: this task gives the unit, the value and the port field, each refusing at the user's line.

**Files:**
- Create: `src/aicad/core/power.py`.
- Modify:
  - `src/aicad/core/units.py`: `"voltage"` after `"current"` (`:63`), `V` beside `W` and `A` (`:368`), `_EXAMPLE` (`:385`) gains `V`'s example;
  - `src/aicad/core/part.py`: `Port.power` (last field, default `None`), `Part.port(..., power=None)`, the forwarded port keeping its child's `power` (`:1408`), `_export` refusing `power=` (`:1433`);
  - `src/aicad/__init__.py`: `V`, `Power`;
  - `src/aicad/kits/mech/sizing.py`: `drives(supply=)` takes a voltage Quantity, read as its number of volts (`:220`);
  - `src/aicad/diagnostics.py`: `bad-power`; main spec §4.2.
- Create (tests): `tests/test_w3_power.py`, `tests/test_fuzz_w3_power.py`.
- Run also: `tests/test_codes.py`, `tests/core/test_units.py`, `tests/core/test_ports.py`, `tests/mech/test_g2b_drives.py`, `tests/test_meta.py` (each name checked with `ls tests/core tests/mech` first; where a file is named differently, the nearest existing file for units, ports and drives).

**Interfaces:**
- *Consumes:* `Quantity`, `value_text`, `caller_source`, `ModelError`.
- *Produces:* `V`; `Power` and its three constructors (Names table); `Power.window -> tuple[Quantity, Quantity] | None`; `Port.power`; `Part.port(power=)`.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_w3_power.py`:

````python
"""W3 Task 1 (spec §1 units, §2; Decisions 1-5): volts as a unit, Power's three forms and their refusals, a port's
power=, forwarded like hardware and refused on an export."""
import pytest

from aicad import A, Assembly, Box, Part, Power, V, W, mm
from aicad.core.graph import ModelError


def test_volts_times_amps_is_watts_and_back():
    p = 48 * V * (7.3 * A)
    assert p.dim == "power" and p.to("W") == pytest.approx(350.4)
    assert (350 * W / (48 * V)).dim == "current"
    assert str(24 * V) == "24V"


def test_the_three_forms_carry_their_fields():
    out = Power.out(48 * V, 7.3 * A)
    assert out.role == "out" and out.volts == 48 * V and out.amps == 7.3 * A
    into = Power.into((20 * V, 45 * V), feeds=["motor"], share=0.67)
    assert into.role == "into" and into.window == (20 * V, 45 * V) and into.share == 0.67
    one = Power.into(24 * V, amps=0.5 * A)
    assert one.window == (24 * V, 24 * V)
    sig = Power.signal("in", volts=3.3 * V, supply=5 * V, form="logic")
    assert sig.role == "signal_in" and sig.supply == 5 * V


@pytest.mark.parametrize("make, field, example", [
    (lambda: Power.out(48, 7.3 * A), "volts", "Power.out(48*V, 7.3*A)"),
    (lambda: Power.out(48 * V, -1 * A), "amps", "7.3*A"),
    (lambda: Power.into((45 * V, 20 * V)), "volts", "(20*V, 45*V)"),
    (lambda: Power.into(24 * V, amps=1 * A, watts=24 * W), "amps", "amps= or watts="),
    (lambda: Power.into(24 * V, share=1.5), "share", "share=0.67"),
    (lambda: Power.into(24 * V, efficiency=0), "efficiency", "efficiency=0.89"),
    (lambda: Power.signal("sideways"), "direction", '"in" or "out"'),
    (lambda: Power.signal("out", form="relay"), "form", '"contact"'),
    (lambda: Power.signal("out", rating=5 * A), "rating", "rating=(5*A, 30*V)"),
])
def test_each_refusal_names_its_field_and_an_example(make, field, example):
    with pytest.raises(ModelError) as err:
        make()
    assert err.value.code == "bad-power"
    assert field in str(err.value) and example in str(err.value), str(err.value)


class Brick(Part):
    def build(self):
        self.body = Box(20 * mm, 10 * mm, 5 * mm)
        self.port("dc_out", self.body.faces(">z"), power=Power.out(24 * V, 2 * A))


class Holder(Assembly):
    def build(self):
        self.brick = Brick()
        self.port("rail", self.brick.port_ref("dc_out"))  # forwarded: keeps the brick's power


def test_a_forwarded_port_keeps_its_childs_power():
    h = Holder()
    h.record()
    assert h.ports["rail"].power == Power.out(24 * V, 2 * A)


def test_an_export_refuses_power():
    class Bad(Assembly):
        def build(self):
            self.brick = Brick()
            self.port("whole", self.brick, power=Power.out(24 * V, 2 * A))

    with pytest.raises(ModelError) as err:
        Bad().record()
    assert "power=" in str(err.value) and "on the child's own port" in str(err.value)


def test_drives_takes_volts():
    from aicad.kits.mech.sizing import _supply_volts
    assert _supply_volts(48 * V) == _supply_volts(48) == 48.0
````

The forwarding spelling (`self.port("rail", self.brick.port_ref("dc_out"))`) and `_supply_volts` follow today's `core/part.py` and `sizing.py`: the implementer checks the forwarding call with `aicad help Part.port` and writes `_supply_volts` as the one helper `drives` already needs.

Create `tests/test_fuzz_w3_power.py`: for any volts in 1 to 400V and amps in 0.01 to 60A, `volts * amps` is a power whose watts are their product to 1e-9, and `Power.into((lo, hi))` accepts exactly the pairs with `0 < lo ≤ hi`.

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_w3_power.py tests/test_fuzz_w3_power.py -q -p no:randomly`. Expected: `ImportError: cannot import name 'Power' from 'aicad'`.

- [ ] **Step 3: Implement.**
  - `_DIMS["voltage"] = ((2, 1, -3, 0, -1), 1e9, "V", "V")`; `V = Quantity(1.0, "voltage")` beside `W`, `A`. `str()` prints `24V`.
  - `Power` is a frozen dataclass; its constructors validate each argument with `value_text` in the message and `caller_source()`, raising `ModelError(..., code="bad-power")` (a new subclass `PowerError(ModelError)` with `code = "bad-power"`). `volts` is a voltage Quantity, a `(low, high)` pair of them, or `None` for `out` only; `amps`, `watts` currents and powers over 0; `share` in (0, 1]; `efficiency` in (0, 1]; `amps` and `watts` exclusive; `rating` a `(current, voltage)` pair; `form` one of Decision 4's.
  - `Port.power` and `Part.port(power=)` as `hardware`: the forwarded port copies its child's unless given, and `_export` refuses it with the sentence `_export` already uses for `hardware=`.
  - `drives`: a `_supply_volts(supply)` helper returns a float from a plain number or a voltage Quantity, refusing anything else with today's message plus "or 48*V".

- [ ] **Step 4: Run them and see them pass,** with the run-also list. Expected: all pass, and no existing test changed.

- [ ] **Step 5: Commit.** `W3 Task 1: volts, Power and port(power=)`, with the attribution lines.

---

### Task 2: Cable-side ratings: conductor amps, terminal sections, sockets (model: sonnet)

Spec §1 (`CableSpec.amps`, `Terminal.wire`, ferrules, the W1 notes, the `socket` kind), §4's data; Decisions 6, 7, 14 and 17. Data only: nothing checks against it until Task 6.

**Files:**
- Create: `src/aicad/parts/ampacity.py`; `src/aicad/parts/elec_data.py` (its `Socket` part: the switch and power rows come in Task 3).
- Modify:
  - `src/aicad/parts/cable_data.py`:
    - `CableSpec.amps: float | None`, `amps_base: int = 30`, `amps_source: Source | None`, and `loaded_cores()` (Decision 7);
    - each row's `amps` (below); `LEAD_23HS22` and `LEAD_17HS19` gain `mm2` from StepperOnline's AWG;
    - `Terminal.wire: tuple[float, float] | None` (mm², low and high) and `wire_source`;
    - new terminals `JST_VH`, `FERRULE_075`, `FERRULE_10`;
    - `PHOENIX_AI`'s note corrected ("opened: no current stated", the research's URL); `GX16_TYPICAL`'s note gains Olimex's "20A /220V" (the 5A stays: the lower of the sellers' spread); `OZ_LEAD`'s note says its URL is gone and the figure is archived;
  - `src/aicad/parts/cable_rules.py`: `RESISTANCE` gains 0.14, 0.25, 0.34, 1.0 and 2.5mm² (Decision 17);
  - `src/aicad/catalog/kinds.py`: a `socket` kind (aliases `terminal block`, `screw terminal`, `header`, `socket`);
  - `src/aicad/catalog/__init__.py`: `elec_data.ITEMS` in `all_items()`.
- Create (tests): `tests/test_w3_cable_ratings.py`, `tests/test_fuzz_w3_ampacity.py`.
- Run also: `tests/parts/test_cable_data.py`, `tests/test_catalog.py`, `tests/test_catalog_discovery.py`, `tests/mech/test_w1_cut_list.py`, `tests/test_f1_cuts.py`, `tests/test_meta.py` (checked with `ls`; a test that pins a terminal's or cable's full `repr` is listed and its pin extended, never loosened).

**The rows** (every value from `Power and wiring ratings.md` unless marked fetched):

| row | amps (base °C) | source |
|---|---|---|
| `CF5_4G075` | 12 (30) | igus CF5 2015 |
| `CF130UL_4G05` | 10 (30) | igus CF130.UL 2014 |
| `CF9_3X014`, `CF9_INI_4X034`, `CF9_4X05` | fetched: igus CF9 "Electrical values"; else VDE group 2: 2, 6, 9 (30) | Decision 6 |
| `CF10_4X025C`, `CF10_4X05C`, `CF10_4G15C` | fetched: igus CF10; else VDE group 2: 4.5, 9, 18 (30) | Decision 6 |
| `LAPP_SERVO_FD796CP_4G15` | VDE group 2: 18 (30), labelled (LAPP's own table not read) | Decision 6 |
| `LAPP_UNITRONIC_FDCP_2X2X025` | VDE group 2: 4.5 (30), labelled | Decision 6 |
| `LEAD_23HS22`, `LEAD_17HS19` | VDE group 2 at the fetched AWG's section | Decision 6 |

| terminal | `wire` (mm²) | source |
|---|---|---|
| `JST_XH` | 0.05 to 0.33 (AWG 30 to 22) | `DIGIKEY_XH` |
| `JST_PH` | fetched: JST ePH's AWG range | JST ePH |
| `JST_VH` (new: 3.96mm, rating 7.0 shrouded with AWG 18; pins any) | 0.33 to 1.31 (AWG 22 to 16) | JST eVH |
| `MICROFIT_3` | fetched: Molex Micro-Fit's AWG range | Molex |
| `HARWIN_254`, `GX16` | `None` (not published: the fit is "not checked") | |
| `FERRULE_05`, `FERRULE_075`, `FERRULE_10`, `FERRULE_15` | exactly 0.5, 0.75, 1.0, 1.5 (Decision 10) | Phoenix AI (075 and 1 fetched) |

AWG to mm² by the research's table (AWG 16 1.31, 18 0.823, 20 0.519, 22 0.327, 24 0.205, 26 0.128, 30 0.0509: PowerStream), through `awg_mm2(awg)`.

| socket (`Socket`) | rating (A, V) | `wire` mm² | takes | pitch, poles | source |
|---|---|---|---|---|---|
| `KF301_508` | 16, 300 | 0.33 to 2.08 (AWG 22 to 14) | ferrules to 1.5 | 5.0, 2 (also 3) | KEFA via HQonline (distributor) |
| `BLOCKMASTER_508` | 15, 300 | 0.05 to 3.31 (AWG 30 to 12) | ferrules to 2.5 | 5.08, 2 | BlockMaster |
| `DG381A_35` | 10, 130 (IEC) | 0.2 to 1.0 | ferrules to 1.0 | 3.5, 2 | Degson |
| `PT_25` | 24 at 2.5mm², 800 | 0.14 to 4 | ferrules 0.14 to 2.5 | 5.2, 1 | Phoenix 3209510 |
| `UT_25` | 24 at 2.5mm², 1000 | 0.14 to 4 | ferrules 0.14 to 2.5 | 5.2, 1 | Phoenix 3044076 |
| `WAGO_221_413` | 32, 450 | 0.14 to 4 | bare or ferrule | 3 | WAGO |
| `JST_XH_HEADER` | 3, 250 | 0.05 to 0.33 | `mate=JST_XH` | 2.5, any | `DIGIKEY_XH` |
| `JST_VH_HEADER` | 10 with AWG 16 (standard), 250 | 0.33 to 1.31 | `mate=JST_VH` | 3.96, any | JST eVH |
| `JST_PH_HEADER` | 2, 100 | as `JST_PH` | `mate=JST_PH` | 2.0, any | JST ePH |
| `MINIFIT_JR_HEADER` | 13 per circuit with HCS on AWG 16 (the table by circuits not reached: no derating, noted) | AWG 24 to 16 | `mate=MINIFIT_JR` (a terminal row added with it) | 4.2, any | Molex 39-01-2180 |
| `MW_BARRIER` | `None`: the port's rating (Decision 14) | fetched: Mean Well's LRS installation sheet; else `None` | ring or fork, or ferrule | 9.5 (fetched; else `None`), 9 | Mean Well LRS-350 |
| `BLOCK_508_DEVICE` | `None`: the port's rating (Decision 14) | fetched with the DM556 | ferrules to 1.5 | 5.08, 4 or 6 | Leadshine DM556 (Task 3 fills) |

`Micro-Fit` and `PH` headers are rows only if their fetch succeeds; otherwise they are left out and named in the report. The research names "UT 4"; the sourced row is UT 2,5 (the spec's "UT 4" is a slip, reported in the close).

**Interfaces:**
- *Consumes:* `Source`, `sourced`, `_BoughtIn`, `CableSpec`, `Terminal`, the catalogue's `ITEMS` habit.
- *Produces:* `Rating`, `rated_amps`, the tables; `CableSpec.amps`/`amps_base`/`amps_source`/`loaded_cores()`; `Terminal.wire`; `Socket` and `Socket.holds(terminal, mm2) -> str | None` (None: it holds; else the reason, naming the fix); `SOCKETS`, `socket(name)`.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_w3_cable_ratings.py`:

````python
"""W3 Task 2 (spec §1, §4 data; Decisions 6, 7, 14, 17): each conductor's amps with its source and base, derating by
ambient, cores and grouping, each terminal's sections, the sockets and what they hold."""
import pytest

from aicad.parts.ampacity import AMBIENT_FACTORS, GROUPED_TWO, rated_amps
from aicad.parts.cable_data import CABLES, TERMINALS, awg_mm2
from aicad.parts.elec_data import SOCKETS, socket


def test_cf5_at_forty_is_the_researchs_ten_point_four():
    r = rated_amps(CABLES["CF5_4G075"], ambient=40)
    assert r.amps == pytest.approx(12 / 1.15, abs=0.01)
    assert "igus CF5" in r.source.title and "30°C" in r.basis and "Kollmorgen" in r.basis


def test_below_thirty_takes_no_credit_and_past_sixty_is_not_rated():
    spec = CABLES["CF5_4G075"]
    assert rated_amps(spec, ambient=20).amps == pytest.approx(12)
    assert rated_amps(spec, ambient=65) is None


def test_grouping_and_cores_multiply():
    spec = CABLES["CF5_4G075"]
    alone = rated_amps(spec, ambient=40).amps
    assert rated_amps(spec, ambient=40, grouped=GROUPED_TWO).amps == pytest.approx(alone * 0.8)
    assert rated_amps(spec, ambient=40, loaded=7).amps == pytest.approx(alone * 0.65)


def test_every_row_has_amps_and_a_named_basis():
    for spec in CABLES.values():
        r = rated_amps(spec, ambient=30)
        assert r is not None and r.amps > 0, spec.name
        assert r.source.url, spec.name  # every rating carries its URL


def test_a_small_section_takes_vde_group_two_labelled():
    r = rated_amps(CABLES["CF9_3X014"], ambient=30)
    assert r.amps > 0 and ("VDE 0298-4" in r.basis or "igus CF9" in r.source.title)


def test_ferrules_take_exactly_their_size_and_xh_its_awg_range():
    assert TERMINALS["FERRULE_15"].wire == (1.5, 1.5)
    lo, hi = TERMINALS["JST_XH"].wire
    assert lo == pytest.approx(awg_mm2(30)) and hi == pytest.approx(awg_mm2(22))
    assert not (lo <= 0.5 <= hi)  # a 0.5mm² core does not fit an XH crimp (Decision 15)
    vlo, vhi = TERMINALS["JST_VH"].wire
    assert vlo <= 0.5 <= vhi and TERMINALS["JST_VH"].rating == 7.0


def test_a_socket_says_what_it_holds_and_names_the_fix():
    block = socket("KF301_508")
    assert block.holds(TERMINALS["FERRULE_15"], 1.5) is None
    why = socket("JST_XH_HEADER").holds(TERMINALS["FERRULE_15"], 1.5)
    assert "JST_XH" in why and "FERRULE_15" in why
    why = block.holds(TERMINALS["FERRULE_15"], 2.5)
    assert "2.5mm²" in why and "BLOCKMASTER_508" in why  # the socket that does take it


def test_the_w1_notes_are_corrected_not_quietly_changed():
    from aicad.parts import cable_data as cd
    assert "no current" in cd.PHOENIX_AI.note
    assert "20A" in cd.GX16_TYPICAL.note and TERMINALS["GX16"].rating == 5.0
    assert "archived" in cd.OZ_LEAD.note


def test_the_socket_kind_is_found():
    from aicad.catalog import lookup
    names = {i.name for i in lookup("terminal block")}
    assert {"KF301_508", "PT_25"} <= names
    assert set(SOCKETS) <= {i.name for i in lookup("socket")}
````

Create `tests/test_fuzz_w3_ampacity.py`: for every cable row and any ambient `a1 ≤ a2` in 0 to 70°C, any `loaded` in 1 to 61 and `grouped` in {1.0, 0.8}, `rated_amps` at `a2` is `None` or at most that at `a1` (spec §10.2, "monotone in ambient"); more loaded cores never raises it; and `Socket.holds` returns `None` for a ferrule exactly when its size lies in the socket's `wire` and under its ferrule limit.

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_w3_cable_ratings.py tests/test_fuzz_w3_ampacity.py -q -p no:randomly`. Expected: `ModuleNotFoundError: No module named 'aicad.parts.ampacity'`.

- [ ] **Step 3: Fetch, then implement.**
  - **Fetch first** (Global Constraints): igus CF9 and CF10 "Electrical values" pages (the CF9 and CF10 product datasheets; the research's CF5, CF130.UL and CF30 links show the page's form); StepperOnline's 23HS22-2804S and 17HS19-2004S1 drawings for the lead AWG; JST ePH and Molex Micro-Fit for their AWG ranges; Phoenix's AI 0,75 and AI 1 product PDFs (the 1200104 page's form); mycableengineering's IEC 60228 class 5 table; Mean Well's LRS installation sheet for the barrier strip's pitch and wire range. Each value's `Source` carries its URL and date.
  - **`ampacity.py`:** `Rating(amps, base, source, basis)`; `rated_amps(spec, *, ambient=40, loaded=None, grouped=1.0)`: the spec's `amps` at `amps_base`, else `VDE_GROUP2[mm2]`, else `None`; the ambient factor by linear interpolation in `AMBIENT_FACTORS` (Decision 7), scaled by the base's own factor; `CORE_FACTORS` from 5; `grouped` multiplied. `basis` reads e.g. "igus CF5 at 30°C x 1.00/1.15 (Kollmorgen, 40°C) x cores 1 x grouped 1".
  - **`Terminal.wire`** validated as a `(low, high)` pair of numbers with `0 < low ≤ high`, naming `wire=(0.14, 1.5)`.
  - **`Socket(_BoughtIn)`**, `kind = "socket"`: `rating` (amps per contact, or `None`), `volts`, `wire`, `takes` (`"ferrule"` with a `ferrule_max`, or a `mate` terminal), `pitch`, `poles`, `per_pole = 1`, `at` (the section the rating is stated at, or `None`), `rating_source`, `source`, `what`; validated as `Terminal` is. `holds(terminal, mm2)` returns `None` or a sentence naming the socket, the terminal, the section and the catalogue socket that does take it (the smallest-pitch row whose `wire` and `takes` hold it).
  - **`RESISTANCE`** gains the fetched sizes, each with the table's URL in `IEC_60228`'s source.

- [ ] **Step 4: Run them and see them pass,** with the run-also list. The W1 cut list is unchanged byte for byte (`test_w1_cut_list.py`).

- [ ] **Step 5: Commit.** `W3 Task 2: conductor amps, terminal sections and sockets`, with the attribution lines.

---

### Task 3: The switch and power rows; the spindle's volts (model: sonnet)

Spec §1's four kinds and `ToolSpec.volts`; Decisions 18, 20, 29 (the curve). Data only.

**Files:**
- Modify:
  - `src/aicad/parts/elec_data.py`: `SwitchSpec`, `SupplySpec`, `DriverSpec`, `ControllerSpec`, their rows and lookups; `BLOCK_508_DEVICE` filled from the DM556 fetch;
  - `src/aicad/parts/tool_data.py`: `ToolSpec.volts: Quantity | None = None`; `DC52_500W` at 100V with both sources; new `DC52_500W_48V`;
  - `src/aicad/catalog/kinds.py`: `KIND_QUERIES` for `limit_switch` (endstop, microswitch, limit switch, proximity sensor, homing sensor), `power_supply` (psu, power supply, smps), `stepper_driver` (stepper driver, driver), `speed_controller` (spindle controller, pwm controller, governor, speed controller); the limit switch leaves `NOT_YET`.
- Create (tests): `tests/test_w3_elec_rows.py`, `tests/test_fuzz_w3_derating.py`.
- Tests, edited: `tests/test_catalog.py` (a test that pins `NOT_YET`'s first entry: its expected list loses the limit switch, the reason in the commit), `tests/parts/test_tool_data.py` (the DC52 row's new field; checked with `ls`).
- Run also: `tests/test_catalog_discovery.py`, `tests/test_f1_bom.py`, `tests/parts/test_tools.py`.

**The rows** (each value from the research's tables, its URL in its `Source`):
- **Switches** (`Limit switches and homing.md`, first table): SS-5GL, SS-5GL13, SS-5GL2; D2F (`pt` from Omron), D2F-L, D2F-L2, D2F-L3; V-15-1C25 (`pt` none tabled: its `fp` "not published", the row usable by `trips` only with a given `fp=`), V-155-1C25 (PT 1.6), V-156-1C25 (PT 4.0), V-153-1C25 (PT 9.0, OP +2.6/−3.2: `op_tol` takes the larger, 3.2, labelled); D2HW hinge, long hinge and simulated roller (IP67, M3 tap or 2.4 posts); E2E-X4MD1 (`sn` 4, `sa` 3.2 published, 2-wire, residual 3V, supply 10 to 30V, H ≤ 15%); LJ12A3-4-Z/BX (`sn` 4 on steel, `sa` 3.2, supply 6 to 36V, NPN NO, hysteresis "not published: 0.2·sn by IEC 60947-5-2", length 60 with the 64 conflict noted); EE-SX670 (slot 5, differential 0.025, 5 to 24V NPN); TCST2103 (gap 3.1, aperture 1). Body heights the research could not label are "assumed:" with the reseller's figure (TME for D2F). The SS-5GL row's DC rating is "none published (SS-5F: 5A 30VDC)". KW12-3 is not a row (the spec): `aicad catalog "KW12"` points to the template for a switch of your own.
- **Supplies** (`Power and wiring ratings.md`, "Supplies"): LRS-350-24, LRS-350-48, LRS-600-24, LRS-600-48, RSP-500-48, SE-600-48: volts, amps, watts, efficiency, overload range and mode, peak (LRS-350: 150% for 1s), inrush, input current, outline, threads, cooling and range. **Fetched:** each family's derating curve, read by eye to the grid as `(°C, fraction)` points (`derate`), and the LRS-50-12 and LRS-50-24 sheets (Decision 35, 36), all values from them. The LRS-350's holes: 150 x 50mm, "inferred from callouts (32.5 + 150 + 32.5 = 215)". The LRS-350-48's protection reads "hiccup" from the family's table with the research's "latch off (unsure)" in the note.
- **Drivers:** DM556 (input 20 to 45V, the table's; "+20 to +50V" in its text, noted), DM542, DM556T (20 to 50V; 1.8 to 5.6A peak); `share = 0.67` (Gecko G201X, rev 5), Leadshine's 50 to 70% in the note. **Fetched:** the DM556's outline and holes (Leadshine's manual, the research's maker copy) and its terminal blocks (`BLOCK_508_DEVICE`), else "assumed:" with a reseller's drawing named.
- **Controllers:** `KIT_GOVERNOR_500W` (AC in; 0 to 100V DC, 6A out; a 0 to 10V input; VXB, a reseller; no size given: "assumed:" with its basis, a 52mm-spindle kit's box from the listing photos is not a basis, so the outline is the generic PWM board's cased 145 x 91 x 41 labelled "assumed: no size published; the cased PWM board's"); `PWM_10_50V_40A` (10 to 50V, 40A rated, the lower of 40 and 60; a knob only, no external input; cased 145 x 91 x 41, Gotronik).
- **`DC52_500W`** keeps its name and power, gains `volts=100*V` with the kit's sources (Tindie "work Voltage:100V DC"; VXB's governor), and its note gives the Maker Forums report (5000 of 12000rpm at 48V). **`DC52_500W_48V`** is the same body at `volts=48*V`, sourced to the listing titles (Walmart, ManoMano: "snippet titles only"), its torque 0.6N·m from the title.

**Interfaces:**
- *Consumes:* Task 2's `Socket`, `_BoughtIn`, `Source`.
- *Produces:* the four specs and their lookups (`switch("D2HW_ROLLER")`, `supply("LRS-350-48")`, `driver("DM556")`, `controller("KIT_GOVERNOR_500W")`), each refusing an unknown name with the list and a template for one of your own; `SupplySpec.derate(ambient) -> (fraction, basis)`; `SwitchSpec.pretravel`, `.op_window()`; `ToolSpec.volts`.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_w3_elec_rows.py`. It asserts, for one row of each kind, every field against the research's table (SS-5GL: OP 8.8 ± 0.8, OT 1.0, MD 1.0, FP 13.6, no DC rating; D2HW long hinge: 13.3 ± 0.8, OT 2.5, MD 0.8, FP 15.5, IP67; LJ12A3: sn 4, sa 3.2, factors aluminium 0.4; LRS-350-48: 48V, 7.3A, 350.4W, 89%, 150% for 1s, 215 x 115 x 30; DM556: 20 to 45V, 0.5 to 5.6A, share 0.67; the governor: 100V, 6A, "0-10V" input), and that every row's every numeric field carries a `Source` with a URL. It asserts:
  - `supply("LRS-350-48").derate(25)[0] == 1.0` and that `derate` is non-increasing over 25 to 70°C;
  - `tool("DC52_500W").volts == 100 * V` and `tool("DC52_500W").power_in / tool("DC52_500W").volts` is 5.0A to 0.05;
  - `"Maker Forums" in tool("DC52_500W").source.note` and `tool("DC52_500W_48V").volts == 48 * V`;
  - each new kind found by its spec's names (`lookup("limit switch")`, `"psu"`, `"stepper driver"`, `"speed controller"`), and `lookup("driver")` lists the stepper drivers before the screwdrivers;
  - `NOT_YET` has no limit switch;
  - an unknown name refuses naming the template (`SwitchSpec(name="MY_SWITCH", family="lever", op=..., op_tol=..., ot=..., md=..., fp=..., source="its datasheet")`).

  Create `tests/test_fuzz_w3_derating.py`: for every supply row with a curve, `derate` is non-increasing in ambient over 0 to 80°C, `1.0` at or below the curve's first point, and `None` (not rated) past its last.

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_w3_elec_rows.py tests/test_fuzz_w3_derating.py -q -p no:randomly`. Expected: `ImportError: cannot import name 'SwitchSpec'`.

- [ ] **Step 3: Fetch, then implement** the rows as listed, each spec validated at your line as W1's are. Order `lookup`'s results by kind relevance so `"driver"` lists `stepper_driver` rows first (`KIND_QUERIES`' order; no change to substring matching).

- [ ] **Step 4: Run them and see them pass,** with the run-also list and the two edited files. F1's BOM tests pass unchanged: no model uses the rows yet.

- [ ] **Step 5: Commit.** `W3 Task 3: switch, supply, driver and controller rows; the spindle's volts`, with the attribution lines and the `NOT_YET` re-pin's reason.

---

### Task 4: The parts; the board, motor, spindle and servo ports (model: opus)

Spec §1 (`BoardSpec` ports), §2 (the catalogue's `power=`), §3; Decisions 19, 20, 21.

**Files:**
- Create: `src/aicad/parts/elec.py`.
- Modify:
  - `src/aicad/parts/drive_data.py`: `BoardPort`, `BoardSpec.ports: tuple[BoardPort, ...] = ()`; `MKS_DLC32`'s and `EIBOTBOARD`'s ports;
  - `src/aicad/parts/boards.py`: a port per `BoardPort`, its `Socket` as hardware, its `power=`;
  - `src/aicad/parts/motors.py`: `Nema`'s `lead` gains `power=Power.into(None, amps=<winding current>)`;
  - `src/aicad/parts/tools.py`: `Spindle`'s `lead` gains `power=Power.into(volts, watts=power_in)` where the spec gives volts;
  - `src/aicad/parts/servos.py`: `Servo`'s `lead` gains `power=Power.into(<window>, amps=<stall current>)` where `ServoSpec` gives one (it has none today: the SG90's 4.8 to 6V and its stall current are fetched with the EiBotBoard in Task 12; until then `Servo`'s lead stays without `power=`, and Task 12 adds it);
  - `src/aicad/parts/__init__.py`: the new parts.
- Create (tests): `tests/test_w3_elec_parts.py`.
- Run also: `tests/parts/test_boards.py`, `tests/parts/test_motors.py`, `tests/parts/test_tools.py`, `tests/test_f1_bom.py`, `tests/test_f1_shop_frame.py` (checked with `ls`).

**Interfaces:**
- *Consumes:* Tasks 1 to 3; `Part`, `Assembly`, `Holes`, `Box`; F1's `supplied_with`.
- *Produces:*
  - `LimitSwitch(name, *, wiring="nc", adjusted=False)`: an `Assembly` of `case` (`SwitchCase`) and, for a lever, roller or plunger, `actuator` (`SwitchActuator`). Ports `mount`, `actuator`, `contacts`. `.spec`, `.wiring`, `.adjusted`;
  - `PowerSupply(name)`: ports `mount`, `dc_out` (`Power.out(volts, amps)`, `MW_BARRIER`), `ac_in` (`Power.into((90*V, 264*V), ac=True)` from the row's input window);
  - `StepperDriver(name)`: `mount`, `dc_in` (`Power.into(window, feeds=["motor"], share=0.67)`), `motor` (`Power.out(None, peak, set_by="motor")`), `control` (`Power.signal("in", form="logic")`);
  - `SpeedController(name)`: `mount`, `spindle` (`Power.out(volts, amps)`), `control` (`Power.signal("in", form="analog", volts=(0*V, 10*V))` for the governor; a knob-only board has none), and `dc_in` or `ac_in` by its row;
  - `BoardPort(name, at, facing, socket, power, source)`.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_w3_elec_parts.py`:

````python
"""W3 Task 4 (spec §3; Decisions 19-21): a limit switch is a case and its actuator, the actuator its swept envelope
and supplied with the case; the supply, driver and controller carry their ports' power; the DLC32's ports; a
motor's and a spindle's lead carry their load."""
import pytest

from aicad import A, Assembly, V, build, mm
from aicad.parts import Board, LimitSwitch, Nema, PowerSupply, Spindle, SpeedController, StepperDriver
from aicad.parts.drive_data import MKS_DLC32
from aicad.parts.elec_data import switch


def test_a_lever_is_a_case_and_its_actuator():
    s = LimitSwitch("D2HW_LONG_HINGE")
    s.record()
    assert set(s.children) == {"case", "actuator"}
    assert type(s.actuator).supplied_with == "SwitchCase"
    assert s.ports["contacts"].power.role == "signal_out" and s.wiring == "nc"


def test_the_actuator_spans_free_position_to_total_travel():
    r = build(LimitSwitch("SS-5GL"), checks=False)
    spec = switch("SS-5GL")
    tip = r.port_frame("actuator")
    assert tip.origin.z == pytest.approx(spec.fp.to("mm"), abs=0.05)  # the tip at FP, from the holes' plane
    box = r.child("actuator").bbox
    assert box.max.z == pytest.approx(spec.fp.to("mm"), abs=0.05)
    assert box.min.z == pytest.approx((spec.op - spec.ot).to("mm"), abs=0.05)  # total travel: OP less OT


def test_an_inductive_sensor_has_no_actuator_part():
    s = LimitSwitch("LJ12A3-4-Z/BX")
    s.record()
    assert set(s.children) == {"case"} and "actuator" in s.ports  # the face's frame, never exempt


def test_the_supply_and_driver_ports():
    p = PowerSupply("LRS-350-48")
    p.record()
    assert p.ports["dc_out"].power.volts == 48 * V and p.ports["dc_out"].power.amps == 7.3 * A
    assert p.ports["ac_in"].power.ac
    d = StepperDriver("DM556")
    d.record()
    assert d.ports["dc_in"].power.share == 0.67 and d.ports["motor"].power.set_by == "motor"


def test_the_governor_takes_zero_to_ten_volts():
    g = SpeedController("KIT_GOVERNOR_500W")
    g.record()
    assert g.ports["control"].power.form == "analog"
    assert g.ports["spindle"].power.volts == 100 * V and g.ports["spindle"].power.amps == 6 * A


def test_the_dlc32_has_its_three_limit_inputs():
    names = {p.name for p in MKS_DLC32.ports}
    assert {"dc_in", "x_limit", "y_limit", "z_limit", "spindle"} <= names
    b = Board(spec=MKS_DLC32)
    b.record()
    lim = b.ports["x_limit"].power
    assert lim.volts == 3.3 * V and lim.supply == 5 * V and not lim.shared


def test_a_motors_lead_draws_its_winding_current():
    m = Nema(23)
    m.record()
    assert m.ports["lead"].power.amps == m.spec.torque.current  # spelling checked against motors.py


def test_a_spindles_lead_draws_its_power_at_its_volts():
    s = Spindle("DC52_500W")
    s.record()
    p = s.ports["lead"].power
    assert p.window == (100 * V, 100 * V) and p.watts == s.spec.power_in


def test_the_bom_buys_the_case_and_the_actuator_comes_with_it():
    class Bench(Assembly):
        def build(self):
            self.sw = LimitSwitch("D2HW_ROLLER")

    from aicad.kernel.fab_bom import bom_rows
    r = build(Bench(), checks=False)
    rows, _ = bom_rows(r, r.profile)
    [case] = [x for x in rows if "D2HW" in x.designation and not x.comes_with]
    assert any(x.comes_with == case.id for x in rows)
````

Helper spellings (`r.port_frame`, `r.child(...).bbox`, `m.spec.torque.current`) follow the existing part tests (`tests/parts/test_motors.py`, `tests/test_f1_shop_frame.py`); the implementer uses whichever spelling those files use.

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_w3_elec_parts.py -q -p no:randomly`. Expected: `ImportError: cannot import name 'LimitSwitch'`.

- [ ] **Step 3: Fetch, then implement.**
  - **The DLC32's ports** (Decision 21): fetch the makerbase GitHub BOM or PCB file (the V2.1_003 folder the research read) for the limit headers' family and positions, the power input's connector, the spindle output's form (PWM or 0 to 10V) and its level, and the external-driver step/dir pins. Each port's `at` is from the PCB file or "assumed: placed on the edge the pin sheet shows". **If the spindle output is PWM only,** say so in the report: Task 11 then needs a PWM to 0-10V stage (its contingency).
  - **`LimitSwitch`:** origin at the mounting face, its holes through the case (`Holes` with the row's screw as hardware), +z out of the mounting face; the case a box of the row's body; the actuator a box from TTP (`op − ot`) to FP across the lever's width (a roller's width where given), its contact line at the case's lever side (Decision 22); `contacts` on the terminal end with its `Socket` (a quick-connect or PCB pin row, sourced or "assumed").
  - **The power parts:** body boxes of the row's outline; the `mount` port on the mounting face's tapped holes, their screw from the row's thread; terminal ports on the terminal face, positions "inferred" or "assumed" as Decision 20.
  - **Lead ports:** `Nema` and `Spindle` add `power=` where the spec has the figure; a spindle without `volts` keeps none.

- [ ] **Step 4: Run them and see them pass,** with the run-also list. No router or plotter number changes: the examples do not use the new parts yet, and the leads' `power=` changes nothing until a circuit has a source (Measured 4).

- [ ] **Step 5: Commit.** `W3 Task 4: the switch, supply, driver and controller parts; electrical ports`, with the attribution lines.

---

### Task 5: Circuits, `Cable(terminals=)` and socket ports (model: opus)

Spec §2 ("Circuits"); Decisions 3, 8 to 13. The walk is read by Tasks 6, 7 and 9; `cable_current` reads it here, so a cable whose circuit has a source takes the circuit's current from this task on.

**Files:**
- Create: `src/aicad/parts/circuits.py`.
- Modify:
  - `src/aicad/parts/cables.py`: `Cable(..., terminals=(None, None))`, validated (`bad-cable`); `Cable.terminal_at(i)` (Decision 10); `end_sense` and `_same`'s callers skip a `Socket` port (Decision 9);
  - `src/aicad/kernel/cable_checks.py`: `end_terms` (`:778`) reads `terminal_at`; `_joined` (`:800`) skips socket ports; `cable_current` (`:828`) asks the walk first, then today's rules for a cable on no powered circuit;
  - `src/aicad/kernel/measure.py`: `circuits_for(root)`, memoised per root in a `ContextVar` set by `run_checks` (as `_FACTS`).
- Create (tests): `tests/test_w3_circuits.py`, `tests/test_fuzz_w3_circuits.py`.
- Run also: `tests/mech/test_w1_cables.py`, `tests/mech/test_w1_cut_list.py`, `tests/test_f1_cuts.py`, `tests/kernel/test_cable_checks.py` (checked with `ls`; the W1 cable tests that pin a junction's or terminal's behaviour pass unchanged).

**Interfaces:**
- *Consumes:* Task 1's `Power`; Task 2's `Socket`, `Terminal.wire`; Task 4's parts; `model_cables`, `port_origin`.
- *Produces:*
  - `circuits(root) -> Circuits`, pure, from the recorded tree;
  - `Circuits.of(cable) -> Circuit | None`, `.current(cable) -> Current | None`, `.draw(port) -> Draw`, `.signals() -> list[Circuit]`, `.refusals` (each a `ModelError` text naming its cables or ports, raised by the checks that read the walk, never at record time, so a model with a loop still records and renders);
  - `Circuit(source, cables, loads, volts, kind)` (`kind` `"power"` or `"signal"`), `Load(port, amps, rule, source)`, `Current(amps, rule, source, given)`, `Draw(port, amps, watts, loads)`;
  - `SIGNAL_AMPS = 0.005 * A` with grbl's source (Decision 13);
  - `Cable(terminals=)`, `Cable.terminal_at(i) -> Terminal | None`.

**The walk** (Measured 4's prototype, generalised):
1. Nodes are `port_origin(port)` for every cable end; edges are cables. Components by union-find.
2. In each component, the sources are the ports whose `power.role` is `"out"` or `"signal_out"`. None: the component is a W1 run (no power anywhere: today's rules) or an unfed load (`fed`, Task 7). More than one: refused, naming both ports.
3. The tree from the source: breadth-first over cables; a cable reaching a node already reached closes a loop, refused naming the two cables.
4. A load is a `Power.into` or `"signal_in"` port in the component. Its amps by Decision 3. A pass-through's feeds name its own `out` ports; their circuits are walked first (recursively, a pass-through feeding itself refused), so a driver's draw is `share ×` its motor's current, and a governor's draw on its AC side is "not checked: mains".
5. Each cable's current is the sum of the loads beyond it from the source (the subtree), so a daisy chain carries more nearer the source and a star carries each branch's own.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_w3_circuits.py`, with fixture parts of its own (a `Src(Part)` with `Power.out(24*V, 10*A)` on one `Socket` port, a `Load(Part)` with `Power.into(24*V, amps=...)`, a `Pass(Part)` with `dc_in` `share=0.67` feeding a `motor` out, and a `Nema(23)`):

````python
"""W3 Task 5 (spec §2 circuits; Decisions 3, 8-13): each cable's current from its circuit, on a star, a daisy chain,
a pass-through and a junction; loops and two sources refused naming their cables; terminals= at a socket port."""
import pytest

from aicad import A, Assembly, V, mm
from aicad.parts import Cable
from aicad.parts.circuits import circuits

from tests.w3_fixtures import Load, Pass, Src, motor_on  # a small fixtures module this task adds


def _rec(a):
    a.record()
    return circuits(a)


class Star(Assembly):
    def build(self):
        self.src = Src()
        self.a, self.b = Load(amps=2 * A).at(100 * mm, 0 * mm, 0 * mm), Load(amps=3 * A).at(0 * mm, 100 * mm, 0 * mm)
        self.ca = Cable("CF9_4X05", ends=(self.src.dc_out, self.a.dc_in))
        self.cb = Cable("CF9_4X05", ends=(self.src.dc_out, self.b.dc_in))  # two cables at one socket port


def test_a_star_carries_each_branch_and_the_supply_draws_both():
    star = Star()
    c = _rec(star)
    assert c.current(star.ca).amps == 2 * A and c.current(star.cb).amps == 3 * A
    assert c.draw(star.src.ports["dc_out"]).amps == 5 * A


class Chain(Assembly):
    def build(self):
        self.src = Src()
        self.a = Load(amps=2 * A, through=True).at(100 * mm, 0 * mm, 0 * mm)  # its in and out on one block
        self.b = Load(amps=3 * A).at(200 * mm, 0 * mm, 0 * mm)
        self.c1 = Cable("CF9_4X05", ends=(self.src.dc_out, self.a.dc_in))
        self.c2 = Cable("CF9_4X05", ends=(self.a.dc_in, self.b.dc_in))


def test_a_daisy_chain_carries_more_nearer_the_source():
    ch = Chain()
    c = _rec(ch)
    assert c.current(ch.c1).amps == 5 * A and c.current(ch.c2).amps == 3 * A


def test_a_driver_draws_its_share_of_its_motors_current():
    a = motor_on(Pass, "LEAD_23HS22", junction="JST_VH")
    c = _rec(a)
    motor_amps = a.motor.ports["lead"].power.amps
    assert c.current(a.motor_cable).amps == motor_amps  # through the junction, the lead and the chain cable alike
    assert c.current(a.lead).amps == motor_amps
    assert c.current(a.feed).amps == pytest.approx(0.67 * motor_amps)
    assert "Gecko" in c.current(a.feed).source.title


def test_a_loop_is_refused_naming_its_two_cables():
    class Loop(Star):
        def build(self):
            super().build()
            self.cc = Cable("CF9_4X05", ends=(self.a.dc_in, self.b.dc_in))

    c = _rec(Loop())
    [why] = c.refusals
    assert "loop" in why and ".cc" in why and (".ca" in why or ".cb" in why)


def test_two_sources_are_refused_naming_both_ports():
    class Two(Assembly):
        def build(self):
            self.s1, self.s2 = Src(), Src().at(0 * mm, 200 * mm, 0 * mm)
            self.c = Cable("CF9_4X05", ends=(self.s1.dc_out, self.s2.dc_out))

    [why] = _rec(Two()).refusals
    assert "s1.dc_out" in why and "s2.dc_out" in why


def test_a_given_current_wins_and_the_record_keeps_the_circuits():
    class Given(Star):
        def build(self):
            super().build()
            self.ca.current = 4 * A  # spelled as Cable(current=) in the fixture module

    g = Given()
    cur = _rec(g).current(g.ca)
    assert cur.amps == 4 * A and cur.given and "2A" in cur.rule


def test_terminals_at_a_socket_port_default_to_the_cores_ferrule():
    star = Star()
    star.record()
    assert star.ca.terminal_at(0).name == "FERRULE_05"
    with pytest.raises(Exception) as err:
        Cable("CF9_4X05", ends=(star.src.dc_out, star.a.dc_in), terminals=("JST_XH", None, None))
    assert "terminals=" in str(err.value)


def test_a_w1_cable_with_no_power_keeps_its_rules():
    from tests.w3_fixtures import w1_motor_to_tray
    a = w1_motor_to_tray()
    c = _rec(a)
    assert c.of(a.cable) is None  # no source: cable_current's W1 rules apply, unchanged
````

Create `tests/w3_fixtures.py` (not a test module: the fixtures Tasks 5 to 7 share): `Src`, `Load(amps=, through=False)`, `Pass`, `motor_on(driver_cls, lead, junction)` (a motor, its lead to a junction port, a chain cable to the driver's `motor`, the driver's `dc_in` fed from a `Src`), `w1_motor_to_tray()`.

Create `tests/test_fuzz_w3_circuits.py` (spec §10.2): random trees of 1 to 12 loads under one source (built as fixture assemblies from a Hypothesis-drawn parent list), and a random extra load attached anywhere: **no cable's current and not the source's draw ever falls**, and each cable's current equals the sum of the loads in its subtree.

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_w3_circuits.py tests/test_fuzz_w3_circuits.py -q -p no:randomly`. Expected: `ModuleNotFoundError: No module named 'aicad.parts.circuits'`.

- [ ] **Step 3: Implement** the walk above; `Cable(terminals=)` and `terminal_at` (Decision 10); `end_sense` and `_joined` skipping `Socket` ports; `cable_current` returning the walk's `Current` where `Circuits.of(cable)` is a power circuit, the given `current=` first (Decision 12); `circuits_for(root)` in `measure.py`.

- [ ] **Step 4: Run them and see them pass,** with the run-also list. The router's 7 cables have no source yet (Measured 4), so their currents are today's: `tests/test_router.py`'s current pins are not run here (heavy) but cannot move; Task 6 runs them.

- [ ] **Step 5: Commit.** `W3 Task 5: circuits, terminals= and socket ports`, with the attribution lines.

---

### Task 6: `cables_ok`'s current end to end; the drop; the router's junctions (model: opus)

Spec §4; Decisions 6, 7, 14 to 16. `_current` reads every link a cable's current passes; `resistance` adds the drop. The router's junctions move to `JST_VH`.

**Files:**
- Create: `src/aicad/parts/links.py`.
- Modify:
  - `src/aicad/kernel/cable_checks.py`: `_current` (`:1256`) reads `links`; `_resistance` adds the drop at the cable's current; `CABLE_RULES` unchanged in count (14), so the router's check count holds;
  - `src/aicad/parts/cable_checks.py`: `cables_ok(machine, *, by=(), down="-z", ambient=40)`; `CableRule.ambient`;
  - `src/aicad/check_cache.py`: `CableRule`'s key includes `ambient` and, for `current`, the cables on its circuit (its loads' ports are below the machine, so its subtree key already holds them: checked by a test);
  - `src/aicad/diagnostics.py`: `cable-fit`; main spec §4.2;
  - `examples/router/lib/router_parts.py` and `parts/router.py`: the three junction ports' hardware `JST_XH` to `JST_VH` (`x_join`, `z_join`, `y_join`);
  - `docs/guide/cables.md`: the current rule's links.
- Create (tests): `tests/test_w3_current.py`, `tests/test_fuzz_w3_links.py`.
- Tests, edited: `tests/test_router.py` (the current messages at `:315`, `:508`, `:511`: they now name `JST_VH` and its 7A, and list the conductor; each edit's reason in the commit: "W3: the current rule reads every link, and XH does not hold a 0.5mm² core"), `tests/kernel/test_m2d_lints.py` only if `cable-fit` is a warning (it is not: no edit expected).
- Run also: `tests/test_codes.py`, `tests/test_check_cache.py`, `tests/mech/test_w1_cables.py`, `tests/test_w3_circuits.py`, then `tests/test_router.py` alone.

**The links** (`links(cable, circ, *, ambient=40) -> list[Link]`, in order):
1. **conductor:** `rated_amps(spec, ambient=, loaded=spec.loaded_cores(), grouped=0.8 if another loaded cable rides the same chain else 1)`; over the current: the `cable-current` warning naming the smallest-od catalogue cable whose rating carries it at the same ambient; `None`: "not rated".
2. **each end's terminal:** its `rating` (a housing's), or for a ferrule "passes to its socket" (the spec's Decision 3); then its fit: `Terminal.wire` holds the core's section, else `cable-fit` naming the terminal that does (`FERRULE_15`, `JST_VH`).
3. **each end's socket** (where the port's hardware is a `Socket`): its `rating`, or the port's `Power` amps (Decision 14), or "not rated"; then `Socket.holds(terminal, mm2)`, else `cable-fit`; then its conductors count (Decision 9).
4. **a junction's mate:** at a junction both cables' terminals are the port's; each must hold its own core.

On a signal circuit (Decision 13) only the fits are held; the record says "signal: 5mA (grbl's pull-up)". On a cable with no circuit, today's rules give the current, and the links are read the same way.

`resistance` adds, where the cable has a current and its sections are in `RESISTANCE`: "drop 0.21V at 5.0A, 0.2% of 100V" (Decision 16), an info line in the same record, no new verdict.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_w3_current.py`, on `tests/w3_fixtures.py`'s parts, one fixture per link failing alone (spec §10.1, "`current`'s four links on fixtures, each failing alone, each naming its fix"):
  - `test_the_conductor_over_its_rating_warns_naming_the_cable_that_carries_it`: a 12A load on `CF9_4X05` at 40°C: `cable-current` names `CF5_4G075`'s next size up that carries it (whichever catalogue row the table says), and the record lists the conductor's rating with "igus" or "VDE 0298-4" and "Kollmorgen" in its basis;
  - `test_a_housing_over_its_rating_warns`: 4A through `JST_XH` on a 0.25mm² core: the warning names `JST_VH`;
  - `test_a_socket_over_its_rating_warns_and_a_ferrule_reads_its_socket`: 12A into `DG381A_35` through `FERRULE_10`: names `KF301_508`; the ferrule's link reads "passes to its socket";
  - `test_a_terminal_that_does_not_hold_its_core_fails_cable_fit`: `FERRULE_05` on `CF10_4G15C` fails `cable-fit` naming `FERRULE_15` (spec §1's own example);
  - `test_a_socket_that_does_not_take_the_terminal_fails_cable_fit`: a 1.5mm² ferrule into `JST_XH_HEADER`;
  - `test_too_many_conductors_on_a_socket_fail_cable_fit`: three 4-core cables on a 2-pole block;
  - `test_a_device_port_with_no_block_rating_takes_the_ports_rating`: `MW_BARRIER` on a `PowerSupply`'s `dc_out` reads "the maker's rating of this port" and 7.3A (Decision 14);
  - `test_two_loaded_cables_in_one_chain_take_point_eight`;
  - `test_a_signal_circuit_is_fit_checked_not_rated`;
  - `test_the_drop_is_an_info_line`: "% of" in the resistance record, and its verdict unchanged;
  - `test_ambient_is_an_argument`: `cables_ok(self, ambient=50)` lowers the conductor's rating in the record, and the check cache keys it (two builds, two ambients, two verdicts).

  Create `tests/test_fuzz_w3_links.py` (spec §10.2): for any cable row, terminal, socket and current `i1 ≤ i2` in 0.01 to 40A, **a link that fails at `i1` fails at `i2`**: the verdict is monotone in current; and a fit never depends on the current.

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_w3_current.py tests/test_fuzz_w3_links.py -q -p no:randomly`. Expected: `ModuleNotFoundError: No module named 'aicad.parts.links'`.

- [ ] **Step 3: Implement** `links` (pure) and `_current` over it: the record's `inputs` list every link with `kind`, `name`, `rating`, `amps`, `fits` and `source`; the verdict fails on any `cable-fit`, warns `cable-current` on any over-current, and otherwise passes. `_resistance`'s drop line.

- [ ] **Step 4: Move the router's junctions to `JST_VH`.** Build the router once (`uv run aicad build parts/router.py --only cables_ok --no-skills` in a scratch copy) and read the current records:
  - the three junctions now hold their 0.5mm² cores (`JST_VH` takes AWG 22 to 16); the leads' AWG (Task 2's fetch) must lie in `JST_VH`'s range too, or the report says which lead fails and the task stops;
  - the cut lengths change only if `JST_VH`'s allowance differs from `JST_XH`'s (both `STRIP_TYPICAL`'s 10mm: no change expected); if any changes, the cut-list pins at `tests/test_router.py:360` to `:404` are re-pinned with the reason.
  
  Then run `tests/test_router.py` alone. The three current messages change (listed above); nothing else may.

- [ ] **Step 5: Run them and see them pass,** with the run-also list.

- [ ] **Step 6: Commit.** `W3 Task 6: cables_ok's current reads every link; the router's junctions on JST VH`, with the attribution lines and each re-pin's reason.

---

### Task 7: `electrics_ok` (model: opus)

Spec §5; Decisions 3, 13, 14, 29.

**Files:**
- Create: `src/aicad/parts/electrics.py`, `src/aicad/kernel/electrics.py`.
- Modify:
  - `src/aicad/kernel/measure.py`: `_run_one` dispatches `ElectricsRule` to `measure_electrics` (beside `FeetOk` at `:561`);
  - `src/aicad/check_cache.py`: `ElectricsRule` keyed on its machine's subtree, its `ambient`, `margin` and `rated`;
  - `src/aicad/parts/__init__.py`, `src/aicad/__init__.py`: `electrics_ok`;
  - `src/aicad/diagnostics.py`: `limit-no`, `driver-current` in `ALLOWABLE`; main spec §4.2; `tests/kernel/test_m2d_lints.py`'s pinned set.
- Create (tests): `tests/test_w3_electrics_ok.py`, `tests/test_fuzz_w3_electrics.py`.
- Tests, edited: `tests/kernel/test_m2d_lints.py` (the pinned set gains `limit-no` and `driver-current`).
- Run also: `tests/test_codes.py`, `tests/test_check_cache.py`, `tests/test_w3_circuits.py`, `tests/test_w3_current.py`.

**Interfaces:**
- *Consumes:* `circuits_for(root)`, `links`, the specs' `derate`.
- *Produces:* `electrics_ok(machine, *, ambient=40, margin=None, rated="list")`, a generator of `ElectricsRule(machine, rule, subject, ambient, margin, rated)` declarations, one per rule per subject (each supply, each load, each signal output, and one `rated`), each labelled `electrics_ok(<rule>, <subject>)`; `measure_electrics(node, decl, declared) -> CheckResult`. Refusals (`bad-check-args`): `ambient` a number of °C (not a Quantity), `margin` in [0, 0.9), `rated` `"list"` or `"all"`.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_w3_electrics_ok.py`, each rule failing alone on a fixture and passing on its fix (spec §10.1):
  - `supply`: four 3A loads on an `LRS-50-24` (its fetched rating, about 2.2A) fail, and on an `LRS-350-24` pass; the failing message names the catalogue supply that carries it at the same volts; `margin=0.3` reads Mean Well's 70% in the record; at `ambient=60` the derated rating is lower and the record states the curve's "read by eye" source;
  - `volts`: a `Board(spec=MKS_DLC32)`'s `dc_in` on a 48V supply fails naming a 24V supply ("LRS-50-24") or "a buck converter of your own";
  - `fed`: a `Nema`'s lead cabled to the DLC32's limit header (a signal input) fails "not fed"; a `Spindle` with no controller fails;
  - `wired`: an `LJ12A3-4-Z/BX` on the DLC32's 5V header fails naming its 6 to 36V window and "a 12 or 24V feed"; an `E2E-X4MD1` on a 3.3V input fails naming its 3V residual; two switches on one input fail naming `shared=True`; `LimitSwitch(wiring="no")` warns `limit-no` quoting grbl's wiki; a 2A motor on a 1.25A driver output warns `driver-current`;
  - `rated`: a cable through `GX16` (no wire range) and `HARWIN_254` (no rating) is listed by link, passes by default, fails with `rated="all"` naming each link and its fix;
  - `test_the_mains_input_is_not_checked`: the record of a supply's `ac_in` says "not checked: mains".

  Create `tests/test_fuzz_w3_electrics.py`: adding a load to a fixture's tree never lowers the `supply` rule's draw, and never turns a failing `supply` into a passing one.

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_w3_electrics_ok.py tests/test_fuzz_w3_electrics.py -q -p no:randomly`. Expected: `ImportError: cannot import name 'electrics_ok'`.

- [ ] **Step 3: Implement.** `electrics_ok` reads `circuits(machine)` at declaration time only to know the subjects (pure, cheap: Measured 4); the kernel measures each rule from `circuits_for(root)` and `links`. Every record lists its inputs with their sources and the fix.

- [ ] **Step 4: Run them and see them pass,** with the run-also list.

- [ ] **Step 5: Commit.** `W3 Task 7: electrics_ok`, with the attribution lines.

---

### Task 8: `mech.trips` and `turns`' pressed pairs (model: opus)

Spec §6; Decisions 22 to 28; Measured 2 and 3. The heaviest task: the depression by line, the hard stop by the stroke sweep, and `turns` leaving the actuator to `trips`.

**Files:**
- Create: `src/aicad/kits/mech/trips.py`, `src/aicad/kernel/trips.py`.
- Modify:
  - `src/aicad/kits/mech/checks.py`: `RigidSweep.pressed: tuple = ()`; `_stroke` (`:378`) and `_grid_turns` (`:975`) move a pair with a `SwitchActuator` unit and a unit moving relative to it into `pressed`;
  - `src/aicad/kits/mech/__init__.py`: `trips`;
  - `src/aicad/kernel/measure.py`: `_rigid_sweep` (`:3385`) sweeps `pressed` too, passing a contact there only when a `Trips` in `declared` names the switch; `_run_one` dispatches `Trips` to `measure_trips`;
  - `src/aicad/check_cache.py`: `_siblings` (`:625`) keys `RigidSweep` and `Swept` on the `Trips` they read, and `Trips` on its slide's assembly, the switch and the striker;
- Create (tests): `tests/test_w3_trips.py`, `tests/test_fuzz_w3_trips.py`, and `tests/occt/test_occt_080.py` up only if a misbehaviour is found.
- Run also: `tests/mech/test_turns.py` and every `turns` test file (`grep -l "turns(" tests/mech/*.py`, each named explicitly), `tests/test_check_cache.py`, `tests/test_f1_build_order.py`.

**Interfaces:**
- *Consumes:* Task 4's `LimitSwitch` (`actuator` port, `SwitchActuator`, `.spec`, `.adjusted`); `Slide.shift`, `Slide.range`, `_units`, `_still`; `_sweep_with_bands`; `drives`' `Drives`; `BRepIntCurveSurface_Inter`, `BRepExtrema_DistShapeShape`.
- *Produces:*
  - `trips(switch, slide, end, *, striker=None, speed=None, accel=None, pull_off=1*mm, seek_only=False) -> Trips`, refusing (`bad-check-args`) a switch that is not a `LimitSwitch`, an `end` not `"low"` or `"high"`, a missing speed (Decision 23), a `pull_off` that is not a length over 0;
  - `measure_trips(node, decl, declared) -> CheckResult`, its record: the trip position on the slide's scale, `t` and its parts, `d`, `s_hs` or "room", the depression at the stop against the limit, the pull-off against `md`, and each figure's source;
  - `depression(line, shapes, poses) -> list[float | None]` (kernel, `BRepIntCurveSurface_Inter`, the line moved by each pose's inverse: no shape copied);
  - `RigidSweep.pressed`.

**The measurement** (Decision 26): poses `s` from the range's far side of `end` to `s_end + 30mm` at 0.25mm, bisected to 0.01mm at each threshold crossing; the line from the `actuator` port's frame in the checking node's axes; the striker the slide's moving units (or `striker=`); `s_hs` by a `RigidSweep` of the slide's moving units against the still units (the actuator left out, the case kept) from `s_end` to `s_trip + d + 10mm`, through `_sweep_with_bands`.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_w3_trips.py` on a fixture of its own: a `Bed(Assembly)` with a base plate, a carriage on a `mech.Slide` (range 0 to 100mm along +x), a `LimitSwitch` on the base past the high end, an end block (the hard stop) beyond it, and a dog on the carriage. Each test moves one thing so one rule fails alone (spec §10.1), and passes on its fix:
  - `test_a_head_on_lever_trips_where_its_depression_reaches_op`: `D2HW_LONG_HINGE`, head-on, `adjusted=True`, at seek speed: `trip` equals `s_contact + (fp − op)` to 0.01mm;
  - `test_not_struck_names_how_far_off_the_line`: the switch moved 20mm sideways: "not struck", the distance in the message;
  - `test_a_switch_too_close_trips_inside_the_travel`: moved 2mm toward the carriage: rule "no false trip" fails, naming the move (2.0mm plus `t`);
  - `test_a_hard_stop_before_the_trip_plus_d_fails`: the end block 3mm nearer: "in time" fails, naming `s_hs`, the trip and `d`;
  - `test_a_head_on_lever_at_rapid_is_crushed`: X's rapid (100mm/s, 1000mm/s²: `d` 5.0mm) on `SS-5GL` head-on: "not crushed" fails, naming the dog with a flat or a proximity sensor (the research's conclusion);
  - `test_a_dog_with_a_flat_passes_at_rapid`: `D2HW_ROLLER`, `adjusted=True`, a dog with a 30° ramp and an 8mm flat at the right depth (Measured 2's shape): passes; the flat 4mm long: fails;
  - `test_pull_off_under_md_names_dollar_27`: `V-156-1C25`, `pull_off=1*mm`: fails naming `$27` and 1.5;
  - `test_an_inductive_sensor_holds_its_gap_on_aluminium`: `LJ12A3-4-Z/BX` at 1.0mm from an aluminium flag: passes with `sa` 3.2 × 0.4 = 1.28mm in the record; at 1.5mm: fails; touching: fails;
  - `test_the_mount_tolerance_depends_on_the_host`: the same switch on an `fdm` host and a `cnc` host: `t` reads 0.4 and the ISO 2768-m figure; `adjusted=True`: the switch's own ± alone, and the record says "set at assembly" (Task 9 writes its step note);
  - `test_speed_comes_from_drives_or_is_refused`: a sibling `drives` on the slide gives `d`; none and no `speed=`: refused naming `speed=self.x.speed, accel=self.x.accel`;
  - `test_turns_passes_the_pressed_actuator_only_with_trips`: the same `Bed`'s `turns(self, slide)` over a range that reaches the switch: with `trips` declared, `turns` passes naming "pressed by design (trips(sw))"; without it, `turns` fails on the actuator; a striker hitting the case fails `turns` either way;
  - `test_the_check_cache_keys_turns_on_trips`: the `Bed` built twice, `trips` removed the second time: `turns` re-runs, not replayed.

  Create `tests/test_fuzz_w3_trips.py` (spec §10.2). The property is about `trips` itself, not a stand-in, so each example builds the small `Bed` with the switch offset (about 1s a build; 25 examples under `ci`): for an offset `δ` in −3 to 3mm moving the switch along its stroke head-on, **the trip position moves by `δ`** to 0.01mm; and over a grid of `δ` the passing offsets form **one interval**.

- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_w3_trips.py tests/test_fuzz_w3_trips.py -q -p no:randomly`. Expected: `ImportError: cannot import name 'trips'`.

- [ ] **Step 3: Fetch ISO 2768-m's linear table** (Decision 25) and record it as a `Source`; if the fetch fails, the values stay with "assumed: ISO 2768-1 class m as commonly tabled" and the URL tried.

- [ ] **Step 4: Implement.**
  - **Pure (`trips.py`):** the declaration, its validation, `t`'s parts by the switch's host's `process` (the part its `mount` port's screws go into, read from the connection graph in the kernel; the pure side only names the switch), and `d` from `speed` and `accel`.
  - **`turns`:** `pressed` in both pair builders; `_rigid_sweep` sweeps `pressed` and labels a contact there as above.
  - **Kernel (`kernel/trips.py`):** `depression` as Measured 2's prototype (`BRepIntCurveSurface_Inter`, one `Init` per pose and leaf shape; the classified intersector only if a 46-face striker costs over 1s, measured); the four rules as Decision 26; the inductive and slot cases as Decision 27; "not struck" by `BRepExtrema_DistShapeShape` of a 200mm edge on the line against the striker.
  - **The cost:** time the `Bed`'s check and, in a scratch copy, one `trips` on the router's X with `--only "trips"`: it must be under 2s here (Measured 3's estimate); over it, coarsen the hard-stop sweep's step before anything else, and report.

- [ ] **Step 5: Run them and see them pass,** with the run-also list. Every `turns` test passes unchanged: no existing model has a `SwitchActuator`.

- [ ] **Step 6: Commit.** `W3 Task 8: mech.trips and turns' pressed pairs`, with the attribution lines.

---

### Task 9: Outputs: the BOM, the harness, the power table, `GAPS`, the adjusted switches' notes (model: sonnet)

Spec §7; Decisions 25, 31.

**Files:**
- Modify:
  - `src/aicad/kernel/fab_bom.py`: the new parts' rows (each spec's `name` as designation, its maker in its source); the `SwitchActuator` comes with its case through `supplied_with` (Task 4 tests the row; this task tests the pack); the to-buy block reads `Cable.terminal_at` (Decision 10), so ferrules chosen by their core are bought;
  - `src/aicad/kernel/cable_export.py`: `power_table(root, circ, records) -> str` and `<root>.power.tsv`; the harness's connectors take their pin count from a `Socket`'s `poles` and their names from the ports (`psu.dc_out`, `x_driver.motor`), and a supply and its loads appear as connectors;
  - `src/aicad/kernel/fab_export.py`: `power.tsv` copied into the pack; `GAPS.md` gains one line per unrated link (from `links`), per unread fit, and per "not checked: mains"; the build order gains a step note for each `Trips` on an `adjusted` switch (Decision 25);
  - `src/aicad/fab/help.py` and the pack's README text: the power table's line.
- Create (tests): `tests/test_w3_outputs.py`.
- Run also: `tests/test_f1_pack.py`, `tests/test_f1_bom.py`, `tests/mech/test_w1_cut_list.py`, `tests/mech/test_w1_harness.py` (checked with `ls`), `tests/test_w3_current.py`.

**The power table** (`<root>.power.tsv`, tab-separated, one block per supply):

```
supply	port	volts	rated	derated at 40°C	draw	margin	source
psu	dc_out	48V	7.3A	7.3A (curve read by eye)	5.63A	77% (20% margin: passes; Mean Well's 70%: over)	Mean Well LRS-350 2025-09-12
load	port	volts	amps	rule	source
x_driver	dc_in	48V	1.88A	0.67 x 2.8A (Gecko)	Geckodrive G201X rev 5
...
```

- [ ] **Step 1: Write the failing tests.** Create `tests/test_w3_outputs.py` on a fixture machine (`tests/w3_fixtures.py` gains `Bay`: an `LRS-350-48`, two `DM556`s, two `Nema(23)`s with their cables, a `LimitSwitch(adjusted=True)` with a `trips` on a slide):
  - `test_the_bom_buys_the_supply_drivers_and_switch_and_the_actuator_comes_with_it`;
  - `test_the_ferrules_chosen_by_core_are_bought` (the to-buy block lists `FERRULE_05` × the cores);
  - `test_the_power_table_has_each_supply_and_load_with_its_source` (parsed with `csv.reader(delimiter="\t")`: the draw equals `circuits(...).draw(...)` to 0.01A);
  - `test_the_harness_names_ports_and_counts_socket_poles` (the YAML's connector for `psu.dc_out` has the barrier's 9 positions: `pincount`);
  - `test_gaps_lists_each_unrated_link_and_the_mains`;
  - `test_an_adjusted_switch_gets_its_step_note` (in `build-order.md`, under the switch's step).
- [ ] **Step 2: Run them and see them fail.** `uv run pytest tests/test_w3_outputs.py -q -p no:randomly`. Expected: `ImportError: cannot import name 'power_table'`.
- [ ] **Step 3: Implement** as listed. The pack's file list in its README gains `power.tsv`.
- [ ] **Step 4: Run them and see them pass,** with the run-also list. F1's pack tests pass unchanged (their fixtures have no power).
- [ ] **Step 5: Commit.** `W3 Task 9: BOM rows, the power table, the harness's sockets, GAPS and step notes`, with the attribution lines.

---

### Task 10: Discovery: help, the guide, `--find`, the catalogue, the skills, the codes (model: sonnet)

Spec §10.5.

**Files:**
- Create: `src/aicad/parts/elec_help.py` (`electrics_text()`), `docs/guide/electrics.md`.
- Modify:
  - `src/aicad/help_pages.py`: topic `electrics` (beside `cables` at `:342`), its `--find` words (homing, endstop, limit switch, power budget, psu, supply, driver, ampacity, terminal block, volt drop);
  - `src/aicad/mcp_server.py`: `ELECTRICS_URI = "aicad://reference/electrics"`;
  - `docs/guide/cables.md`: the current rule's links, `terminals=`, `ambient=`, pointing to `electrics.md`;
  - `skills/building-mechanisms/SKILL.md` (128 lines: at most 2 added): one line, "a switch at a travel's end: `mech.trips(...)`; `turns` leaves its actuator to it";
  - `skills/housing-electronics/SKILL.md` (130: a line in, a line out): the power parts, `power=`, `electrics_ok`;
  - main spec §4.2: every W3 code checked present (each task added its own; this task reconciles).
- Create (tests): `tests/test_w3_discovery.py`.
- Run also: `tests/test_skills.py`, `tests/test_help_discovery.py`, `tests/test_guides.py`, `tests/test_guide_pointers.py`, `tests/test_catalog_discovery.py`, `tests/test_codes.py`.

**What the help says** (the guide's sections, each with a runnable example the test builds):
1. A port's `power=` and its three forms; volts as a unit.
2. The circuit: sources, loads, junctions, socket ports, what a driver draws (Gecko's 0.67), a given `current=`.
3. `cables_ok`'s current: the four links, `terminals=`, `ambient=`, the sources of each rating and what "not rated" means; the drop.
4. `electrics_ok`'s five rules, the margin (Jameco, Mean Well), `rated="all"`.
5. `mech.trips`: the four rules in the research's words, `d = v²/2a`, the table of what passes at the router's numbers (head-on levers fail at rapid; a dog with a flat or an inductive sensor), `adjusted=`, `seek_only=`, `pull_off=` and `$27`.
6. Advice, not checks (spec §9): NC wiring (grbl's wiki), fuses at 75% (Littelfuse), the 5V header and powered sensors, mains out of scope.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_w3_discovery.py`:
  - `aicad catalog "limit switch"`, `psu`, `driver`, `"speed controller"` and `"terminal block"` each list their kind's rows first (spec §10.5);
  - `aicad help electrics` prints each section's heading; `aicad help --find homing` and `--find "power budget"` name the `electrics` topic first;
  - the MCP resource `aicad://reference/electrics` returns the same text;
  - every example block in `docs/guide/electrics.md` builds (`checks=False` for the long ones), in the style of `tests/test_guides.py`;
  - every refusal W3 added (`bad-power`'s nine, `terminals=`, `trips`' four, `electrics_ok`'s three) names its fix: a table of `(call, words)` pairs.
- [ ] **Step 2: Run them and see them fail.** Expected: `help electrics` unknown.
- [ ] **Step 3: Implement** the text, the guide, the topic and resource, the skills' lines.
- [ ] **Step 4: Run them and see them pass,** with the run-also list.
- [ ] **Step 5: Commit.** `W3 Task 10: help electrics, the guide, find, skills`, with the attribution lines.

---

### Task 11: The router, switched on (model: opus)

Spec §8; Decisions 12, 15, 23, 25, 29, 30, 35. The bay, the parts, the cables, three `trips`, `electrics_ok(self, rated="all", margin=0.1)`, and the pins. Every edit is a real machine's: the bay sits on the base beside the tray, inside the base's footprint, each mount's screws pass `screw_fits` and `reach`, and no part is placed by a number nobody checks.

**Files:**
- Modify: `examples/router/parts/router.py`, `examples/router/lib/router_parts.py` (the bay's plate or brackets, the switch brackets and dogs), `examples/router/lib/stage.py` (only if a dog must ride a stage's plate: its own part, `rides=`), `docs/guide/router.md`, `docs/guide/examples.md`.
- Create (tests): `tests/test_w3_router.py` (module-scoped checked build: one per module).
- Tests, edited (each re-pin's reason in the commit):
  - `tests/test_router.py`: `ALLOWED` (`:35`) gains any allow the router now states (with its reason in the model, e.g. a `short-engagement` on the LRS-350's M4 L=3 holes if the maker's thread is shorter than the rule; `cnc-small-hole` is not expected: the D2HW takes M3); the current messages (`:315`, `:508`, `:511`, already changed by Task 6) now carry the circuit's 5.0A for the spindle and each motor's winding current; the cut list and the docstring's cut lengths (`:360` to `:404`) for the moved and new cables; the feet (`:210`) if the bay's mass moves them;
  - `tests/test_w2_discovery.py:315` to `:327`: the docstring's check count (332 plus the new checks), mass (49.5kg plus the bay) and clip count, re-pinned;
  - `tests/test_f1_router.py`: the BOM's rows and counts, the pack's file list (`power.tsv`), each re-pinned.
- Run also: `tests/test_router.py` alone, then `tests/test_f1_router.py` alone, then `tests/test_w3_router.py` alone (never two of them together), `tests/test_examples.py`.

**What goes in** (Decision 35; each choice tried by its check, the first failures recorded for the Outcome):
1. **The bay:** a plate (the router's own part, `process = "cnc"`, 6061) on the base beside the tray, carrying an `LRS-350-48` (the drivers), an `LRS-50-24` (the DLC32), three `DM556`s and the spindle's `KIT_GOVERNOR_500W`, each on its `mount` port with screws that `screw_fits` passes, `reach` declared for the drivers' and supplies' screws. If the base has no room beside the tray inside its footprint, the bay goes under the base's rear overhang or on the back upright: the base is not widened, and no fifth foot is added (the baseline needed one). The masses come from the rows (fetched); a part with no mass published is "assumed:" with its basis.
2. **The board:** `Board(spec=...)` keeps its place on the tray. Its ports come from `MKS_DLC32` (Task 4). If the router's `CONTROLLER = replace(MKS_DLC32, name="CTRL_100x75", ...)` is kept, its ports are the DLC32's, offset by the outline change: Task 11 checks which outline the tray's holes use and records it.
3. **The cables:**
   - each motor's chain cable now ends at its driver's `motor` (a `KF301_508`-class socket: `BLOCK_508_DEVICE`) instead of the tray, through its `JST_VH` junction (Task 6);
   - each driver's `dc_in` from `psu.dc_out` (three cables on the barrier's port: Decision 9);
   - the board's step/dir outputs to each driver's `control` (signal cables);
   - the spindle's cable to the governor's `spindle` output; its `current=10.4*A` removed (Decision 12): the circuit gives 5.0A (500W at 100V);
   - the governor's `control` from the board's spindle output. **If Task 4 found the board's output PWM only,** the `wired` rule fails on the form (`pwm` into `analog`). That mismatch is reported, never fitted: the router adds a PWM to 0-10V converter of its own (a `Part` with a signal `in` of form `pwm` and an `out` of form `analog`, "assumed:" with a listing named) only if one is sourced; otherwise the `wired` failure stands, the Task stops and the controller asks the user (an outward choice: a part with no source);
   - the board's `dc_in` from the `LRS-50-24`;
   - each switch's `contacts` to its limit input, `CF9_3X014` or `CF9_INI_4X034`, clip-held, Z's through X's chain (its layout pins move: re-pinned with the reason).
4. **The switches** (Decision 35): X and Y on `D2HW_ROLLER` with a dog on the moving plate, Z on `D2HW_LONG_HINGE` head-on on machined holes (a `cnc` bracket); each `mech.trips(self.<axis>_switch, self.<axis>.slide, "<end>", speed=self.<axis>.speed, accel=self.<axis>.accel)` at rapid, no `seek_only`. A switch that fails takes `adjusted=True` (its bracket slotted) before a different row; a dog's flat is sized by the record's own `t + d`. Each first failure is recorded.
5. **`electrics_ok(self, rated="all", margin=0.1)`**, its reason in a comment: the governor's 5.0A of 6A is the maker's own pairing (83%), Jameco's lower bound; the LRS-350-48 at 77% passes 20% as well, and the record quotes Mean Well's 70%.
6. **`cables_ok(self, ..., ambient=40)`** unchanged otherwise.

- [ ] **Step 1: Write the failing tests.** Create `tests/test_w3_router.py` (one checked build, module-scoped):
  - `test_the_router_builds_clean_with_every_link_rated`: `r.ok`, no failure, and `electrics_ok(rated)`'s record lists no unrated link (spec §10.3);
  - `test_the_supplies_draws_and_margins` (pins: the LRS-350-48's draw about 5.63A, 3 × 0.67 × 2.8A, its 77%; the governor's 5.0A of 6A; the LRS-50-24's draw from the DLC32's row);
  - `test_each_switch_trips_with_room` (pins per axis: the trip position on the slide's scale, `t`, `d`, the stopping room `s_hs − s_trip − d`, the depression at the stop against the limit);
  - `test_the_spindle_current_is_the_circuits` (5.0A, "500W at 100V", no `current=`);
  - `test_no_part_left_the_base_footprint` (the bay's parts' boxes inside the base's, in the root's x, y);
  - `test_turns_names_each_switch_pressed_by_design`;
  - `test_the_cold_build_budget` is not a test: step 4 measures it.
- [ ] **Step 2: Run it and see it fail.** `uv run pytest tests/test_w3_router.py -q -p no:randomly`. Expected: no `psu` child.
- [ ] **Step 3: Implement** the router's changes, checking each piece in a scratch copy with `--only` builds (`--only "trips"`, `--only electrics_ok`, `--only cables_ok`, `--only screw_fits,reach`) before a full build.
- [ ] **Step 4: Measure the budget** (Decision 30) here, back to back: master's router and this branch's, two cold builds each, alternating, from fresh copies, `uptime` before and after each, nothing else heavy running. The median may grow by at most 10%. Over it: the `by=` of the signal cables' `cables_ok` first, then the `trips` sweep's step; report the figures either way.
- [ ] **Step 5: Run the router's tests,** each heavy file alone: `tests/test_router.py`, `tests/test_f1_router.py`, `tests/test_w3_router.py`, then `tests/test_examples.py`. Every re-pin is listed with its reason.
- [ ] **Step 6: Update** the router's docstring (the electrics, the new check count, mass and times), `docs/guide/router.md`, `docs/guide/examples.md`.
- [ ] **Step 7: Commit.** `W3 Task 11: the router, switched on`, with the attribution lines and the re-pins' reasons.

---

### Task 12: The plotter's supply (model: sonnet)

Spec §8's last paragraph; Decision 36.

**Files:**
- Modify: `src/aicad/parts/drive_data.py` (`EIBOTBOARD`'s ports: `dc_in` and its motor outputs, from the fetch), `src/aicad/parts/data.py` or the servo row's module (the SG90's volts and stall current, fetched), `src/aicad/parts/servos.py` (`Servo.lead`'s `power=`), `examples/plotter/parts/plotter.py`.
- Create (tests): `tests/test_w3_plotter.py`.
- Tests, edited: `tests/test_f1_plotter.py` (the BOM gains the supply; the pack gains `power.tsv`), each re-pin's reason in the commit.
- Run also: `tests/test_examples.py`, the plotter's own test file (`ls tests | grep plotter`).

- [ ] **Step 1: Fetch** the EiBotBoard's input window and per-motor current (Evil Mad Scientist's or schmalzhaus' documentation) and the SG90's supply window and stall current (TowerPro's sheet), plain HTTP. A figure that cannot be read is "assumed:" with its basis.
- [ ] **Step 2: Write the failing tests:** the plotter builds clean with `electrics_ok(self)`; its supply (`LRS-50-12`, or the row whose volts the board's window takes) passes `supply` with its draw pinned; each motor's `driver-current` warning is allowed with its reason (Decision 36); the servo is fed from the board.
- [ ] **Step 3: Run it and see it fail.**
- [ ] **Step 4: Implement:** the supply on the plotter's base (the plotter's own bracket, `screw_fits` and `reach` as the router's), its cable to the board's `dc_in`, the servo's and motors' cables' `power=` read through their leads.
- [ ] **Step 5: Run them and see them pass,** each heavy file alone.
- [ ] **Step 6: Commit.** `W3 Task 12: the plotter's supply`, with the attribution lines.

---

### Task 13: The merge of master, the fuzz run, the suite in two halves, the budget, the after-probe, the final review, the render and the close (controller-run)

No implementer: the controller runs this, as F1's Task 12.

1. **Rebase or merge master into `w3`** if it has moved (Decision 33: R3's close-out docs may land). Resolve, then run `tests/test_router.py`, `tests/test_w3_router.py`, `tests/test_check_cache.py` and `tests/test_codes.py`, each heavy file alone.
2. **The fuzz run,** nothing else heavy running:

   `uv run pytest tests/test_fuzz_w3_power.py tests/test_fuzz_w3_ampacity.py tests/test_fuzz_w3_derating.py tests/test_fuzz_w3_circuits.py tests/test_fuzz_w3_links.py tests/test_fuzz_w3_electrics.py -q -p no:randomly --hypothesis-profile=fuzz`

   Then `tests/test_fuzz_w3_trips.py` alone under `fuzz` (each example a small build), and `tests/test_fuzz_f1_states.py` alone, since Task 8 changed `turns`' pairs. A falsifying example is a bug: fix it with a regression test before going on.
3. **The full suite, in two halves,** one after the other, never together (over 2 hours on this machine; `pgrep -fl python` first, and nothing else may be running). List the test files (`git ls-files 'tests/*.py' 'tests/**/*.py' | grep '/test_'`), sort them, split the list at its middle, and run each half as `uv run pytest <files> -q -p no:randomly`. The two counts are added for the close. Every failure is W3's to fix, since no test outside the tasks' lists may change.
4. **The budget** (Decision 30), from Task 11's measurement repeated after the merge: master against `w3`, two cold builds each, alternating, fresh copies, loads stated. The median at most master's plus 10% here; the close states the Mac figure as unmeasured unless a Mac session runs it (CLAUDE.md's 78s; +8s there).
5. **The after-probe** (spec §10.6). One fresh Sonnet agent on `w3` at its head, in `docs/superpowers/practice/electrical-probe-after/`.
   - **Its brief** is the baseline's `BRIEF.md` with two lines changed (Decision 34). Check the diff of the two briefs before the run: exactly those two lines differ.
   - **Its starting project** is the baseline's (its `project/` at the baseline's start, from master `2e53f0f`).
   - **The score,** in `electrical-probe-after/COMPARISON.md`, against the baseline's `metrics.md` (113 tool calls, 49m31s, $10.68, 13 stuck points): every number it reports aicad's; fewer tool calls; fewer stuck points, none of the baseline's electrical ones (spec §11's 1 to 12); wall time and API-equivalent cost with `evals/probe_runs.py`'s prices stated; tokens by kind.

   A stuck point that is W3's is fixed, with its test, before the merge, or named as a carry-over with its reason.
6. **The final review:** `git diff master...w3`, read against the spec's principles and this plan's Global Constraints: every value sourced or labelled; every unrated link named; no figure fitted to pass; facts on ports; `trips` measured, not declared; purity; the check cache's keys for `ElectricsRule`, `Trips`, `RigidSweep`; every message naming its fix; the Decisions honoured or changed with a reason.
7. **The render** (spec Decision 9): the router at both ends of travel, the bay and the switches in view (`aicad render`, two poses), with the list of what the router still lacks, to the user.
8. **The close:**
   - **The W3 spec's Outcome:** what shipped; each "changes the spec" Decision; the measured budget; the router's first failures per switch and what fixed them; the after-probe against the baseline; the carry-overs below and any new ones.
   - In the merge only (Decision 33): the roadmap's W3 row, main spec §10's milestone row, CLAUDE.md's Done/Next lines, project memory.
   - The full suite's two counts in the close commit's message.

   Merge `w3` into master with `--no-ff` only after both halves are green, then push master to `origin`. `gitea` is not reachable from a cloud session: the close says so, for the next Mac session to push.

## Success criteria → their tests or evidence

| Spec §10 | Where |
|---|---|
| 1. Each catalogue row's values match its source, each with its source | Task 2 `tests/test_w3_cable_ratings.py::test_every_row_has_amps_and_a_named_basis`; Task 3 `tests/test_w3_elec_rows.py` (all) |
| 1. `Power`'s refusals name their fields | Task 1 `tests/test_w3_power.py::test_each_refusal_names_its_field_and_an_example` |
| 1. A circuit with two sources or a loop is refused naming the cables | Task 5 `tests/test_w3_circuits.py::test_a_loop_is_refused_naming_its_two_cables`, `::test_two_sources_are_refused_naming_both_ports` |
| 1. The walk on a star, a daisy chain, a pass-through and a junction | Task 5 `::test_a_star_carries_each_branch_and_the_supply_draws_both`, `::test_a_daisy_chain_carries_more_nearer_the_source`, `::test_a_driver_draws_its_share_of_its_motors_current` (pass-through and junction) |
| 1. `current`'s four links, each failing alone, each naming its fix | Task 6 `tests/test_w3_current.py` (conductor, housing, socket, fit, conductors' count) |
| 1. `electrics_ok`'s five rules each fail alone and pass on the fix | Task 7 `tests/test_w3_electrics_ok.py` |
| 1. `trips`' five conditions and the inductive case | Task 8 `tests/test_w3_trips.py` (struck, false trip, pull-off, in time, crushed; inductive) |
| 2. A load added never lowers a cable's current or a supply's draw | Task 5 `tests/test_fuzz_w3_circuits.py`; Task 7 `tests/test_fuzz_w3_electrics.py` |
| 2. Raising the current never turns a failing link into a passing one | Task 6 `tests/test_fuzz_w3_links.py` |
| 2. The derated rating is monotone in ambient | Task 2 `tests/test_fuzz_w3_ampacity.py`; Task 3 `tests/test_fuzz_w3_derating.py` |
| 2. `trips`: an offset moves the trip by the same amount; the pass region is one interval | Task 8 `tests/test_fuzz_w3_trips.py` |
| 3. The router and the plotter build clean with `electrics_ok`; every router link rated | Task 11 `tests/test_w3_router.py::test_the_router_builds_clean_with_every_link_rated`; Task 12 `tests/test_w3_plotter.py` |
| 4. Speed: at most +8s on the Mac, +10% back to back here (Decision 30) | Task 11 step 4; Task 13 step 4 |
| 5. Discovery: the catalogue kinds, `help electrics`, the guide, `--find homing` and `"power budget"`, refusals naming fixes | Task 10 `tests/test_w3_discovery.py` |
| 6. The after-probe | Task 13 step 5 |
| (Spec §11) the baseline's stuck points 1 to 12 | 1: Tasks 2, 3 (sourced rows, fetched); 2: Task 6; 3: Tasks 2, 6 (sizes, drop); 4: Task 7; 5: Tasks 3, 4; 6: Task 2 (`Socket`); 7: Decision 11 (a carry-over, reasoned); 8: Tasks 4, 5 (`power=`, `terminals=`); 9: Task 4; 10: Task 8 (pressed pairs); 11: Task 8 (`s_hs`); 12: Decision 19, Task 4; 13: out of scope (spec) |

## Carry-overs

Found while planning; not in W3:

1. **A cable carrying several circuits on separate cores** (Decision 11, spec §11 item 7): a per-core-group current.
2. **A grouping factor for three or more loaded cables** in one chain (Decision 7): Kollmorgen gives two.
3. **A volt-drop threshold** with a read source (Decision 16): IEC 60204-1 13.5 or a maker's.
4. **Board ports for the BTT SKR and the Arduino Uno** (Decision 21).
5. **Mini-Fit Jr.'s derating by circuit count** (PS-45750-001, not reached), and Micro-Fit's or PH's rows if their fetches fail (Task 2).
6. **A two-motor gantry's squaring switches**: the DLC32 has one input per axis (the research), so a second Y switch needs another board: the roadmap's two-motor gantry milestone.
7. **The clearance around a flush inductive face** (Omron's 9mm), a geometric check the research names.
8. **The spindle's start current** under the governor's soft start: no listing gives it.
9. **A dog's ramp angle against speed** (Omron's 30° at 0.4m/s ...): the industrial guidance, not checked by `trips` beyond its depression.
10. **`cnc-small-hole` on M2 switch taps** (the baseline's point 13): a lint fix, out of scope.

## Self-review

- **Spec coverage:**

  | Spec | Tasks |
  |---|---|
  | §1 | 2, 3, 4 (ports) |
  | §2 | 1, 4, 5 |
  | §3 | 4 (3.1, 3.2), 5 (3.3, Decision 3) |
  | §4 | 2 (data), 6 |
  | §5 | 7 |
  | §6 | 8 |
  | §7 | 9 |
  | §8 | 11, 12 |
  | §9 | out of scope; the mains line in Task 7, the advice in Task 10 |
  | §10 | the table above |
  | §11 | the table above's last row |

- **Changes to the spec** (each a Decision, each to the Outcome): `share=` and the signal's fit fields (3, 4); `Power` in `aicad.core` (2); VDE group 2 under 0.75mm² instead of "not rated" (6); circuits pure in `aicad.parts`, not `aicad.kernel` (8); several cables on a socket port and `Cable(terminals=)` (9, 10); a device's port rating for its own terminals (14); the drop with no threshold (16); `LimitSwitch` an assembly (19); `trips`' speed given when no sibling `drives` (23); the budget stated both ways (30); the router's `margin=0.1` (29).
- **Placeholders.** Each task gives its tests in full or as named tests with their assertions, and its implementation as signatures and rules. The values a task fetches are named with their sources and the label each takes if the fetch fails. The fixture spellings follow today's test files, and each task says which file to copy them from.
- **Types and names.** One spelling throughout, as the Names table lists.
- **Order.** Each task stands on those before it: the unit and the value (1); the cable-side data (2) and the device-side rows (3); the parts that carry them (4); the walk over them (5); the links it feeds (6); the machine's rules (7); the switch's geometry, apart from the power chain (8); the outputs reading all of it (9); the help (10); the machines (11, 12); the close (13). Task 8 needs only Task 4's `LimitSwitch`, so it may run beside Tasks 5 to 7 if two implementers are free (at most two heavy processes).
- **Each task leaves the suite green:** no model uses a W3 feature until Task 11, except the router's junction swap in Task 6, which re-pins its own messages there.
- **What could go wrong:**
  - **the build budget:** about 11 new cables at 0.9s each and three `trips` against 10% here (Decision 30; Task 11 step 4 measures before the close);
  - **"every link rated"** rests on the fetches (igus CF9 and CF10, the DM556's blocks, Mean Well's strip) and on Decision 14; a fetch that fails leaves a link unrated, and `rated="all"` then fails honestly, to be reported;
  - **the governor's input:** the DLC32's spindle output may be PWM only (Task 4's fetch), a mismatch Task 11 reports rather than fits;
  - **the head-on and dog windows are narrow:** the research's arithmetic says no head-on lever passes at rapid, and the D2HW roller's window on a dog is 0.71mm less twice the mount tolerance, so `adjusted=True` is likely on every axis; the Outcome records it;
  - **the base's room:** the bay must fit the base's footprint without a fifth foot; if it cannot, the bay moves before the base grows, and the 49.5kg and feet pins move with the reason;
  - **the LRS-350's M4 L=3 holes** may trip `short-engagement` on the bay's screws: the maker's thread, allowed with its reason;
  - **Z's switch cable through X's chain** moves X's chain-fill pins.

## Controller's notes after Task 3 (2026-10-23)

- **The cloud environment's network policy denies the maker hosts** (meanwell.com, leadshine.com, omc-stepperonline.com, mouser, farnell, reichelt: CONNECT 403), and WebFetch returns a PDF's text only, so no drawing or curve can be read by eye here. Values that need one stay unread and labelled; nothing is made up to fill them.
- **Fix batch 3 (2026-10-23): the curves and outlines are now read.** The maker PDFs were read on the user's own server (`research_notes/Electrical parts/datasheets.md`): every supply row has its derating curve, outline and base holes, the three drivers their outline and base holes, the D2F its holes and height and the D2HW its mounting; only the terminal blocks' wire ranges and torques stay unread. The curve's low-line derating, the sides' holes and the drivers' side slots have no row field: they sit in the Source text.
- **An unread derating curve is a link `electrics_ok` can't rate.** `SupplySpec.derate` keeps Task 3's behaviour (1.0 up to the maker's working-range maximum, labelled "derating not read"), and Task 7's `rated` rule counts each such supply as one unrated link, listed with what is missing. So `rated="all"` fails while a curve is unread: the router states `rated="all"` only if its supplies' curves are read; otherwise it states the default and the Outcome lists the gap.
- **A driver with no published outline** (DM556, DM556T, DM542T) is built by Task 4 from an envelope labelled assumed (the bay needs a body to place and screw down), its holes likewise, each on a Source of kind `assumed` naming that the maker's drawing was unreachable. The BOM and `GAPS.md` carry it.

## Fix batch 1 notes (2026-10-23; the Task 1 and Task 2 reviews)

- **Task 1:** `Power.into(None, ...)` is allowed (Decision 2; Step 3's "`out` only" was wrong): a Nema lead needs it. `power=` on an export is `bad-port`, as `hardware=` is (spec §4.2 now says so). **Task 6:** resistance has no named dimension (`48*V / (2*A)` prints `2.4e+10g·mm²/(s³·A²)`): either add a `"resistance"` dimension (Ω) or keep the drop in plain floats on purpose.
- **Task 2:** `Terminal.form` ("housing", "ferrule", "ring") decides what a ring-taking socket accepts; a device's own block (`Socket.device`: no rating and no wire range) is never offered as the fix. `CableSpec.earth` is explicit on the `G` rows (the name regex is a fallback only). `amps_base` is 30 to 60: Kollmorgen's factors start at 30°C.
- **Task 2 carry-overs:** (a) the stepper leads' `amps` (LEAD_17HS19 2.0A, LEAD_23HS22 4.5A) rest on an assumed AWG (the drawings state none): Task 6's `rated` must count them as assumed, not as a maker's rating; the plan step "LEAD_* gain mm2" is unmet; 17HS19 stock leads are often AWG 26 (0.128mm², under VDE's 0.14 row), in which case the honest answer is "not rated", and LEAD_17HS19 is 1.74A at 40°C against a 2.0A motor, so the plotter warns. (b) The router's CF9 (0.14/0.34) and CF10 (0.25) `resistance` records change from "not checked" to a computed drop (0.14, 0.25, 0.34mm² are LAPP T11 values): the after-probe notes it. (c) No ferrule minimum is modelled (`PT_25`/`UT_25` take ferrules "0.14 to 2.5"). (d) The run-also list names `tests/parts/test_cable_data.py` and `tests/mech/test_w1_cut_list.py`, which do not exist: run `tests/parts/test_w1_rules.py` and `tests/mech/test_w1_cable_rules.py` instead.
