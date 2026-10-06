# Research note: the `cells` card (AA, AAA, C and D cells; Keystone battery contacts)

M2e Task 8. Read 2026-10-06. This note records where each value of `src/aicad/cards/cells.py` and of the catalog's
battery contacts (`Contact`, `KEYSTONE_209` and the rest, `src/aicad/catalog/data.py`) comes from, which of the
brief's starting values it confirms or corrects, and how conflicts were settled (M2e Decision 4). No standard's text
is copied: values only, with their places.

IEC 60086-1 and -2 (and ANSI C18.1) are sold, not read. No registration form was filled in, and no third party's
copy of either standard was opened. The cells' sizes come from the makers' datasheets, which print the standard
dimensions (Panasonic's say "dimensions comply with ANSI and IEC standards").

## Sources

| key in the card | source | where | kind | URL | read |
|---|---|---|---|---|---|
| `ENERGIZER_AA` | Energizer E91 product datasheet, form E91NA1018 | "Industry Standard Dimensions" drawing | maker | https://data.energizer.com/pdfs/e91.pdf | 2026-10-06 (PDF read) |
| `ENERGIZER_AAA` | Energizer E92 product datasheet, form EBC-1103-M | the same drawing | maker | https://data.energizer.com/pdfs/e92.pdf | 2026-10-06 |
| `ENERGIZER_C` | Energizer E93 product datasheet, form E93GL1019 | the same drawing | maker | https://data.energizer.com/pdfs/e93.pdf | 2026-10-06 |
| `ENERGIZER_D` | Energizer E95 product datasheet, form E95GL1019 | the same drawing | maker | https://data.energizer.com/pdfs/e95.pdf | 2026-10-06 |
| `PANASONIC_AAA` | Panasonic Industrial LR03XWA datasheet, form AAAInd PEC-6.2009 | dimensions table (A max, B min, C min, F max, G min, OD) | maker | https://api.pim.na.industrial.panasonic.com/file_stream/main/fileversion/3682 | 2026-10-06 |
| (corroboration) | Panasonic Industrial LR6XWA (form AAInd PEC-6.2009), LR14XWA (form CInd PEC-6.2009), LR20XWA (form DInd PEC-2.2009) | dimensions tables | maker | `.../fileversion/3678` (and 3680), `3679`, `3681` on the same host | 2026-10-06 |
| (corroboration) | Duracell MN1500, MN2400, MN1400, MN1300 datasheets (MNxxxx_US_CT, 8/06) | dimensions ("ANSI standards"; C and D "IEC/ANSI standards") | maker, hosted by a retailer (Battery Junction): counted in the AAA least-length vote (below) | https://files.batteryjunction.com/frontend/files/duracell/datasheet/Duracell-MN1500-Datasheet.pdf (and MN2400, MN1400, MN1300) | 2026-10-06 |
| (corroboration) | Panasonic Energy Europe, LR6 Pro Power technical specifications (01/2010) | "IEC Dimensions (mm)" table | maker, hosted by a retailer (Mega-Piles) | https://www.mega-piles.com/im/PANASONIC-PRO-POWER-AA-LR6-ALCALINE-X8_1635.pdf | 2026-10-06 |
| `KEYSTONE_SNAP`, `KEYSTONE_LAYOUT`, the catalog contacts | Keystone Electronics, *Full Line Catalog M65* (Keystone Europe's copy) | p. 14 snap-on contacts (204, 238, 202, 294, 209, 228, 288, 210, 290/291, 292); p. 18 spring & button contacts (5240, 5241, 5242, 5250, 5251, 5252/5253); p. 36 and p. 37 "battery contacts layout & mounting details" ('L' tables) | maker | https://keystone-europe.com/wp-content/uploads/catalog-keystone-europe.pdf | 2026-10-06 (pages rendered with `pdftoppm` and read) |
| `HINTS` | Energizer, *Battery Compartment and Device Design Considerations* (2020) | p. 7 industry standards; p. 8 battery interconnections (pressure contacts, force); p. 10 battery reversal protection; p. 11 series | maker | https://data.energizer.com/wp-content/uploads/2021/02/designhints_catalog.pdf | 2026-10-06 |
| `SAFETY` | Energizer, *Design and Safety Considerations (Battery Operated Devices)*, March 2004 | pp. 1 to 3: reversed insertion and polarity symbols; let batteries vent, no encapsulation; contact force; sharp edges and labels; size from the standard, not samples | maker | https://data.energizer.com/pdfs/design_and_safety_considerations.pdf | 2026-10-06 |
| `E1` | aicad 1e research, `evals/tasks/fresh/battery_box/reference.md` | must-haves cell-bays (bay 14.7 to 15.5mm: the cell's 14.5 plus 0.2 to 0.5mm), wire-exit, reversal-ribs (5.5 to 7mm), series-contacts (Keystone 209, 228, 290/291 on 1.52 to 1.78mm panels) | typical | — | 2026-10-06 (read by exact path) |
| `PRELOAD_SRC` | the makers' spring travel, computed from Keystone's layouts (below) | — | typical | — | 2026-10-06 |

Pages that gave nothing usable: keyelco.com (blocked by its bot screen; not bypassed), Digi-Key's HTML rendering of
the LR03XWA sheet (gone, 410), Farnell's copy of the Duracell sheet (timed out). The Keystone catalog also exists as a
distributor's copy of its battery section (jmsemiconductores.com) and an older 2005 battery-products PDF on
octopart; both were used only to find the pages, the values are read from Keystone Europe's own catalog.

## Values

### The cells (`cell(size)`, and the holder's cell values)

All four makers' sheets agree on every value but two: the AA's and the AAA's least length.

| value | AA (R6/LR6) | AAA (R03/LR03) | C (R14/LR14) | D (R20/LR20) | card fields | source |
|---|---|---|---|---|---|---|
| diameter | 13.5 to 14.5mm | 9.5 to 10.5mm | 24.9 to 26.2mm | 32.3 to 34.2mm | `d_min`, `d_max` | Energizer (Duracell, Panasonic the same) |
| length overall (button top to negative end) | 49.5 to 50.5mm | **43.5** to 44.5mm | 48.5 to 50.0mm | 59.5 to 61.5mm | `l_min`, `l_max` | Energizer; AAA least: Panasonic |
| positive button across, at most | 5.5mm | 3.8mm | 7.5mm | 9.5mm | `pip_d` | Energizer (Panasonic "F max") |
| positive button proud, at least | 1.0mm | 0.8mm | 1.5mm | 1.5mm | `pip_h` | Energizer (Panasonic "G min") |
| flat negative end across, at least | 7.0mm | 4.3mm | 13.0mm | 18.0mm | `neg_d` | Energizer (Panasonic "C min") |

Conflicts, settled by Decision 4 (the value most makers' drawings agree on):

- **AA least length.** Energizer E91, Duracell MN1500 and Panasonic Industrial LR6XWA give 49.5mm (the ANSI limit, as
  Duracell says); Panasonic Europe's LR6 sheet gives IEC's 49.2mm. Three makers to one: **49.5mm**. A bay drawn at `bay_length()` still
  presses a 49.2mm cell 1.2mm (a 49.5mm one 1.5mm); one at the band's very top, 0.2mm.
- **AAA least length.** Duracell MN2400 and Panasonic LR03XWA give 43.5mm, Energizer E92 43.3mm: **43.5mm**. This
  value rests on Duracell's sheet, which is hosted by a retailer (Battery Junction), not by Duracell: without it the
  vote is one to one (Panasonic 43.5mm, Energizer 43.3mm). The consequence: an Energizer AAA as short as its own
  sheet allows, 43.3mm, is pressed 0.7mm in a bay drawn at `bay_length()` (a 43.5mm one 0.9mm), and only 0.3mm in a
  bay at the band's very top (the card's `preload` asks 0.5mm of a 43.5mm cell).

The brief's starting values (IEC 60086 maximum and minimum diameter and length, the positive terminal's size) are
confirmed with these numbers; the negative terminal's least diameter is new (the reversal ribs' upper limit).

### The battery contacts (catalog `Contact`, Keystone M65)

Every reach is measured from the contact's **seat**, the face it mounts on facing the cell: a snap-on contact's
panel's inner face, a plate contact's wall. Those are the faces Keystone's layout tables measure 'L' between (p. 36:
"L dim. (inside)" between the two panels' inner faces; p. 37: between the two plates' backs). Keystone's drawings are
in inches; the catalog keeps them in inches.

