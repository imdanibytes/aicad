# Grown bodies: after-probe (2026-12-01)

A fresh agent on `claude/project-thread-8hq6az` (d8c34ae2), learning from `aicad help grow` and what it points to,
grew two cast aluminium parts in a new project, `examples/probe_grow/`: a bell crank and a 3-arm spider. Branch
`probe-grow`; the 4-CPU cloud box.

## Results

| | Bell crank (`parts/bellcrank.py`) | Spider (`parts/spider.py`) |
|---|---|---|
| Brief | pivot hole 11mm cast (bored 12 after) on a 22mm ring, pins 8mm on 16mm at (60,0) and (0,45); 900N by `Grow.bearing` at the input pin, -v; pivot fixed at 4 points on its ring, output pin `Grow.contact(..., "-u")`; 90 x 70 rect space; 10mm; margin 3 | 20mm hole on a 34mm ring, three 6mm holes (14mm rings) at r 50, 0/120/240deg; 400N tangential (CCW) by `Grow.bearing` at each; hub fixed at 3 points on its ring; r 60 circle space; 10mm; margin 3 |
| Section | flanged (cast default): web 4mm, rims 4mm | flanged: web 4mm, rims 4mm |
| Mass (measure) | 59.90g (grown_ok says 59.43g; envelope 163.6g; flat 71.48g) | 78.69g (grown_ok 77.19g; envelope 292.4g; flat 98.52g) |
| grown_ok frame | least margin 15.10 (member 23, tension 847N, 6.73mm wide) | 36.55 (member 19, tension 309N, 5.95mm) |
| grown_ok plane | least margin 14.06 | 22.31 |
| Edge Kt | **not reported** (no edge loaded enough to be judged; the pass says nothing of it) | **not reported** (same) |
| Holes | walls 5.50 / 4.00 / 4.00mm, round | 11.46 / 4.00 x3mm, round |
| Symmetry | n/a | **0.00%**: C3 as hoped (renders confirm, chiral not mirror) |
| Lints | cast-thin-wall 3.71mm (keep[2] ring); cast-inside-corner r 1.84mm x5 (side[144]) | cast-thin-wall 3.71mm (keep[3] ring); cast-inside-corner r 2.4mm x6 (pocket) |
| Cold build | ~2m55s-3m12s (layout + evening); cached rebuild ~2s | ~2m10s |
| Build `ok` | yes, at fast and heavy, 2 warnings | yes at fast, 2 warnings |

Both bodies are sound and look like castings: the crank a triangulated plate with two through-openings and a pocketed
web, the spider three triangular-pocketed arms. Both are overbuilt (margins 14-37 against 3): the 4mm least member and
the flanged rims govern at these loads, which is right for a casting, but the reply never says so.

Renders (iso, front, 1600x1200): `/mnt/project-files/renders/grown-bodies/probe/` (`bell_crank-*.png`, `spider-*.png`).

## Bugs

1. **`machined(self.body.keep[i])` on a `Grow.hole` keep fails the Grow.** `feature-failed: grow thickness=10mm
   taper=1deg failed`, from `kernel/grow/draft.py:91 edge_of` -> `GC_MakeArcOfCircle::Value() - no result`
   (`apply.region_face`). The help's own pattern (machined keeps stay square) works for the main cap's rect bosses; on
   a hole ring it crashes. The message names nothing a user can act on (only `--debug` shows the OCCT cause).
2. **A `Grow.hole`'s face paths cannot be addressed.** Lints name `bell_crank.body.keep[2]` and `side[101]`, `query`
   tags faces `bell_crank.body.keep[2]`, the help lists `keep[i]` as a face role, yet `aicad measure ...
   bell_crank.body.keep[0].area` is `unknown-path` with a self-contradicting message: "keep takes no [...]: only an
   operation's side takes a key, as in side[+u]; did you mean bell_crank.body.keep[0]...". `side[47]` the same.
   `body.keep.area` (all keeps) works.
3. **`aicad inspect <file> bell_crank.body` fails `unknown-material` for a project-declared material**
   (`aluminium_a356` in `[materials.*]`), while build, measure and render take it. `kernel/grow/check.how_of` reads
   `active_profile()`, which inspect has not entered as the project's (read `src/` to find). So inspect's grown
   detail (members, forces, widths, mass) was never seen in this probe. Likely the engine's A356 bracket too.
4. **Grow's own rings trip its process's lint.** Every `Grow.hole` ring at the cast min_wall (4mm, given or the
   default) comes out 3.71mm under the 1deg taper and warns `cast-thin-wall`; grown_ok reads the ring at the plane
   (4.00). The ring should be sized at the thin end of the taper, as the plane read already takes "the thinnest
   under a taper".
5. **Inside corners under the process fillet.** `form="soft"` (the default) is said to close inside corners at twice
   the cast fillet (6mm); the lint finds r 0.93 (first crank), 1.84 (second) and 2.4mm (spider's pocket) under 3mm.
   The fix it offers, `Fillet(3*mm, edges_between=(a, b))`, needs face names a grown body does not give stably.
6. **`Grow.hole` already cuts the bore, so a `Holes(...)` of the same size is refused `no-effect`.** The help says
   "its bore avoided, both drawn as exact circles after the form ..., then Holes(...) cut it" and Grow.hole's page
   "The part's own Holes(...) then cut it". Following that literally fails. Worked round by stating the cast hole 1mm
   under (11mm) and boring 12. grown_ok then still reads the hole's wall as 5.50mm (the brief's), not the 5.00mm left
   after the bore, though the help says it reads "every feature after the Grow".
