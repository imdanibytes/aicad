# Sawhorses (session sawhorse-1): none (hand-cut), pine

## Result

- **Builds:** yes. `aicad build parts/sawhorse.py` gives no error and no warning (nothing deprecated). `aicad test` passes (1 part). The main part is `SawhorsePair`: two identical `Sawhorse` assemblies, 1000mm apart. The project is `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/sawhorse-1/project` (`parts/sawhorse.py`, `project.toml`, `.gitignore` with the two lines, and `options/sawhorse_untied.py` kept outside `parts/`).
- **Checks passing:** 94/94. They are:
  - `no_interference` of every leg against the beam, the rails and the bolts;
  - leg splay;
  - tipping angle;
  - beam bending, beam sag and seat bearing under 150kg;
  - rail-housing depth;
  - cheek thickness and bolt edge distances;
  - "each leg pair is tied";
  - sheet-across-both-beams span.
  
  Each check's name carries its rule; the numbers come from the model's params.
- **Warnings:** none. No `allow()` is used. `aicad review` reports 2 hold, 0 fail, 15 need judgement; each is answered below.
- **Edit->build cycles:** 12. Three of them exposed faults:
  - The first leg probe had its foot cut about 8deg off horizontal. I found it from a slanted foot in the front render and `measure foot_trim.start.normal`. I fixed it by measuring a turn=0 placement and deriving the frame rule (see Friction).
  - The first bolt layout broke through the top of a leg. I found it in the front render and moved the bolts to two side by side at z=650.
  - The rail housing came out 18.8mm deep against my 17.4mm calculation. I found it with `measure bbox(...dado_meets_leg_en)` and corrected the check's formula and the depth.
  
  Two more faults were found outside the part file:
  - a probe of `wood.dado` on a leaning leg was refused with bad-joinery;
  - the first `compare -o near.beta` was refused as unknown-param.
- **Skills the final build lists:** designing-an-object, making-joints.
- **Matches the conventional design:** yes, with three caveats.
  - **Conventional parts:** a 2x4 beam on edge, four 2x4 legs splayed in two planes (14deg across, 8deg along), the legs bolted to the beam's sides, and a tie across each leg pair.
  - **Joints written out (the guidance):** the kit refuses a joint between leaning boards, so the seat and the rail housings are `meeting()` + `Cut`, as the skill's refusal says. `making-joints` has nothing on splayed-leg frames.
  - **Hardware not drawn (the language):** bolt heads, nuts and washers are bills of materials only.
  - **Thin cheek (the author):** the cheek beside the beam is thin, 16mm where the bolts pass.

## Design

The pieces, per horse. Everything is pine and process none, from `project.toml`. Bolts and rods are steel, `process = "none"`.
- **Beam:** 1 x 38 x 89 x 1000mm, on edge. Port `top` is `load="down"` (the board). Port `seat` is the underside, `load="up"`.
- **Legs:** 4 x 38 x 89, about 715mm long at the longest edge. Each end is cut flat to a horizontal plane: the foot on the floor, the top 25mm below the beam's top. Each leg stands on the outside of the beam. Its inner edge is let into the beam's side by a 13mm seat under the beam, so the beam bears on the legs in compression. Two M8 x 100 carriage bolts per leg pair clamp the legs to the beam. Port `foot` is `load` up, on the floor.
- **Tie rails:** 2 x 89 x 38 x 225mm, flat, one across each leg pair at z=230. Each sits in a dado in the inner face of both legs, 11.4mm deep at the rail's middle and 17.6mm at its deepest corner because the leg leans. An M8 x 300 threaded rod through leg, rail and leg clamps it. Ports `end_n` and `end_s` carry `load` along y, into the ends.
- **Hardware:** steel bolt Parts stand in 9mm holes (`clearance(M8)`, ISO 273 medium). Bills of materials for the pair are in the docstring.

Options considered, run with `aicad compare parts/sawhorse.py --option "untied options/sawhorse_untied.py" --option "plumb parts/sawhorse.py -o sawhorse_pair.near.beta=0deg -o sawhorse_pair.far.beta=0deg"`:
| option | parts | mass | size | checks |
|---|---|---|---|---|
| chosen (tied, splayed both ways) | 26 | 15873g | 1161.62 x 1398.07 x 700mm | 94/94 |
| untied (no rails or rods) | 18 | 13933g | same | 60/62, fails "each pair of legs is tied" |
| plumb along the beam (beta=0) | 26 | 15780g | 1000 x 1395 x 700mm | 92/94, fails the splay check |

