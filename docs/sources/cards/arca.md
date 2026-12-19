# Research note: the `arca` card (the Arca-Swiss dovetail)

M2e Task 7. Read 2026-10-06. This note records where each value of `src/aicad/cards/arca.py` comes from, which of
the brief's starting values it confirms or corrects, and how conflicts were settled (M2e Decision 4). Arca-Swiss
never published a standard (Really Right Stuff says so); the card rests on makers' drawings and pages.

## Sources

| key in the card | source | where | kind | URL | read |
|---|---|---|---|---|---|
| `RRS_DRAWING` | Really Right Stuff, *What is the RRS-Dovetail Standard?* (its "RRS 1.5in Dovetail Standard" drawing, `dovetail_standard-png.png`) | the dovetail section: 1.500in overall; 45.0deg +/- 0.5deg bevels; 1.452/1.446in "post-finish" at 0.100in (basic) above the clamp face; the bevel from 0.075in up to 0.190in MIN; 2x R.063 at the clamp face's edges; the clamp face flat within 0.001in | maker | https://kb.reallyrightstuff.com/knowledge/what-is-the-rrs-dovetail-standard-1 (drawing: https://kb.reallyrightstuff.com/hubfs/dovetail_standard-png.png) | 2026-10-06 (page fetched; drawing downloaded and read at 3x) |
| `RRS_PAGE` | the same page's text | "Arca-Swiss has never published a standard"; plates "should have a 35mm (about 1.38in) wide base, and a 45deg dovetail" | maker | as above | 2026-10-06 |
| `WIMBERLEY` | Wimberley, *P-35 Quick-release Lens Plate* instructions | 5.0 x 1.5 x 0.4in; safety stop screws M3 x 6mm socket head cap, "highly recommended"; elongated centre slot, 1/4-20 x 1/2in screws; stop screws as anti-twist nubs | maker | https://www.tripodhead.com/products/instructions-p-35.pdf | 2026-10-06 |
| `AFX`, `AFX_CLAMPS` | AFX, *Arca Swiss style plates and clamp cross reference* (2015-11-21) | readers' caliper measures. Plate width lower / upper, edge height: RRS 38.0/32.8, 5.0; Kirk 38.1/32.8, 5.2; Pro Media Gear 37.8/32.8, 5.5, its L plate 37.6/32.2, 5.5; Benro 38.0/32.8, 5.0; Foba 38.7/32.3, 5; Giottos 39.0/34.2, 4.9; Burzynski 39.5/32.6; FLM 38.8/28.0, 4.9 ("about 1mm too narrow/thin for most other clamps"). Clamp opening top (min to max): Arca-Swiss 33.4 to 37.6 and 34.1 to 38.6, Benro 33.9 to 35.8, Burzynski 30.4 to 34.5, Delkin 33.6 to 38.6, FLM 31.5 to 34.0, Giottos 34.6 to 36.6, Graf 30.7 to 35.0, Kirk 33.7 to 39.6, Markins 33.5 to 39.2, Novoflex 31.72 to 37.72, PMG 30.09 to 37.9, RRS 33.53 to 38.94, Wimberley 33.2 to 39.2. The works / too narrow table. Stopper screws on RRS, Kirk, PMG and Wimberley plates | public (no maker publishes the range its clamps take, or others' sizes) | http://www.afximages.com/stuff/arca-plates-xref.html | 2026-10-06 |
| `ULANZI` | Ulanzi, *Using FALCAM Plates on Arca-Swiss Heads* | "a 38mm width with a 45-degree bevel" | maker | https://www.ulanzi.com/blogs/knowledges/using-falcam-plates-on-arca-swiss-heads-guide | 2026-10-06 |
| `ANTI_TWIST` | photoartfromscience, *Arca-Swiss Camera Mount: Everything You Need to Know* | the lip that keeps a plate from twisting; the stop screw that limits sliding | public | https://www.photoartfromscience.com/single-post/arca-swiss-camera-mount-everything-you-need-to-know | 2026-10-06 |
| (corroboration) | Wikipedia, *Tripod head* (citing Wimberley's tripodhead.com) | "38 mm wide mounting plates with a 45deg dovetail" | public | https://en.wikipedia.org/wiki/Tripod_head | 2026-10-06 |
| (corroboration) | product listings (search results): Leofoto NP-65 38mm wide; Sunwayfoto DPG-80DR 39mm; RRS BH-55 dovetail plate 1.5in (38mm) | makers' widths | maker (via retailers) | — | 2026-10-06 |
| (corroboration) | aicad 1e research, `evals/tasks/fresh/arca_plate/reference.md` | dovetail-profile: 37.9 to 38.2mm at the bottom, 45deg +/- 1deg, about 32.8mm, edge 4.8 to 5.6mm; safety stops M3 | typical | — | 2026-10-06 |

Not read: photographylife.com (HTTP 402), blog.kasson.com ("Arca-Swiss plate dimensions, the last word": a
Cloudflare challenge, not bypassed), cranerailclips.com (HTTP 410).

## Values

| value | card field | figure | source | brief's starting value |
|---|---|---|---|---|
| full width | `full_w` | 38mm | `ULANZI` (maker); RRS 1.5in, Leofoto, Arca-Swiss 38mm; AFX 37.6 to 39.0 | confirmed |
| neck (the bevels' top) | `neck` | 32.8mm | `AFX` (typical: RRS, Kirk, PMG and Benro all read 32.8) | confirmed (fix round 1) |
| edge height drawn | `edge_h` | 5.0mm | `AFX` (typical: RRS and Benro read 5.0) | confirmed |
| where the bevels start | `foot` (derived) | 2.4mm: 5.0 less (38 - 32.8)/2 at 45deg | from the three above | new |
| bevel angle | `bevel_angle`, `bevel_tol` | 45deg +/- 0.5deg to the clamp face | `RRS_DRAWING` | confirmed, with the tolerance |
| bevels' least reach | `edge_min` | at least 0.190in (4.83mm) above the clamp face | `RRS_DRAWING` | "about 5mm": confirmed as a minimum |
| the clamp face's corners | `corner` | R0.063in (1.6mm) | `RRS_DRAWING` | new |
| gauge line | `gauge_h` | 0.100in (2.54mm) above the clamp face | `RRS_DRAWING` | new |
| clamps' range at the gauge line | `gauge_lo`, `gauge_hi` | 34.6 to 39.0mm across the bevels' line | `AFX_CLAMPS` (34.6: the most any listed clamp's jaws close to, Giottos'), `AFX` (39.0: Giottos' plate, the widest listed working in others' clamps) | new (fix round 1): the width rule |
| plate height (profile default) | `plate_h` | 0.4in (10.16mm) | `WIMBERLEY` | new |
| stop screws | convention `stops` | M3 x 6mm socket head cap at both ends | `WIMBERLEY`; `AFX` (RRS, Kirk, PMG, Wimberley) | confirmed |

**The reference geometry: RRS's drawing.** RRS's "1.5in Dovetail Standard" is the one dimensioned drawing found:
1.500in (38.1mm) wide from the clamp face up to 0.075in, the clamp face's edges rounded R0.063in (so the face itself
is 1.374in, 34.9mm, the "35mm base" of RRS's page), 45.0deg +/- 0.5deg bevels rising inward from 0.075in to at
least 0.190in, and 1.446 to 1.452in "post-finish" across them 0.100in above the clamp face. Its width at the gauge
line is 1.45in (36.83mm); at 5.0mm its neck is 31.9mm. The card keeps its angle, gauge line, least reach and corner
radius, and tests that a plate drawn to it passes (`test_rrs_s_own_drawing_passes`).

**The width at the gauge line, as AFX's plates read** (45deg bevels from the lower width to the upper at the edge
height): RRS and Benro 37.72mm, Kirk 38.1, PMG 37.8, PMG L 37.6, Foba 37.22, Giottos 38.92, Burzynski about 37.5 (no
edge height given; 5mm taken); FLM 32.72. The card's `profile()`: 37.72mm. RRS's drawing: 36.83mm.

## Conflicts and how they were settled

1. **The drawn shape: RRS's drawing or the makers' common plate (Decision 4).** RRS's drawing puts the bevels'
   foot 1.9mm up and its neck at 31.9mm (5mm up). AFX's readers measure 32.8mm necks at about 5mm on RRS's own
   plates and on Kirk's, PMG's and Benro's, and 1e's research (37.9 to 38.2mm, about 32.8mm, edge 4.8 to 5.6mm,
   from RRS, Ulanzi and AFX) agrees. Most makers' plates as measured agree on 38 / 32.8mm at a 5mm edge, so
   `profile()` draws that (foot 2.4mm); an agent following the card meets 1e's must-have (a neck of 32.5 to 35mm).
   RRS's drawing stays the reference geometry for the angle, the gauge line and the least reach, and its plate
   passes the rules. AFX warns its measures vary by 0.5mm; the two differ by 0.9mm at the neck.
2. **The width rule: RRS's band or the clamps' range (fix round 1).** RRS's band (1.446 to 1.452in) is RRS's own
   manufacturing tolerance, not what clamps take: it failed the makers' own plates as AFX measures them (Kirk 38.1,
   PMG 37.8, Benro and RRS 37.72mm), and Foba's, Giottos' and Burzynski's, which AFX marks as working in other
   makers' clamps. The rule now answers "will clamps take it": at RRS's gauge line, the bevels' line must be wider
   than any listed clamp's jaws close to (Giottos' 34.6mm, the most of any) and no wider than the widest plate
   listed working in others' clamps (Giottos', 39.0mm). Both bounds are AFX's (`public`; no maker publishes either).
   FLM's plate, 32.72mm at the gauge line and "too narrow for most other clamps", fails; a 39mm plate passes; a 41mm
   one fails. The lower bound compares the gauge line with the jaws' lips, which sit higher, where a plate is
   narrower: a necessary condition, not a sufficient one; the card's angle and least-reach rules do the rest.
