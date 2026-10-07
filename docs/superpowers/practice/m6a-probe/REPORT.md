# m6a probe: PETG enclosure for a 50 x 70mm board, pot knob and DC jack

Project: `docs/superpowers/practice/m6a-probe/project` (files: `parts/pcb.py`, `parts/knob.py`, `parts/enclosure.py`,
and an option file `options/lid_cb.py` kept out of `parts/`). About 40 tool calls.

## 1. What I built

Three printed pieces plus bought-in parts, one assembly (`parts/enclosure.py`, main part `Enclosure`):

| piece | process / material | notes |
|---|---|---|
| `Case` | fdm, petg | 56 x 98 x 22.6mm, 2mm walls, 4 standoffs (7mm, self-tap 2.25mm pilots for M2.5), 4 corner bosses (8.5mm) with M3 heat-set insert holes (4.0mm x 6.7mm blind), teardrop hole (8.3mm) for the jack in the +y end wall, 9 pointed vent slots in the -x wall |
| `Lid` | fdm, petg | 56 x 98 x 3mm plate + 3mm locating lip (0.3mm a side, notched round the bosses), 4 x 3.7mm M3 clearance holes with a 90deg countersink cone (6.2mm mouth) for flat-head screws, 7mm hole for the pot shaft |
| `Knob` | fdm, petg | 24mm across with 18 ribs, D bore 5.9mm with a 4.4mm flat (`fit(6mm, "press")`), pointer groove |
| `Pcb` | none, fr4 | 50 x 70 x 1.6mm, four 2.7mm holes at 3.5mm from each corner (measured: first hole centre (-21.5, -35.5), diameter 2.7mm), pot with a 6mm D-shaft |
| `Jack` | none, brass | panel DC jack with barrel through the wall and M8 nut on the outside |

Build status: `aicad build parts/enclosure.py` is **ok, 20 checks passed, 1 info** (unused port `pcb.bushing_top`),
and one warning that is allowed on the knob's bore (`potential-overhang`, 6mm bridge roof). `Case` alone: ok, 5 checks;
`Lid` alone: ok, 2 checks, no lints; `Knob` alone: ok, 3 checks. `aicad test` (run from the project dir): 3 parts passed.
No_interference passes for board/case, lid/case, lid/board, jack/case, jack/board, knob/lid. Measured: knob to lid 1.5mm,
bushing top to lid underside 1.5mm, jack body to board edge 2mm, corner boss to board 1mm, board to side walls 1mm.

Assumed, and marked in the docstrings: the jack on the +y end wall at x = 0, 12mm up; jack body 11 x 11 x 14mm,
M8 x 7.5mm thread, 13mm AF x 4mm nut on the outside; pot 15mm off the board centre, body 6.5mm, bushing 5mm, shaft 15mm
with a 4.5mm flat; 8mm components; M3 countersunk (ISO 10642) x 8mm lid screws; M2.5 x 6mm board screws self-tapping
into the standoffs (no inserts); vents; 0.3mm clearance; the knob is a plain ribbed cap.

Options (in the docstring, with a compare): countersunk vs counterbored lid screws. `aicad compare parts/enclosure.py:Lid
--option "counterbored options/lid_cb.py"`: countersunk 56 x 98 x 6mm, 21.9g, no lints; counterbored 56 x 98 x 7.5mm,
32.0g, `potential-overhang` x4. That is why I chose countersunk.

## 2. Stuck points

1. **Flush screw heads (countersink vs counterbore).**
   Wanted: `Holes(clearance(M3), head="countersunk")` or a `countersink()` / `counterbore()` helper from a bolt's head.
   Had to: write my own cone: `Extrude(Sketch.circle(cone_r).on(plate.bottom).at_each(at), cone_depth, taper=45*deg, cut=True)`
   with the 6mm head diameter typed in by hand (M3 flat head, ISO 10642 values from memory: the catalog's `M3` has only a
   socket-cap `head_d=5.5mm head_h=3mm`, no flat-head, so no number to read) and `+0.1mm` for the print.
   What would have helped: a catalog flat-head bolt (`M3_FLAT`), and a countersink/counterbore option on `Holes` that
   reads the head and tells me the minimum plate (it must leave `min_wall`: 3mm - 1.25mm = 1.75mm here). A hint in
   `fitting-parts` that a counterbore opening on the bed face is a round roof over 5mm (the compare shows 4 overhang lints)
   while a countersink cone prints clean would have saved me the thinking.

