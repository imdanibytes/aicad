# More processes and the weld kit (plan rev 2, item 10)

Brief (`/mnt/project-files/plans/next-steps-rev2-briefs.md`, "### 10."): each process on the registry
(`aicad.process.PROCESSES`) with its lints and its fab output. Sources: the chair's findings 6 and 8, the shed's 9,
the bike's 2, 5 and 6, the reducer's 1 and 8 (`docs/superpowers/practice/`), memory `path-sweeps` (no bend die or
springback).

OCCT block 460-469. No PRs: rebased on master, affected tests green, merged and pushed.

## How a process is added

One `Process` entry in `aicad.process.PROCESSES` (settings section, lints, `lints_module`, flags, `part_file`,
`fab_module`, `colour`, `scopable`, `blank`, `part_check`), its codes in `aicad.lints` (`register(LintInfo(...))`),
its lints module (`CODES`, `lint(code)`), its settings reader in `aicad.profile` (`_SECTIONS`, `_PROCESS_READERS`),
and its fab module (`INDEX`, `README`, `pack()`) under `aicad.kernel.fab_*`. `tests/test_process_registry.py` pins
every entry's flags; the lint code lists in `tests/kernel/test_m2d_lints.py`, `tests/test_m2d_help_lints.py` and
`tests/core/test_m2d_allow.py` name every code.

## 1. Profile cutting: `process = "cut"` (laser, waterjet, plasma)

A part cut as a 2D profile from plate: every face is one of its two plate faces or a wall square to them (a
straight extrusion through its thickness). `[cut]` settings: `method` ("laser", "waterjet", "plasma"; laser by
default), `kerf`, and the thickest plate the shop cuts by material. Lints:
- `cut-profile` (error): a face that is not a plate face or a wall through the whole thickness (a pocket, a chamfer,
  a counterbore, a tilted wall): it can't be cut as a profile; scopable, so a part machined after names it with
  `allow`.
- `cut-small-hole` (warning): a hole smaller than the method's least (laser on steel about the plate's thickness,
  waterjet about 1mm, plasma about 1.5 times the thickness).
- `cut-thickness` (warning): plate thicker than the method's limit for the material.
- `cut-stock` (info): the plate (material, thickness), the blank, the cut length and the pierce count.

Fab output: `cut.md` (each part's plate, quantity, cut length, pierces, and the plate to buy by material and
thickness) and `cut/<id>-<part>.dxf`, the profile at 1:1 in the part's plate plane. The bike's dropouts and the
chair's tabs and pads move from `cnc` to `cut` (their `cnc-stock` aluminium and inside-corner allows go).

## 2. A plate tab welded to a tube's side: `weld.tab`

`weld.tab(tab, onto=tube)`: the tab's edge is fitted to the tube's outside (the tube's envelope cuts it, as the
chair's `Cut(tab, by=tube)` did), recorded as a weld kit joint of kind "tab": `weld.checks` checks that it touches,
leaves one piece, its weld length (both sides of the tab, read off the cut edges) and its dihedral angles; a tab is
not a tube, so it is no vent concern. `welds.md`'s schedule lists it. The chair's tabs and pads use it. The tab's
bearing strength is item 6's.

## 3. Sewn textile: `process = "sewn"`

A part made of fabric panels cut from a roll and sewn: `aicad.kits.sewn` (`sewn.panel(...)`: a flat panel's outline,
its seam allowance, its hems; a hem as a sleeve round a rail: `sewn.sleeve(panel, round=rail)`). Lints: `sewn-stock`
(info: the fabric, its weight, the panel's cut size and area), `sewn-width` (warning: a panel wider than the roll).
Fab output: `sewn.md` (each panel's fabric, cut size, the length of roll to buy, the seams and hems) and
`sewn/<id>-<part>.svg`, the cut pattern at 1:1 with the cut line (seam allowance and hems added), the sewing line and
the fold lines. The chair's canvas seat and back become sewn panels, their hems round the rails.

## 4. Sheet goods: `process = "board"` (plywood, OSB, cladding)

A part cut from a stock sheet (plywood, OSB, MDF, cladding panels): `[board]` settings (the sheet sizes sold,
the kerf). Lints: `board-stock` (info: the sheet product, its thickness, the part's cut size), `board-size`
(warning: a part bigger than any sheet sold). Fab output: `boards.md`, a sheet cut list: the pieces, and the sheets to
buy, nested by a guillotine first-fit-decreasing layout, with each sheet's offcut and an SVG layout per sheet. The
shed gets its floor deck, wall cladding and roof sheathing, nailed to the members (`framing.nail` or a
`framing.sheet` helper).

## 5. Weld beads, butted tubes, bending

- **Beads as bodies.** A weld joint's fillet as a body of its own (a bought=False-like part counted in the mass,
  not a BOM row): the region within the leg of both members, near the weld line, outside both. Its mass is in the
  build's mass; `welds.md` lists each bead's metal.
- **Butted tubes.** `weld.tube(..., butt=weld.Butt(...))`: a wall thicker at the ends than the middle, its bore
  swept through the butts' stations. The `tube-stock` lint and `welds.md` name the butted profile; the mass follows.
- **Bend die and springback.** A bent tube's bend radius against its die's least for the tube's size (a `tube-bend`
  lint: too tight, or needs a mandrel by D/t and R/D); its springback (the elastic recovery of a fully plastic
  section) as the overbend `welds.md` gives for each bend.

## 6. Gear cutting, broached keyways, a split housing bored together

- **`process = "gear"`**: a turned blank whose teeth are hobbed or shaped (`gear_method`). Lints: `gear-runout`
  (error: a shoulder wider than the root diameter closer to the teeth than the hob's run-out or the shaper's
  over-travel), `gear-keyway` (warning: a hub keyway that doesn't run through the bore can't be broached), plus the
  turned part's lints. The reducer's wheels and pinion shafts use it (their `turn-off-axis` allows go).
- **A split housing bored together.** A bore shared by two parts bolted together (a housing's base and cap split at
  the shafts' plane), bored in one setup: the bore cuts both, its fit on both drawings with "bored with ... bolted
  on". A test model shows it; the reducer keeps its one-piece box unless the change is cheap.

## Outcome

(Filled in at the close.)
