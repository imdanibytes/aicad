# Mixed sawing and the cut list

A glue-up may mix sawings, one per board: `sawn = ("quarter", "flat",
"quarter")` with `boards = 3`, and `board_widths = (150 * mm, ...)` when
they differ. Its width moves by the sum of its boards'; `wood-mixed` (info)
names the step at each glue line over the year.

`aicad export --format fab` writes `wood.md`, `wood/cutlist.csv` and
`wood/boards.svg`. "Boards to buy" lays every rough blank (each glued-up
board its own, grain along the board) on the boards sold, per species and
quarter, first fit decreasing with a 3mm kerf. Each board is the smallest
sold that holds its blanks. A thin blank may come from a thicker board's
offcut, planed down. The waste is the offcuts plus 10% for defects. A
glued-up panel's boards come in sequence from one board where they fit
(`matched`). The boards sold are `[wood] stock` in `project.toml`:
`stock = [{ quarter = "5/4", width = "200mm", length = "3m" }, ...]`
(`species = "white_oak"` optional). Unset: 150, 200 and 250mm wide by 2.4,
3.0 and 3.6m in every quarter.

