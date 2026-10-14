# W1: Cable runs

**Status:** done 2026-10-14 (see "Outcome" at the end). Approved 2026-10-13 with its plan (`docs/superpowers/plans/2026-10-13-aicad-w1-cable-runs.md`, whose Decisions settle where this spec was silent or wrong). Drafted 2026-10-13, revised the same day after the feasibility probe: Claude chose this milestone with the user (they asked for wire runs and lengths for manufacture, 'what about wire viz?'); to be approved after R1 merges. In their words: "viz for the wire/chains ... like what we did for the belts could also help in determining correct wire run lengths for manufacture". It rests on:
- **The research:** `docs/superpowers/research/reports/Cable runs through drag chains.md` and its notes (`cable_data.md`, `chain_fill_rules.md`, `harness_length_methods.md`). Two checkers each checked three of its sources claim by claim (the Kabelschlepp handbook, the igus chainflex catalogue 2012, the igus assembly manual). No number was found wrong. Sources nobody checked are labelled where this spec uses them.
- **The feasibility probe** (`.superpowers/sdd/w1-feasibility.md`, on `r1` at c59b8e90). A cable's waypoints resolve at any depth with today's machinery, so the draft's fallback is gone (§3). It found three risks this revision answers: the draft's path model came out short (§4), the `turns` work was understated (§4, §5), and a cable in a solid chain can't be seen (§5). It also found an OCCT sweep bug (OCCT-049, §5).
- **The probes:** the plotter probe's stuck point 17 ("No wiring: no cable or harness kit"). The E1 after-probe wanted the servo lead and the stepper cables "routed and checked for the whole travel", "a cable (flexible link) swept by `turns`". The router probe drew a 10 x 15 R18 chain as a keep-out and checked only that nothing touched it.
- **G2b's belt:** `mech.Belt` is declared, never drawn. The kernel solves its path once the assembly is placed (`solved_by_owner`, `kernel/belts.py`), sweeps it (`MakePipeShell`), and re-solves it at every step of `turns`. `belt_ok` yields one sourced rule per line.
- **R1's drag chain:** `DragChain` is drawn whole (lower run, bend, upper run), its length igus' L = S/2 + K in whole links, and `turns` re-solves it at every step (`parts/frame.py`, `kernel/chains.py`). Nothing rides in it yet.

## Why

The router's chain on X is drawn empty. Its solid envelope stands in for "a typical cable fill". No cable on either machine is modelled: not the motor leads, not the router's spindle cable, not the plotter's servo lead. So nobody can say whether a cable fits its chain, survives its bends, or reaches. Nobody can say what length to cut. The probes wrote the leads into a docstring or left them out.

The research turns this into geometry, with one number per cable that decides most of it:
- **The bend radius decides the chain, not the fill.** A cable's moving bend radius is k·d. A chain's radius must be at least k·d of its stiffest cable (igus). Chain cables are rated at 5·d (igus CF9 and CF10, TPE), 6.8 to 10·d (igus PVC) and 7.5·d (LAPP FD).
- **aicad's generic `CHAIN_10X15_R18` accepts no catalogued chain cable.** The thinnest, CF9 3x0,14 at 4.0mm, needs R20.
- **The router's `IGUS_08_20_R38` cannot carry a spindle cable.** It takes 5·d cables up to 7.6mm. CF10 (4G1,5)C is 9.0mm and needs R45, so R48.
- **Inside a chain the cable's length never changes.** Both makers clamp it at both brackets, so it is the chain's own L. Only the free spans outside the chain change with position. Slack inside a chain is a fault, not a margin.
- **The worst pose is a stroke corner only for straight spans.** The research shows a straight span's length is convex in the slides, so its maximum is at one of the 2ⁿ corners. A real cable leaves its ends and passes its clips along set directions, turning at its bend radius. Nobody has shown that length convex. So aicad samples the stroke and adds a bound, and the worst is never under-counted (§4).
- **The cut length follows the harness tools' formula.** The path, plus slack on free spans only, plus per-end allowances, rounded up to 10mm, with IPC/WHMA-A-620's plus-only tolerance. SolidWorks, Inventor, Solid Edge and Zuken all keep the end terms on the connector, not on the route.
- **Clearance and separators bind before fill.** In igus series 08 (hi 15mm), any two desktop cables have d₁ + d₂ ≤ 1.2·hi, so each needs its own compartment. Fill comes out near 27%, far under the 60% limit.
- **A motor's stock lead is short and not chain-rated.** A 17HS19's is 1000 ± 15mm and a 23HS22's is 300mm. Measured on `r1`, X's motor is about 610mm from the controller in a straight line. So every router motor needs an extension, and the joint to a chain cable belongs on the carriage, before the moving bracket.

**WireViz** is the open harness-diagram tool. You write YAML (connectors, cables, connections) and it draws the diagram and a BOM through GraphViz. Its length is typed in by hand: "length is entered by hand, not computed" (research notes). aicad computes exactly that number. So W1 writes WireViz YAML with the lengths filled in.

W1 gives cables what G2b gave belts:
- a catalogue of sourced cables and the terminals at their ends;
- a cable declared in one line, through ports and chains;
- solved and drawn at every pose, seen inside its chain, and swept by `turns`;
- checked by rules that each name a source;
- a cut list a builder can work from, and a WireViz harness.

## Principles

- **Few new concepts.** W1 adds one part (`Cable`), two catalogue kinds (`CableSpec` and `Terminal`), one check call (`cables_ok`) and one export format. Everything else is reused:
  - ports are the waypoints, and a port's `hardware=` is the terminal at that end;
  - R1's `DragChain` is the chain section;
  - the poses come from the declared `Slide`, `Swing` and `Train`.
- **Declared, not drawn,** as a belt is. You name where the cable starts, what it passes, and where it ends. aicad solves the path at every pose and builds the body.
- **aicad decides what has one right answer.** The layout across the chain, the worst pose, the turn at each end, clip and bracket, the clamps at the brackets and the rounding are rules, not choices. The agent never states them, so it can't get them wrong.
- **Every number names its source,** in the research's four kinds: *sourced*, *typical* (labelled), *parameter* (the agent gives it) and *refused* (no verdict, saying why). Where makers conflict, the conservative value is the default.
- **Messages name the fix,** with the catalogue entry that would pass: "IGUS_08_30_R48", not "radius too small".
- **Never short.** A-620 is plus-only, so a cut that comes out long is safe and one that comes out short is scrap. The path is never shortened by its model, the worst pose carries its sampling bound, and the cut rounds up.

## 1. Cables in the catalogue (`aicad.parts`)

