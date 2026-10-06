# Research note: the `wood_screws` card (#6 to #12 wood screws, countersunk and pan heads)

M2e Task 9. Read 2026-10-06. This note records where each value of `src/aicad/cards/wood_screws.py` (and of the
catalog's `WoodScrew` items `WOOD_6` to `WOOD_12_PAN`) comes from, which of the brief's starting values it confirms or
corrects, and how conflicts were settled (M2e Decision 4). No standard's text is copied: values only, with their
places. ASME B18.6.1, ISO 1478, ISO 7050 and the AWC NDS were not bought, and no third-party copy of any was opened.

**Limits (first round; see Fix round 1).** The Wood Handbook's PDFs could not be read in the first round (the FPL server
refused them, and the research tools' PDF reader returned nothing). In fix round 1 the 2021 edition (FPL-GTR-282,
chapter 8) was read directly with `pdftotext` at research.fs.usda.gov, and every handbook value below is checked
against it. Bolt Depot's and Rockler's charts refused to load; Bolt Depot's values are those its search excerpts and
Blacksmith Bolt's identical page give. NDS section numbers are from public summaries.

## Sources

| key in the card | source | where | kind | URL | read |
|---|---|---|---|---|---|
| `AFT` | AFT Fasteners, *Wood Screw Sizes, Dimensions & Specifications* (ASME B18.6.1) | basic diameter; thread major max/min; flat head A (max, edge sharp; min, edge rounded) and H; pan head B and K | maker | https://www.aftfasteners.com/wood-screws-dimensions-mechanical-specs/ | 2026-10-06 |
| (corroboration of `AFT`) | Engineers Edge, *ANSI Wood Screws per ANSI B18.6.1*, tables 1 and 2 | the same columns | public | https://www.engineersedge.com/hardware/ansi_wood_screws_per_ansi_b1861__14855.htm | 2026-10-06 |
| `ASPEN` | Aspen Fasteners, #8 x 1-1/8 flat Phillips wood screw (ASME B18.6.1) | "82 degree countersink" | maker | https://www.aspenfasteners.com/8-x-1-1-8-wood-screws-flat-phillips-drive-steel-zinc-plated/ | 2026-10-06 |
| `FULLER_DIN` | Fuller Fasteners, *DIN 7983 countersunk head tapping screws* | the 90deg head, ST3.5 to ST5.5 (dk 6.8, 8.1, 9.5, 10.8mm) | maker | https://fullerfasteners.com/tech/din-7983-specifications-countersunk-head-tapping-screws/ | 2026-10-06 |
| `ISO_1478` | fasteners.eu, *ISO 1478 tapping screws thread* | ST3.5 to ST5.5: d1 max/min, d2, pitch, and the US gauge each matches | public | https://www.fasteners.eu/tech-info/ISO/1478/ | 2026-10-06 |
| `BLACKSMITH` | Blacksmith Bolt & Rivet, *Pilot Hole Chart for Wood Screws* | straight bit, softwood and hardwood | maker | https://blacksmithbolt.com/pages/pilot-hole-chart-for-wood-screws | 2026-10-06 |
| (corroboration) | Bolt Depot, *Pilot Hole Sizes for Wood Screws* | the same pilots (search excerpts; the page refused) | maker | https://boltdepot.com/Fastener-Information/Wood-Screws/Wood-Screw-Pilot-Hole-Size | 2026-10-06 |
| `ROOT` | Ray Girling, *Wood Screw Size Chart* (credited to Bolt Depot) | root diameter | public | https://www.raygirling.com/screwmes.htm | 2026-10-06 |
| `SHANK` | the makers' drill charts: Engineering ToolBox, *US Wood Screws: Pilot Holes*; WorkshopCalc, *Pilot Hole Size Chart*; Popular Woodworking (Shanesy 2013) | the shank (clearance) hole | typical | https://www.engineeringtoolbox.com/wood-screws-holes-d_1519.html ; https://workshopcalc.com/reference/pilot-hole-chart | 2026-10-06 |
| `DRILL_STEP` | the woodworker's fractional drill set | 1/64in steps | typical | (common practice) | — |
| `HANDBOOK_SHANK`, `HANDBOOK_LATERAL`, `HANDBOOK_WITHDRAWAL` | USDA FPL, *Wood Handbook* (FPL-GTR-282, 2021), chapter 8, *Fastenings* (Rammer) | table 8-9, shank diameters; wood screws, withdrawal resistance (p. 8-10: eq. 8-10a/b, lead holes, table 8-8, end grain); lateral resistance, pre-1991 (p. 8-11: 7 shank diameters, end and edge distances) | standard (a free government publication) | https://research.fs.usda.gov/download/treesearch/62253.pdf | 2026-10-06 (read with pdftotext, fix round 1) |
| `TIP` | the screw inside its holding piece | 1e's tool tote and sawhorse references | typical | evals/tasks/fresh/tool_tote/reference.md, evals/tasks/fresh/sawhorse/reference.md | 2026-10-06 |
| `B1863` | Global Fastener, *ASME B18.6.3 (T1) 2013, 82deg slotted flat countersunk head machine screws, table 1* | head angle 80deg min, 82deg max, every size | maker (a distributor's table of the standard, as `AFT` is of B18.6.1) | https://www.globalfastener.com/standards/detail_4972.html | 2026-10-06 |
| (corroboration of `B1863`) | Imperial Supplies, #8 flat Phillips wood screw, ASME B18.6.1 | "82deg max head angle" | maker | https://www.imperialsupplies.com/item/9157958 | 2026-10-06 |
| `ISO_15065` | ISO 15065:2005, *Countersinks for countersunk head screws with head configuration in accordance with ISO 7721* (the standard's public preview at standards.iteh.ai; figure and table read, nothing copied) | figure 1: the countersink 90deg +/-1deg; table 1: countersinks for ST2.2 to ST9.5 (ISO 7050 and the other tapping screws are in its scope), ST4.2's Dc 9.4 to 9.6mm | standard | https://www.iso.org/standard/37365.html (preview: https://cdn.standards.iteh.ai/samples/37365/57c8c6dac6864ac5a6f7bfa6fdd06111/ISO-15065-2005.pdf) | 2026-10-06 |
| `CSK_RULE` | the `countersink` rule's sources together (M2e final review): `B1863` and `ISO_15065` (the angle bands, ISO 15065's Dc max), `AFT` and `FULLER_DIN` (the heads' widths) | — | maker (the weakest of them) | (as each) | 2026-10-06 |
| (not used) | Fastener Insight, *DIN 7991 vs ISO 10642* (search excerpt) | ISO 10642's head angle 90 to 92deg up to M20: a machine screw's head, replaced by ISO 15065 in fix round 1 | public | https://blog.fastenerinsight.com/din-7991-vs-iso-10642-the-countersunk-socket-screw-comparison-that-isnt-simple/ | 2026-10-06 |
| `FLUSH` | Woodcraft (Sam Allen), *Guide to Sizes of Screws*; Popular Woodworking (Shanesy 2013) | countersink flat heads flush or below | typical | https://www.woodcraft.com/blogs/shop-knowledge-guides/wood-screw-sizes | 2026-10-06 |
| (first round only; not a card key since fix round 1) | NDS commentary table C12.1.6.6 (search excerpts); This Old House, *Drilling Pilot Holes* | prebored end distances for small screws as nails'; pilots near ends and edges | typical | https://www.thisoldhouse.com/woodworking/drilling-pilot-holes | 2026-10-06 |

Also read, giving nothing the card uses: Simpson Strong-Tie's SE blog (Jan 2024: predrilling, NDS 12.1.5.3's 7/8
rule), Spax US's T-STAR PLUS page ("no pre-drilling in wood"), civilengineeringx's NDS summary, RoyMech's EC5
connection spacing, Woodworker's Journal and American Woodworker on pilot sizing (pilot = root, +1/64in in hardwood),
Bhalla's DIN 7997 table.

## Values

### The screws (catalog `WOOD_6` to `WOOD_12_PAN`, card fields)

| gauge | d (basic) | major min/max | root | flat head A max / H | pan head B max / K max | ISO 1478 |
|---|---|---|---|---|---|---|
| #6 | 0.138in | 0.131 / 0.142in | 0.092in | 0.279 / 0.083in | 0.270 / 0.082in | ST3.5 |
| #8 | 0.164in | 0.157 / 0.168in | 0.112in | 0.332 / 0.100in | 0.322 / 0.096in | ST4.2 |
| #10 | 0.190in | 0.183 / 0.194in | 0.130in | 0.385 / 0.116in | 0.373 / 0.110in | ST4.8 |
| #12 | 0.216in | 0.209 / 0.220in | 0.148in | 0.438 / 0.132in | 0.425 / 0.125in | ST5.5 |

Sources: `AFT` (Engineers Edge the same); root `ROOT`; ISO 1478 `ISO_1478`. The brief's starting values (#6 to #12,
head diameter, countersink angle) are confirmed. A flat head's `head_d` is A max, edge sharp, so a countersink at
least that wide seats the head flush or a little below.

