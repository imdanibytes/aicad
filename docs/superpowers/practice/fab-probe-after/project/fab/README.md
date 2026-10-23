# Fab pack of router

Written from 441f1e2 by aicad 0.0.1: 336 checks passed, 10 allowed (`GAPS.md`). Every fact in these files is read from the checked model; a value the model could not give is a line in `GAPS.md`, never a blank.

| file | what it holds |
|---|---|
| `README.md` | this index |
| `GAPS.md` | every gap the pack carries and every warning the model allowed, with its reason |
| `bom.csv` | the bill of materials, one row per line (also `bom.md` for people, `bom.json` with each made part's shop frame) |
| `bom.md` | the bill of materials by section, every row's source in its last column |
| `bom.json` | the bill of materials as data: the head, the rows, each made part's shop frame |
| `parts/` | one file per made part in its shop frame: STEP for a machined part, STL and 3MF for a printed one, named by BOM id |
| `router.step` | the whole machine as an XCAF assembly STEP: products named by BOM id, an instance per placement, colour by process; parts of one BOM row whose shapes differ (one cable designation routed two ways, a lead per motor) are separate products of one name |
| `holes/` | one hole table (CSV) per machined part, named like its file |
| `holes.md` | the hole tables for people, a section per part |
| `cuts.tsv` | what is bought by length and how each end is machined, the cables' cut list after it |
| `cuts.md` | the same for people |
| `build-order.md` | the numbered, verified build order |

cables: `cuts.tsv` and `cuts.md` carry W1's cable cut list with BOM ids; the harness is `aicad export FILE --format cables`

`aicad help fab` explains each file's columns, the shop frame, the screw-length rule and how to read a hole table.
