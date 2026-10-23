# F1 after-probe: the agent's report

## 1. What I made

Everything in `project/fab/` was written by one aicad command. I wrote no file by hand and typed no value into any file. The command was `uv run aicad export parts/router.py --format fab --out fab_tmp --timeout 3000`, and I moved `fab_tmp/fab` to `project/fab`. It took 6m28s wall time while another job was running. It built with checks and ran the deferred `build_order`. The export's one-line summary: 44 files, 17 made parts, 12 bought, 17 fastener rows, 11 by-length rows, 410 holes on 16 plates, 68 build steps verified, 15 gaps.

`fab/README.md` says "336 checks passed, 10 allowed". I did not run `aicad test` or a separate `aicad build`, so those 336 checks are the export's own.

| File | Written by | What aicad checked |
|---|---|---|
| `README.md`, `GAPS.md` | aicad | `GAPS.md` has 15 gaps and 5 allowed warnings. The allowed ones are chain-separator, three short-engagement (Y bed, Z bed, spoilboard M5x20 countersunk at 1.64·d) and stiffness-straddles. |
| `bom.csv`, `bom.md`, `bom.json` | aicad | Made parts, bought parts, fasteners and stock by length, each with a source. `bom.json` adds each plate's shop frame. |
| `parts/` | aicad | 15 STEP files for the machined plates (P01 to P16, the MDF spoilboard P05 included) and `P17-tray.stl` plus `.3mf` for the printed tray. All are named by BOM id. |
| `router.step` | aicad | The whole machine: 47 products named `<id> <designation>`, e.g. `P01 base`. |
| `holes/*.csv`, `holes.md` | aicad | One table per machined part, 16 in all. |
| `cuts.tsv`, `cuts.md` | aicad | Rails, ball screws and drag chain, plus the cable list and the to-buy list. |
| `build-order.md` | aicad | 68 steps, each marked verified (screws reached with the tool named, a straight way on). Sub-assemblies come first. |

- **Cables:** the cut lengths are 1640, 1040, 430 and 1280mm. Terminals are JST_XH, ferrules and the clips. The three motor leads are stock 300mm and are not cut.
- **BOM figures:** 96 M3x10 rail screws, 48 M3x12 carriage screws, and M4, M5 and M6 screws of several lengths.
- **Not run:** FreeCAD is not installed here, so I did not open `router.step` in FreeCAD. I only checked that it contains the `PRODUCT('P01 base'` names. I also did not open any plate STEP in another viewer.

## 2. Stuck points

1. **Clip screw lengths.** I wanted a stock length for the 8 M3 screws that hold the HT_MB4A clips. The pack gives "length to suit" (BOM row F05) because the clip's base thickness is unpublished.
   - I left it as a gap. What would help: `ClipSpec(base=...)` on HT_MB4A, which GAPS.md names.
   - Those screws are also outside the build order, so no step says they are driven or reachable.
2. **Stock length for rails and ball screws.** The cut list has no stock length for the three MGN12 rails (500, 450, 240mm) or the three ball screws (428, 410, 198mm). Each row says "gap: see GAPS.md". I could not say what to order; the spec carries no catalogue stock length.
3. **JST_XH crimp contact.** The part number is not in the catalogue, so the pack has no contact to order. GAPS.md lists it.
4. **No extrusions or T-nuts.** The brief asks for extrusion lengths with end machining, but this router has no extrusions, so the cut list has none. It also has no T-nuts and no washers; BOM row F17 prints "washers: 0, none in the model". Only 4 heat-set inserts (F14) appear.
5. **Build order is a default.** Every section of `build-order.md` says "no build_order is declared in this model". The order is planned by aicad, not chosen by the designer. A builder may disagree with it.
6. **STEP file names.** `P16-brackets_l[0].step` has square brackets in the file name. The one row covers all four brackets (qty 4, `brackets_l`/`brackets_r`). Shops and some tools dislike brackets in file names.

## 3. Commands that failed

- None failed outright; the export exited 0.
- The tool blocked my `sleep 240` and I waited with Monitor instead.

## 4. Things a builder would trip over

- **Short thread engagement.** Seven fastener groups engage only 1.64 to 1.9·d (Y bed M5x16, foot brackets M5x12, Z bed M5x16, spoilboard M5x20 countersunk). The model allows these because a longer screw would poke out of the underside. Do not swap in longer screws.
- **Spoilboard material.** The spoilboard (P05) is MDF with a countersunk M5 into the table. It is in the machined-parts list, so tell the shop it is not 6061.
- **Rail and carriage screws.** 96 M3x10 rail screws and 48 M3x12 carriage screws are all one size per row, so check the count when ordering.
- **Mid-build floating assembly.** Build-order step 61 fits the whole X assembly ("no screw holds it"), and nothing screws it down until the left upright and brackets go on in steps 62 and 65 to 68. It sits unsecured until then.
- **Ball screw ends.** The cut list wants machined journals (BF10 end Ø8 h7, snap-ring groove; BK10 end M10x1 thread). The screws are not plain stock, so order them with ends finished.
- **Version mismatch.** `README.md` says it was written from commit `441f1e2`, which is this probe's own starting commit, not `006e042`.
