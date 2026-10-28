# Sheet metal, round two: parts a brake shop can make, and the router's sheet parts

## Why

Plan rev 2, item 9 (Daniel, 2026-10-28: "all of it"). The PC case (`2026-10-27-aicad-sheet-metal-design.md`) gave
aicad flanges, louvres, the unfold and nine lints. Its findings list what a brake shop would still send back: open
corners only, no bend order (nothing says the brake can make the bends, or which punch it needs), rectangular
flange legs, no hem or jog, no forming tool past the louvre, and no nesting. The roadmap's end state also has two
sheet parts on the router that it never got: Z's motor bracket (2mm steel, one bend) and the electronics enclosure
(1mm steel, vents as a pattern, a fan cutout and cable entries).

## Principles

- **Still ordinary features on an ordinary body**, read back off the solid by the unfold. Each new feature is a
  `Feature` in `aicad.core.sheet`, built in `aicad.kernel.sheet`.
- **Forms stay out of the blank.** An emboss or an extruded hole is pressed after cutting, so the unfold replays the
  part without it (`formless`), as it does louvres, and draws its mark on the form layer; an extruded hole's blank
  carries its pre-pierced hole, which the laser does cut.
- **The brake is a model, not a guess.** The bend order is searched against named tools in a 2D section along each
  bend, every state of the part laid out in 3D from the flat; a part no order makes is a warning that names the bend
  and what it hits. The tools' sizes are typical (labelled), and `[sheet] tooling` names the ones a shop has.
- **Typical figures stay labelled typical** (`aicad.sheet_rules`), as round one's.

## 1. Corners: `Corner(a, b, kind="overlap", gap=0.2*mm, relief=None)`

Two `Flange`s bent off the two edges that meet at a corner of their parent sheet leave the corner open (round one's
finding 2). `Corner` runs each leg on past its end toward the other, as a shop's closed corner does:

- `kind="overlap"`: `a`'s leg runs on to `b`'s outside face, covering `b`'s end; `b`'s leg runs on to `gap` short of
  `a`'s inside face. Swap `a` and `b` for the other way round.
