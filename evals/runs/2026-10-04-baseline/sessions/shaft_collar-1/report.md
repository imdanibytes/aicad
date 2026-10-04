# Shaft collar (session shaft_collar-1): cnc, aluminium_6061

## Result

- **Builds:** yes. `parts/shaft_collar.py` (the main part) and `parts/collar_on_shaft.py` (a context assembly with the shaft, a pulley and the clamp screw) both build. `aicad test` gives "ok — 2 parts passed".
- **Checks passing:** 15/15 on the collar. They are min_wall(0.8mm), stock, hub proportions, the H7 bore, the slide-on fit, the clearance hole, the tap drill, thread depth, screw length, counterbore corner, head below the surface, 3mm under the counterbore, hole and pocket depths, edge breaks, and a grip estimate. The assembly passes 21/21: no_interference for three pairs, the bore-to-shaft gap, the pulley's seat on the collar, and the screw tip's depth.
- **Warnings:** none. There is one info line in the assembly build only: `unused-port` on `collar.tapped`. It is a hardware port on a datum, which names the M4 thread, and nothing joins it. I left it as it is (see Friction).
- **Edit->build cycles:** 20. The failures and how I found each fix:
  - `duplicate-name`: a port and a feature were both called `tapped`. I renamed the feature.
  - `reference-cardinality` on the slit wall. The diagnostic gave the two face centres, which showed `.at()` before `.on()` was ignored. I used `.on(..., offset=)`.
  - `unknown-role 'faces'` on the Chamfer. I used `edges_between`.
  - `bad-feature-args`: a feature name containing "+v". I used an identifier.
  - `TypeError`: a Quantity does not support `**`. I converted with `q / mm`.
  - A `load-unsupported` warning in the assembly on the counterbore floor. I fixed it by modelling the bought-in screw so its head bears there.
  - I measured the tapped hole's bbox and found it 0.54mm off the screw's axis. `Holes.through(wall)` centres on the wall's centre, and `Holes` refused a datum (`bad-feature-args`). I switched to an Extrude cut on a datum (`unknown-role 'wall'`, then `bad-port`), and then put the hardware port on the datum.
  - `gap()` refused a frame port. I ported the slit's wall face instead.
- **Skills the final build lists:** designing-an-object, fitting-parts, machining-parts, mounting-and-bracing
- **Matches the conventional design:** partially.
  - It is a one-piece slit clamp collar, as is conventional: a turned ring with an H7 bore, one sawn slit, and an M4 screw in a counterbore across the slit into a tapped ear. The size is 28 x 12mm for a 12mm bore.
  - **Author:** I did not model the two-piece collar; I only considered it.
  - **Author:** the low-head screw's rim stands out past the OD at its outer corners.
  - **Language:** there are no threads. The 4mm shank overlaps the 3.3mm tap drill in the section render, by design.
  - **Guidance:** the skill is silent on mill setups for a round part. I invented the indexed arbor setup.

## Design

Pieces:
- **The collar** is one Part, cnc, aluminium_6061, turned from 30mm bar and then milled. It joins the shaft by a slide-on H7/h6 bore that the screw clamps. It joins the pulley at its top face (`thrust` port, `load="down"`).
- **Context parts** in `parts/collar_on_shaft.py` are not made here. The shaft is 12mm steel bar. The pulley is an aluminium disc that rests on the collar (`seat`, `load="up"`). The screw is a DIN 7984 M4 x 14 low-head cap screw, steel, and its head bears on the counterbore's floor (`seat`, `load="up"`).

Options (cited in the docstring):
1. A one-piece clamp collar. I chose it because the whole bore grips, with no point load and no dimple, which is what "grip hard, come off, not chew the shaft" asks for.
2. A set-screw collar, modelled in `options/setscrew_collar.py` (outside `parts/`) and compared. `aicad compare parts/shaft_collar.py --option "setscrew options/setscrew_collar.py"` gives 15.01g (clamp) against 16.03g (set-screw). Both are one part with no lints. The diff is the slit, counterbore and two holes against one radial hole. I rejected it because the screw point digs into the shaft and it grips at one spot.
3. A two-piece split collar. I considered it and did not model it: it has twice the parts and screws, and nothing says the shaft end is out of reach.

