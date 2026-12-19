# Housing electronics: decision rules

From the construction-conventions research (§6 enclosures, §7 printed parts)
and the fdm-enclosures design guide (docs/sources/design-guides/fdm-enclosures.md: the board enclosure, standoffs, connector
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
- A pilot the screw forms its thread in (`hole.pilot(M3, kind="forming")`) for few cycles.
- Clips or rails with pins for tool-free assembly.
- Standoffs 3 to 5mm tall, more if the board has parts underneath; the
  standoffs' tops are the board's underside.
- **The board's own mounting holes** are the board maker's: take their
  diameter and positions from its drawing or datasheet (a Raspberry Pi's are
  2.7mm on a 58 x 49mm rectangle, a typical M2.5 board), as a named
  constant with its source in the docstring, not a guess. The case's holes
  are sized from the screw that passes through them: `hole.clearance(M2_5)`,
  `hole.insert(M2_5_HEATSET)` (`fitting-parts`, `aicad help holes`).

## A board above a part that fills the footprint: hang it from the lid

- When something under the board fills the case's floor (a motor, a
  battery, a second board), standoffs from the floor cannot reach it.
  Put the standoffs on the lid as posts, print the lid lid-down (its
  outer face on the bed, `print_direction = (0, 0, -1)`), and screw the
  board up into them: the posts grow straight up from the bed, no
  overhang, and the board comes out with the lid (found by an agent
  designing a case so, docs/sources/research_notes/Design
  know-how for printed mechanisms/l1-probe-after_report.md).

      self.top = Box(60 * mm, 40 * mm, 2 * mm)
      self.posts = Box(6 * mm, 6 * mm, 8 * mm).on(self.top.bottom).at_each(
          [xyz(x=x * mm, y=y * mm) for x in (-20, 20) for y in (-12, 12)])

- The posts take the board's screws as any standoff does
  (`hole.insert(M2_5_HEATSET)` or a forming pilot); the board's clearance
  below the posts' ends is a `gap()` to what fills the footprint.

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
    state it in a `check()`. With a counterbore down to the mouth that
    distance holds by construction: the reach itself is checked by the
    `opening-too-small` lint (the plug swept out along its approach, and the
    mouth against `max_recess`), so no warning is the evidence; a `check()`
    then records the counterbore's depth against the tip's length.
- Give the opening a 45deg roof (`Plug(point=...)`): a flat roof is a bridge.
  `point` is capped at half the narrower box's width, the tip's plus its
  clearance: `Plug(connector=USB_C, point=USB_C.tip_w/2 + 0.3*mm,
  counterbore=USB_C.tip_length)` is the full point with a counterbore. Its
  params read back in a `check()` (`self.plug.counterbore`).
  With a counterbore the roof is a full point, half the overmold's width
  high above the overmold's top (USB_C: 6.5mm, its apex about 10mm above
  the socket's centre): leave the lid that much room, or cut it with the plug.
- Buttons and LEDs need a way through (a hole, a light pipe, a flexure).

## Lids

- Screws for durable or rugged use: through clearance holes in the lid into
  inserts in bosses (at least the insert's min_wall round its hole (M3: 1.6mm), so an 8mm boss round an M3's 4.2mm printed hole (1.9mm), about 7mm round an M2.5's: `hole.insert` checks it) in the corners, rising to
  the rim; the lid's lip notched round them.
- **Bosses when a socket sits at a short edge** (the board 0.5mm from that
  wall for its connector's reach): there is no room for corner bosses
  beyond that end, so put the bosses beside the board's long edges (the
  case wider by a boss's diameter less what it may overlap the board's
  keep-out, plus a gap of about 0.5mm, typical), or screw through the board's
  own holes into its standoffs and keep the corner bosses at the far end
  only. Check the bosses clear the board: `no_interference(board, case)`.
- **One list of screw positions** for the lid's holes and the bosses'
  inserts: compute the points once (`self.SCREWS = [(x, y), ...]` from the
  case's size and the boss's inset) and use it for both `Holes(at=...)`, so
  they cannot drift apart; joint the lid by one pattern and check the other
  lines up: `screw_fits(M3_FLAT, 8*mm, through=self.lid.screws,
  into=self.case.lid_inserts)` fails unless each pair is coaxial within
  0.2mm, and checks the screw's length too. A joint between two hole
  patterns that holds them coaxial comes with `fasten()` (M7a).
- **Screw heads on a thin lid**: a 2mm lid cannot recess an M2.5 cap head
  (about 4.5mm wide, 2.5mm tall): leave it proud (say so), use a flat head
  countersunk, `hole.clearance(M3_FLAT, seat="countersink")` (a 3.2mm lid
  keeps 1.34mm under an M3's seat), or thicken the lid locally and
  counterbore it, `hole.clearance(M3, seat="counterbore")`. Either seat's
  `under seat` check fails when less than `min_wall` is left
  (`fitting-parts`).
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
