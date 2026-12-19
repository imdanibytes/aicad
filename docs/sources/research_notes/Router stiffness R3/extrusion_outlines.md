# T-slot extrusion outlines for a warping-function torsion solve

Retrieved 2026-10-23. Data: `extrusion_outlines.json` in this folder. It holds one entry per profile, with the published values and their sources, every dimension and its status, the build parameters, the solved properties, and the full outline loops.

## Takeaway

- **The method works on open-slot profiles.** `sectionproperties` was run on a traced outline, and its J lands within the fixture's own precision:
  - item Profile 5 20x20: J = 663 mm⁴ against a published It of 0.07 cm⁴, which is **−5.3%**. item gives that value to one significant figure, so anything from 650 to 750 mm⁴ matches.
  - item Profile 8 40x40: J = 17,499 mm⁴ against 1.88 cm⁴, which is **−6.9%**. This outline is a family fit to A (see below), so it is weaker evidence.
  - Mesh convergence is better than 0.5% in every case (max triangle area 0.4 mm² against 0.1 mm²).
- **Single-module Misumi profiles trace well from the stated dimensions.**
  - HFS5-2020: A −0.13%, Ix +0.16%.
  - HFS6-3030: A −0.11%, Ix +0.49%.
  - Their J is **811 mm⁴** (HFS5-2020) and **3,966 mm⁴** (HFS6-3030). That is 1.09× and 1.40× aicad's 0.1·I placeholder: J/I is 0.109 and 0.140, against 0.097 for item's own 20x20.
- **Multi-module profiles are not "a bit more than 0.1·I".** Each joint between modules leaves an internal void with walls on all sides, which makes a closed cell. Closed cells raise J by 4–10×:
  - HFS5-2040: J = 7,886 mm⁴, or 0.58·Iy, against the placeholder's 1,358.
  - HFS6-3060: J = 33,146 mm⁴, or 0.62·Iy.
  - The nearest published check is item Profile 5 40x20. Its A and I are nearly HFS5-2040's (3.32 cm², 1.41/5.14 cm⁴) and its **It is 0.62 cm⁴**. That confirms the order of magnitude and puts the HFS5-2040 trace about **+27%** above item's analogous profile.
  - These joint voids are inferred, not read. Their J is only as good as the inferred wall and web thicknesses.
- **HFS5-4040 is the weak one.** Its interior is unknown, and the best outline in this family is **+5.8% heavy on A**. Its Ix is right (−0.8%). J = 38,357 mm⁴ comes from a central closed ring and should be treated as uncertain to roughly a factor of 1.5. (That band is my judgement; it was not computed.)
- **Warping constants (C_w) are now available.** No maker publishes one. The computed values range from 8.1×10⁴ mm⁶ (HFS5-2020) to 1.17×10⁷ mm⁶ (HFS5-2080); the summary table below lists them all.

## Fixture: published It against solved J

| Profile | Published A / Ix / It | Outline source | Traced A error | Ix error | Solved J (mm⁴) | J error |
|---|---|---|---|---|---|---|
| item Profile 5 20x20 (0.0.611.45) | 1.8 cm² / 0.72 cm⁴ / **0.07 cm⁴** | Third-party CAD model (FreeCAD-library, "item-compatible I-type slot 5"), checked against item's groove table | +0.95% | +3.8% | 663 | **−5.3%** (inside the rounding of 0.07) |
| item Profile 8 40x40 (0.0.026.03) | 9.16 / 13.96 / **1.88** | Misumi-family shape with item's stated groove a/b/c/d; web fitted to A | 0.0% (fitted) | +3.6% | 17,499 | **−6.9%** (not independent: topology guessed) |
| item Profile 8 40x40 light (0.0.026.33) | 6.46 / 9.0 / 1.36 | not traced (drawing SVG unreachable) | n/a | n/a | n/a | n/a |
| item Profile 5 40x20 (0.0.370.04) | 3.32 / 1.41 & 5.14 / 0.62 | not traced; used as an analogue for HFS5-2040 | n/a | n/a | n/a | n/a |
| Bosch Rexroth 40x40L (3842529339) | 5.6 / 9.1 / 1.3 | not traced (no dimensioned drawing readable) | n/a | n/a | n/a | n/a |

