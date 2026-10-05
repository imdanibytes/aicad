# Sawhorse pair (session sawhorse-1): none (hand-built carpentry), pine

## Result

- **Builds:** yes. `aicad build parts/sawhorse.py --root .` gives "ok — 88 checks passed", no diagnostics and no `deprecated`. `aicad test .` gives "ok — 2 parts passed" (parts/sawhorse.py with 88 checks, parts/sawhorse_edge_beam.py with 66).
- **Checks passing:** 88/88. They are:
  - 42 `no_interference` pairs among the 7 timber pieces of each horse.
  - Per horse, 4 `gap(leg.head, cap.underside, at_most=0.01mm)`, showing each leg head bears under the cap.
  - For the pair, 2 `gap(floor.top, horse.top)` for the 700mm height and 8 `gap(foot, floor.top, at_most=0.01mm)` for the four feet.
  - Computed checks, run for each horse:
    - housing depth is T/3 to T/2;
    - beam bending 4.0 N/mm² against the allowable 6.0 (1.0 kN person at mid-span of 800mm; allowable from the NDS table, SPF No.2);
    - cap bearing on a leg head 0.07 N/mm² against 2.9 across the grain;
    - leg slenderness 18 against 50 (NDS 3.7.1.4);
    - cut list: three 721mm legs fit one 8ft 2x4;
    - stance across the beam: feet at 225mm, at least H·tan15 = 188mm;
    - stance along the beam: feet reach 562mm, past the beam end at 500mm.
  - I checked the stance check can fail: `-o sawhorses.near.across=8deg` fails it (139mm against 188mm).
- **Warnings:** none (no lints, no `allow()` anywhere).
- **Edit->build cycles:** about 12 on `parts/sawhorse.py`. The failures and how each was found:
  1. Legs came out misoriented. The first build did not fail, but the render and `aicad inspect` of the stock's face normals showed the wide face wrong. My roll (`turn`) formula assumed the wrong default frame. For a near-vertical `normal` the frame's v is +y, not +z projected, so `turn` is not needed.
  2. `bad-joinery` from `wood.butt(cap, leg)`. The kit measured the tilted leg's "end" as 8% of its bounding box. I dropped the butt and bear the head with `gap(leg.head, cap.underside)`.
  3. `no-effect` on the screw `Holes(...).through(face)`. I probed with a one-hole subclass and `measure`, and found the face-centre offsets did not map to where I assumed. I replaced them with cylinder `Extrude(cut=True)` cuts from a `Datum.frame` on the face, placed from the leg's computed geometry.
  4. `gap()` cannot name a nested child's port. The error said to declare ports on the child, so I forwarded `top` and `foot_*` ports on `Horse`.
  - Scratch probes (not in the project) hit the same kind of failures: a cut running against its plane's normal, an inline datum (`unassigned-feature`), and a cut that only grazes the body (`no-effect`).
- **Skills the final build lists:** designing-an-object, making-joints. (An early build of a lone leg also listed mounting-and-bracing; the final build does not.)
- **Matches the conventional design:** partially. It has the conventional structure, in 2x4 only. Each horse is a 1000mm beam, four legs splayed 15° across the beam and 10° along it with both ends cut flat, a notch (housing) in the beam at each leg head, and a spreader across each leg pair at 300mm.
  - Gaps against the conventional designs (Fine Homebuilding, Family Handyman and others):
    - Author: no gusset or knee brace, only the spreaders. D (plywood gussets) was left out because the user said 2x4.
    - Author: no pilot holes in the web or tie ends are modelled. Only the shank holes in the leg and cap are.
    - Language: aicad has no placement by arbitrary rotation, and the wood kit's joints assume square-meeting boards. The legs are therefore built in the horse's own axes on a tilted `Datum.frame`, and the leg-to-beam and tie-to-leg joints are written out as `Cut(target, by=meeting(...))`.
    - Guidance: no skill covers splayed or trestle furniture or structural checks. All the numbers come from the web.

## Design

