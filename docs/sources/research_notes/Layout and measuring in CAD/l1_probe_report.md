# REPORT: a handheld PETG case for a 2xAA gadget

*The probe agent was not allowed to write this file, so it returned the report as text. The controller saved it here on 2026-10-08, condensed but faithful. The agent's model is `parts/gadget.py`, and its outputs are in `out/`.*

**Summary.** The final model builds `ok`, with 18 checks passed, 1 warning and 1 info. The build took 11.4s cold (cache deleted) and 1.0s warm. The agent used about 95 tool calls, about 25 of them reading skills, help and examples before writing code. Nothing was looked up outside aicad; everything not in the request is marked "assumed".

## 1. What I built

Three printed pieces and two bought-in parts form one assembly, `Gadget`. It measures 62.4 x 36.4 x 27.0mm outside (`bbox(gadget)`) and weighs 21.5g of PETG (base 13.2, lid 4.3, door 4.0).

**Base.**
- A ring with 2.0mm walls, open top and bottom.
- A 3mm ledge round the battery pocket. It is the board's standoff, and the holder's stop from below.
- Four 45° ribs that put the board 0.2mm off the long walls.
- Two 6mm bosses with M2 pilots for the lid, in the dead end beyond the board.
- A groove in each long wall and a notch in the -x end wall, which take the door.
- The USB-C wall thinned to a 1.2mm web and cut by a `Plug`.
- A slot in the +y wall for the switch lever.

**Door.** A 1.6mm plate that slides in the grooves from the -x end, flush with the bottom. It has an 8 x 3mm finger slot and 45° bottom edges.

**Lid.**
- A 1.6mm plate with a lip 0.2mm inside the walls, notched round the bosses, the switch and the socket.
- A 22.8 x 12.8mm OLED window and two 5mm button holes.
- Three hold-down feet on the board's corners, and a stop at the board's -x edge.

**Bought-in parts.**
- `pcb` (FR4): the 45 x 30 x 1.6 board, a 27 x 27 x 4 OLED module, two buttons (6 x 6 body, 3.5mm round cap, 5mm to the tip), a switch on the +y edge and a USB-C socket on the +x edge.
- `holder`: a 58 x 32 x 15 box, open face down, resting on the door.

**Stack, bottom to top:** door rail 0.8 + door 1.6 + holder 15 + 0.2 + standoff 1.8 + board 1.6 + OLED 4 + 0.6 + lid 1.6 = 27.0mm. The footprint is the holder plus 0.2mm each side plus 2mm walls, so the holder sets the size.

**How the brief is met:**
- **Screen:** the window is centred on the visible area, with the OLED 0.6mm under the lid (`gap()`).
- **Buttons:** 5mm holes over 3.5mm caps. The tips are 1.2mm below the lid top: a height compromise.
- **USB-C:** the `Plug` cuts the opening through a 1.2mm web, with its mouth 1.2mm from the outside (`gap()`, `measure`).
- **Switch:** an 8 x 2.75mm slot.
- **Board:** sits on a continuous ledge 1.8mm above the holder.
- **Door:** slides in grooves. Retention is not solved.

**Departures from the skills:**
- No hole-pattern standoffs: the board has no holes, and the holder fills the footprint.
- No vents.
- Lid screws at the -x end only.
- `print_direction` -z for everything.
- Five narrow `allow("potential-overhang")`, each with its span as the reason.
- One warning not suppressed: the plug opening's 8.85mm floor.

**Assumptions:**
- The board has no mounting holes.
- The USB-C shell stands 1.3mm past the board edge, copied from the housing-electronics example.
- The switch is an 8.5 x 3.6 x 3.5 body, with a 3mm lever standing 1.8mm out.
- The OLED's 22mm window runs along the board.
- The caps are 3.5mm round.
- The holder is a plain box.
- The wires run through the ledge opening, not modelled.
- The lid takes M2 x 6 thread-forming screws. M2 is not in the catalog.

## 2. Stuck points (wanted / had to / what would have helped)

1. **Flipped printing.**
   - Wanted: each piece in its assembled pose, with its own print direction.
   - Had to: set the project-wide `[fdm] print_direction=[0,0,-1]`, so every part prints flipped. Checked the exported base STL's rim on z=0 by script, since there was no render of a part in its print pose.
   - Would have helped: a per-part print direction.
