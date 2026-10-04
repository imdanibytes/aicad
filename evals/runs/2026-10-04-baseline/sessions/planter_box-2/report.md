# Raised planter (session planter_box-2): none (hand-built woodwork), cedar

## Result

- **Builds:** yes. `aicad build parts/planter_box.py` is ok with no diagnostics at all, so no `deprecated` one. `aicad test` reports "ok — 1 part passed".
- **Checks passing:** 87/87. They are 59 `no_interference` pairs, 9 measured `gap()` checks, 1 `gap()` of each cleat against its wall slat, and `check()`s from the model's numbers:
  - slat sag, bending stress and screw withdrawal under the soil;
  - screw shear on the cleats;
  - screw bite;
  - leg height.
- **Warnings:** none (no lint fired).
- **Edit->build cycles:** about 14. Three were failures:
  1. `ambiguous-part`: the file has several classes, so it needs `__main_part__`.
  2. `unknown-param`: I had given `Post` an `int` param; the diagnostic said params must be `Length`, `Angle` or a catalog type, so I derived the count from `height`.
  3. `bad-feature-args`: the feature name `notch_-1` is not an identifier.

  The other 11 were refinements, none of them failures: cleat and screw sizes, ports, checks, `MirrorPost`, the docstring, and the options file.
- **Skills the final build lists:** `designing-an-object`, `making-joints`.
- **Matches the conventional design:** partially.
  - It is the conventional cedar raised bed: corner posts that extend down as legs, 25 x 100mm slats screwed to the posts, a slatted floor with drainage gaps on cleats, and stainless screws.
  - One departure from `making-joints` (guidance): the floor is slats on cleats, not a bottom in grooves, because a planter floor must drain. The skill's items are all for boxes and carcasses, and nothing covers slatted planters or post-and-slat construction.
  - The corner between wall slats is a `wood.butt` with a stated reason, with the posts, screwed into long grain, holding the corner. This is the post-and-slat convention, not a kit joint (guidance and language: the kit has no post-and-slat joint).
  - Screws are modelled as clearance and pilot holes only. aicad has no screw feature, so the screws are named in the bill of materials.

## Design

Pieces: 30 parts in all, every one cedar (`process = "none"` and `material = "cedar"` from `project.toml`). The numbers below are the final ones.
- 4 posts, 45 x 45 x 500. The lower 100mm is the leg. They stand inside the corners and each is screwed to the slats of both walls it touches. `Post` and `MirrorPost` each take two corners, because a post cannot be turned into its own mirror.
- 8 long-wall slats, 900 x 100 x 25, four per wall. Each slat end takes 2 stainless screws into the post's side grain, through 4.5mm clearance holes and into 2.5mm pilot holes.
- 8 end-wall slats, 350 x 100 x 25. They are screwed to the posts the same way, and the slat ends butt the long slats' inside faces (`wood.butt` with a reason).
- 2 cleats, 758 x 30 x 38, inside the long walls at their bottom edge. Seven screws each go through the lowest long slat.
- 8 floor slats, 100 x 348 x 25. They rest on the cleats, with a screw at each end into each cleat. There are 6mm drainage gaps between them, and the two outer slats are notched round the posts.
- Bought in: 94 x 4 x 50 stainless screws, a landscape-fabric liner, and optional plastic feet or pavers. These are named in the docstring's bill of materials.

Options (full text in the docstring):
- **A, posts and slats (chosen).** Beginner-friendly: square cuts and screws only. The posts are the legs, and drainage is built in.
- **B, a finger-jointed box (`options/planter_boxed.py`, built and compared).** It has four 400mm walls, a 12mm floor in grooves, and four leg blocks. `aicad compare parts/planter_box.py options/planter_boxed.py` gives:
  - A: 30 parts, 13.1kg, 87/87 checks.
  - B: 9 parts, 10.3kg, 10/10 checks.
  - B has fewer parts only because I modelled each wall as one 400mm board. In reality it is a glued-up panel of three boards. B also needs a jig for the finger joints, and its floor has no drainage unless holes are drilled.
- **C, a butt box screwed into end grain.** Not modelled, rejected: the screws pull out.

