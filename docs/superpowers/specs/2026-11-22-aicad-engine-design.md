# aicad: a car engine, built once to full depth

**Date:** 2026-11-22. **Status:** spec. **Asked by:** Daniel, 2026-11-22, in the layout experiment: "we build a car
engine one time just to get it built like the router is, fully working, and built all parts. so we can see the size";
"we basically need it big enough so the agent compacts". **Starts from:** master 9f82822d. **OCCT block:** 740-749.
**Thread:** "Build a full car engine example".

## 1. Why

The layout pilot (`evals/layouts/`, branch `claude/project-thread-bncgdg`) found no layout effect because its objects
were about 1,000 lines and every change was one constant. Its builds were also shallow: agents stopped once checks
passed, with fasteners, linkages and joint ranges left out. The engine is the opposite: one object built by hand to
the router's depth, every part modelled, checked and in a fab pack with no gaps. It is then the start project for the
experiment's revised full run, converted into each layout with identical goldens.

Measured by: its size (files, lines, parts, part instances, checks); a fab pack whose gaps list is empty, or each
remaining gap named here as a known limit; every check green; and the generic capabilities it had to add.

## 2. The engine

A **1.6 litre inline-4 petrol engine**, the class of a 2000s family hatchback's (78.5mm bore x 82mm stroke, 1,587cc),
designed here, not copied from a maker. Twin overhead cams, 4 valves a cylinder, toothed-belt cam drive, wet sump,
water-cooled, port fuel injection, coil-on-plug. Compression ratio 10.5:1. Redline 6,500 rpm.

Parts tree (sub-assemblies, then parts; `x N` is one class placed N times):

| sub-assembly | parts |
|---|---|
| `block` | block casting (cast iron, machined: bores, decks, main bore line, oil galleries, water jacket), main caps x5, main cap bolts x10, core plugs, dowels, oil pressure switch |
| `crank` | crankshaft (forged steel, 5 main and 4 pin journals, counterweights), main bearing shells x10, thrust washers x2, crank pulley, crank sprocket, flywheel and its bolts, crank key |
| `pistons` (x4) | piston, two compression rings and an oil ring, gudgeon pin, circlips x2, connecting rod, rod cap, rod bolts x2, big-end shells x2 |
| `head` | head casting (aluminium, machined: ports, chambers, valve seats and guides, cam bearing bores, water and oil passages), head gasket, head bolts x10, cam caps x10, cam cap bolts |
| `valvetrain` | intake and exhaust camshafts, valves x16 (two classes), springs x16, retainers x16, collets x32, bucket tappets x16, valve stem seals x16 |
| `timing` | toothed belt, cam pulleys x2, tensioner, idler, water pump pulley, timing covers |
| `lubrication` | sump (pressed steel), oil pump (gerotor, crank driven), pickup, oil filter, drain plug, sump gasket, dipstick and tube |
| `cooling` | water pump, thermostat and housing, coolant outlet, hose spigots |
| `intake` | intake manifold, throttle body, fuel rail, injectors x4 |
| `exhaust` | exhaust manifold, its gasket and studs, heat shield |
| `ignition` | coils x4, spark plugs x4 |
| `top` | cam cover, its gasket and bolts, oil filler cap |

## 3. Checks (all from the model)

- **Geometry:** displacement and compression ratio from the bores, stroke, chamber, gasket and piston crown volumes
  (measured, not typed); the deck height stack (crank radius + rod + compression height = deck).
- **Motion:** the slider-crank of all four cylinders over a full 720deg cycle, the cams' lift timed to the crank;
  valve-to-piston and valve-to-valve clearance over the cycle (the classic interference engine check); rods clear the
  block's skirt and the cam; the belt's path, teeth in mesh and tension.
- **Fits:** main and big-end oil clearances (plain bearings), the gudgeon pin's fits, valve stem to guide, rings'
  end gaps; bearing shell crush.
- **Strength:** rod buckling and the gudgeon pin at peak cylinder pressure; the crank pin under the rod load; head
  bolt clamping against peak pressure on the gasket's area (`thread.clamp_force`); main cap bolts.
- **Springs:** valve spring force at the redline's valve acceleration (no float), coil bind at full lift.
- **Fluids:** oil circuit from pickup to every bearing sealed (`fluid.passages_ok`), coolant circuit sealed; gasket
  and O-ring glands at their pressures.
- **Making:** casting lints on the block and head (draft, walls, cores), machining on their machined faces, the fab
  pack's drawings, BOM and gaps.

## 4. Generic capabilities it adds (each its own commit, tests and Hypothesis fuzz)

1. **A slider in `mech.Linkage`** (`mech.LinkSlide`): a link held to a line, so a slider-crank solves (a piston, a
   press, a pump). Today `Linkage` takes only pins.
2. **Cams** (`mech.Cam`): a cam lobe made from a lift curve (base circle, lift, duration, ramps), timed to a shaft's
   turn, driving `mech.Follower`s; its checks (follower acceleration, contact stress, the spring holding contact).
3. **Plain bearings** (`mech.PlainBearing`, shells and thrust washers): oil clearance as a fit, crush, specific load
   and the Sommerfeld number at a speed.
4. **Piston rings** as bought parts with end gap and groove checks, and **head gaskets** as compressed layers.
5. Catalogue rows it needs, sourced: spark plugs (M14), injectors, coils, oil filter threads (3/4-16 UNF), a toothed
   belt profile (HTD or RPP, 8mm pitch class), core plugs.
6. A **cycle sweep**: one `turns` over the crank's 720deg that moves pistons, rods and valves together (the
   multi-joint sweep, issue #30, for a geared or timed set), fast enough to use (issue #29).

## 5. Order of work

1. This spec; capability map against aicad (done: §4 is the gap list).
2. Capabilities 1 and 3, then the bottom end (`block`, `crank`, `pistons`) with its geometry, motion and fit checks.
3. Capability 2, then `head` and `valvetrain`, the cycle sweep (6) and valve-to-piston clearance.
4. `timing`, `lubrication`, `cooling`, with the belt and fluid checks.
5. `intake`, `exhaust`, `ignition`, `top`, fasteners and gaskets (4, 5).
6. Fab pack with no gaps (or each named), renders, the size report; land on master.

Each step is a task with a review, as CLAUDE.md asks. The layout experiment's revised run then starts from the
finished engine and the router.
