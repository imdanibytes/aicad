# Fitting parts: decision rules

From the construction-conventions research (cross-cutting finding 4, §6
enclosures, §7 printed parts, §10 bearing housings) and the fdm-enclosures
design guide's fasteners and inserts (docs/sources/design-guides/), which these rules replace.

## Screws and bolts

- **Through a part**: a clearance hole, `Holes(hole.clearance(M3))`: ISO
  273's normal series (`"close"` and `"loose"` too), plus the project's
  `[fits] hole` (0.2mm) on a printed part, because printed holes come out
  undersize (a 3mm hole prints about 2.8mm); a drilled part's is nominal.
- **Into plastic, few times**: a pilot the screw makes its thread in:
  `hole.pilot(M3, kind="forming")` (a thread-forming screw for plastic,
  0.8·d) or `kind="machine"` (a machine screw, the tap drill + 0.1mm), in a
  boss whose `pilot wall` check passes (0.5·d of wall).
- **Into plastic, many times** (a lid, a board that is serviced): a heat-set
  brass insert in a boss, `hole.insert(M3_HEATSET)`: the hole, 1mm deeper
  than the insert for the displaced plastic, printed 0.2mm over, its
  `insert wall` checked. Leave at least a wall's thickness of floor under
  it.
- **Countersunk heads**: `hole.clearance(M3_FLAT, seat="countersink")`: the
  head's own cone (ISO 10642's 90deg, never the US 82deg), 0.2mm below
  flush, the material under it checked.
- **A recessed head**: `hole.clearance(M3, seat="counterbore")`: DIN
  974-1's diameter, the head height + 0.2mm deep. The part must keep the
  profile's `min_wall` under it (the `under seat` check): a 2mm lid cannot
  recess a 3mm head; use a flat head, or thicken the part locally.
- **A screw's length**: `screw_fits(M3_FLAT, 8*mm, through=self.lid.screws,
  into=self.case.inserts)` in the assembly's `checks()`: coaxial, engaged
  enough, not bottoming out; a failure names the stock length that fits.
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
  it will use and says whose `[fits]` they include. The hole vocabulary
  reads `[fits] hole` instead (0.2mm, printed holes only); a drilled part's
  spec holes are nominal whatever `[fits]` says.

## Shafts and panel parts

- **A shaft in a bore**: `hole.bore(shaft, fit=)`, the shaft a catalog
  `Shaft` (`D_SHAFT_6`, its flat making a D-bore), a bearing's OD or a
  diameter. Printed, the bore is over the shaft, never under it: press
  +0.1mm, snug +0.25mm, slide +0.4mm (QIDI), the D's flat too, so
  `no_interference` against the modelled shaft holds. Machined, the
  shaft's nominal and its ISO 286 class (H7 for snug and slide).
- **A panel-mount part** (a jack, a switch, a connector):
  `hole.panel(PANEL_M8)`, the maker's hole and anti-rotation flat; its
  `panel` check keeps the wall within the part's panel thickness range.

## Bearings

- A printed seat is `hole.bore(bearing, fit="press")`, as deep as the
  bearing is wide: `hole.bore(BEARING_608, fit="press")` models 22.1mm,
  0.1mm over the outer ring, never under it, so `no_interference` holds
  (the slicer's undersize makes the press). `fit(bearing, "press")` is the
  old helper with an explicit allowance (`[fits] press`, -0.1mm: 21.9mm):
  for a machined seat, or a seat drawn in a section, its modelled
  interference declared with `no_interference(a, b, allow=)` (the skill's
  bearing block). A machined seat for a pressed outer ring is N7/M7-type (about 0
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

## LM8UU retention

- A linear bearing pressed into a plain pocket walks out as the carriage
  runs. Press it against a lip: `hole.bore(LM8UU, fit="press", shoulder=True)`
  leaves the seat as deep as the bearing is long and a lip (11.5mm across,
  midway between the rod and the outside, typical; + [fits] hole on FDM)
  through the rest; its `under seat` check holds the lip's thickness.
- Two from either end of one block, each 28mm deep (the 24mm seat and the
  4mm lip), share one lip; the lower pocket's lip overhangs the bearing's
  end by a 1.7mm ring, allowed on that feature only:

      self.upper = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 28 * mm).through(self.body.top)
      self.lower = Holes(hole.bore(LM8UU, fit="press", shoulder=True), 28 * mm).through(self.body.bottom)
      self.allow("potential-overhang", on=self.lower, reason="the lip under the lower pocket: a 1.7mm ring")

- The other way: a retaining ring in the bearing's groove (the
  `LinearBearing`'s `groove_a`/`groove_b` ports; 17.5mm apart on an LM8UU,
  MYT). `building-mechanisms` has the rest of the carriage.

## A shaft's axial stack

- Two 608s on one shaft, a spacer between them, are a `Stack` along the
  shaft, its widths from the bearings themselves (`from aicad.kits.mech import
  B608`):

      STACK = Stack(lower=B608.width, spacer=4 * mm, upper=B608.width)
      self.spacer = Cylinder(self.spacer_r, self.STACK["spacer"][1] - self.STACK["spacer"][0])

- The spacer bears on the inner rings only: wider than `B608.shaft_shoulder`
  (10.0mm, NSK's minimum shaft shoulder) and narrower than
  `B608.shaft_shoulder_max` (12.2mm, NTN), so it never rubs the shields or
  the outer ring: 11mm across (`spacer_r = 5.5 * mm`), a `check()` of the
  spacer's own diameter (`2 * self.spacer.r * mm`) against the two. A housing's lip
  stops the outer ring: at most `B608.housing_shoulder` (20.0mm, NSK's
  open 608) across, as `hole.bore(B608, fit="press", shoulder=True)`
  leaves it (+ [fits] hole on FDM); a shielded 608ZZ's is 19.0mm (NSK), so
  give it: `shoulder=19 * mm` (only the 688ZZ takes its shielded lip
  itself).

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