2. **Sliding door.**
   - Wanted: a guide for a door in grooves. No skill covers one.
   - Had to: design it all by hand: rail 0.8, groove 1.8 with a 45° floor, door 33.7 (32.4 + 2x0.8 - 2x0.15), 60.3 long, notch 34.0.
     - `no_interference(door, base)` first failed at 24.5mm³: the door's corners hit the groove's floor slope. Fixed with a 0.79 chamfer.
     - The 0.15mm side clearance is checked by bbox only.
   - Would have helped: a slide-in door kit with its checks.
3. **Standoffs with no hole pattern.**
   - Wanted: standoffs above the holder.
   - Had to: use a ledge, since nothing can stand beside the holder and the board has no holes. Ledge top z = 17.4 + 1.8 = 19.2, by hand. Checked with `gap(holder.roof, base.ledge_under)` = 0.2 and `no_interference`.
   - Would have helped: an edge-supported-board variant in housing-electronics.
4. **Door retention.**
   - Wanted: a detent.
   - Had to: leave it out; nothing models a flexing latch.
5. **Stack heights by hand.**
   - Wanted: to name the levels once and have every check read them.
   - Had to:
     - add 0.8 + 1.6 + 15 + 0.2 + 1.8 + 1.6 + 4 + 0.6 + 1.6 = 27.0 by hand;
     - write my own `Stack` class that every z derives from;
     - accept the 0.6 OLED gap, which was forced: a 1.0mm wall over the USB recess failed `min_wall`, so I raised the rim 0.2 (recess top 22.43 + 1.75 = 24.18, rim 25.4, wall 1.22, all by hand).
   - Would have helped: named levels, and a way to see what limits the height.
6. **USB-C recess and the plug's roof.**
   - Had to:
     - skip the skill's pointed roof: tip top 22.43 + 1.5 = 23.93, by hand, left only 0.47mm under the rim;
     - work the recess out by hand: 9.6 x 3.5 x 0.8.
   - Would have helped: `USB_C` carrying a typical board overhang, and the plug's top height read back rather than hand-added.
7. **An `allow()` for the plug's cut can't be written.**
   - `on=self.usb`, `on=self.usb.faces` and `on=self.usb.cut_by("plug")` each gave `unused-allow … suppressed nothing`.
   - `on=self.base.cut_by(...)` gave `unknown-role`.
   - An `on=self.base` allow would cover the whole part.
8. **Frames and (u,v).**
   - Wanted: to place a cut at a world coordinate.
   - Had to:
     - convert each one by hand (on a -x face u = -y and v = z; on a face with n -z, u = -x and v = +y);
     - work the board placement out by hand: centre x = 28.7 - 22.5 = 6.2, buttons at 6.2 - 17.75 = -11.55;
     - use `Datum.frame(at=(x,y,z), ...)` to dodge the centroid rule.
     - `Sketch.polygon` refused the clockwise points the u=-y mapping produced, and a `ccw()` helper hit "no area quantities".
   - Would have helped: a frame helper taking world coordinates, and polygons in either winding.
9. **Ports on faces a later cut splits.**
   - Had to:
     - put the underside port on the pocket's `end`, because notches split `plate.bottom`;
     - measure the lip gap with `aicad measure` (0.2), because every lip face is split;
     - give up on `gap()` there, since it also refuses a datum port.
   - Would have helped: ports that survive later cuts, or `gap()` taking a datum plane.
10. **M2 is not in the catalog.**
    - Had to:
      - write `Bolt(name="M2", head_h=1.3 …)` from memory;
      - make the pilot blind (5.5mm), because a through pilot ran out the ledge edge, and give its 1.6mm roof an `allow`.
    - Would have helped: M2 in the catalog, and a boss helper.
11. **Buttons and window.**
    - There is no cap shape and no window orientation, so both were assumed, and there is no hole spec for a button or window.
    - The margins are by hand: 0.4mm on the window, 1.5mm on the cap.