| contact | style, cell | outline (w x h) | free reach | other | source (p. 14 / p. 18) |
|---|---|---|---|---|---|
| `KEYSTONE_209` | leaf spring, AA | 0.312 x 0.476in | 0.254in REF (6.45mm) | panel 0.060 to 0.070in | p. 14 |
| `KEYSTONE_228` | button, AA | 0.312 x 0.450in | button 0.025in (0.64mm) | panel | p. 14 |
| `KEYSTONE_290`, `_291` | dual (left, right), AA | 0.820 x 0.449in | leaf 0.250in REF (6.35mm), button 0.027in (0.69mm) | pitch 0.570in (14.5mm), panel | p. 14 |
| `KEYSTONE_204` | leaf spring, AAA | 0.250 x 0.358in | 0.195in REF (4.95mm) | panel | p. 14 |
| `KEYSTONE_238` | button, AAA | 0.234 x 0.338in | button 0.011in (0.28mm) | panel | p. 14 |
| `KEYSTONE_5240` | button plate, C | 0.750 x 0.750in | 0.062in (1.57mm) | wall-mounted | p. 18 |
| `KEYSTONE_5241` | coil spring plate, C | 0.750 x 0.750in | 0.646in (16.41mm) | wall-mounted | p. 18 |
| `KEYSTONE_5250` | button plate, D | 0.728 x 1.260in | 0.059in (1.50mm) | wall-mounted | p. 18 |
| `KEYSTONE_5251` | coil spring plate, D | 0.728 x 1.260in | 0.847in (21.51mm) | wall-mounted | p. 18 |

