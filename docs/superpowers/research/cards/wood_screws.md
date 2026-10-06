# Research note: the `wood_screws` card (#6 to #12 wood screws, countersunk and pan heads)

M2e Task 9. Read 2026-10-06. This note records where each value of `src/aicad/cards/wood_screws.py` (and of the
catalog's `WoodScrew` items `WOOD_6` to `WOOD_12_PAN`) comes from, which of the brief's starting values it confirms or
corrects, and how conflicts were settled (M2e Decision 4). No standard's text is copied: values only, with their
places. ASME B18.6.1, ISO 1478, ISO 7050 and the AWC NDS were not bought, and no third-party copy of any was opened.

**Limits.** The USDA Wood Handbook's PDFs (FPL-GTR-190 chapter 8, FPL-GTR-282 chapter 8) are free, but the FPL
server refused them (HTTP 403) and the treesearch copy's text could not be extracted with the tools at hand. Its
values below come from Engineers Edge's page quoting the handbook, from search-engine excerpts of both editions, and
from the 1999 edition's chapter 7 (which search excerpts show saying the same). Bolt Depot's and Rockler's charts
refused to load; Bolt Depot's values are those its search excerpts and Blacksmith Bolt's identical page give. AWC's
NDS 2024 chapter 12 is free to view without registration, but its PDF's text could not be extracted: NDS section
numbers are from public summaries.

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
| `HANDBOOK_LATERAL`, `HANDBOOK_WITHDRAWAL` | USDA FPL, *Wood Handbook* (FPL-GTR-190, 2010), chapter 8, *Fastenings* (Rammer) | wood screws: withdrawal (eq. 8-10a, 8-10b), lead holes, lateral resistance (penetration into the member holding the point), end grain | standard (a free government publication) | https://www.fpl.fs.usda.gov/documnts/fplgtr/fplgtr190/chapter_08.pdf ; quoted at https://www.engineersedge.com/calculators/wood_screw_pullout_withdraw_resistance_15385.htm | 2026-10-06 (see Limits) |
| `TIP` | the screw inside its holding piece | 1e's tool tote and sawhorse references | typical | evals/tasks/fresh/tool_tote/reference.md, evals/tasks/fresh/sawhorse/reference.md | 2026-10-06 |
| `FLUSH` | Woodcraft (Sam Allen), *Guide to Sizes of Screws*; Popular Woodworking (Shanesy 2013) | countersink flat heads flush or below | typical | https://www.woodcraft.com/blogs/shop-knowledge-guides/wood-screw-sizes | 2026-10-06 |
| `ENDS` | NDS commentary table C12.1.6.6 (search excerpts); This Old House, *Drilling Pilot Holes* | prebored end distances for small screws as nails'; pilots near ends and edges | typical | https://www.thisoldhouse.com/woodworking/drilling-pilot-holes | 2026-10-06 |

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

- US flat head: 82deg (`ASPEN`; Engineering ToolBox's "80deg" column header is a typo, 1 source against 2).
- Metric countersunk wood and tapping screws (DIN 7983/7982, DIN 7997, ISO 7050): 90deg (`FULLER_DIN`). A 4mm
  European screw is a #8 by its diameter, and woodworkers outside the US countersink at 90deg, so the `countersink`
  rule takes either cone; `spec.countersink_taper` cuts the US 82deg. The metric heads' diameters (DIN 7983 ST4.2:
  8.1mm) are under the US head's (8.43mm), so a countersink as wide as the US head seats either.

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
- **`countersink`** (seat bound): a countersunk head's holes each open into an 82deg or 90deg cone whose mouth lies on
  the seat and is at least the head across; a pan head's seat has no cone.

## New `Measure` behaviour

`Measure.span` on a hole-pattern role (a `Holes`, one hole of it, or a pattern port): the span of the holes' faces.
Before, a pattern port had no faces to span. Tested through the card's rules (a joint of two parts binding pattern
ports).
