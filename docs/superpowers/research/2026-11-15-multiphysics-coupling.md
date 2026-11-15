# Research: coupling analyses on one assembly model (the "backbone")

**Date:** 2026-11-15. **Question:** how should aicad let analysis plugins (thermal, RF, vibration, ...) share one model
of an assembly and compose, so that RF reads the geometry that thermal expansion deformed? The owner floated a
blackboard; the working idea is plugins that declare their reads and writes and run in dependency order. This note
checks both against the frameworks that already do this, using their own docs and papers.

## Summary

- **Every mature framework splits the problem the same way.** Each analysis is a unit with **declared inputs and
  outputs**: OpenMDAO components, GEMSEO disciplines, preCICE participants, MOOSE apps and FMUs. A **separate
  orchestrator** decides the order and any iteration. The data passed between units is either named scalars and arrays
  (OpenMDAO, FMI) or fields on meshes, with an explicit **mapping** step between meshes (preCICE, MOOSE, Ansys).
  None of them lets units write freely to a shared store and schedule themselves.
- **One-way chains are the common case. Loops are named and solved on purpose.** Ansys and preCICE treat one-way
  transfer as the default whenever the feedback is weak. A loop is solved by fixed-point iteration (Gauss-Seidel or
  Jacobi), sped up with Aitken relaxation or quasi-Newton, or by a monolithic Newton solve when the coupling is strong.
- **Recommendation: a typed dataflow over the shared mechanism model**, in the style of OpenMDAO and GEMSEO, scaled
  down:
  - plugins declare which facets they read and write, with units;
  - the scheduler orders them from those declarations;
  - each plugin result is cached under a content hash of what it read, the way aicad's check cache already works;
  - loops are explicit groups that run Gauss-Seidel with Aitken relaxation and a convergence report.

  A pure blackboard would not help. Its draw is opportunistic control, and here that role already belongs to the AI
  agent, which picks the next analysis to ask for. Inside the runtime, what we need is determinism and caching. Two
  ideas from it are worth keeping: one shared store everyone can read, and provenance on every entry.
- **First plugins to prove the plumbing:**
  1. a lumped thermal network, with heat sources taken from the W3 electrics currents;
  2. thermo-elastic growth of the mechanism's bodies and ports;
  3. a lumped RF detuning check that reads the deformed geometry.

  Then close one real loop: copper resistance against temperature (electrics and thermal).

## 1. How the established frameworks structure coupling

