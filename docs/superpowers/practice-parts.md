# Practice parts

These are objects with a well-known conventional design. Each one is modelled with aicad and scored on two things: whether it builds and passes its checks, and whether its structure follows the conventional design for its material and process. Friction goes into `friction-log.md`. The list doubles as seed tasks for the AI evals (spec §8.5).

For each entry: **process / material** — the conventional design — **what it tests**.

## Tier 1: single parts, basic features

1. **Wall hook** (fdm, PETG)
   - Conventional design: a back plate with two countersunk screw holes, and a curved arm with a lip, printed on its side for strength.
   - Tests: countersinks, curves or fillets, print orientation vs layer strength.
2. **Cable clip for a desk edge** (fdm, PETG)
   - Conventional design: a C-shaped clamp for a given desk thickness, plus a round channel with a snap-in slot narrower than the cable.
   - Tests: fits (a slot narrower than the cable), flexing features, param-driven sizes.
3. **Hex-key / screwdriver organizer** (fdm, PLA)
   - Conventional design: a block with a row of holes sized to each tool, labelled by depth or size, with chamfered hole entries.
   - Tests: patterns, chamfers, many similar features.
4. **Gridfinity bin, 1×2×3u** (fdm, PLA)
   - Conventional design: the published standard base profile with a stacking lip, on a 42 mm grid.
   - Tests: working to an external standard, stepped/tapered profiles (this needs a sketch+extrude or loft).
5. **Knob with a D-shaft bore** (fdm, PLA)
   - Conventional design: a revolved body with grip knurls or ribs, a D-profile bore at the shaft size with a press fit, and a pointer mark.
   - Tests: revolve, radial patterns, a non-circular bore, fits.

## Tier 2: parts that need a real design choice

6. **Shelf bracket** (sls nylon, or cnc aluminium)
   - Conventional design: an L with a diagonal gusset, slotted screw holes on the wall leg, and load along the gusset.
   - Tests: an angled feature, slots, a structural check (later).
7. **Pipe flange, DN25** (cnc, steel)
   - Conventional design: a revolved hub and disc, a bolt circle to the standard's dimensions, a raised face, chamfers.
   - Tests: revolve, circular patterns, dimensions from a standard.
8. **Pillow-block bearing housing for a 608** (cnc, aluminium 6061)
   - Conventional design: a base with two slotted mounting holes, a boss with the bearing bore at a press fit, and a shoulder to locate the bearing.
   - Tests: the catalog (`BEARING_608`), press fits, a stepped bore, what CNC can reach.
9. **Picture frame, 5×7 in** (woodwork, oak)
   - Conventional design: four mitred rails, a rebate (rabbet) for glass, backing and print, and a hanging slot.
   - Tests: angled cuts (45° mitres), rebates, several parts mated at corners.
10. **Box with a sliding lid** (woodwork, plywood; or fdm)
   - Conventional design: four walls with a groove near the top on three of them, a lid sliding in the grooves with a clearance fit, and a finger notch.
   - Tests: grooves, fits, and the lid as a separate part mated with an offset.

## Tier 3: assemblies

11. **Butt hinge** (fdm print-in-place, or two leaves plus a pin)
   - Conventional design: two leaves with alternating knuckles on a shared axis, a knuckle clearance, and countersunk screw holes.
   - Tests: patterns along an axis, a revolute relationship, clearances between moving parts.
12. **Side table** (woodwork, pine)
   - Conventional design: four legs, a mortise-and-tenon apron between them, a top overhanging the apron, and optionally tapered legs on the inside faces.
   - Tests: continuous legs first, then the apron at a named height; tapers; joinery; mating the top with an offset.
13. **Raspberry Pi 4 case** (fdm, PETG)
   - Conventional design: a base with standoffs on the Pi's hole pattern (58×49 mm), side cutouts for the ports, vents, and a snap-fit or screwed lid.
   - Tests: a board mated by its hole pattern, cutouts placed from a datasheet, vents as a pattern.
14. **Three-legged stool** (woodwork, oak)
   - Conventional design: a round seat and three splayed, raked legs in angled holes, joined by stretchers.
   - Tests: compound angles, placing features along an axis. This is the hard one.

15. **Slat bed frame with turned posts** (woodwork, oak or beech; a larger test article in two tiers, added 2026-10-02)
   - Conventional design: four turned posts (a lathe profile: beads, coves and a tapered foot, with square sections left where the rails join), a headboard and a footboard between the posts, two side rails joined to the posts with bed bolts or knock-down rail brackets so the bed comes apart, ledger strips on the rails' inner faces, a run of slats across them, and a centre rail with a leg for a double.
   - **Tier A (now):** flat slats, about 70–100mm wide with gaps no wider than a slat for a foam mattress, screwed or dropped onto the ledgers.
   - **Tier B (once curved sweeps exist, after G2):** sprung slats of laminated beech, about 50–70mm wide, bowed upward by a slight camber (about 10–20mm rise over a 1400mm slat, typical) so they flex under load, each end seated in a rubber or plastic slat holder on the ledger.
   - Tests: revolved profiles with flats left square for joinery, a large part pattern (flat slats; tier B: curved parts swept along an arc, slat holders as bought-in hardware), knock-down joinery and hardware, spans and sag (the slats and the centre rail), mattress fit (the inside size against a standard mattress), and an assembly of 20+ parts.
   - **Tier A result (2026-10-03, `practice/bed/REPORT.md`):** 0 of 2 conventional. Both attempts built clean (53 and 64 parts, every check passing) and are recognisable beds; the misses are bed and knock-down guidance (stub tenon, mattress clearance, slat fixing, nut pocket side) and one author slip, none language.

## Scoring notes

For each part, record:
- builds (yes/no);
- checks passing;
- the number of edits needed;
- whether the structure follows the conventional design, and if not, why (the language, the author, or the guidance);
- friction items, numbered into `friction-log.md`.

The M2 practice re-run (`practice/m2/REPORT.md`): 8 of 12 conventional, so bar item 2 is missed by one part; friction in `friction-log.md`, 22 to 43.

## Showcase: a 1:8 wheelset on track (resin, Elegoo Saturn 2)

A display piece and the first real print test after the resin fit coupon. Every part is at 1:8, the scale of 7¼″ live-steam railways, so the wheels sit on the rails correctly.

**The parts:**
- **Two rail sections.** 60E1 flat-bottom profile, about 21.5 mm tall, each a couple of inches long.
- **An axle.** About 200 mm long, printed standing up. The Saturn 2's build height is about 250 mm.
- **Two wheels.** About 115 mm diameter, with a standard tread and flange contour scaled to 1:8. They are hollowed, with drain holes.

**How it goes together:**
- The wheels press-fit onto the axle, using the fits measured on the coupon.
- The wheelset is jointed onto the two rails at 179 mm gauge, with each flange inside its railhead.
- Every part is `process = "sla"`.

**What it tests:**
- outline sketches with arcs;
- `Extrude` for the rail and `Revolve` for the wheel;
- datums for the gauge and joints with offsets;
- a press fit and the fit calibration;
- the resin checks: hollowing, drain holes, fine detail.

**What it needs first:** M2b's `Revolve`, an arc-capable outline sketch, and the `sla` process (M3a).
