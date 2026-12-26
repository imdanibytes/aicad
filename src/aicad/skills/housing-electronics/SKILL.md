---
name: housing-electronics
description: Use when a printed case, box or enclosure holds a circuit board, such as a sensor box, a controller case or a project box with a USB socket: the board on standoffs, its connectors reaching the outside, vents, and a lid that locates and screws down.
---

# Housing electronics

A board enclosure is a case (a tub printed open side up), a lid, and the
board, a bought-in part on standoffs rising from the case's floor. Each
connector at the board's edge reaches the outside through an opening sized
to the plug, the case has vents, and the lid locates on a lip and is held by
screws into inserts, or snaps. Everything is sized from the board.

## Check

- [ ] board-part: The board is its own Part, process "none", material "fr4", jointed to the case by its hole pattern (joint(case.board, pcb.mount, turn=...)).
- [ ] standoffs: Standoffs stand on the board's hole pattern, 3 to 5mm tall or more where parts hang underneath, with heat-set inserts or pilots (hole.insert, hole.pilot), blind; the board's weight is stated where it sits on them: its underside `load="up"` or the standoff tops `load="down"` (the hole pattern takes no load=; no load-unstated warning).
- [ ] connectors-declared: Each edge connector is a port on the board with its Connector as hardware (a Datum.frame at the socket's mouth), with a Plug jointed on it.
- [ ] connector-flush: Each socket's mouth is within about 1mm of the outer face (a web thinned to min_wall counts), measured with aicad measure FILE "distance(pcb.usb, case.body.<face>)" and checked by a gap() between the socket's face and the case's outer face; or the Plug counterbores the outside down to the mouth (counterbore=USB_C.tip_length). No opening-too-small warning.
- [ ] board-clearance: The board keeps 0.5mm or more from the inner walls (a check() or gap()), and no_interference(board, case) passes.
- [ ] lid: The lid has a locating lip, its clearance a param (0.2 to 0.3mm a side) measured by a gap() from the lip's outer face to the case's inner wall (a face port on each), and is held by screws into inserts in bosses with at least the insert's min_wall round its hole (M3: 1.6mm), so an 8mm boss round an M3's 4.2mm printed hole (1.9mm), about 7mm round an M2.5's (hole.insert checks it), or by snaps; a components envelope on the board and no_interference(lid, board) show it clears them, and no_interference(lid, plug) that it clears the plug's envelope.
- [ ] vents: The case has vents: pointed slots or a grid, about 2mm slots on 2mm webs (typical), clear of the board.
- [ ] walls: Walls are 2mm or more and uniform: min_wall() passes, and no thin-wall warning.

## Decide first

| choice | rule |
|---|---|
| board mounting | heat-set inserts when the board or lid comes off often; pilot holes (`hole.pilot`) for a few times; clips or rails for tool-free |
| lid retention | screws into inserts in corner bosses for a durable box; snaps (PETG or nylon, along the layers) for occasional opening; a lip alone holds by friction only |
| where the board goes | placed by its connector side, 0.5mm from that inner wall; the other sides take the room bosses need |
| a socket within about 1mm of the outside | nothing more: the `Plug` cuts the opening |
| a socket standing out past the board's edge into the wall | thin the wall from inside round it to a web of `min_wall` (1.2mm), the mouth at the web |
| a socket flush with the board's edge (its mouth 2.5mm in: a 0.5mm gap and a 2mm wall) | counterbore the outside with the overmold's outline, down to the mouth: `Plug(connector=USB_C, counterbore=USB_C.tip_length)` |
| vents | slots or a hex grid on the side walls or lid, pointed tops, above the board |
| print orientation | case open side up; lid outside face down; snaps flex along the layers |

Numbers in `resources/numbers.md`; more rules in `resources/decisions.md`.

## Steps

1. **The board** as its own `Part` (`process = "none"`, `material = "fr4"`,
   defined in `project.toml`): its outline, its own holes
   (`hole.clearance(M3, "close")`: drilled, so the bare ISO 273 size), the
   sockets and a components envelope as boxes.
   Ports: `self.port("mount", self.holes, face=self.board.bottom,
   hardware=M3)`; its weight on the standoffs, `self.port("underside",
   self.board.bottom, load="up")` (the standoffs push up on it; or
   `load="down"` on the case's standoff tops); each socket's mouth as
   `Datum.frame(at=..., normal=...)`, n out of the socket,
   `self.port("usb", self.mouth, hardware=USB_C)`.
2. **The case**: a `Box`, `Shell(self.body.top, wall)`, then standoffs as one
   `Cylinder(...).on(floor).at_each(...)` on the board's pattern, inserts
   with `hole.insert(M3_HEATSET)` (blind, 1mm deeper, their walls checked),
   corner bosses up to the rim for the lid, its screws `hole.clearance(M3)`
   (a flat head flush: `hole.clearance(M3_FLAT, seat="countersink")` in a
   3.2mm lid, examples/enclosure) and their length checked with
   `screw_fits(M3, 8*mm, through=self.lid.screws, into=self.case.lid_inserts)`.
   Shell first, then every other cut.
3. **Place the board by its connector**: the case's size from the board, its
   socket side 0.5mm from the wall; joint it by its hole pattern with a
   `turn` (a rectangle fits two ways: say which). The pattern locates the
   board but states no load: the `underside` port does, and without a load
   where the board touches its standoffs the lint `load-unstated` fires.
   Stack the heights once, a level per thing in the case: `self.levels = Stack(floor=wall, standoff=7*mm, pcb=pcb.thickness + pcb.parts_h, lid_room=4.4*mm)` in `build()` (on `self`, so `checks()` reads it); the case is `self.levels.height` tall and the socket's centre `self.levels.bottom("pcb") + self.pcb.thickness + USB_C.socket_h / 2` (a socket standing on the board's top).
   `yield self.levels.check("pcb", self.pcb)` holds the board on its level: a level is all the child spans, so the board's holds its components too; a part shorter than its level (buttons beside a taller OLED) is `check(..., within=True)`. Place an opening by where it is in the case, `.on(inner, offset=xyz(x=0*mm, z=socket_at))`, not by converting to the face's (u, v) (`aicad help layout`).
4. **The opening**: `self.plug = Plug(connector=USB_C, point=...)`,
   `joint(self.pcb.usb, self.plug.tip)`, `self.usb = Cut(self.case,
   by=self.plug)`. Bring the mouth within about 1mm of the outside:
   - a socket standing out past the board's edge reaches a web, the wall
     thinned from inside round it (an `Extrude` cut on the shell's inner
     face, pointed). Measure the mouth, `aicad measure FILE
     "distance(box.pcb.usb, box.case.body.back)"`, and check it with face
     ports on the socket's mouth and the case's outer face:
     `gap(self.pcb.socket_face, self.case.outside, at_most=1.2*mm)`;
   - a socket flush with the board's edge (2.5mm in) takes `Plug(...,
     counterbore=USB_C.tip_length)`: it counterbores the outside down to
     the mouth with the overmold's outline, so the overmold seats on the
     socket and no thin web is left.
   - **Leave room for the roof.** With `point > 0` the counterbore's roof
     is a full 45deg point: it rises half the overmold's width above the
     overmold's top (USB_C: 13mm wide with clearance, so 6.5mm; its apex
     about 10mm above the socket's centre). Keep the lid and its lip above
     it (`no_interference(self.lid, self.plug)`), or cut the lid with the
     plug too.
5. **Vents** as one pointed `Sketch.path` cut at `grid(...)` from the outside,
   overshooting into the cavity by 1mm.
6. **The lid**: a plate, a lip ring 0.2 to 0.3mm inside the wall (a `gap`
   param), notched round the bosses, clearance holes over the bosses'
   inserts; seat it on a `Datum.offset` (the notches split its face);
   `joint(self.case.rim, self.lid.seat)`. The seat is a closure: jointed by a
   face or datum it needs no `load=`. A lid jointed by its screws' hole
   pattern instead is carried on it, so state where it rests: the face
   that sits on the bosses or rim, `load=` pointing into it in the lid's own
   axes (else `load-unstated`). Port the lip's outer face and the wall it clears, and measure
   the clearance:
   `self.port("inside_front", self.cavity.inner(self.body.front))` in the
   case, `self.port("lip_front", self.lip.front)` in the lid, and
   `gap(self.lid.lip_front, self.case.inside_front, at_least=0.2*mm,
   at_most=0.3*mm)`. The joint turns the lid over (about y here: its y
   faces keep their sides, its x faces swap), so read the measured value:
   0.3mm, not the case's width.
7. **Check**: `min_wall()`, `no_interference` between board, case and lid
   and between the lid and the plug (its envelope), the lip's `gap()`, a
   `check()` for the board's clearance and the inserts' blind floor. Render a
   section through the socket: `aicad render FILE --section yz:0`.

## Sounds like

| the user says | they mean |
|---|---|
| "the cable won't plug in all the way" | the socket flush with the outside, the opening sized to the plug |
| "the board rattles", "the board won't drop in" | standoffs on its pattern, 0.5mm round it |
| "it gets warm" | vents |

More in `resources/sounds-like.md`.

## What aicad does not check

Heat, buttons and LEDs reached through the case and cable strain relief are not modelled: state them
in the docstring or a `check()`. A lid's snaps are solved by `overload.push` (aicad help overload). The `Plug`'s numbers are typical; a
datasheet's go in a `Connector(...)`. A box that holds a supply, drivers or a controller: the power
parts, `power=` on their ports and `electrics_ok(self)` (aicad help electrics); each core on its pins, `wiring_ok(self)` (aicad help wiring).

## Resources

- `resources/decisions.md`: mounting, lids, connectors, vents, printing.
- `resources/numbers.md`: walls, standoffs, bosses, clearances, vents, with sources.
- `resources/sounds-like.md`: a user's words, and the convention they mean.
- `example/`: a sensor box for a 50 x 25mm board, a USB-C socket on a long side.
