# Slat bed practice: scores

*(Saved by the controller from the scorer's returned text, condensed in layout; the controller's review follows at the end.)*

Scorer: a fresh, strict agent (opus) that modelled neither design. Method: `PARTS.md`. Each project was built, tested, rendered (`<project>/out/score/`, gitignored; attempt 1's frame views in `out/score/nomat/` with `-o mattress_t=1mm`; attempt 2 has no mattress param, a module constant `MATT_T`, so its slats were seen through `xy` sections at 295 and 301mm) and measured, one at a time. Both build with no error, warning or `deprecated`; `aicad test` passes on both; attempt 1 has two `unused-port` infos, each allowed narrowly with a reason.

| attempt | builds / checks | agent | scorer | misses (class) | key measurements |
|---|---|---|---|---|---|
| slat_bed-1 | yes / 197 of 197 | partially | **no** | MH2 stub tenon 38.1mm (guidance); MH5 ledger drop 114.3mm (guidance; **overruled by the controller**, below); `fitting-parts/sliding-fit`: no `no_interference` mattress/frame, ends not gapped (author) | inside 1549.4 × 2057.4mm; slats 88.9 × 19.05, gap 64.4, 13; posts 76.2 square; lower block z 50.8–381 vs rails 76.2–355.6; rail 152.4 × 38.1; slat top 260.35 (mattress top 514.35); head 1371.6 / foot 863.6; 6 legs |
| slat_bed-2 | yes / 190 of 190 | partially | **no** | MH2 stub tenon 35mm (guidance); MH2 barrel-nut hole opens through the rail's outside face (guidance); MH3 foot posts have no square above the top rail (author); MH4 inside 1544 × 2052, both under range (guidance); MH5 ledger drop 102mm (guidance; **overruled**); MH6 no slat fixed to a ledger, no screw holes (guidance) | inside 1544 × 2052mm; slats 89 × 19, gap 59, 14; posts 90 square; foot upper block z 660–800 vs top rail 700–800; rail 140 × 45; slat top 302 (556); head 1440 / foot 900; 6 legs |

**Tally: 0 of 2.** Both are sound, recognisable turned-post beds with spindle infill, bed bolts and a centre beam on two legs.

## Per attempt (condensed)

**slat_bed-1.**
- **MH1** met: 53 parts, all `OakPart`; the mattress is foam context.
- **MH2** not met. The M10 bolt runs through the post (Ø11 × 123.5mm; counterbore 22.4 × 9.2mm) into a cross-dowel nut hole on the inside face (Ø16, 6mm wall behind). But the locating tenon is 25.4 × **38.1** × 114.3mm (`mortise_head_r_side`) against 12–20mm. The docstring says both "every tenon is glued" and "the only joints that come apart are the four bed bolts"; scored on the geometry and the explicit sentence.
- **MH3** met: one `Revolve` plus two `Box` blocks per post; the lower block z 50.8–381 covers the end rail (76.2–203.2) and the side rail (203.2–355.6), with 25.4mm of square above and below; the upper blocks likewise.
- **MH4** met by 0.4mm each way (1549.4, 2057.4).
- **MH5** ledger full length, glued and screwed (`wood.butt` with reason, seven countersunk `clearance(WOOD8)` holes); drop 114.3mm.
- **MH6** met: 88.9 × 19.05, gaps 64.4mm, three countersunk holes each, `gap()` ≤ 0.1mm on both ledgers and the beam.
- **MH7** met: beam top 241.3 = ledgers; two legs to z 0 (6 in all); ends on cleats glued and screwed to the lower end rails.
- **MH8, MH9** met: rail 152.4 × 38.1; slat top 260.35.
- **MH10** not applicable (spindles; a panelled option with `wood.groove` exists). **MH11** met.
- Check items: designing-an-object all hold; fitting-parts `from-mating-part`, `reach`, `insert-boss` hold, **`sliding-fit` does not hold** (no `no_interference(mattress, rails/end rails)`, no `gap()` at the head and foot ends); making-joints `corner-joint`, `depth-limit` hold, the rest not applicable; mounting-and-bracing `load-stated` holds, the rest not applicable.

**slat_bed-2.**
- **MH1** met: posts, end rails, 24 spindles, side rails, ledgers, beam, cleats, a 2-leg pattern, a 14-slat pattern, steel bolts and nuts, foam mattress.
- **MH2** not met two ways: the barrel-nut cross hole (`hole_hl.cross`, x −821 to −780.5) opens through the side rail's *outside* face (x −817), as its docstring says; the tenon is 19 × **35** × 100mm.
- **MH3** not met at the foot: `foot_l.upper` z 660–**800** and `foot_top` z 700–**800**, no square left above the top rail (the head posts have 20mm). Author: a slip.
- **MH4** not met: 1544 and 2052mm, under 1549 and 2057 (`PLAY = 10mm` a side, assumed).
- **MH5** drop 102mm.
- **MH6** not met: 89 × 19, gap 59, 14 slats resting on the ledgers and the beam; but no slat is fixed to a ledger and no screw holes exist anywhere ("not modelled"), so nothing ties the rails against spreading. Attempt 1 shows the holes were expressible.
- **MH7** met (beam top 283 = ledgers; two legs; cleats). **MH8, MH9** met (rail 140 × 45, at the limit; slat top 302). **MH10** not applicable. **MH11** met.
- Check items: designing-an-object all hold (`loads` accepted although the rail-on-post, ledger-on-rail and beam-on-support interfaces carry no ports); making-joints `corner-joint`, `depth-limit` hold. `fitting-parts` is not listed: the bolt holes come from a `Tool`.

## Scorer's rulings

1. **Ledger drop (MH5)** scored as a miss, but the research also says the ledger goes "near its bottom edge", which with a 125–200mm rail gives a drop of 87mm or more: the reference is in tension with itself. Overruled, MH5 clears for both; no verdict changes.
2. **The stub tenon (MH2)** classed guidance: `making-joints`' only tenon rule ("5× thickness") is for glued aprons.
3. **Attempt 2's nut pocket** classed guidance (no aicad source covers bed bolts).
4. **Attempt 2's foot block (MH3)** classed author.
5. **Attempt 1's docstring contradiction** not a separate miss.
6. **Cleats as the centre rail's end supports (MH7)** accepted as brackets, in both.
7. **Attempt 1 `fitting-parts/sliding-fit`** the most overrule-able call (the side `gap()`s already prove the sides clear); overruled, attempt 1 still fails MH2.
8. **Attempt 2 `designing-an-object/loads`** accepted though three interfaces carry no ports.
9. **Attempt 2's 9.5mm bolt and 45mm rail** at their bounds, accepted. **Attempt 1's inside sizes** clear by 0.4mm, accepted.

Every call that could move a score lowers it if overruled; none raises either attempt to yes.

## What the attempts reveal about aicad (the scorer's)

**Guidance gaps.** No skill covers bed frames or knock-down furniture. A beds section in `making-joints`' resources would have prevented MH4 (mattress clearance 25–90mm), MH6 (fix the slats so the rails cannot spread), MH2 (a 12–20mm stub tenon on a bolted rail; the nut pocket on the rail's inside face), and the ledger height. `making-joints`' tenon numbers are for glued aprons and mislead for a locating tenon. `designing-an-object`'s "named in the bill of materials" was read as licence to skip a fastener's holes (MH6). The turned-post convention (square over every joint, with square above and below) appears nowhere.

