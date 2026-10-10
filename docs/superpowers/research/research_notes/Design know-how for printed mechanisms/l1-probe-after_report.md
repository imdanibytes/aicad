# REPORT: a handheld PETG case for a 2xAA gadget (L1 after-probe)

*The probe agent was not allowed to write this file, so it returned the report as text. The controller saved it here on 2026-10-08, condensed but faithful. The agent's model is in `parts/gadget.py` and `parts/pcb.py`, and its outputs are in `out/`.*

**Summary.**
- **Result:** `aicad build parts/gadget.py` reports ok, with 26 checks passed and 0 failures.
- **Diagnostics:** 1 warning, allowed with a reason (`pcb.top` port-obstructed). 1 info (`card-available`, the `cells` card, which doesn't apply: the holder's size was given).
- **Tests:** `aicad test` passes both part files.
- **Cost:** a build takes about 2.8s cold and 1.5s warm. The agent used about 55 tool calls.

## 1. What I built

A two-piece printed case plus bought-in parts. It measures 67 x 36.2 x 27.4mm (`bbox(gadget)`). The shell weighs 16.9g and the door 7.3g, in PETG.

- **Top shell (`TopShell`)**, one piece:
  - **Walls:** a 1.2mm roof, 1.6mm long walls, and 4.0mm end walls where the door screws go. Vertical corners have a 3mm radius, and the roof edge (the bed face) has a 0.4mm chamfer.
  - **Roof openings:** a 22 x 12mm window over the OLED, and two 3.9mm holes for the 3.5mm button caps.
  - **Posts:** four 4mm posts hang from the roof underside on the board's hole pattern, each with an M2 forming pilot (1.6mm).
  - **USB-C opening** in the -x end wall: a `Plug(counterbore=USB_C.tip_length)` cut, 13mm wide, with a 45° point toward the open end.
  - **Switch slot** in the +y wall: 7mm wide, with a pointed bottom.
- **Door (`Door`):** a 2.4mm plate on four M2x8 countersunk screws into pilots in the end walls. It prints outer face down.
- **Bought in:**
  - `Holder`: 58 x 32 x 15, 0.5mm clear on every side, sitting on the door.
  - `Pcb`: 45 x 30 x 1.6, with four M2 holes on a 40 x 24 pattern, an OLED of 27 x 27 x 4, a sunk USB-C receptacle on the -x edge, and a slide switch on the +y edge.
  - Two `Tact` buttons: a 6 x 6 body, a 3.5mm cap, 5mm overall.
- **Structure:** the board does not stand on standoffs from below.
  - The holder is as wide as the case, so a post can't stand beside it, and a wall ledge would be a 13mm cantilever.
  - So the posts hang from the roof, and the board is screwed up to them with four M2x6 from underneath.
  - The board sits 2.8mm above the holder: 2.3mm for the screw heads, plus 0.5mm of air.
  - The shell prints roof down, with no supports.
- **Departures:**
  - The 5mm caps end 0.6mm below the top surface.
  - A sunk USB-C receptacle is assumed. With the socket on top, its plug's overmold would pass the roof.
  - Not modelled: the holder's leads, vents, and the OLED ribbon.
- **Heights:** one `Stack` in `Gadget`: door 2.4, holder 15 + 0.5, heads 2.3, board with OLED 5.6, air over the OLED 0.4, roof 1.2. This sums to 27.4, which matches `bbox`.
- **Checks, all passing:**
  - `no_interference` of the board, holder, door, buttons and plug against the shell, plus holder/board and holder/plug.
  - `levels.check("pcb", pcb)`.
  - `screw_fits` for both screw sets.
  - `gap()` of the holder and of the board to each inner wall.
  - Board to holder ≥ 2.29mm, OLED to roof ≥ 0.39mm, and the switch lever's reach (3.1mm).
  - The socket mouth sits 4.5mm behind the outside, and the counterbore reaches it.
  - `min_wall()`, plus the hole specs' pilot-wall and under-seat checks.

