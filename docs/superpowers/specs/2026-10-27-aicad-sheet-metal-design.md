# Sheet metal: bends, flat patterns and louvres (the PC case)

## Why

Daniel (2026-10-27) asked for more objects the system would struggle with. A **sheet-metal PC case** tests a
whole manufacturing family aicad has never modelled: a part cut flat from one sheet, then bent on a press brake,
with louvres pressed in by a forming tool. Nothing in aicad bends, unfolds, or knows that a flat pattern must be
cut before anything is bent. Like the vise, the tire and the mouse, it is a generality test: build the object,
add the generic capability it needs, and write down what is still missing. `examples/router` is not touched.

## Principles

- **Sheet metal is ordinary features on an ordinary body.** A base is an `Extrude` (or `Box`) of the sheet's
  thickness; `Flange` bends a new leg off one of its edge faces; `Louvres` press louvres into a face; `Holes` and
  cut `Extrude`s cut through the sheet as anywhere else. No separate sheet-metal body type.
- **The flat pattern is unfolded from the solid**, not replayed from the flanges: it reads the body's faces, so a
  hole or a cut made after a bend lands in the flat where it is. What is not a sheet (a solid boss, a thickness
  that changes) is refused by name, never guessed.
- **Forms are left out of the unfold.** A louvre is pressed after the blank is cut: the flat shows its lance line
  and its outline on a form layer, as a shop's turret-punch file does.
- **Rules are typical and sourced as such.** The cloud environment blocks the makers' and the shops' sites, so every
  figure in `aicad.sheet_rules` is a typical value labelled with where it is commonly given, not read from a page.

## 1. `Flange`

`Flange(edge, length=None, *, height=None, toward, angle=90*deg, radius=None, ends=(0*mm, 0*mm), relief=None)`

- `edge`: a planar edge face of the sheet (an `Extrude`'s `side["+u"]`, a flange's `end`), a thin rectangle the
  sheet's thickness wide. `toward`: the face of the sheet the flange bends toward (`self.base.top`).
- The bend's inside radius is `radius` (default `[sheet] radius`, else the sheet's thickness). The bend grows out
  of the edge: the sheet the edge belongs to keeps its size, the bend and the leg are new material.
- `length` is the straight leg past the bend. `height` (0 < angle <= 90deg) is the flange's outside height instead:
  from the parent sheet's far face to the leg's farthest point, the dimension a drawing gives.
- `ends=(a, b)` insets the flange from the edge's two ends (`-u` end first, in the edge's own u). `relief=w`
  cuts a bend relief `w` wide and `radius + thickness` deep into the parent at each inset end.
- Roles: `inner` and `outer` (the leg's two faces, inner on the bend's inside), `end` (the leg's far edge face, so
  flanges chain: a return flange, a hem), `bend` (the two bend faces), `side` (the leg's and bend's side faces,
  keyed `side["-u"]`, `side["+u"]`). `inner`, `outer` and `end` have nominal frames, u along the edge.
- A flange that runs into the body anywhere but its root is refused (`feature-failed`, "the flange runs into the
  sheet"), naming the overlap's volume and place.

## 2. `Louvres`

`Louvres(face, length, width, height, at=[(u, v), ...], *, opening="+v")`: louvres pressed out of a planar face of
the sheet, each `length` long (along u when `opening` is ±v) and `width` across, its hood rising to `height` at the
open edge, which faces `opening` in the face's frame. Each is a lanced slit, a sloped hood of the sheet's thickness
and two closed ends; the sheet under the hood is opened. Roles `hood` and `slot`. Pattern positions as `Holes`.

## 3. The flat pattern (`aicad.kernel.unfold`)

- The fixed face is the sheet's largest plane. Its side of the sheet is walked across every bend (a cylinder whose
  edges with its neighbours are tangent); each plane met is laid into the fixed plane by unbending: turned back
  about the bend's axis and moved on by the bend's developed length, `angle * (r + K * t)`. The bend's own faces
  are developed point by point, so a hole that crosses a bend is where it is.
- K, the neutral layer's place as a share of the thickness: `[sheet] k_factor`, else DIN 6935's
  `k = 0.65 + 0.5 * log10(r / t)` (capped at 1), K = k / 2.
