# aicad: the analysis layer (facets on one backbone, plugins in dependency order)

**Date:** 2026-11-15. **Status:** draft spec. The direction is approved: the owner asked for a backbone with plugins that declare their reads and writes, and said no pure blackboard. **Evidence:** `docs/superpowers/research/2026-11-15-multiphysics-coupling.md` (cited below as R§n). This spec builds on the mechanism engine spec (`2026-11-14-aicad-mechanism-engine-design.md`, E1-E8, merged). The code it plugs into:
- `aicad.mechanism.Mech`;
- `check_cache.py`;
- `kernel/check_pool.py`;
- `kernel/measure/base.py`'s per-run `circuits_for` memo;
- the deferred-check path (`build_order`, F1);
- `checks.Input` provenance.

## 1. Why

aicad checks one discipline at a time, and each check carries its own copy of the physics around it:
- `cables_ok(ambient=40)` takes the room temperature as a plain number;
- the printed-material allowables read `service_temp`, a class attribute that defaults to 25°C (`process.service_temp_of`);
- `stiffness_ok` reads moduli from fixed tables;
- the W3 electrics know the current in every cable, but nothing turns that current into heat.

So no check can answer questions like "does the driver bay reach 70°C, and does that open the gap at the lid?" or "does the board's antenna detune when the case warms?". Today an agent would have to wire each pair of checks to each other by hand. The mechanism engine went through the same thing with motions: 45 `isinstance` tests that wired each consumer to each motion kind (engine spec §1).

The research reaches one answer across OpenMDAO, GEMSEO, preCICE, MOOSE, FMI and Ansys (R§1, comparison table):
- each analysis declares its inputs and outputs;
- a separate scheduler orders them;
- loops are named on purpose and solved to a tolerance;
- one-way coupling is the default.

A pure blackboard adds opportunistic control. That would make results depend on the order things fired, and the cache could not prove what a result read (R§5, "On the blackboard"). In aicad the opportunistic role already belongs to the agent, which reads replies and picks the next query. Two blackboard ideas are kept: one shared store anyone can read, and provenance on every entry.

## 2. The target

```
checks:   *_ok queries that read facets          (temps_ok, gap_hot_ok, detune_ok, mode_ok; and cables_ok, holds, stiffness_ok via fallbacks)
plugins:  pure solve(view) -> facet values       (electrics.losses, thermal.network, thermal.growth, rf.patch, structure.modes)
layer:    facet registry · scheduler (DAG + coupling groups) · facet store (cache, early cutoff, provenance)
backbone: the evaluated tree's entities (parts, ports, cables, members, coordinates) + Mech + materials + circuits
```

### 2.1 The backbone

R§5.1 makes the `Mechanism` the backbone. In code, though, `Mech(assembly, motions)` exists only for the motions a check names: with no motions, `Mech.still` is `()`. A case with a board in it has no motions, but it does have a thermal network. So the backbone here is a thin `analysis.Backbone`, built once per run, like `circuits_for` (`memo("backbone")`). It has four parts:

- **Entities with stable keys**, all strings derived from paths so that they are stable across builds and hashable:
  - `Part("x.driver")`: a leaf unit, with a pattern instance given as `"posts[3]"`;
  - `PortKey("x.carriage.tool")`;
  - `CableKey("cables.x_motor")`;
  - `MemberKey("arm:spring")`;
  - `CoordKey("x_pos")`.
- **Views, each lazy:**
  - `mech(motions)`: the engine's `Mech`;
  - `circuits`: W3's `Circuits`;
  - `mass`: `MassReader`;
  - `contacts`: the connection graph's contact patches and areas, from `kernel/connections.py`;
  - `exposed_area(part)`;
  - `material(part)`: density, and the new thermal fields from §2.6.
- **Purity.** The backbone reader lives in `analysis/kernel/`. Plugins see only a `View`, which is pure data. Like the mechanism, `aicad.analysis` never imports OCP or `aicad.kernel`, and an architecture test ratchets this.

### 2.2 Facets

A facet is a named, unit-carrying value per entity, following R§5.2.

```python
@dataclass(frozen=True)
class Facet:            # the registry entry, one module: aicad/analysis/facets.py
    name: str           # "temperature"
    per: tuple          # some of "part", "port", "cable", "member", "coordinate", "antenna", "structure" (P1: a tuple,
                        # since temperature is given per part and per cable)
    unit: str           # the one canonical unit: "°C", "W", "Ω", "mm", "Hz", "1" (strain)
    shape: str = "scalar"   # "scalar" | "vec3" (a port's shift, in the checking part's axes)
    mapping: str = "consistent"  # "consistent" (temperature, shift) | "conservative" (heat, force): R§1 preCICE, R§2
    fallback: str | None = None  # the declared writer used when no requested plugin writes it, or None
    tol: float = 0.0    # equality tolerance, used only when the facet is a coupled output (§2.5)
    version: int = 1
```

- **One writer.** Each facet has exactly one writer in a run. This is OpenMDAO's promotion rule (R§1). A second writer is refused at declaration time with `facet-two-writers`, which names both source lines.
  - A *fallback* writer (`declared`) is not a second writer. It is used only when no requested plugin writes the facet. For example, `temperature` falls back to `service_temp` for parts and to `ambient` for cables. This is what keeps every existing result identical (§2.6).
- **One canonical unit per facet.** OpenMDAO converts units at each connection. That is not needed here, because the writer is aicad code and the registry is the only vocabulary.
  - The units module has no temperature dimension: aicad keeps temperatures as plain °C, like `service_temp` and `ambient`. So `°C` and `K` (a difference) are registry units.
  - Adding a temperature dimension to `core/units.py` is an open question (§5).
  - At write time the scheduler checks that every value is finite and that every key is a real entity. Units are checked by name.
- **A value** is `FacetValue(values: Mapping[key, float | tuple], writer, inputs_digest, assumed: tuple[Input, ...])`. `assumed` reuses `checks.Input` and its provenance words (`measured`, `derived`, `declared`, `datasheet`, `typical`).
- **Fields.** When a plugin keeps its own discretisation (a later FE thermal model, or a full-wave RF solver as an external adapter, R§3), it writes a `Field` (points and values) together with a `Map` back to keys of the declared `mapping` kind:
  - consistent maps reproduce a constant field;
  - conservative maps preserve the total.

  Every `Map` ships two self-tests that run on registration: a constant field round-trips, and a total is conserved. This is the STOP team's first lesson (R§2, pitfall 1). No step below needs a Field. The rule is fixed now so that the first plugin to need one cannot skip it.
- **Versioning.** The facet `version` and the plugin `version` are both in every cache key (§2.5). Changing a facet's meaning means bumping its version, never redefining it silently.

### 2.3 The plugin contract and the user's spelling

The contract follows R§5.3.

```python
class Plugin(Protocol):
    name: str                  # "thermal.network"
    version: int
    reads: tuple[str | Coupled, ...]   # facet names; Coupled("temperature", why="...") marks a declared back edge
    writes: tuple[str, ...]
    def solve(self, view: View, setup: "Analysis") -> dict[str, FacetValue]: ...   # pure: no state, no I/O
```

*As built in P1:* the view is `FacetView` (a public `View` already exists in `cables.kernel.span_measured`, and
public class names are unique), a plugin also carries `source` (the line refusals name), and `solve(view)` takes no
`setup`: a plugin is a frozen dataclass whose fields are its setup, held and compared by value.

- `View` exposes the backbone's entities and the facets the plugin reads, and nothing else. Reading an undeclared facet raises `undeclared-read`, so the cache can trust a plugin's `reads`.
- `setup` is the user's `Analysis` declaration, held by value.
- `assumed` inputs are returned inside each `FacetValue`.

An analysis is a declaration yielded from `checks()`. Its own result line is the analysis report: what was solved, the iterations, and what was assumed. It is **deferred**, as `build_order` is (F1): it is declared on every build but measured only by `aicad analyse`, by `--only thermal`, or by the fab pack. Checks that read its facets name it through `depends_on`, so the check cache keys them on the analysis's settings by value. This is the existing mechanism.

```python
from aicad import thermal, mm, W, MHz
from aicad.kits import rf

class Case(Assembly):
    def checks(self):
        yield thermal.network(ambient=30, convection=thermal.FREE_AIR)  # nodes: the leaf parts; heat from the circuits
        yield thermal.source(self.board.regulator, 1.2 * W)             # a stated heat, where no loss figure exists
        yield thermal.temps_ok(self.board, below=85)                    # °C, a band: pass / fail / straddle
        yield thermal.growth(anchor=self.base)                          # writes strain[part], shift[port]
        yield thermal.gap_hot_ok(self.lid.lip, self.body.rim, at_least=0.2 * mm)  # the cold gap less the hot shifts
        yield rf.patch(self.board.antenna, f0=2440 * MHz, eps_r=4.4)
        yield rf.detune_ok(self.board.antenna, within=20 * MHz)
```

