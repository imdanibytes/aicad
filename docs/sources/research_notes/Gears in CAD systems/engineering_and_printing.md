# Gear engineering and 3D-printing practice for a gear abstraction (aicad)

Scope: the involute and planetary rules a CAD gear tool must get right, what dedicated gear tools compute, and how makers get FDM (PLA/PETG) gears to work. Notation: m = module, z = tooth count, α = reference pressure angle (normally 20°), x = profile shift coefficient, αw = working pressure angle, inv α = tan α − α (radians). Subscript 1 = pinion/external gear, 2 = mating gear or internal (ring) gear.

Research budget note: about 30 tool calls were used. Several primary pages (the KHK internal-gear PDF, the KHK contact-ratio PDF, the PMC wear paper, Sculpteo, Roymech, and the Miskolc printed-gear paper) could not be fetched (404, 403, CAPTCHA or connection refused). Where a fact comes only from a search-engine snippet and not from a fetched page, it is marked "(snippet)".

## Involute fundamentals (circles, addendum/dedendum, tooth thickness, profile-shifted centre distance, undercut)

### Takeaway
The standard spur formulas are simple and agreed: d = zm, db = d·cos α, da = d + 2m, df = d − 2.5m (addendum 1.0m, dedendum 1.25m). With profile shift, the centre distance comes from inv αw = 2·tan α·(x1+x2)/(z1+z2) + inv α and a = ((z1+z2)/2 + y)·m. Undercut starts below zc = 2/sin²α, which is 17 at 20°. A positive shift x ≥ 1 − z·sin²α/2 removes it. The tool must also guard against the opposite limit, a pointed tip from too much positive shift.