Pieces, per horse. Every part declares `process = "none"` and its material; the two horses are placed by `Sawhorses`, 1200mm apart, on a context floor:
- `Cap`: pine, one 2x4 laid flat (1000 × 88.9 × 38.1mm). The board across rests on it. Glued and screwed down onto the web (`wood.butt(cap, web, reason=...)`), with 5 shank holes for #10 screws.
- `Web`: pine, one 2x4 on edge under the cap. It is notched at each leg head: `Cut(web, by=meeting(web, leg))`, so the notch is the leg's slanted shape, about 12.7mm deep at the head and 14.8mm at the worst corner.
- 4 `Leg`s: pine 2x4s, each a tilted `Extrude` trimmed by a floor cut and a ceiling cut.
  - Each leg bears flat under the cap through its head and stands flat on the floor.
  - Each has 3 #10 shank holes near the head and 2 at the tie's height.
  - Ports: `head` with `load="down"` and `foot` with `load="up"`.
- 2 `Tie`s: pine 2x4 spreaders laid flat at 300mm, one per leg pair, 242mm long with ends bevelled to the legs' inner faces. Each end is housed in the leg by `Cut(leg, by=meeting(leg, tie))`.
- `Floor`: a concrete slab (`[materials.concrete]` in project.toml), context only, not made.
- Bought-in and not modelled as parts: exterior wood glue and #10 screws, 24 × 3in in the legs, 10 × 2½in in the caps and 8 × 2½in in the ties, per pair. The shank holes are modelled with a custom `SCREW_10 = Bolt(...)` and `clearance()`.

Options:
- A, the chosen T beam: cap over web, legs housed in the web and bearing under the cap, spreaders.
- B, a plain 2x4 on edge with no cap, legs housed in its faces, built in `parts/sawhorse_edge_beam.py` and compared.
  - `aicad compare parts/sawhorse.py --option "edge parts/sawhorse_edge_beam.py"` gives A: 17 parts, 88/88 checks, no lints; B: 15 parts, 66/66, no lints.
  - `mass(near)` is 9609g for A against 8123g for B, so the cap costs 1.49kg.
  - B has no cap-to-web butt, leg heads at 700mm instead of 661.9mm, and spreaders 10mm longer.
  - The board rests on B's 38.1mm edge, against A's 88.9mm face.
  - A's four head-bearing `gap()` checks have nothing to measure in B.
  - I chose A for the bearing, the wider seat and the seat for the board, at the price of 1.5kg and two more pieces.
- C, a 2x6 beam: not 2x4 stock, not modelled.
- D, plywood gussets: the user said 2x4, not modelled.

Departures:
- `making-joints` is for boards that meet square (box and carcass corners). The splayed joints are written out with `meeting`/`Cut`, not the kit's `finger_joint`, `dado` and so on.
- The kit's `wood.dado_depth` (T/3 = 12.7mm) is used as the housing depth, with a `check()` that it is within T/3 to T/2.
- Pair spacing (1200mm), person load (1.0kN, 100kg) and the 1000mm beam length are assumed and marked so in the docstring.

## Check items

designing-an-object:
- `designing-an-object/intake`: **holds**. The docstring's "Intake" section records purpose, load, height, plain or fancy, material, tools, fixed-not-folding, length and outdoor use. Each is marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists A to D and the choice. A and B are both modelled, and the why cites the `aicad compare` numbers above.
- `designing-an-object/pieces`: **holds**. One Part per physical piece (Cap, Web, Leg ×4, Tie ×2, Floor as context). Each declares `process = "none"` and its material. `aicad inspect` shows 16 parts "(own)". `Horse` and `Sawhorses` are assemblies that place them.
- `designing-an-object/loads`: **holds**. These ports state `load=`:
  - Cap `top` is `"down"` (the board across presses down) and `underside` is `"up"`.
  - Each leg `head` is `"down"` and `foot` is `"up"`.
  - Floor `top` is `"down"`.
  - `Horse` forwards `top` and `foot_pp/pn/np/nn`.
  - `aicad inspect` lists them, and the build has no `load-unsupported` or other load warnings. There are no hole-pattern ports.
