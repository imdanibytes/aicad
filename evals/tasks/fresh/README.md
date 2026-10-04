# The fresh fence

Everything in this directory, except this file, is **held out**: the six fresh tasks (`<id>/task.md`, `reference.md`, `conventions.md`, `task.toml`) and `LEAK-CHECK.md`. It is the 1e plan's "held-out fence" (`docs/superpowers/plans/2026-10-03-aicad-1e-evals.md`, Global Constraints), drawn again for this set, and `evals/tasks/held-out/README.md` holds the same fence for the held-out set. The 1e spec's reason for it is in §1: a task that has been seen while tuning the product measures the tuning, not the product.

Why this set exists (the 1e spec, Decision 37): parts of Tasks 8 and 10 were shaped by what the baseline's scorers found on the held-out and modification tasks (Decisions 35 and 36), so arms judged on those tasks would read optimistic. The arms of Task 11 and a fresh baseline at the baseline's commit B run on these six instead, and the adoption rule compares them here. These tasks are new to everyone who tuned the product, and the fence keeps them so.

This file is the one thing here that anyone may read.

## Who may read the directory

- **The controller** (the Claude Code session that runs the 1e plan), at every step.
- **The authors of the fresh tasks** (Task 11a), while they write them. They are fresh agents that have not seen the baseline's sessions or scoring, the friction log from entry 146 on, or Decisions 35 and 36, and they write from research and the user's words.
- **The leak-check reviewer** (Task 11a): its job is to read the tasks and compare them with `examples/`, every skill's example (the `reviewing-a-design` example included) and the skills' text, at the combined arm's commit. It records what it found in `LEAK-CHECK.md`.
- **The harness** (`evals/`): it loads the tasks, copies `task.md` into a session, and hands a scorer `reference.md` inside a blind packet. A scorer sees one task's `reference.md` through its packet and nothing else here.
- **Anyone checking the record** after a run, for the report: the run's `REPORT.md`, `results.json` and `adoption.json` name tasks by key (`fresh/<id>`).

## Who may not

- **The implementer of Task 8, 9 or 10** (`aicad review`, `aicad test --strict`, the reviewing skill and its example): not the tasks, not the conventions, not the references. Nor the fresh baseline's or the arms' session projects and reports.
- **Anyone writing or tuning a skill, an example, a README text or a brief**, in any milestone, for as long as these tasks are in use. A skill that was shaped by reading a fresh task answers that task by copying, and the arms' comparison then measures the copying.
- **A practice agent** in a session: it gets `task.md` in its own directory and never reads this directory (`evals/briefs/base.md` forbids `evals/` and `docs/`).
- **A scorer** beyond the packet it was given.

The dev set (`evals/tasks/dev/`) is the opposite: it may be read freely, and is the place to tune against.

## When

- **Frozen window.** From the baseline's commit B (Task 7) to the end of Task 11's sessions, the only product changes are Tasks 8, 9 and 10, and they are finished before these tasks are run. The fence holds without exception: the fresh baseline runs at B, each arm at its own checkout, all on these six tasks.
- **Before and after.** The fence also holds after Task 11. Nothing in the plan lifts it. If the 1e spec records that the fresh set is retired, the record is the controller's, in the spec, and this file is changed in the same commit.

## If it was read

If anyone outside the list above has read a fresh task (a skill author who opened `conventions.md`, an agent that listed this directory), say so to the controller. The controller decides whether that task is replaced, and records the decision in the 1e spec. A replacement gets its own leak check (`LEAK-CHECK.md` gains its row), and the fresh baseline and every arm run it again.

## What is here

| File | What it is |
|---|---|
| `<id>/task.md` | The user's words, in a non-maker's voice, shown to a session. |
| `<id>/reference.md` | The hidden must-haves, each with its source (`evals/README.md`, "A task folder"). |
| `<id>/conventions.md` | The researched conventions the reference is drawn from, written the way `docs/superpowers/research/*-conventions.md` are. Fenced with the task, not in `docs/`. |
| `<id>/task.toml` | The task's metadata (`set = "fresh"`). No fresh task has a `start/`. |
| `LEAK-CHECK.md` | The reviewer's record: whether any example, skill example or skill text answers a fresh task, at the commit it names. |