### Cited Findings
- Standard spur gear (KHK): reference diameter d = z·m; base diameter db = d·cos α; tip diameter da = d + 2m; root diameter df = d − 2.5m; addendum ha = 1.00m; tooth depth h = 2.25m; centre distance a = (z1 + z2)·m/2 — [KHK, Calculation of gear dimensions](https://khkgears.net/new/gear_knowledge/gear_technical_reference/calculation_gear_dimensions.html)
  - Dedendum is h − ha = 1.25m. The root clearance is 0.25m.
- BOSL2's gear library sets the default clearance at the bottom of the tooth valleys to "module/4", which is the same 0.25m — [BOSL2 gears.scad wiki](https://github.com/BelfrySCAD/BOSL2/wiki/gears.scad)
- Profile-shifted external pair (KHK):
  - working pressure angle: inv αw = 2·tan α·(x1 + x2)/(z1 + z2) + inv α;
  - centre-distance modification coefficient: y = ((z1 + z2)/2)·(cos α/cos αw − 1);
  - centre distance: a = ((z1 + z2)/2 + y)·m;
  - addenda: ha1 = (1 + y − x2)·m and ha2 = (1 + y − x1)·m;
  - da = d + 2ha and df = da − 2h.

  Source: [KHK](https://khkgears.net/new/gear_knowledge/gear_technical_reference/calculation_gear_dimensions.html)
- Involute function: inv α = tan α − α (radians). αw is found by inverting inv, from tables or numerically — [KHK](https://khkgears.net/new/gear_knowledge/gear_technical_reference/calculation_gear_dimensions.html)
- Profile-shifted internal pair (KHK):
  - inv αw = 2·tan α·(x1 − x2)/(z2 − z1) + inv α;
  - y = ((z2 − z1)/2)·(cos α/cos αw − 1);
  - a = ((z2 − z1)/2 + y)·m;
  - external gear: ha1 = (1 + x1)·m and da1 = d1 + 2ha1;
  - internal gear: ha2 = (1 − x2)·m and da2 = d2 − 2ha2. The internal gear's "tip" circle is smaller than its reference circle.

  Source: [KHK](https://khkgears.net/new/gear_knowledge/gear_technical_reference/calculation_gear_dimensions.html)
- Undercut limit: zc = 2/sin²α, which gives 17 teeth at α = 20° for unshifted gears — [Gear Solutions / KHK, "Addendum modification and undercut"](https://gearsolutions.com/departments/tooth-tips/addendum-modification-and-undercut/)
  - The same source says "gears with 16 teeth or less can be usable if their strength and contact ratio still meet the design requirements" (same URL).
- Shift needed to avoid undercut: x = 1 − z·sin²α/2. Applying positive shift makes "the tooth tip becomes pointed", so the top-land thickness sa must be checked. The source works an example of m = 2, z = 16, x = 0.3 — [Gear Solutions](https://gearsolutions.com/departments/tooth-tips/addendum-modification-and-undercut/)
- For each tooth count there is a lower critical shift (below it the tooth is undercut) and an upper critical shift (above it the tip becomes pointed) — [Cambridge/UWA DAN gear notes on generation](https://danotes.mech.uwa.edu.au/gears/generation/generation.html) (snippet)
- BOSL2 on minimum teeth: "The minimum number of teeth to avoid undercutting is 17 for a pressure angle of 20, but it is 32 for a pressure angle of 14.5 degrees." BOSL2 applies profile shift automatically to low-tooth-count gears, through `auto_profile_shift()`, unless `profile_shift=0` is passed — [BOSL2](https://github.com/BelfrySCAD/BOSL2/wiki/gears.scad)
- A maker guide gives a "minimum tooth count 12 to 14 teeth" to prevent undercut at 20°. This is a looser, practical figure — [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips)
- Sculpteo, as reported by a search snippet, says the minimum drops "to a minimum of 9" at 25°. This conflicts with zc = 2/sin²25° ≈ 11.2. Treat it as unreliable — [Sculpteo blog](https://www.sculpteo.com/blog/2019/11/20/3d-printed-gears-pro-design-tips-and-software-advice/) (snippet; the page returned 403)

### Inferences
- These values are computed from the cited formulas, not quoted:

  | Pressure angle | zc = 2/sin²α | Undercut-free from |
  |---|---|---|
  | 14.5° | ≈ 31.9 | 32 teeth |
  | 20° | ≈ 17.1 | 17 teeth |
  | 25° | ≈ 11.2 | 12 teeth |

  The shift that avoids undercut for z = 12 at 20° is x = 1 − 12·0.117/2 ≈ 0.30.
- A tool should default to x = max(0, 1 − z·sin²α/2) for small pinions, as BOSL2 does. It should then check the top land: sa > 0, and practically sa ≥ about 0.25m for printing; the 0.25m is my suggestion, not a sourced figure.
- The "practical 14 at 20°" in the brief comes from the AGMA/Dudley practice of accepting slight undercut, roughly 14 teeth. I did not find a fetchable source for it, so it is under Gaps.
- Tooth thickness at the reference circle is s = π·m/2 + 2·x·m·tan α, with backlash taken off as a thinning. This is the standard KHK/ISO 21771 form, but I did not get it from a fetched page in this session; verify it before encoding it.

### Gaps
- No fetched source for the "practical 14 teeth at 20°" figure, or for the AGMA "5/6 of theoretical" rule.
- I did not fetch an ISO 21771 or ISO 53 summary. The basic-rack values (ha = 1.0m, hf = 1.25m, root fillet radius ρf = 0.38m, α = 20°) are not confirmed here from ISO text.
- I did not fetch a source for the tooth-thickness formula or for the top-land formula (sa).

## Internal gears: involute, trochoid and trimming interference; minimum ring−pinion tooth difference

### Takeaway
Internal gears add three failure modes that external pairs do not have. KHK's thresholds for standard (unshifted) 20° gears are a ring above 34 teeth, to avoid involute interference at the ring tip, and a tooth difference z2 − z1 above 9, to avoid trochoid interference. Trimming interference blocks radial assembly when the tooth counts are close. Planetaries that meet the coaxial condition (z_ring − z_planet = z_sun + z_planet) normally clear the trochoid limit easily, so the risk sits mainly in small-difference designs.

### Cited Findings
- **Involute interference** "occurs when the distance between the dedendum of the external gear and the addendum of the internal gear is too narrow". It is prevalent when the external gear has few teeth — [Gear Solutions, "Internal ring gears – design and considerations"](https://gearsolutions.com/departments/tooth-tips/internal-ring-gears-design-and-considerations/)
- KHK's condition: the internal gear's tip circle must lie outside its base circle (da2 ≥ db2/cos αa2). For standard 20° internal gears this requires z2 > 34 — [KHK](https://khkgears.net/new/gear_knowledge/gear_technical_reference/calculation_gear_dimensions.html)
- **Trochoid interference** is interference "at the addendum of the external gear and at the dedendum of the internal gear during recess tooth action". It happens when the tooth-count difference is small. For α = 20° with a standard internal gear it is avoided "if the difference of the number of teeth, z2 – z1, is larger than 9" — [Gear Solutions](https://gearsolutions.com/departments/tooth-tips/internal-ring-gears-design-and-considerations/)
  - KHK's page, as summarised, states z2 − z1 ≥ 9 — [KHK](https://khkgears.net/new/gear_knowledge/gear_technical_reference/calculation_gear_dimensions.html)
  - So the sources differ on "> 9" versus "≥ 9". Use > 9 to be safe.
- **Trimming interference** "occurs in the radial direction in that it prevents the pulling of the gears apart". The mesh must then be assembled by sliding the gears together axially. It happens when the tooth counts are very close. The same mechanism can break a pinion cutter while the internal gear is being cut — [Gear Solutions](https://gearsolutions.com/departments/tooth-tips/internal-ring-gears-design-and-considerations/)
  - KHK gives the limit as a table of z2 − z0 against pinion-cutter tooth count, for z0 from 15 to 100 — [KHK](https://khkgears.net/new/gear_knowledge/gear_technical_reference/calculation_gear_dimensions.html)
  - The article also has a table for profile-shifted cutters, with x0 = 0.0075·z0 + 0.05 — [Gear Solutions](https://gearsolutions.com/departments/tooth-tips/internal-ring-gears-design-and-considerations/)

### Inferences
- For a 3D printer there is no pinion cutter. Trimming interference therefore matters only as an assembly constraint: a planet may not be insertable radially into the ring, so it must slide in axially. That is usually how printed planetaries assemble anyway.
- Involute and trochoid interference, by contrast, are kinematic. They will bind printed gears, and backlash will not fully cure them.
- Coaxial planetaries have z_ring − z_planet = z_sun + z_planet ≥ 2·12 = 24 for practical tooth counts. The trochoid limit (> 9) is therefore automatically met in a simple planetary.
- The ring > 34 rule fails only for tiny rings, for example sun 8 with planets 12 gives a ring of 32. A tool should still check it.
- A tool should run these checks numerically, by sweeping the tooth-profile envelope and testing for overlap, rather than relying only on the tabulated thresholds. The thresholds apply only to standard, unshifted 20° gears.

### Gaps
- I could not retrieve the closed-form equations for involute, trochoid and trimming interference. These are KHK equations 5 to 9 in the internal-gear article: the article's equations are images, and the KHK PDF returned 404.
- No source covered how backlash or tip relief changes the interference limits for printed gears.

## Contact ratio

### Takeaway
The contact ratio is the length of the line of action divided by the base pitch, and the commonly cited minimum is 1.2. Normal spur values are about 1.2 to 1.8. The tool should compute it for both the sun–planet and the planet–ring meshes, after applying any backlash-driven tip trimming.

### Cited Findings
- Definition: mc = q_t/p, the arc of action over the circular pitch, or equivalently mc = L_ab/(p·cos φ), the length of action over the base pitch. "The contact ratio should be at least 1.2" — [IIT Kharagpur DOME lecture notes (Shigley-based)](https://facweb.iitkgp.ac.in/~jeevanjyoti/teaching/dome/2025/notes/gears.pdf)
- University of Florida lecture notes, as reported by a snippet: a recommended minimum of 1.2, with typical spur pairs at 1.5 or higher — [UF ABE4171, Kinematics of Gears](https://abe.ufl.edu/faculty/tburks/Presentations/ABE4171/Kinematics%20of%20Gears.pdf) (snippet)
- B&D Gears, as reported by a snippet: the practical minimum is 1.1 to 1.2, normal values are 1.2 to 1.8, and high-contact-ratio gears exceed 2.0 — [bdgears.com](https://bdgears.com/contact-ratio-in-gear-transmission/) (snippet)
- KHK computes the transverse contact ratio εα for spur gears from the tip radius, reference radius, centre distance, working pressure angle, reference pressure angle and module. The formula is an image on the page — [Gear Solutions / KHK, "The importance of contact ratios"](https://gearsolutions.com/departments/tooth-tips/the-importance-of-contact-ratios/)
- High-contact-ratio internal gears (εα > 2) bring more load capacity, more uniform torque and less noise — [Croatian research bibliography, HCR internal gears](https://www.bib.irb.hr/526192?rad=526192) (snippet)

### Inferences
- These are the standard explicit forms, consistent with the variables KHK lists. I did not verify their text from a fetched page.
  - External pair: εα = [√(ra1² − rb1²) + √(ra2² − rb2²) − a·sin αw] / (π·m·cos α).
  - Internal pair: εα = [√(ra1² − rb1²) − √(ra2² − rb2²) + a·sin αw] / (π·m·cos α), where ra2 is the internal gear's (smaller) tip radius.
- Printed gears with backlash are effectively at a slightly larger centre distance and have thinner teeth. Both lower εα, so a 1.2 minimum computed on nominal geometry leaves little margin.
- A printing-oriented tool could warn below 1.3 on nominal geometry. This threshold is my suggestion, not a sourced figure.

### Gaps
- I found no source giving the internal-pair contact ratio formula in fetchable text.
- I found no source quantifying how much contact ratio FDM backlash costs.

## Planetary gearsets: coaxial, assembly and neighbour conditions; ratios; tooth-count selection; phasing

### Takeaway
A simple planetary needs four checks:
- **Coaxial:** z_r = z_s + 2·z_p for unshifted gears. In general the sun–planet and planet–ring centre distances must be equal.
- **Assembly:** (z_s + z_r)/N must be an integer for equally spaced planets.
- **Neighbour:** the planet tip diameter must be less than 2a·sin(π/N).
- **Ratio:** from Willis's equation.

Designers enumerate the candidate tooth counts and filter them through these checks. The filter is severe: Hewland's 5:1 example goes from 77 candidates to 24 after the assembly check, to 12 after package and tip-clash checks, and to 6 after the hunting-ratio check.

### Cited Findings
- **Coaxial condition:** |a12| = |a23|, that is, the sun–planet and planet–ring centre distances are equal. Equivalently |dw1 + dw2| = |dw2' + dw3|, using operating pitch diameters, which is the profile-shift-correct form — [drivetrainhub, Chapter 4 Planetary Gears (C. Glinsky)](https://raw.githubusercontent.com/drivetrainhub/notebooks-gears/master/geometry/Chapter%204%20-%20Planetary%20Gears.ipynb)
  - The unshifted form is "the number of teeth of the outer gear equals the sum of the number of teeth of the sun gear and twice the number of teeth of the planetary gears" — [Tu-Sofia paper](https://e-university.tu-sofia.bg/e-conf/files/169/paper_10.47978@TUS.2022.72.01.006.pdf) (snippet)
  - With profile shift, apply KHK's external-pair and internal-pair centre-distance formulas: a_sp = ((z_s + z_p)/2 + y_sp)·m must equal a_pr = ((z_r − z_p)/2 + y_pr)·m — [KHK](https://khkgears.net/new/gear_knowledge/gear_technical_reference/calculation_gear_dimensions.html)
- **Assembly condition:** (Z1 + Z3)/k = an integer, where Z1 is the sun, Z3 the ring and k the number of planets — [Atlantis Press, "Single Planetary Mechanism Teeth Matching Conditions"](https://www.atlantis-press.com/article/25846284.pdf) (snippet)
  - drivetrainhub writes it as k = (z1 − z3)/N being an integer. That source uses signed tooth counts, with the ring's z3 negative, so this equals (z_s + |z_r|)/N — [drivetrainhub](https://raw.githubusercontent.com/drivetrainhub/notebooks-gears/master/geometry/Chapter%204%20-%20Planetary%20Gears.ipynb)
  - The allowed planet positions are multiples of the "tick angle" θ̂ = 2π/(z1 − z3), which permits unequal spacing when the integer condition fails (same URL).
- **Neighbour (adjacency) condition:** the planet-to-planet centre distance is l = 2a·sin(π/N), and it requires l > d_a2, the planet tip diameter — [drivetrainhub](https://raw.githubusercontent.com/drivetrainhub/notebooks-gears/master/geometry/Chapter%204%20-%20Planetary%20Gears.ipynb)
  - In tooth counts for standard gears: z_p + 2 < (z_s + z_p)·sin(π/N) — [COMPAct, arXiv 2510.07197](https://arxiv.org/pdf/2510.07197) and [Atlantis Press](https://www.atlantis-press.com/article/25846284.pdf) (snippet; the formula appeared in the search summary of these results)
- **Ratios (Willis):** basic ratio u = z3/z1. Sun to carrier with the ring fixed: i = 1 − u. Ring to carrier with the sun fixed: i = 1 − 1/u. Both use signed z with the ring negative — [drivetrainhub](https://raw.githubusercontent.com/drivetrainhub/notebooks-gears/master/geometry/Chapter%204%20-%20Planetary%20Gears.ipynb)
- **Choosing tooth counts:** Hewland's 5:1 simple epicyclic example:
  - 77 candidate tooth sets meet the ratio;
  - "only 24 of these are viable when the planetary assembly condition is considered";
  - "only 12 will fit within our package volume and ensure no planet gear tip-to-tip clashes";
  - 6 remain after imposing a hunting ratio (no common factors).

  For compound planetaries, 0.2% of a 390,000-candidate space survives — [Hewland, Gearbox tooth count selection](https://powertrain.hewland.com/hub/gearbox-tooth-count-selection/)
- BOSL2's `planetary_gears()` "calculates tooth counts and angles for planetary assemblies achieving specified ratios", including planet phasing and angular spacing — [BOSL2](https://github.com/BelfrySCAD/BOSL2/wiki/gears.scad)
- A worked printed example (MIT HTMAA 2025): ring 72, sun 18, planets 27, ratio 1:5. It is coaxial (18 + 2·27 = 72), and (18 + 72)/3 = 30 is an integer — [MIT fab class, R. Hoffman week 3](https://fab.cba.mit.edu/classes/863.25/people/RyanHoffman/week3.html)

### Inferences
- In unsigned form, the ratios for each fixed member are:

  | Fixed member | Input → output | Ratio |
  |---|---|---|
  | Ring | sun → carrier | 1 + z_r/z_s (most common, 3:1 to about 10:1) |
  | Sun | ring → carrier | 1 + z_s/z_r (barely below 1:1 reduction) |
  | Carrier | sun → ring | −z_r/z_s (reversing) |

  These are derived from the cited signed formulas.
- A tool should search tooth counts for a target ratio R with the ring fixed:
  - choose z_s ≥ z_min, about 12 to 17, with shift for low counts;
  - set z_r = z_s·(R − 1), rounded;
  - require z_r − z_s to be even, because z_p = (z_r − z_s)/2 must be an integer (coaxial, unshifted);
  - check (z_s + z_r) mod N = 0, the neighbour condition, z_r > 34 and the size (z_r·m + 2m + wall < the envelope);
  - rank the survivors by ratio error and size.
- The search space is small enough to enumerate exhaustively. A non-expert agent should get a "nearest valid tooth sets" list, not a failure.
- When coaxial is off by one tooth, for example an odd z_r − z_s, profile shift can absorb it, using the KHK centre-distance formulas with x on the planet. A tool can offer this as an automatic fix.

### Gaps
- No primary-text source (KHK or Dudley) was fetched for the neighbour condition in tooth-count form. The derivation l = 2a·sin(π/N) > d_a(planet) is sourced, but the tooth-count form came only from a snippet.
- I found no source on recommended clearance between planet tips for printed gears.

## Meshing phase: rotating gears so their teeth interlock; planet phasing

### Takeaway
Two gears placed at the right centre distance still collide unless they are rotated so that a tooth of one faces a gap of the other along the line of centres. For gears with standard phasing, mating a gear means rotating it by half a tooth pitch plus the coupling term from the other gear's rotation. For planets, each planet's rotation is fixed by its angular position θ_i and the sun's rotation. Equal spacing works only when (z_s + z_r)/N is an integer. The mesh phase between planets is then in-phase, sequential, or counter-phase according to z_r mod N.

### Cited Findings
- BOSL2: "Tooth engagement phase involves rotating gears by half a tooth pitch relative to each other". `gear_dist()` computes the centre separation including profile shift, and `gear_shorten()` computes the tip shortening needed for profile-shifted pairs — [BOSL2](https://github.com/BelfrySCAD/BOSL2/wiki/gears.scad)
- drivetrainhub planet phasing:
  - transverse pitch angle ψ_t3 = 2π/z3;
  - q_3i = θ_i/ψ_t3;
  - phase angle φ_3i = 2π·(q_3i mod 1);
  - classification k_φ = |z3| mod N, where 0 is in-phase, 1 is sequential-phase, and other values are counter-phase.

  Source: [drivetrainhub](https://raw.githubusercontent.com/drivetrainhub/notebooks-gears/master/geometry/Chapter%204%20-%20Planetary%20Gears.ipynb)
- Patents describe planets deliberately arranged out of phase so that mesh force changes do not all occur at once — [search results, USPTO patents on planetary backlash/phase](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11181170) (snippet)

### Inferences
These are my own derivation, consistent with the cited assembly condition. Verify them with a geometric overlap test before relying on them.
- Define a gear's tooth phase toward direction θ as t = (θ − φ)·z/2π, where φ is the gear's rotation and a tooth centre sits at φ when t ≡ 0.
- **External pair.** Gear A sits at the origin with rotation φA, and gear B is centred at direction θ from A. The mesh condition is t_A + t_B ≡ 1/2 (mod 1), where t_B is measured toward θ + π. This gives:

  φB = θ + π − π/zB + (zA/zB)·(θ − φA)  (mod 2π/zB)

  - Check: φA = 0 and θ = 0 give φB = π − π/zB. B then has a gap pointing back at A's tooth. This is the "half tooth" rule in BOSL2.
- **Planet–ring.** The ring and planet rotate the same way relative to the carrier, so the condition is t_P − t_R ≡ 1/2 (mod 1), with both measured toward the planet's direction θ.
  - Substituting the sun–planet result shows that a planet at θ_i + 2π/N needs (z_s + z_r)/N to be an integer for the ring condition to hold again.
  - This reproduces the published assembly condition, which is a consistency check on the derivation.
- **Tool behaviour.** Place planet 0, solve the ring rotation once, and then derive every other planet's rotation from θ_i. If the assembly condition fails, either reject the design or snap θ_i to multiples of 2π/(z_s + z_r), the tick angle.
- **Phasing for printed gears.** Sequential or counter-phasing slightly smooths torque ripple. For printed gears this is a refinement, not a requirement.

### Gaps
- I found no maker-oriented source explaining mesh phase. geargenerator.com and the KHK tools hide it inside their placement logic, and their documentation was not retrievable.

## Dedicated tools: what KHK, geargenerator.com, Engineers Edge and BOSL2 compute and check

### Takeaway
Little of the tools' behaviour was retrievable. KHK's technical reference provides formulas and tables, BOSL2 is the most transparent model for a code-first tool, and geargenerator.com is an interactive designer and simulator. For aicad, the pattern worth copying is BOSL2's: automatic profile shift, backlash as a per-gear circular thinning that adds up across the pair, `gear_dist()` and `gear_shorten()` helpers, and a `planetary_gears()` solver that picks tooth counts for a target ratio.

### Cited Findings
- KHK's technical reference supplies:
  - closed-form dimension formulas for standard and profile-shifted, external and internal gears;
  - inverse calculations, which find x from a given centre distance;
  - interference thresholds and tables, such as the pinion-cutter trimming tables;
  - worked examples, such as an m = 3 pair of a 16-tooth pinion with a 24-tooth internal gear.

  Sources: [KHK](https://khkgears.net/new/gear_knowledge/gear_technical_reference/calculation_gear_dimensions.html); [Gear Solutions](https://gearsolutions.com/departments/tooth-tips/internal-ring-gears-design-and-considerations/)
- geargenerator.com ("Gear Generator 3 – involute gear designer and simulator") offers:
  - adding and removing gears;
  - animation (start, stop, freeze, reset);
  - a choice of gear type;
  - a WebGL2 3D preview;
  - export.

  The fetched page showed no parameter list or warnings — [geargenerator.com](https://geargenerator.com/)
- BOSL2 behaviour:
  - backlash is specified as a circular distance at the pitch circle, by thinning teeth;
  - "If you apply backlash to both gears then the total backlash in the system is the combined amount from both gears";
  - "if one gear is very small it may be better to place the backlash entirely on the larger gear";
  - the default pressure angle is 20°, and the default clearance is m/4;
  - it applies automatic profile shift against undercut;
  - "You should not apply scale() to gears."

  Source: [BOSL2](https://github.com/BelfrySCAD/BOSL2/wiki/gears.scad)
- FreeCAD's PartDesign InvoluteGear tool exists as a CAD-integrated generator. I did not fetch its details — [FreeCAD wiki](https://wiki.freecad.org/PartDesign_InvoluteGear) (snippet)

### Inferences
- The guidance on "not scaling gears" matters for an AI agent. The agent must change m or z, never apply a scale transform, because scaling changes m to a non-standard value and scales the backlash too.
- A non-expert tool should surface derived quantities (da, df, centre distance, contact ratio, undercut status, top-land thickness) and named checks, rather than demand inputs the agent cannot judge.

### Gaps
- I did not retrieve the KHK gear-design calculators' input/output and warning behaviour, the Engineers Edge gear calculators, or geargenerator.com's parameter panel. The page is a JavaScript app and the fetch saw only the shell.
- KHK's "Gear Calculator"/"Gear Design Tool" pages were not found at a fetchable URL.

## 3D-printing practice for FDM gears (backlash, module, gear type, pressure angle, fillets, orientation, materials, shafts and pins, failure modes)

### Takeaway
Printed gears need deliberate clearance. Sources range from 0.05 mm to 0.3 mm per flank or per gear, and about 0.2 to 0.4 mm in total, because FDM extrusion bulges outward and zero-backlash profiles bind. The practical module with a 0.4 mm nozzle is 1 to 2, with 1.5 to 2 as the "sweet spot". Print flat (axis along Z), with many walls (4 to 6+) and at least 35 to 50% infill, and compensate for elephant's foot. Material rankings conflict: PLA was strongest in a static tooth-load test, PETG most wear-resistant in an FZG wear test, and nylon is praised by users but scored worst with poor filament.

### Cited Findings

**Why clearance is needed**
- "FDM nozzles deposit molten plastic that slightly bulges outward". With zero backlash, tooth flanks press against each other and cause binding — [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips) (snippet)
- "Standard CAD gear generators assume zero-tolerance manufacturing, while FDM extruders push molten thermoplastic that expands slightly in the XY plane" — [search summary of 3D-printable-gears pages](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips) (snippet)

**Backlash and clearance values (sources disagree)**
- Sovol, fetched page: a per-flank offset of "0.1 mm to 0.2 mm per gear" and a total meshing clearance of "0.2 mm to 0.4 mm" — [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips)
- Sovol, as reported by a snippet: "at least 0.05 mm backlash, with 0.10 mm being a safe all-purpose value". Raise it to 0.15 to 0.20 mm if the gears feel stiff — [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips) (snippet; it may come from a different section or a different page than the fetched figures)
- Printables NEMA 17 planetary gearbox: "clearances of 0.2mm throughout", which requires a printer able to hold those tolerances — [Printables OEGB NEMA 17 gearbox](https://www.printables.com/model/1134121-oegb-nema-17-stepper-motor-gearbox-13-print-in-pla) (snippet)
- printpal: "aim for 0.2–0.3 mm clearance between meshing teeth" for PLA planetary gears — [printpal.io](https://printpal.io/resources/design-and-3d-print-functioning-planetary-gears-with-no-experience-using-cad-ai) (snippet)
- MIT HTMAA planetary (Bambu P1S): a 0.3 mm offset for ring-gear clearance, plus backlash on the sun and planets. "my tolerances worked fine, arguably, they were too large and could have been made smaller" — [MIT fab](https://fab.cba.mit.edu/classes/863.25/people/RyanHoffman/week3.html)
- A Hackaday.io gearbox log, as reported by a snippet: an initial 0.15 mm clearance seized in PETG because of thermal expansion; 0.28 mm was "optimal for smooth operation"; another designer added 0.1 mm backlash; one printer ran "+/- 0.15mm" on bores. The exact project page is unverified — [hackaday.io robot gearbox](https://hackaday.io/project/187926-robot-gearbox) (snippet)
- BOSL2: backlash is applied per gear and adds up across the pair; put it on the larger gear if the pinion is small — [BOSL2](https://github.com/BelfrySCAD/BOSL2/wiki/gears.scad)
- Scaling a model down reduces its backlash, so check the printer can hold the tighter tolerance — [Printables planetary model](https://www.printables.com/model/964805-planetary-gear) (snippet)

**Module and tooth size**
- Module 1.5 to 2.0 is recommended for 0.4 mm nozzles, and module 1.0 is the practical lower limit "for well-calibrated setups" — [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips)
- How To Mechatronics load-to-failure tests at constant pitch diameter, with spur gears and module varied:

  | Module | Teeth | Failure load (torque) |
  |---|---|---|
  | 1 | 50 | 98.3 N (29.5 Nm) |
  | 1.25 | 40 | 126 N (37.8 Nm) |
  | 1.5 | 33 | 108 N (32.4 Nm) |
  | 2 | 25 | 149 N (44.7 Nm) |
  | 2.5 | 20 | 124 N (at 100% infill) |

  Source: [How To Mechatronics, "How To 3D Print Gears – The Ultimate Guide"](https://howtomechatronics.com/how-it-works/how-to-3d-print-gears-the-ultimate-guide/)
- Strength rises markedly once module and infill density are both large enough, with infill at or above about 30%, as reported by a snippet — [jst.tnu.edu.vn paper](https://jst.tnu.edu.vn/jst/article/download/12714/pdf) (snippet)
- Resin: I found no sourced minimum module. Only an unsourced search-summary suggestion that module 0.5 "should be more feasible" turned up, so the resin minimum is under Gaps.

**Spur vs helical vs herringbone (How To Mechatronics measurements)**

| Measurement | Spur | Helical | Herringbone |
|---|---|---|---|
| Noise | ~77 dB | ~75 dB | ~74 dB |
| Power draw | 5.36–5.61 W | 5.61–5.85 W | 5.61–6.1 W |
| Strength (m2, 12 mm wide) | 116 N (34.8 Nm) | 112 N (34 Nm) | 120 N (36 Nm) |
| Backlash, simple mesh (at 10 cm) | ~2.5 mm | ~1.5 mm | ~1.8 mm |
| Backlash, 16:1 reducer (5 N) | 151 arcmin | 175 arcmin | 168 arcmin |

Source: [How To Mechatronics](https://howtomechatronics.com/how-it-works/how-to-3d-print-gears-the-ultimate-guide/)
- Herringbone gears are described as "the best compromise between operational smoothness and load-bearing capacity" — [search summary](https://howtomechatronics.com/how-it-works/how-to-3d-print-gears-the-ultimate-guide/) (snippet)
- Sovol mentions helical and herringbone gears only as "more complex to print" — [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips)
- An esk8 forum user ran nylon and PETG herringbones, about 22 to 24 mm wide, for months with no failures and good wear, with grease — [esk8.news forum](https://forum.esk8.news/t/fully-3d-printed-gear-drive-that-might-not-suck/4801?page=2) (snippet)

**Pressure angle**
- 20° is "the global standard and works well for 3D printing". 25° "can widen tooth roots for heavier loads" — [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips)
- Sculpteo, as reported by a snippet: 25° widens the root and adds shear strength, is advised for palm-sized gears, and gives "triangular teeth [that] are easier to 3D print and stronger" but less efficient and noisier — [Sculpteo](https://www.sculpteo.com/blog/2019/11/20/3d-printed-gears-pro-design-tips-and-software-advice/) (snippet)
- BOSL2's default is 20°, and 14.5° is "another common value" — [BOSL2](https://github.com/BelfrySCAD/BOSL2/wiki/gears.scad)
- 28°: I found no source.

**Root fillets**
- Rounding the tooth-slot bottom makes teeth "much stronger than sharp corners" — [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips) (snippet)
- The recommended fillet radius is "0.3 to 0.5 times the module" — [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips)

**Orientation and slicer settings**
- Print flat on the plate with the "shaft axis parallel to Z-axis" for an accurate involute — [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips)
- Sovol's slicer settings: 4 to 6 walls; 40 to 50% gyroid or grid infill; 0.16 to 0.20 mm layers; elephant's-foot compensation of −0.15 to −0.20 mm; outer perimeter at about 30 to 50 mm/s — [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips)
- How To Mechatronics' settings: at least 35% infill; "5 or more" walls, which is "probably the more important setting"; horizontal expansion of −0.15 mm ("do some test prints"); a Z-offset of 0.1 mm against elephant's foot — [How To Mechatronics](https://howtomechatronics.com/how-it-works/how-to-3d-print-gears-the-ultimate-guide/)

**Materials (conflicting evidence)**
- How To Mechatronics static tooth-load test, m1.5 spur gears:

  | Material | Failure load |
  |---|---|
  | ASA | 120.9 N |
  | PLA | 116.9 N (35 Nm) |
  | PLA-CF | 111 N |
  | ABS | ~90 N |
  | PETG | 87.2 N |
  | Nylon | 66 N (author blames poor-quality filament) |

  Source: [How To Mechatronics](https://howtomechatronics.com/how-it-works/how-to-3d-print-gears-the-ultimate-guide/)
- FZG-type wear test of FDM spur gears in PLA, ABS and PETG: "PETG is the most resistant material in terms of wear" — ["Wear and Service Life of 3-D Printed Polymeric Gears", Polymers 2022, PMC9147857](https://pmc.ncbi.nlm.nih.gov/articles/PMC9147857/) (snippet; the full text was blocked by a CAPTCHA)
- A 2026 study's SEM analysis of failure modes: PLA showed brittle fracture and thermal degradation; ABS adhesive wear and thermal softening; PETG abrasive wear and layer delamination; CF-PLA fibre pull-out — ["Experimental Evaluation and ANN-Based Prediction of Polymer Spur Gears Fabricated by AM"](https://akademikarsiv.alparslan.edu.tr/items/2d8a7c9a-3d6e-4b30-a276-3b820dace766/full) (snippet)
- A filament-vendor guide says nylon (PA6/PA12) gives "excellent" wear resistance and self-lubrication, and that "PETG shows poor performance for gears and should be avoided". This contradicts the FZG wear study — [Siraya Tech](https://siraya.tech/ja/blogs/news/best-filament-for-gears) (snippet)
- In a study of nylon filaments, Nylon 618 was the most durable — [search summary](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9147857/) (snippet)
- Glass transition temperatures: PLA about 55 to 60 °C ("low-speed prototypes"), PETG about 75 to 80 °C ("moderate functional gearboxes"), ASA about 95 to 100 °C — [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips)
- PLA is fine for testing and learning; PETG or ABS are recommended for toughness — [printpal](https://printpal.io/resources/design-and-3d-print-functioning-planetary-gears-with-no-experience-using-cad-ai) (snippet)
- With PLA, one designer's tolerances "were very good"; PETG was "not that good", and bearing fits were fixed by scaling in the slicer — [hackaday.io](https://hackaday.io/project/187926-robot-gearbox) (snippet)

**Shafts, pins and bearings**
- Avoid smooth press fits for torque. Use "D-shaped shafts, square drives, metal keyways, or heat-set threaded inserts" — [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips)
- Planet bearings press-fit into printed planets. The bore was printed at the bearing OD and came out about 0.15 mm small, which gave a snug press — [hackaday.io search result](https://hackaday.io/project/187926-robot-gearbox) (snippet)
- The MIT example used printed tapered carrier pins, made with a loft so they print without supports, and 45° chamfers on 10 mm planet holes — [MIT fab](https://fab.cba.mit.edu/classes/863.25/people/RyanHoffman/week3.html)

**Failure modes**
- Binding comes from the outward bulge with zero backlash, and from PETG's thermal expansion at 0.15 mm clearance — [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips) (snippet); [hackaday.io](https://hackaday.io/project/187926-robot-gearbox) (snippet)
- For binding or skipping teeth, test-fit and lightly sand. Clearances that are too tight, around 0.25 mm on some printers, may not be realised and cause binding — [printpal](https://printpal.io/resources/design-and-3d-print-functioning-planetary-gears-with-no-experience-using-cad-ai) (snippet)
- Elephant's foot: compensate by −0.15 to −0.20 mm in the slicer, or with a 0.1 mm Z-offset — [Sovol](https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips); [How To Mechatronics](https://howtomechatronics.com/how-it-works/how-to-3d-print-gears-the-ultimate-guide/)
- Layer delamination is a PETG gear wear mode — [ANN study](https://akademikarsiv.alparslan.edu.tr/items/2d8a7c9a-3d6e-4b30-a276-3b820dace766/full) (snippet)

### Inferences
**Recommended defaults for aicad**

| Setting | Default | Basis |
|---|---|---|
| Module | 1.5 (allow 1.0 to 2.0; warn below 1.0 for a 0.4 mm nozzle) | Sovol, How To Mechatronics |
| Pressure angle | 20° (25° as an option for small pinions or heavy load) | Sovol, Sculpteo, BOSL2 |
| Backlash | 0.1 mm thinning per gear (0.2 mm total) | Middle of the published range |
| Ring-to-planet extra clearance | 0.15 to 0.2 mm per flank | Inferred from the 0.2 to 0.3 mm mesh clearances and the MIT 0.3 mm "too large" ring offset |
| Root clearance | 0.25m | Standard |
| Root fillet | ~0.38m (clamp to 0.3–0.5m) | 0.3–0.5m from Sovol; 0.38m is the ISO-style basic-rack value, which I did not source |
| Profile shift | Automatic for z < 17 | BOSL2 |

- Backlash is a printer property more than a design property. The tool should expose one "printer clearance" parameter that applies to every mesh, and it should state the per-flank versus total convention explicitly, because sources mix them.
- For a PLA or PETG planetary of typical hobby size (ring about 60 to 100 mm at m = 1.25 to 2), spur gears are the safest default. They assemble axially, avoid the herringbone's need for a split ring or axial-insertion constraints, and show equal or better backlash in a reducer (151 arcmin against 168 to 175). Herringbone is an option for smoothness and slight strength gains.
- The material-ranking conflict largely reflects different tests: static tooth breakage, where PLA is strong but brittle, against sliding wear, where PETG does better than PLA in the FZG test. The tool should not rank materials. It should flag PLA for heat and creep, about 55 °C, and recommend PETG for running gearboxes, with the material's backlash adjustment.
- D-shaft and pin fits need their own clearance parameter, separate from gear backlash; about 0.15 mm is suggested by the bore-accuracy reports. Planet pins in printed carriers should be chamfered and printed with the axis along Z.

### Gaps
- I found no sourced minimum module for resin (SLA/MSLA) printing.
- I found no source for 28° pressure angle on printed gears.
- Prusa and Bambu official wiki or forum guidance on gears was not retrieved: the search returned only a Prusa forum thread, not fetched. CNC Kitchen's gear test results were not found in text form.
- I found no quantitative source on layer-line orientation effects on tooth strength, beyond "print flat".
- I found no source for "skipping" thresholds in terms of torque, centre-distance error or ring-wall flex.
- The full text of the PMC wear paper (gear parameters, service life numbers) was blocked, so the PETG wear ranking rests on its abstract or snippet.
