# Open core: aicad as general-purpose engineering (design)

**Date:** 2026-11-19. **Status:** approved by Daniel (2026-11-19 00:08, "i think this is good"); O1 next.
**Thread:** "Open aicad's core for general-purpose engineering". **OCCT block:** 730-739.
**Read against:** master 57253c1, fact-checked by an independent review. The review copy is the Claude Doc
https://claude.ai/artifact/4bUQ8waFAYRBRU3f5ysHCD; this file is the source of truth from here on.
**Gap analysis that led here:** https://claude.ai/artifact/BpWZkUJpPFQ2zGqq8BnsbJ (Daniel, 2026-11-18: "the idea is to
make this general purpose modeling, not a cnc maker", then "general-purpose engineering").

## 1. Goal

aicad should engineer any kind of object: geometry, analysis, verification and fabrication. Today a new **kind of
check** plugs in as a kit with no core edits (thermal, growth, rf, vibration, cabinet, brand). But a new **way of making
things**, a new **material property**, a new **part role** or a new **project setting** still means editing the core.
The core also still holds one domain's vocabulary: a CNC machine's parts and traits.

This milestone makes the core a small, domain-free engine. Every domain (printing, machining, wood, sheet metal,
mechanisms, CNC) becomes a kit that declares what it adds through one contract.

**Done means:**

1. A test kit adds a process (with a feature, a lint, a drawing note and a settings section), a material, a material
   property, a part trait and a catalog part, and it lands with **zero core edits**. That test kit uses every hook a
   real process uses, not just the easy ones.
2. Every example's outputs are identical before and after: build results, the whole fab pack (BOM, hole tables, CAM
   notes, drawings), STEP colours and help text.
3. A word ratchet (extending `tests/architecture/test_cnc_out_of_core.py`) shows no domain vocabulary or process names
   in the core.

**Not in scope:** new engineering capability, such as solid FEA or STEP import. Those come next and build on this.
Behaviour stays as it is. Only where things live and how they are declared changes.

**No shims, no deprecations** (Daniel, 2026-11-19: "it's a personal project rn, we can do whatever we want. no need for
deprecations"). Each move updates every caller, example and test in the same step and deletes the old path.

## 2. What is closed today

| Seam | Today | Problem |
|---|---|---|
| Processes | `process.PROCESSES` is a fixed 16. Adding one edits `process.py`, `lints.py` (all 77 lint infos live there), `profile.py` (its settings reader) and `diagnostics.py` (allowable error codes). | A resin printer, a concrete pour or a PCB fab can't be added from a kit. |
| Process packages wired in by name | Sheet, rib and draft features are declared in `core/` and applied in `kernel/feature_apply.py:1347-1358`. `drawing/kernel/drawing.py:302,409-415` imports the tube, cast, gear and timber drawing notes; `drawing_flat.py:24-26` the sheet unfold. `kernel/fab_bom.py:375` reads timber nails. `_build.py:54-55` calls cnc and wood lint internals. `hole/kernel/hole_edge.py:261,482,529,624` uses cnc lints' private helpers. `profile.py:459,1049,1145` imports cnc, wood and cut validators. | The registry looks open, but a real process needs a dozen core edits. |
| Hand-kept lists | `diagnostics.py:100-125` lists weld, framing, flex and wood codes. `kernel/fab_export.py:158` `KIT_PACKS` names the CNC kit. `kernel/xcaf.py:71` colours `"self"` as cnc. `replies.py:1127` and `fab/cam.py:57` branch on process names (`cam.py` tests `"sla"`, not a process). | Every new kit edits these. |
| Process defaults | The project default process is already `none` and every example names its own. But `hole/spec.py:305` and `thread/spec.py:392,396,440` default to `process="fdm"` and are called without one (361 calls in tests, `cards/arca.py:10`). The mech kit reads the *project's* process instead of the part's (`kits/mech/spec.py:479`, `parts.py:495`, `rack.py:191`, `worm.py:384`, `planetary.py:398`): a latent bug. | Printing is still the silent assumption in holes and threads. |
| Settings | `Profile` is one flat dataclass of 57 fields; each process's reader and validators are in `profile.py`; 86 call sites read the flat names, the core included (`profile.cnc_tolerance` in `fab_export.py:631,715` and drawings). | A kit can't own its `[section]`. |
| Materials | `process.MATERIALS`: 74 names, density only. About 25 files hold other material-keyed data: `structure.data` `PRINTED`/`METAL` (typed objects read by 15 `mechanical_of` callers and 14 `isinstance` checks), `supply.py:24-26`, sheet, wood, timber, `flex_rules.py`, fluid, cabinet, cnc, weld, mech, composite, thermal, growth, and `MaterialProperty` for kit keys. | No one place answers "what is this material". Values repeat. |
| Pseudo-materials | 19 effective densities (`stepper_motor`, `spindle_*`, `extrusion_*`, `servo`, ...). The `extrusion_*` names also key 6063's stiffness (`structure/data.py:279-291`). | Part masses posing as materials. |
| Traits | `traits.TRAITS`, a closed 31, many machine roles. | A kit's parts can't declare a role the checks understand. |
| Catalog | `aicad.parts`: about 29 real modules (steppers, drag chains, a CNC board, tires, LEGO among the fasteners) and 27 "moved to" shims. | The core is still partly a machine-parts shop. |
| Electrics and cables | `aicad.electrics` (9.8k lines), `aicad.cables` (13.1k), `core/power.py`, `core/pins.py`; the core imports electrics in 32 files. Inputs default to grbl's pull-up (`electrics/circuits.py:36-43`). | Deeply woven in (4.7). |
| Flexible bodies | Drag chains re-solved in five core sweep modules (`kernel/chains.py`). | Should be one hook. |

Already open: analysis kits (`AnalysisKit`, `analysis/builtin/<kit>.kit` files, `[project] kits`), kit help
(`help.toml`), the catalog's discovery of kit part classes, `MaterialProperty`. This design generalises those.

## 3. Precedents

- FreeCAD 1.0 materials (remembered, not read: the wiki refuses automated fetches): property sets are named models,
  physical or appearance, with stable ids; a material declares the models it implements and can inherit; FEM asks for a
  model.
- yapCAD's material schema (https://yapcad.readthedocs.io/en/latest/_sources/material_schema_spec.md.txt, read):
  `{value, unit}` properties, typed provenance (standard, vendor, tested, custom), `extends:`, process setpoints in a
  `manufacturing` block; temperature-dependent and anisotropic values only planned.
- pytest/pluggy and Python entry points: one plugin contract, discovered from installed packages, conflicts caught at
  registration.

aicad takes models, inheritance and provenance; keeps its own bands and per-process data.

## 4. Design

### 4.1 The core, defined

The core is what every object needs, whatever its domain: geometry, the kernel and OpenCascade work; parts,
assemblies, ports, joints and references; units; the registries and contracts here; the check, lint and diagnostic
machinery; the analysis backbone and facet store; the generic engineering every domain shares (the frame and plate
solvers, `holds_ok`, `stiffness_ok`, sweeps and clearances, mass properties); joining every process uses (holes,
threads, fasteners, fits); outputs (build, render, drawing, export, the fab pack's shell); the agent surface (CLI, MCP,
help, the catalog engine). Everything else is a kit. Rule of thumb: **if a bracket wouldn't need it, it isn't core.**

### 4.2 One kit contract

`AnalysisKit` becomes `Kit` (`aicad.kit`, a pure core module with the registry), one flat declaration per kit; each
step adds its sections' fields, each checked and merged by a handler of its own (`aicad.kit.SECTIONS`; O1 has the
analysis one, `aicad.analysis.kits`). Flat rather than grouped (`analysis=...`): one level shorter for an agent to
write. As landed in O1, with the fields O2-O5 add commented:

