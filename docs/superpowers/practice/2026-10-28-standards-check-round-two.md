# Remembered tables checked against their sources, round two (2026-10-28)

Item 5 of the 2026-10-28 plan (rev 2): the tables the 2026-10-27 and 2026-10-28 test objects wrote from memory, and
the first pass's leftovers (`2026-10-27-standards-check.md`), read against sources from the cloud session's web fetch.
No theaiserver. Where a standard is sold, its free sample, a classification society's rule built on it, a maker's
catalogue or a test lab's report was read, and each `Source` says which. Mismatches changed the table, not the example.

## What matched

| Table | Where in aicad | Read against | Result |
|---|---|---|---|
| EMC, Hailwood-Horrobin | `wood_rules.emc`, `WOOD_HANDBOOK_EMC` | Wood Handbook FPL-GTR-190 ch. 4, eq. 4-5 and table 4-2 (cedengineering.com's reprint) | W, K, K1, K2 in °F match; 6.17, 9.25, 11.96, 16.00% at 30, 50, 65, 80% RH against 6.2, 9.2, 12.0, 16.0 |
| Shrinkage, nine species | `wood_rules.SPECIES` | FPL-GTR-282 ch. 13, table 13-5 (p. 17), and the 1999 table 12-5 | walnut, cherry, maple, ash, beech, birch, poplar, Douglas-fir, white pine match |
| NHLA S2S thicknesses | `wood_rules.QUARTERS` | Wood Handbook 1999 table 5-4; AHEC's guide to NHLA's rules | all seven match (NHLA's book itself unread) |
| ISO 228-1 G threads | `thread.spec.PIPE` | Wikipedia British Standard Pipe; Engineers Edge's tap drills | tpi and major diameter match 1/16 to 2; drills match but 1 1/4 (39.5 against 39.25, both under the 39.59 minor) |
| Whitworth constants | `ISO_228_1` | derived from 55deg; Wikipedia's 0.6403, 0.1373 | match |
| Thread stripping area | `fluid.pressure.STRIPPING` | Machinery's Handbook's formula (Engineers Edge) | match per length, `tan(flank)` for 0.57735; nominal diameters, so a little high |
| Spring rate, index 4 to 20, buckling | `mech.CompressionSpring` | EN 13906-1 iTeh sample table 1; AmesWeb; Shigley's stability limit | match |
| DH wire, G and E | `spring.WIRES` | EN 10270-1 least values; EN 10270-3 table A.1 (Rapid Online) | DH within 9MPa, safe side; G 81.5/70, E 206/185GPa match |
| Seat 1300N, back 450N | `examples/chair` | EN 12520:2015 via SGS reports (back at 70deg or more) | match; back 100mm under its top, stops behind the rear legs (EN 1728 6.4) |
| EC5 nails | `framing_rules` | EN 1995-1-1 8.3 full text (dnaop.com); RoyMech; Taylor Maxwell (rho_k) | 8d, 5d across, 10d unloaded end, 5d unloaded edge, pre-drilled column, min thickness, rho_k 310/350 match |
| Kim and Huang PETG S-N | `flex_rules.PETG_SN` | the paper's Appendix A (mdpi.com) | all 15 points (log10 N), R 0.4, 5Hz, σu 52MPa match |
| ISO 6336-2/-3 terms | `mech.Rating` | IACS UR M56 Rev.4, IRClass 2017, python-gearbox | sigma_H0, Z_H, Z_E, Z_epsilon, Y_F, Y_S, Y_beta, K_Fbeta match the 2006 forms |
| AGMA K_v | `dynamic_factor` | two open programs quoting Shigley eq. 14-27/28 | match (secondary) |
| Bearing life, load factor | `LIFE_TARGET`, `BEARING_LOAD_FACTOR` | JTEKT tables 5-5 and 5-8 | 20000 to 30000h, 1.1 to 1.3 match |
| PWM to 0-10V converter | the router's spindle signal | tinycontrol's LC-LM358-PWM2V sheet | supply 12 to 30V, levels, 1 to 3kHz, 5% match; draw unpublished, as modelled |

## What was wrong, and the fix

1. **Two oaks** (`wood_rules.SPECIES`): the 1999 table's "commercial" rows. Now 2021's white oak 0.00194/0.00376
   (was 0.00180/0.00365) and northern red oak 0.00137/0.00304 (was 0.00158/0.00369). The table is 13-5 and the
   equation 13-3 (were cited as 4-5, chapter 4's density table, and 4-7). Longleaf pine keeps the 1999 row: the
   2021 page's text came out with the pines a row out of step with their names.
2. **The chair's front edge** (EN 12520:2015): 1300N on the centre line 100mm in from the front edge (was 600N, 60mm
   in). The docstring had called 1300N EN 581-2's camping class: that class asks 1100N on the seat and edge and no
   back test (CATAS's table). The chair still stands at 1300N.
3. **Eurocode 5 along the grain** (`framing_rules.along`): 12d for a nail of 5mm or more ((5 + 7|cos a|)d; was 10d
   for all). The shed's nails are under 5mm. aicad does not know a joint's load direction, so ends and edges are
   read as unloaded; the check now names the loaded end's 15d (12d pre-drilled). Reading every end as loaded failed
   the shed's corner studs: the honest fix needs the joint's load, a later step. End grain now also carries no
   lateral load (8.3.1.2(3)).
4. **1.4310 spring wire** (`spring.WIRES`): the fit 2000 - 220 ln d ran 150 to 250MPa over EN 10270-3's NS least
   values (tubingchina's table 2): HS's line. Now 1815 - 265 ln d, under all five rows (0.5 to 5mm).
5. **O-ring extrusion gap** (`seals.EXTRUSION_70`): the chart's clearance is diametral (Apple Rubber; Seal & Design's
   table gives the steps); aicad took it as the radial gap, twice the limit. Now the halved steps, read as steps:
   0.20, 0.13, 0.075, 0.05, 0.025mm to 34.5, 69, 103, 138, 207 bar. The valve's 0.05mm at 10 bar still passes.
6. **O-ring sections** (`seals.SECTIONS`): 1, 1.5, 2, 2.5, 3, 4, 5 are makers' sizes, not ISO 3601-1's, and ISO's own
   metric series G (1.8, 2.65, 3.55, 5.3, 7; iTeh's sample, table 2) and AS568's 1.02, 1.27, 1.52 were missing. Added;
   the comment (it named DIN 3771 for the round sizes) and the error text say which is which.
7. **Lindley's paper**: the 1967 J. IRI O-ring paper, not "rubber cylinders (1966)". The formula is still unread.
8. **Z_beta** (`mech.Rating`): ISO 6336-2's is 1/sqrt(cos beta); aicad had sqrt(cos beta), DIN 3990's, reading
   sigma_H 3.5% low at 15deg. The reducer's pitting safeties fall about 3.5%; both stages still pass.
9. **N_F** (K_Fbeta's exponent): b/h under 3 is taken as 3 (UR M56 1.6.4, IRClass); the floor was missing, so a
   narrow gear read K_Fbeta low. The reducer's b/h is 5.8 and 5.9: unchanged.
10. **Wording**: the minimum safeties are a judgement, not "DIN 3990's and ISO 6336's usual" (ISO 6336-1 4.1.11 leaves
    them to maker and customer; UR M56 asks S_H 1.15 to 1.40, S_F 1.40 to 2.00 of ships' gears); ISO 76's s0 1 is
    "normal operation" (JTEKT table 5-10), quiet or accurate running asks 2.

## Partly off, kept and noted

- Parker's squeeze ranges depend on the section (static 22 to 32% for the 004 to 050 rings, 15 to 20% for the 4xx;
  reciprocating 15 to 25% at 1.78, 8 to 9% at 3.53 and 5.33): aicad's 15 to 30% and 10 to 20% are the middle sizes'.
- Shigley allows 35% of Sut for a stainless spring not set out; aicad takes EN 13906-1's 0.5 Rm, whose figure was
  not open.

## Still unread

Parker's own PDFs (fill 85%, stretch 5%, rod compression 3%, friction 0.3 and E 5.5MPa rest on secondary or no
sources), Lindley's formula, EN 13906-1 past section 6 (Bergstrasser's k, the solid lengths, S_a, the allowed
stresses), EN 1728 6.4's text, key pressures, the 17HS19's lead gauge (its drawing is an image; AWG 24 stays
assumed), the DM556T's terminal rating (unpublished in its manual), the DLC32's draw (unpublished in its README and
wiki), the 52mm spindle's 500W. Each Source says so.

## Cost

One cloud session: four research subagents, about 150 web fetches and searches in all (one hit the session's
100-an-hour fetch budget), about 15 minutes each. Blocked or unreadable: fs.usda.gov (server error), research.fs.usda.gov
and web.archive.org (refused), parker.com's PDFs (unreadable), omc-stepperonline (403), the oyostepper 17HS19 drawing
(an image). OCCT block 390-399 unused.
