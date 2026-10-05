# Switch plate (session switch_plate-2): FDM, PETG

## Result

- **Builds:** yes. `aicad build parts/switch_plate.py` is ok, with no error and no `deprecated` diagnostic. `aicad test` reports "ok — 1 part passed".
- **Checks passing:** 10/10. Six are param-based:
  - `min_wall()`;
  - the 4.5in x 2.75in plate size;
  - the 3.281in screw spacing;
  - 2mm or more of plate under a head;
  - head overlap of the hole's edge of 1.25mm or more;
  - hole at least 1mm bigger than the screw.
  Four are measured on the solid, or param-based where noted:
  - `gap(hole_wall, end, at_least=1.5 hole d)`;
  - `gap(hole_wall, slot_wall, at_least=2 hole d)`;
  - the slot corner radius of 1mm or more (param);
  - the bed chamfer of 0.4 to 0.5mm (param).
- **Warnings:** none. An earlier version carried a recess round each screw hole. It raised a `load-across-layers` warning that I allowed narrowly. I dropped that design for the reasons under Design, so the final part has no `allow()` at all.
- **Edit->build cycles:** 5.
  1. Back face ported `load="up"`. `load-across-layers` warned: the wall's reaction on the bed face read as a pull across the layers. I found the fix from the lint text, which says a load toward the bed in a column of material is exempt.
  2. Moved the load to the recess floor, `load="down"`. It warned again: "86% of its face has material under it" (90% needed), because the screw's own hole is in the floor. I added a narrow `allow(..., on=self.seat)` with the measured reason.
  3. Rewrote to the plain-hole plate after `aicad compare` showed the plain option has no lint, is simpler and is thicker under the head. The recess became `options/recessed.py`.
  4. Replaced two param edge-distance checks with `gap()` checks on ports. Aside from this, the 5th edit was docstring only.
- **Skills the final build lists:** designing-an-object, designing-for-fdm, fitting-parts, reviewing-a-design. `mounting-and-bracing` was listed only while the warning existed.
- **Matches the conventional design:** yes. It is a 4.5in x 2.75in x 3mm plate with rounded corners and a 0.413in x 0.945in toggle slot with rounded corners. Two loose clearance holes sit 3.281in apart, and the plate prints flat on its back with a bed chamfer. The only part I would not call conventional is how the load is stated (see Friction).

## Design

**Piece.** One Part, `SwitchPlate` (fdm, PETG), in `parts/switch_plate.py`. It joins the wall through two #6-32 plate screws, the old plate's, into the switch yoke's tapped ears. The screws are bought in and named in the bill of materials. The catalog has no #6-32, so I declared `Bolt("#6-32", d=3.5, head_d=7.5, head_h=2.5, clearances=loose 4.4)`. `clearance(..., "loose")` gives 4.7mm, about 0.185in.

**Options considered (docstring).**
1. Flat 3mm plate with plain loose holes. Chosen.
2. A 1mm recess round each hole, in `options/recessed.py`. It leaves only 2mm under the head, which is the weaker section where the screw clamps. It also needs an `allow()` for a lint misfire.
3. A 4mm plate with plain holes.

`aicad compare parts/switch_plate.py --option "recessed options/recessed.py" --option "thick parts/switch_plate.py -o thickness=4mm"` gives:

| Option | Mass | Lints |
|---|---|---|
| plain | 29.14g | none |
| recessed | 29.02g | allowed ×1 |
| thick (4mm) | 38.90g | none |

The recess removes only 0.12g, and the 4mm plate adds a third more plastic.

**Why it should not crack.**
- It prints flat, so the screw's clamp is a compression across the layers. Bending of the plate runs along the layers.
- The holes are loose, so the screw is not wedged or bent.
- The plate is 3mm under the head, with PETG rather than PLA.
- A hole's edge is 13.13mm from the plate's end and 27.32mm from the slot.
- The slot corners are rounded 1.5mm and the outline corners 4mm.

**Orientation.** The back (the wall face) is on the bed, with a 0.4mm chamfer on its edges. The front edge is filleted 1mm, which is allowed because it faces up.

