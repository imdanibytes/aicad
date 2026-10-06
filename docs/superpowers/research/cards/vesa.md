# Research note: the `vesa` card (VESA FDMI: MIS-D, MIS-E, MIS-F)

M2e Task 5. Read 2026-10-06. This note records where each value of `src/aicad/cards/vesa.py` comes from, which of
the brief's starting values it confirms or corrects, and how conflicts were settled (M2e Decision 4). No standard's
text is copied: values only, with their places.

## Sources

| key in the card | source | where | kind | URL | read |
|---|---|---|---|---|---|
| `OVERVIEW` | VESA, *Flat Display Mounting Interface (FDMI) Overview* (9 Dec 2010) | "Scope": Parts D, E and F (display sizes, weights; Part D's centre mounting in §5.2, Part E's six-hole centre mounting in §6.2, Part F in §7) | standard (VESA's own public document) | https://www.vesa.org/wp-content/uploads/2010/12/FDMI-Overview.pdf | 2026-10-06 |
| `W_PARTS`, `W_CENTRE`, `W_NOTES`, `W_F`, `W_F_DEV` | Wikipedia, *VESA mount*, summarising VESA FDMI Version 1, Rev. 1 (16 Jan 2006) | table 1 "Parts of VESA MIS"; table 2 "Part B to E center mounts"; "Common notes for variants B to E"; table 4 and "Common notes for variant F"; "Common deviations from variant F" | public | https://en.wikipedia.org/wiki/VESA_mount (wikitext: `?action=raw`) | 2026-10-06 |
| `DELL` | Dell, *E2214H User's Guide* | "Wall Mounting (Optional)": the screw dimension M4 x 10mm, and the order (bracket to the display first, then the display onto the mount) | maker | https://www.manualslib.com/manual/682909/Dell-E2214h.html?page=27 | 2026-10-06 |
| `ERGOMART` | Ergomart, *Guide: VESA Adaptors* | the 75/100 adaptor plate 4.5 x 4.5in (114.3mm); the 100 x 200 plate 4.5 x 8.43in (114.3 x 214.1mm) | maker | https://www.ergomart.com/components-guide/vesa-adaptors | 2026-10-06 |
| `RAM` (note only) | RAM Mounts, RAM-2461U | a 75 x 75mm VESA plate, 3.625in (92.1mm) square | maker | https://rammount.com/products/ram-2461u | 2026-10-06 |
| `UPERFECT` (note only) | uperfect, *What is VESA Mount?* | MIS-D/E M4 x 10mm; MIS-F M6 x 8 or 10mm, M8 x 15mm | public | https://uperfect.com/blogs/wikimonitor/what-is-vesa-mount | 2026-10-06 |
| `FULLER_TAP` | Fuller Fasteners, *Recommended Tapping Drill Size* (card gaps B5) | ISO metric coarse: M4 x 0.7, 3.3mm (M6 x 1, 5mm) | maker | https://fullerfasteners.com/tech/recommended-tapping-drill-size/ | 2026-10-06 |
| (corroboration of `FULLER_TAP`) | Engineers Edge, *ISO metric tapping and clearance drills, coarse thread series* | M4 x 0.7: tapping drill 3.30mm (80% engagement) | public | https://www.engineersedge.com/hardware/iso_metric_tap_14585.htm | 2026-10-06 |
| `OPTIMAS` | Optimas, *ISO Metric Thread Dimensions* (card gaps B5) | coarse thread, M4 x 0.7: female minor diameter D1 3.242mm | maker | https://optimas.com/technical-resources/metric-thread-dimensions/ | 2026-10-06 |
| (corroboration of `OPTIMAS`) | RoyMech, *Screw Thread Tolerances & Profiles* | D1 = D - 1.08254P = 3.242mm for M4, the 6H band starting there (fundamental deviation 0) | public | https://www.roymech.co.uk/Useful_Tables/Screws/Thread_tol.html | 2026-10-06 |
| `ADAPTERS` | aicad's own reading of FDMI for an adapter plate (no maker or standard states it) | each side follows its own part of the standard: the side bolted to the display as a bracket, the side a mount bolts to as a display's back. Ergomart's guide shows 75/100 plates carrying both patterns, without saying how either side is drilled | typical | — | 2026-10-06 |
| `ISO_273` | ISO 273, clearance holes for bolts and screws, medium series (aicad's catalog, `aicad.catalog.data.CLEARANCE`, "normal") | M4 4.5mm, M6 6.6mm | standard | — | (catalog) |
| (the project's allowance) | the build's own `[fits] clearance` (`aicad.profile.active_profile().fits["clearance"]`, 0.3mm by default), the allowance `clearance()` adds, read by the `hole` and `tapped` rules as they run (M2e final review; it was the fixed `ALLOWANCE` 0.3mm, sourced `PRINT_ALLOWANCE`, until then) | `aicad.profile.Profile.fits` | — | — | (code) |
| `E1` | aicad 1e's researched reference for the VESA bracket task, `evals/tasks/fresh/vesa_bracket/reference.md` | must-have `m4-screws`: "the stated screw length equals the plate's thickness there plus 7 to 8mm", a pad "about 2.5 to 3mm thick at the holes" with 10mm screws | typical | — | 2026-10-06 |
| (not read) | VESA FDMI Version 1, Rev. 1 itself | — | standard | VESA lists FDMI among its free standards, but the download sits behind a registration form (https://vesa.org/vesa-standards/); filling it in means entering personal data, which this task did not do. Third-party copies of the PDF exist; they were not read, as they would bypass VESA's own form. | — |

Other pages consulted and found to carry no values beyond the patterns and threads: Network Technologies' VESA app
note (networktechinc.com), vesa-standard.com's MIS-D page, vesa-adapter.com's "All VESA standards". Ergotron's
VESA guide (ergotron.com/en-us/support/vesa-standard) returned 403.

**Why most standard values are `public`.** The standard was not opened (above), and no maker drawing found states
the bracket envelope, the hole tolerance or the screw reach. Those values come from Wikipedia's summary, which cites
FDMI v1r1 for each, and the card names them in `vesa.PUBLIC_ONLY`. Where a maker source carries a value (the M4 x 10
screw, the adaptor plates' sizes), it is the value's source or its corroboration, noted below.

## Values

### Common to MIS-D and MIS-E (FDMI Parts B to E, centre mounts)

| value | card field | figure | source | brief's starting value |
|---|---|---|---|---|
| thread | `screw` | M4 (catalog `M4`) | `W_PARTS`; Dell's M4 x 10 | confirmed |
| screw length | `screw_length` | 10mm | `DELL` (M4 x 10mm); equals `W_PARTS`' 7.4mm beyond the bracket plus `W_CENTRE`'s typical 2.6mm bracket | confirmed |
| screw beyond the bracket | `reach` | 7.4mm | `W_PARTS` ("length excl. bracket") | **corrected**: the brief's "screws reaching about 10mm into the display" read the 10mm in table 2 as the screw's reach. That column is the *clearance depth*: how far the display's flat clearance area may stand above or below its back. The screw reaches 7.4mm past a 2.6mm bracket. |
| reach band | `reach_min`, `reach_max` | 7.0 to 8.0mm | `E1` (typical), around `W_PARTS`' 7.4mm | new: the standard gives one figure; 1e's reference accepted 7 to 8mm. With the 10mm screw the plate is 2.0 to 3.0mm thick at the holes. |
| bracket thickness | `plate` | 2.6mm (typical) | `W_CENTRE` ("steel thickness typical") | confirmed |
| hole position | `position_tol` | ±0.25mm of nominal | `W_NOTES` | confirmed |
| bracket hole | `hole` | 5mm | `W_NOTES` (sized for the ±0.25mm in both screen and bracket: 4 + 4 x 0.25 = 5) | confirmed |
| least hole | `hole_min` | 4.5mm | `ISO_273` medium M4 | new: 1e's reference accepted "4.5mm or more" from `clearance()` |
| largest hole | `hole_max` | 5mm | `W_NOTES` (the standard's hole); the `hole` rule adds the project's `[fits] clearance` as it runs | new: the standard's 5mm drawn with the project's allowance still passes (5.3mm at the default 0.3mm; 5.5mm on a project of 0.5mm) |
| bracket margin | `pad_margin` | at most 7.5mm beyond the hole centres | `W_NOTES` | confirmed (as 115 for 100) |
| bracket corners | `pad_corner` | radius at least 6mm | `W_NOTES` | confirmed ("rounded corners") |
| display's flat area margin | `flat_margin` | at least 8.5mm beyond the hole centres | `W_NOTES` | confirmed (117 for 100) |
| display's flat area corners | `flat_corner` | radius at most 7mm | `W_NOTES` | new |
| centring | `centring` | 1.0mm | derived: `flat_margin` - `pad_margin` (a full-size pad moved further leaves the display's flat area) | confirmed (the brief's 1mm, now with its reason) |

### MIS-D

| value | MIS-D 75 | MIS-D 100 | source | brief |
|---|---|---|---|---|
| pattern | 75 x 75mm, four holes | 100 x 100mm, four holes | `W_CENTRE`; `OVERVIEW` (Part D §5.2, four-hole centre mounting) | confirmed |
| largest pad | **90 x 90mm**, R >= 6 | 115 x 115mm, R >= 6 | pattern + 2 x `pad_margin` (`W_NOTES`) | **corrected for 75**: the brief gave 115 x 115 for both. The envelope is 7.5mm beyond the hole centres, so 90 x 90 for 75. See conflicts. |
| display's flat area | 92 x 92mm, R <= 7 | 117 x 117mm, R <= 7 | pattern + 2 x `flat_margin` | confirmed (117 for 100) |
| display's weight | at most 8kg | at most 14kg | 75: `W_PARTS`; 100: `OVERVIEW` (Part D, up to 14kg) | new |

### MIS-E (200 x 100)

| value | figure | source | brief |
|---|---|---|---|
| pattern | 200 wide x 100 high, **six holes**: the four corners and the middle of each 200mm side | `W_CENTRE` (2 x 3 holes), `W_NOTES` (the extra holes mid-way along the long sides), `OVERVIEW` (Part E §6.2, six-hole centre mounting) | **corrected**: the brief's rules said "four holes on the square". `pattern()` gives six; the rule wants all six. |
| largest pad | 215 x 115mm, R >= 6 | pattern + 2 x `pad_margin`; corroborated by `ERGOMART`'s 114.3 x 214.1mm 100 x 200 plate | new |
| display's flat area | 217 x 117mm | pattern + 2 x `flat_margin` | new |
| display's weight | at most 22.7kg | `OVERVIEW` (Part E) | new |
| everything else | as above (M4, 10mm screw, 5mm holes, ±0.25mm) | `W_PARTS`, `W_NOTES` | confirmed ("M4 per the family") |

`MIS_E(100, 200)` is the same pattern turned (portrait): the card accepts both orders.

### MIS-F (200 x 200 and up, M6)

| value | card field | figure | source | brief |
|---|---|---|---|---|
| thread | `screw` | M6 (catalog `M6`, new) | `W_PARTS` (M6 to 50kg; M8 to 113.6kg) | confirmed for M6; M8 is not carded |
| patterns | `width`, `height`, `step` | 200 to 1000mm in 100mm steps; the corners always, other holes every 100mm along the edges only | `W_F` (square in the 2006 edition); `W_F_DEV` (non-square such as 600 x 400 in common use, citing Samsung's spec) | new: `MIS_F(w, h)` takes any of the steps, square or not (see conflicts) |
| hole position | `position_tol` | ±0.5mm | `W_F` | new |
| least hole | `hole_min` | 6.6mm | `ISO_273` medium M6 | new |
| largest hole | `hole_max` | 8mm | typical (`F_HOLE`): 6 + 4 x 0.5 = 8mm, the way the B to E 5mm hole follows from M4 and ±0.25; the `hole` rule adds the project's `[fits] clearance` | new; aicad's inference, not the standard's |
| screw reach | `reach_min`, `reach_max` | 9 to 10mm into the display | `W_F` / `W_PARTS` (minimum / maximum) | new |
| display's hole depth | `hole_depth_max` | at most 12mm | `W_PARTS` | new |
| bracket strips | `strip_max` | each of the two at most 100mm wide | `W_F` | new |
| display's mounting area | `contact_min` | at least 35mm wide | `W_F` | new |
| grip round each hole | `grip_min` | at least 10mm (M6) | `W_F` | new |
| display's weight | `max_mass` | at most 50kg (M6) | `W_PARTS` | new |

UPERFECT's "M6 x 8 or 10mm" is the screw's reach, not its length, and agrees with 9 to 10mm only roughly; the card
takes `W_F`'s figures.

## Conflicts and how they were settled

1. **The MIS-D 75 pad: 90mm (the standard's envelope) or 115mm (the brief, and makers' 75/100 plates).** Makers'
   combined plates are about 114mm square (`ERGOMART`, 4.5in) and carry both patterns, but they are MIS-D 100
   brackets: on a 75-only display, whose flat area is only 92mm, they may overhang it. The one 75-only plate found,
   RAM-2461U, is 92.1mm, close to the 90mm envelope (and to the 92mm flat area). No maker drawing states a 115mm pad
   for a 75 bracket, so there is no maker majority against the standard: the card takes the standard's 90mm (via
   `W_NOTES`). A combined plate follows `MIS_D(100)`; following `MIS_D(75)` with a 115mm plate fails `pad-size`, as it
   should on a 75-only display.
2. **The screw's reach: 10mm (brief) or 7.4mm.** Settled above: 7.4mm past the bracket (`W_PARTS`), the 10mm being the
   clearance depth. Dell's M4 x 10mm screw is the standard's 2.6 + 7.4. The rule's band, 7 to 8mm, is typical (1e).
3. **MIS-E's holes: four or six.** The standard's centre mount is six-hole (`OVERVIEW`, `W_CENTRE`); many retail
   descriptions say only "200 x 100". No maker drawing found shows a four-hole MIS-E bracket, so the card follows the
   standard: six holes, all required. A display with only the corners leaves two bracket holes empty, which is harmless.
4. **MIS-F's shapes.** The 2006 edition makes Part F square (`W_F`); non-square patterns (400 x 200, 600 x 400, 800 x
   400) are in wide use (`W_F_DEV`). Decision 4 takes what makers use: `MIS_F(w, h)` accepts both. Wikipedia's table 4
   hole counts for sizes above 200 disagree with its own "every 100mm along the edges"; the card requires only the four
   corners (the standard lets a display omit any others) and accepts other holes only at the 100mm steps along the
   edges.

## How the rules measure (and the limits of it)

- **Hole centres** come from `Measure.points("holes")`, each where its axis pierces the face it is drilled through.
  That face may be the pad or the plate's far side, so every comparison with the pad is made in the pad's plane
  (`Measure.normal("pad")`), never along it.
- **The pattern's frame** is fitted to the holes (`aicad.cards._geometry.fit_rectangle`): the corners are the holes
  nearest the corners of the smallest rectangle round the holes' convex hull, so holes along the edges, however
  lopsided, never move them (the first version took "the four furthest from the mean", which nine holes on one
  MIS-F edge and one on the other fooled). The corners' mean is the centre, and their sides give the axes. Each corner is compared with its nominal place in that frame,
  and every other hole with the family's allowed places (MIS-E's mid-side pair; MIS-F's 100mm steps).
- **`centred` first checks that each hole opens on the pad** (M2e final review): a hole's centre, moved into the
  pad's plane, must not lie on the pad (`Measure.inside`), since a hole's centre is in the hole on the face it opens
  on. A hole drilled blind from the far face leaves the pad solid there, and no screw reaches the display through it:
  "hole 1 at (-50.0, -50.0, 6.0)mm does not open on the pad: drilled from the far face?". Tested: 4mm blind holes
  from the back of a 6mm plate, with every other rule passing. A hole whose centre is off the pad may also lie beside
  it (a bound pad smaller than the pattern, a boss, passed every rule: `pad-size` is an upper bound), so at least one
  of 8 points 1mm beyond the hole's wall, in the pad's plane, must lie on the pad (one, not all: a hole breaking an
  off-centre pad's edge is `centred`'s distance fault). Tested: a 60mm boss bound as the pad, the holes through the
  plate round it.
- **`centred` then compares the pattern's centre with the pad's middle, taken as the middle of the pad's bounding box,
  not `Measure.center`.** `center` is the area centroid as cut, which a cut-out (a cable slot, a lightening hole)
  moves. The middle of the bounding box is unaffected by anything inside the outline, and for a centrally symmetric
  outline (any rectangle, rounded or not) it is the outline's centre whatever the pad's turn. A pad whose outline is
  not centrally symmetric is judged by its box's middle: the rule text says so.
- **`pad-size`** checks the pad's two in-plane extents (`Measure.extent`) against the envelope, then probes the
  envelope's straight sides, then its corners: points just outside the pattern plus 7.5mm, and just outside the R6
  rounding between the hole and the envelope's corner, must not lie on the pad (`Measure.inside`, in the pad's
  plane). A full-size pad 0.5mm off centre fails as reaching past the envelope beside two holes; a sharp-cornered
  115mm square fails as a corner sharper than R6; one rounded R6 and centred passes.
- **`hole`** reads the bound pattern's hole diameter, from `hole_min` to `hole_max` plus the build's own `[fits]
  clearance`, read as the rule runs, as every other card does (M2e final review; the first version baked a fixed
  0.3mm into `hole_max`, so a looser printer's 5.5mm hole failed and a tighter one's 5.3mm passed). The expected value
  says the allowance: "4.5mm to 5.3mm (the standard's 5mm plus the project's 0.3mm allowance)". Tested under 0, 0.1
  and 0.5mm. `Measure.diameter` on a hole pattern gave `not-measurable`
  ("a feature; measure one of its faces"), so M2e Task 5 made `KernelMeasure.diameter` of a hole-pattern role read
  its holes' walls (all one diameter, else `not-measurable`).
- **`reach`** measures the plate's thickness at the holes as `Measure.distance("screw_seat", "pad")`, the minimum
  distance between the face the screw heads bear on and the pad. For a plain plate the seat is its back; for a
  counterbored one, the counterbores' floors.

## Rules and conventions per spec

| spec | roles | rules | conventions |
|---|---|---|---|
| `MIS_D`, `MIS_E` | `pad` (face), `holes` (pattern), `screw_seat` (face, optional) | `pattern` (`W_NOTES`), `centred` (`W_NOTES`), `pad-size` (`W_NOTES`), `hole` (`W_NOTES`; its bounds `ISO_273`, the standard's 5mm and the project's allowance), `reach` with `screw_seat` (`W_PARTS`; its band `E1`) | `pad-only` and `flat-area` (`W_NOTES`), `install-order` and `screws` (`DELL`) |
| `MIS_F` | `holes` (pattern) | `pattern` (`W_F`), `hole` (`F_HOLE`) | `pad-only` (`W_NOTES`), `strips` and `screw-reach` (`W_F`), `install-order` (`DELL`) |

`MIS_F` has no `centred`, `pad-size` or `reach` rule: Part F gives no envelope round the pattern (its bracket is two
strips, each at most 100mm wide, on opposite rows of holes), and no screw length (the screws are as long as the
bracket is thick plus 9 to 10mm). Those are its `strips` and `screw-reach` conventions, with the values on the spec
(`strip_max`, `contact_min`, `grip_min`, `reach_min`, `reach_max`, `hole_depth_max`).

The `reach` rule uses the family's screw, M4 x 10mm (`DELL`): a bracket that is thicker at its holes and names a
longer screw (M4 x 12 through 4.6mm) fails it. The card cannot read which screw a part names; the `screws`
convention covers that case.

## Keywords

`VESA`, `FDMI`, `MIS-D`, `MIS-E`, `MIS-F`, `VESA 75`, `VESA 100`, `VESA 200` raise the `card-available` hint. The
bare sizes (`75x75`, `100x100`, `200x100`, `200x200`) and `monitor mount` are `WEAK_KEYWORDS`: `aicad catalog`
finds the card by them, but a part file naming only "100x100" (a box) gets no hint.

## Card gaps (M2e follow-up, 2026-10-06)

### B5: a tapped side, and an adapter that follows both patterns

The cards-arm pilot's adapter (a 75 monitor on a 100 arm) had its 100 side tapped, the arm's screws threading into
it. The `hole` rule wants a clearance hole (4.5 to 5.3mm), so the agent could follow only the 75 side.

**The card (as revised in fix round 1).** Two constructors give the display's side of the interface:
`MIS_D_TAPPED(pitch)` (`MisDTapped`) and `MIS_E_TAPPED(w, h)` (`MisETapped`, `(100, 200)` turned). They are their own
spec classes (`_Tapped`, a `VesaMount`), not subclasses of the bracket's, so `aicad card vesa` lists each with its own
roles, rules, values and examples, and the bracket's values that do not apply to the display's side (`pad_w`,
`pad_h`, `pad_margin`, `pad_corner`, `plate`, `reach`, `centring`) are not on it. Part F's tapped M6 side is not
carded. First round (superseded): `MIS_D(pitch, holes="tapped")`, a subclass of `MisD`, which mixed the tapped
side's rules and roles into `MIS_D`'s card entry.

A tapped spec's roles are `pad` (the face the mount's bracket bears on: the display's back, or an adapter's tapped
side) and `holes` (the tapped holes); its values the pattern, `hole` (the tap drill) with `hole_min`/`hole_max`, the
display's flat area (`flat_margin`, `flat_corner`, `flat_w`, `flat_h`), the screw (`screw_length`, `reach_min`,
`reach_max`) and `thread_min`; its rules, as FDMI sets them for the display's side:

| rule | what | values and source |
|---|---|---|
| `pattern` | the holes on the pattern, each within 0.25mm of its place (the display's holes carry the same tolerance as the bracket's) | `W_NOTES`, as the bracket's |
| `tapped` | the hole is the M4 tap drill: at least the female thread's minor diameter, at most the tap drill plus the project's clearance allowance; a clearance-sized hole says so and names the bracket side's spec | `M4_MINOR` 3.242mm (`OPTIMAS`), `M4_TAP` 3.3mm (`FULLER_TAP`, `hole_max`), + the build's `[fits] clearance`: 3.242 to 3.6mm at the default 0.3mm, to 3.8mm at 0.5mm |
| `flat-face` | the face is flat at least the pattern plus 8.5mm all round, its corners rounded at most R7: the display's flat area (117 x 117mm for 100), which takes the largest pad (pattern plus 7.5mm) and its 1mm centring | `FLAT_MARGIN`, `FLAT_CORNER` (`W_NOTES`); probed just inside the area's sides and round its corners with `Measure.inside` |
| `thread` | each tapped hole opens on the pad (as the bracket's `centred` checks) and is threaded at least 8mm, hole by hole | `thread_min` = `M4_REACH_MAX`, 8mm (`E1`, typical, as the bracket's `reach` band is): the M4 x 10 screw through a 2 to 3mm bracket reaches 7 to 8mm (`W_PARTS`' 7.4mm), so it neither bottoms out nor comes through. The rule's own source is `W_PARTS` |

**`flat-face` is strict by design.** It holds the tapped side to FDMI's display-side flat area, the pattern plus 8.5mm
all round, the same as a display's back: a mount's largest pad (the pattern plus 7.5mm) with its 1mm centring fits on
it. A smaller tapped plate fails, even if a given mount's pad would fit.

**How `thread` measures (fix round 1).** First round: the span of all the holes' walls together along their axis, so
a 4mm plate with an 8mm strip under two of its holes, or one blind 3mm hole among 8mm through holes, passed (the
review's probes). Now each hole is probed on its own (`vesa._thread_run`), in the body of the part the `pad` face
belongs to (`Measure.in_body`), from where its axis pierces its face (`Measure.points`) down the hole: a point is
threaded when the hole's axis is open there (no floor: a blind hole ends where its floor is) and the body stands
0.1mm outside its wall in four directions (it ends where the hole leaves the body). Probed every 0.25mm, the run's
ends bisected to well under a micrometre. Which way is "down the hole" is the way the body stands round it over the
whole run looked at (every other probe depth, both ways along the axis; fix round 2: the first round looked 0.25mm in
only, and a 0.5mm lead chamfer left that empty both ways, so a correct plate read 0mm). Mouth relief (a lead
chamfer, a counterbore) starts the run below it, and the run is followed from its start until it ends (at most the
more of `thread_min` and the holes' own span along the axis, past the start; fix round 3: the first window ran a fixed
8.5mm from the face, so a run starting below relief was capped short). Tested, each hole's run: a 0.5mm chamfer on an
8mm plate about 7.6mm (fails), on 9mm passes; a 1mm chamfer on 12mm 11.1mm, on 9.5mm 8.6mm; a 0.75mm chamfer on 20mm
19.35mm; a 2mm-deep, 6mm counterbore on 12mm 10mm (all pass).

**A limit: which way is down.** Down the hole is chosen by counting where material stands round the wall, both ways
along the axis from the face's centre point. A hole whose face has material on both sides along its axis (drilled
into a thin web, say, or from a face inside a pocket) reads "down" toward the side with more material, which may not
be the side it was drilled toward.
**Each hole opens on the pad** (M2e final review): a hole drilled blind from the far face is threaded, but no screw
from the mount reaches it. After the runs, each hole's centre moved into the pad's plane must not lie on the pad:
"hole 1 at (50.0, -50.0, 0.0)mm does not open on the pad: drilled from the far face?". Tested: 9mm blind holes from
the back of a 10mm plate, every other tapped rule passing.

The shortest hole is named: "hole 1 at (-50.0, -50.0, 8.0)mm: threaded 3mm deep". A hole with no material round it
either way (the holes in another part than the `pad`'s) says so and names the fix. The rule needs `pad` and `holes`.
Tested: the strip under two holes fails at 4mm; a hole filled from below to leave 3mm fails at 3mm; holes drilled in
another child than the pad's say "no material round it in the pad's part".

`spec.hole` is the tap drill, so `Holes(spec.hole, at=spec.pattern())` drills either side; `spec.flat_outline()` (on
the bracket's Parts B to E specs too) draws the least flat area, and `spec.bracket` names the bracket side's
constructor (`MIS_D(100)`).

**An adapter follows both** (the card's summary and module docstring say so): its clearance side as the bracket
(`MIS_D(75)`, its pad bearing on the monitor) and its tapped side as the display's interface (`MIS_D_TAPPED(100)`,
the face the arm's bracket bears on). Conventions on a tapped spec: `adapter` (the clearance side's screw heads below
the face the mount bears on, counterbored or countersunk), `tapped-screws` (the mount's M4 x 10, or its bracket's
thickness plus at most the thread; tapped 6H after the 3.3mm drill) and `install-order`. Tested: an adapter plate
(117mm square, 8mm thick, a 90mm pad 2mm proud on the monitor's side, the 75 holes counterbored from the arm's side to
leave 2.6mm, the 100 holes tapped through) passes both specs' every rule.

**Conflicts.** No source says how an adapter's sides are drilled: `ADAPTERS` is aicad's own reading of FDMI (each
side follows its own part of the standard). Ergomart's combined 75/100 plate is 114.3mm square, under the 117mm flat
area; its guide does not say either side is tapped, so it is no evidence for or against `flat-face`. The printed
tapped hole's upper bound follows the clearance side's reasoning: the tap drill plus the project's allowance (3.6mm at
the default 0.3mm).
