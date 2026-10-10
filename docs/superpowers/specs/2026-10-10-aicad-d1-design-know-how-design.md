# D1: Design know-how for printed mechanisms

**Status:** done (2026-10-10, branch d1). Approved 2026-10-10. Claude chose this milestone under the user's standing instruction: "own the product more… follow obvious things like this". The decisions below rest on:
- **the probes:**
  - `docs/superpowers/practice/d1-probe/project/REPORT.md`, a microscope focus stage;
  - the after-probes of M6a (enclosure), L1 (handheld case) and G2a (worm slide), in `docs/superpowers/practice/*-after/`;
- **the research notes** in `docs/superpowers/research/research_notes/Design know-how for printed mechanisms/`:
  - `bought_in_parts.md`, manufacturer tables;
  - `assembly_rules.md`, nut traps, access, guides, mounts.

**Roadmap:** a new slice, D1, after G2a. It turns the probes' remaining stuck points into catalog data, helpers and checks: bought-in parts, nut traps, tool reach, slides and lead screws, and clearer addressing. Gears continue with G2b.

## Why

Across the last four probes, the geometry tools held up. The cost moved to what an experienced designer simply knows:
- **Bought-in parts recalled from memory.** Every probe modelled its motor, couplers, rods, linear bearings, lead-screw nuts, 608 shoulders or bushings by hand, from memory. The D1 probe ran `aicad catalog LM8UU`, `tr8`, `lead`, `rod`, `flange` and `coupler` and got nothing back.
  - Memory was wrong at least once. The NEMA 17 flat is 15mm long on both primary drawings, not the 20mm "everyone knows".
  - Each probe also spent tool calls modelling these parts' bodies so they could check interference.
- **Nut traps by hand.** Three probes drew hex pockets and drop-in slots themselves, choosing the play and depth, and `screw_fits` can't check a screw into a nut.
- **Tool reach by hand.** Two probes needed every screw reachable. They built their own driver cylinders and ran `no_interference` against every part. One found a motor screw blocked only once a carriage moved.
- **Slides and lead screws by hand.** The D1 probe proved its 60mm stroke with `-o travel=` builds at each end and a hand-made swept box. G2a's `Train` covers gears and racks, but not a carriage on rods or a lead screw.
- **Addressing rules learned by trial.** The D1 probe spent about 8 rebuilds learning them: `through(datum)` refused, faces split by a later union, `xyz` on a pattern of faces, `at_each` with a z, and `screw_fits` taking one hole per hole. Each message named its fix, but the rules are scattered.
- **Smaller misleading messages:**
  - A horizontal insert hole silently became a teardrop and failed its wall check, and the message suggested moving the hole rather than `teardrop=False`.
  - The NEMA card's round pilot fights the FDM teardrop (G2a after-probe).
  - `card-available` fires on every file that names "NEMA 17".

The research gives sourced numbers for most of this:
- **Motors and linear motion:**
  - NEMA 14, 17 and 23 drawings (Moons, Leison);
  - LM8UU, LM10UU and LM12UU, SC8UU and SK8 (MYT/Misumi);
  - MGN9 and MGN12 (HIWIN).
- **Bearings, nuts and keys:**
  - 608 and miniature bearings with their shoulders (NSK, NTN);
  - ISO 4032 nuts and BOSL2's and NopSCADlib's trap depths;
  - DIN 911 hex keys;
  - Wiha PH1.
- **Vendor-typical only:** T8 nuts, couplers, KFL08 and KP08, which are labelled as such.
- **Thin:** screwdriver handles and tool-swing rules. The access check stays conservative and says so.

## Principles

- **Bought-in parts are parts.** A catalog item can be placed as a modelled body with ports, so the agent mates it, checks interference and measures against it. The body follows NopSCADlib's vitamins.
- **Sourced or labelled.** Every dimension cites its drawing or standard. Vendor-only values say "typical" and are never presented as standard.
- **One more motion kind, not a new system.** Slides and lead screws join `Train` and `turns` (G2a), so carriages are proved over their stroke the same way gears are.
- **Messages name the real fix,** and the addressing rules live on one help page.

## 1. Bought-in parts: `aicad.parts`

