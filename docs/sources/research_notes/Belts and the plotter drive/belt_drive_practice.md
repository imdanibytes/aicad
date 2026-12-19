# GT2 timing-belt drive practice in hobby printed machines (printers, plotters, engravers, small CNC)

Scope: GT2 2 mm pitch, 6 mm and 9 mm widths. This extends §2 of `Gears II and threads in CAD/bevel_and_pulleys.md`, which already covers PD = N·2/π, the 0.254 mm pitch-line offset, the Gates open-belt length and centre-distance formulas, the Gates 2MR stock list and NopSCADlib's belt/pulley models. None of that is repeated here.

Labels used on every number:
- **[Gates]**: the manufacturer's design manual (a maker standard).
- **[Maker data]**: another manufacturer's catalogue or data.
- **[Project docs]**: the documentation of the machine's own project or vendor (Voron, Prusa, Evil Mad Scientist).
- **[Community]**: forum, blog or vendor-listing typical.
- **[Computed]**: my own arithmetic from the cited numbers.

Primary source for most rules: **Gates, *Light Power & Precision Drive Design Manual*** (the "Catalog 17183" that the earlier notes could not obtain; downloaded and text-extracted this session). URL: https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf (hereafter "Gates LP&P"). Its 2 mm product is **PowerGrip GT3 "2MGT"** belt on **"2MR" sprockets**. Gates states "PowerGrip GT3 belts must run in PowerGrip GT2 sprockets", so the 2MR sprocket is the GT2 sprocket and the rules apply to hobby "GT2" drives (Gates LP&P p.14).

---

## 1. Open vs closed belts: which machines use which, and why

### Takeaway
Linear axes in hobby machines almost always use **open belt cut from a roll, with both ends clamped to the moving carriage**. This is the "reciprocating carriage drive" that Gates' long-length belting is made for. It covers the X/Y axes of Prusa i3-style printers, the Ender 3, Voron CoreXY A/B belts, plotters (EleksDraw, AxiDraw) and OpenBuilds gantries. **Closed loops** are used where a belt only links two rotating shafts: a reduction stage, Voron 2.4's Z drives and their 80T:20T gear-downs, and synchronised Z lead screws. A closed loop has no seam and so cannot attach to a carriage without an added clamp. An open belt can be cut to any whole-tooth length, and its clamp doubles as the tension adjustment.