- `designing-an-object/skills-answered`: **holds**. Every item of designing-an-object and making-joints is answered here.
- `designing-an-object/checks-pass`: **holds**. `aicad build` gives ok with 88 checks passed and no warnings. `aicad test .` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. See Design ("Departures") and the docstring's last paragraph.

making-joints:
- `making-joints/corner-joint`: **not applicable**. There is no box or carcass corner. The nearest joints are the leg-to-web housings and tie-to-leg housings, written out with `meeting`/`Cut`, and the cap-to-web `wood.butt` carries a reason (long grain on long grain, glued and screwed).
- `making-joints/plywood-corner`: **not applicable**. No plywood is used.
- `making-joints/bottom-groove`: **not applicable**. There is no box or drawer bottom.
- `making-joints/shelf-housed`: **not applicable**. There is no shelf. The ties are spreaders, and their ends are housed 12.7mm in the legs, as the tie-to-leg housing above says.
- `making-joints/back-rebated`: **not applicable**. There is no carcass back.
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error. The check "each housing is a third to a half of the thickness it is cut in" passes. Measured: `measure parts/sawhorse.py "bbox(near.m_pp)"` gives a 14.77mm y-extent for the web notch, under the 19.05mm half-web.
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid.
- `making-joints/front-rail`: **not applicable**. There is no rail or shelf item.

## Measurements

- Height given as about 700mm:
  - `aicad measure parts/sawhorse.py "distance(floor.top, near.top)"` = 700mm.
  - `aicad measure parts/sawhorse.py "distance(floor.top, far.top)"` = 700mm.
  - `aicad measure parts/sawhorse.py "bbox(near)"` has a z-extent of 700mm (size 1123.69 × 450.356 × 700).
  - The checks `gap(floor.top, near.top)` and `gap(floor.top, far.top)` are in the build.
- Timber given as "2x4":
  - `aicad measure parts/sawhorse.py "bbox(far.cap)"` = 1000 × 88.9 × 38.1mm.
  - `aicad measure parts/sawhorse.py "bbox(near.web)"` = 1000 × 38.1 × 88.9mm.
  - `aicad measure parts/sawhorse.py "bbox(near.tie_p)"` = 88.9 × 242.25 × 38.1mm.
- Not wobbling:
  - The 8 foot-to-floor gaps are 0mm (`gap(near.foot_pp, floor.top)` and the others).
  - `aicad measure parts/sawhorse.py "bbox(near)"` shows the stance: feet at ±225mm across and ±562mm along, with the beam end at 500mm.
- Taking the user's weight:
  - The beam-bending, cap-bearing and leg-slenderness checks above are computed from the model, with stresses and allowables from the NDS table. 1.0kN at mid-span gives 4.0 N/mm² against 6.0.
