*Saved by the controller from the agent's final message.* A fresh Sonnet run on `../BRIEF.md` (probe b's task word for word), aicad pinned at `bab36a7b` in its own worktree, nothing merged in mid-run. Started from `examples/router` at `bc1ceddf^1` (156 checks, 40s).

**Controller's check:** a cold `aicad test` in `project/` passes, 246 checks in 58s (2026-10-14; load 2.5). Probe b's final build took 6.5 to 7.5 minutes.

**Measured** (`evals/probe_runs.py`, `../metrics.md`): 92 tool calls, 41 minutes wall, 8% of it in builds, 31 lookups with none missed. API-equivalent cost $7.73, a floor: the transcript's output tokens (3.9k over 86 messages) look like streaming-start figures, the analyser's known undercount. Probe b: 97 calls, about 2 hours, ~$25.

**Contamination note:** `aicad help --find` listed lines from `examples/router` (off limits) among its hits, including the spindle cable's catalogue row. The agent says it opened nothing there, but its cable choice may lean on that hit. W2's after-probe runs under the same condition.

---

# Cable probe (W2 baseline): report

aicad `bab36a7b`, project `docs/superpowers/practice/cable-probe-baseline-w2/project/`. About 110 tool calls. Final state: `aicad build parts/router.py` and `aicad test` both pass (246 checks, 0 failed, 1 allowed warning).

One thing to know before reading the rest: `aicad help --find` printed lines from `examples/router` (off limits) in its hit list. I never opened that folder or `practice/`, but one hit read "...the spindle's own cable, CF10_4G15C (the research's VFD...", and `docs/guide/cables.md` says the router example routes Z's motor and the spindle through X's chain. I had already read `aicad help cables` (which names the chainflex family), but my choice of CF10_4G15C and the shape of the X chain's load may be partly contaminated by that hit.

## 1. What I built

### Design summary
- **Z motor, spindle and Z limit switch** ride X's drag chain. The chain is now `IGUS_08_30_R48` (was 08_20_R38): the spindle cable is 9 mm and needs R45, and R38 failed `bend`. It is 360 mm long (18 links), 25% filled, and slots are 10, 5 and 8 mm in the 15 mm inner height.
- **X motor, Y motor and the X and Y limit switches** are fixed cables on the frame.
- **Controller board:** I moved the board's tray to the back left (`TRAY_AT` = (-187, 205), inside the left upright). The original front-left spot had no sensible cable route from the gantry's back. `Base`'s tray taps follow it.
- **Spindle speed controller:** a bought 130 x 100 x 51 mm box beside the board, at x -228 to -128, y 2 to 132, on the base.
- **Limit switches:** three roller-lever micro switches (19.8 x 6.4 x 10.2 mm), bought:
  - X on the left upright's inner face, at the -150 mm end.
  - Y on the left rib's outer face.
  - Z on the Z bed's -x rib side, at the top end.
  - The trip dogs and levers are not modelled (stuck point 4).

### Cut list
Lengths are cables_ok's worst pose over the strokes, with +5% slack on free spans. Bands are IPC/WHMA-A-620, all -0. Full table with provenance: `exports/router.cuts.tsv`.

| Cable | Type (igus chainflex, catalogue 2012-06) | Route | Free span, mm | In chain, mm | Ends' allowances, mm | **Cut, mm** | Connectors |
|---|---|---|---|---|---|---|---|
| `spindle_cable` | CF10_4G15C: 4 x 1.5 mm², 9 mm od, shielded, flex-rated. I gave it `current=10.4 A` (500 W / 48 V). | Spindle top, moving span up to a clip on a boom (world z ~490), a tower clip, X chain, beam-top lane, left upright's inner face, drive's top terminal | 993.6 (worst at z_pos=-40) | 360 | 0 at spindle, 15 at drive | **1420, +51/-0** | Spindle end: none counted by aicad. Drive end: 15 mm ferrules (Phoenix AI 1.5 mm²) into its screw terminals. |
| `z_cable` | CF10_4X05C: 4 x 0.5 mm², 7 mm od, shielded, flex-rated | Z motor lead (stock lead replaced), U-turn over the riser, chain, beam top, upright face, board | 713 | 360 | 0 / 10 | **1120, +51/-0** | JST XH 4-pin at the board. Motor end: none counted. |
| `z_lim_cable` | CF9_3X014: 3 x 0.14 mm², 4 mm od, unshielded, flex-rated | Z switch, riser wall clip, chain, beam top, upright, board | 677 | 360 | 8 / 10 | **1090, +51/-0** | Solder lugs and sleeve at the switch (8 mm). JST XH 3-pin at the board. |
| `x_cable` | CF10_4X05C | X motor lead (stock lead replaced), clip on the right upright's top, three clips on the beam's back face, left upright, board | 843.7 | 0 | 0 / 10 | **900, +51/-0** | JST XH 4-pin at the board. Motor end: none counted. |
| `x_lim_cable` | CF9_3X014 | X switch (left upright), down the face, base clip, board's front edge | 317.3 | 0 | 8 / 10 | **360, +51/-0** | Solder lugs. JST XH 3-pin. |
| `y_lim_cable` | CF9_3X014 | Y switch (left rib), straight to the board | 44.5 | 0 | 8 / 10 | **70, +25/-0** | Solder lugs. JST XH 3-pin. |
| `y_lead` | LEAD_23HS22 stock lead (4 x 0.5 mm² nominal, not chain-rated), not cut | Y motor's rear (lead_at "+y"), through the air behind the base, to the board's +y edge | 164.5 | 0 | 0 / 10 | 300 mm stock; run 174.5, so 125.5 mm to stow | JST XH 4-pin. |

