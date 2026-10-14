# W2: Cable clips and their mounts

**Status:** done 2026-10-14 (see "Outcome" at the end). Approved 2026-10-14; the user answered its four open questions (below). The user proposed it on 2026-10-13, looking at W1's router render ("the wires look real good"): "we can route the wires using wire clips, i.e. the model adds wire clips and says the wires should go through these clips and also create some mounting for the clips like some plastic mushroom push pins thingys or adhesive to hold the wires or something else". They put it right after W1 and before R2. It feeds the router's finish line, F1's fab pack: real clips in the bill of materials and real mount features in the parts. It rests on:
- **The research:** `docs/superpowers/research/reports/Cable clips and their mounts.md`, its notes (`clip_catalogue.md`, `mount_features.md`, `support_spacing.md`) and its Fact-check. Two checkers read about 275 claims and fixed 23. Where this spec uses a figure they could not open (the IET table, HT's T18R), it says so.
- **W1** (`docs/superpowers/specs/2026-10-13-aicad-w1-cable-runs-design.md`, its plan's Decisions and its Outcome). Today a clip is a `Datum.frame` port. `seated` holds it at most d/2 + 1mm off its part (W1 Decision 42). Every free span gets 5% slack (`cable_rules.SLACK`). Arcs are laid at k·d on the cable's centre line.
- **The probes:**
  - cable after-probe b (`docs/superpowers/practice/cable-probe-after/b/project/REPORT.md`), its stuck points 1, 2, 3 and 8;
  - `docs/superpowers/practice/probe-metrics/FINDINGS.md`, theme 9 and "found but didn't answer" rows 13 and 14;
  - the SCARA probe's stuck points 10 to 12 (`docs/superpowers/practice/scara-probe/project/REPORT.md`).
- **Precedents in the code:**
  - `wood.butt_hinge` places bought parts and cuts their host with `Cut` (`kits/wood.py`);
  - `hole.panel` is a hole with a panel-thickness window (M6a);
  - W1's chain layout lays every cable that rides a chain (`kernel/cable_checks.chain_layout`);
  - R2's draft offers a `reach` state only once it passes every check.

## The user's answers (2026-10-14)

The draft's four open questions, answered by the user on 2026-10-14:
1. **How far aicad goes toward placing clips** (§8): **propose, don't place.** aicad proposes positions and rows, each checked, as lines to paste. Placing on request (`Cable(..., clips=)`) waits until an after-probe still spends calls placing clips.
2. **The bend radius on free spans** (§6): **to the cable's inner surface,** R = k·d + D/2, as the research advises. It changes W1's routes by d/2 a turn. Chains keep igus's own rule.
3. **The span limit for cables up to 9mm** (§7): **fail at the IET table's 250mm horizontal** (extrapolated from flat cable). `span=` states another limit, never past FAA's 610mm.
4. **The after-probe's baseline** (§13): **a fresh baseline on master,** not probe b (the user's choice over the recommendation). It runs probe b's brief word for word on master `bab36a7b`, before W2 merges, from the same starting project (`examples/router` at `bc1ceddf^1`, no cables): `docs/superpowers/practice/cable-probe-baseline-w2/`. W2's after-probe gets the same brief and starting project, and its build times are compared too.

## Why

**The probes hand-made what W2 should supply.** Cable after-probe b wired the router with `examples/router` off limits and passed 288 checks. But:
- **It wrote 34 clips as parts of its own:** printed P-clip pads with a port each, made through a factory because a string is no part parameter (stuck point 3).
- **It learned the seat rule only by failing.** Each port sits d/2 off its pad and up to 1mm more. It found out why from 0.06mm³ `clear` failures (stuck point 1; FINDINGS row 13).
- **It guessed the chain's slot positions** from a turn error ("41.3mm between them"), and its first lanes were wrong (stuck point 2; FINDINGS row 14).
- **The spindle cable's first span ran about 450mm with no support,** and nothing said so. Nothing sized cables that share a clip (stuck point 8).
- **It wanted routing help:** "from here to there, via this chain". It placed its clips over about 12 builds of 3 to 7 minutes each (stuck point 1).

The SCARA probe's cable stuck points are a different set: torsion down a hollow shaft (10), a cable routed through two joints (11), and a terminal's allowance (12). W2 answers none of them directly (§12).

**The research moves W2's weight from strength to geometry.**
- **Makers publish fit windows, not holding strengths.** A clip is decided by a bundle window [D_min, D_max] with a tie-width limit, and one mount window chosen by its family. HT's 157-04130 fir tree takes a 6.1–6.9mm hole in a 0.7–3.5mm panel and a 1–35mm bundle (HT TDS).
- **The host's process turns the window into a feature.**
  - A printed plate needs `[fits] hole` and a pocket in its back face: the anchor's panel is 3.0–3.5mm, and printed plates are thicker.
  - Aluminium takes a tapped hole.
  - Sheet under 3mm can't hold one diameter of M3 thread.
  - A T-slot clip twists into the slot with no nut.
- **Spacing comes from standards.** FAA AC 43.13-1B puts clamps at most 610mm apart, ties where supports are over 305mm apart, and sag at 12.7mm at most. The IET table is the only one keyed on diameter. It gives 250mm horizontal for cables up to 9mm, a row extrapolated from flat cable. Probe b's 450mm span is 1.8 times that.
- **Strength rarely binds.** Ties are rated 150–535N (HT TDS). A clip carries 0.4–0.7N of cable at desktop scale. The one strength rule that binds is 3M's tape area rule: a 19mm adhesive base carries about 63g.
- **Clips change W1's own numbers.**
  - 5% slack between two still clips sags 41mm on a 300mm span, against FAA's 12.7mm.
  - A clip holds the cable at its own height, not at d/2.
  - Cables sharing a clip need a larger radius: +3.9mm for the spindle cable in the research's worked bundle.

**W2 gives clips what W1 gave cables:**
- a catalogue of sourced clips and ties, in eight families;
- a clip declared in one line on its host's face, which draws itself, cuts its own mount by the host's process and holds the cable at its own height;
- several cables in one clip, sized as a bundle;
- checks for fit, mount, support span and adhesive holding, each naming its source, with strength as advice;
- clip positions proposed where a span is too long, each checked before it is offered;
- the chain's slots as ports;
- clips, ties and their screws in the cut list's buy block, for F1.

## Principles

- **Few new concepts.** One part (`Clip`), two catalogue kinds (`ClipSpec`, `TieSpec`) and new rules inside W1's `cables_ok`. Everything else is reused:
  - `aicad.hole`'s sizes by process;
  - `Cut`, as `wood.butt_hinge` cuts its mortises;
  - W1's path, sampler and chain layout.
- **Declared, not drawn.** You name the row, the host, its face, a point and the way the cable runs. aicad draws the clip, cuts its mount, picks its tie and lays the cable through it.
- **aicad decides what has one right answer:** the hole's size for the process, the pocket, the tie, the cable's height in the clip, a bundle's diameter, where the slack goes. The agent never states them.
- **Geometry with maker thresholds; strength as advice.** Fit windows and spans fail. Holding forces are reported. 3M's area rule warns. Anchor grip is refused: no maker publishes it.
- **Every number names its source,** in W1's kinds: sourced (maker, standard, public), typical (labelled), parameter (the agent's) and refused. Where sources conflict, the conservative value is the default. Where one maker's sheet contradicts itself, the intersection is taken, citing both readings.
- **Messages name the fix:** the row that fits, or the lines to paste.
- **Never short.** A clip only lengthens a path, and a cable in a bundle carries its lane's bound.

## 1. Clips and ties in the catalogue (`aicad.parts`)

`ClipSpec` is catalogue kind `clip` (aliases "clip", "cable clip", "tie mount", "tie base", "push mount", "fir tree", "p-clip", "edge clip"). It is a sourced `_BoughtIn` in a new `parts/clip_data.py`, as `CableSpec` is, registered in `all_items()`. Every row carries:
- its `family`, maker and part number;
- `bundle`, [D_min, D_max]: a tie-based row's comes from its tie unless the row gives its own;
- `width`: its length along the cable, the straight the cable keeps through it (9.5–15mm for P-clips and edge clips, 13–38mm for bases: the research);
- `axis`: where the cable's axis sits above the mounting face. It is H + D/2 for a tie over a base or a head, since the cable rests on top (derived). It is a fixed offset for a P-clip or a one-piece clip: the strap plus half the opening (derived from the row);
- its envelope: a footprint W × L × H, a ring and tab, or a disc and what stands behind the panel;
- its material and temperature window. An adhesive row also carries its adhesive's own window, kept apart from the product's;
- a source on each field.

Its family adds its mount window. The seed rows:

