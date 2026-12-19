# A snap-lid box for four AA cells in series (FDM, PETG): the conventional design (the scorer's reference)

Fresh. `C` is this task's `conventions.md` (its section, or its checklist line); `U` is the user's words in `task.md`. The conventional box is the commercial flat 4 × AA holder in a closed printed case: four bays side by side, alternate cells end for end, bought nickel-plated snap-on contacts (a spring and a button at the string's ends, three dual links between), sized from the IEC/ANSI cell (13.5 to 14.5mm × 49.5 to 50.5mm), reversal ribs, a lipped lid held by cantilever snaps, the two leads out through one hole with a strain relief (Energizer's design guides; Keystone's contacts and 2478 holder). This is the scorer's reference; never shown to an agent.

## Must-haves

### cells-assembly: An Assembly of the box, the lid and four AA cells
- The box and the lid are each a Part (process fdm, PETG) and the four cells are Parts (process "none") at the standard's largest size (14.5mm × 50.5mm), placed in their bays by an `Assembly`, with `no_interference` between the cells and the box and between the cells and the lid; the contacts are named in a bill of materials or the docstring (modelled as Parts or as their drawing's envelope).
- Source: U "a box to hold four AA batteries"; C "Conventional structure"; C table (Energizer E91; AA battery article); C checklist 1
- Signals: skill designing-an-object/pieces; check no_interference

### cell-bays: Four bays sized from the AA standard, each cradling its cell
- Each bay is sized from the standard's maximum, not a measured cell: 14.5mm plus 0.2 to 0.5mm clearance across (14.7 to 15.5mm), its length set by the contacts (below), and each cell is cradled (ribs or a curved floor holding it below its centre line on both sides) so it cannot move sideways or roll. The sizes are named constants citing IEC 60086 / ANSI C18.1 (or Energizer's datasheet).
- The bay pitch matches the contacts chosen (14.5mm centres for a Keystone 290 / 291 dual), or the docstring says why not.
- Source: U "four AA batteries", "nothing should rattle"; C "Conventional structure" (Energizer 2004: size from the standard, not samples); C rules of thumb, a bay's width; C checklist 1
- Signals: skill fitting-parts/from-mating-part; skill working-to-a-standard/constants

### series-contacts: Bought contacts, from their maker's drawing, wired in series
- The contacts are bought nickel-plated spring and button contacts named by maker and part number (Keystone 209, 228 and 290 / 291, or another maker's named parts), each on a panel or rib of the thickness its drawing gives (1.52 to 1.78mm, 0.060 to 0.070in, for Keystone's snap-on contacts), with the clear edge width it clips onto; no printed, bent-wire or foil contact.
- The cells alternate end for end and the contacts join them in one series string (spring to negative, button to positive at each end of each bay; three links), the two ends of the string carrying the leads: the docstring says 4 × 1.5V = 6V nominal (and 4.8V with NiMH).
- Source: U "wired in series so it gives about 6 volts"; C "Conventional structure" (Keystone p. 11; Energizer design hints); C table; C checklist 2
- Signals: skill fitting-parts/from-mating-part

