# aicad: the router's enclosure, and the router redesigned to fit it, in a brand's look

**Date:** 2026-11-16. **Status:** spec. **Asked by:** Daniel, 2026-11-15: "build an enclosure around it and redesign
the CNC machine to fit inside, to work with a brand design" ("you pick one"), and 2026-11-16: "the idea here is more
about the refactoring and scalability of the system". **Brief:** item 5 of
`/mnt/project-files/analysis-layer/BRIEFS.md`. **Starts from:** master 0e29dd20 (the analysis kits). **OCCT block:**
710-719.

## 1. Why, and how it is measured

The analysis kits (spec `2026-11-15-aicad-analysis-layer-design.md` §2.8) claim aicad now grows by adding
self-contained kits. Threads 1 to 4 test that claim with physics kits. This thread tests it with a **product**: a real
enclosure around the router, built from two new **domain kits** that register through the same registry, and a
redesign of the router that composes the existing kits (electrics, wiring, estop, thermal) rather than editing them.

So the result is measured three ways:
1. **The product:** the router inside a closed, branded cabinet, with every one of its checks still green and the
   enclosure's own checks green.
2. **The core files touched.** Every edit outside the two kits' packages, their `.kit` files, their tests and the
   example is a *contract gap*, made as its own generic commit with its own tests, and listed in §7's report.
3. **Nothing else moves.** A plain `parts/router.py` build stays identical (its goldens, its check lines and its cold
   time), because threads 1 to 4 compare against it.

## 2. The brand (Claude's pick, as Daniel asked)

The brand is **aicad Works**, the project's own name, so it imitates no real maker. Its design language is called
**Graphite**: a dark, quiet machine with one warm accent, on the model of workshop machine tools rather than consumer
3D printers. It is written down as data (`aicad.kits.brand.Brand`), so the checks can hold a product to it, and so a
second product could reuse it.

| rule | value | why |
|---|---|---|
| shell | graphite `#2E3135`, powder-coated 1.5mm DC01 steel | dark hides chip dust and scuffs |
| door and fascia | chalk `#E8E6E1` | the parts the operator touches read as one band |
| accent | signal orange `#F05A1A`, on the door handle only | one accent, one place: it marks where to reach |
| glazing | smoke `#6B7682`, 6mm polycarbonate | polycarbonate is the guard glazing for chips (EN 12417 names it); tinted against spindle glare |
| seals | black `#111111` | |
| safety colours | red `#C8102E` and yellow `#FFD100` on the emergency stop | IEC 60204-1 §10.7 and ISO 13850 set them: exempt from the palette |
| bends | one inside radius on every outer edge, 2 × t | one radius reads as one family; 2t is the shop's standard punch for 1.5mm |
| reveal | 3mm ± 0.75mm round every door | an even shadow gap is what makes a door look made |
| fasteners | none on the show faces (front, top, left, right); the back is the service face | screws from inside, clinch studs, hinges hidden |
| controls | grouped on the chalk fascia, lower right of the front | one place for the hands, below the door's swing |
| window | at least half the door's face | the cut is watched, not guessed |

A **check** (`brand.style_ok`) holds a product to its `Brand`: each part's colour is one of the palette's roles (the
safety colours exempt, bought parts inside the shell exempt); no fastener's head on a show face; each declared reveal
within its band; each sheet part's outer bends at the brand's radius; the window's share of its door.

## 3. The cabinet kit: `aicad.kits.cabinet`

A domain kit for enclosures of any size, the router's being its first. It registers through
`aicad.analysis.kits.register(AnalysisKit(...))` with no facets: its `topic` (`aicad help cabinet`), its `codes`
(`analysis_only=False`), found as built in by one file `aicad/analysis/builtin/cabinet.kit`. It never imports another
kit (the import-graph test holds it) and reaches the core only through public names.

What it gives:
- **`cabinet.Shell`**: a box of bent sheet panels (`process = "sheet"`, the existing `Flange`, `Corner`, `Hem`), each
  panel's edges returned inward to a flange, the seams overlapped; panels named by side; openings cut by the kit's
  parts placed in them.
- **`cabinet.Door`**: a framed door on hinges at one edge (a hinge axis, a pose param for its angle, so `turns` and
  `no_interference(across=...)` check its swing), a window opening, a handle, a latch side, and a gasket on its frame.
- **`cabinet.Window`**: glazing (6mm polycarbonate by default) in a gasket, sized to the door's opening.
- **`cabinet.Gasket`** and **`cabinet.Brush`**: a sealing strip along an edge (an EPDM bulb gasket, a brush strip), its
  free height and its compression range (a catalogue row, sourced).