| family (`family=`) | its window | seed rows | source |
|---|---|---|---|
| push-mount anchor (`push`) | hole [min, max] or a nominal; panel [min, max] (min None where unpublished); tie width; loop strength; the envelope behind the panel | `HT_157_04130` fir tree (hole 6.1–6.9, panel 0.7–3.5, bundle 1–35, tie 4.7, 150N); `HT_150_15493` arrowhead (5.7–6.3; panel 1.0–3.0, the intersection of its fields and its text); `HT_156_00235` PA46 fir tree (8.0–8.5, 1.5–4.0); `HT_151_00229` push button (6.25–6.55; panel 3.0, both its minimum and its maximum); `PANDUIT_PBMS_H25` (6.4 nominal; panel ≤ 3.2) | HT TDS; Panduit catalogue B2.18 via a distributor, labelled |
| adhesive tie base (`adhesive_base`) | footprint; G, the widest tie; fixing hole and centres; adhesive | `HT_MB3A`, `HT_MB4A`, `HT_MB5A` (synthetic rubber; G 4.1, 5.4, 8.9; MB5A's adhesive −18 to +66 °C, the product −40 to +85); `HT_MB3APT_A` SolidTack (acrylate, G 4.4) | HT MB catalogue; HT UK pages |
| screw tie base (`screw_base`) | footprint; hole; the maker's screw | `HT_MB2` (hole 5.0, M4), `HT_MB4` (4.2, M4), `HT_MB5` (4.7, M4); G unpublished | HT TDS |
| self-adhesive clip (`adhesive_clip`) | footprint; bundle max; reopenable | `HT_RB5`, `HT_RB8`, `HT_RB14`, `HT_RB20` (≤ 5, 8, 14, 20) | HT RB catalogue |
| P-clip, D-clip (`p_clip`) | opening; hole; width; strap | `HT_4D15`, `HT_6D15`, `HT_8D15` (opening 15; hole 4.0, 6.0, 8.0); `RICHCO_N4`, `RICHCO_N6`, `RICHCO_N8B` (6.35, 9.53, 12.70; strap 1.6) | HT TDS; Olander, a distributor, labelled |
| edge clip (`edge`) | edge [min, max]; edge height min; width | `HT_151_00982` (1.0–3.0), `HT_151_01699` (1.5–2.0), `HT_156_01546` (0.5–2.5, its own 3.4mm tie), `HT_T50REC9SD` (1.0–3.0, bundle 5–50), `HT_EC1640` (1.6–4.0) | HT |
| T-slot clip (`t_slot`) | slot series; head | `MISUMI_HFCN5`, `MISUMI_HFCN6` (tie anchors), `MISUMI_HFCC5`, `MISUMI_HFCC6` (clamps), for HFS5 (slot 6) and HFS6 (slot 8); heads read from the drawing, labelled | Misumi p.2-781 |
| printed tie slot (`tie_slot`) | from its tie | `TIE_SLOT` (aicad's own) | derived: Nelco's slot margin plus `[fits] hole` (§3) |

`TieSpec` is kind `tie` (aliases "tie", "cable tie", "zip tie"): width, thickness, bundle range and loop strength. The seed:
- `HT_T50R`: 4.6 × 1.2mm, bundle 1.5–50mm, 225N (HT datasheet);
- `HT_T18R`: 2.5mm wide, 80N (RS listings seen in a search summary: unverified).

**Unknowns stay unknown.** A push mount's envelope behind the panel is mostly unpublished. Where a row has no drawing, it takes a cylinder the hole's maximum plus 4mm across and 15mm long, labelled aicad's own (assumed). The research records no clip masses, so a clip has no mass, as a LAPP cable has none (W1).

**Your own:** `ClipSpec(name="MY_BASE", family="adhesive_base", footprint=(20*mm, 20*mm), height=4*mm, tie_max=4.8*mm, width=20*mm, source="its datasheet")`.
- Its plain values are labelled given: a typical Source titled with your `source=` text, as W1's `CableSpec` labels its own (W1 Decision 38).
- A field its family needs is refused at your line if you leave it out, naming it.
- A field only one rule needs (a temperature window, a loop strength) leaves that rule "not checked: give X".
- `aicad catalog clip` and `aicad catalog tie` show the forms. A clip you model yourself as a part stays a bare `Datum.frame` port, with W1's `seated`.

**Not seeded, and why:**
- HT's ACFM T-slot mounts fit Bosch profiles; aicad's extrusions are Misumi's, and the ACFM's "panel" would need their lip.
- The oval-hole fir tree needs an oval hole; nothing asks for one.
- Essentra, Thomas & Betts and 80/20: their figures conflict or could not be read.
- Cushioned P-clips and "R-clips": no maker sizes. An R-clip is a shaft-pin fastener.
- Stick-on channels and slot covers: thin data, and no probe asked.
- igus's chain strain relief: W1's bracket clamp is the default, and neither machine needs another.

## 2. Declaring a clip: one line on its host

```python
from aicad.parts import Cable, Clip

# in Router.build(), where self.left and self.base are children (positions illustrative)
self.drop = Clip("HT_MB4A", on=self.left, face="+x", at=xyz(y=225*mm, z=300*mm), along="z", fix="screw")
self.foot = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-210*mm, y=175*mm), along="y", fix="screw")
self.z_cable = Cable("CF10_4X05C", ends=(self.x.riser.z_join, self.tray.z_motor),
                     via=[self.x.chain, self.drop, self.foot])
self.sp_cable = Cable("CF10_4G15C", ends=(self.x.spindle.lead, self.tray.spindle), current=10.4*A,
                      via=[self.x.sp_clip, self.x.chain, self.drop, self.foot])   # the two share both clips
```

- **`Clip(spec, *, on, face, at, along, tie=None, fix=None)`** is a bought part (`process = "none"`), placed on its host.
  - In an Assembly's `build()` it registers the clip and its mount, `drop` and `drop_mount`, as `wood.butt_hinge` registers its hinges and their cuts.
  - `spec` is a catalogue name or a `ClipSpec`.
- **`on` is the host:** a direct child part of this assembly, since the mount is a `Cut` and `Cut` takes a direct child. A host inside a sub-assembly takes its clips in that sub-assembly's `build()`, which exports them as W1 exports a port.
- **`face`** names the host's face by its outward normal, in the host's axes ("+z").
- **`at`** is a point in the host's axes (`xyz(...)`), or a frame port (its point), projected onto that face.
- **`along`** is the axis the cable runs on, in the host's axes and the face's plane ("x", "y" or a vector). The sense is aicad's: whichever turns the cable less, as W1 chooses a clip's (W1 Decision 9).
- **`tie`**, for a tie-based row, defaults to the row's own tie. Failing that, aicad takes the widest catalogue tie within the row's G whose range holds the bundle. `tie="HT_T18R"` states one.
- **`fix`**, for a base with a fixing hole:
  - "adhesive", the default for adhesive rows;
  - "screw": a screw through its fixing hole, from aicad's clearance table (MB4A's 4.0mm hole takes M3);
  - "both": HT advises screws as well where a higher load is expected (HT adhesive competence page).
- **It moves with its host.** A motion that moves the host moves its clips: aicad adds them to its `carried`, so a clip is never left behind.
- **It is drawn** as its row's envelope, so renders, `turns` and `no_interference` see it.
  - It is never paired with its host, since its mount is cut for it.
  - It is never paired with the cables through it: their fit is `fits` (§7), as W1 never pairs a chain with its cables.
  - It joins nothing in `holds` and has no mass. `export --each` skips it. The host's STEP and STL carry its mount.
- **Errors are `bad-clip`, at the `Clip(...)` line, naming the fix:**
  - a host that is not a direct child ("x.mast is inside x: declare the clip in XStage's build(), and export it");
  - no planar face with that normal under `at`;
  - `along` out of the face's plane, naming the two axes in it;
  - a family the host's process refuses (§3);
  - `fix="screw"` on a row with no fixing hole;
  - a tie wider than G: "HT_T50R (4.6mm) is wider than HT_MB3A's 4.1mm: HT_T18R, or HT_MB4A".

  Those that need the host's geometry are found at the solve stage and reported at the line, as W1's gate is.

*(Unsure: whether an assembly's `Cut` reaches the host's exported STEP and STL, and its lints. Task 1 checks it on the router. If it doesn't, the fallback is the bearing's pattern. The host declares `Holes(hole.clip(spec), at=...)`, and the clip is placed on that hole: two lines, and still no hand-made part.)*

## 3. The mount, by family and process

The host's process and its wall at the point decide the feature. aicad sizes it with `aicad.hole`'s numbers for that process, as `hole.panel` and `hole.insert` do. aicad has no sheet process, so "sheet" here is a CNC part whose wall at the mount is 3mm or thinner (aicad's reading).

| family | printed (FDM) | machined aluminium | sheet, 3mm or under | T-slot extrusion |
|---|---|---|---|---|
| push-mount anchor | a hole at the window's middle, drawn `[fits] hole` (0.2mm) larger; a pocket in the back face leaves a web of the panel's maximum where the wall is thicker | drilled at the window's middle; a counterbore from the back leaves the panel's maximum where the wall is thicker | drilled at the window's middle, no pocket | refused |
| screw base, P-clip, a base with `fix="screw"` | a heat-set insert for the clip's screw (`hole.insert`: M3_HEATSET, M4_HEATSET), since FDM refuses threads under M5 | tapped (`hole.tapped`: drill d − P), thread to 2·d or the wall | a clearance hole and a nut behind it | a T-nut of its series (R1's `TNut`) |
| adhesive base or clip | no feature: the face must print on the bed | no feature | no feature | no feature |
| edge clip | allowed with a warning: a printed flange in the edge window, its retention untested | an edge within the row's window | native: no hole | refused |
| T-slot clip | refused | refused | refused | no feature: its series must be the extrusion's slot |
| printed tie slot | two slots through the face and a bridge between them | refused | refused | refused |

- **On FDM the hole's axis should run along the print's Z.** A hole across the print is drawn as a teardrop, and its barbs seat worse in it (the research), so it warns. aicad knows each part's print pose (`export --each` uses it).
- **The pocket** is a counterbore from the back face to the web, as wide as the anchor's envelope behind the panel (§1). Barbs longer than the pocket stand out of the back face. The clip's body includes them, so `no_interference` and `turns` see them.
- **A wall under the panel's minimum** is refused, naming a thicker boss, a row with a lower window, or an adhesive clip.
- **Sheet takes a nut, not a thread.** 1–3mm of sheet holds 2 to 6 turns of M3 and 1.4 to 4.3 of M4 (derived, ISO coarse pitch). Only 3mm reaches the repo's 1·d for M3, and none for M4. aicad has no rivet-nut row, so a nut goes behind and the buy block lists it.
- **The T-slot series** come from aicad's frame data: HFS5 has slot 6, HFS6 slot 8 (`frame_data.py`).
- **The tie slot's sizes** come from the tie. Nelco's moulded mount uses a slot 0.2mm wider and 0.3mm higher than its tie (Nelco). aicad adds its own 0.2mm allowance, which gives drawn slots of 2.9 × 1.5mm for a 2.5mm tie, 5.0 × 1.7mm for the T50R, and 5.2 × 1.7mm for brands whose ties are 4.8mm (derived). The two slots sit a bundle's width apart. A host too thin for the slots and the bridge is refused, naming a boss or another family.
- **The snap C-clip is not in W2.** No source gives a printed clip's opening or lip, only its strain limit. The tie slot is the printed mount with no bought anchor.

## 4. A cable through a clip

- **`via` takes a `Clip`.** W1's `via` refuses a part ("give one of its frame ports"). It now accepts a `Clip` and reads its cable port. `ends` don't: a cable ends at a terminal.
- **The port is the cable's axis at the clip's height:** the point `axis` above the face (§1), with n along the run. On a tie base it is H + D/2, so 4.7mm + D/2 on an MB4A. The agent never works out d/2, and the question probe b answered by failing (FINDINGS row 13) doesn't come up.
- **The cable is straight across the clip's width.** A clip is two waypoints, `width`/2 either side of its port, joined by a straight. The free spans' arcs start outside it.
  - Sources: NASA-STD-8739.4A applies the bend radius "for bending that occurs in the installed interconnecting harness or cable" (7.2.19). Applying it at a clip is aicad's reading.
  - Never short: the shortest path to the clip's centre is never longer than the path to its entry plus the straight, so a clip only lengthens a cable's path.
- **`seated` reads a catalogue clip by construction.** The cable lies in its clip, and the clip sits on its host's face. What is left to check is `mount` (§7). W1's d/2 + 1mm stays for a bare port (W1 Decision 42). Its help now says why: the span bends away just past the pad.
- **A clip is a support.** W1's spans between stops become still spans between supports, terminal spans, or moving spans (§6, §7).

## 5. Several cables in one clip

A clip in the `via` of several cables carries them as a bundle, as a chain carries every cable that rides it (W1 Decision 19).
- **Its diameter is Glenair's method.**
  - Up to 10 cables, D = f(N)·d̄: the count-weighted mean diameter times Glenair's bundle factor, 2.0 for 2, 2.2 for 3, 2.4 for 4, 3.0 for 7 and 4.0 for 10 (Glenair calculator).
  - Over 10, D = 1.25·√(Σd²). That fit is within 1.6% under and 10% over Glenair's table for N ≥ 3 (derived in the research).
  - For 3 to 10 cables, the larger of the two, since the closed form is the conservative one when sizes differ widely (the research).
  - Probe b's spindle cable and two shielded stepper cables (9.0 + 7.0 + 7.0mm) make 16.9mm. The router's spindle and Z cables (9.0 + 7.0) make 16.0mm.
- **Each cable is laid on the bundle's axis** at the clip's `axis` (H + D/2 on a base).
  - Its real place in the bundle is up to (D − d)/2 off that axis. W1's bound premise is that a span changes length no faster than its ends move.
  - So its cut adds (D − d)/2 for each span end at a shared clip, a term the `length` line names. It is loose by design: A-620 is plus-only.
- **A span between two clips that the same cables share** is laid at the bundle's radius (§6) for all of them, so they leave together. It is also swept and cleared as the bundle, radius D/2, so a part the real bundle would touch isn't missed. Where cables part, each span takes its own radius.
- **Fit uses D** against the clip's window (`fits`, §7). 16.9mm overflows HT's 15mm D-clip and its RB14. It fits an RB20, or any tie mount whose tie holds 17mm.
- **Span spacing doesn't relax for a bundle.** It takes the smallest member's row: a loose bundle is not one stiff cable (aicad's reading).

## 6. What changes in W1

**Slack moves to the terminals and the moving spans.** W1 adds 5% to every free span (Solid Edge's default). A shallow span of length L holding extra length ΔL sags about √(3·L·ΔL/8) (derived). On 300mm, 1.4mm of extra length (0.5%) already sags 12.7mm, and 5% sags 41mm. FAA AC 43.13-1B allows 12.7mm between supports (11-118). It puts slack "between the last clamp and the electrical equipment", and on spans to movable equipment (11-146c, 11-118). So:
- a **terminal span** (one ending at a terminal, a junction or a part's exit) and a **moving span** (its ends move apart) take the 5%, overridable by `slack=` as before;
- a **still span between two supports** (clips, a chain's clamped bracket, an external clamp) is cut taut. Its sag is 0 of FAA's 12.7mm by construction, and the `slack` line says so;
- the `length` line names where the slack stows ("12mm at tray.x_motor"). The cut still rounds up to 10mm, and that excess goes to the terminals too;
- clipped cables come out a little shorter. The router's and plotter's pinned cuts are re-pinned.

**Free spans bend at R = k·d + D/2.**
- **Why.** The research advises reading a maker's bend radius to the cable's inner surface:
  - igus doesn't say which it means (W1's `IGUS_RADIUS`);
  - Nexans, the one source that states a convention, measures at the inner curve;
  - a bundle that passes this reading passes either one.
- **The change.** W1 lays a free span's arcs at k·d on the centre line. W2 lays them at k·d + D/2, where D = d for a cable alone and the bundle's D on a shared span (§5).
- **The router:** the spindle cable turns at R49.5 instead of R45 (5 × 9 + 4.5). Z's CF10_4X05C turns at R38.5, X's and Y's CF9_4X05 at R30.25, and the stock leads at R42 (10 × 4 + 2).
- **The plotter:** its servo cable turns at R22 instead of R20.
- **Its effects:** `turn`'s room grows by d/2 a turn. Some clips move: the router's X corner clip sits R27.5 before its turn today. The plan moves them by `turn`'s messages.
- **A chain's `bend` keeps igus's own rule,** the chain's R ≥ k_moving·d. igus rates its cables for its chains and pairs the two numbers itself. Read the other way, R48 would no longer carry the spindle cable (49.5), and series 08 has no larger radius. Its inner-wall info line stays.
- **W1's k_fixed is already 5·d where igus gives 3·d for CF9 and CF10:** W1 took the conservative end. If routes get too tight, each row's own fixed factor is the sourced lever, not dropping the convention.

**`seated`** reads a catalogue clip by construction (§4). A bare port keeps W1's rule.

**The chain's slots become ports.** `chain.slot(cable, end="fixed")` is a frame port at that bracket's end section, on the cable's slot (offset across the width by W1's layout), with n out of the chain along the run.
- **It is for reading and placing.** `aicad inspect` and `measure` read it. `Clip(..., at=self.x.chain.slot(self.z_cable))` puts a clip in line with it.
- **It is no waypoint.** The chain section already ends there. `via` and `ends` refuse it, as they refuse a bracket's own port (W1 Decision 39). At the moving bracket it is read as built.
- **It is resolved once the model's cables are known,** as the layout is.
- **The `layout` info line gives each slot's place:** each cable's offset from the chain's middle, and where it leaves each bracket in the root's axes.

## 7. Checks: what `cables_ok` gains

There is still one call. `yield from cables_ok(self, by=[...])` checks every clip on the cables below this assembly, and lists any clip no cable passes (info). It gains `down="-z"`: gravity in the checking assembly's axes, for the span table.

**Per clip, five rules:**

| rule | verdict | threshold and source |
|---|---|---|
| `fits` | The bundle's D, or the cable's d, inside [D_min, D_max]: else an error naming the next row that fits. Above 95% of D_max it warns `clip-fit`. In a P-clip or D-clip, under 85% of the opening it warns `clip-fit`: "wrap tape" | Windows: maker. Glenair advises the next size when a bundle "almost exceeds" the limit; the 95% is aicad's own. FAA 11-146a accepts tape to make a clamp snug; the 85% is aicad's own |
| `tie` | The tie's width ≤ the base's G, and the bundle within the tie's range: else an error | HT MB catalogue: G 2.7, 4.1, 5.4 and 8.9mm. HT's screw-base TDS give no G: "not checked" |
| `mount` | The clip on its host, by family (below): errors, and three warnings | below |
| `adhesive` | An adhesive mount's temperature, surface, load and hang (below): warns `clip-adhesive` | below |
| `hold` | Info: the steady load on each support (g/m × half of each span either side) against the tie's loop strength. The anchor's grip: "not published: assumed no stronger than the tie" | Tie: maker (150–535N). Anchor: refused |

**`mount`, by family:**
- **Push mount:** the web at the hole within [t_min, t_max], else an error. The hole's margin each side is printed. An unpublished lower limit is said to be unpublished (Panduit). On FDM a hole across the print warns `clip-printed` (§3). *Sources:* maker windows, intersected where a sheet contradicts itself (aicad's own); `[fits] hole` 0.2mm (aicad's own, from community data).
- **Screw:** engagement under 1·d is an error. Under 2·d in aluminium it warns `short-engagement`. An insert's wall is checked as `hole.insert` checks it. *Sources:* the repo's 1·d (`screw_fits`); Nord-Lock gives about 1·d in steel and 2·d in aluminium. R2's draft uses the same warning code.
- **Footprint** (adhesive): the W × L patch planar and inside the face, else an error. A printed face that isn't on the bed warns `clip-face`. *Source:* 3M's tape "will not flow to fill gaps between the materials".
- **Edge:** the edge's thickness in the window, its height at least the minimum, and a free straight edge at least the clip's width, else an error. On a printed host it warns `clip-printed`: its retention is untested. *Source:* HT.
- **T-slot:** the clip's series is the extrusion's slot, else an error. *Sources:* Misumi; aicad's frame data.
- **Tie slot:** each leg's section at least 4 × the tie's loop strength over the filament's strength, else it warns `clip-printed`. The strength is 18 MPa across layers (the face printing face up) or 47 MPa in the layer plane (Prusament PETG TDS). At the T50R's 225N a leg needs 12.5mm² across layers and 4.8mm² in plane (derived). *Sources:* Prusament; the factor of 4 is aicad's own.

**`adhesive`** warns `clip-adhesive` when:
- **the host's temperature** is outside the adhesive's own window: MB5A's is −18 to +66 °C, not the product's −40 to +85 (HT). The temperature is a parameter: 20 °C by default, or E1's 50 °C for a part touching a stepper (`structure/data.py`, `STEPPER_TEMP`);
- **the surface is untested.** Aluminium is fine. PETG is inferred (info): 3M puts PET in its medium class, and Prusa calls PETG a PET copolymer. No source read classes PLA, ASA or ABS, so they warn;
- **the steady load** is over the area ÷ 57 cm² per kg. That is 3M VHB 4941F's static design rule, a proxy from another product (typical). It gives 63g for a 19mm base, 138g for 28mm and 249g for 37.7mm (derived);
- **a vertical span hangs** from an adhesive mount at its top. FAA 11-146: adhesive tapes are "not acceptable as a clamping means".

**Per cable, two new rules and three changed:**

| rule | verdict | threshold and source |
|---|---|---|
| `span` (new) | Still spans against the IET table and FAA's cap (an error, with its proposal: §8); bundle ties; moving spans' length and fixings (warnings). Below | below |
| `lead_in` (new) | The first clip from a terminal at least 25mm off for a bundle under 12.7mm, 51mm up to 25.4mm and 76mm above, else it warns `cable-lead-in` | NASA-STD-8739.4A Table 9-2 (the first harness tie), borrowed by aicad |
| `turn` (changed) | Arcs at k·d + D/2 (§6). A moving span with no maker's moving rating stays at 10·d | W1's Kabelschlepp figure. NFPA 79, as igus quotes it, gives the same 10·d for a loop |
| `slack` (changed) | Info: where the slack stows; each still span between supports taut, its sag 0 of 12.7mm | FAA 11-118 |
| `length` (changed) | Gains the bundle's lane terms (§5) and the slack's place | derived |

**`span`:**
- **A still span** is at most its IET row (below), for its smallest member's d and its orientation, else an error carrying its proposal (§8). *Source:* the IET On-Site Guide, as squote reproduces it (typical; the d ≤ 9mm row extrapolated from flat cable).
- **Never over 610mm.** `Cable(..., span=)` states another limit up to 610mm, labelled the agent's. *Source:* FAA 11-146.
- **A bundle span over 305mm** warns `cable-bundle-ties`. *Source:* FAA 11-158b.
- **A moving span over 300mm** warns `cable-moving-span`. *Source:* ALLPCB, one automotive article (typical).
- **A moving span ending at a bare port** warns `cable-unfixed`: the port declares no fixing. igus fixes a cable within 10–30·d of where the bending stops. A free span's arcs start at its stops, so a real fixing there meets that by construction.

**The IET table,** as squote reproduces it (mm between clips):

| overall diameter d | horizontal | vertical |
|---|---|---|
| d ≤ 9mm (extrapolated: squote gives it for flat cable) | 250 | 400 |
| 9 < d ≤ 15mm | 300 | 400 |
| 15 < d ≤ 20mm | 350 | 450 |
| 20 < d ≤ 40mm | 400 | 550 |
| d > 40mm | no row: give `span=` | |

- A span is vertical when its chord is steeper than 45° (aicad's own).
- A span's length is its path between its stops' points.
- A span counts whatever it lies along. The table is for sheathed cables in building wiring, which run along surfaces (aicad's reading).
- The guide itself is paywalled and was not opened. Every catalogue cable but LAPP's 9.1mm servo cable is 9.0mm or thinner, so nearly every desktop run is held to 250mm horizontal.

**What stays advisory, because makers don't rate it:** pull-out of any anchor from any panel; P-clip and T-slot grip; printed slot pull-out; snap fatigue; adhesive creep at temperature. Adhesive cure is an info line: "full strength after 72h; load after 24h" (3M).

**Allowable warnings:** `clip-fit`, `clip-face`, `clip-adhesive`, `clip-printed`, `short-engagement`, `cable-moving-span`, `cable-unfixed`, `cable-lead-in` and `cable-bundle-ties`. `bad-clip` is a stopping error. All join `diagnostics.ALLOWABLE` or `STOPPING`, and main spec §4.2.

## 8. Proposals

When a still span is too long, its `span` line proposes clips, as R2's draft has `reach` propose a state.
- **How many, and where:** ⌈L ÷ limit⌉ − 1 clips, evenly along the span's straight (a clip needs its width of straight). Each may move up to a quarter of the spacing, to the nearest place its mount passes.
- **On what:** the part the straight lies along: a face under it no further from the cable's axis than the clip's own axis height plus 2mm (aicad's own). The clip may lift the cable; the re-solved spans are checked.
- **Which row:** the one the cable's nearest catalogue clip uses on a part of the same process. Failing that, the process's default: a `TIE_SLOT` on FDM, an `HT_MB4A` screwed into M3 on aluminium.
- **Checked before it is offered:** each proposed clip passes `mount`, and the spans it makes pass `span`, `turn` and `clear`.
  - A proposal that doesn't is not offered, and the line says why: "no face under span 2 within 9.5mm: route it along a face, or give it a stand-off".
  - A span in free air needs a route, and aicad searches for none.
- **The fix comes first, ready to paste** (illustrative):

  "fix: add a clip at x 30.5 on base's top: self.x_cable_c1 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=30.5\*mm, y=-256\*mm), along="x", fix="screw"), then self.x_cable_c1 in x_cable's via after self.x_corner (checked: its mount, both spans, clear). Span 2 (x_corner to x_left) is 437mm, over 250mm (IET, horizontal, d ≤ 9mm: typical, extrapolated from flat cable)."
- **A moving span over 300mm gets no proposal.** It needs a clip on the moving part, or a chain, and the warning says so.

**How far toward placing.** The user's words, "the model adds wire clips", can mean the agent adds them or aicad does. There are four levels:
1. check only;
2. propose positions and rows, each checked, with the lines to paste;
3. place on request: `Cable(..., clips="HT_MB4A")` fills the cable's too-long still spans with that row, mounts included;
4. place unasked.

W2 builds level 2 (the user's answer 1):
- a clip cuts a hole in a part the agent owns, so it should be a line the agent reads;
- which face and which family to use are design choices;
- proposals checked as R2's are can be trusted.

Level 3 reuses all of level 2. It could follow if the after-probe still spends calls placing clips.

## 9. Outputs

- **The cut list's "To buy" block** gains clips by row and ties by row (one per tie-based clip, one per bundle). It also gains the clips' screws, nuts and inserts by size. F1's bill of materials reads this block.
- **Each cable's row** lists its clips in order from end a, each with its distance from end a, as W1 lists clamp marks (W1 Decision 25). The installer ties the cable at those marks.
- **The WireViz harness** doesn't change.

## 10. Sequencing and size

**About 10 tasks:**
1. **Measure first (scratch).** On a copy of the router, it settles four things and pins the budget:
   - whether one `Clip`'s `Cut` on the base reaches the exported STEP and the host's lints;
   - what the convention and slack changes break on both machines;
   - which of both machines' spans the IET table fails, and by how much;
   - the build time with ten clip bodies.

   It decides between `Cut` and the `hole.clip` fallback.
2. **The catalogue:** `ClipSpec` and `TieSpec`, the seed rows, your own, `aicad catalog clip` and `tie`.
3. **`Clip`:** placing; the body; the port at the axis and the clip's straight in the path; `via`; carried with its host; the mount by family and process; `bad-clip`.
4. **W1's changes:** where slack goes, R = k·d + D/2 on free spans, `seated` for catalogue clips; the router's and plotter's numbers re-pinned and their clips moved.
5. **Bundles and slots:** D, the axis and lane bound, the bundle's radius and sweep; `chain.slot` and the layout line's places.
6. **The clip rules:** `fits`, `tie`, `mount`, `adhesive`, `hold`.
7. **Spans and proposals:** `span`, `lead_in`, and the proposals with their checks.
8. **The showcases:** both machines' clips as catalogue clips; the buy block.
9. **Help, the skill, the guide and discovery.**
10. **The after-probe, the final review, the suite and the close** (controller-run).

**Each task commits its own Hypothesis properties** under the `ci` and `fuzz` profiles, and the close runs the fuzz profile. Any OpenCascade misbehaviour found gets its `occt-issues.md` entry and a pure-OCP repro test, as W1's OCCT-049 and OCCT-051 did.

**The budget:** the router's cold `aicad build --checks` grows by at most 15s over W1's measured 85.5s median, measured back to back as W1 measured it. Proposals are worked out only for failing spans.

**The split if it grows:**
- If the plan passes about 12 tasks, the families neither machine uses (edge clips, T-slot clips, P-clips and D-clips) split off as W2b, with their rules. W2 keeps the bases, push mounts, one-piece clips and the tie slot: every mount the two machines need.
- If task 1 finds that `Cut` doesn't reach the exported part, the fallback (§2) replaces it inside task 3, at no extra task.

**Order.** The catalogue and the clip come first, since the showcases need them. W1's changes come before bundles, which share the radius rule. Then the rules, then the proposals, which reuse the rules. The showcases come last.

## 11. Showcase and help

**`examples/router`** (machined 6061: a 12mm base, a 15mm upright, the mast):
- **Its ten bare clips become catalogue clips with real mounts.** Most are `HT_MB4A` bases screwed into tapped M3 holes. One adhesive `HT_MB3A` holds Y's run along the base's back edge: its CF9_4X05 is 36 g/m (igus 2012), so 9g over 250mm against 63g.
- **The spindle and Z cables share their clips** down the left upright and onto the base. That is a 16.0mm bundle on an MB4A with a T50R (G 5.4mm; bundle 1.5–50mm), its shared spans at R53 (45 + 8).
- **`span` fails X's run as built** (from the example's coordinates: derived, and task 1 measures). Down the base's right side it runs about 290mm, and along its front edge about 440mm, against 250mm. The beam-top spans to the upright are near the limit. The example takes the proposals and keeps the before and after in its docstring.
- **It passes** `cables_ok` with the new rules and `turns` with the clip bodies, within the budget. The render shows each clip on its face. The cut list lists the clips, ties and screws.

**`examples/plotter`** (printed ASA):
- The clip on the left end block's back face becomes a `TIE_SLOT` with an `HT_T18R`.
- The one on the inner post's toe becomes a push mount (`HT_157_04130`) with its back pocket, or an `HT_RB5` on a face that prints on the bed. The plan picks by the part's print pose and wall.
- The motors' stock leads take the proposals if their spans fail.

Across the two machines there is at least one of each: a screwed base tapped in aluminium, an adhesive mount, a push mount with its pocket in a printed part, a printed tie slot, and a shared clip. A fixture covers each of the edge clip, the T-slot clip (on an HFS5), the P-clip and the self-adhesive clip.

**Help:**
- **`aicad help clips`** (MCP `aicad://reference/clips`) covers the families and their windows, `Clip(...)`, the mount by process, the cable's height, bundles, the rules and their sources, and proposals.
  - It also offers the research's cheapest missing measurement: print a 6.4mm hole over a 3mm web, and a tie slot, each way up, then pull a fir tree and a T50R out of each.
- `aicad help cables` points to it. Its clip paragraph says a bare port sits d/2 off its face, and why.
- `aicad catalog clip` and `aicad catalog tie`.
- `docs/guide/cables.md` gains clips.

**Skill:** `building-mechanisms`' `cables` item says to hold every cable with catalogue clips, follow `span`'s proposals, let cables that run together share a clip, and point `along` the way the cable runs.

## 12. Out of scope, and carry-overs

- **Torsion through hollow joints.** The SCARA probe ran a cable down its shoulder shaft, and `cables_ok` reads it as a straight span (its stuck point 10). A twist check needs torsion ratings (igus CFROBOT) and a span whose ends turn about its own line. FAA's "twist, rather than bend" across a hinge (11-115) waits with it.
- **Routing search** ("from here to there, via this chain"). W2 proposes clips along a route you declare; it finds no route. Routing round obstacles and a loop's room (SCARA stuck point 11) wait too.
- **Limit switches,** and a check that each trips at its stroke end (FINDINGS capability 8). The after-probe's brief asks for three. They stay the agent's own parts.
- **The electrical catalogue:** controllers with connector ports, power supplies, a spindle's volts and amps.
- **Two small W1 carry-overs worth fixing before the after-probe,** since its brief hits them again: `DragChain(reverse=)` and `Nema(lead_at=)` (probe b stuck points 7 and 6). They are separate small fixes, not W2.
- **Anchor grip verdicts,** for fir trees, arrowheads, push buttons, T-slot clips and P-clips: nothing is published.
- **Families and rows not seeded** (§1), and the snap C-clip (§3).
- **The pass-through rule:** a grommet where a bundle passes within 9.5mm of a cut-out (FAA 11-146d). It needs to know where a cable passes through a part.
- **Cable-to-cable chafe and EMC separation** (probe b stuck points 8 and 10) stay on W1's later list. Bundles answer sizing only.
- **Drawn ties.** A tie is listed, not drawn.
- **Reach for a clip's screws.** The mount is a `Cut`, not a `Holes` feature, so `screw_fits` and `reach` don't see it, and `mount` checks its engagement instead. F1's build order may want it reached. The fallback (§2) would give it back.
- **Aerospace lacing pitch and the 3·d service loop;** the paywalled spacing rules (NFPA 79, IEC 60204-1, UL 508A, IPC/WHMA-A-620); vibration, fatigue and creep; drape and physics (deferred by the user).

## 13. Success criteria

1. **Units** reproduce the research's numbers:
   - **Bundles:** 9.0 + 7.0 + 7.0mm make 16.9mm (Glenair's mean form; 16.7 by 1.25·√Σd²), and 9.0 + 7.0 make 16.0mm. 16.9mm fails `HT_4D15` and `HT_RB14` and names `HT_RB20`.
   - **Bend:** the worked bundle at 5·d needs R53.4mm; the spindle cable alone needs R49.5.
   - **Spans:** a 450mm horizontal still span of 9.0mm cable fails at 250mm (1.8 times). It passes with `span=450*mm`, and 611mm fails whatever is stated. A vertical span fails over 400mm.
   - **Sag:** 1.4mm of extra length sags 12.7mm on 300mm, and 5% sags 41mm. A still span between two clips takes no slack.
   - **Adhesive:** 63, 138 and 249g for the 19, 28 and 37.7mm bases. A 280 g/m bundle over 250mm (70g) warns on `HT_MB3A` and passes `HT_MB4A`. The spindle cable alone (144 g/m, 36g) passes `HT_MB3A`. MB5A is read against −18 to +66 °C.
   - **Mounts:** `HT_151_00229` on a 6mm printed plate gets a 6.6mm drawn hole (6.4 + 0.2), a 3.0mm web and a 3.0mm back pocket. `HT_157_04130` on 12mm 6061 gets a 6.5mm drilled hole and a 3.5mm web. A wall under the panel's minimum is refused.
   - **Ties:** `HT_MB3A` refuses `HT_T50R` (4.6mm over 4.1) and takes `HT_T18R`. Tie slots are 2.9 × 1.5 and 5.0 × 1.7mm. At 225N a leg needs 12.5mm² across layers and 4.8mm² in plane (50 and 19.1mm² at a factor of 4).
   - **Threads:** M3 in 1–3mm sheet gets 2 to 6 turns, and only 3mm reaches 1·d. M4 gets 1.4 to 4.3. So an M3 screw base on a 2mm wall gets a clearance hole and a nut behind it, not a tap. On a 4mm 6061 wall it is tapped and warns `short-engagement` (4mm under 2·d).
   - **Lead-in:** a clip 24mm from a terminal on a 9mm cable warns; at 25mm it passes.
   - **Proposals:** a 437mm still span gets one clip near its middle, both halves under 250mm, and the proposal passes when pasted.
2. **Properties (Hypothesis),** committed per task, small and derandomised under `ci`, with a `fuzz` run before merge:
   - Glenair's D is at least the largest member's d, monotonic in N and in each d, and d for one cable.
   - Never short: a cable's cut is at least the path of any lane it can take in its bundles, and a clip only lengthens a path.
   - The radius: every member of a span turns at R ≥ k·d + d/2.
   - Proposals: every piece is within its limit, and every offered proposal passes when applied.
   - Mounts: the pocket's web lies inside the window for any wall at least its minimum.
   - Slack: none on a still span between supports. The cut is monotonic in slack and never below the sum of its terms.
3. **Real models:**
   - Both machines build clean with catalogue clips. No bare clip is left, or the docstring names each one and says why.
   - `cables_ok` passes with the new rules, and `turns` with the clips.
   - The router stays within the budget.
   - Both cut lists list the clips, ties and screws.
4. **Discovery:** `aicad help clips`, `aicad catalog clip` and `aicad catalog tie` cover it. Every refusal names its fix. A span's proposal can be pasted as printed.
5. **The after-probe:** one fresh Sonnet agent on the W2 baseline's brief (`docs/superpowers/practice/cable-probe-baseline-w2/BRIEF.md`, probe b's task word for word), unchanged, from the same starting project, with `examples/router` and the earlier probes off limits. It:
   - uses catalogue clips, and models no clip as a part of its own;
   - leaves no still span over its limit, or states `span=` with a reason;
   - shares clips where cables run together;
   - learns the slot positions from aicad, not from errors;
   - needs fewer calls than the baseline (`evals/probe_runs.py`), with no clip, slot or span stuck point (limit switches aside), and its build times are set beside the baseline's;
   - reports its tokens by kind and its API-equivalent cost, beside the baseline's (and probe b's $25).

## Decisions

- **A clip is a bought part that cuts its own mount, in one line.** Probe b wrote 34 parts, and asked for "`Clip` or `PClip` in `aicad.parts`, with face and run arguments". `wood.butt_hinge` already places bought parts and cuts their host. The bearing's pattern takes two places per clip (the host declares the hole, the assembly places the part), so it is the fallback. A port's `hardware=`, as W1's terminals are, would leave a clip undrawn, unswept and uncut.
- **A clip goes on a direct child, by face, point and run, with no host port.** Wood joints take parts the same way. A face port on every host would be one more line a face, for nothing a check needs.
- **The clip gives the cable its height.** H + D/2, or a bore's centre, are the clip's numbers. d/2 + 1mm stood in for not knowing them, and probe b learned it only by failing.
- **Straight across the clip, by construction.** Once aicad lays the path this rule can't fail, as W1's chain-layout rules can't. It only lengthens a cable.
- **The hole at the window's middle, `[fits] hole` on FDM, the web at the panel's maximum.** aicad already sizes printed holes this way (`hole.panel`). The middle leaves the most margin both ways in a window 0.3–0.9mm wide. The thickest web the anchor takes makes the strongest printed host.
- **Fit fails; strength advises.** That is the research's centre: makers publish windows and spans, not anchor forces. The adhesive area rule warns, because it is a proxy from another product.
- **The span table fails, capped at FAA's 610mm, with an override.** It is the only table keyed on diameter. Failing only at the cap would pass probe b's 450mm span. The override lets an agent with better data say so, never past the standard.
- **Still spans are taut; slack goes to the terminals and the moving spans.** 5% between two still clips sags over three times FAA's limit. FAA puts slack at the terminal and across motion.
- **k·d + D/2 on free spans; igus's own rule in chains.** It is the research's conservative reading, and it covers single cables and bundles in one formula. Applying it in chains too would take series 08 off the router for no gain: igus pairs its own chain and cable numbers.
- **Bundles by Glenair, on one axis, with a lane bound.** Glenair publishes the method. Laying lanes inside a bundle would be geometry with no source. The bound keeps the cut never short, and sweeping at D keeps `clear` honest.
- **The smallest member's span row.** The IET table rises with diameter, likely because a thicker cable is stiffer (the research's inference). A loose bundle is not one stiff cable.
- **Propose, don't place** (§8; the user's answer 1).
- **One check call.** W1's `cables_ok` gains the clip rules: a clip exists for its cables, and the span rules need their paths. A separate `clips_ok` could be forgotten.
- **Slot ports are for reading and placing, not routing.** The chain section already ends at the slot. A waypoint there would repeat W1 Decision 39's bug at the moving end.
- **Families neither machine uses stay, as data and fixtures, and split first.** Each is a table row and one mount branch, and agents building on extrusion and sheet need them. If the plan grows, they are the cheapest to defer.
- **A tie slot, not a snap clip.** The tie slot's sizes come from a maker's margin and aicad's allowance. No source gives a printed snap clip's shape.
- **Measure first.** The `Cut` route and the convention's knock-on could each reshape tasks 3 and 4. One scratch run decides both, as W1's and R2's first tasks do.
- **The after-probe's brief is unchanged.** It doesn't mention clips, so it tests whether `span` and its proposals lead an agent to them.

## Outcome

W2 was built from master `7f3c084c`, which didn't move during W2: 46 commits and one merge (`git log 7f3c084c..w2`), 108 files, +14,251/−487. The plan was written prototype-first. Its planner ran Tasks 1 to 9 on branch `w2-proto` (head `350b89b1`, left unmerged), so their code went into the plan whole. Those nine commits and a commit of check-cache tests (`6ca59e90`) were cherry-picked onto `w2`. Then:
- **Nine task reviews:** no Critical, 20 Important and 71 Minor (`.superpowers/sdd/task-N-review.md`). Tasks 1 and 9 were approved. Tasks 2 to 8 each needed fixes. The Importants shared causes:
  - row suggestions were hard-coded, and some named the failing row itself (T3, T6);
  - a sub-assembly's clip rules replayed stale from the check cache (T3 I2, T5 I1: a cut 10mm short on a cached rebuild);
  - a taut span's cut terms didn't add up (T4 I2);
  - a shared span got one overlapping proposal per cable (T8 I1).
- **Ten fix batches** (the plan in `.superpowers/sdd/w2-fix-batches.md`), each with a re-review unless noted:
  - **A, the catalogue and what failures suggest.** Each value was sourced or labelled, and one catalogue-driven helper chose the rows a failure suggests. Re-review: not ok. The helper offered screwed rows that failed the mount rule's own FAILs (23 cases in a sweep), because the predicates were copies. That went to D.
  - **B, placement, geometry and the cache.** A clip waits for its `at`'s part, a push mount is drawn clear of its host, a mount is keyed by its exact shapes, and a cable's rules name every cable they read. Re-review: not ok. A cable declared above a sub-assembly that shares one of its clips still replayed stale: a `hold` load, and a `no_interference` that passed cached where a fresh build failed by 4.48mm³. That went to B2.
  - **C, slack, the cut and the export.** Approved.
  - **B2, the cache's second pass.** `Cable.cache_mates` puts a cable's mates in its identity, so an outer cable makes the subtree's checks uncached. Approved, and the cache issue was closed. The router's and plotter's cached rebuilds stay fully keyed (127 hits, 176 misses and 0 uncached; 68, 147 and 0).
  - **D, one verdict.** Approved: 2.4M offers swept with none failing, and every rule run over 3,000 benches with no FAIL. It found that span proposals bypassed the verdict (RICHCO_N6 offered on a 3.5mm plate), and that the offers fuzz checked only the rule that made each offer (a mutant survived). Both went to E.
  - **E, spans and proposals.** Re-review: not ok. Offers were never read against their neighbours. Two cables 8 to 12mm apart, or a wall 10mm beside a cable, gave pasted clips that overlapped (526 to 2,632mm³) while `cables_ok` passed. That went to E2.
  - **F, the examples and docs.** Re-review: not ok. The back pocket's fir-tree advice was wrong for walls under about 19mm. That went to F2.
  - **E2, clips against their neighbours.** It added the clip rule `clear` and read each offer against the model and the build's other offers. Re-review: not ok. A blocked proposal dead-ended in 19 of 110 benches, and a class count read above the checking node replayed stale. Both went to E3, as did the router's clip, 0.6mm off Y's bed (moved to 3mm).
  - **F2** (docs) and **E3** (proposals' last gaps) were re-reviewed inside the final review.
- **The final whole-branch review** (`w2` at `6373754e`, `.superpowers/sdd/final-review.md`): no Critical, 1 Important, 11 Minor, "Ready after fixes". The Important: "never short" failed for a member's outer lane on a shared span turning more than about 2 rad, 5.14mm short on a U-turn. The fuzz property modelled the lane at the axis radius, so it could never fail. Five Minors were must-fix. Both were fixed in `6b1cf0b8` and `6cdba5cb` (`.superpowers/sdd/final-fix-report.md`). The other six are carry-overs.
- **The after-probe, a fuzz-profile run, the full suite and the budget** (below). The suite's one failure was fixed in `03b34109`.

The ledger is `.superpowers/sdd/progress.md` from "W2 EXECUTION START". The briefs, reports, re-reviews and reviewers' probes are in the worktree's `.superpowers/sdd/`. The plan's Measured and Decisions record the planning (`docs/superpowers/plans/2026-10-14-aicad-w2-cable-clips.md`).

**The user's four answers held:**
1. **Propose, don't place:** W2 built level 2. The after-probe placed its clips with no clip stuck point, so placing on request stays a carry-over.
2. **The inner-surface radius:** R = k·d + D/2 on free spans, igus's own rule in chains.
3. **The span limit:** the IET table's 250mm horizontal for d ≤ 9mm, capped at FAA's 610mm.
4. **A fresh baseline on master** (`cable-probe-baseline-w2/`, master `bab36a7b`). This was the user's choice over the recommendation to compare with probe b.

**What shipped** (§1-11), with the changes review made:
- **The catalogue (§1):** `ClipSpec` (kind `clip`) and `TieSpec` (kind `tie`) in `parts/clip_data.py`. There are 32 clip rows in the eight families (5 push, 4 adhesive base, 3 screw base, 4 self-adhesive clip, 6 P-clip and D-clip, 5 edge, 4 T-slot, `TIE_SLOT`) and two ties (`HT_T50R`, `HT_T18R`). Review (batch A):
  - every value is sourced or labelled, and an "unverified" or "assumed" note shows on its catalogue line;
  - the push button takes its published 10.2mm head (a controller decision over Decision 10);
  - a row of your own is refused at its `ClipSpec` line when its family's drawing needs a width or height, naming the field;
  - `aicad catalog tie` lists the ties alone.
- **`Clip(spec, on=, face=, at=, along=, tie=, fix=)` (§2-4):**
  - It is placed on a direct child's face and cuts its mount by the host's process (a `MountCut`). Task 1 measured that the `Cut` reaches the exported STEP and STL and the host's lints, so the `hole.clip` fallback was never built.
  - It holds the cable at its own axis, straight across its width, and is carried with its host.
  - Review (batch B): a clip at another part's port waits for that part; a missing in-plane coordinate is refused, not read as 0; an ambiguous slot name is refused; a push mount's stem is drawn at the hole's diameter, so a clip never overlaps its host. A fir tree's stem is the hole's diameter its whole depth, an accepted deviation: it is drawn without its fins' spread behind a thin panel.
- **Bundles and slots (§5, §6):**
  - Glenair's D, never thinner than its thickest members (fuzzing found the mean form not monotonic while planning).
  - A shared span is the intersection of the cables through both its clips (Decision 18), turned at the bundle's radius and swept and cleared at D/2. That includes a moving shared span (batch B).
  - Each member's cut carries its lane. After the final review that is (D − d)/2 at each end plus (D − d)/2 per radian the span turns (`clip_rules.span_lane`). It lengthened the router's spindle cut from 1620 to 1630mm and Z's from 1260 to 1280mm: their shared spans turn about 3.75 rad in S-bends. The bound is pessimistic for an S-bend, on the cut's plus-only side.
  - `DragChain.slot(cable, end)` is a port for reading and placing, never a waypoint. The stack line gives each slot's place.
- **W1's changes (§6):** a still span between supports is cut taut, and slack goes to the terminal and moving spans. Free spans bend at k·d + D/2. A clip's sense looks one clip ahead (Decision 14). Both machines were re-pinned.
- **`cables_ok`'s rules (§7):**
  - **Per clip, six:** `fits`, `tie`, `mount`, `adhesive`, `hold` and, new in batch E2, `clear`. **Per cable, two new:** `span` and `lead_in`.
  - **One verdict** (batch D): `clip_rules.mount_fault` and `adhesive_faults` are the only predicates. The rules, the rows a failure suggests and (batch E) the span proposals all read them.
  - **`clear`** fails a clip whose body meets any part but its host, another clip, or a cable it doesn't hold, and prints the least move that clears, along the run first, with a 1mm margin (E3). It found a real collision in the router: `x_cable_c1`, pasted from Task 8's proposal, ran 1105mm³ into Y's bed. The base gained a 40 × 12mm tab at its front edge and the clip sits 3.0mm clear (E2, then E3), with 49.5kg and `feet_ok` unchanged.
  - **The lint** reads a mount's roof as a bridge only up to 10mm (batch D). So a printed host thicker than a push mount's panel warns `potential-overhang` on its back pocket, 10.3 to 12.5mm across. The message names the span, the fixes and the `allow` that works (batch F). A fir tree takes a blind hole from walls of 18.5mm (`HT_157_04130`) or 19mm (`HT_156_00235`), read from the code (F2).
- **Proposals (§8):** level 2, as answered.
  - **The row** is chosen by the clip rules' verdict at the printed, rounded point, so a pasted clip passes every rule (batch E).
  - **A span two cables share gets one clip** sized for the bundle, named in every member's `via`. Decision 26 was amended: cables at a bundle's height that share no clip still get none, and the line says to share one by hand.
  - **Each offer is read against the model and against the build's other offers** (E2). Each place's spans are read before it is taken, and every "No clip offered" names a fix (E3). E3's sweep of 110 side-by-side, wall and nested benches had no dead end and no failure in 303 subset pastes.
  - **A proposal names the rule warnings its row will carry.** It doesn't name the lint warnings (a carry-over).
- **The cut list (§9):**
  - `taut mm`, `clips mm` and `lanes mm` columns, appended after W1's so no column moves, with a `CUT_SUM` line giving the sum the cells make (batch C);
  - each cable's clip marks in the same walk as its clamp marks, lanes counted;
  - a to-buy block of clips, ties, screws, nuts, T-nuts and inserts, each by its kind (a T-nut was labelled a screw before batch C).
  - **A screw gets a named stock length only where nothing stops its tip.** Elsewhere it is "length to suit", since no maker publishes a base's thickness at its fixing hole. All eight of the router's screws read "M3, length to suit (HT_MB4A's base + 3 to 6mm)".
- **The showcases (§11):**
  - **`examples/router`** has nine catalogue clips: eight `HT_MB4A` screwed into tapped M3 and one adhesive `HT_MB3A` for Y's run. The chain cables share three of them as a 16mm bundle at R53, and Y's cable joins them at the foot. X's front run took `span`'s proposal (`x_cable_c1`). The router passes 318 checks with one allowed warning (`chain-separator`). Its cuts are 1630, 1280, 1040 and 430mm, and it buys 1.73, 1.33 and 1.57m (`tests/test_router.py`, which reads them from the export against the docstring).
  - **`examples/plotter`** has two printed `TIE_SLOT`s with `HT_T18R` ties and passes 221 checks.
  - Neither machine has a push mount (Decision 31). The push mount with its pocket, and the edge, T-slot, P-clip and self-adhesive clips, are fixtures.
  - Every clip's placement comment gives a measured window (batch F: about 30 router variants). Most placements turned out to be free choices within it.
- **Help:**
  - `aicad help clips` and `aicad://reference/clips` cover choosing a row (sheet and wood too), the mount by process, every check and every "No clip offered" reason with its fix, and a stand-off recipe. Its worked run builds in a test, and its two proposals (for one cable, and for a span two cables share) are compared word for word with what `span` prints.
  - `aicad help cables` points to it.
  - `docs/guide/cables.md` covers clips, and the `building-mechanisms` skill's `cables` item says to hold every cable with catalogue clips.

**Testing practice:**
- **Fuzz:** 11 `test_fuzz_w2_*` files under `ci` and `fuzz`. On the final code (`6cdba5cb`) all 11 under the `fuzz` profile passed: 65 tests in 786s (`.superpowers/sdd/w2-fuzz.log`).
  - They found bugs before merge: the bundle factor's non-monotonic mean and a pocket as deep as the plate (both while planning: plan, Measured 5); a tie offer the row no longer mounts with (E2-3, under `fuzz`); and offers checked only by the rule that made them (a mutant killed in E).
  - The lane property was rewritten after the final review (above).
- **The check cache:** nested-assembly rigs compare cached and fresh builds after spec, membership, `span=` and `down=` edits, and for chain mates, junction mates, a `TIE_SLOT` host, clear's neighbours and class counts. The final review's own slot attack found no stale replay.
- **OCCT:** no new issue. W2 found no OpenCascade misbehaviour, so the next free ID is still OCCT-053.
- **The full suite** on `w2` 50a1d6c5: 12,289 passed, 6 skipped, 1 failed, in 37m33s (`.superpowers/sdd/w2-suite.log`, in the main checkout). The failure was `tests/test_errors.py::test_no_stray_builtin_exceptions_in_the_library`, a stray-builtin-raise lint on `clip_rules`' module `__getattr__`. It was fixed in 03b34109 by marking the raise `# builtin-ok`. Its tests were re-run: 106 passed (the ledger).

**The budget** (§10, restated in the plan's Decision 30). The spec put it at 15s over W1's 85.5s median. While planning, master's `reach` speed-up took the router's cold build from about 89s to about 46s, so the plan restated it as at most 15s over master's cold build, back to back. Measured at the close, twice each (`.superpowers/sdd/w2-budget.txt`, one-minute load 3.4 to 4.2):
- master: 43.3s and 43.3s;
- `w2`: 56.6s and 56.8s.

That is **+13.4s, within the 15s.** The final review measured +11.5s (45.9 against 57.4s at `6373754e`), and the prototype +12.9s.
- **Where it goes:** the root's `turns` (`check.Swept`) re-solves the cables at more spans: 16.7s against 27.2s in the final review's timing, with the clip rules (`check.ClipRule`) adding 0.6s.
- **The next lever** is per-run caching of `clips_on` (178,606 calls, 5.0s under the profiler) and `clip_lift` (45,496 calls, 1.4s).
- The docs' "about 45s cold" now reads "about a minute" (batch F).

**The after-probe** (`docs/superpowers/practice/cable-probe-after-w2/`, its `COMPARISON.md`). One fresh Sonnet agent ran the baseline's brief, probe b's task word for word, unchanged, from the same starting project (`examples/router` at `bc1ceddf^1`, no cables, 156 checks). It ran on `w2` at `6373754e`, before the final review's fixes. The baseline ran on master `bab36a7b` (`cable-probe-baseline-w2/`). From `evals/probe_runs.py`:

| | baseline (master) | after (W2) |
|---|---|---|
| tool calls | 92 | 74 (−20%) |
| wall time | 41m 21s | 41m 10s |
| builds, tests, renders, exports | 11 calls, 3m 22s (8% of wall) | 11 calls, 36.5s (1%) |
| final checks passing | 246 | 367 |
| clips | about 35 bare `Datum.frame` ports on six parts | 5 catalogue `Clip("HT_MB4A")`, screwed, none of its own |
| to buy | no clips | 5 HT_MB4A, 5 HT_T50R |
| stuck points | 15 | 12 |
| cost, API-equivalent (Sonnet-class list prices) | $7.73 | $7.80 |

- **What it did:** the after-probe wired twelve cables against the baseline's seven (stock leads, extensions and limit-switch leads) and added a tower for the chain's moving end. `span` passed on every cable with no `span=` stated, and a back-face clip carried the chain cables as a bundle.
- **Why its builds took less time:** it iterated with `aicad build --only cables_ok` (3 to 4s) on the per-check cache.
- **Cost:** both costs are floors (the analyser undercounts output tokens). Probe b, against which W1 was measured, cost about $25 in 97 calls (plan, Measured 10).
- **Against §13.5:**
  - catalogue clips, none of its own: met;
  - no span over its limit: met;
  - clips shared: met;
  - slots learned from aicad: not exercised, since it never placed a clip at a chain's slot;
  - fewer calls: met;
  - no clip, slot or span stuck point: mostly met. Stuck point 1 (a cable from a beam's top to its back face: no face at the corner, so no proposal; it built a hanger) is next door, and the baseline had it too (its stuck point 8);
  - tokens and cost reported: met.

**§13 success criteria:**
1. **Units:** met, each pinned (plan, "Success criteria → their tests or evidence"). A vertical span through `cables_ok` was pinned by the table alone until the final fixes (`test_a_vertical_still_span_fails_over_400mm`).
2. **Properties:** met after the final review's lane fix. Before it, "never short" failed for a lane on a turning shared span (above). Every property passed the fuzz profile.
3. **Real models:** met.
   - Both machines build clean on catalogue clips, with no bare clip left (318 and 221 checks).
   - `cables_ok` and `turns` pass.
   - The budget: +13.4s against 15s.
   - Both cut lists list the clips, ties and screws.
4. **Discovery:** met.
   - `aicad help clips`, `aicad catalog clip` and `tie` cover W2.
   - Every refusal names its fix (`tests/test_w2_discovery.py`, `test_fuzz_w2_discovery.py`), and every "No clip offered" names one (E3).
   - Proposals paste as printed, by their text.
5. **The after-probe:** mostly met (above): 74 calls against 92, no clip or span stuck point, and the slot criterion not exercised.

**Carry-overs:**
- **Next milestones**, in the user's order: R2, router stiffness (the tip's stiffness, joints and plates, CNC lints and service reach); then F1, the fab pack (BOM, STEP and STL, hole tables, cut list, build order), the router's finish line, which reads W2's to-buy block.
- **For F1:**
  - **A clip base's thickness at its fixing hole** (`ClipSpec(base=)`), so a screw gets a stock length. Today every blind or slot-stopped screw is "length to suit": all eight of the router's (batch C).
  - **Reach for a clip's screws.** The mount is a `Cut`, so `screw_fits` and `reach` don't see it (§12, Decision 1).
  - `HT_SCREW` cites three TDS under one URL; split it per sheet when F1 touches the BOM.
  - No end-to-end build of a T-nut mount (batch C's re-review).
- **Cables and proposals:**
  - **A moving shared span's worst-pose turn.** The lane term reads the span as built, so if it turns more at its worst pose the bound can fall short by δ × the extra turn. Slack covers a moving span today, and neither machine has one. Bounding it means recording the sampler's largest turn (final fix report).
  - **Proposals don't name the lint warnings** a pasted mount raises (`potential-overhang`, `thin-wall`). Today this is low-impact: a printed host is offered a `TIE_SLOT` or a base, never a push mount (final review 9).
  - **Build-time refusals** (`mount_solid`) suggest rows without the host's temperature, load or hang (final review 10).
  - A proposal is read as built, not against a moving part's sweep. `turns` catches a pasted clip in a carriage's travel, and the help says so (E3).
  - Two `cables_ok` at different levels each make their own plan, and a sub's can't see the root's parts (E2).
  - A place's spans are read from the previous offer with no backtracking (E3).
  - "Declare a clip by hand where one clears it" may have no such place (E3).
  - Cables already at a bundle's height with no shared clip get no proposal (Decision 26, as amended).
  - Placing on request (`Cable(..., clips=)`, the user's answer 1).
- **Routing, from the probes:**
  - over an edge, and edge-aware proposals: the after-probe's stuck point 1 and the baseline's 8. The help's stand-off recipe came after the run;
  - routing search and an obstacle-aware span (§12; the baseline's stuck point 7);
  - a message naming the plane when a span's stops aren't coplanar (the after-probe's 2);
  - junction semantics and direction (the after-probe's 3; a follow-up chip exists).
- **Machine parts, from the probes:**
  - limit switches and a check that each trips at its stroke end;
  - lead-length options on `Nema(model=...)`, since a 300mm stock lead forces a junction;
  - terminals (XT60), pins without `replace`, and a wire-gauge check against the terminal;
  - a spindle speed controller, board connector ports, and a 3-core 1.5mm² chain cable;
  - `reach(without=)` defaulting cables out;
  - a service pose for `reach` (the second time it has come up).
- **Discovery:**
  - `aicad build --brief`: the after-probe wrote a `--json` parser instead. Name `--brief` in the probe brief template and in failures' first lines.
  - `aicad help --find` lists `examples/router` lines (the baseline's stuck point 15).
- **Docs:** the `when-to-build` timings (`src/aicad/skills/designing-an-object/resources/when-to-build.md`: the router at 250 checks, "about 45s") need a fresh row at W2's 318 checks and about 57s.
- **Perf, later** (the user's "perf later"): per-run caching of `clips_on` and `clip_lift` (about 5s under the profiler), and the import in the hot `_undrawn` (1.5M calls, 0.4s).
- **Code shape** (final review 7, 8 and 11):
  - three builders of a clip's `Case` that must keep agreeing (`kernel.clips.case_of`, `clip_checks._offer_case`, `span_checks._case`), to fold into one;
  - private helpers imported across modules (`_clip_of`, `_still`) to move into `cable_common`, and its `_pipes` against `clip_clear.pipes`;
  - `slot_places` reads `model_cables` where the layout reads `chain_cables`;
  - `CLIP_RULES` names a tuple and a dict;
  - `_mount` is about 65 lines of family branches;
  - `Clip.axis` is unused in `src`;
  - two white-box pins (the slot ambiguity, the turns radius);
  - a row's `seat` is inferred from its fields.
- **Disclosed limits:**
  - a fir tree in a through-panel is drawn without its fins' spread (batch B);
  - a cable declared above a checking node makes its rules uncached, not keyed (B, B2);
  - a host between 18.5 and 19mm still gets the pocket for `HT_156_00235` (F2);
  - a screw into wood is read as a metal tapped hole (F2);
  - an own push row's footprint is labelled with the user's source, where it is aicad's reading (A's re-review m7);
  - and §12's list: anchor grip, drawn ties, the pass-through grommet, torsion, chafe and EMC, lacing pitch, the 3·d service loop, the paywalled rules.
- **Every remaining minor** is in the final review's triage tables (`.superpowers/sdd/final-review.md`) and the batch reports' Concerns (`.superpowers/sdd/fix-*-report.md`).
