# Cable probe b (W1 after-probe): report

*Saved by the controller from the agent's final message. Subagents may not write report files.*

The agent was a fresh Sonnet run on `../BRIEF.md`, on branch `w1`. Its run began at 2e2e35c9; fix batch 4 (db732bf2) merged into the checkout partway through.

`examples/router` (the same machine, already wired) was off limits. The agent learned only from aicad's help, catalogue, guides, skills and `examples/plotter`.

Project: `docs/superpowers/practice/cable-probe-after/b/project/`.

**Final state:**
- `uv run aicad test` passes: `parts/router.py`, 288 checks, 0 failed, one allowed warning.
- The full build takes 6.5 to 7.5 minutes. Before the cables it took about 77s.

**Files written or changed** (all inside the project):
- `parts/router.py`: `Router.wire()`, the clips and junctions, the chain change, the riser, the trays and the checks.
- `lib/cabling.py` (new): `Clip`, `Junction`, `LimitSwitch`, `Riser`.
- `lib/router_parts.py`: terminal ports on the trays, `SpeedTray`, and a `SPEED` board spec.
- `lib/stage.py` is untouched.

## 1. What I built

Design changes to the given machine:
- **X chain.** IGUS_08_20_R38 became IGUS_08_30_R48, turned end for end (`turn=180deg`, `position=-self.pos`).
  - R48 is needed because the spindle cable bends at 5·9 = R45.
  - The 30mm width is needed because the three cables take 25.5mm of slots.
- **Riser.** A new machined 6061 riser sits on X's plate: a 136 x 66 x 12 top plate on two legs, carrying the chain's moving bracket and the Z-motor junction J_z. A boom (x 100 to 136, y 20 to 109) runs forward from it for the spindle cable.
- **Controller tray moved** from the left strip (-235, -100) to the right strip at (242.5, -75), beside X's motor and the right upright.
  - Why: the X and Y motor runs are shorter there, and the chain cables' fixed end can leave toward +x.
  - A speed-controller tray was added in front of it at (230, -210), with four M4 taps in the base.
- **Parts aicad doesn't have, made by me:** 34 printed P-clip pads, 2 junction pads, 3 end-stop modules and a speed-controller board spec. Details are in the stuck points.

### Cut list (from `aicad export parts/router.py --format cables`)

The cut is `ceil10(free x 1.05 + chain 360 + end allowances + loop)`, never rounded down. The IPC/WHMA-A-620 band is added on top, and every tolerance is -0.

| Cable | Type (conductors, mm², OD, shield, flex, source) | Route | Cut (mm) | Connectors |
|---|---|---|---|---|
| `y_cable` Y motor to board | CF10_4X05C: 4 x 0.5, Ø7, shielded, flex-rated (igus chainflex CF10, 5·d, catalogue 2012-06 via `aicad catalog cable`), used fixed (R35) | the motor's 300mm stock lead (35,313,36) to junction J_y on the end face of Y's motor plate (130,256,36); east, then south across the back of the base to base clips (206,150) and (218.5,70); to board terminal y_motor (218.5,-17.5,19.6) | **340** +51/-0 (free 302.7 x 1.05 + 10 + 11) | A: Molex Micro-Fit 3.0 4-pin plug (MICROFIT_3, 10mm allowance, 5A per contact) mating the lead's. B: 4 x Phoenix AI 0.5 ferrules (11mm) into the board's screw terminal |
| `x_cable` X motor to board | CF10_4X05C | the lead (295,151,237) drops to J_x on the right upright's outside face (244.7,151,140); down the face to a clip (244.7,116,95) over the foot-bracket zone; then base clip (266.5,40) and board terminal x_motor (266.5,-17.5) | **290** +25/-0 (253.5 free) | as y_cable |
| `z_cable` Z motor to board, through X chain | CF10_4X05C | the lead U-turns (127mm) to J_z on the riser (35,149.5,438.15); the chain's moving bracket (front-wall slot); 360mm of chain; the fixed end (0,149.5,342.15) heading +x; a beam-top clip (187.4,140); a clip over the beam's back edge (222.4,181); down the right upright's inside face (229.7,224); base clips (222.4,189), (222.4,110), (242.5,40); ends at terminal z_motor (242.5,-17.5) | **1340** +51/-0 (875.2 free x 1.05 + 360 + 10 + 11 + 40 loop) | as y_cable. Chain clamp marks at 46.8 and 406.8mm from the J_z end |
| `s_cable` spindle to speed controller, through X chain | CF10_4G15C: 4G1.5, Ø9, shielded, flex-rated (5·d), same source. 10.4A (500W / 48V, stated); two cores paralleled per pole | the spindle's top lead (0,0,374.5) out and over to boom clips (128,60) and (128,95) on 20mm standoff pads; over the riser to a seat clip (62,170.5) (back-wall slot); the chain; a beam-top clip (175.5,159.5); the upright's inside face (229.7,250); base clips (221.4,205), (190,100), (186,-110); to the speed-controller terminal (200,-167.5,19.6) | **1920** +102/-0, worst at z_pos = -40mm (1425.5 free x 1.05 + 360 + 15 + 40) | A: none modelled; the cable is wired straight to the spindle's own lead (its own port, no allowance). B: 4 x Phoenix AI 1.5 ferrules (15mm). Clamp marks at 434.2 and 794.2mm from the spindle end |
| `zl_cable` Z end-stop to board, through X chain | CF10_4X025C: 4 x 0.25, Ø6.5, shielded, flex-rated | the module on the right rib of Z's bed (70,82,175), at the bottom of Z's stroke; up the rib face (clips at z 260, 350, 392); over the riser (77,120) to a seat clip (44.5,159.3) (middle slot); the chain; the beam's top; the upright's inside face (229.7,238); base clips (212,205.5), (230.5,40); to terminal z_lim (230.5,-17.5) | **1710** +102/-0 (1220.7 free x 1.05 + 360 + 10 + 10 + 40) | a JST XH 3-pin housing at both ends (10mm each, 3A per contact); the 4th core cut back |
| `xl_cable` X end-stop to board | CF10_4X025C | the module on the right upright's outside face (244.7,200,320), at the right end of X's stroke; down the face to z 200; forward along it at z 50 to the front edge (y 105); base clip (254.5,40); to terminal x_lim (254.5,-17.5) | **470** +51/-0 | JST XH at both ends |
| `yl_cable` Y end-stop to board | CF10_4X025C | the module on the base under the table's right edge (152,60), at the front end of Y's stroke; out along +x, round a clip (206.5,25), to terminal y_lim (206.5,-17.5) | **130** +25/-0 | JST XH at both ends |

