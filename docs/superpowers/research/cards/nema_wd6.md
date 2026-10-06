# Research note: the `nema_wd6` card (US single-gang wall plates: toggle, duplex, Decora)

M2e Task 6. Read 2026-10-06. This note records where each value of `src/aicad/cards/nema_wd6.py` comes from, which
of the brief's starting values it confirms or corrects, and how conflicts were settled (M2e Decision 4). No
standard's text is copied: values only, with their places.

## Sources

| key in the card | source | where | kind | URL | read |
|---|---|---|---|---|---|
| `LEVITON` | Leviton, *Wallplate Size Guide* (Q-1289, 2021) | single-gang standard, midway and oversize plates: outline, toggle and Decora screw centres, depth | maker | https://leviton.com/content/dam/leviton/commercial-industrial/product_documents/solution_sheets/Wallplate%20Size%20Guide%20Q-1289.pdf | 2026-10-06 |
| `LEVITON_84001` | Leviton 84001-40 toggle wallplate, product data as Standard Electric Supply lists it ("0.942 in H x 0.406 in W Toggle Switch Cutout"; a search result gives the same for Leviton 80701 at Butler Supply, whose page refused the fetch) | toggle switch cutout, 0.942 x 0.406in | maker | https://www.standardelectricsupply.com/LEVITON-84001-40-Wallplate | 2026-10-06 (fetched; fix round 1) |
| `AH_HOLES`, `AH_OPENINGS`, `AH_SIZES` | Eaton Arrow Hart, *Wallplate Dimensional Information* | p. J-2: mounting holes ("normally countersunk for oval head #6-32 screws"), 2.37in device, 3.28in box, 3.81in decorator; common opening configurations (toggle 0.40 x .93in, decorator 1.31 x 2.64in, duplex 1.31 x 2.65in overall, 0.76in centre to each opening); p. J-3: wallplate sizes (standard 2.75 x 4.50, mid-size 3.12 x 4.87, oversize 3.50 x 5.25in) | maker | https://www.elliottelectric.com/Media/68-EWD-1045-1-Other | 2026-10-06 |
| `HUB_SIZES`, `HUB_CONFIG` | Hubbell Wiring, *Wall Plates* catalog section K | p. K-28: product dimensions (standard 4.5 x 2.78in, mid-size 4.88 x 3.13in, jumbo 5.25 x 3.50in), "#6-32 oval head screws typical", device mounting 2.38in, box 3.28in, rectangular 3.81in; p. K-31: configuration 001 toggle .406 x .925in, 008 duplex 1.34in dia, .56in to each flat, 1.53in centres, 2.66in overall, 026 GFI/rectangular 1.32 x 2.64in with R .09 | maker | https://www.womackelectric.com/wp-content/uploads/2011/05/Hubbell-Wall-Plates-Catalog.pdf | 2026-10-06 |
| `KYLE` | Kyle Switch Plates, *switch plate size reference* | toggle opening 13/32 x 15/16in; Decora 1-5/16 x 2-5/8in; duplex 1-1/8in high x 1-11/32in across; screws 2-3/8in toggle, 3-13/16in Decora, 3-9/32in blank; duplex one centre screw; jumbo 3-1/2 x 5-1/2in; depth 5/32in | public (fix round 1: a retailer and authorised distributor, not a maker) | https://www.kyleswitchplates.com/switch-plate-size-reference-information/ | 2026-10-06 |
| `KYLE_SCREWS` | Kyle Switch Plates, *switch plate screw size and spacing* | 6-32 oval heads; 1/2in for toggle, duplex and blank plates, 5/16in for rocker plates | public | https://www.kyleswitchplates.com/switch-plate-screw-size-spacing-length-options/ | 2026-10-06 |
| `ARCHTOOLBOX` | Archtoolbox, *Electrical Faceplate Types and Dimensions*, citing ANSI/NEMA WD 6 | standard plates 4.490in high; openings: receptacle 1.343 x 1.125in, toggle 0.401 x 0.925in, Decora 1.310 x 2.630in; jumbo 5.50in high | public | https://www.archtoolbox.com/electrical-faceplate-types-and-dimensions/ | 2026-10-06 |
| `TORQBOLT` | Torqbolt, *ASME B18.6.3 Slotted Oval Countersunk Head Machine Screws* | nominal size 6 (0.1380): head A 0.279 max (edge sharp), 0.244 min; side height H 0.083; total O 0.128 to 0.105 | maker (a fastener maker's table of the standard) | https://torqbolt.com/asme-b18-6-3-slotted-oval-countersunk-head-machine-screws-dimensions-standards-specifications | 2026-10-06 |
| `AMES` | AMESweb, *Slotted Flat Countersunk Head Machine Screw Dimensions* (ASME B18.6.3) | an 82deg head's angle is 80 to 82deg | public | https://amesweb.info/Fasteners/Machine-Screws/Slotted-Flat-Countersunk-Head.aspx | 2026-10-06 |
| `CSK_RULE` | the `countersink` rule's sources together (M2e final review): `AH_HOLES` (the holes countersunk for the oval head), `AMES` (the angle band), `TORQBOLT` (the head's width), so an angle failure cites the source that holds the angle | — | public (its weakest, `AMES`; the rule is in `PUBLIC_ONLY`) | (as each) | 2026-10-06 |
| `ISO_273` | ISO 273, as Engineering Hardware tables it (and the search summary of several ISO 273 charts) | M3.5: fine 3.7, medium 3.9, coarse 4.2mm | standard | https://engineeringhardware.com/fastener/clearance-hole-sizes/ | 2026-10-06 |
| `NEC` | NFPA 70 (NEC) 404.9(C), as UpCodes publishes it | faceplates of insulating material: noncombustible, at least 2.54mm (0.100in) thick unless formed or reinforced | public | https://up.codes/s/faceplates-of-insulating-material | 2026-10-06 (search result text) |
| `E1` | aicad 1e's researched reference for the switch plate task, `evals/tasks/fresh/switch_plate/reference.md` | must-haves `standard-outline` (WD 6's 2.740 x 4.490in minimum), `screw-holes` (60.33mm, ±0.2mm) | typical | — | 2026-10-06 |
| `DEPTHS` | the makers' plate depths above | Leviton plastic 0.22in, midway and oversize 0.26in, metal 0.19in; Kyle 5/32in | typical | — | 2026-10-06 |
| `HEADROOM` | the makers' own spread above WD 6's least opening | toggle height 0.925 (WD 6, Hubbell) to 0.942in (Leviton), 0.43mm; Decora width 1.310 (WD 6) to 1.32in (Hubbell), 0.25mm; rounded up to 0.5mm | typical | — | 2026-10-06 (fix round 1) |
| `FDM` | aicad's `designing-for-fdm` skill and 1e's reference, must-have `face-down` | print orientation | typical | — | (code) |
| (corroboration only) | AMESweb, *Bolt Clearance Hole Size Chart (Inch)* (ASME B18.2.8) | #6: close 0.154 to 0.159, normal 0.170 to 0.177, loose 0.185 to 0.197in | public | https://amesweb.info/screws/Clearance-Hole-Chart.aspx | 2026-10-06 |
| (corroboration only) | ASME B18.6.3 hex machine screw nuts, per the search summary of torqbolt.com and accu-components.com | #6: 5/16in across flats (0.302 to 0.312), 0.102 to 0.114in thick | public | https://torqbolt.com/asme-b18-6-3-square-and-hexagon-machine-screw-nuts-dimensions-standards-specifications | 2026-10-06 |
| (not read) | ANSI/NEMA WD 6-2021 itself | — | standard | Sold by NEMA and resellers (accuristech, GlobalSpec); not bought. Copies on Studocu and Scribd showed up in searches; they were not opened, as they would be third-party copies of a paywalled standard. | — |
| (not read) | ASME B18.6.3, ASME B18.2.8, ISO 273, NFPA 70 | — | standard | Sold, or (NFPA 70) free only behind NFPA's sign-in, which needs personal data; not read. Their values come from the makers' and public tables above. | — |