### The holes

| gauge | shank (clearance) hole | pilot, softwood | pilot, hardwood |
|---|---|---|---|
| #6 | 9/64in (3.57mm) | 3/32in (2.38mm) | 7/64in (2.78mm) |
| #8 | 11/64in (4.37mm) | 7/64in (2.78mm) | 1/8in (3.18mm) |
| #10 | 3/16in (4.76mm) | 1/8in (3.18mm) | 9/64in (3.57mm) |
| #12 | 7/32in (5.56mm) | 9/64in (3.57mm) | 5/32in (3.97mm) |

The shank hole is every chart's (`SHANK`); it is the catalog screw's one fit, `clearances={"normal": ...}`, so
`clearance(WOOD_8)` is 11/64in plus the project's allowance, and `clearance(WOOD_8, "close")` says the screw has only
"normal". The pilots are Blacksmith Bolt's straight-bit chart (`BLACKSMITH`; Bolt Depot's the same).
`CLEAR_MARGIN`, 1/64in (one drill size), is the headroom over the shank hole and the allowance (typical).

### Embedment and withdrawal (`HANDBOOK_LATERAL`, `HANDBOOK_WITHDRAWAL`)

- The brief's "at least about 7 shank diameters into the holding piece": **confirmed**. The handbook's lateral-load
  equation applies when the screw penetrates the member holding the point about 7 shank diameters (the two members
  of similar density); less penetration lowers the load about in proportion. `embed_min = 7 x d` (#8: 29.16mm, as 1e's
  tool tote reference says, "a #8 about 29mm"). The 7D-versus-10-to-12D split by density is the handbook's rule for
  lag screws, not wood screws. The NDS sets a 6D least penetration (12.1.5.6, by public summaries): 7D is the
  stricter, and the brief's.