Scoping rules:
- An analysis covers the checking part's subtree.
- A reader uses the nearest enclosing analysis that writes the facet, which matches the check cache's subtree key.
- Two analyses writing one facet in the same `checks()` are refused (one writer).

`MHz` and `GHz` are new unit constants on the existing `frequency` dimension.

### 2.4 The scheduler and coupling groups

The scheduler follows R§5.4, R§1 (OpenMDAO auto_order, NLBGS, preCICE, MOOSE) and R§2.

1. **Building the graph.** The requested plugins are the analyses the selected checks depend on. The scheduler adds the writers of their reads transitively, choosing a fallback where nothing writes a facet. The graph has plugins as nodes and facets as edges.
2. **Strongly connected components (Tarjan), then a topological order.** Ties are broken by plugin name, never by listing order. This order independence is fuzz-tested.
3. **Each SCC larger than one node is a coupling group.**
   - If any edge in it is an undeclared back edge, the group is refused with `analysis-loop`, naming the cycle, as in "electrics.resistance -> electrics.losses -> thermal.network -> electrics.resistance". The fix is to declare it with `Coupled(..., why=)`.
   - The group is solved as one Gauss-Seidel over the whole SCC, never as chained pairs. preCICE warns that chained pairwise implicit couplings can be unstable (R§1, pitfall 2).
4. **The iteration** acts on the vector x of the group's coupled facets:
   - each sweep runs the members in their order and gives x̃ = G(x) and the residual r = x̃ − x;
   - Aitken relaxation updates ω_k = −ω_{k−1}·(r_{k−1}·(r_k − r_{k−1}))/|r_k − r_{k−1}|², with ω₀ = 0.5 clamped to [0.05, 1], then x ← x + ω_k·r;
   - it has converged when max|r_i| ≤ tol_i for every coupled facet. The default for `temperature` is 0.01 K (assumed).
5. **The cap is 50 sweeps (assumed).** If the residual grows on three sweeps in a row, the group stops early and is reported as diverging. Either way the analysis line **fails** with `analysis-unconverged`, giving the group, the sweeps, the last three residuals and the facet and key with the largest residual. Every reader of the group's facets then fails with the same code. A reader never sees a half-solved value. COMSOL also stops at its cap (R§2), but aicad stops loudly.
6. **The report.** A converged group adds "coupled: electrics.resistance ⇄ thermal.network, 6 sweeps, residual 0.004K" to its analysis line.
7. **One-way is the default** (R§2, Ansys). A two-way read exists only where a plugin declares `Coupled` and the user's setup asks for it. For example, `electrics.resistance(at="temperature")` makes the loop, while the default `at=20` does not.

### 2.5 Caching, early cutoff and provenance

This follows R§4 and R§5.5.

- **In a run:** a `memo("facets")` keyed by plugin name and setup, so twenty `temps_ok` share one solve.
- **Across runs: the facet store**, `.aicad/facets/`, using `solve_store`'s format: atomic `.npz` files with `allow_pickle=False`, the same LRU and `aicad cache` listing. It is a constructive trace (R§4).
  - The entry key is a sha256 over aicad's version and source digest (`cache._versions`), the plugin's name and version, its setup by value (`check_cache._canon`), and the digest of each facet it reads, or of each backbone view it reads, such as the contact graph or the circuits.
  - The entry holds the written values, their digest, the assumptions, and the values the coupled inputs had.
- **Early cutoff.** A plugin's key uses its inputs' *value* digests, never the upstream plugins' keys. If thermal re-solves to the same temperatures, `rf.patch`'s key is unchanged and it replays.
- **Tolerance.** Coupled facets are left out of the exact hash. They are compared within each facet's `tol` against the stored values on lookup. This is GEMSEO's tolerance cache (R§4, pitfall 4). Exact floats would never hit inside a loop.
- **The check cache is unchanged.** A reader check is keyed as today: the checking node's subtree, its declaration, and its `depends_on` analysis declarations by value. So it re-measures whenever the subtree changes. That stays sound because the expensive part, the solve, replays from the facet store.
- **User code.** User code still runs only through `_Watch`. A user-written plugin is user code, so its readers are never stored. That is the existing rule, and it means third-party plugins work but do not cache until they ship in a kit.
- **Check pool.** The parent runs the scheduler before `_spread` whenever a selected check reads a facet, and stores the results. Workers then hit the facet store and never re-solve.
- **Provenance.** Every reader appends the assumptions of the facets it read to `CheckResult.inputs`, as in "h = 10 W/m²K (typical: free air)" or "contact conductance board–standoff 2000 W/m²K (assumed)". Boglietti's review flags these parameters as the main error source in lumped thermal models (R§3, pitfall 3).

### 2.6 Existing checks become facet readers, with identical results

