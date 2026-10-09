# G2a: Helices: threads, worms, helical gears and racks

**Status:** done (2026-10-10, branch `g2`; see "Outcome" at the end). Approved 2026-10-09. The user chose G2 ("alright merged in my changes", after the G2 recommendation) and delegated every technical decision. The decisions below rest on:
- `docs/superpowers/practice/g2-probe/project/REPORT.md` ("the probe"): an agent building a worm-driven slide with today's aicad;
- the research notes in `docs/superpowers/research/research_notes/Gears II and threads in CAD/`:
  - `helical_and_threads.md` ("threads research"), with measured experiments;
  - `worm_helical_rack.md` ("worm research");
  - `bevel_and_pulleys.md`;
- G1's design, `docs/superpowers/specs/2026-10-07-aicad-g1-gears-design.md`.

**Roadmap:** G2 is split. This is **G2a**: the core helical sweep and what it unlocks. It also takes M6a's carry-over, "modelled threads after G2". **G2b**, later, has bevel gears and GT2/timing pulleys with belts; its research is done (`bevel_and_pulleys.md`).

## Why

The probe built a printed worm-drive slide (65 checks passing), but it took about 125 tool calls and a 94s cold build. Every helical or linear gear part was hand-derived:
- **The worm.** It computed the lead, diameters, centre distance (29.5mm), lead angle (6.1°) and the wheel's twist (2.18°) by hand. It built the worm as one twisted `Loft` per turn, a spline approximation.
- **The rack.** It drew the tooth outline with `Sketch.path` and phased it by hand.
- **The M10 thumb screw and nut.**
  - It invented a 60° profile and a clearance.
  - It fixed an `invalid-sketch` from a section spanning more than 360°.
  - It computed the screw's phase so the helix met the nut's void.
  - A 15mm thread loft took 45s.
- **The kinematics.** The signs and ratios of worm, wheel and rack were all by hand.
- **Proving it works.** `mech.meshes` and `mech.turns` take only spur and planetary pairs, so it measured gaps at five slide values from the CLI.

The research gives the pieces:
- **A helix in OCCT** is a 2D line on a cylindrical surface. The sweep is `BRepOffsetAPI_MakePipeShell` (fast: 0.009s for 20 turns).
- **Booleans of a helical sweep that crosses the stock's planar end faces are silently wrong**, varying with the seam phase (OCCT-043, upstream #1543). Keeping the swept tool strictly inside the stock's axial range was correct at all 24 phases tested.
- **One printed bolt and nut pose proves nothing:** the overlap swings from 0 to 106mm³ with phase. At 0.2mm per side, a zero-overlap window of about ±30° appears.
- **Worm formulas are closed-form:** d1 = z1·mx/tanγ, d2 = z2·mx, a = (d1 + d2)/2. No library builds a reliable throated wheel; BOSL2's maintainer calls its worm gears "a bit broken". The practical wheel is a helical gear with the worm's lead angle, which gives point contact.
- **Helical gears need their module named,** because the libraries disagree on which they mean.
- **A rack's travel per pinion turn is π·m·z.**

## Principles

- **G1's layers, extended.** Values (specs) carry the formulas, pairs (`Mesh`) own placement, phase and checks, and parts are ordinary aicad parts. Nothing new is computed by hand.
- **One helical primitive in the core, exact.** Threads and worms are a profile swept along a true helix. Helical gears are a profile twisted along a straight axis. There is no lofted or faceted approximation.
- **Robust by construction (OCCT-043).** A helical tool never crosses its stock's end faces, and every helical boolean's volume is checked.
- **A mating pair is proved over its motion,** not at one pose.

## 1. Core: two helical features

### 1.1 `Extrude(..., twist=)`

```python
Extrude(sketch, depth, twist=12*deg)
```