- Withdrawal from side grain: p = 108.25 G^2 D L (N; D and L in mm; G ovendry specific gravity at 12% moisture; the
  inch-pound form 15,700 G^2 D L in lb). `WITHDRAWAL` holds 108.25 as a stress (MPa = N/mm^2, the coefficient's own
  unit), `spec.withdrawal(G, L)` returns newtons. The handbook's lead holes for it: about 70% of the root in softwood,
  90% in hardwood. End grain: about 75% of side grain and erratic (the NDS allows none).
- Specific gravities are left to the author (`withdrawal(G)` takes G): the handbook's table 5-3a could not be read, and
  the excerpts disagree in places (SPF 0.42 is NDS table 12.3.3A's, not the handbook's).

### Countersinks

- US flat head: 82deg (`ASPEN`; Engineering ToolBox's "80deg" column header is a typo, 1 source against 2); its band
  80 to 82deg (`B1863`).
- Metric countersunk wood and tapping screws (DIN 7983/7982, DIN 7997, ISO 7050): 90deg (`FULLER_DIN`); their
  countersink 90deg +/-1deg (`ISO_15065`). A 4mm European screw is a #8 by its diameter, with DIN 7983's metric head.
- The `countersink` rule wants the screw's own head's band; see "Card gaps B1" below. Its source is `CSK_RULE`
  (M2e final review), `B1863` and `ISO_15065` for the angle bands and `AFT` and `FULLER_DIN` for the heads' widths
  named together (kind `maker`, the weakest of them), so an angle failure cites the source that holds the angle; it
  cited `AFT` alone, which gives no angle.

## Conflicts and how they were settled

1. **Root diameter.** Bolt Depot's chart (via Ray Girling: 0.092 to 0.148in) against NDS table L3 (search excerpts:
   #8 0.131in, #12 0.171in). The drill charts' softwood pilots follow Bolt Depot's (#8: 7/64in = 0.109in against a
   0.112in root), so the card takes Bolt Depot's; the root appears only in a failure message.
