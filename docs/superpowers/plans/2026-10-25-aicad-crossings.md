# Crossings plan

This plan builds `docs/superpowers/specs/2026-10-25-aicad-crossings-design.md`. The tasks are subagent-driven, with a review after each. The budget is an extra router cold build of at most 3% over master, about 9s on the cloud box (264.7s baseline).

## T1: the hump's geometry

A new pure module, `src/aicad/parts/crossing_path.py`, with no OCCT. It holds:

- `CROSS_MIN`, a 15° `Factor` with an aicad `Source`.
- `approaches(pieces_a, pieces_b, reach)`: each place where two runs of pieces (`Line`/`Arc` from `cable_path`) come within `reach` of each other:
  - which piece of `a` it is on;
  - `x`, the distance along that piece;
  - the closest points `p_a`, `p_b`, and the tangents `t_a`, `t_b` there;
  - the distance between them.
  
  Arcs are sampled at ≤1mm or ≤2°. Nearby hits are grouped into one approach at its minimum.
- `lift_of(approach, r_a, r_b, side=None)`: returns `n` (with the sign rule of spec §2), `h`, θ and `c`, and whether aicad chose the sign.
- `hump(line, x, c, h, n, R)`: the pieces that replace a `Line`. These are a line, two arcs up, the top line, two arcs down, and a line, each left out when it is under `PIECE_TOL`. Also the added length, or the reason it can't be laid: `"no room"` with need and have, or `h > 2R`.
- `merge(...)`: overlapping humps on one line laid as one, covering both at the higher lift.

Tests go in `tests/mech/test_crossing_path.py`, and fuzz tests in `tests/mech/test_fuzz_crossings.py` with `ci` and `fuzz` profiles. They cover the geometry invariants of spec §6.

## T2: the declaration and the solve

- `Cable(..., over=())` in `parts/cables.py`:
  - it validates the items and the sides of spec §1;
  - it adds the `over` property: a tuple of `(cable, side|None)`;
  - the help text and docs are updated.
- `kernel/crossings.py` holds `lay(node, cable, solveds, poses, decl)`, called at the end of `kernel.cables.solve_cables`. For each `b` in the cable's effective over-set it:
  - unions the over-sets of the span-sheath mates on a shared span (spec §3);
  - solves `b` at the same poses, with a recursion guard that raises `CableError` on a cycle naming the chain;
  - reads `b`'s drawn pieces, and uses a sheath's D/2 where a sheath holds that piece;
  - finds the approaches against `a`'s pieces, less the fan-out at a stop they share;
  - replaces each laid `Line` in the `Free`'s pieces.
- `Free` gains `extra: float = 0.0`, and `length` includes it. `Solved` gains `crossings`, a tuple of `Crossing` records: each laid one, or its failure reason.
- W1's sampled length (`kernel.cable_checks.facts`) adds the span's largest `extra`, as spec §5 says.
- The kernel must not slow down cables with no `over=`, theirs or a sheath mate's: return early.

## T3: the rules

- `crossing` is added to `RULES` and `CABLE_RULES`, with the messages of spec §4. The rule is evaluated at the built pose and at `_flexing`'s sampled poses for spans whose ends move apart.
- The warning `cable-over-unused` is added.
- `apart`'s failure message gains the `over=` fix.
- The skill and guide docs are updated: `building-mechanisms` SKILL.md, the docs guide, and spec §4.2's warning list in the main spec.
- Fixture tests go in `tests/mech/test_crossings.py`, per spec §6.

## T4: the router

- Lay the crossings with `over=`. The candidates are Y's motor cable over Z's cable and Z's step cable in the driver channel, and the converter's feed versus Z's cable. Then drop `CableBridge` and `y_c3` if `cables_ok` stays green without them.
- Update `tests/test_router.py`, `tests/test_f1_router.py`, `tests/test_w2_discovery.py`, `tests/drawing/test_m9b_router.py`, the router docstring and guide counts.

## Close

The close follows CLAUDE.md:

1. The final review.
2. The full suite on theaiserver through the runner, with `--record-deps`.
3. The budgets.
4. The renders in `/mnt/project-files/renders/crossings/`.
5. The spec's Outcome and the memory.
