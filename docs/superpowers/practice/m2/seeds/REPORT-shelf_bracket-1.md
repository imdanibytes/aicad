# Practice report: shelf_bracket (seed 1)

Scope: one slug, `shelf_bracket`, in `seeds/shelf_bracket-1/`. Sources were the brief's allowed list only.

---

## 6. Shelf bracket (sls, nylon)

- **Process choice:** sls nylon (PA12). It needs no support, and a ribbed L is well suited to powder sintering. `aicad guide` has no sls or cnc guide (only fdm-enclosures and woodwork-casework), so there were no process rules to follow; I used a 5mm uniform wall.
- **Builds:** yes
- **Checks passing:** 4/4 (min_wall; slots clear the gusset; slots stay on the wall leg; slots clear the shelf leg). No warnings.
- **Edit->build cycles:** 4 (first failed: `deg` not imported (NameError), found from the diagnostic; second: the first import fix was lost to a failed sed, same error; third: built ok but the upright was 105mm tall because it stands on the 5mm shelf leg, found from `measure bbox`; fourth: fixed, 100mm exact).
- **Matches conventional design:** partially. An L, a diagonal gusset and two slotted wall holes are present; the load runs along the gusset. Missing by choice: no fillets on the inner corner or on the gusset edges, and no chamfered or countersunk slot edges. The guide gap is the main cause (no SLS guidance); the rest is the author.
- **Friction:**
  - Wanted: a gusset as a standard feature, or a slot as a hole feature (`Holes` takes only a diameter). Had to write: a polygon on a `Datum.frame(normal="+x")`, and `Extrude(cut=True)` of `Sketch.slot` turned 90deg on the front face. Fix: a slotted-hole helper or `Holes` with a slot shape.
  - Wanted: the leg's overall height to include the base thickness. Had to write: `height - wall` for the upright, because `.on(shelf.end)` stacks on top. Fix: an example showing overall sizes with stacked extrudes.
  - Wanted: to read the sls/cnc rules (min wall, powder escape). Had to write: guesses. Fix: guides for sls and cnc.
- **Render:** `docs/superpowers/practice/m2/seeds/shelf_bracket-1/out/shelf_bracket-iso.png`, `docs/superpowers/practice/m2/seeds/shelf_bracket-1/out/shelf_bracket-front.png`

Measured: bbox 30 x 100 x 100mm, slots 5.5 x 14mm, wall and rib 5mm.

---

## Ranked friction

1. **No sls or cnc guide** — shelf_bracket: no process rules to follow.
2. **No slot or gusset helper** — shelf_bracket: slots are a turned cut-extrude, the gusset a hand-framed polygon.
3. **Stacked extrude heights** — shelf_bracket: overall size needed manual subtraction.