- `kind="mitre"`: both legs run on and are cut on the plane halfway between their outer faces, `gap` apart.
- Only the straight legs run on; the bends stop at their edges, so the corner under the legs stays open: the square
  corner relief the flat shows (a bend zone's width each way). `relief=d` also cuts a round relief of diameter `d`
  at the corner, through the sheet and the bends' ends.
- The extensions are found from the two flanges' faces (each leg's `side` face at that corner and the other's
  `inner` and `outer` planes), so a flange at any angle runs on to the other's plane. A corner whose two flanges do
  not meet (no pair of ends within the legs' reach) is refused, naming both.
- Roles: `a` and `b` (each extension's faces). Lint `sheet-corner` (warning): a closed corner's gap under 0.1mm (the
  legs bind as the second is bent) or over the thickness (it is open, a weld cannot bridge it), typical.

## 2. Flange shapes: hems, jogs and sketched legs

- **`Hem(edge, length, *, toward, gap=0*mm)`**: a flange folded flat back onto the sheet, 180deg. `gap` is the open
  hem's inside gap (its inside radius `gap / 2`); `gap=0` a closed (flattened) hem, modelled with an inside radius of
  0.05 x the thickness, whose allowance DIN 6935 gives as K = 0 (`k` clamps at r/t under 0.05). Its roles are a
  flange's. Lint `sheet-hem` (warning): a hem's leg under 4t, or an open hem's gap under the thickness (typical).
- **`Jog(edge, length, *, toward, offset, angle=90*deg, radius=None)`**: a step in a leg: a bend toward `toward`,
  a short rise, a bend back, and the leg on, parallel to the sheet and `offset` from it (face to face). The rise is
  `(offset - (2r + t)(1 - cos a)) / sin a`; an offset under `(2r + t)(1 - cos a)` (no rise) is refused. Roles: a
  flange's, plus `rise` (the rise's two faces). Lint: `sheet-flange-length` reads the rise as a flange's leg (a rise
  under the brake's least flange needs an offset tool).
- **`Flange(..., outline=sketch)`**: the leg's outline drawn as a `Sketch` in the leg's own frame (origin at the
  root's middle on its inner face, u along the edge, v along the leg), replacing `length`/`height`: a tapered tab,
  a notched leg, a rounded ear. The leg is the sketch's prism through the sheet's thickness, kept within the root's
  span and past the bend; `end` is every face of its outline that is not a `side`.

## 3. Forming tools

- **`Embosses(face, height, *, d=None, size=None, at=, angle=60*deg, radius=None)`**: round (`d`) or rectangular
  (`size=(l, w)`) bosses pressed `height` out of the face (negative: into it), their walls at `angle` to the face,
  the sheet's thickness all round. Roles `top`, `wall`. A form (the flat draws its base outline on `THIN`).
- **`ExtrudedHoles(face, d, height, *, at=)`**: collars drawn out of the sheet round a hole of inside diameter `d`,
  standing `height` from the face (outside), for a thread formed or tapped in thin sheet. The blank's pre-pierced
  hole, `d0 = D - 2(H - 0.43r - 0.72t)` (the hole-flanging rule, D the collar's mean diameter, H its height from the
  far face, r its root radius taken as t), is cut on the flat; the collar's outline is drawn on `THIN`. Roles
  `collar` and `wall` (`wall` the inside: `Holes`-like, so `hole-edge` and the sheet lints read it). Lint
  `sheet-form` (warning): `d0 / D` under 0.65 (the flange cracks: the limiting flanging ratio, typical, punched).
- **`Perforation(face, d, pitch, *, size, at=(0, 0), pattern="staggered", margin=None)`**: a field of round holes,
  `d` across at `pitch`, staggered at 60deg or `"square"`, over a `size=(l, w)` rectangle centred at `at` on a
  planar face, every hole whole inside it. At scale: the field is built as one face with every hole as an inner
  wire and fused in place of the sheet under it (2000 holes in about 2.5s, against 7.4s as cut cylinders), and the
  unfold matches its holes with a spatial index. Roles `wall`. The flat's `sheet-blank` info gives the field's open
  area. Not a form: its holes are cut.
- Lints: `sheet-form` also reads an emboss: its height over 3t, or its base nearer the blank's edge than 3t or a
  bend than 3t + r (typical).

## 4. The bend order and the brake (`aicad.kernel.bend_order`)

- **The part's states.** The flat is split by its bend zones into panels; panels and bends make a tree from the
  largest panel. A state is the set of bends made; each panel is laid out in 3D by folding it about its bend lines
  (sharp folds at the zone's middle line, which the tools are buffered by the thickness for).
- **A bend on the brake.** Air bending: the bend's line on the punch's tip, its inside toward the punch, both sides
  rising half its angle at the end of the stroke. Its section (s across, h up from the tip, z along the bend) holds
  the punch (over the bend's own length: sectional tooling), the ram above it, the die and the bed under (over the
  brake's whole length). A panel collides when its part within a tool's z span, mapped into the section, meets the
  tool's section (each panel next to the bend less a band of r + t + 1mm along it, where it rests on the tip). Each
  punch is tried both ways round (the part turned end for end).
- **Tools** (`aicad.sheet_rules.PUNCHES`, typical): `straight` (88deg, 26mm wide, 100mm high) and `gooseneck`
  (88deg, a 20mm deep throat behind its nose from 14 to 70mm up); the die a 60 x 60mm block with a V of 8t (6mm at
  least), the ram 60mm wide over the punch, the bed 120mm wide under the die. `[sheet] tooling = ["straight",
  "gooseneck"]` names the punches the shop has.
- **The search**: depth first over the bends not made, the outermost first (a bend whose far side holds no other
  bend), each with the first punch that clears; states that failed are remembered. Hems (over 135deg) are made on a
  flattening tool after an acute bend and not checked against these punches.
- **Out.** The bend table's order and punch columns (`sheet.md`, `flat.md`); the bending force at each bend, `F =
  1.33 · Rm · L · t² / V` (air bending, typical; Rm by material, `sheet_rules.UTS`), against `[sheet] brake_force`
  (400kN default, typical). Lints: `sheet-bend-order` (warning): no order makes every bend with the shop's tools,
  naming the first bend no state makes and what it hits; `sheet-brake-force` (warning): a bend over the brake's
  force; `sheet-blank` says the order found and the punches it needs.

## 5. Nesting (`aicad.kernel.nest`)

The fab pack nests every sheet part's flat (as many as the BOM's quantity) onto stock sheets of its material and
thickness: true shapes (shapely), turned in quarter turns, bottom-left placement over candidate points from the
placed parts' boxes, the largest first, `[sheet] nest_gap` (5mm default) between parts and from the sheet's edge.
`sheet/nest-<material>-<t>-<n>.dxf` (each sheet's outlines on `VISIBLE`, the sheet on `THIN`, each part's id on
`TEXT`) and a `## Nesting` section in `sheet.md` (sheets used, utilisation). Pure Python; neutral, so the "cut"
process can share it (item 10).

## 6. The router's sheet parts

- **Z's motor bracket** (`ZMotorBracket`): 2mm DX51D steel, one bend: its face leg on the bed's end (four M5 into
  the bed's end taps), the motor's pilot and four M4 (into PEM clinch nuts pressed into the leg, item 4's) on its
  outer face, and a flange bent back over the coupler, 8mm under the face's top, that carries the Z switch's plate
  where the 12mm 6061 plate's step did (its two M3 into clinch nuts) and an access hole over the coupler's clamp
  screw. It replaces the machined plate; the bed grows 10mm to keep the motor's face where it was.
- **The electronics enclosure** (`BayCover`): a 1mm steel cover over the left bay (the controller on its tray, the
  LRS-50-24, the governor and the converter), bent from one blank: its top, four walls with closed (overlap) corners
  and inward lips at their feet screwed to the base (M4 into new taps). Vents as a perforated field over the
  governor and the board, a 40mm fan's cut-out and its four screws in extruded holes in a wall, and notches at the
  walls' feet where the cables cross them (each read off the cables' solved paths), with edge grommets (bought).
- **Renders** of the router at the close (iso, front, top, from-x-y+z, the probe pose) in
  `/mnt/project-files/renders/sheet-r2/`, with what is still missing.

## Testing

- `tests/kernel/test_sheet_r2.py`: each feature's flat against its hand formula (a closed corner's flat and its
  relief, a hem's and a jog's developed lengths, a sketched leg's outline, an emboss and an extruded hole's
  pre-pierce, a perforation's hole count and open area), each lint, the bend order on a channel with return lips
  (straight punch fails, gooseneck passes) and a tray, the bending force, nesting's placements (no overlap, inside
  the sheet).
- `tests/kernel/test_fuzz_sheet_r2.py` (Hypothesis, `ci` and `fuzz` profiles): random corners close with no flat
  overlap; a jog's offset to its formula; nests never overlap and stay on the sheet; the bend order found is one the
  checker accepts state by state.
- The PC case and the router's tests: their flats and checks, the new parts' flats and bend orders.
- OCCT block 480-489 for any OpenCascade bug met.

## Outcome

Done (2026-10-28, branch `claude/project-thread-ev5rxw`, pushed straight to master). All six sections landed:

- **Corners:** `Corner` closes two adjacent flanges by overlap (one leg runs on over the other by `r + t`, the
  other by `r - gap`) or mitre (each runs on `r - gap/2·√2`), with an optional relief. A gap the bend radius
  cannot take is refused, with the numbers. `sheet-corner` warns on a gap over 1t.
- **Flange shapes:** `Hem` (closed or open: the closed one has k = 0, and `sheet-hem` warns on an open hem's
  inside radius under t/2 or a leg under 4t); `Jog` (two bends, the rise developed to
  `(offset - (2r + t)(1 - cos a)) / sin a`, refused with no rise); `Flange(..., outline=)` sketched legs.
- **Forming tools:** `Embosses`, `ExtrudedHoles` (the pre-pierce read off the collar's height) and `Perforation`
  (straight or staggered, at hundreds of holes, its open area in `sheet-blank`). `sheet-form` lints a form that
  stands too tall, sits too near an edge or a bend, or thins the sheet past its limit.
- **The bend order:** `aicad.kernel.bend_order.plan` searches the bend tree against the shop's punches (straight
  and gooseneck, in section), the ram, the die and the bed. Its findings are in the fab pack's bend table (an `order`
  column, the punch, "turned", and the force in kN) and in the lints `sheet-bend-order` and `sheet-brake-force`.
- **Nesting:** `aicad.kernel.nest`, with `sheet/nest-*.dxf` and a `## Nesting` table in the fab pack. The sheet's
  size and gap come from the profile.
- **The router:**
  - Z's motor bracket (`ZMotorBracket`, 2mm steel, one bend, its switch's shelf bent where the brake can make it).
    It replaces the 12mm machined plate. The motor's four M4 go into CLS-M4-2 clinch nuts pressed in from the bed's
    side (item 4's `hole.clinch` and `ClinchNut`, landed first), the bed's end pocketed for the lower two heads, and
    the switch plate's two M3 into CLS-M3-2 under the shelf.
  - The left bay's cover (`BayCover`, 1mm steel, four overlap corners, a 4010 fan in its top on four extruded-hole
    collars, two perforated vents, a cable notch with an edge grommet), on four 6061 posts.

Deviations from §6:

- **The cover stands on four posts, not lips at its walls' feet.** The bay's parts and cables leave no room along
  the walls for a lip's screws. The posts' spots were read off the placed bay.
- **The cover has one notch, not one per crossing.** Every cable but the two by the back wall passes under the
  walls' feet, at 51mm.
- **The converter is outside the cover.** It sits under the table's sweep, past the cover's right wall.
- **The fan is in the top, not a wall,** over the controller.
- **The bracket's shelf is not over the coupler.** A flange there could not be bent: the brake's die meets the
  motor face's full height. So the shelf is bent off a notch in the face's top, and the coupler's clamp screw is
  reached from above with no access hole.
- **The bed did not grow.** Instead, the face leg's motor holes take clinch nuts on the bed side, in pockets in the
  bed's end.
- **The Z switch's plate is stepped,** so its screws sit 9.75mm back from the bend while its hard stop keeps its
  place.

Carry-overs:

- **The fan's leads and its thread-forming screws.** They are not modelled; the fan's `not_checked` says so.
- **A sheet part's folded views on its drawing.** Their automatic dimensions name faces the flanges consumed
  (`router.cover.top.side`), so `measure` cannot re-derive them; the router's drawing test re-derives every other
  sheet's dimensions and leaves the two sheet parts' out.
- **Nesting.** It is bottom-left in quarter turns only: no free rotation, no common-line cuts, no remnants.
- **The bend order.** Its folds are sharp (the tools are grown by half the thickness instead), and a hem is
  ordered but not checked against its flattening tool.

Cost: the router's cold build is 159s against master's 134s on the 4-CPU cloud box (+25s: the bay cover's build and
lints about 9s of it, its perforations and four corners; the rest the new parts' checks). No plan budget was set; speed
work stays deferred.

No OpenCascade issues: the perforation's invalid fuse was aicad's own misuse of `MakeFace.Add` (a hole tangent to
its window), fixed by growing the window. OCCT 480-489 unused.