**OpenMDAO** (NASA; [Gray et al. 2019, SMO 59:1075](https://mdolab.engin.umich.edu/bibliography/Gray2019a)).
- **Units of work:** *components* declare inputs and outputs with units. Connecting two variables with different
  units converts the value automatically
  ([units](https://openmdao.org/newdocs/versions/latest/features/core_features/working_with_components/units.html)).
- **Groups and linking:** components sit inside *groups*. Variables are linked by `connect` or by promotion to a
  shared name. A promoted output name must be unique at each level of the hierarchy, while many inputs may share one
  name ([linking](https://openmdao.org/newdocs/versions/latest/basic_user_guide/multidisciplinary_optimization/linking_vars.html)).
  This is a single-writer rule for every piece of data.
- **Execution order:** `auto_order` sets the order from the dependency graph. A cycle stays together and is placed
  correctly relative to everything outside it
  ([auto_order](https://openmdao.org/newdocs/versions/latest/features/experimental/auto_order.html)).
- **Solvers:** each group carries its own nonlinear solver. A feed-forward group needs none. A cycle needs
  NonlinearBlockGS (gradient-free, with optional Aitken) or Newton (when derivatives are cheap)
  ([PracticalMDO](https://openmdao.github.io/PracticalMDO/Notebooks/ModelConstruction/types_of_solvers_and_when_to_use_them.html)).
- **Derivatives:** OpenMDAO's distinguishing feature is efficient coupled derivatives for gradient-based
  optimisation ([Gray 2019](https://mdolab.engin.umich.edu/bibliography/Gray2019a)).

**GEMSEO** (Python; [docs](https://gemseo.readthedocs.io/en/6.0.0/overview.html)).
- *Disciplines* declare input and output **grammars** (JSON-schema based).
- An *MDA* solves the coupled set by Gauss-Seidel, Jacobi, Newton, quasi-Newton or a hybrid. Formulations (MDF, IDF,
  bi-level) are chosen separately from the disciplines.
- Each discipline has a **cache keyed by an xxHash of its flattened inputs**. It can hold the last call, all calls in
  memory, or all calls in HDF5, and can treat inputs within a tolerance as equal
  ([cache](https://gemseo.readthedocs.io/en/6.2.0/data_persistence/cache.html)).

**preCICE** (partitioned multiphysics; [Chourdakis et al. 2022, preCICE v2](https://arxiv.org/abs/2109.14470), peer
reviewed in [Open Research Europe](https://doaj.org/article/70ddad740ef448bfaf924767a40de90f)).
- **Adapters:** solvers stay black boxes behind an *adapter*. preCICE itself "has no notion of physics"
  ([paper](https://arxiv.org/pdf/2109.14470)).
- **Coupling schemes:** uni- or bi-directional, serial or parallel, explicit (one exchange per time window) or
  implicit (iterate within the window until the coupling conditions hold).
- **Checkpointing:** an implicit scheme makes each solver save its state and restore it between iterations.
- **Acceleration:** Aitken under-relaxation, or the quasi-Newton methods IQN-ILS and IQN-IMVJ, which the paper calls
  more efficient and robust for most applications. The paper also warns that combining several pairwise implicit
  couplings can be numerically unstable.
- **Mesh mapping:** nearest-neighbour, nearest-projection or RBF.
  - *Consistent* mapping reproduces constant data, for quantities like temperature or displacement.
  - *Conservative* mapping preserves sums, for quantities like force.

**MOOSE MultiApps and Transfers** (INL).
- **MultiApps:** a main app holds *MultiApps* of independent sub-apps. Each sub-app normally has its own mesh and
  physics and can nest further ([MultiApps](https://mooseframework.inl.gov/syntax/MultiApps/)).
- **Transfers:** these move data between apps, parent to sub before execution and sub to parent after. Field
  transfers use interpolation, nearest-node, projection or copy; postprocessor and scalar transfers carry single
  numbers ([Transfers](https://mooseframework.inl.gov/syntax/Transfers)). Sub-apps never transfer data directly to
  each other, so the order is forced by the hierarchy.
- **Fixed-point iteration:** Picard (linear convergence, optional relaxation), secant or Steffensen. Acceleration
  belongs in one app only ([FixedPointAlgorithms](https://mooseframework.inl.gov/syntax/Executioner/FixedPointAlgorithms/)).

**FMI 2/3 and SSP** (Modelica Association; [FMI 3.0](https://fmi-standard.org/docs/3.0)).
- **FMUs:** an FMU is a packaged model that exposes Model Exchange (an ODE for the importer's solver), Co-Simulation
  (its own solver, advanced by `fmi3DoStep` between communication points) or Scheduled Execution.
- **Rollback:** an FMU can optionally save and restore its full state (`fmi3GetFMUState`), which iterative master
  algorithms need.
- **SSP:** describes how FMUs are wired, with parameter sets and unit definitions for automatic conversion
  ([SSP 2.0](https://ssp-standard.org/docs/2.0)).
- **Master algorithms:** the co-simulation survey separates **Jacobi** (all units exchange at time t, easy to
  parallelise) from **Gauss-Seidel** (sequential, more accurate). It finds that strong (iterative) coupling is the
  most accurate and the slowest, needs rollback, and that a black-box unit must provide its own rollback
  ([Gomes et al. 2018](https://arxiv.org/pdf/1702.00686)). FMI is built around time stepping.

**Modelica and ModelingToolkit (acausal).**
- **Connectors:** connectors carry *across* (potential) and *through* (flow) variables. The equations have no fixed
  input or output direction, and causality is assigned when the whole model is compiled
  ([Modelica by Example](https://mbe.modelica.university/components/connectors/)).
- **ModelingToolkit (Julia):** does this symbolically, with index reduction and automatic parallelisation
  ([Ma et al. 2021](https://arxiv.org/abs/2103.05244)).
- **Fit:** acausal modelling is ideal *inside* a physical network, such as a thermal RC network or a circuit. It is
  not how separate tools exchange data.

**Ansys Workbench and COMSOL.**
- **Ansys project schematic:** a dataflow of *cells* (Engineering Data, Geometry, Model, Setup, Solution).
  - Linked systems share geometry and model cells upstream.
  - Each cell carries a state, such as Up to Date, Refresh Required or Update Required, and a change upstream marks
    every dependent cell stale ([cell states](https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/wb2_help/wb2h_understandingstates.html)).
  - A thermal Solution cell dragged onto a structural Setup cell maps body temperatures across
    ([SimuTech](https://simutechgroup.com/link-thermal-analysis-to-independent-structural-analysis/)).
- **Ansys coupling methods:** Ansys names two.
  - *Load-transfer* runs separate analyses one-way or two-way. It suits weak coupling and dissimilar meshes, and
    one-way requires that the feedback is known to be insignificant.
  - *Direct* coupling uses coupled elements and suits strong interactions
  ([coupled-field types](https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/ans_cou/Hlp_G_COU1_2.html)).
- **COMSOL:** the same split appears as *fully coupled* (one Newton system) against *segregated* (physics solved in
  turn until convergence). Segregated uses less memory and reaches the same answer when it converges
  ([COMSOL blog](https://www.comsol.com/blogs/solving-multiphysics-problems)).

**CSDL** (Python, LSDO lab): a recorder turns Python code into a bipartite DAG of variables and operations, which is
then optimised and run ([CSDL docs](https://csdl-alpha.readthedocs.io/en/latest/src/basics/recorder.html)). It is the
fine-grained, compiled end of the same dataflow idea.

**Blackboard systems.**
- **Origin:** Hearsay-II integrated independent *knowledge sources* through a global working memory, the blackboard.
  Control was a data-directed scheduler with a focus of attention
  ([Lesser & Erman, IJCAI 1977](https://ijcai.org/proceedings/1977/191)).
- **Where it survives:** detection and tracking (C4ISR), game AI, RADARSAT-1 mission planning, OCR and media
  annotation ([Wikipedia, with its sources](https://en.wikipedia.org/wiki/Blackboard_system)). These are problems
  where the order of reasoning is not known in advance and partial hypotheses compete.
- **Costs** ([McManus, NASA](https://ntrs.nasa.gov/api/citations/20040121017/downloads/20040121017.pdf)):
  - central control is a known bottleneck;
  - concurrency control and dispatch can cost more than small knowledge sources save;
  - the design is "a difficult process" with ad hoc tooling.
- **Fit for engineering analysis:** none of the coupling frameworks above use a blackboard. Their dependency structure
  is known before anything runs, so they schedule statically.

### Comparison

| Framework | Unit of work | Shared state | Order and coupling | Mesh/data mapping | Caching / staleness | Fit for aicad |
|---|---|---|---|---|---|---|
| OpenMDAO | Component (declared I/O, units) | Named vectors, one writer per name | Groups; DAG order; NLBGS (Aitken) or Newton on cycles | None (arrays) | Re-runs the loop; pre/post sets run once | **Contract and solver model** |
| GEMSEO | Discipline (I/O grammars) | Named data | MDA: GS, Jacobi, Newton, quasi-Newton | None | **Per-discipline input-hash cache** | **Caching model** |
| preCICE | Participant via adapter | Fields on interface meshes | Explicit or implicit; Aitken and IQN; checkpoints | NN, NP, RBF; consistent or conservative | n/a (runtime coupling) | Mapping rules, acceleration |
| MOOSE MultiApps | App with own mesh | Fields and postprocessors | Hierarchy; Picard, secant, Steffensen | Many transfers | n/a | Hierarchy, scalar transfers |
| FMI/SSP | FMU (black box) | Typed variables, units | Master: Jacobi or GS, rollback | None | FMU state save/restore | Export target later, not core |
| Modelica/MTK | Equation component | Acausal connectors | Global symbolic solve | n/a | n/a | **Inside** a thermal network |
| Ansys WB / COMSOL | Cell or physics node | Shared geometry and mesh | One-way default; two-way iterate or monolithic | Mapped loads | **Stale-cell states** | Staleness UI, one-way first |
| Blackboard | Knowledge source | Global hypotheses | Opportunistic controller | n/a | n/a | Store idea only |

## 2. Shared state, units, mapping, versioning, convergence

- **What is shared.** Three kinds of data move between units:
  - scalars and small arrays with units (OpenMDAO, FMI, MOOSE postprocessors);
  - fields on a discretisation (preCICE, MOOSE);
  - the geometry itself, which Workbench shares upstream as cells.

  Every framework names a unit for each value. OpenMDAO and SSP convert at the connection, not inside the analysis.
- **Mapping is where coupled analyses go wrong in practice.**
  - NASA's Roman telescope STOP chain runs thermal (SINDA), then a temperature map, then NASTRAN, then optics. Its
    first lesson is "Incorrect mapping is bad and needs attention". It verifies the mapping group by group before
    production runs, and keeps overlapping groups and offset geometry out
    ([Liu & McDonald, TFAWS 2023](https://tfaws.nasa.gov/wp-content/uploads/IntegratedModeling.pdf)).
  - preCICE's consistent and conservative split is the minimum vocabulary: map a temperature consistently, a heat
    load or force conservatively ([paper](https://arxiv.org/pdf/2109.14470)).
- **Versioning and staleness.**
  - Workbench marks cells stale on any upstream change
    ([states](https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/wb2_help/wb2h_understandingstates.html)).
  - GEMSEO keys results on an input hash
    ([cache](https://gemseo.readthedocs.io/en/6.2.0/data_persistence/cache.html)).
  - FMI exposes state snapshots for rollback ([FMI 3.0](https://fmi-standard.org/docs/3.0)).
- **One-way against two-way.** One-way is valid when the feedback is insignificant
  ([Ansys](https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/ans_cou/Hlp_G_COU1_2.html)). Two-way couplings
  iterate to a fixed point and need:
  - a convergence measure;
  - an iteration cap, since COMSOL's segregated solve simply stops at the cap
    ([COMSOL](https://www.comsol.com/blogs/solving-multiphysics-problems));
  - relaxation or quasi-Newton acceleration
    ([preCICE](https://arxiv.org/pdf/2109.14470), [MOOSE](https://mooseframework.inl.gov/syntax/Executioner/FixedPointAlgorithms/)).

  For strong coupling, a monolithic solve is recommended
  ([COMSOL](https://www.comsol.com/blogs/solving-multiphysics-problems)). Explicit, time-stepped co-simulation has its
  own stability limits that depend on the system being simulated ([Gomes 2018](https://arxiv.org/pdf/1702.00686)).

## 3. Cheap models at the early design stage

- **Lumped models are established and good enough for sizing.**
  - Lumped-parameter thermal networks are the standard first tool for electric machines, alongside FEA and CFD. That
    review weighs the strengths and weaknesses of each and flags parameter identification (contact conductances,
    convection coefficients) as the main source of error
    ([Boglietti et al., IEEE TIE 2009](https://iris.polito.it/handle/11583/1938008)).
  - An equation-based reduced thermal model for power electronics was validated against Ansys Icepak, with large
    speed-ups and fast re-evaluation ([Padmanabhan 2024](https://arxiv.org/abs/2403.03268)). The abstract gives no
    error figures.
  - **Implication:** the network solve is cheap, so the work goes into parameters, and the reply should say where a
    conductance was assumed.
- **Chains from thermal through structure to the RF or optical answer are a known, valuable pattern.**
  - STOP analysis is the canonical case
    ([TFAWS](https://tfaws.nasa.gov/wp-content/uploads/IntegratedModeling.pdf)).
  - MIT Lincoln Lab used combined thermal, structural and optical analysis to predict a 37 m radio telescope's gain
    loss under daily temperature swings. The results set radome thermal control and subreflector recalibration
    ([Doyle 2010](https://openaccess.library.uitm.edu.my/Record/mit_52715/Description)).
  - This is the owner's "RF reads thermal" example, at telescope scale.
- **Simple RF detuning is analytic.** A patch antenna resonates at f = c / (4(L+ΔL)√εr) for the folded patch
  studied, and under strain ε shifts to f₀/(1+ε) ≈ f₀(1−ε). The measured shift was about 0.73 to 0.79 kHz per µε,
  against a predicted 0.92 kHz per µε. The gap is attributed to how εr changes with strain
  ([Yi et al., SPIE 2011](https://tentzeris.ece.gatech.edu/spie11_yi.pdf)).
  - A thermal strain α·ΔT feeds the same formula. So "RF detuning from thermal growth" is a closed-form plugin, and
    it needs only a body's temperature and its material's α and εr, not a field solver.
  - Anything beyond that, such as patterns or coupling between antennas, needs a full-wave solver. That is a later,
    optional external adapter.
- **Modal.** aicad's R3 already solves a first mode from its lumped stiffness. A modal plugin that reads stiffness
  and mass from the shared model, and temperature-adjusted moduli when present, fits the same contract.

## 4. Reproducibility, caching and partial re-evaluation

- **Build-system theory gives the vocabulary**
  ([Mokhov, Mitchell & Peyton Jones, JFP 2020](https://www.microsoft.com/en-us/research/publication/build-systems-a-la-carte/);
  [PDF](https://www.microsoft.com/en-us/research/uploads/prod/2018/03/build-systems-a-la-carte.pdf)). A build system
  is a **scheduler** (the order) plus a **rebuilder** (whether to rebuild).
  - *Minimality:* run each task at most once, and only if it depends on a changed input.
  - *Early cutoff:* stop when a rebuilt value comes out unchanged.
  - *Verifying traces* store hashes. *Constructive traces* also store values, so they can be shared across machines.
  - *Static (applicative)* dependencies allow a topological schedule. *Dynamic (monadic)* ones need a suspending
    scheduler.
- **aicad already has a constructive trace for checks.** `src/aicad/check_cache.py` keys each check on a Merkle digest
  of what it reads, and narrows that to exactly the operands where the reads are known. Plugin results should go
  through the same machinery. Early cutoff is the important addition: if a thermal re-solve gives the same
  temperatures, RF must not re-run.
- **Floating-point equality:** GEMSEO's tolerance-based input equality is the practical answer for iterated values,
  which otherwise never hash equal
  ([cache](https://gemseo.readthedocs.io/en/6.2.0/data_persistence/cache.html)).
- **Loop outside the optimiser:** OpenMDAO's pre/opt/post grouping runs once whatever does not depend on the
  optimisation loop
  ([pre_opt_post](https://openmdao.org/newdocs/versions/latest/features/experimental/pre_opt_post.html)). This is the
  same idea for a design loop.

## 5. Recommendation for aicad

**Architecture: a static, typed dataflow over the shared model, with explicit coupling groups.** This is OpenMDAO's
and GEMSEO's contract, Workbench's staleness and aicad's own check cache. FMI-style co-simulation is the wrong core:
aicad's analyses are steady-state or quasi-static and run in-process, and FMI's machinery is about time stepping and
black-box rollback. Keep FMU export as a later adapter. Modelica-style acausal solving belongs *inside* the plugins
that are networks (thermal RC, circuits), not between plugins.

**On the blackboard, honestly.** What the owner wants from it is real:
- one shared model every plugin can read;
- new subsystems that compose without knowing about each other.

The dataflow gives both, because a plugin names *facets*, not other plugins. What a pure blackboard adds is
opportunistic, data-triggered control, and that hurts here:
- results would depend on the order things fired;
- the cache could not prove what a result read;
- control is the known hard part ([McManus](https://ntrs.nasa.gov/api/citations/20040121017/downloads/20040121017.pdf)).

The opportunistic layer already exists: the AI agent reads replies and chooses the next query. Keep it there.

**Minimum abstractions.**
1. **Backbone = the `Mechanism`** from the 2026-11-14 spec: bodies, coordinates, poses, members and ports. Extend it
   with materials and the electrics graph. Plugins attach data to *its* entities (a body, a port, a member, a net),
   so most "mesh mapping" becomes keyed lookup. A plugin with its own discretisation must ship explicit
   consistent or conservative maps, and the maps must be checked as in STOP.
2. **Facets:** typed, unit-carrying values keyed by entity, for example `temperature[body]: K`,
   `heat[body]: W`, `strain[body]`, `frame_offset[port]: mm`, `f_res[antenna]: Hz`. Each facet has **one writer**,
   by OpenMDAO's promotion rule. Facets are read-only to everyone else.
3. **Plugin contract:** `reads`, `writes` (facet names), `assumes` (parameters it defaulted, surfaced in the reply)
   and `solve(view) -> values`, plus an optional `residual` for loops. The plugin is pure, with no hidden state, so
   it can be cached.
4. **Scheduler:** topological order from the declarations. Strongly connected components become **coupling groups**
   that run Gauss-Seidel to a tolerance and an iteration cap, with Aitken relaxation, as in OpenMDAO NLBGS, preCICE
   and MOOSE. Each group reports its iterations and final residual, and fails loudly when it does not converge.
   One-way is the default. A two-way edge must be declared and justified.
5. **Rebuilder:** a constructive-trace cache keyed on the hashes of what each plugin reads, with early cutoff and a
   tolerance for iterated floats (GEMSEO). Each value carries provenance: the plugin, its inputs' hashes and its
   assumptions.
6. **Queries:** checks (`temp_ok`, `detune_ok`, `mode_ok`) read facets, which keeps the mechanism spec's "checks as
   queries" rule.

**Staged path.**
- **P1, lumped thermal network.**
  - Nodes are bodies. Conductances come from contact patches and materials, and convection from exposed area.
  - Heat comes from the W3 electrics, which already have current at every link: I²R and driver losses.
  - The solve is acausal inside (a linear system) and writes `temperature[body]`.
  - Proves: facets, units, the cache and staleness.
- **P2, thermo-elastic growth.**
  - Reads `temperature` and the materials, writes body strain and the shifts of port frames, and feeds them into
    `moves`, clearance and the R3 stiffness checks.
  - Proves: one-way chaining into geometry the mechanism already owns.
- **P3, RF detune.**
  - A declared antenna part, by the patch formula, reading `strain` and `temperature`.
  - Proves: a third-party plugin composing with two others without knowing them.
- **Then the first loop: copper resistance rising with temperature.** Annealed copper is about 0.393 % per °C
  ([Cirris](https://cirris.com/temperature-coefficient-of-copper/)), so electrics and thermal form a two-way group.
  - Proves: coupling groups, Aitken relaxation and convergence reports.
  - A modal plugin (stiffness and mass to frequencies) is the natural fourth.

**Pitfalls.**
1. **Silent mapping errors.** This is the STOP team's number-one lesson. Test every map against a constant field and
   a conserved total.
2. **Hidden two-way couplings.** Require them to be declared. Chained pairwise implicit couplings can be unstable
   (preCICE), so solve one group per strongly connected component, not pairs.
3. **Lumped models that look precise.** Every defaulted conductance or εr belongs in the reply, as Boglietti's review
   warns.
4. **Cache misses from float noise** inside loops. Use a tolerance equality on loop outputs only.
5. **Facets that let any plugin write anything.** That reintroduces the blackboard's order dependence.
6. **Build-time budget.** The router's cold build is capped. Plugins run on query, not on every build, and their
   results go through the check cache.
