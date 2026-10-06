# Fitting parts: decision rules

From the construction-conventions research (cross-cutting finding 4, §6
enclosures, §7 printed parts, §10 bearing housings) and the M2c
fdm-enclosures guide's fasteners and inserts, which these rules replace.

## Screws and bolts

- **Through a part**: a clearance hole, `clearance(M3)`: ISO 273's normal
  series plus the project's `[fits] clearance` allowance, because printed
  holes come out undersize (a 3mm hole prints about 2.8mm).
- **Into plastic, few times**: a self-tapping hole about 0.25mm under the
  screw, in a boss whose wall is at least the hole's diameter.
- **Into plastic, many times** (a lid, a board that is serviced): a heat-set
  brass insert in a boss. `insert_hole(M3_HEATSET)` gives the melt-in hole
  and the insert's length; drill 1mm deeper for the displaced plastic, and
  leave at least a wall's thickness of floor under it.
- **Countersunk heads**: `Chamfer(d, edges_between=(face, holes.wall))`.
- **A recessed head** (a counterbore): two `Holes` on one face, the head's
  first (`head_d` plus about 0.4mm, `head_h` plus about 0.2mm deep, typical)
  then the clearance hole through, at the same `at=`. The plate must be at
  least the head's height plus about 1mm there: a 2mm lid cannot recess a
  2.5mm head, so leave it proud (and say so), use a low head, or thicken
  the plate locally. `Holes(counterbore=...)` as one option comes with the
  hole vocabulary (M6a).
- **Into wood**: the catalog's wood screws, #6 to #12 (`WOOD_8`, a #8
  countersunk; `WOOD_8_PAN`, its pan head: `aicad catalog wood screw`),
  give `clearance()` the shank hole through the part; the `wood_screws`
  card gives the pilot into the wood, the countersink and the length, and
  checks them (`self.follows(wood_screws.screw(8, 1.25 * inch), ...)`). A
  screw it lacks is your own `WoodScrew(...)` with the maker's numbers
  (its `clearances` required), which `wood_screws.screw(yours, length)` takes.
- **Under the project's `[fits]`**: `clearance()` adds the project's
  `[fits] clearance` allowance to every drilled hole, 0.3mm by default (set
  for a printer). A woodwork or machined project, where nothing prints
  undersize, sets `[fits] clearance = "0mm"` (or its own value), and
  `clearance(M5)` is then ISO 273's 5.5mm. An sls project with
  `clearance = "0.2mm"` drills M5 at 5.7mm, not the 5.8mm of aicad's defaults;
  `aicad catalog M5` run in the project (or with `--root`) prints the sizes
  it will use and says whose `[fits]` they include.

## Bearings

- The seat is `fit(bearing, "press")`, as deep as the bearing is wide. A
  printed seat is about 0.1mm under the outer ring (calibrate `[fits]
  press`). A machined seat for a pressed outer ring is N7/M7-type (about 0
  to −28µm at 22mm), with the project's `[fits] press` at about −0.015mm
  (`machining-parts`), not H7: against a 608's outer ring (0 to −9µm) an H7
  bore slides or barely touches, so it suits only a seat the ring slides
  into, held by a shoulder and a cover.
- A **shoulder** on one side stops the outer ring: its diameter is smaller
  than the outer ring's outside and larger than the inner ring's outside,
  so the turning inner ring clears it. To get the bearing out again, cut
  two removal notches through the shoulder, opposite each other, where it
  covers the outer ring: a drift through them pushes the outer ring
  (pushing the inner ring loads the balls and ruins the bearing).
- The seat's **inside corner** is smaller than the bearing's edge chamfer
  (a 608's is about 0.3mm): a bigger round holds the bearing off the
  shoulder. Leave it sharp, or cut a small relief.
- Of two bearings on one shaft, one is located both ways and the other
  floats (thermal growth).
- A pillow block's bolt holes are slots running across the shaft axis (a slot lets the part move along its length), for alignment.

## Plugs and connectors

- The opening is sized from the **plug's overmold**, not the socket: USB-C
  overmolds are about 11 to 13 x 6 to 8mm.
- The socket's face sits flush with, or just short of (about 1mm), the
  outside: otherwise the overmold stops on the wall and the plug cannot
  seat. If it cannot come that close, thin the wall locally to a `min_wall`
  web, or counterbore the outside down to the mouth with the plug,
  `Plug(connector=USB_C, counterbore=USB_C.tip_length)`
  (`housing-electronics`).
- In aicad a `Plug` is that envelope: jointed to the socket's port and cut
  from the case, it makes the opening, and `opening-too-small` warns when
  it cannot come out.

## Sliding, dropping in, snapping

- A lid's lip: 0.2 to 0.3mm clear of the wall each side.
- A board in its case: 0.5mm round it.
- A sliding lid in wood: 0.1 to 0.25mm a face (`making-joints`).
- A snap beam lies in the bed's plane, flexes along the layers, tapers from
  root to tip, has a root fillet; PETG or nylon, not PLA.
- State each clearance as a param **and measure it**: a face port on the
  part's lip or edge and one on the wall it clears, a `gap()` between them
  with the range, and `no_interference` between the two parts. A lid's lip
  in a printed case:

      # in the case: the inner wall the lip clears (a Shell's inner face, ported)
      self.port("inner_back", self.cavity.inner(self.body.back))
      # in the lid: the lip's outer face that lands against that wall
      self.port("lip_back", self.lip.back)
      # in the assembly's checks()
      yield gap(self.lid.lip_back, self.case.inner_back, at_least=0.2 * mm, at_most=0.3 * mm)
      yield no_interference(self.lid, self.case)

  A joint that seats a lid turns it over: port the lip face that lands
  against the wall, and read the gap's measured value (0.3mm, not the
  case's width) to be sure. A `check()` only for what aicad cannot measure.
