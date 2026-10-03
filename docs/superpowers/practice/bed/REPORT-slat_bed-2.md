# Queen slat bed (slat_bed, attempt 2): furniture (process none), solid oak

*(Saved by the controller: the practice agent's write was refused by the harness, so it returned the text; condensed in layout. Project: `docs/superpowers/practice/bed/slat_bed-2/` — `parts/slat_bed.py`, and `options/slat_bed_no_beam.py`, the compare option kept out of `parts/`.)*

## Result

- **Builds:** yes: `ok — 190 checks passed`, 64 parts; `aicad test` passes.
- **Checks passing:** 190/190. Named (17): headboard taller than footboard (1440 vs 900mm); footboard top 344mm over the mattress top; rail tops above the slats; four mattress `gap()`s (left and right rails, a head and a foot spindle); a head unit through a 30in door on edge; sag and spacing (slat 1.01mm, side rail 0.53mm, beam 0.10mm against 1.7mm per metre; slat gap 59mm ≤ 76; slat bearing 36mm ≥ 25); four `gap()`s (a slat on the ledger and on the beam; the beam's ends on the head and foot rails). 173 `no_interference` (every post/rail, bolt/post and rail, nut/rail, spindle/rail, mattress/frame, slat/rail and mattress, slat and mattress/beam).
- **Warnings:** none; no info, no `deprecated`, no `allow()`.
- **Edit->build cycles:** 21: zero-length path segments in the post and spindle profiles (a `bead()` helper redrew a line; the message named it); `invalid-solid` from `Cut(rail, by=spindle)` (the shoulder coincident with the rail's face leaves 0.5–2mm³ slivers), replaced by a drilled `Tool` (2 cycles); a twelve-hole `Tool` refused as "does not touch the body", fixed by a bar in the air joining the holes (2); ports (unused-port infos, a check refused for naming a grandchild's face, an `encapsulation` error when forwarding it; fixed by ports on the child and a `GaugeSpindle` subclass) (3); sag checks (`Quantity` does not format; a float vs a Length) (2); `no_interference` (a nut's cross hole measured from the wrong shoulder; `boolean common did not finish` for spindles at the bottom of their holes, fixed by drilling 1.5mm deeper) (2); the rest additions.
- **Skills the final build lists:** designing-an-object, making-joints.
- **Matches the conventional design:** **partially (agent's own score).** Conventional: four turned posts with square blocks at the joints; a tall head and low foot (lower rail, top rail, twelve turned spindles each); side rails tenoned into the posts and held by 3/8in bed bolts with barrel nuts; a ledger on each rail; fourteen 1 × 4in slats 59mm apart; a centre beam on two legs with cleats at the ends. Short: *language* — no mortise and tenon, dowel or bed bolt in the wood kit (written with `meeting` + `Cut` and a `Tool`); no way to say the ends are glued and the rails bolt on; no wood screw in the catalog (BOM only). *Author* — head and foot not sub-assemblies; a plain turning profile; screw holes not modelled. *Guidance* — no skill covers beds or knock-down fixings; ledger, slat spacing, beam and bolt numbers are the agent's own, marked assumed.

## Design

All oak, process none, one `Part` each:
- `Post` ×4: a `Revolve` (foot, ring, vase, ring, ball finial) with a 90mm square block for the lower and side rails and a second for the top rail; head posts 1440mm, foot 900mm; rails join by `Cut(post, by=meeting(post, rail))`; posts' inside faces flush with the rails'.
- `LowerRail` ×2, top `Rail` ×2: 45mm thick, 1544mm between posts, a 19 × 35 × 100mm tenon (70mm on the top rails). Lower rails z 122–242, side rails z 245–385, so crossing mortises never meet.
- `Spindle` ×24: turned, 32mm, 16mm round tenons 20mm into holes from a `Drill` tool (close fit, 1.5mm deeper), glued. Head and foot each glued up from two posts, two rails, twelve spindles.
- `SideRail` ×2: 45 × 140mm, 2052mm between posts, tenoned and bolted, the only joint that comes apart. `BedBolt` ×4 (steel, 3/8 × 5in) through the post into `BarrelNut` ×4 across the rail 40mm from its shoulder; a `BoltHole` tool cuts the head recess, shank hole (`clearance()` of a custom `Bolt`) and cross hole.
- `Ledger` ×2: 38mm square, glued and screwed (`wood.butt`).
- `Slat` ×14: 19 × 89 × 1540mm at 148mm pitch, one screw each into the beam.
- `Beam`: 38 × 89mm on edge, 2052mm, top level with the ledgers'. `Cleat` ×2 under its ends on the lower rails (`wood.butt`). `Leg` ×2: 51mm square, to the floor at a third and two thirds (`wood.butt`).
- `Mattress`: 1524 × 2032 × 254mm foam, a context part.

Options: rail joint — tenon with a bed bolt (chosen), hook-and-plate, glued tenons (cannot come apart); infill — spindles (chosen), a frame and panel (a 1.5m panel moves ~30mm); slat support — ledgers plus a centre beam on legs (chosen) vs ledgers alone, both modelled: `aicad compare` gives 190/190, 64 parts, 144.4kg vs 169/170, 59 parts, 138.3kg (the slat sags 16.24mm over 1506mm against ~2.6mm).

Departures: joints written out with `Cut` and a `Tool` (the skill allows "written out"); ledger, cleat and beam joints are `wood.butt` with reasons (long-grain, glued and screwed, not corners); the tenon 19mm in 45mm (thicker than a third, the bolt passes through it); assumed: ledger 38mm, slat spacing 59mm, 1kPa design load, oak 12GPa, 1.7mm/m sag from the skill's numbers.

## Check items

- designing-an-object: `intake`, `options` (beam vs none compared, `out/compare/`), `pieces` (64 children, one per piece), `loads` (feet and leg bottoms "up"; slat tops "down", undersides "up"; ledger, beam, cleat and leg tops "down"; no `load-unsupported`, `port-obstructed` or `load-on-brace`), `skills-answered`, `checks-pass`, `measured`, `explained`: **hold**.
- making-joints: `corner-joint` **holds** (no box corner; twelve written-out mortise and tenons and four bed bolts; each `wood.butt` with a reason; `bbox(slat_bed.mortise_hls)` 19 × 35 × 100mm); `depth-limit` **holds** (no groove/dado/rebate; the deepest cut a 35mm mortise in a 90mm post); `plywood-corner`, `bottom-groove`, `shelf-housed`, `back-rebated`, `sliding-lid`, `hinged-lid`, `front-rail` **not applicable**.

## Measurements

- Mattress `bbox` 1524 × 2032 × 254mm; its top at z 556mm.
- Inside: `distance(side_l.inner, side_r.inner)` 1544mm; `distance(head_low.inner, foot_low.inner)` 2052mm; mattress to rail 10mm; mattress to a head spindle 19.5mm.
- Posts 90 × 90 × 1440mm (head) and × 900mm (foot); `bbox(slat_bed)` 1724 × 2232 × 1440mm.
- Slats 1540 × 89 × 19mm at z 283–302; pitch 148mm; slat to beam and to ledger 0mm.
- Beam 38 × 2052 × 89mm; legs 51 × 51 × 194mm to the floor.
- Biggest loose unit: a head unit 1724 × 90 × 1440mm. Mass 144.4kg, the mattress 39.3kg.

## Friction

- No mortise and tenon, dowel or bed bolt in the wood kit; no example of the written-out joint.
- `Cut(rail, by=spindle)` with a shoulder coincident with the rail's face: `invalid-solid` slivers, and the message points at the far side, not the coincident face.
- A `Tool` of disjoint solids is refused ("does not touch the body"); no `Tool` pattern in `Cut(by=)`.
- `no_interference` with coincident faces: `boolean common did not finish` (the top rails, same geometry, passed).
- `checks()` cannot name a grandchild's face; a port on one instance of a pattern means every instance carries it (eleven `unused-port`).
- No `bool`/`int`/`float` params; no mirrored placement (left and right bolt tools are mirror images).
- Placing a horizontal part: one `Datum.frame(at=, normal=)` per bolt; no example.
- No imperial bolts, barrel nuts, wood screws or hook plates in the catalog; no bolt hole through three parts.
- No bed skill: slat support, ledger size, the 3in gap, a centre beam for a queen, bed bolts, knock-down.
- No fastening on a joint (glue, screw, bolt), so nothing lists the loose pieces.
- A sag check by hand: `Quantity.__format__` missing; a float vs a Length.
- `arc_to(point, center=)` fails for a point not exactly on the circle (a ball finial); no turning helper.
- `at_each` on a part: 3-tuples undocumented.
- A failed build listed `mounting-and-bracing`; the next did not.

## Renders

`docs/superpowers/practice/bed/slat_bed-2/out/`: `slat_bed-iso.png`, `-front.png`, `-top.png`, `-top-section-xy-315mm.png` (bolts, nuts, blocks), `-left-section-yz-m794.5mm.png` (tenons, bolts), `-front-section-xz-m1048.5mm.png` (head rails, spindles), `-right-section-yz.png` (beam, legs, cleats, slats), `compare/compare.png`.