The three motors' stock leads (`LEAD_23HS22`: 4 cores, 4mm, unshielded, not flex-rated, 300mm stock; Oz Robotics' listing, typical) are not cut. They run 127 to 137mm, leaving about 163mm of coil to stow.

To buy, as aicad prints it:

| Item | Quantity |
|---|---|
| CF10_4G15C | 2.02m |
| CF10_4X025C | 2.49m |
| CF10_4X05C | 2.10m |
| FERRULE_05 | 12 |
| FERRULE_15 | 4 |
| JST XH | 6 |
| Micro-Fit | 6 |

Allowances:
- terminals: 10mm (Micro-Fit, XH), 11mm (0.5mm² ferrule), 15mm (1.5mm² ferrule);
- 5% slack on free spans (aicad's, "typical");
- a 40mm service loop (`loop=`) on the three cables through the chain. That one is mine, for re-stripping each end.

### Checks aicad ran

The evidence is in `exports/build-router-checks.txt`.
- **Bend:** the chain's R48 against the cables' 35, 45 and 32.5 (inner wall R44, R45, R43.75).
- **Fill:** 30% of the chain's 30 x 15 section (limit 60% per compartment). Slots 10 + 7.5 + 8 = 25.5mm of 30mm. The separator thickness is unpublished, so I used `allow("chain-separator")` with a reason.
- **Life:** 5 million double strokes guaranteed, at 6.86·d (Z motor), 5·d (spindle) and 7.38·d (Z end-stop).
- **Turn, seated, clear, rated, reaches, strain, length, slack, current:** all pass for all 10 cables. Turn is checked at every sampled pose (X at 11 steps, Z from -40 to 40).
- **Never too short:** the spindle cable's free span is longest at Z -40, and gains 25.7mm of slack at its shortest (z_pos 34).
- **`mech.turns` on the cables:** clear at every pose. The closest approaches:

  | Pair | Gap |
  |---|---|
  | `s_cable` to riser | 1.14mm (at x 140.7, Z -38.5) |
  | `s_cable` to Y table | 46.9mm |
  | `zl_cable` to Y table | 41.9mm |
  | chain to riser | 0.01mm (the intended bracket seat) |
- **The extreme built pose** (`-o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm`):
  - all cable and `turns` checks pass;
  - `feet_ok` fails by a hair: foot 1 carries 12.1kg against its 12kg limit. The original router only warned there (7.82kg, under). I added about 1.2kg on the right front; it still passes at mid-travel (9.1 to 10.6kg).
- **The render at the opposite extreme** (`-o x_pos=-150mm -o y_pos=150mm -o z_pos=40mm`) was checked by eye only; no full build was run at that pose.

## 2. Stuck points

Each gives what I wanted, what I did instead, and what would have helped.

1. **No way to design the routing.**
   - *Wanted:* to say "from here to there, via this chain" and have aicad find or suggest a legal path.
   - *Did instead:* placed 34 clips by hand, reasoning about each cable's k·d radius, nested left-turn arcs, and which of its 26 spans can turn. That took about 12 build cycles at 3 to 7 minutes each. I learned three rules only from failures:
     - A turn needs `k·d` of room beyond the lane. The spindle's R45 + R45 needs 90mm of y, and the upright gives 89.5 from the slot.
     - A clip must sit at the height where the arc ends. Otherwise the shortest path dives over the beam's back edge and fails `clear` (678mm³ into `x.bed`).
     - A clip's own pad isn't "clear" when the cable bends away just past its end (0.06mm³). I lifted every clip port 0.8mm; aicad accepts up to 1mm. `help cables` says "d/2 off, up to 1mm more", but not why you need it.
   - *Would have helped:* a `route=` or suggest command; a render that draws the solved spans; a `clear` that tolerates grazing at a pad's own end.
2. **Chain slot positions aren't exposed.**
   - *Wanted:* to know which cable sits at which y in the chain. The layout string (`| CF10_4G15C | sep | CF10_4X025C | sep | CF10_4X05C |`) only appears after a build, with no y values.
   - *Did instead:* inferred the slot positions (Z motor front, spindle back) from a turn error ("41.3mm between them"). My first lanes were wrong.
   - *Would have helped:* printing each cable's slot y, or exposing `chain.moving` per slot as a frame.
3. **Clips are parts you must write.**
   - *Wanted:* catalogue clips. A cable's stop must be a port on a part, and there is no catalogue P-clip, cable-tie mount or adhesive pad.
   - *Did instead:* made every clip a hand-written `Part`. Strings aren't Part parameters (`unknown-param`), so I wrote a subclass factory (`clip(face, run)`). Standoff pads (t = 14 or 20mm) were needed to lift the spindle cable over the boom's corner.
   - *Would have helped:* `Clip` or `PClip` in `aicad.parts`, with face and run arguments.
4. **Controller boards have no connectors.**
   - *Wanted:* connector ports on the board.
   - *Did instead:* placed the terminals as ports on the tray (7 of them, at assumed positions) and moved the whole tray. A port exactly on the board's edge passes `cables_ok`, but `turns` reports "z_cable and board touch or overlap". The two checks treat the stop's own part differently, and I only found that in the full 6-minute build, not in the cables-only shell. The fix was a port 2.5mm off the edge.
   - *Would have helped:* real connector ports on `MKS_DLC32` and friends; one rule for "the stop's parts" in both checks.
5. **No limit switch, speed controller or spindle cable.**
   - *Wanted:* bought parts for all three.
   - *Did instead:*
     - wrote `LimitSwitch`, a 36 x 12 module with a JST XH header, at typical sizes. Nothing checks that the dog reaches the switch at the stroke end, and there is no overtravel or lever model. The three dogs and flags aren't modelled;
     - made the speed controller `replace(CONTROLLER, ...)` (100 x 75 x 35, assumed);
     - left the DC52's `lead` port without a cable spec or plug.

     The brief's list omits the 48V supply, the PWM and enable signals and the fan, so none of them is wired.
   - *Would have helped:* an end-stop kit with a trigger port and a "reached at end" check (like `covers`); a spindle with a stock lead and plug.
6. **A stock lead's direction decides where its junction goes.**
   - *Wanted:* to place the junction freely. The Z motor's lead faces +x, but the chain cable must arrive at the moving bracket heading -x. A junction's `n` is the through-run direction, and Stage has no way to turn the motor so its lead faces elsewhere.
   - *Did instead:* a 127mm U-turn in the lead to a junction on the riser.
   - *Would have helped:* `Nema(lead_at=)`, or a motor-turn parameter on Stage.
7. **Flipping a chain silently inverts `position=`.**
   - *What happened:* `DragChain(..., position=pos)` runs along the chain's own +x, which `turn=180deg` points along world -x. Builds at pos 0 pass. `-o x_pos=150mm` then fails, naming `position=` ("moving end is 450mm from mid-stroke"), and cascades five `reach` failures with the same chain text.
   - *Did instead:* `position=-self.pos`.
   - *Would have helped:* `DragChain(..., reverse=True)`, or a position read from the slide.
8. **No cable-to-cable check, and no support-span check.**
   - Lanes, bundling and crossings are all by hand. The spindle cable crosses the Y end-stop's cable, and several cables share clip lanes within a few millimetres; nothing flags it.
   - Nothing checks support spacing. The spindle's first free span, from the spindle to the boom, is about 450mm and unsupported; aicad only reports its 25.7mm of slack.
9. **Fasteners aren't modelled for new parts.** The riser, clips, junction pads and modules have no holes, so `screw_fits` and `reach` don't cover them. The cut list excludes crimp contacts, shield and drain terminations, heat-shrink and PE bonding.
10. **The harness output is thin.**
    - `harness.yml` gives every connector `pincount: 4`, including the 3-pin XH ones; `JST_XH` has no pin count.
    - There are no wire labels or colours.
    - wireviz isn't installed (`pipx install` needs a download, which I didn't run), so no harness drawing exists.
    - There is no EMC check: nothing checks that the end-stop signal cable is kept apart from the spindle's power cable in the same chain. Only the choice of shielded cable helps.