7. **The bore is not an exact circle in the B-rep.** "drawn as exact circles" but the bore faces are bsplines
   (`faces(bell_crank, type=cylinder)`: 0 before the Holes). Drafted, a cone would be expected; a bspline will not be
   recognised as a hole by the drawing's callouts or the fab hole table.
8. **grown_ok's mass disagrees with `measure`** by 0.8-2% (59.43 vs 59.90g; 77.19 vs 78.69g): the pocket floor
   fillets, presumably, are not in its figure.
9. **Refusal codes.** The load/support placement refusals print as `error  error  grow: the load at (60, 0) lies
   outside the space or in avoid`: no code (`grow-...`), and "outside the space or in avoid" does not say which.

## Confusing or missing help

- **Loads and supports at a stated hole.** The first natural brief, `Grow.force` at the pin's centre and
  `Grow.fixed` at the pivot's centre, is refused (the bore is avoided). Nothing in `aicad help grow` says so, nor
  that a pin's load belongs in `Grow.bearing(centre, r, ...)` on the hole's radius, nor how to hold a body at a pin
  (there is no bearing-style support; I held it at 3-4 points on the ring, and the contact 1mm into the ring's
  wall). A `Grow.pin(centre, ...)` support, or `fixed`/`contact` at a hole's centre meaning its ring, would be the
  natural API; at least the help should give the worked pattern.
- **Edge Kt is promised but silent.** The help says grown_ok reads "each loaded free edge's concentration ... failing
  above edge_kt 1.3" and the main cap reports "edge Kt 1.07"; here neither pass line has it, because no edge reaches
  the "loaded" share of the target. The pass should say "edge Kt: no edge loaded (peak under X of the target)".
- **grow_cast's compression rule** reads "compression its own compressive_strength, else that times grey iron's
  3.36": it reads as if every cast material is 3.36x stronger in compression. The code (`cast_rules.COMPRESSION`)
  applies the ratio to grey iron only, 1 otherwise; the line should say so ("else, for grey iron, 3.36x; else the
  tension figure").
- **The cast lints cite grey iron** ("Bowmanville Foundry, Iron Casting Design Guide: grey iron 3 to 6mm") on an
  aluminium part.
- **No cast aluminium is built in.** `aicad help materials` has grey iron only among casting alloys; I copied the
  engine's `[materials.aluminium_a356]` block. A built-in A356/EN AC-42100 T6 would suit the grow topic's own
  worked example.
- **The overbuilt body is unexplained.** A brief asking margin 3 comes back at 14-37 with no line saying the least
  member (4mm) and the flanged rims govern. A "governed by min_member on N members" note would help a designer
  decide to shrink `min_member` or the thickness.
- `aicad help Grow`'s `ring(...)`, `hole(...)`, `bearing(...)` lines are cut at "...": fine, `aicad help Grow.hole`
  gives the full text, but the page does not say so.

## API rough edges

- Points are `(u, v)` tuples of lengths: `(x * mm, y * mm)` everywhere; a helper or a bare-number-plus-unit form
  would cut noise.
- `Grow.bearing(toward=)` takes a direction tuple or `"-v"`: works, but the tuple form is only in `help features`.
- Cold builds of ~2-3 minutes for two-boss briefs, every brief change (the cache is by digest, so a rebuild is 2s).
  An edit that failed after the Grow (the `no-effect` Holes) still cost a full 1m39s re-layout on the next run.

## What worked

- `aicad help grow` is clear and complete on the brief, the forms, the sections and the rules; `grow_cast` points
  to worked examples; `help frames` answered the plane's (u, v) at once.
- The C3 spider came out exactly symmetric (0.00%), chiral as the single torque direction should make it.
- The holes stay perfectly round (0.000mm), the flanged section and its pockets in both faces are right, and the
  renders read as real castings.

## Cost

58 tool calls by `evals/probe_runs.py` at the write-up (about 70 at the end); wall time about 21 minutes, 66% of it
in builds and renders (12 builds, 10m23s). Tokens to the write-up: 104 input, 108,652 cache writes, 5,468,212 cache
reads, 20,215 output: **$2.35 API-equivalent** at the script's Sonnet-class prices ($3/M input, $15/M output,
$3.75/M cache writes, $0.30/M cache reads). 21 lookups, none missed.

Stuck points:
1. Load at the pin centre refused ("outside the space or in avoid"): guessed the bore was avoided; switched to
   `Grow.bearing` on the hole's radius (from the engine cap's example). 1 build.
2. Support at the pivot centre refused: no help on holding a pin; held at four points on the ring. 1 build.
3. `inspect` of the body `unknown-material`: read `src/aicad/kernel/grow/check.py` and `actions.py` to find the
   profile cause; fell back to `measure` and the grown_ok line. 6 calls (src read noted).
4. Edge Kt absent: read `src/aicad/grow/check_plane.py` to learn it is printed only for judged (loaded) edges.
5. `machined(keep[0])` crash and then `Holes` `no-effect`: bisected by removing one change at a time; stated the
   cast hole under size. 3 builds, ~6 minutes.
6. Measure of `keep[0]`/`side[k]` refused: fell back to `query` and `body.keep`.

`src/` read four times: the inspect material failure (twice), the edge Kt rule, the cast compression ratio.
