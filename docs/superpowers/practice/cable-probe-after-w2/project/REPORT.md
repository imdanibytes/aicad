*Saved by the controller from the agent's final message.* A fresh Sonnet run on `../BRIEF.md`, aicad pinned at `6373754e` (branch w2) in its own worktree. Compared with the W2 baseline in `../COMPARISON.md`. The agent's "about 105 tool calls" is its own estimate; the analyser counts 74 (`../metrics.md`). Controller's check: a cold `aicad test` passes in 52s. The 6.9MB whole-machine STEP export was moved out of the repo, to `.superpowers/sdd/probe-exports/cable-probe-after-w2/`.

---

# W2 after-probe (cable probe) report

Project: /Users/danibytes/workspace/aicad/.claude/worktrees/w2-after/docs/superpowers/practice/cable-probe-after-w2/project. About 105 tool calls. Nothing committed. `aicad test` passes: parts/router.py, 367 checks, no failures. A full build of the default pose takes about 45 s, and `--only cables_ok` takes 3-4 s.

I used no browser tools and no WebFetch. Every cable and chain figure comes from aicad's catalogue (igus chainflex 2012-06 mirror, Tsubaki Kabelschlepp handbook, Oz Robotics lead listing). Three values are my own and unsourced: the XT60 30 A rating (from memory, not fetched), the 1 m LIMIT_LEAD length (assumed) and the 70x55 spindle-controller board (assumed). wireviz is not installed, so `router.harness.yml` was written but never drawn; I did not install it.

## 1. What I built

### What I changed

All edits are inside the project folder.
- `lib/cable_parts.py` (new): the tower, the hanger, the electronics trays with terminal ports, the limit switches, the Y post and dog, and the XT60, Micro-Fit 4-pin and JST XH 3-pin terminals.
- `parts/router.py`:
  - The X chain is now IGUS_08_30_R48. It was R38 and 20 wide; the 9 mm spindle cable bends at 5·d = R45, which needs R48.
  - Plates for X's and Y's motors, with the junction ports on them.
  - The clips, all twelve cables and `cables_ok(self, by=[x, y, z])` in `checks()`.
  - Base taps and `screw_fits` / `reach` checks for the new trays.
  - A docstring paragraph describing the wiring.
- `lib/stage.py`: a `lead_at` attribute on `Stage` (Y "+y", X and Z "-x"), passed to `Nema`.
- `scratch/`: helper scripts `j.py` and `b.sh`, plus the last build outputs.

### The layout I chose

- **Electronics:** two printed PETG trays on the base, behind the left upright's front, under the table's left edge (z under 66 mm, so the table clears them).
  - The controller board's tray, 100x75 board, is at (-182, 212).
  - The spindle speed controller's tray, a 70x55 board, is at (-192, 70), 37 mm in front of the board's tray.
  - Both are screwed to M4 taps in the base, with their board screws and `reach` checked.
- **Tower:** a bracket of three 8 mm 6061 plates on top of X's plate, reaching back over the beam.
  - It holds the chain's moving end, which the original model left unattached.
  - The Z motor's lead and the spindle's cable arrive at junction ports on it.
  - The chain cables start on its end face.
- **Hanger:** a 6 mm 6061 plate on the beam's top that sticks out past the beam's back edge.
  - A cable could not go from the beam top to the beam's back face directly; its straight path ran through the beam.
- **Trunk route:** the chain's fixed end, the hanger clip, a clip on the beam's back face, then a free drop to the trays.
- **Junction ports:** a junction is two ports, one where the lead arrives and one where the extension starts, each with its own terminal.
  - Y's are on the Y motor plate's back face.
  - X's are on either side of a Ø14 pass-through hole in the right upright, which I added.
  - Z's and the spindle's are on the tower.
- **Limit switches:** each lever is modelled in its pressed position, 0.5 mm from its target at the stroke end.
  - X's is on the left upright's inner face, hit by the plate's edge at the -x end.
  - Y's is on a post on the base, hit by a dog under the table at the +y end.
  - Z's is on the Z bed's right side, hit by the Z plate's top edge at the top end.

### Cut list

Cut lengths come from `exports/cables/router.cuts.tsv`. Every cable is at its worst pose over the strokes, with aicad's 5% slack on terminal and moving spans, plus terminal allowances.