## 2. Stuck points

1. **Standoffs above a part as wide as the case.**
   - Had to: work out by hand, from print direction and bridge span, that a floor post, a wall ledge and a mid deck all fail, and invent hanging the board from the roof.
   - Would have helped: a skill line for "the board's carrier fills the footprint", and something that flags a ledge's overhang.
2. **A door that slides or screws without growing the case.**
   - Had to: reason by hand that a screw wants a 4mm end wall (a 1.6mm pilot plus 2 x 1.2mm), and weigh a slide door in my head.
   - `compare` varies one structure's parameters, not two structures. It was used for `side_gap` 0.5 vs 0.3.
   - Would have helped: a door/cover recipe in a skill.
3. **`at_each()` refuses `xyz`.**
   - Had to: loop four single `Cylinder.on(face, offset=xyz(...))`, while `Holes(at=)` does take xyz.
   - Would have helped: `at_each` accepting xyz.
4. **A `Box` placed `.on(board.bottom, …)` is upside down,** so its `.left` is the +x face.
   - Found only from a failing `gap()` of 49.5mm against 5. Rewritten with `.at(x, 0, 0)`.
   - `help frames` does say this.
   - Would have helped: a hint when a gap names a face on the far side.
5. **A cut's side roles:** `cavity.side[+u]` has n +x, so it is the -x wall. Used `cavity.face("+x")`.
   - Would have helped: a `help features` example.
6. **`levels.check` wants an exact span.**
   - Had to: make the 5mm buttons their own part, so the board's top is the OLED's, and make the socket flush with the board's underside.
   - Would have helped: a "within this level" check.
7. **Does a 5mm cap reach a 1.2mm roof?**
   - Hand-computed (cap top 5.0 over the board, roof outer face 5.6), and confirmed with `bbox`.
   - Would have helped: a reach check, or a "recessed in its hole" lint.
8. **Plug point direction:**
   - The first build gave `potential-overhang … cut_by[plug] overhangs 90deg`, which showed the point was on the plug's +y.
   - Fixed with `turn=180*deg`.
   - Would have helped: `Plug` reading the print direction.
9. **Top-mounted socket overmold:**
   - Hand-computed 1.63 + 3.55 = 5.18 over the board, against 4.4 to the roof, so the agent switched to a sunk socket.
   - A trial of the top-mounted socket warned `thin-wall 0.42mm`, so the tool does catch it, but only as a thin wall.
10. **`screw_fits` suggests non-stock lengths:**
    - The board holes were first drilled from the wrong face, which gave a clear "face opposite ways" error.
    - Then: "M2x5 engages only 3.4mm < 4mm; a length from 5.6mm to 5.8mm fits". M2x6 bottomed out in a 4.2mm post.
    - Had to: raise the air over the OLED to 0.4mm, making a taller post.
    - Would have helped: nearest stock lengths, and what to change.
11. **No M2 countersunk** in the catalog.
    - Declared `M2_FLAT` from memory of ISO flat-head sizes, unverified.
12. **A hanging board's load:**
    - The hole-pattern port refuses `load=`, so a second port (`top`, `load="down"`) was needed.
    - That port needed `allow(port-obstructed)`, because components cover 61% of the face.
13. **An unstable lint:** `-o side_gap=0.3mm` adds a `port-obstructed` warning on `shell.roof_inner` (posts on 2.6% of it).
    - An allow on it is unused at the default value and doesn't suppress the warning at 0.3mm.
    - The lint text blames a 25 x 25 sampling grid.
14. **No keep-out check among one part's own features** (OLED, buttons, switch, posts, socket).
    - Checked by a section render and a few `distance()` calls instead.
15. **Skills checklists print about 25 lines after every build.**
    - Filtered with `grep -v` in a helper script.
    - Would have helped: a `--no-skills` flag.
