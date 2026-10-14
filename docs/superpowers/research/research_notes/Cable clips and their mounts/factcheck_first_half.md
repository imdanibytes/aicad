## Count checked

About 130 individual claims in the first half (the opening summary through "Still spans stop at 250–400 mm…"). They covered the family table, the process table, the printed-host, machined/sheet, T-slot, static-span and moving-span sections, plus the repo references. I checked them against about 55 sources.

- **Read in full, from downloaded PDFs:** HT TDS 157-04130, 150-15493, 156-00235, 151-00229, 151-00858, 151-00564, 151-00567, 211-70001 and 211-70101; the HT MB and RB catalogues; HT 151-00982, 151-01699, 156-01546 and T50R sheets; HT 157-00169 spec sheet; Heyco HEYware; Panduit B2.18; Misumi p.2-781 and p.2720; igus Chainfix 2025 and assembly manual; Centaur CMT; Prusament PETG and PLA; the 3M bulletin, IATD brochure and 4941F; FAA AC 43.13-1B; NASA-STD-8739.4A.
- **Read as web pages:** the HT edge-clip, ACFM 8, ACFM 10 and MB5A pages; EFC; Olander N-4, N-6 and N-8B; Wikipedia R-clip; Bambu forum (JSON); Pollen AM; Nelco; Hubs; Fictiv; Nord-Lock; Global Industrial; Motedis (WebFetch); squote; Professional Electrician; Cable Ties Unlimited; ALLPCB; igus NFPA 79 page; V1E; Voron; Nexans; the NopSCADlib source.
- **Repo:** `holes.md`, `frame_data.py`, `cable_rules.py`, `checks.py`, `help.py`, `cable_data.py`, and the probe b report.
- **Recomputed:**
  - Sag: 12.5 mm at 1.4 mm of extra length on a 300 mm span; 41.1 mm at 5 %.
  - 450/250 = 1.8.
  - Leg sections: 12.5 and 4.8 mm², a factor of 2.6.
  - Arm length: 10.4 mm.
  - Window widths and the strain limits.
  - All of these are right.

Everything not listed below matched its source.

## Problems

**1. wrong: MB5A temperature (family table, "Adhesive tie base" row).**
- **Claim:** HT MB3A, MB4A and MB5A are "Synthetic rubber, −40 to +60 °C".
- **Correction:** Only MB3A and MB4A are −40 to +60 °C. HT lists MB5A (37.7 mm) at −40 to +85 °C. HT's MB5A page gives the adhesive its own window: "Adhesive Operating Temperature −18 °C to +66 °C", with the product at −40 to +85 °C. This confirms the second-half finding.
- **Source checked:** HT `PDP_PS_MB_Series__co_uk.pdf` and https://www.hellermanntyton.co.uk/products/cable-tie-mounts/mb5a/151-28602.

**2. unsupported: the IET "d ≤ 9 mm: 250 / 400" row, and the "20 < d ≤ 40" vertical value being "search summary only, unverified".**
- **Claim:** The IET table "allows 250 mm horizontal for every cable up to 9 mm", cited to squote.app.
- **Correction:**
  - squote gives 250 / 400 only for flat thermoplastic (T&E) cable.
  - Its table for circular thermoplastic cable starts at 9–15 mm (300 / 400). It has no round-cable row for d ≤ 9 mm.
  - So the ≤ 9 mm round-cable row, which drives "450 mm is 1.8 times the limit", is an extrapolation of the flat-cable figure, not what the cited page says. The numbers may well match the real IET table, but I could not open that table.
  - squote does list 400 / 550 for 20–40 mm, so the "unverified" label on 550 is too cautious. It lists no d > 40 mm row for circular cable.
  - squote labels its own table "IET OSG Appendix E / common values", not a quoted OSG table.
- **Source checked:** https://squote.app/knowledge/electrical/cable-clipping-and-fixings. The IET On-Site Guide itself was not opened.