- Out: the outline and its holes (2D, in the fixed face's frame), each bend's line (the middle of its zone), its
  direction (up or down seen from the fixed face's side), angle, inside radius and developed length, each louvre's
  outline and lance line, the flat's size and area. A part that is not a sheet (two thicknesses, a face of neither
  side met, a cylinder that is not a bend) is refused as `not-a-sheet` naming the face.
- Written as DXF (R12, the drawing writer's layers: the outline and holes on `VISIBLE`, bend lines on `CENTER`,
  louvres on `THIN`, notes on `TEXT`) and as an SVG preview.

## 4. The process and its lints

`process = "sheet"`, `[sheet]` in `project.toml`: `k_factor`, `radius`, `sheet_size` (the stock sheet, default
1250 x 2500mm), `brake_length` (default 1250mm). Lints (`aicad.kernel.sheet_lints`):

- `sheet-unfold` (warning): the part does not unfold (`not-a-sheet`'s reason), or its flat overlaps itself.
- `sheet-bend-radius` (warning): an inside radius under the material's least (`sheet_rules`, in thicknesses).
- `sheet-flange-length` (warning): a leg shorter than the least a brake's die holds (4t typical).
- `sheet-hole-bend` (warning): a hole or cut whose edge is nearer a bend than 2.5t + r (it distorts in the bend).
- `sheet-hole-edge` (warning): a hole nearer the sheet's edge than 2t, or narrower than t (a punch's least).
- `sheet-bend-relief` (warning): a flange inset from its edge's end with no relief cut.
- `sheet-louvre` (warning): a louvre nearer a bend than 3t + r, or taller than 5t, or nearer an edge than 3t.
- `sheet-blank` (info): the flat's size, area, the parts per stock sheet, and whether its bends fit the brake.

## 5. The fab pack

Each sheet part writes `sheet/<id>-<part>.dxf`, `sheet/<id>-<part>.svg` and a section of `sheet.md`: thickness,
material, K, flat size, the bend table (in the unfold's walk order: the order the shop bends in is not modelled),
and the louvres to form.

## 6. The PC case (`examples/pc_case`)

A mini-ITX desktop (HTPC) case in 1.0mm galvanised steel (DX51D+Z, `steel`'s density): a chassis (base, front and
rear panels bent up with return flanges at their tops, side lips), and a U-cover (top and two sides) with louvres
over the CPU and on the sides, screwed to the chassis's lips through clinch-nut holes. A mini-ITX board and an SFX
supply stand in as bought boxes. Checks: no interference between any two of the four, and the cover's sides
0.3-1mm off the chassis's side lips.

## 7. Tests

Unit tests for each feature (roles, frames, sizes, refusals), the unfold (a U-channel's flat length against the
hand formula, a hole across a bend, a refused solid block), each lint, the DXF; Hypothesis fuzz on the unfold's
invariants (flat area equals the side's area with the bends developed; flat length of random flanges by formula);
the example's test (`tests/test_pc_case.py`).

## Out of scope (named in the findings)

Bend order and press-brake tool collisions, springback, hems' and jogs' own features, emboss/standoff forms,
PEM hardware in the catalogue, perforation patterns at scale, welded corners, a curved (rolled) sheet.

## Outcome

Done 2026-10-27 (branch `claude/project-thread-cb09af`, merged straight to `master`: no PR, Daniel 2026-10-26).
Findings: `docs/superpowers/practice/2026-10-27-pc-case-sheet-metal-findings.md`. Renders and flats:
`/mnt/project-files/renders/pc_case/`.

- Built as specified, with these changes: a flange that runs into the sheet is `feature-failed` (no own code); the DXF
  uses the drawing writer's layers; a flange is two prisms (the bend and the leg) so its end faces keep apart from a
  coplanar edge face when fused (`ops._flange_end_edges`); a flat's overlap under 0.01mm² is float noise, read as
  none; a sheet part's fab pack row also gets its formed STEP in `parts/`.
- The example: the chassis lays flat to 346.2 x 412.3mm (6 bends, 9 louvres), the cover to 477.2 x 240mm (2 bends, 31
  louvres); 8 checks pass, no warning. Every hole and cut in it is the sheet's thickness deep (finding 1).
- No OpenCascade bug turned up: OCCT 180-189 unused.
- Carry-overs (the findings' list): "through" meaning through the sheet on a sheet part, or a lint for a through cut
  that holes two walls; corners (closed, overlapped, welded); bend order and brake tooling, springback, a shop's bend
  table; sketched flange profiles, jogs, hems as features; forming tools beyond the louvre (embosses, extruded holes,
  perforation at scale); PEM hardware in the catalogue; a flat view in the shop drawing; the drawn side and grain;
  rolled and conical sheet.