2. **Heat-set insert holes.** This went well: `insert_hole(M3_HEATSET)` gave 4.0mm x 5.7mm, I added 1mm, measured 4mm x 6.7mm.
   Wanted: a boss-size check tied to the insert. Had to: write my own `check("M3 insert boss wall about 2mm or more")` from
   boss_d and insert hole d. What would have helped: `insert-boss` as a built-in check.

3. **Standoff screw holes (M2.5 into a printed standoff).**
   Wanted: a `tap_hole(M2_5)` helper. Had to: type the skill's rule `M2_5.d - 0.25*mm` = 2.25mm, a depth I derived
   (`screw - board + 0.6mm`), a 7mm standoff so the wall (2.4mm) is at least the hole's diameter, each as my own `check()`.
   The skill's table says "self-tap hole, about the screw's size less 0.25mm" but nothing computes it; M2.5 has a heat-set
   insert in the catalog (3.5mm x 4mm) that I did not use. Also the board's own 2.7mm holes are a bare number given by the user
   (fine), not `clearance(M2_5)` (3.2mm): the 2.7mm is tight for an M2.5 (2.5mm) screw and I did not flag it in code.
   What would have helped: a warning when the board hole is smaller than `clearance(bolt)`, and a self-tap helper.

4. **D-shaft bore.**
   Wanted: a D-shaft card (the `working-to-a-standard` skill says there is none) or catalog item for a "6mm D shaft".
   Had to: take the 4.5mm flat from the example knob (`examples/knob`), mark it assumed, and use
   `Sketch.d_shape(bore_d, flat + (bore_d - d))` with `fit(6mm, "press")`. Measured bore: 5.9mm x 4.4mm flat, 9mm deep (8.5 + 0.5 chamfer).
   What would have helped: a D-shaft spec card with the common flat sizes (4.5, 4.8) and sources.