Where the design departs from a skill's convention:
- `making-joints/bottom-groove`: the floor is on cleats, not grooved, so it can drain.
- `making-joints/corner-joint`: a butt with a reason, held by the posts.
- `designing-an-object` asks for a `compare` to cite when two structures are plausible. I did that with a simplified option B.

Reading of the user's words (assumed, in the docstring):
- 900 x 400 x 400 is the box's outside size, with the legs extra (100mm, overall height 500).
- The soil is 337mm deep over the floor.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's "Intake" lists purpose, size, material, legs, load, rot and burst, plain or fancy, tools and fixings, each marked given or assumed.
- `designing-an-object/options`: **holds**. The docstring lists A, B and C and says why A was chosen. B is modelled in `options/planter_boxed.py`, and `aicad compare parts/planter_box.py options/planter_boxed.py --root project` gives the numbers above.
- `designing-an-object/pieces`: **holds**. One `Part` per board, each with process and material from `project.toml`, placed by `PlanterBox(Assembly)`. `aicad inspect` lists them.
- `designing-an-object/loads`: **holds**.
  - Post feet are `load="up"`.
  - Cleat seats are `load="down"`.
  - Floor slats: soil port `"down"`, underside `"up"`.
  - Slat inside faces (`LowLongSlat` and `LowEndSlat`): `"-y"` and `"+x"`, the soil pushing out.
  - `aicad inspect parts/planter_box.py` shows them, and the build has no `load-unsupported` or `load-on-brace` warning.
- `designing-an-object/skills-answered`: **holds**. This report answers every item of both skills.
- `designing-an-object/checks-pass`: **holds**. The build is ok, 87/87 checks pass, and there are no warnings and no `allow()`.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The Design section and the docstring name the departures.
- `making-joints/corner-joint`: **holds, with a departure**.
  - The 16 corners are `wood.butt(end_slat, long_slat, reason="...")`, named `corner_<end>_<side>_<i>`, each with a reason.
  - The posts, screwed into long grain through both slats, hold the corner. It is not a finger joint, rebate or mitre.
- `making-joints/plywood-corner`: **not applicable**. It is solid cedar, with no plywood.
- `making-joints/bottom-groove`: **does not hold, by design**. The floor is 8 slats on two cleats with 6mm drainage gaps, screwed down.
  - A grooved solid bottom would not drain, and a planter's floor must.
  - Evidence: `gap(floor_i.side_b, floor_i+1.side_a, at_least=5mm, at_most=8mm)`, 7 checks, each measures 6mm.
- `making-joints/shelf-housed`: **holds, on a named support**. The loaded floor rests on the two cleats, screwed through the lowest wall slat. It is not in a dado.
  - `no_interference(floor_i, cleat_*)` passes.
  - Cleat screw shear is 126N against a 300N typical limit (`check "each cleat screw takes less than 300N of the soil's 180kg in shear"`).
  - The walls run 63mm past the floor's top.
- `making-joints/back-rebated`: **not applicable**. There is no back panel.
- `making-joints/depth-limit`: **holds**. The only kit calls are `wood.butt`, which cuts nothing, and the build has no `bad-joinery` diagnostic.
- `making-joints/sliding-lid`: **not applicable**. No lid.
- `making-joints/hinged-lid`: **not applicable**. No lid.
- `making-joints/front-rail`: **not applicable**. No rail.

## Measurements

- 900 long, 400 wide, 500 to the ground: `aicad measure parts/planter_box.py "bbox(planter_box)"` gives size (900mm, 400mm, 500mm), x from -450 to 450 and y from -200 to 200.
- 400 deep: `"bbox(planter_box.front_0)"` has z from 100 to 200 and `"bbox(planter_box.front_3)"` has z from 400 to 500, so the walls run z = 100 to 500, 400mm tall.
- Legs, 100mm: the walls' lowest edge is z=100 (`front_0` min z) and `"bbox(planter_box.posts[0])"` has z from 0 to 500.
- Soil depth: `"distance(planter_box.floor_1.soil, planter_box.front_3.board.end)"` = 337.001mm.
- Wall thickness: `"bbox(planter_box.right_0)"` gives x from 425 to 450, 25mm.
- Hole sizes: `"planter_box.front_1.post_screws.wall.diameter"` = 4.5mm. `"planter_box.posts[0].end_pilots.wall.diameter"` and `"planter_box.cleat_front.floor_pilots.wall.diameter"` = 2.5mm.
- `"mass(planter_box)"` = 13123.3g.

