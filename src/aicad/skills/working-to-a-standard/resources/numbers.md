# Numbers

Values from published standards, as the named source gives them, for the
standards that have no spec card. Use these, or a value the user gives; when
neither has the value you need, mark it typical with where it came from, and
say so. Each is labelled typical where it is quoted second-hand; the flange
tables are "from the standard": widely published standard values, to verify
against EN 1092-1 / ASME B16.5 before manufacture. "Research §N" is
docs/superpowers/research/2026-10-01-construction-conventions.md.

Moved to spec cards (M2e), with their sources, helpers and the rules the
build checks: NEMA 17 and 23 stepper motor faces (`aicad card nema_motor`)
and Gridfinity bins and baseplates, with the grid, the height units, the
foot, the sockets and the stacking lip (`aicad card gridfinity`). Follow the
card (`self.follows(spec, ...)`) rather than typing its values in.

| value | size | source |
|---|---|---|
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
f1 the raised face (f1 is 2mm up to DN32 and 3mm from DN40, from the standard). The pipe is the steel pipe's outside diameter above.

EN 1092-1, PN16 (the same D, K and holes as PN40 up to DN50), all in mm;
C for type 11 (weld neck), typical:

| DN | D | K | n × d (bolts) | C | d1 × f1 | source |
|---|---|---|---|---|---|---|
| 15 | 95 | 65 | 4 × 14 (M12) | 16 | 45 × 2 | EN 1092-1 (from the standard; C typical) |
| 20 | 105 | 75 | 4 × 14 (M12) | 18 | 58 × 2 | EN 1092-1 (from the standard; C typical) |
| 25 | 115 | 85 | 4 × 14 (M12) | 18 | 68 × 2 | EN 1092-1 (from the standard; C typical) |
| 32 | 140 | 100 | 4 × 18 (M16) | 18 | 78 × 2 | EN 1092-1 (from the standard; C typical) |
| 40 | 150 | 110 | 4 × 18 (M16) | 18 | 88 × 3 | EN 1092-1 (from the standard; C typical) |
| 50 | 165 | 125 | 4 × 18 (M16) | 18 | 102 × 3 | EN 1092-1 (from the standard; C typical) |

The weld neck's hub, EN 1092-1 type 11, PN16, all in mm: N1 the hub's
diameter where it meets the disc, S the wall at the weld end (the pipe's),
H2 the flange's overall length, H3 the straight length at the weld end, R
the root radius between hub and disc. The weld end's outside is the pipe's
(the steel pipe row above); it is bored to the pipe's inside (the pipe's
outside less 2 × S). Check on the standard's drawing whether H2 includes the
raised face.

| DN | N1 | S | H2 | H3 | R | source |
|---|---|---|---|---|---|---|
| 15 | 32 | 2.0 | 38 | 6 | 4 | EN 1092-1 (from the standard) |
| 20 | 40 | 2.3 | 40 | 6 | 4 | EN 1092-1 (from the standard) |
| 25 | 46 | 2.6 | 40 | 6 | 4 | EN 1092-1 (from the standard) |
| 32 | 56 | 2.6 | 42 | 6 | 6 | EN 1092-1 (from the standard) |
| 40 | 64 | 2.6 | 45 | 7 | 6 | EN 1092-1 (from the standard) |
| 50 | 74 | 2.9 | 45 | 8 | 6 | EN 1092-1 (from the standard) |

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
- https://www.wermac.org/din/dim_wn_flg_pn16.html