2. **#6 pilots.** Blacksmith Bolt and Bolt Depot 3/32 and 7/64in; WorkshopCalc 5/64 and 3/32in; Engineering ToolBox
   1/16 and 3/32in (it runs a size small throughout). Two makers agree: 3/32 and 7/64in. Woodworker's Journal's rule
   (the root in softwood, 1/64in more in hardwood) gives the same.
3. **Countersink angle.** 82deg (Aspen, ASME B18.6.1 summaries) against Engineering ToolBox's 80deg: 82deg. Metric
   90deg admitted as well (above).
4. **Bolt or a new kind.** A `Bolt` carries a nut (`nut_af`, `nut_h`) and `lookup("nut")` finds every bolt; a wood screw
   has neither, so the catalog has a small `WoodScrew` kind (gauge, d, root, head, pilots, shank hole), and
   `clearance()` takes it through its own `clearances`.

## How the rules measure (and the limits of it)

- **`clearance`**: the clearance holes' wall diameter, at least the shank hole, at most it plus the build's allowance
  and one drill size. Under the screw's own diameter, the message says the thread bites the carried piece.
- **`pilot`**: the pilots' diameter from the softwood's to the hardwood's; then each pilot within 0.05mm, square to
  the pilots' axis, of a clearance hole's axis (`points`): pilots off the screws' line fail.
- **`embedment`**: along the pilots' axis (`Measure.axis`), turned to run from the clearance holes into the pilots.
  `span` of the pilots and of the holding piece give the pilots' depth in it; the screw's reach is its length less the
  carried piece's thickness, from where the heads sit (a countersink's mouth, else the clearance holes' top, a
  counterbore's floor) to where the holding piece starts. Checked in order: the pilots in the holding piece, the
  pilots at least 7D deep, the screw at least 7D in, its tip short of the holding piece's far side (`TIP`). The far
  side is the holding piece's span along the axis: a holding piece with a recess under the screw would read deeper
  than it is.
- **`countersink`** (seat bound): a countersunk head's holes each open into a cone in the head's band (80 to 82deg US, 89 to 91deg metric, since the card gaps fix) whose mouth lies on
  the seat and is at least the head across; a pan head's seat has no cone.

## New `Measure` behaviour

`Measure.span` on a hole-pattern role (a `Holes`, one hole of it, or a pattern port): the span of the holes' faces.
Before, a pattern port had no faces to span. Tested through the card's rules (a joint of two parts binding pattern
ports).

## Fix round 1 (review, 2026-10-06)

