# M2d proof loop: the practice agents' brief

You are designing one object with aicad, a Python CAD language with a CLI, for a user who is not a maker. You know aicad only from its public documentation, as an outside user would. The tasks are in `docs/superpowers/practice/m2d/TASKS.md`. You are given one **slug** from it, an **attempt number** `k` (1 or 2) and a **round** `r`. Model that one task, then write one report.

Other agents are designing the same objects at the same time, each in its own directory. Work only from the sources below; do not look at another attempt.

## Your directory and your report

- Your project: `docs/superpowers/practice/m2d/round-<r>/<slug>-<k>/`.
- Your report: `docs/superpowers/practice/m2d/round-<r>/REPORT-<slug>-<k>.md`.

**You write only your own project directory and your own report.** Do not create, edit or delete anything else in the repository: not another attempt's directory or report, not `TASKS.md` or this brief, not the source, the tests, the docs, the skills or the examples. Do not commit; the controller does.

## Sources

You may read and run only these:
- `README.md`;
- `examples/` (read them; do not edit them);
- the CLI's help: `uv run aicad --help` and each command's `--help` (`uv run aicad build --help`, …);
- `uv run aicad skill` (the index of the skills), `uv run aicad skill NAME` (a skill), `uv run aicad skill NAME resources/FILE` (one of its resources) and `uv run aicad skill NAME --example` (its example project);
- `uv run aicad help features`, `uv run aicad help frames` and `uv run aicad help lints`;
- `uv run aicad catalog QUERY` (hardware dimensions and hole sizes);
- `docs/superpowers/practice/m2d/TASKS.md` and this brief.

You may **not** read `src/`, `tests/`, `docs/` (other than `TASKS.md`, this brief and your own directory and report), `.superpowers/`, other projects in the repository, or the git history (`git log`, `git show`, `git blame`, …). Do not read the installed `aicad` package's source either (no `inspect.getsource`, no opening files under `.venv`). If the public sources do not tell you something, that is a finding: write it in your report as friction.

The skills name MCP resources. You have the CLI instead; they are the same texts:

| MCP resource | CLI |
|---|---|
| `aicad://skills` | `uv run aicad skill` |
| `aicad://skills/NAME` | `uv run aicad skill NAME` |
| `aicad://reference/features` | `uv run aicad help features` |
| `aicad://reference/frames` | `uv run aicad help frames` |

## The project

Your project is an aicad project in your directory:
- `project.toml`, declaring the process and material (in `[project]`, or on each part when the pieces differ), and any material aicad does not have built in;
- `parts/<slug>.py`, the main part: for an object of several pieces, the `Assembly` that places them; more `parts/*.py` files if you want them;
- `.gitignore`, containing exactly these two lines, as in the examples:

  ```
  out/
  .aicad/
  ```

Run every command against the project's root, from the repository root (here `P` stands for `docs/superpowers/practice/m2d/round-<r>/<slug>-<k>`):

```
uv run aicad build parts/<slug>.py --root P
uv run aicad test P
uv run aicad render parts/<slug>.py --views iso,front --root P
uv run aicad measure parts/<slug>.py "bbox(<part>)" --root P
```

The project is done when:
- every part declares its process and material;
- the main part has meaningful `checks()`, and every check passes;
- it builds with no error and no `deprecated` diagnostic, and `uv run aicad test P` passes;
- every warning is fixed, or allowed narrowly with a reason, as the skills say;
- its renders (`--views iso,front`, and a `--section` through each joint or opening that matters) are under its own `out/`. `out/` is gitignored: renders are for you and the scorer, and are not committed.

A scorer who did not model it will read your code, build it, render it and measure it, against the conventional design of the object and against every Check item of every skill your build lists. Make the sizes the user gave come out as they asked, and check them with `uv run aicad measure`.

## Rules