Two further checks:
- **Two independent traces of one Misumi drawing agree.** The FreeCAD-library HFS6-3030 model (CC-BY 3.0) gives A 335.2 (+0.7%), Ix 28,979 (+2.4%) and J 3,984. My parametric trace gives J 3,966. The two differ by 0.5% in J.
- **80/20 publishes no torsion data.** Its pages list only Ix, Iy, area, weight, E and yield, both for 20-4040 ([8020.net/20-4040](https://8020.net/20-4040.html)) and for 1010 ([8020.net/1010](https://8020.net/1010.html)). 80/20 does have fully dimensioned drawings, such as 20-4040 with A 4.227 cm² and Ix 7.8219 cm⁴. That makes it a test of tracing accuracy, not of J.

## The six Misumi profiles

| Profile | Published A / Ix / Iy | Traced A (err) | Ix err | Iy err | J (mm⁴) | J / Iy | C_w (mm⁶) | Confidence |
|---|---|---|---|---|---|---|---|---|
| HFS5-2020 | 183 / 7,420 / 7,420 | 182.8 (−0.13%) | +0.16% | +0.16% | 811 | 0.109 | 8.11e4 | good: everything stated except the web, and the drawing's "1.5" fits as the web |
| HFS5-2040 | 324 / 51,300 / 13,580 | 326.4 (+0.74%) | +0.12% | +0.53% | 7,886 | 0.58 | 8.66e5 | module good; joint void inferred |
| HFS5-2080 | 605 / 360,000 / 25,600 | 613.7 (+1.43%) | +1.05% | +1.93% | 22,582 | 0.88 | 1.17e7 | as 2040, with three joint voids |
| HFS5-4040 | 472 / 88,900 / 88,900 | 499.4 (**+5.81%**) | −0.80% | −0.80% | 38,357 | 0.43 | 7.68e5 | weak: interior unknown |
| HFS6-3030 | 333 / 28,300 / 28,300 | 332.6 (−0.11%) | +0.49% | +0.49% | 3,966 | 0.140 | 8.34e5 | good: Misumi drawing image read; web from the model |
| HFS6-3060 | 592 / 205,600 / 53,300 | 595.0 (+0.51%) | +0.40% | −0.78% | 33,146 | 0.62 | 7.89e6 | module good; joint void and corner holes inferred |

Ix is the larger value, about the axis that the long side bends about, as in `frame_data.py`. The JSON places a 20x40's x along its 20 side.

## How the outlines were made

Curl reached none of the makers' sites, image CDNs or distributors; the proxy refused them. WebFetch returns PDF text but never images. Misumi's and item's drawings were therefore read in one of two ways:
- as dimension tokens from the PDF text stream, matched to the slot-detail callouts;
- as images, where one was mirrored on GitHub. These were Misumi's HFS6-3030 figure and 80/20's 20-4040, both in FreeCAD-library.

One parametric family covers every profile, built exactly (lines and arcs) in build123d:
- **Module:** a W square with outer corner radius R, and a core square of side 2k with its bore.
- **Slot:** a mouth (opening s through a lip of thickness t), then a cavity under the lip of width c. The cavity drops straight from the lip to where a 45° web of thickness `st` meets it, and the web edge runs down to the cavity floor at the core face. The corner blocks are solid, with an optional corner hole.
- **Joints:** at each joint between modules, the two facing cavities are merged with a band across the joint, which leaves the side walls in place. The result is a closed void.

The loops in the JSON were extracted from the resulting B-rep face, so every arc keeps its exact centre and radius. The scripts are in `/tmp/claude-0/r3-research/scripts/` (`build.py`, `extract.py`, `solve.py`; scratch, not in the repo). `sectionproperties` and `shapely` ran via `uv run --with`.

## Per-profile notes

**item Profile 5 20x20.**
- Published values: "Fläche: A = 1.8 cm2 … Ix = 0.72 cm4 … Iy = 0.72 cm4 … Flächenträgheitsmoment Torsion: It = 0.07 cm4" ([item24 0.0.611.45](https://www.item24.com/de-ch/profil-5-20x20-natur-61145)).
- Drawing: item's SVG ([cdn.item24.com GRA_PMA_PRF_37003](https://cdn.item24.com/product-assets/GRA_PMA_PRF_37003-x_%23SALL_%23AINO_%23V2.svg)). It could not be fetched.
- Outline: [FreeCAD-library `Item_Compatible_Profiles/Profile_20x20_I_Type_Slot5.stp`](https://github.com/FreeCAD/FreeCAD-library/tree/master/Mechanical%20Parts/Profiles%20EN/Item_Compatible_Profiles). The model's README says "Original manufacturer is Item (Germany)… 20mm x 20mm extrusions with 5mm slot width."
- Check against item's groove table for R20 ([item technical data via Klefinghaus](https://www.klefinghaus.de/datasheet/DOK_DATA_profil-tech-daten_SEN_AIN_V5.pdf): "a 5.0 +0.3 … b 11.5 +0.3 … c 6.35 ±0.15 … d 1.8 ±0.1"; core bore "⌀ 4.3±0.1 mm for M5"):
  - The model has opening 5.0, lip 1.8, depth 6.35 and bore Ø4.3.
  - Its groove inner width is 11.73, which is 0.23 over item's b.
  - The model is also a "compatible" profile, not item's own CAD.

**item Profile 8 40x40.**
- Published values: "A = 9.16 cm2 … Ix = 13.96 cm4 … Iy = 13.96 cm4 … Moment of Inertia, torsional: It = 1.88 cm4" ([item24 2603](https://www.item24.com/en-gb/directlink/pro/2603)).
- Outline: item's R40 groove dimensions (a 8.0, b 20.0, c 12.25, d 4.5) with Ø6.8, built in the Misumi family. The web was fitted to A, which gave 4.56 mm.
- Ix +3.6% and J −6.9% then follow without further tuning. I judge that encouraging. It is not a validation: item's lips are sloped, and its corners may hold voids.

**item Profile 8 40x40 light** ("It = 1.36 cm4", A 6.46, Ix = Iy 9; [aluflex, 0.0.026.33](https://www.aluflex.com/product/profile-8-40x40-light/)) and **Bosch 40x40L** ("Torsional moment of inertia [It] 1.3 cm⁴", A 5.6 cm², Ix = Iy 9.1 cm⁴; [Boxic24 3842529339](https://boxic24.com/english/bosch-rexroth-3842529339.html)) were not traced. Their drawings (an aluflex SVG mirror and a Boxic24 PNG) could not be fetched. Bosch's MGE catalogue excerpt ([RS](https://docs.rs-online.com/191e/0900766b816ca1bb.pdf)) gives only outer dimensions and publishes no It.

**Misumi HFS5 (slot 6).**
- Source: [p.2-529](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_529.pdf) and the US page mirrored on [lulzbot p2239](https://download.lulzbot.com/TAZ/1.0/hardware/mechanical/spec_sheets/p2239.pdf).
- 2020 table row: "0.50 183 0.742x104 0.742x104". Drawing tokens: "1.5 / 6 / 4 / 2 / 8 / 20 / Ø4.2 / 4-R1 / 12 / 20". Slot callout: "6 / 12 / 4 / 2 / 0.3 / 120°".
- Reading: opening 6, lip 2, cavity 12 wide and 4 deep below the lip, which puts the core at 8.
- The "1.5" is unlabelled in the text. Read as the web thickness, it gives A = 182.8 (−0.13%) and Ix +0.16%. Web 1.0 gives −4.6% and web 2.0 gives +4.9%, so A pins the web.
- The "0.3 / 120°" feature is not modelled.
- 2040 tokens: "20 / 6 / 12 / 20 / 10 / 10 / 40 / 2-Ø4.2 / 4-R1 / 2 / 4 / 8".
- 2080: "NFS5 2080 1.64 605 2.56×10^4 36.0×10^4"; its tokens include "4-Ø4.2 … 80 / 1.5 / 2" ([German p.2-531](https://de.misumi-ec.com/pdf/fa/2014/P2_0531-0532_F40_DE.pdf)).
- 4040: "6 / 8 / 12 / 8 / 6" across 40, which gives the cores' positions only, then "1.5 / 2".
- The joint voids are inferred from A:
  - 2040: band to walls 2 thick, +0.74%. Without merging the band it would be +5.7%.
  - 4040: no variant came closer than +5.8% while staying one piece.

**Misumi HFS6 (slot 8).**
- 3030: Misumi's figure ([image mirror](https://raw.githubusercontent.com/FreeCAD/FreeCAD-library/master/Mechanical%20Parts/Profiles%20EN/Misumi_profiles/misumi_profile_hfs_serie6_w8_30x30.jpg)) states 30, 16.5, 8, 2, 7, 12, 9, 23.2, 4-R2, 4-Ø4.2 and Ø6.8. The web of 2.0 comes from the FreeCAD model and fits A to −0.11%.
- 3060 ([p.2-573](https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_573.pdf), "HFS6 1.6 592 5.33x104 20.56x104"): its tokens are "8 / 12 / 16.5 / 30 / 4-R2 / 60 / 15 / 15 / 30 / 2 / 2-Ø6.8 / 53.25". No Ø4.2 holes are listed, and "53.25" could not be placed.
  - The trace keeps corner holes at the four outer corners only.
  - Its joint void reaches walls 2 thick (band 5 half-thick), which gives A +0.51%. Without the corner holes the trace is 10% heavy.

## Gaps

- **No closed-cell fixture.** The fixture holds only single-module, open-slot profiles. The multi-module values (2040, 2080, 3060, 4040), where the closed joint cell dominates J, have no maker It to test against. item Profile 5 40x20 (It 0.62 cm⁴) is the obvious next fixture, but its drawing could not be read. Tracing it, or Bosch's 45x90 (It 15.4 cm⁴), would test the closed-cell values.
- **Unreachable drawings.** item's SVG drawings (cdn.item24.com), aluflex's mirror and Boxic24's PNGs were all unreachable: proxy refusals for curl, server errors or blocking for WebFetch. item Profile 8 40x40 and 40x40 light, and Bosch 20x20, 40x40 and 40x40L, therefore have published It but no traced outline. Their drawings need a browser, or a local session on the user's Mac.
- **Misumi's actual drawing images were not seen** for HFS5-2020, 2040, 2080, 4040 or HFS6-3060. Only their PDF text tokens were. The labels of "1.5", "0.3 / 120°" and "53.25" are inferred.
  - HFS5-4040's interior is a guess: A is +5.8%, and J may be off by about 1.5×.
  - Each joint void is "the simplest void that matches A". It is a closed cell in every case, so J depends on the inferred thicknesses of its walls and webs.
- **The two item fixtures are weak.** The item 20x20 outline is a third-party "compatible" model: it matches item's stated groove values, but its b is 0.23 wide. The item 40x40 outline's topology is assumed, so its −6.9% is a family-fit result, not an independent check.
- **No maker publishes C_w** for any T-slot profile, and none was found. The C_w values here are computed only.
- **Misumi publishes no It** in any catalogue page fetched (US, Japanese mirror, German, p.2-529/531/571/573).
- **Fetches:** 22 WebFetch, 4 of which failed:
  - cdn.item24.com SVG: a server error, then refused on retry;
  - the aluflex SVG: a server error;
  - web.archive.org: blocked.
- **Other access:** 9 WebSearch. curl was refused by the proxy for every maker and distributor host. raw.githubusercontent.com and a sparse git clone of FreeCAD-library worked.