- **Untied:** it saves 2kg but the legs of a pair can spread.
- **Plumb:** it is a smaller footprint but is held against racking only by the bolts.
- **Rejected:** a folding trestle ("not fold under me") and plywood gusset ends (not all 2x4).

Chosen: the tied, compound-splay horse. The seat carries the weight in bearing, so the bolts only clamp. The tie rod resists spreading.

Departures from a skill's convention:
- `making-joints` is for boxes and carcasses, so 8 of its 9 items do not apply.
- Its joints are glued and kit-cut. Mine are bolted and written out. The kit raised `bad-joinery` ("the wood kit's joints need a square corner") on `wood.dado(leg, rail)`, because the legs lean in two planes.
- The seat is only 13mm wide and the cheek tapers from 28mm at the seat to about 10mm at the leg top. Heavier timber would be better, but the user asked for 2x4.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/sawhorse.py` has an Intake section: purpose, load, 700mm height, timber, plain, how it is made and fixed sizes, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists four options. Options 1 to 3 are modelled and compared (numbers in the table above); option 4 (a folding trestle) is rejected for being foldable and plywood gusset ends for not being all 2x4. The why cites compare: 18 parts and 13.9kg against 26 parts and 15.9kg, and the failed checks. The compare sheet is `project/out/compare/compare.md`.
- `designing-an-object/pieces`: **holds**. One Part per physical piece: Beam, 4 x Leg, 2 x Rail and 6 x SteelBolt per horse. Process and material come from `project.toml` (none, pine); `SteelBolt` declares `process = "none"` and `material = "steel"`. `Sawhorse` and `SawhorsePair` are Assemblies that place them. Hole tools are Tools, which have no material.
- `designing-an-object/loads`: **holds**. Ports and loads:
  - beam `top` is `load="down"`;
  - beam `seat` is `load="up"`, on the underside the legs bear on;
  - leg `foot` is `load` up (in the leg's axes), on the floor;
  - rails `end_n` and `end_s` are loaded into their ends.
  
  There is no `load-unsupported`, `load-unstated` or `port-obstructed` warning. Review answers `no load-unsupported; no load-unstated`. Review also asks about the bolts and rods ("no port states a load"). These are clamping fasteners. Their heads, washers and nuts are not modelled, so a load on the bare shank would fire `load-unsupported`. The weight goes through the seat and the feet. They are named in the bill of materials.
- `designing-an-object/skills-answered`: **holds**. This list answers every item of both skills.
- `designing-an-object/checks-pass`: **holds**. `aicad build`: ok, 94/94 checks, no warning. `aicad review` says "holds ... 94 of 94 checks pass; no unallowed warning". `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements: the beam top is at z=700 exactly.
- `designing-an-object/explained`: **holds**. Departures are in the docstring and in Design above. Review's text for this item is about screws, webs and roots (a printed-part rule). It does not apply to a pine frame.
- `making-joints/corner-joint`: **not applicable**. There is no box or carcass corner. The leg-to-beam seat and leg-to-rail dados are not plain butts. They are written out with `meeting()` + `Cut` (lines `seat_meets_*`/`seat_*` and `dado_meets_*`/`dado_*` in `Sawhorse.build`), and the kit refuses them.
- `making-joints/plywood-corner`: **not applicable**. No plywood.
- `making-joints/bottom-groove`: **not applicable**. No box or drawer bottom.
- `making-joints/shelf-housed`: **not applicable**. No shelf. The nearest thing, the rail, sits in a dado in each leg.
- `making-joints/back-rebated`: **not applicable**. No carcass back.
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error. The deepest dado is 17.6mm in a 38mm leg, under the half-thickness limit (19mm): `aicad measure parts/sawhorse.py "bbox(sawhorse_pair.near.dado_meets_leg_en)"` gives size y 17.5635mm. The check "the rail's housing is between 5mm and half the leg's thickness at its corners" passes. The kit's own limit is not applied, since the kit was not used.
- `making-joints/sliding-lid`: **not applicable**. No lid.
- `making-joints/hinged-lid`: **not applicable**. No lid.
- `making-joints/front-rail`: **not applicable**. No shelf rail.

## Measurements

The given size is "about 700mm high", which I took as the top of the beam.
- `aicad measure parts/sawhorse.py "bbox(sawhorse_pair)" "sawhorse_pair.near.beam.top.center"`:
  - size (1161.62, 1398.07, 700)mm, z from 0 to 700;
  - the beam top's centre is at z=700mm.
