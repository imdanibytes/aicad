# Sawhorses, a pair (session sawhorse-1): none (furniture), pine

## Result

- **Builds:** yes. `aicad build parts/sawhorse.py` gives "ok — 31 checks passed", no warnings and no `deprecated` diagnostic.
- **Checks passing:** 31/31.
  - `aicad test` passes.
  - `aicad test --strict` ends with "0 of 10 checks never fail" and no `check-never-fails` warning.
  - Each horse has 12 checks: 7 `no_interference` (every leg against the top, the two legs of each pair, each spreader against its legs) and 5 strength and stability checks.
  - The pair adds 1 `no_interference(near, far)`.
  - The 5 strength and stability checks are:
    - top bending within 7MPa under 100kg × 1.5;
    - top sag under 1/300 of the span;
    - shoulder bearing across the grain within 2.5MPa;
    - the top reaches no further than the feet along its length;
    - the feet are at least 0.7 × 700mm wide across.
- **Warnings:** none.
- **Edit->build cycles:** about 8.
  - A `Loft` prototype raised `TypeError: must be real number, not Quantity`. I found the fix by writing `self.lat / deg` and building again.
  - `Holes(...).through(Datum)` raised `bad-feature-args`. I replaced it with horizontal drill tools cut by `Cut`.
  - The first full build raised `no-effect`: the spreader pilot tool did not reach the spreader. I lengthened the screws (5×75 through the leg into the spreader end) and made each pilot a screw length less 5mm.
  - The option file raised `import-error` (`No module named 'sawhorse'`). The enclosure example showed `from parts.pcb import ...`.
  - `at_each() needs at least one pose` came from an empty ear-screw list in the flat option. I guarded it with `if ear:`.
  - `--strict` warned `check-never-fails` on the feet-width check, because it scaled with height. I held it to the user's 700mm instead.
  - A few more cycles were doc and check edits, with no failures.
- **Skills the final build lists:** designing-an-object, making-joints.
- **Matches the conventional design:** yes. It has a top beam, four legs splayed both ways, and a spreader across each pair of legs. The one departure is that the legs are notched round the top (a saddle) rather than butted under it.

## Design

**The pieces of one horse** (the pair is two identical horses, 800mm apart, in `SawhorsePair`). All are pine and `process = "none"`.
- **top:** a 2x4 on edge (38 wide, 89 deep), 1000mm long.
  - It sits in the legs' saddle notches, which are shoulders under it and ears up its sides.
  - Two 5×50 screws per leg through the ear into the top, with glue (8 per horse).
- **4 legs:** 2x4, splayed 18° across and 10° along (assumed).
  - Each leg is a `Loft` of two level 38 × 89 sections, so both ends are cut level.
  - The notch is written out with `meeting(leg, top)` and `Cut`. The kit has no saddle.
  - Each leg's ear takes two screws into the top, glued.
- **2 spreaders:** a 2x4 on edge, 200mm above the floor, across each pair of legs.
  - The ends are scribed to the legs' inner faces with `Cut(spreader, by=leg)`.
  - Two 5×75 screws per leg through the leg into the spreader's end, with glue (8 per horse).
- **Holes** (a custom `Bolt` for the deck screw):
  - a 5.5mm clearance hole in the leg;
  - a 3.5mm pilot (70% of the 5mm thread) in the top or the spreader.

**Options**, from `aicad compare parts/sawhorse.py --option "flat options/sawhorse_flat.py"`:

| | Size | Mass | Checks | Top |
|---|---|---|---|---|
| A, chosen: top on edge, legs notched round it | 1019.95 × 1294.96 × 700mm | 15.7kg | 31/31 | 5.1MPa, 0.5mm sag |
| B: top laid flat (89 wide, 38 deep) on the legs' square-cut tops | 1023.83 × 1310.1 × 700mm | 16.2kg | 27/31 | 12.0MPa against 7 allowed, 2.9mm sag against 2.3 |

