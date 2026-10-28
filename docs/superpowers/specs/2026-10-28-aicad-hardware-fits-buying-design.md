# Hardware, fits and complete buying (plan rev 2, item 4)

Goal: no hole without its hardware, no turned diameter without its fit, no line in the BOM a buyer has to guess.
Sources: the chair (finding 7), the gripper (9), the table (6), the valve (14), the reducer (2, 5), the PC case (6),
the drill (its screws), the mouse (its base's fixing) and the router's buildability gap 3. OCCT block 440-449.

Every table aicad adds is sourced (`aicad.cards._core.Source`): a standard or a maker's catalogue read on the day
(WebFetch reaches most sites from the cloud env; curl does not), else `"typical"` with what was remembered and why.
Bought parts are `process = "none"` parts with a spec, so the fab pack's BOM lists them with their sources
(`kernel.fab_bom._bought`); one with no source is a gap there.

## 1. Fits on turned diameters, and the keyseat

- **Declared fits.** A turned (or any round) diameter can carry an ISO 286 class: a part declares it on the feature
  that makes the diameter (`self.fit(self.seat_a, "k6")`, a declaration recorded on the part, metadata only: the
  model stays at nominal). `catalog.tolerances` already holds ISO 286's grades and deviations (shafts f, g, h, k; holes
  H, K, M, N, P); add what the seats need (shafts j/js, m, n, p, r if absent; the tables' sizes to 400mm).
- **Checked against the mating bore.** A declared shaft fit and the bore it sits in (a `hole.bore`'s class, or a
  bought bearing's bore and outer ring, ISO 492 normal class) give the fit's limits: the largest clearance and the
  largest interference. The check names the kind (clearance, transition, interference) and passes when that is the
  kind the pair asks for: a bearing's rotating inner ring on a transition or interference seat (k5/k6/m6 for normal
  loads, the bearing makers' tables), a wheel on a keyed transition seat, a spacer on a clearance. A diameter with a
  bearing on it and no declared fit is a finding, not a pass ("no fit declared"). Found by the assembly's coaxial
  touches (the build-order graph's), so no pair is typed twice.
- **On the drawing.** A diameter dimension of a fitted step reads `Ø15 k6` with its limits (`drawing.tolerance.fit_text`,
  as a bore's `H7` already does).
- **Keyseat.** `mech.keyseat(part, name, d=, z0=, z1=)` (or a feature of the same reach): DIN 6885-1's key for `d`, the
  seat milled on the diameter with its floor frame and `<name>_seat` port, the `turn-off-axis` allowance it needs, and
  on the drawing its width (P9 or N9) and depth `d - t1`. The reducer's own helper goes.

## 2. Pivot hardware and the grip

- **Catalogue parts** (`aicad.parts`, sourced): hex bolts ISO 4014/4017, hex nuts ISO 4032 and nyloc ISO 7040, plain
  washers ISO 7089 (and 7093 large), shoulder bolts ISO 7379, Chicago screws (a maker's), solid rivets (DIN 660/661)
  and blind rivets (ISO 15977), spacer sleeves (a tube cut to length). Each a `Part` with ports at its head's bearing
  face and its axis.
- **A pivot stack.** One call places a bolt's whole stack along an axis: head, washers, the layers it passes, spacers,
  washer, nut (`parts.pivot(...)` or the like): its gaps are modelled washers, not room left for them.
- **Grip.** A check reads each bolt's grip from the build (head face to nut face along its axis) and holds its length
  against it: a hex bolt's thread past its nut by at least two pitches (ISO's usual one to three), its plain shank
  through any layer that turns on it; a shoulder bolt's shoulder longer than its grip by its free play; a rivet's
  length its grip plus the maker's allowance. A short or long bolt says which stock length fits.
- **The chair** refits its pivots with them: M8 hex bolts, nylocs, washers in the 3mm gaps, its spacer sleeve, each
  grip checked; its BOM lists them.

## 3. Dowel pins and screws up through a base

- **Dowel pin** ISO 8734 (hardened, m6) and ISO 2338 (m6/h8) as parts, with the holes they go in
  (`hole.dowel(pin, fit="press"|"slip")`, a reamed H7 or a slip bore). The gripper's pin is one.
- **`fab_screws` follows a screw up.** A screw that goes up through a base's clearance hole into a part's pilot hole
  (a thread-forming screw) is a screw of the graph like one going down into a tap: the gripper's bracket screws are
  found, sized by rule C, and in the BOM.
- **Placed screws:** the gripper's bracket screws (M3 forming) and the servo's tab screws (M2 forming); the table's
  buttons screwed to the top (wood screws, `catalog.WoodScrew`), each button with its clearance hole and the top with
  its pilot.

## 4. Wrench flats

A feature for two (or six) flats across a turned diameter, by their width across flats (ISO 272's series), along a
length: `WrenchFlats(...)` cut on the part's own axis. The valve's body and bonnet get them. The drawing shows the
`AF` size; `reach` can ask for a spanner of that size (an open-end spanner as a tool, DIN 3110's head) where it fits.

## 5. Sheet, moulded and gearbox hardware

- **PEM clinch hardware:** self-clinching nuts (CLS/CLSS) and standoffs (SO/BSO), with the sheet's hole and the
  least sheet thickness and edge distance from the maker's tables (a `sheet-*` lint where they are broken). The PC
  case's clinch nuts and board standoffs are parts, its cover's four M3 screws are found.
- **Thread-forming screws for plastics** (PT/Plastite-style, the makers' tables): the boss's pilot and outside
  diameter and the engagement, read in `hole.pilot` as a boss check. The drill's and the mouse's base screws are
  placed (the mouse gets its bosses).
- **Gearbox hardware:** circlips DIN 471 (shaft) and DIN 472 (bore) with their grooves (`hole`/feature), lip seals
  DIN 3760 form A in their bores (the shaft's journal and the bore checked against the seal), shims DIN 988, oil plugs
  DIN 908 with their sealing ring, breathers. The reducer gets its lip seals, an oil plug and a breather, and shims
  where its caps set the bearings' float.

## 6. Buying

- **Cut-to-length orders state the length.** A rail or ball screw bought cut to length is ordered at its length with
  the maker's cut tolerance and end-machining named (the ball screw's ends are the support unit's shapes); the cut
  list's "the stock length it is cut from is not in its spec" gap goes for the router's rails and ball screws.
- **Named crimp contacts.** JST VH, XH (and any terminal the router's cables use) name their contact's part number
  with the wire range it takes; the "crimp contact's part number is not in aicad's catalogue" gaps go.
- **No "to suit" screw lengths.** A clip's base thickness at its mount hole is in its spec, so its screws get a stock
  length by rule C.

## Done when

Each section's example refits run in their tests; the router's fab pack has none of section 6's gaps; Hypothesis
fuzz tests (`ci` and `fuzz` profiles) cover the fits' limits, the grip rule, the flats' geometry and the clip
lengths; the docs (`docs/guide/`), the findings' follow-up notes and the main spec's §10 say what landed; router
renders in `/mnt/project-files/renders/hardware-fits/`.

## Tasks

1. Fits and keyseat (section 1), the reducer's shafts and the drawing callout.
2. Pivot hardware and the grip (section 2), the chair.
3. Dowel pins and screws up through a base (section 3), the gripper and the table.
4. Wrench flats (section 4), the valve.
5. Sheet and moulded hardware (section 5, first two bullets), the PC case, the drill and the mouse.
6. Gearbox hardware (section 5, third bullet), the reducer, after task 1.
7. Buying (section 6), the router.
8. Close-out: fuzz tests where a task left none, docs, findings notes, §10, CLAUDE.md, renders.

## Outcome

Landed on master 2026-10-28. Every section done; the router's fab pack lost its crimp-contact, cut-length and "length to suit" gaps (97 to 80 gaps on the base of the day). Two reviews found 15 issues (a fully threaded bolt passing as a pivot, the cut list taking hardware for stock, one fit per feature, a clinch nut's thread drilled from the wrong face, screws over 50mm dropped, upward screws' heads on the wrong face in reach and step visuals, among them); all fixed with tests.

Carry-overs:
- `reach` with a spanner (an envelope swung square to the axis); `spanner()` data and `spanner_fits` are in.
- `fits_ok` checks the kind, not the class by load (light, normal, heavy); the hub's keyway is still the reducer's own sketch.
- Circlip thrust capacity, a sight glass, shim packs from a measured float; the cap and cover screws are still `screw_fits` checks.
- Typical figures to read against makers' own tables: Chicago screw sizes, rivet lengths, clip bases, the ball screw cut tolerance, BSO thread depths, PT head heights, DIN 988 pairs other than three.
- The DIN rail's stock length; Mini-Fit Jr and HARWIN contacts (unused by the router).
- `mould-core-pin` now flags the mouse's 8mm screw pilots (true of the model, left visible).