```python
KIT = register(Kit(
    name="wood",
    module=__name__,
    summary="solid-wood joinery: ...",
    requires=("mech",),                # kits it builds on (the kits whose packages it imports)
    parts="aicad.kits.wood.parts",     # catalog part classes (None: the kit's own module)
    # the analysis section (today's AnalysisKit fields, flat): facets, shapes, entities, fallbacks, plugins, stored,
    # views, model, solvers, readers, codes, properties (was materials), tables, asking
    # O2: processes=(WOOD, TIMBER, BOARD),   Process entries with their hooks (4.3)
    # O3: settings=(WoodSettings,),          [wood] in project.toml (4.4)
    # O4: material_data=(WHITE_OAK, ...),    materials it adds or values it gives (4.5); properties= its own (4.5)
    # O5: traits=(),                         part roles it adds (4.6)
    # O5: rows=("module:ITEMS",), kinds=(),  catalogue rows it sells and their kinds (4.7); rank= where they rank
))
```

- **Ownership:** every name (a kit's, process, settings section, property, a material's value for a property, trait,
  code, facet, feature) has one owner; registration refuses a clash and names both owners.
- **Names:** today's `AnalysisKit.materials` holds `MaterialProperty` objects; in `Kit` that field is `properties`.
  `AnalysisKit` goes: the existing kits are rewritten as `Kit` in O1.