12. **Board location and hold-down.**
    - Not in any skill, so all by hand: ribs, feet, stop.
    - `no_interference(pcb, lid)` first failed at 7.08mm³, and the cause was found only by arithmetic (1.2 x 8.94 x 0.66, the socket against the lip). The reply did not say where the overlap was.
    - Would have helped: the failure naming the overlap's bbox.
13. **Bed chamfer.**
    - `Chamfer(edges_of=self.body.top)` on the base rim gives `feature-failed` with no reason.
    - Four `edges_between` chamfers work, but the rim's inside edges stay unchamfered.
14. **`aicad compare`.**
    - `-o` takes only Length and Angle params, so the standoff had to be promoted to a param to compare 1.8 vs 3mm.
    - The rejected screwed-door option is not modelled.
15. **`card-available` info** fires on "battery holder" in a docstring, pointing at the `cells` card, which sizes bays round Keystone contacts, not a bought-in holder.
16. **The build lists `mounting-and-bracing`** for `holder.foot`'s `load="up"`. Nothing in it applies.

**Hand numbers and how each was checked:**

| hand number | checked by |
|---|---|
| cavity 58.4 x 32.4 | `gap` 0.2 and bbox |
| outer 62.4 x 36.4, stack 27.0 | bbox |
| socket mouth 1.2 | `gap`, `measure` |
| recess and the 1.22 strip above it | `min_wall` |
| door 33.7 x 60.3 | `no_interference` |
| board centre 6.2 | `gap` 0.5 |
| rib gap 0.2 | `gap` |
| lip gap 0.2 | `measure` |
| boss centres | the pilot wall check |
| screw length 6 | `screw_fits` |

## 3. Commands that failed

1. `invalid-sketch: polygon points run clockwise; list them counterclockwise`.
2. `unit-mismatch: cannot multiply -16mm by 0.8mm (only by plain numbers): aicad has no area quantities yet …`.
3. `encapsulation: joint() uses gadget.base.seat, which is internal to gadget.base; use one of its ports (rim, outside)`.
4. `reference-cardinality: gadget.lid.plate.bottom: expected 1 face, got 5 (split by 'gadget.lid.usb_notch', earlier by 'gadget.lid.sw_notch', 'gadget.lid.notches')`.
5. A check `FAIL`: `gap b: expected a face … got port gadget.lid.underside (a frame port)`.
6. `user-code-error: TypeError: 'method' object is not subscriptable` (`cut_by["plug"]` written for `cut_by("plug")`).
7. `unknown-role: gadget.base has no feature, part, or port 'cut_by'`.
8. `feature-failed: chamfer d=0.4mm failed`.
9. Failed checks that were my own errors, then fixed:
   - `no_interference(pcb, lid)` 7.08mm³;
   - `no_interference(door, base)` 24.5mm³;
   - `no_interference(lid, base)` 33.0mm³;
   - `min_wall` 1mm.
10. `aicad catalog` with no argument: `the following arguments are required: query`.
11. My zsh `$R` quoting mistake: `unrecognized arguments: --root …`, `bad-expression`, `bad-target no such file`.
12. BSD `sed -i` without `''`. Not aicad.
13. A helper script first written outside the project directory, then moved in and deleted.
14. The `compare` option `skill_3mm` FAILED (`pilots: pilot wall`), as intended.

## 4. Renders and exports

Everything is in `out/`.

**Print files** (`export --each`):
- `print/gadget.base.stl`: rim down, 62.4 x 36.4 x 25.4.
- `print/gadget.lid.stl`: plate down, 62.4 x 36.4 x 7.4.
- `print/gadget.door.stl`: outer face down, 60.3 x 33.7 x 1.6.

The holder and board are bought in, so `--each` skips them.

**Whole assembly:** `gadget.3mf` and `gadget.step`.

**Renders:**
- whole: `gadget-iso/front/top/bottom/from+x-y-z.png`;
- each part, in its assembled pose: `gadget.base-*.png`, `gadget.lid-*.png`, `gadget.door-*.png`;
- sections: `gadget-front-section-xz.png`, `gadget-right-section-yz-m11.55mm.png`, `gadget-top-section-xy-22.4mm.png`, `gadget-right-section-yz-m26mm.png`.

**Compare sheet:** `compare/compare.png` and `compare/compare.md`.