- **Parts:** both have 14 parts.
- **Why A:** its section modulus is 50.2 cm³ against 21.4 cm³ for B.
- **Where B lives:** `options/sawhorse_flat.py`, kept out of `parts/` because it fails two checks and `aicad test` builds every file there.
- **Not modelled:**
  - C, a folding horse. The user asked for no folding.
  - D, a diagonal brace along the length. The rake of the legs replaces it.

**Departures from a skill's convention:**
- No kit joint is used. `making-joints` covers boxes and carcasses, and a sawhorse has neither. The saddle and the scribed spreader are written out with `meeting` and `Cut`.
- `fitting-parts` is not listed, because the screw holes are `Tool` cuts and not hardware ports. The holes are still sized from a custom `Bolt` (`SCREW.clearances["normal"]`, `PILOT = SCREW.d * 0.7`).
- The legs are oblique prisms, so their section is skewed about 2.6° out of square (stated in the docstring).
- Strength is not measured by aicad. The beam, sag, bearing and tip rules are `check()`s of the model's own numbers.
- The numbers behind them are assumed and marked so in the docstring:
  - pine E = 9GPa;
  - 7MPa allowable in bending;
  - 2.5MPa across the grain;
  - 100kg × 1.5 on one horse at midspan.

## Check items

- `designing-an-object/intake`: **holds**. The docstring of `parts/sawhorse.py` has an "Intake:" list marking each line given or assumed: purpose, load, height, timber, stability, finish, length of top, horse spacing, tools and fixings.
- `designing-an-object/options`: **holds**.
  - The docstring lists A (chosen), B, C and D with the reasons.
  - A and B are both modelled. `aicad compare parts/sawhorse.py --option "flat options/sawhorse_flat.py"` gives 31/31 against 27/31, 15.7kg against 16.2kg, and B fails the bending and sag checks.
- `designing-an-object/pieces`: **holds**.
  - One Part per piece: `Top`, `LegPP/PM/MP/MM`, `Spreader`.
  - Each is pine and inherits `process = "none"` from `project.toml`.
  - `Horse` and `SawhorsePair` are assemblies, placed with `.at()`.
  - The deck screws and glue are bought in and named in the docstring's bill of materials.
- `designing-an-object/loads`: **holds**.
  - Ports from `aicad inspect`:
    - `top.upper` is `load -z (down)`;
    - `top.under` is `load +z (up)`;
    - each leg's `foot` is `load +z (up)`.
  - The build has no `load-unsupported`, `load-on-brace` or `port-obstructed` warning.
  - A free-standing horse needs no more.
- `designing-an-object/skills-answered`: **holds**. Every item of both skills is answered below.
- `designing-an-object/checks-pass`: **holds**. The build is ok with 31/31 checks and no warnings; `aicad test .` and `aicad test . --strict` both pass.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. This report and the docstring say where the design departs from a skill's convention.
- `making-joints/corner-joint`: **not applicable**. There is no box or carcass corner. The leg-to-top joint is a written-out saddle (`meeting` plus `Cut`, `saddle_*` and `notch_*`), and the spreader is scribed to the legs.
- `making-joints/plywood-corner`: **not applicable**. There is no plywood.
- `making-joints/bottom-groove`: **not applicable**. There is no box or drawer.
- `making-joints/shelf-housed`: **not applicable**. There is no shelf or carcass.
- `making-joints/back-rebated`: **not applicable**. There is no carcass back.
- `making-joints/depth-limit`: **holds**. The build has no `bad-joinery` error; no kit dado, groove or rebate is used.
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid or hinge, and the horse does not fold.
- `making-joints/front-rail`: **not applicable**. There is no rail.

## Measurements

- **Height about 700mm** (given): `aicad measure parts/sawhorse.py "bbox(sawhorse_pair.near.top)" --root .` gives `min z 611mm, max z 700mm, size (1000, 38, 89)`. `bbox(sawhorse_pair.near)` and `bbox(sawhorse_pair)` both give max z 700mm. The feet are at z = 0: `bbox(sawhorse_pair.near.leg_pp)` min z = 0.
- **Footprint:**
  - `bbox(sawhorse_pair.near)` gives size (1019.95, 494.96, 700)mm. The feet are 495mm wide across and 1020mm along, against the top's 1000mm.
  - `bbox(sawhorse_pair)` gives size (1019.95, 1294.96, 700)mm.
