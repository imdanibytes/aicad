# Findings and allows, round two (W3)

Date: 2026-12-03. Workstream W3 of the plan from the open issues (https://claude.ai/artifact/HEdj8ief9a1DHPfa8VScgZ),
root cause R3: a finding's subject is coarse, so an allow that should cover one hole, one corner or one pair of parts
has to cover the whole part, and then hides real findings elsewhere on it. Issues: #55, #58.3, #60.1, #60.5, #65.2,
#42, #47.3, #57.5. It merges before W1 (relations as data), whose `parts-overlap` reader builds on these subjects.

## The rule

**A finding flags exactly what fails, and an allow names exactly what it accepts.**

Today a finding's `flags` (the tags `allow(on=)` matches) are often wider than what failed: `hole-edge` flags every
face of a `Holes` feature when one hole breaks out; the cast and mould lints group their readings by source line, so
eight lugs made in one loop share one finding flagging all eight; `cut-second-wall` flags nothing narrower than the
feature's path. And an allow names one thing, so a finding that flags two (a corner between a boss and a wall, a
hole breaking into a pocket, an overlap between a plug and its host) can only be covered by the part-wide allow.

## 1. Subjects

`Diagnostic.subject` (new, a tuple of strings, serialized as `"subject"` in the JSON and stored with cached verdicts,
verdict FORMAT 7): the names of what the finding flags, as `allow(on=)` would name them, read from its flags when it
is made: a feature (`bosses`), a pattern instance (`bosses[3]`), a part (its path), a port (its path). A `FlagSets`
(L1: own features and the parent's cuts) names both sets. Empty when the finding flags nothing narrower than its part.
The JSON reader (an agent, W1's overlap reader) reads the subject instead of parsing the message.

## 2. Findings flag what fails

- **Group by subject, not source line.** The cast lints (`cast-draft`, `cast-undercut`, `cast-thin-wall`,
  `cast-inside-corner`) and the mould lints group their readings by their subject (the features, with instance index,
  behind the flagged faces), as the cut, turn and wound lints already do. Eight lugs from one loop give eight findings,
  each an allow on its lug covers (#65.2, #55.1's "every boss reported under `bolt_boss_7`").
- **`hole-edge` flags the holes that fail**, not the whole feature: the instances (`Tag.index`) of the holes that break
  out or sit near the edge, so `on=self.holes[3]` covers one hole. A break-out also flags **where** it breaks out: the
  feature whose face the hole's side cuts through (a gallery, a pocket's floor, a core); a break-out through the part's
  outline flags the feature that made that face. Break-outs into different places are different findings, so an
  allow naming one place does not hide the other end (#57.5: the transfer holes' far ends; #60.1: a hole a pocket with
  a coplanar floor breaks into).
- **`cut-second-wall` flags the hole** (its instance) or the cut feature that runs into the second wall, and becomes
  scopable (#55.2).
- **Belt checks' warnings flag the belt** (`belt-idler`, `belt-face`, `belt-tensioner`, `belt-mesh`, `belt-align`),
  and a kit can declare scopable codes (`Kit(scopable=...)`), so `allow("belt-idler", on=self.belt)` is accepted and a
  second belt is not covered (#58.3).
- **Diagnostics name the feature** where they name a face: a face with no role name reads as its feature's
  (`gallery's face`), not "a face" (#47.3).

## 3. Allows name what they accept

`allow(code, reason, *, on=None, with_=None)`:

- `on=` takes one target or a list or tuple of them (features, instances, face refs, ports, parts below). It covers a
  finding whose every flag lies in one of them (#65.2's "let on= take a list").
- `with_=` (one target or a list) names the other side of a two-sided finding: the other feature at a corner, the
  feature or cavity a hole breaks into, the other part of an overlap. With `with_=`, an allow covers a finding whose
  every flag lies in `on` or `with_` and that flags something in `on` and something else in `with_` (two distinct
  flags: one inside both meets one side only, so `with_` repeating `on` is no wider): `allow("cast-inside-corner", on=self.bosses,
  with_=self.jacket)`, `allow("hole-edge", on=self.transfer, with_=self.gallery)`, `allow("parts-overlap", on=plug,
  with_=host)` (#55.1, #60.1, #60.5). `with_` needs `on`; its targets are checked as `on`'s are (`bad-allow`).
- Unchanged: an allow with `on=` alone keeps its special cases (a port lint's port, `either` lints, `parts-overlap`
  by either part, `internal-void` by the part it cuts). An `on=`/`with_=` pair uses only the rule above, so
  `on=plug, with_=host` does not cover the plug's overlap with a third part.
- `unused-allow` names the allow as written (`on=[a, b], with_=c`). An identical allow (same code, same targets in
  any order) replaces the earlier one.
- The plan named an `at=` for the cavity a hole opens into. A cavity is bounded by the feature that made it, so
  `with_=` names it; no `at=` is added.

## 4. Hole fixes riding along

- **A tap that exits into air is through** (#42): a blind tapped hole whose bore leaves the material within its depth
  and does not meet more material within it is read as through by `cnc-tap-depth` (no relief needed below a thread
  that runs out into air).
- **A drilling's entry face isn't a breakout** (#55.3): a hole whose frame lies outside the part (an oil drilling
  started at a boss's face, or in air before it) reads no break-out in the slices before it enters the material.
- **`until="all"` with a depth** (#55.2): `Holes(spec, depth, until="all")` goes to its depth through every wall on its
  way, as meant: no `cut-second-wall`.

## 5. The engine's allows, narrowed

Each part-wide allow the engine example took for want of these is narrowed: the castings' `cast-inside-corner`
(block, head, cam cover, intake and exhaust manifolds) to the features or feature pairs it means, the cross
drillings' `cut-second-wall` (block, head, oil pump) to their holes or `until="all"` with depth, the belt's
`belt-idler` and `belt-tensioner` to the belt, the plugs' `parts-overlap` to their hosts. Whatever the narrowed allows
then show is a real finding: fixed, or recorded (model mismatches stay visible).

## Not in this round

`cast-undercut`/`cast-draft` on swept runners need a parting surface for `process="cast"` (#65.1): W5. The fillet
failures (#47.1, #65.3) are W4's. `parts-overlap` read through relations is W1's.

## Tests

Unit tests per lint change and for the allow rule; Hypothesis fuzz tests (`ci` and `fuzz` profiles) for the
coverage invariants: an allow covers a finding only if every flag lies in its targets; adding a target never uncovers
one; `on=a, with_=b` covers exactly the findings flagging something in `a` and something else in `b` and nothing outside
both; the order of a
list never matters.

## Outcome

Landed as specified, with the pair rule tightened in review: `with_` needs a flag distinct from the one in `on` (an
allow whose `with_` repeats `on` acted as `on=` alone). The engine's narrowed allows showed a timing-cover post tap
breaking into barrel 1 (fixed: its own through tap), the rear main cap bolts' heads clashing with the sump's rear
flange and gasket (a pair allow says so; the geometry is a carry-over), three exhaust manifold corners and a riser
cross drilling ending in its riser (scoped by design), and an edge-distance info on `riser_tap_1` now visible.
Carry-overs: the cap bolts and the sump; the CNC lints still group by source line; a non-pattern `Holes` with several
`at=` can't be allowed per hole (`holes[i]` is refused there). OCCT 820-829 unused.
