# W1 (cable runs) feasibility, checked on r1 at c59b8e90

Read: the W1 spec draft (`docs/superpowers/specs/2026-10-13-aicad-w1-cable-runs-design.md`), the research report
(`docs/superpowers/research/reports/Cable runs through drag chains.md`), and the kernel, kit and example code cited
below. Probes (scratch only, nothing in the repo changed):
`/private/tmp/claude-501/-Users-danibytes-workspace-aicad/83aaa6e8-659e-40a9-882c-8819ae6e58e1/scratchpad/w1-feasibility/`
`probe_frames.py` (waypoint frames at depth and at poses), `probe_solve.py` (a fake Cable solved at the solve stage),
`probe_pipe.py` (the OCCT pipe sweep, timed).

## 1. The open question: waypoints across sub-assemblies

**Answer: yes, with no new A1 machinery.** At the built pose (and every `-o` pose), `port_frame(root_built, port)`
already gives the world frame of a port at any depth. That covers a grandchild's port, a twice-forwarded port, a chain's
brackets and a root port, read at the solve stage (`evaluate._belt_steps`) exactly as a belt reads its wraps. At moved
poses, the existing `_step_moves` (turns' grid steps and `Slide.to()`/`combine`) moves every leaf-part waypoint exactly,
Z nested inside X included. Three keying rules make it exact, and one kind of waypoint has to be refused (below). The
spec's fallback, one cable per sub-assembly joined at exported junction ports, is not needed.

### The probe

The machine has a root, X (`Outer`) placed `axis="-y"`, and Z (`Inner`) turned 90deg on X's plate. X also has an
`IGUS_08_20_R38` `DragChain` on its bed (`tray=`, `chains=` on X's Slide), and the root has a board. Each waypoint is a
`Datum.frame` port. The ground truth is the root rebuilt at `x_pos`/`z_pos` (the `-o` way). It is compared with the
sweep machinery acting on the model built at 0/0, at 4 poses including the box corners (±150, ±40).

| waypoint | where | built pose | turns grid step | `Slide.to()` combined | A1 gate (`resolve(named=True)`) |
|---|---|---|---|---|---|
| `x.z.plate.lead` | Z's plate (moves with X and Z) | ok | exact | exact | refused unless X adds `self.port("plate", self.z.plate)` |
| `x.z.bed.lead` | Z's bed (moves with X only) | ok | exact | exact | same, `self.port("bed", self.z.bed)` |
| `x.lead_fwd` | frame port forwarded Inner→Outer | ok | exact **if keyed by `port_origin(p).owner`** | exact (same) | the port is a direct child's: classic forwarding, should pass |
| `x.plate.lead` / `x.join_fwd` | X's plate, direct / forwarded | ok | exact (same keying) | exact | ok |
| `x.chain.fixed` / `x.chain.moving` | chain brackets | ok | exact **only through `moves.rolls`** | exact (rolls) | ok (X exports `chain`) |
| `board.lead` | root's child | ok | exact | exact | ok |
| `x.z.mark` | a `Datum.frame` port on the **Inner assembly itself** | ok | **150mm off** (never moves) | exact | ok |

What does not work as-is:
- **Keying by `port.owner`.** A forwarded port's owner is the forwarding assembly (`x`). A step's moves are keyed
  by leaf paths (`x.plate`, `x.z.plate`, ...; no `x`), so the port never moves. Key by
  `rel(node, port_origin(p).owner)` instead. `kernel/belts.py` `wrap_frame`/`end_exits` and `Belt.end_owners` key
  by `port.owner` today. That is a latent G2b bug: a belt whose clamp is a forwarded frame port is neither moved nor
  counted as moving in `turns`.
- **A chain's brackets read through `moves.get("x.chain")`.** That entry is the chain's `Roll`: half the slide's travel
  for both brackets, 75mm off at x=150. Read `moves.rolls["x.chain"] = (rigid, travel)`: the fixed bracket is moved by
  `rigid`, the moving one by `rigid` plus `travel` (`kernel/measure.py:2367` `_rolled`). The chain's moving port is
  not attached to the carriage in the model, so nothing else knows where it is.
- **An assembly-owned port.** turns' `_moves_at` (`kits/mech/checks.py:882`) keys leaves only. `Slide.to()` keys the
  carried sub-assembly too (`x.z`). So a port on an assembly moves in `reach(at=)` but not in `turns`.
- **The A1 gate.** Nothing gates a part declaration reading `self.x.z.plate.lead` today: it is plain Python attribute
  access, and `Belt(ends=...)` accepts any frame port. The only gates are joints (`Part._check_local`) and checks
  (`kernel/units.py` `resolve`). The Cable needs its own gate. `export_gap(cable.owner, port.owner)` plus
  `export_hint` give A1's exact message ("add self.port("plate", self.z.plate) in Outer.build()"). Gate on `port.owner`,
  not on the origin's owner, so that a frame port forwarded level by level (`self.port("z_lead", self.z.lead)`) passes.

**The smallest change** (no change to A1, `port_frame`, `_step_moves` or the chain kernel):
1. Have `evaluate._belt_steps` (`kernel/evaluate.py:1876`) dispatch a Cable child to a `cable_step(built, cable)` that
   reads `port_frame(built, p)`. The probe did this by monkeypatching `kernel.belts.band_step`. A cable declared
   inside X is solved in X's frame and moved with X. Its body landed on the root-frame port positions at x=0 and
   x=150.
2. Add `solve_cable(node, cable, moves)`, which keys each waypoint by `port_origin(p).owner` and each chain bracket
   through `moves.rolls`.
3. At `Cable(...)` or solve time, refuse ports owned by an `Assembly` ("tie it to a part"). The alternative is to
   also key carried sub-assemblies in `_moves_at`.
4. Gate the waypoints with `export_gap(owner, port.owner)` in the cable's own assembly only. A root
   `cables_ok` must vouch for nested cables' waypoints (`named=False`, as sweeps do). If it does not, X's `z_lead`
   (`x.z.motor`, not exported to the root) is refused at the root.

The spec's router examples already satisfy the export rule: `self.x.plate.z_join` (Stage exports `plate`),
`self.x.chain`, `self.x.spindle` (X forwards Z's), and in `XStage.build()`, `self.z.motor.lead`.

## 2. Code map for the W1 planner

**mech.Belt, the pattern to copy**
- Declared: `kits/mech/belt.py:134` `class Belt(Part)`. `process="none"`, `solved_by_owner = True` (:146), and
  `__init__` (:148) validates and stores private attrs: wraps, ends (`_end` :121 accepts frame/datum/belt_clamp
  ports, no encapsulation check), source. `end_owners` (:233) uses `p.owner` (see §1).
- Solved: `kernel/evaluate.py:1872` calls `_belt_steps(part, built)` (:1876) after all placements, then
  `kernel/belts.py:390` `band_step`, then `solve_belt` (:207). That reads `wrap_frame` (:140) and `end_exits` (:166)
  via `port_frame`, with `moves` keyed `rel(node, port.owner)`.
- Drawn: `belts.py:346` `band_shape` (`BRepOffsetAPI_MakePipeShell`, spine from `_spine`), and `band_built` (:383)
  tags every face `band`. For per-corner highlighting, the cable should tag per spine piece. The probe got one lateral
  face per spine edge.
- Checked: `kits/mech/belt_checks.py:18` `belt_ok` yields one `BeltRule` (`checks.py:492`) per rule. These are
  dispatched at `kernel/measure.py:370` to `kernel/belt_checks.py:482` `measure_belt_rule`. The cut length is in
  `_length` (:312), with `CheckResult.inputs` as the record.
- Re-solved in turns:
  - The kit side is `kits/mech/checks.py`: `_moving_belts` (:279), `_belt_pairs` (:289) and `_stroke` (:300) for one
    slide, a Train or a lift; `_grid_turns` (:788) `deform` (rigid/bent per slide) into `_Grid` (:748) for several
    slides; `RigidSweep.belts` (`checks.py:475`).
  - The kernel side is `kernel/measure.py:1622` `_Bands`: `solved` (:1721), `placed` (:1825), a memo keyed by the
    owners' relative translations, and `_hold_length`, which a cable must skip or replace. It is called from
    `_pair_units` (:1854), `_rigid_sweep` (:2443), `_sweep_with_bands` (:2536), and `_slide_lines` (:2888) and
    `_across` (:2666) for grid lines.
  - `reach(at=)`: `kernel/access.py:397` `_moved_belts` and :546 `_Bands(node, pose, hold=False)`.

**DragChain as R1 models it**
- The part is `parts/frame.py:172`. `length` (:249) is igus' S/2+K rounded to whole links, `bend(q)` (:259) is
  (L−πR+q)/2, and `runs(q)` (:267). `build` (:274) draws a solid outer-section envelope: lower run on z=0, ring, upper
  run, ports `fixed` (:289, `hardware=spec`) and `moving` (:290), both n −x. The neutral line is at h/2 (lower) and
  h/2+2r (upper), radius r about (b, h/2+r).
- On the slide: `kits/mech/slide.py:78` `Slide(chains=)`. `half()` (:137) is a `Roll`; `to()` (:146).
- Per position: `kernel/chains.py:76` `chain_at` rebuilds the `DragChain` at q, placed like the built one;
  `travel_of` (:49) and `outside` (:65). In `kernel/measure.py`: `_rolled` (:2367) and `_Moves.rolls` (:2353),
  then `_Bands.chain_place` (:1665), `chain_unit` (:1708), `tray_envelope` (:1684), `_chain_lines` (:3017).
- Spec data: `parts/frame_data.py:317` `ChainSpec` (`inner_h`=hi 15, `inner_w`=Bi, `r` to the pitch line). Rows at
  `IGUS_08_CHAINS` (:364): `IGUS_08_30_R48` and `IGUS_08_10_R25` exist. `CHAIN_10X15` (:367). The separator field
  goes on the frozen dataclass before `source`.

**Ports, `hardware=`, Connector**
- `core/part.py:63` `Port` has a free-form `hardware` (:83). `Part.port(..., hardware=)` is at :1270. A forwarded port
  keeps its child's hardware unless overridden (:1322). Part and motion exports refuse `hardware=` (:1350). A
  connector on a `Datum.frame` port is already an idiom (`hardware=USB_C`, `skills/fitting-parts/SKILL.md:81`).
- **Connector exists:** `catalog/__init__.py:138`, a frozen dataclass. All 8 envelope fields are required and
  validated as > 0 in `__post_init__` (:165). It carries `typical: bool`, with no per-value source. `USB_C` is at
  `catalog/data.py:139`. Its users: `Plug` (`kits/electronics.py:45`), the overmold lint (`kernel/lint.py:2504-2572`),
  `catalog_item` (`actions.py:496`, `_plain(getattr(...))` on every envelope field), the gridfinity card, help text
  and a skill example.
- Motors: the `Nema` keep-out box is `parts/motors.py:67-68` (rear, −y). The ports are at :77-80, and there is no
  `lead` port yet. `Spindle` ports are at `parts/tools.py:76-78` and `Servo`'s at `parts/servos.py:57-59`.
  `MotorTorque.current/.resistance` are at `parts/drive_data.py:820-830` (23HS22: 2.8A, 0.9Ω, :1004).

**Export**
- `kernel/export.py:89` `FORMATS`. `export()` (:137) passes through `_prepared` (:154), which refuses unknown formats,
  blocks on error diagnostics and needs `result.built`, then `_export` (:201) or `_export_each` (:344, which skips
  `process="none"`).
- CLI: `cli.py:414` `cmd_export` and `cli.py:690-691` (argparse `choices=("stl","3mf","step")`). Action:
  `actions.py:388` and `:794`.
- Export runs the checks (`actions.py:143` `runs_checks`: export is not in `READS`). So `--format cables` can read
  `cables_ok`'s `CheckResult.inputs` instead of re-solving. Without a `cables_ok` call there is no worst pose, so
  export must refuse or solve the poses itself.

**Catalogue registry for `CableSpec`**
- Use a new `parts/cable_data.py` with `ITEMS` and `_BoughtIn` rows (`parts/data.py:214`, `Sourced` values) with
  `kind="cable"` and `aliases`, like `ChainSpec` (`frame_data.py:322-323`). Register it in
  `catalog/__init__.py:585` `all_items()`.
- The "your own" hint goes in `replies.py:501-515`. The reply itself is `actions.py:445` `catalog_item`
  (`bought_in` branch :462).
- `lookup()` (`catalog/__init__.py:598`) matches aliases as whole words, so `aicad catalog cable` also lists the drag
  chains ("cable chain", "cable carrier").

**Turns over a cable's free spans**
- A cable is a leaf unit (`kits/mech/checks.py:245` `_units`), so every sweep already pairs it with everything. It
  must join the belt paths as a deformable: `deform` rigid/bent sets in `_grid_turns`, `_moving_belts`/`_belt_pairs`
  in `_stroke`, `_swing_turns` (:692), and `_Bands`, with its own memo key and no `_hold_length`.
- Exclusions: its waypoint owners, its chain(s), other cables. "Rigid" must mean "moved by the same motions", not
  "same body": Z's motor (`x.z.motor`) and X's plate are different bodies on the same motion.
- A whole-tree call like `cables_ok(self, by=)` follows `feet_ok`: `structure/feet.py:26`, dispatched at
  `kernel/measure.py:366`.

## 3. Spec risks and contradictions

**Top 3**
1. **The exit and clip turns undercut the cable.** §4 fillets "the turn between an end's n and its first segment" and
   subtracts 2R·tan(θ/2) − Rθ, with "the sharp polyline bounds the filleted one from above". A cable that leaves a
   port along n and bends at R toward Q is longer than the chord, not shorter. Against the spec's model:
   - R35, Q 200mm to the side: the true path is 223.7mm, the model gives 185.0 (**38.7mm under**);
   - R45 at 300mm: 49mm under;
   - R25 at (100, −50): 66mm under.

   That can exceed A-620's plus-only band, the one thing "round up, never down" promises against. The same applies
   at chain brackets (the cable leaves along the run) and at clips. A filleted vertex misses the clip point by
   R(sec(θ/2)−1), 14.5mm at R35/90°, so the drawn and swept cable is not where it is tied. With a directed exit the
   length is the shorter of a left and a right turn: a min of convex functions, so "worst pose at a stroke corner,
   exact" no longer holds. Fix:
   - model each end, clip and bracket as an oriented point;
   - solve arc + tangent (CS/CSC) between them;
   - take the worst pose as corners plus a bounded end excess, or sample.

   Expect "can't turn within R" errors to be common. The probe's junction above X's moving bracket needed a >90deg
   turn whose tangent (44mm) overran a 35mm stub. The bracket's U-turn needs about 2R (90mm at R45). This is the same
   doubt the spec raises for Z's 80mm span.
2. **"Everything else is reused" understates the turns work.** Belts are special-cased in 4 kit paths and 3 kernel
   paths (§2: `_stroke`, `_grid_turns`/`_Grid`, `_swing_turns`, Train/lift strokes, `_Bands`, `_slide_lines`/`_across`,
   `access._moved_belts`). Cables need the same plus:
   - the chain-bracket `rolls` and `port_origin` keying (§1);
   - an assembly-port refusal;
   - root-level vouching for nested cables;
   - exclusion from `holds`' connection finder. A cable's flat end cap on the port's face is a planar "contact" in
     compression, so a cable would join the frame. Belts are excluded at `kernel/structure.py:163`.

   Cost: the pipe itself is cheap. It took 0.32ms for a 9-edge G1 path with the chain section, against the belt
   band's 0.9ms. But `_grid_sweep` sweeps each meeting pair on its own lines, and a long diagonal cable meets many
   units. `_Bands`' shape memo (owners' relative translations) misses at every new pose for a cable spanning moving
   and still ends. Measure on the router before committing, as the spec says.
3. **Visualisation, the user's actual ask.** The `DragChain` is a solid outer-section envelope (`frame.py:285-286`),
   so the in-chain cable is drawn inside a solid. It is invisible in every render: `render.py` has no transparency,
   only `--section` shows it. It also overlaps the chain, so a user's `no_interference(chain, cable)` fails by design.
   Either hollow the runs to inner_h x inner_w (which changes R1's mass basis) or add an x-ray/section default for
   cable renders.

   Related: corner highlighting is feasible. The renderer highlights per face, and a pipe gets one lateral face per
   spine edge, so tag each arc.

**Also**
- **OCCT (new issue for `docs/superpowers/occt-issues.md`, next number OCCT-049).** `BRepOffsetAPI_MakePipeShell` and
  `MakePipe` with a circle along a wire with a non-tangent joint return a *valid* solid holding 8% of the volume: they
  stop at the first kink, silently. With `RightCorner`/`RoundCorner` the result is full but takes 13ms, and both
  modes throw `Standard_Failure` on a G1 wire. Guard it in `cable_step`:
  - fillet every joint, chain brackets included;
  - compare the volume with πr²L;
  - fall back to one `MakePipe` per edge as a compound (always full, 1.2ms).
- **Connector, extending it is a cross-module change.** It lives in `aicad.catalog` with required, validated
  envelope fields and no sources. `CableSpec` would be a sourced `_BoughtIn` in `aicad.parts`. Making the envelope
  optional touches Plug, the overmold lint, `catalog_item`'s `_plain` loop, gridfinity and help. Sourced ratings
  ("3A, Digi-Key") need a `source` field the catalogue Connector doesn't have.
- **"Both ends ride one body → rigid / k_fixed" (§4).** It must be "moved by the same motions". Read literally,
  the showcase's Z-motor-to-X-plate span would take k_moving (a false fail).
- **The cut list from `export`.** `export` is a geometry pipeline (§2). `--format cables` needs a separate writer
  reading `cables_ok`'s records (export does run checks), and a rule for a model with cables but no `cables_ok`.
- **The A1 framing in §3 ("a part declaration may now read exports, which so far only checks could").** Declarations
  can already read anything by attribute, ungated (`Belt(ends=...)` does). W1 adds a gate; it doesn't lift one. Gate
  on `port.owner` so that level-by-level forwarded frame ports (classic ports) pass, and refuse assembly-owned ports.

**Checked and consistent with the code:**
- `IGUS_08_30_R48` comes to 360mm, 18 links, 115 bend, 38.2 wide.
- `IGUS_08_10_R25` exists.
- The in-chain length is the same at every pose: the probe's chain section summed to `DragChain.length` at x=0 and x=150.
- The `EIBOTBOARD` and the 23HS22/23HS30 models exist.
- `MotorTorque.current`/`.resistance` exist.
- `export --each` skips `process="none"`.
- `-o` poses work: the chain takes `position=self.pos`.
