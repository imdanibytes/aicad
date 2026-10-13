# A project

A project's layout, `__main_part__`, imports between part files, the default process and `project.toml`; every key: `uv run aicad help project`. [Back to the README](../../README.md#documentation)

```
my-enclosure/
  project.toml      # the default process and material, the printer ([fdm]), fits, materials
  parts/
    enclosure.py    # one top-level part or assembly per file; imports between them from the root: from parts.pcb import Pcb
    pcb.py
  out/              # renders and exports (gitignore it)
  .aicad/cache/     # the build cache (gitignore it)
```

A file that defines several parts names the one to build with `__main_part__ = Enclosure`, or the target picks one: `parts/enclosure.py:Lid`. A helper module of shared part classes under `parts/` sets `__main_part__ = None`: `aicad test` skips it, and its classes are still built by name (`parts/shared.py:Bracket`) or imported.

The project root is on Python's path, not `parts/`: one part file imports another by its path from the root, `from parts.pcb import Pcb` (`from pcb import Pcb` is an `import-error` that names this form).

**Process.** aicad does not assume 3D printing. `project.toml` sets the project's default process under `[project]`: `fdm` (printing), `sls` (powder sintering), `cnc` (machining) or `none`. Without one, a project with a `[printer]` (or `[fdm]`) section is `fdm`, and anything else, including no `project.toml`, is `none`. Only `fdm` has lints so far.

```toml
[project]
process = "fdm"
material = "petg"

[fdm]                  # the printer; [printer] is its old name
min_wall = "1.2mm"
build_volume = ["220mm", "220mm", "250mm"]

[fits]                 # allowances: hole to a printed hole spec; clearance() adds clearance; fit(d, "press") press
hole = "0.2mm"
clearance = "0.3mm"
press = "-0.1mm"

[materials.fr4]        # add to, or override, the built-in materials
density = "1.85g/cm3"
```