**Departure from a skill's convention.** mounting-and-bracing states a wall object's load "up" on the face against the wall. I state it on the front face the screws press on (`seat`, `load="down"`). It is the same clamp seen from the other side, and the lint reads the back's "up" as a pull across the layers.

## Check items

**designing-an-object**
- `designing-an-object/intake`: **holds**. The docstring's Intake section marks every line given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists three options and the chosen one, and cites the `aicad compare` numbers above. Both structures are modelled: the recessed one in `options/recessed.py`, the thick one via `-o thickness=4mm`.
- `designing-an-object/pieces`: **holds**. One Part with `process="fdm"` and `material="petg"`; the screws are bought in. `aicad inspect` shows "process fdm (own) material petg".
- `designing-an-object/loads`: **holds**. `aicad inspect` shows `port seat -> body.end  load -z (down)` and `port fixings -> screw_holes hardware #6-32`. The hole pattern has no load, and the load sits on the face at the same interface. There is no load-unsupported or load-across-layers warning.
- `designing-an-object/skills-answered`: **holds**. Every item of the four skills is answered here.
- `designing-an-object/checks-pass`: **holds**. The build says "ok — 10 checks passed" and there are no warnings.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See the departure under Design.

**designing-for-fdm**
- `designing-for-fdm/orientation`: **holds**. The docstring says the back face is on the bed (it is flat and mates with the wall) and that the part is modelled that way up (back at z=0, `print_direction` +z by default).
- `designing-for-fdm/layers`: **holds**. A plate does not hook or flex. The clamp is compression, and there is no load-across-layers warning.
- `designing-for-fdm/bed-face`: **holds**. `aicad measure parts/switch_plate.py "switch_plate.body.start.area"` gives 7501.39mm², normal (0,0,-1). `bbox` min z is 0mm, so nothing reaches below it. The render is `out/switch_plate-bottom.png`.
- `designing-for-fdm/overhangs`: **holds**. There is no `potential-overhang` warning and no allow(). The holes and slot are straight cuts.
- `designing-for-fdm/round-tops`: **holds**. The screw holes are 4.7mm across, under 5mm, and they go through a plate that lies flat. The slot is a rounded rectangle cut straight through. `aicad measure parts/switch_plate.py "switch_plate.screw_holes.wall.diameter"` gives 4.7mm.
- `designing-for-fdm/bridges`: **not applicable**. There is no flat roof.
- `designing-for-fdm/walls`: **holds**. `min_wall()` passes and there is no thin-wall warning. Measured wall between features: hole edge to plate end 13.13mm, hole edge to slot 27.32mm, hole edge to side 32.575mm, plate 3mm. The 3mm is over the 2mm a screw load needs (check "2mm or more of plate under a screw head").
- `designing-for-fdm/hollow`: **not applicable**. There is no hollow.
- `designing-for-fdm/corners`: **holds**. The slot corners are 1.5mm (check "slot's corners are rounded 1mm or more") and the outline corners 4mm.
- `designing-for-fdm/flex`: **not applicable**. Nothing flexes. The part is PETG anyway.
- `designing-for-fdm/bed-chamfer`: **holds**. The `bed_edge` Chamfer on `body.start` is 0.4mm (check "bed chamfer is 0.4 to 0.5mm"). `aicad measure parts/switch_plate.py "distance(switch_plate.screw_holes.wall, switch_plate.body.start)"` gave 0.565685mm earlier, i.e. 0.4mm x 0.4mm. The render is `out/switch_plate-iso-section-yz.png`.
- `designing-for-fdm/standard`: **not applicable**. No Gridfinity, D-shaft or motor-face standard applies. The plate's 4.5in x 2.75in outline and the screw spacing are the common US plate's (NEMA WD 6), and the checks guard them.

**fitting-parts**
- `fitting-parts/from-mating-part`: **holds**. The holes are `clearance(self.screw, "loose")` from the custom `Bolt` `SCREW6`. The slot is the toggle's opening and has no mating part in the catalog.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` warning.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert or self-tapping boss. The screws go into the yoke's tapped ears.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit.
- `fitting-parts/sliding-fit`: **not applicable**. Nothing slides or drops in.