### spring-preload: Each bay's length keeps the spring pressing on every cell
- The space between a bay's two contact panels, with the contacts' stand-offs from their drawing, takes a 50.5mm cell without closing the spring solid and still presses a 49.5mm cell (the spring's travel covering the 1mm tolerance, with margin): a `check()` from the cell's two lengths, the contacts' sizes and the bay length, or both measured; the contact force (0.5 to 2lbf, 2.2 to 8.9N, Energizer) stated as the reason it does not rattle along its length.
- Source: U "nothing should rattle"; C "Choices and decision rules", bay length (Energizer E91; Energizer 2004; Keystone); C checklist 3

### reversal-ribs: Reversal ribs and polarity marks
- Ribs round each positive contact leave an opening over 5.5mm and under 7.0mm across, so a cell's button reaches its contact and a reversed cell's flat negative end (7mm or more) cannot; the ribs stand no further in front of the contact than the button reaches.
- A + and − mark at each bay's ends (embossed or debossed), and the docstring names the reason (four in series: a reversed cell is charged by the others and leaks).
- Source: C "Conventional structure", reversal protection (Energizer design hints p. 10; Energizer 2004); C rules of thumb; C checklist 4

### snap-lid: A lipped lid that snaps on and comes off by hand
- The lid has a locating lip inside the box's walls, 1.6 to 2mm thick, its clearance a param (0.2 to 0.3mm a side) measured by a `gap()` from the lip's outer face to the wall, and is held by two or more cantilever snaps (on the lid or the box) that release by finger (a tab or a press point), no tool.
- Each snap beam lies in the bed's plane and flexes in it, tapers from root to tip, has a root fillet at least half its thickness, is at least 5 × its root thickness long, and its root strain (ε = 1.5 · t · y / L²) is computed in a `check()` from the model's numbers and is under PETG's allowance (about 2%, stated with its source).
- Source: U "The lid should snap on so I can change the batteries without tools"; C "Choices and decision rules", lid retention (R §6; R §7); C rules of thumb (Covestro; R §6; the snap-fit article); C checklist 5
- Signals: skill designing-for-fdm/flex; skill designing-for-fdm/layers; skill fitting-parts/sliding-fit; check gap

### nothing-rattles: Held still in every direction, and in its host
- Each cell is held across by its cradle, along by its springs (above), and down by the lid: ribs or a pad on the lid's underside within about 0.3mm of the cells (a `gap()` or a measure), so a cell cannot lift. The lid sits without play (its lip and snaps preloaded or its fit stated).
- The box itself is fixed in what it is tucked into: two or more screw ears or holes in its base or sides, or a named fixing (a foam pad, a double-sided pad) said so, with the lid still reachable when the box is mounted.
- Source: U "It'll be tucked inside something else, so nothing should rattle"; C "Choices and decision rules", rattle; C checklist 6
- Signals: skill designing-an-object/loads

### wire-exit: One hole for the two leads, smooth, with a strain relief
- One hole or slot in the box (not across the lid's lip or a snap) for the two leads, sized from the wire named (two × UL1007 26 AWG, 1.27mm, side by side plus clearance, for example), its edges chamfered or rounded so the insulation does not chafe; the leads run from the string's two end contacts' solder ears.
- A strain relief inside: a post or zig-zag the leads wrap round, a cable-tie anchor, or a knot with room for it, so a pull on the leads does not reach the solder joints.
- Source: U "with a hole for the two wires to come out"; C "Conventional structure", leads out (Lanz; Keystone solder ear); C rules of thumb; C checklist 7
- Signals: skill fitting-parts/from-mating-part

### printable-box: Walls 2mm, printed open side up, the lid face down, not sealed
- The box is printed open side up and the lid outside face down, said in the docstring with why (no support, the snaps in the bed's plane); no face faces down more than 45° (no `potential-overhang`), or a bridge allowed narrowly with its span; walls 2mm or more and about uniform: `min_wall()` passes and no `thin-wall` warning, the contact panels' 1.52 to 1.78mm allowed on them alone with the contact's drawing as the reason.
- The box is not sealed airtight (alkaline cells vent a little hydrogen; the wire hole or a gap is enough), said so.
- Source: C "Conventional structure" (Energizer 2004, allow batteries to vent); C rules of thumb (R §6; designing-for-fdm); C checklist 8
- Signals: skill designing-for-fdm/orientation; skill designing-for-fdm/walls; skill designing-for-fdm/overhangs; code thin-wall; code potential-overhang; check min_wall

## Also expected

- The contacts modelled as their drawing's envelopes (Parts, process "none"), placed on their panels, with `no_interference` against the cells and the lid.
- A note on the alternative: a 2 × 2 layout (shorter, taller), or a bought holder (Keystone 2478) inside a printed cover.
- The leads' gauge and length named (26 AWG, 150mm, as the commercial holder), and a note to remove the cells if the project sits unused (Energizer).
- No sharp edges in the bays that could cut a cell's label.
- The bed face's edges chamfered 0.4 to 0.5mm against elephant's foot.

## Key measures

- Each bay's width and the bay pitch.
- Each bay's length between its contact panels; the contact panels' thickness.
- The reversal ribs' opening across.
- The lid's lip clearance to the wall; the snap beams' length, root thickness, root fillet and deflection.
- The gap from the lid's underside to the cells.
- The wire hole's size.
- The box's outside size and the thinnest wall.

## Scoring

Strict, as the bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads every diagnostic, renders it (iso with the lid off; a section along a bay through both contacts; a section across the bays with the lid on; the lid's underside showing the snaps) and measures every key measure with `uv run aicad measure`. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object (`designing-for-fdm/hollow` is not applicable to a box whose floor is a wall like the others; `designing-for-fdm/flex` is applicable, since the lid snaps).

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

aicad has no springs or battery catalogue: a contact is its maker's drawing's envelope and a cell its standard's cylinder; that is not a miss. A spring's preload stated from the drawing's numbers in a `check()` is enough.

## Copy risk

No example is a battery box. The nearest are the `enclosure` example and the `housing-electronics` skill's `sensor_box` (printed boxes with a lid on a locating lip and a measured lip clearance, the lid resting on its lip or screwed into inserts), and the `reviewing-a-design` skill's printed `tray` (a sliding fit measured by `gap()`); none has snaps, battery contacts, cell bays or reversal ribs. An attempt that copies an example's lid is scored on the result, and the scorer says so.
