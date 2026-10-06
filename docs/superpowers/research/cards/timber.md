# Research note: the `timber` card (US dimensional lumber, EN 336 sections, plywood)

M2e Task 9. Read 2026-10-06. This note records where each value of `src/aicad/cards/timber.py` comes from, which of
the brief's starting values it confirms or corrects, and how conflicts were settled (M2e Decision 4). No standard's
text is copied: values only, with their places. EN 336, EN 338, EN 1995-1-1, EN 315 and the NDS were not bought, and
no third-party copy of any was opened.

**Limits (first round; see Fix round 1).** In the first round no PDF's text could be extracted (PS 20, PS 1, the NDS
supplement), so values came from HTML tables quoting them. In fix round 1 PS 20-25 table 3, the NDS Supplement (2024)
table 4A with its adjustment factors, and PS 1-22 table 10 were read directly with `pdftotext`, and the card now cites
them (kind `standard`).

## Sources

| key in the card | source | where | kind | URL | read |
|---|---|---|---|---|---|
| `PS20` | NIST, Voluntary Product Standard PS 20-25, *American Softwood Lumber Standard* | table 3, nominal and minimum-dressed sizes of boards, dimension and timbers (dry); 5.3.1 lengths | standard | https://www.nist.gov/system/files/documents/2024/12/11/PS%2020-25%20Final.pdf | 2026-10-06 (read with pdftotext, fix round 1) |
| `SFPA_LENGTHS` | SFPA, *Specification Guidelines* | standard lengths 8 to 20ft in 2ft steps | maker | https://www.southernpine.com/resources/specifying-southern-pine-lumber/specification-guidelines/ | 2026-10-06 |
| `NDS_4A` | AWC, *NDS Supplement* (2024), *Design Values for Wood Construction*, chapter 4 | table 4A, Spruce-Pine-Fir No.1/No.2: Fb 875psi, E 1,400,000psi | standard | https://awc.org/wp-content/uploads/2026/08/AWC_NDS2024-Supplement_20240719_Chapter-4-Reference-Design-Values_Website-1.pdf | 2026-10-06 (read with pdftotext, fix round 1) |
| `NDS_CF` | the same | table 4A adjustment factors: size factor CF for Fb (2"&3" and 4" thick columns) | standard | (as above) | 2026-10-06 |
| `POLARLOG` | Polarlog, *C24 timber: strength classes and grading* | C16: fm,k 16N/mm2, E0,mean 8kN/mm2, density 310kg/m3 | maker | https://www.polarlog.fi/en-gb/knowledge-base/c24-timber-strength-classes-grading | 2026-10-06 |
| `EC5` | Roy Mech, *Timber* (EN 1995-1-1) | kmod for solid timber (table 3.1), gamma_M 1.3, kh = (150/h)^0.2 at most 1.3 | public | https://roymech.org/Related/Construction/Timber | 2026-10-06 |
| `STRUCTVILLE` | Structville, *Design of Timber Beams* | 3, partial safety factors: permanent 1.35, variable 1.5 (UK NA to BS EN 1990 table NA.A1.2(B)), gamma_M 1.3 (UK NA to EC5 table NA.3); 5, kmod 0.8 (EC5 table 3.1) | public | https://structville.com/2020/04/structural-design-of-timber-beams.html | 2026-10-06 (fix round 2) |
| `TIMBERLINK` | Timberlink, *strength graded kiln dried carcassing* (C24, regularised) | 47 x 75 to 47 x 300mm, 75 x 100 to 75 x 225mm; lengths 1.8 to 7.2m in 0.6m steps | maker | https://www.timberlink.co.uk/timber-sheet-materials/sawn-timber/building-carcassing-timber/strength-graded-kiln-dried-joists | 2026-10-06 |
| `JEWSON` | Jewson, *carcassing timber* | regularised finished 45 x 45 to 45 x 220mm | maker | https://www.jewson.co.uk/timber/sawn-carcassing-timber/carcassing-timber | 2026-10-06 |
| `CLS_MERCHANTS` | Timberonline (and Screwfix, MKM listings), CLS stud timber | 38 x 63, 38 x 89, 38 x 140mm | maker | https://www.timberonline.co.uk/collections/stud-wall-timber | 2026-10-06 |
| `UK_STOCK` | the merchants above together | the EN 336 target sizes stocked (the metric `section` rule's source) | maker | (as above) | 2026-10-06 |
| `PS1` | NIST, Voluntary Product Standard PS 1-22, *Structural Plywood* | table 10, thickness requirements by Performance Category; 5.4, the 1220 x 2440mm (48 x 96in) panel | standard | https://www.nist.gov/document/ps-1-22-final-clean-10-02-2023 | 2026-10-06 (read with pdftotext, fix round 1) |
| `APA` | APA, *How to Read an APA Trademark Stamp* | Performance Category; a 3/4in panel is the 23/32 category, 1/2in 15/32 | maker | https://www.apawood.org/guides-tools-training/how-to-read-an-apa-trademark-stamp/ | 2026-10-06 |
| `RIGA_PLY` | Latvijas Finieris, *Riga Ply* | birch thicknesses 4, 6.5, 9, 12, 15, 18, 21, 24, 27, 30mm and more; 1220/1250 x 2440/2500mm | maker | https://www.finieris.com/products/riga-ply/ | 2026-10-06 |
| `PLY_THICKNESS` | PS 1-22 table 10 and Riga Ply together | the plywood rule's source | standard | (as above) | 2026-10-06 |
| `MODEL_TOL` | the makers' tolerances | EN 336 T2 +/-1mm; EN 315 sanded -(0.4+0.03t)/+(0.2+0.03t)mm (Better Plywood); PS 1-22 table 10 sanded +/-1/64in | typical | https://www.betterplywood.com/knowledge/tolerance/ | 2026-10-06 |
| `E1_SAWHORSE`, `E1_TOTE` | aicad 1e research, the sawhorse and tool tote references; AWC DCA 6 (Pittdes' summary: a beam bears on its post through a notch or cap, not side-fastened); Woodsmith, *Making Your Own Cutting Diagrams*; 30 Minute Woodshop's and Crafted Workshop's totes | conventions | typical | evals/tasks/fresh/sawhorse/reference.md ; evals/tasks/fresh/tool_tote/reference.md ; https://www.pittdes.com/post/deck-s-requirements ; https://www.woodsmith.com/article/making-your-own-cutting-diagrams/ | 2026-10-06 |
| `STATICS` | Baker and Haynes, *Engineering Statics: Open and Interactive*, 9.2 | slipping vs. tipping | public | https://engineeringstatics.org/Chapter_09-slipping-vs--tipping.html | 2026-10-06 |
| (corroboration of `PS20`; the first round's source) | SFPA, *Standard Sizing* | boards and dimension lumber dressed S4S, dry | maker | https://www.southernpine.com/resources/specifying-southern-pine-lumber/standard-sizing/ | 2026-10-06 |
| (corroboration of `NDS_4A`, `NDS_CF`; the first round's sources) | NLGA *Standard Grading Rules* sec. 16; STRUCTURE magazine, *Robust Lumber Specifications*; Hansen Pole Buildings, *NDS Size Factor (Cf)* | SPF No.1/No.2 Fb 875psi, E 1.4e6psi; CF | maker / public | https://nlga.org/wp-content/uploads/2016/02/NLGA-GR-2017-Section-16-U.S.-Lumber-Design-Values-Paras.-900-910-pgs.-261-286.pdf ; https://www.structuremag.org/article/robust-lumber-specifications-on-construction-documents/ ; https://www.hansenpolebuildings.com/2024/02/nds-size-factor-cf-for-lumber/ | 2026-10-06 |
| (corroboration of `POLARLOG`) | TDUK (formerly TRADA), *C16 and C24 timber: your questions answered* | the class number is fm,k | public | https://timberdevelopment.uk/c16-c24-timber-your-questions-answered/ | 2026-10-06 |
| (context, not a card key) | Edinburgh Napier CWST (D. Ridley-Ellis), *EN 336 and UK customary sizes* (2016) | tolerance classes T1, T2; reference moisture 20%; customary sizes | public | https://blogs.napier.ac.uk/cwst/en336-customary-sizes/ | 2026-10-06 |
| (corroboration of `APA`) | RoyOMartin, plywood products | stamped categories 1/4 (0.234in), 11/32, 15/32, 19/32, 23/32 (sanded 0.703in) | maker | https://royomartin.com/rom_product_tags/plywood/ | 2026-10-06 |

## Values

(The first round's values below are kept as researched; where fix round 1 re-sourced them to the standards, the
source table above and the fix round sections give the keys the module now uses.)

### Dimensional lumber (`dimensional`)

Dry dressed sizes, PS 20 table 3 as SFPA tables them: thickness 1 -> 3/4in, 2 -> 1-1/2, 3 -> 2-1/2, 4 -> 3-1/2; width
2 -> 1-1/2, 3 -> 2-1/2, 4 -> 3-1/2, 6 -> 5-1/2, 8 -> 7-1/4, 10 -> 9-1/4, 12 -> 11-1/4in. **Confirmed** (the brief's
2x4 = 38 x 89mm; exactly 38.1 x 88.9mm). Stock lengths 8 to 20ft in 2ft steps (`SFPA_LENGTHS`; Wikipedia gives 6 to
24ft, merchants stock 8 to 16ft: SFPA's range is the maker's).

**Design values (brief: "SPF No.2 bending from the NDS supplement").** Fb = 875psi (6.03MPa) for SPF No.1/No.2, E =
1,400,000psi (9653MPa): **confirmed**, from NDS Supplement (2024) table 4A itself (`NDS_4A`, read in fix round 1; the
NLGA rules, STRUCTURE and CECalc agree). `fb` is Fb times table 4A's size factor CF (`NDS_CF`): 2in and 3in thick 1.5
(2 to 4in wide), 1.3 (6in), 1.2 (8in), 1.1 (10in), 1.0 (12in); 4in thick 1.5, 1.3, 1.3, 1.2, 1.1. A 2x4's fb is
9.05MPa. It is an allowable stress (ASD): normal load duration, dry service, a single member (the repetitive-member
factor 1.15 is not applied). 1x boards are not graded in table 4A: their `fb` is None.

### Metric sections (`metric`)

EN 336 sets the permitted deviations on a target size (T1, sawn: -1/+3mm up to 100mm, -2/+4mm to 300mm; T2,
planed: +/-1mm, +/-1.5mm; reference moisture 20%: `NAPIER`), not the sizes. The sizes accepted are those UK merchants
stock: CLS 38 x 63, 89, 140 (`CLS_MERCHANTS`) and 38 x 114, 184, 235 (Napier's list only: `public`, so `thickness` and
`width` are in `PUBLIC_ONLY`); sawn 47 x 75 to 300 and 75 x 100 to 225 (`TIMBERLINK`); regularised 45 x 45 to 220
(Jewson). The brief's `metric(38, 89)` is CLS. Lengths 1.8 to 7.2m in 0.6m steps (`TIMBERLINK`; Napier's "2.4 to 5.4m
in 0.3m" is a public summary).

**Design values (brief: "C16 from EN 338").** fm,k 16N/mm2, E0,mean 8000N/mm2: **confirmed** (`POLARLOG`; TDUK and
Roy Mech the same). `fb` is EN 1995-1-1's design value: kmod 0.8 (medium-term, service class 1 or 2) x kh
((150/h)^0.2, at most 1.3, for a depth h under 150mm, the width on edge) x fm,k / gamma_M 1.3: 38 x 89mm C16 gives
10.93MPa. It is compared with the stress under factored loads, unlike the US fb. (BS 5268-2's old permissible 5.3MPa
for C16, from a merchant's page, is not used: the standard is withdrawn.)

### Plywood (`plywood`)

- US panels by their everyday name: "1/4" (1/4 category), "3/8" (11/32), "1/2" (15/32), "5/8" (19/32), "3/4" (23/32 =
  18.26mm): the Performance Categories as RoyOMartin stamps them (`ROYOMARTIN`, `APA`). **Corrected**: the brief's
  plywood thicknesses were nominal; a "3/4in" panel is 23/32in. RoyOMartin's sanded 23/32 stamps 0.703in (17.86mm),
  within the card's 0.5mm of 18.26mm. 48 x 96in sheets (`APA`).
- European sheets in mm: 4, 6.5, 9, 12, 15, 18, 21, 24, 27, 30 (`RIGA_PLY`; Koskisen and Metsä list the same), actual =
  nominal within EN 315's tolerance (18mm sanded: -0.94/+0.74mm). 1220 x 2440mm sheets (also 1250 x 2500, 1525 x 1525).
  UK softwood structural ply (12, 18mm; one maker 12.5 and 18.3mm actual) falls within 0.5mm of these.

### The rule's tolerance

`SECTION_TOL` 0.5mm (typical, `MODEL_TOL`): inside every maker's tolerance on the stock, and far below the 12.7mm a
2x4 drawn at its nominal 2 x 4in is off. The brief's 0.5mm, confirmed as a modelling tolerance.

## Conflicts and how they were settled

1. **PS 20's table number.** One fetch of ALSC's copy called it "Table 1"; the search index of PS 20-05, -20 and -25
   titles it table 3. The card cites SFPA's table (after PS 20's table 3).
2. **Stock lengths.** SFPA 8 to 20ft (2ft steps); Wikipedia 6 to 24ft; merchants 8 to 16ft. The maker's: SFPA.
3. **C16 density.** 310kg/m3 characteristic (most sources); Engineering ToolBox's 370 is the mean. Not used by a
   rule.
4. **Plywood "3/8".** RoyOMartin stamps sanded 11/32 CAT and sheathing 3/8 CAT (0.354in); the card takes 11/32in
   (8.73mm), and 3/8 CAT's 0.354in (8.99mm) is within 0.5mm of it.

## Conventions

| id | text, in short | source |
|---|---|---|
| `cut-list` | a cut list in stock lengths (or on sheets), kerf and end trim, boards to buy | `E1_SAWHORSE` (and Woodsmith) |
| `bearing` | a beam bears on wood, never on screws or bolts in shear alone | `E1_SAWHORSE` (and AWC DCA 6) |
| `bracing` | a frame on legs braced in both planes | `E1_SAWHORSE` (NC residential code AM109.1.4's two directions for a freestanding deck; Fine Woodworking's sawhorse) |
| `bending` (Dimensional) | a beam's bending by allowable stress, unfactored load, against `spec.fb` | `NDS_4A` |
| `bending` (Metric) | a beam's bending by EC5's limit states, factored load (1.35 permanent, 1.5 imposed), against `spec.fm_d` | `STRUCTVILLE` (public: in `PUBLIC_ONLY`) |
| `handle` | a hardwood dowel, glued and pinned, its bending worked out | `E1_TOTE` |
| `tipping` | the side force that tips a free-standing object: weight x half the base over the push's height | `STATICS` (public: in `PUBLIC_ONLY`) |

## How the rule measures

`section` reads the body's own axes from its flat faces (`Measure.flat_axes`) and its sizes along them
(`Measure.span`); "Fix round 1" and "B3" below say how, and what a pass means.

## Keywords

`lumber`, `dimensional lumber`, `PS 20`, `EN 336`, `EN 338` and `spruce-pine-fir` raise the `card-available` hint.
The bare stock sizes (`2x4`, `2x3`, `4x4`, `1x2` and the rest) are `WEAK_KEYWORDS` since the M2e final review, with
`timber`, `plywood`, `stud`, `CLS`, `C16`, `C24`, `SPF` and `PS 1`: `aicad catalog 2x4` still finds the card, but a
size alone names no card, since a Gridfinity bin is "2x3", a battery holder "1x2" and a brick "2x4". A size beside a
wood word does (the re-review found "2x4 legs" and "2x4 studs" had lost the hint): `HINT_KEYWORDS`, generated from
the stock sizes, holds each size followed by lumber, timber, stud(s), board(s), leg(s) or post(s), and each size's
plural ("2x4s"). They count for the hint alone, so the card's keyword list stays short.

## Fix round 1 (review, 2026-10-06)

**Standards read directly** (`pdftotext`):
- NIST PS 20-25, table 3 (https://www.nist.gov/system/files/documents/2024/12/11/PS%2020-25%20Final.pdf): boards
  1 -> 3/4in, dimension 2 -> 1-1/2, 3 -> 2-1/2, 4 -> 3-1/2; widths 2 -> 1-1/2 ... 5 -> 4-1/2 (114.3mm), 8 -> 7-1/4
  (184.2mm), 10 -> 9-1/4 (235.0mm), 12 -> 11-1/4. All confirmed; `PS20` replaces SFPA's table for the sizes, and
  cites 38 x 114, 184 and 235mm (PS 20's 2x5, 2x8, 2x10 metric column), so no metric size is public-only. 5.3.1:
  standard lengths in 1 or 2ft multiples as the grading rules say (SFPA's 8 to 20ft stays the stock-length source).
- AWC NDS Supplement (2024), chapter 4 (https://awc.org/wp-content/uploads/2026/08/AWC_NDS2024-Supplement_20240719_Chapter-4-Reference-Design-Values_Website-1.pdf):
  table 4A, Spruce-Pine-Fir No.1/No.2, "2in & wider": Fb 875, Ft 450, Fv 135, Fc-perp 425, Fc 1,150psi, E 1,400,000,
  Emin 510,000psi, G 0.42, NLGA. Its adjustment factors' size factor CF for Fb, No.1/No.2/No.3: 2in and 3in thick, 1.5
  (2 to 4in wide), 1.4 (5in), 1.3 (6in), 1.2 (8in), 1.1 (10in), 1.0 (12in), 0.9 (14in+); 4in thick 1.5, 1.4, 1.3,
  1.3, 1.2, 1.1, 1.0. `fb` now covers 3x and 4x stock (`NDS_CF`), and `NDS_4A`/`NDS_CF` (standard) replace the NLGA
  excerpt and the public summary.
- NIST PS 1-22, table 10 (https://www.nist.gov/document/ps-1-22-final-clean-10-02-2023): Performance Categories 1/4,
  5/16, 11/32, 3/8, 7/16, 15/32, 1/2, 9/16, 19/32, 5/8, 11/16, 23/32, 3/4, 13/16, 7/8, 1, 1-1/8, 1-1/4, each with
  unsanded (+/-1/32in to 13/16) and sanded (+/-1/64in to 3/4) limits centred on the category's thickness; 5.4's
  1220 x 2440mm (48 x 96in) panel. `plywood()` now takes a category ("23/32", "3/4 CAT", "1-1/8 PERF CAT") as well as
  the everyday names (APA: "3/4" is the 23/32 category); a "3/4 CAT" panel is 19.05mm, a "3/4" one 18.26mm.

**C16's bending is `fm_d`.** EN 1995-1-1's design strength against factored loads (kmod 0.8, kh, gamma_M 1.3; Roy
Mech, public, so `fm_d` and `kh_depth` are in `PUBLIC_ONLY`) is `Metric.fm_d`; `Metric` has no `fb`. Dimensional's
`fb` stays the NDS allowable stress against unfactored, normal-duration loads. Each family has its own `bending`
convention naming the load to compare against. `KH_DEPTH` is `sourced(150mm, EC5)`.

**The section rule for any stock.** `Measure.long_axis` and `Measure.section` are gone (nothing else used them);
`Measure.flat_axes` gives n1 (the largest set of flat faces' normal), n2 (the next set's, made square to n1) and
n1 x n2, and the rule reads the body's `span` along each. A board passes when two of the three sizes are its
thickness and width (a block t x w x L is that stock whichever way its grain runs): a 1x12 shelf 250mm long, a 2x12
cleat 200mm long, a 2x4 block 80mm long and an offcut 30mm long, turned or not, all pass. Plywood's thickness is the
size along n1, any outline (a disc). Limits: a plywood strip narrower than it is thick reads its width as its
thickness; a round body has no width.

## Card gaps (M2e follow-up, 2026-10-06)

### B3: what `section` measures

The cards-arm pilot's workbench agent could not tell what `section` measures, and its angled knee brace passed.

**The pass is correct.** A brace cut from a 2x4 at 45deg is a 2x4 section: `flat_axes` takes n1 from its broad faces
(the thickness), n2 from its edges (the width), and the length along both, so its sizes are 88.9 x 38.1mm and its
length along the edge. Checked with braces 400 and 200mm long, both ends cut toward each other (a trapezoid) or
parallel: all pass, with the length along the long edge. In the 200mm trapezoid the two angled ends together outweigh
the edges (about 9,550 against 8,440mm2), but they lie in two directions, so neither set alone outweighs the edges
and n2 stays square to them. A brace cut from a 2x6 fails (139.7mm wide). No value changed.

**Said in the card.** The `section` rule's text (Dimensional, Metric) now begins "the board's three sizes along its
own axes (square to its largest flat faces, square to the next largest set, and along both)", says two of them are
the stock's thickness and width and the third its length, so a board laid flat or on edge, turned, or with angled ends
passes. The `board` role's doc says which axis gives which size. `aicad card timber` prints both.

**The limit kept.** A short piece whose angled ends all lie in one direction and outweigh its edges (a parallelogram
offcut cut at 45deg, its edges shorter than about 1.4 times its width) would take n2 from the ends: the limit `Measure.flat_axes` already states (an oblique second set skews n2), unchanged.