- **Discovery:** `aicad/builtin_kits/<name>.kit` files (one per kit, named for it, holding its module's name),
  `[project] kits` as today, plus an `aicad.kits` entry-point group for installed packages (`<name> = "<module>"`).
- **Laziness:** kernel functions stay `"module:function"` strings.
- **Dependencies.** Kits already import each other (cnc, fluid, composite, weld -> mech; sewn -> weld); the cycles,
  mech -> cnc (E7's old-name shims, gone in O1 T2) and mech -> weld (`mech.stands` reading tubes, now by their `tube`
  trait), are gone. A `Kit` declares `requires=`: the registry loads requirements first, refuses a
  missing one by name ("cnc needs mech") and a cycle; a project listing a kit gets its requirements; an installed kit
  package states them as Python package dependencies; an architecture test fails when a kit imports a kit it doesn't
  declare. Analyses stay loosely coupled through facet names (thermal and growth need not require each other).

### 4.3 Processes

`Process` keeps its 16 fields and gains the hooks real processes use; each replaces a by-name import or branch:

| Hook | Replaces |
|---|---|
| `lints`: lint infos and allowable error codes | its rows in `lints.py`, `diagnostics.py`'s hand lists |
| `features`: feature classes with their apply functions | sheet features in `core/sheet.py`, `Rib`, `Draft`, `Layup` wired in `feature_apply.py` |
| `drawing`: notes for a part's sheet, and an extra view (a flat pattern) | the tube, cast, gear, timber and sheet imports in `drawing/` |
| `bom`: rows or words it adds | timber nails in `fab_bom.py` |
| `build`: a wrapper round a build (a cache it stores, parts held flat) | the cnc and wood calls in `_build.py` |
| `holes`, `threads`: allowance, teardrop and roof, modelled or cosmetic, clearance | the `"fdm"` branches in `hole/` and `thread/` |
| `plate`: whether `hole-edge` reads its parts as plates | `hole_edge.PLATE_PROCESSES` |
| `pack`: its fab-pack folder (today `fab_module`) and kit packs | `fab_export.KIT_PACKS` |
| `settings`: its settings class (4.4) | flat `Profile` fields and readers |

Shared lint helpers move to `kernel/lint_common.py`. `process` becomes a required keyword on the hole and thread
methods that default to FDM; the mech kit reads `process_of(part)`; the anonymous material stays PLA's density. The 16
processes are declared by their kits (FDM and SLS in `kits.fdm`, the rest from `aicad.processes.*`, which become kit
packages). The core keeps only `none`.

**Landed in O2** (2026-11-19, plan `docs/superpowers/plans/2026-11-19-aicad-open-core-o2-plan.md`). `Kit` gained
`processes=` (its `Process` entries), `packs=` (a kit's own fab-pack folders, not a process's: the cnc kit's
`controller/`, was `fab_export.KIT_PACKS`) and `warnings=` (codes its checks warn with: the weld kit's `weld-acute`),
merged by the process section's handler, `aicad.process_kits`: a kind, a lint code or an export format has one owner,
a clash refused naming both kits. `aicad.process.PROCESSES` holds only `none` in its source and is read through
`processes()`; `aicad.lints.LINTS` holds the core's lints (`hole-edge`, the printing lints) and merges each process's
`lint_infos`. `src/aicad/processes/` is gone. Where each kind went:

| Kit | Kinds |
|---|---|
| `kits.fdm` | `fdm`, `sls` |
| `kits.machining` (new) | `cnc`, `turn`, `gear` |
| `kits.cast` (new), `kits.mould` (new), `kits.sheet` (new), `kits.cut` (new) | `cast`, `mould`, `sheet`, `cut` |
| `kits.framing` | `timber`, `board` |
| `kits.wood`, `kits.weld`, `kits.sewn`, `kits.composite` | `wood`, `tube`, `sewn`, `wound` |

The hooks as landed (`aicad.process.Process`'s docstring is the reference): `lints`/`lints_module`/`lint_infos`
(the rows of `lints.py`; `diagnostics.allowable()` and `allowable_errors()` read `errors` and the registry, so
`diagnostics.py`'s hand lists are gone), `scopable`, `errors`; `features` (`("module:Class", "module:function")`:
the sheet features as `sheet.Flange`, `sheet.Louvres`, ... and `mould.Rib`, `mould.Mould`, `mould.Parting` left
`aicad`'s top level; `Layup` and `Draft` stay core); `drawing` (a part's sheet notes and the features they cover:
tube, cast, gear, timber), `view` (an extra view: sheet's flat), `bom` (rows: timber's nails), `blank`, `build` (a
context round a build's lints: cnc's stored findings, wood's boards held flat), `plate` (was
`hole_edge.PLATE_PROCESSES`), `pack` (was `fab_module`), `exports` (`aicad export --format flat`), `in_house`
(`kernel/xcaf.py`'s `"self"` colour), `part_check`, `places`, `print_pose` (`export --each` and `render --print`: cnc's
STEP as modelled), `turned` (`hole-edge`'s bore on a lathe's axis: turn, gear), `unlisted_holes` (a tube's bore and
vents listed by `welds.md`), `reach` (an `aicad.process.CutterReach`: the ratio and holder `kernel/cnc_brep.py` reads a
body's pockets and setups by, the machining kit's Hubs 4 x and Ø16 holder; a process with none, and a bought part cut
in-house, read with the in-house process's: `process.reach_of`). The CNC lints' helpers `hole_edge` uses moved to
`kernel/lint_common.py`; guillotine nesting to the wood kit (`kits.wood.guillotine`, the framing kit's sheets nest on
it too). The fix batch: every process's `drawing` hook is asked of every part, each keeping its own guard (a `tube`
part's notes whatever its process); a kit's export format is refused where it is the core's or another kit's, and
`aicad export --help` lists the kits' formats; one process is `in_house`; a lint's `either` (its allow on any feature
it flags covers it: `mould-inside-corner`) in place of the core's branch on that code. A check that holds a part flat says so itself
(`Declaration.held_flat`), not by the wood kit's class. Not in O2, as planned: `holes`/`threads` hooks and the
`"fdm"` defaults, the settings readers (O3). The toy kit (`tests/kits_toy/pottery`) adds `slipcast` from the tests
with no core edit: a `slip-wall` lint, a `FootRing` feature, a kiln drawing note, BOM words and rows and a fab-pack
file. `tests/architecture/test_process_names_out_of_core.py` holds the ratchet: no kind of a registered kit read as a
process (compared with, defaulted, keyed or tabled where code says `process`) and no path into a process's kit in the
core, but its commented allowances, nearly all O3's.

### 4.4 Settings

A kit declares a settings class per `project.toml` section: typed fields with defaults, units, validators and help.
`Profile` keeps `[project]`, `[fits]`, `[drawing]`, `[materials]` and holds the rest as `profile.settings("cnc")`. All
86 callers move to the new spelling in the same step and the flat names are deleted. `aicad help project` is generated
from the declarations.

**Landed in O3** (2026-11-20, plan `docs/superpowers/plans/2026-11-20-aicad-open-core-o3-plan.md`).

- *The contract* (`aicad.settings`, its docstring the reference). A section is a frozen dataclass subclassing
  `Settings`: `section` (its `[name]`), `help` (the help page's header), `unknown_key` (optional words an unknown key is
  refused in), `invalid()` (a check across fields: `[fdm]`'s layer height at most its nozzle), and each field a
  `setting(default, shown, help, unit=, check=, read=, values=, checked=)`. One generic reader, `Settings.read(table,
  filename)`, reads each key by its unit (`"length"`, `"angle"`, `"force"`) or its own reader and refuses an unknown
  key or a bad value as `bad-profile` naming `section.key`; every value is checked once, as the class is made, read
  from a file or made in code. `checked=False` keeps a key out of the checks' cache keys (`[cnc] tolerance`). A field
  read while a part records is noted as `section.key`, as a `Profile` field is, so a part's cache key holds it.
- *Sections per kit* (`Kit(settings=...)`, merged by `aicad.settings_kits`; a section has one owner, a clash refused
  naming both kits, and one name: the old `[printer]` is gone, every project and fixture writes `[fdm]`): the fdm
  kit's `[fdm]` and `[sls]`, the machining kit's `[cnc]`, the cast, mould, sheet, cut, sewn and wood kits' `[cast]`,
  `[mould]`, `[sheet]`, `[cut]`, `[sewn]`, `[wood]`, the framing kit's `[timber]` and `[board]`; a project kit's own
  (`[project] kits`, imported before any section is read), and the toy kit's `[slipcast]` from the tests, read by its
  `slip-wall` lint, its notes, BOM and pack. `Process.settings` names its kit's section. A kit reloaded (`register`
  replacing it) leaves earlier profiles working: a section's settings of the earlier class are made again as the new.
- *The core's sections* (`aicad.settings.CORE`): `[project]`, `[drawing]`, `[fits]`, `[materials]`, `[material]`,
  `[cache]`, `[catalog]`, read by `aicad.profile` and refused to a kit. `Profile`'s fields are exactly theirs plus
  `sections`; every kit key is read as `profile.settings("cnc").cutter` (a ratchet,
  `tests/architecture/test_profile_flat_names.py`, keeps the flat names gone). An unknown section is refused in one
  wording wherever it is named. `aicad help project` writes each kit's section from its declaration.
- *The default process* is the kit's: `Process.default_when_given` (the fdm kit's `fdm`) is the project's process
  where its section is given and `[project] process` is not; one process at most.
- *Holes and threads* (§4.3's hooks): `Process.holes` (`HoleRules`: `allowance`, `teardrop`, `roof`) and
  `Process.threads` (`ThreadRules`: `modelled`, `printed`) say how a process makes them beyond their nominal sizes; the
  fdm kit's `fdm` sets them all, every other process none. `process=` is a required keyword on a free-standing hole or
  thread spec's methods (`HoleSpec.resolve`, `explain(process=)`, ...); a hole on a part resolves for that part's
  process. `Process.extruded` marks fused filament (`load-across-layers`, a section's walls and infill, a gear's top
  land and module floor).
- *Gears*: `GearSpec.checks`/`RackSpec.checks` take `part=` or `process=`; `Mesh.checks`, `WormPair.checks` and
  `Planetary.checks` take `parts=` (a part per gear) or `process=`, each gear held to its own process's rules, never
  the project's; `Planetary.options(..., process=)` names the process its search is for.
- *The process-name ratchet* is at zero for processes: the core reads no process kind and imports no process's kit
  but for its non-process names (`fdm.split`, the weld kit's joints, the composite kit's glue-ups, the wood kit as the
  reference's example). `cables.clip_rules`' tapped hole reads `Process.tapping` (the machining kit's Hubs relief and
  wall, the in-house process's for a host of any other) and `supply.family_of` reads `Process.families`.

### 4.5 Materials

Callers read typed objects (`Printed`, `Metal`), and printed data is per material and process (coupons along and
across layers), not a bulk value a process transforms. So: a registry first, a richer model later.

Phase one (this milestone): `Property` (name, unit, meaning, owner; the core owns density, E, G, Poisson's ratio,
yield, ultimate strength, elongation, expansion, conductivity, specific heat, resistivity, max service temperature;
kits own the rest; today's `MaterialProperty` promoted). `Material` (name, family, optional `extends=`, sourced values
with optional bands). Per-process data: a value for (material, process), which is how `PRINTED` is expressed.
`mechanical_of` keeps returning the same `Printed`/`Metal` objects, built from the registry. Models: named property
sets a check requires (`elastic`, `strength`, `thermal`, `expansion`); a material lacking one is refused naming the
missing property and the `project.toml` lines that would add it. Contributions owned per (material, property).
`[materials.<name>]` takes any declared property and `extends=`. The ~25 files' material data move into owning kits,
values unchanged.

After this milestone: reconciling disagreeing values in its own commit against frozen goldens; directional and
temperature-dependent values when a check needs them (solid FEA will); bought parts carrying their own mass in place of
the pseudo-materials (keeping `extrusion_*` until frame members have a real mass and 6063 a stiffness of its own).

**Landed in O4** (plan `docs/superpowers/plans/2026-11-20-aicad-open-core-o4-plan.md`; values unchanged, goldens
identical):

- *The API.* `aicad.materials` (pure): `Property(name, unit, meaning, owner, parse=, default=, example=, sourced=)`
  (`sourced`: its readers cite each value's source, so a kit's value without one is refused at registration);
  `Value(number, unit, source, band)`; `Material(name, family, extends=, values=, process_values=)`;
  `Values(material, values, process_values)` (values given to another owner's material); `Model(name, properties,
  optional=, build=)`. Lookups, each taking `project=` (a project's materials laid over the registry): `material`,
  `value(name, property, process=None)` (per process, then the material's own, then along `extends`), `model` (refused
  naming the missing properties and the `[materials.<name>]` lines, each in its unit), `missing`, `density`, `names`,
  `known`, `chain`, `processes_of`, `given`, `owner`, `properties`, `models`; `generation()` (read after the kits load)
  for a reader's cache. A kit's section is `Kit(properties=, models=, materials=, material_values=)`, checked by
  `aicad.material_kits` against the core's merged index: one owner per property, model, material and value (per
  material, process, property), refused naming both owners; each value in its property's unit, on a registered
  material and process, sourced where its property says.
- *Readers.* `aicad.process`: `material_of`, `material_density`, `material_names`, `mechanical_of`,
  `project_materials(profile)` and `material_value(part, profile, property)`. `aicad.structure.data.material(name,
  process, project)` builds a `Metal` (family `metal`, or extending one, with E and yield) and leaves a per-process
  object to the model that builds it (`Model.build`, `"module:function"` of `(name, values)`): the fdm kit's `printed`
  builds the `Printed` its checks read, so the core names no kit's model or property (`per_process`, `figure`); the 15
  callers and 14 `isinstance` checks are unchanged, one object per material and value while the registry is.
- *Project materials.* `[materials.<name>]` takes any declared property (a number in its unit, or the number and its
  unit; `density` as before; a property a kit parses, as the analysis kits' expansion and conductivity, by its parser,
  kept in `Profile.material_props` so the check cache keys it per check) and `extends`; an unknown key is refused
  naming the declared ones, an `extends` cycle (through built-ins too) or unknown material by line. `Profile.materials` holds a `Material` per
  entry (family `project`, each value sourced to its line); a built-in of the name keeps its family and every value
  the project does not give.
- *Ownership by family.* The core (`aicad.materials.core`): the properties above and `elastic`, `strength`,
  `thermal`, `expansion`; the plastics (pla, petg, abs, asa, pa, pa_wet, nylon, pa12), the metals (the aluminiums,
  steels, stainless, titanium, grey iron, copper, brass, carbide), FR-4, rubber; the metals' E, yield and G.
  `aicad.materials.pseudo`: the catalogue's effective densities, family `pseudo`, until O5 splits it. fdm: the
  across-layer and heat properties, the `printed` model, every printed coupon per (material, `fdm`). wood: the species
  and their movement (`shrinkage_radial`, `shrinkage_tangential`). framing: strength-class timber and sheet goods,
  `rho_k`, `fv_k`. mould: the elastomer compounds. composite: plies and fibres. sewn: canvas. growth: the built-ins'
  expansion and its own `expansion_along`. thermal: their conductivity and its own `emissivity`. rf: `permittivity`
  and `permittivity_tc` (no built-in values: a project gives them).
- *Moved* (T1 to T3): `process.MATERIALS` (densities), `structure.data.PRINTED`/`METAL`, the growth kit's expansion
  and the thermal kit's conductivity and emissivity (name-pattern tables become explicit values; the unregistered
  names still read by `LIKE`), the wood kit's species movement, the framing kit's ρk and f_v,k, the spring wire
  densities.
- *Stayed*, with why: tables that are not a property of a material alone (a supplier's stock list, a process setting,
  a cutter's feeds by material, a fastener's pull-out in a print, `structure.data.capacity`); a curve the registry has
  no value kind for (`flex_rules.FATIGUE`, printed PETG's S-N points); a kit's own figure that disagrees with another
  owner's value of the same property, kept beside its check until the reconciling commit (below); `drive_data.E_STEEL`.
  The ratchet `tests/architecture/test_materials_out_of_core.py` holds the core to no material-keyed numeric table
  (a dict, nested or with tuple keys or splats, a `dict(...)` of keywords, a tuple of pairs) but `flex_rules.FATIGUE`,
  `structure.data.capacity` and the device catalogue's inductive sensors' reduction factors by target, each allowance
  with its reason.
- *Disagreements to reconcile later* (each kit reads its own, so values stay unchanged; one commit against frozen
  goldens settles each): ultimate strength of `steel` 400MPa (fluid `ENDURANCE`, sheet `UTS`) against 360MPa (mech
  `stands.F_U`); `stainless_316` 515 (fluid) / 520 (stands) / 580 (sheet); `brass` 330 (fluid) against 350 (sheet);
  `steel_4130`'s sources differ between the weld kit's and `stands`' tensile strength and the core's E and yield;
  `nbr` is of family `elastomer` but not in the mould kit's `ELASTOMERS`;
  `drive_data.E_STEEL` carries its own source beside the core's steel modulus.
  *Settled 2026-12-03* (roadmap 4.0): each metal's `ultimate_strength` is the core's, paired with its yield (steel
  400, ASTM A36; stainless_316 515, ASTM A240; brass 330; 4130 670; S355 490; 6061 310), read by every kit; the mould
  kit reads an elastomer by family; `E_STEEL` gone. Details in the roadmap's §4.0.
- *Toy kit.* The pottery kit adds `firing_shrinkage` (sourced, unit 1), a `fired` model and a `stoneware` clay body,
  read by its `slip-wall` lint (a fired wall is cast wider by it); a project's `[materials.porcelain] extends =
  "stoneware"` gives its own.
- *The project's values everywhere.* A project's own value of a material wins at each step of the chain, over a
  kit's per-process value too (`[materials.pla] modulus` over the fdm kit's coupon, under any process; a material
  extending PLA takes it). Every kit reader reads the project's layer: with a profile, `project_materials(profile)`
  (the wood kit's lints and fab pack, the growth and thermal readers, `material_property`, which also follows
  `extends` to a project's value or a default table); without one, the running build's (`process.active_project()`:
  `wood.species`, the framing kit's ρk and f_v,k, `stands`' metal). The registry's and `structure.data`'s caches keep
  at most `LAYERS` (64) project layers.
- *Carry-overs.* Per-process values in `[materials.<name>]` (a project's own printed coupons) wait for a syntax.
  `help.json.gz` re-recorded for the materials page's properties and models and the project page's
  `[materials.<name>]` lines.

### 4.6 Traits

`Trait` becomes a registry kits add to. The core keeps `seal`, `spring`, `foot`, `section`, `cable`, `belt` and the
flexible body. Machine roles (`rail`, `carriage`, `ball-screw`, `ball-nut`, `screw-support`, `drive`, `cutter`,
`tool-holder`, `cable-carrier`, `slotted`, `slot-nut`) move to `mech` and `cnc`. A generic check needing a kit's role
asks the registry by capability ("any trait declaring `guide`").

**Landed in O5** (plan `docs/superpowers/plans/2026-11-21-aicad-open-core-o5-plan.md`, T1):

- *The API.* `aicad.traits`: `Trait(name, means, provides="", capabilities=frozenset())`; `CAPABILITIES`, what a
  generic check asks for (`rail-track`, `rail-runner`, `screw-track`, `screw-runner`, `thrust-support`,
  `drive-train`, `guide-rod`, `rod-runner`, `t-slot`, `slot-clamp`, `slot-bracket`, `hanging-flange`, `rigid-block`,
  `mesh-axis`, `meshes`, `goes-with-shaft`, `stock-bore`, `tube-member`); `TRAITS` the merged registry (the core's
  `CORE`, then each kit's in load order); `has(part, name)` for a core trait, `capable(part, *capabilities)` for a
  kit's role, `declaring`, `capabilities_of`, `owner`. A kit's section is `Kit(traits=...)`, checked by
  `aicad.trait_kits`: one owner per trait name (a kit's that the core or another kit has is refused naming both);
  each capability one of `CAPABILITIES`. `aicad help traits` (`aicad.traits_help`) lists the core's, then each kit's
  under its name, then the capabilities, each trait with the catalogue classes that declare it.
- *Kept in the core*, each read by a core check that is not a machine role: `motor`, `lead`, `dc-motor` (the cables'
  and electrics' loads and stock leads, core until milestone B), `section` (a member's section), `foot`, `seal`,
  `spring`, `belt`, `cable`, `sheath`, `clip`, `cable-carrier` (with drag chains, T3's), `member` (the flexible body).
- *Moved:* the mech kit (`aicad.kits.mech.mech_traits`): `rod`, `bushing`, `rail`, `carriage`, `ball-screw`,
  `ball-nut`, `screw-support`, `drive`, `flange-nut`, `gear`, `key`, `teeth`; the cnc kit
  (`aicad.kits.cnc.cnc_traits`): `slotted`, `slot-nut`, `bracket`, `cutter`, `tool-holder`; the weld kit: `tube`.
- *Readers.* The stiffness loop, holds, part states, the build order, lints, the fab cuts, evaluate, loads,
  connections, overlaps, the cables' clips and spans, drawings and `mech.stands` ask by capability, so a kit's own
  trait declaring one is read alike. The ratchet `tests/architecture/test_traits_out_of_core.py` holds the core to no
  kit trait's name.
- *Toy kit.* The pottery kit's `kiln-shelf` trait (a `rigid-block`) on its `KilnShelfPost`.

### 4.7 Catalog, flexible bodies, electrics

- Catalog: `aicad.parts` keeps fasteners, inserts, pins, washers and nuts. Motion parts to `kits.mech`, CNC and frame
  parts to `kits.cnc`, tires to the tire kit, LEGO to its example. Old import paths deleted.
- Flexible bodies: one core hook, "re-solve this part at each sweep pose", for belts, cables, sheaths and drag chains;
  drag chains move to the cnc kit.
- Electrics deferred: electrics and cables are 23k lines the core imports in 32 files, and ports carry `power=`,
  `pins=`, `isolated=`, `common=`. This milestone moves only the device and mains catalogues and the grbl pull-up
  default into kits. Where electrics and cables live is decided with milestone B (designed boards).

**Landed in O5** (plan `docs/superpowers/plans/2026-11-21-aicad-open-core-o5-plan.md`, T2; the flexible-body hook,
drag chains and the electrics catalogues are T3's, below):

- *The API.* A kit's catalogue section is `Kit(rows=("module:ITEMS", ...), kinds=(Kind(...), ...))`, checked by
  `aicad.catalog_kits`: `rows` lists of catalogue rows read on first use by `aicad.catalog_search.all_items` after the
  core's, in the kits' load order (`kit_rows()`, `module_of(row)`: the module a row is imported from); `kinds`
  (`aicad.catalog_kinds.Kind(name, query, own)`: the query that finds it, how to declare one of your own) merged into
  `catalog_kinds.KINDS`, one owner per kind (a core kind, `KIND_QUERIES`, or another kit's refused naming both). A
  row says it is imported from its kit (`from aicad.kits.mech import NEMA17`), a refused name says whose catalogue it
  searched ("the mech kit has ..."), and `aicad.library` lists a kit's rows from its module and its part classes from
  its `__all__` as before.
- *Kept in `aicad.parts`:* the joining hardware (fasteners, nuts, washers, sleeves, rivets, pins, clinch nuts and
  standoffs, thread-forming screws, circlips, seals, shims, plugs), the tools that reach a screw (`HexKey`,
  `Screwdriver`, `SetScrew`), feet (`Foot`, `foot_data`, read by the core's stance checks) and, until milestone B, the cables,
  clips, sockets and the electrics' checks.
- *Moved to the mech kit* (`aicad.kits.mech.catalogue`, its names on `aicad.kits.mech`): steppers, DC motors and
  servos, couplers, lead screws and flange nuts, rods, linear bearings, shaft supports, bearing blocks, rails and
  carriages, ball bearings and pillow blocks, GT2 pulleys, idlers and belts, ball screws, ball nuts and end supports,
  and their data (`data`, `drive_data`, `screw_data`, `stock_data`, `dc_motor_data`); `aicad help screws`.
- *Moved to the cnc kit* (`aicad.kits.cnc`): T-slot extrusions, T-nuts and brackets (`frame`, `frame_data`, its
  traced outlines), controller boards (`boards`, `board_data`: the MKS DLC32, the EiBotBoard, the Uno, the SKR Mini),
  beside its spindles, collets and end mills.
- *Moved to the examples:* tires (`examples/tire/lib/tires.py`), LEGO (`examples/lego/lib/lego.py`); a test reads
  them through `tests.helpers.example_lib`.
- *Pseudo-materials* move with their parts as `Kit(materials=...)`, family `pseudo` (`aicad.materials.pseudo`'s
  `pseudo` and `fitted` make them): the mech kit's `stepper_motor`, `rolling_bearing`, `gt2_belt`, `servo`,
  `servo_mg90s`; the cnc kit's `spindle_*` and `extrusion_*`. The core keeps `pcb_assembly` (the electrics' boxed
  modules).
- *Generic in the core:* a T-nut is a catalogue row of kind `t-nut` (the clips' screwed mounts read its `free` depth),
  a board a row of kind `board` (`wiring_ok`), a stepper's loss a row of kind `motor` (the electrics kit), an
  extrusion's end tap its spec's `tap_depth`, a ball screw's fixed end its journal's thread (the fab cuts). The core
  still imports the mech kit's catalogue where `tests/architecture/test_kit_requires.py` records it (`hole.make`: the
  belt clamp's GT2 belt and a bearing's shoulder; `structure_measured`, `sweep_bands`).
- *Ratchets.* The CNC-word ratchet's catalogue allowances are 0 (`aicad.parts`, its data, `catalog_kinds`,
  `replies`, `materials.pseudo`, `access`).

**Landed in O5 T3** (plan `docs/superpowers/plans/2026-11-21-aicad-open-core-o5-plan.md`, branch `o5-t3`, merged
over T2):

- The flexible-body hook: a part class declares `flexible = Flexible("module:Class", rolled=..., swept=...)`
  (`aicad.flexible`, pure; the field is in `aicad.core.part_fields`). Its re-solver is an
  `aicad.kernel.flexible_body.FlexibleBody`: a held body (`solve`, `unit`, `holders`, `shared`) is re-solved where
  its holders' moves put it when its check lists it; a rolled body (`place`, `unit_at`, `travel`, and the optional
  `measured`, `rests`, `apart`, `lift`, `resting`, `hint`, `rest_words`, `lines`) where a motion's `Roll` puts it,
  every one below a sweep's node. `Belt` (`kernel.belts.BeltBody`), `Cable` (`cables.kernel.solve.CableBody`) and any
  `member`-trait part (`flexible.MEMBER`, `kernel.member_body.MemberBody`) are held; `Sheath` is `swept=False` (its
  member cables stand for it); the drag chain is rolled. A `Flexible` is checked when declared: a rolled or held body
  names its re-solver as `"module:Class"` (only `swept=False` has none), a rolled one is swept. The five sweep
  modules (`sweep`, `sweep_bands`, `sweep_bounds`, `grid`, `base`) and `static`, `check_cache`, the cables' solve and
  the mech kit's `Slide` ask the hook, never a class: the core names no drag chain. A held body's pieces a sweep
  leaves out of a pair (`FlexibleBody.cleared`: a cable's spans its clear reads, a member's seated items) and a
  member's unit are its re-solver's; `_Bands.members` are the bodies whose re-solver is `flexible.MEMBER`, and a held
  body records its ends at a pose in `_Bands.ends`.
- *Carry-over (the hook covers part of the core):* the sweep's per-kind bounds still name their kinds. A member's
  (`_Bands.far`, its capsule's lower bound; `_Bands.member_rate` and `band_scale`, its bisection share;
  `sweep_bounds.refine_scale`, its planar `member_scale`) read `_Bands.members` and the member ends a `MemberBody`
  records; a cable's (`sweep_bounds.cable_gap`, its centre lines' lower bound; `sweep`'s cable reads at `_is_cable`;
  `grid`'s bent cables; `static`'s chain and clip cables) read the `cable` trait and the cable's solve. Each is a
  candidate `FlexibleBody` hook (`far`, `rate`, `gap`), moved when a kit's flexible body needs one.
- Drag chains moved to the cnc kit: `cnc.DragChain`, `cnc.SlotPort`, `cnc.ChainEnvelope` (`kits/cnc/chains.py`), the
  rows `cnc.CHAINS`, `cnc.IGUS_08_CHAINS`, `cnc.CHAIN_10X15`, `cnc.ChainSpec`, `cnc.drag_chain()`
  (`kits/cnc/chain_data.py`, sold by the kit's `Kit(rows=...)`, its kind `drag_chain` a `cnc_kinds` `Kind`), and the
  re-solver `kits/cnc/kernel/chain_body.py` (`ChainBody`: its place, unit, envelope, tray and mount proofs, bounds,
  hints and grid lines; `TRAY_LIFT`).
- The grbl pull-up left the core: a signal input draws its port's `Power.signal("in", amps=)`, else its
  controller's pull-up, which a kit declares for a board by name (`aicad.electrics.pull_ups.declare`, read for the
  input's part, the circuit's source's, else, where neither is a controller board, the model's controller board: a
  kit declares its board spec types with `pull_ups.controllers`, the cnc kit's `BoardSpec`, so an Arduino's input
  never reads grbl's figure off an MKS DLC32 elsewhere), else nothing: the load is named "not given" and its cables
  are fit-checked at no current, in one line naming both ways to give it (`Power.signal("in", amps=)` on the input's
  board, or `Cable(..., current=)`). The cnc kit declares grbl's 5mA for the MKS DLC32 (`kits/cnc/pull_up.py`); the
  router's 8 signal loads (its governor's control and its converter's pwm by the model's board) read it as before. A
  chain-mate counts toward a chain's grouping over a signal's 5mA (`cable_lengths.GROUPING_AMPS`, W3 Decision 7,
  unchanged), and a signal cable with no pull-up given never does; the thermal reader reads such a cable's heat as
  0W (its 5mA read ~0W before), never a missing heat.
- The device and mains catalogues went to a new kit, `aicad.kits.devices` (general devices: the router, the plotter,
  the mouse and the cabinet kit use them): `LimitSwitch`, `PowerSupply`, `StepperDriver`, `SpeedController` and the
  mains side's parts with their rows (`device_catalogue`, `mains_catalogue`, sold by `Kit(rows=..., rank="wiring")`;
  their kinds, `limit_switch` to `contactor`, the kit's `devices_kinds`). The mech, cnc, cabinet and electrics kits
  require it. The core keeps the sockets (`electrics.device_sockets`, sold by `aicad.parts`) and the pins of a device
  whose maker names none (`electrics.device_pins`: `lead_pins`, `servo_pins`, `dc_pair_pins`); its checks and help
  read the kit's rows through the catalog (`catalog_search.rows(kind)`, every kit's `Kit.rows` through the
  registry), a limit switch by its spec's kind.
- `Kit(rank=)` (the catalogue section, `aicad.catalog_kits.RANKS`): where a kit's rows rank in a search, whose order
  is the catalogue's. `"parts"` (the default: the mech kit's motors, the cnc kit's spindles, boards and chains) come
  right after the catalog's own items; `"wiring"` (the devices kit's) after the core's cables, clips and sockets, as
  when they were all `aicad.parts`': `aicad catalog motor`, `spindle`, `controller`, `servo`, `t8`, `chain`,
  `switch`, `supply` and `fuse` list as they did at a6f1093 (the DC motors aside, which T2 moved up with the mech
  kit's rows).

### 4.8 Help and docs

`aicad help` lists core topics first, then kits grouped by kit. The hand-edited lists (diagnostic codes, MCP
resources, the kit-contract test's list, the examples list) are generated from the registry.

### 4.9 Kits we could make

Toy kit (O1 to O5, in the tests, never in `src`): `pottery`, clay fired in a kiln: a process with a `[pottery]`
section (firing shrinkage), a min-wall lint, a feature, a kiln drawing note, a `stoneware` material with a
fired-strength property, a `kiln-shelf` trait, one catalog part (a kiln shelf post). It grows a section at each step.
As landed in O2 the process is `slipcast` (slip poured into a plaster mould), its lint `slip-wall`, its feature a
`FootRing`.

Real kits after O6, one thread each: resin printing (the O6 after-probe), folded packaging (first pick: furthest from
anything aicad does), laser-cut sheet goods, injection moulding, concrete and formwork, ceramics for real, PCB
fabrication (leads into milestone B), optics.

### 4.10 Engineering kits

Analysis kits, as thermal, growth, rf and vibration: solid stress (FEA), more heat-transfer models (conduction,
radiation, forced air, warm-up), aerodynamics (drag by shape, panel method, CFD as an external solver), fluid networks,
dynamics (only on Daniel's say), tolerance stack-ups, fatigue and life, magnetics, acoustics, cost.

What they need from the contract: two models of the same physics (one writer per scope already; add running both and
comparing); a core mesh view on the backbone; a kit's own heavy dependencies, refused by name when missing; fields as
well as numbers, drawable by `render --field`; a stated validity range, refused outside it. First pick: solid FEA
(linear static, then first modes); a small aerodynamics kit second.

## 5. Steps

Each step merges on its own with the affected tests green and every golden identical.

| Step | What | Done when |
|---|---|---|
| O1 | Goldens of every example (build JSON, the whole fab pack, drawings, STEP colours, help). The `Kit` contract (sections, ownership, `requires=`, entry points). Existing kits rewritten as `Kit`; old shims removed. The toy-kit meta test, skipped per section until it lands. | Goldens recorded; every kit registers as `Kit`; no shim modules left. |
| O2 | Process hooks; shared lint helpers to `lint_common`; the 16 processes declared by their kits; hand-kept lists generated. | Toy kit adds a process with a feature, lint and drawing note; no process name in the core outside its kit. |
| O3 | Settings classes, every caller moved; `process` required on hole and thread methods; mech reads the part's process. | Toy kit adds a settings section; no flat setting names remain; the `"fdm"` ratchet is 0 in the core. |
| O4 | Materials phase one. | Toy kit adds a property and a material; goldens identical. |
| O5 | Traits registry, catalog split, flexible-body hook, electrics catalogues out. | Toy kit adds a trait; the CNC-word ratchet's catalog allowances are gone. |
| O6 | Help regrouped, roadmap rewritten (router back-cast retired as north star, a set of reference objects across classes), after-probe. | A fresh agent adds a resin-printing kit and builds a part with it, no core edit; cost recorded. |

## 6. Risks

- Hooks that look complete but aren't: the toy kit exercises every hook; the after-probe adds a real process.
- Churn against parallel threads: O2 to O5 run one at a time with no other core-touching thread open.
- No shims, no deprecations: each move updates every caller and deletes the old path.
- Over-generalising: the contract only gets fields an existing kit needs today.
- Test time: registry steps select most of the suite (about an hour on the cloud box).

## Outcome

Closed 2026-11-21. O1 to O6 merged to master one at a time (O1 0ea1fb0b, O2 01acf094, O3 047575cc, O4 bd267d52, O5
df7e682b, O6 this merge), each with every example golden identical; the help golden was re-recorded only where the
diff was order, a moved name or a new topic, each diff read. The "Landed in" notes under §4.3 to §4.7 say what moved
where. O6 added:

- `aicad help` with the core's topics first, then each kit's under the kit's name; the hand-kept lists (the MCP
  resources, the diagnostic codes, through `Kit(warnings=, stops=)`, the audit's kit list, the examples list) made
  from the registries, held by `tests/architecture/test_generated_lists.py`.
- `docs/superpowers/roadmap.md`: general-purpose engineering measured on eight reference objects across classes;
  the router back-cast retired as the north star.
- The after-probe (`docs/superpowers/practice/2026-11-22-open-core-after-probe.md`): a fresh agent, reading only the
  help, CLAUDE.md, the guides and the source, added a resin-printing kit as a project kit (a process with three lints,
  a settings section, a material, a fab-pack page and a help topic) and built, checked and exported a hollow part
  with it, with no edit under `src/`, in about 68 tool calls and 6 minutes. Its two findings that needed the core
  were fixed here: the build cache keys a project kit's source (`cache.kit_sources`), and `aicad help` and
  `aicad mcp serve` load the project's kits (`help --root`). `docs/guide/kits.md` and `aicad help kits` now teach
  the contract, and the lint helpers a kit needs are public (`lint_common.diag`, `flags_of`, `tight_bounds`).
- Two real flaws found by fuzz runs on the way: `thermal.network` depended on link order and its bands missed peaks
  between grid points; a may-miss cut was skipped against the larger part's noise, leaving a weld tab's sliver.

OCCT block 730-739: none used.

Carry-overs are in `docs/superpowers/roadmap.md` §5 (material value reconciliation, per-process project material
values, the sweep's per-kind bounds, the core's remaining mech-catalogue imports, electrics and cables in the core,
the internal code field, the `machines` topic's wording, the after-probe's cam and BOM text, drain holes, render
colour and a one-file kit's import path). Not done here: making Hypothesis's `ci` profile independent of what else
the process imported (some fuzz failures show only in a large run), and a full suite on theaiserver this milestone.