**The Wood Handbook read directly.** FPL-GTR-282 (2021), chapter 8 (Rammer), https://research.fs.usda.gov/download/treesearch/62253.pdf,
read with `pdftotext`. Confirmed, and the card re-cited to it (`HANDBOOK_SHANK`, `HANDBOOK_LATERAL`,
`HANDBOOK_WITHDRAWAL`, kind `standard`):
- p. 8-10: equation 8-10a (p = 108.25 G^2 D L, N, mm) and 8-10b (15,700 G^2 D L, lb, in); G ovendry at 12% moisture,
  D the shank, L the thread's penetration; lead holes about 70% of the root in softwoods, 90% in hardwoods; table
  8-8, the gauges the equation fits by length (1/2in: 1 to 6; 3/4in: 2 to 11; 1in: 3 to 12; 1-1/2in: 5 to 14; 2in:
  7 to 16; 2-1/2in: 9 to 18; 3in: 12 to 20), outside which the load is likely less (now in `withdrawal()`'s
  docstring); end grain averages 75% of side grain.
- p. 8-11, lateral resistance, pre-1991: equation 8-13 applies when the penetration into the block receiving the point
  is at least seven shank diameters; the end distance no less than the side member's thickness, the edge distance no
  less than half of it (the `pilot-ends` convention now says this, replacing the NDS commentary's nail table).
- table 8-9: shank diameters by gauge, #6 0.138, #8 0.164, #10 0.190, #12 0.216in (`d` now cites it).

**Rule changes.**
- `pilot`: pilots and clearance holes pair one to one (counts equal, each pilot on its own clearance hole's axis), so
  a clearance hole with no pilot fails. The size messages name the chart's bound ("over the hardwood's pilot", "under
  the softwood's"), not the root, which the accepted 1/8in #8 hardwood pilot exceeds.
- `embedment`: the holding piece starts where its body does along the pilots' axis. In order: the pilots in it; the
  clearance holes reach it within 0.05mm (a blind hole, or a gap between the pieces, fails; a hole running on into
  it fails); the pilots start at that face (pilots drilled from the far face fail, named so); then the depth, the
  reach and the tip. The carried piece's thickness is the clearance holes' own run (from the heads to the far end,
  a cone cut from the far face counting), not the run to the holding piece.
- `countersink`: the cone is at most the head plus the build's allowance and `CSK_MARGIN`, 1mm (typical, `FLUSH`: a
  cone 1mm over sinks an 82deg head 0.58mm, a 90deg 0.5mm, "flush or a little below"); a 16mm cone sinks a #8 head
  4.35mm and fails.
- A `WoodScrew` of your own: `clearances` is required, with "normal" its shank hole (no silent fallback to a bolt's
  ISO 273 table), and `wood_screws.screw(yours, length)` takes it, its values sourced to its own `source` (kind
  `typical`). The catalog reply prints the example, tested end to end.
- Lookups: a bare number matches a wood screw's (or contact's) tokens whole: "#2 wood screw" finds nothing, "#1" no
  wood screw; "#12 wood screw" finds WOOD_12 and WOOD_12_PAN.

## Card gaps (M2e follow-up, 2026-10-06)

The cards-arm pilot (`evals/runs/2026-10-06-cards/PILOT-NOTES.md`) built a workbench whose countersinks were a 45deg
`Chamfer` on the clearance holes' edges, and the `countersink` rule passed it.

### B1: the countersink's angle is the screw's head's

