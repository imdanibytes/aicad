# Electrical probe (after): report

Project: `docs/superpowers/practice/electrical-probe-after/project`, aicad W3 `db76df8`. Final full build: **ok, 560 checks passed, 4 warnings** (all allowed or listed below), 1m15s warm (a first full build after big edits took about 7 min cold; `turns` once took 268s alone on a retry, 46s on the next run).

## 1. What I built

### Made parts (my own, in `lib/home.py`, `lib/electrics_parts.py`, `parts/router.py`)
- **SwitchBracket** (6061, 36x5x24): two M3 counterbored through 3mm slots along the travel into M3 taps in the bed rib's side, the switch's M3 tapped in it plus a 3mm post hole. One on each of X, Y, Z (same part, `Stage.home_parts()`).
- **HomeDog** (6061, 20x8x21): two M3 into taps in each moving plate's underside; its +x face presses the roller. Y d0 40mm, Z 30mm, X 20mm along the plate.
- **Pwm40**: the catalogue's `PWM_10_50V_40A` with its two terminals a `Socket("PWM_40A_TERMINAL")` (declared 40A, source says it is a declaration) so ferrules there are checked; its output volts declared 48V (a chopper gives at most its input).
- **CONTROLLER** board with a stated 1A draw at 24V (assumption).
- **Base wing**: base 375mm wider on the left (x -670), two more feet; base holes: M4 counterbored under the LRS-600/LRS-350, M3 under the LRS-50, M3 taps (8mm) for the three drivers.
- Tray moved 30mm back; foot clip moved to x -190 (the cables need to clear the upright's front end).

### Bought parts and where they sit (base frame, mm)
| Part | Place | In BOM |
|---|---|---|
| 3 x Omron D2HW_ROLLER (limit switches) | X: bed rib at the +x end; Y: bed rib at +y end; Z: bed rib at the top | B08, B09 |
| LRS-600-48 (spindle PSU) | wing row 1, (-494,-125.5), terminals toward +y | B14 |
| LRS-350-48 (driver PSU) | wing row 1, (-369.5,-120.5) | B15 |
| LRS-50-24 (board PSU) | by the tray front, (-225,-186) | B16 |
| PWM_10_50V_40A (spindle speed controller) | wing row 1, (-606.5,-85.5) | B17 |
| 3 x DM556T drivers | wing row 2, (-354/-477/-600, 99.75), blocks toward -y | B18 |
| DC52_500W_48V spindle (was the 100V row) | on Z | B10 |
| CF9_3X014 (limit cables), CF9_4X05 (feeds), CF10_4G15C (spindle feed), HT_MB3A/MB4A clips | | C09..C12, B19 |

### Wiring (all `Cable`s, all in `cables_ok`)
- Limit switches: `x_limit`, `y_limit`, `z_limit` (CF9_3X014) from each switch's `contacts` to `board.x_limit/y_limit/z_limit`. X follows the X motor cable's clips and a west lane up between the tray and the supplies; Y runs from its switch to a clip behind the Y plate then joins X's clips; Z goes via a new clip under the mast's shelf, the spindle clip, the drag chain, beam clip, drop and foot, then straight to the board header.
- Power: `feed_x/y/z` (psu_a to each driver, CF9_4X05), `feed_sp` (psu_s to the PWM board, CF10_4G15C), `feed_board` (psu_c to board, CF9_4X05). Motor and spindle cables re-ended on the drivers and the PWM output through new corridor clips (`row_a`, `row_b`, `row_sp`, `row_sp2`, lane clips).
- Junction hardware changed from JST_XH to JST_VH (the baseline's 0.5mm2 cores did not fit JST_XH; that was a baseline cables_ok failure).

### Numbers aicad checked (build output)
- `trips` (the four inequalities) on all three axes, **seek_only** (head-on lever, grbl homing seek 500mm/min, soft limits on): trips 1mm past the travel end (151 of 150), stops within d 0.03mm, 0.97mm before the hard stop (X, Y); Z room past it.
- `screw_fits` for the bracket fixings, the dogs, the three drivers (M3x8 into 8mm taps) and the supplies (M4x10, M3x10; with counterbores). `reach` for them.
- `electrics_ok` at ambient 40C, margin 15%: psu_s 10.4A of 12.5A (83%), psu_a 5.63A of 7.3A (77%), psu_c 1A of 2.2A (45%), pwm.spindle 10.4A of 40A (26%). volts, fed, wired rules pass for every load and all three switches.
- `cables_ok` per cable, every rule: spindle cable CF10_4G15C rated 14.6A at 40C carrying 10.42A; feed_sp rated 18.3A carrying 10.42A; motor cables CF10_4X05C 6.96A / CF9_4X05 8.7A carrying 2.8A; feeds 1.876A on 8.7A; limit cables signal 5mA, fit only. Terminal fits (ferrules FERRULE_05/15 into the sockets) pass.
- Exports: `aicad export --format fab` writes `power.tsv` with each supply's margin line, and the BOM includes every new part.

### What I worked out myself (not checked by aicad)
- **Margin choice 15%**: the minimum I take for supply ageing and the spindle's cut-time peaks. Mean Well's own 70% guideline is printed by aicad as "over" for psu_a (77%) and psu_s (83%); I accepted that: the DC52 at its full 500W is not a continuous load in cutting aluminium. A bigger spindle PSU would be the cautious change.
- Spindle current 10.42A = 500W / 48V (aicad derives it; I chose the 48V spindle row and 48V PSU myself).
- Why the PWM output is 48V: I declared it from "a chopper gives at most its input"; aicad has no model for that.
- Corridor lanes, clip choices and the routes were judged by me and settled by the solver's feedback.
- Inrush, spindle stall current, PSU hold-up and the mains side (aicad says "mains not checked").

### Allowed/leftover warnings
load-unstated on the three switch brackets (allowed with a reason), foot-load (4.75 to 7.87kg on feet rated 8 to 12kg), two tip_ok straddles (baseline), chain-separator (now bound 3.5mm with three cables in the chain, allowed with an honest reason: igus does not publish separators), short-engagement on the supplies' 3mm Mean Well threads (M4x10 engages 2.2mm, needs 2.01) and on one driver/bracket M3.

## 2. Stuck points

1. **Wanted** to rate the 10.4A through the spindle ferrules and terminals end to end. **Did**: declared the PWM board's terminal at 40A (the board's listing figure). aicad's `rated` still lists it as "not by its maker" and `sp_cable`'s socket as unrated. **Would help**: a catalogue row for the generic PWM board's terminal block, or a documented place to state a measured/chosen block's rating with a source. Same for the DM556T's `BLOCK_508_DEVICE` (feeds at 1.9A are "not rated: no rating for the block or the port") and the board's `dc_in` (no terminal given).
2. **Wanted** the PWM board's output volts to follow its supply. **Did**: hard-coded 48V in my subclass. **Would help**: a SpeedController whose output volts are "input volts" (and not its 50V ceiling), so `volts` passes without a declared figure.
3. **Wanted** a supply with its terminal and holes on a stated side without redoing the layout. The cable's turn radius (R49.5 for the 9-10mm cables) forced a U-turn spacing of 99mm between a supply's output and the PWM input (first order failed `turn` at 75mm). **Did**: reordered the wing. **Would help**: a "turn" fix that says which neighbour order works, not only "move 23.5mm".
4. **Wanted** mount holes for a PSU through a 12mm base. The catalogue's Mean Well threads are 3mm deep, so no stock M4 length fits through 12mm plain (M4x12 engages 0, M4x16 bottoms out). **Did**: counterbores from under (M3 needs `recess=1.5mm`). **Would help**: the failure text offering a counterbore, or a spacer, and a note that these PSUs mount on 12mm plates only that way.
5. **Wanted** `turns` to leave the roller lever alone for all three switches. A stage-level `trips` is read by the stage's own `turns` but the root's three-axis `turns` still failed (X dog vs lever) until the `trips` were also declared at the root (so they run twice). `turns(allow=)` only takes cutters. **Would help**: root-level `turns` reading stage-level `trips`, or `allow=` for a named dog/lever pair.
6. **Wanted** clips on stage children (the Y bed's side, the X bed, the riser) from the root. `Clip(on=)` takes a direct child only, so I added clips inside `XStage.build` and exported ports; for Y I could only use base clips and long free spans (the Y switch is 55mm above the base: a vertical drop clip on the bed is not possible from the root).
7. **Wanted** the limit cable to leave a switch on a chosen side. The `contacts` port normal is fixed, so for Z the cable had to rise 160mm beside the motor plate (0.03mm interferences at first). **Did**: a clip under the mast shelf along x. **Would help**: a `contacts` port with a rotation or a lead length option.
8. **Wanted** to say which way a cable runs through a clip. "Whichever turns the cable less" picked the wrong sense (U-turn) twice. **Would help**: a sense argument for `along=`, e.g. a vector that keeps its sign.
9. **Wanted** the D2HW to take a dog as head-on lever at rapid. aicad says head-on levers fail at rapid; I used `seek_only=True` (soft limits on, homing at 500mm/min). A flat-faced dog with the lever's roller edge would be the hard-limit form; not done. The soft-limit dependence is the design's, per aicad's own note.
10. Not modelled at all: the mains side (IEC inlet, fuse, switch, earth), emergency stop, the drivers' control signals (STEP/DIR, enable) and the spindle's own limits; cable shielding and the EMC between the spindle cable and the limit cables (limit cables run in the same chain and clips as the spindle cable: a real risk of noise, aicad has no rule); heat of the supplies in a box (ambient is one number). Also no way to say which supply ferrule is crimped to which terminal beyond `terminals=`.
11. Cost: the chain width now only holds a separator of 3.5mm (aicad's own bound) because a third cable went in; igus does not publish the thickness. **Would help**: a catalogue chain with separators.

## 3. Commands that failed
- `aicad build ... --only cables_ok,electrics_ok` with the first layout: 11 failures (clear/span/turn/wired); each fixed by the clips and cables above.
- `aicad build` once: `bad-cable` x.sw not exported (added `self.port("sw", ...)`), then `x.z.sw` not exported at the root (added `z_sw`), `bad-clip` for a +x face of the mast that does not exist.
- `screw_fits(M4x22)` etc.: bottomed out on the Mean Well 3mm threads (see stuck point 4).
- `reach(brackets_l[*].across)` blocked by drv_x (two failures; a `without=` retry failed because the driver's own screw was blocked by the bracket; fixed by moving the drivers 10mm so the bracket's 40mm leg clears).
- `turns` with `allow=[(dog, lever, 3mm)]`: "x.dog has no tip port" (allow= is for cutters only).
- `turns(x.plate, y.plate, x.z.plate)` at 149.7mm: dog against the lever (see stuck point 5), then trips at the root with default speed failed "in time" (5mm stopping distance at rapid): fixed with `seek_only=True` at root.
- Cold router build took about 7 min, not the 78s the project rules quote.

## 4. Renders (`project/renders/`)
- `renders/end_high/`: x 150, y 150, z +40mm (all axes at the high end, the switches' trip end): `router-iso.png`, `router-from+x-y+z.png`, `router-from-x+y+z.png`, `router-top.png` (1600x1200, the three switches highlighted red).
- `renders/end_low/`: x -150, y -150, z -40mm, same four views.
- `renders/base/`: the baseline's three views.
- Experiments, build logs and the fab export are in `scratch/` (`checks_out.txt`, `electrics_out.txt`, `full_build2.txt`, `fab/`).

## Cost
About 130 tool calls over the whole run (two context windows), mostly `aicad build --only` iterations of 30 to 70s and one 7-minute cold build; stuck points above. Token counts and dollar figure: not available to me from inside the session, so not stated.
