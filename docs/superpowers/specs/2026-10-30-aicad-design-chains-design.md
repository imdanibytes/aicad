# Design chains: cross-design references, designs as packages, and cascades (a probe)

2026-10-30. A probe, not a milestone: what it would take for one design to reference another, for designs to be
packaged and versioned like Python libraries, and for an edit to one file to cascade through every design that
depends on it. A small working prototype backs it (`aicad.supply`, the router's offer, `examples/chain`). OCCT block
540–549, none used.

## 1. The ask

Daniel, 2026-10-30: "design working space ships with AI, then have the AI design the tools and machines to build it,
and likewise design machines to build those, where all of it is source controlled, versioned, testable, and can
update one file and then changes cascade around everything." And: "investigate how that might work, like cross
assembly references. I think it would be more plausible with our design because you could package it like a python
library."

He is right that aicad is unusually well placed. A design is already Python source: it imports, it has params,
its checks are tests, its outputs (STEP, drawings, the fab pack) are derived, and the build cache already keys every
part on the source bytes it ran. What is missing is a design depending on another design.

## 2. What a chain is

A chain is a set of designs and the edges between them. A **product** (the capsule, the COPV, the vise) has made
parts. Each made part **needs** a process on a blank of some material and size. A **machine** (the router, a lathe,
a filament winder) **offers** a process on some materials and blank sizes. The machine is itself a design with made
parts, which need machines in turn. The chain is closed when every made part, followed down, has a maker in the set,
or is honestly marked as bought or sent out.

There are three kinds of edge between designs, and they need different things.

1. **Capability: offer and need.** "This part needs cnc in 6061 on a 260 x 63 x 12mm blank; the router offers cnc on
   300 x 300mm, 9.5mm from one face, aluminium marginal." No geometry crosses: data does. This is the edge the
   prototype builds, because it is the backbone of "machines that build it".
2. **Geometry: a design built around another's part.** A winder's mandrel is the COPV liner's inside; a fixture
   holds the capsule's panel by its holes; a mould's cavity is a part's outside (`examples/junction_box` already
   does this inside one project). The tool design imports the product's part class and builds around it, by its
   ports and faces, exactly as `attach()` and `drill(under=)` work inside one assembly today.