3. **Which face is wide.** 1e's plates were upside down because no source said which face is wide. RRS's drawing
   does: the bevels rise inward from the clamp face (the face that sits on the clamp's base). But the drawing also
   shows the plate's body above the dovetail as wide as the dovetail (a groove for the jaws), and its clamp face is
   only 34.9mm: comparing the clamp face's width with the load face's, as the brief proposed, would call RRS's own
   plate upside down. So `widest-at-clamp` reads the bevels themselves (see below).

## How the rules measure (and the limits of it)

The bevels are two face roles, `bevel` and `other_bevel` (one per long side): a role binds one face reference, and
a profile's two bevels are two faces (`side["bevel"]`, `side["other_bevel"]` of an extrusion of `profile()`).

- **`widest-at-clamp`**: each bevel's outward normal (`Measure.normal`) must point away from the clamp face,
  towards the load side, so the dovetail narrows from the clamp face; and the load face must face away from the
  clamp face, on its far side. A plate drawn upside down (its narrow side on the clamp) has its bevels facing the
  clamp face and fails, naming the widths at the bevels' two ends (from the bevel planes and `Measure.span`).
- **The dovetail's base.** `width` and `edge-height` measure the dovetail from its base: the face its bevels face
  away from, the clamp face, or, on a plate drawn upside down, the load face. So a plate upside down fails
  `widest-at-clamp` alone, and its dovetail's own sizes are still checked. When the bevels face different ways
  there is no dovetail to measure, and these rules fail naming that.
- **`width`**: the distance across between the two bevel planes (each its normal and its centroid, `Measure.center`,
  which lies on the plane) at the gauge height above the base face, in the section square to the bevels' line,
  within the clamps' range. A failure names the cause: where the bevels start above the base (`Measure.span`) and
  the full width there, against the makers' 2.4mm and 38mm, and points to `arca.dovetail().profile()`. A plate
  bevelled from its clamp face reads too narrow; bevels started high on a thick block read too wide (their planes
  meet the gauge line below where the bevels begin). Bevels facing different ways, parallel, or facing each other
  (a groove: tested at the bevels' own height, since two planes past their apex look like a dovetail) are no
  dovetail and fail it.
- **`bevel-angle`**: each bevel's angle to the clamp face, `acos(|n_bevel . n_clamp|)`, so it reads 45deg either way
  up (the way up is `widest-at-clamp`'s).
- **`edge-height`**: how far the bevels reach from the base face, by `Measure.span` along the base face's inward
  normal.

No new `Measure` method beyond `span` (iso_1222's note): `normal` and `center` give each bevel's plane, and the
angle is computed from the normals, since `Measure.angle` is between normals (135deg for a right-way-up bevel).
