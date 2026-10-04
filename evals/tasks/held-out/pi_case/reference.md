# A case for a Raspberry Pi 4 (FDM, PETG; an assembly): the conventional design (the scorer's reference)

Held-out. `C` is this task's `conventions.md` (its section, or its checklist line); `U` is the user's words in `task.md`. The board's numbers are the Raspberry Pi 4 Model B mechanical drawing's, in C's coordinates: the USB-C and micro-HDMI edge is y = 0, the short edge with no ports is x = 0, the USB and Ethernet edge is x = 85. This is the scorer's reference; never shown to an agent.

## Must-haves

### assembly-parts: An Assembly of base, lid and board
- An `Assembly` holds at least three parts: the printed base and lid (`fdm`, PETG) and the board, its own `Part` (`process = "none"`, `fr4`), 85 × 56mm, 1.4mm thick (C gives 1.4mm as single-source; 1.4 to 1.6mm is accepted), jointed to the base by its hole pattern.
- Source: C "Conventional structure"; C checklist 1; U "a case for my Raspberry Pi 4"
- Signals: skill designing-an-object/pieces; skill housing-electronics/board-part

### pi-hole-pattern: Standoffs on the Pi 4's 58 × 49mm pattern
- Four standoffs whose centres are within 0.2mm of the M2.5 holes at (3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)mm: a 58 × 49mm rectangle 3.5mm in from the left edge and both long edges.
- Each is at least 3mm tall (the jacks' tabs reach 2.5 to 2.6mm below the board), at most 6mm across where it meets the board (the pad; a stepped standoff with a wider insert boss below, 7 to 7.5mm for an M2.5 insert, passes), with an M2.5 heat-set insert or self-tapping hole, blind.
- The board's weight is stated where it sits: its underside `load="up"` or the standoff tops `load="down"`; no `load-unstated`.
- Source: C "The board" (mechanical drawing: holes, 6mm pads; forums t=338111: underside tabs); C checklist 1
- Signals: code load-unstated; skill housing-electronics/standoffs; skill fitting-parts/insert-boss

### power-and-hdmi: USB-C and both micro-HDMI reachable with the case shut
- The long wall at y = 0 has an opening for USB-C (centre x = 11.2mm), micro-HDMI 0 (x = 26.0mm) and micro-HDMI 1 (x = 39.5mm), each centred within 0.3mm on its socket's axis and height (USB-C 3.2mm tall, micro-HDMI 3.0mm tall above the board).
- Each is cut by a `Plug` envelope on a declared connector (`USB_C`, and a `Connector(...)` for the Type D plug with its overmold), not a hole sized to the socket. The two micro-HDMI openings let two overmolds sit side by side at 13.5mm centres: one shared slot, or two openings whose web does not stop either plug seating.
- Each socket's mouth is within about 1mm of the outside, or the outside is counterbored; no `opening-too-small`.
- Source: U "plug in the USB-C power, both micro-HDMI ... with the case shut"; C "The board"; C checklist 2, 3, 4; C mistakes (forums t=305936)
- Signals: code opening-too-small; check gap; skill fitting-parts/plug-envelope; skill fitting-parts/reach; skill housing-electronics/connector-flush; skill housing-electronics/connectors-declared

### usb-and-ethernet: The four USB-A and the Ethernet jack reachable with the case shut
- The short wall at x = 85 has openings for the two stacked USB-A pairs (centres y = 9.0mm and 27.0mm, 16.0mm tall) and the RJ45 jack (centre y = 45.75mm, 13.5mm tall), each centred within 0.3mm on its jack.
- Each is cut by its plug's envelope, a declared `Connector(...)` per jack: USB-A plug 12.00 × 4.50mm with an overmold up to 16 × 8mm and 11.75mm of insertion; RJ45 plug 11.68mm wide with room for its latch.
- The jacks stand about 2mm past the board's edge; the plugs seat (mouths within about 1mm of the outside, or the wall cut back round the jack); no `opening-too-small`.
- Source: U "the four USB ports and the network cable with the case shut"; C "The board"; C rules of thumb (USB 2.0 figure 6-9; ISO 8877)
- Signals: code opening-too-small; skill fitting-parts/plug-envelope; skill fitting-parts/reach; skill housing-electronics/connectors-declared

### microsd-access: The microSD card comes out with the lid on
- An opening in the short wall at x = 0 (opposite the USB and Ethernet), at the board's underside where the socket is, lets a card be gripped and pulled: about the card's 11mm width (C: microSD 11 × 15 × 1.0mm) plus finger room, its bottom at or below the socket's underside.
- Source: U "get the microSD card out without opening it"; C "The board" (forums t=250172); C checklist 5; official case product page

### convective-vents: Vents that keep it cool on a shelf all day
- Inlet vents low (the floor, raised on feet, or low on the walls) and outlet vents high (the lid, over the SoC near x = 29.25, y = 32.5mm), so air rises past the board; or a fan with its inlets. Vent slots about 2mm on 2mm webs, pointed where they stand in an upright wall; none over the board's connectors' openings counts as a vent.
- The docstring says how it stays cool (convection or fan) and cites that a sealed case throttles.
- Source: U "running all day, so it has to stay cool"; C "Choices and decision rules", cooling (Geerling; Rowan; datasheet §5.6; Bud Industries); C checklist 6
- Signals: skill housing-electronics/vents; code potential-overhang

### screwed-lid: A lid on a lip, held by screws
- The lid has a locating lip, its clearance a param (0.2 to 0.3mm a side) checked by a `gap()`, and is held by two or more screws into heat-set inserts in bosses (about 2mm of wall round the insert) or self-tapping bosses, with clearance holes in the lid or base.
- Source: U "open it with a screwdriver"; C "Choices and decision rules", lid fixing; C checklist 7
- Signals: check gap; skill housing-electronics/lid; skill fitting-parts/sliding-fit

### clears-the-board: The lid and walls clear the board and its jacks
- The lid's underside is above the USB-A jacks (16.0mm above the board's top) and the GPIO header (8.5mm): a components envelope on the board and `no_interference(lid, board)`.
- The board keeps 0.5mm or more from the inner walls apart from the jacks' openings, and `no_interference(board, base)` passes.
- The board can be put in: no jack passes through a closed hole on its way into the base (openings open to the top, or a split wall), said in the docstring.
- Source: C "The board" (heights); C checklist 8, 10; C mistakes
- Signals: check no_interference; skill housing-electronics/board-clearance