Departures from a skill's convention:
- **heads:** the counterbore is 8mm, DIN 974-1's value for an ISO 4762 M4. It holds a DIN 7984 low head (7mm across, 2.8mm tall) instead, so the head sits 0.16mm below the surface at the screw's axis. An ISO 4762 head would stand about 1mm proud.
- **setups:** the mill setup is one clamping on an expanding arbor, indexed to cut from +x, -y and +y.
- **mounting-and-bracing** is listed only because the thrust port carries a load. A collar is not a bracket, so its items do not apply.

## Check items

- `designing-an-object/intake`: **holds**. The docstring's Intake lists purpose, load, grip, plain or fancy, and constraints, each marked given or assumed.
- `designing-an-object/options`: **holds**. Three options are listed with the choice and why, and options 1 and 2 are both modelled. The compare numbers above are cited. The two-piece option is not modelled.
- `designing-an-object/pieces`: **holds**. The collar is one Part with `process = "cnc"` and `material = "aluminium_6061"`. `parts/collar_on_shaft.py` is an Assembly whose context parts each declare process "none" and a material.
- `designing-an-object/loads`: **holds**. The `thrust` port is `load="down"` on the top face and `clamp_floor` is `load="+y"`. The `clamp` and `tapped` hole-pattern ports carry no load. `aicad inspect parts/shaft_collar.py` lists the loads. There is no `load-unsupported` warning in either build.
- `designing-an-object/skills-answered`: **holds**. This section answers every item.
- `designing-an-object/checks-pass`: **holds**. `aicad build parts/shaft_collar.py` gives "ok — 15 checks passed" with no warnings. `aicad test` passes.
- `designing-an-object/measured`: **holds**. See Measurements.
- `designing-an-object/explained`: **holds**. Departures are in the docstring and in Design above.
- `fitting-parts/from-mating-part`: **holds**.
  - The bore is `fit(self.shaft, "close")`, which measures 12.01mm.
  - The clearance hole is `clearance(self.screw)`, which measures 4.5mm.
  - The tap drill is `screw.d - pitch`, which measures 3.3mm.
  - The counterbore is `head_d + 1mm`, which measures 8mm.
- `fitting-parts/plug-envelope`: **not applicable**. There is no connector.
- `fitting-parts/reach`: **holds**. There is no `opening-too-small` warning, and no plugs.
- `fitting-parts/bearing-seat`: **not applicable**. There is no bearing.
- `fitting-parts/insert-boss`: **not applicable**. There is no insert. The tapped M4 hole is cut in the solid aluminium ear, not in a boss.
- `fitting-parts/press-stated`: **not applicable**. There is no press fit. The slide-on fit is stated in the check "slide-on: the bore over a 12mm h6 shaft ... 0 to 29um".
- `fitting-parts/sliding-fit`: **holds**. The collar slides on the shaft.
  - The clearance is the `shaft` param plus `[fits] close`.
  - `distance(collar_on_shaft.collar.bore, collar_on_shaft.shaft.surface)` = 0.005mm, which is `gap(self.collar.bore, self.shaft.surface, at_most=0.01*mm)` in `parts/collar_on_shaft.py`.
  - `no_interference(collar, shaft)` is also checked there.
- `machining-parts/stock`: **holds**. The docstring names 30mm 6061 round bar, 1mm a side turned off, parted at 12mm. The check "stock: a 30mm round bar, the OD 1mm a side under it" covers it.
- `machining-parts/setups`: **holds**. The docstring names two setups with faces clamped and datums.
  - Setup 1 is the lathe. The bar is chucked by its OD, and the datum is the faced end. Nothing is cut through the chucked OD.
  - Setup 2 is the mill. The collar sits on an expanding arbor in its bore, with the z=0 end face as datum. The slit is sawn from +x, the counterbore and clearance hole are cut from -y, and the tap hole from +y.
  - There is no undercut. One departure: the mill setup is indexed.
