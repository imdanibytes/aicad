# The aicad guide

The guide's pages in reading order: the first part, the two classes everything is made of, modelling, then the kits that make machines, and last the tools and how to extend aicad. Each page links back here. [Back to the README](../../README.md)

## Start here

- [Getting started](getting-started.md): install, a first part and a first assembly, build, render, measure and export, and using aicad from Claude Code.
- [A part](parts.md): a `Part` class, its typed params with units, `build()` and `checks()`, the hardware catalogue, and what a build prints.
- [An assembly](assemblies.md): placing children with `.at()`, `joint()` and `attach()`, the checks between them, ports, sub-assemblies and face frames.
- [A project](projects.md): a project's layout, `__main_part__`, imports between part files, and `project.toml`.
- [Processes and materials](materials.md): each part's process and material, what a mixed build lints, and the built-in materials.
- [The examples](examples.md): every example project, what it shows, the skills it follows and its renders.

## Modelling

- [Modelling](modelling.md): sketches, operations, datums, patterns, joints, loads and measuring, with a Gridfinity foot as a ruled loft.
- [The feature reference](features.md): every feature, sketch and datum with its roles and keys, and the default-pose frames.
- [Layout](layout.md): `Stack` levels, `xyz()` points, what measures and checks take, and a part's print direction.
- [Holes](holes.md): `hole.clearance`, `tapped`, `pilot`, `insert`, `bore` and `panel`, sized for the part's process.
- [Resin printing](resin.md): `process = "sla"`, your own printer and resins in `project.toml`, what is checked, and which way up to print.
- [Slicing printed parts](slicing.md): a printed part sliced for your printer by PrusaSlicer, supports and all, and the file checked.
- [Parts made in several steps](steps.md): a casting that is machined, a shaft turned then ground: `machined()`, `cored()`, allowances, and what the checks, the fab pack and the hole table read.
- [Threads](threads.md): modelled screw threads, `threads_mate`, and wrench flats.

## Mechanisms and machines

- [Bought-in parts and mechanisms](bought-parts.md): the mech kit's motors, couplers, screws, rods and bearings, the joining hardware, a slide's stroke and every screw's reach.
- [Gears](gears.md): planetary, helical, worm and rack drives and trains, proved to mesh and turn.
- [Belts and drives](belts-and-drives.md): GT2 belts, sizing the motor, rod sag and a servo pen lift.
- [Frame strength](frame-strength.md): `holds_ok()`, a printed frame's loads checked as a frame of beams, and `fdm.split`.
- [Ball screws and a router](router.md): ball-screw axes, spindles and cutters, the cut force, the working area and the feet.
- [Aerodynamics](aerodynamics.md): wings, fins and round bodies in the air, and whether a rocket flies straight.
- [Propellers](propellers.md): a drone's propeller worked out from its thrust, and checked for lift, motor current and blade strength.
- [Cable runs](cables.md): a machine's cables through drag chains and clips, checked, cut to length and drawn as a harness.
- [A whole system](systems.md): rooms, liquids and rules that have no shape, what passes between things, the situations a design must live through and the limits it holds to.
- [Electrics](electrics.md): supplies, drivers and switches, power on ports, the current through every link, and the wiring to the pin.

## Outputs and tools

- [The fab pack](fab.md): `aicad export --format fab`, the BOM, a file per made part, hole tables, the cut list and a verified build order.
- [Skills](skills.md): the design skills, the Check items a build lists, and reading them from the CLI and over MCP.
- [The CLI](cli.md): every command and the options they share, and the spec cards.
- [Use with Claude Code](claude-code.md): the plugin, the MCP server, and its tools, resources and prompts.

## Extending and contributing

- [Kits, facets and cards](extending.md): how aicad's engineering knowledge is packaged, how analyses share values, and a standard of your own.
- [Writing a kit](kits.md): a kit's `Kit(...)` declaration, its processes, settings, materials and checks, with a fired-clay kit worked through.
- [Writing docs](writing-docs.md): the documentation standards for guide pages, docstrings, kit help, example headers and specs.
- [This repository](repository.md): the source tree and running the tests.
