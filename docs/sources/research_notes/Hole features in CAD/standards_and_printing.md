# Hole features: standards data and 3D-printing practice (screw holes, flush heads, threads, inserts, shaft bores, press fits, panel mounts)

Scope: the numbers and rules a CAD hole vocabulary must encode, for FDM printing (PLA/PETG) and machined aluminium. All dimensions in mm unless stated otherwise. ISO/DIN/ASME standards are paywalled. Every value below comes from public maker/vendor catalogues, datasheets or manufacturer pages that summarise them, never from a copy of a standard. Where a value could not be confirmed from such a source, it is listed under Gaps.

Research method note: several primary pages could not be fetched (HTTP 403/402): EJOT flyers, the Bambu wiki, the Bambu store, All3DP, sdiy.info and Misumi meviy. For these, the findings rely on search-engine summaries of those pages and are flagged "(search summary)". Treat those findings as lower-confidence than the fetched pages.

---

## 1. Clearance holes: ISO 273 (metric), ASME B18.2.8 (inch), and FDM corrections

### Takeaway
ISO 273 close/medium/coarse (fine/medium/coarse series, H12/H13/H14) clearance holes for M2–M10 are consistent across catalogues: for example M3 = 3.2/3.4/3.6 and M5 = 5.3/5.5/5.8. Inch clearance charts disagree with each other by one or two drill numbers. FDM holes print about 0.2–0.3 mm undersize, more on small holes. Horizontal-axis holes droop at the top, which is why makers use teardrop or flat-topped profiles.

### Cited Findings

**ISO 273 metric clearance holes (close / medium / free-coarse), mm**

| Size | Close (fine, H12) | Medium (normal, H13) | Free (coarse, H14) |
|---|---|---|---|
| M2 | 2.2 | 2.4 | 2.6 |
| M2.5 | 2.7 | 2.9 | 3.1 |
| M3 | 3.2 | 3.4 | 3.6 |
| M4 | 4.3 | 4.5 | 4.8 |
| M5 | 5.3 | 5.5 | 5.8 |
| M6 | 6.4 | 6.6 | 7.0 |
| M8 | 8.4 | 9.0 | 10.0 |
| M10 | 10.5 | 11.0 | 12.0 |