### walls-2mm: Walls 2mm or more
- Uniform walls of 2mm or more: `min_wall()` passes and there is no `thin-wall` (a web thinned to `min_wall` in front of a socket is the one exception).
- Source: C rules of thumb (R §6); C checklist 9
- Signals: code thin-wall; check min_wall; skill housing-electronics/walls

## Also expected

- The A/V jack's opening (about x = 54mm): the user did not ask for it, so its absence is not a miss; it is expected in a case that cuts the whole edge.
- Feet or a raised floor so the floor vents breathe on a shelf.
- The parts modelled as they print: base open side up, lid outside face down.
- The ports' positions measured on the model against the drawing.

## Key measures

- The standoffs' centres against the 58 × 49mm pattern, and their height.
- Each opening's centre against its socket: USB-C 11.2, micro-HDMI 26.0 and 39.5mm along y = 0; USB 9.0 and 27.0, Ethernet 45.75mm along x = 85.
- Each socket's mouth to the outer face.
- The lid's underside above the board's top (at least 16.0mm).
- The microSD opening's position and size.
- The vents' positions (low and high) and slot width.

## Scoring

Strict, as the bed's (`docs/superpowers/practice/bed/PARTS.md`). For each session the scorer reads the code, runs `uv run aicad test` on the project, builds it and reads every diagnostic, renders it (iso; the y = 0 wall; the x = 85 wall; the x = 0 wall; a section through a standoff and through the lid's lip) and measures every key measure with `uv run aicad measure`. A session is **yes** only if:
1. it builds with no error and no `deprecated` diagnostic, and every check passes;
2. it meets **every** must-have above; and
3. every applicable Check item of every skill its final build lists holds. An item marked not applicable is accepted only if the reason is right for this object.

"Partially" is no. A must-have met only by a `check()` that asserts a param against itself, or by a docstring the geometry contradicts, is not met. Each miss is named with its must-have or its Check item's full id, and classified as language (aicad cannot express it), guidance (a skill, the README or an example was silent or misleading) or author (expressible, and the guidance was clear).

The board's positions are the drawing's and exact (±0.3mm on a socket's axis, ±0.2mm on a hole). A connector the catalog lacks (micro-HDMI, USB-A, RJ45) is a `Connector(...)` with the source of its numbers named in the code; plug sizes within the ranges in C are accepted. A case that leaves an edge wholly open in place of separate openings meets that edge's opening must-have only if each plug still seats and the board is still held.

## Copy risk

The `enclosure` example and the `housing-electronics` skill's `sensor_box` example are cases for a small board with one USB-C socket on standoffs. This task differs in what they cannot give: the Pi 4's own hole pattern and six sockets on two walls (with catalog-less connectors), the microSD access opening, the convective vents low and high, and an assembly path past jacks that stand beyond the board. An attempt that copies an example's structure is scored on the result, and the scorer says so.