**Language gaps.** No knock-down joint in the wood kit (`wood.bed_bolt`, `wood.hook_plate`) and no mortise and tenon: both agents wrote them out, and each convention (stub length, nut side, bolt offset) was theirs to get right. No way to say a joint is glued, screwed or bolted, so nothing lists what comes apart. No context-part flag (the mattress counts in mass and parts). No wood screws, bed bolts, barrel nuts or hook plates in the catalog.

**Feedback gaps the inner loop did not catch.**
- `fitting-parts` is listed only from `hardware=` ports; attempt 2's `clearance()` inside a `Tool` never brought it in.
- No lint for a joint cut in a turned section or flush with a block's end (attempt 2's MH3).
- No lint for a "screwed" `wood.butt` with no hole at that interface (attempt 2's MH6).
- No automatic interference check against a context part (attempt 1's `sliding-fit`).
- `mounting-and-bracing` is listed for a free-standing bed (a load on a vertical face): seven of eight items noise, and it appeared and vanished between builds.

## Controller review

Scores upheld, with one overrule: **MH5 (the ledger drop) is not counted, for either attempt.** The research the reference cites says both "glued and screwed along the inside face of each side rail, near its bottom edge" (§ Conventional structure) and "ledger drop = slat thickness + 0–2 in" (§ Rules of thumb, and the checklist line PARTS copied); for a 5–8in rail those cannot both hold. The defect is the reference's, so the reference is corrected (below) and the miss struck. Neither verdict changes: attempt 1 still misses MH2 (and `sliding-fit`), attempt 2 MH2 twice, MH3, MH4 and MH6. **Final tally: 0 of 2.**

The stub-tenon rule (MH2, 12–20mm) rests on few sources (Kevin Rodel via Sawmill Creek, WoodWeb); it stands as the reference says, but a beds section should cite it with that caveat.