The section turns uniformly by `twist` over `depth` about the sketch's n axis through its origin.
- **Geometry.** The surfaces are exact helicoids: a constant lead of depth·360°/twist. They are made by `MakePipeShell` with a straight spine and an auxiliary helical spine. It is not a loft.
- **Faces.** Its faces keep `Extrude`'s roles: `start`, `end`, `side`, and `side[key]` per sketch edge.
- **Defaults and refusals.** `twist=0` is today's extrude. A twist above 360° over the depth is refused (`bad-feature-args`) as not what a gear means.
- **Uses.** This is the helical gear's tooth, and a herringbone is two opposite twists.

### 1.2 `HelicalSweep(profile, pitch, length, hand="right")`

```python
HelicalSweep(profile, pitch=1.5*mm, length=15*mm, hand="right")   # profile: a Sketch in the axial (r, z) half-plane
```

- **What it sweeps.** A closed profile drawn in a half-plane through the axis, with u radial and v axial, at radius > 0. It is swept along a helix of `pitch` (axial advance per turn) for `length` along the axis.
- **Placement.** Placed `.on(face)` like any feature: the axis is the face frame's n through its origin.
- **Add and cut.** It adds by default; `cut=True` cuts.
- **Faces.** `flank` (all helical faces) and `ends`.
- **Robustness (OCCT-043).** The builder clips the sweep strictly inside the target body's axial range at the axis, keeping a 0.01mm margin.
- **The volume guard.** After the boolean, the result's volume must match the analytic tooth volume within 1%, and the solid count must not change. Otherwise the swept tool is rebuilt as per-turn solids, bd_warehouse's method, and retried. If that also fails, the feature fails with `feature-failed`, naming the guard.

This is the primitive for threads and worms. Springs and augers come from it later.

## 2. Threads

### 2.1 `ThreadSpec` (pure)

```python
from aicad import thread
t = thread.metric("M10")                 # ISO 261/262 coarse: pitch 1.5; or thread.metric("M10x1.25")
t = thread.trapezoidal("Tr10x2")         # ISO 2904, 30deg
t.major_d, t.pitch, t.pitch_d, t.minor_d, t.flank_angle, t.profile(external=True, process="fdm", profile=None)
```

- **Basic profiles.**
  - ISO 68-1: H = 0.866P, pitch diameter d2 = d − 0.6495P, internal minor D1 = d − 1.0825P.
  - The ISO 262 coarse pitches: M3 0.5, M4 0.7, M5 0.8, M6 1, M8 1.25, M10 1.5, M12 1.75, M16 2, M20 2.5.
  - Trapezoidal: 30°.
- **Sources.** Every number carries its source, as M6a's catalog does. Values the research marked as search-summary only, such as d3 and the 6g/6H deviations, are not used: printed threads take the basic profile plus clearance.
- **FDM clearance.** A new key, `[fits] thread`, gives the clearance per side (default 0.2mm: the threads research's zero-overlap window, and BOSL2's practice). On an FDM part the external thread is thinned by it and the internal one widened by it. Any other process takes the basic profile and names the tolerance class to put on the drawing (6g/6H).
- **FDM size floor.** A metric thread below M5 is refused on FDM, as "printed threads below M5 do not hold; use hole.insert(...) or a pilot". M5 itself is allowed with a warning that M6 and up print reliably.

### 2.2 Where threads are made

- **External.** A part feature, `Thread(t, length).on(face)`, with an optional `bevel=True` (45° lead-in at both ends). It adds a threaded cylinder of the thread's major diameter standing on the face: a core at the minor diameter plus a `HelicalSweep` of the tooth. Its faces are `side`, `flank`, `start` and `end`.
- **Internal.** `hole.tapped(...)`, M6a's spec, now cuts a modelled thread on an FDM part, where today it is refused:
  - the bore is at the internal minor diameter plus clearance;
  - the thread is a `HelicalSweep(cut=True)`;
  - `Holes(hole.tapped(M10, modelled=True))` makes the choice explicit on any process;
  - `hole.tapped` stays cosmetic on a non-FDM part unless `modelled=True`.
