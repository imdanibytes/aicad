# How CAD harness tools and practitioners compute cable cut lengths (for aicad W1 cables)

## 1. How do CAD harness/routing tools compute a wire's cut length?

### Takeaway
Every mainstream tool uses the same shape of formula: the geometric length of the routed centreline (straight segments plus corner arcs or a spline), times (1 + a slack percentage), plus fixed per-end allowances held on the connector, pin or connection point, then rounded up to an increment. The tools differ only in where each term is stored: per route, per segment, per pin, or global.

### Cited Findings
- **SolidWorks Routing (electrical).** It reports this as its formula: "(Spline Length x Slack Percentage) + Additional Internal Wire = Electrical Route Length". Spline Length is the length of the route's 3D-sketch spline. Slack Percentage is set in Route Properties and defaults to 0. "Additional Internal Wire Length" is a property of each Connection Point, added "to allow the wire stripping". In the worked example, 80 mm × 1.05 + 10 + 10 = 104 mm, and the BOM shows the 104 mm, not the 80 mm — [Solid Solutions](https://www.solidsolutions.co.uk/how-to-calculate-wire-lengths-in-solidworks-electrical-routing/)
- **SolidWorks.** Slack percentage can be set per route assembly in Route Properties — [SolidWorks Help, Route Properties](https://help.solidworks.com/2025/English/SolidWorks/sldpiping/HIDD_DVE_ROUTE_PROPERTY.htm) (from the search snippet; the page body did not render on fetch)
- **Autodesk Inventor Cable & Harness** (the closest documented Autodesk product; I found no Fusion 360 harness docs). "Global Slack" adds extra length as "a percentage of the existing wire length in a range of 0 to 100". "Adjusted Length Round Up" sets the rounding increment and resets to none when the units change. "Apply Round-Up to Segments" is "the only way to get the segment lengths rounded" — [Autodesk Inventor Help, Harness Settings](https://help.autodesk.com/cloudhelp/2025/ENU/Inventor-Help/files/GUID-EA41610E-ACFF-4F8B-9A05-339CA9CAEB1A.htm)
- **Inventor.** "Embedded length" adjusts the calculated wire length where the wire meets parts, splices and pins. A pin's embedded length overrides a part or splice value, and splices accept negative values. A service loop is a custom property on a harness segment. In the help's example, adjusted lengths range from 14.44 to 16.0 depending on the round-up setting — [Autodesk Inventor Help, Control length in a harness assembly](https://help.autodesk.com/cloudhelp/2025/ENU/Inventor-Help/files/GUID-1F046558-1423-4E83-A58B-0670B62D273F.htm)
- **Solid Edge Harness (Siemens).** Per-element slack defaults to "5 percent of the true length of the wire, cable, or bundle" — [Solid Edge Help via soliddna mirror](https://soliddna.com/SEHelp/ST5/EN/w_z/wireprod1d.htm) (from the search snippet; not fetched in full)
- **Siemens Capital Harness Designer.** A single wire's length depends on "Add-On Per Junction", "Percentage Add-On" and "Round Value / Round Method". Siemens points to manuals MG610642 and MG577287 for the order in which parameters apply — [Siemens Support KB000130325](https://support.sw.siemens.com/en-US/okba/KB000130325_EN_US/Example-of-Single-Wire-Length-Calculation-in-Capital-Harness-Designer/index.html) (from the search snippet; the page body needs a login)
- **Zuken E3.series / E3.formboard.** It calculates wire lengths and bundle diameters automatically, using a packing algorithm for each segment's outside diameter. It "automatically includes routing distances inside connectors based on known housing geometries", and crimping slack or service loops "can also be set at the pin level" — [Zuken blog](https://www.zuken.com/de/blog/what-can-go-wrong-with-wire-lengths-diameters-and-offsets/); [E3.formboard datasheet](https://digital.zuken.com/rs/707-ZQM-176/images/DS-E3-formboard-EN.pdf)
- **Zuken Harness Builder 2025.** A new option adds the length to the front of the connector — [engineering.com](https://www.engineering.com/?p=131822)
- **WireViz.** Length is entered by hand, not computed: `length: <int/float>[ <unit>]`, defaulting to metres. Units are "not converted during BOM generation", so different units give separate BOM rows. The BOM is written as `.bom.tsv`. No rounding or tolerance features are documented — [WireViz syntax.md](https://github.com/wireviz/WireViz/blob/master/docs/syntax.md); [PyPI](https://pypi.org/project/wireviz)
- **A patent on deriving harness tolerance from slack.** It argues that too little extra length stops the harness from connecting, and too much adds cost and weight and needs extra securing — [US7087839B2](https://patents.google.com/patent/US7087839)

### Inferences
- The common model is `L_cut = roundup( L_path × (1 + s) + Σ end_allowances + Σ junction/loop add-ons , increment )`. SolidWorks writes the multiplier as 1.05 rather than 0.05, but it is the same thing. Every tool keeps the per-end terms on the connector or pin, not on the route, and aicad should do the same: a port carries its strip/embedded length.
- Slack defaults vary: 0 % in SolidWorks, 5 % in Solid Edge. Neither is a standard, so aicad should pick a default and expose it.

### Gaps
- I could not read Capital's actual order of operations (for example, whether the percentage is applied before or after the junction add-ons). The manuals need a login.
- I found no Fusion 360 electronics/harness documentation on length calculation. Inventor is the closest Autodesk reference.
- I did not research KiCad. To my knowledge it has no harness-length feature (WireViz fills that role), but this is unverified.

## 2. Bend radius at corners, minimum bend radius, and how routes are represented and drawn

### Takeaway
Routes are 3D sketches made of lines through clips/points, with arcs or splines at corners. Each cable or wire in the library carries a minimum bend radius, and the tool flags any arc or spline below it. The geometry is drawn as a circular sweep (a tube) along that centreline. Wire-standard bend minimums run from 6 to 15 × OD depending on insulation and on short-term vs long-term bending.

### Cited Findings
- **SolidWorks.** Option "Enable minimum bend radius check for cables" reports an error if any arc or spline in the route has a bend radius below the cable's library minimum. A separate check does the same for individual wires and cores. The library holds a minimum bend radius per cable, core and wire. Another option, "Create route part for segments if bend radius is less than the minimum", also exists — [SolidWorks Help, Routing Options](https://help.solidworks.com/2018/english/SolidWorks/sldpiping/HIDD_OPTIONS_ROUTING.htm); [SolidWorks 2020 What's New, Minimum Bend Radius](https://help.solidworks.com/2020/English/WhatsNew/r_minimum_bend_radius.htm) (search snippets)
- **Inventor.** "Active bend radius checking" validates segments and routed wires while routing when a bend-radius multiplier (× diameter) is set. Segments are shown as "Centerline (only sketches)" or "Rendered (only sweeps)" — [Inventor Harness Settings](https://help.autodesk.com/cloudhelp/2025/ENU/Inventor-Help/files/GUID-EA41610E-ACFF-4F8B-9A05-339CA9CAEB1A.htm)
- **Zuken E3.** Engineers define "precise 3D routing paths using vector-based inputs", and bundle diameter comes from real wire OD and insulation data — [Zuken blog](https://www.zuken.com/de/blog/what-can-go-wrong-with-wire-lengths-diameters-and-offsets/)
- **NASA-STD-8739.4 workmanship, minimum bend radii:**
  - Non-Kapton-insulated cable: at least 6 × OD, with 10 × OD recommended for long-term bends.
  - Kapton-insulated cable: at least 10 × OD, with 15 × OD long-term.
  - Coax: 6 × OD for flexible, 2 × OD for semi-rigid.
  - Flat/ribbon cable: 3 × wire OD short-term, 10 × long-term.

  — [NASA Workmanship, Cable & Harness](https://workmanship.nasa.gov/lib/insp/2%20books/links/sections/401%20General%20Requirements.html) (search snippet; the site would not resolve on fetch). Also summarised by [Altium, space-grade harness guide](https://resources.altium.com/p/guide-to-space-grade-harness-design)
- **igus.** Cables "must rest within the neutral axis of the cable carrier", with room to move freely — [igus CA, unharnessed cable guidelines](https://igus.ca/info/unharnessed-cables-guidelines-for-cable-installation-ca)

### Inferences
- Length of a filleted corner. Take a polyline corner with turning angle θ (radians, 0 = straight on) filleted at radius R. The fillet trims t = R·tan(θ/2) from each adjoining segment and adds an arc of length R·θ. So the path is shorter than the sharp polyline by `ΔL = 2R·tan(θ/2) − R·θ`, which is always ≥ 0. At θ = 90° that is R(2 − π/2) ≈ 0.429 R. For R = 50 mm (a 5 mm cable at 10 × OD) that is about 21 mm per 90° corner. Over several corners this is a real difference against slack of a few per cent. A "sharp" polyline therefore overestimates length, which is safe for cutting but should be reported.
- Feasibility: each segment must be at least as long as the tangent lengths of its two end fillets, `t_i + t_{i+1}`. If not, the radius can't fit. Raise this as an error that names the corner, in the style of the SolidWorks check.
- Visualization: sweep a circle of the cable's OD along the filleted polyline. OCCT `BRepOffsetAPI_MakePipe` on a wire of lines and arcs is the natural fit. This matches Inventor's "rendered (sweeps)" mode.

### Gaps
- The bend minimums for the actual cables (for example chainflex CF5/CF9 at 7.5–10 × d moving) belong in the chain/cable spec research, not here.
- I did not find whether SolidWorks auto-route fillets corners at the minimum bend radius or at a route-level "bend radius" property. The help page bodies did not render.

## 3. Termination allowances, service loops, tolerances, rounding

### Takeaway
Per-end allowances come from the termination datasheet: strip length plus any length hidden inside the connector or ferrule. Industry length tolerance is plus-only: IPC/WHMA-A-620 gives +25 mm/−0 up to 305 mm and grows from there. The tools round up to a set increment. I found no authoritative numbers for service-loop length.

### Cited Findings
- **IPC/WHMA-A-620 cable length tolerance**, as reproduced on vendor drawings that cite the standard:

  | Cable length | Tolerance |
  |---|---|
  | ≤ 305 mm (12 in) | +25 mm / −0 |
  | 305–1524 mm | +51 mm / −0 |
  | 1524–3048 mm | +102 mm / −0 |
  | 3048–7620 mm | +152 mm / −0 |
  | > 7620 mm | +5 % / −0 |

  — [Fairview Microwave drawing FM1016-16](https://www.fairviewmicrowave.com/content/dam/infinite-electronics/product-assets/fairview-microwave/2d-drawings/FM1016-16_2D.pdf); [L-com drawings](https://www.l-com.com/Images/Downloadables/2D/LCAD30027_2D.pdf). These are secondary: the standard itself is paywalled and I did not read it.
- **Phoenix Contact AI insulated ferrules.**
  - 0.5 mm²: sleeve 8 mm, maximum strip length 11 mm.
  - 1.5 mm²: sleeve 15 mm, strip length 15 mm.

  — [Phoenix Contact 1200104 datasheet](https://www.phoenixcontact.com/us/products/1200104/pdf); [RS listing](https://ph.rs-online.com/web/p/bootlace-ferrules/0130016) (search snippets)
- **Molex Micro-Fit 3.0 (43031) crimp terminals:** 24–20 AWG (0.2–0.5 mm²), 8.5 A maximum. The strip length was not in the sources found — [RS listing](https://my.rs-online.com/web/p/crimp-contacts/6701863)
- **SolidWorks example:** 10 mm "Additional Internal Wire" per connection point for stripping — [Solid Solutions](https://www.solidsolutions.co.uk/how-to-calculate-wire-lengths-in-solidworks-electrical-routing/)
- **Rounding:** Inventor uses "Adjusted Length Round Up"; Capital uses "Round Value / Round Method" — sources as in section 1.
- **Service loops:** Inventor stores them as a per-segment custom property, and E3 at pin level — sources as in section 1.

### Inferences
- Plus-only tolerances and round-up both mean aicad should never round down. The reported cut length should be the nominal plus allowances, rounded up to, say, 10 mm. The A-620 band then tells the maker how much over is acceptable.
- Whether strip length is added to the cut length depends on where the route ends. If the route stops at the connector's rear face (the cable entry), add the length inside the housing to the contact's crimp barrel plus the strip length. If it stops at the contact tip, the strip length is already inside it. The SolidWorks and E3 "internal wire"/"internal connector path" terms are this rear-face-to-crimp distance.

### Gaps
- No authoritative source gave a standard service-loop length. Practice varies (for example, one or two re-terminations' worth), but I found no citable number. NASA's workmanship site was unreachable.
- Strip lengths for the small crimp families on hobby boards (JST XH/PH, Molex Micro-Fit, Dupont) were not found in primary datasheets in this pass. The application specifications (for example Molex AS-43031) should hold them.
- I found no source on rounding to purchasable lengths, such as spool or pre-made lead lengths. In practice, pre-crimped leads come in fixed lengths: for example, Molex Micro-Fit pre-crimped leads in 150 mm and 450 mm, per the [RS listing](https://uk.rs-online.com/web/p/crimped-wire/2045022).

## 4. Moving axes: worst-case length over the stroke, and the chain's contribution

### Takeaway
In a drag chain, the cable runs along the chain's neutral axis between two strain reliefs. That length equals the chain length L_K and stays constant whatever the slide's position, so the chain contributes a fixed length. A worst-case search over the stroke is needed only for free (unchained) spans whose endpoints move relative to each other.

### Cited Findings
- **igus chain length.** L_K = S/2 + K when the fixed end is at the centre of travel, and L_K = S/2 + ΔM + K when it is offset by ΔM. For gliding applications it is L_K = S/2 + K2. K is the add-on for the bend, given per series as K = π·R + 2T (from the search snippet). Centring the fixed end needs "the shortest cable carrier" and in most cases less cable — [igus, e-chain designing calculation](https://www.igus.com/cable-carriers/resources/e-chain-designing-calculation)
- **igus.** "Always use strain relief on both ends of the cable", though in some cases only at the moving end. Cables must sit in the neutral axis and move freely — [igus CA](https://igus.ca/info/unharnessed-cables-guidelines-for-cable-installation-ca)
- **igus.** Strain relief at both ends keeps the length of cable inside the carrier fixed. A strain relief close to the bend point has no adverse effect on chainflex life. chainflex cable can be cut and installed directly, with no relaxing first — [igus search results / installation pages](https://igus.ca/info/unharnessed-cables-guidelines-for-cable-installation-ca) (search snippet)
- **igus fill rules.**
  - Electric round cables need a 10 % space reserve; pneumatic 5–10 %; hydraulic and media hoses 20 %.
  - Cables must move freely lengthwise and must not pull on the chain in the radius.
  - Above 0.5 m/s and 10,000 cycles a year, use horizontal separation (shelves).
  - Load the chain symmetrically, heavy cables outside.

  — [igus blog, clearance space](https://blog.igus.eu/knowledge-base/how-much-clearance-space-should-i-leave-in-the-e-chain/)
- **igus separation guidance.** Plan 10 % of cable diameter, at least 1 mm, free on each side. Separation is not required if D1 + D2 > 1.2 × the inner height — [igus CA](https://igus.ca/info/unharnessed-cables-guidelines-for-cable-installation-ca) (search snippet; that page and the snippet disagree on whether the minimum is 1 mm or 2 mm)

### Inferences
- Cable length inside the chain is L_chain_cable ≈ L_K, measured from the fixed-end strain relief to the moving-end strain relief along the pitch/neutral line. aicad already models L = S/2 + K, so the chain section can simply return its own L_K plus the run from each mounting bracket to its strain-relief clamp.
- For segments outside the chain, take the worst case over the stroke: `L_free = max over poses of path(pose)`. When the route's points are all fixed to one body (on the carriage, or on the frame), the segment is rigid and has the same length at every pose. Only a span that crosses a moving joint without a chain (for example a free loop to a Z head) needs a sweep of poses. Sample the stroke ends and midpoint, as belt_ok already does per pose, and take the maximum. Also check the minimum-pose sag/bend.

### Gaps
- I did not verify the K = π·R + 2T definition on the fetched page; it came from a search snippet. The fetched page says only that K comes from the series tables.
- I found no source on how harness CAD tools handle moving joints. SolidWorks, Inventor and E3 route at one static pose, and I found no "max over stroke" feature in any of them.

## 5. Minimal model aicad could adopt, with formulas

### Takeaway
Represent a Cable as an ordered list of waypoints: ports, clip/points and chain sections. Compute its length as filleted polyline length plus each chain's L_K, times slack, plus per-port allowances and service loops, rounded up. Report the result in a cut list, and draw it as a pipe of the cable's OD along the filleted path.

### Cited Findings
- The structure (centreline length, slack %, per-end allowance, round-up, BOM shows the adjusted length) is common to SolidWorks, Inventor, Capital and E3, as cited in sections 1 and 3.

### Inferences
Proposed model:

- **Route.** `Cable(od, min_bend_r, conductors, flex_rated, route=[Port(a), Point(p1, body=…), …, Chain(c), …, Port(b)])`. Each point is attached to a body, so it moves with its pose.
- **Free segment geometry.**
  - For each interior corner i with turn angle θ_i and radius R_i = max(min_bend_r, user_r): `t_i = R_i·tan(θ_i/2)`, `arc_i = R_i·θ_i`.
  - `L_free = Σ|p_{k+1} − p_k| − Σ(2 t_i − arc_i)`.
  - Error if `t_i + t_{i+1} > |p_{i+1} − p_i|`: the radius does not fit.
- **Chain section.**
  - `L_chain = L_K + b_fixed + b_moving`, where L_K = S/2 + ΔM + K and b_* is the distance from bracket to strain-relief clamp.
  - Check that the cable's bend radius meets R_chain ≥ min_bend_r (moving).
  - Check fill: Σ(d_i·1.1) plus side clearances fits the inner width, and d_max·1.1 fits the inner height.
- **Moving axes.** `L_path = max over poses (L_free_segments(pose)) + Σ L_chain`. It is constant when every free segment is rigid on one body.
- **Cut length.** `L_cut = ceil_to( L_path·(1 + s) + Σ_ends (a_internal + a_strip) + Σ service_loops , step )`. Defaults: s = 0–5 % (SolidWorks 0, Solid Edge 5 %); a from the termination, for example ferrule strip of 8–15 mm; step = 10 mm.
- **Report.** A cut-list row per cable: id, type/conductors/gauge, OD, L_path, slack, allowances, L_cut, and the A-620 tolerance band. Add a summed metres-per-cable-type line for purchasing, and use a single unit (WireViz's lesson).
- **Visualization.** Sweep a circle of the cable's OD along the filleted wire (lines and arcs) for the free spans. For the chain span, follow the chain's neutral line at the current pose. Colour any corner below min_bend_r.

### Gaps
- Pose sampling may not be enough: if a free span's length is non-monotonic within the stroke, the ends and midpoint could miss the maximum. A finer sample or analytic check may be needed.
- Voltage-drop and current checks for motor runs were not researched here.
