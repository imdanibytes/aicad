# aicad: matched holes, and the router's top level as steps

**Date:** 2026-10-29. **Status:** draft (phase 2 of `2026-10-29-aicad-step-by-step-design.md`, its carry-over
"matched holes"). **OCCT block:** 510-519 (phase 1 used none).

**Asked for (Daniel, 2026-10-28):** an assembly that reads as steps: "attach rail through left holes". Phase 1 gave
`attach()`, lists and `facing()`. The router still reads as coordinates, and the audit found why: its base plate
drills every mating part's holes from that part's placement constants, so the placement is written twice.

## 1. The problem

`Base.build()` (`examples/router/parts/router.py:797`) drills twelve hole groups. Ten of them are another part's
holes seen from below, positioned from that part's placement constants:

| Base group | holes | spec | mates with | its placement | the mate's holes today |
|---|---|---|---|---|---|
| `y_taps` | 8 | `hole.tapped(M5)` through | Y stage's bed floor (`Bed.mount_taps`) | `Y_MOUNTS`, ±60 | a `Holes` in `Bed`, not exported past `YStage` |
| `bracket_taps_{l,r}{0,1}` | 4 x 2 | `tap(M5, 10mm)` | `FootBracket.down` (two patterns of 2) | `UP_L/UP_R ∓ 26`, `BRACKET_Y ± 12` | `Holes`, no port |
| `tray_taps` | 4 | `hole.tapped(M4)` through | `ControllerTray.screws` | `TRAY_AT` ± (42, 55) | `Holes`, no port |
| `drv_taps_{y,z,x}` | 4 x 3 | `tap(M3, 8mm)` | `StepperDriver.mount` | `DRIVERS`, `DRIVER_X`, (12.45/-10.05, ±56) | port `mount` (`hardware=M3`) |
| `panel_holes` | 2 | `clearance(M5, counterbore)` from under | `PsuPanel`'s bottom-edge taps | `PANEL_X`, `PSU_Y + PANEL_FIX` | a `Holes`, no port |
| `psu24_holes` | 2 | `clearance(M3, cbore)` from under | LRS-50-24 `mount` | `PSU24_AT` + (29/-26, 0.5) | port `mount` |
| `ysw_taps` | 2 | `hole.tapped(M4)` | the Y switch's foot | `Y_SW` + 16, `YSW_SCREWS` | `case.mount` holes |
| `strap_taps_{0,1}` | 2 x 2 | `hole.tapped(M4)` | `GovernorStrap.screws` | `GOV_AT`, `STRAPS_Y`, `STRAP_FEET` | `Holes`, no port |
| `foot_taps` | 6 | `tap(M6, 10mm)` from under | each `Foot`'s stud (port `screw`, a frame) | `FEET` | a frame port |
| `cover_holes` | 4 | `clearance(M4, counterbore)` from under | `BayPost.foot_tap` | `POSTS` | `Holes`, no port |

