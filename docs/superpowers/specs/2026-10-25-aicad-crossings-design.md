# Crossings: a wire lying over another

**Status:** direction chosen by Daniel 2026-10-25 (thread "Bundle wires into sheaths", decision card: "Model wires lying over each other": "a generic feature: a cable can cross another, drawn lifted over it by its diameter and checked"). Follows the sheaths spec (2026-10-25-aicad-sheaths-design.md). OCCT IDs: block 120-129 if an OpenCascade bug shows up.

## Why

The sheaths milestone's `apart` rule fails two cables drawn through each other that share no gather. On the router it found three such crossings. Each is forced by the layout: one wire has to get past another's run to reach its terminal. The sheaths branch re-laid them with a cable bridge and a raised panel clip. A builder would usually just let the one wire lie over the other. aicad has no way to say so: a span is solved as arc, line, arc between its stops, and it runs straight through whatever lies across it.

## Principles

1. **The model says which wire lies over which.** `Cable(..., over=[...])` names the cables it lies over where they cross. aicad never picks one: an `apart` failure proposes the declaration, and the user pastes it.
2. **Drawn as laid.** Where the cable crosses one it lies over, its span is drawn lifted over it: a hump at the cable's own bend radius, its top resting on the other's surface. Its length, mass, cut length and every rule read the humped path.
3. **Checked like any span.** The hump is part of the span's pieces, so `clear`, `bend`, `apart` and the sweeps read it as they read the rest. A new per-cable rule, `crossing`, reports each crossing and fails one that cannot be laid.
4. **Mismatches stay visible.** A crossing too shallow, on a bend, or without the straight its hump needs fails, naming both cables, where and what would fix it. An `over=` that never crosses warns.

## 1. Declaring it

`Cable(spec, ends=..., via=..., over=())`. Each item is either:

- a `Cable` (one of the model's own), or
- `(cable, side)`, with `side` one of `"+x"`, `"-x"`, `"+y"`, `"-y"`, `"+z"`, `"-z"`: the way it is lifted (below).

Refused with `bad-cable`, at the cable's line:

- the cable itself;
- an item that is not a cable, or a side that is not one of the six;
- a cycle: `a` over `b` and `b` over `a`, directly or through others, or through a sheath both are in (a span sheath's members are lifted together, §3).

## 2. The hump

A cable `a` is solved as W2 solves it. Then, for each cable `b` it lies over, `b` is solved at the same pose (`b`'s own humps first: §1 refuses a cycle). Where `a`'s run comes within `r_a + r_b` of `b`'s, that is a crossing:

- `r_a` is `a`'s od/2, or its bundle's D/2 where `a` runs in a span sheath (§3).
- `r_b` is `b`'s od/2, or the D/2 of the sheath that holds `b` there.

At each crossing:

- **Where.** The closest approach of `a`'s piece and `b`'s piece: `x` along `a`, `t_a` and `t_b` their directions there, `θ` the angle between them.
- **The lift's direction**, `n`:
  - `n` is the unit `t_a × t_b`, signed by the side `a`'s axis already lies on.
  - When the two axes meet (within 1e-6mm of each other along `n`), the sign is `side`'s, where the declaration gives one.
  - Otherwise it is the sign pointing more toward +z, then +y, then +x, and the `crossing` rule's message says which it took.
- **The lift**, `h`: `r_a + r_b` less how far apart the axes already are along `n` (no hump when that is 0 or less).
- **The top.** It is flat and `2c` long, with `c = (r_a + r_b) / sin θ`. Past it, `b`'s pipe never comes within `r_a + r_b` of `a`'s axis, whatever the ramps' heights.
- **The ramps.** One on each side of the top: an S of two arcs at the span's radius `R` (the cable's own bend radius, the span's), rising `h` over a run `L = 2·√(h·(R − h/4))`. That is two arcs each turning `φ = acos(1 − h / (2R))`.
- **The added length** is `4R(φ − sin φ)`. The span's length, and the cable's cut, include it.

The hump replaces the part of `a`'s straight (the span's `Line`) from `x − c − L` to `x + c + L`. Two crossings whose humps overlap on one straight are laid as one hump: it covers both, at the higher of the two lifts.

The `crossing` rule fails (§4) and the span is drawn without that hump, as now, when:

- the crossing is on one of `a`'s arcs, not its straight: "crosses on its bend";
- θ is under `CROSS_MIN` (15°): "runs along it, not across: share a clip so a sheath holds them";
- `h > 2R`;
- the hump does not fit within the straight. The message says how much straight it needs and has: move a stop so the crossing lies further from the bend.

A crossing with a straight through a clip (`Held`), or with a section in a drag chain, is `a` lying over the clip or the chain itself. It is not laid as a hump: `crossing` fails it, "lies over a clip/chain: route it round".

## 3. Sheaths

A span sheath's members are solved onto one path, which the sheath is drawn along. Where any member lies over a cable, every member that runs in that span gets the same hump:

- each member's `over=` is the union of all members' `over=` there;
- each is lifted at the bundle's D/2.

So the members' pieces stay identical, and the sheath is drawn humped. A member's crossing outside the shared span is its own.

## 4. `cables_ok`'s `crossing` rule

Per cable, in `RULES`:

- **PASS** when every crossing with a cable it lies over is laid. The message gives, for each crossing:
  - which cable it lies over, where, and at what angle;
  - the lift and the hump's length;
  - the length it adds;
  - the lift's direction, where aicad chose it.
- **PASS** with no crossings, saying none is declared, when `over=` is empty.
- **FAIL** on a crossing that cannot be laid (§2), naming both cables, where, and the fix.
- **Warn `cable-over-unused`** when a cable in `over=` is never crossed at any sampled pose.

`apart` reads the humped bodies as drawn. Its failure for two cables that share no gather gains a third fix: "or let one lie over the other where they cross (over=[self.b] on a's Cable)".

## 5. Poses

Crossings are found wherever a cable is drawn: in `solve_cables`, at each pose it solves. So a span on a carriage gets its hump where the crossing is at that pose. A sweep solves `b` at every pose it solves `a`, in one batched solve.

W1's sampler measures the length of a span whose ends move apart (`cable_path.sample`, up to 100,000 poses). It solves bare spans and lays no humps. Such a span's sampled length adds the largest added length found at the poses its crossings were read at: as built, and the sampled poses `crossing` reads (as `clear` reads them, `_flexing`). Its shortest adds the least found there. A span whose ends move together is read the same way where what holds a cable it lies over moves apart from it (a span on a carriage over a cable on the frame), its one length adding the most. The poses are one grid per cable over the motions that move either, as `clear` thins it. A span whose box over those poses can't reach the box of any cable it lies over is not read. The cable and every cable it lies over are solved at those poses at once (`kernel.crossings.read_cable`), the solves of a cable lain over shared by pose. The readings are kept with the cable's facts, so `crossing`, `length`, `slack` and the lanes' allowance share them. The `crossing` rule says so. A crossing that appears only between those poses is a stated limit.

## 6. Tests

- **Unit:**
  - the hump's geometry: its lift, `c` and `L`, the added length against the pieces' sum, the bend radius on every arc, and tangent joints;
  - the direction's sign rules;
  - merged humps;
  - each failure: on a bend, too shallow, no room, over a clip;
  - the declaration's refusals: self, not a cable, a bad side, a cycle.
- **Fixtures:**
  - two cables crossing on a plate: `apart` fails, the proposal names `over=`; with `over=` both `apart` and `crossing` pass, and the cut is longer by the added length;
  - a sheathed span lying over a cable: the sheath is drawn humped;
  - a crossing on a carriage, read over poses;
  - an unused `over=` warns.
- **Fuzz** (`ci` and `fuzz` profiles):
  - for any angle of at least `CROSS_MIN` and any lift `h ≤ 2R`, the hump's axis keeps at least `r_a + r_b − 1e-6` from `b`'s axis;
  - the added length equals the pieces' sum less the straight it replaces;
  - every joint is tangent.
- **The router:** the crossings the sheaths branch routed round are laid with `over=` where that passes, and the bridge or the panel clip is dropped where it is then not needed. `cables_ok` is green, and there are renders.

## Outcome

Built as specified on `claude/project-thread-x42omd` (PR #24), as four tasks, each with its own review. A final review followed. No OpenCascade issues came up, so block 120-129 stays unused.

What changed against the plan:

- **Refusals the spec doesn't list:**
  - the same cable twice in `over=`;
  - a cable lain over whose stops lie outside the declaring assembly;
  - two span-sheath mates naming one cable with different sides;
  - a cable lying over its own sheath mate on the span they share.
- **Failures §2 doesn't list:**
  - two crossings on one straight whose lifts go different ways;
  - a declared side that is square to the lift.
- **The lift's side.** The lift goes to the side the cable's axis already lies on, so it can be underneath. The router's Z cable passes *under* the converter's feed. The rule's message says so ("it passes under ..."). A declared side is read only where the two axes meet; elsewhere the message notes that the side was ignored.
- **Poses (§5).**
  - A span is read at the sampled poses whenever it moves relative to a cable it lies over. That includes a span whose ends ride one carriage over a still cable.
  - A conservative box prefilter skips the spans that can never reach one.
  - The sampled lengths add the most the humps add at the poses read.
- **Sweeps and caching.** Sweeps' cached solves and `_held_by` include the holders of the cables lain over, and so does check-cache identity.
- **Lanes.** `span_lanes` counts the humps' ramp turns.

The router:

- **Cable bridge gone.** The sheaths' `CableBridge` is gone, and `zc` is back on the base. Z's cable is laid with `over=[self.conv_feed]`: 24deg, a 1.9mm lift, 65.6mm long, adding 0.29mm.
- **Panel clip kept.** Y's panel clip `y_c3` stays. On the base, Y's motor cable would cross Z's step cable inside its own last bend, and Z's cable at 14.6deg, under the 15deg minimum.
- **Checks:** 731 (16 rules a cable), 0 fail, 36 allowed.
- **Budgets.** Measured in the cloud env (4 CPUs) against master 1a883be, back to back:
  - router cold build 262.3s, against 286.9s on master (0.91x: the bridge's parts and checks are gone);
  - the fixture budgets are all at or under master.

Carry-overs:

- **A declared side that could force the lift** to the other side (h = r_a + r_b + the axes' gap).
- **A crossing that appears only between the poses read** is not read (§5).
- **Y's panel clip** could go if the drivers were re-arranged so that Y's motor cable approaches its terminal from another way.