3. **Data: a published fact.** A spindle's speed and power, a material card, a thread or a hole pattern one design
   publishes and another consumes (the capsule's docking ring pattern used by a ground-support jig).

The cascade must flow along all three, but each has its own failure mode: a capability edge fails as "nothing in the
set makes this", a geometry edge as a check failing in the tool's build, a data edge as either.

## 3. What the probe built

- `src/aicad/supply.py` (pure): `Capability` (a machine's offer: process, envelope, materials graded "ok" or
  "marginal: why", inside radius, the checks it rests on), `Need` (a made part: process, material, blank in its
  shop frame, count), `can_make` (grade one pair, with every reason), `match` (each need's best maker, every refusal
  kept), `chain` (walk from a product through its makers to their own parts; a machine that makes its own parts
  closes on itself), `lock`/`diff` (the offers a consumer was checked against, and what moved).
- `src/aicad/kernel/supply_needs.py`: a build's needs, grouped and read as the fab pack's BOM reads them (`shop_frame`;
  a bought part machined in place, the spoilboard's `shop = "self"`, needs a cnc).
- `aicad.project.recorded()`: a design recorded with overrides and no geometry. The router records in 0.4s, so a
  machine's offer is cheap to recompute on every edit.
- `examples/router/lib/capability.py`: the router's offer **read off its own model**: X's and Y's strokes, the cutter
  (its flute bounds a through cut, its radius the inside corners), Z's reach over the spoilboard, aluminium marginal
  because `tip_ok aluminium` straddles its 0.025mm. Change the router and its offer moves.
- `examples/chain/chain.py`: the router, the COPV and the vise as one set; the chain from each; the offers diffed
  against the committed `examples/chain/supply.lock.json`. `-o router.end_mill=C3D_102` is an edit to the router.
- `tests/test_supply.py`, `tests/test_fuzz_supply.py`: 12 tests, 13s.

## 4. What it found

**The router cannot build itself.** Of its 29 made part kinds, 9 are within reach and all marginal (aluminium on a
machine whose aluminium tip check straddles; four of them only from both faces). 20 are not:

- 13 are over its depth. Its cutter, the Onsrud 63-620, has 9.5mm of flute, so a through cut from one face stops at
  9.5mm and from both at 19mm. The beds are 53mm, the plates 62mm, the mast 112mm.
- 7 are over its 300 x 300mm travel, the base (585 x 556mm) first (three of them are over its depth too).
- 2 are bent steel (Z's motor bracket, the bay cover) and 1 printed (the tray): no brake and no printer in the set.

**The spoilboard is a real find.** It is `shop = "self"`, "cut on the machine as its first job", but it is 340mm
square and the cutter's centre covers 300mm. The router can face the 300mm it works on, not cut the board's
outline. `shop = "self"` cannot say which; a named maker with an envelope can.

**The COPV needs a lathe and a filament winder; the vise a foundry, a lathe, and a mill that cuts steel.** None of
those are in the set: that list is the next machines to design, which is exactly the backcast Daniel described.

**The cascade works end to end in the probe.** Swapping the router's cutter for the C3D 102 (12.7mm of flute, 3.2mm
across) is one override. Its offer is recomputed from the recorded model in under a second; the router's own build
changes too (Z's plate widens from 150 to 153.4mm: the cradle follows the cutter's stickout); the lock diff names
five fields (version, envelope, inside radius, both-face depth, cutter); two router parts that were out of reach
(the 20mm straps, the 22mm Y switch post) become marginal; and the script exits 1 because the offers moved.

**The probe's needs are crude in one known way.** A need is a blank, and the depth rule reads the blank's thickness.
A 53mm bed is mostly a pocketed block, not a 53mm through cut: a real need is the deepest cut per setup, which the
cnc lints already read (`cnc-setups`, `cnc-pocket-depth`). Section 7 carries this over.

## 5. Designs as Python packages

Daniel's instinct is the right shape. Each design becomes a distribution; the chain is its dependency graph.

```
designs/
  router/
    pyproject.toml          name = "aicad-router", version = "0.4.0"
    src/aicad_router/
      __init__.py
      router.py             class Router(Assembly)
      stage.py, ...         (today's lib/)
      offers.py             def capability(...) -> Capability
    project.toml
    tests/
  capsule/
    pyproject.toml          dependencies = ["aicad-router>=0.4,<0.5", "aicad-winder~=0.1"]
    src/aicad_capsule/...
pyproject.toml              [tool.uv.workspace] members = ["designs/*"]
uv.lock                     every design pinned, one file
```

- **Names.** Every example today imports its own modules root-relative: `from lib.stage import Stage`,
  `from parts.frame import ROD_X`. The router and `htmcnc` both have a `lib.stage`. Two designs in one process
  collide, so a design that is a dependency needs a namespaced import package (`aicad_router.stage`). This is a
  mechanical rename per design, and the loader keeps supporting root-relative projects for a design nobody imports.
- **Entry points.** A machine registers its offers, a design its root part, so a tool finds them installed, not by
  path: `[project.entry-points."aicad.offers"] router = "aicad_router.offers:capability"` and
  `[project.entry-points."aicad.designs"] router = "aicad_router.router:Router"`.
- **Versions.** Semantic, by contract. An offer that shrinks (a smaller envelope, a material dropped) or a port that
  moves is a major change; an offer that grows is minor; everything else a patch. The lock diff tells which, so the
  version bump can be checked, not remembered.
- **Two modes, one repo.** Inside the monorepo, the workspace keeps every design live at HEAD: an edit cascades at
  once, and the committed lock is a snapshot test (like `tests/budgets/baselines.json`): it fails until the change is
  accepted with `--write-lock`, and the commit shows what moved. Across repos (a customer's capsule using a published
  router), the consumer pins a version and the cascade is a reviewable bump of the pin and the lock.

## 5a. The mechanics, tested (2026-10-30, after Daniel's follow-up)

Can a part in one project reference a part in another today? A throwaway test: a design `aicad_widget` (a `Block`,
40mm square, 20mm high) importable as a package, and a consumer project whose `Jig` holds a `Block`, a `Pad` sized
from the widget's constant `W`, and `attach(self.pad.facing("-z"), to=self.block.facing("+z"))`.

| What | Result |
|---|---|
| The consumer imports the other design's part, holds it as a child, attaches to its face, reads its constant | **works**: the jig builds, the pad sits on the block |
| A part *from* the other design (`Block`) after its source changes | **rebuilds**: its key covers its own module file, wherever it lives |
| A consumer part that *reads* the other design (`Pad`, sized from `W`) after it changes, same cache | **stale**: a cache hit, 50mm when it should be 70mm. The key's `sources` take only files under the consumer's root |
| The same edit in one long-lived process (the MCP server, a session) | **stale**: the other design's module is never reloaded; only project modules are purged |
| The other design laid out as today's examples are (`lib/block.py`), the consumer with its own `lib/` | **fails**: `No module named 'lib.block'`: both are top-level `lib` |

So a cross-design reference is possible now in code, with no new API: it is a Python import. Three things stop it
being safe:

1. **Names.** A design others import must be a namespaced package (`aicad_router`), not top-level `lib`/`parts`.
2. **The build cache's sources.** `aicad.cache` scans a part's module's imports and keys only files under the root
   (or beside the importing file). It should key every imported module that is not aicad, the standard library or a
   third-party library: an editable or workspace design by its files' digests, an installed one by its distribution's
   name, version and RECORD hash.
3. **The loader's purge.** `aicad.project` should serve a design package fresh like a project module (an editable
   install lies outside site-packages, so it can be told apart from a library).

Distribution is then uv's job and needs nothing from aicad: a workspace member inside the repo (live at HEAD), or a git
dependency pinned by tag across repos (`aicad-router @ git+https://...@v0.4.0`, `uv lock --upgrade-package` to pull
an update). A git submodule would only add a path with a pinned commit: no version ranges, no resolution of two
designs wanting different routers, and the same three fixes still needed.

## 6. What the cascade needs from aicad itself

These are the concrete blockers found while building the probe.

1. **The build cache must key on dependencies.** `aicad.cache` keys a part on its module and every project file it
   imports, "never in the standard library or installed packages". A capsule built against an installed router would
   be served from the cache after the router changed. Key a part on each imported design's distribution version and
   source digest (workspace members by their files, `supply.digest` is the shape).
2. **The loader must know a design from a library.** `aicad.project` purges and reloads project modules but treats
   installed packages as protected. An editable workspace member is neither under the root nor in site-packages; it
   needs to be served fresh like a project module.
3. **`shop` becomes a named maker.** Today `shop` is "send-out" or "self". Make it `shop = "router"` (or the project's
   `[supply] cnc = "router"`), resolved through the installed offers, and let the maker's offer feed the part's own
   lints: its cutter becomes the part's `[cnc] cutter` (the `cnc-inside-corner` lint then reads the router's 6.35mm,
   not a project setting someone typed), and "self" grading becomes "this maker's grading". Then a cutter swap on the
   router re-lints every part it makes.