**The false pass.** `Chamfer(d, edges_between=(face, holes.wall))` is an equal-distance chamfer, so its cone is always
90deg included. The rule accepted an 82deg or a 90deg cone for every screw (first round: "the `countersink` rule takes
either cone"), so a #8's 82deg flat head in a 90deg cone passed. It bears on the cone's rim alone. Reproduced by
`test_a_45deg_chamfer_on_a_us_screw_fails_the_countersink` before the fix (the joint passed every rule).

**The fix (as revised in fix round 1).** The cone's included angle must lie in the screw's own head's band,
`spec.angle_min` to `spec.angle_max`:
- a screw by its gauge (`screw(8, ...)`, a US flat head, ASME B18.6.1): 80 to 82deg, ASME B18.6.3 table 1's flat
  head band (`B1863`; B18.6.1 gives 82deg as the maximum, the same head). The 82deg cutter is its top.
- a screw by its diameter (`screw(4 * mm, ...)`, a metric countersunk wood or chipboard screw, ISO 7050 / DIN 7997):
  89 to 91deg, ISO 15065's countersink for heads to ISO 7721, 90deg +/-1deg (`ISO_15065`, standard). ISO 15065's scope
  names ISO 7050's tapping screws, so this is the band for a metric wood screw's countersink, not borrowed from a
  machine screw. An equal-distance `Chamfer` (90deg) passes.
- a `WoodScrew` of your own: its `head_angle` +/- 1deg (ISO 15065's countersink tolerance, typical).

`metric_angle` is gone from the spec; `angle_min` and `angle_max` replace it (`None` on a pan head), and
`countersink_taper` (and the helpers below) cut the screw's own head's nominal angle. A 90deg cone under a US gauge
screw fails, the message adding "a metric screw? give its diameter: screw(4.2 * mm, ...)" (the gauge's ISO 1478
thread).

First round (superseded): a 2deg band symmetric about the nominal (80 to 84, 88 to 92deg), from the heads' bands and
ISO 10642's 90 to 92deg (a machine screw's head, a public excerpt). The review asked for one-sided bands and a metric
source that governs tapping screws; ISO 15065's preview gives the countersink itself.

**The metric head (fix round 1).** A countersunk screw by its diameter now has DIN 7983's head, `head_d` = dk by its
ISO 1478 thread: ST3.5 6.8, ST4.2 8.1, ST4.8 9.5, ST5.5 10.8mm (`FULLER_DIN`, already cited). Before, it kept the US
gauge's head (8.43mm for a #8), so a countersink sized for a metric head (8.4mm) failed as too narrow. The `countersink`
rule's band for a 4mm screw is 8.1mm to the wider of the head plus the 0.3mm allowance and 1mm margin (9.4mm) and
ISO 15065's countersink for its thread, Dc max (`csk_max`: ST3.5 8.4, ST4.2 9.6, ST4.8 10.65, ST5.5 11.75mm; fix
round 2), so the standard's own countersink, 9.4 to 9.6mm for ST4.2, passes and 9.7mm fails. Its `head_h` is DIN 7983's
k (`FULLER_DIN`: 2.1, 2.5, 3.0, 3.4mm; fix round 2; no rule reads it). A pan head given by its diameter keeps the US
pan head (metric pan heads are not carded).

### B2: the hole helpers

The module docstring promised `Holes(spec.pilot("softwood"), depth)`, leaving the depth and the countersink to the
author; the pilot's workbench agent drew every hole by hand. The spec now has helpers that return what `Holes` and a
cut take, each from the card's own sourced values (no new value):

| helper | returns | from |
|---|---|---|
| `spec.clearance_hole(allowance=None)` | the clearance hole's diameter: `shank` plus the build's `[fits] clearance` (= `clearance(spec.screw)`) | `SHANK` |
| `spec.pilot_hole(carried, species="softwood")` | `(diameter, depth)`: the chart's pilot, as deep as the screw reaches into the holding piece, its length less the carried piece's thickness | `BLACKSMITH`; the reach as the `embedment` rule measures it |
| `spec.countersink(face, at=..., allowance=None)` | the cut `Extrude`: the head plus the allowance across on `face`, a cone of the head's own angle (`countersink_taper`), down to the screw's diameter | `AFT` head, `ASPEN`/`FULLER_DIN` angle |

`Holes` has no countersink option in aicad, and a `Chamfer` is always 90deg (B1), so the countersink is a tapered cut
`Extrude`, as `nema_wd6`'s. `pilot_hole` refuses a carried piece as thick as the screw is long (`unknown-spec`); a screw
too short or too long for the holding piece is the `embedment` rule's to say. Tested: a joint drawn only with the
helpers passes every rule for a #6, #8, #12, a #8 pan head, the hardwood pilot and a 4mm metric screw.
