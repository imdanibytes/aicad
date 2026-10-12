# Research note: the `nema_motor` card (NEMA 17 and 23 stepper motor faces)

M2e Task 10. Read 2026-10-06. This note records where each value of `src/aicad/cards/nema_motor.py` comes from,
which of the brief's starting values (the rows of `working-to-a-standard/resources/numbers.md`) it confirms or
corrects, and how conflicts were settled (M2e Decision 4). No standard's text is copied: values only, with their
places.

## Sources

| key in the card | source | where | kind | URL | read |
|---|---|---|---|---|---|
| `NOVANTA_17` | Novanta IMS, *NEMA size 17 1.8° 2-phase stepper motor, Quick Reference* (R060210) | mechanical specifications: front view, dimensions in inches (mm) | maker | https://novantaims.com/downloads/quickreference/NEMA17.pdf | 2026-10-06 |
| `NOVANTA_23` | Novanta IMS, *NEMA size 23 1.8° 2-phase stepper motor, Quick Reference* (R052710) | mechanical specifications: front view | maker | https://novantaims.com/downloads/quickreference/NEMA23.pdf | 2026-10-06 |
| `OMEGA` | Omega Engineering, *OMHT series stepper motors, frame sizes NEMA 11 to 34* (Applied Motion's HT motors) | p. D-2: the OMHT17-075/275 drawing; the OMHT23-393/397/400 and -593/597/600/603 drawings | maker | https://assets.omega.com/pdf/motion-control/motors/stepper-motors/OMHT_Series.pdf | 2026-10-06 |
| `TRINAMIC` | Trinamic (now ADI), *QSH4218 Manual* (V1.03, 13 Nov 2007) | §3.2, figure 3.2 "Dimensions (all values in mm)"; §2 "flange max. 42.3mm" | maker | https://cdn-reichelt.de/documents/datenblatt/C300/QSH4218_manual.pdf (ADI's own copy, analog.com, did not download) | 2026-10-06 |
| `SQUARE_TOL` | the makers' tolerance on the screws' square | Trinamic 31 ± 0.2; Omega OMHT23-593 47.14 ± 0.20 | typical | — | 2026-10-06 |
| `PILOT_PLAY`, `CENTRE_PLAY` | aicad, from ISO 273's fine clearance for M3 (aicad's catalog `CLEARANCE["M3"]["close"]`, 3.2mm) | the play a close clearance hole leaves an M3 screw | typical | — | (catalog) |
| `M4_TYPICAL` | the bolt a NEMA 23 flange's Ø5.0 ± 0.25mm through holes take | M4 (4mm) at any tolerance; #10 (4.83mm) near nominal; not M5 (5mm), which the hole only equals; no maker drawing read names the bolt (R1 fix of the earlier M5) | typical | https://novanta.com/robotics-automation/wp-content/uploads/sites/3/2026/01/Nema23_motors_2022.pdf | 2026-10-12 |
| `E_PLATE` | aicad's own `working-to-a-standard` example (the motor plate) | the plate thicker than the boss is tall; nothing proud under the flange | typical | — | (repo) |
| (public, corroboration only) | RepRap wiki, *NEMA Motor* | NEMA 17: 31.0mm (1.220in) square, M3 × 0.5 tapped 4.5mm deep; NEMA 23: 47.1mm (1.856in) square, smooth 5mm through holes; cites NEMA ICS 16-2001 | public | https://reprap.org/wiki/NEMA_Motor | 2026-10-06 |
| (not read) | NEMA ICS 16 (Motion/Position Control Motors, Controls and Feedback Devices) | the flange table (AJ, AK, BB, BF, U) | standard | sold by NEMA and resellers; not bought, no third-party copy read | — |

Also consulted, no values taken: Kollmorgen's "NEMA frame size" page (HTTP 403), StepperOnline's 17HS19-2004S1
datasheet (only on third-party datasheet mirrors, not used), JLCMC's and Aspina's NEMA size guides (summaries).

