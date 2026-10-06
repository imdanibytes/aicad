# The m2e fence

Everything in this directory, except this file, is **held out**: the six m2e tasks (`<id>/task.md`, `reference.md`, `conventions.md`, `task.toml`) and `LEAK-CHECK.md`. It is the 1e plan's "held-out fence" (`docs/superpowers/plans/2026-10-03-aicad-1e-evals.md`, Global Constraints), drawn again for this set, as `evals/tasks/held-out/README.md` and `evals/tasks/fresh/README.md` draw it for theirs. The 1e spec's reason for it is in §1: a task that has been seen while tuning the product measures the tuning, not the product.

Why this set exists (M2e Task 11): M2e's standards cards (`vesa`, `nema_wd6`, `iso_1222`, `arca`, `cells`, `wood_screws`, `timber`, `nema_motor`, `gridfinity`) were written after 1e's fresh set had shaped the findings (`evals/findings/2026-10-05/FINDINGS.md`), and several of them answer a fresh task's standard. Measured on the fresh set, the cards would be measured on tasks their authors had, in effect, seen. M2e needs tasks no card author has seen, and these six are they. The fence keeps them so.

This file is the one thing here that anyone may read.

## Who may read the directory

- **The controller** (the Claude Code session that runs the M2e plan), at every step.
- **The task writers** (M2e Task 11), each while writing its own task. They are fresh agents that have not read `src/aicad/cards/`, the card tests or `docs/superpowers/research/cards/`; they are given only the spec's table of card names and scopes, and they write from research and the user's words.
- **The leak-check reviewer** (M2e Task 11): its job is to read the tasks and compare them with `examples/`, every skill's example and text, and every card's examples. A task passes when none of those is the task's object or a near copy; using a carded standard is expected, not a leak. It records what it found in `LEAK-CHECK.md`.
- **The harness and the scorers, through their packets** (`evals/`): the harness loads the tasks, copies `task.md` into a session, and hands a scorer `reference.md` inside a blind packet. A scorer sees one task's `reference.md` through its packet and nothing else here.
- **Anyone checking the record** after a run, for the report: the run's `REPORT.md`, `results.json` and `adoption.json` name tasks by key (`m2e/<id>`).

## Who may not

- **Anyone writing or tuning a card, a skill, an example, a README text or a brief**, in any milestone, for as long as these tasks are in use. A card or skill that was shaped by reading an m2e task answers that task by copying, and the comparison then measures the copying.
- **The card implementers in particular** (M2e's card tasks and any later card work): not the tasks, not the conventions, not the references, nor the session projects and reports of runs on this set.
- **A practice agent** in a session: it gets `task.md` in its own directory and never reads this directory (`evals/briefs/base.md` forbids `evals/` and `docs/`).
- **A scorer** beyond the packet it was given.

The dev set (`evals/tasks/dev/`) is the opposite: it may be read freely, and is the place to tune against.

## When

The fence holds from the moment the first m2e task is written, and after M2e too. Nothing in the plan lifts it. If the controller retires the set, the record is the controller's, in the M2e spec, and this file is changed in the same commit.

## If it was read

If anyone outside the list above has read an m2e task (a card author who opened `conventions.md`, an agent that listed this directory), say so to the controller. The controller decides whether that task is replaced, and records the decision in the M2e spec. A replacement gets its own leak check (`LEAK-CHECK.md` gains its row), and every run on this set runs it again.

## What touched the set

- **2026-10-06, the cards-arm pilot** (`evals/runs/2026-10-06-cards/`). One attempt each on the four carded tasks, at 39b9c28, with no baseline and no scoring. The user then asked for the card gaps the pilot's agents reported to be fixed (`PILOT-NOTES.md`, "What it shows"). Those fixes were made by implementers who read only `PILOT-NOTES.md`, never the tasks. But they answer friction met on these tasks, so the four carded tasks no longer measure the cards cold. A later comparison on this set measures the cards after that tuning, and its report says so. `bike_light_mount` and `cable_chain` were not run.

## What is here

| File | What it is |
|---|---|
| `<id>/task.md` | The user's words, in a non-maker's voice, shown to a session. |
| `<id>/reference.md` | The hidden must-haves, each with its source (`evals/README.md`, "A task folder"). |
| `<id>/conventions.md` | The researched conventions the reference is drawn from. Fenced with the task, not in `docs/`. |
| `<id>/task.toml` | The task's metadata (`set = "m2e"`), with `cards = [...]`, the standards cards that apply (`[]` for none), filled in by the controller. No m2e task has a `start/`. |
| `LEAK-CHECK.md` | The reviewer's record: whether any example, skill example, skill text or card example answers an m2e task, at the commit it names. |
