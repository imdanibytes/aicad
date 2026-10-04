# Run 2026-10-04-pilot

- Arm: pilot
- Commit: ec546e6a0592f88e9f2367c7440f7420aba72ddc
- Models: agent sonnet, scorer opus
- Sessions: 1 (1 scored, 0 failed, 0 not yet scored)
- Retries: 0 (a failed session is run again at most once, for an infrastructure cause only)

## Headline

No held-out or modification session is scored yet.

## Agreement

Agreement: passes. 37 of 38 verdicts agree (97%) over 1 double-scored session; must-haves and keeps 3 of 3, Check items 34 of 35.

## Tasks

| Task | Sessions | Successes | Must-haves | Iterations | Regression rate | Tokens | Check quality |
|---|---|---|---|---|---|---|---|
| dev/m2-wall_hook | 1 | 0 | 3/3 (100%) | 4.0 | 0% | 146012 | n/a |

## Gates

No gate failed in a scored session.

## Misses

Items judged no in scored sessions, by class: guidance 1.
- m2-wall_hook-1: check/mounting-and-bracing/wall-fixing (guidance)

## Attribution

Of 1 miss: none 0, ignored 0, acted 1.
- none: nothing in the trace pointed at it (a feedback gap).
- ignored: something pointed at it and the agent did not fix it.
- acted: something pointed at it and the agent edited it away.
The skill behind the miss was listed and never read in 0 of 1 misses that name one.

## Calibration

Check items the agents marked holds that the scorer judged yes or no: 21; the scorer agreed with 20 of 21 (precision 95%).
Agents' claims to match the conventional design: yes 1, partially 0, no 0, not stated 0.

## Noise

This report compares nothing, so no difference is inside or outside the noise. How far this run alone could be off by chance, from resampling its 1 sessions (90% interval): success rate 0% (0% to 0%); must-haves met per session 100% (100% to 100%). A difference between two runs smaller than that is inside the noise; `report --against` tests each one.