- `machining-parts/inside-corners`: **holds**. The counterbore is a round pocket with a 4mm radius. The check "counterbore: round, the head plus 1mm across, its corner at least 1.3 times the 6mm end mill's radius and a third of its depth" covers it. The slit is a saw cut ending in the bore, so it has no vertical inside corner.
- `machining-parts/pocket-depth`: **holds**. The check "depths: the counterbore under 4 times its width, the clearance hole under 4 times its diameter, the tapped hole through the ear under 4 times its diameter (3.3mm)" covers it.
- `machining-parts/walls`: **holds**. `min_wall(0.8*mm)` is in `checks()` and passes.
- `machining-parts/holes`: **holds**.
  - The clearance hole is ISO 273's 4.5mm (`shaft_collar.clear_hole.wall.diameter` = 4.5mm).
  - The tap drill is 3.3mm (`shaft_collar.tapped_hole.side` bbox is 3.3mm).
  - The thread is 7mm deep, 1.75 times the diameter, and is named in the docstring and on the `tapped` port (`hardware=M4_LOW`).
  - The checks "tapped hole: the tap drill ..." and "thread: 1.5 to 2 times the diameter deep in aluminium" cover it.
- `machining-parts/heads`: **holds**. The counterbore is 8mm, a DIN 974-1 value, with 3.05mm under it, checked as "3mm or more of aluminium under the counterbore". The head sits below the surface, checked as "the head (low DIN 7984, 2.8mm) sits at or below the surface". It is a low head, and that is the departure.
- `machining-parts/tolerances`: **holds**. Only the bore is a fit, H7, stated in the check "bore: H7 on the 12mm shaft, 12.000 to 12.018mm". `project.toml` sets `[fits] close = "0.01mm"`, `press = "-0.015mm"` and `clearance = "0mm"`. Everything else is at the default.
- `machining-parts/edges`: **holds**.
  - The OD is chamfered 0.5mm at both ends (`edges_od`, `edges_od_top`).
  - The bore mouths are chamfered 0.3mm (`mouth_bottom`, `mouth_top`).
  - The slit's six edges and the counterbore's mouth are chamfered 0.3mm (`slit_edge_*`, `cbore_mouth`).
  - The tapped hole's entry is chamfered 0.5mm (`tap_entry`).
  - The parted edge is broken by a chamfering parting blade, stated in the docstring.
- `machining-parts/turned`: **holds**. The body is a `Revolve` of the half-section on `Datum.axial("+z")`, chamfered. The one screw hole is off-axis and cut after, at x=10.5mm. It is not a bolt circle, so `polar` does not apply.
- `machining-parts/standard`: **not applicable**. The collar has no published standard to follow. Its bore tolerance is ISO 286's H7, cited in the check.
- `mounting-and-bracing/load-stated`: **holds**. `thrust` is `load="down"` on the top face, which really bears (the pulley rests on it in `parts/collar_on_shaft.py`). `clamp_floor` is `load="+y"` and the screw head bears on it. There is no `load-unsupported` warning.
- `mounting-and-bracing/arm-under-shelf`: **not applicable**. It is a collar, with no arm or shelf.
- `mounting-and-bracing/brace-below`: **not applicable**. There is no bracket.
- `mounting-and-bracing/arm-length`: **not applicable**. There is no shelf bracket.
- `mounting-and-bracing/wall-fixing`: **not applicable**. It is not wall-mounted.
- `mounting-and-bracing/shelf-fixing`: **not applicable**. There is no shelf.
- `mounting-and-bracing/hanging`: **not applicable**. It is not a wall-hung cabinet.
- `mounting-and-bracing/print-orientation`: **not applicable**. It is machined, not FDM, SLS or MJF.

## Measurements

The user gave one size, the 12mm shaft. Everything else is my own sizing.
- `aicad measure parts/shaft_collar.py "shaft_collar.body.side[bore].diameter"` = 12.01mm. That is the H7 bore on the 12mm shaft (12.000 to 12.018 allowed).
- `aicad measure parts/collar_on_shaft.py "distance(collar_on_shaft.collar.bore, collar_on_shaft.shaft.surface)"` = 0.005mm radial clearance. The collar's bore is 12.010mm, the shaft 12.000mm, and the pulley's bore is the same.
- `"shaft_collar.body.side[od].diameter"` = 28mm.
- `"bbox(shaft_collar)"` = size 27.9606 x 28 x 12mm. The slit takes 0.04mm off x, and the width is 12mm.
- `"distance(shaft_collar.slit_cut.side[+v], shaft_collar.slit_cut.side[-v])"` = 1.5mm slit.
- `"bbox(shaft_collar.clear_hole.wall)"` = 4.5mm hole, centre x=10.5, z=6.
- `"bbox(shaft_collar.tapped_hole.side)"` = 3.3mm hole, centre x=10.5, z=6, so it is coaxial with the clearance hole.
- `"shaft_collar.cbore.side.diameter"` = 8mm.
- `"bbox(collar_on_shaft.screw)"` shows the screw at y -9.1 to 7.7mm, so the head top is 0.16mm below the OD at the axis.
- `"distance(collar_on_shaft.collar.tapped, collar_on_shaft.screw.tip)"` = 6.95mm of thread engagement, inside the 1.5 to 2 times 4mm = 6 to 8mm band.
- `mass(shaft_collar)` is 15.0g.

