# Skills

The skills: how a kind of object is conventionally made, the Check items a build lists, and how to read them from the CLI and over MCP. [Back to the README](../../README.md#documentation)

A skill says how a kind of object is conventionally made and how to model it that way in aicad: when to use it, its steps, and a short **Check** list to answer before calling the design done. Its resources hold the detail (decision tables, numbers with their sources or labelled typical, and what a request sounds like in a non-expert's words), and its example is an aicad project that CI builds. Skills use the Agent Skills format and live in the package, `src/aicad/skills/<name>/`.

```sh
uv run aicad skill                                     # the index: each skill, what it matches, when to use it
uv run aicad skill designing-an-object                 # one skill's SKILL.md
uv run aicad skill designing-an-object resources/FILE  # one of its resources
uv run aicad skill designing-an-object --example       # its example project
uv run aicad help frames                               # how u, v and n are chosen, for placing anything
```

A build lists the skills that apply to it (by process, material, kit, hardware, a tool, a loaded port or a lint it raised), and why, with each skill's Check items, after the counts line and the rows under it, and in its JSON `"skills"`:

```
skills: designing-an-object, designing-for-fdm, fitting-parts, mounting-and-bracing (aicad skill NAME, aicad://skills/NAME)
check designing-an-object (every build):
  [ ] intake: The part file's docstring records the purpose, ...
check designing-for-fdm (process fdm):
  [ ] orientation: The docstring says which face lies on the bed and why, ...
check fitting-parts (hardware bolt on wall_bracket.fixings):
  [ ] from-mating-part: Every hole and opening is sized from its mating part: a hole spec (hole.clearance, hole.insert, hole.pilot, hole.bore, hole.panel; aicad help holes), clearance(), fit() or a Plug, never a bare round number.
check mounting-and-bracing (load across wall_bracket.wall; load across wall_bracket.fixings):
  [ ] arm-under-shelf: A bracket's or hook's arm carries the shelf or the hung thing on its flat top face, ...
```

Once you have read them, `aicad build --no-skills` (MCP `skills=false`) leaves the block out of the text; the JSON keeps `"skills"`.

Over MCP the skills are resources: `aicad://skills` (the index), `aicad://skills/<name>` (its `SKILL.md`), `aicad://skills/<name>/resources/<file>` and `aicad://skills/<name>/example`. Two prompts start the work: `design` (an object, and optionally its process and material: read and follow `designing-an-object`) and `review-structure` (a part file: check it against the Check items of the skills its build lists, without editing). A package can ship more skills through an `aicad.skills` entry point, and `AICAD_SKILL_DIRS` adds directories.

The skills are `designing-an-object` (the workflow, every build), `building-mechanisms` (bought-in motion parts from `aicad.parts`, every motion over its range, drives, springs, balance and stiffness, every screw's reach), `building-a-cnc-machine` (a machine that moves a tool: a router's or a plotter's travel, its cut, its tip, its feet, homing and controller), `making-joints` (wood joints with the kit; carcasses, frames and tables), `mounting-and-bracing` (loads, brackets, hooks, hanging), `fitting-parts` (holes from the mating part: screws, inserts, bearings, plugs), `housing-electronics` (a board in a printed case), `designing-for-fdm` (every printed part: orientation, overhangs, round and pointed tops, walls), `machining-parts` (every CNC part: stock, setups, corners, holes, fits) and `working-to-a-standard` (a part made to a published standard: listed when a part follows a spec card or names one, otherwise read it by name). The M2c design guides still work, unchanged, but are deprecated: their content has moved into these skills, and they are removed in M3. `aicad guide` lists them and `aicad guide woodwork-casework` prints one; over MCP they are `aicad://guides` and `aicad://guides/<name>`.
