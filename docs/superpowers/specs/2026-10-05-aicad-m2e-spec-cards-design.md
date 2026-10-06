# M2e: spec cards and `follows()` — design

Status: **done** (2026-10-06, branch `m2e`), with criterion 4 reduced to a pilot at the user's request (see "Outcome" at the end). Approved 2026-10-05. This replaces the full brainstorm with the discussion the user and Claude had on 2026-10-05 after 1e's findings. The user proposed the cards ("those compact computer cards from before the internet … a bunch of tables for different specs") and the declaration ("some imperative way of saying this feature should follow this spec, so the aicad software can ensure it does based on the cards"). The decisions below are Claude's. The user approved them, with the three questions settled as "Settled with the user" records (2026-10-05).

## Why

1e's findings (`evals/findings/2026-10-05/FINDINGS.md`) cover 60 scored sessions on six fresh tasks:

- **Half the must-haves were never met.** Of the 50 must-haves, 25 were met in no session.
- **The misses were missing object knowledge.** Sessions lacked a standard's numbers, the conventions every bought one follows, and the load case. Geometry was rarely the problem.
- **Reviewing harder did not help.** None of the process arms (a review step, mutation-tested checks, a separate reviewer) moved must-haves.
- **Web access barely helped.** The web arm reached 36/100 must-haves against the baseline's 35/100. It found single numbers, such as the 2.375in switch-plate screw centres and the Arca widths, but the must-haves still failed on the details around them:
  - a counterbore where an oval head needs a countersink;
  - a 4.01mm hole where #6-32 needs about 3.7mm;
  - a dovetail upside down, because no source said which face is wide;
  - a VESA pad sized to the monitor's 117mm flat area, not the bracket's 115mm limit.

  Key standards were also paywalled, wrongly summarised or blocked.

Two kinds of knowledge were missing, and cards carry both:

- **Values with sources:** numbers an agent cannot reliably recall or find, such as the VESA pad limit, the ISO 1222 protrusion and battery contact panel thicknesses.
- **Conventions:** structure every bought example has, which an agent does not think to search for. Examples are Arca safety stops, battery reversal ribs, a switch plate's skirt and a pinned handle.

A card on its own is still a table the agent must copy correctly. A declaration that a feature follows a card lets aicad check the copy on every build, and tell the agent the conventions the card implies.

## Principles

These follow M2d's principles.

- **aicad checks what it can measure; the agent owns judgement.** A card's rules are measurable on the model. Its conventions are Check items the agent answers, as a skill's are.
- **Every value carries its source.** A value without a source is not in a card. A value that is a typical maker practice, not a standard's figure, says so.
- **Facts, not text.** A card records dimensions and rules, with citations. It never reproduces a standard's text. A paywalled standard's values come from makers' published drawings and public documents, which the card cites.
- **The core stays general.** `follows()`, roles, rules and conventions are general machinery. Each standard is data plus small rule functions in `aicad.cards`, like the catalog and the wood kit.
- **Nothing is designed in advance that a test could decide.** Which cards to write, and in what order, is ranked by 1e's findings. M2e's eval measures whether the cards worked.

## 1. A card

A card is one standard or convention family, as a Python module in `src/aicad/cards/`. Cards are pure Python: no OCP or kernel import, the same rule the catalog follows. A module exposes one or more **specs**, frozen values built by a function that takes the standard's size or type:

```python
from aicad.cards import vesa
spec = vesa.MIS_D(100)        # the 100 x 100mm pattern of VESA FDMI's MIS-D family
spec.pitch                    # 100mm, sourced
spec.screw                    # M4 (the catalog Bolt)
spec.pad_max                  # 115mm
spec.pattern()                # the four hole centres, for Holes(at=...)
```

Every spec has the following.