4. **Offers are checked claims.** The probe's offer names the checks it rests on (`covers`, `tip_ok wood`,
   `tip_ok aluminium`) but grades materials from them by hand. An offer should be computed from the machine build's
   verdicts (the check cache holds them by source digest), and refused when those checks fail at that version.
5. **One stated number remains.** The room under Z's bed (152.5mm) is copied from the router's docstring, not read
   from the build; a `mech` clearance check would make it derived.
6. **Test selection already cascades.** `tools/affected_tests.py` picks tests by the repo files they read, and
   `tests/test_supply.py` reads the router's sources, so an edit to the router already selects the chain's tests.
   With designs in a workspace, the same map spans them.

## 7. The spacecraft chain

The capsule thread is building the product. Read as a chain, it backcasts like this (the machines the capsule's
processes need, then the machines those need):

| Capsule parts | Process | Machine | Machine's hardest part | Its maker |
|---|---|---|---|---|
| fittings, brackets, rings | cnc (Al, Ti) | a stiffer mill (the router reads aluminium marginal) | the mill's cast or welded frame | foundry, welding |
| pressure vessels | wound | a filament winder (a lathe-like spindle and a carriage) | its mandrel (a part derived from the vessel's liner) | lathe, router |
| liner, shafts | turn | a lathe | its bed and spindle | mill, lathe (bootstrap) |
| panels, frames | sheet, weld | a brake; a friction-stir gantry (a router's gantry with an FSW head) | the gantry's beams | mill, weld |
| heat shield | mould/layup | moulds | the mould's cavity (geometry from the shield) | router (MDF, foam) |

The router and a lathe can, between them, make most of each other: the RepRap bootstrap. The chain's measure is
**closure**: the share of made parts, followed down, with a maker in the set. Today, with the router alone: 9 of its
own 29 part kinds, marginal; 0 of the COPV's 4 and the vise's 8.

## 8. Proposed next steps

- **C1, designs as packages.** Move the router into `designs/router` as `aicad-router` with a namespaced package and
  entry points; a uv workspace at the root; key the build cache on dependency designs (§6.1, §6.2). Done when the
  chain script finds the router's offer by entry point and a router edit invalidates a consumer's cached parts.
- **C2, named makers and checked offers.** `shop = "<machine>"`, offers computed from the machine's verdicts, the
  maker's cutter and grading fed to the part's lints (§6.3, §6.4); `aicad chain` as a CLI, its lock as a snapshot
  test in the suite.
- **C3, needs from cuts, not blanks.** Each need carries its setups' deepest cuts, its least inside radius, its
  tightest tolerance (from the drawing's limits) and how it is held, so the depth rule stops reading a pocketed block
  as a through cut.
- **C4, the second machine.** A lathe (the COPV liner, the vise's screw, the router's own round parts) or the
  filament winder (the COPV, and the capsule's tanks), designed against the chain's open list, and the
  router-and-lathe closure measured.
- **A geometry edge.** The winder's mandrel built from the COPV's liner class, imported across designs: the first
  edge of kind 2 (§2), and the test that a liner change reaches the mandrel.

## 9. Running it

```
uv run python examples/chain/chain.py                           the chain, the offers against the lock
uv run python examples/chain/chain.py -o router.end_mill=C3D_102 a cutter swap: offers, router parts, the diff
uv run python examples/chain/chain.py --write-lock              accept the offers as they stand
uv run pytest tests/test_supply.py tests/test_fuzz_supply.py
```

The first run builds the router, the COPV and the vise without checks (about 60s, 6s and 90s on the 4-CPU cloud
box); needs are kept under `examples/chain/.aicad/` by each design's source digest, so a design that did not change
is not built again.
