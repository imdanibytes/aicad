# Fab pack, desktop CNC router (aicad master 07c99c77; baseline probe)

| file | who wrote it |
|--|--|
| `step/router.*.step` (18 machined parts, one STEP each; brackets_l/r each hold 2 identical brackets) | **aicad**: `aicad export parts/router.py --format step --no-checks --each` (copied from out/machine/) |
| `step/router.tray.step`, `stl/router.tray.stl` (the one printed part, in print pose, 4060 triangles, watertight) | **aicad** (`--each`, `--format stl`) |
| `assembly/router.step` (whole machine, 156 solids, products named `router.y.bed`, `router.x.z.spindle`, ...) | **aicad** (`--format step --no-checks`). Not opened in FreeCAD (not installed); read back with OCP and its product names grepped |
| `cables/router.cuts.tsv`, `cables/router.harness.yml` | **aicad** (`--format cables`; wireviz not installed, harness not rendered) |
| `bom.csv` | **probe**, script `scripts/make_bom.py`, from aicad's tree (`inspect --json`), its cnc-stock diagnostics and `screw_fits` checks, its cuts.tsv; fastener counts by hand, cross-checked against the hole tables |
| `holes/*.csv`, `hole_tables.md` | **probe**, scripts `scripts/make_holes.py`, `scripts/holes_from_step.py`: read from aicad's STEP geometry with OCP. aicad has no hole-table output |
| `cutlist.md` | **probe**, except the cable table and the "to buy" block (aicad's, from cuts.tsv) |
| `build_order.md` | **probe**; each step tagged with the aicad check (if any) that backs it |

aicad's verdict on the model that produced these files: `aicad build parts/router.py` ok, 332 checks passed, 63 info, 0 errors; warnings allowed in the design
(2 tip_ok stiffness-straddles, 1 chain-separator, 7 short-engagement). The full build took about 25 min here (tip_ok 1281 s, turns 132 s) with another job loading the machine.