Snap-on contacts "clip easily onto .060 (1.52) to .070 (1.78) wall" (p. 14): `panel_min`, `panel_max`, the `panel`
rule. Confirms the brief and 1e's reference (1.52 to 1.78mm).

**Working reach.** Keystone publishes no compressed height, spring rate or contact force. Its layout tables (pp. 36
and 37) give each pair's seat-to-seat 'L', "reflecting initial insertion deflection", for a named cell length; the
spring's working reach is that 'L' less the cell and the button opposite. Keystone's cell lengths are the longest
standard cells (AA "1.98in (50.3)", the 50.5mm maximum truncated in inches; AAA 1.75in, 44.5mm; C 1.97in, 50.0mm),
so the card computes with the longest cell, and takes the least reach of the family's layouts:

| pair (Keystone's 'L') | working reach | note |
|---|---|---|
| AA 209 with 228, and 209/228 with 290/291: 2.13in (54.10mm) | 2.13in - 50.5mm - 0.027in = **2.92mm** (the dual's larger button; with the 228's, 2.97mm) | 209 with 209, 2.27in, presses each leaf to 3.58mm: Keystone's AA rows disagree by about 0.5mm, both rounded to 0.01in |
| AAA 204 with 238: 1.87in (47.50mm) | 1.87in - 44.5mm - 0.011in = **2.72mm** | 204 with 204, 1.97in: 2.77mm each |
| C 5240 with 5241: 2.25in (57.15mm) | 2.25in - 50.0mm - 0.062in = **5.58mm** | (the table's first row reads "5220 with 5241", a misprint for 5240) |
| D 5250 with 5251: 2.75in (69.85mm) | 2.75in - 61.5mm - 0.059in = **6.85mm** | Keystone's table gives the D cell as "2.24 (56.9)", a transposition of 2.42in (61.5mm), the length all three cell makers give: with 56.9mm the spring would be pressed to 11.5mm |

**Corrections to the brief.**

- *"contact force"*: Keystone publishes none, for any contact. The card carries Energizer's guidance instead (half a
  pound to two pounds force, `force_min`/`force_max`: 2.22 to 8.9N; M2e Task 9 gave aicad a `force` unit, in newtons,
  replacing the grams-force first used) in the `force` convention.
- *"free and working lengths"*: Keystone gives the free reach (REF) on each drawing; the working reach is derived from
  its layouts as above, not printed.
- *"spring, flat and dual"*: Keystone calls the flat contact a "button"; the catalog's style is `"button"` (`lookup`
  also finds it as "flat").
- *C and D duals* (5242, pitch 0.984in, 25.0mm; 5252/5253, 1.319in, 33.5mm) are not carried: their pitch is under the
  cell's largest diameter (26.2mm, 34.2mm), so the cells cannot sit on the contacts' centres, and the drawings do not
  say how the bays are laid out. The AA dual's pitch, 0.570in (14.5mm), equals the AA's largest diameter, as 1e's
  reference expects (14.5mm centres).

### The holder (`holder(cell, count, contact)`)

| value | card field | figure | source |
|---|---|---|---|
| bay diameter | rule `bay-diameter`, `bay_diameter()` | at least `d_max` plus the build's `[fits] clearance`; at most that plus `bay_margin` | `SAFETY` (size from the standard); 1e's reference for the margin |
| bay margin | `bay_margin` | 0.5mm, typical: 1e's reference allows a bay 0.2 to 0.5mm over the cell beyond its clearance (14.7 to 15.5mm round a 14.5mm AA); the helper draws `d_max` plus the allowance, the rule allows 0.5mm more, so a printer's 0.6mm allowance still passes | `E1` |
| bay length | rule `bay-length`, `bay_range()`, `bay_length()` | between the seats: from `l_max` + spring working + button reach, to `l_min` + spring free + button reach - `preload` | `KEYSTONE_LAYOUT` |
| preload | `preload` | 0.5mm, typical: Keystone publishes no spring rate, so no force can be computed. Its own layouts press the shortest standard cell's springs 1.2mm (AAA 204/238) to 12.7mm (D 5250/5251); half a millimetre is under the least, so no maker layout fails, and a bay a printer's 0.2mm long still presses | `PRELOAD_SRC` |
| panel | rule `panel` | the panel edge `panel_min` to `panel_max` thick, at least the wider contact's width long | `KEYSTONE_SNAP` |
| AA dual pitch | `pitch`, convention `links` | 0.570in (14.5mm) | `KEYSTONE_SNAP` |
| contact force | `force_min`, `force_max`, convention `force` | half a pound to two pounds force (2.22 to 8.9N) | `SAFETY` p. 2 (and `HINTS` p. 8) |

