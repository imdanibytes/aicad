# Numbers

Values from published standards, as the named source gives them. Use
these, or a value the user gives; when neither has the value you need, mark
it typical with where it came from, and say so. Each is labelled typical
where it is quoted second-hand; the flange tables are "from the standard":
widely published standard values, to verify against EN 1092-1 / ASME B16.5
before manufacture. "Research §N" is
docs/superpowers/research/2026-10-01-construction-conventions.md.

| value | size | source |
|---|---|---|
| NEMA 17 faceplate | 42.3mm square at most, typical | NEMA ICS 16, frame 17 (the motor's drawing) |
| NEMA 17 screws | #4-40 UNC in the standard, M3 on metric motors (most hobby and printer motors), on a 31.0mm square, typical | NEMA ICS 16, frame 17; the motor's drawing |
| NEMA 17 pilot boss | 22.0mm across, 2.0mm proud, typical | NEMA ICS 16, frame 17 |
| NEMA 17 shaft | 5mm, typical | NEMA ICS 16, frame 17 |
| Gridfinity grid | a 42mm pitch, typical | the Gridfinity specification |
| Gridfinity height unit | 7mm, typical | the Gridfinity specification |
| Gridfinity bin footprint | the grid less 0.5mm (41.5mm for one unit), typical | the Gridfinity specification |
| Gridfinity foot | 4.75mm tall: 0.8mm at 45deg, 1.8mm upright, 2.15mm at 45deg, typical | the Gridfinity specification |
| Gridfinity stacking lip | from its top, inward and down: about 0.7mm at 45deg, 1.8mm upright, 1.9mm at 45deg, typical | the Gridfinity specification |
| Gridfinity bin height | N units of 7mm ("Nu"), from the bottom of the feet to the top of the wall, the lip above, typical (generators differ: name yours) | the Gridfinity specification |
| Gridfinity bin corner | 3.75mm radius at the foot's top, typical | the Gridfinity specification |
| DIN rail | 35mm wide: TH35-7.5 7.5mm deep in 1mm steel, TH35-15 15mm deep in 1.5mm steel, typical | EN 60715 (TH35) |
| D-shaft for potentiometers | 6mm with 4.5mm across the flat is common, typical (check the maker's drawing) | makers' drawings (typical) |
| ISO coarse pitch | M3 0.5mm, M4 0.7mm, M5 0.8mm, M6 1mm, M8 1.25mm, typical | ISO 261 |
| steel pipe outside diameter | DN15 21.3mm, DN20 26.9mm, DN25 33.7mm, DN32 42.4mm, DN40 48.3mm, DN50 60.3mm, typical | EN 10220 / ISO 4200 (series 1) |
| flange bolt count | a multiple of 4, straddling the centre lines: polar(n, K/2, start=180deg/n) | research §9 (ASME B16.5) |
| weld-neck bore | the pipe's inside diameter; its hub tapers to the pipe's outside diameter | research §9 |
| slip-on bore | the pipe's outside diameter plus a clearance | research §9 |
| 608 bearing | 8mm bore, 22mm outside, 7mm wide | ISO 15; the catalog's BEARING_608; research §10 |

## Flanges

From the standard; verify against EN 1092-1 / ASME B16.5 before manufacture.
D the outside diameter, K the bolt circle, n × d the holes (and the bolts),
C a typical thickness (it varies with the type: say which you model), d1 ×
f1 the raised face. The pipe is the steel pipe's outside diameter above.

EN 1092-1, PN16 (the same D, K and holes as PN40 up to DN50), all in mm;
C for type 11 (weld neck), typical:

| DN | D | K | n × d (bolts) | C | d1 × f1 | source |
|---|---|---|---|---|---|---|
| 15 | 95 | 65 | 4 × 14 (M12) | 16 | 45 × 2 | EN 1092-1 (from the standard; C typical) |
| 20 | 105 | 75 | 4 × 14 (M12) | 18 | 58 × 2 | EN 1092-1 (from the standard; C typical) |
| 25 | 115 | 85 | 4 × 14 (M12) | 18 | 68 × 2 | EN 1092-1 (from the standard; C typical) |
| 32 | 140 | 100 | 4 × 18 (M16) | 18 | 78 × 2 | EN 1092-1 (from the standard; C typical) |
| 40 | 150 | 110 | 4 × 18 (M16) | 18 | 88 × 2 | EN 1092-1 (from the standard; C typical) |
| 50 | 165 | 125 | 4 × 18 (M16) | 18 | 102 × 2 | EN 1092-1 (from the standard; C typical) |

ASME B16.5, class 150, all in mm (the standard's inches in brackets); C
the least thickness without the raised face, typical:

| NPS | D | K | n × d (bolts) | C | d1 × f1 | source |
|---|---|---|---|---|---|---|
| ½ | 90 (3.50) | 60.3 (2.38) | 4 × 16 (½ in) | 9.6 | 34.9 × 1.6 | ASME B16.5 (from the standard; C typical) |
| ¾ | 100 (3.88) | 69.8 (2.75) | 4 × 16 (½ in) | 11.2 | 42.9 × 1.6 | ASME B16.5 (from the standard; C typical) |
| 1 | 110 (4.25) | 79.4 (3.12) | 4 × 16 (½ in) | 12.7 | 50.8 × 1.6 | ASME B16.5 (from the standard; C typical) |
| 1¼ | 115 (4.62) | 88.9 (3.50) | 4 × 16 (½ in) | 14.3 | 63.5 × 1.6 | ASME B16.5 (from the standard; C typical) |
| 1½ | 125 (5.00) | 98.4 (3.88) | 4 × 16 (½ in) | 15.9 | 73.0 × 1.6 | ASME B16.5 (from the standard; C typical) |
| 2 | 150 (6.00) | 120.7 (4.75) | 4 × 19 (⅝ in) | 17.5 | 92.1 × 1.6 | ASME B16.5 (from the standard; C typical) |

Sources:
- https://blog.projectmaterials.com/flanges/flange-dimensions/asme-b16-5-flange-types/
- https://texasflange.com/weld-neck-flanges/
- https://www.texasflange.com/slip-on-flanges/
- https://en.wikipedia.org/wiki/Flange