- **Nut stock.** `thread.nut_hex(t)` gives the ISO 4032 hex size for a printed nut's outline (M10: 16mm across flats, 8.4mm thick). The probe used DIN 934's 17mm.

### 2.3 Proving a pair mates: `threads_mate(screw, nut, ...)`

`threads_mate(screw, nut, ...)` is a check declaration in an assembly's `checks()`. It takes a `Thread` feature of one direct child and a tapped `Holes` of another. It checks:
1. **Coaxial within 0.05mm and the same thread.** This is the analytic part.
2. **Engagement at least 0.8 × d.** This is aicad's judgement for printed nuts, labelled typical.
3. **A zero-overlap window.** Over one pitch of the screw's rotation, sampled at 36 phases with rigid transforms (G1's `RigidSweep` machinery), the overlap must be zero over a window of at least 20°. The failure names the worst overlap and the clearance to add.

The screw's assembled phase need not be computed: the check searches it.

## 3. Gears

### 3.1 Helical and herringbone spur gears

- **`GearSpec(…, helix_angle=0*deg, hand="right", herringbone=False)`.** For a helical gear, `module` is the **normal module**, as BOSL2, FreeCAD and hobbing practice use. Pitch diameter is z·mn/cos β, and the spec exposes `transverse_module` and `transverse_pressure_angle` (atan(tan α / cos β)).
- **Profiles.** `gear_sketch` draws the transverse profile.
- **Parts.** `SpurGear(spec, width)` extrudes it with `twist = width·tan β / r_pitch` (radians), or two halves of opposite twist for a herringbone.
- **`Mesh(a, b)` for helical pairs.** The two need equal normal modules and equal helix angles of opposite hand (external). The centre distance uses the transverse quantities. A mismatch is refused with the fix ("b needs hand='left'").
- **FDM guidance.** A helix angle above 30° on an FDM gear warns: the overhang under the teeth. Herringbone gears up to 45° are allowed, since each half prints from the middle out.

### 3.2 Worm and worm wheel

```python
pair = mech.WormPair(module=1.5*mm, starts=1, wheel_teeth=30, worm_d=14*mm)   # or lead_angle= instead of worm_d
pair.ratio, pair.lead_angle, pair.lead, pair.centre_distance, pair.self_locking   # 30, 6.12deg, 4.712mm, 29.5mm, "likely"
pair.worm, pair.wheel                    # WormSpec, and a helical GearSpec (helix angle = lead angle, same hand, transverse module = mx)
pair.pose_wheel(worm_angle)              # the wheel's Pose for a worm turn (axes crossed at 90deg)
```

- **Formulas.** `module` is the worm's **axial module** (KHK's convention).
  - d1 = z1·mx/tanγ, d2 = z2·mx, a = (d1 + d2)/2.
  - The wheel's helix angle equals the lead angle, with the same hand.
- **Self-locking:**
  - `"likely"` below 4° (KHK);
  - `"possible"` from 4° to 11° (Boston Gear: back-driving is expected above 11°);
  - `"no"` above 11°.
  - The help says it is never guaranteed.
