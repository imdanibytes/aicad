# Two-step stool (session step_stool-2): none (hand-made furniture), pine

## Result

- **Builds:** yes. `aicad build parts/step_stool.py --root .../project` gives `ok — 22 checks passed` and an empty diagnostics list in `--json`.
- **Checks passing:** 22/22.
  - 8 `no_interference` checks: each of the three housed boards (lower tread, top tread, rail) against each side, plus top tread against rail and lower tread against rail.
  - Housing depth is at most half the side's thickness, and the sides run at least 10mm below the lowest tread.
  - Two equal rises, and a tread depth of at least 170mm.
  - 4 tipping-angle checks: the stool must tilt 5deg or more before a load at the lower tread's front edge, the top tread's back edge, or the side edge of either tread passes the feet.
  - Feet are flat and at least 50mm long, and the sides splay 4 to 10deg.
  - A 100kg adult at mid-span sags the top tread 0.61mm (limit 1.5mm), and the estimated mass is at most 4kg.
  - Two hand-slot checks, in the tread's own `checks()`.
  - `aicad test <project>` passes: `ok — 1 part passed`.
- **Warnings:** none.
- **Edit->build cycles:** about 14, of which 7 were failures.
  - A check read `.volume` of a feature. The error listed the feature's faces, so I learned checks cannot read measurements.
  - A check multiplied two lengths (`cannot multiply 220mm by 240mm`). I divided by `mm` to get plain numbers.
  - First splayed build: floor cut `invalid-solid, splits the body into 3 pieces`. I had the cut direction wrong. A cut goes against its plane's normal, which I got from `inspect` ("cuts along -z, against its plane's n") and the README's tray example.
  - Second splayed build: `meeting(left, lower) ... 240mm apart`. The sides were placed wrongly. I found the right `turn` (0 for the right side, 180deg for the left) by trying turns and reading `aicad measure bbox`.
  - Third splayed build: `bad-joinery: right and lower meet at 6deg; the wood kit's joints need a square corner`. I wrote the housings out with `meeting()` and `Cut()`, as the `making-joints` skill's "Writing a joint out" section says.
  - A check called a method I had renamed. The `board_length` to `board_width` rename fixed it.
  - I also made one wrong `sed -i` call (macOS syntax), which changed nothing.
- **Skills the final build lists:** `designing-an-object`, `making-joints`.
- **Matches the conventional design:** yes, with one departure explained below. It is a splayed-side kids' step stool: two shaped side boards, two treads and a rail housed in dados, a hand slot, and a wide base. The one departure is that the kit's `wood.dado` could not cut the joints on leaning sides, so I wrote them out. That is a language limit, not an author choice (see Friction).

## Design

**Pieces** (all `process = "none"`, `material = "pine"`, 18mm stock):
- **`left`, `right` (Side/LeftSide):** one 18mm board each, cut to a stepped outline with a 15mm lip above each tread and an arch between two 60mm feet. They lean 6deg, tops inward. One cut (`floor_cut`) makes the four feet flat to the floor. Each joins its neighbours by glued, stopped dados.
- **`lower` (Tread):** top at 225mm, y 40 to 220. It is housed in a dado in each side, stopped at both ends.
- **`upper` (Tread):** top at 450mm, y 220 to 420, with a 120 x 25mm hand slot. It is housed in a dado in each side, open at the front on the side's riser edge and stopped 50mm from the back.
- **`apron` (Apron):** an 18 x 60mm rail under the top tread's back edge, flush with its back. It is housed like the treads and stops racking.
- **Bought in** (docstring bill of materials): PVA D3 glue, felt pads for the feet, water-based lacquer. There are no screws or nails.

The treads and rail have ends cut at 6deg (a trapezoid section), so each housing is a true 6mm dado (a third of the side), as deep at the bottom of the board as at the top. Measured: `bbox(step_stool.dado_upper_r)` is 7.9mm wide, which is 6mm plus the lean over 18mm.

**Options.** The `aicad compare` sheet is `out/compare/compare.md`. Command: `aicad compare parts/step_stool.py --option "straight options/step_stool_straight.py -o heel=50mm" --option "rebated options/step_stool_rebated.py"`.

| Option | Size (mm) | Mass |
|---|---|---|
| Chosen: splayed sides, dados, 15mm lip (`parts/step_stool.py`) | 426.2 x 470 x 466.9 | 3818g |
| Upright sides, `wood.dado` (`options/step_stool_straight.py`) | 360 x 470 x 465 | 3829g |
| Splayed sides, end rebates, no lip (`options/step_stool_rebated.py`) | 426.2 x 470 x 451.9 | 3678g |