- Beam: `bbox(sawhorse_pair.near.beam)` gives 1000 x 38 x 89mm, z 611 to 700.
- Not wobbling: all four legs of a horse reach z=0, with the foot port normal (0, 0, -1) (`bbox(sawhorse_pair.near.leg_en)`, `...leg_ws`, `...leg_wn`, `...leg_es` all min z 0mm, max z 675mm). The four feet are coplanar and each has an area of 3518mm² (`sawhorse_pair.near.leg_en.foot.area`).
- Taking weight:
  - the beam bends at 6.6MPa and sags 1.25mm under 150kg at mid-span, from the check formulas (limit 8MPa, 4.5mm);
  - the seat bears 0.31MPa (limit 2.5MPa);
  - the stance is 394mm wide (leg_en y reaches ±197.5mm), so it tips only past 15.8deg.
- Not folding: no hinge or folding feature. The legs are bolted and tied (`len(self.rails) == 2`).
- Hardware holes: `bbox(sawhorse_pair.near.bolt_e0)` gives 8 x 100 x 8mm. The rod `bbox(...rod_e)` gives 8 x 300.3mm. The holes are the 9mm ISO 273 size.
- Mass: `mass(sawhorse_pair)` = 15873g, 7937g per horse.

## Friction

- Wanted: to tilt a part along a general direction and know its u and v. Had to write: a probe with `turn` and measured normals, until I found the rule. `aicad help frames` says v is +z projected "or +y when n is along z", but not how near vertical counts. My first guess slanted the foot by about 8deg. Fix: state the threshold and the formula (u = v x n, v = +y projected) with a worked leaning-member example.
- Wanted: `wood.dado`/`wood.rebate` between leaning boards. Had to write: `meeting()` + `Cut`. The refusal text pointed me there, which helped. Fix: kit joints for angled members, or a worked leaning-leg joint in `making-joints`. That skill covers boxes, carcasses, frames and square tables only. Nothing covers splayed-leg frames (sawhorse, trestle, bench, stool): leg-to-beam seats, tie rods and racking. Its Check list has 8 of 9 items not applicable here.
- Wanted: cut a leg's end to a horizontal plane (a compound mitre) in its own part. Had to write: world-up recomputed in the leg's axes (`leg_axis`) and `Extrude(cut=True)` on `Datum.frame` planes. I had to infer that a cut runs along -n; the README's cut example uses only face-based cuts. Fix: a world-referenced plane or half-space trim (`Trim(part, at=plane)`), or a datum that takes the world frame.
- Wanted: `check()` to read the built model, e.g. `bbox(...)`. Had to write: the model's numbers recomputed from params (foot reach, cheek, housing depth). These can drift from the geometry. Fix: expose `bbox` and `distance` inside `checks()`.
- Wanted: to measure a hole's diameter on a Tool. Had to write: `bbox(...)`. `measure ...bolt_e0_hole.diameter` is "not-measurable: diameter is a property of faces". Fix: let parts report their params or a hole's diameter.
- Wanted: `compare -o beta=0deg`. Had to write: `-o sawhorse_pair.near.beta=0deg` (full path). The unknown-param error suggested it, but the `compare --help` examples show only bare names.
- Wanted: bought-in fixings in review. Review flags each bolt and rod as "no port states a load", but a clamping fastener has no face a load lint will accept. Fix: review should skip bought-in hardware, or a clamp-load port kind.
- Wanted: a catalog bolt above M5. Had to write: `Bolt(name="M8", ..., clearances={...})` with ISO 273 sizes, and `[fits] clearance = "0mm"` to keep wood holes at ISO size. Fix: M6 to M12 in the catalog, and wood-screw and carriage-bolt entries.
- Wanted: a review text for the `explained` item that fits wood. Got: "every screw: its length is at most what it clamps plus the blind hole's depth; every measured web under 2mm and every unfilleted root" (a printed-part rule). Fix: tailor it by process or material.

## Renders

All in `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-review/sessions/sawhorse-1/project/out/`:
- `sawhorse_pair-iso.png`
- `sawhorse_pair-front.png`
- `sawhorse_pair-right.png`
- `sawhorse_pair-top.png`
- `sawhorse_pair-right-section-yz-466mm.png` (the bolts through a leg pair and the beam)
- `sawhorse_pair-right-section-yz-503mm.png` (the tie rod, the rail and its dados)
- `sawhorse_pair-front-section-xz-m472mm.png` (the cheeks beside the beam, the rail and the bolt holes)
- `sawhorse_pair-front-section-xz-m500mm.png` (the beam's centre plane)
- `compare/compare.png` and `compare/compare.md` (the options sheet)