- **The wheel is non-throated.** It is a helical gear, so it has point contact (the research's practical choice). The help says so, and that a throated wheel is later.
- **Parts:**
  - `mech.Worm(pair, length, bore=None)` is a core plus a `HelicalSweep` of the worm's axial tooth: the axial section of an involute helicoid (a ZI worm, the worm as a helical gear of z1 teeth and helix angle 90° − γ), at the axial pressure angle at the pitch radius, addendum 1·mx, dedendum 1.25·mx, thinned by backlash. A ZI worm is the exact conjugate of the involute helical wheel; a straight-sided (ZA) trapezoid measured short of the flank gap by 3.5µm at 6° and 60µm at 25° (G2a Task 7).
  - `mech.WormWheel(pair, width, bore=None)` is a twisted `SpurGear` of `pair.wheel`.
- **FDM:** module ≥ 1.0 (G1's rule). A lead angle under 3° warns that the worm's thread overhangs a lot when printed with its axis vertical.

### 3.3 Rack

```python
mech.Rack(spec, length, height)          # spec: a GearSpec (its teeth are ignored; module, angle, backlash used)
m = mech.Mesh(pinion_spec, rack_spec_or_part)   # a rack as b gives a rack pair
m.travel_per_turn                        # pi·m·z
m.pose_b(angle_a=…)                      # the rack's translation for the pinion's turn, phased so the teeth interlock
```

- **The profile.** Addendum 1·m and dedendum 1.25·m on the pitch line, pitch π·m, flanks at α, each tooth thinned by the backlash. Its pitch line is the rack part's `pitch` port. A helical rack is a straight shear of the profile, for a helical pinion.
- **The pair.** The pinion's centre sits m·z/2 above the pitch line (plus shift·m). `pose_b` is exact.
- **Long racks.** A rack longer than the bed (`[fdm] build_volume`) warns `rack-longer-than-bed`, and `Rack(..., segments=n)` splits it into n printable pieces with matched tooth phase. The probe's 214mm rack fitted its bed; the warning is for the general case.

### 3.4 Proving pairs over their motion

- **Pair-level sweeps.** `mech.meshes(a, b, mesh)` and `mech.turns(...)` (G1) generalise from the planetary to any `Mesh` (spur, helical, rack) and to a `WormPair`. `mech.turns(a, b, mesh, over=…, steps=n)` checks no interference at n samples of the driving member's motion, by rigid transforms of the built solids. It needs no rebuild and no parameter sweep. The default `over` is one mesh period: one tooth for gears, one pitch for a rack, one lead for a worm.
- **Chained trains.** `mech.Train([...])` chains pairs that share a shaft:

  ```python
  train = mech.Train([(pair, self.worm, self.wheel), (rack_mesh, self.pinion, self.rack)],
                     same_shaft=[(self.wheel, self.pinion)])
  train.poses(input_angle)   # every member's Pose
  train.ratio                # 113mm of rack per wheel turn, …
  yield mech.turns(self, train, over=…)
  ```

  This replaces the probe's hand-derived signs.
- **Strokes and carried parts** *(Task 10 fix round 1)*. Every sweep starts where the members are placed. A given `over` is sampled at both ends, steps + 1 samples, so a stroke's far end (where a rack runs out) is checked; the default one period keeps `steps` samples, its end being its start (a planetary keeps G1's sampling). A slide is proved by `turns(self, train)` over one period and `turns(self, train, over=train.input_for(self.rack, stroke), steps=n, also=[...])` from the stroke's start. `Train(..., carried=[(part, member)])` moves parts fixed to a member (a carriage jointed to the rack's `back`) with it (`Spin.carrier`); an `also=` pair with neither part moving is refused (`bad-check-args`, naming `carried=`).

## 4. Discovery

- **Help.**
  - `aicad help gears` gains helical, herringbone, worm, rack and train sections, with built snippets.
  - `aicad help threads` is new: specs, the clearance, the size floor, `Thread`, `hole.tapped(modelled=)` and `threads_mate`.
- **Skills.** designing-for-fdm and fitting-parts replace "aicad has no threads" and the hand thread advice.
- **Example.** `examples/slide` is the probe's slide built with the vocabulary: a worm pair, a rack, a train, a thumb screw and a nut with `threads_mate` (built: the nut is a carriage carried by the rack, its stroke proved, Task 10 fix round 1).
- **Hint.** A `gears-available`-style hint, `threads-available`, fires on a `Loft` or `Sketch.path` in a file that names a thread designation ("M10", "Tr10").

## 5. Error codes

- **`bad-gear` (existing).** New messages for helical mismatches, worm and rack misuse.
- **`bad-thread` (new).** An unknown designation, a size below the FDM floor, or a profile that doesn't fit its stock.
- **`gear-interference` (existing).** Now also raised by the generalised `turns`.
- **`threads-interfere` (new).** A `threads_mate` with no zero-overlap window.
- **`feature-failed` (existing).** Now also a `HelicalSweep` volume guard that fails after the per-turn retry.

