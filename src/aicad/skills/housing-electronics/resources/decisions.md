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
- If the socket cannot come that close (a thick wall, a board edge set
  back), thin the wall from inside round the socket, or counterbore the
  outside, so the plug seats.
- Give the opening a 45deg roof (`Plug(point=...)`): a flat roof is a bridge.
- Buttons and LEDs need a way through (a hole, a light pipe, a flexure).

## Lids

- Screws for durable or rugged use: through clearance holes in the lid into
  inserts in bosses (8 to 9mm round an M3 insert) in the corners, rising to
  the rim; the lid's lip notched round them.
- Snaps for occasional opening: PETG or nylon (PLA snaps are brittle), the
  beam along the layers.
- A lip alone holds by friction only.
- Check the lid clears the components: a components envelope on the board,
  and `no_interference(lid, board)`.

## Vents

- Slots or a hex grid on the side walls or the lid, above the board.
- In an upright wall, slots with pointed tops (45deg) print without support.

## Walls and printing

- Walls 2mm or more, uniform; ribs, not thick blocks, where it must be stiff.
- Case printed open side up, lid outside face down.
- Cut every opening after the `Shell`, overshooting into the cavity.