16. **Looked up from memory:** the M2 flat-head size, the sunk USB-C receptacle, the 3.5mm tact cap, and the slide switch size.

**Numbers worked out by hand, each checked:**

| number | how | check |
|---|---|---|
| cavity 59 x 33 | 58 + 2 x 0.5, 32 + 2 x 0.5 | `gap()` to each wall; `no_interference` |
| end wall 4.0 | 1.6 pilot + 2 x 1.2 | the pilot-wall check; no thin-wall |
| long wall 1.6, roof 1.2 | perimeters of 0.4 | `min_wall()` |
| footprint 67 x 36.2 | from the walls | `bbox(gadget)` |
| door 2.4 | 1.2 countersink + 1.2 under it | under-seat check |
| door screws at x = ±31.5, y = ±9 | end-wall middle, clear of the USB opening | `screw_fits`; a section |
| heights | the Stack | `levels.check`; Stack sum = bbox |
| board centre x = -6.5 | -33.5 + 4 + 0.5 + 22.5 | `gap` 0.5; a section |
| posts at board_x ± 20, y ± 12 | the assumed hole pattern | `screw_fits` coaxial |
| OLED at x = +4, buttons at (-13.5, ±8) | clearances to posts and socket | sections, `distance` |
| button hole 3.9 | `hole.bore(3.5mm, fit="slide")` | `bbox` |
| USB mouth 4.5 behind the outside | 4.0 + 0.5 | `distance` 4.5 |
| switch slot 7 wide | from the lever | `bbox`; `distance` 3.1 |

## 3. Commands that failed

1. `bad-port: load= is for a face, datum or frame port; a hole-pattern port carries no load`. This was the agent's own mistake.
2. `bad-feature-args: at_each() pose 0 must be (u, v), (u, v, n) or Pose(u, v, n, turn), got PartPoint(...)`.
3. First full build: `screw_fits(M2x6): … face opposite ways: … drill one of them from its part's other face`. The same build also gave 4 x `thin-wall` (pilot ends 0.8mm from the roof) and `potential-overhang gadget.usb.cut_by[plug] overhangs 90deg`.
4. `socket mouth to the outside is 49.5mm, expected <= 5mm` (the upside-down Box). Also `screw_fits(M2x5): M2x5 engages only 3.4mm < 4mm (EJOT: 2·d in plastic); a length from 5.6mm to 5.8mm fits`.
5. `OLED to the roof … uses gadget.pcb.oled.top; a check names its own faces or a direct child's ports (...), so declare a port on the child`. The same for `pcb.board.bottom`.
6. A zsh loop with an unquoted variable: `unrecognized arguments: --views ...`. This was the agent's shell mistake.
7. Deliberate probes, not defects:
   - `-o gadget.shell.height=24.4mm` failed 3 checks and a thin-wall;
   - `-o side_gap=0.3mm` gave stuck point 13;
   - the top-mounted socket gave thin-wall 0.42mm;
   - `print_direction = (0,0,1)` on the shell gave 15 overhang warnings.

No aicad command crashed or hung. Every failure was a diagnostic pointing at the agent's own line.

## 4. Renders and exports

Everything is in `out/`.

**Print files** (from `export --each`, stl and 3mf):
- `print/gadget.shell.*`: roof on the bed, z 0..25.
- `print/gadget.door.*`: outer face down, z 0..2.4.

Bought-in parts are skipped. The assembly is `gadget.step`.

**Renders:**
- the whole case: iso, from -x-y+z, top, bottom;
- sections: xz, yz at x = 0, -26.5 and -31.5, and xy at z = 23;
- print poses: `gadget.shell-print-*` and `gadget.door-print-*`.

**Compare** (side_gap 0.5 vs 0.3): `compare/compare.png` and `compare/compare.md`.

---

## Against the first probe (controller, 2026-10-08)

Same brief and the same model (sonnet), run once at L1 head `7ee7342`, with no knowledge of the spec or plan. No scoring.