`aicad.parts` is a module of modelled bought-in parts. Each is a `Part` with:
- `process = "none"` and a material, so mass is real;
- a simple but dimensionally correct body;
- ports that name its mating faces and axes;
- a `source` per dimension.

The parts:
- **Motors:** `Nema(17, length=40)` (14, 17, 23).
  - Body length: one of the drawing families, 20/34/40/48/60 for NEMA 17.
  - Flange, pilot boss, shaft 5 x 24 with a D-flat 15mm long and 4.5mm across, M3 tapped holes 4.5 deep, and the connector side.
  - Ports: `face` (the flange), `shaft` (its axis at the boss, n along the shaft), `shaft_tip`.
  - The `nema_motor` card reads the same data, so the two never disagree.
- **Couplers:** `Coupler(5, 8, kind="helical")`, typical D19 x L25, with its set screws as ports for reach checks.
- **Lead screws:**
  - `LeadScrew("Tr8x2", length)` is a plain rod with a cosmetic thread: designation, lead and length, with `thread.trapezoidal`'s data.
  - `FlangeNut("T8")` is typical: a Ø22 flange, 15mm long, four Ø3.5 holes on a 16mm circle. It exposes a `flange` port and a hole pattern for `Holes(at=…)`.
- **Linear motion:**
  - `Rod(8, length)`.
  - `LinearBearing("LM8UU")`, plus LM10UU, LM12UU and LM8LUU, with groove positions.
  - `ShaftSupport("SK8")`, `BearingBlock("SC8UU")`.
  - `Rail("MGN12", length)` and `Carriage("MGN12C")` with their hole patterns.
- **Rotary:**
  - `BallBearing("608")`, plus 623, 624, 625, 626, 688 and the F-flanged versions, carrying the shoulder diameters (shaft min and housing max) for spacer checks.
  - `PillowBlock("KFL08" | "KP08")`, typical, giving the vendors' range.
- **Catalog discovery:**
  - Each part is a catalog item, so `aicad catalog lm8uu`, `t8`, `lead screw`, `rod`, `coupler`, `608` and `mgn12` find it.
  - The catalog's "your own:" lines cover every kind: Bearing, Rod, LinearBearing and so on.
- **Materials:** the built-in table gains `brass` and `steel` (already present), and `fr4` for boards.

## 2. Holes for bought-in parts and nuts

- **`hole.nut_trap(screw, depth=None, slot=None, roof="bridge")`:**
  - **The pocket** is the ISO 4032 nut's across-flats plus `[fits] nut` (new key; 0.3mm total on FDM, from BOSL2 and NopSCADlib practice and the research's 0.3–0.4mm). It is a hex; across a horizontal FDM axis one flat faces the print direction (a short bridge, not a point), and a slotted trap's flats face its slot.
  - **Depth** defaults to the nut's thickness plus 0.5mm.
  - **`slot=`** gives a drop-in slot from a side direction, for a captive nut.
  - **Roof.** When the pocket's axis is vertical and it opens away from the bed, `roof="bridge"` adds the one-layer sacrificial bridge over the screw hole (NopSCADlib's `supported`). `roof=None` leaves it open.
  - **The screw's clearance bore** continues from the pocket.
- **`hole.bore(LinearBearing | BallBearing, fit=)`** takes linear bearings. Press fit is the G2a/M6a FDM bore table. A `shoulder=` option leaves a retaining lip at one end.
- **`screw_fits(..., into=<a nut trap>)`** works:
  - engagement is through the nut;
  - the screw must reach past the nut by at least one pitch and not hit the pocket's floor.

## 3. Tool reach: `reach(holes, tool=None, room=None)`

- **The tool.** `reach(holes, tool=None, room=None)` is a check declaration in an assembly's `checks()`. For each hole's screw, it sweeps a tool envelope along the screw's axis, outward from the head, and checks it against every other part of the assembly. The default tool:
  - **Socket heads:** the screw's hex key (DIN 911: M3 → 2.5mm key, short arm 18mm), as a Ø(key across-corners + 1mm) shaft for `room` (default: the key's long arm, l1), plus a Ø20mm hand zone beyond.
  - **Flat and pan heads:** a PH1 or PH2 screwdriver by size (Wiha PicoFinish: shaft Ø + handle Ø).
  - **Thumb screws:** a Ø(knob + 20mm) finger zone.