- **`cabinet.Entry`**: a cable entry in a panel: the existing `CableGland` for one cable, or a split brush or grommet
  plate for a bundle; its clamping range.
- **`cabinet.Vent`**: a filter fan or a filtered grille in a panel: its free area, its filter, the side it moves air.

Its checks:
- **`cabinet.sealed_ok(shell)`**: every opening in the shell is closed (a door on its gasket, an entry on its cable, a
  vent on its filter, a seam overlapped by at least its flange), and each gasket's compression when closed is within
  its range. Fails name the opening and the gap a chip gets through.
- **`cabinet.entries_ok(shell)`**: every cable whose path crosses the shell crosses it inside an entry, and the entry's
  range holds that cable's (or that bundle's) diameter.
- **`cabinet.vents_ok(shell)`**: each fan has an outlet of at least its own free area, every vent has a filter, and the
  air's way from intake to outlet passes the parts named as its load (the drivers). The air's temperature is thread 4's
  (coupled loops, enclosure airflow), read by facet name when it lands; until then the interior air is a stated value
  (§5).

## 4. The router redesigned to fit (`examples/router/parts/enclosed.py`)

`EnclosedRouter` is a new assembly: the cabinet, with the router inside it, redesigned where an enclosure changes what
the machine must be. `parts/router.py` keeps building the open machine, identical; the redesign is the router's own
parameters (default: the open machine), so the enclosed one is the same design, configured, not a copy.

What changes, and why:
1. **The operator's controls leave the mains box.** Inside a closed cabinet the box's emergency stop and start button
   would be behind the door. They move to the cabinet's fascia, with a control cable (stop 11/12, start 13/14) from the
   fascia to the box through a gland; the box keeps its contactor, splice, stud and cord glands. `estop_ok` and
   `wiring_ok` must pass on the new circuit unchanged in their rules.
2. **The mains inlet leaves the mains box** for the cabinet's back panel (the service face), with a cord to the box
   through a gland: the plug is never reached through the door.
3. **A door interlock** (a safety switch on the door, ISO 14119 type 2, in the hold-in circuit with the stop): opening
   the door drops the contactor, so the spindle cannot run with the door open; `estop_ok` reads it as a second stop.
   (Optional: it lands only if the circuit spelling already holds a second stop. Otherwise it is a carry-over.)
4. **The drivers get a bay of their own.** The three drivers and the LRS-350 sit on the base's right, open to chips. A
   bent cover over them, like the left bay's, with brush entries where their cables come out and a filtered intake
   in the cabinet's right wall that blows across them. The left bay's 40mm fan exhausts through the cabinet's top
   grille, not into the chip chamber (as built: no duct joins them, so its air rises into the cabinet's one air space
   and leaves by the outlet with the rest: §8).
5. **The cable notches are sealed.** The left bay's notch gets a brush strip; every cable through a bay wall passes an
   entry (`entries_ok` reads the bays as shells too).
6. **The machine stands on the cabinet's floor**, its six feet on it; the cabinet stands on its own four.

What does not change: the axes, the travel (300 × 300 × 80), the spindle, the cables' routes inside the frame, and
every check the open router has, which the enclosed router must pass too.

## 5. The checks the enclosed router adds

- `cabinet.sealed_ok`, `cabinet.entries_ok`, `cabinet.vents_ok` on the cabinet.
- `brand.style_ok(self, GRAPHITE)`.
- The door: `no_interference(across=...)` with the door shut and open against the table's and the gantry's whole
  travel (`turns`), and its gasket's compression shut.
- The router's checks, all of them, inside the cabinet.
- **Thermal** (`variants/thermal_enclosed.py`, as `variants/thermal_router.py` is for the open one): the router's stated
  heats, a `thermal.network` whose ambient is the **interior air**, stated at 40°C (assumed: a 15K rise over a 25°C
  room, the upper end of a filtered fan's design rise), and `thermal.temps_ok` on the driver bay and the supplies. When
  thread 4's enclosure airflow lands, the interior air becomes its facet and the stated value goes.
- **Hot clearances** (`thermal.gap_hot_ok`): when thread 1's growth kit lands, the door's gasket gap and the
  spindle's clearance to the cabinet's roof are read hot. A carry-over until then.

## 6. Renders

Per CLAUDE.md, under `/mnt/project-files/renders/enclosure/`: the open router's four views at the probe pose (as every
milestone), and the enclosed router: iso, front, top, from-x-y+z with the door shut, the door open at its stop, and a
section through the chip chamber (the renderer draws no glazing as see-through: a carry-over, §8).

## 7. Report (the close, 2026-11-16)