To buy (aicad's export): 1.47 m CF10_4G15C, 2.12 m CF10_4X05C, 1.65 m CF9_3X014; 6 JST XH housings, 3 solder-lug sleeves, 4 ferrules (FERRULE_15).

### Parts added
- **Bought or modelled bought parts:**
  - Cables and terminals as above.
  - `IGUS_08_30_R48` replacing `08_20_R38`.
  - Spindle speed controller: `lib/cabling.py` `SpeedController`, process none, 130 x 100 x 51 mm, a 500 W DC spindle governor of the usual terminal-wired kind. Dimensions are from a web-search summary of the 500 W 52 mm DC spindle kit listings (typical, not a datasheet).
  - Three `Microswitch` parts (my own, 19.8 x 6.4 x 10.2 mm; KW12-3-type dimensions, typical).
- **Made (6061, CNC):**
  - `ChainRiser` (`lib/cabling.py`), carried by X's plate. It has a wall on the plate top and a shelf under the chain's moving bracket. It also has a tower (to world z 485) and a boom carrying two clips for the spindle's moving span.
  - Frames with clip ports (bare frame ports, not hardware): `CabledBed` (X beam), `CabledUpright`, `XMotorPlate`, `Base`, plus `ControllerTray`'s six terminals in `lib/router_parts.py`.
- **Edits to the router:**
  - `lib/stage.py`: a `lead_at` attribute passed to `Nema` (Y "+y", X "+y", Z "-x" resolved to "+y").
  - Tray moved to the back left, and `reach(tray.screws)`/`reach(board.mounting_holes)` re-posed to the table at -150 mm with `without=self.cables()`. Cables are fitted after the board is screwed down, and otherwise they blocked those two reach checks.
  - `allow("chain-separator", ...)` with an "unverified" reason.

### Numbers aicad checked
All pass in the whole-file build.

- **Bend:**
  - Chain R48 against spindle cable R45 (5 x 9 mm), inner wall at R45.
  - Z and X motor cables need R35 (inner wall R44).
  - Limit cables need R20 (inner wall R42.5).
- **Fill:** 25% of the 30 x 15 mm section, and every compartment under 60%. The width check passes only for a separator up to 3.5 mm, which is unpublished for series 08.
- **Never short:** the `length` line reads the worst pose over the strokes.
  - Spindle: worst at z_pos=-40; its first span has 54.3 mm of slack at z_pos=+40.
  - Z and X: poses do not change those cables' free spans.
- **Clear of moving parts:** `turns(x.plate, y.plate, x.z.plate)` sweeps all cables with the axes, and `clear` checks each free span as built. Both pass.
- **Life:** CF10_4G15C at 5·d on the Z flexing span, CF10_4X05C at 6.86·d, CF9_3X014 at 12·d in the chain. 5 million double strokes guaranteed for all three (igus).
- **Current and resistance:** Z and X motor cables 2.8 A against JST XH's 3 A. Spindle 10.4 A (the ferrule rating is unpublished, so not checked). Out-and-back resistance 0.07 to 0.09 ohm on the 0.5 mm² runs, 8 to 10% of the winding.

## 2. Stuck points

1. **Clips are bare frame ports, not parts.** I wanted a clip with a mount (push pin, adhesive saddle, cable tie), its hardware in the BOM, and a way to hold a bundle. I invented ~35 clip ports across six parts and the BOM lists none of them. Several cables share a path in "lanes" 8 to 11 mm apart. I never found out whether aicad checks cable-against-cable overlap. What would help: a `Clip` part or terminal with a holding limit and BOM line, a bundle clip, and a stated rule on cable-to-cable overlap.
2. **Motors' and spindle's lead ports take no connector.** The brief wants connectors at each end. At the motor or spindle end the cut list says "0 (none: its lead starts there)" and lists nothing. I could not give the extension cable a housing or aviation plug at the motor end. I ran a chain-rated cable from the motor's port (aicad says "as if the lead were cut off"). That is a real choice (cut the stock lead or add a plug-in extension), but aicad can neither model the plug nor count its allowance.
3. **Junctions are hard to get right.** I could not decide which way a junction's `n` should point. The doc says terminals take the cable "against n" but a junction's n is "the way the run goes on", and the plotter's lead arrives along n. Wrong guesses give a U-turn: a stock lead then "needs 155 mm" for a 49 mm run (Z motor) or 204 mm (X motor). I dropped both stock leads and junctions for Z and X, which is the "cut off the lead" shortcut above. What would help: a one-line rule for lead-into-junction-into-chain, and the turn failure naming the U-turn.
4. **No limit switch part, and no actuation check.** I wanted a catalogue switch with its trip point, and a check that it trips at the stroke end with the stage still short of the hard stop. I wrote my own `Microswitch` and placed its body near the stroke end. The trip dog or lever is not modelled, and the 2 mm to 3.6 mm gaps to the plate are my guesses. What would help: a `Microswitch` part (lever and plunger) and a `trips(switch, slide, at=...)` check with margin to the hard stop.
5. **No spindle speed controller (or VFD) in the catalogue.** I wrote my own box, with dimensions taken from a web-search summary of seller listings (typical). It also has no mounting holes or screws, so it sits on the base unfastened.
6. **No board connector ports.** `aicad.parts.Board` has none ("Decision 18"). I invented six terminal positions on the tray, and every cut length depends on them to about +/-50 mm. The component envelope (z 33.6) blocks a cable arriving at a terminal inside it, so I put the top terminals at z 36. What would help: connector ports per board spec, or published connector positions for the MKS DLC32.
7. **Spindle cable on a Z span: no auto-routing around obstacles.** Each free span is the shortest arc-line-arc and ignores parts. The first spans ran through the Z bed's top (at z_pos=-35) and grazed the Z motor plate's top edge, and cables_ok and `turns` flagged them. I added a tower and a boom (a 56 mm-tall riser) with two clips to force the cable up and out. It took ~12 cables_ok runs. A tool that says where a clip must be (or an obstacle-aware span) would save most of that. There is also no Z chain or service-loop helper for a short flexing stroke.
8. **Wrapping an edge is not possible at the cable's radius.** A 3.5 mm cable cannot turn over a beam's top edge and hug the back face. I used standoff clips and long free spans, which cost length. Same cause: the beam back to the upright inner face needed several trials (`clear` into x.bed).
9. **Catalogue lacks a 2-core 1.5 mm² chainflex.** I used the 4G1.5 (two cores unused). A DC spindle needs 2 power cores and a ground; a 3-core would be tidier.
10. **Y motor's lead hangs in air.** Its stock lead runs 40 mm beyond the base edge (y > 272). Nothing on a bought motor takes a clip port, so I could not tie it down. I chose the stock lead (no junction) because the junction versions all failed the lead's R40 turn.
11. **Chain separator thickness is unpublished** (series 08), so `chain-separator` can only be allowed on my own "typical, unverified" reason. It passes up to 3.5 mm.
12. **wireviz is not on PATH,** so the harness YAML is written but not drawn. I did not install it.
13. **Reach checks fail once cables exist.** After moving the tray, `reach(tray.screws)` and `reach(board.mounting_holes)` were blocked by cables lying in the key's swing. `without=` fixed it, but I only found it by reading `help reach`. It seems like a default that cables fitted last should be left out.
14. **Output of `aicad build` is very long.** The failures and counts come first and the skills block (several hundred lines) last, so `| tail` shows only the skills text. `--no-skills` helps, but the default is a trap for `tail`.
15. **`aicad help --find` returns hits from `examples/router`** (off limits to this task). See the note at the top.

## 3. Commands that failed

- `cat *.md` at the project root: zsh "no matches found" (no md files there).
- `aicad measure ... "bbox(x.z.plate.saddle)"`: `not-measurable` (a frame port is not a part).
- `aicad measure ... "gap(x.plate, x_switch)"`: `bad-expression` (gap is a check; use `distance(a, b)`).
- My first `aicad build ... --only cables_ok` with `| tail -30`: showed only skills text (stuck point 14).
- `bad-cable` on my first run after adding a riser: my `junction()` helper returned a name that I assigned over the port (`self.z_join = junction(...)`), clobbering it. Fixed by not assigning.
- `sed -i` loops testing `axis=` on `Microswitch` lines also rewrote the X switch's placement. I noticed because `turns` then failed (x.plate touched x_switch at -150 mm), then reset it.
- `WebFetch` of a spindle-kit listing (grobotronics) returned no controller dimensions; I used a WebSearch summary instead.
- `aicad export parts/router.py --format cables`: wrote the TSV and YAML, then reported `wireviz` not on PATH (no drawing).
- Many `cables_ok` failures while iterating (turn, clear, seated, reaches); each message named its fix and all were resolved.

## 4. Renders and exports

All inside `docs/superpowers/practice/cable-probe-baseline-w2/project/`:
- `renders/router-iso.png`, `renders/router-from-x+y+z.png`, `renders/router-from+x+y+z.png`, `renders/router-top.png` (1400x1000; cables drawn).
- `exports/router.cuts.tsv` (cut list), `exports/router.harness.yml` (WireViz harness; not drawn). Copies of what `aicad export` wrote to `out/cables/`.
- Code: `lib/cabling.py` (new), `lib/router_parts.py`, `lib/stage.py`, `parts/router.py`. `scratch/run.sh` and the `scratch/full*.log` build logs are leftovers from iterating.
