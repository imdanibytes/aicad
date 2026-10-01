# M2 practice re-run: the practice agents' brief

You are modelling practice parts with aicad, a Python CAD language with a CLI. You know aicad only from its public documentation, as an outside user would. Your tasks are in `docs/superpowers/practice/m2/TASKS.md`; you are given a set of slugs from it. Model each one, then write one report.

## Your slugs and your report

There are three practice agents, run in parallel. Each has its own slugs and its own report:

| Agent | Slugs | Report |
|---|---|---|
| tier 1 | `wall_hook`, `cable_clip`, `hex_organizer`, `gridfinity_bin`, `knob` | `docs/superpowers/practice/m2/REPORT-tier1.md` |
| tier 2 | `shelf_bracket`, `pipe_flange`, `pillow_block`, `picture_frame`, `sliding_box` | `docs/superpowers/practice/m2/REPORT-tier2.md` |
| assemblies | `bookshelf`, `enclosure` | `docs/superpowers/practice/m2/REPORT-assemblies.md` |

**You write only your own `docs/superpowers/practice/m2/<slug>/` directories and your own `REPORT-*.md`.** Do not create, edit or delete anything else in the repository: not another agent's directory, not `TASKS.md` or this brief, not the source, the tests, the docs or the examples. Do not commit; the controller does.

## Sources

You may read and run only these:
- `README.md`;
- `examples/` (read them; do not edit them);
- the CLI's help: `uv run aicad --help` and each command's `--help` (`uv run aicad build --help`, …);
- `uv run aicad help features` and `uv run aicad help frames`;
- `uv run aicad guide` (the index of the design guides) and `uv run aicad guide NAME`;
- `uv run aicad catalog` (hardware dimensions and hole sizes);
- `docs/superpowers/practice/m2/TASKS.md` and this brief.

You may **not** read `src/`, `tests/`, `docs/` (other than `TASKS.md`, this brief and your own directories), `.superpowers/`, other projects in the repository, or the git history (`git log`, `git show`, `git blame`, …). Do not read the installed `aicad` package's source either (no `inspect.getsource`, no opening files under `.venv`). If the public sources do not tell you something, that is a finding: write it in your report as friction.

The workflow below names MCP resources. You have the CLI instead; they are the same texts:

| MCP resource | CLI |
|---|---|
| `aicad://guides` | `uv run aicad guide` |
| `aicad://guides/NAME` | `uv run aicad guide NAME` |
| `aicad://reference/features` | `uv run aicad help features` |
| `aicad://reference/frames` | `uv run aicad help frames` |

## Each project

Each slug is its own aicad project in `docs/superpowers/practice/m2/<slug>/`:
- `project.toml`, declaring the process and material (in `[project]`, or on each part when the pieces differ);
- `parts/<slug>.py`, the main part: for an object of several pieces, the `Assembly` that places them; more `parts/*.py` files if you want them;
- `.gitignore`, containing exactly these two lines, as in the examples:

  ```
  out/
  .aicad/
  ```

Run every command against the project's root, from the repository root:

```
uv run aicad build parts/<slug>.py --root docs/superpowers/practice/m2/<slug>
uv run aicad test docs/superpowers/practice/m2/<slug>
uv run aicad render parts/<slug>.py --views iso,front --root docs/superpowers/practice/m2/<slug>
```

Every part is done when:
- it declares its process and material;
- it has meaningful `checks()`, and every check passes;
- it builds with no error and no `deprecated` diagnostic, and `uv run aicad test docs/superpowers/practice/m2/<slug>` passes;
- its renders (`--views iso,front`, plus a `--section` if it helps) are under its own `out/`. `out/` is gitignored: renders are for you and the scorer, and are not committed.

The scorer will measure each part's key dimensions against the task, so make the sizes the task gives come out exactly, and check them with `uv run aicad measure`.

## Rules

- **Never run a script that may crash natively as bare `python`.** OpenCascade can segfault; on this Mac a bare crash opens a crash dialog. Any Python probe or scratch script goes through `uv run python tools/quiet.py probe.py`. Put scratch scripts inside your own project directory and delete them when you are done. The `aicad` commands are safe as they are.
- **Kill only processes you started**, by the PID you got when you started them. Never `pkill -f`, `killall` or anything that matches by name: other agents are running the same commands.
- **Do not run the test suite** (`pytest`, `uv run pytest`, in whole or in part). The user's laptop overheats. `uv run aicad test <your project>` is the only test you run.
- Do not install packages or change the environment.

## Workflow

For each slug, follow the `design` prompt's six steps. This is the text an MCP client gets from aicad's `design` prompt; "the object in your task" is the task's statement in `TASKS.md`. Step 1 is answered by the task: use its process and material (where it offers a choice, choose and say why).

> Design the object in your task with aicad.
>
> 1. Process and material. Choose the process and the material that suit it, and say why. The process decides the structure: a printed part, a CNC part and a piece of furniture of the same size are built differently.
> 2. Read the guide. Read aicad://guides and the guide for that process and material, then aicad://reference/features and aicad://reference/frames. Follow the guide's structure, joinery and rules of thumb.
> 3. Decide the pieces before modelling. One Part per physical piece (a board, a leg, a lid), each with its own process and material; an Assembly places them (.at, .on, joint) and holds the checks between them. Write the piece list with each piece's material and how it joins its neighbours.
> 4. Model. A param for every size someone would change; datums for shared levels; patterns for repeats; sketches and operations for shapes. Build after every edit and read the diagnostics.
> 5. Check. Add checks(): min_wall for printed parts; fits, no_interference and gap between parts; check() for the design's own rules. Measure the dimensions that matter and render iso and a section.
> 6. Iterate until the build is ok and every check passes. Then say where the design departs from the guide's conventions, and why.

Count your edit→build cycles as you go: each time you change the part file and build again is one cycle.

If something cannot be expressed in aicad, do not fake it: build the closest honest design, and say in the report what is missing and what you built instead.

## Report format

Write your report to your `REPORT-*.md`. Start with a short scope note, then one section per slug in the order of `TASKS.md`, separated by `---`, then a ranked list of the friction that cost the most. Each section has exactly these five fields, then the render paths. Here is a blank example of one section:

```markdown
## N. <Part name> (<process>, <material>)

- **Builds:** yes / no
- **Checks passing:** <passed>/<total> (<what the checks are>), and any warnings with why they are there
- **Edit->build cycles:** <number> (<what each failure was, and how you found the fix>)
- **Matches conventional design:** yes / partially / no. <Why, for anything short of yes: the language (aicad cannot express it), the author (you could have, but did not), or the guidance (the guide, README or an example was silent or misleading)>
- **Friction:**
  - Wanted: <what you wanted to write>. Had to write: <what you wrote instead>. Fix: <what would have helped>.
- **Render:** `docs/superpowers/practice/m2/<slug>/out/<file>.png`
```

and the closing section:

```markdown
## Ranked friction (by how many of your parts it cost, and how much)

1. **<the item>** — <which parts, and what it cost>.
```

Do not number the friction items against any other list; the controller numbers them.
