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
its objects; the framework never names them), with FMI's habit of a declarative description beside the code.

- **One registration point.** `aicad.analysis.kits.AnalysisKit`, registered by the kit's own package on import
  (`KIT = register(AnalysisKit(...))`). A built-in kit is listed once, one line in
  `aicad.analysis.builtin_kits.BUILTIN`, which the registry imports on first read (explicit registration, no entry
  points: the list is the order, and the order is the help pages' and the tables'). A kit registered by anyone else
  (a test's toy, a project's own) joins after the built-in ones; `kits.registered(kit)` holds one for a block.
- **What a kit declares**, every field read by the core and none named by it:

  | field | what the core does with it |
  |---|---|
  | `facets` | `Facet`s (name, per, unit, `shape` scalar or vec3, `tol`, mapping, `fallback`) join `FACETS`; vec3 values and bands are stored and checked by the scheduler and the facet store |
  | `fallbacks`, `plugins` | fallback writers (`default_fallbacks(names)` makes each facet's) and the plugins a user asks for; `aicad help analyses` lists both; `stored=False` keeps a kit's fallbacks out of the facet store |
  | `views` | `KitView(name, "module:function", keyed="value"\|"identity")`: a backbone view on a subtree, read by its kernel reader from `aicad.analysis.kernel.subtree.Subtree`; per-scope views a solver adds itself (`Backbone.provide`) |
  | `solvers` | `Solver(declaration, "module:function", writes, plugins, tables, kind, json_key, absent)`: a declaration that solves facets on its assembly. The check runner solves each requested one before the checks spread (`CheckRun.solves`); `aicad analyse` and `--only <kind>` print its tables; `covering(path, facet)` finds the one an existing check reads |
  | `model` | `"module:function"` of the facets every model has (the electrics kit's), for `aicad analyse` |
  | `readers` | `Reader`s: the checks that read its facets (`aicad help analyses`). A check names what it reads with `Declaration.facet_reads() -> ((facet, part), ...)`, and the check cache leaves it unkept in a run that solves one (`cables_ok`'s current rule reads `temperature[cable]` so: no kit is named) |
  | `codes` | `Code(code, means, analysis_only=True)`: allowable (`diagnostics.allowable()`), and never `unused-allow` in a build (`analysis_codes()`) |
  | `materials` | `MaterialProperty(name, unit, means, parse, default, example)`: a key of `[materials.<name>]` beside `density` (`Profile.material_props`; alone for a built-in material), looked up by `kits.material_property(name, material, profile)`, the kit's table as the default; `aicad help project` lists it |
  | `topic` | `Topic(name, page, summary, resource)`: `aicad help <name>`, its line in `aicad help`, and `aicad://reference/<name>` |
  | `tables`, `asking` | how `aicad analyse` prints each facet (`Table`: hide zeros, a total, the default, a cell renderer) and the kit's paragraph of `aicad help analyses` |
  | `words` | the terms the core must never name (the architecture test's), beside its module, codes and plugin names |

- **Kernel functions are strings** (`"module:function"`), so a kit's declaration and the registry stay pure
  (`aicad.analysis` imports no OCP and no kit; the kit's kernel side lives in `aicad/kits/<name>/kernel/`).
- **What a new kit touches.** Its own package, `aicad/kits/<name>/` (its declarations, plugins, help page and kernel
  side), its tests, and one line of `builtin_kits.BUILTIN`. Two kits written in parallel (RF and vibration, say)
  meet only on that list. A kit reads another's facets by name (RF reads `strain`); it may import another kit's
  record types (the electrics kit reads `thermal.source`'s records).
- **Held by tests.** `tests/analysis/test_kit_contract.py` registers a toy kit (`tests/analysis/toy_kit.py`: a facet
  with a fallback and its own view, a plugin, a deferred check with its own code, a help topic and MCP resource, a
  material property, an analyse table and JSON list, a solve cached by the facet store) and drives every command with
  it, with no edit to `src/aicad`. `tests/architecture/test_analysis_kits.py` fails when a core module names a kit's
  module, code, plugin or word (`thermal`, `temps_ok`, `heat`, `too-hot`, ...) beyond the recorded exceptions (the
  same English word in another sense), and the audit's `core_kit_terms` ceiling caps the total.
- **As built.** The `declared` kit is the core's own (`aicad.analysis.fallbacks`: `temperature`, `modulus`). The
  electrics facets are the `electrics` kit (`aicad.kits.electrics_facets`, its views in `kernel.heat_reader`); thermal
  is the `thermal` kit (`aicad.kits.thermal`: `thermal_data`, `thermal_network`, `help`, `kernel.thermal_reader`),
  with `conductivity` as its material property. Every user spelling is unchanged (`from aicad import thermal`,
  `thermal.source/network/temps_ok/FREE_AIR/convection`); the old module paths (`aicad.thermal`,
  `aicad.analysis.electrics`, `aicad.analysis.thermal_data`, `aicad.analysis.thermal_network`,
  `aicad.kernel.heat_reader`, `aicad.kernel.thermal_reader`) are alias shims of the moved modules (E7's pattern).
  `aicad analyse`'s output and every plain build are unchanged; the facet store's keys changed once (a plugin's
  setup is keyed by its class's module, which moved), and the check cache's once (the profile's new
  `material_props`).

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
  plain build never touches the store). A user's plugin is solved every run.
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
  exp(−(4πε/λ)²) for rms surface error ε), with rf importing nothing of thermal.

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