- `cables_ok`'s `current` rule now reads `temperature[cable]`. Its fallback writer gives the `ambient=` argument, so the number and the words are the same. With a `thermal.network` requested, the cable's own solved temperature is used instead, and the reply says so.
- `service_temp_of` callers (printed-material allowables: `holds_ok`, `belt_ok`'s frame rule; and the clip and span
  rules' hosts, through `kernel.connections.service_temp`, the one place that called it) read `temperature[part]`.
  (As built in P1: creep does not read a temperature; it is a week's clamp loss per material.) The fallback is `service_temp`, else 25°C, with the provenance words `service_temp_of` already returns.
- `stiffness_ok` reads `modulus[part]`. The fallback is `structure.data`'s table value. The first mode is unchanged until P8.
- Clearance checks (`gap`, `no_interference`, `turns_ok`) keep measuring cold B-rep geometry. Hot clearance is a **new** check (`thermal.gap_hot_ok`), which reads the cold gap and adds the shifts of `shift[port]` along the gap's normal. No B-rep is rebuilt hot.
- Material data gains `conductivity`, `expansion` (α) and `emissivity`, each `Sourced`. Metals use textbook values labelled typical, and printed materials use maker data sheets where research finds them. A material with no α refuses `thermal.growth` with `missing-input`, naming the material and the `[materials.<name>]` key that would give it.

### 2.7 How an AI agent sees it

- **`aicad help analyses`** gives:
  - the facet registry: name, unit, per, writer, fallback, mapping;
  - the plugins, each with its reads and writes;
  - each `*_ok` reader and the facets it reads;
  - how to ask for an analysis.

  It is generated from the registry, so a test holds the help text and the code to one list. Kit pages (`aicad help thermal`, `aicad help rf`) describe their own plugins.
- **Errors name the missing input and the line that would supply it.** For example:

  `rf.detune_ok(board.antenna): reads strain[board.antenna]; nothing writes it here, so it is 0 (declared: cold). For thermal growth add yield thermal.network(...) and yield thermal.growth() in Case.checks().`

  A facet with no fallback refuses with `missing-input`, as in "heat[board.regulator]: no loss figure in its catalogue entry or its Power port; state it: yield thermal.source(self.board.regulator, 1.2*W)".
- **`aicad analyse FILE [--facet temperature] [--why KEY]`** runs the deferred analyses and their readers. It prints:
  - the schedule (order, groups, sweeps);
  - which plugins replayed;
  - each facet as a short table (the paged reply, M6c);
  - `--why x.driver`: the provenance chain for one value.

  `aicad build --only thermal` works through the F1 deferred path. `aicad measure` gains `temperature(x.driver)` and `shift(lid.lip)`.

### 2.8 Analysis kits: the contract

*Added after P4 (branch `claude/analysis-kits`): the refactor that lets several analyses be written in parallel.*
Before it, thermal was named in about twenty core modules, and a second plugin (P5's growth) had to edit nine more.
Now an analysis is **one self-contained kit**, and the core iterates a registry, MOOSE-style (R§1: each app registers
its objects; the framework never names them), with FMI's habit of a declarative description beside the code. A review
then sketched the next three kits (growth, RF, vibration) against it; the gaps it found are closed, and the three are
kept as skeleton kits in the tests (below).

- **One registration point.** *(Since open core O1, 2026-11-19: `AnalysisKit` became `aicad.kit.Kit`, the one kit
  contract of every kit, its analysis fields flat on it, `materials` renamed `properties`; the registry moved to
  `aicad.kit`, and this section's checks and merging are its analysis handler, `aicad.analysis.kits`. Open core spec
  §4.2. Since O2: a `Kit` also declares `processes=`, its manufacturing processes with their hooks, `packs=` and
  `warnings=`, checked and merged by the process handler, `aicad.process_kits`; open core spec §4.3.)* A `Kit`,
  registered by the kit's own package on import (`KIT = register(Kit(...))`, both from
  `aicad.kit`). Built-in kits are **found, not listed**: one file per kit, `aicad/builtin_kits/<name>.kit`, holding
  its module's name (`aicad.kit.builtin_modules()`: the core's `declared` kit first, then the files in name order,
  each after the kits it `requires`), then each installed package's `aicad.kits` entry point. The registry imports
  them on its first read, or on the first `register` of any other kit, so they always come first; a failed load is
  not marked loaded (the next read tries again, and raises). A project's own kits are named in `project.toml`'s
  `[project] kits = ["noise_kit"]` (modules found from the project's folder), imported before `[materials]` is read.
  A test holds one for a block (`aicad.kit.registered(kit)`).
- **One owner per name.** `register` refuses a kit (`bad-kit`, "a name has one kit") whose name is another
  module's kit, and (`bad-analysis`) one that takes a facet, view, code, plugin, material property, entity kind, shape, table or JSON
  list another kit has; a code the core has (`diagnostics.core_codes()`), the
  core's view `leaf`, entity kinds `part`/`port`/`cable`/`member`/`coordinate`, shapes `scalar`/`vec3`, or one of
  `aicad analyse --json`'s own keys. On its own a kit is refused where a fallback writes another kit's facet, a
  facet's `fallback` is none of its fallbacks, a plugin has no `name`, a solver's tables are not among its writes, or
  a name is declared twice; and once the built-in kits are in, where a facet is per a kind no kit gives, a shape no
  kit names, or a solver or table names a facet no kit has. Re-registering from the same module (a reload) replaces
  it, and a declaration made before the reload still finds its solver (by its class's name).
- **What a kit declares**, every field read by the core and none named by it:

  | field | what the core does with it |
  |---|---|
  | `facets` | `Facet`s (name, per, unit, `shape`, `tol`, mapping, `fallback`) join `FACETS` |
  | `shapes` | `facets.Shape`s of its own, by name. A shape is one small type: `valid`, `band_ok`, `flat`/`unflat` (the facet store's format, and its tolerance distance), `magnitude` (a table's order) and `cell` (a table's text). Built in: `"scalar"`, `"vec3"` and `("array", dims)`, an n-d grid as nested tuples (a pattern over (θ, φ)) |
  | `entities` | `{kind: "module:function"}`: entity kinds of its own (antennas, the checking assembly as a structure), each read on the subtree (`Subtree` -> `EntityKey`s of that kind). The core gives `part`, `port` (every part's own ports, `PortKey(str(port))`) and `cable` |
  | `fallbacks`, `plugins` | fallback writers (`default_fallbacks(names)` makes each facet's) and the plugins a user asks for; `aicad help analyses` lists both; `stored=False` keeps a kit's fallbacks out of the facet store |
  | `views` | `KitView(name, "module:function", keyed="value"\|"identity")`: a backbone view on a subtree, read by its kernel reader from `aicad.analysis.kernel.subtree.Subtree`; per-scope views a solver adds itself (`Backbone.provide`). The `declared` kit gives `service_temp` and `modulus` on every subtree, so no kit declares the core's fallbacks again |
  | `solvers` | `Solver(declaration, plugin="module:function", writes, plugins, tables, kind, json_key, absent, declared)`: a declaration that solves facets on its assembly. The kit makes the plugin (`(node, decl, profile, backbone) -> plugin`; with `declared=True`, `(node, decl, profile, backbone, declared)`: the declarations of the same checks(), §4.1c); **the core solves it** (`aicad.analysis.kernel.compose.solve(node, decl, profile, declared)`), composing the plugins of the declarations of the same checks() whose solvers write a facet any of them reads, by facet name, transitively (a growth reads `temperature`: the network is composed in), every facet's fallback where no plugin writes it. A declaration's `depends_on` names which where several write one facet; without it that is refused (`bad-check-args`). The check runner solves each requested one before the checks spread, following `depends_on` transitively (`compose.requested`: gap_hot_ok -> growth, which composes the network); `aicad analyse` and `--only <kind>` print its tables; `covering(path, facet)` finds the one an existing check reads, the scope's own path included |
  | `model` | `"module:function"` of the facets every model has (the electrics kit's), for `aicad analyse` |
  | `readers` | `Reader`s: the checks that read its facets (`aicad help analyses`). Any check reads any facet with `backbone_reader.facet(part or port, name, fallback=None, kind=None)`: a requested analysis's value where one covers it, else the fallback's; it says so with `Declaration.facet_reads() -> ((facet, part or None), ...)` (None: any part under its checking assembly), and the check cache leaves it unkept in a run that solves one. `cables_ok`'s current rule reads `temperature[cable]`; `stiffness_ok`, `tip_ok`, `holds_ok` and belt_ok's frame rule read their members' `modulus` through `facet` (`kernel.members.member_modulus`), identical at the fallback |
  | `codes` | `Code(code, means, analysis_only=True)`: allowable (`diagnostics.allowable()`), and never `unused-allow` in a build (`analysis_codes()`) |
  | `properties` | `MaterialProperty(name, unit, means, parse, default, example)`: a key of `[materials.<name>]` beside `density` (`Profile.material_props`; alone for a built-in material), looked up by `kits.material_property(name, material, profile)`, the kit's table as the default; `aicad help project` lists it. The check cache's base leaves them out (a keyed check that reads one names it in `Declaration.material_reads`); the facet store's keeps them |
  | (help) | not a field since 2026-11-17: the kit ships `help.toml` beside its code (its names' prefix and its topics; kit help spec `2026-11-17-aicad-kit-help-design.md`) |
  | `tables`, `asking` | how `aicad analyse` prints each facet (`Table`: hide zeros, a total, the default, a cell renderer; else its shape's) and the kit's paragraph of `aicad help analyses`; `--json` keys every entity alike in values, bands, origins and what is missing (a part by its path, any other `path#kind`) |

- **Kernel functions are strings** (`"module:function"`), so a kit's declaration and the registry stay pure
  (`aicad.analysis` imports no OCP and no kit; the kit's kernel side lives in `aicad/kits/<name>/kernel/`). The CLI's
  parser reads no kit: its kit-derived help is filled in only when help prints.
- **Analysis kits never import each other.** (Since open core O1 a kit may import the kits it lists in
  `requires=`; the analysis kits list none.) They meet on facet names (RF reads `shift[port]`, never the growth kit), on the
  core's shared records (`aicad.analysis.records.Stated`: `thermal.source` is a stated `heat`, which the electrics
  kit reads by the facet's name) and on the core's public kernel queries (`kernel.measure.static.cold_gap`: a gap as
  drawn, its nearest points and normal, for a check that grows a clearance).
- **The facet store** keeps the plugins of aicad's modules and of any registered kit's module; a kit outside aicad
  (a project's, a test's) keys on its own source too (`store.kit_source`), which aicad's version digest does not see.
- **Held by tests.** `tests/analysis/test_kit_contract.py` registers a toy kit (`tests/analysis/toy_kit.py`: a facet
  with a fallback and its own view, a plugin, a deferred check with its own code, a help topic and MCP resource, a
  material property, an analyse table and JSON list, a solve cached by the facet store) and drives every command with
  it, with the registry's refusals, a failed load, early registration and a reload.
  `tests/analysis/test_skeleton_kits.py` runs three skeletons shaped like the next kits, each one file, no edit to
  `src/aicad`: **growth** (`growth_kit.py`: port entities, a vec3 `sk_shift[port]`, a material key, `temperature`
  read by name with a `thermal.network` composed in, and a check reading `cold_gap` plus the facet: gap_hot_ok ->
  grow -> network), **RF** (`rf_kit.py`: an antenna entity kind, a (θ, φ) grid facet `("array", (3, 4))`, and
  `sk_shift[port]` read by name with no import of the growth kit) and **vibration** (`vib_kit.py`: a structure entity
  kind, `sk_f1` at the checking assembly's own path from the core's `modulus`, and a solve of `modulus` that
  `stiffness_ok` reads through the generic reader). `tests/architecture/test_kit_requires.py` (was
  `test_analysis_kits.py`) is an import graph: no core module imports an analysis kit's module (the kits are the
  registry's, wherever they live; the domain kits only where its ratchet records), and a kit imports only the kits it
  requires, in any spelling (relative, lazy, `import_module("...")`, an alias shim's old path).
  `tests/analysis/test_fuzz_kits.py` fuzzes the registry's one-name-one-kit and undo, and the store's round trip of
  any shape.
- **As built.** The `declared` kit is the core's own (`aicad.analysis.fallbacks`: `temperature`, `modulus`). The
  electrics facets are the `electrics` kit (`aicad.kits.electrics_facets`, its views in `kernel.heat_reader`); thermal
  is the `thermal` kit (`aicad.kits.thermal`: `thermal_data`, `thermal_network`, `help`, `kernel.thermal_reader`),
  with `conductivity` as its material property. Every user spelling is unchanged (`from aicad import thermal`,
  `thermal.source/network/temps_ok/FREE_AIR/convection`); the old module paths (`aicad.thermal`,
  `aicad.analysis.electrics`, `aicad.analysis.thermal_data`, `aicad.analysis.thermal_network`,
  `aicad.kernel.heat_reader`, `aicad.kernel.thermal_reader`) are alias shims of the moved modules (E7's pattern);
  `aicad.kernel.thermal_reader.heat_of` is gone (it was the electrics kit's: `aicad.kernel.heat_reader.heat_of`).
  `aicad analyse`'s text and every plain build are unchanged; its `--json` keys a cable's band and origin as its value
  (`path#cable`). The facet store's keys changed once (a plugin's class moved; the entities' digest covers every kind
  the backbone has). The check cache's keys are master's (the kits' material properties left out of its base); the build's verdict key
  sees them (a whole build's verdicts replay only with the same profile).

#### How to add a kit (the checklist)

1. Make one package, `aicad/kits/<name>/` (or a module anywhere: the registry is what counts). Its `__init__` holds
   the user's spelling (declarations, `Measured("aicad.kits.<name>.kernel.<reader>:measure_...")`), the plugins
   (pure frozen dataclasses: `name = "<name>.<plugin>"`, `version`, `reads`, `writes`, `views`, `solve(view)`), and
   ends with `KIT = register(Kit(name=..., module=__name__, ...))` (`from aicad.kit import Kit, register`).
2. Declare what it adds: `facets` (unit, shape, `per` kinds), `entities` for kinds of its own, `views` its plugins
   read (kernel readers by `"module:function"`, taking a `Subtree`), `solvers` (the declaration, the function that
   makes its plugin, what it writes, `tables`, `kind`, `json_key`, `absent`), `codes`, `properties`, `tables`,
   `asking`. Names are its own: prefix them with the kit's where they could collide.
3. Put the kernel side in `aicad/kits/<name>/kernel/`: view and entity readers, the plugin maker, measure functions.
   A measure function gets its facets from `aicad.analysis.kernel.compose.solved(node, decl, call)`; one that reads
   a facet of a part or port uses `backbone_reader.facet`.
4. Read other kits' facets by name only (`reads=("temperature",)`): the core composes their solves. Never import
   another kit; a record or kernel query two kits share belongs in the core (`aicad.analysis.records`,
   `kernel.measure.static.cold_gap`).
5. To make it built in, add one file, `aicad/builtin_kits/<name>.kit` (named for the kit), holding the module's name. Nothing else
   outside the package changes (a kit for an existing check's facet adds `facet_reads()` to that check's declaration).
6. Test it: its own tests, Hypothesis fuzz with the `ci` and `fuzz` profiles, and
   `uv run pytest tests/architecture/test_kit_requires.py tests/analysis/test_kit_contract.py` (the import graph and
   the registry's refusals). `tests/analysis/growth_kit.py`, `rf_kit.py` and `vib_kit.py` are worked examples.
7. Two kits built in parallel share no file: each has its package, its `.kit` file and its tests; they meet on facet
   names at run time.

## 3. What must not change

- **Results.** Every example's check results, values and messages stay identical through P1-P8 when no analysis is requested: the router, plotter, chair, gripper, capsule and the rest. This is checked against goldens recorded on master before P1. A step that changes a number says why, in its own commit.
- **User code.** Every spelling keeps working. `ambient=` and `service_temp` stay, and become the fallback writers.
- **Build time.** Analyses are deferred, so the router's cold build (about 117s on theaiserver) does not grow. Each step's plan budgets `aicad analyse examples/router`.
- **Layering.** `aicad.analysis` and the plugins are pure Python. No physics simulation or MuJoCo export is added (CLAUDE.md). These are steady-state lumped models.

## 4. Steps

| Step | What | Done when |
|---|---|---|
| P1 | `aicad/analysis`: `Facet` registry, entity keys, `Backbone` (memo), `Plugin`, `View` (with `undeclared-read`), DAG scheduler with name-ordered ties, fallback writers for `temperature` (`service_temp`, `ambient`) and `modulus`; `cables_ok` and `service_temp_of` callers rewired to read facets | Every example's goldens identical. Fuzz: random plugin graphs give one writer per facet or a refusal, and any permutation of listing gives the same order and values. An undeclared cycle is refused, naming it |
| P2 | Electrics adapters: `current[cable]` (from `Circuits`), `resistance[cable]` at 20°C (`cables.rules.loop_resistance`, IEC 60228), `heat[part]` (I²R per cable, pass-through losses (1−η)/η·P_out, `thermal.source`); `aicad analyse --facet heat` | Router heat-table golden. Fuzz: Σheat = ΣI²R + Σlosses + Σstated on random circuits. `missing-input` names the part and the spelling |
| P3 | `thermal.network`: isothermal nodes per leaf part (a Biot-number caveat in the reply) plus an ambient node; contact conductance h_c·A from the connection graph's patches; convection plus linearised radiation h·A_exposed; a linear solve; a **band** from each assumed parameter's low and high values; `thermal.temps_ok` | A hand-computed two-block series golden. Fuzz: energy balance Σsources = Σflow to ambient within 1e-9 relative; monotone (raising any source lowers no temperature, the M-matrix property); all T ≥ ambient for sources ≥ 0. Router driver-bay golden. `aicad analyse` on the router ≤ 10s (assumed budget) |
| P4 | Facet store: keys, early cutoff, tolerance lookup, provenance into `CheckResult.inputs`, the parent solving before `_spread`, `aicad cache` listing | A second run replays every plugin (solve counter 0). An edit to an unrelated part leaves the thermal solve replayed. An edit that leaves the temperatures equal re-solves thermal and replays its downstream plugin. Workers never solve |
| P5 | `thermal.growth`: strain = α·ΔT per part, `shift[port]` along the connection path from `anchor` (free expansion: no thermal stress, said in the reply); `thermal.gap_hot_ok` | A uniform-ΔT bar matches αΔTL. Fuzz: shift is 0 on the anchor, linear in ΔT, and 0 at ΔT = 0. Existing clearance goldens identical |
| P6 | `kits.rf`: `rf.patch` reads `strain` and `temperature`, writes `f_res[antenna]` = f₀/(1+ε) (R§3, Yi 2011); `rf.detune_ok` with a band widened by the gap the paper reports between measured and predicted (0.73-0.79 against 0.92 kHz/µε) | The slope df/dε = −f₀ is reproduced. The plugin's module imports nothing of thermal (an architecture test): it composes by facet name only. An enclosure example's detune golden |
| P7 | Coupling groups: SCCs, `Coupled`, Gauss-Seidel plus Aitken, cap, divergence; `electrics.resistance(at="temperature")` with R = R₂₀(1 + 0.00393·(T − 20)) (R§5, Cirris) | Fuzz: on random networks with loop gain < 1, the result matches a reference Newton solve within tol, and Aitken never needs more sweeps than plain GS + 2. A forced thermal runaway (gain > 1) fails with `analysis-unconverged`. Listing permutations give identical values and sweep counts |
| P8 | `structure.modes` plugin: `f1[structure]` from the R3 loop and `MassReader`, reading `modulus` (temperature-adjusted where `structure.data` has heat data); `mode_ok` | The router's first mode via the facet is identical to `stiffness_ok`'s line at the fallback modulus. Fuzz: f1 does not increase when mass is added |
| P9 | After-probe: a fresh agent designs an enclosure (a board with a regulator and a patch antenna, a lid with a lip) using only `aicad help` | Measured against a baseline run without the layer. Stuck points and cost reported (`evals/probe_runs.py`) |

Each step follows the same loop: goldens first (red), the change, an independent review, the affected tests green, and a merge to master. Every step commits Hypothesis fuzz tests with `ci` and `fuzz` profiles.

### 4.0 As built in P2 and P3

- **The electrics facets are fallbacks.** `current[cable]` (`electrics.current`), `resistance[cable]`
  (`electrics.resistance`, at 20°C) and `heat[part]` (`electrics.losses`) are each their facet's fallback writer:
  they read the circuits, which every model has, so `aicad analyse --facet heat` needs no declaration (spec §2.3's
  "analysis declared in checks()" is for analyses with a setup: `thermal.network`).
- **`thermal.source` is a record** (as `buy` is, F1), not a deferred declaration: it is a fact the heat writer reads,
  never a check line, so a model that states heats keeps its check count. It adds to what the circuits give; on a part
  with no loss figure (or a cable with no current) it stands for the missing figure.
- **Heat from the circuits:** a cable's I²R is one loop (a pair of cores out and back: a stepper cable's second phase is
  not counted); its length is the length it comes in, else its drawn length as built (its cut length, `cables_ok`'s,
  adds slack and ends); a section between IEC 60228's rows (AWG 22's 0.326mm²) takes the nearest row scaled by
  section (derived). A pass-through's loss is (1 − η)/η × its output where an efficiency exists: `Power.into(
  efficiency=)`, or a supply's catalogue efficiency (the LRS rows). A load with no loss figure (a motor, a driver set by
  `share=`, a spindle, a contactor's coil) is `missing-input`, naming the `thermal.source(self.<part>, <W>)` line. So
  is a pass-through with a load on its output that has no figure: the circuit's draw counts only the loads with one,
  so the loss would be under-counted (the router's LRS-50-24, whose board states no draw). A protective earth carries
  0A. `thermal.source` is read from every checks() of the model, filtered to the network's subtree: an enclosing
  assembly may state a sub-assembly's part's heat. Two lines for one part add up and warn `heat-stated-twice`.
- **`FacetValue` gains `missing`** (key -> why, the line that supplies it) and **`bands`** (key -> (low, high)).
- **The network's scope** is the checking assembly's leaf units (`kernel.units`), cables included (convection only);
  the backbone of an evaluated subtree is `kernel.heat_reader.analysis_backbone`, kept beside P1's per root.
  Contacts are the connection graph's planar patches over the flat view; rod-in-bore touches and screws add none.
- **The band** is each temperature's least and most over: convection h and every emissivity at their low and high
  ends (each temperature is monotone in them: the conductance matrix is an M-matrix, and a larger conductance to the
  ambient lowers every temperature), and each joint family present (metal, polymer, unknown) at 5 points across its
  band, log-spaced, its nominal among them, every combination (4 × 6^families solves: 864 at most). One value per
  family, its joints together. A contact conductance is not monotone (a better joint cools the hot side and warms
  the cold one), so its ends alone are not an envelope: a printed bracket on a hot part reached 46.1°C over a band of
  25.7 to 43.3 with the polymer joint at its high end and the metal joint at its low. **What it covers:** h, every
  emissivity and each family's conductance anywhere in their bands (fuzzed: `test_fuzz_p3_network`). **What it does
  not:** one joint's conductance straying from the others' of its family; drawn per joint, a temperature can leave the
  band (by up to its rise again in random networks). The network's line says so.
- **Islands.** A group of parts joined to each other and not to any exposed surface sits at the ambient when it gives
  no heat, and is `missing-input` when it gives some (nothing says where its heat goes).
- **`thermal.temps_ok` on an assembly** judges every part below it: too hot (`too-hot`, a failure) when any part's
  band is all at or over the limit, naming the one whose bottom is highest; a pass when every part's band is all under
  it; else a pass that warns `temperature-band` (`allow()` takes it), naming the straddling part with the highest
  top. `network=` names the network it reads where a checks() declares several (refused otherwise).
- **A unit that is a group of parts** (`kernel.units`: a rigid sub-assembly as one node) takes the sum of its parts'
  heat, unknown where any is.
- **Defaults sourced** (`docs/superpowers/research/2026-11-15-thermal-defaults.md`): `thermal.FREE_AIR` is 5 W/m²K
  (2.5 to 10), from Churchill-Chu and McAdams over a desktop machine's sizes, replacing §5 item 9's assumed 10; metal
  joints 1894 to 11000 W/m²K (Holman, Cengel); polymer joints and most emissivities' ends are assumed, labelled so.
- **Analyses, deferred and unkept.** `thermal.network` and `thermal.temps_ok` are analyses (`Declaration.analysis`):
  run by `aicad analyse` or `--only thermal` (matched on the function that declared them, so a renamed one still
  runs), never by the fab pack's or an exploded render's run, and not owed to the pack (`BuildResult.deferred` lists
  them with `[analysis: thermal]`, which the pack skips and the build's deferred line names apart). An allow of
  their codes is never `unused-allow` in a build; `aicad analyse` applies allows to their warnings. Never kept by the
  check cache (`keyed = False`): their heats are records of any part, which the check key does not see. P4's facet
  store keys them.
- **Not done here:** `cables_ok` reading a solved cable temperature when a network is in scope (§2.6's second
  sentence): the network is deferred and `cables_ok` is not, so it needs P4's solve-before-spread; the
  `aicad measure temperature(x)` spelling (§2.7); `aicad build --only thermal` runs the checks but prints no tables.

### 4.0b As built in P4

- **The store.** `aicad.analysis.store.FacetStore`, one per run (`CheckRun.facets`), at `<project>/.aicad/facets/`
  beside the build cache, in the solve store's format (`aicad.npz_store`, which `kernel.solve_store` now shares:
  atomic `.npz`, `allow_pickle=False`, a damaged entry a miss), under the project cache's one cap (`[cache]
  max_size`): the build cache and the facet store share one sentinel and one LRU collection over both directories
  (`BuildCache.gc_scope`; `after_build`, `--gc` and the store's `after_run` alike, stale `*.tmp` files too). Listed and
  cleared by `aicad cache` (`--clear` empties it with the build cache; the solve store is kept). No disk cache, no
  store: the run solves as before. `aicad analyse` and `aicad build --only thermal` share entries (one base).
- **The store never fails a run.** A key that cannot be made, a lookup or a write that raises, an entry whose
  columns do not fit together (keys, values, bands, vec3 widths, texts of other lengths) is a miss, never a partial
  replay. A plugin's bands are checked as its values are (`bad-analysis`: a (low, high) pair of finite numbers, low
  first, for an entity of the model), and its `views` must be a sequence of names.
- **The key** is a sha256 over: the check cache's base (aicad's versions and source digest, its package path, the
  profile's checked fields: `CheckStore._base`), the entry format, the plugin's name and version, its setup by value
  (its dataclass fields, `source` left out: a line moved is no new setup; `store.canon`, a pure stand-in for
  `check_cache._canon` that refuses anything but plain data), each read and written facet's version, the backbone's
  entities, each read facet's **value digest** (values and bands with every number as a float, so an int solved and
  the float replayed key alike; missing entries; origins and assumptions are words,
  which a plugin's values may not depend on, so a re-worded heat still replays the network) and each backbone view's
  digest. A plugin now declares its **views** (`views`, the attributes it reads: `undeclared-read` otherwise, as for
  facets); one that declares none is never stored.
- **Views keyed by what they are made from.** Reading a scope's thermal nodes and links (OCCT areas, the contact
  graph: about 2.7s on the router) or its cables' drawn lengths (1.4s) to key them would cost what the solve saves.
  So those three are keyed by the scope's **subtree identity**, the check cache's Merkle digest (classes, state,
  materials, placements, mates) with each body named by its **build-cache key**, not its stored bytes
  (`stored.ByKey`: the build cache trusts its keys to replay a body; the router's base, cut by its assembly, has no
  stored cut body, which made the byte identity fail). Where there is no identity (a part naming one above its
  subtree) the view is keyed by its value. Every other view (circuits' currents, losses, stated heats, leaves) is
  keyed by its value: they are cheap, and `stated_heat` and `losses` read the whole model, which a subtree identity
  would not see. So **"unrelated"** is: an edit outside the network's assembly that changes no heat inside it.
- **Early cutoff.** Inputs are keyed by value digest, never by the upstream key: a re-solve to equal values replays
  the downstream plugin (tested with a toy `margin` plugin reading `temperature`, after an edit to a class attribute
  in the bay that nothing thermal reads).
- **Tolerance.** A `Coupled` read is left out of the exact hash; an entry keeps up to 32 solves (`SLOTS`), each with
  the coupled inputs' values and bands, and a lookup takes the **nearest** slot whose every value and band end is
  within its facet's `tol` (inclusive) and whose missing entries are the same, texts and all (nearest by its largest
  difference over `tol`; the newest of equals). One-way plugins keep one slot. Fuzzed with a toy coupled pair; P7 brings the real groups.
- **Built-in only.** `storable`: a plugin of aicad's own modules (`store.BUILTIN`) that declares its views, and not a
  declared fallback (`declared.temperature`, `declared.modulus`: their solve is the read their key would make, so a
  plain build never touches the store). A user's plugin is solved every run. (§2.8: a registered kit's plugins are
  stored too, wherever the kit lives, keyed on the kit's own source where it is outside aicad.)
- **Counted.** `store.COUNTS` (`solves`, `replays` by plugin), `solve_count()`, and `$AICAD_FACET_SOLVE_LOG`, where
  each solve appends `<pid> <plugin>` (how a test reads a check worker's).
- **Solve before spread.** `run_checks` lists the `thermal.network`s its selected checks solve (a network, or the one
  a `temps_ok` reads) in `CheckRun.networks` and the parent solves them before `_spread` (or the serial loop),
  storing each; a worker registers them alone and its readers replay (tested: under three processes, every solve is
  the parent's).
- **`cables_ok` reads a solved temperature.** In a run whose requested networks cover a cable (the nearest enclosing
  scope) and solve a temperature for it, the current rule rates the cable at the **higher** of the solved band's high
  end and `ambient=`, and says which decided: "rated at 40°C: cables_ok(ambient=40), over the 32.2°C (31.1 to 35.7)
  thermal.network on rig solved for it", or "rated at 35.7°C: its band's high end as thermal.network on rig solved
  it (...), over cables_ok(ambient=20)" (the rating's temperature to one decimal, rounded up). So a solved run never
  passes a cable a plain build with the same `ambient=` fails (the review's case: a network in 30°C air read 30.7°C
  and rated the cable 9.92A where `ambient=40` gives 8.7A). This is conservative: the solved temperature already
  holds the cable's own I²R heating, and the rating tables' ambient is the air around a cable that then warms by its
  own current, so reading the cable's temperature as that ambient counts its own heat twice. The temperature used and
  the network's assumptions go to its inputs; a network that refuses refuses the rule. Such a rule is not kept by
  the check cache in that run (its key sees its own subtree, the network reads more); one whose covering network
  holds no temperature for the cable reads its fallback and is cached as ever (`check_run.solved_scope`, which the
  check cache imports from the pure run module, not the analysis kernel). A plain build has no network running, so
  it is unchanged.
- **Provenance.** `run_context.facet_inputs` collects the assumptions of the solved facets a check reads
  (`backbone_reader.note_assumed`); `_run_declared` appends the new ones to `CheckResult.inputs`. A fallback's value
  is the reader's own argument (`ambient=`, `service_temp`), already in its words, so it adds nothing: every
  existing result is unchanged. `part_temperature`'s readers (holds_ok, clips) still read the fallback in every run.
- **The thermal declarations stay `keyed = False`** on the check cache: their key would have to see thermal.source
  records and circuits anywhere in the model, which is what the facet store's key reads; the line re-measures each
  run and its solve replays (the router's network line: 5.1s solved, 0.2s replayed).
- **`aicad build --only thermal`** prints `aicad analyse`'s temperature and heat tables after the results (not with
  `--brief` or `--json`), replayed from the store the build filled, in a check run of its own: the build hands back
  its results, not its run's memos, and the replay is a store read per plugin. `aicad measure temperature(x)` is not
  done.
- **Not done here:** `part_temperature` readers reading a solved network; `aicad measure temperature(x)`; the store
  keeps no `Field` (none exists yet).

### 4.0c As built in P5: the growth kit (2026-11-16)

- **A kit, not a core step.** `aicad.kits.growth` (`from aicad.kits import growth`), one package plus
  `analysis/builtin/growth.kit`. **No `src` file outside the package changed**: the pre-kit attempt
  (`p5-growth-470488ee`) edited nine core modules (the store's and scheduler's vec3 bands, the backbone's ports and
  `service_temp`, `cold_gap`, the run's requested networks, the profile's `expansions`, codes, help and the CLI);
  the kit contract covers each. One test-side gap: two contract tests listed the built-in kits by name, so every
  new kit had to edit them; they now read `builtin/*.kit` (its own commit). Three more tests held literal lists a
  kit's registration grows (the allowable codes beyond the lints, the profile's unknown-key message, a facet name
  assumed free): they read the registry now. Two shared docs still list per kit, by design: spec §4.2's codes
  (`test_meta`) and the Claude Code guide's MCP resources (`test_r1_discovery`).
- **A contract gap, left open:** a solver's plugin maker gets `(node, decl, profile, backbone)`, not the declarations
  of the same checks(), and `depends_on` must return a subsequence of them. So a `growth.free(network="nope")` naming
  no analysis is refused only by its own line (`missing-input`); `aicad analyse`'s table solve meanwhile reads
  whatever else writes `temperature`. Closing it needs the core to refuse a named dependency that matches nothing
  (a `Declaration.requires(declared)` the compose step checks), which every kit with `network=`-style names wants.
- **Defaults.** With no network and no `service_temp`, a part reads the core's 25°C against `t_ref` 20°C, so an
  unheated model still grows 5K; the line says where its temperatures came from.
- **The spelling** is the kit's, not the thermal kit's: `growth.free(anchor=, t_ref=20, network=None)` (the row's
  `thermal.growth`) and `growth.gap_hot_ok(a, b, min=)` (`thermal.gap_hot_ok`). Putting them under `thermal.` would
  mean the thermal kit re-exporting another kit, which the import graph forbids.
- **Facets** `strain[part]` (m/m, shown in µε) and `shift[port]` (vec3, mm), each banded; the material key
  `[materials.<name>] expansion` (1/K) with the kit's sourced table as the default (`growth_data`,
  `research/2026-11-15-expansion-data.md`); codes `hot-gap`, `hot-gap-band`; `aicad help growth`.
- **Composition by name.** The plugin reads `temperature`: a `thermal.network` of the same checks() is composed in by
  the core, else each part's `service_temp`. `network=` picks one of several through `depends_on` over any
  declaration whose solver writes `temperature` (`kits.solver_for`), with no import of the thermal kit.
- **The router.** `examples/router/variants/growth_router.py` (the thermal variant plus `growth.free(anchor=
  self.base)`): 233 ports shifted, 50 not (drivers, the converter, the fan and the drag chain have no α; cables and
  switch plungers are not joined to the base); the cutter's tip moves −0.012mm in z at the network's nominal
  temperatures, its band −0.20 to +0.09mm. The spindle's α is the router's `project.toml` (17e-6, assumed).
- **Free expansion only**, said in every `growth.free` line: no thermal stress, no bowing, no constrained mismatch
  where two paths meet.

### 4.0d As built in P7: coupled loops and heat round two (2026-11-16)

- **Coupling groups.** `schedule()` still refuses a loop with no `Coupled` read on it (`undeclared-loop`). A strongly
  connected component whose every loop passes a `Coupled` read becomes a `scheduler.CouplingGroup`. Its members are
  ordered by Kahn over the group's plain reads, ties broken by name. Its `coupled` facets need a `tol` > 0
  (`bad-analysis` otherwise). Its seeds are fallbacks that read nothing (`temperature`'s `ambient=`). Kahn then
  orders whole components, each keyed by its first name, so the plan is the same for any order of listing (fuzzed).
- **The solve.** `solve_group` runs Gauss-Seidel. Each sweep solves the members in order and relaxes each coupled
  facet's values and bands by ω: vector Aitken from the second sweep, starting at 0.5 and clamped to [0.05, 1]
  (`run(..., aitken=False)` gives plain GS at ω = 1). It stops when max |residual| / tol ≤ 1. It gives up with
  `analysis-unconverged` (a new core code) when the residual grows 3 sweeps in a row, or at the cap of 50 sweeps.
  The message names the group, the last residuals and the entity with the largest one. The last sweep's facets are
  published with an Input `coupled`: "<group>: N sweeps, residual xK (tol 0.01)". `temperature` gets `tol` 0.01K.
  The stop is on the step, so the error to the fixed point is up to tol·g/(1 − g) for a loop gain g. A group's
  members are solved every sweep and never replayed from the facet store: a `Coupled` read's tolerance lookup would
  hand a sweep an earlier sweep's answer. A group with nothing to solve (a network over no bodies) converges in one
  sweep and says so.
  Fuzzed with toy linear rings against a Newton reference (gain ≤ 0.5), Aitken within plain GS + 2 sweeps
  (gain ≤ 0.7; measured mean +0.3, min −4), and a gain over 1 refused as unconverged.
- **The electrics kit's `resistance(at="temperature")`** (`from aicad.kits.electrics_facets import resistance`):
  each cable's loop resistance at its own solved temperature, R₂₀(1 + 0.00393(T − 20)), read `Coupled`. Beside a
  `thermal.network` it closes one group: the network reads `heat`, heat's fallback reads `resistance`, and
  resistance reads `temperature`. With no network, a cable stays at 20°C and its origin says so. Its line names the
  largest loop and the group's sweeps. The router's coupled rig converges in 4 sweeps, residual 0.003K. A forced
  runaway (α = 3) fails the network, the resistance line and `temps_ok` with `analysis-unconverged`.
- **Loss figures** (`kits/electrics_facets/loss_data.py`). Where a load's catalogue row has no efficiency, the figure
  comes from what it is, by its spec's core class:
  - a `NemaSpec` stepper gives 2·I²·R (full step, its catalogue phase resistance at 20°C);
  - a `DriverSpec` gives 1W of logic, plus its bridges' 2·0.1Ω·I², plus switching of 2·4e-3·V·I (all assumed);
  - a `ControllerSpec` loses (1 − η)/η of what it gives out, with η 0.9;
  - a `ContactorSpec` gives its coil's VA × 0.5, or a pole's I²·3mΩ;
  - a `ButtonSpec` gives its contacts' I²·3mΩ;
  - a part class's `heat_share` gives that share of its V·I.

  A kit's own spec may state its loss with `loss_in_body(volts, amps)`. The CNC kit's `ToolSpec` keeps 0.05 of its
  losses, (1 − out/in)·V·I, in its body, so no CNC word enters the electrics kit. A stated `thermal.source` stands
  for a ruled figure. The router's unknown heats fell from 16 to 4 (board, its feed, the converter, the 24V PSU),
  which `variants/thermal_router.py` now states. The P2/P3 golden was re-recorded.
- **Enclosures** (`thermal.enclosure(inside, *, walls=(), flow=0, convection=FREE_AIR, name="")`, passed as
  `thermal.network(..., enclosure=)`). The inside air is one more node:
  - its parts shed to it by `convection=`;
  - its walls shed half their surface inside and half to the room;
  - it sheds to the room by ρc_p·V̇, with flow given in m³/h.

  A box with no flow and no walls is refused (`bad-check-args`), and so is a network with no exposed surface
  (`missing-input`). The network line says "inside air <name>: … m³/h through it". Fuzzed: the energy balance
  holds, more flow never warms anything, and every node stays at or above ambient.
- **Cables split along their length.** A cable with a core section and both ends read (`port_frame` of its ends'
  origins) becomes up to 8 segments of at most 250mm. Its length is surface² / (4π·volume), as for a tube.
  - Neighbouring segments are linked by its conductors' axial conductance (copper, 385 W/(m·K), cores × section),
    in a link family `conductor` that the contact table leaves out.
  - Its end segments link to the parts its ends land on through half a segment.
  - Its contacts go to the segment nearest them, judged by their distance from its two ends (assumed), and its
    exposed surface is spread so the segments' total is the cable's.
  - Every cable is split first and then relinked (`_relink`), so a contact between two cables links segment to
    segment, and a cable landing on another lands on its nearest segment.

  The part's temperature is its hottest segment's, with that segment's band, and the origin says "its hottest of N
  segments". Segments never leave the network. The router's hottest lead fell from 68°C to 52°C once its ends shed
  into what they land on.
- **Contract gaps found (each a core edit, each tested):**
  1. The scheduler had no coupling groups. `Schedule.groups` and `solve_group` are new.
  2. `compose.plugins` did not follow a fallback's reads when a solver listed the facet but no plugin solved it
     (the network lists `heat`). Now a facet no chosen plugin writes still has its fallback's reads walked,
     transitively.
  3. `Backbone.solve` re-solved a refused ask. It now keeps the `AnalysisError` per ask, so a refusal in a group
     fails each reader once, with the same words.
  4. `aicad analyse` printed a hard-coded "no coupling groups". It now names the groups it solved.
  5. `aicad help` derives a kit's spelling from its plugin name and reads `reads` off the class, so a plugin with a
     computed `reads` cannot be listed in `plugins=`. `HotResistance` keeps its `reads` a `ClassVar` and stays out
     of `plugins=`.
  6. A kit's user spelling cannot sit under `aicad.electrics` (that is core): it is
     `from aicad.kits.electrics_facets import resistance`.
- **Not done here:** storing a coupling group's converged result (it is solved each run); fan curves (a fan's flow from its own curve against the box's resistance, `flow=` is stated);
  radiation inside an enclosure; a segment's own current share for a cable that feeds loads along its length.

### 4.1 Step P6's validation target: radar beams (Daniel, 2026-11-15)

P6 grows from one patch's detuning to antenna **patterns**, validated against textbook closed forms:

- `rf.pattern`: an element pattern (a rectangular patch's cavity-model pattern, or a uniform aperture) times an
  **array factor** for N x M elements at spacing d with per-element amplitude and phase. Writes `pattern[antenna]`
  (gain over a (θ, φ) grid), `beamwidth`, `gain`, `sidelobe` and `pointing`.
- Two designs as the test case: a **tracking** antenna (a large array, narrow pencil beam, long range) and a
  **detection** antenna (few elements, a wide fan beam). `rf.beam_ok(antenna, beamwidth=, gain=, sidelobes=)`.
- Validation goldens: a uniform linear array's half-power beamwidth ≈ 0.886·λ/(N·d) at broadside and its first
  sidelobe −13.26 dB; directivity of a uniform aperture 4πA/λ²; a Taylor or Chebyshev taper's sidelobe level as
  designed; steering by progressive phase moves the main lobe to sin θ₀ = −β/(k·d), with scan broadening ≈ 1/cos θ₀
  and no grating lobe while d/λ < 1/(1 + |sin θ₀|).
- **Phased arrays fit here at the array-factor level** (steering, scan loss, grating lobes, tapers): cheap and
  checkable. **Out of scope:** mutual coupling between elements, scan blindness and full-wave fields: they need an EM
  solver (an external adapter writing a Field, §2.2), deferred until a probe needs it.
- The composition test: `thermal.growth` writes element shifts; `rf.pattern` reads them as phase errors
  (2π·δ/λ per element), so a warmed, bowed array shows its beam pointing shift and gain loss (Ruze: G/G₀ ≈
  exp(−(2πε/λ)²) for an array's rms error ε along the beam, one way; a reflector's is exp(−(4πε/λ)²), there and back), with rf importing nothing of thermal.

### 4.1b As built in P6: the rf kit (2026-11-16)

- **A kit, not a core step.** `aicad.kits.rf` (`from aicad.kits import rf`): `__init__` (the spelling, the parts,
  the plugins, `KIT`), `array.py` (the array maths, numpy), `patch.py` (the transmission-line patch, the substrates),
  `rf_solve.py` (the plugins' solves), `help.py`, `kernel/rf_reader.py`, plus `analysis/builtin/rf.kit`. **No `src`
  file outside the package changed.** Outside it: two shared docs that list per kit (spec §4.2's five codes, the
  Claude Code guide's `aicad://reference/rf`), the examples list in `tests/test_m2c_examples.py`, and one contract
  test that used `antenna` as "a kind no kit gives" (now `sonar_head`). The two built-in-kit lists the growth
  thread made registry-read needed nothing more.
- **Antennas are parts.** `rf.PatchArray` is an assembly: a `Substrate` board (a subclass per material, kept in the
  module so a build worker finds it; its top at z = 0, `mount` under it) and one `PatchPad` part per element with a
  `feed` frame port (each patch its own part: the growth kit shifts it along its contact with the board, and a
  24 x 24 array builds in about 3s, instanced; one fused body of 576 pads took 24s). Patches are sized by the
  transmission-line model at the substrate's εr (Balanis Example 14.1 reproduced). Its frame is the pattern's.
- **The entity kind `antenna`**, facets per antenna: `pattern` (`("array", (46, 72))`, dBi over θ 0..90° x
  φ 0..355°), `gain` (directivity, lossless), `beamwidth` and `pointing` (`("array", (2,))`), `sidelobe`, `f_res`;
  the material keys `permittivity` and `permittivity_tc` (Rogers' data sheets for RO4003C, RO4350B, RT/duroid 5880;
  FR-4's εr); codes `rf-beam`, `rf-beam-band`, `rf-grating-lobe`, `rf-detuned`, `rf-detune-band`; `aicad help rf`.
  Every facet is banded over the antenna's `band` (its phase shifters set at `freq`: the beam squints at the
  ends) and, with `deform=True`, the shifts' band.
- **Validated against the closed forms** (tests/rf/test_rf_closed_forms.py): 0.886λ/(Nd) to 1%, −13.26 dB to
  0.05 dB, 4πA/λ² to 0.05 dB at λ/2 (0.12 dB short at 0.7λ: no mutual coupling), Chebyshev's level to 0.05 dB and
  Taylor's to 0.6, both windows equal to scipy's, sin θ₀ = −β/(kd), 1/cos θ₀ broadening to 1%, the grating-lobe
  limit either side, squint asin(sin θ₀·f₀/f), Ruze's exp(−(2πδ/λ)²) over 40 random draws to 1%, and a uniform
  expansion's asin(sin θ₀/(1 + ε)). Fuzz: pointing, the aperture bound, beamwidth monotone in N, the patch model.
- **The two designs** (`examples/radar`): the tracker, 24 x 24 on RO4003C, Taylor −30 dB n̄ 4, 6-bit phase
  shifters, steered to 20°: 30.9 dBi, 5.7° x 5.4°, sidelobes −27 dB (a 6-bit quantisation lobe on the Taylor
  floor); the search antenna, 8 x 2 uniform: 17.5 dBi, a 12.7° x 48° fan.
- **Composition by name** (the review of the last step): `variants/warm_radar.py` reads `temperature` from a
  `thermal.network`; `variants/hot_radar.py` is network -> growth -> rf: the board at 47°C (41 to 64), the 20°
  beam moved 0.0062° (−ε·tan θ₀ to 2e-4°), the patches' f_res −8 MHz (TCεr and strain, banded by Yi 2011's
  measured share). rf imports nothing of either kit. Free expansion is in-plane, so nothing is left along the beam
  once the tilt is fitted out: Ruze's loss is 0 here. A bowed array needs a kit that writes a bow.
- **Contract gaps found** (none needed a core edit, each worked round in the kit):
  1. A plugin's `reads` are fixed when its maker runs, and the maker does not see the declarations of the same
     checks() (the growth thread's gap too). So rf cannot read `shift` only when something writes it: the user
     says so (`deform=True`, `strain=True`), and the scheduler's `missing-input` names what is missing otherwise.
  2. A kit's facet names are global: `gain`, `pattern` and `pointing` are now rf's for every kind. The spec named
     them; a later kit (boards' amplifier gain) must prefix its own.
  3. `aicad analyse --json` carries every kit's `json_key`, so every model's output now has empty `rf_patterns` and
     `rf_patches` lists (as it had `networks`).
- **Cost.** A beam with a regular lattice is separable (ex(u)ᵀ·W·ey(v)): the tracker's three band frequencies take
  under 2s. Moved elements are not: a 24 x 24 deformed beam takes about 4 to 8s, so the hot variant's analyse takes
  about 30s; a 48 x 48 deformed one about 2 minutes.

### 4.1c As built in P8: the vibration kit (2026-11-16)

*Branch `claude/vibration-kit`, built in parallel with the other kits (the brief: scalability first, the physics its
proof).*

- **The kit.** `aicad.kits.vibration` (`from aicad.kits import vibration`), built in by
  `analysis/builtin/vibration.kit`: an entity kind `structure` (the checking assembly at its own path), a facet
  `first_mode[structure]` in Hz (named so: a bare `f1` collided with the scheduler fuzz's random facet names, and
  any kit's facet name is global), `vibration.modes(of=, modulus=)` and `vibration.mode_ok(at_least=, modes=)`
  (code `mode-too-low`), `aicad help vibration`, an analyse table and its JSON list (`modes`). Example:
  `examples/router/variants/modes_router.py`.
- **The physics is R3's, unchanged.** The mode is the stiffness check's own lumped model (`structure.modes`): each
  load direction at its worst pose, masses from the kernel's mass properties, held at the feet. The structure's
  mode is the lowest lumped mode of its directions; its band the least Dunkerley and the least Rayleigh bounds.
  The router's, from `tip_ok wood`'s loop, is 38.9Hz (Dunkerley 24.6 ≤ f ≤ Rayleigh 45.3), the check's own line
  (`tests/analysis/test_vibration_router_golden.py`). A 0Hz direction (a mass nothing holds) is the mode at 0; a
  direction it can't read leaves the facet missing with why. `mode_ok` judges the lumped value (the band brackets
  the model's own mode, it is no uncertainty of the structure).
- **Modulus by facet name.** The loop's members read E through `backbone_reader.facet`, which reads the run's
  requested analyses (`CheckRun.solves`). The kit's view solves the loop in a copy of the run whose only `modulus`
  writer is the one its own solve composed (the analysis of its checks() that writes `modulus`, else none: the
  fallback), so the facet and the loop agree in a build, in `aicad analyse` (whose run requests nothing) and under
  an enclosing assembly's own modulus analysis. That copy keeps a `loops` memo of its own: a run's loops are keyed
  by what their geometry reads, not by the modulus their members read, so a shared one carried the kit's modulus
  into the run's own `stiffness_ok` (the review's case: an enclosing E x 0.25 read 69 N/µm instead of 17 once the
  kit ran beside the check). Tested with the skeleton kit's `hot_modulus` (E x 0.25: the mode halves). No temperature-dependent modulus writer: `aicad.structure.data` states no E(T).
- **Store.** The view is keyed by value (its rows), so loads, poses, torques or a modulus that change re-solve
  it; a second run replays (solve count 0). The loop itself is rebuilt each run, as the stiffness check's is.
- **Core edits (the scalability result), each its own commit with its own tests:**
  1. `structure.kernel.stiffness_report.first_modes` and `stiffness_measured.loop_readings` (`LoopRefused`): the
     first mode of a stiffness loop as a public query. Before, it was reachable only by replaying the check's
     private steps. `measure_stiffness_ok` now calls `loop_readings`; its output is unchanged.
  2. `Solver(declared=True)` (`analysis.kits`, `analysis.kernel.compose`): the plugin maker also gets the
     declarations of the same checks(). A solve that reads another check's arguments (the stiffness check, its
     `screw_fits` torques) had no way to see them.
  3. `tests/analysis/test_kit_contract.py` pinned the built-in kits' names, their `.kit` files and a wrapped
     paragraph of `aicad help analyses`: every new built-in kit broke it. It now reads the folder and compares
     unwrapped text.
  Nothing else outside the kit's package, its `.kit` file, its tests and its example changed.
- **Fuzz** (`tests/analysis/test_fuzz_vibration.py`, `ci` and `fuzz` profiles): added mass (any PSD ΔM) never
  raises the lumped mode or Dunkerley's bound; through the kit, a denser bar never raises the mode (and lowers it
  as 1/√ρ); `lowest` is order-free and its band brackets it.

## 5. Risks and open questions

1. **Lumped models that look precise** (R§3, pitfall 3). The values of h, contact conductance and εr dominate the error. The mitigation is bands and assumptions in every reply. Whether to add a measured-calibration dial (`measured=`), as `tip_ok` has, is open.
2. **Isothermal parts.** A long aluminium extrusion with a hot motor at one end is not isothermal. Splitting a part into several nodes needs a Field and Map, which is out of scope until a probe asks for it.
3. **Temperature as a dimension.** Plain °C floats follow existing practice, but °C and K could be confused in sums. Adding a temperature dimension to `core/units.py` would touch every compound dimension's exponent tuple. Decide before P3.
4. **Analyses yielded from `checks()`** reuse `depends_on`, deferral and `--only` at no cost, but they mix setups in with checks. A separate `analyses()` method would be cleaner but needs new plumbing. P1 takes the `checks()` route, and the after-probe judges it.
5. **Thermo-elastic growth is free expansion only.** Constrained mismatch, such as aluminium bolted to steel, gives stress and bowing that P5 does not model. The reply says so.
6. **Transient behaviour** (warm-up, duty cycles) is out of scope. Everything here is steady state (R§5, which argues against FMI as the core).
7. **Facet keys and patterns.** Instance keys (`posts[3]`) change when a pattern's count changes. Entries then miss, which is safe but slow.
8. **Monolithic solve for strong coupling** (R§2). If a loop needs more than about 20 sweeps in practice, a group could solve one Newton system instead. Deferred until a probe shows the need.
9. **Assumed numbers.** The cap of 50, the 0.01 K tolerance, ω₀ of 0.5, h of 10 W/m²K (P3: replaced by a derived 5, 2.5 to 10) and the router budget of 10s are design choices, not sourced figures. P3's research pass should replace the h and h_c defaults with sourced ranges.