- **Ball-end keys.** `tool=ball_key(angle=25*deg)` allows a cone instead of a straight shaft.
- **Failure.** A failure names the screw, the part in the way, where (Task 6 of L1 style: point and faces), and the fix: a longer key, a ball-end key, or an access hole of a given diameter through the named part.
- **Carriage motion.** `reach(..., at=train_or_slide_position)` checks reach at a given carriage position, so "lower the carriage first" becomes a check.
- **Sourcing.** Hex-key dimensions are sourced (DIN 911, Böllhoff). Screwdriver handles and the hand zone are typical, and the help says the check is conservative.

## 4. Slides and lead screws in `Train`

- **`mech.Slide(part, along, range)`** is a prismatic member, for a carriage on rods or rails. It can be a Train's input or driven by a lead screw.
- **`mech.LeadScrewPair(screw, nut)`** is a link: travel = lead × turns. `Train([(lead_pair, screw, nut)], carried=[(carriage, nut)])` places and drives the carriage.
- **`mech.turns(self, slide_or_train, over=stroke)`** sweeps the stroke with carried parts (G2a's sweep, a straight-line motion), with both ends sampled. A collision anywhere along the stroke fails, naming the position.
- **`Rack.for_stroke(spec, stroke, pinion, margin=)`** (G2a carry-over) gives the rack length that keeps the pinion engaged over the stroke.
- **Load-path note (info).** A `FlangeNut` whose flange is screwed with the carriage hanging from the screws in tension raises an info naming the flip ("put the flange under the carriage so the load bears on it"). The D1 probe reasoned this out by hand.

## 5. Messages and the addressing page

- **`aicad help addressing`** is one page of how faces, patterns, points and frames are named and when each is refused. It covers:
  - split faces and what takes pieces;
  - `xyz` on a single face versus on patterns;
  - `at_each` with `Pose`;
  - `through(datum)`;
  - port and feature namespaces;
  - `screw_fits` pairing.

  Each rule comes with a built snippet. Refusal messages that touch these rules end with "(aicad help addressing)".
- **`Holes.through(<a datum frame>)`** is accepted for a plane datum. The hole is drilled from the frame's plane into the body.
- **A teardropped hole that fails a wall check names `teardrop=False`** when the round hole would pass.
- **The NEMA card accepts a teardropped pilot on FDM.** It measures the pilot's round part and checks that the teardrop's point lies outside the boss, and says so in the rule's text.
- **`card-available`** fires only when a card's keyword appears outside a class whose `process` is `"none"`, so bought-in parts' docstrings don't trigger it.
- **`--no-skills` also drops the cards block** (L1 carry-over). A separate `--no-cards` is not needed.
- **`aicad help api`** lists the exported names by area. `aicad help materials` lists the materials and their densities.

## 6. Skills

The housing-electronics, designing-for-fdm and fitting-parts skills, plus a new **building-mechanisms** skill, gain recipes, each built in a test:
- **Guide rods:** one rod fixed and one floating, LM8UU retention by shoulder or clip, and rod clamping.
- **Lead screws:** fix one end only; a floating nut or an Oldham coupler; the motor above or below.
- **Motor mounts.**
- **A board above a part that fills the footprint:** hang it from the lid.
- **A shaft's axial stack** as a `Stack` with 608 shoulders.
- **Nut traps and their print orientation.**
- **Designing for tool reach.**

## 7. Error codes

- `bad-part`, new: a bought-in part with an unknown size or variant, listing the sizes that exist.
- `tool-blocked`, new: a `reach` failure.
- Existing codes for the rest.

## 8. Out of scope

- G2b: bevel gears and GT2 pulleys and belts.
- 2020/2040 extrusion profiles: these need their own kit.
- Sliding-door and latch kits.
- Physics simulation (deferred by the user).
- A full `Slide` joint type in the core: `Slide` lives in the mech kit's `Train`.
- Board hole patterns (boards are given by the user).

## 9. Success criteria

1. **Unit tests pin the sourced numbers:**
   - NEMA 17: 42.3, 31, Ø22 x 2, a 5 x 24 shaft with a 15 x 4.5 flat, M3 4.5 deep;
   - LM8UU: 8 x 15 x 24, groove pitch 17.5;
   - the 608 shoulder minimum of 10.0;
   - DIN 911 2.5mm key: 56/18;
   - the M3 nut trap pocket: 5.5 + 0.3.
2. **Real models:**
   - A nut-trap screw passes and fails `screw_fits`.
   - `reach` fails on the D1 probe's blocked motor screw at the carriage's lowered position and passes when it's raised.
   - A lead-screw slide passes `turns` over its stroke and fails when its stroke is too long.
   - An LM8UU press pocket with a shoulder builds and holds its wall check.
3. **Discovery:**
   - `aicad catalog lm8uu` finds the part;
   - `help addressing`, `help api` and `help materials` exist;
   - the teardrop message names `teardrop=False`.
4. **The after-probe:** a fresh agent on the D1 brief:
   - recalls no bought-in dimension from memory where the catalog has it;
   - uses `hole.nut_trap`, `reach` and a `Slide` or `LeadScrewPair` stroke check;
   - needs noticeably fewer than 90 tool calls;
   - hits fewer than 14 stuck points.

## Decisions

- **Model bought-in parts as Parts, not only data.** All four probes modelled their bodies by hand to check interference. NopSCADlib's vitamins show the pattern works.
- **Typical values are labelled, never refused.** Couplers, T8 nuts and pillow blocks have no standard, so an agent gets a number labelled "typical, check your part" rather than nothing.
- **Tool reach is conservative by default.** The research has DIN 911 keys but thin data on screwdrivers and hand room. A false "blocked" costs a redesign, while a false "reachable" costs a stripped build. The help says so.
- **Slides join `Train`.** G2a already has sweeps, carried parts and inclusive strokes, and a second motion system would split the vocabulary.

## Outcome

D1 was built in 9 planned tasks, each reviewed, followed by an after-probe, a final whole-branch review and one final fix round. It starts from `df30801`. The ledger is `.superpowers/sdd/progress.md`.

**Changes made during the build and review**

*Bought-in parts and catalog*
- **`aicad.parts`.** The catalog finds bought-in parts by name, kind and alias, as whole words. A one-letter query word must match a whole word, so "d shaft" is not ROD8.
- **Masses.** `stepper_motor` and `rolling_bearing` are effective densities, fitted so a NEMA 17-40 weighs 280g. `help materials` says so.
- **Set screws.** `SetScrew` and `SET_KEY_FOR` give ISO 4026 key sizes (M3 1.5mm). A coupler's set screws are checked with that key.

*Kernel*
- **OCCT-046.** `UnifySameDomain` edits a union in place when its merge fails, so `ops.fuse` now merges on a `BRepBuilderAPI_Copy`, at under 1% cost.

*The NEMA card*
- **Teardropped pilots.** The card accepts a teardropped pilot, measured by its round part.
- **Containment.** It samples the boss's circle in 36 directions, so a turned D-hole fails.

*Holes*
- **Nut traps.**
  - `screw_fits` into a nut trap counts the head's seat depth, sharing the alignment and grip helpers with the main path.
  - The one-layer bridge is FDM only. It and a sideways slot's ceiling count as short bridges in the lint.
  - Across a horizontal FDM axis one flat of the hex faces the print direction. §2's "flats-up when its axis is vertical" was a wording slip, now corrected.
- **Bearing lips.** `hole.bore(..., shoulder=True)` sizes the lip for the open bearing. Only the 688ZZ variants get the shielded value automatically.
- **Datum drilling.** `Holes.through(<datum>)` starts at the first material below the datum, so a seat or pocket drilled from a datum above the body is not lost in air.

*Reach*
- **Modules.** `reach` lives in `aicad.access` and `aicad.kernel.access`, because a submodule named `reach` shadowed the function.
- **Moved parts.** A part moved by `at=` is box-tested and cut in its own frame.
- **Grandchild ports are refused.** A port owned by a grandchild is refused, as holes are.
- **What a failure suggests.** A blocked key's failure lists the grips that clear it.
- **Parts left behind.** When the blocker stayed still beside a moving part, the failure says to list it in `carried=`.

*Slides and lead screws*
- **Collisions.** A lead-screw stroke is checked against the train's own gears and pulleys.
- **First contact.** A failing stroke names the first contact, bisected to 0.1mm.
- **Slide ranges.** A `Slide` driven by a lead screw keeps to its range and moves along its own direction.

*Plan overrides*
- **Duplications.** Two duplications the plan mandated (the nut-fit pair loop and the `turns` children check) were overridden.

**Criteria**
1. **Sourced numbers.** Pinned by `tests/parts` (NEMA 17, LM8UU, the 608 shoulder, DIN 911) and `tests/holes/test_nut_trap.py` (the M3 pocket, 5.5 + 0.3).
2. **Real models.**
   - Nut-trap `screw_fits` passes and fails: `tests/holes/test_nut_trap.py`.
   - `reach` on the probe's motor screws: `tests/reach/test_probe.py`. The criterion is reversed, by Decision 22 in the plan: the probe found the screws blocked with the carriage **raised**, so the test passes lowered and fails raised.
   - A lead-screw stroke passes, and fails when too long, at the first contact (76mm): `tests/mech/test_lead_screw.py`.
   - An LM8UU shouldered pocket: `tests/holes/test_bearing_bore.py`.
3. **Discovery.** Covered by `tests/test_d1_discovery.py`, `tests/addressing` and `tests/holes/test_teardrop_fix.py`.
4. **After-probe.** The report is `docs/superpowers/practice/d1-probe-after/project/REPORT.md`, on the same brief:

   | | after | first probe |
   |---|---|---|
   | build | ok, 32 checks | ok, 153 checks (mostly hand-made) |
   | tool calls | about 60 | about 90 |
   | stuck points | 8 | 14 |
   | bought-in sizes from memory | none (all from `aicad.parts`) | LM8UU, T8 nut, coupler, rods, motor length |

   - It used `hole.nut_trap`, `hole.bore(LM8UU, shoulder=True)`, `reach` and a `Slide` stroke through `mech.turns`. The stroke caught a real fault: the tube hit the motor plate at +49mm.
   - The first probe's top six stuck points did not recur: missing catalog parts, no nut traps, no reach, no slide, no lead-screw kit, load path. Nor did the addressing rebuilds.
   - The probe reported a 17.2s cold build. Re-run alone it takes 2.4s; the probe ran alongside the final review.

**Carry-overs**
- **Reach.** Its search for a grip that clears is coarse: short arm, long arm, and the hand past each part, up to 150mm.
- **Lint and holes.**
  - A pilot boss on an upright wall needs about 5.9mm, but the round-top lint allows 5mm. The lint should name the conflict and its alternatives.
  - A horizontal FDM nut trap from M5 up warns with a fix it can't take: the bore past the pocket is never a teardrop, and the roof is judged across flats.
- **Modelling.**
  - `Chamfer` takes one face only, and a chamfer before `Shell` gives a misleading `no-effect`.
  - No thumb-screw part. `screw_fits` refuses two holes on one part, and has no through-bolt plus loose-nut form.
  - `ambiguous-joint` doesn't say which turn gives which orientation.
  - `measure` after a failed build measures nothing.
- **Slides.**
  - A `Slide` driven by a lead screw is not checked against the screw's axis.
  - A moving part against a turning gear is checked at the samples, plus a first-contact bisection; a sound bound would use the gear's tip cylinder.
  - Stroke bisection is unbounded for pairs running close together.
- **Data and presentation.**
  - `ball_bearing("608ZZ")` is the open spec.
  - A set screw's `.name` is "M3".
  - Catalog lines are long.
  - KP08's 29mm is stored as a height.
  - `card-available` misses an inherited `process = "none"`.
  - The NEMA pilot check is exact only for convex holes.
  - A nut-fit failure quotes the worst pair, not the limiting one.
  - Jointing a motor by its screws pattern warns `load-unstated`.
- The rest are in `.superpowers/sdd/d1-final-review.md` (Minors triage).