**Why no `public` value.** Three makers' drawings were open and agree on every value the card uses, so every value is
`maker` (or `typical` where it is aicad's tolerance). The card has no `PUBLIC_ONLY`.

## Values

### NEMA 17 (`face(17)`)

| value | card field | figure | source | the brief's starting value |
|---|---|---|---|---|
| flange | `flange` | 42.3mm square, at most | `TRINAMIC` ("flange max. 42.3mm"); Novanta 1.67in (42.3) | confirmed |
| screws' square | `bolts` | 31.0mm | `TRINAMIC` (31 ± 0.2); Novanta 1.22in (30.99); Omega 2 × 31 (1.220) | confirmed |
| pilot boss | `pilot` | 22.0mm (+0, −0.052) | `NOVANTA_17` (0.866in +0/−0.002); Omega 22.00 −0.03; Trinamic 22 −0.05 | confirmed |
| pilot's height | `pilot_h` | 2.0mm | `OMEGA` (2 ± 0.5, 0.08in); Novanta 0.08in (2.03); Trinamic 2 | confirmed |
| shaft | `shaft` | 5.0mm | `NOVANTA_17` (0.197in); Omega 5.000; Trinamic 5 | confirmed |
| screws | `screw` | M3 (catalog `M3`); #4-40 UNC on inch motors | `NOVANTA_17` and `TRINAMIC` (M3 × 0.5); `OMEGA` (4 × #4-40 UNC) | confirmed: both exist, as the brief said |
| threads' depth | `tapped` | 4.5mm at least | `NOVANTA_17` (0.177in min); Trinamic "deep 4.5"; Omega's #4-40 4.3 min | new |

### NEMA 23 (`face(23)`)

| value | card field | figure | source | the brief's starting value |
|---|---|---|---|---|
| flange | `flange` | 56.4mm square | `OMEGA` (2 × 56.4, 2.22in); Novanta 2.22in (56.39) | new (the brief had only NEMA 17's rows) |
| screws' square | `bolts` | 47.14mm | `OMEGA` (2 × 47.14, 1.856in; ±0.20 on the OMHT23-593 drawing); Novanta 2.625in (66.67) diagonal, 1.85in (47.1) | new |
| pilot boss | `pilot` | 38.1mm | `OMEGA` (38.1 ± 0.03); Novanta 1.500in ± 0.002 (38.10 ± 0.05) | new |
| pilot's height | `pilot_h` | 1.6mm | `OMEGA` (1.6 ± 0.2, 0.063in); Novanta 0.063in (1.60) | new |
| shaft | `shaft` | 6.35mm (1/4in) | `OMEGA`, Novanta | new |
| flange holes | `flange_hole` | 5.0mm through | `NOVANTA_23` (0.197in ± 0.010, 5.0 ± 0.25); Omega 5.2 ± 0.25 and 5.1 ± 0.2 | new |
| screws | `screw` | M4 (catalog `M4`); #10 on an inch build | `M4_TYPICAL` (typical, assumed): no maker drawing names the bolt; a Ø5.0 ± 0.25mm through hole takes M4 at any tolerance (M5 only equals it). The `flange-bolts` convention cites it | new |

### Both sizes: the rules' bands

| value | card field | figure | source | why |
|---|---|---|---|---|
| hole position | `position` | each screw hole within 0.2mm of its place | `SQUARE_TOL` (typical) | the makers' ±0.2 on the square's side: 1.220in (30.99mm) drawn for 31.0, or 47.1 for 47.14, both pass |
| centring | `centring` | the square's centre within 0.1mm of the pilot's | `CENTRE_PLAY` (typical) | the pilot places the motor; an M3 in its 3.2mm close clearance hole has 0.1mm of play each way |
| pilot's hole | `pilot_headroom` | the boss plus the project's `[fits] clearance`, at most 0.2mm more | `PILOT_PLAY` (typical) | a pilot looser than the screws' close clearance (3.2 − 3.0 = 0.2mm across) no longer locates the motor before the screws do. With aicad's default 0.3mm allowance the band is 22.3 to 22.5mm, the "0.2 to 0.5mm of printed clearance" the old example checked |

## Conflicts and how they were settled

1. **NEMA 17's screws: M3 or #4-40 UNC.** NEMA ICS 16's own thread is #4-40 (Omega draws it); Novanta and Trinamic,
   and most printer motors, tap M3 on the same square. The card's `screw` is M3 (the majority of the drawings read,
   and of hobby motors); the `screws` convention names #4-40 for an inch motor. The square and the pilot are the
   same either way, so the rules do not depend on the thread.
2. **NEMA 23's square: 47.14 or 47.1mm.** Omega gives 47.14 (1.856in); Novanta rounds to 1.85in (47.1) but gives the
   bolt circle 2.625in (66.67mm), whose square is 47.14. The card takes 47.14; 47.1 passes within `position`.
3. **NEMA 23's flange holes: 5.0, 5.1 or 5.2mm.** Novanta 5.0 ± 0.25, Omega 5.2 ± 0.25 and 5.1 ± 0.2: all are a
   clearance for M5 or #10. The card records Novanta's 5.0 (the RepRap summary's too) in a convention only; no rule
   reads it.
4. **The pilot's height on NEMA 17: 2.0 or 2.03mm.** Novanta's 0.08in is 2.03mm; Omega gives 2 ± 0.5 and Trinamic 2.
   The card takes 2.0 (two of three). It is used only in the `pilot-depth` convention.

## Decisions in the card's design

- **Rules: `pilot-fit` and `bolt-square`, as the brief named.** The plate's screw-hole size is not a rule: NEMA 17's
  holes are tapped in the motor (any clearance hole for M3 works, `clearance(spec.screw)`), and a NEMA 23 plate is
  as often tapped as drilled clear, so no one band is right. The `screws` and `flange-bolts` conventions say what the
  screws are.
- **`pilot` is a `feature` role**, so a plate may draw the pilot as a `Holes` (through, or a blind counterbore) or as a
  cut circle. Its diameter is its wall's span square to its own axis, measured two ways (a slot is "not round"), and
  its centre is the middle of those spans: no face of the plate is needed, and the plate may be turned.
- **Keywords.** "NEMA 17", "NEMA17", "NEMA 23", "NEMA23" and "ICS 16" give the `card-available` hint; "NEMA" (the
  wall plate card's too), "stepper" and "stepper motor" (a 28BYJ-48 is a stepper but no NEMA frame), "motor mount" and
  "motor plate" are weak: found by `aicad catalog`, never a hint on their own (fix round 1).
- **The pattern's orientation is free**: the motor turns with its screws, so a square at 45° about the pilot passes.
- **The pilot's recess depth** (at least the boss's height, or through) is a convention: telling a blind recess from
  a through hole needs the plate's far face, which no role binds.
- **One constructor, `face(size)`, one annotated class `NemaFace`**; its two sizes are the subclasses `Nema17` and
  `Nema23`, which differ only in their screws' convention (`screws`, `flange-bolts`) and the field each needs
  (`tapped`, `flange_hole`).
