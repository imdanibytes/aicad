# Design-for-machining (DFM) rules for 3-axis CNC milled parts (aluminium, plastics, wood/MDF) as lintable checks

Scope note: builds on "Router drive parts and tool tip.md" (forces, stiffness) and "Frame strength for printed machines.md"; neither covers DFM, so nothing here repeats them. Where a value comes only from a search-result summary (page not fetched in full), it is marked "(search summary)". Forum and vendor-blog values are marked "(anecdotal)".

## Published DFM guides with numbers (Protolabs, Xometry, Fictiv, Hubs/Protolabs Network, Machinery's Handbook) and how they differ

### Takeaway
The online shops converge on a small rule set: internal vertical corner radius >= cavity depth/3 and slightly larger than the cutter radius; cavity depth <= 4x width (2-3x tool diameter ideal); walls >= 0.8 mm metal / 1.5 mm plastic (0.5 / 1.0 mm feasible); hole depth 4x D recommended, 10x typical, 40x feasible; thread length 1.5-3x D with 0.5x D unthreaded relief at the bottom of blind holes; default tolerance +/-0.13 mm (+/-0.005 in). Protolabs (own automated factory) is the strictest: 2 in (50.8 mm) maximum milling depth per side, 0.25 x 0.25 in minimum feature, M2-M12 threads only.

### Cited Findings