## Friction

- Wanted: a mounting-and-bracing-free build for a collar whose only load is an axial thrust on a face. Had to write: the `thrust` port with `load="down"` on the top face, which lists mounting-and-bracing and its 8 shelf-and-wall items. Without the thrust port the skill is not listed. Fix: the trigger "a load across its face" fires on a load square into a face, so tighten it, or mark an axial thrust.
- Wanted: `Holes(d).through(...)` on a slit's wall, at the screw's axis. Had to write: an Extrude cut on a `Datum.frame` at the axis, because `Holes` takes no datum. A `Holes` through a cut's wall face centres on the wall's own centre, which the bore's curve moves 0.54mm off the axis. Only measuring the bbox showed it. Fix: let `Holes.through()` take a datum or a point, or document where a clipped face's origin is.
- Wanted: a hardware port for the tapped hole that the `unused-port` lint accepts. Had to write: `port("tapped", datum, hardware=)`, which raises an info because the exemption covers only a `Holes` pattern. Fix: exempt any hardware-carrying port, or accept `hardware=` on an Extrude's side face.
- Wanted: `Quantity ** 2` and `sqrt` in `checks()`. Had to write: a local `mmv(q) = float(q / mm)`. Fix: document that `q / mm` gives a float, or add `Quantity ** n`.
- Wanted: `gap(collar.tapped, screw.tip)` with a datum port. Had to write: a face port on the slit wall. `port()` accepts a datum and `gap()` refuses it at build time. Fix: accept frame ports in `gap()`, or refuse them at `port()`.
- Wanted: a counterbore on a cylinder's curved surface. Had to write: an Extrude cut on a datum, with the `Holes` clearance hole through its `.end`. Fix: a counterbore example or feature for round parts.
- Wanted: the catalog's low-head M4 (DIN 7984), and the roles of a cut's faces. Had to write: a custom `Bolt` (the catalog has only the ISO 4762 M4 with a 4mm head), and `side` instead of `faces` or `wall` on an Extrude cut. Fix: a low-head bolt in the catalog, and a roles table for cut Extrudes (`Chamfer(edges_of=extrude.faces)` is `unknown-role`).
- Wanted: guidance for a turned collar. The machining skill says a collar is turned but is silent on slits, tangential screws and the mill setup for a round part. I invented the arbor, indexing and 3mm-under-the-counterbore. A slit has no "feature" lint. Fix: a clamp-collar worked example, and a rule for setups on round parts.
- Wanted: a project `[fits] close` that fits any diameter. It is one allowance for all, set for a 22mm bearing in the example (+0.010). It happens to fit H7 for 12mm (0 to +18um). Fix: say in the skill that `close` must be checked at each diameter, as it already says for `press`.

## Renders

- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/shaft_collar-1/project/out/shaft_collar-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/shaft_collar-1/project/out/shaft_collar-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/shaft_collar-1/project/out/shaft_collar-top-section-xy-6mm.png` (section through the screw's axis: counterbore, clearance hole, slit and tapped hole)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/shaft_collar-1/project/out/shaft_collar-front-section-yz-10.5mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/shaft_collar-1/project/out/collar_on_shaft-iso.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/shaft_collar-1/project/out/collar_on_shaft-front.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/shaft_collar-1/project/out/collar_on_shaft-top-section-xy-31mm.png` (section through the joint: screw in the counterbore and the tapped ear, shaft in the bore)
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/shaft_collar-1/project/out/collar_on_shaft-front-section-yz-10.5mm.png`
- `/Users/danibytes/workspace/aicad/evals/runs/2026-10-04-baseline/sessions/shaft_collar-1/project/out/compare/compare.png` (clamp collar against set-screw collar; `compare.md` is beside it)