# M2e pilot: the cards arm on the four carded m2e tasks

2026-10-06. This is a reduced Task 13, chosen by the user ("do the minimum to start seeing something"). It ran the cards arm only: one attempt on each of the four carded m2e tasks, on the checkout `.worktrees/m2e-cards` at 39b9c28, with sonnet agents. There was no baseline and no scoring, so nothing here compares the cards arm against a baseline or decides adoption. The notes come from the gates, the card measures (`evals.metrics.card_measures`), the traces, the agents' reports and the renders.

## Numbers

| session | cards followed | card rules passing at the end | failed during the session, then fixed | gates | tokens | tool uses | wall time |
|---|---|---|---|---|---|---|---|
| vesa_adapter-1 | vesa (of vesa) | 5 | 0 | all pass | 195k | 38 | 8 min |
| stepper_mount-1 | nema_motor (of nema_motor) | 2 | 0 | all pass | 248k | 49 | 14 min |
| gridfinity_baseplate-1 | gridfinity (of gridfinity) | 8 | 4 of 4 | all pass | 213k | 44 | 17 min |
| workbench-1 | timber, wood_screws (of both) | 128 | 0 | all pass | 380k | 96 | 29 min |

- **Follow rate:** 4 of 4 sessions followed every card that applied.
- **Card rules failing at the end:** none.

## What it shows

- **Discovery works through the skills, not the hint.**
  - Each agent reached `aicad card` within its first 7 to 13 commands.
  - Three came through the skills' text (working-to-a-standard's "Cards first"). One came through `aicad catalog`, which names the card when the hardware matches (`catalog M4` printed `cards: vesa`).
  - `card-available` fired in only one session (workbench), after the agent had already found its cards.
- **The rules rarely bit.**
  - Only gridfinity saw rule failures. That agent first padded the baseplate into one piece, and the `grid` rule refused it.
  - The agent "fixed" the failures by moving the padding into separate printed strips: eight pieces instead of the conventional four. The card shaped the design away from the convention, which the leak check had flagged as a guidance risk.
- **The cards are narrower than real objects.**
  - **vesa:** the adapter's 100mm side is tapped, so it could not follow `MIS_D(100)`, since the hole rule wants clearance holes. It followed only the 75 side.
  - **gridfinity:** padding cannot be part of a baseplate that follows the card (above).
  - **wood_screws:** the card has no helpers for making holes, so the agent made the holes by hand. Its countersink is a 45deg chamfer, yet the card's countersink rule passed, so the rule may not check the angle. This is worth checking.
  - **timber:** the agent could not tell what `section` measures (it passed an angled knee brace).
- **Helpers are hard to find.**
  - Two agents wrote probe scripts (`dir()`, `help()`) to find the spec helpers (`pattern()`, `pad_outline()`, `socket_profile()`, `unit_centres()`). `aicad card NAME` lists values, roles, rules and conventions, but not the helpers' signatures.
  - The brief's list of allowed sources doesn't name `aicad card`.
- **Unrelated friction recurred:**
  - skills listed that don't apply (mounting-and-bracing on a baseplate and a bench);
  - `load-across-layers` firing on a bed face loaded "up";
  - `unused-port` on ports that only `follows(seat=)` reads;
  - int and str params needing subclasses;
  - no signed `gap()`.
- **The models look conventional and clean** (renders in each session's `project/out/`). The workbench's shelf rails hang on screws in shear, a departure the agent made knowingly, noting that the timber card's `bearing` convention calls it out.

## Next, if wanted

Fix the cheap card gaps first:
- helper signatures in `aicad card`;
- `aicad card` in the brief's sources;
- the wood_screws countersink angle;
- hole helpers for wood_screws;
- a way to pad a gridfinity baseplate;
- VESA adapters, which have one tapped side.

Then decide whether a scored comparison with a baseline is worth its cost.