- **Mass:** `mass(sawhorse_pair)` = 15692g, about 7.8kg a horse.
- **Spacing:** the near and far tops' centres are at y = -400 and +400mm (`sawhorse_pair.near.top.upper.center` = (0, -400, 700)).
- **Load and stability:**
  - Not wobbling or folding is covered by the 5 strength and stability checks, which pass.
  - There is no hinge, so the horse does not fold.
  - The feet are 495mm wide against 490mm required.
  - The top's 1000mm is within the feet's 1019.95mm along x.
- **Sensitivity:** setting `splay=16.2deg`, `legs_at=315mm` or `rake=9deg` on `sawhorse_pair.near` makes the feet-width or end-overhang check fail, so those checks do discriminate.

## Friction

- Wanted: an angled hole or screw (a placement turned about y, or a hole along a face's normal from a datum). Had to write: a `Tool` (`Drill`) along +y, placed with `Pose(x, y, z, turn)` and cut with `Cut`; `Holes.through(Datum)` is refused with `bad-feature-args`. Fix: let `Holes.through` take a `Datum.frame`, or give `.at()` a tilt.
- Wanted: legs tilted both ways, a saddle notch, and a spreader scribed to a tilted face. Had to write: a two-section `Loft` and `meeting` plus `Cut`, with the oblique-prism skew (about 2.6°) noted. Fix: a tilted placement or a mitre/bevel feature, and a `wood.saddle` or `wood.notch` kit call for a beam on a leg.
- Wanted: the project's params perturbed by `--strict` to reach `splay` and `rake`. Had to write: the check's numbers tied to `height` and `length`, because only the first 24 rebuilds (12 params) are run and nested parts (every leg's `wide`, `thick`, `run`, `rise`, and the tools' `d` and `depth`) crowd the list. The `not perturbed:` line lists about 100 params. Fix: perturb only the root assembly's params, or let `--strict-rebuilds` default higher, and say in the `--help` that the cap truncates.
- Wanted: an option file that builds but fails a check, kept beside the part. Had to write: `options/sawhorse_flat.py`, outside `parts/`, because `aicad test` builds every `parts/*.py`. The skill only says an option that cannot build stays out of `parts/`. Fix: say in the skill that an option that fails a check also stays out of `parts/`.
- Wanted: how files in `parts/` import each other. Had to write: `from parts.sawhorse import ...`, found only in the enclosure example; the README just says "plain imports between files". Fix: write the `from parts.x import` form in the README.
- Wanted: a catalog wood screw. Had to write: a custom `Bolt(..., nut_af=0*mm, nut_h=0*mm, clearances=...)` for a 5×50 deck screw, and `[fits] clearance = "0mm"` in `project.toml`. The catalog stops at M5. Fix: add wood screws (`catalog "wood screw"` finds none).
- Wanted: `-o` paths for nested params. Had to write: the full path (`sawhorse_pair.near.splay`); `near.splay` is refused with `unknown-param`. The error did name the right path.
- Wanted: `mounting-and-bracing` not to appear in the Check list while the build had an error. Had to write: nothing; it listed itself ("load across ...") on the failed first build and went away once the build was ok. Fix: the skill matcher should not list it for loads that square into their faces, even with a build error.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-1/project/out/sawhorse_pair-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-1/project/out/sawhorse_pair-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-1/project/out/sawhorse_pair-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-1/project/out/sawhorse_pair.near-right-section-yz-357mm.png` (the saddle: the top housed between the legs' ears and shoulders)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-1/project/out/sawhorse_pair.near-right-section-yz-422mm.png` (the spreader scribed to the legs)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-1/project/out/sawhorse_pair.near-top-section-xy-624mm.png` (the ear screws into the top, +y legs)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-1/project/out/sawhorse_pair.near-top-section-xy-639mm.png` (the ear screws into the top, -y legs)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-1/project/out/sawhorse_pair.near-top-section-xy-240mm.png` (the spreader level)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-05-strict/sessions/sawhorse-1/project/out/compare/compare.png` and `compare.md` (A against B)