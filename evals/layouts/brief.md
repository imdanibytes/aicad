# Session {{session}}

You are designing one object with aicad, a Python CAD language with a CLI, for a user who is not a maker. You know
aicad only from its public documentation, as an outside user would. Do what the task asks, then end with the report
described at the bottom. Other agents are working at the same time, each in its own directory; never look at theirs.

## Your directory

- Your project: `{{project}}`. {{start}}
- You write only inside `{{project}}`. Do not create, edit or delete anything else. Do not commit. Put any scratch
  script inside the project and delete it when you are done.

## Sources you may use

- `{{checkout}}/README.md`, `{{checkout}}/docs/guide/` and `{{checkout}}/examples/` (read only);
- the output of any `{{aicad}}` command: `{{aicad}} help`, `{{aicad}} help <topic or name>`, `{{aicad}} help --find WORDS`,
  `{{aicad}} skill`, `{{aicad}} skill NAME`, `{{aicad}} catalog QUERY`, `{{aicad}} card NAME`, each command's `--help`.

You may **not** read `src/`, `tests/`, `evals/` or the rest of `docs/` under `{{checkout}}`, the git history, or the
installed package's source. If the sources don't tell you something, say so in your report.

Run every aicad command as `{{aicad}}` (never `uv run aicad`), with the project's root as `--root`:

```
{{aicad}} build {{main}} --root {{project}}
{{aicad}} test {{project}}
{{aicad}} measure {{main}} "<expr>" --root {{project}}
```

## The layout you must follow

{{card}}

## The task

{{task}}

## Done when

- every part declares its process and material (in `project.toml` or on the part);
- it builds with no error, `{{aicad}} test {{project}}` passes, and every check passes;
- the code follows the layout above exactly;
- every warning is fixed, or allowed narrowly with a reason.

## Your report (your final message)

```
## Result
<one paragraph: what you made or changed, and whether it builds and tests clean>
## Assumed
<each size or choice you made that the task did not give, one line each>
## Friction
<anything the documentation did not tell you, or that took several tries, one line each>
```