Pages consulted and carrying nothing beyond the above: Leviton's wallplate catalog (unilogcorp.com, Leviton 100109560:
"meets NEMA standards WD-1, WD-6", the same 2.38 and 3.81in centres), Leviton's 80703 spec sheet (no dimensions), the
San Lupe Project's size guides (2.75 x 4.5, 3.125 x 4.875 and 3.5 x 5.25in, unsourced), wallplate.store's guides.
Leviton's size guide PDF was fetched and read with `pdftotext`; so were the Arrow Hart and Hubbell catalogs.

**Why some values are `public`.** WD 6 was not read, and no maker states its minimum sizes; Archtoolbox's summary
does, citing WD 6, so the minimum openings and the 0.010in under-size of the outline rest on it (`PUBLIC_ONLY`).
Kyle Switch Plates is a retailer and authorised distributor, so its reference is `public` too (fix round 1). Four
values rest on it alone: the duplex opening's 1.344in circle and its 1.125in flats (`opening_w`, `opening_h`), the
duplex `opening_max_w`, and the screws' lengths (`screw_length`, and the `screws` convention). No maker found states
1.344in: Hubbell's 1.34in is coarser than WD 6's least, 1.343in. The toggle's nominal 0.938in height (`opening_h`)
rests on Kyle's 15/16in and is marked typical besides. The
oval head's angle tolerance (80 to 82deg) has no maker source found; AMESweb's ASME B18.6.3 page gives it. The NEC
section is quoted from UpCodes.