## Friction

- Wanted: counts and flags as part params (`rows: int`, `cleat: bool`, `notch: int`). Had to write: Length-valued flags, subclasses (`LowLongSlat`, `LowEndSlat`), and `int(round(height / SLAT_W))` inside `build()`. Fix: allow int and bool params. The diagnostic text was good, but a sign flag stored as `+1mm` or `-1mm` is a hack.
- Wanted: one corner post pattern for all four corners. Had to write: `Post` and `MirrorPost` (the face holes swapped), because a rotation cannot make the mirror image. Fix: a `.mirror` placement (making-joints' decisions.md already lists it as "Later"), or a way to set `Holes` per placed instance.
- Wanted: a wood screw. Had to write: `Bolt(name="WOOD_4x50", d=4mm, head_d=8mm, head_h=3mm, nut_af=0mm, nut_h=0mm, clearances={...})` with meaningless nut numbers, and a pilot hole as `0.625 * SCREW.d`, which is not in the catalog. Fix: catalog wood screws (#8 and #10, with their pilot, clearance and countersink sizes), or `Bolt` taking `nut_af` and `nut_h` as optional.
- Wanted: the stated strength numbers for cedar and screws. Had to write: modulus 7.7 GPa, working stress 7 MPa, withdrawal 4.3 N/mm, shear 300N and K0=0.5, all from memory and labelled typical. No skill gave them. Fix: a numbers table for common woods and wood screws, and a "retaining wall or planter" section in making-joints.
- Wanted: cedar built in. Had to write: `[materials.cedar] density = "0.35g/cm3"` in `project.toml`. The skill listing says `making-joints` matches 10 woods, so a cedar project gets it only through a `wood.` kit call. Fix: add cedar, redwood and larch to the built-in woods and to the skill's match list.
- Wanted: `clearance(SCREW)` to give the screw's plain ISO 273 size. Had to write: `[fits] clearance = "0mm"` in `project.toml`. The default adds 0.3mm for a printer, and this appears only in `fitting-parts`, which my build did not list. Fix: mention it in README's woodwork example, or default to 0 when the process is `none`.
- Wanted: a Check item for a slatted or post-and-slat box, such as a planter, garden bed or crate. Had to write: my own checks. `making-joints` assumes a grooved bottom and kit-cut corners, and nothing mentions soil, drainage or legs. Fix: a "slatted box and legs" section, with `wood.butt` explained for a post-and-slat corner.
- Wanted: `wood.butt` for the slat-to-post screwed joint. Had to write: nothing modelled except the holes. The kit says "the end over at least half its area", so it fits ends, not a face against a post's side. I used it only for slat-end to slat-face. Fix: a kit joint, or a note on how to name a screwed face joint.
- Wanted: to name a feature `notch_-1` in a loop. Had to write: explicit `notch_a` and `notch_b`. Fix: the same diagnostic is fine, but README could say names must be identifiers.
- Wanted: `at_each` on a part that gets a different hole pattern or port per instance. Had to write: two classes and `Pose(turn=)` per corner. Fix: per-instance overrides, or a worked example.

## Renders

All under `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/planter_box-2/project/out/`:
- `planter_box-iso.png`
- `planter_box-front.png`
- `planter_box-iso-section-xy-130mm.png` (through the long-wall screws at the corners)
- `planter_box-iso-section-xy-115mm.png` (through the end-wall screws)
- `planter_box-iso-section-yz-53mm.png` (through a floor slat and its cleat screws)
- `planter_box-iso-section-yz.png`
- `planter_box-iso-section-xz.png`
- `compare/compare.png` and `compare/compare.md` (option A against option B)

Code: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/planter_box-2/project/parts/planter_box.py`, with `project.toml` and `.gitignore` (exactly `out/` and `.aicad/`) beside it, and `options/planter_boxed.py` for option B.