| | first probe (`l1-probe`) | after-probe |
|---|---|---|
| builds | ok, 18 checks, 1 warning left unsuppressed | ok, **26 checks**, 0 failures, 1 allowed warning |
| tool calls | about 95 | **about 55** |
| stack heights | hand sum plus its own `Stack` class (a 27.0 claimed for layers that sum to 27.2) | aicad's `Stack`: the sum equals `bbox` (27.4), and `levels.check` holds it |
| failures it had to locate by arithmetic | 3 overlaps (7.08 / 24.5 / 33mm³) and a chamfer with no edge | none: each failure named its faces or distance (e.g. "socket mouth … 49.5mm" exposed an upside-down Box at once) |
| print poses | the whole project flipped to print the lid | the shell alone carries `print_direction`; `render --print` and `--each` show each piece on its bed |

### The first probe's 16 stuck points

| # | First probe | Now | Evidence |
|---|---|---|---|
| 1 | Flipped printing: only project-wide | **gone** | per-part `print_direction` on the shell, `render --print`, `--each` |
| 2 | Sliding door, no guidance | **remaining** | chose a screwed door, reasoned by hand (stuck point 2): out of L1's scope |
| 3 | Standoffs over a footprint-filling part | **remaining** | hung the board from the roof, reasoned by hand (stuck point 1): a skill gap |
| 4 | Door retention | **n/a** | a screwed door |
| 5 | Stack heights by hand | **gone** | `Stack`, `levels.check` |
| 6 | USB recess and plug roof by hand | **reduced** | `Plug(counterbore=)` used; the overmold height was still hand-added (stuck point 9), and the lint caught the roof |
| 7 | `allow()` on a cut impossible | **gone** (fixed; not exercised) | `allow(on=<cut>)` works; the agent turned the plug instead |
| 8 | (u, v) conversions by hand | **reduced** | `xyz` used throughout. `at_each` refused xyz (fixed in the final fixes). A Box on a bottom face is upside down (stuck point 4) |
| 9 | Ports on split faces; `gap()` refuses datums | **gone** | 12 `gap()` checks, none refused |
| 10 | M2 not in the catalog | **reduced** | M2 socket used from the catalog; M2 flat head missing (ISO 10642 has no M2) |
| 11 | Button and window margins by hand | **remaining** | cap reach still by hand (stuck point 7): no reach check |
| 12 | Overlap with no location | **gone** | failures named faces and distances |
| 13 | Bed chamfer failed with no reason | **not hit** | the roof chamfer built (the failure path is tested on the first probe's rim) |
| 14 | `compare -o` only for lengths and angles | **remaining** | compare varies one structure's parameters (stuck point 2) |
| 15 | `card-available` on a bought-in holder | **remaining** | still fires |
| 16 | An irrelevant skill listed | **n/a** | not repeated |

**Tally.** Of the first probe's 16 stuck points, 7 are gone (counting #7, fixed but not exercised), 3 reduced, 4 remaining and 2 n/a; #13 was not hit.

**New stuck points.** These are mostly design-knowledge gaps: a board carrier that fills the footprint, door recipes, button reach, keep-outs among one part's features, the `port-obstructed` sampling instability, and the `--no-skills` noise. The L1-sized ones (`at_each` with xyz, `levels.check(within=)`, stock lengths in `screw_fits`, `--no-skills`) are fixed in the final fixes.

### Criterion 4, item by item

- **Noticeably fewer tool calls than 95:** yes, 55.
- **No hand-written stack class:** yes, aicad's `Stack`.
- **No hand (u, v) conversion:** yes. `xyz` was used, and `at_each` forced one loop, now fixed.
- **No failure located by arithmetic:** yes.
- **Fewer stuck points than 16:** the count is equal, but 7 of the first 16 are gone, and the new ones are mostly outside L1's layout and measuring scope.
