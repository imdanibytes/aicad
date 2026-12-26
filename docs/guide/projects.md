# A project

A project's layout, `__main_part__`, imports between part files, the default process and `project.toml`; every key: `uv run aicad help project`. [Back to the guide](README.md)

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

**Process.** aicad does not assume 3D printing. `project.toml` sets the project's default process under `[project]`: `fdm` (printing), `sls` (powder sintering), `sla` ([resin](resin.md)), `cnc` (machining), any other kit's (`sheet`, `cut`, `wood`, ...: `uv run aicad help project` lists them) or `none`. Without one, a project with an `[fdm]` section is `fdm` (the fdm kit makes its process the default where its section is given), and anything else, including no `project.toml`, is `none`.

**Sections.** `[project]`, `[surroundings]`, `[fits]`, `[drawing]`, `[material]`, `[materials.<name>]`, `[cache]` and `[catalog]` are the core's. Every other section is a kit's: the fdm kit's `[fdm]` and `[sls]`, the resin kit's `[sla]`, the machining kit's `[cnc]`, the framing kit's `[timber]` and `[board]`, the cast, mould, sheet, cut, wood and sewn kits' `[cast]`, `[mould]`, `[sheet]`, `[cut]`, `[wood]` and `[sewn]`, and a project kit's own (`[project] kits = [...]`, [Writing a kit](kits.md)). A kit declares each as a settings class, so every section is read, refused (`bad-profile` naming `section.key`) and shown on `aicad help project` the same way; code reads one as `profile.settings("fdm").min_wall` (`aicad.profile.active_profile()` in a part's build), never as a flat `profile.min_wall`.

```toml
[project]
process = "fdm"
material = "petg"

[fdm]                  # the printer (the fdm kit's section)
min_wall = "1.2mm"
build_volume = ["220mm", "220mm", "250mm"]

[fits]                 # allowances: hole to a printed hole spec; clearance() adds clearance; fit(d, "press") press
hole = "0.2mm"
clearance = "0.3mm"
press = "-0.1mm"

[materials.fr4]        # add to the built-in materials, or give your values of one (any declared property)
density = "1.85g/cm3"
```