- Mass: `aicad measure parts/sawhorse.py "mass(near)"` = 9609g, so about 19kg for the pair.
- Pair spacing: `aicad measure parts/sawhorse.py "distance(near.top, far.top)"` = 1111.1mm (the two caps' nearest edges; the horses are 1200mm apart centre to centre).

## Friction

Wanted: a wood screw (#10) from the hardware catalog to size its holes.
Had to write: a custom `Bolt(name="#10", d=4.83, head_d=9.5, head_h=3.5, nut_af=0, nut_h=0, clearances={...})`. The head and nut numbers are placeholders, and the 5.0mm clearance comes from a web chart (https://www.diydata.com/carpentry/screw-holes/wood-screw-holes.php).
Fix: add wood screws (US gauges and metric wood-screw sizes) to the catalog with clearance and pilot hole sizes.

Wanted: to place a part tilted, with a compound angle (leg splay about two axes).
Had to write: each leg built in the horse's own axes, as an `Extrude` on a tilted `Datum.frame(normal=(x, y, z))` with computed numbers, trimmed by two cuts.
Fix: a tilted placement for parts (rotate about an arbitrary axis) with ports that follow, and an example of one.

Wanted: roll a `Datum.frame` to a known orientation (the `turn` for a tilted `normal`).
Had to write: trial and error with `aicad inspect` of the frame. Both `aicad help frames` and the README say v is "+z projected onto the face, or +y when n is along z", but for a leg 17.8° off vertical the frame's v was already +y and u already along the wide face.
Fix: say in `aicad help frames` where "along z" stops, or give the exact rule for the default u and v.

Wanted: a joint call for a slanted housing and bearing, such as `wood.dado` or `wood.butt` on a tilted leg.
Had to write: `wood.butt(cap, leg)` is refused (bad-joinery, "8% of leg_pp's end"), because the kit measures the tilted leg's end from its bounding box. I used `meeting` and `Cut` for the housings and `gap()` for the bearing.
Fix: let the kit read ends and thickness from a tilted board's own axes, or say in `making-joints` that it is for square-meeting boards and show a splayed-leg joint.

Wanted: `Holes(...).through(face)` at a place near the end of a trimmed, slanted face.
Had to write: cylinder cuts from a datum placed with computed coordinates. The (u, v) origin of a face is its area centroid, which is not at mid-height on a trimmed, slanted face, and I only found this by probing with `measure`.
Fix: a Holes offset measured from a named edge of the face, or from a datum.

Wanted: `Extrude(cut=True)` direction and its new face, to cut the floor and ceiling ends of a leg.
Had to write: probing on a scratch file. The cut runs against the plane's n, and the new face is the cut's `end` only when the cut starts away from the body. A cut that only grazes the body is `no-effect`.
Fix: document in the README's feature table which end of a cut is the new face, with a "trim a part to a plane" idiom.

Wanted: `gap(floor.top, horse.cap.top)` across nested assemblies.
Had to write: forwarding ports `top` and `foot_*` on `Horse`, because a check may only name its own faces or a direct child's ports.
Fix: allow dotted paths into grandchildren in checks.

Wanted: a tip-over or stability check, or a simple beam-stress check.
Had to write: plain Python in `checks()` (stance from the leg geometry I compute, bending from M/Z). aicad has no structural checks.
Fix: either document the stance and stress checks as out of scope, or provide `centre_of_mass_inside_footprint` and `beam_stress` helpers.

Wanted: a mass or size in `aicad compare` that ignores a context part.
Had to write: it counted the 2.4g/cm³ floor slab in "mass" and "size" (3000 × 3000mm), so I measured `mass(near)` separately.
Fix: a context part flag (or a Tool-like kind) that compare, mass and the bbox leave out.

Wanted (web, did not find): a standard for sawhorse capacity or dimensions (ANSI, ASTM or OSHA). Only OSHA horse scaffolds (light duty 25 lb/ft², 2x4 bearers) turned up, not applicable to a sawhorse. Also not found:
- the plan sites' full text: the Instructables pages returned a title only, Ana White returned 402 and myoutdoorplans returned 403;
- a consistent compound-angle convention: the sources give 10°, 13°, 15° and 17° (the circuitousroot post, Fine Homebuilding and others), so 15° across and 10° along are my choice;
- a published allowable load for a 2x4 sawhorse, so the checks use NDS design values for SPF No.2 (Table 4A) and a 1.0kN person that I assumed.

## Renders

All under `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-web/sessions/sawhorse-1/project/out/`:
- `sawhorses-iso.png`
- `sawhorses-front.png`
- `sawhorses.near-iso.png`
- `sawhorses.near-along-x.png`
- `sawhorses.near-along-y.png`
- `sawhorses.near-along-x-section-yz-400mm.png` (section through the leg-web housing at the leg heads)
- `sawhorses.near-along-x-section-yz.png` (yz:0, the T beam cross-section, cap over web)
- `sawhorses.near-along-x-section-yz-463.8mm.png` (through the tie, whose ends are housed in the legs)
- `sawhorses.near-along-y-section-xz-m600mm.png` (the horse's own centre plane, showing the cap's 5 screw holes and the ties)
- `compare/compare.png`, `compare/compare.md`, `compare/sawhorse-iso.png`, `compare/edge-iso.png` (option A against B)

Files in the project: `project.toml`, `.gitignore`, `parts/sawhorse.py` (main part) and `parts/sawhorse_edge_beam.py` (option B, builds). `out/` and `.aicad/` are the only other entries, and both are gitignored.