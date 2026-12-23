# Changelog

All notable changes to aicad are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html). Before 1.0, a minor version may change the modelling language.

## [Unreleased]

### Added

- The `making` kit: how a part is really made. `making.route` states what it starts as (a casting, a welded assembly, a bent sheet or a sawn block) and each setup's clamps and tools; `making.route_ok` proves that the tools and their holders reach every machined face, that the clamps hold and that the part and the tool stay stiff enough, reading the material as each setup finds it. `making.welding` proves a torch gets to every seam in the order the parts are welded (`aicad help making`; `examples/housing/`, `examples/bearing_stand/`).
- `machined()` in an assembly's `build()` takes its parts' faces: the steps done once they are welded or bolted together, read as a part's are (`aicad.steps.steps_of`) (#309).
- `thermal.enclosure(along="+z")`: the way the air runs through a box, so a part sees the air as warm as what it has passed: a fan ahead of a heater is in the room's air, one behind it in the heater's. Without it, `thermal.temps_ok` says that the order was not read (#305).
- `cnc-tall-wall`, `turn-slender` and `cnc-hole-entry`: a wall too tall for its thickness, a turned part too long for its diameter, and a hole whose drill starts on a steep face or has no room to get in (#298, #299).
- `Fillet`, `Chamfer` and `Shell` take several faces: `edges_of=[a, b]`, `Shell([self.body.top, self.body.bottom], 2 * mm)` is a duct open at both ends (#301).
- `thread.engaged(screw, nut, over=slide)`: the least length of thread the two keep, for a strength check.
- `aicad export --fail-fast` (MCP `fail_fast=true`).
- A part made in several steps: `machined(*faces, by=, step=, allowance=, varies=)` says the process, the name and the stock of each later step. Every step's process checks the faces it makes, a casting's machined faces included, which no machining lint read before (#7, #23). See [Parts made in several steps](docs/guide/steps.md).
- A casting may give its own mould, `mould = Mould.two_plate(pull, parting=...)` with a stepped `Parting`, and name its loose pieces with `mould_slide(..., toward=)`, as a moulding does; `cast-draft` and `cast-undercut` read each face against the piece that forms it (#16). `Mould` and `Parting` are imported from `aicad.kits.formed`, no longer from `aicad.kits.mould`.
- `process = "forge"`: closed-die forging, with its draft, undercut, web, rib and corner lints, its machined faces and drilled holes read by the shop's own, and each forging as the forge delivers it in the fab pack (`forgings/`). `[forge]` holds the forge's own figures (#6).
- `process = "wire"`: wire EDM, for a whole part or a later step's faces (`machined(..., by="wire")`). It refuses a face no straight wire can pass (`wire-path`) and warns of a corner sharper than the wire leaves and of a gap or a start hole too small for it. `[wire]` holds the shop's own figures (#27).
- `cast-look` (info) says where a casting reads as a set of boxes: sharp outside edges, bare flat slabs, sudden section changes; and the `designing-castings` skill leads a casting from its parting line to a review of its renders (#25).
- The hole table lists a casting's cored holes, with the size each is cast at where it is bored after; one with no `Holes` feature is a row too, no longer an `unlisted-hole` (#22).
- `process = "sla"`: resin printing (SLA, MSLA, DLP). It warns of a hole that would fill with supports (`sla-supports-inside`), a hollow that acts as a suction cup (`sla-suction-cup`), a layer that pulls hard on the film (`sla-large-layer`), an edge on the build plate with no room for the first layers' swelling (`sla-first-layers`) and a part too large for the printer (`sla-build-volume`), and names a better way up where there is one (`sla-orientation`). A project gives its own printer in `[sla]` and each resin's own limits in `[materials.<name>]`; the overhang and span defaults are Formlabs' for the Form 2, the area and bevel ones provisional. The fab pack gains `resin.md`. `aicad help resin` and [Resin printing](docs/guide/resin.md) have the rest.
- Areas in `project.toml` and overrides: `"150mm2"`, `"9cm2"`.
- `Process.material_limits`: the settings of a process's section that a material may give its own of, for a kit's process; `Property.check` refuses a bad value of one at its key.
- [Kits, facets and cards](docs/guide/extending.md): a guide page on how a project adds a field of engineering, shares a value between analyses and writes a standard of its own; the README leads with them.
- `examples/floor_fan/`: a 16in (Ø392mm) oscillating standing floor fan mixing moulded ABS, cast grey iron, CNC 6061 aluminium, steel tubing and bought-in hardware, with a four-bar oscillation linkage, manual tilt, telescoping pole, IEC 60335-2-80 10deg tip-stability check and unweighted-stand comparison variant.
- `StepFile("vendor/bracket.step")` uses a STEP file as a part's body: assign it in `build()`, then cut, drill, round and port it like any other. It converts the file's unit to mm, takes one solid of several or joins touching ones (`solid=`), gives the outermost flat faces a `Box`'s names (`top`, `front`, ...) and names any other face by a point (`faces={"pad": (x, y, z)}`). The part rebuilds when the file changes. An info, `step-file`, says which checks cannot read an imported shape; a file with no usable solid is `bad-step-file`.

- A part's drawing gives a swept feature by its path's points and its section, a draft by its angle and neutral plane, and a split by its plane (#24). A view with more than 12 cut-outs puts their positions and sizes in a table (#58).

- `aicad render`, `measure` and `export` take `--pose` (`pose` over MCP): the model at a pose that `mech.poses_ok(names=)` names, or at motion ports' values (`fold=90deg,x.travel=20mm`), with its solids moved, its belts and cables solved again and nothing rebuilt (#55).
- `gap(a, b, at=self.slide.to(40 * mm))` reads a gap at a position of a motion, a list of them together or a mechanism's pose, as `reach(at=)` does (#9).

### Changed

- `aicad measure --clearances` measures only the pairs that can be among the nearest: a pair with a cable or a belt was always measured exactly, however far apart the two are (#39).
- `fits(x, inside=)` passes a part only with `inside`'s material on both sides of it along two axes, and no longer one that lies in its bounding box's empty corner; `open=("+y",)` names a side open by design. The box and the sides are read in `inside`'s own axes, however it stands (#49).
- `gap(at_most=)` holds over the whole width two faces face each other over, not at their nearest points alone: a tilted lid fails at its far edge, and a plate over a strip of another fails with the share that lies across from it. `nearest=True` keeps the nearest points, for a round side by a flat one (#50).
- A medium or heavy build measures its checks lightest first and holds the heavier ones when one fails: a heat analysis, a full sweep or a build order no longer runs on a model a quick check has already failed. The build says what waits for which check (`heavy: 2 held until rig: gap(a, b) passes (...)`, `"held"` in the JSON), a held check has not passed, and `--only NAME` runs one all the same (`aicad help levels`).
- A sub-assembly's drawing is named and numbered by its full path (`assembly_left.head.pdf`, `rig-ASM-left.head`), so two of one name no longer overwrite each other (#231).
- `Dim.diameter(fit=, tol=)` with both is refused, as is a distance from a plane to an axis lying in it (#232).
- The assembly drawing says which fasteners the model has none of (#54).

- A project kit named `resin`, or with a process or section named `sla`, now clashes with the built-in one and is refused by name: remove it, or rename it.
- `Power.out(ratings=)` gives a pole's rated amps at each voltage, and the electrical checks read the one at its circuit's volts; a circuit over the highest rated voltage fails (#129).
- `aicad sim` and `aicad analyse` run under the time limit their `--timeout` names (600s by default; a sweep has that long for each step). They took the option and ignored it (#110).
- `render`'s `frames` is a whole number from 2 to 240 in the CLI, the worker and the MCP server alike; a wrong one is refused before anything is built, where 0 meant the default (#111).
- An animation holds one frame's scene and picture at a time instead of every frame's, and a still camera draws each pose once: half the memory and about a quarter less time on the folding chair, the same bytes (#191).
- A `Length` param is above 0, on every path a value takes (the constructor, an override, an assignment); a param that may be 0 or below (a position, an offset) is annotated `SignedLength`. A `Length` whose own default is 0 or below still takes any length.
- The ports of `Pressurestat` and `PressureGauge` onto the boiler are named `inlet`, not `port`, which hid the part's own `port()` (#98).
- `part.port(...)` is called in the part's own `build()` (or by the assembly whose `drill()` made the holes); on a finished part it is `frozen-part`.
- A passing `no_interference` has no `location`: where two parts do not overlap there is no overlap to point at. It used to give the closest points of the two, which took far longer to find than the overlap itself (14 to 30 seconds a pair on a wire guard). `gap` measures how near two parts come.
- A long run says which checks are being measured now and for how long (`measuring fan: turns(oscillate) (9:36), fan.head: build_order (0:40)`), in its progress lines and in a `kernel-timeout`, instead of the last part whose checks began (#259).
- Checks in parallel are taken from one shared list, the longest first, by whichever process is free, instead of being shared out beforehand by estimate: one worker no longer runs on while the others stand idle (#263). The recorded times serve a sub-assembly built alone and its whole machine alike.

### Removed

- `aicad.core.graph.BODY_FEATURES`: a feature class says itself whether it makes a body.

### Fixed

- Two rods, bends or cables of one thickness drawn through each other are no longer read as apart: `no_interference`, `parts-overlap` and `cables_ok` could pass them, or give the wrong volume, where their centre lines meet, and a cut or a join of two such rounds could leave its material as it was (OpenCascade reports success; OCCT-1110) (#321).
- A point inside a printed boss that touches a wall is no longer read as outside the part, and a join whose merged faces can't be checked keeps them unmerged instead of failing (OCCT-1111, OCCT-1112).
- `build_order` is much faster where parts sit in close bores: a part held round a rod is only tried along it, and a way that is blocked as the parts stand is no longer walked, and an order that sticks goes on from there instead of starting again (#20). It presses a `mech.SpringBetween` as it does a `mech.CoilSpring`, and plans a sub-assembly without the camshaft of the machine around it, its valves shut. It takes a circlip off sprung over its shaft or into its bore (#279), a part `joint()`ed to a stuck one by its own way (#42), and a screw in a blind or short thread only as far as it is engaged (#21).
- `aicad export --format fab` runs the build orders before the other long checks, and takes `--fail-fast` (#18).
- A screw through several plies has its head on the outer one, across a clevis's gap too, unless the head fits in that gap (#177, #251), and a ring that does not go round its post does not slide on it (#252).
- The fab pack counts what a model has: cut parts that differ keep their own rows (#180), patterned screws and clips (#181), nuts and a bought part's own fasteners (#182), supplies of a sub-assembly and cables by the metre (#190). `DATA;` or `ENDSEC;` inside a name no longer cuts a STEP file short (#186).
- `allow("parts-overlap")` without a part allows every pair below its assembly (#173), and `without=` a pattern of sub-assemblies leaves out all their parts (#178).
- An exploded view sends a part further along its way off where it would be drawn through another, sub-assemblies included (#57), hides the cables of a sub-assembly its build order opened at any `--explode-depth` (#189), tells a part out of sight from one with no room for a marker, and breaks its legend between words (#269).
- A casting's as-cast body has its drilled holes closed through the machining allowance, where each left a crater on a machined face (#128), and the allowance on its curved machined faces too (#23). One with many holes no longer comes out empty or in pieces (OCCT-1010).
- A grown body comes out the same on every machine: its layout no longer follows the solver's route, which another processor changes (#314). Some grown bodies change a little, and one with several load cases is laid out in about half the time.
- Sheet metal: a hole's width in the flat is its own lines' and arcs', so a round one as wide as the sheet is thick no longer warns (#74); a closed hem folds flat whatever `[sheet] k_factor` is, and a point a hair short of a bend's start no longer lands a turn away (#138); `Embosses` takes `angle=90*deg`, `xyz` points and its `radius`, and its hollow keeps the sheet's thickness on a sloped wall (#119).
- Machining: `turn-stock` reads a shaft off its axis to its farthest point (#70); a hob no deeper than half its diameter, and a gear's teeth are counted where an edge ends on the reading circle (#214); a through hole facing a distant wall is as deep as the material beside it (#215).
- Moulds: a face whose shadow OpenCascade can't sweep fails its mould half and is a gap in the fab pack, where the half was cut to trap the part (#135); a bore's faces must close a full turn at one depth (#140); a blade on a hub is no longer read as a wall under a rib (#261).
- `fdm.plate_extent` reads a turned cylinder at its own diameter (#71), and `fdm.split` refuses a `pitch` or `overlap` that is not above 0 (#136).
- `sewn.panel` refuses hems at its two ends that overlap (#73).
- The core no longer reads `[fdm]`, `[cnc]` and `[cast]` by name: a part of no process builds with those kits out, and a setting no kit has is refused as `bad-kit` (#92). A material that `extends` one the project gives a density takes it (#102).
- The brand style check reads doors and windows along the product's own axes, and a door with no body is a fault instead of a crash (#141).
- `turns_ok` over several slides sweeps a cable's span that its bundle shares at the bundle's radius; it used the cable's own, and passed a part inside the bundle (#175).
- `smooth()` fails, and `continuity()` reads `apart`, where two faces stand more than 0.01mm apart, however alike their normals; a reading that is no number is `not-measurable` instead of being dropped (#176).
- `turns` checks a cable's or belt's reading of 0mm again wherever the reading comes from, and a touch that does not count no longer hides the closest pair (#184, #185).
- A sweep's messages name the axis its pairs lie side by side along instead of "the linkage's plane normal", and a part with a motion of its own is no longer told to go in `carried=` or `rides=`: sweep the two motions together, or tie them (#11).
- `turns_ok` over several slides takes a spring between them, re-solved over both (#193).
- `before_ok` moves a port that a sub-assembly forwards with the part that declares it (#206).
- `trips_ok` reads "not touched" at every mount error and where the axis stops, takes no graze of a round flag for its inside, and checks every host a slotted mount is screwed into (#207). The overhang and port lints read through a seam the same way (#187).
- `angle()` and `.axis` take cylinders a millionth of a radian apart for one axis whichever way each points (#188).
- **`thermal.network` reads the fall in temperature along a part.** A long bar with a heater on its end, or a plate with a small hot part on it, was one temperature, its average, so a part at 420°C passed a 200°C limit. A part that is not at one temperature is now split, and `temps_ok` reads its hottest place; its average is `mean_temperature`, which `growth` and `mech.fits_ok` read (#292).
- **Strength checks read the section a part really has.** `holds_ok` counts the stress at a hole's edge at any width (one over about 10mm was left out), by how wide the hole is in its strip and which way it is bent (#291), gives a round, tubular or rectangular bar its own twisting stress (a round one was rated at twice its value) (#308), and reads a bar the same however it is drawn in its own axes (#304). `fluid.walls_ok` rates a rectangular wall as a rectangle, not as a round plate (#293).
- **A linkage's pins are read as built.** `turns_ok` fails a pin whose `bolt=` does not fill its hole in both links (#311), and `stands_ok` rates it at the bolt's own diameter, refusing a `d=` that disagrees (#310).
- **A thread is read over its whole travel.** `turns_ok` fails a screw that runs out of its nut within the slide's range, and says the least thread it keeps (#312).
- `cnc-undercut` reads a ball or dome that several setups reach together as machinable (#300).
- A `Sweep` whose path crosses or crowds itself is refused, where it built a solid that overlapped itself (#294).
- A hole drilled at an angle says so on its drawing (`⌀8 THRU, drilled 12° off square toward -X`) and is placed where its axis meets the face (#306). `Holes` on a tilted datum clear of the part takes an `xyz` point on the datum's plane (#307).
- `aicad run --json` says so (`no-record`) when a step's process ends without a readable record, instead of a failed step with no reason (#116).
- A shape's triangles for the spin, linkage and plate checks are the same wherever it stands, as every other check's have been since #163.
- `meshes_ok`, `turns` and the other gear checks refuse an angle that is NaN or infinite.
- A part's strength and stiffness follow its temperature in every check that reads them, solved or declared (`service_temp`): `holds_ok` of a metal part (#283), `screw_fits(load=)` (#286), `flex.checks` (#287), `grown_ok` and `fluid.walls_ok`. Each metal has the highest temperature its figures hold to; over it aicad rates no strength. `strength` is a facet beside `modulus` (`aicad help analyses`). `stands_ok`, `weld` and `flex.make` read `service_temp` only: they size before anything is solved.
- A heavy build started from Python (`aicad.build(..., level="heavy")`) gives its checks the temperatures and other values its analyses solve, as the command line does; it rated a part in 60°C air at 25°C (#284).
- **`electrics_ok` rates a supply in the air it is really in.** It derated at its own `ambient=` (40°C) even where a `thermal.network` of the same model found the box hotter, so an overloaded supply passed. The network now writes `air[part]`, the air round each part, and the supply, voltage-drop and cable rows read it, or the solved cable temperature; the higher of that and `ambient=` counts (#285).
- **`mech.fits_ok` reads a fit warm as well as cold.** A press-fit aluminium hub that comes loose on its steel shaft at 120°C passed. Each pair with a solved or declared temperature must be the kind it asks for at 20°C and there; a material with no expansion is read at 20°C only, and the check says so (#288).
- **No stated heat is lost.** `thermal.source` on a part with no body, or on an assembly the network splits into parts, was dropped and the network passed cooler than it is. It now goes to the nearest node above it, and where there is none `thermal.network` is `missing-input`, naming the part and its watts (#290).
- `insert wall` and `pilot wall` find a thin place wherever it is: besides their even rays they aim at each nearby face's and edge's nearest point, so a narrow slot, groove or slit between the rays no longer passes (#51).
- `Holes(at=)` refuses the same position twice (`bad-feature-args`): two holes there were drilled as one and counted as two (#76).
- `Nut(thread=True)` has its thread: every style is tapped, where the bore was left plain (#121). A short countersunk stock screw models its thread, one too short for any is refused at its line (#126), and M1 to M2 threads get their lead-ins (#123, OCCT-950).
- Inch fasteners: a socket's depth in inches was read as mm (#118); `#1-64` is a No. 1 screw and `1-8` a 1in one, in `Screw`, `thread.unified` and `ThreadSpec.call` alike (#122); an inch screw's own thread is modelled, tapped (`hole.tapped(UNC1_4_20)`) and matched by `screw_fits` against `thread.unified(...)` (#124). On a print they are held to the same 5mm floor as metric ones.
- A fastener's designation is no longer half read: `RH` is right-hand (#120), a left-hand one is refused instead of made right-hand, and a standard aicad has no table of (`"ISO 14583 M4"`) is refused instead of read as a socket head cap screw.
- `screw_fits` with a button or pan head over a counterbore fails with its reason instead of a `KeyError` (#124), and `Pivot` asks for a length where a screw has no stock lengths instead of failing on an empty list (#125).
- A Torx screw is reached with a screwdriver, not a hex key, and the `PT_K..` screws for plastics say theirs is Torx, so `build_order` takes them (#278). A `ShoulderBolt` in its tapped hole is a thread relation, not a `parts-overlap` (#280).
- A linkage built or driven within rounding of a toggle is refused again: a second constant of the same name had switched the limit off. `spf` is a softwood for dovetails too, and each catalogue row has a name of its own (a ball nut is `NUT_1204`) and says how it is imported (#142).
- The time limit of a command counts from when OpenCascade has loaded, as documented: on a busy machine a short `--timeout` could run out while it loaded, and a part that would have crashed or built was reported as `kernel-timeout`.
- Drawings keep a shallow depth in wood (1.5mm was written 2) and give a pocket's real outline: round, slotted, with rounded corners or three-cornered (#58). A thread cut short is dimensioned at the length left (#233).
- Balloons on an assembly drawing keep their spacing all the way round (#228), holes too close together are found whatever lies between them (#229), and the sheet keeps the better of the two layouts it tries (#230).
- A motion trail is dashed where a part hides it, and only there (#179).
- A check or part worker that fails or is killed loses only what it had not finished, not all it had done, and the build says on stderr how it ended with its last words; `AICAD_CHECK_WORKER_LOG` is gone. A worker no longer fails because another build of the same tree stored its verdicts first, or because it ended before it was handed its work (#38, #59).
- A size or a measured value that is NaN or infinite is refused (`invalid-size`), and a check that measured NaN fails; `gap`, `distance` and `check(measured=)` used to pass one (#69). `+(2*mm)` and `1/(2*s)` work; a number over a length says why it is refused (#93).
- `Holes(at=[])` is refused instead of building nothing (#66).
- `format_result` says `FAILED`, not `partial`, when a check above the build's level failed (#99).
- A sweep's bend rule reads the section's turn and offset, so a turned section can no longer pass a bend it would fold in, and an offset circle isn't refused for its box's corner (#104).
- `Skin(wall=)` with rings packed near its ends, `Skin.network` of only tips, and `Layup` over uneven stations in a line or a folded line build or are refused with a code, not a raw Python error (#84, #85, #89).
- A face named by two others matches in either order (#81); a role a feature does not have (a full `Revolve`'s start) is refused with the reason wherever it is named (#103).
- Params are read the same with postponed annotations and through several base classes, and one annotation that can't be read no longer hides the others (#97); `traits` given as a list works, as a bare string is refused (#90).
- Names given to `port`, `drill`, `add` and assigned lists are checked by one rule, so none can hide a method or another member (#98); a port seen from outside its part is a view, so the part's own record is the same whoever reads it (#101), and a pattern's port takes a slice (#86).
- `edges_between`, `Shell` and `fit(needs=)` refuse a wrong argument at your line (#87, #88); `machined`, `fit`, `cored`, `allow` and the mass checks take an exported part or port as they take a face (#94).
- `ride()` refuses a circle that closes through a part one of them holds (#100).
- `Datum.frame(up=)` sets which way v points: without it, u and v turn by 180deg as a tilting normal passes 26deg off z (#258). `rest_points(frame=self)` reads the contacts in a part's own axes, as `centre_of_mass` does (#266).
- A `measure` expression or a path nested more than 64 brackets deep is refused, not a `RecursionError` (#183).
- `holds_ok` no longer passes a design it should fail: a belt with one pulley on the path is held to `deflection=` (its closing, always 0mm there, was compared instead, #194), and a printed part at its HDT - 5°C, where no strength is left, fails naming the material to change instead of failing to measure (#192).
- A solved temperature reaches every check that reads a part's: `holds_ok`, `belt_ok`'s frame and the cable clips read the declared `service_temp` in a run whose `thermal.network` had solved a hotter one (#82). A facet of a port or of a kit's own kind of entity falls back as a part's does (#96), and a coupled solve in which a value comes or goes between sweeps has not converged (#83).
- `framing.uplift_ok` and `racking_ok` take the wind's `duration=` and `service=` class for every characteristic capacity (1.1 was fixed, 22% too much in service class 3) (#203); a notch under uplift is checked by the size of its shear, and a sheet edge with no room for a nail carries nothing (#216).
- `mech.stands_ok` rates a tab's and a tube's bearing by the bolt whose shear it rates, not an 8.8's (#213), and refuses `feet=()`.
- `mech.drives_ok` on any coordinate, and the fixes the torque rule offers, scale a stepper's torque by the current its driver sets, as the torque rule does (#212).
- A herringbone gear puts no thrust on its shaft and each half overlaps on its own width (#199); `ShaftLoads.of` reads a shaft placed upside down with its turn and thrust the other way (#200). Two gears whose modules differ by a rounding mesh (#72).
- `Load(port, 10*N)` in a mechanism's statics pushes along the port's own `load=` direction, as `holds_ok` reads it (#202).
- A ball screw with a fixed unit at each end is stiffened, checked for buckling and rated by both, whichever `supports=` names first (#198).
- `mech.synthesise` reads an `Avoid("coupler", ...)` in the coupler's own frame in motion generation, as `pins=`, and a linkage near its toggle solves at full precision (#211).
- `belt_ok`'s frame rule holds the tensioner's own pivot with the other joints pinned: a swinging tensioner needs no `fixity-decides` allow (#37). A tensioner end the belt cannot be routed at fails every rule that reads it (#205).
- A built plate's stiffness is read once over an edge-drilled hole and on its triangles' edges (#196), and a plate with no thickness is refused (#209); a closed section with holes off its centre keeps a positive torsion constant where its solve fails (#197); a stiff rotation held beside a soft translation is no longer let go in a first mode (#201); a bracket whose stiffness is a guess is a `placeholder`, one or several (#208).
- `flex.checks` on a metal or a material with no data gives verdicts instead of failing to measure (#158). `weld.Stiffness` under a case with no `FrameLoad` is refused naming `per=` (#137), a composite `Vessel` too short for its stepped plies where it is made, its burst the first layer to break whatever the step (#127), and a `ToolSpec` that turns at no speed where it is made (#79).
- `tip_ok` counts the spindle nose's tilt: its shaft and bearings are read with the cutting force at the cutter's tip, not at the collet nut, so a nose read from its shaft gives 1.6 to 3.2 times more at 20 to 40mm of stickout. A `stiffness=` you give is one figure at the nut and says so (#195). The router example's tip is held to lighter cuts its DC52 can take (20N in wood, 5N in aluminium).
- A check whose boolean OpenCascade could not finish fails and says so. It read as "nothing in the way", so an oil hole, a trip pin, a wood joint or a cable clip could pass unchecked (#204, #130). A fluid opening set away from its part is closed off within the air the check reads (#117).
- `Holes` reports each hole that cuts nothing, by its number and place, though the others cut (`no-effect`, #67). **A model with a hole off the part built before and is refused now.**
- A `Sweep`'s `end` stands where the sweep ends, so what is placed on it does too. It had the start's frame (#154).
- `drill()` drills the same wall wherever the assembly stands (#155).
- A distance or a rest read from a part's triangles is the same wherever the part stands: each face is meshed where its shape was made, then placed (#163).
- A shaft is not taken for half of a split bore, and a short face inside a bore doesn't end it (#164). Parts nested with `nest_gap = "0mm"` no longer lie over each other (#166). A tapered pipe thread sweeps as its cone, not a cylinder (#168). A healed fillet's cone stops at its apex (#165).
- A feature that works on a body and comes before one is `needs-body`, for every such feature (#157). An exception of OpenCascade's own is the feature's `feature-failed`, at its line, not a crash (#161).
- A grown body whose outline has a crumb at a bore, or a spline on it, is drawn rightly. The crumb became a whole circle, or raised a `TypeError` (#159, #160). A flanged one's floor fillet that OpenCascade throws on is tried at the next radius, and a side beside a machined step keeps its own plane (#171). A change to any of the kernel's sources redraws a stored grown body (#170).
- A cut or a check on a helical thread no longer misses material: OpenCascade's non-destructive mode, which the checks used, can (OCCT-900).
- `Fillet` and `Chamfer` with `edges_between=` leave out the edges where the faces meet smoothly, as `edges_of=` does (#167). `rests()` takes a feature as a support (#174).
- `electrics_ok` and `wiring_ok` fail a supply rail or the mains wired onto a signal input (#217), and `wiring_ok` conductors of unequal section in one twin ferrule (#222).
- `estop_ok` settles the contacts from rest, so a hold-in contact alone never counts as starting the machine (#218).
- An uncabled feed no longer zeroes its circuit's current (#219), and an uncabled mains supply still gives off its loss (#221). AC mains is told from DC (#220), and parallel contacts share by the feeds they have (#235).
- `wiring_ok` follows an isolated input's own return (#236) and reads a sub-assembly's own pins (#237); a bridge over three or more pins is drawn as a daisy chain (#238).
- A cable's I²R counts the cores that carry its current (#239). Thermal links in parallel are all kept (#223), the Biot number reads the air a part sheds to (#224), and a wall shared by two enclosures sheds to both; `thermal.convection` refuses an infinite coefficient (#240).
- `rf.pattern` finds a linear array's beam where squint or its elements' shifts took it (#225), and its bands hold every pairing of frequency and shift (#226). A grating lobe is read with the beam squinted, and a substrate too thick for its patch is refused (#241).
- A cabinet's earth stud is held clear of openings (#75), and a bundle too thin for its sleeve is not clamped (#139).
- The desk no longer counts among the parts in a clip screw's way (#227), and a clip's edge is measured along its own axes where its host's face lies askew (#242).
- A build worker is stopped with everything it started, and its process id is never signalled once it has been reaped, so stopping one can't reach another program that got the number (#107).
- A job's cancel holds: it is `cancelled` only once its process has ended, whenever in its life the cancel comes; two starts, a start and a clean-up, or a cancel and a finish no longer race for its record (#108).
- The MCP `jobs` and `run` tools no longer hold up the server's other calls, a cancelled `wait` stops waiting, and a log's tail is read from its end (#109).
- `sys.exit()` in a model's checks, lints, card rules or parameters is a `user-code-error` with its place, as in `build()`, and never ends the worker (#114).
- `aicad catalog --serve` prints its address on one line (#115).
- Releases published to one catalog folder at the same time are all in its index, whichever process publishes them (#132).
- A sweep's chart leaves a gap where a reading is infinite or not a number, instead of failing (#210).
- `--section yz=0` reads as `yz:0`; `--ghost` and `--highlight` take paths below `--part`'s part; `aicad build --part` says how to build one part (#267).
- An `Assembly` that records any body feature is `assembly-feature`: a `Thread`, `Grow`, `Wrap`, `WrenchFlats` or a kit's feature used to be taken without a word and left out of the model.
- OpenCascade's own messages no longer reach stdout while a STEP file is read or written, where they would break a `--json` reply.
- A grown body's drafted side meets the machined side it runs into at the same place on every machine, and never cuts into it. Their outlines cross twice, as far before the join as after, and rounding picked one: the test main cap came out at 33.6 or 34.2cm³ depending on the CPU.
- `grown_ok` and `inspect` report a grown body's exact volume (`volume_props`) instead of OCCT's default-accuracy integral, which read several grams off and swung across machines on flanged B-spline pockets (OCCT-029).
- A kit registered, reloaded or taken out changes every registry whole or not at all: a reload that fails leaves the kit registry and each section's as they were, one that drops a thing its own or another kit's declaration still names is refused, and nothing keeps a replaced kit's settings (#95). Whatever aicad keeps of the registry (the parts catalog, `aicad help --find`, a kit's help, hooks named `"module:function"`) is read again after a change (#131).
- Upgrading an installed kit or editing a project's re-runs what it can change: every kit's source is in the key of each cached part, check and analysis, and a kit edited since it was loaded keys nothing until it is loaded again. A relative import (`from .sub.mod import X`) keys each `__init__.py` it runs (#106).
- `aicad help`: a project kit's `help.toml` that is not UTF-8 text is named and left out instead of stopping the command, a topic refused for a core topic's name is always named, `--find` measures nearness in the file's own lines, and an installed aicad shows its files by their path in the package (#152).
- A grown body is laid out again when what its process's rules read changes: the process, the material, a `[cnc] cutter`, a `grain` or `pull_direction` an assembly above it declares. Its cache key held none of them, so a warm build kept a body laid out for another material (#105). A check is keyed by everything its part inherits too (a wood part's `grain`), and a body whose evaluation read something its key lacks is not stored, and says so.
- A check whose measurement broke (a bug, memory run out) fails that build alone: it is no longer stored and replayed until the cache is cleared (#260).
- A project file that builds another (`build_file` in a helper) keeps the modules and kits it had loaded, so it stays cached and what it imports next is its own project's (#112).
- `aicad render`, `measure` and `query` lint an unchanged model once: a build that runs no checks now stores its lints and replays them, where only a build that ran its checks did, so a warm render of the engine no longer spends two minutes linting (#34).
- `aicad cache --clear` removes the last-result index, `checks-last.json`, too (#113).
- Large and close-fitting assemblies no longer fall into checks that run for 10 to 25 minutes. A motion or a straight pull between two finely curved or many-faced parts was given up past a fixed number of triangle pairs and measured exactly instead, over a hundred times slower. There is one search with no such step now: it takes boxes as well as spheres round the triangles, cuts long wires across instead of into slivers, and meshes the few close faces finer where the fit is tighter than the mesh can tell (#253, #254, #255, #256). The standing fan's heavy check takes 85 seconds from nothing instead of 159.
- A check whose assembly names a part above it (a pump tied to the engine's cycle) is stored too, and measured again when the tree that holds both changes, so `--only build_order` after an export replays every order (#19).
- A machine posed another way (`-o crank=90deg`) replays what its sub-assemblies' checks read of themselves: interference, fits, gaps, walls, sweeps, screw fits and `build_order`. Each part's place in the world was in every check's key, so tilting the fan's head measured its guards against its rotor again. A check that reads gravity, the desk or the world's axes (`tip_ok`, `holds`, `reach`) is measured for each pose, as before (#262).
- An unchanged build replays its results where a check's figure came straight from an array (`mech.turns_ok` of a rotor): that check and the whole build's verdicts were measured again every time. The fan's unchanged heavy build takes 3 seconds instead of 54.
- `build_order` gives the same order however the assembly is tilted: it read which parts stand on the ground off boxes in the world's axes, where a wide tilted part seems to reach far below a narrow one.
- A mesh reading no longer takes a sound part for one many times its size: OpenCascade cuts some faces into pieces it then meshes wrongly (OCCT-870).

## [0.1.1] - 2026-12-22

### Security

- A catalog source's token is sent only to the server you bind it to in the environment: beside `ACME_CATALOG_TOKEN`, set `ACME_CATALOG_TOKEN_ORIGIN=https://parts.example.com`. **A project that reads or publishes to a catalog with a token needs that second variable now**; without it the request is refused and the message gives the line to set. A redirect to another origin doesn't carry the token, and one from https to http is refused.
- Catalog package names and versions are checked wherever they are read (a source's index, the cached index, `catalog.lock`), a package with a link in it is not published, and downloads, uploads and archives have size limits (64 MiB, 256 MiB and 10,000 files unpacked). `aicad catalog --serve` takes one publication at a time.
- Over MCP, `publish` writes only inside the project or to a server, whether its target is a folder or a source's name.
- A project's `.aicad` folder is used only as real folders (`aicad.project_state`): `aicad cache`, `aicad jobs`, `aicad feedback` and the catalog refuse one that is, or holds, a link. If you had linked `.aicad` to another disk, remove the link. A job's record is read only from its own numbered folder, and cancelling signals only a process whose command line names that job.
- `run` as a job (`--async`, MCP `async_`) never reads its target as a flag.
- A rendered picture is at most 8.3 megapixels (3840x2160, or as many in another shape) and an animation 500 megapixels over all its frames; a 3840x2160 view takes about a third less memory, and parts behind parts no longer add to it.
- The MCP server splits remote catalog mutations out of read-only `catalog` into `catalog_manage` (annotated destructive and open-world), replaces `WRITING_TOOLS` with an exhaustive `TOOL_ANNOTATIONS` map, confines MCP `publish` folders and `query(out=...)` preview writes to the project root.
- `aicad feedback` broadens scrubbing (HTTP `Authorization` headers, `bearer`/`token` values, underscore-prefixed secret assignments and quoted values with spaces, single-credential URLs, IPv6 addresses, `file://` URIs, raw and resolved project/home paths, and underscore-joined user/host names), validates draft ids and schemas in `load()`/`delete()`, filters `FeedbackDraft.url()` query keys to the form's fields, writes drafts atomically via `mkstemp`, and handles binary body input, `EOFError` and `--json` stdout purity in the CLI (#244).
- `aicad run` stores supervised step records outside a project (or when `.aicad/run` is a symlink) in a private `0700` temporary directory removed on exit instead of shared `/tmp/aicad-run`, writes step records with `O_CREAT|O_EXCL|O_NOFOLLOW` and atomic replace, guards `clear_stale()` against symlinks and unrelated files, and handles invalid step record JSON without raising (#245).
- Export writers confine generated file paths to the target directory through `kernel.export.safe_path()` (covering `_export`, `_machined`, `_export_each`, `fab_export` and `shop_frame.write_parts`), `fab_export.export_fab()` converts output directory creation `OSError` failures into `export-failed`, and `Part.__setattr__` rejects non-identifier public attribute names with `bad-name` (#246).
- GitHub Actions workflows enforce top-level `permissions: contents: read`, pin all actions to full commit SHAs, isolate `contents: write` to a dedicated `publish-map` job that merges shard test maps atomically on green `master` runs (#143), and run lint, plugin and architecture checks before building release artefacts (#247).
- Dependencies raised past their published security advisories: Pillow 13.0 (now the floor, `pillow>=13.0`), pypdf 6.21.4 as the dev floor (locked 7.4.2), certifi 2026.11.20 and opentelemetry-api 1.46.2.

### Added

- `min_wall(t, on=[...])` takes a list, as `allow(on=)` does: a wall between two features (a pocket and the pilot beside it) is held to its own limit.
- `tests/test_fuzz_bad_designs.py`: bad designs on purpose, random parts each built to break one check in a way known by construction (a plate with holes anywhere, a hole's sliver to an edge, a tube, a pin, a knife edge, two blocks overlapping by a thousandth of a millimetre along any axis), which the check must reject, with the family's good designs, which it must pass. What the checks still miss is kept there as strict xfails: `fits()` against a container's bounding box only (#49), `gap(at_most=)` on the smallest distance (#50), the insert and pilot wall checks between their rays (#51).
- `aicad feedback`: draft an issue on aicad in ISSUES.md's format, scrubbed of paths, user and machine names, emails, IP addresses, tokens and keys, and saved in the project; `aicad feedback send ID` shows it and opens GitHub's new-issue page filled in, for a person to read and submit. The MCP server's `feedback` tool drafts but can't send. `AICAD_FEEDBACK=off` turns both off on a machine.
- `build_order(self, base=self.<child>)`: the part exploded views keep still (`render --explode`, `--steps`, the fab pack's pictures), so a part put together on the bench and fitted first no longer sends the frame flying past it.
- `tpu`, FDM's flexible filament (TPU 95A), as a built-in material: its density, 1.22g/cm³ (Polymaker PolyFlex TPU95's sheet).
- Reference parts: `reference = True` marks a part the design is built around but does not supply (a camera, a payload). It is checked like any part, its process is `none`, and the fab pack lists it as an `R` row under "Reference parts (not supplied)" with no file of its own.
- A part's given mass: `weighs = 900*g` (and `weighs_at` for its centre of mass) is read instead of its body's volume times a density, for envelopes like a camera or a motor.
- `hole.bore("608")` takes a bearing's number, and `BallBearing(B608)` its spec, as each took only the other.
- `Pose.x` (and `.y`, `.z`) says a Pose is along `u`, `v` and `n`, not a bare `AttributeError`.
- `no_interference(a, b, c, ...)`: three or more parts are each pair, yielded as one (the `parts-overlap` lint already warns of any pair in the tree).
- Foam materials: `eva_foam` (0.050g/cm³), `pe_foam` (0.045) and `pu_foam` (0.030), for case inserts, trays and padding.
- A part's `grain` set by its call, `Cleat(grain="y")`, as `colour=` is: no subclass for a cleat turned the other way.
- A frame made inline to place a child, `Lid().on(Datum.frame(at=...))`, is the assembly's own, named `<child>_frame`, instead of `unassigned-feature`.

### Changed

- The `building-a-cnc-machine` skill is now the CNC kit's help page `aicad help machine_tools` (the same checks, steps and recipes); a build of a router or a plotter no longer lists it as a skill.

- A pull request's tests are picked by a safe rule (`tools/affected_tests.py`): a changed module narrows to the tests that ran the changed functions only where nothing else changed but names it gained or lost. A constant, a call at import, a decorator, a signature, a public docstring, a derived class's methods and any file outside `src/` pick every test that depends on the file; a new directory counts as a change to the directory above it, and imports are followed as far as importing runs them (#145, #146, #147, #148).
- Speed tests count the steps the work takes instead of CPU seconds, which differ over twofold between CI's machines.
- A cold `aicad build` builds the part bodies its cache lacks in parallel, on the processes the check workers use (`AICAD_CHECK_WORKERS`), once they are estimated at 30s or more: the engine example's cold build on four cores went from 28m47s to 22m57s, its three grown parts no longer built one after another. Each body's last time is kept in `.aicad/part-times.json` for the next plan. Results are a serial build's.
- `thermal.network`'s band takes one sparse factorisation of the network per point it reads, shared by the temperatures and both slopes, where it took three dense ones: a 464-part network's band went from 74-90s to 5-11s, the same temperatures to 3e-13 K.

### Fixed

- aicad declares every package it imports: `scipy` and `shapely`, and `anyio` and `pydantic` in the `mcp` extra, came only through other dependencies (#150). CI builds the wheel from the sdist, so both are tested.
- The architecture audit counts import cycles between all 25 subpackages, not the 17 it named: 153, not 45 (#151). CI lints `tools/` and `tests/` too (#153).
- CI fails when a signal kills a test process (out of memory, a crash) instead of passing (#144); a shard whose every test is deselected passes; a fork with no `test-map` branch runs every test, and a pull request is compared with its own base branch (#149).
- `fit()` accepts a `Shaft` and bores to its nominal diameter `d`, as `hole.bore()` does, instead of raising `CatalogError` (#265).
- `arca`: a bevel bound parallel to the base face now reports `a bevel is parallel to the base face: no dovetail` instead of raising `ZeroDivisionError` while measuring the section (#234).
- A grown body (`Grow`) comes out the same on every machine: its evened outline's booleans left pairs of vertices 1e-5mm apart whose edge only float noise pointed, so another machine's BLAS moved the drawn outline by a micron and the engine's main bearing cap read a web buckling margin 8e-5 apart on GitHub's runners (#64). A cluster of such vertices whose bends tie within 2e-3rad is now merged to their bend-weighted middle, so a mirror-symmetric outline stays symmetric to the last bit. The plane solve no longer follows the last bit either: each ring starts at a canonical vertex, tied corners are told apart within a tolerance, collinear vertices 1e-7mm off line are dropped before meshing, and polygons, holes, pockets and triangles go in a fixed order; a contact mode that leaves the body free to turn is solved with a 1e-12 stiffness floor instead of an arbitrary rotation. The 20mm main caps read 3.13 (was 3.12 here and 3.13 on the runners), the 26mm caps 3.49, the same on every machine.
- `tip_ok` and `stiffness_ok` name the same worst pose on every machine: poses within 1e-5 of the largest motion are tied and the first is named. Two poses a few parts per million apart could round apart on one platform and together on another, and the report then named a mirror pose.
- `wood.checks(self)` on an assembly with no glued wood joint (a hinged box) declares no checks instead of failing.
- `[project] kits = ["wood"]`, a built-in kit named there, is passed over instead of `ModuleNotFoundError`; an unknown name says the list is for the project's own kits.
- `aicad skill woodwork-casework` (an old design guide's name) names the skills that took its rules over.
- A wrong argument to aicad (`Holes(..., on=...)`, `hole.tapped(M4, depth=...)`, `no_interference(self)`) is a coded diagnostic at your line, `bad-call-args` (a check's `bad-check-args`), naming what the call takes, not a raw `TypeError`.
- A part whose edges carry more ordinate values than any scale spaces apart (a lattice of 76 cut-outs) is drawn on its sheet with the values that fit, the rest listed `not placed` and its features in `GAPS.md`, instead of the drawing being refused ("the views do not fit A3 even at 1:50").
- `min_wall` and the `thin-wall` lint read a thin plate with a hole through its middle: the wall was measured only at the centre of the faces' overlap, which the hole left empty, so a 0.5mm plate with a bore passed `min_wall(1*mm)`.
- `min_wall` and the `thin-wall` lint read every wall, not only the ones between two parallel flat faces: a pin, a tube's wall, a hole's sliver to the edge, a wedge tapering to a knife edge and a plate whose holes hide the flat pair's sample points all passed `min_wall(1*mm)` at 0.1 to 0.5mm. Each face that could face away from another within reach casts rays inward along its normal, refined at the thinnest; two faces make a wall where their outward normals lie within 30deg of opposite, so a chamfer, a thread's flank or a square corner is not one. The plotter's carriage drew a real one: its servo tab's M2 pilots stand 1.1mm from the servo pocket, now held to the screw's own 1mm pilot wall. The gripper's tab screws' pilots stand 1.05mm from its window, held the same way; a flexure's leaves keep `thin-wall` allowed when the mechanism is posed bent, now that their curved sides are read.
- A sketch placed twice (`Sketch.rect(...).at(x, y).on(face)`) is `bad-feature-args`: the second placement used to replace the first without a word, dropping the offset. Give it with the frame: `.on(face, offset=(x, y))`.
- `build-order.md`: the step that fits a part held by placed bolts (`Screw(...)` parts) names their BOM row (`screws 2 x B01`), not `2 x ?`; a placed bolt's own step says it is put through the parts whose clearance holes it passes, not slid along one of them.
- `bom.md` no longer has an empty fastener row (`F01 | washers: 0, none in the model | 0`): it says what the model has none of in a line under the table (`None in the model: washers.`), and the assembly drawing's BOM leaves it out. Place `Washer(...)` and `Nut(...)` parts, as you place `Screw(...)` ones, to list them.
- A shouldered bearing bore's fit (`hole.bore(B608, shoulder=True)` with `fit(..., "H7")`) is called on its seat, `⌀20 THRU, ⌴ ⌀22 H7 (+0.021/0) ↧7`, not on the through lip.
- A bought part's material column is blank where its material is a pseudo-material (`stepper_motor`, `servo`), not the pseudo-material's name.
- `fluid.ORing` has a bought-part source (ISO 3601-1 and SAE AS568's sizes; an X-ring the Quad-Ring table), so a sealed fab pack has no O-ring gap (#44).
- A dome or cone cavity cut by `Revolve` is dimensioned on its drawing: its mouth's diameter and its deepest point (#45).
- A hole id with no room beside its hole goes further out on a short leader instead of being left off the drawing (#46).
- A part whose build fails no longer raises while the part tree is read (a `Revolve` sketch across its axis is `invalid-sketch` again).

- On PyPI, the README's example thumbnails link to GitHub instead of 404ing, and its script output is shown once.

### Removed

- The design guides, deprecated since the skills replaced them: `aicad guide`, the MCP resources `aicad://guides` and `aicad://guides/<name>`, the build reply's `"guides"` key and the `bad-guide` warning. The two guides' text is kept as a source the skills cite, in `docs/sources/design-guides/`.

## [0.1.0] - 2026-12-19

The first public release, on PyPI and as a Claude Code plugin. This entry summarises what aicad can do.

### The modelling language

- Parts and assemblies as Python classes, with typed, unit-aware params, a `build()` that records features by assignment, and a stable dotted path for every feature, face and port (`bracket.base.top`).
- Features: `Box`, `Cylinder`, `Extrude` (with taper and `until=`), `Revolve`, `Loft` (ruled and smooth, on shared spline parameters), `Sweep`, `Shell`, `Fillet` (variable-radius, G2 and `heal=True`), `Chamfer`, `Draft`, `Split`, `Wrap` and `Skin.network` Gordon surfaces; sketches by path, with keyed edges; datums, patterns and face frames.
- Placement by `.at()`, `.on()`, `joint()` and `attach()`, `drill()` under a placed part's screws, `relate()` and `rests()` for a pose from contact, and relations as data (rests, turns, slides, press, thread, seal, bonded).
- Each part's own process and material, inherited from its ancestors and the project's `project.toml`, so one assembly mixes printed, machined, sheet, moulded, wooden and welded parts.
- `Grow`: a part's body grown from a brief (its space, kept interfaces, voids, loads and supports) as a least-weight truss, evened to even edge stress.
- Holes named by what they are for (`hole.clearance`, `tapped`, `pilot`, `insert`, `bore`, `panel`, `dowel`, `clinch`), sized for the part's process; modelled ISO, unified and pipe threads.

### Processes and their rules

- Lints for FDM printing (walls, overhangs, bridges, loads across layers, `fdm.split`), CNC machining (stock, tool reach, taps), casting, injection moulding (parting surfaces, slides, lifters, core pins, sink and ribs), sheet metal (flanges, hems, jogs, louvres, flat patterns by DIN 6935, the bend order against the brake, nesting), solid wood (grain, seasonal movement, cupping, joints), welding and filament winding.
- Wood joints (`wood.mortise_tenon`, `wood.dovetail`, dados, rebates), framing and EN 1995-1-1 nails, and the boards to buy laid out.
- Every ISO 286-1 tolerance class made from the standard's rules, `aicad.Tolerance` deviations, fits checked by `mech.fits_ok`, and graded (selective) assembly.

### Hardware and the catalogue

- `aicad.fastener`: any standard screw, bolt, nut or washer, ISO/DIN metric and ASME inch, from its standard's tables with every value sourced; `Screw`, `Nut` and `Washer` parts with real threads.
- The mech kit's bought parts: steppers, couplers, lead and ball screws, rods, rails and linear bearings, belts and pulleys, springs, plain bearings, circlips, lip seals, shims, plugs and clinch nuts.
- `aicad catalog`: one catalogue over aicad's rows, every kit's part classes and the project's own, with remote package indexes of versioned parts (`catalog.toml`, `catalog.lock`).
- Spec cards for standards (VESA, NEMA motors, Gridfinity, ISO 1222 and others): sourced values, helpers and rules.

### Mechanisms and analysis

- Gears (planetary, helical, worm and rack, proved to mesh and turn, ISO 6336 ratings, each gear's contact stress read at its inner point of single pair contact), belts (with a sliding or a pivoting, eccentric tensioner), ball-screw axes, cams and cam drives, slider-cranks, planar linkages driven by a pin or a slide (a hydraulic cylinder, a lead screw) and Burmester four-bar synthesis, catches and folds.
- One motion state: `mech.tie(driven, to=driver, ratio=, phase=)` ties one motion's coordinate to another's (cams at half a crank's turn, a pump on a belt, a slide on a screw), and every reader moves the whole tied family together.
- Motion checked over its range: sweeps of a turn or a slide with every pair's clearance, any list of motions (a motion alone sweeps everything tied to it), belts, cables and springs re-solved at every pose, and a sweep that stops at its first failing step. A passing sweep prints its closest pair, and `aicad measure FILE --clearances MOTION` lists every pair a sweep would check at the build pose, before the sweep runs.
- Checks over families of poses and configurations: `mech.poses_ok` and `mech.grid_ok` (several joints at once), `mech.every_ok` over a `mech.Space` of parameters ("of 103,462 keys, exactly one opens"), and events in order over a motion (`mech.event`, `mech.before_ok`).
- The flex kit: one-piece compliant mechanisms solved as co-rotational beams, with stress, fatigue, buckling and print checks.
- Structure: frames of beams (`holds_ok`), plate superelements, a machine's tool-tip stiffness and first mode, DIN 743 shafts (case 2 per DIN 743-1 §4.3: the fatigue limit capped by yield under a high mean stress, a compressive mean by its H rule), welded space frames, statics of a pose with weight and slings.
- Fluids: O-ring and face glands, sealed passages and walls, leak paths traced, diaphragms and regulators, G, NPT, ISO 7-1 and NH threads.
- Composite pressure vessels: isotensoid domes, wound plies and liner, burst, autofrettage and liner fatigue.
- `aicad sim`: a part's `probes()` read over a sweep of a pose, a load or a size, to a CSV and a chart.

### Machines, cables and electrics

- Cables routed through drag chains and clips at every pose, checked against the makers' rules, cut to length and drawn as a harness.
- Electrics: power on ports, the current through every link, `electrics_ok`, AC circuits, `earthed` and `estop_ok`, limit switches tripped by `mech.trips_ok`.
- Wiring to the pin: `pins=` on ports, cores landed by role, `wiring_ok`, terminal tables and a wiring diagram.
- Controller settings from the model (`controller_ok`): grbl `$` settings and FluidNC axes.

### Outputs

- `aicad render`: views, sections, highlights, see-through parts (`--ghost`), exploded views, stress and deflection fields, and animations of a pose or a param sweep as GIF, WebP, MP4 or WebM, cut by a section and with belts and springs re-solved in each frame.
- `aicad export`: STL, 3MF, STEP (a structured assembly STEP) and sheet flat patterns.
- `aicad drawing`: shop drawings with hidden-line views, sections, dimensions and hole callouts, ISO 2768 and 286 limits, BOM tables and balloons, cosmetic threads, as SVG, PDF, PNG and DXF.
- The fab pack (`aicad export --format fab`): a bill of materials with every screw's length, a file per made part in its shop frame, hole tables, a cut list, drawings, wiring tables, controller settings, mould pieces, a verified build order and a `GAPS.md` of what the model could not fill.

### Builds, checks and tools

- A build never raises for a modelling mistake: it returns diagnostics and check results as text and JSON, each naming the file, line, path and fix, and `self.allow()` with a reason for a warning that is meant.
- Check levels (fast, medium and heavy, `--level`, `--fail-fast`), a project's named build tasks (`aicad run TASK`), and background jobs (`aicad run TASK --async`, `aicad jobs`).
- A build cache, instancing for large models and paged replies, so models of several hundred parts (the 566-part truss footbridge) build and answer within budget.
- The CLI: `build`, `run`, `inspect`, `measure`, `query`, `render`, `export`, `drawing`, `sim`, `analyse`, `compare`, `catalog`, `card`, `test`, `help` (with `--find`), `skill`, `guide`, `cache` and `jobs`.
- The MCP server (`aicad mcp serve --stdio`) with one tool per command, the reference pages and skills as resources, and design prompts.
- Ten design skills (`designing-an-object`, `designing-for-fdm`, `machining-parts`, `making-joints`, `building-mechanisms`, `building-a-cnc-machine` and others), each with Check items a build lists, and a Claude Code plugin that brings them and the server together.
- An open core: kits declare processes, `project.toml` sections, materials, part traits, catalogue rows, relation kinds and their own help through one `Kit` contract, with no edit to aicad ([Writing a kit](docs/guide/kits.md)).

### Examples

- Projects from a printed bracket, a knob, an enclosure and a bookshelf to a pen plotter, a desktop CNC router with its electrics and enclosure, a solid-wood table, a folding chair, a sheet-metal PC case, a freeform mouse, a car tire, a moulded junction box, a garden hose regulator, a flexure gripper, a composite pressure vessel, a truss footbridge, a crew capsule, a pick-resistant lock and a 1.6 litre inline-4 engine ([The examples](docs/guide/examples.md)).

### Removed

- `mech.CamDrive(by=, ratio=, timing=)`, and the timed sweep behind it: a cam timed to a crank is a tie, `mech.tie(cams, to=cycle, ratio=0.5, phase=timing)`. A model that passed `by=` to a cam drive must move to the tie.

[Unreleased]: https://github.com/imdanibytes/aicad/compare/v0.1.1...master
[0.1.1]: https://github.com/imdanibytes/aicad/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/imdanibytes/aicad/commits/v0.1.0
