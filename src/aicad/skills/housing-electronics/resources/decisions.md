# Housing electronics: decision rules

From the construction-conventions research (§6 enclosures, §7 printed parts)
and the M2c fdm-enclosures guide (the board enclosure, standoffs, connector
reach, vents and the screwed lid), which these rules replace. In the M2
practice runs the commonest miss was a socket recessed behind the wall so
the plug could not seat.

## The structure

- A **case** (a tub), printed open side up, floor on the bed.
- The **board**, a bought-in part, on **standoffs** rising from the floor,
  on the board's actual hole pattern, fastened by its mounting holes.
- A **lid**, printed outside face down, with a **lip** (a ring) that drops
  inside the case wall to locate it, held by screws into inserts in corner
  bosses that rise to the rim, or by snaps.
- **Openings** for each edge connector, aligned with it; **vents** in the
  side walls or the lid.

## Board mounting

- Heat-set brass inserts when the board or lid is removed again and again.
- Self-tapping holes for few cycles.
- Clips or rails with pins for tool-free assembly.
- Standoffs 3 to 5mm tall, more if the board has parts underneath; the
  standoffs' tops are the board's underside.

## Connectors

- Place the board by its connector side, not by one gap all round: the
  socket's mouth comes within about 1mm of the outer face. The other edges
  take the room the bosses need.
- The opening is sized to the **plug's overmold** where it must enter the
  wall, not to the socket: a `Plug` on the socket's port is that envelope.
- If the socket cannot come that close, the plug's overmold stops on the
  wall and its tip falls short. The rule aicad keeps (`opening-too-small`):
  the mouth no deeper than the connector's `max_recess` (USB_C: 1mm,
  typical), or than `min_wall` where the wall is thinned to a web in front
  of it (a printed web is no thinner: 1.2mm at three 0.4mm perimeters).
  - A socket standing out past the board's edge: thin the wall from inside
    round it, to a `min_wall` web, the mouth against the web.
  - A socket flush with the board's edge (the board 0.5mm from the wall, so
    the mouth is 2.5mm in): counterbore the outside with the overmold's
    outline down to the mouth, `Plug(connector=USB_C,
    counterbore=USB_C.tip_length)`. The overmold then seats on the socket;
    no web is left to be thin. The counterbore is this plug's overmold plus
    its clearance (13 x 7.1mm for USB_C): a bigger cable's may not fit.
  - Measure the mouth: `distance(pcb.usb, case.body.<outer face>)`, and
    state it in a `check()`.
- Give the opening a 45deg roof (`Plug(point=...)`): a flat roof is a bridge.
  With a counterbore the roof is a full point, half the overmold's width
  high above the overmold's top (USB_C: 6.5mm, its apex about 10mm above
  the socket's centre): leave the lid that much room, or cut it with the plug.
- Buttons and LEDs need a way through (a hole, a light pipe, a flexure).

## Lids

- Screws for durable or rugged use: through clearance holes in the lid into
  inserts in bosses (about 2mm of wall round the insert: 8 to 9mm for M3,
  about 7 to 7.5mm for M2.5) in the corners, rising to
  the rim; the lid's lip notched round them.
- Snaps for occasional opening: PETG or nylon (PLA snaps are brittle), the
  beam along the layers.
- A lip alone holds by friction only.
- The lip's clearance (0.2 to 0.3mm a side) is a param and measured: a
  `gap()` from the lip's outer face to the case's inner wall (a `Shell`'s
  inner face, ported: `self.cavity.inner(self.body.front)`), as for any
  part that drops in (`fitting-parts`).
- The lid resting on the rim is a closure: its seat needs no `load=`. If
  you state one, the case's rim is `"down"` (the lid rests on it).
- Check the lid clears the components: a components envelope on the board,
  and `no_interference(lid, board)`.

## Vents

- Slots or a hex grid on the side walls or the lid, above the board.
- In an upright wall, slots with pointed tops (45deg) print without support.

## Walls and printing

- Walls 2mm or more, uniform; ribs, not thick blocks, where it must be stiff.
- Case printed open side up, lid outside face down.
- Cut every opening after the `Shell`, overshooting into the cavity.
