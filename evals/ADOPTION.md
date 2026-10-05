# 1e Task 11: the arms' adoption decisions

Each arm ran on the fresh set (six tasks, two sessions each) and was judged against the fresh baseline, `2026-10-05-baseline`, by `report --against`. The adoption rule (spec §7.3): an arm ships if its successes rise by at least 2 of 12, or its must-haves met rise by at least 10 points with no drop in successes, and its mean tokens per session rise by no more than 50%.

The baseline's scorer agreement fell short of 80% on one check item, checks-pass, which matched in 2 of 3 double-scored sessions. The user accepted it on 2026-10-05 (`agreement-accepted.json`). No decision rests on a provisional baseline.

| Arm | Feature | Successes | Must-haves | Tokens | Decision |
|---|---|---|---|---|---|
| review | `aicad review` (Task 8, 0f10bc5) | 0 → 0 | 35% → 31% | ×1.07 | does not ship |
| strict | `aicad test --strict` (Task 9, 5d29f89) | 0 → 0 | 35% → 30% | ×1.10 | does not ship |
| reviewer | the reviewing-a-design skill (Task 10, d2fe63f) | 0 → 0 | 35% → 31% | ×1.24 | does not ship |
| combined | all three | 0 → 0 | 35% → 31% | ×1.32 | does not ship |

- The review arm does not ship. Every difference is inside the noise.
- The strict arm does not ship. Every difference is inside the noise.
- The reviewer arm does not ship. Its token rise is outside the noise; its must-have difference is inside it.
- The combined arm does not ship.

**Stacking.** With no single arm shipping and the combined arm not shipping, nothing stacks. The three product commits are reverted on `1e-evals`. Their harness commits stay, because the record and the runs depend on them: the arm briefs, and the check-quality measurement that runs `test --strict` from the combined arm's checkout. `test --strict`'s never-fail finding is the basis of one of the findings' opportunities. It can be restored by reverting its revert if that work goes ahead.

What the runs found, and the opportunities they point to, are in `evals/findings/2026-10-05/FINDINGS.md`.