- **Upright sides (rejected).** The feet are no wider than the sides, so a load at a tread's side edge is only 18mm from the tipping edge. The stool tilts 4.6deg (lower tread) or 2.3deg (top tread) before it goes over. The chosen design gives 10.5deg and 8.3deg.
- **Rebated treads (rejected).** A loaded board in an end rebate pulls out of it, as `making-joints` says, and with no lip a foot can slide off the edge. It is 140g lighter and lower.
- **Plywood back panel or bottom shelf (rejected).** More weight and a place for a foot to catch.
- The compare's "straight" option is the earlier upright-sided version I built, using `wood.dado`. The "rebated" option subclasses the chosen file, so its rail housing is the same written-out cut as the chosen file's.

**Departures from a skill's convention:**
- `making-joints` shelf-housed uses `wood.dado`. The kit refuses non-square joints, so the housings are `meeting(side, board)` plus `Cut(side, by=...)`, lines 257 to 259 of `parts/step_stool.py`.
- The bottom and back items of `making-joints` do not apply (no box or carcass).

## Check items

- `designing-an-object/intake`: **holds**. The docstring "Intake" block records purpose, load (child 40kg, adult 100kg), plain or fancy, sizes, material, process, tipping and weight constraints, each marked given or assumed. A bill of materials follows it.
- `designing-an-object/options`: **holds**. The docstring lists four options and the chosen one. Where two structures were plausible (dado under a lip against end rebate, and upright against splayed sides), each is modelled and the `aicad compare` numbers are cited in the why (table above, `out/compare/compare.md`).
- `designing-an-object/pieces`: **holds**. Five Parts (left, right, lower, upper, apron), each with `process = "none"` and `material = "pine"` (lines 110, 157 and the Side class), placed by an `Assembly`.
- `designing-an-object/loads`: **holds**. Free-standing object that carries a child.
  - `aicad inspect parts/step_stool.py step_stool.upper.step` gives load -z (down). `step_stool.lower.step` gives the same.
  - `step_stool.left.floor` and `step_stool.right.floor` give load (0.105, 0, 0.995), the floor pushing up in the leaned board's own axes, on the flat feet (2171.9mm² each).
  - The build has no `load-unsupported` or `load-on-brace` warning.
- `designing-an-object/skills-answered`: **holds**. Every item of both skills is answered in this section.
- `designing-an-object/checks-pass`: **holds**. Build ok, 22/22 checks, no diagnostics, and `aicad test` passes. There is no `allow()` anywhere.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. The departures are in Design and in the docstring.
- `making-joints/corner-joint`: **not applicable**. It is not a box or carcass and has no corner. The side-to-tread joints are named housings (dados), written out with `meeting()` and `Cut()` because the sides lean and the kit refuses 6deg. No plain butt is used.
- `making-joints/plywood-corner`: **not applicable**. There is no plywood.
- `making-joints/bottom-groove`: **not applicable**. There is no box or drawer bottom.
- `making-joints/shelf-housed`: **holds**. Both treads and the rail sit in dados in each side. Evidence:
  - `aicad measure ... "bbox(step_stool.dado_upper_r)"` gives a 7.9mm-wide overlap, a uniform 6mm dado.
  - `bbox(step_stool.dado_lower_r)` gives 7.9mm; `bbox(step_stool.dado_apron_l)` gives 12.3mm for the 60mm-tall rail (6mm plus the lean).
  - Check "the sides run 10mm or more below the lowest tread" passes; the sides run 207mm below it.
  - No tread is in an end rebate. The `wood.dado` call itself is replaced by the written-out joint, as noted under Design.
- `making-joints/back-rebated`: **not applicable**. There is no carcass back.
- `making-joints/depth-limit`: **holds**. Check "each housing is at most half the side's thickness deep" passes (housing 6mm, limit 9mm). There is no `bad-joinery` error.
- `making-joints/sliding-lid`: **not applicable**. There is no lid.
- `making-joints/hinged-lid`: **not applicable**. There is no lid.
- `making-joints/front-rail`: **not applicable**. The rail is a rear apron under the tread, not a front rail across a shelf that holds items.

## Measurements