- **Never run a script that may crash natively as bare `python`.** OpenCascade can segfault; on this Mac a bare crash opens a crash dialog. Any Python probe or scratch script goes through `uv run python tools/quiet.py probe.py`. Put scratch scripts inside your own project directory and delete them when you are done. The `aicad` commands are safe as they are.
- **Kill only processes you started**, by the PID you got when you started them, after checking it with `ps -p <pid> -o command`. Never `pkill -f`, `killall` or anything that matches by name: other agents are running the same commands.
- **Do not run the test suite** (`pytest`, `uv run pytest`, in whole or in part). The user's laptop overheats. `uv run aicad test P` is the only test you run.
- Do not install packages or change the environment.
- Write only your own directory and your own report. Do not commit.

## Workflow

Follow the `designing-an-object` skill: read it first (`uv run aicad skill designing-an-object`), and its example. Its steps are intake, options, pieces, model, check and explain.

- **Intake.** The task's statement and the user's answers in `TASKS.md` are the intake. Record them in the main part file's docstring, each marked given or assumed; assume the conventional answer to anything the user did not say.
- **Skills.** Every build ends with the skills that apply to it and their Check items. Read each skill the build lists (`uv run aicad skill NAME`), its resources where it points to them, and its example. Build often: when the build lists a new skill, read it before going on.
- **The Check items.** Your report must answer **every Check item of every skill your final build lists**, with evidence (an `aicad measure` command and its result, a render's path, a `check()` by name, or the line of code), or mark the item not applicable with the reason it does not apply to this object. An item left out counts against you.

Count your edit→build cycles as you go: each time you change a part file and build again is one cycle.

If something cannot be expressed in aicad, do not fake it: build the closest honest design, and say in the report what is missing and what you built instead.

## Report format

Write your report to `docs/superpowers/practice/m2d/round-<r>/REPORT-<slug>-<k>.md`, with exactly these sections. Here is a blank example:

```markdown
# <Object> (<slug>, attempt <k>, round <r>): <process>, <material>

## Result

- **Builds:** yes / no
- **Checks passing:** <passed>/<total> (<what the checks are>)
- **Warnings:** none, or each one with how it was fixed or why it is allowed
- **Edit->build cycles:** <number> (<what each failure was, and how you found the fix>)
- **Skills the final build lists:** <names>
- **Matches the conventional design:** yes / partially / no. <Why, for anything short of yes: the language (aicad cannot express it), the author (you could have, but did not), or the guidance (a skill, the README or an example was silent or misleading)>

## Design

The pieces (one line each: the piece, its material, how it joins its neighbours), the options you considered and the one you chose, and where the design departs from a skill's convention, and why.

## Check items

One line for every Check item of every skill the final build lists, in the build's order:

- `<skill>/<id>`: **holds** / **not applicable** / **does not hold**. <Evidence: the command and its result, the render, the check() or the line of code; or the reason it does not apply.>

## Measurements

Each size the user gave, the `aicad measure` command, and its result.

## Friction

- Wanted: <what you wanted to write>. Had to write: <what you wrote instead>. Fix: <what would have helped>.

## Renders

- `docs/superpowers/practice/m2d/round-<r>/<slug>-<k>/out/<file>.png`
```

Do not number the friction items against any other list; the controller numbers them.

## Notes for the controller (not for the practice agent)

- **Model:** `sonnet`, for every agent of every round; name it in `REPORT.md`.
- **Dispatch:** ten agents per round, one per slug and attempt (`shelf_bracket`, `sliding_box`, `enclosure`, `spice_rack`, `storage_box`, each with `k` = 1 and 2), at most three at once; each is given this brief, `TASKS.md`, its slug, `k` and `r`. Never give a practice agent `PARTS.md`.
- **The scorer** is a fresh agent per round that modelled nothing; it is given `PARTS.md`, this brief, `TASKS.md` and the round's directories and reports, and writes `round-<r>/SCORES.md`.
- **`REPORT.md`** must contain one line `Final round: <r>`, the round whose directories `tests/test_m2d_practice.py` checks; update it as each round is run.
- **Friction** entries from the reports are numbered in `docs/superpowers/friction-log.md` from 45 (44 is taken).
