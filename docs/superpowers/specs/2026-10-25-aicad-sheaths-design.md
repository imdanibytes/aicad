# Sheaths: bundled wires that hold their volume

**Status:** approved by Daniel 2026-10-25 (thread "Bundle wires into sheaths": "We need checks to verify the runs with the sheath don't collide with the new dimensions after combining"; "the run breaks into two"). OCCT IDs: none reserved; take the next free block if an OpenCascade bug shows up.

## Why

W2 lays the cables a pair of catalogue clips share as a bundle: their D (Glenair's, `clip_rules.bundle_d`) lifts each one to the bundle's axis in the clip, the span between the clips is laid at the stiffest member's radius plus D/2, and `clear` and `turns` read that span D/2 round (`Free.rho`). Each cable is still *drawn* at its own d on that axis, so every member occupies the same space through the clips: the render, the STEP and anything reading the bodies see wires inside one another, and nothing checks that two cables' bodies are apart.

## Principles

1. **A bundle is drawn as what it is.** Where two or more cables share a clip, one body, a sheath at the bundle's D, holds them; each member is drawn only where it runs alone.
2. **Nothing a member's rules read changes.** Its solved path, lengths, lanes and every `cables_ok` rule stay as W2 left them: the sheath is drawn from the members' own solved pieces.
3. **Mass is kept.** A sheath's density is its members' g/m over its section, so the model weighs what it did.
4. **Overlaps stay visible.** A new rule fails any two cable bodies, or a cable and a sheath it is not in, that reach into each other; the only allowance is the fan-out at a stop they share (below), stated in the message.
5. **aicad proposes, it never re-routes.** A bundle that has grown too big gets a proposal to split it, with code to paste; the model keeps saying where every wire goes.

## 1. The `Sheath` part

`aicad.parts.sheaths.Sheath` is registered by `Cable` on assignment (`_after_assign`, as a `Clip` registers its mount), never written by hand:

- **A clip's sheath**, `<clip>_sheath` (the clip's path below the assembly, dots as underscores: `x_beam_clip_sheath`), once two of the assembly's own cables pass a catalogue clip: the clip's straight, at the bundle's axis, across its width.
- **A span's sheath**, `<clip a>_<clip b>_sheath`, once two of the assembly's own cables run straight from clip a to clip b (consecutive in their `via`, either way round): that free span.

Its members are the assembly's cables through it, in tree order; its D is `bundle_d` of their od. A cable declared in another assembly is never a member: it is drawn whole, and `apart` names it.

It is a child part (`process = "none"`, `solved_by_owner`), drawn by the kernel after its members (`kernel.sheaths.sheath_step`): a circle of D/2 swept along its first member's solved pieces (one `MakePipe` per piece, volume-checked, as a cable's body). Its members must be solved onto the same pieces (either way round); a span its members are solved apart on is not sheathed, its members draw it themselves, and `apart` reads them.

A member's body leaves out its pieces a sheath draws (`clip<k>`, `span<i>`), so it breaks out of the sheath at the clip's entry or exit.

**Checks and sweeps.** A sheath is not a unit of any other check (`units`): its members stand for it, read at the bundle's D/2 where they share a span (W2). The BOM and the cut list leave it out (ties are W2's clip rows); the STEP and the render draw it as a cable.

## 2. `cables_ok`'s sheath rules

Per sheath, a `SheathRule` (`SHEATH_RULES`):

