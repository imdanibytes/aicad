# Open core O4 plan: materials phase one

Spec: `docs/superpowers/specs/2026-11-19-aicad-open-core-design.md` §2 ("Materials", "Pseudo-materials"), §4.5, §5 row
O4. OCCT block 730-739. Branch `claude/project-thread-4hwpxp`. Master at start: 047575c.

Rules as before: no shims, aliases or deprecations; every caller moves and the old name is deleted. **Values
unchanged**: every number a check reads stays what it is today, even where two files disagree (reconciling them is a
later commit against frozen goldens). The goldens (`tests/test_open_core_golden.py`) stay identical; `help.json.gz`
may be re-recorded only for order or a moved name, diff in the report. Affected tests while working; goldens per task.

**Ownership** (decided here): the core owns the properties the spec lists (density, E, G, Poisson's ratio, yield,
ultimate strength, elongation, expansion, conductivity, specific heat, resistivity, max service temperature) and the
materials every process shares (structural metals, the common plastics the anonymous material and fasteners use);
each kit owns the materials of its domain (woods and wood species data: wood; strength-class timber and sheet goods:
framing; elastomer compounds: mould; fibres and composites: composite; printing data per (material, process): fdm) and
any property only its checks read. The pseudo-materials of the `aicad.parts` catalog (stepper, spindle, extrusion,
servo, bearing, belt, board densities) stay with the catalog until O5 splits it, as materials of family `pseudo`
(marked, so O5 can find them).

## T1. The registry

- `aicad.materials` (core, pure): `Property(name, unit, meaning, owner)`; `Material(name, family, extends=None,
  values={property: Value}, process_values={(process, property): Value})` where `Value` carries the number, its unit,
  its source and an optional band; `Model(name, properties)` (`elastic`, `strength`, `thermal`, `expansion`, and any a
  kit declares). Lookups: `material(name)`, `value(name, property, process=None)` (the per-process value first, then
  the material's, then its `extends` chain), `model(name, model_name)` refusing a missing property by name and with
  the `project.toml` lines that would add it.
- `Kit.properties` holds `Property` (today's `MaterialProperty` promoted: every kit using it moves); new
  `Kit.materials` (materials it adds) and `Kit.material_values` (values it gives another owner's material, owned per
  (material, property)). A section handler (`aicad.material_kits`) checks ownership like O2/O3's handlers.
- `aicad.process.MATERIALS` and `material_density`/`material_names` read the registry; the densities move into the
  owners' declarations, values unchanged.

## T2. `mechanical_of` from the registry

`aicad.structure.data`'s `PRINTED`/`METAL` tables become registry values (`PRINTED` as per-(material, process)
values), and `mechanical_of` builds the same `Printed`/`Metal` objects from them, so its 15 callers and 14
`isinstance` checks are unchanged. A test compares every material's `mechanical_of` before and after field by field.

## T3. The other material data into its owners

The ~25 files of material-keyed data (`supply.py`, sheet, wood, timber, `flex_rules.py`, fluid, cabinet, cnc, weld,
mech, composite, thermal, growth, ...): each value that is a property of a material becomes a registry value owned by
its kit (or the core), read through `value(...)`/`model(...)`; tables that are not material properties (a supplier's
stock list, a process setting) stay where they are. Report the list: moved, stayed (and why).

## T4. Project materials, the toy kit, ratchets, docs

- `[materials.<name>]` in `project.toml` takes any declared property (by its name and unit) and `extends=`; an
  unknown property is refused naming the declared ones.
- The pottery kit adds a property (e.g. `firing_shrinkage`) and a material (a stoneware clay body) read by its lint;
  the toy's material and property tests unskipped.
- A ratchet: no material-keyed dict of property values in the core outside `aicad.materials`' own declarations (AST:
  a module-level dict keyed by material names with numeric values).
- A Hypothesis fuzz test: registry lookups through `extends` chains and per-process values; ownership clashes refused
  naming both owners.
- Docs: spec §4.5 "Landed in O4"; guides and skills on materials; `aicad help materials` (or the project page)
  generated from the registry.

## Review and merge

A reviewer per task, fix batches re-reviewed, affected tests, goldens, merge `--no-ff` to master, push.