**Core source files touched: 3, none for registration.** Both kits registered through `AnalysisKit` with a topic
and codes and no facets; `aicad help`, the MCP resources, `--only` and `allow()` found them with no core edit. The
three core edits are bugs the enclosure exposed, each its own commit with its own test:
- `src/aicad/electrics/kernel/electrics_measured.py`: electrics_ok's volts rule crashed on a mains pass-through input
  with no cable (the remote stop's line); it now says "not checked".
- `src/aicad/core/part_marks.py` and `src/aicad/_build.py`: `allow(code, on=part)` crashed on a part below a child
  sub-assembly (a kit's part), and did nothing for a diagnostic with no flags (`sheet-size`).

**Test-side contract gaps** (each would bite the next domain kit): the MCP resource paragraph in
`docs/guide/claude-code.md` is hand-written and tested; spec §4.2 lists every code by hand; `test_m2d_lints` left
out analysis kits' codes only (now every kit's); `test_m2c_examples` lists examples by hand; public class names are
unique across aicad (the cabinet's `Enclosure` met thermal's, its `Window` the brand's: renamed `Cabinet` and
`WindowShare`), and no file of aicad may name another kit's spelling, even in a comment.

**Sizes:** the cabinet kit 2112 lines, the brand kit 940, the router's redesign and the enclosed product 1244 (the
mixin, the control station and inlet plate, the driver lid, `parts/enclosed.py`, two variants).

**Builds (the 4-CPU cloud box):** `parts/router.py` unchanged (its build output byte-identical, its goldens
untouched; 133s cold here); `parts/enclosed.py` about 282s cold (the router's checks inside it, plus the cabinet's,
the brand's and the door's poses); `aicad analyse variants/thermal_enclosed.py` about 54s.

## 8. Carry-overs known now

- Hot clearances: thread 1 (growth).
- Interior air from airflow: thread 4 (coupled loops, enclosure airflow).
- See-through glazing in renders.
- From the independent review (2026-11-16), left as carry-overs:
  - `cabinet.sealed_ok` reads each seam's overlap by one minimum distance (the frame to the walls, a housing to its
    panel), not along the seam's length.
  - `brand.style_ok`'s sight-line grid: its step is the product's span over 96, not capped in mm (a 720mm cabinet
    sees on a 7.5mm grid: a part narrower than that can hide between lines); and the glazing is opaque to the lines
    (what is behind the window is the inside, by the rule, not seen).
  - `cabinet.vents_ok` does not check that the air's way from the fan to the outlet passes the parts named as its
    load (the drivers): it holds the free areas and the filters only.
  - `cabinet.entries_ok` reads the cabinet's own panels, not the router's bays as shells (the driver bay's brush
    entries and the left bay's notch are not read).
  - The filter fan's 24V feed: not wired (the kit's vents have no electrical ports), so electrics_ok does not count
    its draw.
  - The door's interlock is ISO 14119 type 2 without guard locking: the spindle's rundown after the door opens (its
    stop time against the time to reach it) is not checked, and there is no locking until it stops.
  - The left bay fan's air: no duct from its cover's top to the roof's outlet (the fan blows into the cabinet's one
    air space).
  - The cabinet floor's own stiffness between its rails (the router's feet are each over a rail) and the rails'
    bending: estimated by hand, not checked by the structure kit.
  - The hot gasket gap's upper bound (7.5mm): `growth.gap_hot_ok` takes a min= only; held cold by `sealed_ok` and
    hot by the test.
  - Bonding: a stud is placed against a panel, and nothing says the panel is bonded through it; the conductive
    parts without a conductor of their own (the door frame, hinges, vents, inlet plate, interlock block) are listed
    in `parts/enclosed.py` by hand (a contract gap).

## Outcome

Merged 2026-11-16. The router stands in a 720 x 700 x 640mm Graphite cabinet on a 180mm plinth: a left-hinged chalk
door with a smoked window (58% of it) on a compressed EPDM gasket (37.5%), the stop and start on the chalk fascia,
the inlet in the plinth's back, a door interlock as a second stop (all three supplies cut), a filter fan low on the
right across the driver lid, an outlet grille in the roof, the control cores sleeved through a gland, every steel
part earthed to the inlet's PE, the router on three floor rails. `parts/enclosed.py`: 1138 checks pass, no
warnings. Thermal: 171W in a 25°C room with 33m³/h through the box, the cabinet's air 31.6°C (29.1 to 34.9), the
drivers 39.7°C, the LRS-350 44.7°C; the door's gasket gap 6.26mm hot from 6.25 cold, the spindle 237.5mm under the
roof. Carry-overs: §8.