11. **Slow feedback.** The cables-only shell takes about 3 minutes and the full build 6.5 to 7.5 minutes. The `turns` sweep over the chain dominates, and I found the board touch only in the full build. Would have helped: an incremental `cables_ok` and a faster `turns` mode.
12. **Small things.**
    - `current=` takes a bare number (10.4), with no unit.
    - `help cables`' own example places a junction 150mm from the bracket. Nothing says how far a junction must be for a given lateral offset, though the turn error does.

## 3. Commands that failed

- **The first full build after wiring:** `turns`: "router.z_cable and router.board touch or overlap" (the port on the board's edge).
- **The next full build:** `turns`: "router.x.riser and router.s_cable touch or overlap" (the cable passing the boom's corner too low). Fixed with 20mm standoff pads.
- **`bad-cable`:** "x.z.motor is inside x, which does not export it: add self.port("z_motor", self.z.motor)". The message is exact and helpful.
- **`bad-cable`:** "via lists the clips (frame ports) ...; got <Clip object>". I passed an exported part where its port `.c` was needed.
- **`cables_ok` failures:** `clear` into a pad, into `x.bed` (twice) and into a neighbouring clip; and about 20 `turn` and `length` failures, each naming "needs N mm: move X by M mm". Most of the 12 cycles went here.
- **Command-line errors:**
  - `uv run aicad inspect parts/dev.py a b c d`: "unrecognized arguments" (inspect takes one path).
  - `aicad inspect x.chain.moving.origin`: unknown-path.
  - `aicad measure x.z.plate.slab.bbox`: not-measurable ("bbox is a property of parts").
- **A scratch project outside the repo:** a Part with `face: str = "+z"` gave `unknown-param`, "vary a plain attribute with a subclass".
- **`-o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm`:** the first build FAILED (my chain-sign bug, stuck point 7, with its `reach` cascade). It passed once fixed, except `feet_ok`.
- **`aicad export ... --format cables`:** ran every time, and only printed "wireviz is not on PATH: pipx install wireviz".
- **Not aicad:** the harness blocked one of my shell lines (a `sleep 60; cat ...` check).

## 4. Renders and exports

**Renders (`renders/`):**
- `router-iso.png`, `router-top.png`, `router-from+x-y+z.png`, `router-right.png`, `router-back.png`, `router-front.png`: 1600 x 1200, at the built pose.
- `closeup-board-and-speed-controller.png`, `closeup-riser-boom-chain.png`: crops of the above.
- `pose-x150-y-150-z-40/` (iso, top, from+x-y+z) and `pose-x-150-y150-z40/` (the same views): the machine at two stroke-end poses, with the cables re-solved.

**Exports (`exports/`):**
- `cables/router.cuts.tsv`: the cut list, with every term and its source, the clamp marks, the metres to buy and the chain's layout.
- `cables/router.harness.yml`: the WireViz harness, undrawn.
- `build-router-checks.txt`: every passing check, one per line.
- `print/*.stl`: the 34 clips, 2 junction pads and both trays, each in its print pose.
- `machine/*.step`: the machined plates, including the new `router.x.riser.step`.

## 5. Tool calls

About 96 in total:

| Kind | Calls |
|---|---|
| Learning | about 36 |
| Building | about 38 |
| Debugging | about 17 |
| Stuck | about 5 |

"Stuck" means calls spent working round a gap aicad couldn't answer: slot positions, board-edge ports, lead direction and the chain flip.

*Controller note (2026-10-13): W1 fix batch 5 made `current=` take a unit (`A`), so the bare `current=` numbers in `parts/router.py` were changed to `* A` after this run, to keep the project building. Nothing else was changed.*