| Cable | Type | Route | Cut (A-620 band) | Ends |
|---|---|---|---|---|
| z_cable | CF10_4X05C: 4 x 0.5 mm², shielded, flex-rated, 7 mm, 5·d (igus chainflex) | tower, chain, hanger clip, back-face clip, free drop to the board | 920 mm (+51/-0) | Micro-Fit 4-pin at the tower, FERRULE_05 at the board |
| x_cable | CF10_4X05C | right upright's hole, beam back face (2 clips), shared back-face clip, drop to the board | 720 mm (+51/-0) | Micro-Fit 4-pin at the upright, FERRULE_05 at the board |
| y_cable | CF10_4X05C | Y plate's back face, straight to the board | 80 mm (+25/-0) | Micro-Fit 4-pin at the plate, FERRULE_05 at the board |
| s_chain (spindle) | CF10_4G15C: 4G1.5 mm², shielded, flex-rated, 9 mm, 5·d | tower, chain, same trunk, drop to the driver | 950 mm (+51/-0) | XT60 at the tower, FERRULE_15 at the driver |
| s_cable (spindle, moving span) | CF10_4G15C | spindle top to the tower's arm (flexes with Z) | 190 mm (+25/-0); worst at z_pos=-40 | spindle's own end, XT60 at the tower |
| z_limit | CF9_3X014: 3 x 0.14 mm², 4 mm, flex-rated | tower, chain, same trunk, drop to the board | 930 mm (+51/-0) | JST XH 3-pin at both ends |

Stock leads are not cut.
- Z, X and Y motor leads (LEAD_23HS22, 300 mm): 10.5, 82.7 and 82.5 mm used. The Z lead's 290 mm excess is a coil to stow.
- x_limit, y_limit and z_limit_lead (LIMIT_LEAD, assumed 1 m): 276, 78 and 28 mm used.

To buy:

| Item | Quantity |
|---|---|
| CF10_4G15C | 1.22 m |
| CF10_4X05C | 1.85 m |
| CF9_3X014 | 0.98 m |
| FERRULE_05 | 12 |
| FERRULE_15 | 4 |
| JST XH 3-pin | 8 |
| Micro-Fit 4-pin | 6 |
| XT60 | 2 |
| HT_MB4A clips (screwed) | 5 |
| HT_T50R ties | 5 |

### Numbers aicad checked

367 checks pass at the default pose, and the three poses I tried gave this:

