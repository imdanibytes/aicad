# M2d: the AI-facing surface — design

Status: done, with success criteria 1 and 5 not met (2026-10-03, branch `m2d`). Brainstormed with the user 2026-10-01; approved in full, section 6 included, 2026-10-02. What was built, each criterion's evidence and the carry-overs are in the main spec's §10, "Milestone 2d: done" (`docs/superpowers/specs/2026-09-26-aicad-design.md`); the proof loop's report is `docs/superpowers/practice/m2d/REPORT.md` and the re-run's `docs/superpowers/practice/m2d/rerun/REPORT.md`.

## Why

The M2 practice re-run (`docs/superpowers/practice/m2/REPORT.md`) scored 8 of 12 conventional against a bar of 9. A seed check (`docs/superpowers/practice/m2/seeds/REPORT-seeds.md`) re-ran the three in-scope misses twice each with fresh agents:

- **shelf_bracket — systematic (3 of 3).** Every attempt modelled the shelf interface upside down. The agents copied the example's code but not its reasoning, no guide applied to an SLS part, and nothing in the tool flags a port on a face that other features stand on.
- **sliding_box corners — systematic (3 of 3).** The agents read the casework guide and followed it where the convention was cheap (a bottom in a groove) and skipped it where it had no idiom (corner joints). Nothing flags butt corners.
- **pipe_flange — noise.** The original's mislabel did not recur.

No M2 language feature misbehaved. The misses come from three causes, each with its own lever: guidance that does not reach the agent at the moment it decides; conventions that cost more to write than the shortcut; and no feedback from the tool when a measurable mistake is made. A fourth, smaller cause is discoverability (friction items 22–43).

The user is the target persona: a non-expert asking an AI to design a real object. Craft knowledge therefore comes from research (`docs/superpowers/research/2026-10-01-construction-conventions.md`), not from the user. The agent owns the conversation and remembers the user's machines and tools; aicad owns precise geometry, measurable checks, and making the conventional design cheap to express.

## Principles

- **aicad flags what it can measure; the agent owns judgement.** A lint fires only for something measurable and almost always a mistake (a port on an obstructed face, a connector that cannot reach its opening). Choices that depend on purpose — which joint, which lid — are the agent's, guided by decision rules.
- **The core stays general; kits make conventions cheap.** The core gains general capabilities, as in Fusion (booleans between parts). Process idioms such as wood joints are a transparent kit built only from core features: what a kit call made is visible and editable as ordinary features.
- **Knowledge is skills, named like human competencies.** Short, composable, loaded when needed, and pushed into build output where they apply.
- **Nothing is designed in advance that a test could decide.** The skill set is grown by a write–practise–revise loop (section 6).

## 1. Booleans between parts, and a wood kit

**Core.** Today booleans happen only inside one part (its features add and cut). M2d adds booleans across parts, in an assembly:

- `Cut(target, by=tool)`: subtract one part's placed shape from another; the tool part is unchanged ("keep tools").
- `meeting(a, b)`: the region or face where two placed parts touch or overlap, as a reference for measuring and for placing features. It changes no geometry.
- **Tool bodies:** a shape that is not a part and exists only to cut (a USB plug's clearance envelope, a screw's clearance and head). It cuts, then is gone; it carries no material and no mass.

Two rules keep this from producing silent wrong geometry:

1. **Dependencies and cycles.** A part cut by another depends on that part's placement. A cycle (A cut by B, B cut by A) is refused, naming the cycle.
2. **Tags survive.** Faces a cut makes carry their origin (for example `side.cut_by[front]`), so later features and measures refer to "the slot the front made", never to a guessed face.

**Kit: `aicad.kits.wood`.** Shortcuts such as `finger_joint(front, side)`, `rebate(...)`, `dado(...)`, `groove(...)`, `mitre(...)` and `butt(...)`, built only from core features and part booleans. Defaults come from the research's rules of thumb (finger count from the board's width, a rebate at half the thickness, a dado at a third), all overridable. A kind unsuited to its boards is refused with a reason. Each call takes an optional `reason=`, shown in the tree. The tree and `inspect` show the ordinary features each call made. Dovetails and mortise-and-tenon come later on the same pattern. The existing placement `joint()` keeps its meaning; the kit's names avoid that word.

## 2. Load direction and measurable checks

- **Load direction.** A port may state where its load comes from: `self.port("shelf", self.base.start, load="down")`. It is optional; nothing changes for parts without it.
- **Lints.** A lint is a small named check with a reason and a fix hint; kits and skills may contribute lints. The first:
  - `port-obstructed`: a port's face is covered by another feature;
  - `load-on-brace`: a loaded port's force path goes into a brace or gusset instead of the main member;
  - `opening-too-small`: a tool body (a plug envelope) does not pass through, or cannot reach, the opening cut for it;
  - `load-across-layers`: an fdm or sla part with a loaded port whose load would separate its layers in its print orientation.
