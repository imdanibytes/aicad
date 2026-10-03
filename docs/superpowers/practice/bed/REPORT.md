# Slat bed practice article: report

Practice part 15, tier A (`docs/superpowers/practice-parts.md`): a queen slat bed with turned posts, in solid oak. It is the first test article larger than the M2 set: one assembly of 50+ parts, with knock-down joinery, a part pattern of slats, and a centre support.

Method:
- **Research.** The conventions are researched first (`docs/superpowers/research/2026-10-03-slat-bed-conventions.md`). The user is not a maker, so craft knowledge comes from sources.
- **Reference.** The task is written in the user's voice (`TASKS.md`). The scorer's must-haves (`PARTS.md`) are hidden from the agents.
- **Modelling.** Two fresh practice agents (`sonnet`) each modelled the bed from the public surface only (`BRIEF.md`, `REPORT-slat_bed-1.md`, `REPORT-slat_bed-2.md`).
- **Scoring.** One fresh, strict scorer (`opus`) graded both against the must-haves and every Check item of every listed skill. "Partially" counts as no (`SCORES.md`), and the controller checked each score.

## Result

| attempt | parts | checks | scorer | misses |
|---|---|---|---|---|
| 1 | 53 | 197 of 197 | **no** | the side rail's locating tenon 38mm, not a 12–20mm stub (guidance); `fitting-parts/sliding-fit`: the mattress's ends not gapped, no `no_interference` with the frame (author) |
| 2 | 64 | 190 of 190 | **no** | the tenon 35mm (guidance); the barrel-nut hole opens through the rail's outside face (guidance); the foot posts have no square above the top rail (author); the mattress gap 20mm in total, under 25 (guidance); no slat fixed to a ledger, no screw holes (guidance) |

**0 of 2 conventional.**

Both are sound, recognisable beds:
- four turned posts with square blocks at the joints;
- a tall head and a low foot, with spindle infill;
- side rails held by bed bolts;
- slats on ledgers;
- a centre beam on two legs, which each agent justified with `aicad compare` (without it the slats sag 16mm).

Both build with no warning, and every check passes.

One must-have, the ledger's drop below the rail top, was struck after scoring. The research contradicted itself there, and is now reconciled. Striking it changed neither verdict.

## What it shows

**Every miss inside reach is guidance or author; none is language.** Every missed convention was expressible, and attempt 1 shows it for most of them: it fixed its slats with modelled screw holes and put the nut pocket on the rail's inside face. What was missing is the knowledge, at the moment of decision.
- No skill covers beds or knock-down furniture: the mattress clearance, the stub tenon, the nut pocket's side, or slat fixing.
- `making-joints`' tenon numbers are for glued aprons.
- `designing-an-object`'s "named in the bill of materials" was read as leave to skip a fastener's holes.

**The inner loop missed what it couldn't measure.** These are feedback gaps, not language gaps:
- `fitting-parts` is listed only from `hardware=` ports.
- No lint catches a joint cut through a turned section.
- No lint catches a "screwed" joint with no hole.
- No interference check runs against a context part.
- `mounting-and-bracing` was listed for a free-standing bed.

Each would have caught one of the misses above. They are candidates for 1e's study of the design-time loop.

**Language gaps that cost effort but no score:**
- no mortise and tenon or knock-down joints in the wood kit (both wrote them out);
- no glued/screwed/bolted fastening on a joint;
- no flag for a context part;
- no bed hardware in the catalog;
- no mirrored placement;
- no `--hide` for renders.

**Self-scoring was honest this time.** Both agents marked themselves "partially", naming the right gaps (no tenon, no bed skill). Attempt 2 still claimed `sliding-fit`-like clearance it didn't have.

## Follow-ups

- **Doc fixes, applied after the run:**
  - `inch`;
  - `at_each` with 3-tuples;
  - a full Revolve's roles;
  - `clearance()` for drilled holes;
  - "a fastener the catalog lacks still gets its holes".
- **Friction:** numbered 128 on in `../../friction-log.md`, each fixed or deferred.
- **Not done now:**
  - a beds and knock-down section in `making-joints`' resources: the reconciled ledger rule, the stub tenon with its thin sourcing, mattress clearances, slat fixing and the nut pocket;
  - a `wood.bed_bolt` / `wood.mortise_tenon` kit pass.
  
  Both are deferred to the next wood-kit pass, so the knowledge lands with the kit calls that enforce it. Tier B (sprung, cambered slats) waits for G2's sweeps.