`CableSpec`, catalogue kind `cable` (aliases "cable", "wire", "lead", "chainflex"):
- `od` (the maker's maximum: igus calls its diameters maxima), `cores`, `mm2`;
- `g_per_m`;
- `k_moving` and `k_fixed` (multiples of d);
- `flex_rated` (rated for a moving chain), `shielded`;
- `stock` and `tolerance` (a fixed length as sold: a lead), `colors` and `pins` where sourced;
- `source`.

It is a sourced `_BoughtIn` in a new `parts/cable_data.py`, as `ChainSpec` is, registered in `all_items()` (`catalog/__init__.py`).

**The research's rows:**

| name | use | OD | g/m | k moving | needs R | source |
|---|---|---|---|---|---|---|
| `CF9_3X014` | switch, probe, servo | 4.0 | 15 | 5 | 20 | igus 2012 |
| `CF9_INI_4X034` | inductive switch | 5.0 | 31 | 5 | 25 | igus 2012 |
| `CF9_4X05` | stepper | 5.5 | 36 | 5 | 27.5 | igus 2012 |
| `CF10_4X025C` | stepper, shielded | 6.5 | 52 | 5 | 32.5 | igus 2012 |
| `CF10_4X05C` | stepper, shielded | 7.0 | 68 | 5 | 35 | igus 2012 |
| `CF130UL_4G05` | stepper, PVC | 6.5 | 60 | 7.5 | 48.8 | igus CF130.UL 2012 |
| `CF5_4G075` | stepper, PVC | 7.0 | 68 | 6.8 | 47.6 | igus CF5 |
| `CF10_4G15C` | spindle | 9.0 | 144 | 5 | 45 | igus 2012 |
| `LAPP_SERVO_FD796CP_4G15` | spindle (VFD) | 9.1 | none | 7.5 | 68.3 | LAPP (unchecked) |
| `LAPP_UNITRONIC_FDCP_2X2X025` | stepper, pairs | 6.6 | none | 7.5 | 49.5 | stex24 (unchecked) |

- **CF130UL_4G05** takes the 2012 values, 6.5mm and 60g/m, the conservative ones. The 2014 figures (6.0mm, 48g/m) are unverified and noted. The research's table gives 45mm from the 6.0; at 6.5mm the cable needs 48.8mm.
- **k_fixed** is 5·d for igus (the conservative end of its 3 to 5·d) and 4·d for LAPP, both sourced.
- **No weight:** the LAPP rows have no published g/m. They carry no mass, and the cut list says so.
- **Life:** igus' base factor is 5 million double strokes at room temperature under 10m of travel. The guarantee is 36 months or 10 million, whichever comes first. CF5's 7.8·d and 8.8·d steps are noted on its row. Life is an info line only (§6).

**Stock leads** are rows with a `stock` length, all `flex_rated=False`:
- `LEAD_17HS19`: 1000 ± 15mm, ending in `HARWIN_254`, pins 1 A+ black, 2 A− green, 3 B+ red, 4 B− blue (StepperOnline drawing).
- `LEAD_23HS22`: 300mm, tolerance unpublished (Oz Robotics, a reseller copy of StepperOnline's specs).
- Their OD is unpublished, so it is typical. It draws them and sets their turn (§4), nothing else.

**A cable with no datasheet** is `CableSpec(..., flex_rated=False)`. Its k is 10·d, labelled aicad's choice: Kabelschlepp's figure for standard continuous-flex cable. Helukabel, USB, DC-spindle and servo leads have no rows; the agent gives OD and k. `aicad catalog cable` shows how.

**Mass.** A cable's body weighs its g/m: an effective density over its section, as `Extrusion.own_density` does. A cable with no g/m has no mass.

**Terminals, a new kind beside `Connector`.** What a cable ends in is a crimp housing, a ferrule or a circular plug. The catalogue's `Connector` (`catalog/__init__.py:138`) is something else: a panel socket's envelope for `Plug` to cut. Its 8 envelope lengths are required and validated over 0, and it has one `typical` flag and no per-value source. Making the envelope optional and adding sourced ratings would touch every reader of it: `Plug` (`kits/electronics.py`), the overmold lint (`kernel/lint.py` `_overmold_inside`) and the opening lint (`lints.py`), `catalog_item`'s Connector branch (`actions.py:496`, `_plain` on every envelope field), the reference text, `examples/enclosure` and two skills' examples. So W1 leaves `Connector` as it is and adds `Terminal`:
- catalogue kind `terminal`, aliases "terminal", "crimp", "housing", "ferrule" and "connector", so `aicad catalog connector` lists both kinds;
- a sourced `_BoughtIn` in `parts/cable_data.py`, beside `CableSpec`;
- `allowance`: the cable length it takes (strip plus embedded), a `Sourced` length;
- `rating`: amps per contact, a plain number as `MotorTorque.current` is (aicad has no current unit), or None where unpublished;
- `rating_source`: the `Source` the rating comes from, typical or sourced. That is the per-value source the old `Connector` lacks;
- `pins`.

It touches only the catalogue registry, the bought-in branch of `catalog_item` (already generic), the "your own" hint (`replies.py`) and help. `Plug(connector=JST_XH)` is refused: "JST_XH is a Terminal (a crimp housing, no envelope): a Plug cuts a Connector's, like USB_C".

New entries:
- `JST_XH` (3A, Digi-Key), `JST_PH` (2A, JST), `MICROFIT_3` (5A, RS; the 43031 terminal's 8.5A noted, the lower value taken);
- `HARWIN_254` (the 17HS19's housing, no rating);
- `GX16` (5A, typical: sellers give 4 to 7A);
- `FERRULE_05` (11mm strip) and `FERRULE_15` (15mm), Phoenix AI ferrules, sourced, no rating.

No maker publishes a crimp housing's strip length. A housing's allowance is 10mm, labelled typical (SolidWorks' example). A port with no terminal, or with a `Connector` such as `USB_C`, takes the same 10mm and no rating, and says so.

**`ChainSpec` gains `separator`,** a separator's thickness. It is None for series 08 and the generic chain, since nobody publishes it. `DragChain(..., separator=1.5*mm)` gives one.

## 2. Where a bought part's cable leaves: `lead` ports

`Nema`, `Servo` and `Spindle` gain a `lead` port: a frame at the cable's exit, n along the way it leaves.
- **A NEMA's** is on the face of its existing rear connector keep-out (on −y), n out of the motor. Typical: MOONS' callouts place the exit there; no drawing gives the spot.
- **A spindle's** is at its top, n up. Typical.
- **An SG90's** is on the case's side where the lead leaves. Typical.
- **A spec names its stock lead.** The 23HS22 and 23HS30 models take `LEAD_23HS22`. A generic `Nema(17, 40*mm)` has none: `Nema(17, 40*mm, lead="LEAD_17HS19")` states one. Without one, a cable from its `lead` port is a plain end, and `reaches` (§6) says what it can't check.
- **A board's connectors are not ports** in W1. The agent ends a cable at a `Datum.frame` port on the board's tray or a cover, with `hardware=` its terminal.

## 3. Declaring a cable: one line per run

```python
from aicad.parts import Cable

# in Router.build(): the Z motor's cable, from the junction on X's plate through X's chain to the tray
self.z_cable = Cable("CF10_4X05C", ends=(self.x.plate.z_join, self.tray.z_motor),
                     via=[self.x.chain, self.left.clip_a])
# in XStage.build(): the Z motor's stock lead to that junction
self.z_lead = Cable("LEAD_23HS22", ends=(self.z.motor.lead, self.plate.z_join))
```

- **`Cable(spec, *, ends, via=(), slack=0.05, loop=0*mm)`** is a child part (`process = "none"`, no print file), `solved_by_owner` as a belt is. `spec` is a catalogue name or a `CableSpec`.
- **`ends=(a, b)`** are two frame ports (a part's, or a `Datum.frame` port). The cable leaves each along its n. The terminal the port carries (`hardware=`) gives that end's allowance and rating.
- **`via=[...]`** lists, in order from `a`, what the cable passes:
  - **A port is a clip:** a point the cable is tied to, moving with its part. A zip-tie anchor is a `Datum.frame` port. Its n is the way the cable runs through it, along the face it is tied to, not out of that face. The cable passes it along n or −n, whichever turns less at the built pose, kept at every pose.
  - **A `DragChain` is the chain section.** aicad enters it at the end nearer the previous waypoint, and says which in an info line.
- **A junction is a port shared by two cables.** Its terminal mates the two. That is how a stock lead meets a chain cable.
- **Nothing else is declared:** no slot, layout, bend radius, turn, worst pose or clamp. Slack is 5% on free spans (Solid Edge's default; SolidWorks' is 0), `slack=` overrides it. `loop=` adds a service loop, 0 by default, since no standard exists; it is printed on the cut list.
- **Strain relief is at the brackets by default:** igus' integrated bracket clamp, which both makers' rules accept. `DragChain` gains `clamps=(fixed, moving)`, ports of external clamps, which then add their bracket-to-clamp runs to the cable.

**Across sub-assemblies, by exports.** A cable spans the machine, so its waypoints sit at any depth. The feasibility probe resolved every kind with today's machinery and no new A1 machinery: a grandchild's port, a port forwarded twice, a chain's brackets and a root child's port, at the built pose, at every `-o` pose and at `turns`' grid steps, Z nested in X included. There is no fallback. Four rules make it exact:
- **Where a port is.** `port_frame(built, port)` gives its world frame at any depth. The kernel solves a cable at the solve stage, as `evaluate._belt_steps` solves a belt, dispatching a `Cable` to its own `cable_step`. A cable declared inside X is solved in X's frame and moved with X.
- **What moves it.** At a moved pose each waypoint is moved by its origin's part: the key is `rel(node, port_origin(p).owner)`, not `p.owner`. A forwarded port's owner is the assembly that forwards it, and no step's moves name an assembly, so keyed by owner it never moves. Belts have the same bug today (`kernel/belts.py` `wrap_frame`, `end_exits`, `Belt.end_owners`); R1's batch 9 fixes it, and the cable shares that helper.
- **A chain's brackets** (the stops a chain section enters and leaves by, which aicad adds for `via=[chain]`) are moved through `moves.rolls[chain] = (rigid, travel)` (`kernel/measure.py` `_rolled`): the fixed bracket by `rigid`, the moving one by `rigid` plus `travel`. Nothing else knows where the moving bracket is: it is not attached to the carriage in the model. `moves.get(chain)` is the chain's `Roll`, half the travel for both brackets, 75mm off at x = 150mm.
- **An assembly's own port** (a `Datum.frame` port on an `Assembly`, not a part) is moved by `Slide.to()` but not by `turns`' grid steps: 150mm off in the probe. R1's batch 9 either makes `turns` move it or refuses it in sweeps. W1 follows what lands. If it moves, a cable takes it. If it is refused, `Cable(...)` refuses it in the same words: tie the cable to a part's port.

**The gate.** Nothing gates a declaration today: a `Belt(ends=...)` takes any frame port it can reach by attribute. W1 adds a gate for the cable; it lifts none. At the solve stage, reported at the `Cable(...)` line, each waypoint's `port.owner` must be exported to the cable's own assembly: `export_gap(cable.owner, port.owner)`. A gap is `bad-cable` with `export_hint`'s words, A1's exact refusal: "x.z.motor is inside x, which does not export it: add self.port("motor", self.z.motor) in XStage.build()". The gate reads `port.owner`, not the origin's owner, so a frame port forwarded level by level (`self.port("z_lead", self.z.lead)`) passes, as A1's classic ports do. The root's `cables_ok` vouches for a nested cable's waypoints (`named=False`, as sweeps do): they were gated where the cable was declared. Without that, X's `z_lead` would be refused at the root, since `x.z.motor` is not exported there.

The router's lines above already pass: X exports `plate` and `chain`, and `self.z.motor.lead` is read inside X.

**Errors are `bad-cable`, at the `Cable(...)` line, naming the fix:**
- an end or a clip that is not a frame port: it needs a direction ("a Datum.point has none: a Datum.frame, n the way the cable runs");
- a via that is neither a port nor a `DragChain`, or the same chain twice;
- a port reached through a child that does not export it (A1's message, above);
- a port owned by an assembly, if R1's batch 9 refuses those;
- **a chain's own bracket port as an end or a clip** (decided in review: plan Decision 39), a port forwarded from one too. Read as a waypoint it was moved by the chain's roll, half the travel, so its span took the wrong k and was cut about 300mm wrong: "a cable's end 0 chain.moving is chain's moving bracket: a cable rides a chain with via=[chain] (...); end it (or clip it) at a port on the part beside the bracket (a junction on the carriage by the moving bracket, a terminal on the frame by the fixed one)";
- **a stock lead routed through a chain.** For example: "x.z.motor's LEAD_23HS22 is not chain-rated (StepperOnline: a plain lead): end it at a port on the carriage before x.chain's moving bracket (a terminal, hardware=JST_XH), and run a chain cable (CF10_4X05C) from there through the chain: two Cables".

## 4. Solved per pose

The kernel solves a cable once its assembly has placed its other children, as it solves a belt. It reads the waypoints' frames, moved at any pose by the rules of §3.

**Every waypoint is an oriented point:** a position and the direction the cable runs there.
- an end: its port's n, the way the cable leaves;
- a clip: its n or −n (§3);
- a chain bracket: its port's n, along the run, out of the chain (both brackets point −x in the chain's frame, R1).

**A free span** runs between two oriented points. It is the shortest arc-line-arc at the span's radius R: an arc leaving along the first direction, a straight tangent, an arc arriving along the second. Each arc lies in the plane of its direction and the tangent, and turns at most 180°. Its length is R·θ₁ + s + R·θ₂, exact, and never less than the straight line between the points. The cable passes every clip, along it.
- **Why not fillets.** The draft drew a polyline through the waypoints and filleted each corner, including the turn off an end. That model comes out short wherever an end or a clip turns the cable: 38.7mm under at R35 with the next point 200mm to the side, 49mm under at R45 and 300mm, and 66mm under in a probe at R25 (feasibility; a scratch probe reproduced the first two). A cable that leaves along n and then turns is longer than the chord, not shorter. A filleted vertex also misses its clip by R(sec(θ/2) − 1), 14.5mm at R35 and 90°, so the swept cable was not where it is tied. Short is the one error A-620's plus-only band can't absorb.
- **The radius** is k_fixed·d when both ends are moved by the same motions. Such a span is rigid: it is solved once and moves whole. "The same motions" is not "the same body". Z's motor and X's plate are two bodies that only X moves, so the span between them is rigid. Read as "one body", it would take k_moving and fail falsely.
- **It is k_moving·d** when the motions differ, since that span flexes on every stroke. That is aicad's reading: the research gives k_fixed for free spans and k_moving for chains, and does not name a span across a joint.
- **A span that can't turn** at R is an error: its ends too close, or facing away, for an arc-line-arc whose arcs each turn at most 180°. It names the span, the pose, the room it has and the room it needs: "z_cable can't turn from x.plate.z_join into x.chain.moving at R35 (k_fixed 5·7mm): 35mm between them, a turn this sharp needs 70mm: move the junction 35mm along −x, or turn its port toward the bracket". Expect these. The probe's junction above X's moving bracket needed a turn whose tangent (44mm) overran a 35mm stub. A U-turn at a bracket needs 2R across, 90mm at R45. Where it fails, the span is drawn as its straight chord so the failure shows where it is.

**The chain section** is `DragChain.length`, the same at every pose. The probe's section summed to it at x = 0 and x = 150mm, and a test pins it. Drawn, it follows the chain's neutral line at that pose (`kernel.chains`), offset across the width to the cable's slot (§6). It is tangent to the free spans at both brackets, since a bracket's direction is its run's.

**The motions** are given once, in `cables_ok(self, by=[...])`, as `turns` and `covers` take them (§6).

**The worst pose is sampled, never short.** The research's corner rule holds for straight chords: each is convex in the slides. Arc-line-arc spans are not proven convex. The feasibility argued they are not, since a span's length is the least over its turn senses. Scratch probes of about 12,000 random strokes, planar and 3D, found none that was not convex. aicad relies on neither: it samples, with a bound that makes the sample safe.
- **The bound.** On slides a span's ends keep their directions. Then its length changes by no more than its ends' relative position does. This is derived: moving one end's turning circle by δ changes the tangent by at most δ, and the change in the arcs cancels to first order, as a belt's does. A scratch probe of about 240,000 random spans, planar and 3D, never saw a change over 1·δ. So a sample at most δ from the true worst is at most δ short of it.
- **The grid.** Each slide that moves a span's ends is sampled at 1mm steps, its stroke's ends included. A pose is then at most 0.5mm from a sample on each such slide, so the relative position is off by at most 0.5mm per slide. aicad adds that, 0.5·m mm for m slides, to the span's sampled worst. The reported worst is never below the true one, and at most 0.5·m mm over it. That is 301 poses for a span on X's 300mm, and 301 × 81 for one on X and Z. Each is arithmetic, with no OCCT, and the plan measures it (§5).
- **A cable's worst free length** is the sum of its moving spans' worsts. When no slide moves two of its spans, that is as tight as each span's. Otherwise it is at least the true worst, so it is still never short. A rigid span is one length.
- **A `Swing`** turns its ends as well as moving them, so its arcs change too. Its angle is sampled at the step that keeps the same bound under 1mm: (r + 2R)·Δφ/2 ≤ 1mm, r the far end's distance from the axis.

**The shortest pose** is sampled on the same grid, labelled sampled. The difference from the worst is the slack the span must take up there. A free span is drawn taut, so that slack is reported, not drawn.

**In `turns`,** a cable is re-solved at every step, as a belt's band and a chain are. That is not free reuse. Belts are special-cased in four kit paths and three kernel paths, and a cable needs each:
- kit, in `kits/mech/checks.py`: `_stroke` for one slide, a Train or a lift (through `_moving_belts` and `_belt_pairs`); `_grid_turns` and `_Grid`'s rigid and bent sets; `_swing_turns`; `RigidSweep.belts`;
- kernel: `_Bands` in `kernel/measure.py` (`solved`, `placed` and its memo; a cable skips `_hold_length`), as `_pair_units`, `_rigid_sweep` and `_sweep_with_bands` call it; `_slide_lines` and `_across` for grid lines; `reach(at=)`'s `access._moved_belts` and `_Bands(node, pose, hold=False)`.

A cable also needs four things a belt never did. Its waypoints are keyed by their origin (§3). Its chain brackets are read through `moves.rolls` (§3). Rigid means moved by the same motions (above). The root's `cables_ok` vouches for nested cables (§3).

Each free span is swept against everything except the parts its own two stops sit on, the cable's chains, and other cables (cables lie together by design). The parts a stop sits on are `seated`'s: its own part and the parts jointed to it that the same motions move, a board on its tray (fix batch 5, one rule for both checks: `turns` had left out the tray only, so a terminal on its board's edge passed `seated` and `clear` and failed `turns`). They are left out per span, not per cable (fix batch 6): leaving every stop's parts out of the whole cable, a carriage holding the cable's junction ran its skirt through the same cable's still span along the base, and neither check read it. Now a span is swept against another stop's part wherever they move apart; where they never do, `clear` reads them as built, as it reads a still span against the frame (the router's spindle cable lies along the left upright, its clip's part, from the clip on the base on: lying on a face passes `clear`, where a sweep reads it touching). So each span and stop's part is read by one of the two checks (the kernel's `_Bands.cleared`). A free span that meets a part fails at that step: "at x.travel 150mm, y_cable meets y.table: add a clip (a port in via=) to route round it". `reach(..., at=)` and `-o` builds pose it too. `turns` pairs only parts that move apart, so what it leaves out is `cables_ok`'s (decided in fix batch 3: plan Decisions 42 to 45): `seated` puts every stop on its part, and `clear` reads each free span as built against the parts that never move apart from it, and against the parts its stops sit on away from those stops (§6). A span whose ends move apart is read against its stops' parts at each pose it is sampled at too (fix batch 4: the final review's I1, a cable run through the wall its clip is on while every check passed), at those poses only, not between them, and at most 1,000 of them spread over a larger grid; `turns` still never pairs it with them.

**A cable joins nothing in `holds`.** Its flat end cap on a port's face would read as a planar contact in compression, and E1's connection finder would join the frame through it. So it is left out of the finder (`Graph.kids`, `kernel/connections.py`) and out of the weight case, as belts are (`kernel/structure.py:163`). Its mass counts in `mass()`.

## 5. Drawn, and seen

**The body** is a circle of the cable's OD swept along the path: arcs, lines, and the chain's runs and half ring. It is a child body, so renders, `no_interference` and `turns` see it. `export --each` skips it, as it skips every bought part.

**The sweep is guarded (OCCT-049).** `BRepOffsetAPI_MakePipeShell` and `MakePipe`, sweeping a circle along a wire with a joint that is not tangent, return a *valid* solid holding 8% of the volume: they stop at the first kink, silently. The `RightCorner` and `RoundCorner` modes sweep it whole but take 13ms, and both throw `Standard_Failure` on a smooth wire. So `cable_step`:
- builds a path tangent at every joint: arc-line-arc is, by construction, and so is each bracket. Any joint still more than 0.01° off (a rounding, a zero-length line) is filleted at the span's radius before the sweep, so the body is whole. The length stays the path's own;
- checks the body's volume against πr²L, within 1%;
- if short, rebuilds it as one `MakePipe` per path piece, as a compound. That is always full, at 1.2ms against the pipe's 0.32ms.

The bug gets entry OCCT-049 in `docs/superpowers/occt-issues.md`, in the guard's commit, with a trigger test and the guard's test.

**Its faces are tagged by piece:** each free span, the chain section. A pipe has one lateral face per path edge, and the renderer highlights per face. So `render --highlight diagnostics` colours the piece that fails: a span that can't turn, or the chain section when `bend` fails.

**Seen inside its chain.** R1 draws a chain as a solid envelope of its outer section. A cable inside a solid is invisible in every render, since the renderer has no transparency, and only `--section` shows it. So W1 draws `DragChain` as an open channel: its two side plates and its inner-radius web, open along its outer radius. That is the upper run's top, the ring's outside, and the lower run's underside on its tray. The cables show in the upper run and round the bend in the default views, and where they leave the brackets.
- **R1's numbers don't move.** The channel keeps R1's mass per metre (0.61kg/m on an 08.20) through an effective density (`own_density`, as `Extrusion` does at `parts/frame.py:46`), and its outer faces, ports and tray contact stay where R1 put them. The lower run still rests on its tray, on its side plates.
- **A chain and the cables it carries never interfere, by design.** The cable's body is an idealised sweep on the neutral line; a real cable touches crossbars. Their fit is what `slot` and `width` check (§6). So `turns` never pairs them. `no_interference(chain, cable)` passes without measuring, saying why: "x.chain carries z_cable: their fit is cables_ok's slot and width".
- **Its inside is no longer a keep-out.** The cables in it are. A chain with no declared cable carries nothing to hit.

**Which pose to look at.** `cables_ok`'s length line names the worst pose as `-o` overrides ("worst at -o x_pos=150mm -o z_pos=40mm"), so `aicad render` shows it.

**Cost, measured first.** The pipe is cheap: 0.32ms for a 9-edge path with its chain section, against the belt band's 0.9ms. The cost is in the sweep. `_grid_sweep` sweeps each meeting pair along its own lines, and a long cable meets many units. `_Bands`' memo, keyed by the owners' relative translations, misses at every pose for a cable whose ends move apart. So:
- only a span across motions is re-solved per step. A rigid span is swept with its motion's rigid set, as a leaf part is, and the in-chain section is not swept at all (its chain is, and `slot` and `width` check its fit);
- a re-solved span's shape is memoised by its ends' relative translation, as a band is;
- **the budget:** the router's cold `aicad build --checks`, about 65s for 156 checks today, grows by at most 20s with all its cables, `cables_ok` and the sampled worst poses. A span's solve stays under 2ms a step.
- The plan's first task wires one cable on the router through `turns` and `cables_ok` and times it. Over the budget, it stops and reports before building the rest.

## 6. Checks: `cables_ok(self, by=[...])`

`yield from cables_ok(self, by=[x, y, z])` checks every cable in this assembly's tree, and every chain that carries one. It is one call, as `feet_ok(self)` is (`structure/feet.py`, dispatched at `kernel/measure.py`), so no cable goes unchecked, and the chain rules see all a chain's cables together.
- `by=` lists the motions, as `turns` and `covers` take them. A waypoint moved by a motion not listed is refused, naming it.
- At the root it vouches for cables declared in sub-assemblies (§3).
- Warnings are allowable by code: `self.allow("chain-separator", reason=...)`.

**Per cable:**

| rule | verdict | source |
|---|---|---|
| `bend` | the chain's catalogue R ≥ k_moving·d of each cable in it, else an error naming the stiffest cable and the smallest catalogue chain that passes; info: the inner-wall radius R − (hi − d)/2 | igus manual and wiki; datasheets |
| `turn` | each free span is laid at its k·d (§4); one that can't turn there at some sampled pose is an error naming the span, the pose and the room it needs. A stock lead is laid at 10·d of its typical OD, aicad's choice, so for it the same finding is a warning, `cable-turn`. Allowing it keeps this line a warning and nothing more: the span still has no length there (aicad never counts its chord), so `reaches` and `length` fail whatever is allowed (decided in review: plan Decision 26) | igus 2012; LAPP |
| `seated` | every end, clip and junction lies on its part, or on a part jointed to it that the same motions move (a board on its tray: Decision 18 puts a board's terminals on its tray's ports). A clip's port is the cable's centre, so it is at most d/2 and 1mm (aicad's own) off its part. A terminal's port is where the cable enters it, so it is at most the terminal's allowance off its part (the cable runs that far on into the terminal, which sits on the part); a part's own exit is on it. Else an error naming the stop, its part and the gap: "clip x.clip_a is 42.8mm off x.upright: put its port on the face the cable lies on (d/2 = 2.8mm off it, within 1mm more: aicad's own)" (decided in fix batch 3: plan Decisions 42, 43) | aicad's own; the terminals' allowances |
| `clear` | each free span, as built, reaches no more than 0.01mm (aicad's own) into a part that never moves apart from it (the same motions move both: a still span and the frame, at every pose), nor into the parts its stops sit on, away from those stops (their first and last d/2 along it are the stops' own contact). A span whose ends move apart is read against its stops' parts at each pose of its sampled grid as well (the grid, at most 1,000 of its poses spread over a larger one, and its worst and shortest poses: not the poses the sampler refines between two samples, and none between them), each part where its stop's motions put it (fix batch 4; the wording fix batch 5's). A cable lying on a face, exactly d/2 off it, passes. Its chains and every cable are left out, and parts that move apart from it are `turns`', another stop's part among them (fix batch 6: `turns` leaves out of each span the parts its own two stops sit on, and another stop's part only where it never moves apart from the span, so a span is read against every stop's part by one of the two checks). Else an error naming the span, the part and the overlap: "its span 2 (base.y_back to base.y_left) passes into y.mplate (as built: they never move apart, so turns never sweeps them together): 9.6mm³ into it ...: add a clip (a port in via=) to route round it" (decided in fix batch 3: plan Decision 44) | aicad's own |
| `rated` | a cable in a chain, or on a span across motions, must be `flex_rated`; else warning `cable-unrated` (k 10·d, life refused), naming the chain-rated row that would pass | igus failure modes; Kabelschlepp p.2.08 |
| `reaches` | a stock lead, or a cable given `length=`: the worst path (with its bound) plus its end allowances ≤ its length minus its tolerance; else an error naming the shortfall, the pose and the fix: "too short at x.travel 150mm: 412mm needed, the 23HS22's 300mm lead: a junction nearer the motor and an extension Cable". Excess is reported as a coil to stow | StepperOnline drawing; derived |
| `strain` | clamped at both brackets by default; an external clamp (`clamps=`) more than 30·d from the bend warns `cable-clamp`; removing the moving end's clamp (`clamps=(..., None)`) is an error | igus manual p.11–12, 17, 19; Kabelschlepp p.2.13, 2.36–2.37, 2.39 |
| `length` | the cut length (§7), with each term | Solid Solutions; Fairview (A-620) |
| `slack` | info: each changing span's excess at the shortest pose, "a loop or a clip takes it up" | derived |
| `current` | each end's terminal rating against the current of the part at that end (`MotorTorque.current`: 2.8A on a 23HS22) or `current=`; over it warns `cable-current` ("2.8A on JST_PH, rated 2A (JST)"); no rating or no current: not checked, saying which | Digi-Key; JST; RS |
| `resistance` | info: loop resistance from IEC 60228 class 5 (39.0, 26.0, 13.3 Ω/km at 0.5, 0.75, 1.5mm²), as a share of the motor's winding (`MotorTorque.resistance`) | IEC 60228 (unchecked) |
| `life` | info: igus' guaranteed strokes at the k used | igus CF5; guarantee |

**Per chain.** aicad lays the cables across the chain's width in one row: the heaviest at the walls, symmetric (igus manual p.9–10), a separator between neighbours whenever d₁ + d₂ ≤ 1.2·hi (igus designing/filling). The layout is an info line: "| CF10_4G15C | sep | CF10_4X05C |". Because aicad lays it out by igus' rules, the order and symmetry rules can't fail. Only these remain:

| rule | verdict | source |
|---|---|---|
| `slot` | d + max(0.1·d, 1mm) ≤ hi, else an error | igus wiki; Kabelschlepp p.2.04 |
| `width` | the slots plus the separators ≤ Bi, else an error naming a wider catalogue chain. With `separator` unknown: warning `chain-separator` giving the bound ("18mm of slots and one separator in 30mm: passes for a separator up to 12mm; give DragChain(..., separator=)"); a bound under 1mm, aicad's own floor, said to be aicad's, is an error as a slot overflow (decided in review: plan Decision 41) | Kabelschlepp p.2.05 |
| `stack` | a layout that needs a second row is an error naming a wider chain: stacking needs a shelf above 0.5 m/s and 10,000 strokes a year, and aicad lays no shelves | igus designing/filling; manual p.13–14 |
| `fill` | info: Σπd²/4 over the section; warning `chain-fill` above 60% per compartment | Kabelschlepp p.2.05; Dynatect |
| `narrow` | info when Bi < 2·hi; a warning only when R also exceeds 3× the link's height | Kabelschlepp p.2.37 |
| `mass` | info: the declared cables' kg/m against the typical 0.3kg/m the chain's envelope already counts | chainflex g/m; R1 |

**The chain's mass.** R1's envelope weighs about 0.61kg/m, chain and a typical fill, and the open channel keeps that (§5). Declared cables would count the fill twice, about 0.1kg on the router. The plan sources series 08's own kg/m per width. If it can, a chain carrying declared cables weighs the chain alone and the cables add theirs. If not, the channel keeps R1's figure and the `mass` line names the overlap.

## 7. Outputs

**The cut length:**

L_cut = ceil₁₀( L_free,max·(1 + s) + L_chain + Σ bracket-to-clamp + Σ end allowances + Σ loops )

- **L_free,max:** the free spans at their sampled worst, with the sampling bound added (§4), and the pose named.
- **s:** 5%, on free spans only.
- **L_chain:** `DragChain.length`, on the neutral line, in whole links: Kabelschlepp's installation target.
- **The in-chain band ±π·e** (e = (hi − d)/2: ±15mm for a 5.5mm cable in series 08) is printed beside it, not added. The research's formula adds π·e, but its own worked run leaves it out. The installer sets the in-chain length at the clamp marks, so the cable in the chain is cut to its target.
- **Bracket-to-clamp:** 0 with the default bracket clamps.
- **Tolerance:** +25mm up to 305mm, +51mm to 1524mm, +102mm to 3048mm, all −0.

**Never short.** No term is rounded down. The path is the arc-line-arc's own length, never a chord less a fillet. The worst carries its bound, and the cut rounds up to 10mm. So the cut is never under the solved path plus its allowances. The errors left are on the plus side, where A-620's band puts them, except the in-chain band, which the installer takes up at the clamp marks.

**The research's run, recomputed.** It holds. Its chain is a 600mm stroke on R48: igus' 300 + 195 = 495mm comes to 25 links, 500mm, as `DragChain.length` rounds it. Its 550mm of free spans is read as a sampled worst with its bound included. Then 550 × 1.05 + 500 + 21 = 1098.5, cut 1100mm, +51/−0.

`aicad build --checks` prints it on `cables_ok`'s `length` line, as `belt_ok` prints a belt's, here for the research's X-motor run:

"x_cable: cut 1100mm +51/−0 (A-620): free 550mm at -o x_pos=300mm (sampled at 1mm, its 0.5mm bound included; ×1.05, typical) + chain 500mm (25 links; ±15 off its neutral line) + JST_XH 10 (typical) + FERRULE_05 11 (sourced)"

**`aicad export parts/router.py --format cables`** writes `out/cables/`. It is its own writer (a new `kernel/cable_export.py`), not a geometry format. `kernel/export.py`'s pipeline (`_prepared`, `_export`) makes solids; this reads records. Export already runs the model's checks (`export` is not in `actions.py`'s `READS`). So the writer reads each `cables_ok` result's record (`CheckResult.inputs`: per cable each term with its provenance, the poses, the clamp marks; per chain its layout) and solves nothing again. The CLI's `--format` choices (`cli.py`) gain `cables`.
- **A model with no `cables_ok`** is refused. The worst pose needs the motions, and only `cables_ok(by=)` names them: "parts/router.py declares 6 Cables and checks none: add yield from cables_ok(self, by=[x, y, z]) in Router.checks()". A cable no `cables_ok` covers is refused the same way, by name. A model with no `Cable` is refused: "no Cable to cut".
- **A failing `cables_ok`** writes nothing, and the reply lists the failing lines. A cut list from a failing check is a list of wrong lengths. Warnings write, and the cut list's header lists them.
- A cable that two `cables_ok` calls check (the root's and a sub-assembly's) is written once, from the root-most.

It writes:
1. **`router.cuts.tsv`, the cut list.** A row per cable:
   - its path, spec, cores × mm² and OD;
   - each term above, with its provenance (sourced, typical or parameter);
   - L_cut and its A-620 band;
   - the worst and shortest poses, each as `-o` overrides, and the worst's sampling bound;
   - the in-chain band;
   - **clamp marks:** each strain relief's distance from end A, so the installer sets the in-chain length with the chain mounted. Kabelschlepp: "Never measure cable length by placing the cables in a carrier system that is lying flat".
   - g/m and weight.

   Two blocks close it:
   - **To buy:** metres per cable type in one unit (WireViz's BOM lesson: mixed units split rows), terminals per type, ferrules per size. No rounding to reels: no source gives reel steps.
   - **Chains:** each chain's cross-section as laid out, with its separators and fill.
2. **`router.harness.yml`, a WireViz harness:**
   - **connectors:** one per end port, named by its path, `type` its terminal, `pincount` the cores. A junction is one connector with two cables on it.
   - **cables:** one per `Cable`: `wirecount`, `gauge` in mm², `length` the cut length in metres, `shield`, `type`. A row with sourced `colors` gives them (the 17HS19's lead: BK, GN, RD, BU).
   - **connections:** straight through, pin i to wire i. `pinlabels` come from the lead where sourced (A+, A−, B+, B−). Chain cables have no sourced core colours, so none is given.
   - **metadata:** the machine and "lengths computed by aicad (W1)".
   - If a `wireviz` command is on PATH, the export runs it and keeps its `.svg`, `.html` and `.bom.tsv` beside the YAML. Otherwise the reply says how to install it. aicad never imports it. GraphViz's `dot` is on this machine; `wireviz` is not.
   - The plan pins one WireViz release's keys from its `syntax.md` in a test that runs WireViz when installed and skips otherwise.

## 8. Showcase

**`examples/router`.** Moving table, so only Z's motor and the spindle ride a chain. The lengths come from the build, not from this spec.
- **Z's motor:** its `LEAD_23HS22` to a `JST_XH` junction on X's plate (3A over its 2.8A). Z's motor and X's plate are two bodies that only X moves, so the span is rigid (k_fixed). Then `CF10_4X05C` through X's chain, clipped down the left upright, to `FERRULE_05` ports on the tray. The junction sits where the turn into the moving bracket fits; `turn`'s message gives the room.
- **The spindle:** `CF10_4G15C` from its `lead`, a free span across Z's 80mm to a clip on X's plate, then X's chain, to `FERRULE_15` ports on the tray.
  - The row is the research's VFD spindle cable. Running a 48V DC spindle on it is the example's stated choice: no datasheet covers DC spindle leads.
  - The DC52 draws about 10.4A (500W in at 48V, derived). No terminal in the catalogue is rated for it, so the spindle ends in ferrules, and `current` says it is not checked.
  - **Unsure:** whether the Z span can turn at 45mm (k_moving·d, 5 × 9mm) between the spindle's top and X's plate over Z's travel. If not, Z gets its own `IGUS_08_10_R48` (240mm, 12 links).
- **X's and Y's motors** are still. Their 300mm leads can't reach the tray: the showcase gets there through `reaches`' message. Each gets a junction by its motor and a `CF9_4X05` extension clipped along the frame (rigid spans, k_fixed). Y's run must clear the moving table, which `turns` checks.
- **X's chain changes.** `bend` fails the spindle cable on R38 (needs 45). The two cables need a separator (9 + 7 ≤ 18) and take 18mm of slots. `IGUS_08_20_R48` passes only for a separator up to 2mm; `IGUS_08_30_R48` up to 12mm. The example takes `IGUS_08_30_R48` (360mm, 18 links) and allows its `chain-separator` warning with that reason.
  - **To confirm:** its bend height (115mm against 95) and outer width (38.2mm against 28.2) still pass `turns`. The chain's top sits just under Z's motor today.
- **The old R38 chain stays as a test fixture:** it fails `bend` on the spindle cable, naming R48.
- **It passes:** `cables_ok(self, by=[x, y, z])`, `turns` over the three axes with the cables, and `export --format cables`, within §5's budget. The default render shows both chain cables in X's open chain. The docstring's bill of materials lists each cut length and the metres to buy.

**`examples/plotter`.** Both motors are still; the pen carriage rides X.
- **A board:** the catalogue's `EIBOTBOARD`, the plotter's natural controller (two steppers and a servo), on a printed tray on the base, with its screws checked. Where it goes is the plan's.
- **The SG90:** its lead to a junction on the pen carriage, then `CF9_3X014` (4.0mm, needs R20) through a new `IGUS_08_10_R25` on the gantry (105mm stroke: 180mm, 9 links, 69mm tall) to the board. The SG90's lead length is not sourced, so the example states it.
- **The two NEMA 17-40s** state `lead="LEAD_17HS19"`, labelled typical for a generic motor. Each runs straight to the board if `reaches` passes, else through a junction and an extension.
- **A test** shows `CHAIN_10X15_R18` refused for the servo cable, naming R20 and `IGUS_08_10_R25`: the research's "the plotter moves from R18 to R25".
- **Unsure:** where a 69mm-tall chain fits on the gantry. If none does, the servo cable runs as a clipped free span across X, and the showcase exercises `turn` at k_moving and `rated` instead.

**Help:**
- `aicad help cables`: the declaration, a clip's direction, junctions, clamps, the rules, the cut formula and why it is never short, the export and WireViz, with a worked axis the tests build, as `help belts` has.
- `aicad help cutting`'s drag-chain paragraph points to it.
- `aicad catalog cable`, `aicad catalog terminal`; `aicad catalog connector` lists terminals and connectors.

**Skill:** `building-mechanisms` gains a cable item: choose the cable first and the chain by `bend`; join stock leads before the moving bracket; point each clip's n the way the cable runs; `yield from cables_ok(self, by=[...])`; export the cut list.

## 9. Out of scope

- **A hanging cable's shape.** Free spans are drawn taut; their slack is a length. Drape is a physics simulation, which the user has deferred. A sagging loop can hit what the taut one misses; the `slack` line says where to tie it up.
- **Paths other than arc-line-arc.** Where none fits at R, aicad refuses and names the room needed. It lays no three-arc turns and no coils.
- **A proof that oriented spans are convex.** Sampling with a bound makes it unnecessary (§4).
- **Transparency in the renderer** (an x-ray view). The open channel shows the cables; `--section` shows the rest.
- **One kind for terminals and panel connectors.** `Connector` stays an envelope for `Plug`; merging it with `Terminal` waits for a reason.
- **A rolling loop without a chain.** No source gives its length or behaviour. A moving cable either rides a chain or is a free span checked as above.
- **Board connectors as ports, limit switches, the enclosure.** No switch is in the catalogue. A switch cable can end on a `Datum.frame` port.
- **Pinouts beyond straight through,** schematics, labels, EMC and shield termination, ampacity and derating. The research sources terminal ratings and IEC 60228, nothing more.
- **Speed and acceleration ratings.** Desktop rapids (0.1m/s) are 20 to 100 times under igus' 2 to 10m/s.
- **A flex-life verdict at a stated duty.** Life is info.
- **Branching harnesses and bundles:** splices, breakouts, formboards, a bundle's diameter, tie spacing.
- **Shelves, stacked layouts, gliding chains, travel over 5m.**
- **Sizing a chain from scratch.** Messages name the next catalogue chain that passes; there is no optimiser.
- **Data the research didn't find:** USB, DC-spindle and servo cables, Helukabel, crimp strip lengths, service-loop practice, reel lengths. They stay parameters or labelled typicals.

## 10. Success criteria

1. **Units:**
   - **Data:** each `CableSpec` and `Terminal` row matches the research's tables, pinned, each terminal's rating with its source. CF130UL keeps 6.5mm and 60g/m.
   - **Largest cable per chain:** d_max = R/k gives 3.6, 5.0, 5.6, 7.6 and 9.6mm at R18, R25, R28, R38 and R48 (5·d).
   - **The generic chain:** `CHAIN_10X15_R18` fails `bend` with `CF9_3X014`, naming R20 and `IGUS_08_10_R25`. With two 6mm cables it also fails `bend` (30 needed), and `width` warns with a 1mm bound: 14mm of slots in 15, and 6 + 6 ≤ 1.2·10 demands a separator.
   - **The research's gantry chain:** two CF10 4x0,5, a CF9 INI and a CF10 4G1,5 come to 32mm of slots, a separator between every pair, overflowing 08_20 and 08_30, 27% fill (160 of 600mm² in an 08_40), and R48 required.
   - **The cut:** 550 × 1.05 + 500 + 21 = 1098.5 cuts at 1100mm, +51/−0, with a 600mm stroke's R48 chain at 25 links. The A-620 bands hold at 300, 1500 and 3000mm.
   - **Turns:** an end leaving +x and a clip 35mm ahead and 200mm to its side running +y, at R35, is a quarter arc and 165mm of line, 220.0mm (the draft's fillet model gave 193.1). The span passes through the clip along it. Two points 60mm apart that need a U-turn at R45 are an error naming 90mm.
   - **The chain section:** the cable's in-chain length is `DragChain.length` at every pose of `turns`, and the band is ±15mm for 5.5mm in series 08.
   - **Waypoints across sub-assemblies:** the feasibility's machine as a test. Root, X placed `axis="-y"`, Z turned 90° on X's plate. A cable through a forwarded port, a grandchild's port and X's chain lands on the `-o` rebuild's frames at turns' grid steps and at `Slide.to()` poses. Keyed by `port.owner`, the forwarded port stays put, and read through `moves.get`, a bracket is 75mm off: both pinned as the bugs they were.
   - **The gate:** a waypoint behind an unexported child is `bad-cable` with A1's words; a level-by-level forwarded frame port passes; the root's `cables_ok` checks a cable declared in X without refusing X's private ports.
   - **Junctions:** a stock lead through a chain is `bad-cable`, naming the junction and the chain cable.
   - **Strain relief:** a moving end with its clamp removed is an error; an external clamp at 31·d warns.
   - **Electrical:** a 2m run in 0.5mm² adds 0.156Ω, 17% of a 0.9Ω winding. 2.8A on `JST_PH` warns; on `JST_XH` it passes. `Plug(connector=JST_XH)` is refused, naming the difference.
   - **OCCT-049:** the trigger test sweeps a circle along a wire with a sharp joint and gets a valid solid short of πr²L. The guard's test gets a full body from `cable_step` on the same path.
   - **Seen:** a cable in an open chain has faces in the default top view's image; the chain's mass per metre is R1's; `no_interference(chain, its cable)` passes saying why; `turns` never pairs them.
   - **`holds`:** a cable ending on a frame's face adds no joint and no load path.
   - **Export:** a model with Cables and no `cables_ok` is refused naming the call to add; a failing `cables_ok` writes nothing.
   - **WireViz:** the YAML loads, has the three sections, and gives each cable its cut length in metres. The pinned-keys test runs WireViz when installed and skips otherwise.
2. **Properties (Hypothesis).** Each invariant is committed as a Hypothesis test, small and derandomised under the `ci` profile, with a `fuzz` run before merge:
   - **Never short:** for random oriented ends, R and one- to three-slide boxes, the reported worst free length is at least the maximum of a 0.1mm sweep, and at most that plus its bound.
   - **The bound's premise:** a span's length changes by no more than its ends' relative displacement, on random spans and steps.
   - **The path:** never shorter than the straight line between its ends; tangent at every joint; nowhere tighter than 1/R; through every clip along its direction.
   - **The chain:** the in-chain length equals `DragChain.length` at random positions, strokes and chains.
   - **The cut:** monotonic in each allowance, in slack and in loops; a multiple of 10mm; never below the sum of its terms, and under 10mm above it.
   - **The sweep:** the body's volume is within 1% of πr²L on random tangent paths, and on paths with a kink after the guard.
   - **The layout:** symmetric, the heaviest at the walls, a separator wherever d₁ + d₂ ≤ 1.2·hi.
3. **Real models:**
   - `examples/router` and `examples/plotter` build clean, wired, with `cables_ok` and `turns` over their axes, every moving span re-solved at each step.
   - The router stays within §5's budget: its cold `build --checks` at most 20s over today's 65s.
   - A fixture with a cable under a moving table proves `turns` catches a free-span snag.
   - A `length=` cable too short at one pose fails at that pose, naming it.
   - `aicad export --format cables` writes the cut list and the harness for both.
4. **Discovery:** `aicad help cables`, `aicad catalog cable`, `aicad catalog terminal` and `aicad catalog connector` cover the model. Every refusal names its fix: the chain that passes, the junction to add, the room a turn needs, the field to give.
5. **The after-probe.** Before implementation, a baseline probe runs the router brief on master after R1, with one added line: "route every motor and spindle cable to the controller, and give a cut list and a harness diagram". It sets the numbers, as R1's did. After W1, a fresh agent on the same brief:
   - declares every cable as a `Cable`, with no hand-written length sums and no assumed ODs or radii beyond the research's open parameters;
   - joins stock leads before the chain;
   - reaches a passing chain by following `bend`'s message;
   - sweeps the cables with `turns`;
   - exports the cut list and the WireViz YAML;
   - needs fewer calls than the baseline and has no cable stuck point.

## Decisions

- **A cable is a part, declared like a belt.** The belt showed that "name the ends and wraps, aicad solves the path" is what agents get right. A sweep the agent drew itself would put the bend radius and the pose back in its hands.
- **Ports are the waypoints, and a terminal is a port's hardware.** No clip, clamp or route types. Ports already carry `hardware=`, and a via port is a clip. Fewer types is fewer ways to fail first time.
- **Every waypoint has a direction, and a span is arc-line-arc.** A cable leaves a motor, passes a clip and enters a bracket along set directions. A polyline filleted at its corners ignores that and comes out up to 66mm short, and it misses its clips. Arc-line-arc is the shortest shape that leaves and arrives the right way at R, so it is the length a cable needs and never less. A clip's direction is the agent's, since only it knows which way the cable is tied. The sign is aicad's, since the order fixes it.
- **A new `Terminal` kind, not an extended `Connector`.** `Connector` is a panel socket's envelope, required and validated, read by `Plug`, two lints, the catalogue reply, examples and skills. Optional envelopes would make every one of those handle a connector with none. A terminal needs other things: an allowance, a rating with its own source, pins. A separate sourced kind gets per-value sources for free and touches nothing that works.
- **A cable reads ports through A1 exports, gated at the cable.** A cable spans the machine, so the alternative is splitting every run at each sub-assembly. The probe showed today's machinery resolves every waypoint, so the draft's fallback is gone. Declarations already read any attribute ungated; W1 adds a gate, A1's own words, and lifts none. It places nothing and reads placed frames, as a check does, so A1's encapsulation holds.
- **Waypoints are keyed by origin; brackets through `rolls`.** That is how a step's moves are keyed: by leaf part, with a chain's rigid move and travel kept apart. Keying by owner misses forwarded ports, and reading the chain's `Roll` puts both brackets at half the travel.
- **Rigid means moved by the same motions.** Two bodies on one carriage don't flex the cable between them. Read as "one body", the showcase's Z-motor span would take k_moving and fail falsely.
- **One cable per run, and a junction is a shared port.** Stock leads aren't chain-rated, so the research puts the joint on the carriage. Two cables let each be checked as what it is: a fixed length that must reach, and a length to cut. A lead in a chain is an error, not a warning: the research says it must not enter.
- **One check call for all cables, motions given once.** `cables_ok(self, by=)` follows `feet_ok` and `turns`. Per-cable calls could be forgotten, and the chain rules need a chain's cables together. Naming the motions, as `turns` does, keeps the poses explicit.
- **aicad lays out the chain and clamps it at its brackets.** igus' rules have one answer for a single row. Both makers clamp at both ends, and the integrated bracket clamp is the default, so the agent declares clamps only when they differ.
- **The worst pose is sampled with a bound, not read at the corners.** Corners are exact only for convex lengths, and oriented spans aren't proven convex. A span's length moves no faster than its ends, so 1mm samples plus 0.5mm per slide can't under-count. It is arithmetic on a few hundred poses, cheap beside the sweep. A `Swing` and the shortest pose use the same grid.
- **A free span across motions takes k_moving.** It flexes every stroke. This is aicad's reading, stated in the rule; k_fixed there would be a false pass.
- **The catalogue R is compared with k·d,** as the industry does. Whether igus quotes R to the centre line or the inner wall is unstated, so the inner-wall radius is an info line.
- **Slack only on free spans; π·e is a band, not a term.** Slack in a clamped chain is a fault. The 5% default is Solid Edge's, stated and overridable. The research's worked run leaves π·e out, and the installer sets the in-chain length at the clamp marks.
- **The sweep is checked, not trusted.** OCCT returns a valid solid with 8% of a kinked cable and says nothing. A tangent path, a volume check and a per-piece fallback cost under 2ms. A silent stub would pass every interference check it should fail.
- **The chain is drawn open, not hollowed shut or made transparent.** The user asked to see the wire in its chain. A closed shell still hides it, and the renderer has no transparency. An open channel shows the cables in the default views and keeps R1's outer faces, tray contact and mass. A chain and its own cables are left out of interference, since their fit is a rule (`slot`, `width`), not a clearance.
- **Cables join nothing in `holds`.** A cable carries no load between parts. A flat end cap on a face would read as a joint and make a frame look held by its wiring.
- **Measure before building the sweep.** Seven special-cased paths and a memo that misses for moving spans could make the router slow. One cable timed on the router decides, against a stated budget, before the rest is built.
- **The cut list reads `cables_ok`'s records, and needs them.** The worst pose depends on the motions, which only `cables_ok(by=)` names. Solving them again in export would be a second, unchecked answer. A model with cables and no check gets a refusal naming the line to add.
- **Refuse R18, don't relax k.** The research's sharpest finding is that the cheap chain carries no rated cable. Accepting hobby wire quietly would hide the one decisive number.
- **The width check warns with a bound when the separator is unknown.** igus publishes no separator thickness for series 08, nor for the generic chain (Kabelschlepp's dividers are 0.30in in its worked example: `chain_fill_rules.md`). A guessed one would decide a fit by assumption. The floor is an assumption too, but it cuts one way: it can only fail a layout that leaves under 1mm per separator, never pass one, and a thinner separator is given with separator= (plan Decision 41).
- **Bi < 2·hi is info unless R > 3× the link height.** Every series 08 chain under 30mm wide has Bi < 2·hi, and Kabelschlepp only says it "may become unstable". A warning on every micro chain would be noise.
- **No rolling loop in W1.** It is unsourced. If Z's span can't turn at its radius, Z gets a catalogue chain, which every rule already covers.
- **WireViz is an export, not a dependency.** It computes no length, and aicad computes the lengths. YAML keeps the boundary clean. WireViz is GPL-3.0 (to confirm in the plan) and aicad is Apache-2.0, so aicad runs it only if installed and never imports it.
- **What `turns` leaves out is `cables_ok`'s (fix batch 3).** `turns` pairs parts that move apart, and never a span with what its own stops sit on (per span since fix batch 6: per cable, a part one stop sits on was left out of the cable's other spans too, which `clear` reads against it only where they never move apart, so a carriage could run through the same cable's span along the base). A clip 40mm off its part, and a still cable through the frame, passed every check (the router's Task 9 floating clips, and a 75mm³ overlap in its first X lead route). `seated` and `clear` read the cable as built, against the parts that never move apart from it, so they cost no sweep (plan Decisions 42 to 45). A span whose ends move apart is the one exception: it flexes against the parts its own stops sit on, which no check paired (fix batch 4), so `clear` reads it against them at its sampled poses, not in `turns`' continuous sweep: a cable lying along its clip's face stays 0.01mm off it, which a sweep can't prove apart between steps without bisecting every one.
- **Outputs stay in two files.** The cut list carries the clamp marks, the buying block and the chain sections; the harness carries the diagram. Labels and reel rounding wait for data.

## Outcome

W1 was built from master `54661744`: 12 planned tasks, Task 9b and 7 review-fix batches, 108 commits and 16 merges (`git log master..w1`). The plan was written prototype-first: its planner ran Tasks 1 to 9 (Task 9's steps 1 to 6) and Task 11 in a scratch clone, so their code went into the plan whole. Tasks 1 to 9 were cherry-picked from that prototype unchanged (kept as branch `w1-proto`). Then:
- **Reviews of Tasks 1 to 9:** nine task reviewers and a soundness lens. Every task needed fixes: 2 Critical, 29 Important and 66 Minor, several sharing a cause (`.superpowers/sdd/w1-review-summary.txt`). The two Critical: a cable that two slides bend was checked only on G2b's grid lines, and a `CableSpec` or `Terminal` of your own crashed the rules.
- **Tasks 10 and 11** (the plotter; the help, skill and guide) were built by their own agents. Task 11 had its own review (1 Important: `.superpowers/sdd/w1-task-11-review.md`).
- **Task 9b** was added by the controller after the user asked about the floating cable ends in the baseline's render. It overrode plan Decision 30: a drag chain's mounts in the kernel, a riser under X's chain, every clip and junction on material, and X's and Y's motor runs.
- **Seven fix batches:**
  - batch 1 (three fixers: sweeps, data, rules) and batch 2 took the task reviews;
  - batch 3 added `seated` and `clear`, after Task 9b found that nothing checked a still cable against a still part;
  - batch 4 took the final review and after-probe a;
  - batch 5 took batch 4's re-review and after-probe b;
  - batches 6 and 7 took the findings left after those.
- **Six re-reviews:** batch 1's three areas, batch 2, batch 4, and batches 5 and 6 together. Four were not ok, and each sent an Important on: batch 1's sweeps and rules (to batch 2), batch 4's 3D sampler (N1, to batch 5) and batch 5's mount by contact (I1, to batch 7). The final review was the first review of batch 3, of Task 9b's kernel half and of Task 10. Batch 7 was checked by its tests only (454 passed, 1 skipped; the ledger).
- **A final whole-branch review** (one agent, `w1` at 2e2e35c9, 79 commits): no Critical, 3 Important, 11 Minor (`.superpowers/sdd/w1-final-review.md`). Batch 4 fixed all of them but I2, the budget, which the close measured, and m9, WireViz, which needs the user.
- **Two after-probes,** a fuzz-profile run and the full suite.

Master was merged in three times (2e2e35c9, cb349faf, 012e0a6c). The ledger is `.superpowers/sdd/progress.md` from "W1 started". The briefs, reports and reviews are `.superpowers/sdd/w1-*`.

**What shipped** (spec §1-8), with the changes made during review:
- **Cable data** (`parts/cable_data.py`):
  - ten chain-cable rows and two stock leads (`LEAD_17HS19`, `LEAD_23HS22`) as `CableSpec`, and seven terminals as a new `Terminal` kind;
  - `ChainSpec.separator`;
  - a spec of your own has its plain values labelled given and checked (Decision 38, batch 1), and `Plug` refuses a `Terminal`;
  - `aicad.A`, a current unit, for `Cable(current=)` (batch 5).
- **`lead` ports** on `Nema`, `Spindle` and `Servo`; a motor's spec names its stock lead (`lead="LEAD_17HS19"`).
- **`Cable(spec, ends=, via=, slack=, loop=, length=, current=)`:**
  - ports are its ends and clips, a `DragChain` in `via=` is its chain section, and a port two cables share is a junction;
  - waypoints resolve at any depth through A1's exports, gated in A1's words;
  - a stock lead through a chain is refused, naming the junction and the chain cable.

  Review added four refusals, each naming its fix:
  - a chain's own bracket port as an end or a clip (Decision 39). Read as a waypoint it moved half the travel, and its cut came out about 300mm wrong;
  - a waypoint outside the cable's assembly, a Part given for its port, and a parameter that shadows a port (batch 4).
- **The path** (`parts/cable_path.py`):
  - each free span is the shortest arc-line-arc at k·d: exact in a plane, Newton's method off it, never shorter than its chord;
  - the chain section is `DragChain.length` at every pose;
  - the worst pose is sampled at 1mm with 0.5mm per slide added, so the cut is never short.

  Review changed:
  - a span that can't turn has no length: `length` and `reaches` fail there, and no chord is ever counted (batch 1; Decision 26);
  - the sampler stops at its first broken pose (Decision 45: 19.1s to 1.7s on a three-slide grid that can't turn);
  - it refines down to 0.01mm where a span's word may change, since the length jumps there (batch 4; Decision 33);
  - off a plane its margin is also the straight's reach (batch 5; Decision 3: 0 of 297 windows missed, from 6).
- **The body:** one `MakePipe` per piece with a volume check (OCCT-049); a piece under 1e-3mm is left out (OCCT-051). Cables count in `mass()` and join nothing in `holds`.
- **The drag chain:**
  - drawn as an open channel at R1's mass, so its cables show, and swept and measured as R1's closed envelope (Decision 40);
  - its mounts are left out of the steps, proved once against the chain's whole sweep. A mount is a part jointed to a bracket port (Task 9b), or one touching a bracket's end within 1mm and moving with it (batch 5). A cable or belt never is (batch 7: as a mount, a cable 943mm³ into the chain had passed).
- **`turns`:**
  - it re-solves every cable at each step and measures it piece by piece (plan, Measured 2: +10.9s on the router as one unit, +1.9s by pieces);
  - a cable that two slides bend is proved over the whole box, not on grid lines (batch 1, the Critical), by relative motion (batch 2: a valid model had failed in 87.6s, and passes in 1.16s: `.superpowers/sdd/w1-fix2-report.md`);
  - a span's own stops' parts are left out per span, exactly where `clear` reads them (batch 6; Decision 44).
- **`cables_ok(self, by=[...])`:** twelve rules a cable (bend, turn, seated, clear, rated, reaches, strain, length, slack, current, resistance, life) and six a chain (slot, width, stack, fill, narrow, mass). Each names its source, and a failure names the catalogue entry that passes. Review added:
  - `seated` and `clear` (batch 3; Decisions 42 to 44). A clip lies at most d/2 + 1mm off its part, a terminal at most its allowance, and a still span reaches no more than 0.01mm into a part that never moves apart from it. A span whose ends move apart is read against its stops' parts at up to 1,000 sampled poses (batch 4, the final review's I1: a cable had run 1,677mm³ into its clip's wall with every check passing);
  - one rule (`sits_on`) for the parts a stop sits on, in `turns` and `cables_ok` alike (batch 5, from after-probe b);
  - an unpublished separator is at least 1mm, aicad's own floor, which can only fail a layout (Decision 41);
  - `by=` refuses a motion `build()` doesn't keep, a carried `Follower`, and a motion declared above the cable's assembly that moves a part below it.
- **`aicad export --format cables`:**
  - it writes a cut list (`<root>.cuts.tsv`: each term with its provenance, the A-620 band, the poses, clamp marks, metres to buy, the chains' sections) and a WireViz harness (`<root>.harness.yml`, JSON as YAML: Decision 27);
  - it reads `cables_ok`'s records, so a failing line writes nothing;
  - review: ferrules are bought one per conductor (batch 1), and each connector takes its terminal's pin count (batch 5);
  - `aicad export --no-checks` for the geometry formats (Decision 28).
- **Showcases:**
  - `examples/router`: seven cables. Z's motor and the spindle run through X's chain, now `IGUS_08_30_R48`; X's and Y's motors run along the frame. The chain's moving end sits on a riser, a mast over Z holds the spindle cable's clip, and each motor is turned on its shaft toward its junction. 250 checks pass, one warning allowed (`chain-separator`). Its cut list, pinned in `tests/test_router.py`: the spindle's CF10_4G15C 1600mm (+102), Z's CF10_4X05C 1310mm, X's CF9_4X05 1090mm and Y's 430mm (+51 each), the three leads as they come.
  - `examples/plotter`: an EiBotBoard on a printed tray, both motors' stock leads to it, and the servo through a junction and a CF9_3X014 free span across X (no chain fits: Decision 36). 201 checks pass (`.superpowers/sdd/w1-fix6-report.md`).
- **Help and discovery:**
  - `aicad help cables` and its MCP resource, and `docs/guide/cables.md`;
  - the building-mechanisms skill's `cables` item (its Check list kept at 12 by folding `bearing-retention` into `guide-rods`: Decision 31);
  - `aicad catalog cable`, `terminal` and `connector`;
  - a cable's stops count as used ports (Decision 35).

**Older behaviour fixed on the way:**
- **Belts on a swing:** a belt whose idler a `Swing` moves is re-solved at each step. Before, it failed "they touch as built" (Task 3; pinned in batch 1).
- **R1's drag chain:**
  - its moving end floated over X's plate (33.5mm with R48: Decision 30), and a part placed within a millimetre of a chain made the sweep rebuild the chain at every bisection;
  - that cost the router 223s cold in planning (plan, Measured 11) and after-probe b 421s (`.superpowers/sdd/w1-fix5-report.md`);
  - with mounts, probe b's build takes 153s (the same report), and the example router's about 85s (`.superpowers/sdd/w1-budget.txt`).
- **`holds`** no longer reads a drag chain as solid PA: its material is its own, at R1's mass (`.superpowers/sdd/w1-final-review.md`, "Held").
- **`aicad export`** re-ran every check: 6 minutes for a STEP in the baseline probe (plan, Measured 9). `--no-checks` skips them for the geometry formats.
- **Export's unknown-format refusal** printed the value's repr; it now prints it as given (final review m5).

**Testing practice:**
- **Fuzz:** each invariant of §10.2 and of the fixes is a committed Hypothesis property under the `ci` and `fuzz` profiles: 27 tests in nine `test_fuzz_w1_*` files under `tests/parts` and `tests/mech`.
  - They found three bugs before merge. A half turn was drawn with NaN points, and the length jumps where a span's word changes (both while planning: plan, Measured 12; the second again in the fuzz profile, fixed in batch 4: Decision 33). A port inside a compound body read as off it (batch 5).
  - The fuzz profile passed 25 of 25 at batch 5 (eight files, 21m23s: `.superpowers/sdd/w1-fix5-report.md`) and all 27 tests in the nine W1 fuzz files on the final runs: 18 of 18 in five files (40m10s under load: `.superpowers/sdd/w1-fuzz-final.txt`), then 9 of 9 in the other four (3m20s: `w1-fuzz-final2.txt`).
- **OCCT:** two new entries, each with a pure-OCP repro that asserts the bug, and aicad's guard tested apart:
  - OCCT-049: `MakePipeShell` and `MakePipe` stop at a kink and return a valid solid, 0.500 of πr²L on two lines at 90° (plan, Measured 6; `tests/occt/test_occt_049.py`);
  - OCCT-051: `MakePipe` along a spine under about 3e-4mm returns an invalid solid (`tests/occt/test_occt_051.py`).
- **Tests that could not fail were made real** (the final review's I3, batch 4): the snag is a table's leg on a slide over a still cable; the guard runs OCCT-049's own kinked spine; the chain section sums its drawn pieces; both machines' export tests read the harness.
- **The full suite** on `w1` 012e0a6c: 11,710 passed, 1 skipped, 0 failed, in 37m55s (`.superpowers/sdd/w1-suite.log`). The skip is the WireViz test: WireViz isn't installed.

**§10 success criteria:**
1. **Units:** met. The worked numbers are pinned (the plan's "Success criteria → their tests or evidence"):
   - d_max 3.6, 5.0, 5.6, 7.6 and 9.6mm at R18 to R48;
   - `CHAIN_10X15_R18` fails `bend` with CF9_3X014, naming R20 and IGUS_08_10_R25, and two 6mm leads warn `width` with a 1mm bound;
   - the gantry chain's 32mm of slots and 26.7% of an 08_40 (160.2 of 600mm²);
   - the cut, 1098.5mm cut at 1100mm +51/−0, and A-620's +25, +51 and +102;
   - the quarter turn, 219.978mm (the fillet model gave 193.1), and the U-turn's 90mm;
   - ±14.92mm off the neutral line; 0.156Ω, 17.3% of 0.9Ω; OCCT-049's half-volume pipe.

   The depth, gate, junction, strain-relief, "seen", `holds` and export cases each have their test in the same table. WireViz itself never ran (carry-overs). Two pins are weaker than they read: d_max is the test's own arithmetic, and the gantry chain's overflow runs no rule (final review, carry-over 14).
2. **Properties:** met, with the bound's premise held within a word. Every §10.2 property is committed and passed the fuzz profile. The premise (a span's length changes no faster than its ends move) is false where the shortest word changes: the length jumps there, 0 to 2πR + 1 for 1mm (plan, Measured 12). So the property is tested within a word, and the sampler refines where the word may change (Decision 33).
3. **Real models:** met.
   - The router (250 checks) and the plotter (201) build clean, wired, with `cables_ok` and `turns` over their axes.
   - The budget: +6.9s against +20s (below).
   - A table's leg on a slide over a still cable fails `turns` at −13.48mm, and 5.5mm higher passes (`tests/mech/test_w1_cable_turns.py`).
   - A `length=` cable too short at one pose fails at that pose (`tests/mech/test_w1_cable_rules.py`).
   - `export --format cables` writes both machines' cut lists and harnesses, each read by its test.
4. **Discovery:** met. `aicad help cables` and `aicad catalog cable`, `terminal` and `connector` cover the model (`tests/test_w1_discovery.py`). Every refusal names its fix (the final review's m6 and m10, fixed in batch 4). Probe b still found two answers only by failing: why a clip's port sits up to 1mm off its face, and the chain's slot positions (`docs/superpowers/practice/probe-metrics/FINDINGS.md`, "Found but didn't answer", rows 13 and 14).
5. **The after-probe:** partly met (below).

**The budget** (spec §5, §10.3): the router's cold `aicad build parts/router.py --checks --no-skills`, back to back, twice each, at a load of about 3.5 (`.superpowers/sdd/w1-budget.txt`):
- master: 81.1s and 76.2s, 156 checks;
- `w1`: 85.8s and 85.2s, 250 checks.

The medians are 78.7s and 85.5s: +6.9s, inside the spec's +20s. The spec's "about 65s" for master came from a quieter run (the plan measured 73.7s), so read against 65 + 20 = 85s the median is 0.5s over. The back-to-back difference is the measure. The docs' "about 110s cold" is corrected to 85s (the final review's I2).

**The after-probes** (`docs/superpowers/practice/cable-probe-after/`, its `COMPARISON.md`): two fresh Sonnet agents on the baseline's brief, which is to wire the router for manufacture. The baseline (`docs/superpowers/practice/cable-probe/project/REPORT.md`, master after R1) drew seven cables as cylinders and cut them from its own script: 88 calls, 15 stuck points.
- **Probe a doesn't count.** `docs/guide/cables.md` points to `examples/router`, already wired, and it copied the router's cabling (86 calls, 8 stuck points).
- **Probe b**, with `examples/router` off limits, met 5 of §10.5's 6 points. 288 checks pass.
  - Every cable is a `Cable`, with no hand-written sums and no assumed ODs.
  - The stock leads join chain cables before the chain.
  - It moved from R38 to `IGUS_08_30_R48` by following `bend` (the spindle cable's R45) and `width` (25.5mm of slots).
  - `turns` sweeps the cables.
  - It exported the cut list and the WireViz YAML.
- **It missed "fewer calls and no cable stuck point".**
  - It took about 96 calls against 88 (97 by `evals/probe_runs.py`: FINDINGS), though it did more than the baseline: 34 clips of its own, end-stop modules, a redesigned chain end.
  - Its cable stuck points go to W2: no routing help (1), the chain's slot positions hidden (2), no catalogue clips (3), and no cable-to-cable or support-span check (8).
- **Its build** took 6.5 to 7.5 minutes as run. The chain was rebuilt about 10,300 times against its riser, which was placed by `.at()`, not jointed. Batch 5's mount by contact took it to 153s.
- **Cost:** about $25 API-equivalent against about $10 for the baseline (Sonnet list prices: COMPARISON). $13.50 of it was cache rewrites after builds over 5 minutes (FINDINGS).
- **The probes changed W1 before merge.** Batch 4: a parameter that shadows a port, and a cable's `turns` or `clear` failure naming the clip to add. Batch 5: one `sits_on` rule, the harness's pin counts, `current=` in amps, and the build time.

**Carry-overs:**
- **Next milestones**, in the user's order (2026-10-13): W1, W2, R2, then F1.
  - **W2, cable clips and their mounts** (the user's idea, scheduled next): catalogue clips and mounts, the chain's slot positions as ports, a support-span rule, a cable-to-cable or bundle rule, and routing help ("from here to there via this chain"). Its research is written (`docs/superpowers/research/reports/Cable clips and their mounts.md`); it questions W1's 5% slack on still spans.
  - R2, router stiffness; then F1, the fab pack, which takes W1's cut list.
- **Later, from the probes:**
  - limit switches, and a check that each trips at its stroke end (all three cable runs: FINDINGS, capability 8);
  - an electrical catalogue: controllers with connector ports (Decision 18), power supplies, the spindle's volts and amps;
  - cable ampacity; pin-outs and shield terminations;
  - torsion through hollow joints: the SCARA probe ran a cable down its shoulder shaft, which `cables_ok` reads as a straight span (FINDINGS, theme 9);
  - `DragChain(reverse=)`: a flipped chain silently inverts `position=` (probe b);
  - `Nema(lead_at=)`: a lead's direction decided where probe b's junction could go;
  - int, bool and str part parameters (5 of the 9 probe runs: FINDINGS, capability 10);
  - `measure` on a cable, and the plotter's chain (plan carry-overs 6 and 9).
- **WireViz has never drawn a harness aicad wrote** (final review m9). `tests/test_w1_export.py::test_wireviz_draws_it` skips here. Running it once (`pipx run wireviz==0.4.1`) downloads a GPL tool, which needs the user's go-ahead.
- **Disclosed limits** (the final review's carry-overs 1, 2 and 4; the batch reports' Concerns):
  - `seated` is one-sided, so a clip sunk up to d/2 into its face passes;
  - a span whose ends move apart is read against its stops' parts at sampled poses only, not between them;
  - off a plane the sampler's margins are first-order estimates;
  - the early stop can under-name a turn's room over a wide broken range;
  - a free span is never checked against its own chain, and the help doesn't say so;
  - `turns` reads a still span lying on a still part that no stop sits on as touching, where `clear` passes it (batch 6);
  - on a real overlap the box prover can run out of cells and fail without naming the touch (batch 2's re-review);
  - the router's X drive margin is x1.04, with the riser and the mast riding X (Task 9b);
  - `BRepExtrema_DistShapeShape.InnerSolution()` is never set for a compound against a vertex (batch 5's fuzz): `seated` classifies the point itself, and there is no OCCT entry yet.
- **Code shape:** what moves a waypoint is read five ways, which agree today; some walks and helpers are duplicated; `kernel/measure.py` is 4,281 lines at 012e0a6c and `kernel/cable_checks.py` 1,434 (`wc -l`; the final review's carry-overs 6 to 8).
- **Every remaining minor** is in the final review's Carry-over (`.superpowers/sdd/w1-final-review.md`; its item 3 was fixed in batch 4) and the batch reports' Concerns (`.superpowers/sdd/w1-fix*-report.md`).