- **Lints warn, never block.** `allow(...)` narrows to one feature or port, not the whole part (friction 28).

## 3. Knowledge as skills

**Form.** Each skill is a folder: a short `SKILL.md` (when to use it, its steps, its **Check** items) and resources holding the detail — decision tables, numbers with sources, a "sounds like" table mapping a non-expert's symptom to the convention, and a worked aicad example that CI builds.

**Delivery.** aicad ships the skills as a folder installable as an agent plugin; the MCP server serves the same files as resources for clients without skills. When a build matches a skill (by process, material, kit used, or port kinds), the build output carries that skill's Check items, not only a link, so the agent's self-check and a strict scorer use the same list. The current two guides are decomposed into skills and resources.

**First skills** (the rest of the table below is grown by section 6's loop, not written up front):

| skill | covers | answers |
|---|---|---|
| `designing-an-object` | intake (purpose, contents, how plain or fancy, known constraints), options with reasons, model, check item by item, explain | shortcut-taking; self-scoring against a short list |
| `making-joints` | corners, shelves into sides, backs, lid grooves; choosing by tools and material; the wood kit | butt corners |
| `mounting-and-bracing` | load paths, brackets, hooks, wall fixings, which way a brace goes | the inverted bracket |
| `fitting-parts` | clearances, press fits, bearings, connector envelopes | the unreachable USB socket |
| `housing-electronics` | standoffs, connector placement, vents, lids | the enclosure |

Candidates for later, from the research: `allowing-for-wood-movement`, `building-shelves-and-cabinets`, `fastening`, `designing-for-fdm`, `preparing-resin-prints`, `machining-parts`, `working-to-a-standard`.

Written in Task 9, from the rounds' and the M2 re-run's evidence: `designing-for-fdm` (matches process fdm), `machining-parts` (process cnc) and `working-to-a-standard` (matches nothing: no model says it follows a standard, so it is read by name, and `designing-an-object`, `designing-for-fdm` and `machining-parts` point to it). The carcass layout, frames and tables went into `making-joints`' resources instead of a `building-shelves-and-cabinets` skill, which could not be matched to a carcass without listing on every wooden box *(M2 decision, 2026-10-03, M2d Task 9)*. Not written, because no round's miss and no friction item named a gap a skill could close: `allowing-for-wood-movement` (`making-joints` covers floating panels and the movement number; the next wood-kit pass), `fastening` (friction 48 and 83 are catalog items and a joint kind, M7a's `fasten()`) and `preparing-resin-prints` (no resin part in any round; the `sla` process is M3a's).

## 4. Comparing options

No change to the language. `aicad compare` builds two or more designs — separate files, or one file under different `-o` overrides — and writes one comparison sheet: renders side by side, key numbers (size, mass, part count), which checks and lints pass, and a short difference list. Options may differ in structure, not only in numbers. Mockups from image generation or web search stay on the agent's side.

## 5. Discoverability sweep

Every open friction item from 22 to 43 is either fixed or explicitly deferred with a reason. Expected fixes include keyword arguments where order is not obvious (`Sketch.slot`), cut and face directions stated in `inspect` and in errors, an error that names its fix wherever one is missing, measuring one instance of a hole pattern, several expressions per `measure` call, and per-feature `allow`.

## 6. Proof

A loop, run within the milestone:

1. Write the five first skills, the part booleans, the wood kit's first kinds, and the first lints.
2. Run fresh practice agents on parts that need those skills: the shelf bracket, the sliding-lid box and the enclosure, twice each, plus two new parts that need the same skills (for example a wall-mounted spice rack and a plywood storage box with a hinged lid).
3. Score strictly, as in `REPORT.md`. Read where agents still go wrong; revise the skills (split, merge, reword, add) or the kit.
4. Repeat until a round passes; then write the remaining skills that the rounds showed are needed.

**Success criteria:**
1. In the final round, every attempt of the three systematic misses matches its conventional design (6 of 6), and both new parts match in both attempts.
2. `port-obstructed` fires on the first-attempt shelf brackets (f6ab7e0 and the seeds), and `opening-too-small` on the first-attempt enclosure; neither fires on the examples.
3. A finger-jointed box written with the kit and the same box written by hand with core features build to the same geometry.
4. Every friction item 22–43 is fixed or deferred with a reason.
5. The full M2 practice set (12 parts) re-run once more scores at least 9 of 12, each miss naming a gap outside scope.

**Result (2026-10-03):** criteria 2, 3 and 4 met; criterion 1 not met (the loop's third round scored 9 of 10, the cap); criterion 5 not met (9 of 12, but two of the three misses are inside scope). Evidence per criterion: main spec §10, "Milestone 2d: done".

## Out of scope

Intent-level API (parts declaring their purpose and aicad deriving features) — revisited only if M2d's rounds show agents still miss with skills, kits and lints in place. User and workshop memory — the agent's. Image-generated mockups — the agent's. Text and engraving, threads, sweeps — spec §10 "Later".