## Values

### The plate

| value | card field | figure | source | brief's starting value |
|---|---|---|---|---|
| standard outline | `width`, `height` | 2.75 x 4.50in (69.85 x 114.3mm) | `LEVITON`; `AH_SIZES` the same; Hubbell 2.78 x 4.5in, Kyle 2-3/4 x 4-1/2in | confirmed |
| midway outline | `width`, `height` | 3.125 x 4.875in (79.375 x 123.825mm) | `LEVITON`: "a full 0.375in taller and wider" than standard (3.13 x 4.88in printed); Arrow Hart 3.12 x 4.87, Hubbell K-28 3.13 x 4.88in | new |
| jumbo outline | `width`, `height` | 3.50 x 5.25in (88.9 x 133.35mm) | `LEVITON` ("oversize", "a full 0.75in" bigger); Arrow Hart and Hubbell K-28 3.50 x 5.25in | new; see conflict 1 |
| outline under-size | `outline_minus` | 0.010in | `ARCHTOOLBOX` (WD 6's 4.490in against 4.50in); 1e's 2.740in width (`E1`) the same | new |
| outline over-size | `outline_plus` | 0.03in | `HUB_SIZES` (Hubbell's 2.78in-wide standard plate; its custom plates 4.53in high) | new |
| depth (rim behind the face) | `depth_min`, `depth_max` | 3.97 to 6.6mm (5/32 to 0.26in) | `DEPTHS` (typical: Kyle's 5/32in to Leviton's 0.26in) | new; the brief named `back_rim` but no rule for it |
| face thickness | `face_min` | 0.100in (2.54mm) | `NEC` | new, in the `not-listed` convention |

### The screws

| value | card field | figure | source | brief |
|---|---|---|---|---|
| toggle centres | `screw_centres` | 2.375in (60.325mm) | `LEVITON` (2.38in, 60.3mm); Arrow Hart 2.37in, Hubbell 2.38in, Kyle 2-3/8in | confirmed |
| Decora centres | `screw_centres` | 3.8125in (96.84mm) | `LEVITON` (3.81in, 96.8mm); Arrow Hart, Hubbell 3.81in, Kyle 3-13/16in | new |
| duplex | `screw_centres` = None | one screw in the middle | `HUB_CONFIG` (008: one mounting hole), `KYLE` ("center-mounted single screw") | new |
| box mounting (the trap) | `box_centres` | 3.28125in (83.34mm) | `HUB_SIZES` (3.28in, 83.3mm), Arrow Hart 3.28in, Kyle 3-9/32in | confirmed: a blank plate's spacing, named in `screw-centres`' failure |
| position | `position` | each hole within 0.2mm | `E1` (typical) | new |
| screw | `screw` | catalog `UNC6_32`, #6-32 UNC oval head | `AH_HOLES`, `HUB_SIZES`, `KYLE_SCREWS` | confirmed |
| head | `head_d` | 0.279in (7.09mm), the edge-sharp maximum | `TORQBOLT` | new; 1e's "about the head's 7.1mm" |
| head angle | `head_angle`, `head_angle_min`, `head_angle_max` | 82deg, 80 to 82deg | `AMES` | confirmed (82deg), with the standard's band |
| countersink cut | `countersink_taper` | 41deg (half the head's angle) | from `head_angle` | new |
| screw length | `screw_length` | 1/2in toggle and duplex, 5/16in Decora | `KYLE_SCREWS` | new, in the `screws` convention |
| clearance hole | `hole_min`, `hole_max` | 3.7 to 4.2mm, plus the project's allowance at the top | `ISO_273` (M3.5 fine and coarse) | new rule; see conflict 4 |

### The openings

| value | toggle | duplex | Decora | sources |
|---|---|---|---|---|
| nominal, drawn by `opening_sketch()` | 0.406 x 0.938in | two circles 1.344in across with flats 1.125in apart, on 1.53in centres | 1.31 x 2.64in, R 0.09in corners | toggle: width `HUB_CONFIG` (Hubbell, Kyle, Leviton agree), height `KYLE` 15/16in (typical: see conflict 2); duplex `KYLE` and `HUB_CONFIG`; Decora `AH_OPENINGS`, corners `HUB_CONFIG` |
| least (WD 6) | 0.401 x 0.925in | 1.343in wide, 1.53 + 1.125in high overall | 1.310 x 2.630in | `ARCHTOOLBOX` (duplex: its 1.343 x 1.125in opening, twice, at the makers' 1.53in pitch) |
| largest (makers) | 0.406 x 0.942in | 1.344 x 2.66in | 1.32 x 2.64in | `LEVITON_84001`; `KYLE`, `HUB_CONFIG`; `HUB_CONFIG` |
| headroom over the largest | 0.5mm | 0.5mm | 0.5mm | `HEADROOM` (typical, `opening_margin`) |

The rule adds the project's clearance allowance to both bounds, and `opening_margin` (0.5mm, typical) to the
upper one; `opening_sketch()` adds the allowance to the nominal. The margin is there because the helper takes an
`allowance` argument: the first version's upper bound was exactly the makers' largest plus the project's allowance,
so `opening_sketch(0.5 * mm)` under a 0.3mm project drew a plate the rule failed (fix round 1). An upper bound is
kept at all because a sloppy opening exposes the box round the device. The margin is the makers' own spread over
WD 6's least (0.43mm on the toggle's height, 0.25mm on the Decora's width), rounded up.

Brief: "toggle opening 0.406 x 0.938in nominal": **confirmed as the nominal**, with WD 6's 0.401 x 0.925in as the
least (1e's reference agrees) and Leviton's 0.406 x 0.942in as the largest.

## Conflicts and how they were settled

1. **Jumbo: 5.25 or 5.50in high.** Kyle, Archtoolbox and some Hubbell metal product pages give 3.50 x 5.50in.
   Leviton's guide ("oversize"), Arrow Hart's size table ("oversize") and Hubbell's own catalog (K-28 "jumbo", K-16)
   give 3.50 x 5.25in. Three makers' drawings agree on 5.25in, so the card's `jumbo` is 3.50 x 5.25in (Decision 4),
   and says the makers call it oversize. A 5.50in plate fails `outline` for `jumbo`
   (`test_a_5_5in_jumbo_is_not_the_makers_jumbo`).
2. **The toggle opening's height: 0.925, 0.93, 0.938 or 0.942in.** Hubbell draws 0.925 (WD 6's least), Arrow Hart
   0.93, Kyle 15/16 (0.9375), Leviton 0.942. No two agree beyond the least; the card draws 0.938in (the brief's,
   Kyle's, the middle of the range, marked typical), requires at least 0.925in and allows up to 0.942in.
3. **The duplex pitch: 1.5 or 1.53in.** A web summary says the two receptacle faces sit 1.5in apart. Hubbell's
   configuration 008 draws 1.53in centres and 2.66in overall; Arrow Hart draws 0.76in from the plate's centre to
   each opening and 2.65in overall. The makers agree on 1.53in; the card takes it.
4. **The #6-32 clearance hole: "about 3.7mm" or more.** 1e's reference asked 3.66 to 3.80mm (the common close and
   free fits, #27 and #25 drills), and FINDINGS called a 4.01mm hole wrong. ASME B18.2.8's inch fits are looser:
   close 0.154 to 0.159in (3.9 to 4.0mm), normal 0.170 to 0.177in (4.3 to 4.5mm). The brief asked for ISO-style
   clearances, so the catalog's `6-32` takes ISO 273's row for the nearest metric size, M3.5 (3.7, 3.9, 4.2mm), and
   the `screw-hole` rule passes 3.7mm to 4.2mm plus the project's allowance. A 4.01mm hole passes it: under ASME
   B18.2.8 it is a close fit, so 1e's judgement was stricter than the standards.
5. **The opening's minimum on a 3D print.** WD 6's least sizes are moulded sizes. The rule wants them plus the
   project's clearance allowance (the brief's "at least its size, plus the project's clearance allowance"), as the
   build's own `[fits] clearance`, the same allowance `clearance()` adds.

## How the rules measure (and the limits of it)

- **`outline`** reads `Measure.silhouette("outline")`: the whole plate's body seen square to its front face (new in
  this task). The front face's own extent would be 2mm short on a plate with a 1mm front bevel, and the card's own
  `front-edge` convention asks for one.
- **`screw-centres`** reads the holes' centres (`Measure.points`) in the front's plane: their spacing, their middle
  against the plate's middle (the middle of the front face's bounding box, which no cut-out moves), then whether
  their line is the plate's long axis. Four probe points, 10mm short of the front face's ends along the screws' line
  and 0.5mm inside its long edges across it (the face's own size, `Measure.extent("outline")`), must lie on the
  front face (`Measure.inside`). A line turned by t moves them about 46mm x sin t across, so a pair turned 1deg or
  more fails, while the 0.2mm position tolerance turns it at most about 0.4deg. Screws across the plate fail there.
  The probes sit at the face's long edges, away from a label or other recess beside the screw line. A spacing of
  3.281in names the box-mount trap. (Fix round 1: the first version probed once each way, 8mm to one side of the
  line, and passed a pair turned 10deg.) The failure names the exact angle between the screws' line and the face's
  long axis (`Measure.extent_axes`, fix round 2).
- **`screw-hole`** reads the pattern's diameter (`Measure.diameter`).
- **`opening`** reads the opening feature's walls seen square to the front (`Measure.extent(role, seen_from=)`, new
  in this task): the shorter side is its width. A tapered or drafted opening is judged at its widest, not its
  throat. A duplex plate's two openings are measured together: their overall size and middle, not each one's shape.
  Then its direction. The plate's long axis is the front face's own, exact (`Measure.extent_axes("outline")`, fix
  round 2; fix round 1 estimated it from 72 probes round the middle). For a toggle or Decora opening, the four
  corners of its least size, inset 0.5mm (and by r(1 - 1/sqrt 2) more for the Decora's R 0.09in corners, so a
  rounded corner never reads as solid), must lie in the opening, laid out along that axis: a slot drawn at its nominal size turned about 4deg
  or more fails (25deg and 90deg are tested), and the failure names its angle (the opening's own `extent_axes`
  seen from the front). An opening square to the plate (turned under 0.8deg, asin(0.5mm / 36mm): no probe moves) whose corners still
  read solid has corners rounder than the least opening's (an obround slot at the makers' size): the failure says so,
  not "turned 0deg" (M2e final review). A duplex plate's points 0.5mm inside its least height, along the axis, must lie in its
  openings, and its points 2mm inside its width, across the middle, on the face: one opening spanning both
  receptacles fails (no bridge for the screw), and so do openings turned across the plate.
- **`countersink`** reads `Measure.countersinks("screws")` (new in this task): the cone each hole's wall opens into,
  coaxial with it and meeting it; of a hole's cones, the one whose mouth is nearest the face the hole is drilled
  through (fix round 1: the first version took the widest, so a wider cone on the back hid the front one). No cone (a counterbore's flat floor, a plain hole) fails; so does a cone outside 80
  to 82deg (a `Chamfer` cuts 90deg, and the message says to use `countersink_sketch()` with `countersink_taper`), a
  cone whose mouth is off the front face (cut from the back), or a mouth narrower than the head.
- **`depth`** (with `back_rim`) is the rim's offset behind the front along the front's normal, the rim parallel to it.

## Rules and conventions

| roles | rules | conventions |
|---|---|---|
| `outline` (face), `screws` (pattern), `opening` (feature), `back_rim` (face, optional) | `outline` (`LEVITON`), `screw-centres` (`HUB_SIZES`), `screw-hole` (`ISO_273`), `opening` (`ARCHTOOLBOX`), `countersink` (`CSK_RULE`: `AH_HOLES`, `AMES` and `TORQBOLT`), `depth` with `back_rim` (`DEPTHS`) | `skirt` (`E1`), `face-down` (`FDM`), `front-edge` (`LEVITON`), `screws` (`KYLE_SCREWS`), `not-listed` (`NEC`) |

The brief's rules were `outline`, `screw-centres`, `opening` and `countersink`. The card adds `screw-hole` (1e's
4.01mm finding and the new catalog bolt) and `depth` (so the brief's optional `back_rim` role checks something).

## Keywords

`switch plate`, `switchplate`, `outlet cover`, `outlet plate`, `WD 6`, `WD-6`, `decora`, `duplex receptacle` and
`toggle plate` raise the `card-available` hint. `NEMA` (shared with the coming `nema_motor` card), `cover plate`,
`faceplate`, `single-gang`, `wall plate` and `wallplate` are `WEAK_KEYWORDS`: `aicad catalog` finds the card by them,
but a part file naming only "NEMA 17" gets no hint. `wall plate` became weak in the M2e final review: it is also
carpentry's name for the top plate of a framed wall ("studs on a sole plate, a wall plate on top"), so it named this
card in a timber frame. The compounds a wall plate's own description uses are strong instead (the re-review found
"a single-gang wall plate" had lost the hint): `single-gang wall plate`, `single gang wall plate`, `switch wall plate`,
`outlet wall plate`, `toggle wall plate`, `decora wall plate` and `blank wall plate`.