Two stay as they are: the mains cords' ways (`*_cord`, slots for cords, no mate with holes) and the plate, tab and
datums. So 42 holes in ten groups, about 45 lines of `Base` and 14 module constants (`TRAY_AT`, `DRIVERS`, ...)
that `Router.build()` also uses to place the parts. Move a tray and the base's holes stay behind; nothing but a
`screw_fits` downstream notices (the connection graph finds no screw, R1's `unfastened` check).

## 2. The verb: `drill()`

```python
self.tray = ControllerTray().at(*TRAY_AT, 0 * mm, turn=90 * deg)
drill(self.base, "tray_taps", hole.tapped(M4), under=self.tray.screws)
```

`drill(target, name, spec, *, under, depth=None, side="near")`, called in an `Assembly`'s `build()` as `attach()`
is: "drill `target` under `under`'s holes". It is a step, written after the mate is placed.

- `target`: a direct child part (or a child of a sub-assembly by its port path, as `attach()` takes ends). Not a
  `Tool`, not an `Assembly`. A part pattern's instance is refused (`bad-drill`: the instances share one body);
  the pattern itself is drilled only when every instance would get the same holes in its own axes (a check at
  evaluation, `bad-drill` naming the first instance that differs).
- `name`: the hole feature's name on `target`. The holes are `target.<name>` everywhere (`router.base.tray_taps`),
  the path every check, drawing and test uses today, so `screw_fits(into=self.base.tray_taps)` keeps working. A
  name the target already uses is `duplicate-name`.
- `spec`: a `HoleSpec` (`hole.tapped`, `hole.clearance(..., seat=)`, `hole.insert`, `tap(M5, 10*mm)`'s pair as
  `*tap(...)` is also taken: spec then depth). A plain diameter is refused: the point is the metadata.
- `under`: what the holes line up with, on a placed child: a hole-pattern port (`self.drv_x.mount`), a child's
  `Holes` feature (`self.tray.screws`, read through the child as `facing()` reads its faces: the child's own holes
  are public geometry, like its outer faces, per Daniel's 2026-10-29 choice "outer faces as ports"), a frame port
  (`self.feet.screw`: one hole on its axis), or a list or pattern of them (one feature, holes in list order). Each
  of the mate's hole axes gives one hole.
- `side="near"`: drilled from the target's face the mate stands on (its axis enters there). `side="far"`: from the
  opposite face, along the same axis (the counterbores from under the base: `panel_holes`, `psu24_holes`,
  `cover_holes`, `foot_taps`).
- `depth`: as `Holes` (None: the spec's, through the material it starts in).

The face drilled is found on the target's body as modelled: the planar face the axis meets first from the mate's
side (or last, `side="far"`), whose normal is within 1e-6 of the axis. No face there, or the axis not square to
it, is `bad-drill` with the point and the faces it met. A mate whose holes are not square to the target (a tilted
part) is `bad-drill` too.

## 3. What it records and how it evaluates

`drill()` records a `Holes` feature on the target, marked `_matched` (the drill, the assembly, its source line),
whose `at=` and face are resolved at evaluation. It is in `target.features` like a hole its own `build()` made, so
every reader that walks a part's features sees it: the connection graph's `_bores` (screws found through the mate's
clearance into the target's taps), `hole_checks` (engagement, `short-engagement`, `reach`), `hole_edge` (edge
distance), the CNC lints, the drawing's hole callouts and hole table, the fab pack's hole tables and the BOM's screw
lengths.

Evaluation follows the assembly's `Cut` (M2d §1), not the part's own build:

1. The target builds from its own `build()` (its cache entry unchanged: its key is its class and params).
2. The assembly places its children (`_placement_order`). A drill step comes after the placement of `under`'s part
   and after every placement that uses the target's faces (so the holes never move what was placed on them), and
   before every `Cut` on the target recorded after it.
3. The drill reads the mate's hole axes (`hole_checks.hole_axes`, world), takes them into the target's axes, finds
   the face, and cuts the spec there as `kernel.holes` cuts any `Holes` (`nd_cut`: never on a shared body,
   OCCT-082). `drilled_frames` records the face's frame at the cut, as for a part's own holes.
4. The target's Built is the drilled one from then on, as after a `Cut`; the assembly's cache key covers the drill
   (target, name, spec, the mate's key and the relative placement).

A placement or `facing()` that reads the target's faces runs before the drill, so a hole never changes where a
part goes; `facing()` on the target after a drill reads the drilled body, as after a cut (phase 1's fix).

The part's drawing (`aicad drawing parts/router.py --part base`) is the drilled body's, as for a part cut by its
assembly (drawings round two), and the hole callouts read the `Holes` features: the matched ones are called out
like the others, located from the drawing's datums. `aicad inspect router.base.tray_taps` says where they came
from: "drilled under router.tray.screws (router.py:905)".

## 4. The router as steps

With `drill()`, `Base.build()` keeps the plate, the tab, the datums, the cord ways and the joins' ports, and
`Router.build()` reads as the build: the base, the feet and their taps, the Y stage and its eight taps, the
uprights and brackets, the bay (tray, board, drivers, supplies, governor, straps, switch, posts, cover), the
cables. Each part goes on with `attach()` where it has a port to attach by, `.at()` where it stands at a chosen
place (the tray at `TRAY_AT`: a layout decision, still a constant, now written once), and its holes in the base are
the next line. `DRIVERS`, `TRAY_AT`, `PSU24_AT`, `GOV_AT`, `STRAPS_Y`, `POSTS`, `FEET` remain only as where those
parts stand; `Y_MOUNTS`, `PANEL_FIX`, `YSW_SCREWS`, `BRACKET_Y`'s ±12 and the drivers' hole offsets leave the
router module (they are the mates' own).

The `setattr` loops for the drivers, brackets and straps become lists (`self.drivers = [...]`), except where a
test or check names `drv_x` and friends: those keep their names, written out (three lines), as phase 1 did for the
table's buttons.

**Verified identical:** every leaf part's volume, centroid and bounding box against master, part by part
(`tools/dump.py`, `tools/cmp.py` from phase 1's scratch, moved into `tools/geometry_diff.py` with a test), in the
plain pose and the probe pose. A difference is a finding, not a fix: if a mate's own holes are not where the base's
constants put them (the drivers' 12.45/-10.05 against the DM556T card, the LRS-50-24's 29/-26), the drill puts
them where the part says and the findings note says by how much (Daniel: mismatches stay visible).

## 5. What must keep working

The router's checks (`screw_fits` into `base.*_taps`, `reach`, the build order's screws into the base, the fab
pack's `base` hole table and drawing, `electrics_ok` unaffected), its tests (`tests/test_f1_router.py`,
`tests/test_r1_*`, `test_m9*` drawings, `test_w3*`, `test_w4*`), the budgets (the cold build may not grow by more
than 3s: ten drills are ten small cuts), and the instancing tests (`tests/test_m6c_build_instancing.py`: a drill
never cuts a shared shape).

## 6. Risks

- **Ordering cycles.** The tray is placed by `.at()`, but a part placed by `attach()` to the target's own hole port
  and then drilled under would be a cycle (placement reads the target, the drill writes it). Refused as
  `joint-cycle` naming both; a drill under a part whose placement reads the drill's own holes cannot exist.
- **Readers that walk `part.features` before evaluation.** Lints and help that read a part's recorded features with
  no body (the `aicad inspect` of a part file alone) see a matched `Holes` with no `at`; each such reader skips it
  until resolved, or says "drilled in the assembly". A part built alone (`aicad build parts/base.py`) has no
  drills: that is right, and the build says so in one info line when the part is the router's.
- **The connection graph pairing the mate's hole with its own drill.** It already pairs a clearance with a tap on
  one axis; the drill puts the tap exactly there, so screws are found where today they are found by the constants'
  agreement. A rounding difference (1e-6) is within its 0.05mm.
- **Cost:** ten more cuts on the base after placement; the base's body is no longer cached across router variants
  whose layout matches (it is the assembly's). Budget it: a 3s ceiling, measured.
- **Scope:** sheet-metal PEM nuts, inserts in printed parts and wood screws (pilots) take the same verb, but the
  router uses tapped and clearance holes only; the others get one test each, not an example.

## 7. Tests

- Unit (`tests/core/test_drill.py`): a plate drilled under a bracket's two clearance holes gets two M5 taps on the
  bracket's axes, wherever the bracket is placed or turned; `side="far"` from the underside with a counterbore;
  `depth`; a frame port (one hole); a list of mates; a pattern mate; the connection graph finds the screws; a
  drawing of the plate calls them out; `inspect` says where they came from.
- Refusals: a pattern instance target, a pattern whose instances differ, a mate not square to the target, no face,
  a diameter instead of a spec, a duplicate name, a drill outside `build()`, a `Tool` or an assembly target.
- Ordering: a drill before the mate is placed (written first) still runs after it; `facing()` after a drill reads
  the drilled body; a cut after a drill in recording order.
- Hypothesis (`ci` and `fuzz` profiles): a random placement and turn (multiples of 90deg and arbitrary) of a mate
  with 1 to 6 holes: every drilled hole's axis is the mate's to 1e-6, and the connection graph finds every screw.
- The router: geometry identical to master in both poses (above), its checks and fab pack unchanged.

## 8. Not in this phase

Holes matched across a gap (a spacer between), drilling through two targets in one step (a stack: drill each),
matched slots, and the plotter and htmcnc rewrites (the same pattern, later).

## Outcome

Landed: `drill(target, name, spec, depth=None, *, under, side=)` records a real `Holes` on the target and cuts it after
the target, its mates, every cut on the target and every part standing on it are placed (review 2: drills come after
all of the target's cuts, whatever order they are written in, so a face read off the part never misses a later
pocket). The router's Base keeps only its plate, tab, datums, cord ways and join port; its ten hole groups (42 holes)
are drilled in `Router.build()` right after the part they hold, under that part's own holes. All 194 parts match
master in the plain and the probe pose; the fab pack holds the same 504 holes (numbering now follows the mates' hole
order and the drills' order); no mate's holes disagreed with the old constants. Readers: `inspect` says where a hole
was drilled from, a part built alone gets `drilled-in-assembly`, ports on drilled holes work. OCCT 510-519 unused.

Carry-overs: a whole part pattern as a target (refused); the router's parts still placed by `.at()` on constants, not
`attach()` to the base's faces; drilled bodies are not shared between identical drills; `attach()` to drilled holes.
