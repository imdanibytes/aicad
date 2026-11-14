# Router-shaped code in src/aicad (survey, master 4648f18, 2026-11-14)

Asked by Daniel (2026-11-14): "I feel we might have made too many router specific things into aicad instead of
making it generically." A read-only survey of src/aicad (196,751 lines), spot-checked.

## Judgement

The geometry, feature, check-registry and fab layers are generic; most router logic sits in `kits/mech` and its own
modules, often opt-in. But there are real structural assumptions, not just router-flavoured docs:

- **Motion is assumed to be a linear Slide.** Motor sizing (`drives_ok`: a `Nema` on a `Slide` by belt or screw),
  limit switches (`trips_ok`) and planned interference (`turns_ok(allow=)`, phrased as a cutter in a spoilboard) work
  on Slides only.
- **Stiffness exists only as "tool tip against the work"** (`tip_ok`, ~3,260 lines with spindle/collet/cutter terms
  and hobby-router targets). A lamp arm or caliper bracket has to pretend to be a tip.
- **CNC machinery in core paths:** drag chains inside the kernel sweep; grbl's pull-up current charged to every
  signal input (`electrics/circuits.py:36,376`); grbl/FluidNC settings in core `electrics` and the core fab pack
  (~1,300 lines); "motor" trait means stepper (`kernel/connections.py:749` gives anything touching a motor 50°C).
- **Generic checks are taught only through the router:** `covers_ok`, `feet_ok`, `turns allow=` and Extrusion live
  under the help topic "cutting: a router's tip and cut"; the stiffness help page is worked only on the router.

## Findings, ranked by how much they get in the way of non-machine designs

| # | Where | Router-shaped | Lines | Suggestion |
|---|---|---|---|---|
| 1 | `kits/mech/sizing.py:160` `drives_ok`, `kernel/sizing_measured.py` | stepper on a linear Slide only; no rotary load, no DC/BLDC motor | 354 + 1,471 | generalise: rotary loads, generic torque curve |
| 2 | `kits/mech/tip.py` `tip_ok`, `kernel/tip_*`, `structure/tip_data.py` | stiffness only as tool tip vs work; spindle/collet/cutter terms; router targets | ~3,260 | generic `stiffness_ok(point, ground, load)`; tip_ok on top |
| 3 | `kernel/chains.py`, `kernel/measure/sweep*.py`, `measure/grid.py` | drag chains wired into the core collision sweep | ~600-800 | a "re-solved flexible body" hook; chain as a plug-in |
| 4 | `kits/mech/checks.py:541-577,1243-1260`; `kernel/measure/sweep.py:1360` | planned overlap needs a `tip` port and a Slide | ~60 | `allow=(a, b, depth, along=)`, Swings too |
| 5 | `electrics/controller_*`, `kernel/fab_controller.py`, `kernel/fab_export.py` | grbl `$` / FluidNC YAML in core | ~1,300 | move to a CNC kit; fab pack plug-in point |
| 6 | `kits/mech/trips.py`, `kernel/trips_measured.py` | limit switches use grbl homing defaults, Slides only | 184 + 1,479 | any motion; grbl numbers to the CNC kit |
| 7 | `electrics/circuits.py`, `devices.py` | grbl pull-up on every input; devices are a CNC control box (no fan, LED, heater, BLDC loads) | small | the input's own pull-up; generic loads |
| 8 | `parts/tools.py`, `tool_data.py`, `cutting.py` | Spindle, EndMill, collets as core part names | ~1,100 | move under a cnc kit namespace |
| 9 | `traits.py:27-63`, `kernel/connections.py:748` | "motor" = stepper, cutter/tool-holder traits | ~45 | generic definitions |
| 10 | `help_pages.py:452`, `parts/help.py`, `structure/stiffness_help.py`, `electrics/elec_help.py:25`, `mcp_server.py`, `cli.py` | generic checks explained only via the router | ~900 | own topics; router as one example |
| 11 | `processes/cnc/cnc_rules.py:25` `SELF_SHOP`, `supply_needs.py` | `shop="self"` means "my hobby router" | ~300 | leave; rename |
| 12 | `parts/frame.py`, `frame_data.py` | Extrusion/DragChain framed as "a router's frame" | ~1,200 | leave code; re-document |
| 13 | `kernel/fab_export.py:456`, `kernel/export.py:267,397`, `render_scene.py:71` | sizes and labels tuned on the router | ~5 | leave or scale |

Not router-specific despite matching: `x_pos` override resolution, shop frames and hole tables, `feet_ok`/`reach`,
the beam-frame solver and `holds_ok` (weld kit uses them), the skills.

Moving code alone is ~4-5k lines; generalising the APIs (1, 2, 4, 6) is the deeper work.
