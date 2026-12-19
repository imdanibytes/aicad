## Count checked

About 145 individual claims in lines 84-177 (the "A shared clip sizes..." section to the end), covering numbers, quotations, attributions, formulas and repo values. They came from 30 sources plus about 12 lookups in the repo. I downloaded and read the PDFs where I could (HT TDS x9, HT MB and RB catalogues, HT 2017 brochure, Heyco, Panduit PLP and B2.18, igus Chainfix 2025, igus 2012, igus assembly manual, FAA AC 43.13-1B, NASA-STD-8739.4A, 3M 4941F, 4950, Max-110GF and the surface-prep bulletin, Prusament PETG and PLA, Misumi catalogue PDFs). I also read the Glenair page source including its JavaScript, the HT web pages, Voron, Nexans and ALLPCB.

These items matched, so I do not list them below:
- **Glenair:** the whole factor table, the mixed-size method (count-weighted mean × f(total N)), 0.025 in = 0.635 mm, 2× jacket, and the "almost exceeds" and bushing text. The f/√N range 1.13-1.27 (N ≥ 3) holds across the full table. The closed-form error is -1.6 % at N = 3 and +10.2 % at N = 7.
- **Bundle example:** mean form 16.867 → 16.9 mm. Sum of squares 1.25·√179 = 16.72 → 16.7 mm. R = 45 + (16.87 - 9)/2 = 48.93 → 48.9 mm.
- **Adhesive example:** 19 mm gives 63.3 g and 30.7 N. 37.7 mm gives 249.3 g and 120.8 N. 28 mm gives 66.6 N. 36 g and 70 g are right (144 + 2 × 68 = 280 g/m). The 0.35-0.69 N range is right.
- **HT loop strengths:** 150, 180, 225, 355 and 535 N.
- **Other tie and clip strengths:** Heyco and igus CFB.001 at 222 N, Panduit PLP at 178 N, igus "up to 3.5 times", and the Mini's 5 kg at 410 HV 10.
- **HT edge clip (S50SOSEC1.5-4, 30 N insertion):** the HT page confirms the figure and calls it a one-piece clip.
- **Misumi:** the hook clip's 0.5 kgf; the HFCN and HFCC clamps carry no rating.
- **3M:** 57 cm²/kg, 85 kPa and 30 cm²/kg.
- **FAA:** paras 11-146a, 11-146b, 11-146c and 11-146d, 11-158b, 11-118 and 11-139.
- **NASA:** Tables 9-1 and 9-2, and 7.2.19.
- **Voron:** the adhesive quote.
- **Prusament:** the strengths and yield strains.
- **HT D-clip and RB catalogue:** D-clip 15, RB14 ≤ 14, RB20 ≤ 20.
- **Seed rows:** T50REC9SD, EC1640, T50R, T18R, CFB.001, 1.5 Nm, the ACFM pages, PBMS-H25, 157-00184, and MB3APT-A at -40 to +85 °C.
- **Repo:** `SLACK` 0.05, `SEAT_CLIP` 1.0 mm, `slot()`, `Datum.frame`, the 34 pads, `min_wall`, and `SLOT_TYPICAL`.

## Problems

**1. Wrong: MB5A temperature window (seed rows, line 114; same error in the first-half family table, line 14).**
- **Claim:** "HT MB3A, MB4A, MB5A (synthetic rubber, −40 to +60 °C)".
- **Correction:** Only MB3A and MB4A are −40 to +60 °C. HT lists the MB5A (37.7 mm) at −40 to +85 °C, in both colours, in the MB catalogue. HT's MB5A product page gives the adhesive its own, narrower window: "Adhesive Operating Temperature −18 °C to +66 °C", with the product at −40 to +85 °C. The MB5A row must therefore carry an adhesive window of −18 to +66 °C (cold side much narrower than −40), or the `adhesive` check will pass a cold host that the maker's adhesive rating excludes.
- **Source:** HT PDP_PS_MB_Series__co_uk.pdf (created 28.01.2026); https://www.hellermanntyton.co.uk/products/cable-tie-mounts/mb5a/151-28602. The MB3A and MB4A pages confirm +60.

