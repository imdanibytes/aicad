# Rules for filling a drag chain (e-chain) with cables

Scope: igus, Tsubaki Kabelschlepp, Dynatect/Gortrac and Vention guidance on clearance per cable, fill, separators, stacking, weight layout, bend radius versus cable, strain relief, sizing a chain's inner section from a cable list, and the length of cable through a chain. Primary sources read in full: the igus assembly manual "the-chain" (PDF, pages 6-11), the igus filling-rule wiki pages, the igus "7 guidelines for cable installation" PDF, and the Tsubaki Kabelschlepp Technical Handbook (Canada PDF, pages 2.04-2.38). Murrplastik and Brevetti Stendalto filling rules were not found (see Gaps).

## 1. Clearance per cable and the size of a compartment

### Takeaway
igus and Kabelschlepp agree on the core numbers: a round electrical cable needs 10% of its diameter as clearance all round, with a floor of 1 mm (igus "always 1 mm", Kabelschlepp "> 1.0 mm"); hoses need 15-20%. igus adds a hard ceiling against tangling: a compartment holding several equal cables side by side must be no taller than 1.5 x the cable diameter.

### Cited Findings
- igus space reserves (clearance relative to cable outer diameter): round electrical cables 10%, flat electrical cables 10%, pneumatic hoses 5-10% (rubber: 10%), hydraulic hoses 20%, media hoses 15-20%. — [igus filling rule wiki](https://www.igus.eu/energy-chain/wiki/filling-rule); [igus designing/filling](https://www.igus.com/wpck/3821/designing_filling); [igus assembly manual "the-chain", p.12-13 printed](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf)
- igus: round electrical cables need "at least 10 % clearance space all round". — [igus filling rule wiki](https://www.igus.eu/energy-chain/wiki/filling-rule)
- igus: the e-chain is ideally filled "when a minimum lateral distance is allowed to the next cable or wall. The minimum distance is always 1 mm!" More clearance is needed depending on the cable type, the dynamics and the service life; closer packing is possible only in exceptional cases after consulting igus. The manual's drawings label gaps "10% min 2 mm" for round cables and "1 mm" next to separators. — [igus assembly manual](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf)
- igus: "The maximum cable diameter corresponds to the clearance height (hi) of the selected e-chain or e-tube minus a clearance. This is, for example, 10% for round electrical cables." — [igus assembly manual](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf)
- igus: "The clearance height of a compartment with several equally thick cables next to each other should never be more than the cable diameter plus 50%" (wiki wording: "must not amount to more than one and a half times the cable/hose diameter"), to stop tangling. — [igus assembly manual](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf); [igus designing/filling](https://www.igus.com/wpck/3821/designing_filling)
- Tsubaki Kabelschlepp safety factor added to each outer diameter: cables +10% with clearance around the OD "> 1.0 mm"; pneumatic lines +15%, "> 2.0 mm"; hydraulic hoses +20%, "> 3.0 mm". — [Tsubaki Kabelschlepp Technical Handbook, p.2.04](https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-canada.pdf)
- A Kabelschlepp-attributed summary (US Tsubaki online catalogue, seen only as a search snippet) states: round cables 10% of diameter, minimum d + 2 mm for d < 20 mm; flat cables 10% of width and thickness; pressure hoses 20%, unpressurised hoses 10-20%, minimum d + 4 mm for d < 20 mm. This conflicts with the Canadian handbook's "> 1.0 mm" floor. — [US Tsubaki Technical Handbook (online catalogue)](https://catalog.ustsubaki.com/view/533723990) (not verified on the page itself)
- Dynatect (Gortrac): "Cables: + 10%  Hoses: + 20%". — [Dynatect: How to size your carrier](https://dynatect.com/resources/how-to-size-your-carrier/)
- Vention (machine-builder kit, not a chain maker): "Always include 10% extra space around each cable and 20% around pneumatic hoses". — [Vention cable management](https://docs.vention.com/docs/cable-management-ecosystem.md)

### Inferences
- A per-cable slot is s(d) = max(1.10·d, d + 1 mm) for igus and Kabelschlepp's Canadian handbook; the crossover is d = 10 mm, so the 1 mm floor governs every hobby-machine cable (NEMA 17/23 leads, switch leads, USB). Under the d + 2 mm reading (igus drawings, US Tsubaki snippet) the floor governs up to d = 20 mm. aicad should default to d + max(0.1·d, 1 mm) and expose the floor as a parameter, noting the 2 mm variant.
- The 1.5·d compartment-height ceiling means a tall chain with thin cables needs shelves even when the width rule is met, which is the same condition as filling rule 2 below.

### Gaps
- Whether "10% min 2 mm" in the igus drawings means "10% of d, but at least 2 mm" or something else is not stated in the text; the text itself says 1 mm.
- The US Tsubaki "d + 2 mm / d + 4 mm" figures could not be read on the page itself.

## 2. Maximum fill (cross-section percentage)

### Takeaway
Kabelschlepp and Dynatect cap the fill at 60% of the cavity area. igus publishes no fill percentage; it sizes by per-cable clearance and the layout rules instead.

### Cited Findings
- Tsubaki Kabelschlepp: "maximum cavity fill should be less than or equal to 60% of cavity area" (max. cavity fill < 0.6 x cavity area), applied to each cavity created by shelves as well. Repeated in the rules list: "Maximum recommended cable and hose carrier cavity fill is 60%." — [Tsubaki Kabelschlepp Technical Handbook, p.2.05 and p.2.36](https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-canada.pdf)
- Dynatect: "Total ideal fill: 60%". — [Dynatect: How to size your carrier](https://dynatect.com/resources/how-to-size-your-carrier/)
- Overfilling is the first cause listed in Kabelschlepp's troubleshooting ("classic over filling of cavity space", "maximum cavity fill exceeded"). — [Tsubaki Kabelschlepp Technical Handbook, p.2.39-2.41](https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-canada.pdf)
- No igus fill percentage was found in the igus manual, wiki or blog. A search summary claimed igus implies "about 90%" fill; that is an aggregator inference, not an igus statement, and is wrong in kind (clearance is per cable, not per section). — [igus filling rule wiki](https://www.igus.eu/energy-chain/wiki/filling-rule)

### Inferences
- Fill should be measured as the sum of the cables' circle areas (π·d²/4) over the compartment's area (Bi·hi per compartment), since that is how Kabelschlepp draws it. A check can report both igus's per-cable clearance and Kabelschlepp's 60% and fail on either.
- Round cables packed edge to edge with 10% clearance in a single row fill at most about π/(4·1.1²) ≈ 65% of their slots (derived), so the 60% cap and the 10% clearance rule are close for one row of equal cables; the cap bites when cables are mixed or the compartment is taller than the cables.

### Gaps
- No igus or Murrplastik fill percentage was found.

## 3. Separators, shelves, stacking, twisting and weight layout

### Takeaway
Two cables side by side need a separator when d1 + d2 ≤ 1.2·hi, or one can ride over the other. Cables may be stacked at most two high, only with separation, and must be separated by a shelf when the chain runs faster than 0.5 m/s and more than 10,000 cycles a year. Heavy cables go at the edges, symmetrically. Cables must never be tied to the chain, tied together, or laid twisted.

### Cited Findings
- igus filling rule 1: "If D1 + D2 > 1.2 x e-chain inner height, no separation between the two cables/hoses is necessary." Rule 2: "If d1 + d2 ≤ 1.2 x e-chain inner height, a vertical separator or a horizontal shelf must be used to reduce the inner height." (The manual's page 14 writes the separator condition as D1 + D2 < 1.2 x hi, applying hi to "the chamber formed by horizontal shelves" too.) — [igus designing/filling](https://www.igus.com/wpck/3821/designing_filling); [igus assembly manual, p.14](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf)
- igus: two cables of similar diameter may be stacked if the width is short, with separators preventing them wrapping round each other. A horizontal shelf is required "when the diameter of the cables vary too much" (formula given as "D1 ≤ 0.5 x D4") or "when the number of cycles of the application exceeds 10,000 double strokes per year and speed is higher than 0.5 m/s." — [igus assembly manual, p.14](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf)
- igus: "No more than two cables or hoses should be installed on top of one another." — [igus cable distribution rules (CA)](https://igus.ca/info/unharnessed-cables-cable-distribution-rules-ca)
- igus: "Cables and hoses with very different diameters should be laid separately ... The cables must never have the opportunity to slide over each other." Cables with different outer jacket materials must not stick together and ideally are separated. — [igus assembly manual, p.11-12](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf); [igus 7 guidelines, #2](https://igus.com/contentData/wpck/pdf/US_en/7_guidelines_for_continuousflex_cables.pdf)
- igus: flat cables must move freely at the bend; two flat cables side by side are partitioned; flat and round cables are routed separately. Side-mounted chains: "Max. two cables side by side in case of linear movements"; one cable per chamber for rotary motion. — [igus assembly manual, p.10-12](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf)
- igus: separators come standard on every second link; every link for heavy fills (e.g. hydraulic hoses) or high speed, acceleration and cycles. — [igus assembly manual, p.14](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf)
- igus weight: "The cable weight should be distributed symmetrically along the width of the e-chain, with the heaviest cables laying on the outside", so the outer links that bear the fill weight are not overstressed; this matters more the faster and more often the chain moves. — [igus assembly manual, p.13](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf); [igus blog: clearance](https://blog.igus.eu/knowledge-base/how-much-clearance-space-should-i-leave-in-the-e-chain/)
- Kabelschlepp: use vertical dividers to keep unlike components and jacket materials apart, "when cable or hose outside diameters are less than 60% of ... inner cavity total height (< 60% of hi)", to keep flat cables each in "a private compartment", and to keep left-right weight symmetrical. Default divider interval every 2nd link; maximum interval 0.5 m. — [Tsubaki Kabelschlepp Technical Handbook, p.2.05](https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-canada.pdf)
- Kabelschlepp rules list: "If possible, avoid placing 3 or more similar and/or different cables or hoses into one cavity compartment"; do not mix sizes or types (flat/round) in one compartment without dividers or shelves; cables must move independently; caution with cables of more than 25 conductors; "Never tie-wrap or fasten cables or hoses onto carrier system links or cross bars"; weights "evenly distributed, center out". The carrier may become unstable when Bi < 2·hi, especially when KR > 3x the link height. — [Tsubaki Kabelschlepp Technical Handbook, p.2.35-2.37](https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-canada.pdf)
- Twisting: igus "Cables must be laid straight, without any twisting. Cables must not be uncoiled from the top of the spool"; let the spool roll; avoid twisting while placing. Kabelschlepp lists corkscrewing, cables twisting round each other and cables poking out between crossbars as typical failures. — [igus assembly manual, p.14](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf); [igus 7 guidelines, #1, #3](https://igus.com/contentData/wpck/pdf/US_en/7_guidelines_for_continuousflex_cables.pdf); [Tsubaki Kabelschlepp Technical Handbook, p.2.13-2.14](https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-canada.pdf)
- Kabelschlepp-attributed (search snippet): cables "must not be attached or tied together". — [US Tsubaki Technical Handbook (online catalogue)](https://catalog.ustsubaki.com/view/533723990/3/) (snippet only)

### Inferences
- The two-cable rule is a pairwise check aicad can run on each adjacent pair in a compartment: if d_i + d_j ≤ 1.2·hi_compartment, the pair needs a separator between them (or a shelf to lower hi).
- Kabelschlepp's "< 60% of hi needs a divider" and igus's "1.5·d ceiling" are both versions of "a thin cable in a tall compartment can flip over its neighbour".
- Layout order for an automatic placer: sort by mass per metre, put the heaviest at the two outer walls alternating left/right, work inward, then insert separators where the pairwise rule fails.

### Gaps
- The meaning of "D1 ≤ 0.5 x D4" in the igus manual is not explained in the text (it reads as "the smaller cable is at most half the larger"); the figure it refers to was not legible in the extracted text.
- Brevetti and Murrplastik equivalents were not found.

## 4. Bend radius: chain versus cable

### Takeaway
The chain's bend radius must be at least the largest (or stiffest) cable's minimum moving bend radius from its datasheet. When no datasheet is at hand, Kabelschlepp's rules of thumb are 7.5·d for high-flex cable and 10·d for standard continuous-flex cable; igus chainflex lines are rated from about 4·d to 10·d in a chain. This makes the hobby 10x15 R18 chain usable only for cables of about Ø3.6 mm or less.

### Cited Findings
- igus: "The bend radius of your e-chain is always determined by the largest or stiffest cable or hose to be fitted", chosen per the cable maker; a larger radius lengthens service life; datasheet radii assume normal ambient temperature. — [igus assembly manual, p.14](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf)
- igus: "The energy chain bend radius should always be ≥ the minimum bend radius of the cable"; common rule 10·d (a 10 mm cable needs 100 mm); special cables reach 3·d; three ratings exist: fixed, flexible, e-chain (moving). — [igus chainflex wiki: bend radius](https://www.igus.eu/flexible-cable/wiki/structure-and-shielding/bend-radius)
- Kabelschlepp rules of thumb when the maker's figure is missing: "continuous hi-flex-cables use 7.5 x the cable outside diameter as a minimum"; "standard continuous flex-cables use 10 x"; flex hoses < 1000 psi 10x, > 1000 psi 12x. Then pick the next catalogue radius up, and allow 10% (1.10 x) height above the loop for crown/pre-tension. — [Tsubaki Kabelschlepp Technical Handbook, p.2.08](https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-canada.pdf)
- Kabelschlepp diagram: "wrong: cable's bend radius is larger than the carrier's forcing the cable to push against outside radius"; "right: cable's bend radius is less than or equal to the carrier's". — [Tsubaki Kabelschlepp Technical Handbook, p.2.37](https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-canada.pdf)
- igus chainflex datasheet values (via distributor PDFs, seen as search snippets, not opened): CF5 (PVC control) moving 6.8·d below 10 m travel and 7.5·d from 10 m, fixed 4·d; CF9 (TPE) e-chain 5·d, flexible 4·d, fixed 3·d; CF10 (shielded TPE) moving 5·d, fixed 3·d. — [CF5 datasheet (CableOrganizer)](https://www.cableorganizer.com/cdn/shop/files/IGUS_Chainflex_CF5_Economy_Non-Shielded_PVC_Control_Cables.pdf); [CF10 datasheet (CableOrganizer)](https://www.cableorganizer.com/cdn/shop/files/IGUS_Chainflex_CF10_Shielded_TPE_Control_Cables.pdf); [RS: CF9](https://uk.rs-online.com/web/p/control-cable/2100495)
- Earlier aicad research (Router drive parts report) recorded igus series 08 radii of 25, 28, 38 and 48 mm with a 15 mm inner height, and the generic 10 x 15 chain at R18, and flagged "7.5-10 x d" as then unsourced. The Kabelschlepp handbook above now sources it. — [aicad: Router drive parts and tool tip](../../reports/Router%20drive%20parts%20and%20tool%20tip.md)

### Inferences
- Largest cable a chain of radius R accepts: d_max = R / k with k the cable's moving factor. For R18: 3.6 mm at k = 5 (CF9-class), 2.4 mm at 7.5, 1.8 mm at 10. For series 08 R38: 7.6, 5.1, 3.8 mm. A typical shielded 4-core NEMA 23 motor lead is wider than 3.6 mm (unsourced size; check the chosen cable), so the R18 generic chain will usually fail this check on the router, and series 08 at R38-R48 is the realistic choice.
- The check should take k from the cable part (datasheet "e-chain"/"moving" factor), default to 10 (standard) or 7.5 (high-flex) when unknown, and report the worst cable.

### Gaps
- Bend factors for the PVC "drag-chain" cable sold for hobby CNC (no maker datasheet) are unknown; default to Kabelschlepp's 10·d.

## 5. Strain relief at the fixed and moving ends

### Takeaway
Clamp each cable at both ends so its length inside the chain never changes; at minimum clamp the moving end. igus wants the clamp 10-30·d beyond the end of the bending zone for most cables, or directly at the mounting bracket for chainflex cables.

### Cited Findings
- igus: strain relief fixes cables "so that the length of the cable within the e-chain remains constant, the cable also cannot be pulled in or out"; "Cables should be ideally fixed with strain relief at both ends"; "The minimum should be to be fixed to the moving end". — [igus assembly manual, p.17-19](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf)
- igus: round cables get strain relief at both ends; in exceptional cases (e.g. circular motion) only at the moving end. "A distance of no more than 10-30 times the cable diameter between the end of the bending motion and fixing is recommended for most cables"; for chainflex cables the strain relief may be integrated directly in the mounting bracket. (The wiki phrases it as a recommended gap of 10-30·d.) — [igus assembly manual, p.12](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf); [igus filling rule wiki](https://www.igus.eu/energy-chain/wiki/filling-rule)
- igus: hydraulic hoses grow in length under pressure, so strain-relieve them only at the moving end or with a floating clamp. — [igus assembly manual, p.10](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf); [igus cable distribution rules (CA)](https://igus.ca/info/unharnessed-cables-cable-distribution-rules-ca)
- igus: on long gliding chains, strain-relief screw heads at the fixed end need at least 10 mm clearance to the chain's upper edge; chainfix clamps need an 11 mm C-rail opening, rail width ≤ 35 mm, height ≥ 12 mm. — [igus assembly manual, p.18-19](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf)
- Kabelschlepp: "proper cable and hose strain reliefs at both ends of the carrier system are required"; clamp each cable individually at each end once the carrier is installed, to stop cables "walking" in or out. — [Tsubaki Kabelschlepp Technical Handbook, p.2.13, p.2.37-2.38](https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-canada.pdf)
- Vention suggests strain-relief brackets every fifth link with zip ties (a kit maker's practice, not a chain maker's rule). — [Vention cable management](https://docs.vention.com/docs/cable-management-ecosystem.md)

### Inferences
- aicad's Cable should have two clamp ports per chain (one at each mounting bracket), and the check should flag a cable with no clamp at the moving end. The 10-30·d distance is a keep-straight zone beyond each bracket: the cable should not bend again within it.

### Gaps
- igus does not say whether the 10-30·d is measured along the cable from the last link or from the bracket.

## 6. Sizing the chain's inner width and height from a cable list

### Takeaway
Kabelschlepp publishes the full worksheet: hi ≥ the largest (d + clearance); Bi = the sum of all (d + clearance) plus the separators' thicknesses; then check fill ≤ 60% per compartment, the pairwise separator rule, and Bi ≥ 2·hi for stability.

### Cited Findings
- Kabelschlepp Step 1: hi = the largest of (d · SF) over cables (1.10), pneumatic lines (1.15) and hydraulic hoses (1.20). Bi = Σ(d · SF) + Σ divider thickness. Worked example: 4 air lines 1.00 in (x1.15 = 4.60 in), 4 cables 1.25 in (x1.10 = 5.52 in), 2 hydraulic 1.50 in (x1.20 = 3.60 in): hi = 1.80 in; Σ = 13.72 in; 9 dividers x 0.30 in = 2.70 in; Bi = 16.42 in. If Bi is too wide, stack with horizontal shelves, keeping all rules. — [Tsubaki Kabelschlepp Technical Handbook, p.2.04-2.05](https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-canada.pdf)
- Dynatect: cavity height = largest OD + safety factor; cavity width = sum of ODs + safety factors + separator widths. — [Dynatect: How to size your carrier](https://dynatect.com/resources/how-to-size-your-carrier/)
- Chain length (for the length question below): Kabelschlepp Lk = LS/2 + LB with the fixed point at mid-travel; Lk = LS + LB with it at one end; off-centre adds the offset. Loop length LB = π·KR + 2t for plastic carriers (4t steel), t = pitch. Allow an envelope of 110% length x 105% width x 110% height. — [Tsubaki Kabelschlepp Technical Handbook, p.2.09, p.2.36](https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-canada.pdf); [Dynatect](https://dynatect.com/resources/how-to-size-your-carrier/)

### Inferences
- Algorithm for aicad (derived from the sources above):
  1. slot_i = d_i + max(0.10·d_i, 1 mm) (hoses 15-20%).
  2. hi_req = max slot_i; reject cables with slot_i > hi.
  3. Order: heaviest at the walls, symmetric; group equal diameters.
  4. Between adjacent cables i, j: if d_i + d_j ≤ 1.2·hi (of their compartment), insert a separator (thickness from the chain series) or a shelf.
  5. For a compartment of equal cables, require hi_compartment ≤ 1.5·d.
  6. Bi_req = Σ slot_i + Σ separator thickness (+ 1 mm wall gaps if not already in the slots).
  7. Fill per compartment Σ(π d²/4) / (b·h) ≤ 0.60 (Kabelschlepp).
  8. R_chain ≥ max k_i·d_i; warn if Bi < 2·hi.
- Worked check, generic 10 x 15 chain (hi = 10, Bi = 15) with two Ø6 mm leads: slots 7 + 7 = 14 ≤ 15 fits; 6 + 6 = 12 ≤ 1.2·10 = 12, so a separator is needed (and 10 > 1.5·6 = 9 confirms it); there is no room for a separator; fill = 56.5/150 = 38% passes; R18 < 5·6 = 30 fails. The chain fails on bend radius and separation, not on fill.

### Gaps
- Separator thicknesses for igus series 08 and generic chains were not gathered here.

## 7. Length of cable through a chain

### Takeaway
A cable clamped at both brackets on the neutral axis is exactly as long inside the chain as the chain itself, and that length does not change with position, because the loop always turns 180°. The cut length is the chain length plus the two runs from the brackets to the terminals plus termination allowances. Kabelschlepp says to measure with the loop formed, never with the chain lying flat. No maker publishes a slack or service-loop percentage for the in-chain part; slack inside the chain is wrong, not safe.

### Cited Findings
- igus: cables rest in the chain's neutral axis, especially at the maximum bend radius; "When the carrier is bent, there should be no tensile forces exerted on the cable"; cables must move freely lengthwise and at the bend, checked with the upper run at both extents. — [igus 7 guidelines, #5](https://igus.com/contentData/wpck/pdf/US_en/7_guidelines_for_continuousflex_cables.pdf); [igus assembly manual, p.12](https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf)
- igus: "Cut to the proper length, and lay directly inside the cable carrier. Ensure each cable is long enough for proper connection and strain-relief." chainflex can be cut and laid at once, with no relaxing time. — [igus 7 guidelines, #3](https://igus.com/contentData/wpck/pdf/US_en/7_guidelines_for_continuousflex_cables.pdf)
- Kabelschlepp: "Never measure cable length by placing the cables in a carrier system that is lying flat and then cutting. Always pull the loop over and then measure and cut." Check lengths once mounted, especially through the bend, so cables are not binding, pinching or tangling; aim for the "neutral axis" (centre line of the link), neither "too tight (stretched between carrier bars)" nor "too loose (hanging on the carrier bars)". Wrong in-carrier length is a listed failure cause. — [Tsubaki Kabelschlepp Technical Handbook, p.2.37-2.39](https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-canada.pdf)
- Kabelschlepp: open-hole style carriers place cables on the neutral axis "where the cable/hose relative movement is minimized". — [Tsubaki Kabelschlepp Technical Handbook, p.2.12](https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-canada.pdf)
- Strain relief keeps "the length of cable inside the carrier fixed at all times". — [igus 7 guidelines, #7](https://igus.com/contentData/wpck/pdf/US_en/7_guidelines_for_continuousflex_cables.pdf)

### Inferences
- In-chain length = Lk measured along the neutral axis between the two clamps (≈ S/2 + K for igus with the fixed end at mid-stroke). A cable offset e towards the outside of the loop is longer by π·e and one offset inward is shorter by π·e (derived from a 180° bend); with clamps at the same offset at both ends this is still constant over the stroke. So the cable never needs to be longer than the chain to follow the motion; the chain absorbs the stroke.
- Cut length = (moving terminal → moving clamp) + Lk (+ π·e if off-axis) + (fixed clamp → fixed terminal) + strip/termination allowances at both ends + any service loop outside the chain. The worst-position solve matters only for the runs outside the chain (e.g. a cable from the moving clamp to a part that moves relative to the chain's moving end), not for the in-chain part.
- A drawn tube for aicad should follow the neutral axis through the chain at the current pose, with the loop at S/2 of travel, matching the chain model.

### Gaps
- No chain maker gives numbers for termination allowance or a service loop outside the chain; these are covered (if at all) by harness-length practice (see the sibling note `harness_length_methods.md`).
- No source quantifies how much off-neutral offset is tolerable before the cable is "too tight" or "too loose".
- Murrplastik and Brevetti Stendalto: no filling or length guidance was found online (searches returned only product listings and igus pages); their catalogues were not retrieved. A Lapp/Brevetti catalogue PDF (Miltronic, 2012) exceeded the fetch size limit.