- **Values.** Each value is a `Sourced(value, source, tolerance=None, typical=False)` that also behaves as its plain quantity in arithmetic. `source` is a `Source(title, where, url=None, kind)`:
  - `title` names the publication;
  - `where` names the section, table or figure;
  - `kind` is `standard`, `maker` (a manufacturer's published drawing or datasheet), `public` (a public summary, used only where no standard or maker source is open) or `typical` (common practice, with the sources it is drawn from).
- **Helpers** that turn values into aicad objects, so the agent writes no number from memory:
  - hole-centre lists for `Holes(at=)`;
  - catalog `Bolt`s, `Insert`s and new catalog items such as a battery contact;
  - a `Sketch` where a profile is the standard's own, such as the Arca dovetail section.
- **Roles.** These are the features or faces the spec constrains, each with the kind of reference it takes: a face `Ref`, a `Holes` pattern, a `Part`, or a port. Examples: `pad` and `holes` for VESA, `clamp_face` and `camera_face` for Arca.
- **Rules.** These are measurable predicates over the bound roles (section 3). Each rule has an id, a sentence and the source it rests on.
- **Conventions.** Short Check items the agent must answer, each with its source. They cover what aicad cannot measure, or does not measure yet. Examples:
  - "an Arca plate carries a removable stop at each end (M3 screws)";
  - "a battery holder in series has reversal ribs at the positive end";
  - "a cover plate prints face down for its finish".
- **Keywords:** the names a designer writes for the standard (`VESA`, `MIS-D`, `75x75`, `100x100`), for discovery (section 4).

The card is the unit `aicad card` shows (section 4).

## 2. `follows()`

Inside `build()`, a part binds its features to a spec:

```python
self.vesa_holes = Holes(clearance(spec.screw), at=spec.pattern()).through(self.web.front)
self.follows(spec, pad=self.web.front, holes=self.vesa_holes)
```

- **Binding.** Each keyword names a role of the spec, and its value must be of the role's kind and belong to this part. This uses the ownership checks `allow(on=)` and `min_wall(on=)` already use. A part may follow several specs, and the same spec more than once with different bindings.
- **Record-time errors:**
  - an unknown role, a wrong kind or a reference that is not this part's: `bad-follows`;
  - a required role left unbound: `bad-follows`, naming the role.

  Optional roles may be left out, and their rules are skipped with no result.
- **Where it can be called.** An assembly may follow a spec across its children, for a rule that spans parts. Example: a VESA bracket and its monitor, where the screws reach the monitor's threads. The roles then name the children's references, which the assembly's encapsulation rules already allow through ports.

## 3. Rules, and how they are checked

A rule is a small function in its card module. It receives the bound roles through a measuring interface and returns a pass or fail result with the measured and expected values:

```python
from aicad.cards import at_most, rule

@rule("pad-size", "the pad is no larger than 115 x 115mm", source=FDMI_PAD, needs=("pad",))
def pad_size(m, spec):
    w, _ = m.extent("pad")                  # the face's two in-plane extents, larger first
    return at_most(w, spec.pad_max)         # an Outcome: ok, measured w, expected "<= 115mm"
```

- **The interface `m`** is kernel-side, so card modules import only its protocol. It wraps the evaluated `Built` and offers the measure engine's operations on roles, each taking a role name (`m.extent("pad")`, `m.distance("a", "b")`): extent (the face set's two in-plane extents, larger first), bounding box, area, normal, centre, diameter, distance, angle, hole centres of a pattern, and point-in-face. The operations return quantities. The comparisons are plain functions of `aicad.cards`, not of `m`: `at_most(measured, limit)`, `at_least(measured, limit)`, `within(measured, lo, hi)` and `equal(measured, expected, tol)`, each returning an `Outcome` whose `expected` is the limit's text. It reuses `kernel/measure_expr.py`'s evaluator. Rules never touch OCP.
- **When rules run.** After evaluation, alongside `run_checks()` (`_build.py`). Each rule gives a `CheckResult`:
  - code `follows-rule`;
  - name `"<card> <spec>: <rule sentence>"`;
  - source: the `follows()` line;
  - the measured and expected values, and the rule's source.

  A failed rule is a failed check, so the build counts it, `aicad test` fails on it, and the existing reply and text forms carry it unchanged.