- The M2–M10 values above are given as "Close / Medium / Free fit" — [Optimas, Tapping sizes & clearance holes](https://optimas.com/technical-resources/tapping-sizes/)
- The same table, labelled "Metric Series Clearance Holes (ISO 273)" with the fits marked Close (H12), Normal (H13) and Loose (H14), matches the Optimas values for M1.6–M4 — [Albany County Fasteners clearance hole chart (PDF)](https://www.albanycountyfasteners.com/media/6b/b8/g0/1764944339/clearance-hole-chart.pdf)
- ISO 273:1979 gives fine, medium and coarse series hole diameters for threads from 1 mm to 150 mm. The standard itself is paywalled — [ISO 4183 catalogue page](https://www.iso.org/standard/4183.html) (search summary)
- The Machinery's Handbook "close / normal" drill sizes used with socket head cap screws differ from ISO 273: M3 3.40/3.70, M4 4.40/4.80, M5 5.40/5.80, M6 6.40/6.80, M8 8.40/8.80, M10 10.50/10.80 — [AmesWeb metric counterbore chart (cites Machinery's Handbook)](https://amesweb.info/Screws/Metric-Counterbore-Hole-Dimensions-Chart.aspx). These are larger than the ISO 273 "close" values.

**Inch clearance holes (close / normal / loose), inches**

| Size | Close | Normal | Loose |
|---|---|---|---|
| #2 | #43 = 0.0890 | #41 = 0.0960 | #37 = 0.1040 |
| #4 | #32 = 0.1160 | #30 = 0.1285 | #27 = 0.1440 |
| #6 | #27 = 0.1440 | #25 = 0.1495 | #18 = 0.1695 |
| #8 | #18 = 0.1695 | #15 = 0.1800 | #10 = 0.1935 |
| #10 | #9 = 0.1960 | #5 = 0.2055 | #2 = 0.2210 |
| 1/4 | F = 0.2570 | 17/64 = 0.2656 | 9/32 = 0.2812 |
| 5/16 | 21/64 = 0.3281 | 11/32 = 0.3438 | 3/8 = 0.3750 |
| 3/8 | 25/64 = 0.3906 | 13/32 = 0.4062 | 7/16 = 0.4375 |

- The table above comes from [Albany County Fasteners clearance hole chart (PDF)](https://www.albanycountyfasteners.com/media/6b/b8/g0/1764944339/clearance-hole-chart.pdf). The chart does not name ASME B18.2.8.
- A second set of values attributed to ASME B18.2.8 is one to two drill sizes looser. For example, #4 close #31 (0.120), normal #30, loose #27, and #10 close #5, normal #2, loose B — search summary of chart pages. This disagrees with Albany, and I could not trace it to a fetchable page.
- LIGO's engineering note gives close/normal fits of #4-40: 0.1160 (#32) / 0.136 (#29); #6-32: 0.1440 / 0.1695 (#18); #8-32: 0.1695 / 0.1935 (#10); #10-24: 0.1960 / 0.221 (#2); and 1/4-20: 0.2570 (F) / 0.2812 (9/32). The same note warns that the term "close-fit" is used very loosely across references — [LIGO T030118](https://dcc-lho.ligo.org/public/0027/T030118/000/T030118-01.pdf)
- Fractory's imperial chart lists "close / free" as #4 0.116/0.1285, #6 0.144/0.1495, #8 0.1695/0.177, #10 0.196/0.201 and 1/4 0.257/0.266, and cites no standard — [Fractory](https://fractory.com/?p=21622)
- A SolidWorks user-forum thread is titled "ANSI Inch Clearance Holes Are Not From B18.2.8", which suggests CAD-tool inch tables do not match the standard — [3DEXPERIENCE SolidWorks forum](https://3dswym.3dexperience.3ds.com/question/solidworks-user-forum/ansi-inch-clearance-holes-are-not-from-b18-2-8_hVieARcrSJibxpaCHUlFFg) (title only seen)

**FDM corrections**
- CNC Kitchen found that "3D-printed holes always come out undersized". On a CORE One L with PLA, every hole measured about 0.25 mm smaller than designed. For small inserts it recommends adding 0.2–0.3 mm in CAD — [CNC Kitchen, "Are our heat-set insert datasheets wrong?"](https://cnckitchen.com/blog/are-our-heat-set-insert-datasheets-wrong)
- Pollen AM explains why vertical holes print undersize: the extruded bead is compressed and spreads in XY. Its example is a 4 mm hole, for which +0.2 mm can compensate. For horizontal holes the top of the circle becomes an overhang. It suggests a teardrop profile for functional horizontal holes — [Pollen AM, design for 3D printing: holes](https://pollen.am/design_for_3d_printing_holes)
- nophead's polyholes test showed small holes need a 0.2 mm "hole windage" adder. He models the hole as a polygon circumscribing the circle: r = (d/2)/cos(180/n), with n = max(round(2d),3)+1. The reason given is that the bead pulls inward on tight curves, so the smaller the radius, the larger the error — [softsolder.com polyhole posts](https://softsolder.com/2011/11/25/thing-o-matic-small-hole-calibration/) (search summary)
- Bambu Studio has an "X-Y hole compensation" setting that enlarges holes. Its value is entered as a radius, so a hole that is 0.1 mm small in diameter needs 0.05. Users report the error is non-linear: the smaller the hole, the worse it is — [Bambu wiki: XY hole/contour compensation](https://wiki.bambulab.com/en/software/bambu-studio/xy-hole-contour-compensation); [Bambu forum](https://forum.bambulab.com/t/x-y-hole-compensation-for-small-holes/106456) (search summary; the wiki returned 402)
- PrusaSlicer users say it lacks a dedicated hole-compensation parameter of the kind Cura has ("XY hole compensation") — [Prusa forum](https://forum.prusa3d.com/forum/prusaslicer/hole-size-compensation-parameter-in-prusaslicer-when/) (search summary)
- One Bambu-community guide gives different machine-screw tap holes for vertical and horizontal printing. PLA: M3 2.90 (horizontal) / 2.72 (vertical); M4 3.75 / 3.55. PETG-HF: M3 2.90 / 2.60; M4 3.75 / 3.40. That is, horizontal holes are designed about 0.2–0.3 mm larger — [Bambu forum, "How to design screw holes for 3D printing?"](https://forum.bambulab.com/t/how-to-design-screw-holes-for-3d-printing/217352)
- Teardrop holes: Prusa-forum users report that a peak angle of 120–160° prints cleanly, and that the top of a horizontal hole is otherwise a steep overhang. One user notes small horizontal holes are sometimes left round because only a few layers overhang — [Prusa forum, horizontal holes](https://forum.prusa3d.com/forum/original-prusa-i3-mk3s-mk3-general-discussion-announcements-and-releases/horizontal-holes) (search summary)
- Elephant's foot makes holes smaller at the first layers. A common fix is to chamfer the bottom edge — [Tom's Hardware, elephant's foot](https://tomshardware.com/3d-printing/how-to-fix-elephant-foot-issues-in-3d-prints) (search summary)
- JLC3DP's printing guideline gives "Plastic (FDM)" hole tolerances as ±0.4 mm — [JLC3DP design guideline](https://jlc3dp.com/help/article/3D-Printing-Design-Guideline) (search summary)

### Inferences
- A sensible vocabulary default is ISO 273 *medium* for machined parts. For FDM, use the ISO 273 value plus a configurable "print compensation" of about +0.2 mm on diameter (range 0.1–0.3), or leave compensation to the slicer. The two must never both be applied.
- Hole axis orientation relative to the build plate matters. Vertical-axis holes are mainly undersize. Horizontal-axis holes droop at the top, so they need a teardrop or flat ("bridged") top, or about 0.2 mm more on diameter. The DSL needs to know, or ask for, the print orientation to choose between these.
- The inch charts disagree, so an inch table should cite its source explicitly (e.g. "Albany chart / Machinery's Handbook"), not claim to be B18.2.8.

### Gaps
- I could not read the official ASME B18.2.8 (inch) table from a non-paywalled, attributable catalogue. The inch values above are vendor charts that do not cite it.
- Prusa's own knowledge-base article on hole compensation and teardrops was not found. The only Prusa evidence is from the forum.

---

## 2. Counterbores for ISO 4762 socket head cap screws (DIN 974-1)

### Takeaway
Two families of counterbore diameters circulate. DIN 974-1/DIN 373 tooling uses M3 6.0, M4 8.0, M5 10, M6 11, M8 15 and M10 18. Machinery's Handbook uses slightly different values: M3 6.5, M4 8.25, M5 9.75, M6 11.25, M8 14.25 and M10 17.25. Depth is the head height (k = d for ISO 4762) plus a margin.

### Cited Findings

| Size | DIN 373 tool Ø (made for DIN 974-1) | DIN 373 pilot Ø | Machinery's Handbook counterbore Ø X | Head height H (= counterbore depth / max head height) |
|---|---|---|---|---|
| M2 | — | — | 4.40 | 2.00 |
| M2.5 | — | — | 5.40 | 2.50 |
| M3 | 6.0 | 3.2 | 6.50 | 3.00 |
| M4 | 8.0 | 4.3 | 8.25 | 4.00 |
| M5 | 10.0 | 5.3 | 9.75 | 5.00 |
| M6 | 11.0 | 6.4 | 11.25 | 6.00 |
| M8 | 15.0 | 8.4 | 14.25 | 8.00 |
| M10 | 18.0 | 10.5 | 17.25 | 10.00 |

- The DIN 373 "fine" counterbore columns come from RUKO's catalogue. The tools are flat 180° counterbores with pilots sized for the close clearance hole — [RUKO Flachsenker DIN 373](https://ruko.de/de/produkte/senker/flachsenker-din373-hss-zylinderschaft-guetegrad-fein-dgl). A search summary of related RUKO/Würth listings says these tools are designed for counterbores "according to DIN 974-1" for DIN 912/ISO 4762 screws — [RUKO set](https://ruko.de/de/produkte/senker/flachsenker-satz-din373-hss-zylinderschaft-guetegrad-fein-dgl-102450ro) (search summary)
- The Machinery's Handbook X and H columns come from AmesWeb. H is defined as "Counterbore Depth / Max. Head Height for Socket Head Cap Screw". The chart also gives a Y "countersink diameter" (an edge chamfer): M3 3.6, M4 4.7, M5 5.7, M6 6.8, M8 9.2, M10 11.2 — [AmesWeb](https://amesweb.info/Screws/Metric-Counterbore-Hole-Dimensions-Chart.aspx)
- DIN 974-1:2008-02, "Diameters of counterbores — Part 1: screws with cylindrical head", covers ISO 4762 screws with and without washers. Its tables are paywalled — [DIN Media](https://www.dinmedia.de/de/norm/din-974-1/103701730) (search summary)

**3D printing counterbores**
- A counterbore printed with its opening facing up has its floor (the annulus around the clearance hole) printed in mid-air, so it droops. PrusaSlicer's "Bridge counterbore holes" setting offers three modes. "Partially bridged" (recommended) builds two bridge layers that form a square and then the circle. "Sacrificial layer" bridges the whole hole and leaves a skin to drill or cut out. "None" does nothing. In CAD the same trick is a rectangle about one layer (0.2 mm) deep, then a square two layers (0.4 mm) deep — [PrintPal, Fix 3D printed holes](https://printpal.io/resources/Fix%203D%20Printed%20holes)
- A sacrificial bridging layer can be about 0.2 mm (one layer) thick and is removed with a deburring tool — [Prusa forum, sacrificial layers](https://forum.prusa3d.com/forum/english-forum-general-discussion-announcements-and-releases/sacrificial-layers) (search summary)

### Inferences
- Recommended vocabulary default: counterbore Ø from the DIN 974-1 family (6/8/10/11/15/18). Depth = k + margin. A margin of about 0.2–0.5 mm sinks the head below the surface; this is a judgement, not a sourced rule. Note that the AmesWeb depth H equals k with no margin.
- For FDM, add the clearance-hole compensation to the counterbore Ø too, and default to a "bridged" counterbore floor (two stacked 1-layer rectangles) when the counterbore opens upward.

### Gaps
- I could not find the exact DIN 974-1 depth rule (k + allowance per size) or the "with washer" column from a citable public source.
- I did not fetch the ISO 4762 head diameter dk from a source. Commonly quoted values (M3 5.5, M4 7, M5 8.5, M6 10, M8 13, M10 16) are unverified here.

---

## 3. Countersinks: ISO 10642 / ISO 7046 / ISO 2009 (90°), ISO 15065, US 82° (ASME B18.6.3)

### Takeaway
Two metric 90° head families have very different diameters. ISO 10642 socket countersunk has a theoretical sharp dk of 2.24×d (M3 6.72). ISO 7046/2009 slotted or cross heads are much smaller (M3 5.5 actual max). So a "countersink for M3" is ambiguous without the head standard. US flat heads use 82°. The convention is to cut the countersink 0.13–0.25 mm larger than the theoretical head so the head sits just below flush.

### Cited Findings

**ISO 10642 hexagon-socket countersunk (90°)**

| Size | dk theoretical max | dk actual min | k max |
|---|---|---|---|
| M3 | 6.72 | 5.54 | 1.86 |
| M4 | 8.96 | 7.53 | 2.48 |
| M5 | 11.20 | 9.43 | 3.10 |
| M6 | 13.44 | 11.34 | 3.72 |
| M8 | 17.92 | 15.24 | 4.96 |
| M10 | 22.40 | 19.22 | 6.20 |

- The table above is from [Engineers Edge, BS EN ISO 10642](https://engineersedge.com/hardware/bs_en_iso_10642_14583.htm). The source does not list M2 or M2.5.

**ISO 7046-1 cross-recessed countersunk, "dk nom = max" (actual head) and k**

| Size | dk | k |
|---|---|---|
| M2 | 3.8 | 1.2 |
| M2.5 | 4.7 | 1.5 |
| M3 | 5.5 | 1.65 |
| M4 | 8.4 | 2.7 |
| M5 | 9.3 | 2.7 |
| M6 | 11.3 | 3.3 |
| M8 | 15.8 | 4.65 |
| M10 | 18.3 | 5.0 |

- The table above is from [fasten.it, DIN EN ISO 7046-1](https://fasten.it/Norms/Norm/DIN_EN_ISO_7046_1). The page does not give the theoretical sharp diameter or the angle.
- ISO 15065:2005 gives countersink dimensions for screws whose head follows ISO 7721: ISO 2009, 2010, 1482, 1483, 7046-1/-2, 7047, 7050, 7051, 14584, 14586, 14587, 15482 and 15483. It does not cover ISO 10642 socket heads — [IndFast product page](https://indfast.org/product/iso-150652005-countersinks-for-countersunk-head-screws-with-head-configuration-in-accordance-with-iso-7721/)

**Metric 90° countersink diameters used in practice**
- For "ANSI Metric socket flat head" screws, Engineers Bible gives pilot hole (H13) / countersink Ø: M3 3.4/6.94, M4 4.5/9.18, M5 5.5/11.47, M6 6.6/13.71, M8 9.0/18.25, M10 11.0/22.73 — [Engineers Bible](https://engineersbible.com/countersunk-socket-metric/)
- Baetro CNC gives a 90° metric countersink range: M3 6.72–6.94 (depth 1.7), M6 13.44–13.71 (3.4) and M10 22.40–22.73 (5.7). It recommends making the countersink about 0.005–0.010 in (0.13–0.25 mm) larger than the head Ø "so the head sits just below flush" — [Baetro CNC countersink chart](https://baetrocnc.com/resources/countersink-size-chart/)
- Protolabs' sheet-metal chart lists 90° metric countersinks as OD/ID in inches: M2.5 0.212/0.098 (5.4/2.5 mm), M3 0.258/0.134 (6.6/3.4 mm), M4 0.35/0.175 (8.9/4.4 mm), M5 0.43/0.217 (10.9/5.5 mm) and M6 0.506/0.26 (12.9/6.6 mm) — [Protolabs countersink chart](https://www.protolabs.com/services/sheet-metal-fabrication/countersink-chart/). Some of its inch rows look internally inconsistent (1/4 82° OD equals #10; #10 100° OD is smaller than #8).

**US 82° flat heads (ASME B18.6.3)**

| Size | dk max (theoretical sharp) | dk min | k ref |
|---|---|---|---|
| #2 | 0.162 | 0.144 | 0.051 |
| #4 | 0.212 | 0.191 | 0.067 |
| #6 | 0.262 | 0.238 | 0.083 |
| #8 | 0.312 | 0.285 | 0.100 |
| #10 | 0.362 | 0.333 | 0.116 |
| 1/4 | 0.477 | 0.442 | 0.153 |
| 5/16 | 0.597 | 0.556 | 0.191 |
| 3/8 | 0.717 | 0.670 | 0.230 |

- The 82° values above are for cross-recessed countersunk heads, in inches — [GlobalFastener, ASME B18.6.3 (T2-I/T2-IA)](https://www.globalfastener.com/standards/detail_5100.html)
- Baetro's 82° countersink Ø (in) is #2 0.197, #6 0.279, #8 0.322, #10 0.373, 1/4 0.477, 5/16 0.567 and 3/8 0.682 — [Baetro CNC](https://baetrocnc.com/resources/countersink-size-chart/). Some of these values are *smaller* than the B18.6.3 theoretical dk max (e.g. #6 0.279 vs 0.262 is fine, but 5/16 0.567 < 0.597). That suggests mixed sources (socket flat head vs machine screw), so use with caution.
- Protolabs' 82° values (in) are #4 0.25, #6 0.305, #8 0.352 and #10 0.39 — [Protolabs](https://www.protolabs.com/services/sheet-metal-fabrication/countersink-chart/)

**Printing countersinks**
- Elephant's foot shrinks holes at the bed, which can stop a countersunk head seating when the countersink is on the bed face — [Wevolver, elephant's foot](https://www.wevolver.com/article/3d-printing-elephant-foot) (search summary)
- A 90° countersink opening downward has 45° overhang walls. That is printable in PLA (about 60° is "relatively safe", about 70° is the upper limit), so a countersink printed facing the bed needs no support — [printpal / forum summary](https://printpal.io/resources/Fix%203D%20Printed%20holes) (search summary)
- The Bambu-community guide recommends 20–30° chamfers at the tops of vertical holes and 45° lead-in chamfers to prevent tilting and cracking — [Bambu forum](https://forum.bambulab.com/t/how-to-design-screw-holes-for-3d-printing/217352)

### Inferences
- The vocabulary must key countersinks by *head standard*, not only thread size. Use ISO 10642 (2.24×d theoretical) for socket heads and ISO 7046/2009 for slotted/cross heads. Use 90° for metric and 82° for inch, and refuse or warn on any mismatch, e.g. an 82° screw in a 90° seat.
- Flush convention: countersink Ø = theoretical dk + about 0.1–0.25 mm, so the head sits slightly below the surface. For FDM, add the hole compensation too, and remember the conical wall prints as stair-steps with layer height, so the effective seat is slightly smaller.
- If the countersink faces up on the printer, the cone is not an overhang, but the clearance-hole droop and the stair-stepped cone both make the head sit proud. If it faces the bed, elephant's foot and the first-layer squish are the risks.

### Gaps
- I could not confirm the ISO 15065 countersink diameter table (the d1 values for ISO 7046/2009 heads) from a citable non-paywalled source. The theoretical sharp diameters of ISO 7046/2009 heads (often quoted as M3 6.3, M4 9.4, M5 10.4, M6 12.6, M8 17.3, M10 20) are unverified here.
- I found no data-driven source on printed-countersink accuracy, such as measurements of how proud printed countersunk heads sit.

---

## 4. Tapped holes: tap drills (ISO 2306), engagement, and threads in printed parts

### Takeaway
The coarse tap drill is about d − P: M2 1.6, M2.5 2.05, M3 2.5, M4 3.3, M5 4.2, M6 5.0, M8 6.8 and M10 8.5. Engagement is about 1×D in steel and 2×D in aluminium; plastics need more. In FDM, avoid printing ISO threads below about M5–M6. Instead tap a printed or drilled pilot, self-tap, or use inserts.

### Cited Findings
- Optimas' metric coarse tap drills are M2 1.6, M2.5 2.05, M3 2.5, M4 3.3, M5 4.2, M6 5.0, M8 6.75 and M10 8.5 — [Optimas](https://optimas.com/technical-resources/tapping-sizes/). The common shop value for M8 is 6.8 (d − P), which differs slightly.
- ISO 2306:1972 sets tap drill sizes for ISO metric threads at normal engagement length, roughly nominal diameter minus pitch. For M2.5 a 2.05 mm core hole is used — [search summary of Hoffmann/ISO catalogue pages](https://www.hoffmann-group.com/US/en/hus/p/131850-M2%2C5)
- Nord-Lock: the minimum engagement in a tapped hole is about 1× nominal diameter in steel and 2× in aluminium. Softer materials or special alloys need a calculation (Alexander's method or FEA). The design goal is that "the screw breaks before the threads strip" — [Nord-Lock, thread engagement in a tapped hole](https://www.nord-lock.com/insights/bolting-tips/2015/the-experts-thread-engagement-in-a-tapped-hole/)
- Rules of thumb from Project Materials: steel 1D, cast iron 1.5D, aluminium 2D. Others give 2D for soft metals and 1.5D for steel in blind holes — [Project Materials, thread engagement](https://blog.projectmaterials.com/quick-answers/gaskets-bolts/thread-engagement/) (search summary)
- Hubs' rules for printed parts: the minimum wall around a thread should equal the fastener diameter (an M5 needs 5 mm of wall). Avoid FDM-printed threads smaller than M5. Drill pilot holes after printing for accuracy. Run the screw in and out several times to clean printed threads — [Hubs, assembling 3D printed parts with threaded fasteners](https://www.hubs.com/blog/knowledge-base/how-assemble-3d-printed-parts-threaded-fasteners)
- The minimum recommended printed thread is M6. ISO profiles at M3/M4 do not print cleanly in FDM. A radial clearance of 0.10–0.20 mm (0.20–0.40 mm on diameter) is a starting point for printed threads. One guide suggests a coarser 2.0 mm pitch for modelled M6 threads — [JLC3DP design guideline](https://jlc3dp.com/help/article/3D-Printing-Design-Guideline); [Sovol, FDM threads](https://www.sovol3d.com/blogs/news/3d-printing-threads-and-screws-how-to-design-reliable-fdm-fasteners) (search summaries)
- Bambu-community guide for machine screws tapped or forced into printed holes. PLA: M3 2.90 (horizontal) / 2.72 (vertical); M4 3.75 / 3.55. PETG-HF: M3 2.90 / 2.60; M4 3.75 / 3.40. Engagement 4–5 mm for M2–M4. "The screw fits properly when the hole's final diameter is a bit smaller than the pitch diameter" — [Bambu forum](https://forum.bambulab.com/t/how-to-design-screw-holes-for-3d-printing/217352)
- CNC Kitchen pull-out tests (via Embedded Computing's summary) found little difference with M3 between a screw driven directly into the print, a heat-set insert and a Helicoil: all failed at about 120 kg. In torque-out, heat-set inserts were best (about 3 N·m) and direct screws worst — [Embedded Computing, 3D printed fasteners part 1](https://www.embedded-computing.com/home-page/3d-printed-fasteners-part-1-inserts) (search summary)

### Inferences
- In machined aluminium, a tapped-hole primitive should default to depth 2×D of full thread, plus a drill-point allowance below the thread for blind holes. In steel, default to 1–1.5×D.
- In FDM, choose between three strategies: (a) model the hole at about the tap drill size and tap it after printing; (b) model it at about the pitch diameter (M3 about 2.6–2.9) for a screw to form its own threads; (c) use an insert. Modelled ISO threads should be allowed only at M6 and above, and only with radial clearance.

### Gaps
- I found no authoritative published thread-engagement guidance for tapped *printed* PLA/PETG, only community figures (4–5 mm for M2–M4).
- I could not confirm whether ISO 2306 gives 2.05 or 2.1 for M2.5 from the standard itself. Both values circulate.

---

## 5. Heat-set inserts (CNC Kitchen, Ruthex, generic)

### Takeaway
Nominal hole diameters are about: M2 3.2, M2.5 3.6–3.7, M3 4.0, M4 5.3–5.6 and M5 6.4. CNC Kitchen's own tests show printed holes come out about 0.25 mm small, so design about 0.2–0.3 mm larger (M3 → 4.2 in CAD). Make blind holes about 1 mm deeper than the insert. Holes should be straight, not tapered, and normally need no chamfer. Ruthex specifies a minimum wall of about 1.3 (M2), 1.6 (M3), 2.1 (M4) and 2.6 (M5).

### Cited Findings

**Ruthex (standard length)**: D1 knurl OD / D2 / D3 hole Ø / L / minimum wall W

| Size | D1 | D2 | D3 (hole) | L | W min |
|---|---|---|---|---|---|
| M2 | 3.6 | 3.1 | 3.2 | 4.0 | 1.3 |
| M3 | 4.6 | 3.9 | 4.0 | 5.7 | 1.6 |
| M4 | 6.3 | 5.5 | 5.6 | 8.1 | 2.1 |
| M5 | 7.1 | 6.3 | 6.4 | 9.5 | 2.6 |

- The Ruthex table above is from the [3DJake listing of the Ruthex M2–M5 assortment](https://www.3djake.ch/de-CH/ruthex/m2-m3-m4-m5-gewindeeinsatz-sortimentskasten) (search summary of the spec table).
- The Ruthex M3 short insert (M3S) is D1 4.6, D2 3.9, D3 4.0, L 4.0, W 1.6 — [3DJake, Ruthex M3S](https://3djake.com/ruthex/threaded-insert-m3s-100-pieces)

**Generic metric heat-set chart (Albany County Fasteners)**: hole Ø / insert OD / length / minimum boss OD / wall

| Size | Hole Ø | Insert OD | Length | Boss OD min | Wall |
|---|---|---|---|---|---|
| M2 | 3.2 | 3.5 | 3–5 | 5.0 | 0.75 |
| M2.5 | 3.7 | 4.0 | 3.5–6 | 5.5 | 0.75 |
| M3 | 4.0 | 4.6 | 4–6 | 6.5 | 0.95 |
| M4 | 5.3 | 6.0 | 5–8 | 8.5 | 1.25 |
| M5 | 6.4 | 7.1 | 6–10 | 10.0 | 1.45 |
| M6 | 7.6 | 8.4 | 8–12 | 11.5 | 1.55 |
| M8 | 10.2 | 11.1 | 10–16 | 15.0 | 1.95 |

- The generic chart above is from the [Albany County Fasteners heat-set insert specs (PDF)](https://www.albanycountyfasteners.com/media/64/3d/5a/1764619189/heat-set-insert-specs.pdf). The "wall" figure is measured from the insert OD, not the hole: (boss OD − insert OD)/2. Its iron temperatures are PLA 350–400 °F, PETG 425–475 °F and ABS 400–450 °F.

**CNC Kitchen (inserts designed for printing)**
- Blind holes should be slightly deeper than the insert, about 1 mm. Through holes need no extra depth. Holes should be straight, not tapered. "Normally, no chamfer is required at the hole edge". The bore should be just large enough to accept the installation tip without leaving a burr under the insert. Installation temperatures are about 225 °C for PLA, 245 °C for PETG and 265 °C for ABS, i.e. 10–20 °C above print temperature. Horizontal holes have material hanging down and may need orientation-specific sizing — [CNC Kitchen, tips & tricks for heat-set inserts](https://cnckitchen.com/blog/tips-and-tricks-for-heat-set-inserts)
- The M3 package states a 4.0 mm hole, but the best result in testing came from 4.2 mm in CAD. Holes measured about 0.25 mm undersize, and 4.2 mm kept about 90% of the maximum pull-out (about 1400 N) while allowing easy pre-seating. Strength "falls off a cliff" when the hole is too big. Guidance: add 0.2–0.3 mm in CAD for small inserts and size the hole so the insert can just be pre-seated — [CNC Kitchen, "Are our heat-set insert datasheets wrong?"](https://cnckitchen.com/blog/are-our-heat-set-insert-datasheets-wrong)
- A FreeCAD tutorial gives a CNC Kitchen-style M3 example: hole 3.9–4.0 mm, minimum wall 1.6 mm, hole depth at least insert length + 1 mm — [DigiKey Maker.io, FreeCAD part 4: heat-set inserts](https://www.digikey.com/es/maker/tutorials/2025/intro-to-freecad-part-4-how-to-use-heat-set-inserts) (search summary)

### Inferences
- Defaults for the vocabulary: hole Ø = manufacturer nominal + print compensation (about 0.2 mm). Depth = insert length + 1 mm for blind holes. Wall ≥ the Ruthex W, measured from the hole edge. No chamfer. Do not take the hole through from the "wrong" side. The insert family (Ruthex/CNC Kitchen vs generic/McMaster tapered) should be a parameter because M4 differs: 5.3 vs 5.6.

### Gaps
- I did not fetch McMaster or PEM tapered-insert hole sizes, which use a tapered hole with a different convention. CNC Kitchen's own per-size table (M2–M8) sits in an image or poster, so I could not extract it.

---

## 6. Self-tapping (thread-forming) screws into plastic: pilot holes and bosses

### Takeaway
Industrial thread-forming screws for plastic use a pilot of about 0.75–0.85×d depending on the plastic. EJOT DELTA PT uses 0.8×d, with a boss OD of about 2×d and a counterbore of about 1.05×d. For printed parts, the community uses about the screw's root (core) diameter, a little larger for holes printed on their side.

### Cited Findings
- EJOT PT pilot hole dh = 0.7–0.8×d1 depending on material. For DELTA PT in thermoplastics, the optimum is dh = 0.8×d1, rising to 0.88×d1 for highly filled or stronger materials. Counterbore dC = 1.05×d1; boss outer diameter about 2×d1 — [EJOT DELTA PT flyer](https://www.ejot.de/medias/sys_master/Industry_Flyer/Industry_Flyer/h11/hc7/9331662782494/EJOT-DELTA-PT-Flyer-08.23-en.pdf); [EJOT PT flyer](https://www.ejot.de/medias/sys_master/Industry_Flyer/Industry_Flyer/h54/h3c/9331729760286/EJOT-PT-Flyer-08.23-en.pdf) (search summaries; the PDFs returned 403)
- Remform II hole factor × minimum screw diameter: PP, PE, PA, ABS/PC, ASA and ABS 0.75; PVC, SAN, PS, PBT, PET, PC and PPO 0.80; PET/PC/PPO 30% glass fill 0.82; PA6 30% GF and PBT 30% GF 0.85 — [Semblex, REMFORM II](https://www.semblex.com/en/technologies/additional-fasteners/remform-ii/)
- For CELO/Remform-type bosses: relief bore height 0.25–0.5×d, relief bore Ø 1.05–1.1×d. Hole tolerances are +0.08 (holes ≤ Ø3), +0.10 (Ø3–4.5) and +0.12 (> Ø4.5) — [CELO boss design](https://celofasteners.com/en/content/234-boss-design-pushtite-ii) (search summary; the page later returned 404)
- PT screws have a narrow 30° flank, which reduces radial stress on the boss — [EJOT DELTA PT flyer](https://www.ejot.de/medias/sys_master/Industry_Flyer/Industry_Flyer/h11/hc7/9331662782494/EJOT-DELTA-PT-Flyer-08.23-en.pdf) (search summary)
- Bambu-community values for "BT" self-tapping screws. PLA: BT2 2.00 (horizontal) / 1.80 (vertical); BT3 3.00 / 2.55 (needs 3 walls). PETG-HF: BT2 1.95 / 1.60; BT3 2.80 / 2.40. Engagement 4–6 mm — [Bambu forum](https://forum.bambulab.com/t/how-to-design-screw-holes-for-3d-printing/217352)
- Bambu's BT3 product page notes that its test holes were printed perpendicular to the plate. For a hole on the side of a part it recommends one size larger "to prevent interlayer compression cracking" — [Bambu store, BT3 SHCS](https://uk.store.bambulab.com/collections/self-tapping-screws/products/bt3-socket-head-cap-self-tapping-screws-shcs-new) (search summary; the page returned 402)
- Hackaday (Sept 2025) on skipping inserts: put a clearance hole on the upper part and a smaller hole about the screw's core (root) diameter on the lower part. Commenters recommend screws made for plastics (thread-forming, trilobe/Plastite, Würth Plastofast) over sheet-metal screws, and re-engaging the existing thread when reassembling — [Hackaday, "No need for inserts if you're prepared to use self-tappers"](https://hackaday.com/?p=810591)
- Hubs: aim for 75–80% thread engagement when no manufacturer data exists. 30° thread-forming screws reduce bulging and splitting — [Hubs](https://www.hubs.com/blog/knowledge-base/how-assemble-3d-printed-parts-threaded-fasteners)

### Inferences
- Default printed boss: OD 2–2.5×d (EJOT gives 2×d; printed layers are weaker, so lean towards 2.5×d). Pilot 0.8×d for PLA/PETG, which sits between the "PC/PET 0.80" and "ABS 0.75" rows. Add a relief counterbore of 1.05×d × about 0.3d deep at the entry. Make horizontal-axis holes about one step (0.2–0.4 mm) larger.
- For M2.5/M3 thread-forming screws in PLA, that gives pilots of about 2.0 and 2.4 mm, which is consistent with the Bambu BT3 2.4–2.55 (vertical) values.

### Gaps
- EJOT's engagement depth per material (te) could not be extracted because the PDFs were blocked.
- I found no EJOT/Remform data for PLA specifically. Mapping PLA to the PC/PET (0.80) row and PETG to the PET row is an inference.

---

## 7. D-shaft bores (potentiometers, steppers) and printed knobs

### Takeaway
The common pot D-shaft is 6.0 (+0/−0.1) mm with 4.5 mm across the flat (Bourns PTV09 "F" shaft). NEMA 17 steppers typically have a 5 mm shaft with a single flat or a double-D. For printed knobs, add about 0.1–0.15 mm per side for a snug fit, or 0.3–0.4 mm on diameter with a grub screw.

### Cited Findings
- The Bourns PTV09 datasheet drawings show shafts of 6.0 +0.0/−0.1 mm with a 4.5 mm dimension on the flatted ("F") shaft. Threaded-bushing variants use M9×0.75 — [Bourns PTV09 datasheet](https://www.bourns.com/docs/Product-Datasheets/PTV09.pdf) (text extracted from the PDF drawing; the 4.5 is read from the drawing labels next to the 6.0 shaft)
- Alpha 16 mm pots (an Amplified Parts listing) have a 6.35 mm (1/4 in) solid shaft and an M7×0.75 bushing — [Amplified Parts / CE Dist Alpha 16mm](https://www.amplifiedparts.com/node/9608) (search summary). Many pots are therefore 1/4 in, not 6 mm.
- NEMA 17 (17HS19-2004S1): 5 mm shaft with a D cut 15 mm long, 24 mm shaft length, 42×42 mm frame — [Funduino listing](https://funduinoshop.com/en/electronic-modules/electric-motors-and-accessories/elektromotoren/stepper-motors/nema17-stepper-motor-with-lead-17hs19-2004s1) (search summary)
- QIDI's printed-knob guide: start with 0.1–0.15 mm clearance per side (6.0 shaft → 6.2–6.3 bore) for a snug friction fit, or 0.05 mm for a tight press fit. With a grub screw, make the bore 0.3–0.4 mm larger and add a radial M3 set screw. Use 4–5 walls around the shaft hole. Print a 5 mm-tall test ring first — [QIDI, design & print replacement knobs](https://qidi3d.com/blogs/print-lab/design-print-replacement-knobs) (search summary)

### Inferences
- A D-bore primitive should take the shaft Ø and the across-flat dimension, and apply clearance to *both* the round and the flat. Using the same per-side clearance on both (e.g. 0.1–0.15) keeps the flat from binding. Vertical-axis printing (the knob axis along Z) gives the roundest bore.

### Gaps
- I could not fetch a NEMA 17 datasheet giving the across-flat dimension (commonly quoted as 4.5 mm on a 5 mm shaft). It is unverified here.
- I found no source specifically recommending a different clearance on the flat than on the round.

---

## 8. Press fits for printed parts (pins, dowels, bearings)

### Takeaway
There is no standard. Practitioners design the hole about 0.1–0.3 mm *larger* than the pin in CAD, because the print shrinks it to an interference fit. Xometry's engineer uses a 0.13 mm face offset (0.26 mm on diameter) for a tight dowel fit. A bearing-bore study in PETG tested nominal, −0.1 and −0.2 mm. Calibration prints are universally recommended.

### Cited Findings
- Greg Paulsen (Xometry) on a 6 mm dowel in FDM: offset the hole face by 0.13 mm (+0.26 mm Ø) for a tight fit, or 0.18 mm if a small gap is acceptable. Use solid infill so the hole can be drilled or reamed to size — [Xometry Pro forum](https://xometry.pro/en/topic/will-a-6mm-dowel-fit-in-this-hole-2)
- A Kragujevac tribology paper used PETG FDM bearing seats at nominal, −0.1 mm and −0.2 mm to study interference fits — [scidar.kg.ac.rs, Jovanović/Pešić](https://scidar.kg.ac.rs/bitstream/123456789/22638/1/M24-JovanovicPesic-Tribology%20in%20industry.pdf) (search summary; results not extracted)
- OpenSCAD list: if the hole is modelled the same size as the bearing it becomes an interference fit, and polyholes at bearing size can be pressed in with a vise. Clearance fits need at least 0.2 mm, usually about 0.5 mm — [OpenSCAD mailing list](https://lists.openscad.org/empathy/thread/U5XIT6YYMQ53VY5CWK3GOSYZR6T7SINH?page=2) (search summary)
- A secondary blog gives interference values for metal pins into printed holes: light (hand press) 0.1–0.2, medium (mallet) 0.2–0.4, tight (vice) 0.4–0.6. It also says a 10 mm hole may print as 9.7 — [Zbotic, 3D printing tolerances](https://zbotic.in/3d-printing-tolerances-designing-gaps-for-press-fits-threads-and-snap-fits/) (search summary; the fetch failed; low-authority source)
- Hubs: embedded nuts start with a 0.2 mm offset (0.1 per side), more for M12+ — [Hubs](https://www.hubs.com/blog/knowledge-base/how-assemble-3d-printed-parts-threaded-fasteners)

### Inferences
- A "press" fit for FDM should be expressed as *net* interference after printing, with the CAD bore = pin Ø + print compensation − interference. Given about 0.25 mm of print shrinkage, a CAD bore at pin Ø to pin Ø +0.1 gives a light press. The DSL should expose `fit="press" | "snug" | "slide"` and resolve it per process (FDM vs machined, where ISO 286 H7/p6 etc. applies).

### Gaps
- I found no authoritative FDM press-fit table from Prusa/Bambu or CNC Kitchen. The values above are from individuals or blogs, and the PETG paper's conclusions were not extracted.
- Machined-aluminium press-fit tolerance classes (ISO 286 H7/p6, H7/s6) were not researched in this pass.

---

## 9. Panel-mount threaded components: hole Ø and maximum panel thickness

### Takeaway
The panel hole is about the thread major diameter plus 0.1–0.5 mm. Maximum panel thickness is set by bushing length minus nut and washer thickness. Examples: Switchcraft 712A barrel jack, 0.313 in hole, panels up to 0.125 in. M12 receptacles with an M16×1.5 mount: 16.1 mm hole and walls 2.5–4.5 mm depending on mount type. Alpha M7×0.75 pots: 6.5 mm bushing, so about 4 mm of panel at most.

### Cited Findings
- The Switchcraft 712A (2.5 mm DC barrel jack) mounts in a 0.313 in (7.95 mm) hole in panels up to 0.125 in (3.2 mm) thick. Bushings come 0.219 in long, or 0.319 in extended for thicker panels — [Digi-Key 712A](https://digikey.cn/en/products/detail/switchcraft-inc/712A/109407); [Cytech 712A](https://www.cytechsystems.com/de/product/712a) (search summary; the fetched Cytech pages did not show these values)
- The Adam Tech ADC-027-2-M8 panel DC jack uses an M8×0.75 thread — [Digi-Key](https://www.digikey.be/en/products/detail/adam-tech/ADC-027-2-M8/9831409) (search summary)

**Pepperl+Fuchs M12/PG receptacle panel cutout table**: A = width across the anti-rotation flat, B = hole Ø, C = wall thickness range, D = clearance Ø for rear mount, F = wall limit

| Mount thread | A | B | C | D | F |
|---|---|---|---|---|---|
| M8×0.5 | 7.1 +0.1 | 8.2 +0.1 | 2–4 | — | 2–4 |
| M12×1 | 11 +0.1 | 12.2 +0.1 | < 4 | — | < 4.5 |
| M16×1.5 | 13.5 +0.1 | 16.1 | < 4.5 | 17 +0.2 | > 2.5 |
| PG9 | 13.5 +0.1 | 15.3 +0.1 | < 4.5 | 16 | > 2.5 |
| M20×1.5 | 13.5 +0.1 | 20.1 | — | — | < 6 |

- The table above is from [Pepperl+Fuchs datasheet V1-PG13,5-Y124355](https://files.pepperl-fuchs.com/webcat/navi/productInfo/pds/124355_eng.pdf). The column meanings are from the mounting drawing. "F" for M16/PG9 reads "> 2.5 mm", i.e. a minimum wall for tapped-wall mounting.
- Alpha 16 mm pot: M7×0.75 bushing 6.5 mm long, hex nut 1.8 mm thick × 10 mm across flats, washer 7.1 ID / 12 OD / 0.4 thick — [Amplified Parts, Alpha 16mm pot](https://www.amplifiedparts.com/node/9608); [Amplified Parts, M7 nut & washer](https://www.amplifiedparts.com/products/nut-washer-m7x075-potentiometers) (search summaries)
- Eurorack builders mount Alpha 9 mm pots in 7–8 mm holes and 3.5 mm jacks (about 5.9 mm thread) in 6.0–6.5 mm holes — [sdiy.info Eurorack parts](https://sdiy.info/wiki/Eurorack_parts?oldid=3002) (search summary; the page returned 403)
- One precision pot datasheet gives a 10.44 ± 0.07 mm panel hole and a maximum panel of 1.60 mm (0.063 in). This is a 3/8 in-bushing part, not M7, so it shows only how datasheets state the limit — [Bourns 3400S via alldatasheet](https://html.alldatasheet.net/html-pdf/558233/BOURNS/3400S-1-102L/448/2/3400S-1-102L.html) (search summary)

### Inferences
- Panel-hole rule: Ø = thread major + about 0.2 mm (P+F gives M8 → 8.2, M12 → 12.2, M16 → 16.1; Switchcraft 7.95 for a 5/16-class thread). Optionally add the anti-rotation flat or "D" (P+F's width A).
- Maximum panel ≈ bushing length − nut thickness − washer thickness − about 1 thread of margin. For the Alpha M7 pot that is 6.5 − 1.8 − 0.4 ≈ 4.3 mm, about 3.5–4 mm practical. This is inferred, not datasheet-stated. For FDM panels, add the hole compensation, and note that a 2–3 mm printed panel is near the limit for 712A-type jacks (3.2 mm max).

### Gaps
- I did not find an official Switchcraft drawing (the PDF failed) confirming the 712A thread designation. Many references call it 5/16-32? or 1/4-32 (the question's example). Unverified.
- I found no Alpha/Alps datasheet stating the recommended panel hole and maximum panel thickness for 7 mm (M7×0.75) pot bushings; the values above are inferred.
- I found no maker or datasheet source for M8×0.5 *barrel* jacks specifically (most M8×0.5 parts are M8 circular sensor connectors).