The bands each size's default pair gives (mm, between the seats):

| size, pair | least (longest cell) | most (shortest cell, 0.5mm press) | `bay_length()` | Keystone's 'L' |
|---|---|---|---|---|
| AA, 209/228 | 54.05 | 56.09 | 55.07 | 54.10 |
| AAA, 204/238 | 47.50 | 48.23 | 47.87 | 47.50 |
| C, 5241/5240 | 57.15 | 65.98 | 61.57 | 57.15 |
| D, 5251/5250 | 69.85 | 82.01 | 75.93 | 69.85 |

Keystone's own 'L' is each band's least: the card asks for no less than the maker's layout presses the longest cell's
spring. `bay_length()` draws the middle, so a printer's error either way passes.

### Conventions

| id | what | source |
|---|---|---|
| `standard` (cell) | size the bay and contacts from the standard's limits, not a measured cell | `SAFETY` p. 3 ("based on ... standard dimensions, not upon measurement of physical samples") |
| `reversal-ribs` | ribs round the positive contact: an opening over `pip_d` and under `neg_d` (AA 5.5 to 7mm, AAA 3.8 to 4.3mm, C 7.5 to 13mm, D 9.5 to 18mm), standing no further than the button is proud; a reversed cell in a string of three or more is charged and vents | `HINTS` p. 10 ("include plastic ribs ... to prevent incorrect installation"); confirms the brief's 5.5 to 7mm for AA |
| `polarity` | + and - marks at each bay's ends, the cell type named; no sharp edge that cuts a label | `SAFETY` pp. 1 and 2 |
| `vent` | not sealed: alkaline cells give off hydrogen | `SAFETY` p. 2 ("allow batteries to breathe (vent) ... avoid encapsulation"); `HINTS` p. 6 (hydrogen) |
| `wire-exit` | one chamfered hole for the leads from the end contacts' solder ears, a strain relief inside | `E1` (Keystone's "solder ear" on every snap-on contact, p. 14) |
| `series` | cells alternate end for end; say the voltage | `HINTS` pp. 11 to 13 |
| `links` | Keystone's AA dual, 14.5mm, links neighbouring bays | `KEYSTONE_SNAP` |
| `force` | half a pound to two pounds force | `SAFETY` p. 2 |

`PUBLIC_ONLY` is empty: every value rests on a maker's datasheet or catalog, or is marked typical.

## Fix round 1 (review)

- `Contact.maker` is the maker's name alone (`"Keystone"`), the part number in `name`; a value's source reads
  `Keystone Electronics catalog M65, ..., Keystone 209`. The 290/291's height is 0.449in, the drawing's.
- `holder()` also takes a `(spring, button)` pair of `Contact`s of your own (sourced `typical`); the catalog's hint
  shows such a pair, and a test runs it as written.
- The `diameter` rule spans the modelled cell in 18 directions 10deg apart round its axis: a round body passes, a
  square (14.5 to 20.43mm across) or hexagonal (14.5 to 16.74mm) prism fails.
- `envelope()` follows nothing: it is context only; a hand-modelled cell may follow `cell()`.
- `bay` takes a face or a hole pattern ("face or pattern"); a plain cut feature is refused by `follows()`.
- With both contacts modelled, the bay's length runs along the bay's own axis (`Measure.axis`, its round faces'),
  not the line between the contacts, which leans when a contact sits off the axis (the review measured 0.4 to
  0.55mm of error for a contact 3 to 6mm off); a bay with no round face then fails `bay-length` too, saying so.
- The rules do not check the bay's direction against the contacts' axis; a drafted (tapered) bay has no one diameter
  and a drafted end wall is not parallel to the other: both fail, which matters for a moulded holder.
- The catalog matches a contact's own words (its cell, maker and style) whole: "aa spring" finds no AAA contact. A
  one-letter query word is whole too (M2e final review): "c contact" finds the two C contacts, not all ten (the "c"
  of "contact").
