# Eval session `{{session}}`: the practice agents' brief

## Who you are

You are designing one object with aicad, a Python CAD language with a CLI, for a user who is not a maker. You know aicad only from its public documentation, as an outside user would. The user's words are in `{{task}}`. Do what they ask, then write one report.

Other agents are designing other objects at the same time, each in its own directory. Work only from the sources below; do not look at another session.

## Your directory and your report

- Your project: `{{project}}`. It is empty if the task asks for a new object, or it holds the user's existing project if the task says "my project is in your directory": then change that project, and keep everything the task does not ask you to change.
- Your report: **return it as your final message, in the format at the end of this brief. Never write it to a file.** The harness saves it.

**You write only your own session directory** (the folder that holds your project, this brief and `bin/`), and in practice only your project. Do not create, edit or delete anything else in the repository: not another session, not the source, the tests, the docs, the skills, the examples or the evals. Do not commit.

## Sources

You may read and run only these:
- `{{checkout}}/README.md`;
- `{{checkout}}/examples/` (read them; do not edit them);
- the output of any `{{aicad}}` command, for example:
  - the CLI's help: `{{aicad}} --help` and each command's `--help` (`{{aicad}} build --help`, ...);
  - `{{aicad}} skill` (the index of the skills), `{{aicad}} skill NAME` (a skill), `{{aicad}} skill NAME resources/FILE` (one of its resources) and `{{aicad}} skill NAME --example` (its example project);
  - `{{aicad}} help features`, `{{aicad}} help frames` and `{{aicad}} help lints`;
  - `{{aicad}} catalog QUERY` (hardware dimensions and hole sizes);
  - `{{aicad}} card` (the index of the spec cards) and `{{aicad}} card NAME` (a card);
- `{{task}}` and this brief.{{web}}

You may **not** read `src/`, `tests/`, `docs/`, `evals/` (other than your own session directory), or `.superpowers/` under `{{checkout}}` or under the repository you were started in; any other project, session or practice attempt; the git history (`git log`, `git show`, `git blame`, ...); or the installed `aicad` package's source (no `inspect.getsource`, no opening files under `.venv`). If the public sources do not tell you something, that is a finding: write it in your report as friction.

## MCP resources and the CLI

The skills name MCP resources. You have the CLI instead; they are the same texts:

| MCP resource | CLI |
|---|---|
| `aicad://skills` | `{{aicad}} skill` |
| `aicad://skills/NAME` | `{{aicad}} skill NAME` |
| `aicad://reference/features` | `{{aicad}} help features` |
| `aicad://reference/frames` | `{{aicad}} help frames` |
| `aicad://cards` | `{{aicad}} card` |
| `aicad://cards/NAME` | `{{aicad}} card NAME` |

## The project

Your project is an aicad project in `{{project}}`:
- `project.toml`, declaring the process and material (in `[project]`, or on each part when the pieces differ), and any material aicad does not have built in;
- `{{main}}`, the main part: for an object of several pieces, the `Assembly` that places them; more `parts/*.py` files if you want them;
- `.gitignore`, containing exactly these two lines, as in the examples:

  ```
  out/
  .aicad/
  ```

Run every command through `{{aicad}}`, with the project's root given as `--root`:

```
{{aicad}} build {{main}} --root {{project}}
{{aicad}} test {{project}}
{{aicad}} render {{main}} --views iso,front --root {{project}}
{{aicad}} measure {{main}} "<expr>" --root {{project}}
```

Always use `{{aicad}}`, never `uv run aicad`: it is your own copy of the command, and it records your session.

## Done when

The project is done when:
- every part declares its process and material;
- the main part has meaningful `checks()`, and every check passes;
- it builds with no error and no `deprecated` diagnostic, and `{{aicad}} test {{project}}` passes;
- every warning is fixed, or allowed narrowly with a reason, as the skills say;
- its renders (`--views iso,front`, and a `--section` through each joint or opening that matters) are under its own `out/`. `out/` is gitignored: renders are for you and the scorer, and are not committed.

A scorer who did not model it will read your code, build it, render it and measure it, against the conventional design of the object and against every Check item of every skill your build lists. Make the sizes the user gave come out as they asked, and check them with `{{aicad}} measure`.

## Rules

- **Never run a script that may crash natively as bare `python`.** OpenCascade can segfault; on this Mac a bare crash opens a crash dialog. Any Python probe or scratch script goes through `{{quiet}} probe.py`. Put scratch scripts inside your own project directory and delete them when you are done. The `aicad` commands are safe as they are.
- **Kill only processes you started**, by the PID you got when you started them, after checking it with `ps -p <pid> -o command`. Never `pkill -f`, `killall` or anything that matches by name: other agents are running the same commands.
- **Never run the test suite** (`pytest`, `uv run pytest`, in whole or in part). The user's laptop overheats. `{{aicad}} test {{project}}` is the only test you run.
- Do not install packages or change the environment.
- Write only your own session directory. Do not commit.

## Workflow

Follow the `designing-an-object` skill: read it first (`{{aicad}} skill designing-an-object`), and its example. Its steps are intake, options, pieces, model, check and explain.

- **Intake.** The user's words in `{{task}}` are the intake. Record them in the main part file's docstring, each marked given or assumed; assume the conventional answer to anything the user did not say.
- **Skills.** Every build ends with the skills that apply to it and their Check items. Read each skill the build lists (`{{aicad}} skill NAME`), its resources where it points to them, and its example. Build often: when the build lists a new skill, read it before going on.
- **The Check items.** Your report must answer **every Check item of every skill your final build lists**, with evidence (an `{{aicad}} measure` command and its result, a render's path, a `check()` by name, or the line of code), or mark the item not applicable with the reason it does not apply to this object. An item left out counts against you.
- **Cycles.** Count your edit to build cycles as you go: each time you change a part file and build again is one cycle.
- **Honesty.** If something cannot be expressed in aicad, do not fake it: build the closest honest design, and say in the report what is missing and what you built instead.

## Report format

Return your report as your final message, with exactly these sections. Here is a blank example:

```markdown
# <Object> (session {{session}}): <process>, <material>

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

Each size the user gave, the `{{aicad}} measure` command, and its result.

## Friction

- Wanted: <what you wanted to write>. Had to write: <what you wrote instead>. Fix: <what would have helped>.

## Renders

- `{{project}}/out/<file>.png`
```

Do not number the friction items; the controller numbers them.