**reviewing-a-design** (the six items the brief asks for)
- `reviewing-a-design/intake`: **holds**.
  - Every size the user gave is in the model: a plain US toggle switch plate, two screws from the old plate, flat to the wall, no cracking.
  - Departures are stated: the 3mm thickness is mine, and the old plate is about 2.5mm.
  - The compared alternatives (recess, 4mm) are ones the user's words leave open.
  - The bought-part facts (the screw, the plate, the slot) are named and marked assumed. The catalog has no #6-32 or switch plate (`aicad catalog switch` and `aicad catalog "#6"` return "no catalog item matches"), so the numbers come from my own knowledge of US plates and are labelled assumed.
- `reviewing-a-design/views`: **holds**. All rendered and looked at, under `out/`:
  - `switch_plate-iso.png`: the whole plate, flat, with the slot and two holes.
  - `switch_plate-front.png`: the edge, which shows the 3mm flat profile and the 1mm front round.
  - `switch_plate-top.png`: the front face.
  - `switch_plate-bottom.png`: the flat back with the holes and slot, nothing proud.
  - `switch_plate-iso-section-yz.png`: a section through both holes and the slot, showing straight cuts.
  - `switch_plate-front-section-xz-41.67mm.png`: a section through a screw hole's axis, a straight 4.7mm bore with the 0.4mm back chamfer.
  - `switch_plate-front-section-xz.png`: a section through the slot's width.
  - `switch_plate-iso-section-xz-41.67mm.png`: an iso section through a hole.
- `reviewing-a-design/sizes`: **holds**. See Measurements, including walls between features (hole to end 13.13mm, hole to slot 27.32mm, hole to side 32.575mm). These are measured, not taken from `min_wall()`.
- `reviewing-a-design/evidence`: **holds**. Every item above is answered with a check, a measure or a render.
  - Fastener end to end:
    - Head seat: a flat front face, with 1.4mm of head overlap round the hole (head_d 7.5mm against a 4.7mm hole; the check requires 1.25mm or more).
    - Clearance: the 4.7mm loose hole in the 3mm plate.
    - Thread: the yoke's tapped ear.
    - Length: about 1/2in, named in the bill of materials.
    - Far end: the yoke, which is outside the model. The yoke's tapped ears and the screw's length are not modelled, so they are unchecked and stated in the docstring.
  - Six of the ten checks are param-based and count as no evidence about the model. The four that read the solid are the two `gap()`, plus `min_wall()`, plus the slot corner radius, which reads a param but is a rule not measured elsewhere.
- `reviewing-a-design/break-checks`: **holds**. Each was tried with `aicad build parts/switch_plate.py -o key=value` and failed:

  | Override | What failed |
  |---|---|
  | `thickness=1.5mm` | 2mm under a head |
  | `slot_r=0.5mm` | slot corner radius |
  | `spacing=60mm` | screw spacing |
  | `bed_chamfer=1mm` | bed chamfer |
  | `width=60mm` | standard size |
  | `height=100mm` | standard size, and the gap hole-to-end (5.98mm against 7.05mm) |
  | `slot_h=70mm` | gap hole-to-slot (4.32mm against 9.4mm) |
  | `screw=M3` | head overlap and hole 1mm bigger |

  `min_wall()` could not be tried on its own. A thickness of 1mm errors at the edge fillet (`feature-failed`, "fillet r=1mm failed") before `min_wall()` runs, and 1.1mm fails the 2mm check first.
- `reviewing-a-design/objections`: **holds**.
  - Made: it prints flat on the back, with no support needed.
  - Installed: the screws go through the loose holes into the yoke's ears, with 1.2mm of slack to find them.
  - The toggle fits through the slot (10.5mm x 24mm against a bat of about 0.3in x 0.8in).
  - Used: flat on the wall, with the back face flat (7501mm², normal -z).
  - Taken apart: unscrew the two screws and lift it off.
  - Objections answered:
    - "Too thin?" It is 3mm, a bought plate is about 2.5mm.
    - "Heads crack the plate?" The full 3mm sits under the head, on a flat face.
    - "Elephant foot stops it sitting flat?" The 0.4mm chamfer.
    - "Wrong screw?" The user supplies the old plate's.
  - Left open and honest: the yoke's depth, the wall box's depth, and the screw's thread engagement are outside the model.