**2. Wrong or contradicted: "only a maximum is published" for HT push buttons (Parameters table, line 156; also the push-anchor check wording, line 132).**
- **Claim:** "Lower panel limit (Panduit, Heyco, HT push buttons) | only a maximum is published | none; info line | refuse".
- **Correction:** HT's push-button TDS 151-00229 publishes "Panel Thickness min. 3.0 mm" and "max. 3.0 mm" (and a headline 3.2). So HT does publish a lower limit; it equals the maximum. This also contradicts the report's own first-half sentence that the datasheets "list 3.0 as both minimum and maximum". Only Panduit (confirmed: max 0.13 in / 3.2 mm only) fits "only a maximum". I did not check Heyco's push mounts.
- **Source:** HT TDS 151-00229; Panduit B2.18 catalogue.

**3. Overstated: the Conclusion's first sentence (line 175).**
- **Claim:** "Every rule a maker or standard actually publishes is a window or a distance".
- **Correction:** The report's own findings include published force rules. These are the tie loop strengths (150-535 N), the 3M static rule of 57 cm²/kg and dynamic rule of 85 kPa, the Mini's 5 kg pull-off, Misumi's 0.5 kgf, and AC 43.13-1B's "adhesive tapes … are not acceptable as a clamping means". The report itself says "Adhesive mounts are the one case where a strength rule binds". Suggested wording: most of the rules makers publish for fit are windows or distances.
- **Source:** the report's own "Makers rate the tie" section, checked against HT TDS, 3M 4941F and 4950, HT edge-clips page, and FAA AC 43.13-1B para 11-146b.

**4. Unsupported assumption: bend-radius convention in the bundle formula (line 88).**
- **Claim:** R ≥ max_i(k_i·d_i + (D − d_i)/2), giving "48.9 mm … against 45 mm for the spindle cable alone".
- **Correction:** The arithmetic is right only if k·d is a centre-line radius. The report's own cited Nexans page says radii "are always measured at the inner curvature of the cable". The repo says igus' convention is "unstated" (`cable_rules.py`, `IGUS_RADIUS` note). On the inner-surface convention the rule is R ≥ k·d + D/2, which gives 45 + 8.43 = 53.4 mm (spindle alone: 49.5 mm). The +3.9 mm increment is the same either way. The report should state the convention, because it does not hold the same absolute numbers under both.
- **Source:** https://www.nexans.be/en/business/Building-Territories/Building/Distributors/Bending-radius.html; `/Users/danibytes/workspace/aicad/src/aicad/parts/cable_rules.py`.

**5. Misattributed wording: "HT calls … light duty" (line 103).**
- **Claim:** "HT calls its standard synthetic-rubber MB and TY mounts light duty."
- **Correction:** Neither HT source uses "light duty". The adhesive page says the standard mounts suit applications where ultra-strong mounts "like our SolidTack and FlexTack … are not necessarily needed", and "If a higher load is expected we recommend additionally securing the mount with screws, or trying our SolidTack-Series." The report's other two claims are right: acrylate gives a higher permanent pull-off force than rubber, and screws or SolidTack are recommended for higher loads.
- **Source:** https://www.hellermanntyton.co.uk/competences/self-adhesive-cable-tie-mounts-and-clips; the 2017 HT brochure (ht_self-adhesive_cable_tie_mounts_2017_bro_ukcom.pdf).

**6. Unsupported rationale (line 88).**
- **Claim:** "The IET table rises with diameter because a thicker single sheathed cable is stiffer, and a loosely tied bundle is not one stiff cable."
- **Correction:** No source read says why the table rises. Present it as the report's own inference. The conclusion drawn from it, using the smallest member's row, is already labelled "aicad's own reading".
- **Source:** none; the table itself reached the notes only through a trade page.

