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

Per cable: its drawn pieces, swept at d/2 less `CONTACT`, against every other cable's drawn pieces and every sheath it is not a member of, as built. Two bodies that meet fail, naming both, where and the fix (share a clip so a sheath holds them, or a clip that routes one round).

The **fan-out**: at a stop two cables share (a clip either passes, a `Socket` port both end at, a junction), each is read less its first or last `D` there, D the bundle of every cable meeting at that stop. Within that distance a wire leaves its lane in the tie or block, which the axis does not draw (W2 spec §5's lanes). The pass message says how much fan-out it read.

## 4. Splitting a bundle

When a bundle fails a rule that a smaller one would pass (its clip's `fits` or `tie`, or a span its bundle shares failing `bend`, `turn` or `clear` at the bundle's radius), the failing message carries a split proposal: the members divided into two groups (every two-way split tried, kept where each group passes the same rule read at its own D; the most even split by D wins, then the fewest cables moved), and the code to paste: a second clip, its row sized by `rows_for` for the moved group's D, beside the first on the same face (offset across the run by the first clip's footprint plus 2mm), and each moved cable's `via=` with the second clip in place of the first. When no split passes, the message says so.

## 5. Tests

- Unit: registration (names, either-way spans, a third cable), the member body less its sheathed pieces, the sheath's volume and mass (members' g/m), the fan-out lengths, a split's groups.
- Fixtures: W2's two-clip rig (sheathed; `apart` passes), a rig whose sheath hits a block at D/2 that each member alone clears, two cables from one socket crossing (fails `apart`), a three-cable bundle too big for its clip (the split proposal).
- Fuzz (`ci` and `fuzz` profiles): mass kept for any member set, a sheath's D never under its thickest member's, every two-way split's groups covering the members once.
- The router: render, `cables_ok` green.

## Outcome

(to fill at close)