**3. wrong (arithmetic): drawn tie-slot sizes (printed-hosts section).**
- **Claim:** The 0.2 mm printed allowance gives drawn slots of "about 3.0 × 1.5, 4.1 × 1.7 and 5.0 × 1.7 mm", or 5.2 × 1.7 mm for 4.8 mm ties.
- **Correction:**
  - The stated inputs are Nelco's margin (+0.2 wide, +0.3 high) plus the 0.2 mm allowance, so +0.4 wide and +0.5 high.
  - That gives 2.9 × 1.5 for the 2.5 × 1.0 tie and 4.0 × 1.7 for the 3.6 × 1.2 tie. The 5.0 and 5.2 widths are right.
  - The 3.0 and 4.1 widths would need +0.5, which no stated input supplies.
  - Nelco's 4.8 × 1.5 slot, NopSCADlib's 2.5 × 1.0 and 3.6 × 1.2, and the T50R's 4.6 × 1.2 all match.
- **Source checked:** nelcoproducts.com, NopSCADlib `zipties.scad`, HT T50R sheet; recomputed.

**4. overstated: the "0.20 mm undersize" for outside cylinders.**
- **Claim:** "Outside cylinders print about 0.20 mm undersize across PLA, PETG, ABS and PC."
- **Correction:**
  - This is one user's report, from a Bambu H2C with a 0.2 mm nozzle. Their later 0.4 mm-nozzle tests show 0.15–0.19 mm under.
  - Another user in the same thread (lkraus, X1C) measured 5 mm cylinders at 4.96–5.00 mm, which contradicts it.
  - Present it as a single-user observation that is disputed.
- **Source checked:** Bambu forum thread 260456 (JSON).

**5. overstated and misattributed: the 3M rules "are the same across the VHB family", including "15 °C or above".**
- **Claim:** The rules "are the same across the VHB family"; the list includes "apply at 15 °C or above". The sentence cites the surface-preparation bulletin.
- **Correction:**
  - The bulletin has no application-temperature figure.
  - The 15 °C comes from the VHB 4941 TDS, which says the 4941 family's minimum is 15 °C and that the minimum "does vary by VHB tape family and ranges from 32°F to 60°F (0°C to 15°C)".
  - Everything else in the list matches the bulletin: 50–70 % IPA, >100 kPa, and 50 % at 20 min, 90 % at 24 h, 100 % at 72 h.
- **Source checked:** `vhb-tm-tape-surface-preparation-technical-bulletin.pdf`, `3m_vhb_tape_4941f.pdf`.

**6. misattributed (steel versus aluminium): the Nord-Lock engagement rule.**
- **Claim:** Machined plate uses "1.5–2·d of thread in aluminium", and `screw_fits` asks for at least 1·d, "citing Nord-Lock". The sheet argument then uses 1·d as the bar.
- **Correction:**
  - Nord-Lock says about 1× the nominal diameter in steel and 2× in aluminium.
  - The repo's `min_engagement` cites "Nord-Lock: 1·d in steel", but the report applies it to aluminium plate and sheet.
  - For aluminium the cited source gives 2·d, so even 3 mm sheet falls short for M3. The conclusion (sheet needs a nut or nutsert) is only strengthened.
  - The 1.5 end of "1.5–2·d" is aicad's own wording (`docs/guide/materials.md`), not Nord-Lock's.
- **Source checked:** nord-lock.com "The Experts: Thread engagement in a tapped hole"; `src/aicad/hole/checks.py` line 53.

**7. wrong and inconsistent: sheet thread turns.**
- **Claim:** "At ISO coarse pitch, 1–3 mm of sheet holds only 2–4 turns of M3 or M4." The summary adds that "1–3 mm sheet cannot hold one diameter of M3 thread".
- **Correction:**
  - M3 (pitch 0.5) holds 2 to 6 turns in 1–3 mm. M4 (pitch 0.7) holds 1.4 to 4.3 turns. Neither is "2–4".
  - The summary says 1–3 mm sheet cannot hold 1·d of M3, but the body says "only 3 mm sheet reaches 1·d for M3". 3 mm is exactly 1·d.
- **Source checked:** recomputed from the stated pitches and the repo rule.

**8. overstated: HT hole windows "run 0.3 mm to 0.8 mm".**
- **Claim:** HT's hole windows run 0.3 mm (push button) to 0.8 mm (fir tree).
- **Correction:** The report's own cited 157-00169 gives a hole of 6.1–7.0 mm, a 0.9 mm window. Other HT windows: 156-00235 is 0.5 mm and 150-15493 is 0.6 mm. Say "0.3 to 0.9 mm", or limit the statement to the sheets quoted in the table.
- **Source checked:** HT 157-00169 spec sheet; HT TDS 156-00235 and 150-15493.