### Cited Findings
- Gates sells "Long-Length Belting" (spiral-cut, sold by the foot) for drives "that require belt lengths longer than can be produced in the conventional endless form". It lists the typical uses as "reciprocating carriage drives", "rack and pinion drives" and "large plotters". [Gates] — [Gates LP&P p.5 and p.54](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Spiral-cut long-length belt "does not have continuous tensile cords, and the teeth are not perfectly perpendicular to the longitudinal axis". Gates says that for narrow belts this has "little if any detrimental effects", and that its tensile modulus and strength are "equivalent to conventional endless" belting. [Gates] — [Gates LP&P p.54](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Voron 2.4 is CoreXY with "the belts stacked on top of each other and without the crossover found in some other CoreXY designs". The recommended belts are "Gates Unitta 6 mm and/or 9 mm". The build manual "emphasizes that the two belts should be of the same make and have exactly the same length". [Project docs via Wikipedia] — [Wikipedia: Voron 2.4](https://en.wikipedia.org/wiki/Voron_2.4)
- Voron motion kits ship **open** belt (for example "GT2 Open Belt LL-2GT-6 (6mm wide) in 6 meters" for the Trident, and 5 m each of 6 mm and 9 mm open belt for the 2.4), plus 20T toothed idlers in 6 and 9 mm widths and F695 bearings. Vendors also sell Gates GT2 closed loops for Voron builds (for the Z drive). [Community/vendor] — [West3D Voron 2.4 motion set](https://west3d.com/products/powge-gates-voron-2-4-motion-set-black-or-silver); [West3D Trident motion set search result](https://west3d.com/en-au/products/powge-gates-voron-trident-motion-set)
- Prusa MK3S/MK3.5/MK3.9/MK4: both axes are open belts with ends held in toothed holders. The X belt is adjusted by moving it "1-2 teeth" in its mount on the X carriage, or with a screw at the X-end. The Y belt is anchored under the bed carriage in a holder, either "adjustable" (turned "clockwise to tighten") or "fixed" (the belt is moved "1-2 teeth" in its mounting slot). [Project docs] — [Prusa KB: Adjusting belt tension](https://help.prusa3d.com/article/belt-tension_112380); [Prusa KB MK4/MK3.9](https://help.prusa3d.com/article/adjusting-belt-tension-mk4-mk3-9_112380)
- Ender 3: open GT2 6 mm belt on X (a "770mm length" replacement is listed), with ends at the carriage and a 20T idler on a sliding tensioner at the far end. [Community/vendor] — [RobotShop Ender 3 X belt](https://robotshop.com/products/3d-printing-canada-usa-creality-ender-3-ender-3-pro-x-axis-belt); [3DPrinterly tension guide](https://3dprinterly.com/how-to-properly-tension-3d-printer-belts/)
- AxiDraw V2 "geometry was changed to use a single drive belt, with two larger stepper motors stationary on the base". Tension is set by sliding the **Tail Block** along the two 6 mm Y shafts and locking it with two set screws. That is a frame-mounted take-up, not a carriage tensioner. [Project docs] — [Evil Mad Scientist forum, "Axidraw V2 juddering and slipping"](https://www.evilmadscientist.com/forums/topic/axidraw-v2-juddering-and-slipping); single-belt claim from [search summary of shop.evilmadscientist.com/858](https://shop.evilmadscientist.com/858)
- EleksDraw: "a toothed GT2 type" belt; "the clamp that traps the belt on the rear of the machine locks it well". The reviewer also notes "it's easy for it to leave some slack in just one section of the belt". [Community review] — [Raspberry Pi/HackSpace review](https://magazine.raspberrypi.com/articles/eleksmaker-eleksdraw-review)
- OpenBuilds sells GT2-2M belt "by the foot" and as 50 m spools, with fiberglass tension members, plus belt tensioners for V-slot gantries. The search summary gave the width as 5 mm (unverified: the page failed to load). [Maker/vendor] — [OpenBuilds GT2-2M timing belt (search result)](https://openbuildspartstore.com/gt2-2m-timing-belt/)
- CoreXY: Rehorst says the varying-length belt segments "must be kept parallel to their respective guide rails". The two belts are run either stacked at two levels or on one level with a crossover. He reports that the crossed single-level layout caused "belts wearing at the corner pulleys and at the center crossover". [Community expert] — [Rehorst, CoreXY mechanism layout and belt tensioning](https://drmrehorst.blogspot.com/2018/08/corexy-mechanism-layout-and-belt.html)

### Inferences
- Rule for an aicad helper: a **carriage drive** (linear axis) is an `OpenBelt(path, ends_at=carriage)`. A **shaft-to-shaft drive** is a `ClosedBelt` snapped to the stock list. The earlier notes' Gates length formulas serve both. For an open belt, the purchased length is the path length plus the two clamp engagements (see §2), rounded to whole teeth.
- An open belt must never pass over a pulley at its clamped ends. The carriage's travel limits the belt path: the clamp blocks must stay clear of the pulley and idler flanges at both ends of travel.

### Gaps
- I found no Voron, Prusa or AxiDraw page giving exact belt lengths for the A/B belts (the Voron manual has them, but I did not open the PDF). The AxiDraw belt routing diagram and its anchor points were not found in an accessible page.
- The OpenBuilds belt width (5 mm or 6 mm) is unconfirmed.

---

## 2. Clamps: how belt ends are held, geometry and minimum engaged teeth

### Takeaway
The industrial rule is to **clamp at least 6 teeth per belt end** (Polytech Design: "to obtain full belt strength"). BRECOflex sets a minimum of 5. In hobby machines, belt ends are held three ways: (a) a **printed slot with matching teeth** that the belt is pressed into or doubled back through (Prusa, Voron); (b) a **folded-back loop held by a zip tie** or by friction in a narrow slot; (c) an **aluminium clamp plate** with teeth, about 40 mm long. Holders are tooth-locking, so position is adjustable only in **2 mm steps**. A separate screw tensioner supplies the fine adjustment.

### Cited Findings
- "It is recommended to clamp a minimum of six teeth of each belt end to obtain full belt strength." Their clamping plates are "designed to accurately mesh with belt teeth". [Maker data] — [Polytech Design, Clamping Plates](https://www.polytechdesign.com/clamingp.php)
- "BRECOflex recommends a minimum of 5 teeth in mesh at each belt end" (7 for their MOV and ATL pitches). Half clamps join one belt end to a carriage or frame. Standard clamps join both ends at the carriage. Pretension "cannot be applied with half clamps and standard" clamps; only their tensioning clamps can apply it. [Maker data] — [BRECOflex clamps](https://www.brecoflex.com/product-category/clamps-tensioning-clamps)
- Gates' manual has a "Clamp Plate Specifications ... Page 55" entry in its index for long-length belting, but that page has no extractable text in the PDF. [Gates] — [Gates LP&P index p.5](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Prusa holders are tooth-indexed: for a large adjustment you "move it in 1-2 teeth" in the X belt mount, or move the Y belt "1-2 teeth" in the fixed holder's slot. [Project docs] — [Prusa KB MK4/MK3.9](https://help.prusa3d.com/article/adjusting-belt-tension-mk4-mk3-9_112380)
- A community MGN12 belt lock pins the belt with M2 screws or 2 mm pins rather than crushing it: it "does not clamp the belt against the carriage, carriage-wipers or anything other than itself". It was "tested with 15kg static load per belt". It needs a "~0.8mm y offset" when the belt is not inverted, and printing at "40%+ infill, 4 perimeters". [Community] — [MikeYankeeOscarBeta/belt_lock](https://github.com/MikeYankeeOscarBeta/belt_lock)
- Commodity aluminium GT2 clamps come in "9x40mm" (for 9 mm belt, 40 mm long) and "40mm" sizes. [Vendor] — [Systeal 9x40 mm GT2 clamp](https://www.systeal.com/en/pulleys-and-belts/2539-aluminium-fixing-clamp-9x40mm-for-gt2-timing-belt.html); [123-3D GT2 belt clamp 40 mm](https://123-3d.co.uk/123-3D-GT2-belt-clamp-40mm-i2417.html)
- Voron community add-ons are 3-piece belt clamps for the A/B belt ends at the X carriage; "the bottom clamp goes behind the belts to keep them at the same height as the carriage". [Community] — [Printables: Voron AB belt clamp](https://www.printables.com/model/512407-voron-24-ab-belt-clamp) (via search summary)

### Inferences
- **[Computed]** 6 teeth is 12 mm of engaged belt. A 40 mm commercial clamp engages about 20 teeth. A printed tooth slot should give **≥ 6 engaged teeth (≥ 12 mm)**, and preferably 8–10, because printed teeth are less accurate than machined plates.
- **[Computed]** Holding force: 6 mm 2MGT belt has a minimum breaking strength of 125 lb (556 N) (§6). The 15 kg (147 N) belt-lock test is about 3–4 times the Gates 6 mm static tension of 10 lb (44 N), so the clamp margin can be checked against breaking strength or against peak working tension (38 lb, about 170 N, §6).
- Suggested clamp check for a CAD helper: engaged length ≥ 6·pitch; the slot's tooth pitch is 2 mm, and its teeth face the belt's tooth side. The belt exits the clamp tangent to its path at the same height as the pulley pitch line (so the span stays parallel to the rail, see §7). The clamp has room for the belt end, which is doubled back in some designs (the loop adds 1 belt thickness, about 1.4 mm, beside the belt).
- Since clamp adjustment comes in 2 mm steps, the take-up mechanism must have **≥ 1 tooth pitch (2 mm) of travel**, ideally ≥ 2 pitches. That way any belt cut can reach the target tension without recutting.

### Gaps
- I found no primary dimension drawing for a GT2 printed clamp (tooth slot depth or clearance), and no test of zip-tie loops against tooth clamps. The Gates clamp-plate page (p.55) was not readable.
- The minimum engaged teeth for a doubled-back tooth-on-tooth loop (the belt meshing with itself) is not covered by any source found.

---

## 3. Teeth in mesh and wrap angle

### Takeaway
Gates gives the exact formulas, which resolve the ambiguity in the earlier notes. **Arc = 180° − 60·(PD − pd)/CD**, and **Teeth in mesh = floor(Arc·n/360)**, where n is the small sprocket's groove count. Loaded sprockets need **≥ 6 teeth in mesh *and* ≥ 60° wrap**. Below 6 teeth, derate 20% per tooth (×0.8 at 5, ×0.6 at 4, ×0.4 at 3); at 2 or fewer, "Suggest Redesign". Non-loaded idlers have no mesh or wrap limits.

### Cited Findings
- "The arc of contact on the smaller pulley in degrees can be found as follows: Arc of Contact = 180 − 60 (PD − pd)/CD" (PD and pd are the pitch diameters, CD the centre distance, all in the same units). [Gates] — [Gates LP&P p.103](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- "Teeth in Mesh = (Arc)(n)/360 … Drop any fractional part and use only the whole number as any tooth not fully engaged cannot be considered a working tooth." The torque-rating factors are "5 Teeth in Mesh – Multiply by 0.8; 4 – 0.6; 3 – 0.4; 2 – Suggest Redesign; 1 – Suggest Redesign". [Gates] — [Gates LP&P p.104](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- "The designer should be sure that at least 6 belt teeth are in mesh on load carrying sprockets. For every tooth in mesh less than this (with a minimum of 2), 20% of the belt torque rating must be subtracted. In order to minimize the potential for belt ratcheting, each loaded sprocket in the system should also have a wrap angle of at least 60°. … Non-loaded idler sprockets do not have tooth meshing or wrap angle restrictions." [Gates] — [Gates LP&P p.68, V.C Idler Placement](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- For registration-critical drives, Gates advises: "Design with large sprockets with more teeth in mesh", and "It is also helpful to design with more than the normal minimum of 6 belt teeth in mesh to ensure adequate belt tooth shear strength". [Gates] — [Gates LP&P pp.61, 64](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Gates' smallest stock 2MR sprocket is **12 grooves** (2MR-12S-06: PD 0.301", OD 0.281"). The minimum inside idler sprocket for 2MGT is also 12 grooves. [Gates] — [Gates LP&P 2MR sprocket table and Table 9](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)

### Inferences
- **[Computed]** Wrap needed for 6 teeth = 6·360/n: **16T → 135°, 20T → 108°, 24T → 90°, 30T → 72°, 36T → 60°**. On a 20T motor pulley, a 90° wrap (common at CoreXY corners, or where the belt leaves the motor at right angles) gives 5 teeth, a 0.8 derate. A 180° wrap (motor at the end of an open-belt axis) gives 10 teeth.
- **[Computed]** The 60° minimum wrap only binds for n ≥ 36. For the small pulleys used in printers, the 6-teeth rule is the stricter one.
- For a multi-pulley path (CoreXY), the wrap on each pulley is the angle between the incoming and outgoing tangent directions. The helper should compute it from the path geometry (as NopSCADlib's `belt()` path does) rather than with the two-pulley formula, then apply floor(arc·n/360).
- Check to emit: on driving (motor) pulleys, `teeth_in_mesh ≥ 6` (warn at 5–3 with the Gates factor, error at ≤ 2) and `wrap ≥ 60°`. Idlers are exempt.

### Gaps
- None of these rules is specific to hobby practice. No printer project publishes its own minimum wrap figure.

---

## 4. Idlers: toothed vs smooth, which side, minimum sizes, bearing stacks

### Takeaway
Gates' Table 9 for 2 mm (2MGT) gives: **toothed inside idler ≥ 12 grooves; flat backside idler ≥ 0.50" (12.7 mm) OD; flat idler on the tooth side ≥ 1.00" (25.4 mm) OD**, which is the pitch diameter of a 40-groove sprocket. Backside idlers "should be flat and uncrowned". Inside idlers are preferred for belt fatigue. Idlers belong on the slack side, but that does not hold for a reversing drive. Hobby machines often run **smooth idlers smaller than Gates' minimum on the tooth side** (20T-sized smooth idlers, 623 bearings). This is why "upgrade to toothed idlers" is a common mod. Voron uses **F695 flanged-bearing stacks** (13 mm OD, 15 mm flange) on the belt back, which meets the 12.7 mm backside minimum.

### Cited Findings
- "Inside idlers are generally preferred over backside idlers from a belt fatigue standpoint. Both are commonly used with good success. Inside idlers should be sprockets, but can be flat if the O.D. is equivalent to the pitch diameter of a 40 groove sprocket. Backside idlers should be flat and uncrowned." [Gates] — [Gates LP&P p.67, V.A](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- "Inside idler sprockets can be used in the minimum recommended size for each particular belt pitch. Inside flat idlers can be used on the tooth side of synchronous belts as long as they are of a diameter equivalent to the pitch diameter of a 40-groove sprocket in the same pitch. Drives with inside flat idlers should be tested, as noise and belt wear may occur. Flat backside idlers should be used with diameters at least 30% larger than the minimum recommended inside sprocket size." [Gates] — [Gates LP&P p.68, V.E](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Table 9, Idler Size Recommendations (min inside idler / min backside idler / min inside flat idler): **2MGT GT3: 12 grooves / 0.50" O.D. / 1.00" O.D.**; 3MGT: 12 grooves / 0.75" / 1.50"; MXL: 12 grooves / 0.50" / 1.00". [Gates] — [Gates LP&P p.68](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- "Idlers should be placed on the slack (or non-load carrying) side if possible … drive direction reversal causes the tight and slack spans to reverse." "All idlers should be capable of being locked down after being adjusted." "Flanging of idlers is generally not necessary", but idlers can be flanged to give lateral restraint. [Gates] — [Gates LP&P pp.62, 67](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- NopSCADlib idler catalogue, with fields teeth / OD / width / flange dia / bore: `GT2x20_toothed_idler` 20T, 12.22, 6.5, 18, bore 4; `GT2x20_plain_idler` 0T, OD 12.0, 6.5, 18, bore 4; `GT2x16_toothed_idler` 16T, 9.75, 6.5, 14, bore 3; `GT2x16_plain_idler` OD 9.63, 6.5, 13, bore 3; `GT2x16x7_plain_idler` width 7.0; `GT2x20_toothed_idler_9` 20T, 12.22, width 10, flange 18, bore 5; `GT2x16_toothed_idler_9` (Robotdigg) width 10, bore 3. All have 1.0 mm flanges. [Maker data via library] — [NopSCADlib pulleys.scad](https://github.com/nophead/NopSCADlib/blob/master/vitamins/pulleys.scad)
- Voron: "a single stack of F695 flange bearings is often used for belt idlers, as the bearings are much larger than standard GT2 belt idlers." Kits include "20T GT2 toothed idlers in both 6mm and 9mm widths" and "F695 2RS bearings". [Project docs/vendor] — [Wikipedia: Voron 2.4](https://en.wikipedia.org/wiki/Voron_2.4); [West3D Voron 2.4 motion set](https://west3d.com/products/powge-gates-voron-2-4-motion-set-black-or-silver)
- Bearing sizes: **F695ZZ** is d 5, D 13, B 4 mm, flange 15 mm. **F623ZZ** is d 3, D 10, B 4 mm, flange 11.5 mm. [Maker data] — [NSK F695ZZ](https://www.oss.nsk.com/f695zzmc5-apn.html); [Kugellager-Express F623ZZ](https://www.kugellager-express.de/miniature-flanged-ball-bearing-f-623-zz-3x10x4-mm)
- Prusa MK3 stock X/Y idlers are smooth pulleys of about "20 tooth equivalent" size on 3 mm bores ("623h bearing"). Users report squeaks and oscillation, and swap them for "20 tooth, GT2 6mm wide, 3mm bearing hole toothed idlers". [Community] — [Prusa forum: 623h idler noise](https://forum.prusa3d.com/forum/original-prusa-i3-mk3s-mk3-assembly-and-first-prints-troubleshooting/x-axis-idler-623h-bearing-oscillating-and-making-a-sharp-squeaking-noise/); [Prusa forum: double bearing idlers](https://forum.prusa3d.com/forum/original-prusa-i3-mk3s-mk3-user-mods-octoprint-enclosures-nozzles/source-for-double-bearing-idlers)
- Ender 3: the stock tensioner uses a 20T GT2 idler with a 5 mm bore for 6 mm belt. [Community] — [3DPrinterly](https://3dprinterly.com/how-to-properly-tension-3d-printer-belts/) (via search summary)
- Rehorst on CoreXY: "the smooth back side of the belt has to be parallel to the guide rails". Smooth flanged-bearing idlers work adequately on the belt back. [Community expert] — [Rehorst](https://drmrehorst.blogspot.com/2018/08/corexy-mechanism-layout-and-belt.html)

### Inferences
- **[Computed]** In mm for 2 mm GT2: toothed idler ≥ 12T (PD 7.64). **Smooth on the back ≥ 12.7 mm OD**: F695 (13) passes, a pair of F623 (10, flange 11.5) fails, and a 16T-style plain idler (9.63) fails. A 20T plain idler (12.0) is just under. **Smooth on the tooth side ≥ 25.4 mm OD**, so the 12 mm "20T smooth idlers" common in printers are half the Gates minimum. The Gates note conflicts slightly with itself: "30% larger than the minimum inside sprocket" would give about 9.9 mm on a 12T PD, but Table 9 says 0.50". Use the table value.
- Proposed helper checks: (a) an idler on the tooth side should be toothed, n ≥ 12, or smooth with OD ≥ 25.4 mm (warn otherwise, citing noise and wear); (b) an idler on the back must be smooth and uncrowned with OD ≥ 12.7 mm; (c) an idler's face width ≥ belt width + 1 mm if flanged, + 3 mm if not (§7); (d) a 9 mm belt on stacked F695s needs 2 bearings (8 mm) plus washers or the flanges to make ≥ 10 mm face.
- Bearing-stack idler geometry for the pitch-radius maths: smooth idler effective belt radius = OD/2 + (belt thickness − pitch-line depth) on the back. This is already in the earlier notes as NopSCADlib's `pulley_ir + thickness − ph`.

### Gaps
- Gates gives no separate GT2-2GT (hobby 1.38 mm) idler table; the 2MGT values are taken as applying.
- I found no source quantifying the noise and wear of small smooth tooth-side idlers in printers beyond forum reports.

---

## 5. Tensioning: mechanisms, travel, target tension and how it is measured

### Takeaway
Gates' starting point for 2 mm belts is the **static tension per span: 6 mm → 10 lb (44 N); 9 mm → 17 lb (76 N)**. The **minimum** that keeps the belt meshing is 2.1 lb (9.3 N) for 6 mm and 3.2 lb (14.2 N) for 9 mm. Registration (positioning) drives start at **1.5–2.0× Table 8**. Hobby practice runs lower. Voron tunes A/B belts to **≈110 Hz over a 150 mm span ("roughly 2lb")**. Prusa Core One targets **85–95 Hz**, with ≤ 8 Hz difference between belts. MPCNC users quote 6–10 lb. Mechanisms: a screw-driven idler or motor slide, locked after setting. Gates advises **against dynamic spring-loaded idlers on reversing drives**, and every printer axis is a reversing drive.

### Cited Findings
- Gates Table 8, Static Belt Tension, General Values Tst (lb) **per span**: **2MGT GT3: 4 mm 6, 6 mm 10, 9 mm 17, 12 mm 24**. [Gates] — [Gates LP&P p.65](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Gates Table 7, Tensioning Constants, 2MGT GT3 (M mass factor / Y / minimum Tst lb per span): 4 mm 0.026 / 1.38 / 1.4; **6 mm 0.039 / 2.08 / 2.1**; **9 mm 0.059 / 3.11 / 3.2**; 12 mm 0.078 / 4.15 / 4.2. "The minimum value must be used on lightly loaded drives to ensure that belts wrap and mesh properly with the sprockets." [Gates] — [Gates LP&P p.65](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Formula 1: `Tst = 1.21·Q/d + M·S²` (lb). Q is the driver torque in lb·in, d the driver PD in inches, and S the belt speed/1000 in ft/min. Use the minimum Tst if the formula gives less. [Gates] — [Gates LP&P p.65](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- "Registration Drives … Higher belt installation tensions help in increasing belt tensile modulus as well as in increasing meshing interference, both reducing backlash. … As a beginning point, use values from Table 8 multiplied by 1.5 to 2.0." [Gates] — [Gates LP&P p.65](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Measuring: force/deflection is "1/64" per inch of span length at mid-span" (span `t = √(CD² − ((PD−pd)/2)²)`). The deflection force is `(Tst + t·Y/L)/16` minimum and `(1.1·Tst + t·Y/L)/16` maximum. Gates calls this method "not always very accurate" on small drives. Re-installed used belts get 0.7–0.8 Tst. [Gates] — [Gates LP&P p.65](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Gates also describes "Shaft Separation" (force on a movable shaft, which Gates says can be more accurate) and "Idler Force", where tension is applied "manually, or with a spring. Either way, the idler should be locked down after the appropriate tension has been applied". The required force is the **vector sum of the two span tensions** at the moving element. The Gates Sonic Tension Meter "measures the natural frequency of a free stationary belt span and instantly computes the static belt tension based upon the belt span length, belt width, and belt type". [Gates] — [Gates LP&P p.66](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- "Dynamic spring loaded idlers are generally not recommended for synchronous belt drives … should never be used on the tight (or load carrying) side … dynamic spring loaded idlers are never recommended for belt drive applications that reverse rotational direction." A spring "to apply a predetermined force against a tensioning idler … The idler is typically locked down after belt installation" is endorsed. [Gates] — [Gates LP&P p.68, V.D](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Installation allowance: "When space is at a premium, the necessary installation allowances should be determined experimentally using actual production parts." Also: "A small amount of belt tension decay can be expected within the first several hours of operation." [Gates] — [Gates LP&P p.67, IV.A and IV.C](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Voron: A/B belts "approximately 110Hz", measured by plucking a "150mm section of belt" with the X/Y idler centres 150 mm from the front idler centres. "110hz equals roughly 2lb of belt tension here, which is on the lower end of the range." "Tightening one will also tighten the other." Voron 2.4 Z belts: "140hz". Apps: Spectroid, Sound Spectrum Analysis, and the Gates Carbon Drive app. [Project docs] — [Voron docs, Secondary printer tuning](https://docs.vorondesign.com/tuning/secondary_printer_tuning.html)
- Prusa Core One: "optimal tension is between 85 Hz to 95 Hz"; "A difference of up to 8 Hz between belts is acceptable"; "tighten both tensioner bolts evenly and alternately". MK3/S: belt-status numbers of about 250 (X) and 275 (Y), ±15. MK4/MK3.9 use a phone belt-tuner app. [Project docs] — [Prusa KB Belt tuning wizard](https://help.prusa3d.com/article/belt-tuning-wizard_973716); [Prusa KB Adjusting belt tension](https://help.prusa3d.com/article/belt-tension_112380)
- MPCNC/V1 Engineering: "You want equal tension in all four belts (6-10lbs)", and "for 6 mm belts the tension should be 6 lbs". A test rig hung a 6 lb weight and measured frequency at 200–350 mm spans with Spectroid. [Community] — [V1E forum, Belt tension test rig](https://forum.v1e.com/t/belt-tension-test-rig/32996)
- Rehorst: in CoreXY, "The tensions in the two belts should be adjusted so that the X axis is square with the Y axis". He calls the claim that both belts must be equal length "completely wrong". [Community expert] — [Rehorst](https://drmrehorst.blogspot.com/2018/08/corexy-mechanism-layout-and-belt.html). Note that this contradicts the Voron manual's "exactly the same length" ([Wikipedia: Voron 2.4](https://en.wikipedia.org/wiki/Voron_2.4)). Voron's rule is about matching tension and frequency at equal spans, not about kinematics.
- Common printed tensioners: an M3 screw and captive nut pulling an idler block (many Ender 3 X tensioners use "M3 bolt/nut with an allen key"), knob-screw tensioners (Ender 3 V2 stock), and an idler slid and locked by nuts (Ender 3: "loosen the two nuts … lever … then tighten"). [Community] — [Printables minimalist Ender 3 X tensioner](https://www.printables.com/model/48121-minimalist-ender-3-x-axis-tensioner); [3DPrinterly](https://3dprinterly.com/how-to-properly-tension-3d-printer-belts/)

### Inferences
- **[Computed] Units:** 2MGT 6 mm Table 8 = 10 lb = **44.5 N**; 9 mm = 17 lb = **75.6 N**. Minimums are 9.3 N and 14.2 N. Registration ×1.5–2 gives 67–89 N (6 mm) and 113–151 N (9 mm).
- **[Computed] Frequency ↔ tension.** For a taut string, T = 4·μ·L²·f². Gates' centrifugal term M·S² (S in kft/min) equals (w/g)·v², so w ≈ M/8.63 lb/ft. That gives **μ ≈ 6.7 g/m (6 mm) and ≈ 10.2 g/m (9 mm)** for 2MGT. Voron's 110 Hz over 150 mm is then T ≈ 4·0.0102·0.15²·110² ≈ **11 N (2.5 lb) on 9 mm**, consistent with Voron's "roughly 2lb", or ≈ 7.3 N on 6 mm. This is my derivation, not a published Gates μ. Hobby 2GT belts are 1.38 mm thick versus 1.52 mm for GT3, so their μ is probably somewhat lower. **Hobby printers therefore run near or just below Gates' minimum Tst (9.3/14.2 N) and far below its Table 8 general value.** That fits their very light loads (motion-transfer drives, in Gates' terms).
- **[Computed] Tensioner force:** an idler with 180° wrap carries 2·T. At Gates Table 8 tension that is 89 N (6 mm) or 151 N (9 mm); at Voron-level tension it is about 22 N. Printed idler mounts and their M3 screws should be sized for the higher figure.
- **[Computed] Travel:** the elastic stretch to reach tension T on a loop of length L is ΔL = T·L/EA. With EA ≈ 16.9 kN (6 mm, §6), 44.5 N on a 1 m loop is about 2.6 mm. The earlier inference adds ≥ 2 mm for one tooth of clamp quantisation, plus Gates' closed-loop length tolerance (§8), plus room to get the belt over flanges. A helper default of **≥ 6–10 mm tensioner travel** on a printer-sized axis is reasonable. This is a heuristic, not a sourced rule.
- Check to emit: the tensioner locks (screw or clamp), not a free spring, when the axis reverses. A spring may set the tension but must be locked afterwards (Gates).

### Gaps
- I found no published GT2 (2GT, 1.38 mm) linear mass density from Gates or a reputable maker. My μ derivation from Gates' M constant is an inference, and Gates gives two slightly different centrifugal formula constants (16.2×10⁶ in the formulas section versus M·S² in Formula 1).
- Voron's tension spec in newtons was not found. Prusa publishes frequencies but not the span lengths behind them, so they cannot be converted to N.
- I found no source giving the required tensioner travel for printer axes.

---

## 6. Stiffness and stretch: fibreglass vs steel cords, length effect, widths

### Takeaway
Gates gives a direct stiffness figure for 2MGT long-length (open) belt: **3.8 lb (16.9 N) for 0.1% elongation on 6 mm and 5.7 lb (25.4 N) on 9 mm**. So **EA ≈ 16.9 kN (6 mm) and ≈ 25.4 kN (9 mm)**, about **2.8 kN per unit strain per mm of width**. Rated working tension is about 39 lb (6 mm) and 64 lb (9 mm), and minimum breaking strength is 125 lb and 190 lb. A span of length L has stiffness k = EA/L. A carriage between two spans has k = EA(1/L₁ + 1/L₂), which is lowest at mid-travel. Steel-cord belts stretch less but tolerate small pulleys poorly; fibreglass is the standard for 16–20T printer pulleys.

### Cited Findings
- Gates Table 6, PowerGrip Long-Length Belting Specifications, 2MGT GT3 (2 mm). Rated working tension Ta (lb) for 12/14/16/18/20/30/45-groove pulleys: **4 mm 23–24; 6 mm 38, 39, 39, 39, 39, 39, 39; 9 mm 62, 63, 64, 64, 65, 65, 63**. Minimum breaking strength: **4 mm 85 lb, 6 mm 125 lb, 9 mm 190 lb**. Tension for 0.1% elongation: **4 mm 2.6 lb, 6 mm 3.8 lb, 9 mm 5.7 lb**. Width tolerance on spiral-cut belting is +0.8/−1.2 mm. [Gates] — [Gates LP&P p.54 Table 6](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- "The standard tensile cord used in rubber synchronous belts is fiberglass. Fiberglass has a high tensile modulus, is dimensionally stable, and has excellent flex-fatigue characteristics." "Aramid tensile cords used in small synchronous belts generally have only a marginally higher tensile modulus in comparison to fiberglass." [Gates] — [Gates LP&P p.63, J. Registration](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Registration error has three sources: "belt elongation, backlash, and tooth deflection". For static registration (point-to-point), backlash dominates and "the effects of belt elongation and tooth deflection do not have any influence". For dynamic registration (contouring), all three count. [Gates] — [Gates LP&P p.63](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Wang et al. tensile-tested GT2 rubber-fibreglass belts of 400 and 760 mm to rupture. Their stiffness model is `k_i(t) = C_sp·b/L_i(t)` (C_sp is nominal specific stiffness, b the width, L_i the span length). The stress-strain is "hyper-elastic", and a cubic fit gives R² > 0.999. In the low-strain region, a linear fit has slope **C ≈ 2013.8** (R² 0.957). Belts "will not reach more than 20 − 30% of the belt breaking strength during normal use". Failure was sudden glass-fibre tearing. [Academic preprint] — [Wang, Si, Chadha, Allison, Wissa, *Nominal Stiffness Evaluation and Regression Analysis of GT-2 Timing Belts*, engrXiv 309](https://engrxiv.org/preprint/view/309)
- Rehorst: "steel reinforced belts will stretch less at any given tension", but "glass reinforced belts are much more flexible". Steel-core belts need larger minimum pulley diameters because of fatigue at small bend radii. [Community expert] — [Rehorst](https://drmrehorst.blogspot.com/2018/08/corexy-mechanism-layout-and-belt.html)
- Community report: steel-wire belts on 16T pulleys "cracked after printing about 20 hours"; moving to 20T resolved it. [Community] — [Makerforums thread (via search summary)](https://forum.makerforums.info/t/hello-guys-is-anyone-using-this-type-of-belts-in-3d-printers/46253)
- Widths in practice: Voron uses 6 and 9 mm (9 mm on the A/B belts of larger machines; the Trident kits ship 6 mm, per vendor lists). Ender 3 and Prusa MK-series use 6 mm. V1E users advise "6mm will work in a pinch but if you have to buy some only buy 9-10mm" for the MPCNC. [Project docs/community] — [Wikipedia: Voron 2.4](https://en.wikipedia.org/wiki/Voron_2.4); [V1E forum, 9mm GT2 belt](https://forum.v1engineering.com/t/9mm-gt2-belt-source-will-6mm-work/9580)

### Inferences
- **[Computed]** EA_6 = 3.8 lb × 4.448 / 0.001 = **16.9 kN**; EA_9 = **25.4 kN**. Both are about **2.82 kN/mm of width**, which is a Gates-derived C_sp for 2MGT. If Wang et al.'s σ is in MPa on a 6 × 1.38 mm gross section, their C ≈ 2014 MPa gives EA ≈ 16.7 kN. That agrees with Gates to within 2%, though the units are my assumption because the preprint text does not state them.
- **[Computed]** Carriage stiffness on an open-belt axis whose loop length between motor pulley and idler is L_loop, with the carriage at mid-travel: k_min = 4·EA/L_loop. For 6 mm: L_loop = 600 mm gives ≈ 113 N/mm and 1000 mm gives ≈ 68 N/mm. For 9 mm, multiply by 1.5. Doubling the axis length halves the stiffness, which is the case for 9 mm belts on long axes. Pretension must stay above about half the peak acceleration force, or the slack side goes slack and stiffness halves. At Gates Table 8 tension, a 6 mm belt tolerates about 89 N peak force (2 × 44.5). At Voron-level tension, about 15–22 N.
- **[Computed]** Strain at Gates Table 8 tension: 44.5/16900 ≈ 0.26%, which is 2.6 mm per metre of belt. This sets tensioner travel (§5).
- Belt width rule of thumb for the helper: default 6 mm; recommend 9 mm when the belt loop exceeds about 1 m, the carriage mass is high, or a stiffness target (N/mm) is not met at 6 mm. The rated working tension (39 lb for 6 mm, ≈ 170 N) is far above printer loads, so width is chosen for **stiffness, not strength**.

### Gaps
- Gates says tensile-modulus data are available from Product Application Engineering. The only published modulus is the 0.1% elongation column above. No steel-cord GT2 modulus or minimum-pulley figure from a manufacturer was found.
- I found no data on the stiffness of tooth deflection (pulley mesh compliance) for GT2, which Gates says is best found by experiment.

---

## 7. Belt and pulley alignment: parallelism, flanges, CoreXY heights

### Takeaway
Gates allows combined angular and parallel misalignment of **"1/4"** (printed with an inch-mark glyph; almost certainly 1/4°). Angular misalignment matters more, because belts "track downhill". Flanging rules: two-pulley drives flange one pulley on both sides, or each pulley on opposite sides. Long spans (≥ 12× the small pulley diameter, which describes every printer axis) should be flanged on both sides. Face width = belt + 1.0 mm if flanged, + 3.0 mm if unflanged. Flange height is ≥ 1.10 mm (nominal 1.50 mm). In CoreXY, every variable-length span must be parallel to its rail in plan and elevation, so the two belts run at two heights with pulley tangents on the same lines.

### Cited Findings
- "The maximum allowable misalignment, angular and parallel combined, is 1/4”." The glyph in the PDF is a right double quote (U+201D); see the gap below. Angular misalignment means "the belt tensile cords are not loaded evenly, resulting in uneven tooth / land pressure and wear". Parallel misalignment "is not often found to be a problem … If clearance is always observable between the belt and all flanges on one side, then parallel misalignment should not be a concern". [Gates] — [Gates LP&P p.64, II. Drive Alignment](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Tracking: "Synchronous belts tend to track downhill to a state of lower tension or shorter center distance." "Drives with sprocket diameters less than the belt width are not generally recommended because belt tracking forces can become excessive." "Short belts can tend to exhibit higher tracking forces than long belts." [Gates] — [Gates LP&P p.62, G. Belt Tracking](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Flanging: "Two Sprocket Drives: … either one sprocket should be flanged on both sides, or each sprocket should be flanged on opposite sides. Multi Sprocket Drives: … either every other sprocket should be flanged on both sides, or every sprocket should be flanged on alternating sides." "Belts on drives with long spans (generally 12 times the diameter of the smaller sprocket or more) often require more lateral restraint … it is generally a good idea to flange the sprockets on both sides." Vertical shafts: at least one pulley flanged both sides, the rest at least on the bottom. [Gates] — [Gates LP&P pp.62–63, H. Sprocket Flanging](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Table 22 flange height for 2MGT: **minimum 1.10 mm, nominal 1.50 mm**. Table 23 face width over nominal belt width for 2MGT: **unflanged +3.00 mm, flanged +1.00 mm**. [Gates] — [Gates LP&P p.78](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Gates 2MR stock sprockets: the 20T 6 mm-belt sprocket 2MR-20S-06 has PD 0.501", OD 0.481" and flange dia 0.685" (17.4 mm). The 20T 9 mm sprocket has the same diameters. **PD − OD = 0.020" = 0.508 mm**, which confirms the 0.254 mm pitch-line differential that the earlier notes had only from droftarts and NopSCADlib. [Gates] — [Gates LP&P 2MR sprocket table](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Rehorst (CoreXY): the variable-length segments "must be kept parallel to their respective guide rails" in all three planes. In his demonstration, a non-parallel layout changed the belt loop length by about 10 mm over 200 mm of travel (1368.35 → 1358.45 mm), and "belts are very strong, and they will not stretch 10 mm". Stacked (two-level) layouts let pulleys share axles. Belt thickness matters: wrapping a pulley changes the effective radius, so measure the actual belts and pulleys before final layout. [Community expert] — [Rehorst](https://drmrehorst.blogspot.com/2018/08/corexy-mechanism-layout-and-belt.html)
- Voron 2.4: belts are "stacked on top of each other and without the crossover". [Project docs via Wikipedia] — [Wikipedia: Voron 2.4](https://en.wikipedia.org/wiki/Voron_2.4)

### Inferences
- **[Computed]** 20T PD 12.73 mm × 12 = 153 mm. Any printer span longer than this calls for flanging on both sides (Gates' long-span rule). Toothed idlers and pulleys in hobby kits are double-flanged, which is consistent.
- **[Computed]** The 1/4° limit means that over a 300 mm span the belt's lateral walk is tan(0.25°)·300 ≈ 1.3 mm. A helper can check pulley-axis parallelism and the coplanarity of the belt centreline: the offset between pulley belt-centres should stay within the face-width clearance (0.5 mm per side when flanged).
- CoreXY check: for each belt, the spans that change length with carriage motion must be parallel to the X or Y rail (in plan) and level (constant Z). The belt-height planes of the two belts must differ by ≥ belt width + clearance (≥ 7 mm for 6 mm, ≥ 10 mm for 9 mm) when stacked.
- The belt's pitch line should leave each pulley tangent at the pulley's PD (not OD), and the carriage clamp must hold the belt at that same tangent line. This is Rehorst's PBr-versus-Pr point.

### Gaps
- The "1/4" unit could not be resolved from the PDF text. Older Gates catalogues are commonly quoted as 1/4°, but I did not verify that.
- I found no quantified tolerance for a CoreXY belt being out of level.

---

## 8. Stock and lengths: closed loops, open belt, thickness and tooth height

### Takeaway
Gates 2MGT closed loops: the stock list is already in the earlier notes, from 74 to 1700 mm. Gates' full list also includes 1700 mm, and every length is a multiple of 2 mm. Hobby closed loops cluster at **110, 112, 122, 158, 160, 200, 280, 300, 400, 610, 760, 852 and 1220 mm**. Open belt is sold by the 100 mm, metre or 50 m spool. Thickness: **hobby GT2 ≈ 1.38 mm (0.75 mm tooth)**, **Gates GT3 2MGT 1.52 mm** (reference). Gates' closed-loop length tolerance is expressed as a centre-distance tolerance of **±0.20 mm up to 254 mm of belt, rising to ±0.38 mm at 1270 mm**.

### Cited Findings
- The Gates 2MR list in this LP&P edition includes the same set as the earlier notes plus 2MR-74, 76, 124, 130, 132, 142, 186, 208, 224, 242, 264, 286, 288, 318, 332, 356, 392, 428, 430, 502, 544, 660, 848 and 1700. Lengths marked with a bullet are stocked. [Gates] — [Gates LP&P 2MR belt length table](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Table 15, Overall Belt Thickness (ref): **2MGT GT3 2 mm, 0.060 in, 1.52 mm**; MXL 1.14 mm. Thickness tolerance is ±0.38 mm (standard) or ±0.25 mm (Class 2 grind, the default for belts > 140 mm). "Add 0.080" (2.03 mm) to sprocket OD for approx. diameter over belt dimension" for 2 mm GT3. [Gates] — [Gates LP&P pp.14, 72](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Table 11, Centre Distance Tolerances for single-sided belts (belt length → ±CD): ≤ 254 mm ±0.20; 254–381 ±0.23; 381–508 ±0.25; 508–762 ±0.30; 762–1016 ±0.33; 1016–1270 ±0.38; 1270–1524 ±0.41 mm. Width tolerance for 3–11 mm belts ≤ 838 mm long is +0.4/−0.8 mm. [Gates] — [Gates LP&P p.72 Tables 11 and 13](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Hobby GT2: NopSCADlib `GT2x6 = ["GT2", 2.0, 6, 1.38, 0.75, 0.254]` (thickness 1.38, tooth height 0.75), which the earlier notes already cover. Rehorst says GT2 belts are "typically 1.4–1.8mm" thick. [Library/community] — [NopSCADlib belts.scad](https://github.com/nophead/NopSCADlib/blob/master/vitamins/belts.scad); [Rehorst](https://drmrehorst.blogspot.com/2018/08/corexy-mechanism-layout-and-belt.html)
- Hobby closed-loop lists: "110, 112, 122, 158, 200, 280, 300, 400, 610, 852 mm" (6 mm); another vendor offers "110, 160, 200, 280, 300, 400, 610, 760, 852, 1220 mm". [Vendor] — [VXB GT2 closed loop](https://vxb.com/products/gt2-closed-loop-timing-belt-2gt-6mm-synchronous-dr); [search summary of Tinytronics/makerstore listings](https://www.tinytronics.nl/en/mechanics-and-actuators/parts/timing-belts)
- Open belt: Gates LL-2GT-6 "RF (Reinforced)" is sold "in 100mm increments" by West3D; Voron kits use 5–6 m; OpenBuilds sells by the foot or as a 50 m spool. Gates' long-length 2MGT has a maximum continuous length of 300 ft and a minimum order of 50 ft. [Vendor/Gates] — [West3D LL-2GT-6](https://west3d.com/products/gates-gt2-open-belt-ll-2gt-6-6mm-wide-voron-v0-v1-v2-switchwire); [Gates LP&P Table 6](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Profile families: West3D sells both "GATES GT3 Open Belt … LL-2MGT-6 / LL-2MGT-9" and "GT2 … LL-2GT-6". Gates says GT3 belts run in GT2 sprockets. [Vendor/Gates] — [West3D GT3 open belt](https://west3d.com/products/gates-gt3-open-belt-6mm-9mm-ll-2mgt-6-ll-2mgt-9); [Gates LP&P p.14](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)

### Inferences
- The helper's closed-loop snap should use two catalogues: Gates 2MR (authoritative, 2 mm steps, sparse) and a "hobby common" list (110–1220 mm, above). It should report the centre-distance tolerance from Table 11 next to the solved centre distance, so the designer sees whether a fixed-centre layout is viable (Gates' fixed-centre limit of 0.05–0.08 mm, from the earlier notes, is tighter than the belt's own ±0.2–0.4 mm). So **closed loops in printed machines need an adjustable centre or idler**.
- For an open belt, the purchased length = path length + 2 × clamp engagement (≥ 12 mm each) + any doubled-back tail. Round up to an even mm (whole teeth).
- Model thickness by family: GT2 (2GT) 1.38 mm, GT3 (2MGT) 1.52 mm. Both have a 0.75 mm tooth and a 0.254 mm pitch-line offset.

### Gaps
- No Gates datasheet for the hobby-market "LL-2GT" (as opposed to 2MGT) giving its thickness, tooth height or modulus was found; the 1.38 mm figure rests on NopSCADlib.
- The hobby closed-loop "standard" lengths are vendor lists, not a standard; they vary by vendor.

---

## 9. Failure modes and the rules that prevent them

### Takeaway
The failure modes are: **ratcheting (tooth skip)** from low tension, too few teeth in mesh, or a flexible frame; **tooth shear** with fewer than 6 teeth in mesh or too-small pulleys; **edge wear and flange failure** from angular misalignment, small pulleys, or a pulley narrower than the belt; **cord fatigue** from small pulleys or backside idlers (worse for steel cord); **tension decay** in the first hours; **over-tension** in fixed-centre drives, where belt-length tolerance alone can vary tension "by a factor of 3 or more". Each maps to a check above.

### Cited Findings
- Pre-tension is needed "to prevent belt ratcheting under peak loading, to compensate for initial belt tension decay, and to pre-stress the drive framework". [Gates] — [Gates LP&P p.64, III.A](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- "Proper belt installation tension and rigid drive bracketry and framework is essential in preventing belt tooth jumping under peak torque loads. It is also helpful to design with more than the normal minimum of 6 belt teeth in mesh to ensure adequate belt tooth shear strength." [Gates] — [Gates LP&P p.61](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Installation: the belt must be "fully seated in the sprocket grooves before applying final tension … Failure to do this may result in an under-tensioned condition with the potential for belt ratcheting." [Gates] — [Gates LP&P p.67, IV.B](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Fixed-centre drives: with a long belt and small sprockets on a short centre at one extreme, and the opposite at the other, "Belt tension in these two cases can vary by a factor of 3 or more with a standard fiberglass tensile cord". Gates: "Do not use a fixed center design for drives requiring high motion quality or registration precision." [Gates] — [Gates LP&P p.67, IV.D](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Misalignment: "high belt tracking forces, uneven belt tooth wear, high noise levels, and tensile cord failure". Overloaded edge cords fail first, and the failure "propagates across the entire belt width". High tracking forces cause "accelerated belt edge wear, sometimes leading to flange failure or belts tracking off of the sprockets". [Gates] — [Gates LP&P p.64](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Backlash grows with tooth clearance. Gates says alterations that reduce it "typically result in increased belt wear, increased drive noise and shorter drive life". [Gates] — [Gates LP&P p.64](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Gates sets the 60° minimum wrap specifically "to minimize the potential for belt ratcheting" on loaded sprockets. [Gates] — [Gates LP&P p.68](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)
- Printed GT2 pulleys "tend to skip some teeth quite easily … in high torque applications" (already in the earlier notes; Teeuw). Steel-cord belts on 16T cracked after about 20 h (community). Non-parallel CoreXY belts cause binding or motor slip (Rehorst). Smooth tooth-side idlers squeak (Prusa forum). [Community] — [Teeuw](https://michaelteeuw.nl/post/pulley-power); [Rehorst](https://drmrehorst.blogspot.com/2018/08/corexy-mechanism-layout-and-belt.html); [Prusa forum](https://forum.prusa3d.com/forum/original-prusa-i3-mk3s-mk3-assembly-and-first-prints-troubleshooting/x-axis-idler-623h-bearing-oscillating-and-making-a-sharp-squeaking-noise/)
- EleksDraw: slack can be left "in just one section of the belt" on a multi-span path. This is the same issue Gates addresses by rotating the system by hand to equalise span tension during installation. [Community/Gates] — [HackSpace review](https://magazine.raspberrypi.com/articles/eleksmaker-eleksdraw-review); [Gates LP&P p.67](https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf)

### Inferences
Check list for an aicad `BeltDrive` helper, each sourced above:

| Check | Rule | Source |
|---|---|---|
| Teeth in mesh, driving pulley | floor(arc·n/360) ≥ 6; warn 3–5 (×0.4–0.8); error ≤ 2 | Gates p.68, 104 |
| Wrap, driving pulley | ≥ 60° | Gates p.68 |
| Min toothed pulley or idler | ≥ 12T (2MR stock minimum); prefer ≥ 16–20T for printers | Gates Table 9, sprocket table |
| Smooth idler on belt back | OD ≥ 12.7 mm, flat, uncrowned | Gates Table 9 |
| Smooth idler on tooth side | OD ≥ 25.4 mm (40T PD), else warn noise and wear | Gates p.67–68 |
| Pulley diameter vs belt width | OD ≥ belt width | Gates p.62 |
| Face width | belt + 1.0 mm (flanged) / + 3.0 mm (unflanged) | Gates Table 23 |
| Flange height | ≥ 1.10 mm (nominal 1.50) above OD | Gates Table 22 |
| Flanging | spans ≥ 12×d_small → flange both sides; else alternating | Gates p.62–63 |
| Clamp engagement | ≥ 6 teeth (12 mm) per end | Polytech; BRECOflex ≥ 5 |
| Tension (open, printer) | report the target per span: Gates min 9.3/14.2 N, general 44/76 N (6/9 mm); Voron ≈ 110 Hz @150 mm | Gates Tables 7–8; Voron |
| Tensioner | lockable; no free spring on a reversing drive; travel ≥ 2 mm clamp step + stretch | Gates p.67–68; Prusa 1–2 teeth |
| CoreXY spans | length-varying spans parallel to rails and level; belt planes separated | Rehorst |
| Stiffness report | k = EA(1/L₁ + 1/L₂), EA ≈ 2.8 kN/mm × width | Gates Table 6 (computed) |
| Fixed centres | disallow for printers (closed loops need an adjustable idler) | Gates p.67 |

### Gaps
- I found no hobby-specific failure statistics (for example tooth-skip thresholds in N for printed or aluminium 20T pulleys at given tensions).
- I found no data on belt life versus pulley size for GT2 at printer duty cycles.