The user gave "top step about 450mm up" and "two-step".
- `aicad measure parts/step_stool.py "bbox(step_stool.upper)" --root .../project` gives min z 432, max z 450mm, so the top tread's top is at 450mm.
- `"bbox(step_stool.lower)"` gives max z 225mm, so the lower tread is at 225mm and the two rises are equal (225 and 225). The treads' fillets make `distance(upper.step, lower.step)` read 225.02mm.
- `"bbox(step_stool)"` gives 426.2 x 470 x 466.9mm, the 466.9 being the side lips. Floor footprint width is 426.2mm.
- `"mass(step_stool)"` gives 3818g.
- Not wobbling: `"bbox(step_stool.left)"` and `"bbox(step_stool.right)"` both give min z 0. `step_stool.left.floor.area` and `step_stool.right.floor.area` are both 2171.9mm², so all four feet lie in one plane.
- Sideways tipping margin: the foot outer edge is x = ±213.1 (`bbox(step_stool)`). The top tread's standing edge is x = ±147.7 (`bbox(step_stool.dado_upper_r)` min x). That is 65mm in, and 42mm for the lower tread (`dado_lower_r` min x 171.4).
- Front and back tipping margins: lower tread front edge y = 40 against the feet at 0 (`bbox(step_stool.lower)`). Top tread back edge y = 420 against the feet at 470 (`bbox(step_stool.upper)`).

## Friction

- Wanted: `wood.dado` for treads housed in leaning (splayed) sides. Had to write: `meeting(side, board)` plus `Cut(side, by=meeting)` per joint, with the board ends cut at the lean. Fix: have the kit accept a non-square corner, or document that splayed legs need the written-out form. The refusal (`meeting at 6deg ... need a square corner`) does point at `meeting()` and `Cut`, but I only found the right form by reading the skill's "Writing a joint out" section.
- Wanted: a leaning side placed from the README's frame rules. Had to write: trial and error with `Datum.frame(normal=(-sin, 0, cos))` and `turn=0` or `180deg`, reading `bbox` each time. My derivation from "u = v x n" predicted a 90deg turn was needed; the actual result needed none. Fix: a worked example of a tilted `Datum.frame` in `aicad help frames`. Placing at a tilt and mirroring a left and right pair (the mirrored outline plus `turn=180deg`) is not documented anywhere.
- Wanted: a floor cut to level the feet of a leaning board. Had to write: a tilted `Datum.frame` and an `Extrude(..., cut=True)`. A cut goes against the plane's normal, so the normal must point up. Fix: `help features` could state the cut direction for `Extrude(cut=True)` on a datum. It is only visible in the `inspect` output.
- Wanted: a `check()` using the model's own mass or volume. Had to write: arithmetic from the params (`estimated_mass_kg`), then confirm with `aicad measure mass(...)`. A `.volume` on a feature in `checks()` fails with a confusing "Extrude has no face 'volume'". Fix: allow `mass()` and `bbox()` inside `checks()`, or say in the skills that checks read params only.
- Wanted: area arithmetic. Had to write: divide every length by `mm` to get floats (`cannot multiply 220mm by 240mm`). Fix: area quantities, or an `.mm` accessor.
- Wanted: a tipping or stability check. Had to write: geometric margin and `atan(margin / height)` checks by hand. No skill covers a free-standing object's tip-over or sideways stability (the `making-joints` carcass note says aicad has no tip-over check). Fix: a skill or a lint.
- Wanted: a stool or step-stool skill. Had to write: its conventions (rises, tread depth, feet, splay) from my own knowledge, marked assumed. `making-joints` covers joints only, and nothing says how deep a tread should be or how the base relates to the load.
- Wanted: a splay and the feet flat to the floor, with one tool. Had to write: a three-feature build (leaning placement, an extra 3mm of outline below the origin, a floor cut). Fix: a placement that tilts about an axis and cuts to the floor.
- Wanted: `aicad inspect` with several targets. Had to write: one call per target. `inspect` takes a single target, and I got `unrecognized arguments`.
- Wanted: `aicad measure "bbox(x).max"`. Got `bad-expression`. Fix: either support property access on `bbox` or document that only the whole `bbox` is returned.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/step_stool-2/project/out/step_stool-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/step_stool-2/project/out/step_stool-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/step_stool-2/project/out/step_stool-top.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/step_stool-2/project/out/step_stool-right.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/step_stool-2/project/out/step_stool-from+x-y+z.png` (the front corner, showing both treads and the open riser)
- Section through the lower tread's two housings: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/step_stool-2/project/out/step_stool-front-section-xz-130mm.png`
- Section through the top tread's two housings: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/step_stool-2/project/out/step_stool-front-section-xz-320mm.png`
- Section through the rail's two housings: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/step_stool-2/project/out/step_stool-front-section-xz-411mm.png`
- Section along the length (treads, rail and dados): `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/step_stool-2/project/out/step_stool-left-section-yz.png`
- Options compare sheet: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/step_stool-2/project/out/compare/compare.png` and `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/step_stool-2/project/out/compare/compare.md`

Project files: `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/step_stool-2/project/parts/step_stool.py`, `project.toml`, `.gitignore`, and `options/step_stool_straight.py` and `options/step_stool_rebated.py` (kept outside `parts/`)."
