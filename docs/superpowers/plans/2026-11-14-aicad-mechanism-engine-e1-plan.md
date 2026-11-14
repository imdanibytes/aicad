> **Controller's amendment (2026-11-14), adopted over the plan below where they differ.** E1 is a refactor with no
> user-visible gain, and its risk is that the eight builders' behaviour drifts. So: (a) the golden harness (task 1) is
> recorded in the cloud env (not theaiserver: Daniel's standing rule for this thread), as declaration fingerprints
> plus the examples' existing turns tests; (b) every kind gets `kinematics()` first, with its `sweep` delegating to
> today's builder, so `turns_ok` dispatches through the protocol with no isinstance chain and goldens stay identical
> trivially; (c) the one generic builder is then written from the protocol and takes over kind by kind (slides, grid,
> swing + follower, linkage) only where it reproduces the goldens byte for byte; (d) gear meshing, planetary and the
> belt-sign deferral stay kind-owned sweeps behind the protocol (they are genuinely kind-specific: composition does
> not mean one function for everything); (e) mixed lists (slide + swing + linkage) and nested linkages are enabled at
> the end of E1 through the generic builder, as their own results-changing commit, because that is the first gain
> the probes need.

# E1 plan: `aicad.mechanism` and one `turns_ok` builder

**Spec:** `docs/superpowers/specs/2026-11-14-aicad-mechanism-engine-design.md` §2.1–2.2, §3, §4 (E1).
**Goal:** every motion kind that `turns_ok` takes goes through one `Mechanism`, and one builder makes the kernel's `RigidSweep`/`Swept` from it. The declarations stay byte-identical, so every result stays identical. The kernel (`kernel/measure/*`) is not touched in E1.

## 1. How `turns_ok` works today (`src/aicad/kits/mech/checks.py`)

`turns_ok` (1213) is an `isinstance` chain that dispatches to eight builders. It also checks the arguments, and those `_bad` messages must stay word for word.

| Builder | Steps / bound fields | Pairs, in order | Kind-specific fields |
|---|---|---|---|
| `_slide_turns` 504 → `_stroke` 379 | `between`, `ts`, `stroke=|p1-p0|`, `straight=True` | rest(∅) + moving×still (`_set_apart` → `pressed`) + also + chained loops + `_belt_pairs` | `slide=`, `allow`, `belts` (`_moving_belts` 355), `Roll` halves for chains |
| `_grid_turns` 1064 | per class: line (`_line` 1202) or `_Grid` 948 | classes by `_relative` 902 (rides, belts' `deform`, cables) | `_as_axes`/`_Together` 989–1058, `bent`, `what`, `Swept` |
| `_swing_turns` 792 | `between`, `stroke=0`, `swing=(about, span, moving)` | moving×still + belt pairs + follower pairs + also | `followers`, `named=own_axis(...)` |
| `_linkage_turns` 840 → `linkage_sweep` 880 | `between`, `stroke=1.0`, `planar=(origin, n, frame, ((units, w, s),...))` from `Linkage.rates` | link×link (minus pin bolts and catches) + moving×still + also | `bears` (rides) |
| `_train_turns` 673 (gears) | sampled only, no `between` | link pairs + also | `slack`, `slack_along`, `engaged`, `fix_for`, `apart_*` |
| `_lift_turns` 707 → `_lift_stroke` 722 | `between`, `stroke=max translation` | gear links (rest) + nuts×still + also + chained + belts | `belt_links`/`resolve(signs)`, `still_pulleys`, ridden screws, `slide` when there is one lift |
| `_pair_turns` 608 | sampled one period | (a, b) | mesh slack and engaged |
| `_planetary_turns` 155 | sampled crank | (sun, planets), (planets, ring) | `planar_motion` poses |

**Shared by all:** unit sets (`_units` 256, `_leaves` 278, `_assemblies` 289, `_still` 313), the export rule (`_children` 470, `motion_of` 423), `also=` (`_also` 637), `_named`, `_set_apart` 414, belts and cables (`_moving_belts`, `_belt_pairs` 362, `_sits_on` 337), sampling (`_steps`/`_span`/`_samples` 587–606).

**Kind-specific:**
- the pair policy (gear kinds never sweep against the still body);
- the bound (stroke, swing, planar or sampled);
- the mesh terms;
- follower solving (done by the kernel);
- belt-sign deferral;
- linkage pins, catches and `bears`.

**Code outside `turns_ok` that imports these internals:**
- `kernel/measure/grid.py:811` imports `_grid_step`;
- `kits/mech/holding.py:39` imports `linkage_sweep`, `_children`, `_leaves`, `own_axis`;
- `kernel/access.py:499` imports `_children`, `own_axis`.

## 2. Design

**Module layout:**
- `src/aicad/mechanism/__init__.py`, pure Python with no OCP imports (the same rule as `core/motions.py`): `Mechanism`, `MotionKind`, `Coordinate`, `Body`, `Pose`, `Rate`.
- `mechanism/units.py`: `_units`, `_leaves`, `_assemblies`, `_still`, `_undrawn`, moved here. `checks.py` re-exports them.
- `mechanism/compose.py`: per-unit composition, extracted from `combine`'s inner `motion()` (`core/motions.py:71`). `combine` and the grid's `_moves_at` (1174) both call it.
- `src/aicad/kits/mech/kinds.py`: the adapters. `SlideKind`, `AxisKind` (today's `_Together`), `SwingKind`, `FollowerKind`, `LinkageKind`, `TrainKind`, `MeshKind`, `PlanetaryKind`.
- `src/aicad/kits/mech/sweep_build.py`: the one builder. It stays in the kit because belts, cables and switch actuators are kit concerns.

**Types:**
```python
@dataclass(frozen=True) class Coordinate: name; lo; hi; at; unit  # "mm"|"deg"
    default_steps: int; sampled: bool; period: float | None
@dataclass(frozen=True) class Body: units: tuple; coordinate: int | None; dependent: bool = False
@dataclass(frozen=True) class Pose: q: tuple; label: str; moves: tuple; t: float | None
Rate = Translate(span, affine) | About(port, span, units) | PlanarRate(origin, n, frame, bounds) | Sampled()

class MotionKind(Protocol):
    motion: object
    def coordinates(self) -> tuple[Coordinate, ...]   # Follower: ()
    def bodies(self) -> tuple[Body, ...]
    def moves(self, values: tuple) -> tuple            # ((unit, Shift|Rotate|Planar|Spin|Roll), ...)
    def label(self, values: tuple) -> str
    def rate(self, lo: float, hi: float) -> Rate
    def touching(self) -> frozenset                    # (id, id): pin bolts, catches, follower on rides_on, rides
    def bearing(self) -> frozenset                     # linkage rides -> RigidSweep.bears
    pair_order: tuple[str, ...]                        # sections: "links","moving_still","between_bodies","followers","extra","belts"
    def links(self) -> tuple                           # fixed pairs (gear links, sun/planets)
    def terms(self) -> dict                            # code, fix, apart_*, slack, slack_along, engaged, fix_for, named, followers, slide
    def deferred(self) -> tuple                        # belt_links (belt trains), else ()
    def signed(self, signs) -> "MotionKind"
    def check_args(self, **given) -> None              # today's per-kind refusals, same text
```

**Dispatch.** Each motion class gets `Exported.kinematics(self) -> MotionKind`. Don't call it `kind`: `Train.kind(member)` exists and so does `Exported.motion_kind`. `Mechanism.__init__` calls `m.kinematics()` for each motion. Pairs and planetaries are call shapes, not motions, so `turns_ok` makes their `MeshKind`/`PlanetaryKind` directly. There are no `isinstance` tests on kinds in the builder.

**`Mechanism(assembly, motions, *, also=(), allow=(), source)`:**
- runs `_children` on each kind's ported parts, so the export rule is applied once;
- merges coordinates that move one part along one line into an `AxisKind` (today's `_as_axes`);
- validates followers (they must ride on the swing's part) and refuses mixed lists with today's message (mixed lists come in E2);
- `still` = units in no body and ridden by no motion;
- `moves(q)` → `Moved`: each unit's motions by level through `compose`;
- `rate(body)`;
- `touching`;
- `relative(a, b)` → the coordinate indices that move a and b apart (today's `_relative`, with `deform`);
- `step(positions)` replaces `_grid_step` (a shim keeps the old name for `grid.py:811`).

**`poses(over=None, steps=None)`:**
- one coordinate: t over `ts`, value `lo + t·(hi−lo)`, both ends; a sampled coordinate uses `_samples` (no end unless `over` is given);
- several coordinates: each one's line with the others where they are built (`_line`). The kernel-chosen grid lines stay in `_Grid`, which now holds the Mechanism's axes.

**Nesting.** A `Body`'s units are leaves. A unit's holder chain (`owner`) inside another body is resolved by `compose` exactly as `combine` does: a turning holder is applied level by level; otherwise turns come first, then the summed shifts per frame. An exported travel needs no kind of its own: `motion_of` returns the declaration, whose `frame` is its own assembly.

**The one builder, `sweep(mech, *, steps, over, also, allow, name)`:**
1. `deferred()` not empty → `RigidSweep(belt_links=..., resolve=lambda s: sweep(mech.signed(s), ...))`.
2. More than one coordinate → `Swept` of classes by `mech.relative` (today's `_grid_turns` logic, now on `Mechanism`).
3. Otherwise, pairs come from the kind's `pair_order` sections, in that order (this keeps today's order exactly), then `_set_apart`, then belts. Bound fields come from one table, `{Translate: …, About: …, PlanarRate: …, Sampled: …}[type(rate)](rate)`, mapped to `stroke`/`straight`/`swing`/`planar`/`between`. That is a lookup on the rate's type, not on the motion kind.

**What stays kind-specific:** mesh terms, planetary poses (`planar_motion`), lift `still_pulleys`/ridden screws (inside `TrainKind.links()` and `bodies()`), and belt signs. All of it is reached through protocol data, never through branches in the builder.

## 3. Tasks (tests first, each one red then green)

1. **Golden harness (M).** New `tests/mech/test_e1_turns_golden.py` and `tests/mech/golden/turns_decls.json`.
   - **Coverage:** every `turns_ok` in the examples (chair, gearbox, plotter, plotter_axis, reducer, router + `lib/stage.py`, `variants/weak_router.py`, slide, stage, vise) and `tests/fixtures/plotter_probe*`.
   - **What it does:** construct the root, call each part's `checks()` the way `kernel.measure._run_part` does, and fingerprint every `RigidSweep`/`Swept`: every field, the pair paths in order, the steps' labels and motions, `between` at the `ts` and at t=0.37, `resolve({±1})`, `grid.line(k, ·)` samples, the `planar` bounds.
   - **Results golden:** `aicad build … --checks --only turns( --json` (name, pass, message, values), recorded on theaiserver for the router and plotter.
   - Record both on the current code before anything changes. This test is the identity oracle for every later task.
2. **Core (S–M).** `mechanism/` types, `units.py`, `compose.py`; `combine` reimplemented on `compose`. Red tests: `tests/mech/test_e1_mechanism.py` (compose equals combine on hand cases). Verify: `tests/kernel/test_units.py`, `tests/reach/test_g2b_reach.py`.
3. **Slides (M).** `SlideKind` (chains → `Roll` bodies), the single-slide builder path, `poses()`. Red: poses and labels equal `slide.label`/`shift`; the decl equals the golden. Verify: `test_slide.py`, `test_r1_chains.py`, `test_vise.py`, goldens.
4. **Grid (L, the riskiest).** `AxisKind`, `Mechanism.relative`, classes, `_Grid` from the Mechanism, the `_grid_step` shim. Verify: `test_two_axes.py`, `test_r1_turns.py`, `test_r1_nested_slide.py`, `test_fuzz_turns.py`, `test_fuzz_w3_turns_caches.py`, plotter and router goldens.
5. **Swing + Follower (M).** Verify: `test_swing.py`, `test_w1_cable_turns.py`, `test_plotter_axis.py`, goldens.
6. **Linkage (M).** `LinkageKind`; `linkage_sweep` becomes a wrapper over the builder that `holding.py` keeps using. Verify: `test_linkage.py`, `test_holding.py`, `test_fuzz_holding.py`, `test_chair.py`.
7. **Trains, pairs, planetary (L).** `TrainKind` (gear / lift / belt-deferred), `MeshKind`, `PlanetaryKind`. Verify: `test_turns.py`, `test_train.py` (slow), `test_lead_screw.py`, `test_belt_motion.py`, `test_reducer.py`, gearbox, slide and stage goldens.
8. **Delete and rewire (S).**
   - `turns_ok` keeps its argument refusals and then calls `sweep(Mechanism(...))`.
   - Delete the eight builders, `_stroke`, `_moves_at`, `_line`, `_as_axes`.
   - Keep shims for `access.py:499`, `holding.py:39`, `grid.py:811`.
   - Red: a test that greps `checks.py` and finds none of the old builder names.
9. **Fuzz (M).** `tests/mech/test_fuzz_e1_mechanism.py`, Hypothesis with `ci` and `fuzz` profiles (`AICAD_FUZZ_E1`). Random slide, swing and linkage machines, nested and turned. Invariants:
   - `moves(at built q)` is the identity (zero Shift, Rotate, Planar, Spin);
   - poses lie within every range, include both ends, and come in order;
   - a single coordinate's `moves` equals the kind's `to()`;
   - `compose` equals `combine`;
   - the slide list's order never changes the set of `Swept` classes;
   - the check-cache key (`check_cache._canon`) is the same in two fresh processes.

**Fast loop:** `uv run pytest -n auto -m "not slow" tests/mech/test_e1_turns_golden.py tests/mech/test_e1_mechanism.py tests/mech/test_slide.py tests/mech/test_swing.py tests/mech/test_turns.py tests/mech/test_a1_turns.py tests/mech/test_r1_nested_slide.py tests/mech/test_linkage.py tests/mech/test_holding.py tests/mech/test_fuzz_turns.py tests/kernel/test_units.py`

**Before the merge, on theaiserver:** `test_train.py`, `test_r1_turns.py`, `test_plotter.py`, `test_router.py`, `test_r2_weak_router.py`, the full suite and the budgets.

## 4. Risks and open questions, ranked

1. **Pair order or a field drifting** (a `pair_order` section, `slide=`, `bent`, `named` order) would change which failure is named or a bisection bound. The golden compares the exact order. `RigidSweep.slide` must stay the user's `Slide` object, because trips compares it with `is`.
2. **Check-cache keys.** `check_cache._canon` (`check_cache.py:~290–330`) walks closures and object state. Any `id()`-keyed dict that `between`, `grid` or `resolve` can reach gives keys that differ in every process, so the cache never hits and the router's build time grows. The Mechanism must hold tuples only; fuzz task 9 checks this. All turns caches will be invalidated once, because the qualnames change. That is expected and should go in the commit message.
3. **`_lift_stroke` (722–789)** is the densest logic: signs, `still_pulleys`, ridden screws, halved chains. Move it into `TrainKind` almost verbatim and simplify only after the golden is green.
4. **Kernel coupling.** `grid.py` reads `_Grid`'s and `_Together`'s attributes (`slides[k].part`, `lo`, `hi`, `at`, `others`, `moves`, `line`). Keep those shapes in E1.
5. **Performance.** `Linkage.rates()` and `solve` must run no more often than today. Compute rates once per sweep, inside the kind.
6. **Open: mixed lists** (slide with swing, or train with linkage). Recommendation: refuse them in E1 with today's text and enable them in E2. A results-changing step is its own commit.
7. **Open: the generic pair policy** (bodies × (bodies + still) − touching). It would add still-body pairs to gear trains and so change results. E1 keeps each kind's `pair_order` as data; unifying it is E2's call.
8. **Open:** whether `checks()` can be declared without evaluating the model for every example; task 1 must confirm the hook in `kernel.measure._run_part`.

### Critical files for implementation
- /home/user/aicad/src/aicad/kits/mech/checks.py
- /home/user/aicad/src/aicad/checks.py
- /home/user/aicad/src/aicad/core/motions.py
- /home/user/aicad/src/aicad/kernel/measure/grid.py
- /home/user/aicad/src/aicad/kits/mech/linkage.py
- /home/user/aicad/src/aicad/kits/mech/train.py