# Relations as data: what two parts are to each other, recorded once and read by every check (W1)

**Date:** 2026-12-03. **Status:** in progress; outcome written (W1 of the issue plan, https://claude.ai/artifact/HEdj8ief9a1DHPfa8VScgZ;
Daniel, 2026-12-03: "issues first, then roadmap"; "don't need to ask me unless it's destructive").
**OCCT IDs:** 810-819.
**Issues:** #38, #40, #44, #53.2, #60.5 (with W3), #64.1, #64.2, #64.5, #67.3-4 (via joined pairs), #75, #76, #81;
reserves the fields #86 needs (W7).

## 1. The problem

aicad records *where* a part sits (`.at()`, `joint()`, `attach()`) but not *what it is to its neighbours*. Every
check that needs to know guesses again from geometry, or demands a tree shape that makes the guess easy:

- `parts-overlap` (`kernel/overlaps.py`) reads a bolt in its tapped hole as a clash, because the shank is drawn at its
  major diameter in the tap drill (#38). The engine carries 14 part-wide allows for bolts, plugs and studs, and one of
  them hid a real 40mm³ clash with the water pump (#60.5).
- `screw_fits` knows a catalogue `Bolt` through a clearance hole, nothing else: a spark plug, a screw plug, a sensor
  or a stud threaded into a casting is checked by hand (`examples/engine/model/sparks.py`, #64.1-2), and one through
  hole against one of a pattern of four tapped holes is refused before pairing (#64.5,
  `hole/kernel/hole_checks.py:730`).
- `mech.fits_ok` pairs every convex round with every concave one it touches, so a journal in its `BearingShell`
  becomes a fit to judge and fails, though `mech.PlainBearing` checks that clearance already (#40).
- The build order learns joins from geometry (`connections.Graph`): a pair that starts overlapped is never a block
  (#75), and a short split collet reads as a rod sliding on its stem, so its radial way out is never tried (#76.1).
- `mech.Linkage` and `mech.CamDrive` insist every link and follower is a direct child of one assembly, so a piston
  and its rod can't be one sub-assembly and the valves can't live in the head (#44, #76.2); a drive with nested
  followers can't be a motion port, so the valvetrain can't be animated (#53.2).
- A part that rests on others (the lock's beams on their followers' pads, the followers on the key's lands) is placed
  by hand-solved poses, and a mistake shows only as an overlap or a gap nobody checks (#81).

Scattered markers already stand in for relations: a class's `seats_inside` (the collet nut), a wood kit part's
`_kit_interferes` (a drawbore peg), the `memo("pairs")` of `threads_mate` and `no_interference` handed to
`measured_by_checks`. Each reader keeps its own.

## 2. What W1 adds

One record, `Relation`, of what two parts (or their features) are to each other: its **kind**, its two **ends**, an
optional **fit**, and what the kind implies (the directions it leaves free, the overlap it explains, whether the
pair is joined). Relations come from three places:

1. **Declared with the placement:** `joint(..., kind="press")`, `attach(..., kind="rests")`.
2. **Declared on their own:** `relate(a, b, kind, *, fit=None)` in an assembly's `build()`, for parts placed by
   `.at()` or by their sub-assemblies (any depth below the recording assembly).
3. **Found** at build time: a threaded part coaxial in a tapped hole of its own thread; a round in a kit part's
   bearing bore (kits register finders, §4.3).

Then the readers change in one pass (§5): `parts-overlap`, a new `thread-engagement` lint and `screw_fits`'
pairing, `fits_ok`, the build order, the mech kit's linkages and cam drives, and a new `rests()` that solves a pose
from contact.

## 3. The record

```python
@dataclass(frozen=True, eq=False)
class Relation:
    kind: str                 # a registered kind: "rests", "turns", "slides", "press", "thread", "seal", "bonded"
    a: object                 # an end: a Part, a Feature (Holes, Thread), a FeatureInstance (one hole), a face Ref, a Port
    b: object
    fit: object = None        # an ISO 286 class pair ("H7/p6"), a clearance or interference (a length), or a reader's
                              # name ("bearing": a mech.PlainBearing judges it); None: none stated
    along: tuple | None = None   # rests: the direction it settled along, in the recording assembly's axes
    play: object = None       # RESERVED for W7 (#86): a joint's play; relate() refuses it until W7's readers land
    keep: bool = False        # RESERVED for W7 (#86): a working contact that must stay on its face
    found: bool = False       # found by the build (§4.3), not declared
    # _source, _how (as Joint's)
```

`Joint` gains the same `kind`, `fit` (and the reserved `play`, `keep`): a joint with a kind is also a relation
between its two ends' parts (`Joint.relation`); one without is a placement only, read as today. `Part.relations` lists
what `build()` recorded (joints with a kind, then `relate()` calls, in order), as `Part.joints` does.

W7 adds `contact(a.face, b.face, keep=True)` as a `relate(..., kind="rests", keep=True)` spelling and the readers of
`play` and `keep`. Its fields are on the record now so W7 adds readers, not a second relation type.

### 3.1 Kinds

A kind is a `RelationKind` in a registry (`aicad.core.relations.KINDS`), like processes and traits: core registers
seven, and a kit may register its own through the `Kit` contract (`relation_kinds=`, §4.3). Each says:

| Kind | Free (what it leaves the pair) | Overlap it explains | Joined (build order) |
| --- | --- | --- | --- |
| `rests` | lifting off, against `along` | none (they touch) | no: the part lifts off |
| `turns` | turning about the shared axis | none (a running clearance) | no |
| `slides` | sliding along the shared axis | none | no |
| `press` | nothing | the pressed rounds' interference band | yes: pressed on and off |
| `thread` | screwing along its axis | the thread's radial band over its engagement | yes: screwed in |
| `seal` | nothing | its squeeze (read by the seal's gland; W8 makes seals relations) | no |
| `bonded` | nothing | none (glue line) | yes: glued |

"Free" feeds the build order's candidate directions (§5.4) and W2's motion state; "overlap" feeds `parts-overlap`
(§5.1); "joined" feeds the build order's joins and the start-overlap rule (§5.4).

### 3.2 Ends and the any-depth resolver

An end is a part, a feature of one, one instance of a pattern feature (`self.block.taps[2]`), a face ref, or a port.
Its **part** is the part it belongs to. `relate()` accepts ends at any depth below the assembly recording it
(`core.relations.below(assembly, part)`), unlike `joint()`, which places a direct child. This is the first
shared Part-level resolver; `kits/mech/linkage.py`'s `_within`, `kernel/evaluate._below`,
`hole_checks._below`, `states._within` and the two `child()` closures in `ported_parts` move onto it
(`below` and `holder_child(assembly, part)`, the direct child of `assembly` holding `part`).

`relate()` refuses (`bad-relation`): an unknown kind (naming the registered ones); two ends of one part; an end not
below the recording assembly; a `fit` the kind takes none of (`rests`, `seal`, `bonded`); `play=` or `keep=` (until
W7: "not read yet"); the same pair related twice with two kinds.

## 4. Found relations

`kernel/relations.py: relations(built)` returns every relation of the built tree, resolved to placed geometry, once
per build (memoised like the other build-wide readers): the declared ones, then the found ones not already declared
for the same pair. A resolved relation carries what its readers need: for `thread`, the axis, the thread, the engaged
span and the hole instance; for `press`, `turns` and `slides`, the shared rounds (axis, radii, span); for `rests`,
the contact points.

### 4.1 Threads

A **threaded end** is any of:
- an `aicad.fastener` `Screw` part (its thread from `Screw.spec` through `_thread_spec`, modelled or not);
- a part's external `Thread` feature (a plug, a spark plug, a sensor's spigot, each end of a stud);
- a `Nut`'s tapped bore (a nut on a bolt or a stud).

A **thread relation is found** between a threaded end and a tapped `Holes` instance (or a nut's bore) of another part
when they are the same thread (designation, pitch, hand) and coaxial within 0.2mm (`screw_fits`' tolerance), and
their spans overlap along the axis at all (more than 1e-3mm: a thread a fraction of a pitch in is a relation, which
`thread-engagement` then warns of; a screw only touching a nut's face is none). A nut is entered from the side the
threaded end comes from (a hex nut either way up; a cap nut only at its open end). The engaged span is that overlap,
clipped to the tapped length (`thread_length`, else the hole's depth, else the material a through hole runs through,
from a counterbore's floor and across a cross hole). A same-axis pair of *different* threads is not a relation: its
overlap stays a `parts-overlap` warning, whose message then names the mismatch.

This replaces `kernel/envelope.py:_thread_pair` (modelled `Thread` against tapped `Holes` only) as the one place a
thread pair is found; the build order's thread guides read the relations.

### 4.2 Declared by checks

`threads_mate(screw, nut)` declares a thread relation for its pair (it is one), and `screw_fits` the thread relations
of its screws into tapped holes and nut traps when a placed screw part is found on each pair's axis. So
`measured_by_checks`' pair list loses `threads_mate` (the overlap reader reads its relation instead); it keeps
`no_interference` (an author's whole-pair statement, with its own `allow=` volume).

### 4.3 Kit finders and kinds

The `Kit` contract gains `relation_kinds` (more `RelationKind`s) and `relation_finders` (callables
`finder(built) -> [Relation]`, run by `relations(built)` after the core's). The mech kit registers one: a round
coaxial in a `BearingShell`'s bore within 0.1mm is a `turns` relation with `fit="bearing"` (#40). The cnc kit's
`seats_inside` and the wood kit's `_kit_interferes` become declared relations (`press`) recorded where those parts
are made, and both markers go.

## 5. The readers

### 5.1 `parts-overlap`: a related pair less what its kind explains

For a pair with a relation whose kind explains an overlap, the lint reads the common volume less the kind's **zone**:
- `thread`: a solid cylinder on the thread's axis, of radius the major diameter's half plus 0.05mm, over the engaged
  span plus one pitch each way (the shank in its tap drill; a plain shank past the thread is still in the bore);
- `press`: an annulus about each shared round, the round's radius ± (half the fit's interference on the diameter,
  else half of 0.1mm, plus 0.05mm), over the round's span;
- a kind with no zone (`seal`; a kit's: a drawbored peg, a wedge, a collet) explains the whole overlap of its own
  two parts only: related through an assembly, it explains none of the parts below.

What is left over `MIN_VOLUME` is still a `parts-overlap`, its message naming the relation ("past what M10 in its
tapped hole explains"). A pair with a relation of a kind that explains nothing (`rests`, `turns`, ...) is read as
today. The flags stay the two parts, so W3's `allow(..., on=, with_=)` matches it unchanged; W3 lands first.

`_overlap` returns the bounding features as well as their names, so the message can say which feature of the part
ran past the zone (a bolt head into the belt, #60.5).

### 5.2 Threads: `thread-engagement`, and `screw_fits` pairing

A new lint, `thread-engagement` (every process, warning), over every `thread` relation, declared or found:
- the engaged length is at least the minimum: 1·d into a tapped hole (aicad's judgement as `screw_fits` uses; a
  declared `engagement=` on `threads_mate` overrides), a nut's whole thread for a nut;
- the threaded end does not run past a blind tapped hole's thread into its drill point (bottoming out);
- for a nut, the screw's end stands at least one pitch past the nut's far face.
Each finding names both parts, the engaged length and the minimum, and flags the two parts.

This checks every bolt, plug, spark plug, sensor and stud end in a tapped hole the same way, with no declaration
(#64.1-2). Strip strength stays with `screw_fits(load=)` and `thread.clamp_force`.

`screw_fits` pairs before it counts (#64.5): each through hole pairs with its coaxial into hole; into holes with no
through hole are left; a through hole with none is still a failure, naming it.

### 5.3 `mech.fits_ok`

`fits_ok` leaves a pair of rounds that a relation with `fit="bearing"` covers to that bearing (#40), and a relation's
stated `fit` (a class pair) judges the rounds it names in place of the parts' `Part.fit` marks, when they disagree
naming both.

### 5.4 The build order

- **Joins:** a pair with a joined relation (`press`, `thread`, `bonded`) is linked (`connections.Link`) as such, its
  step verb from the kind ("pressed into", "screwed into", "glued to"), replacing the radius-only `touch` reading for
  related pairs.
- **A sweep that starts overlapped (#75):** a pair overlapping at the start of a mover's sweep blocks unless a
  relation explains that overlap (its zone, §5.1) or an allow covers it. `states._Travel`'s start-overlap baseline is
  kept only for such pairs.
- **Free directions (#76.1):** a mover's candidate directions start from its relations' free directions: a part that
  `rests` on another lifts off against `along` first. A split collet is related to its stem by `rests` along the
  radius, so its radial way out is tried whatever its length; the 5mm limit in the press fuzz test goes.

### 5.5 Linkages and cam drives at any depth (#44, #76.2, #53.2)

`mech.Linkage` and `mech.CamDrive` take links, followers and shafts at any depth below the assembly constructing them
(the recording assembly, `_recording`), which is their frame (`Linkage.frame`, `CamDrive.frame`: that assembly, not
the ground's or the shaft's owner). A nested link is placed by its own sub-assembly; the linkage checks at build that
its placed pose equals `solve(at)` within 1e-6mm and 1e-6deg (`linkage-pose`, naming the link, the offset, and the
`pose()` to place it with). `place()` refuses a nested link. `ported_parts` maps each moving part to the direct
child holding it (`holder_child`), so a drive with nested followers exports as a motion port and animates. The A1
encapsulation check accepts a nested part moved by the linkage or drive the assembly itself holds.

### 5.6 `rests()`: a pose from contact (#81)

```python
rests(part, on=[faces...], along="-z", *, tilt=None, travel=50*mm)
```

In `build()`: `part` (a direct child placed with `.at()` at a start above its supports) moves along `along` (an axis
name or direction, in the assembly's axes) until it touches the faces `on` (face refs of parts at any depth). With
`tilt=` (an axis through the part's origin, in its own axes), it is a rocker on two groups of supports
(`on=[[left faces], [right faces]]`): it moves and turns until it touches both. It records a `rests` relation per
support with the contact points, and its placement becomes the settled one.

The solve runs in the kernel when the assembly is assembled, after the parts it rests on are placed (rests on rests
in dependency order; a cycle is `bad-relation`). Each step is a directional distance on the triangle tier
(`kernel/measure/triangles.py`: the least travel along `along` of the part's mesh to the faces' mesh and back), then
refined by the exact distance (`BRepExtrema`) to 1e-4mm. A rocker solves the tilt by the secant method on the two
groups' travels. Nothing touched within `travel` is `rests-no-contact`; contact only at a face's edge (within 0.05mm)
is a warning `rests-on-edge` naming the point.

The record answers "does it really bear where the design says": a check reads `built.relations` contact points (and
the `reads` helpers, `rest_points(part)`).

## 6. Proofs

- **The engine:** the 14 thread allows go (bolts, plugs, studs, nuts); the hand engagement checks in
  `model/sparks.py` and the stud's "past their nuts" check go, read by `thread-engagement`; the coil taps become one
  pattern; the crank journals take their fit class again; each piston and its rod become one sub-assembly; the valve
  sets live in the head, their drives exported and animated (`aicad render --animate`); the springs' allow stays
  (#52 is W2's).
- **The lock:** the followers and beams are placed by `rests()` (the beams as rockers on two pads), `beam_poses` and
  the hand contact maths go, and the "on their pads" check reads the contact points.
- **The router:** builds unchanged (no relation needed), cold build within +5s.

## 7. Tests

Unit tests per reader; Hypothesis fuzz (`ci`, `fuzz` profiles): a found thread relation is symmetric in the order the
parts are built and invariant under a rigid move of the whole assembly; the overlap zone never hides an overlap
outside it (a box placed anywhere outside the zone still warns); `rests` lands in contact (distance under 1e-4mm) and
never in overlap, for random supports; a linkage nested at random depth sweeps as the flat one does. OCCT
misbehaviours in 810-819 with repros.

## 8. Not in W1

- Seals as relations (W8), the working-contact checks and play (W7), springs at pose length and per-pose rests (W2).
- Placing the router by relations: possible now, a separate piece of work.
- Strip strength from the relation (stays in `screw_fits(load=)`).

## Outcome

Branch `claude/project-thread-ri1qeb` (2026-12-03), merged with master's W3, W4, W9 and the materials
reconciliation on the way. OCCT 810-819 unused.

**What landed, by section.**
- §3, the record: `aicad.core.relations` holds `Relation`, `RelationKind`, `KINDS` (the core's seven in `CORE`, then
  each kit's), `relate()`, the resolver `below`/`holder_child` and `end_part`; `Joint` takes `kind=` and `fit=`
  (`joint()`, `attach()`), `Part.relations` lists them; `check_relation` holds the `bad-relation` refusals, `play=`
  and `keep=` among them. The old `_within`/`_below` walkers and the `ported_parts` closures read the resolver.
- §4, found relations: `aicad.kernel.related.relations(built)`, kept on the `Built`: declared, then `threads_mate`'s,
  then found threads, then each kit's finders. Threaded ends and nuts are asked by two core traits, `threaded` and
  `nut`, not by class. The mech kit finds a round in a `BearingShell` (`turns`, `fit="bearing"`); the cnc kit's
  `seats_inside` and the wood kit's `_kit_interferes` are gone, replaced by their kinds (`collet`; `drawbored`,
  `wedged`) and a cnc finder. `envelope._thread_pair` is deleted; the build order's thread guide reads the relations.
- §5.1: `parts-overlap` reads a related pair less its kind's zone; `measure._overlap` returns the bounding features,
  and the leftover's message names the relation and the features past it.
- §5.2: the `thread-engagement` lint (`kernel/thread_engagement.py`); `screw_fits` pairs before it counts (#64.5).
- §5.3: `mech.fits_ok` leaves a `fit="bearing"` pair to its bearing (#40) and judges a relation's class pair.
- §5.4: joins and step verbs from the kinds (`RelationKind.verbs`); a sweep that starts overlapped blocks unless a
  zone or an allow explains it (#75); free ways first (#76.1); the press fuzz test's 5mm limit gone. The readers sit
  in `kernel/relation_ways.py`, keeping `states` under 1,500 lines.
- §5.5: `mech.Linkage` and `mech.CamDrive` at any depth, `linkage-pose`, nested motion ports (#44, #76.2, #53.2).
- §5.6: `rests()` and `rest_points()`, `kernel/rests.py`, `rests-no-contact` and the `rests-on-edge` lint (#81).
- `aicad help relations`, a core topic; the kits' kinds listed from the registry.

**Deviations from the spec.**
- The kernel module is `kernel/related.py`, not `kernel/relations.py`.
- `threads_mate` relations are read from the check run's declarations (`kernel.measure.declared_of`) only: a reader
  outside a check run (a lint) sees none, since re-running `checks()` is user code that may measure (on the router
  5s of `turns_ok` sweeps).
- A nut's threaded span is its height `m` (`thread_span()`), modelled bore or not.
- A kind with no zone (seal, a kit's) explains the whole overlap of the leaf pair it relates only, never of parts
  below an assembly end, as §5.1 says; this holds for the kits' kinds too.
- The press zone is a radial band about the smaller round's radius, ± the fit's most interference (an ISO 286 pair
  through `core.iso286`, a length, else 0.1mm) plus 0.05mm, over the round's span; the thread zone also takes a
  tapped hole's whole bore to its drilled depth.
- `thread_least()`: a threaded part that carries only its seal's load (`ScrewPlug`, `Breather`) names its own least
  engagement in place of 1·d.
- The linkage-pose read adds a lift rule from review: two nested links a `LinkPin` or `LinkSlide` joins stand at one
  lift along the plane's normal (1e-6mm); a link in the plane still meets a lifted one anywhere along it.
- The cnc collet is a kit kind with its own finder (a part jointed at a tool holder's nut), not a declared `press`.
- ISO 286's IT4 row was added (for the crank journals' h4), and a tapped hole drilled to its material's far side is
  read as through.

**Numbers.**
- The engine: 122+ thread relations found, none declared; its 14 thread allows gone (the seals' and springs', #52,
  stay). Under them: 17 bolts bottoming out (sump M6x16 to M6x12, cam pulley M10x30 to M10x25, the rear caps' taps
  threaded 23 for 22), the oil pressure switch's port tapped short, the filter nipple's tap, a timing cover post's
  tube in the pump housing's ledge, the rear main cap's bolt heads into the sump flange (spot faces now) and the
  dipstick tube through the mount boss, each fixed. The hand engagement checks in `sparks.py` and the studs' "past
  their nuts" are `thread-engagement`'s; "spark plugs' threads all engaged" stays as the stronger whole-thread check.
  The crank journals take their fit class again (h4); each piston and its rod are one sub-assembly; the valve sets
  live in the head, their drives a motion port.
- The found-thread search: 300 screws in 0.45s, then 0.04s with each thread's tapped ends read at once (`_Near`,
  numpy).
- The lock: its followers and beams placed by `rests()` (the beams as rockers), in contact within 2e-5mm;
  `beam_poses` and the hand contact maths gone; "beams clear at every key" kept from the code's pads.

**Carry-overs.**
- Seals as relations (W8).
- The `play` and `keep` readers, working contacts under play (W7, #86).
- Rests per pose (W2, part of #81).
- A sub-assembly can't be handed a nested link's pose from a motion made later in its parent: the engine's piston
  and rod sub-assembly duplicates the slider-crank's closed-form maths to stand where the linkage solves it.
- A `relate()` by an ancestor about two parts inside one sub-assembly is unseen by that sub-assembly's build order.
- `threads_mate` relations are not build-wide (only within a check run).
- A kit's kinds are unknown to `relate()` before its kit loads (the core imports no kit).
- The engine's open-core golden is to be re-recorded on theaiserver.