- **Text form,** as main spec §4.3 has it (the path, the part, the status, the check's name, which ends with the rule's sentence, then what was measured and expected and the rule's source; the sentence is not repeated), for example:

  ```
  parts/bracket.py:41  bracket  FAIL  vesa MIS-D 100: the pad is no larger than 115 x 115mm  measured 129mm, expected <= 115mm (VESA FDMI, MIS-D)
  ```
- **Rules cover what a spec fixes, not taste.** Each rule must rest on a cited value. A preference with no source is a convention item, not a rule.

## 4. Finding cards

The agent must learn a card exists, before it recalls a number.

- **`aicad card`** lists the cards with their keywords. `aicad card vesa` shows a card's specs, their helpers (methods with their signatures, and properties such as `spec.pitch` and `spec.pad_max`, listed as `pitch: Sourced (= width)`), values with sources, roles, rules and conventions. Over MCP, these are the resources `aicad://cards` and `aicad://cards/<name>`. `aicad catalog QUERY` also searches card keywords, and names the card in its reply.
- **The build lists the card.** When a part follows a spec, the build's reply lists the card the way it lists skills, and adds the card's conventions as Check items. Those items join the skill Check items the agent's report answers.
- **A hint when a standard is named but not followed.** The info diagnostic `card-available` fires when a part file's docstring, comments or constants name a card's keyword, and nothing in the build follows that card. Example: a docstring says "VESA 100" with no `follows(vesa...)`. The hint names the card and the `follows()` line to add. It reads only the part file's text, never the model.
- **Skill routing.** `working-to-a-standard` is listed when a build follows any spec, or emits `card-available`. Today no build lists it. Its text gains a section on cards and `follows()`, and keeps the research method for standards that have no card.

## 5. The first cards

Ranked by 1e's must-have misses (FINDINGS, "Object knowledge"), and broadened beyond the six fresh tasks so that M2e can be measured on new objects (section 7):

| Card | Specs | Rules (examples) | Conventions (examples) |
|---|---|---|---|
| `vesa` | MIS-D 75 and 100, MIS-E/F 200 | holes on the square, centred on the pad; pad within its limit; screw engagement within the standard's range | the bracket touches the display only on the pad; tool access to each screw in the install order |
| `nema_wd6` | single-gang toggle, duplex and Decora plates, in standard, midway and jumbo sizes | outline; screw centres; opening at least its size plus the print allowance; countersink for the oval head | skirt and screw pads in one plane; face down to print; printed plates are not listed faceplates |
| `iso_1222` | the 1/4-20 and 3/8-16 camera screws | protrusion; bearing face free of recesses over its limit; anti-twist pin size and offset | captive screw |
| `arca` | the Arca-Swiss dovetail (maker-sourced, no published standard) | widest at the clamp face; bevel angle; edge height; width within the clamps' range | end stop screws; slot for the screw; anti-twist lip or pin |
| `cells` | IEC 60086 R6/AA, R03/AAA, LR14/C, LR20/D; and catalog contacts (Keystone families) | bay diameter from the cell's maximum; bay length from the contact's travel at the cell's minimum and maximum; contact panel thickness | reversal ribs; polarity marks; venting; strain relief at the wire exit |
| `wood_screws` | ISO and US gauges #6 to #12 | clearance, pilot and countersink from the screw; embedment in the holding piece | countersunk flush on a carried object |
| `timber` | PS 20 dimensional lumber, EN 336 sections, plywood thicknesses | section matches; a beam on edge where stated | cut list in stock lengths; bearing not bolts in shear |
| `nema_motor` | NEMA 17 and 23 faces (from `working-to-a-standard`'s numbers) | pilot bore and fit; screw square | — |
| `gridfinity` | the bin and baseplate grid (from the same) | grid unit; foot profile; stacking lip | — |

The existing tables in `working-to-a-standard/resources/numbers.md` move to cards where they become rules. Flanges stay as a table until a card is wanted.

## 6. What M2e does not include

These are in FINDINGS but are not cards. They follow in M2f (Decision 7):

- The cross-task lints:
  - load-unstated on carried parts;
  - a load lying in its face;
  - the load-across-layers false positive;
  - edge breaks;
  - setup reach;
  - never-failing checks at build time.
- The skill text changes: the loads template, intake questions, options that include the convention, mating parts as context, the tool list in making-joints, and the PETG snap row.
- Ports that carry a standard (`port(..., standard=spec)`), so that a joint refuses mismatched specs. That is a natural next step once cards exist.
- Fetching standards at build time, and network access of any kind.

## 7. Success criteria and the eval

M2e is measured with 1e's harness, on a new held-out set.

1. **The machinery works.** `follows()` binds and refuses as section 2 says. Every card rule has a passing model and a failing model in tests, and failures read as section 3 shows. `aicad card` and the MCP resources serve every card.
2. **Every card value has a source,** checked by a meta-test. No card value is marked `public` where a `standard` or `maker` source was open.
3. **The new held-out set.** Six tasks, researched and written by agents fenced from the cards' code:
   - at least four touch a carded standard in an object unlike the 1e fresh tasks, for example a monitor arm adapter on VESA 75, a two-cell torch holder on AA, a Gridfinity bin, or a bench from dimensional lumber;
   - at least two touch no card, to measure the fallback.

   The set is leak-checked like 1e's.
4. **A fresh baseline and the M2e arm** run on the new set: two sessions per task, the same scorer brief, and the adoption rule of 1e spec §7.3. M2e ships if it meets the rule. Separately, the report records:
   - must-haves met on carded tasks against uncarded ones;
   - how often agents followed a card when one applied;
   - how often a `follows-rule` failure was fixed before the end of the session.
5. **No regression in the suite.**

**A departure from plan Decision 3, made after the pilot.** Decision 3 of the plan kept the cards arm's brief the baseline's, so the cards had to be found through the product (the hint, the skill, the catalog). The Task 13 pilot found every agent reaching `aicad card` within its first 7 to 13 commands, but the brief's list of allowed sources did not name it, so a strict reading forbade the command the hint points to (`evals/runs/2026-10-06-cards/PILOT-NOTES.md`). Card gaps A3 changed the shared practice brief (`evals/briefs/base.md`, every arm) to allow the output of any aicad command, naming `aicad card`, and to map `aicad://cards` to it. The effect is small, since the README, already an allowed source, documents `aicad card`, but it may raise the follow rate the report publishes, and a baseline agent meets a command its checkout lacks (argparse refuses it as an unknown command). The report should say so beside the follow rate.

## Decisions

1. **Cards are Python, not TOML or YAML.** Rules are code, specs are parametric (VESA 75/100/200, AA/AAA), and helpers return aicad objects. Values stay data-like: module constants of `Sourced` values, one per line, with the source beside them.
2. **A rule failure is a failed check, not a lint warning.** The agent declared the intent, so a mismatch is an error in the design it asked for, like a failed `gap()`. Lints remain for things nobody declared.
3. **Conventions are Check items, not rules.** Measuring "has reversal ribs" robustly is a lint-sized project per convention. Listing them as items puts the knowledge in front of the agent at the moment it decides, the lever M2d found worked, without pretending to measure.
4. **Paywalled standards are carded from maker and public sources, cited as such.** M2e does not buy standards. Where sources disagree, the card takes the value most makers' drawings agree on, and says so.
5. **`card-available` is info, not a warning.** Naming a standard without following its card is not a mistake in itself; the hint only shortens the path to the card.
6. **The cards go beyond the 1e tasks.** Writing cards only for the six fresh tasks would fit the eval, not the users. The list in section 5 is ranked by the findings and widened to common maker standards, and new tasks measure it.

7. **M2e is cards and `follows()` only.** The lints and skill text of FINDINGS' next round are M2f (settled with the user, 2026-10-05). The cards are a large, self-contained design, and measuring them alone shows what they buy.
8. **The first cards are section 5's full list** (settled with the user, 2026-10-05): `vesa`, `nema_wd6`, `iso_1222`, `arca`, `cells` with catalog contacts, `wood_screws`, `timber`, and `nema_motor` and `gridfinity` moved from `working-to-a-standard`'s tables.
9. **`follows()` works on assemblies too,** for rules across parts, such as the VESA screw reach and the battery bay length from contact to contact (settled with the user, 2026-10-05).

## Outcome

*(M2e close-out, 2026-10-06.)* Each success criterion of section 7, with its evidence:

1. **The machinery works: met.**
   - `follows()` binds and refuses as section 2 says. An assembly may also bind a direct child's face or `Holes`; this is recorded in the main spec §3.2.
   - Rules run as `follows-rule` checks citing their sources, through `KernelMeasure`.
   - `aicad card` (with each spec's helpers), the MCP resources, `cards` in the reply, `card-available` and the skill routing are tested in `tests/cards/`.
   - Every rule of every card has a passing model and a failing model, many of them turned in an assembly.
2. **Every card value has a source: met.** The `tests/test_cards_sources.py` meta-test checks it. `public` is used only where the research note records that no `standard` or `maker` source was open. One policy call is left to the user: free samples from an ISO distributor (iTeh, for ISO 1222 and ISO 15065) are cited as `standard`.
3. **The new held-out set: met.** `evals/tasks/m2e/` holds six tasks:
   - four carded: `vesa_adapter`, `stepper_mount`, `gridfinity_baseplate` and `workbench`;
   - two uncarded: `bike_light_mount` and `cable_chain`.

   Agents fenced from the cards wrote them, and the set passed the leak check (`LEAK-CHECK.md`). Two first choices were replaced as near copies, a Gridfinity bin (a dev task) and a step stool (a held-out task), and the stepper task's words were corrected.
4. **The fresh baseline and the arm: not met as specified.** The user chose the minimum: one cards-arm attempt on each carded task, with no baseline and no scoring (`evals/runs/2026-10-06-cards/`, `PILOT-NOTES.md`). So there is no adoption decision.
   - **Follow rate:** 4 of 4 sessions followed every card that applied.
   - **Rules at the end:** no card rule was failing in any session.
   - **Fix rate:** 4 of 4 rule failures seen were fixed, all in one session.
   - **Discovery:** agents found the cards through the skills and the catalog, not the `card-available` hint.

   The pilot found card gaps. The user had them fixed (card gaps A and B), and the m2e set's fence records that its carded tasks now measure the cards after that tuning. The harness for a scored comparison is built: the `cards` arm, the card measures, and `report --against` with the §7.4 lines.
5. **No regression: met.** The full suite passed at each task's end, and at the close.

The minors left are listed in the main spec's "Milestone M2e: done".