| Pose | Result |
|---|---|
| default | ok |
| x_pos=150, y_pos=-150, z_pos=-40 | ok |
| x_pos=-150, y_pos=150, z_pos=40 | two failures: `feet_ok` (the existing router's weakness: 12.2 kg on feet[2]) and the tray-screw `reach`, which I then moved to a table-forward service pose |

- **Bend radius against the chain's R48:**
  - CF10_4G15C needs R45; the inner wall is at R45.
  - CF10_4X05C needs R35.
  - CF9_3X014 needs R20.
  - The spindle's moving span bends at 5·d, with 5 million double strokes guaranteed.
- **Fill:** 25% of the 30x15 section, slots of 10, 5 and 8 mm. Width: 23 mm of slots and two separators in 30 mm. The separator thickness is unpublished, so I used `allow("chain-separator", reason=...)`.
- **Too short at a stroke end:** length is computed at the worst pose over every stroke. The spindle's moving span is 164.9 mm at z_pos=-40 and 76.4 mm at +40, so it needs a loop or clip to take up the slack at the top. Reaches pass for every stock lead.
- **Clearance:** `turns` sweeps every cable over the three axes, and `clear`, `seated`, `turn`, `span` and `lead_in` pass on all twelve. The clip checks (`fits`, `tie`, `mount`, `hold`) pass on the five clips. Currents: 10.4 A on XT60 (rated 30 A); 2.8 A on Micro-Fit (5 A).

## 2. Stuck points

1. **A cable cannot go round a corner.**
   - I wanted the cable from the chain's fixed end on the beam's top to reach the beam's back face.
   - The shortest path ran diagonally through the beam, and `clear` said "add a clip", but no clip face exists there.
   - I had to design a hanger (a part of my own) beyond the edge to hold a clip.
   - It would help if the clear failure suggested a stand-off or hanger on the nearest edge, or if the docs had a worked "over an edge" example.
2. **Spans are effectively planar, and nothing says so.**
   - Stops whose headings are not in one plane give a diagonal shortest path that fails late (`clear` or `turns` at one extreme pose).
   - The spindle's moving span only failed at z_pos=-40, through the Z motor plate.
   - A bare waypoint is not allowed (it must sit on a part), so I added a printed arm with the junction on its underside.
   - A planarity warning, or the offending plane in the message, would have saved about six iterations.
3. **Junction semantics are confusing.** The docs say a junction's n is "the way the run goes on", but the arrival and leaving rules mean one shared port only works where both cables come from the same side. I used two ports per junction (A and B). A through-junction worked example with a U-turn would help.
4. **No limit-switch support.**
   - There is no catalogue switch, no trigger check and no lead.
   - `turns(allow=)` only accepts cutters, so the lever had to be modelled pressed with a 0.5 mm gap. Zero-touch fails and a deeper overlap cannot be allowed.
   - I wanted something like `mech.trips(switch, by=slide, at=end)` and a catalogue endstop with a stock lead.
5. **Stock motor lead is 300 mm.**
   - That forced a junction and extension cable on every motor.
   - I did not try `Cable("LEAD_23HS22", length=...)` for a longer lead.
   - A maker's lead-length option on `Nema(model=...)` would help.
6. **Terminals:**
   - No XT60 or spindle connector (I made my own `Terminal`), and 4-pin Micro-Fit and 3-pin XH need `replace(..., pins=)`.
   - No check that the wire gauge fits the terminal's range; JST XH takes at most about AWG22, and 0.5 mm² is AWG20.
7. **No spindle speed controller part.** I used a custom 70x55 `Board` with the MKS hole pattern, with no ports for its own PWM input. The spindle's own cable, length and connector are not in the catalogue.
8. **The original router leaves the chain's moving end unattached.** I had to design the tower and move X's chain to R48 (the original "X's chain" had no riser).
9. **Fasteners** of the tower, hanger, post, dog and switches are not modelled (no taps or `screw_fits`). Adding them is a lot of boilerplate, and it is not something aicad flags.
10. **Build output noise.** On a failure `aicad build` prints the whole part tree (about 100 lines) before the message, so I wrote `scratch/j.py` to parse `--json`. A `--quiet` or `--no-tree` flag would help. An unused `Datum` port I had left on the hanger produced an "unused-port" diagnostic.
11. **No way to say "service pose" for reach.** Moving the table forward needed `reach(..., at=self.y.travel.to(-150*mm))` on the tray screws, and I only found this out when the corner pose failed.
12. **Not done:** the wireviz drawing (the tool is missing), a datasheet check on the XT60 rating, and tower/hanger fastener holes.

## 3. Commands that failed

All were my errors, except possibly the first.
1. `aicad build parts/router.py --only cables_ok`: reserved-name `ports` (an attribute I named `ports` on `ElecTray`).
2. The same build: unknown-param. `ElecTray(ports=...)` was refused because a tuple attribute is not a parameter; subclasses with class attributes are needed.
3. Build: bad-cable. `x.z.motor is inside x, which does not export it`; I added `self.port("z_motor", self.z.motor)`.
4. Build: invalid-solid. `Tower.p2` "does not touch the body"; `Box.at(z)` is the box's bottom face, not its centre.
5. Build: `NameError: BoardSpec` (a missing import).
6. Build: `turns(allow=)` with a switch: "xsw has no tip port... bad-check-args".
7. First `scratch/b.sh` filter printed the whole part tree (a bad grep, not an aicad failure).
8. `aicad measure` after a failed build: "not-measurable: the build failed".
9. Check failures I worked through (not command failures): `turn`, `clear`, `reaches`, `seated`, and a `turns` collision of the Y cable with the table at y_pos=92 and the spindle cable with the Z motor plate at z_pos=-40.

## 4. Renders and exports (inside the project)

- `renders/router-from+x-y+z.png`
- `renders/router-from-x+y+z.png`
- `renders/router-from-x-y+z.png`
- `renders/router-top.png`
- `renders/x_axis/router.x-from-x-y+z.png`
- `renders/x_axis/router.x-from-x+y+z.png`
- `exports/cables/router.cuts.tsv`: cut list, buy block and chain layout.
- `exports/cables/router.harness.yml`: WireViz harness, not drawn.
- `exports/router.step`: 6.9 MB, whole machine including cables.

All of these are in /Users/danibytes/workspace/aicad/.claude/worktrees/w2-after/docs/superpowers/practice/cable-probe-after-w2/project/. I could not check whether `renders/x_axis/` shows the tower and chain clearly; I only viewed the full-machine renders.