**7. Understated: igus tooth pitch (line 107).**
- **Claim:** "suggest a 10 mm tooth pitch, which needs checking on igus's drawing".
- **Correction:** The cited igus Chainfix 2025 PDF already carries that drawing, dimensioned "(n-1) x (10)" on p.1446. The hedge can go. Note 2050.ZB is 58 mm for 6 teeth, so overall length is not exactly 10·n.
- **Source:** igus Chainfix-2025.pdf, tiewrap plate table.

**8. Misleading framing: "the router's … bundle" (line 86).**
- **Claim:** "a run of the router's spindle cable (9.0 mm) with two shielded stepper cables (7.0 mm each)".
- **Correction:** In `examples/router` only Z uses CF10_4X05C (7.0 mm, shielded). X and Y use CF9_4X05 (5.5 mm, unshielded). The spindle plus two 7.0 mm shielded steppers is the cable-probe b machine, where x, y and z are all CF10_4X05C. The numbers are correct for that bundle, but it is not the router example's bundle.
- **Source:** `/Users/danibytes/workspace/aicad/examples/router/parts/router.py` lines 56-57 and 416-427; `/Users/danibytes/workspace/aicad/src/aicad/parts/cable_data.py` lines 344-354; `/Users/danibytes/workspace/aicad/docs/superpowers/practice/cable-probe-after/b/project/REPORT.md`.

**9. Not derivable: tie-slot width margin (check table, line 146; related first-half line 44).**
- **Claim:** "slot = tie + 0.4 to 0.6 mm wide, + 0.5 mm high" and "Sizing: derived". The first half gives slots of 3.0 × 1.5, 4.1 × 1.7 and 5.0 × 1.7 mm.
- **Correction:** The stated inputs are Nelco's margin (+0.2 wide, +0.3 high) plus the 0.2 mm allowance. That gives +0.4 wide and +0.5 high, so widths of 2.9, 4.0, 5.0 and 5.2 mm. The 0.6 upper end, and the first-half widths of 3.0 and 4.1 (+0.5), do not follow from those inputs. I did not re-open the Nelco page; this is from the report's own stated margins.
- **Source:** the report's own derivation; NopSCADlib tie sizes as quoted in the report.

**10. Rounding (line 103).**
- **Claim:** "137 g for 28 mm".
- **Correction:** 7.84 cm² / 57 cm²·kg⁻¹ = 137.5 g, which rounds to 138 g. Trivial.
- **Source:** 3M VHB 4941F TDS; recomputed.

## Sources I could not open

- **Misumi hook-clip page** `https://mx.misumi-ec.com/en/vona2/detail/110302265410`: WebFetch returned 403 and curl returned 429.
  - I confirmed the claim from Misumi's own catalogue PDFs instead (HFCFK hook clip, 0.5 kgf; HFCN/HFCC have no rating). Those are `mx.misumi-ec.com/en/pdf/fa/2019/2019_US_2916.pdf`, `uk.misumi-ec.com/pdf/fa/2014/P2_0783-0784_F41_EN.pdf` and `vn.misumi-ec.com/pdf/fa/2014/p2_781.pdf`.
  - The research notes call this URL a "cable clamp" page, so it may not be the hook-clip page. Cite the catalogue instead.
- **Mouser T18R page** (`mouser.com/new/hellermanntyton/...`): timed out. T18R at 2.5 mm and 80 N was confirmed only from RS listings in a search summary.
- **Not re-checked because outside the second half or carrying no new number there:**
  - HEYware push-mount "up to" panel claims.
  - The claim that Panduit, Heyco, Thomas & Betts and Essentra publish no adhesive force.
  - HT 151-01699 and 156-01546.
  - Richco/Olander pages.
  - The first-half-only sources (squote.app, Professional Electrician, Cable Ties Unlimited, Essentra, EFC, Nelco, Hubs, Fictiv, PlasticsToday, Bambu, Pollen, Motedis, 80/20, RS PRO, Centaur, NopSCADlib, 3M IATD).