## Measurements

The user gave no sizes beyond "ordinary US single toggle switch cover". The conventional sizes I assumed, and measured on the solid:
- Plate outline 4.5in x 2.75in (114.3 x 69.85mm), 3mm thick:
  `aicad measure parts/switch_plate.py "bbox(switch_plate)"` gives size (69.85mm, 114.3mm, 3mm).
- Toggle slot 10.5 x 24mm:
  `aicad measure parts/switch_plate.py "bbox(switch_plate.slot)"` gives size (10.5mm, 24mm, 2.6mm). The 2.6mm is the cut feature's contribution, from z 0.4 to 3mm, because the back chamfer removes the first 0.4mm; the slot is cut through the full plate.
- Screw spacing 83.34mm (3.281in):
  `aicad measure parts/switch_plate.py "bbox(switch_plate.screw_holes)"` gives size 88.04mm in y. Minus the 4.7mm hole diameter, that is 83.34mm.
- Screw hole 4.7mm:
  `aicad measure parts/switch_plate.py "switch_plate.screw_holes.wall.diameter"` gives 4.7mm.
- Hole edge to plate end:
  `aicad measure parts/switch_plate.py "distance(switch_plate.hole_wall, switch_plate.end)"` gives 13.13mm.
- Hole edge to slot:
  `aicad measure parts/switch_plate.py "distance(switch_plate.hole_wall, switch_plate.slot_wall)"` gives 27.32mm.
- Hole edge to side:
  `aicad measure parts/switch_plate.py "distance(switch_plate.screw_holes.wall, switch_plate.body.side[1])"` gives 32.575mm.
- Mass: 29.1364g (`"mass(switch_plate)"`).

## Friction

- Wanted: to state the wall's reaction on the back face, `load="up"`, as mounting-and-bracing says for a face held against a wall, on a plate printed flat. Had to write: the load on the front face (`seat`, `load="down"`). `load-across-layers` read the back's "up" as a pull across the layers. Fix: the lint should treat a clamp (a through-hole pattern's screws pressing a plate against a wall) as compression, or the skill should say how a flat printed plate states its wall load.
- Wanted: to say a recess floor's load. Had to write: an `allow("load-across-layers", on=self.head_seat)`, in the option file. The lint counts the screw's own hole as missing material (86% against 90%). Fix: ignore the hole through the face when counting material under it, or use the face minus its holes.
- Wanted: #6-32 plate-screw dimensions from `aicad catalog`. Had to write: a custom `Bolt` with my own head and clearance numbers. Fix: US plate screws (#4-40 to #8-32) in the catalog, or a switch-plate and outlet entry with the screw spacing and slot size.
- Wanted: a measured check on the solid for edge distance. Had to write: ports (`hole_wall`, `slot_wall`, `end`) with no load, only so `gap()` can read them. Fix: a `distance()` or `min_edge()` check helper that takes a feature and a face directly.
- Wanted: to render the face of a flat plate with `--views iso,front`. Got: `front` looks along +y, so it shows the plate's 3mm edge. Fix: say in the render help or the skill that for a part lying flat the face is `top` or `bottom`.
- Wanted: `compare --option` to take a structural change. Had to write: a subclass file in `options/`, importing the main part with a `sys.path` line. Fix: an example of a subclass option file, or the import path handled for files outside `parts/`.
- The README's `aicad render --help` says views include `along+x`. I did not need them. No friction there.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-2/project/out/switch_plate-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-2/project/out/switch_plate-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-2/project/out/switch_plate-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-2/project/out/switch_plate-bottom.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-2/project/out/switch_plate-iso-section-yz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-2/project/out/switch_plate-iso-section-xz-41.67mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-2/project/out/switch_plate-front-section-xz-41.67mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-2/project/out/switch_plate-front-section-xz.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-reviewer/sessions/switch_plate-2/project/out/compare/compare.png`