Internal corners and pockets
- Minimum internal vertical corner radius equals the cutter radius; rule of thumb: corner radius at least one third of the cavity depth; keep cavity depth to 2-3x cutter diameter — [Hubs: sharp corners](https://hubs.com/knowledge-base/sharp-corners-in-cnc-machining)
- Vertical corner radius "1/3 times cavity depth (or larger)"; floor radius recommended "0.5 mm, 1 mm or no radius" (any feasible); recommended cavity depth "4 times cavity width"; deep-cavity milling feasible up to about 30:1 depth to tool diameter (max 35 cm with a 1 in tool) — [Hubs CNC design guide](https://hubs.com/knowledge-base/how-design-parts-cnc-machining)
- Make the corner radius "slightly larger than the cutter radius"; worked example: 12 mm deep cavity -> 8 mm tool -> 5 mm corner radius (i.e. 1.25x tool radius); a 12 mm end mill can cut cavities up to ~25 mm deep; cavity depth "no more than four times the feature length"; keep small features below 4:1 height-to-width — [Hubs: 13 cost tips](https://www.hubs.com/knowledge-base/reducing-cnc-machining-costs-13-design-tips/)
- EDM can make internal corners down to R0.02 mm, at much higher cost — [Hubs: sharp corners](https://hubs.com/knowledge-base/sharp-corners-in-cnc-machining)
- Smallest end mill Protolabs uses in steel: 0.031 in (0.8 mm) diameter, giving 0.016 in (0.4 mm) corner radius; relief recommendation 0.25 in (6.35 mm) per corner; achievable depth with relief ~1.25 in (32 mm) in steel — [Protolabs: reduce CNC costs](https://www.protolabs.com/resources/design-tips/how-to-reduce-cnc-machining-costs/)
- Keep corner L:D at 3:1 or less and use the same internal radius throughout to avoid tool changes — Protolabs/Xometry cost-reduction guidance (search summary) — [Protolabs: reduce CNC costs](https://www.protolabs.com/resources/design-tips/how-to-reduce-cnc-machining-costs/); [Xometry: CNC cost reduction](https://www.xometry.com/resources/machining/cnc-machining-cost-reduction/)
- "Internal corner radius at least one-third of pocket depth, recommended minimum R0.5 mm; e.g. a 12 mm deep pocket needs at least R4" (search summary; aggregator, not a shop) — [Clarwe CNC feature rules](https://www.clarwe.com/articles/cnc-feature-design-rules-guide)

Dog-bone / T-bone relief (metal and sheet joinery)
- Minimum-material dog-bone puts the relief circle's centre at distance sqrt(R^2/2) (= R/sqrt2) from the sharp corner along the bisector; a T-bone extends clearance along one wall only, by the cutter radius — [Hubs: sharp corners](https://hubs.com/knowledge-base/sharp-corners-in-cnc-machining)

Walls, small features
- Thin walls: metals recommended 0.8 mm, feasible 0.5 mm; plastics recommended 1.5 mm, feasible 1.0 mm — [Hubs CNC design guide](https://hubs.com/knowledge-base/how-design-parts-cnc-machining)
- Fictiv: walls greater than 0.5 mm for metals and 1.0 mm for plastics (search summary) — [Fictiv](https://www.fictiv.com/?p=20227)
- Protolabs: minimum feature 0.25 x 0.25 in (6.35 x 6.35 mm); minimum thickness 0.040 in (1.02 mm) nominal, features thinner than 0.020 in (0.51 mm) flagged — [Protolabs milling guidelines](https://www.protolabs.com/services/cnc-machining/cnc-milling/design-guidelines/); [Protolabs: reduce CNC costs](https://www.protolabs.com/resources/design-tips/how-to-reduce-cnc-machining-costs/)
- Minimum hole diameter recommended 2.5 mm; 0.05 mm feasible by micro-machining — [Hubs CNC design guide](https://hubs.com/knowledge-base/how-design-parts-cnc-machining)

Holes and threads
- Hole depth: recommended 4x nominal diameter, typical 10x, feasible 40x; use standard drill sizes, feasible from 1 mm — [Hubs CNC design guide](https://hubs.com/knowledge-base/how-design-parts-cnc-machining)
- Standard drill sizing: 0.1 mm steps up to 10 mm, 0.5 mm steps above — [Hubs: 13 cost tips](https://www.hubs.com/knowledge-base/reducing-cnc-machining-costs-13-design-tips/)
- Threads: minimum M1, recommended M6 or larger; length minimum 1.5x nominal diameter, recommended 3x — [Hubs CNC design guide](https://hubs.com/knowledge-base/how-design-parts-cnc-machining)
- Thread length at most 3x hole diameter; leave unthreaded length at the bottom of blind holes of at least half the hole diameter; engagement beyond 1.5x D adds little strength — [Hubs: 13 cost tips](https://www.hubs.com/knowledge-base/reducing-cnc-machining-costs-13-design-tips/)
- Protolabs threads: UNC/UNF #2 to 1/2 in, metric M2 to M12 — [Protolabs milling guidelines](https://www.protolabs.com/services/cnc-machining/cnc-milling/design-guidelines/)
- Engagement into aluminium: minimum 2.0x D for bolts into tapped aluminium vs 1.0x D into steel of equal strength; IFI chart gives 1.3-1.6 d for 8.8 bolts into light alloys (search summary) — [Project Materials: thread engagement](https://blog.projectmaterials.com/quick-answers/gaskets-bolts/thread-engagement/); Bossard offers a VDI 2230:2014 based engagement calculator — [Bossard calculator](https://bossard.com/en/assembly-technology-expert/technical-information-and-tools/online-calculators-and-converters/thread-engagement-length-calculator)
- Rule of thumb for blind holes: 2D thread depth in aluminium, 1.5D in steel; tap drill charts assume 75% thread, and 50-55% is used in blind holes/tough materials to reduce tap breakage (search summary, vendor blog) — [Proven Productivity: blind holes](https://provenproductivity.com/what-you-need-to-know-about-thread-engagement-in-blind-holes)
- Tapped end bores in extrusions already in aicad: Ø4.2 for M5, Ø6.8 for M8 — [Misumi HFS5 page](https://download.lulzbot.com/TAZ/1.0/hardware/mechanical/spec_sheets/p2239.pdf) (cited in the existing router report)

Text, undercuts, size limits, depth limits
- Engraved text: Hubs recommends font size 20 or larger, 5 mm engraved — [Hubs CNC design guide](https://hubs.com/knowledge-base/how-design-parts-cnc-machining). Protolabs: soft materials min stroke width 0.018 in (0.457 mm), hard metals 0.033 in (0.838 mm), depth 0.0118 in (0.3 mm) — [Protolabs milling guidelines](https://www.protolabs.com/services/cnc-machining/cnc-milling/design-guidelines/); text min feature 0.035 in (0.90 mm) metals, 0.020 in (0.51 mm) plastics — [Protolabs: reduce CNC costs](https://www.protolabs.com/resources/design-tips/how-to-reduce-cnc-machining-costs/) (the two Protolabs pages differ slightly)
- Undercuts: T-slot cutter widths 3-40 mm, dovetail angles 45 and 60 deg; clearance at least 4x the undercut depth — [Hubs CNC design guide](https://hubs.com/knowledge-base/how-design-parts-cnc-machining)
- Protolabs 3-axis maximum part: aluminium 22 x 14 x 3.75 in; plastics 22 x 14 x 0.75 in; maximum milling depth 2 in (50.8 mm) from either side — [Protolabs milling guidelines](https://www.protolabs.com/services/cnc-machining/cnc-milling/design-guidelines/)

Tolerances
- Hubs: typical +/-0.1 mm, feasible +/-0.02 mm — [Hubs CNC design guide](https://hubs.com/knowledge-base/how-design-parts-cnc-machining)
- Protolabs: +/-0.005 in (0.13 mm) — [Protolabs milling guidelines](https://www.protolabs.com/services/cnc-machining/cnc-milling/design-guidelines/)
- Xometry: metals +/-0.005 in (0.127 mm) per ISO 2768 unless specified; plastics and composites +/-0.010 in; sub +/-0.001 in on drawing (search summary) — [Xometry CNC service](https://www.xometry.com/capabilities/cnc-machining-service/)
- Protolabs Network: down to +/-0.001 in (search summary) — [Business Wire 2023](https://www.businesswire.com/news/home/20230330005093/en/Protolabs-Unveils-Advanced-Capabilities-and-Volume-Pricing-through-Digital-Network-of-Global-Manufacturers)

Edge breaks
- ISO 13715 is the standard for indicating edges of undefined shape (burr/undercut/sharp edge) on drawings — [ISO 13715:2017 (iTeh preview)](https://iteh.es/catalog/standards/iso/ab714607-7f29-4bfa-95b7-638f370707d0/iso-13715-2017)
- Typical "break all sharp edges 0.2-0.5" callout; common default deburr 0.5 mm x 45 deg (search summary, vendor knowledge base) — [Werk24: edges](https://werk24.io/knowledge-base/edges)

Cost drivers
- Machining time is usually the largest cost driver, above material, setup and finishing (search summary) — [Xometry: CNC cost reduction](https://www.xometry.com/resources/machining/cnc-machining-cost-reduction/)
- Blank allowance: stock at least 3 mm larger than the finished part in every dimension (27 mm cube fits 30 mm stock, 30 mm cube needs 35 mm); 6 x 6 x 1 in blank prices: 6061 $25, ABS $17, POM $27, nylon 6 $30, 7075 $80, 304 $90, 303 $150, C360 brass $148, PEEK $300; 1 -> 5 units roughly halves unit price; >1000 parts 5-10x cheaper per unit — [Hubs: 13 cost tips](https://www.hubs.com/knowledge-base/reducing-cnc-machining-costs-13-design-tips/)
- Reduce removal by starting from plate, bar, tube or extrusion close to net shape (search summary) — [Xometry: CNC cost reduction](https://www.xometry.com/resources/machining/cnc-machining-cost-reduction/)

### Inferences
- Differences are in strictness, not in kind: Hubs/Protolabs Network (a broker of job shops) gives "recommended vs feasible" pairs; Protolabs (one automated factory) gives hard limits (2 in depth, 0.25 in min feature, M2-M12). A lint should carry two thresholds per rule: warn below "recommended", error below "feasible".
- Corner-radius rule combined: r_corner >= max(depth/3, 1.25 x r_tool), where r_tool is the largest tool whose 3-4x D reach covers the depth (Hubs example 5 mm radius on an 8 mm tool, 12 mm deep). Same radius everywhere on a part is a soft (cost) rule.
- Proposed numeric lint set for aicad `cnc` parts (aluminium unless noted):
  - internal vertical corner radius: error if 0 (unless dog-bone/T-bone relief present); warn if < depth/3 or < 0.5 mm
  - pocket/slot depth: warn > 4x width (or > 3x the tool that fits the corner radius); error > 2 in for a Protolabs-style send-out
  - wall/rib: warn < 0.8 mm metal / 1.5 mm plastic; error < 0.5 / 1.0 mm
  - hole depth: warn > 4x D, error > 10x D (40x feasible only with gun drilling); flag non-standard diameters (not on the 0.1 mm grid below 10 mm)
  - thread: warn < M6 (hobby tapping risk), error < M2; length 1.5-3x D (2x D in aluminium for full strength); blind hole drilled depth >= thread length + 0.5x D
  - minimum feature: warn < 2.5 mm hole, < 6.35 mm pocket/feature width for automated send-out
  - small feature aspect: warn height/width > 4
  - edges: default break 0.2-0.5 mm, not modelled
- The hobby router itself (when making its own parts) should use the "recommended" column only, because its stiffness is 1-2 orders below a VMC (existing report: 0.03-2.5 N/um).

### Gaps
- Machinery's Handbook values (tap drill formulas, thread engagement tables) were not retrieved first-hand; only secondary references to it. The common metric tap drill rule (drill ~= D - P, e.g. M5 -> 4.2, M6 -> 5.0, M8 -> 6.8) matches the Misumi bores above but was not sourced to ISO 2306 or the Handbook here.
- Xometry's and Fictiv's own design-guide pages returned 404/were not fetched; their numbers above are search summaries.
- No source gave a quantitative factor for the "1.25-1.3x tool radius" corner rule beyond the Hubs worked example.

## CNC router rules for sheet goods (MDF, plywood): dog-bones, tabs, slot width, kerf, nesting

### Takeaway
For routed sheet the governing number is the bit diameter (commonly 1/8 in or 1/4 in / 3-6 mm): it sets minimum hole/slot width, inside corner radius (bit radius) and the kerf in nesting. Square tab-in-slot joints need dog-bones; slots must be cut to the measured, not nominal, sheet thickness plus a clearance of roughly 0.2-0.4 mm per side (forum data). Holding tabs are about 4.8 mm wide and half the sheet thick.

### Cited Findings
- SendCutSend routed materials (ACM, plastics, MDF, plywood): minimum hole/cutout 0.125 in (bit diameter); minimum inside radius 0.063 in (radius of the 0.125 in bit); dog-bones required for square mating corners; fixturing tabs ~0.1875 in wide, depth half material thickness, need at least 0.400 in between nodes on the part edge; part size 1 x 2 in minimum, 44 x 30 in maximum (44 x 23 in Delrin); keep material removal under 50% for integrity — [SendCutSend wood/plastic guidelines](https://sendcutsend.com/?p=5888)
- Kerf, tolerances and bridge widths are not stated by SendCutSend — [SendCutSend wood/plastic guidelines](https://sendcutsend.com/?p=5888)
- Dog-bone geometry: relief circle of tool diameter at each inside corner; optimal centre offset R/sqrt2 from the corner; T-bone variant along one wall — [Hubs: sharp corners](https://hubs.com/knowledge-base/sharp-corners-in-cnc-machining)
- Slot clearance for tab-and-slot: about 0.008 in per side (0.016 in total) or ~1/64 in per side; test combs with slot offsets -0.10 to +0.10 in in 0.02 in steps (anecdotal, forum) — [Maslow forum: margins for tab & slot](https://forums.maslowcnc.com/t/margins-for-tab-slot-construction/21544)
- Nominal 3/4 in plywood is typically 23/32 in (18.3 mm); some retail birch measures 0.703 in; thickness varies sheet to sheet so measure with calipers (vendor/trade summaries) — [WOODWEB: plywood thicknesses and dado widths](https://www.woodweb.com/knowledge_base/Plywood_Thicknesses_and_Dado_Widths.html); [Inch Calculator: actual plywood thickness](https://www.inchcalculator.com/actual-plywood-thickness-size/)
- Undersized "plywood" dado bits are ground to 23/32 in and 15/32 in to match actual sheet — [Precision Bits: undersized plywood bit](https://www.precisionbits.com/undersized-plywood-straight-dado-router-bit-23-32-dia.-x-1-length-1-4-shank-yonico-14924q.html)

### Inferences
- Lints for `router`/sheet parts: (1) every concave vertical corner where a mating part enters must have a dog-bone or T-bone of diameter >= tool diameter; (2) slot width >= measured thickness + 2 x clearance (default 0.2 mm per side, parameter); (3) slots/holes >= tool diameter (default 1/8 in or 3 mm); (4) nest spacing >= tool diameter + margin; (5) tabs default 4.8 mm wide x t/2, spaced along edges, part edge segments >= ~10 mm to hold a tab.
- Sheet thickness must be a measured parameter, not nominal: 18 mm metric birch ply and 23/32 in US ply differ from "3/4 in" by 0.7-1.3 mm, which is larger than any fit clearance.

### Gaps
- ShopBot and Shapeoko/Carbide 3D sheet-goods guides were not fetched; no manufacturer-published kerf or clearance values found. Clearance figures are forum-only.
- MDF thickness tolerance (e.g. EN 622-5 / ANSI A208.2) not found.
- No source for minimum bridge width between cutouts in MDF/plywood.

## Which rules CAD DFM checkers implement (DFMXpress, Fusion, NX, aPriori, DFMPro) and how they detect features

### Takeaway
Commercial checkers implement the same ~10 rules (hole depth/diameter, flat-bottom holes, holes intersecting cavities, partial holes, entry/exit surfaces, standard drill sizes, deep pockets/slots via tool L:D, inaccessible features, sharp internal corners, outside-edge fillets, thin walls, undercuts). Detection is either B-rep feature recognition (face-adjacency graphs, volume decomposition into removal volumes) or direction-based accessibility via ray casting (aPriori defaults to 1,000,000 rays). Fusion's built-in "Design Advice" is for injection moulding, not machining.

### Cited Findings
- SolidWorks DFMXpress rule set: Drill (hole diameters, flat-bottom holes, hole entry/exit surfaces, holes intersecting cavities, partial holes, linear/angular tolerances, standard drill size); Mill (deep pockets and slots, inaccessible features, sharp internal corners, fillets on outside edges); Turn (minimum corner radii, bore relief); Sheet metal (hole diameter to thickness, hole to edge distance, hole spacing, bend radius >= thickness); Injection moulding (min/max wall) — [SolidWorks blog: using DFMXpress](http://blogs.solidworks.com/products/solidworks/solidworks-tech-tip-using-dfmxpress)
- DFMXpress deep pockets/slots: design so end mill length-to-diameter is no greater than 3:1, configured as "Mill Tool Depth to Diameter Ratio"; sharp internal corners need EDM; for a three-edge inside corner, one edge must carry the end-mill radius (search summary) — [SolidWorks help: deep pockets and slots](https://help.solidworks.com/2019/English/SolidWorks/dfmxpress/c_rules_mill_deep_pockets_slots.htm); [SolidWorks help: sharp internal corners](https://help.solidworks.com/2016/english/SolidWorks/dfmxpress/c_rules_mill_sharp_internal_corners.htm)
- Fusion "Design Advice" (Plastic > Inspect) analyses a body against injection-moulding best practice — [Autodesk Fusion help: Design Advice](https://help.autodesk.com/cloudhelp/ENU/Fusion-Model/files/SLD-USE-DESIGN-ADVICE.htm)
- Siemens NX DFM Advisor milling checkers: inconsistent bottom radius, deep and narrow slots, inconvenient tool access, non-uniform draft; assembly checkers: hole alignment, fastener access, interference, insufficient fastener engagement (search summary) — [Siemens NX blog: DFM Advisor](https://blogs.sw.siemens.com/nx-design/nx-tips-tricks-dfm-advisor/)
- Geometric DFMPro machining module covers drilling, prismatic milling and turning; flags deep holes, narrow slots, pockets with bottom chamfers, flat-bottomed holes; recognises features automatically; rule parameters user-editable; no default numbers published in the article — [Digital Engineering: DFMPro](https://www.digitalengineering247.com/article/geometric-dfmpro)
- aPriori uses ray tracing for accessibility/obstruction; maximum rays configurable, default 1,000,000; more rays detect smaller obstructions at higher compute cost — [aPriori docs: site variables](https://docs.apriori.com/en/Pro/2025_R1/app/dfg/Example%20Site%20Variables.htm); its output includes number of setups, cycle time, tolerances and machine requirements (search summary) — [aPriori DFM+](https://www.apriori.com/dfm-plus)
- A patent describes accessibility by two ray-casting passes, one for the tool bit and one for the tool head (search summary) — [USPTO 11734471: topology optimisation for subtractive manufacturing](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11734471)
- Regli, Gupta and Nau (1994): recognise holes, pockets and edge features (chamfers/rounds) as Material Removal Shape Element Volumes (MRSEVs) from the solid; generate alternative interpretations; check approach-direction accessibility per feature; worst-case complexity quadratic in solid-modelling operations and recognised features — [Regli, Gupta & Nau 1994](https://www.cs.umd.edu/~nau/papers/regli1994feature.pdf)
- Learning-based recognition: B-rep as a face-adjacency graph, node (face) classification into machining-feature classes; MFCAD 15,488 planar models with 16 feature types; MFCAD++ 59,655 models with 3-10 features incl. non-planar faces; BRepGAT 99.1% accuracy on MFCAD18++ — [Geometric deep learning for CAD survey](https://arxiv.org/pdf/2402.17695); [BRepGAT, JCDE 2023](https://www.citedrive.com/en/discovery/brepgat-graph-neural-network-to-segment-machining-feature-faces-in-a-b-rep-model)

### Inferences
- For aicad, rule-based geometry checks on the B-rep are enough; no ML needed. Brief algorithms:
  - Sharp internal corner: concave edge (dihedral > 180 deg measured inside material) between two faces both parallel to the tool axis -> requires a cylindrical fillet face of radius >= r_min; detect via edge convexity in OCCT (BRepLProp / face normals at the edge midpoint).
  - Pocket depth/width: for each planar floor face with normal = +tool axis, depth = distance to the stock top along the axis; width = smallest inscribed circle / smallest opposing wall distance of the floor's boundary (medial axis or offset test: the floor profile survives an inward offset of r_tool).
  - Hole ratios: cylindrical faces with axis parallel to a setup direction; depth from the cylinder's extent; flat vs conical bottom from the adjoining face.
  - Accessibility (3-axis): for each setup direction d in {+-X,+-Y,+-Z} (or the declared setups), a face is reachable if rays from sample points along +d (tool bit cylinder, then holder/spindle envelope) escape the part; an undercut is a face reachable from no setup direction. Number of setups = minimum set cover of faces by directions.
  - Thin wall: distance between opposite parallel faces with opposing normals (or OCCT BRepExtrema distance between faces) below threshold.
- aicad's existing beam slicing and contacts already give face/edge topology; these checks are cheap to add on top, and a minimum-set-cover of directions gives "setups" directly, which ties to the R2 "flat datum" requirement.

### Gaps
- DFMXpress default parameter values beyond the 3:1 tool L:D were not retrievable (help pages render as navigation only).
- Fusion has no published machining DFM checker found; its CAM simulation (gouge/collision) is a different tool. Not verified whether newer Fusion releases add one.
- No published detail on how NX DFM Advisor or DFMPro recognise features (proprietary).

## Standard aluminium plate and bar stock sizes (metric, inch) and send-out machining limits

### Takeaway
Use cast precision plate (EN AW-5083 "cast tooling plate", e.g. Gleich G.AL C250; US MIC-6) for flat datum plates: both faces milled, +/-0.10 mm (EU) / +/-0.005 in (US) thickness. Rolled 6061/6082-T651 plate is cheaper and stronger but rolled-skin, with EN 485-3 / ANSI H35.2 thickness and flatness tolerances that are much wider. Metric precision plate comes in 5, 6, 8, 10, 12, 15, 16, 18, 20, 25, 30 mm and up; inch tooling plate in 1/4, 5/16, 3/8, 1/2, 5/8, 3/4, 1 in and up.

### Cited Findings
- Gleich G.AL C250 (EN AW-5083 cast, both faces precision milled, Ra 0.4 um): thicknesses 5, 6, 8, 10, 12, 15, 16, 18, 20, 25, 30, 35, 40, 50, 60, 70, 80 mm; thickness tolerance +/-0.10 mm; flatness <= 0.80 mm at 5 mm, <= 0.40 mm at 6-12.7 mm, <= 0.13 mm above 12.7 mm (search summary of Gleich pages; the length basis of the flatness value was not stated) — [Gleich G.AL C250](https://gleich.de/en/products/g-al-c250/); [Gleich C250 precision milled plate US PDF](https://gleich.de/wp-content/uploads/2021/07/us_g.al_c250_precision_milled_plate_2019.pdf)
- Gleich EN AW-6082-T651 rolled plate: standard thicknesses 20, 25, 30, 40, 60, 80 mm; format 1520 x 3020 mm; rolled skin; tolerances per EN 485-3; Rp0.2 240-260 MPa, Rm 295-310 MPa, E 70 GPa, density 2.70 g/cm3 — [Gleich EN AW-6082 datasheet](https://gleich.de/wp-content/uploads/2021/03/en_en_aw_6082.pdf)
- EN AW-6082-T651 thickness-tolerance tables (EN 485-3) list 8, 10, 12, 15, 20, 25, 30 mm sizes (search summary); a 20 mm rolled plate's thickness tolerance is quoted as about +/-0.03 in (search summary, unverified) — [Righton Blackburns 6082 datasheet](https://www.rightonblackburns.co.uk/datasheets/render/Righton-Blackburns-Ltd_Aluminium-Alloy-6082-T6-T651-Sheet-Plate_148)
- 6061-T651 metric plate (10, 15, 20, 25 mm etc.) is stocked by McMaster-Carr to ASTM B209 (search summary) — [McMaster metric aluminium sheets](https://www.mcmaster.com/products/metric-aluminum-sheets)
- MIC-6 cast tool and jig plate: thickness tolerance +/-0.005 in; flatness 0.015 in for 1/4 in plate; standard thicknesses 1/4, 5/16, 3/8, 1/2, 5/8, 3/4, 1, 1-1/4, 1-1/2, 1-3/4, 2, 2-1/2 in; stress-free; 32 uin or better finish both sides (search summary) — [Speedy Metals: cast aluminium tool & jig plate](https://speedymetals.com/information/material8.html)
- ANSI H35.2 Section 7 tabulates sheet/plate thickness tolerances (not retrieved) — [ANSI blog: H35.2-2024](https://blog.ansi.org/ansi/ansi-h35-2-2024-aluminum-dimensional-tolerances/?amp=1)
- Send-out limits (Protolabs 3-axis): aluminium 22 x 14 x 3.75 in envelope, 2 in maximum depth per side; 5-axis aluminium 10 x 7 x 3.75 in — [Protolabs milling guidelines](https://www.protolabs.com/services/cnc-machining/cnc-milling/design-guidelines/)
- Stock allowance at least 3 mm per dimension over the finished part — [Hubs: 13 cost tips](https://www.hubs.com/knowledge-base/reducing-cnc-machining-costs-13-design-tips/)

Hobby vs professional accuracy
- Pro defaults: +/-0.1 to +/-0.13 mm general, +/-0.02 mm feasible (Hubs), +/-0.001 in on drawing (Xometry, Protolabs Network) — see sources in the first section.
- Shapeoko (belt/NEMA 23 hobby router): accuracy "about 0.005 in" (vendor listing, search summary); tuned users report ~0.002 in / 0.05 mm (anecdotal, forum) — [SparkFun Shapeoko listing](https://www.sparkfun.com/shapeoko-standard-z-plus-no-router-69mm.html); [Carbide 3D forum: realistic repeatability](https://community.carbide3d.com/t/realistic-repeatability-expectations/29162)

### Inferences
- Europe stocks 6082-T651 rather than 6061 for rolled plate; a `stock()` catalogue should accept both (similar E, 6082 slightly stronger) and add cast 5083 precision plate as the "flat datum" choice. Default plate thickness grid: metric {5, 6, 8, 10, 12, 15, 20, 25, 30} mm; inch {1/4, 5/16, 3/8, 1/2, 5/8, 3/4, 1} in. A lint should flag a `cnc` plate whose thickness is off-grid (implies facing from thicker stock = cost).
- For rail mounting (existing report: MGN rail parallelism/height allowances of tens of um), even cast plate's 0.13 mm flatness is not enough without a skim pass over the rail lands; the lint should require a declared machined datum face, consistent with the earlier `rail_mount_ok` proposal.
- A hobby router's nominal +/-0.13 mm equals the pro shops' default tolerance on paper, but only on a tuned machine; the design should not rely on fits tighter than +/-0.1 mm for self-made parts.

### Gaps
- ASTM B209 / ANSI H35.2 and EN 485-3 thickness and flatness tables not retrieved (paywalled).
- No first-hand 6061 inch rolled-plate thickness list (only MIC-6 cast list); 6061 bar (flat bar) standard sizes not researched.
- Gleich C250 flatness basis (per metre or whole plate) not confirmed; values are search summaries.
- Tool reach and stickout: Harvey Tool sells reached end mills in 3x, 5x, 6x, 7x, 8x, 12x, 20x diameter reach (search summary of listings — [Dixie Tool: Harvey Tool reached end mill](https://www.dixie-tool.com/3-fl-0-3750-3-8-cutter-dia-x-0-5700-loc-x-3-0000-3-reach-34724/)), but no manufacturer source was found that gives a design limit on stickout/diameter beyond DFMXpress's 3:1 and Hubs' 4x width; the cubic dependence of deflection on stickout is covered in the existing router report.