**9. unsupported: NASA "including at supports".**
- **Claim:** NASA applies the radius "for bending that occurs in the installed interconnecting harness or cable", including at supports.
- **Correction:** The quote is exact (para 7.2.19), but the standard says nothing about supports or ties in that paragraph. "Including at supports" is the report's own gloss. The Table 9-2 values (25–51, 51–76, 76–102 mm) match.
- **Source checked:** NASA-STD-8739.4A.

**10. unsupported (stale or partial): the Essentra push-mount hole range.**
- **Claim:** Essentra's hole range is 3.9–9.5 mm in one summary and 3.5–9.0 mm in another.
- **Correction:** An archive.org copy of the cited page lists compatible hole diameters from 3.0 mm to 9.5 mm (3.0, 3.2, 3.9 … 9.5; the list is cut off by "Show more"). Neither quoted range appears. The point that sources disagree stands.
- **Source checked:** archive.org copy of essentracomponents.com/en-za/p/push-mount-cable-tie-holder. The direct fetch returned 403.

**11. overstated (small): the snap-fit formula.**
- **Claim:** Fictiv "gives the cantilever formula ε = 1.5·t·Y/L²".
- **Correction:** Fictiv's formula has a deflection-magnification factor: ε = 1.5·t·Y/L² · Q. The report drops Q. The 10.4 mm arm length assumes Q = 1. The Fictiv PLA 4–8 % is correct.
- **Source checked:** fictiv.com snap-fit article.

**12. misquoted (small): the 3M VHB 4941F gap quote.**
- **Claim:** The tape "will not flow to fill large gaps", in quotation marks.
- **Correction:** The 4941F text says they "will not flow to fill gaps between the materials". "Large" is not in the source.
- **Source checked:** `3m_vhb_tape_4941f.pdf`.

**13. misattributed (small): HT's "suitability is for the customer to test".**
- **Claim:** The disclaimer is cited to the MB catalogue.
- **Correction:** The MB catalogue says only "Subject to technical changes". The "up to the customer to check the suitability … by means of tests" line is in the HT TDS footers.
- **Source checked:** HT MB catalogue versus the TDS PDFs.

**14. unsupported by the cited source (small): HT push button "tie ≤ 5.0".**
- **Claim:** HT push button 151-00229 takes a tie ≤ 5.0 mm, cited to the TDS.
- **Correction:** The TDS gives no tie width; its 6.6 mm width is the part. The figure appears to come from the HT US page title ("0.2 in max tie width", 5.08 mm), which is not cited.
- **Source checked:** HT TDS 151-00229; the research notes (`clip_catalogue.md`, line 64).

**15. overstated (small): Motedis slot 8 for "a 30 series".**
- **Claim:** The slot is 8 mm for a 30 series.
- **Correction:** Motedis lists 30×30 as "slot 6 I-type and slot 8 B-type". The 30 series comes in both widths.
- **Source checked:** motedis.es/en/Slot-profiles (via WebFetch). It gives only profile-type names, not a consolidated slot-width statement.

## Confirmed as asked

- **HT push-button panel:** TDS 151-00229 gives "Panel Thickness min. 3.0" and "max. 3.0", with a headline 3.2. The first-half text ("3.0 as both minimum and maximum") is correct. The "only a maximum" wording is a second-half issue; only Panduit (0.13 in / 3.2 mm, max only) fits it.
- **MB5A:** confirmed (problem 1).

## Sources I could not open

- **RS PRO P-clip** (my.rs-online.com/web/p/p-clips/2269011): 403 from curl and WebFetch; the archive.org copy returned 404. The "6.6 mm hole, 5–14 mm P-clips" claim is unchecked. The ISO 273 medium clearance for M6 as 6.6 mm is standard and correct.
- **IET On-Site Guide table itself:** paywalled. I checked the report's table only against squote (problem 2).
- **Essentra, PlasticsToday, 80/20 naming guide:** all 403 directly. I read archive.org copies instead.
  - PlasticsToday: the 50 % repeated-use rule matched.
  - 80/20: the archived copy carries no slot-width figures. The report's claim is only that the maker's page "could not be read".
- **Motedis pages and RS PRO:** read through WebFetch summaries only, so I could not grep the raw text. The 20×20 slot 6 (6 mm wide, 5.5 mm deep) was confirmed.
- **Bambu forum:** the HTML is JavaScript-rendered, so I used the Discourse `.json` endpoint. Both thread contents were read.