5. **Press-fit overlap vs `no_interference`.**
   Wanted: `no_interference(knob, pcb)` to pass, or take a tolerance. A press bore is *meant* to overlap by 0.05mm a side;
   the check failed with "overlap by 7.50207mm3" (that is the interference). Had to: remove that check and add a hand check on
   `fit()`'s numbers plus a `meeting(knob, pcb)` I read with `aicad measure enclosure.press.volume` (= 7.502mm3).
   `check()` cannot read `meeting().volume` (`Meeting has no face 'volume'`), and `4*mm*mm*mm` fails ("aicad has no area
   quantities yet"). What would have helped: `no_interference(a, b, allow=0.15*mm)` or a `press_fit(a, b, interference=)` check,
   and measurements readable inside `checks()`. (The skill says "press-stated: each press fit's interference stated in a
   check()" but gives no way to state a *measured* one.)

6. **M8 panel hole for the jack.**
   Wanted: a catalog `DC_JACK_M8` / `Connector` for a panel jack, or M8 in the catalog (`aicad catalog M8` finds nothing;
   `aicad catalog barrel` and `jack` find nothing). Had to: model the jack as my own bought-in `Part`
   (body, 8mm thread, hex nut) and size the hole `fit(8mm, "clearance")` = 8.3mm, with a hand-written `teardrop()` sketch
   (a pointed top so the 8.3mm round hole prints in an upright wall; `pointed()` in the examples is a rectangle with a point,
   no round-with-point). Nothing models the thread or a D-flat on the jack's barrel (many panel jacks have one).
   What would have helped: a `Plug`-like Tool for panel hardware, a `teardrop(d)` sketch, and M8 in the catalog.
   I did not check the wall against the thread length (2mm wall + 4mm nut vs 7.5mm thread: 1.5mm of thread out past the nut,
   typed into the docstring, not a `check()`).

7. **Anything threaded.** No thread model: M3 screws, M2.5 screws, M8 jack, M7 pot bushing are all clearance holes,
   pilots or envelopes, as the skills say. Screw lengths (M3 x 8 countersunk, M2.5 x 6) are in the docstring as assumed, not
   checked: M3 x 8 through 3mm of lid leaves 5mm of engagement in a 5.7mm insert, but aicad has no screw-length check, so
   that is an unchecked sum I did by hand.

8. **Print files, one per piece.** `aicad export parts/enclosure.py --part enclosure.lid` writes the lid **in the assembly pose**
   (STL bbox z 19.6 to 25.6: upside down with its lip hanging below the rim; the knob at z 27 to 42). The print pose only comes
   from exporting the part class directly: `aicad export "parts/enclosure.py:Lid" --format stl --out ...`.
   Wanted: the STL in the printing pose by default, or `--part` to say so. Had to: export `Case`, `Lid` and `parts/knob.py`
   one at a time and check the STL bbox by hand (z 0 to 22.6, 0 to 6, 0 to 15).
   What would have helped: `export` printing the bbox/pose, or a `--print` flag.

9. **Layout of a bigger board.** Fitting the jack (14mm body), the corner bosses (the skill's 8mm rule) and the board took trial
   arithmetic by hand (front gap 8mm, back gap 16mm, side gap 1mm); the skill's example has one board size. A param-driven
   `bosses_at()` placement that avoids the board would help.

Also: used `python -c "help(aicad.no_interference)"` once to look for a tolerance argument. That is the package's docstring,
which borders on reading `src/`; flagging it. It showed there is none.

## 3. Commands that failed

- `aicad build parts/pcb.py` (exit 1): `unknown-role` `Extrude has no face 'top'` (a cylinder/extrude's roles are `end`/`start`; Box and Cylinder have `top` aliases, a generic `Extrude` does not).
- `aicad build parts/enclosure.py` (exit 1): `duplicate-name 'jack_seat' is already a feature` (ports and features share one namespace).
- `aicad build parts/enclosure.py` (exit 1): `no-effect shell thickness=2mm did not hollow the solid`, when `Chamfer(edges_of=body.bottom)` came before `Shell`; moving the chamfer after the shell fixed it. The message does not say a prior chamfer was the cause.
- `aicad build parts/enclosure.py` (exit 1): `FAIL no_interference(knob, pcb) overlap by 7.50207mm3` (the press fit); then `FAIL checks cannot multiply 4mm by 1mm`; then `FAIL checks Meeting has no face 'volume'`; then my own check failed on float noise (0.05 vs 0.0500000001), fixed with a 0.04mm lower bound.
- `aicad test --root ...` (exit 2): `unrecognized arguments: --root`; `test` takes the project dir positionally (`aicad test [dir]`), unlike build/measure/render. Also `aicad render --views right --section yz:11` was my own mistake (section planes are offsets, not points; yz:0 is the one I wanted), no error.
- `aicad measure` errors, no exit-code distinction noted: `board_screws[0].diameter` is "a pattern instance; measure one of its faces" (needs `.wall.diameter`); `lid.shaft_hole[0]` "is not a pattern" (single hole); `distance(bosses[0].side, pcb.board)` "pcb.board is a feature" (use a face or the part). I had to guess `.wall.diameter`; the error text helped.
- One shell failure of mine: macOS `sed -i` without `''` (not aicad).

## 4. Renders and exports

All under `docs/superpowers/practice/m6a-probe/project/out/`:

- Renders: `enclosure-iso.png`, `enclosure-front.png`, `enclosure-top.png`, `enclosure-front-section-xz.png`, `enclosure-right-section-yz.png` (through the pot, knob, jack: shows the shaft 8.8mm into the knob, bushing 1.5mm under the lid, the jack body and nut), `print/case-iso.png`, `print/lid-iso.png`, `print/lid-along-z.png`, `print/lid-front-section-xz-m46mm.png` (countersink cones and the end lip), `print/knob-iso-section-xz.png`, `compare/compare.png` and `compare/compare.md` (countersunk vs counterbored lid).
- **Print files, one per piece, in print pose:** `out/print/case.stl`, `out/print/lid.stl`, `out/print/knob.stl`, plus `.3mf` of each. How: `aicad export "parts/enclosure.py:Case" --format stl --out out/print` (also `:Lid`, and `parts/knob.py`). Not `--part`, which writes the assembly pose (see stuck point 8). The board and jack are bought in and not exported.
- Bounding boxes of the print STLs: case 56 x 98 x 22.6mm (z 0 to 22.6), lid 56 x 98 x 6mm (plate on the bed, lip up), knob 24 x 24 x 15mm (bore mouth on the bed).
- Build times (wall clock, warm cache): assembly build 1.5s, render 7s for three views, each export 1.2 to 1.8s, `aicad test` 1.9s, `compare` 3.4s.
- Printing notes (all assumed): case floor down; lid outside face down (countersink cones open toward the bed, 45deg, no support); knob bore mouth down, the bore's 6mm roof is a short bridge (allowed on the bore only); calibrate `[fits] press` and the 2.25mm self-tap pilot on a coupon.