- **`clear`** (Daniel's ask): the sheath's own pieces at D/2, less `CONTACT`, against every part that never moves apart from it and the parts its clips sit on (the same core as a cable's `clear`, `span_meets`), and, where its clips move apart, at the sampled poses (`_flexing`'s core). A clip straight is read against everything but its clip and that clip's host face it lies on.
- **`members`**: the sheath's members and its D, and any cable through the clip that is not a member (declared elsewhere: drawn whole).

## 3. `cables_ok`'s `apart` rule

Per cable: its drawn pieces, swept at d/2 less `CONTACT`, against every other cable's drawn pieces and every sheath it is not a member of, as built.

The **gathers**: a stop two or more cables share. A catalogue clip either passes; a device both land on (any of its `Socket` ports: a block's terminals sit a few mm apart, and the wires landing there gather at it); a junction or a W1 frame-port clip.

The **fan-out**: at a gather two cables share, each is read less its first or last `D` there, D the bundle of every cable meeting at it. Within that distance a wire leaves its place in the tie or block, which the axis does not draw.

Two runs that still meet:

- **fail** when their cables share no gather (two wires that have nothing to do with each other drawn through one another), naming both, where, how deep and the fix (share a clip so a sheath holds them, or a clip that routes one round);
- **warn `cable-apart`** when they are bundle mates, sharing a gather somewhere along their routes: they run together before the stop they share and are drawn through each other as they gather (three terminals in a row converging on a clip's triangle of lanes cannot avoid it). The fix is to tie them sooner, a clip where they meet, or `allow`.

**Lanes.** A member breaks out of a clip's bundle at its lane (sheaths spec §1, `kernel.cables.laned`): the members laid round the bundle's wall, each at (D - d)/2 off the axis and touching the one before, the slack shared evenly (no gap past π); each member given the lane that faces the way it breaks out (every order tried up to six members). When the members don't go round in one turn (Glenair's D is a mean), they are spread evenly and the fan-out covers the overlap. A member's solved path changes there by up to (D - d)/2, which W2's lane allowance in its cut already covered.

## 4. Splitting a bundle

When a bundle fails a rule that a smaller one would pass (its clip's `fits` or `tie`, or a span its bundle shares failing `bend`, `turn` or `clear` at the bundle's radius), the failing message carries a split proposal: the members divided into two groups (every two-way split tried, kept where each group passes the same rule read at its own D; the most even split by D wins, then the fewest cables moved), and the code to paste: a second clip, its row sized by `rows_for` for the moved group's D, beside the first on the same face (offset across the run by the first clip's footprint plus 2mm), and each moved cable's `via=` with the second clip in place of the first. When no split passes, the message says so.

## 5. Tests

- Unit: registration (names, either-way spans, a third cable), the member body less its sheathed pieces, the sheath's volume and mass (members' g/m), the fan-out lengths, a split's groups.
- Fixtures: W2's two-clip rig (sheathed; `apart` passes), a rig whose sheath hits a block at D/2 that each member alone clears, two cables from one socket crossing (fails `apart`), a three-cable bundle too big for its clip (the split proposal).
- Fuzz (`ci` and `fuzz` profiles): mass kept for any member set, a sheath's D never under its thickest member's, every two-way split's groups covering the members once.
- The router: render, `cables_ok` green.

## Outcome

Built as specified on `claude/project-thread-x42omd` (PR #20). The full suite is green on theaiserver at 75cb698: 14,960 passed and 12 skipped, in 9m48s. No OpenCascade issues came up.

The budgets were measured on the cloud box (4 CPUs) at Daniel's request, against master 40733cd back to back:

- **Router cold build:** 286.5s, against 264.7s on master. That is 1.08x, or +22s. The cost is the `apart` pairs, the sheaths' clearance and the new parts.
- **Fixture budgets:** all are at or under master.
- **Router render:** 8.1s, against 9.8s on master.

No budget fails. The host's baselines were not committed.

What changed against the plan:

- **Gathers.** A device's `Socket` ports and its electrical (`power=`) ports are now one gather. The plotter's servo and its feed land on one board.
- **`cable-apart` is allowed with a reason** in the router (15 warnings) and the plotter (1). Each one is bundle mates converging on a clip's lanes, which §3 expects. Each warning still names both wires and the depth.
- **Sheaths are wiring everywhere.** The BOM, the STEP, the build order and `tip` all treat a sheath as wiring. Sheaths are left out of `kernel.units()` and the motion sweep's units, so a sheath isn't swept against its own members.
- **The stores are per machine.** The lanes, `wiring` and `cable_meets` stores are kept on each node and keyed per cable set. Two machines in one build don't share them.
- **Split code** is written for a clip in a sub-assembly (`in Owner's build(): ...; self.port(...)`) and for a port in `via`.

The router was re-laid so that no two wires cross. The router builds with 713 checks: 0 fail and 36 allowed.

- **Cable bridge.** A new made part, `CableBridge`: a 6061 arch screwed to the base with M4s. Z's cable runs over the feeds in an HT_MB3A clip on the bridge.
- **Panel clip.** A new screwed HT_MB4A, `y_c3`, on the panel's -x face. It lifts Y's cable over the channel.
- **`x_cable_c1`** is now an adhesive HT_MB3A on the tab's edge, so Y's step cable can make its turn. The drivers stay where W3 put them.
- **The drawing pack** gains P26, the bridge. The base has 20 unmeasured clip-mount ordinates, where it had 22.

Carry-overs:

- **Splitting stays a proposal.** It is never applied automatically, per Principle 5.
- **Lanes past six members** are spread evenly, because not every order is tried.
- **A sheath through a moving clip** is read at sampled poses only, as cables are.
