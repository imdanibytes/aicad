# W5 wiring to the pin: plan (2026-10-28)

Spec: `docs/superpowers/specs/2026-10-28-aicad-w5-wiring-design.md`. Branch `claude/project-thread-vlu8l5`.
OCCT IDs 500-509 are this thread's (pure Python: none expected).

## Tasks

1. **Pins.** `aicad.core.pins` (`Pin`, the roles, `level`, `firmware`, `source`; `bad-pin` refusals naming the
   field), `Part.port(..., pins=, isolated=)`, forwarded ports keeping their child's pins, pins derived from a port's
   `Power` (labelled assumed), the agreement rules (Power against pins, a socket's poles against the pins), the
   internal commons. Exported from `aicad`. Tests `tests/parts/test_w5_pins.py`, fuzz `tests/test_fuzz_w5_pins.py`.
2. **Landing.** `aicad.parts.landing` (pure): the matched pairing (spec §2, rules 1 to 3, in core order, a stock
   lead's own pins), the declared `Cable(wiring=, spare=)` with its refusals (`bad-wiring`, at the cable's line), the
   DC pair, bridges, junction pins. One landing per cable per build, kept as the circuit walk is. Tests
   `test_w5_landing.py`, fuzz (symmetric under swapping the ends; a core lands on at most one pin set per end).
3. **Nets and `wiring_ok`.** `aicad.parts.nets` (union-find over `(port, pin)`), `aicad.parts.wiring`
   (`wiring_ok`, its rules `landed`, `cores`, `polarity`, `levels`, `reference`, `firmware`), the measure in the
   kernel beside `electrics` (dispatch in `kernel.measure`, siblings in `check_cache._siblings`), `electrics_ok`'s
   `rated` gaining derived pins and unpublished levels, the diagnostics codes in the main spec §4.2. Tests with a
   bed of small machines (`tests/parts/w5_bed.py`), each seeded fault of criterion 1; fuzz (nets a partition).
4. **The catalogue.** Pins with sources on the supplies, drivers (the DM556T manual's §2.1, §3.1, §3.2: retrieved
   2026-10-28 from the LinuxCNC forum's and stepperonline.co.uk's copies), boards (the DLC32's from its pin sheet and
   schematic; firmware names from FluidNC's own DLC32 config, fetched with WebFetch, else from the schematic's IO
   numbers, labelled so), switches, motors' leads, spindles, speed controllers, mains parts, igus core colours. Tests
   per row.
5. **wiring.md and the harness.** `aicad.kernel.cable_export` and the fab pack: the cable tables, the per-part
   terminal tables, the harness's real connections and bridges. A test reading `wiring.md` and the harness against
   each other.
6. **The wiring diagram.** `aicad drawing --wiring` (block boxes in columns by stage, destination labels), SVG and
   PDF by the drawing module's writer, in the fab pack's `drawings/`. Its test reads the diagram's labels against
   `wiring.md` (criterion 3).
7. **FluidNC and commissioning.** `aicad.fab.controller`: real pins and modifiers, spindle and probe blocks, the
   README's commissioning section.
8. **The router and the plotter.** Pins on the router's own parts (the converter, the mains box), `wiring_ok(self)`,
   any `wiring=` needed, its first failures in the docstring; the plotter likewise. The fab pack built and read.
9. **Discovery.** `aicad help wiring`, `docs/guide/electrics.md` (a wiring section with a built example), the MCP
   reference, the skills, `--find wiring`.
10. **Review, after-probe, close-out.** A whole-branch review and its fix batches; the router's renders in
    `/mnt/project-files/renders/w5/` with what is still missing; the full suite in the cloud env; the spec's Outcome,
    §10, the roadmap, CLAUDE.md; merge to master.

Tasks 1 to 3 are in order; 4 runs beside 2 and 3 once 1 lands; 5 to 7 after 3; 8 after 4 to 7.

## Budget

Pure Python over the records: the landing and nets are linear in cores. The router's cold build within 3% of master.