## 6. Out of scope

- **G2b:** bevel gears and GT2/timing pulleys with belts.
- A throated (enveloping) worm wheel.
- Cosmetic thread callouts on drawings.
- UNF, BSP and NPT tapers.
- Springs and augers as kit parts (the primitive allows them).
- Load ratings and efficiency.
- A generic parameter-sweep check (`Train` covers gear motion).

## 7. Success criteria

1. **Unit tests** pin the formulas:
   - ISO 68-1 M10: d2 9.026, D1 8.376;
   - the worm pair at m 1.5, z1 1, z2 30, d1 14: γ 6.12°, a 29.5;
   - a helical pair's centre distance and transverse angle (20°/20° → 21.17°);
   - the rack's travel π·m·z;
   - `[fits] thread` clearance applied once on FDM.
2. **Geometry:**
   - `Extrude(twist=)` and `HelicalSweep` are exact: the flank sits within 0.005mm of the analytic helicoid at sampled points;
   - an M10x30 thread built through a cylinder is correct at 24 seam phases (OCCT-043's case), with the guard firing on a forced failure;
   - a 20-turn thread builds in under 2s.
3. **Mating:**
   - the M10 screw and nut mate with a window of at least 20° at 0.2mm clearance, and fail at 0;
   - the worm pair and the rack pair pass `meshes` and `turns` over their period;
   - a wrong-hand helical pair is refused.
4. **The after-probe.** A fresh agent on the same slide brief:
   - writes no gear, rack or thread maths by hand;
   - proves mesh and travel with checks rather than CLI measuring;
   - uses noticeably fewer than 125 tool calls;
   - has a cold build under the probe's 94s.

## Decisions

- **Split G2.** Bevels and pulleys share no geometry with the helix and can ship separately. The probe's stuck points were all helical or linear.
- **A twisted extrude for gears, a helical sweep for threads and worms.** A gear tooth's section is transverse, and a thread's is axial. FreeCAD builds both ways too, and both are exact helicoids.
- **A non-throated wheel.** No surveyed library makes a reliable throated wheel. Point contact is what printed worm drives use. The help is honest about it.
- **Normal module for helical gears, axial module for worms.** These are the conventions of hobbing and KHK respectively. The names are explicit on the spec, because the research found the libraries disagree.
- **Mating by searching phase, not by a computed pose.** The research measured overlap swinging 0–106mm³ with phase, so a single pose proves nothing.
- **Basic profile plus clearance for printed threads.** Tolerance classes are for machined parts. The clearance default comes from the research's measured window.

## Outcome

Built in 10 planned tasks and two final fix rounds, from `415d8ed`. Changes made during review, recorded in the plan's tasks and in `.superpowers/sdd/progress.md`:

**Core helical geometry**
- **A herringbone is one `Extrude(twist=, herringbone=True)`.** It sweeps one half, mirrors it and sews the two, with no boolean: about 0.1s, against 15s for fusing two halves.
- **`HelicalSweep` builds per-turn solids by default and checks every boolean with a fresh exact `Common`.** On the whole sweep, a guard that reused the boolean's own intersection accepted wrong results on a bolt threaded into its head (OCCT-043, inner faces).
- **The sweep tool passes through the profile's centre** (OCCT-044).

**Gears**
- **The worm is a ZI worm (an involute helicoid).** A straight-sided trapezoid doesn't mesh with an involute helical wheel above about 12° of lead.
- **A rack's hand is opposite its pinion's,** and its `pitch` port's u is the travel direction.

**Threads**
- **`threads_mate` requires radial engagement of a quarter of the basic depth.** Half would fail M6 and M8 at 0.2mm clearance.
- **It reads engagement along the axis** and measures every face of the screw that lies inside the nut.

**Trains and motion checks**
- **`Train`** gained:
  - `input_at` for absolute positions;
  - a bound on how far apart a pair may be before it fails as not engaged (`gear-mesh-gap`);
  - a default sweep over the longest link period;
  - inclusive endpoints for an explicit `over=`;
  - `carried=` parts.
- **Members given in the wrong order are refused.**

**From the after-probe, fixed in the final round**
- a spec hole with no depth stops at the deepest exit of its section, with re-entries merged (it cut through a housing before);
- the `threads_mate` pass message gives the turn to build the screw at;
- a touch the containment classifier reports during a sweep is re-checked (OCCT-045, not reproduced);
- `Rack(back_holes=)`;
- `WormPair` envelope properties;
- per-port frames documented in the help;
- sweeps skip pairs whose bounding boxes never come near each other.

**Criteria:**
1. **Formulas.** `tests/threads`, `tests/mech/test_helical.py`, `test_worm.py` and `test_rack.py` pin:
   - M10: d2 9.026, D1 8.376;
   - the worm: γ 6.12°, a 29.5;
   - 20°/20° helical: 21.17°;
   - rack travel per turn: π·m·z;
   - clearance applied once.
2. **Geometry.** `tests/helix` covers:
   - twist and sweep flanks within 2.5e-6mm of the analytic surfaces;
   - M10x30 correct at every seam phase, including a bolt threaded into its head and a counterbored nut;
   - 20 turns in about 1.3s.
3. **Mating.**
   - M10: a 100° window at 0.2mm clearance, 50° at 0.1mm, none at 0.
   - The worm and rack pairs pass `meshes` and `turns`.
   - A wrong hand is refused.
   - The example slide passes its ±40mm stroke with a carried carriage.
4. **After-probe** (`docs/superpowers/practice/g2-probe-after/project/REPORT.md`): the same slide brief built clean.

   | | after | first probe |
   |---|---|---|
   | checks passing | 72 | 65 |
   | tool calls | about 85 | about 125 |
   | cold build | 44s | 94s |

   - No gear, rack, thread or motion maths by hand.
   - Mesh and the full 154mm stroke proved by checks: `meshes`, `turns` over the stroke with carried parts, and `threads_mate`.
   - The new stuck points are mostly design knowledge: motor shaft length, joinery, guides.

**Edits to existing tests:**
- `test_reference.py`: the Extrude signature and the FEATURES pins;
- four hole tests for modelled `hole.tapped`;
- `test_profile.py`: the `[fits]` key list;
- `test_meta.py` PURE;
- the README banned-word test, now matching whole words;
- `tests/mech/test_discovery.py`: the stale worm-time pin.

**Carry-overs:**
- **G2b:** bevel gears, GT2 pulleys and belts.
- **From the after-probe:**
  - NEMA card fields for body length, shaft length and flat;
  - a motor-on-worm envelope check;
  - `Rack.for_stroke`;
  - the NEMA card's round pilot against the FDM teardrop;
  - a driver-access check;
  - `hole.nut_trap`;
  - slider and guide kits;
  - a bore that follows a train's shaft;
  - the axial stack of a shaft with a `Stack`.
- **Recorded:**
  - `[fits] thread` is a fixed 0.2mm, so small threads keep less depth (M6 26%, M8 41%); consider a clearance that scales with pitch;
  - OCCT-045 is not reproduced;
  - parallel fuse (5.4s → 1.25s), as a cross-cutting change;
  - the milestone's tests take about 8 minutes serially;
  - `examples/slide` takes 41s cold;
  - the engaged bound is a heuristic.
  - The final exit rule (deepest exit) makes the after-probe's NEMA pilot stop 13.8mm deep, because a pillar stands in the bore's path. That pillar's own pilot then breaks out. This is a real conflict in that model, which the old rule hid; the build note names it.
- **Later scope:**
  - a throated worm wheel;
  - UNF, BSP and NPT;
  - springs and augers as kit parts;
  - load ratings.

