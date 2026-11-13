"""`meshes` and `turns` (G1 spec §2.6): the checks that prove a gearbox works,
for an assembly's `checks()`. Pure Python: each makes a kit declaration
(`aicad.checks.PartDistance`, `RigidSweep`) that the kernel measures on the
evaluated, placed solids.

    def checks(self):
        yield from gb.checks()                                     # analytic: milliseconds
        yield mech.meshes_ok(self.sun, self.planets, gb.sun_planet)   # the measured flank gap is the mesh's, within 0.02mm
        yield mech.meshes_ok(self.planets, self.ring, gb.planet_ring)
        yield mech.turns_ok(self, gb, sun=self.sun, planets=self.planets, ring=self.ring, steps=5)

`meshes` measures each pair's smallest distance against `Mesh.flank_gap`: a
gear misplaced or misphased is off it (`gear-mesh-gap`). `turns` moves the
evaluated sun and planets rigidly to `steps` crank angles over one mesh
period (360deg / z_ring of carrier turn: then every tooth is where one was),
from `gb`'s poses, without rebuilding, and fails at the first angle where
two gears touch or overlap (`gear-interference`). Gears built at zero
backlash touch at the flanks, their splines overlapping by about 3µm (about
0.002·module); both checks forgive a touching pair that a shift of `slack`
along its line of centres parts (a misphased tooth overlaps by far more),
and `meshes` fails one that it does not: at zero backlash the expected gap
is 0mm, which a touch and an overlap both measure. A rack's slack shifts it
along its pitch-line normal instead (G2a): the line between a pinion's
origin and a rack's runs mostly along the rack, where a shift opens one
flank and closes the other.

Any pair and any train (G2a §3.4), each member moved in its own frame
(`Spin`: a gear or a worm turned on its axis, a rack slid along its pitch
line), never rebuilt:

    yield mech.turns_ok(self.a, self.b, mesh)            # a gear, rack or worm pair over one period of a
    train = mech.Train([(drive, self.worm, self.wheel), (rack, self.pinion, self.rack, -90 * deg)],
                       same_shaft=[(self.wheel, self.pinion, 6 * mm)])
    yield mech.turns_ok(self, train)                     # every link at once, over its longest link's period

A pair or a link farther apart at any step than in mesh (its flank gap +
0.25·module, the tip clearance) fails `gear-mesh-gap`: a pinion run off its
rack's end, a wheel placed off its worm. `over` may be negative (the other
way), and a given `over` is sampled at both ends (steps + 1 samples: a
stroke's far end is where a rack runs out); a train sweeps each link's two
members, `also=[(x, y)]` more pairs, and moves the parts it carries
(`Train(..., carried=[(self.carriage, self.rack)])`) with their members.

A stroke (D1 spec §4): `turns_ok(self, slide)` sweeps a `mech.Slide`'s part and
carried parts over its range, and `turns_ok(self, train, over=60*mm)` a train
with a lead screw over its nut's stroke, each moving part against every
still unit (A1: a sub-assembly's parts) but the rides (rods, the screw), at
10 steps, both ends sampled; between samples the kernel bisects translating
parts until proved apart, so such a collision anywhere along the stroke
fails, naming the position; a
turning gear or pulley on the screw is checked at the samples, a contact
found there bisected back to where it starts."""
import dataclasses
import math

from aicad.checks import PartDistance, RigidSweep, Roll, Shift, Spin, Swept, check_part, short_name
from aicad.core.graph import ModelError
from aicad.core.part import Part, PartPattern
from aicad.core.units import Quantity, deg, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.mesh import Mesh, planar_motion
from aicad.kits.mech.planetary import Planetary
from aicad.kits.mech.slide import Slide
from aicad.kits.mech.spec import GearError
from aicad.kits.mech.train import Train, order_fault, pair_relation
from aicad.kits.mech.worm import WormPair
from aicad.checks import declares
from aicad.core.wording import and_list as _listed

MESH_TOL = 0.02 * mm  # meshes' default tolerance on the flank gap
# The slack: above the splines' overlap at zero backlash (about 2.9µm at module 1.5, about 0.002·module; G1 Task 3
# review), which a shift along the line of centres opens by the sine of the working angle (about 0.35): 0.02mm parts
# 7µm; at larger modules 0.007·module keeps that ratio (G1 Task 6 review: no false fail from m1.5 to m3)
SLACK = 0.02 * mm
SLACK_PER_MODULE = 0.007


def slack_for(module: Quantity) -> Quantity:
    """The checks' slack at `module`: max(0.02mm, 0.007·module)."""
    return max(SLACK.value, SLACK_PER_MODULE * module.value) * mm

MESHES_FIX = ("the gears are misplaced or misphased: place each at the gearbox's pose for one crank "
              "(gb.sun_pose(crank), gb.planet_poses(crank), gb.ring_pose()) or mesh.pose_b(), built from the same "
              "GearSpecs")
WORM_FIX = ("the worm and wheel are misplaced or misphased: place the worm on pair.worm_frame() turned the worm "
            "angle a (.on(axis, turn=a)) and the wheel at pair.pose_wheel(a), built from the same WormPair")
TURNS_FIX = ("the train binds as it turns: build each gear from gb's GearSpecs and place it at gb's pose for the "
             "assembly's crank; gb.checks() names a rule that fails")
PAIR_FIX = ("the pair binds as it turns: place b at the pair's pose for a's turn (mesh.pose_b(angle_a, at), "
            "pair.pose_wheel(worm_angle)), both built from the same specs")
TRAIN_FIX = ("the train binds as it turns: place every member at train.poses(input)[member] (a worm "
             ".on(pair.worm_frame(), turn=...)), built from the pairs' specs")
PAIR_APART = ("out of mesh: b has left a (placed apart, or a rack shorter than the travel): place b at the pair's "
              "pose (mesh.pose_b(angle_a, at), pair.pose_wheel(worm_angle)), lengthen the rack, or sweep less (over=)")
TRAIN_APART = ("out of mesh: a link's members have parted (placed apart, or a rack shorter than the travel): place "
               "every member at train.poses(train.input_at(member, position)), lengthen the rack, or sweep less "
               "(over=)")
RACK_NORMAL = (0.0, 1.0, 0.0)  # a rack's pitch-line normal in its own frame: its slack's direction
ENGAGED_PER_MODULE = 0.25  # the tip clearance c = 0.25·m: how much farther than its flank gap a pair in mesh may be
GEAR_STEPS = 5  # a gear pair's, a train's and a planetary's samples (G1, G2a)
STROKE_STEPS = 10  # a stroke's samples (both ends: 11); the kernel bisects between them (D1 Decision 27)
STROKE_FIX = ("the stroke runs into it: shorten the stroke (Slide range=, turns over=), move the part, or leave it out "
              "of the carriage's way")
SWING_FIX = ("the swing runs into it: narrow its range (Swing range=), move the part, or leave it out of the swing's "
             "way")  # G2b


def _bad(message: str, source: str | None) -> ModelError:
    return ModelError(message, code="bad-check-args", source=source)


def _order(call: str, mesh, a, b, source: str | None) -> None:
    """Refuse a pair's members given the wrong way round (`order_fault`), naming the call with them swapped."""
    fault = order_fault(mesh, a, b)
    if fault:
        raise _bad(f"{call}: {fault}, mech.{call}(self.{short_name(b)}, self.{short_name(a)}, mesh)", source)


def _angle(value: object, what: str, source: str | None) -> Quantity:
    if not isinstance(value, Quantity) or value.dim != "angle":
        raise _bad(f"{what}: expected an angle like 30*deg, got {value_text(value)}", source)
    return value


@declares
def meshes_ok(a, b, mesh, *, tol=MESH_TOL, name: str | None = None) -> PartDistance:
    """Each gear of `a` against each of `b` (direct children; a pattern's
    instances), as placed: the smallest distance is `mesh.flank_gap` within
    `tol`, else `gear-mesh-gap`, naming each pair off. `tol` is along the
    flank normal, as the flank gap is: along the line of centres it is about
    tol / sin a_w, 0.049mm at 0.02mm and a_w near 24deg. A pair that touches
    must part under a shift of `slack_for(module)` along its line of centres,
    else it overlaps and fails (at zero backlash the gap expected is 0mm).
    Name only gears that mesh (`a` is not `b`), as `gb.sun_planet` and
    `gb.planet_ring` pair them: two planets of one pattern do not. `mesh`
    may be a `WormPair`: a the worm, b the wheel (its slack at the axial
    module, along the line from the worm's axis to the wheel's); a rack pair's
    slack shifts the rack along its pitch-line normal (G2a)."""
    source = caller_source()
    a, b = check_part(a, "meshes a", source), check_part(b, "meshes b", source)
    if a is b:
        raise _bad(f"meshes: a and b are both {getattr(a, 'path', a)}; give the two gears that mesh, as "
                   f"meshes(self.sun, self.planets, gb.sun_planet)", source)
    if not isinstance(mesh, (Mesh, WormPair)):
        raise GearError(f"meshes mesh takes a mech.Mesh or mech.WormPair, like gb.sun_planet, mech.Mesh(sun, planet) "
                        f"or mech.WormPair(...), got {value_text(mesh)}", source=source)
    if not isinstance(tol, Quantity) or tol.dim != "length" or not tol.value > 0:
        raise _bad(f"meshes tol: expected a length above 0 like 0.02*mm, got {value_text(tol)}", source)
    _order("meshes_ok", mesh, a, b, source)
    worm = isinstance(mesh, WormPair)
    slack = slack_for(mesh.module if worm else mesh.a.module)
    return PartDistance(a=a, b=b, expected=mesh.flank_gap, tol=tol, slack=slack, slack_along=_along(mesh),
                        code="gear-mesh-gap", fix=WORM_FIX if worm else MESHES_FIX,
                        name=name if name is not None else f"meshes({short_name(a)}, {short_name(b)})", source=source)


def _planetary_turns(assembly, gb, sun, planets, ring, crank, steps, over, name, source) -> RigidSweep:
    """`turns_ok(self, gb, sun=, planets=, ring=)` (G1): from crank c0 (the
    assembly's `crank` param when it is an angle, else 0deg), step k at
    c0 + k·over/steps (`over` defaults to `gb.mesh_period`, which covers
    every phase), the evaluated sun and each planet moved rigidly from
    their pose at c0 to their pose at c (`planar_motion`), the ring fixed.
    Sun against planets and planets against ring must stay apart at every
    step, else `gear-interference` at the first crank, naming the pair.
    `planets` is the pattern placed at `gb.planet_poses(...)`."""
    if not isinstance(gb, Planetary):
        raise GearError(f"turns gb takes a mech.Planetary, like mech.Planetary(sun=12, planet=15, ring=42, "
                        f"module=1.5*mm, planets=3), got {value_text(gb)}", source=source)
    if not isinstance(assembly, Part):
        raise _bad(f"turns assembly: expected the assembly whose checks() this is (self), got "
                   f"{value_text(assembly)}", source)
    if sun is None or planets is None or ring is None:
        raise _bad("turns of a planetary: give sun=, planets= and ring=, as mech.turns_ok(self, gb, sun=self.sun, "
                   "planets=self.planets, ring=self.ring)", source)
    sun, ring = check_part(sun, "turns sun", source), check_part(ring, "turns ring", source)
    for what, gear in (("sun", sun), ("ring", ring)):
        if isinstance(gear, PartPattern):
            raise _bad(f"turns {what}: expected the one {what} gear, a child Part like self.{what}, got the pattern "
                       f"{gear.path}", source)
    planets = check_part(planets, "turns planets", source)
    if not isinstance(planets, PartPattern) or planets.count != gb.planets:
        got = (f"a pattern of {planets.count}" if isinstance(planets, PartPattern) else
               getattr(planets, "path", value_text(planets)))
        raise _bad(f"turns planets: expected the part pattern of the {gb.planets} planets, like self.planets = "
                   f"Planet().at_each(gb.planet_poses(self.crank)), got {got}", source)
    if isinstance(steps, bool) or not isinstance(steps, int) or steps < 1:
        raise _bad(f"turns steps: expected a whole number of steps, at least 1, got {value_text(steps)}", source)
    if crank is None:
        param = getattr(assembly, "crank", None)
        crank = param if isinstance(param, Quantity) and param.dim == "angle" else 0 * deg
    c0 = _angle(crank, "turns crank", source).value
    span = _angle(over if over is not None else gb.mesh_period, "turns over", source)
    period = span.value
    if not (math.isfinite(period) and period > 0):
        raise _bad(f"turns over: expected an angle above 0 like gb.mesh_period, got {value_text(span)}", source)
    sun0, planets0 = gb.sun_pose(c0 * deg), gb.planet_poses(c0 * deg)
    instances = list(planets.instances) if planets.instances else []
    run = []
    for k in range(steps):
        c = c0 + k * (period / steps)
        motions = ((sun, planar_motion(sun0, gb.sun_pose(c * deg))),)
        motions += tuple((p, planar_motion(p0, p1)) for p, p0, p1 in zip(instances, planets0, gb.planet_poses(c * deg)))
        run.append((f"crank {c:g}deg", motions))
    return RigidSweep(steps=tuple(run), pairs=((sun, planets), (planets, ring)), slack=slack_for(gb.module),
                      code="gear-interference", fix=TURNS_FIX, source=source, named=(sun, planets, ring),
                      name=name if name is not None else f"turns({short_name(sun)}, {short_name(planets)}, {short_name(ring)})")


def _along(pair) -> tuple | None:
    """The slack's direction in b's own frame: a rack's pitch-line normal; else None (the line of centres)."""
    return RACK_NORMAL if isinstance(pair, Mesh) and pair.rack else None


def _engaged(pair) -> Quantity:
    """The farthest a pair in mesh may be apart at any sample: its flank gap plus the tip clearance, 0.25·module.
    In mesh the closest distance is the flank gap at every phase (involute action; 0.0925 to 0.094mm over the
    probe's 150mm stroke, the gap 0.094mm); a pair farther apart than that by more than the clearance between a
    tip and its mate's root has left its mate: placed apart, or a rack run off its end."""
    module = pair_relation(pair)[3]
    return pair.flank_gap + ENGAGED_PER_MODULE * module


def _signed(value: float, fmt: str = "g") -> str:
    return format(value + 0.0, "+" + fmt)  # + 0.0: no "-0"


def _spin(kind: str, amount: Quantity, carrier=None, along=None, frame=None):
    """A member's motion: a turn (deg) about its own z; a rack's travel (mm) along its own x; a lead screw's nut's
    lift (mm) along its screw's own z (`carrier`), or along `along` (a Slide's direction, a `Shift`, in `frame`'s
    axes: A1, its own assembly's)."""
    if kind == "turn":
        return Spin(turn=amount.value)
    if kind == "travel":
        return Spin(shift=(amount.value, 0.0, 0.0))
    if along is not None:
        return Shift(tuple(amount.value * c for c in along), frame=frame)
    return Spin(shift=(0.0, 0.0, amount.value), carrier=carrier)


def _follow(motion, member):
    """A carried part's motion: its member's. A `Shift` is the same in every frame; a `Spin` is in the member's
    frame (`carrier`), or in the frame the member's own motion uses (a lead screw nut's: its screw's)."""
    if isinstance(motion, Shift):
        return motion
    return Spin(motion.turn, motion.shift, carrier=motion.carrier if motion.carrier is not None else member)


def _undrawn(part) -> bool:
    """W2: a clip with no body (a printed tie slot: its slots are its host's cut, its tie listed, not drawn). Asked of
    the class first, never as `getattr(part, "drawn", True)`: a part's `__getattr__` lists its whole roster and reads
    the caller's source to refuse a missing name, and the sweep asks this of every unit at every step (+16s on the
    router)."""
    from aicad.cables.clips import Clip

    return isinstance(part, Clip) and not part.drawn


def _units(assembly) -> tuple:
    """What a sweep of `assembly` measures one by one (A1 spec §3): the leaf parts below it, a sub-assembly replaced
    by its own parts, recursively; `Tool`s left out, and sheaths (sheaths spec §1: its members stand for it, read at
    its bundle's D/2 where they share a span, as `kernel.units` reads them). A direct child part is its own unit, as
    before."""
    from aicad.cables.sheaths import Sheath

    out = []

    def walk(a):
        for c in a.children.values():
            if c.kind == "tool" or _undrawn(c) or isinstance(c, Sheath):  # W2: a printed tie slot has no body
                continue
            if c.kind == "assembly":
                walk(c)
            else:
                out.append(c)

    walk(assembly)
    return tuple(out)


def _leaves(parts) -> tuple:
    """`parts` as a sweep's units (`_units`): a sub-assembly replaced by its own parts, recursively (A1: D1's
    `Slide(self.cover)` of a cover assembly moves the cover's parts, and a ride on one rides on its parts)."""
    out = []
    for p in parts:
        if _undrawn(p):  # W2: a printed tie slot, carried with its host, has no body
            continue
        out.extend(_units(p) if getattr(p, "kind", None) == "assembly" else (p,))
    return tuple(out)


def _assemblies(parts) -> tuple:
    """The sub-assemblies among `parts` and every one below them (R1 batch 9: a port an assembly owns moves as it
    does, so a sweep keys it as `Slide.to()` does)."""
    out = []

    def walk(a):
        out.append(a)
        for c in a.children.values():
            if c.kind == "assembly":
                walk(c)

    for p in parts:
        if getattr(p, "kind", None) == "assembly":
            walk(p)
    return tuple(out)


def _clamp_parts(belt) -> tuple:
    """The parts a belt's clamps sit on, which its sweep leaves out: its ports' owners as given and what a forwarded
    port follows down to (`clamp_owners`), parts only. A clamp on a frame port an assembly owns leaves out none of
    that assembly's parts (R1 batch 9 review: skipping them all passed a wall the head carries across the run)."""
    return tuple(p for p in (*belt.end_owners, *belt.clamp_owners) if getattr(p, "kind", None) != "assembly")


def _still(assembly, moving, rides) -> tuple:
    """The units of `assembly` (`_units`) that do not move, are no `Tool` and are not ridden on (D1 Decision 26); a
    moving or ridden sub-assembly's parts with it (`_leaves`)."""
    skip = {id(p) for p in _leaves((*moving, *rides))}
    return tuple(c for c in _units(assembly) if id(c) not in skip)


def _is_cable(part) -> bool:
    from aicad.cables.cable import Cable

    return isinstance(part, Cable)


def _deformable(part) -> bool:
    """A belt or a cable (W1): a unit the kernel re-solves at every step its holders move apart."""
    from aicad.kits.mech.belt import Belt

    return isinstance(part, Belt) or _is_cable(part)


def _held_by(part) -> tuple:
    """What moves a belt (its wraps' parts and what holds its clamps) or a cable (W1: what holds its ends and clips,
    and its chains; crossings spec §2: and those of each cable it lies over, `parts.cable_checks.over_holders`)."""
    if _is_cable(part):
        from aicad.cables.ok import over_holders

        return over_holders(part)
    return (*part.wrap_parts, *part.clamp_owners)


def _sits_on(part, top) -> tuple:
    """What a belt or a cable is never swept against: a belt's wraps and its clamps' parts; a cable's (W1) its chains
    (their fit is cables_ok's slot and width) and the parts every free span of it has a stop on
    (`parts.cable_checks.seated_by_every_span`: a stop sits on its own part and the parts jointed to it that the same
    motions move, declared in `top` or below; W1 fix batch 5, cable-probe b: the board under a tray's terminal), parts
    only. A part only some spans' stops sit on is swept against the others: the kernel leaves out of the cable's pair
    with it only the spans cables_ok's clear reads it against, the ones a stop of which sits on it or whose ends never
    move apart from it (`kernel.measure._Bands.cleared`; W1 fix batch 6: a carriage holding the junction ran its
    skirt through the same cable's span along the base, which neither check read)."""
    if _is_cable(part):
        from aicad.cables.ok import seated_by_every_span

        found = {id(p): p for p in seated_by_every_span(part, top)}
        found.update((id(c), c) for c in part.chains)
        return tuple(p for p in found.values() if getattr(p, "kind", None) != "assembly")
    return (*part.wrap_parts, *_clamp_parts(part))


def _moving_belts(assembly, moving) -> tuple:
    """The belts and cables among `assembly`'s units a stroke moves (G2b; W1): one of whose holders moves (a wrap,
    what holds a clamp, an end or a clip, a chain); each is re-solved at every step (its body deforms)."""
    ids = {id(p) for p in (*_leaves(moving), *_assemblies(moving))}  # R1 batch 9: a clamp an assembly holds
    return tuple(c for c in _units(assembly) if _deformable(c) and any(id(p) in ids for p in _held_by(c)))


def _belt_pairs(assembly, belts, rides) -> tuple:
    """Each re-solved belt against every unit but itself, its wraps, its clamps' owners, the rides and `Tool`s (G2b
    Decision 17); two re-solved belts once. A cable (W1) against none of its chains nor what every span of it sits on
    (`_sits_on`: the kernel leaves out of each span what its own stops sit on), nor any other cable (cables lie
    together by design)."""
    out = []
    units = _units(assembly)
    for i, belt in enumerate(belts):
        skip = {id(p) for p in (belt, *_sits_on(belt, assembly), *_leaves(rides))}
        skip |= {id(b) for b in belts[:i]}
        if _is_cable(belt):
            skip |= {id(c) for c in units if _is_cable(c)}
            skip |= {id(c) for c in belt.clips}  # W2: its clips hold it: their fit is cables_ok's, never a sweep's
        out += [(belt, c) for c in units if id(c) not in skip]
    return tuple(out)


def _stroke(assembly, translating, rest, at, n: int, span: float, extra, rides, name, source, *, slack=0 * mm,
            along=(), engaged=(), slide=None) -> RigidSweep:
    """A continuous straight-line sweep (D1): `at(t)` gives `(label, motions)` for t in [0, 1]; `translating` every
    unit that moves in a straight line, swept against every other unit (`_units`: a sub-assembly's parts, A1) but
    `rides` (still ones, and a train's turning members: a gear on the screw's end), `rest` other pairs (a gear
    link's, listed first: `slack`, `along` and `engaged` are theirs, as a train's), `span` the most any unit
    translates (mm, the bisection's bound). A belt whose wraps or clamps move (G2b, `_moving_belts`) is no still
    part: the kernel re-solves its band at every step and probe (`RigidSweep.belts`), swept against all but its
    wraps, its clamps' owners and the rides. `extra` (`also=`'s pairs) are named (`_named`). `slide` (W3 fix batch
    9): the one `mech.Slide` the stroke moves along, which a `trips` must name to own a pressed pair (None: none)."""
    ts = tuple(k / n for k in range(n + 1))
    held = _assemblies(translating)  # R1 batch 9: a clamp on a moving assembly itself moves the belt too
    translating = _leaves(translating)  # A1: a moving sub-assembly is swept by its parts
    movers = (*translating, *(m for pair in rest for m in pair))
    belts = _moving_belts(assembly, (*movers, *held))
    still = tuple(c for c in _still(assembly, translating, rides) if c not in belts)
    swept, pressed = _set_apart(tuple((m, s) for m in translating for s in still))
    pairs = tuple(rest) + swept + tuple(extra)
    pairs += _belt_pairs(assembly, belts, rides)
    if not pairs and not pressed:
        raise _bad("turns: nothing still to sweep the moving parts against (every other part rides or moves)",
                   source)
    return RigidSweep(steps=tuple(at(t) for t in ts), pairs=pairs, between=at, ts=ts, stroke=span, slack=slack,
                      slack_along=tuple(along), engaged=tuple(engaged), fix=STROKE_FIX,
                      apart_code="gear-mesh-gap" if any(e is not None for e in engaged) else "",
                      apart_fix=TRAIN_APART, source=source, name=name, belts=belts, named=_named(extra),
                      pressed=pressed, slide=slide)


def _is_actuator(part) -> bool:
    """A limit switch's actuator (W3: `aicad.parts.SwitchActuator`), whose pairs `turns` sets apart."""
    from aicad.electrics.devices import SwitchActuator

    return isinstance(part, SwitchActuator)


def _set_apart(pairs) -> tuple:
    """`(pairs, pressed)` (W3 Decision 24): the pairs with a switch's actuator on one side set apart as `pressed`,
    the order of each kept (the moving unit first). The kernel passes a pressed pair as pressed by design only when a
    `mech.trips_ok` in the same checks() names its switch, the sweep moves along that trips' slide alone, and the pair's
    other unit is one of its strikers (W3 fix batch 9: `kernel.trips.sweep_pressed`); the case is never set apart."""
    kept = tuple(p for p in pairs if not any(_is_actuator(x) for x in p))
    return kept, tuple(p for p in pairs if any(_is_actuator(x) for x in p))


def motion_of(value, what: str, source):
    """A motion as a check takes it (A1 spec §2): a motion port (`self.x.travel`) as the motion it exports
    (`core.part.export_target`); a part port is refused (a motion was wanted); anything else as it is."""
    from aicad.core.part import Port, export_target

    if isinstance(value, Port) and value.kind == "motion":
        return export_target(value)
    if isinstance(value, Port) and value.kind == "part":
        raise _bad(f"{what}: {value} is a part port; give a motion: the sub-assembly's motion port "
                   f"(self.port(\"travel\", slide) in its build(), then self.{short_name(value.owner)}.travel)", source)
    return value


def exported_motion(assembly, motion) -> bool:
    """Whether `motion` (declared in a sub-assembly below `assembly`) is exported up to one of `assembly`'s direct
    children (A1 spec §2): that child has a motion port whose origin is it."""
    from aicad.core.part import port_origin

    holder = motion.part.owner
    while holder is not None and holder.owner is not assembly:
        holder = holder.owner
    return holder is not None and any(p.kind == "motion" and port_origin(p).ref is motion
                                      for p in holder.ports.values())


def unexported(assembly, motion) -> str | None:
    """The fix when `motion`, held by an assembly below `assembly`, is not exported up to one of its direct children
    (A1 spec §2: a motion named in a check is exported, as a part is): the exports to add, or, for a motion made by a
    method (`self.axis.train()`: a new one at each call, never the exported one), to keep and export one. None when
    it is `assembly`'s own, exported all the way, or not below `assembly` (its own checks refuse that). Its port is
    named as `core.part.export_name` names it (a Slide's travel), the name `turns` refuses it with too."""
    from aicad.core.part import build_name, export_gap, export_hint, export_name, one_level

    holder = motion.part.owner
    child = holder
    while child is not None and child is not assembly and child.owner is not assembly:
        child = child.owner
    if child is None or child is assembly or (exported_motion(assembly, motion) and not export_gap(assembly, motion)):
        return None
    if any(v is motion for v in vars(holder).values()):
        return f"{export_hint(export_gap(assembly, motion))}, and name it {one_level(assembly, motion)}"
    kind, name = type(motion).__name__, export_name(holder, motion)
    return (f"the {kind} is made inside {holder.path}, not one it exports (a method makes a new one at each call): "
            f"keep one and export it in {build_name(holder)} (self.{name} = <the {kind}>; "
            f"self.port(\"{name}\", self.{name})), forwarded a level at a time, then name it self.{child.name}.{name}")


def _children(assembly, parts, what: str, source, whose: str | None = None, motion=None, call: str | None = None
              ) -> None:
    """Refuse a moving part that is not a direct child of `assembly` (`check_part`, then its owner), unless `motion`,
    the motion moving it, is exported up to one of `assembly`'s direct children (A1). An unexported one names the
    exports to add as `unexported` does for drives, sag, lifts and belt_ok (`self.port("travel", self.slide)`).
    `call` (A1 final fixes) begins each refusal, `"turns slide: "` by default; reach's position gives "" (refused
    as the kernel refuses any part a check names, under the check's own name: `kernel.access.positions_named`)."""
    from aicad.core.part import build_name, export_name
    from aicad.errors import ADDRESSING

    if not isinstance(assembly, Part):
        raise _bad(f"turns assembly: expected the assembly whose checks() this is (self), got "
                   f"{value_text(assembly)}", source)
    whose = whose or f"a {what}'s moving parts"
    head = f"turns {what}: " if call is None else call
    for m in parts:
        check_part(m, head.removesuffix(": ") or what, source)
        if m.owner is assembly or (motion is not None and exported_motion(assembly, motion)):
            continue
        holder = m.owner
        while holder is not None and holder.owner is not assembly:
            holder = holder.owner
        if holder is not None:  # below a direct child: its motion is that child's to export
            fix = unexported(assembly, motion) if motion is not None else None
            if fix is None:  # a motion not held below (a train reaching into a child from here)
                port = export_name(holder, motion) if motion is not None else what
                fix = (f"add self.port(\"{port}\", <the {what}>) in {build_name(holder)}, and name it "
                       f"self.{short_name(holder)}.{port}")
            raise ModelError(f"{head}{m.path} is inside {short_name(holder)}, which does not export this "
                             f"motion: {fix}" + ADDRESSING, code="encapsulation", source=source)
        raise _bad(f"{head}{m.path} is not a direct child of {assembly.path}: {whose} are the "
                   f"assembly's own children", source)


def _slide_turns(assembly, slide, steps, over, also, name, source, allow=()) -> RigidSweep:
    """`turns_ok(self, slide)`: its part and carried parts along `slide.vector`, from the range's low end to its high
    (or from where it is built, `over` further), against every still unit (`_units`) but its rides; a drag chain on
    it (R1, `Slide(chains=)`; batch 7: re-solved whole by the kernel at each step, its bend at half the travel),
    against them, the still units and the rides (batch 6)."""
    _children(assembly, (*slide.moving, *slide.chains), "slide", source, motion=slide)
    if over is None:
        p0, p1 = slide.lo, slide.hi
    else:
        p0 = slide.at
        p1 = p0 + require(over, "length", "turns over", source).value
        if not (math.isfinite(p1) and p1 != p0):
            raise _bad(f"turns over: a slide's stroke is a length other than 0 (negative: the other way), got "
                       f"{value_text(over)}", source)
        why = slide.outside(p1, f"turns over: {short_name(slide.part)} at")
        if why is not None:
            raise _bad(why, source)
    n = STROKE_STEPS if steps is None else _steps(steps, source)

    def at(t: float):
        p = p0 + t * (p1 - p0)
        move, half = slide.shift(p), slide.half(p)
        return slide.label(round(p, 6)), (*((m, move) for m in slide.moving), *((c, half) for c in slide.chains))

    extra = _also(also, assembly, source, {*slide.moving, *slide.chains})
    ridden = _leaves(slide.rides)
    # each loop against its slide's own parts, which it moves apart from (the slide's, vouched for by its export: A1),
    # and against its rides (batch 6, T10 review I2: the carriage touches them by design, the loop none of them)
    chained = tuple((c, m) for c in slide.chains for m in _leaves(slide.moving) if m not in ridden)
    chained += tuple((c, r) for c in slide.chains for r in ridden)
    sweep = _stroke(assembly, (*slide.moving, *slide.chains), (), at, n, abs(p1 - p0), extra + chained, slide.rides,
                    name if name is not None else f"turns({short_name(slide.part)})", source, slide=slide)
    sweep = dataclasses.replace(sweep, straight=True)  # B1: one slide's shifts, affine in t
    sweep = dataclasses.replace(sweep, named=_named(extra)) if chained else sweep
    return dataclasses.replace(sweep, allow=allow, named=sweep.named + _allowed_parts(allow)) if allow else sweep


def _allow(allow, source) -> tuple:
    """`allow=[(cutter, part, depth), ...]` (R1): each a child cutter with a `tip` port (`aicad.parts.EndMill`, or
    any part with one), a child part it may enter (a sacrificial spoilboard; a part pattern or a sub-assembly: each of
    its parts, batch 4), and how deep, a length over 0; a cutter is not its own part, and a pair is given once
    (batch 5: the kernel read the last entry's depth and named the first's)."""
    if allow is None:
        return ()
    many = isinstance(allow, list) or (isinstance(allow, tuple) and all(isinstance(i, tuple) for i in allow))
    items = list(allow) if many else [allow]  # a list or tuple of triples, or one triple
    out = []
    for item in items:
        if not (isinstance(item, tuple) and len(item) == 3):
            raise _bad(f"turns allow: each item is (cutter, part, depth), a cutter that may enter a sacrificial part "
                       f"so deep: allow=[(self.z.cutter, self.y.spoilboard, 2*mm)], got {value_text(item)}", source)
        cutter, part = (check_part(x, "turns allow", source) for x in item[:2])
        depth = require(item[2], "length", "turns allow depth", source)
        if not depth.value > 0:
            raise _bad(f"turns allow depth is how far the cutter may enter, over 0, got {depth}", source)
        tip = cutter.ports.get("tip") if isinstance(cutter, Part) else None
        if tip is None:
            raise _bad(f"turns allow: {short_name(cutter)} has no tip port: a cutter enters along its tip's direction "
                       f"(aicad.parts.EndMill has one; give your part self.port(\"tip\", Datum.frame(..., "
                       f"normal=\"-z\")))", source)
        if cutter is part:
            raise _bad(f"turns allow: {short_name(cutter)} is both the cutter and the part it enters: give the "
                       f"sacrificial part it may enter, allow=[(self.z.cutter, self.y.spoilboard, 2*mm)]", source)
        twice = next((d for c, p, d in out if {id(c), id(p)} == {id(cutter), id(part)}), None)
        if twice is not None:
            raise _bad(f"turns allow: {short_name(cutter)} and {short_name(part)} are given twice ({twice * mm} and "
                       f"{depth}): give each pair once, at the depth it may enter", source)
        out.append((cutter, part, depth.value))
    return tuple(out)


def _allowed_parts(allow) -> tuple:
    """The parts `allow` names, once each: resolved with the export rule as any named part (A1)."""
    return tuple(dict.fromkeys(p for c, part, _ in allow for p in (c, part)))


def _label(lead, d: float, moves) -> str:
    """`"pinion +3deg (rack +0.942mm)"`: the driving member's turn, and each rack's travel."""
    travels = "".join(f" ({short_name(m)} {_signed(spin.shift[0], '.4g')}mm)" for m, kind, spin in moves
                      if kind == "travel")
    return f"{short_name(lead)} {_signed(d)}deg{travels}"


def _steps(steps, source) -> int:
    if isinstance(steps, bool) or not isinstance(steps, int) or steps < 1:
        raise _bad(f"turns steps: expected a whole number of steps, at least 1, got {value_text(steps)}", source)
    return steps


def _span(over, period: float, source) -> float:
    span = _angle(over if over is not None else period * deg, "turns over", source).value
    if not (math.isfinite(span) and span != 0):
        raise _bad(f"turns over: expected an angle other than 0 like one tooth (negative: the other way), got "
                   f"{value_text(over)}", source)
    return span


def _samples(steps: int, span: float, explicit: bool) -> list[float]:
    """Where a sweep samples, in degrees of its driver from where the members are placed: an explicit `over`
    k·over/steps for k = 0 to steps, its end included (a stroke's far end is where a rack runs out); the default
    one period k·period/steps for k below steps (the period repeats: its end is its start)."""
    return [k * span / steps for k in range(steps + 1 if explicit else steps)]


def _pair_turns(a, b, mesh, steps, over, name, source) -> RigidSweep:
    """`turns_ok(a, b, mesh)`: a turned from its built pose by k·over/steps (`_samples`: default one period), b by the
    pair's relation, each in its own frame (`Spin`), never rebuilt; a touch is `gear-interference`, a pair farther
    apart than in mesh (`_engaged`) `gear-mesh-gap`."""
    if mesh is None:
        raise _bad("turns of a pair: give the pair's Mesh or WormPair, mech.turns_ok(self.a, self.b, mesh)", source)
    a, b = check_part(a, "turns a", source), check_part(b, "turns b", source)
    for what, unit in (("a", a), ("b", b)):
        if isinstance(unit, PartPattern):
            raise _bad(f"turns {what}: expected one gear, a child Part, got the pattern {unit.path}", source)
    if a is b:
        raise _bad(f"turns: a and b are both {a.path}; give the two members that mesh", source)
    kind, factor, period, module = pair_relation(mesh, source)
    if kind == "lift":
        raise _bad(f"turns of a lead screw: its nut's stroke is a train's, mech.turns_ok(self, mech.Train([(lead, "
                   f"self.{short_name(a)}, self.{short_name(b)})], carried=[(self.carriage, self.{short_name(b)})]), "
                   f"over=60*mm)", source)
    _order("turns_ok", mesh, a, b, source)
    steps, span = _steps(steps, source), _span(over, period, source)
    run = []
    for d in _samples(steps, span, over is not None):
        spin = Spin(turn=factor * d) if kind == "turn" else Spin(shift=(factor * math.radians(d), 0.0, 0.0))
        run.append((_label(a, d, ((b, kind, spin),)), ((a, Spin(turn=d)), (b, spin))))
    return RigidSweep(steps=tuple(run), pairs=((a, b),), slack=slack_for(module), slack_along=(_along(mesh),),
                      engaged=(_engaged(mesh),), code="gear-interference", fix=PAIR_FIX, apart_code="gear-mesh-gap",
                      apart_fix=PAIR_APART, source=source, named=(a, b),
                      name=name if name is not None else f"turns({short_name(a)}, {short_name(b)})")


def _also(also, assembly, source, moving=None) -> tuple:
    """`also`'s pairs; with `moving` (a train's members and carried parts), each pair must hold one of them, else
    the pair is two still solids and the sweep proves nothing about it (`bad-check-args`, naming `carried=`). Their
    parts are named (`_named`): the kernel refuses one below a direct child that is not exported (A1 final fixes)."""
    if also is None:
        return ()
    if not isinstance(also, (list, tuple)):
        raise _bad(f"turns also: expected a list of pairs [(self.x, self.y)], got {value_text(also)}", source)
    out = []
    for item in also:
        if not isinstance(item, tuple) or len(item) != 2:
            raise _bad(f"turns also: each item is a pair (self.x, self.y), got {value_text(item)}", source)
        pair = tuple(check_part(m, "turns also", source) for m in item)
        if moving is not None and not any(m in moving for m in pair):
            raise _bad(f"turns also: neither {short_name(pair[0])} nor {short_name(pair[1])} moves with the train, so "
                       f"the sweep would compare two still solids: a part fixed to a member (a carriage on the rack) "
                       f"moves with it when the train says so, mech.Train(..., carried=[(self.carriage, "
                       f"self.rack)])", source)
        out.append(pair)
    return tuple(out)


def _named(pairs) -> tuple:
    """The parts of `pairs` (`also=`'s), once each, in order: the sweep's `named` (A1 final fixes, review I1), which
    the kernel resolves with the export rule before it sweeps."""
    return tuple(dict.fromkeys(p for pair in pairs for p in pair))


def own_axis(assembly, motion) -> tuple:
    """The part whose port a swing of `assembly`'s own turns about (`Swing.about`, A1 final fixes): named by the user,
    so resolved as any check's named part (a direct child's, or exported up to one: a grandchild's port is refused);
    () for an exported swing, whose axis its own assembly holds, or any other motion."""
    about = getattr(motion, "about", None)
    return (about.owner,) if about is not None and motion.part.owner is assembly else ()


def _train_turns(assembly, train, steps, over, also, name, source) -> RigidSweep:
    """`turns_ok(self, train)`: the input turned by k·over/steps from where the members are placed (`_samples`:
    default `train.period`, the longest link's), every member by its own motion (`Spin`) and each carried part by
    its member's (`Spin.carrier`), each link's two members checked (and the pairs `also`)."""
    _children(assembly, train.members + tuple(part for part, _ in train.carried) + _train_chains(train), "train",
              source, "a train's members and carried parts", motion=train)
    moving = set(train.members) | {part for part, _ in train.carried} | set(_train_chains(train))
    extra = _also(also, assembly, source, moving)
    label_name = name if name is not None else f"turns({', '.join(short_name(m) for m in train.members)})"
    lifts = [link.b for link in train.links if train.kind(link.b) in ("lift", "belt")]
    if lifts:
        return _lift_turns(assembly, train, lifts, steps, over, extra, label_name, source)
    steps, span = _steps(GEAR_STEPS if steps is None else steps, source), _span(over, train.period.value, source)
    run = []
    for d in _samples(steps, span, over is not None):
        moves = tuple((m, train.kind(m), _spin(train.kind(m), train.motion(m, d * deg))) for m in train.members)
        spins = {m: spin for m, _, spin in moves}
        held = tuple((part, Spin(spins[member].turn, spins[member].shift, carrier=member))
                     for part, member in train.carried)
        run.append((_label(train.input, d, moves), tuple((m, spin) for m, _, spin in moves) + held))
    pairs = tuple((link.a, link.b) for link in train.links) + extra
    slack = min(slack_for(pair_relation(link.pair)[3]).value for link in train.links) * mm
    along = tuple(_along(link.pair) for link in train.links)
    engaged = tuple(_engaged(link.pair) for link in train.links)
    return RigidSweep(steps=tuple(run), pairs=pairs, slack=slack, slack_along=along, engaged=engaged,
                      code="gear-interference", fix=TRAIN_FIX, apart_code="gear-mesh-gap", apart_fix=TRAIN_APART,
                      source=source, name=label_name, named=_named(extra), fix_for=train.members)


def _train_chains(train) -> tuple:
    """The drag chains (R1, `Slide(chains=)`) on the slides a train's lead-screw and belt links drive."""
    return tuple(c for m in train.members if train.slide(m) is not None for c in train.slide(m).chains)


def _lift_turns(assembly, train, lifts, steps, over, extra, label_name, source) -> RigidSweep:
    """`turns_ok(self, train, over=)` of a train with a lead screw or a belt (D1, G2b): `_lift_stroke`. A belt link's
    direction is the layout's (G2b fix round 1): the kernel measures it (`RigidSweep.belt_links`) and builds the
    stroke with it (`RigidSweep.resolve`), so its steps are labelled, and an angle `over=` moves the carriage, the
    way the belt really runs."""
    links = tuple((link.pair, link.a, train.slide(link.b).moving,
                   Shift(train.slide(link.b).vector, frame=link.b.owner), link.b)
                  for link in train.links if train.kind(link.b) == "belt")
    if not links:
        return _lift_stroke(assembly, train, lifts, steps, over, extra, label_name, source, {})
    return RigidSweep(belt_links=links, source=source, name=label_name, named=_named(extra),
                      resolve=lambda signs: _lift_stroke(assembly, train, lifts, steps, over, extra, label_name,
                                                         source, signs))


def _lift_stroke(assembly, train, lifts, steps, over, extra, label_name, source, signs) -> RigidSweep:
    """`turns_ok(self, train, over=)` of a train with a lead screw (D1): `over` the first nut's stroke (a length, its
    change along the screw) or the input's turn (an angle); for a nut given as a `Slide`, by default the rest of its
    range, and never past it. Every nut and the parts it carries swept in a straight line, continuously (`_stroke`),
    against every other unit (`_units`) but the screws and the train's rides: still parts and the train's turning
    members (a gear or pulley on the screw's end; those pairs at the samples only, as they turn); the gear links'
    members against each other at the same samples, as a gear train's. `signs` (G2b fix round 1): a belt link's slide part ->
    +1 or -1, the measured direction of its motion along the slide per + turn of its pulley (`Train` reads +1)."""

    def motion(m, d: float) -> Quantity:  # a member's motion at the input's d degrees, a belt link's signed
        q = train.motion(m, d * deg)
        return q if signs.get(m, 1) > 0 else Quantity(-q.value, q.dim)

    first = train.slide(lifts[0])
    if over is None and first is not None:  # the rest of the slide's range, up (else down)
        over = (first.hi - first.at if first.hi > first.at + 1e-9 else first.lo - first.at) * mm
    if over is None:
        raise _bad("turns of a lead-screw train needs over=: the stroke, a length (over=60*mm), or the screw's turn",
                   source)
    if isinstance(over, Quantity) and over.dim == "length":
        over = train.input_for(lifts[0], over).value * signs.get(lifts[0], 1) * deg
    span = _span(over, 360.0, source)
    for m in lifts:
        slide = train.slide(m)
        why = None if slide is None else slide.outside(slide.at + motion(m, span).value,
                                                         f"turns over: {short_name(m)} at")
        if why is not None:
            raise _bad(why, source)
    # R1: a slide link's drag chains roll at half its member's travel (`Slide(chains=)`), swept against still parts
    # and against the member and the parts it carries
    chains = tuple((c, m) for m in lifts if train.slide(m) is not None for c in train.slide(m).chains)
    translating = tuple(lifts) + tuple(part for part, member in train.carried if member in lifts)
    chained = tuple((c, p) for c, m in chains for p in (m, *(part for part, member in train.carried if member is m))
                    if p not in _leaves(train.rides))
    translating += tuple(c for c, _ in chains)
    gears = [link for link in train.links if train.kind(link.b) not in ("lift", "belt")]
    rest = tuple((link.a, link.b) for link in gears)
    n = STROKE_STEPS if steps is None else _steps(steps, source)
    # a belt's pulley (G2b) is a solid of revolution: its turn changes nothing, so it is left still and its pairs
    # bisect as still ones (unless a part is carried on it, or it is a gear link's member, which its turn moves)
    still_pulleys = (set(train.belt_pulleys()) - {member for _, member in train.carried}
                     - {m for pair in rest for m in pair})

    def at(t: float):
        d = t * span
        moves = tuple((m, train.kind(m), _spin(train.kind(m), motion(m, d), train.driver(m), train.along(m),
                                               m.owner))
                      for m in train.members if m not in still_pulleys)
        spins = {m: s for m, _, s in moves}
        held = tuple((part, _follow(spins[member], member)) for part, member in train.carried)
        halves = tuple((c, Roll(tuple(v / 2 for v in spins[m].vector), frame=spins[m].frame)) for c, m in chains)
        label = f"{short_name(train.input)} {_signed(d)}deg" + "".join(
            f" ({short_name(m)} {_signed(motion(m, d).value, '.4g')}mm)" for m in lifts)
        return label, tuple((m, s) for m, _, s in moves) + held + halves

    # the bisection's bound: the most any unit translates, a nut or a rack (and the parts each carries)
    stroke = max(abs(motion(m, span).value) for m in train.members if train.kind(m) != "turn")
    # a screw turns in place inside its nut and the carriage's clearance: never swept against them; every other
    # member (a gear, a pulley on the screw's end) is, at the samples, as it turns
    ridden = train.rides + tuple(dict.fromkeys(d for d in (train.driver(m) for m in lifts) if d is not None))
    # batch 6 (T10 review I2): each loop against the rides and the screws too, which only the carriage touches
    chained += tuple((c, r) for c, _ in chains for r in dict.fromkeys(_leaves(ridden)))
    slack = min((slack_for(pair_relation(link.pair)[3]).value for link in gears), default=0.0) * mm
    sweep = _stroke(assembly, translating, rest, at, n, stroke, extra + chained, ridden, label_name, source,
                    slack=slack, along=tuple(_along(link.pair) for link in gears),
                    engaged=tuple(_engaged(link.pair) for link in gears),
                    slide=first if len(lifts) == 1 else None)
    return dataclasses.replace(sweep, named=_named(extra)) if chained else sweep


def _swing_turns(assembly, swing, followers, steps, also, name, source) -> RigidSweep:
    """`turns_ok(self, swing)` or `turns_ok(self, [swing, follower, ...])` (G2b): the swing's part and carried parts turned
    from its range's low end to its high, each follower solved at each sample (the kernel), against every still unit
    (`_units`) but the rides; a follower never against what it rides on. Continuous: the kernel bounds the bisection by
    the moving parts' farthest reach from the axis. W1: a cable (or a belt) the swing moves a holder of is re-solved
    at every step, swept as at a stroke (`_belt_pairs`); a cable's bound its swung ends' reach plus 2R, or its
    motion measured between two poses when larger (W1 review fixes: `kernel.measure._swing_stroke`, `_cable_motion`)."""
    moving = tuple(swing.moving)
    lifted = tuple(p for f in followers for p in f.moving)
    _children(assembly, moving, "swing", source, motion=swing)
    for f in followers:  # A1: each follower on its own export, never on its swing's
        _children(assembly, tuple(f.moving), "follower", source, motion=f)
    for f in followers:
        if f.rides_on is not swing.part:
            raise _bad(f"turns: the follower {short_name(f.part)} rides on {short_name(f.rides_on)}, not the swing's "
                       f"part {short_name(swing.part)}", source)
    n = STROKE_STEPS if steps is None else _steps(steps, source)
    lo, hi = swing.lo, swing.hi

    def at(t: float):
        a = lo + t * (hi - lo)
        move = swing.rotate(a)
        return swing.label(round(a, 6)), tuple((m, move) for m in moving)

    ts = tuple(k / n for k in range(n + 1))
    belts = _moving_belts(assembly, moving + lifted)  # W1: a cable (or a belt) on the swing's parts, re-solved
    still = tuple(c for c in _still(assembly, moving + lifted, swing.rides) if c not in belts)
    moving, lifted, ridden = _leaves(moving), _leaves(lifted), _leaves(swing.rides)  # A1: a sub-assembly's parts
    pairs = tuple((m, s) for m in moving for s in still) + _belt_pairs(assembly, belts, swing.rides)
    # a follower rides only on its swing's part: it is swept against the swing's rides too (a pen's sleeve beside the
    # servo whose spline the horn sits on)
    pairs += tuple((m, s) for f in followers for m in _leaves(f.moving) for s in still + ridden + moving
                   if s is not f.rides_on)
    extra = _also(also, assembly, source, set(moving + lifted))
    pairs += extra
    if not pairs:
        raise _bad("turns: nothing still to sweep the swing against", source)
    return RigidSweep(steps=tuple(at(t) for t in ts), pairs=pairs, between=at, ts=ts, stroke=0.0, fix=SWING_FIX,
                      source=source, swing=(swing.about, hi - lo, moving), followers=tuple(followers), belts=belts,
                      named=own_axis(assembly, swing) + _named(extra),
                      name=name if name is not None else f"turns({short_name(swing.part)})")


LINKAGE_STEPS = 12  # a linkage's samples over its range (both ends: 13); the kernel bisects between them
LINKAGE_FIX = ("the links meet as it folds: move a link to another layer along the pins, offset the part, or end the "
               "range before they meet (Linkage range=)")


def _linkage_turns(assembly, linkage, steps, also, name, source) -> RigidSweep:
    """`turns_ok(self, linkage)` (the folding chair): every link moved to its solved pose from the range's low end to
    its high, continuous; every pair of units of two links (or a link and a still unit) kept apart, but a pin's bolt
    and the link it turns in (their motion is a turn about the bolt's own axis: checked as built) and a catch's parts
    (`mech.catches_ok` sweeps those, but where they meet); a `rides` pair is swept too but at the pose where it bears
    (`RigidSweep.bears`: the run of touching samples at a range end). A pair side by side along the normal is
    proved apart at once (`kernel.measure`), and the kernel bisects the rest by each link's rate
    (`Linkage.rates`)."""
    ground = (linkage.ground,)
    moving = tuple(linkage.moving)
    _children(assembly, moving + ground, "linkage", source, motion=linkage)
    groups = [(link, _leaves(linkage.members(link))) for link in linkage.links]
    skip = set()
    for pin in linkage.pins:
        for bolt in _leaves(pin.bolts):
            skip |= {(id(bolt), id(u)) for u in _leaves(linkage.members(pin.b))}
    for x, y in tuple(p for c in linkage.catches for p in c.parts):
        for a in _leaves((x,)):
            for b in _leaves((y,)):
                skip |= {(id(a), id(b)), (id(b), id(a))}
    ride = set()  # a rides pair bears at one pose: swept everywhere else (`RigidSweep.bears`)
    for x, y in linkage.rides:
        for a in _leaves((x,)):
            for b in _leaves((y,)):
                ride |= {(id(a), id(b)), (id(b), id(a))}
    pairs = []
    for i, (la, ua) in enumerate(groups):
        for lb, ub in groups[i + 1:]:
            pairs += [(a, b) for a in ua for b in ub if (id(a), id(b)) not in skip and (id(b), id(a)) not in skip]
    every = {id(u) for _, units in groups for u in units}
    still = tuple(c for c in _units(assembly) if id(c) not in every)
    pairs += [(m, c) for m in _leaves(moving) for c in still if (id(m), id(c)) not in skip]
    pairs += list(_also(also, assembly, source, set(_leaves(moving))))
    if not pairs:
        raise _bad("turns: a linkage with nothing to sweep its links against", source)
    bears = tuple(i for i, (a, b) in enumerate(pairs) if (id(a), id(b)) in ride)
    return linkage_sweep(assembly, linkage, pairs, linkage.lo, linkage.hi, steps, source,
                         name if name is not None else f"turns({linkage.name})", bears=bears)


def linkage_sweep(assembly, linkage, pairs, lo: float, hi: float, steps, source, name: str,
                  bears=()) -> RigidSweep:
    """`pairs` kept apart as `linkage` moves from drive `lo` to `hi` (deg, within its range), continuous: `steps`
    samples (default `LINKAGE_STEPS`), the kernel bisecting between them by each link's rate (`Linkage.rates`, read
    over the whole range, scaled to this stretch of it). `bears`: the indices of pairs that touch at a range end
    (`RigidSweep.bears`)."""
    n = LINKAGE_STEPS if steps is None else _steps(steps, source)

    def at(t: float):
        a = lo + t * (hi - lo)
        return linkage.label(round(a, 6)), linkage.moves(a)

    ts = tuple(k / n for k in range(n + 1))
    rates = linkage.rates()
    part = (hi - lo) / (linkage.hi - linkage.lo)
    bound = tuple((_leaves(linkage.members(link)), rates[id(link)][0] * part, rates[id(link)][1] * part)
                  for link in linkage.links if link is not linkage.ground)
    return RigidSweep(steps=tuple(at(t) for t in ts), pairs=tuple(pairs), between=at, ts=ts, stroke=1.0,
                      fix=LINKAGE_FIX, source=source, planar=(linkage.origin, linkage.n, linkage.frame, bound),
                      named=own_axis(assembly, linkage), bears=bears, name=name)


def _relative(a, b, slides, deform) -> frozenset:
    """The slides along which `a` and `b` move apart (G2b): those that move one and not the other; a belt also
    deforms along each slide that moves some of its wraps and clamps but not all (`deform`); a drag chain's loop (R1,
    `Slide(chains=)`) moves at half its slide's speed, so apart from that slide's parts as well as from still ones."""
    def moved(p):
        return frozenset(k for k, s in enumerate(slides)
                         if p in _leaves(s.moving) or p in s.chains or (p in deform and k in deform[p][0]))

    def bent(p):
        return deform[p][1] if p in deform else frozenset()

    halves = frozenset(k for k, s in enumerate(slides) for p, q in ((a, b), (b, a))
                       if p in s.chains and q in _leaves(s.moving))
    return (moved(a) ^ moved(b)) | bent(a) | bent(b) | halves


def _cable_deform(cable, slides) -> tuple:
    """`(rigid, bend)` of a cable (W1) over `slides`: the slides that move all its waypoints (its ends' and clips'
    parts; a chain's fixed bracket with the chain, its moving one with the chain or the chain's own slide), and those
    that move some but not all."""
    from aicad.core.part import port_origin

    def moved(s):
        leaves = {id(p) for p in (*_leaves(s.moving), *_assemblies(s.moving))}
        out = []
        for p in cable.stops:
            holder = port_origin(p).owner
            out.append(id(holder) in leaves or any(id(a) in leaves for a in _owners(holder)))
        for c in cable.chains:
            rigid = id(c) in leaves or any(id(a) in leaves for a in _owners(c))
            out += [rigid, rigid or any(c is x for x in s.chains)]
        return out

    rigid = frozenset(k for k, s in enumerate(slides) if all(moved(s)))
    bend = frozenset(k for k, s in enumerate(slides) if any(moved(s))) - rigid
    return rigid, bend


def _owners(part) -> list:
    out, p = [], part.owner
    while p is not None:
        out.append(p)
        p = p.owner
    return out


class _Grid:
    """Several slides' box (G2b Task 9 fix round 1, overriding Decision 31's lines at a fixed spacing; R1: N slides;
    batch 5, overriding Decision 29; batch 6: two slides too): `slides` the slides that move a class of pairs apart,
    in the list's order, a pair swept continuously along each of them in turn on lines of the others that the kernel
    picks for it from its boxes, with where each is built among them (`kernel.measure._grid_sweep`). `line(k, ps)`:
    `slides[k]`'s whole range, each other slide of the class at its position in `ps` (mm along it, in order), the
    slides of `others` where they are built: a continuous stroke `(at, ts, span)` of `n` steps, its labels naming
    the slides in the list's order. `bent[i]`: the belts that `slides[i]` bends (some of their wraps and clamps'
    owners move with it, not all); `rigid[i]`: the belts it moves whole (every wrap and clamp's owner moves with it),
    which it moves as it moves a part. `skip`: the indices of the slides the class's pairs ride along
    (`Slide(rides=)`), not swept along but on lines of."""

    def __init__(self, slides, n: int, bent=(), rigid=(), others=(), skip=()):
        self.slides, self.n, self.skip = tuple(slides), n, tuple(skip)
        self.bent = tuple(tuple(b) for b in bent) or tuple(() for _ in self.slides)
        self.rigid = tuple(tuple(r) for r in rigid) or tuple(() for _ in self.slides)
        self.others = tuple(others)

    def moves(self, part, i: int) -> float:
        """How fast `slides[i]` moves `part`, per mm of its own travel: 1 for a part it moves (a pattern: any of its
        instances; a belt it moves whole: G2b final fixes), 0.5 for a drag chain's loop on it (R1), else 0."""
        slide = self.slides[i]
        if any(part is b for b in self.rigid[i]):
            return 1.0
        if part in slide.chains:
            return 0.5
        items = part.instances if isinstance(part, PartPattern) else (part,)
        return 1.0 if any(p in _leaves(slide.moving) for p in items) else 0.0

    def line(self, k: int, ps):
        ps = tuple(ps) if isinstance(ps, (tuple, list)) else (ps,)
        along, slides = self.slides[k], (*self.slides, *self.others)  # named in the list's order, the others after
        movers = _movers(slides)

        def at(t: float):
            return _grid_step(slides, (*ps[:k], along.lo + t * (along.hi - along.lo), *ps[k:],
                                       *(o.at for o in self.others)), movers)

        return at, tuple(j / self.n for j in range(self.n + 1)), along.hi - along.lo


class _Together(Slide):
    """Final review M7: slides along one line (in one assembly's axes) that move one part together, neither carrying
    the other's part (a dual-drive gantry's two screws), or one slide given twice: one axis. Its position is the
    first's; each other moves to its own `at` plus its offset (counted the other way when it runs along -v), over the
    positions all of them reach (their ranges' overlap), every part of all of them moved once, by the first's shift.
    Batch 7 swept them over the sum of their ranges (each slide's travel added: 60mm on a +/-40mm gantry)."""

    def __init__(self, members, senses):  # never Slide's own: its fields are its members'
        first = members[0]
        self.members, self.senses = tuple(members), tuple(senses)
        self.part, self.vector, self.at = first.part, first.vector, first.at
        offs = [sorted((s * (m.lo - m.at), s * (m.hi - m.at))) for m, s in zip(members, senses)]
        self.lo, self.hi = first.at + max(o[0] for o in offs), first.at + min(o[1] for o in offs)
        self.carried = tuple(dict.fromkeys(p for m in members for p in m.moving if p is not first.part))
        self.rides = tuple(dict.fromkeys(r for m in members for r in m.rides))
        self.chains = tuple(dict.fromkeys(c for m in members for c in m.chains))

    def __repr__(self) -> str:
        return f"Slide({self.words}, {self.lo:g} to {self.hi:g}mm)"

    @property
    def words(self) -> str:
        return _listed(list(dict.fromkeys(short_name(m.part) for m in self.members))) + " together"

    def label(self, position: float) -> str:
        """Each member's part at its position, a part two of them move named once (at the first's)."""
        named = {}
        for m, s in zip(self.members, self.senses):
            named.setdefault(id(m.part), m.label(round(m.at + s * (position - self.at), 6)))
        return ", ".join(named.values())

    def ride_pairs(self) -> set:
        """Each member's moving parts against its own rides (a carriage on its own rail, not the other's)."""
        return {(id(p), id(r)) for m in self.members for p in _leaves(m.moving) for r in _leaves(m.rides)}


def _carries(a, b) -> bool:
    """Whether slide `a` moves slide `b`'s part (a stacked stage: b's carriage on a's)."""
    moved = {id(p) for p in _leaves(a.moving)}
    return all(id(p) in moved for p in _leaves((b.part,)))


def _together(a, b) -> int:
    """Final review M7: `a` and `b` as one axis: 0 when not (no part moved by both, one carrying the other's part, or
    not along one line in their assembly's axes: square slides of one part add, a 2D stage), else the sense of b
    along a (1, or -1 when it runs the other way). A slide given twice is 1. Two in different assemblies' axes are
    never merged here (their world directions are the kernel's): the kernel refuses them along one line
    (`kernel.measure._once`), so their ranges are never summed."""
    if a is b:
        return 1
    if a.frame is not b.frame or _carries(a, b) != _carries(b, a):
        return 0
    if not {id(p) for p in _leaves(a.moving)} & {id(p) for p in _leaves(b.moving)}:
        return 0
    dot = sum(p * q for p, q in zip(a.vector, b.vector))
    return (1 if dot > 0 else -1) if 1 - abs(dot) <= 1e-9 else 0


def _as_axes(slides) -> list:
    """The slides as the axes they move along (final review M7): those moving one part together (`_together`), and a
    slide given twice, one `_Together` (the first's place in the list); the others as given."""
    groups: list = []
    for s in slides:
        home = next((g for g in groups if any(_together(t, s) for t in g)), None)
        if home is None:
            groups.append([s])
        elif not any(s is t for t in home):
            home.append(s)
    return [g[0] if len(g) == 1 else _Together(g, [_together(g[0], m) for m in g]) for g in groups]


def _slide_name(slide) -> str:
    return slide.words if isinstance(slide, _Together) else short_name(slide.part)


def _grid_turns(assembly, slides, steps, also, name, source, allow=()) -> Swept:
    """`turns_ok(self, [slide_x, slide_y, ...])` (G2b Decision 31, its rectangle overridden by fix round 1; R1: any
    number of slides; batch 5; batch 6: two slides too): each pair swept along the motion it has relative to the
    other: one slide's line (the others where they are built), or, moved by several, along each of them in turn over
    its whole range, on the product of the others' lines that the kernel picks for that pair from its boxes (`_Grid`:
    along each slide, spaced under the two parts' combined width across it, over the band where their boxes meet)
    with where each is built among them. So no sweep of some of the slides (one alone, or a pair in either order)
    finds what this passes, and the list's order changes only which failure is named first (batch 5 overrode
    Decision 29's last slide on the product of the others' lines, batch 6 G2b's second slide on the first's lines
    alone, rides left out wholesale: each missed what a sweep of one of the slides found, and changed with the list's
    order). A ride is its own slide's (as `turns_ok(self, slide)` reads it): the pair is left out along the slides it
    rides on and swept along the others. `also` pairs join the class of their own relative motion, swept along every
    slide that moves them apart, a ride's too (batch 6, B5-I1: they asked for it). `allow` (R1): (cutter, part,
    depth) pairs whose cutter may enter the part up to `depth`. A pair with a cable some slide of its class bends
    is proved over the class's whole box instead of on lines (W1 review fix: `kernel.measure._cable_box`): a cable
    is no belt, and its shape between the lines is none of theirs."""
    for s in slides:
        _children(assembly, (*s.moving, *s.chains), "slide", source, motion=s)
    label = name if name is not None else f"turns({', '.join(short_name(s.part) for s in slides)})"
    slides = _as_axes(slides)  # final review M7: a dual-drive gantry's two slides, a slide given twice: one axis
    if len(slides) == 1 and not isinstance(slides[0], _Together):
        return _slide_turns(assembly, slides[0], steps, None, also, label, source, allow)
    # A1: a sub-assembly's parts; R1: a slide's drag chains, whose loop rolls at half its travel
    moving = tuple(dict.fromkeys(p for s in slides for p in (*_leaves(s.moving), *s.chains)))
    # batch 6 (T10 review I2): a slide's drag chain rides on none of its rides (the carriage does, not its loop)
    ridden = [s.ride_pairs() if isinstance(s, _Together) else
              {(id(m), id(r)) for m in _leaves(s.moving) for r in _leaves(s.rides)} for s in slides]
    units = _units(assembly)
    belts = [c for c in units if _deformable(c)]
    deform = {}
    for belt in belts:
        if _is_cable(belt):  # W1: a chain's moving bracket goes with its slide, its fixed one with the chain
            deform[belt] = _cable_deform(belt, slides)
            continue
        own = (*belt.wrap_parts, *_leaves(belt.clamp_owners))  # R1 batch 9: the parts holding its clamps
        rigid = frozenset(k for k, s in enumerate(slides) if all(p in _leaves(s.moving) for p in own))
        bend = frozenset(k for k, s in enumerate(slides) if any(p in _leaves(s.moving) for p in own)) - rigid
        deform[belt] = (rigid, bend)
    n = STROKE_STEPS if steps is None else _steps(steps, source)
    extra = _also(also, assembly, source, set(moving))
    asked = {frozenset((id(a), id(b))) for a, b in extra}
    children = list(units)
    sat = {id(x): {id(p) for p in _sits_on(x, assembly)} for x in children if _deformable(x)}
    classes: dict = {}
    for i, a in enumerate(children):
        for b in children[i + 1:]:
            if any(_deformable(x) and (id(y) in sat[id(x)] or (_is_cable(x) and _is_cable(y)))
                   for x, y in ((a, b), (b, a))):
                continue
            if frozenset((id(a), id(b))) in asked:  # also=: its own class, below, along every slide that moves it
                continue
            rel = _relative(a, b, slides, deform)
            # batch 5: a ride is its own slide's (as `turns_ok(self, slide)` reads it): the pair is left out along the
            # slides it rides on, and swept along the others (z plunging a part x carries into what x rides on)
            riding = frozenset(k for k in rel if (id(a), id(b)) in ridden[k] or (id(b), id(a)) in ridden[k])
            if rel and riding != rel:
                first = a if (a in moving or a in deform) else b
                classes.setdefault((rel, riding), []).append((first, b if first is a else a))
    for a, b in extra:
        rel = _relative(a, b, slides, deform)
        if not rel:
            raise _bad(f"turns also: {short_name(a)} and {short_name(b)} move together with these slides, so the "
                       f"sweep would never move them apart", source)
        got = classes.setdefault((rel, frozenset()), [])
        if not any((a, b) == p or (b, a) == p for p in got):
            got.append((a, b))
    sweeps, what = [], []
    for rel, riding in sorted(classes, key=lambda key: (sorted(key[0]), sorted(key[1]))):
        pairs, pressed = _set_apart(tuple(classes[(rel, riding)]))  # W3: a switch's actuator's pairs, set apart
        # W3 fix batch 9 (M4): a belt paired only with an actuator is re-solved too, if the kernel sweeps that pair
        belts_here = tuple(b for b in belts if any(b in p for p in (*pairs, *pressed)))
        if len(rel) > 1:
            ks = sorted(rel)
            grid = _Grid(tuple(slides[k] for k in ks), n,
                         bent=tuple(tuple(b for b in belts if k in deform[b][1]) for k in ks),
                         rigid=tuple(tuple(b for b in belts if k in deform[b][0]) for k in ks),
                         others=tuple(slides[k] for k in range(len(slides)) if k not in rel),
                         skip=tuple(i for i, k in enumerate(ks) if k in riding))
            sweeps.append(RigidSweep(steps=(), pairs=pairs, grid=grid, fix=STROKE_FIX, source=source,
                                     belts=belts_here, name=name, allow=allow, pressed=pressed))  # no one slide
            words = "over the rectangle" if len(slides) == 2 else \
                f"over {_listed([_slide_name(slides[k]) for k in ks])}"
            if riding:
                alone = [_slide_name(slides[k]) for k in ks if k not in riding]
                words += (f" (riding on {_listed([_slide_name(slides[k]) for k in sorted(riding)])}'s rides: "
                          f"along {_listed(alone)} alone)")
            what.append(words)
            continue
        k = next(iter(rel))
        at, ts, span = _line(slides[k], tuple(o for j, o in enumerate(slides) if j != k), n)
        # W1 fix batch 3 (Task 9 review minor 5): the pass names as re-solved only the cables this slide bends
        bent = tuple(b for b in belts_here if not _is_cable(b) or k in deform[b][1])
        sweeps.append(RigidSweep(steps=tuple(at(t) for t in ts), pairs=pairs, between=at, ts=ts, stroke=span,
                                 fix=STROKE_FIX, source=source, belts=belts_here, name=name, allow=allow, bent=bent,
                                 pressed=pressed, slide=slides[k], straight=True))
        what.append(f"along {_slide_name(slides[k])}")
    if not sweeps:
        raise _bad("turns: nothing to sweep: no two children move apart with these slides", source)
    return Swept(sweeps=tuple(sweeps), what=tuple(what), source=source, named=_named(extra) + _allowed_parts(allow),
                 allow=allow, name=label)


def _movers(slides) -> tuple:
    """Each slide's `(units it moves, drag chains it rolls)` for `_moves_at` (W3 speed pass: read once per line, not
    per pose: the parts a slide moves are the same at every position). R1 batch 9 (W1 feasibility): a moved
    sub-assembly and those below it too, as `Slide.to()` keys them (a port on an assembly itself stayed where it was
    built, 150mm off)."""
    return tuple(((*_leaves(s.moving), *_assemblies(s.moving)), tuple(s.chains)) for s in slides)


def _moves_at(slides, positions, movers=None) -> dict:
    """Each moving unit's motion with the slides at `positions` (mm), by id: the sum of the slides that move it (A1:
    of those in one frame; slides of two sub-assemblies, whose axes differ, composed); a drag chain's loop half its
    slide's (R1). A slide that moves a sub-assembly moves each of its units (`_leaves`, as `_relative` reads it), so
    a unit with a slide of its own inside it (an axis' carriage on a gantry) is moved by both (R1 Task 10: the kernel
    gives a unit's own motion precedence over its sub-assembly's, so a sub-assembly's alone dropped the gantry's)."""
    from aicad.checks import Composed, sum_shifts

    out = {}
    for s, p, (members, chains) in zip(slides, positions, _movers(slides) if movers is None else movers):
        shift = s.shift(p)
        for m in members:
            out.setdefault(id(m), (m, []))[1].append(shift)
        for c in chains:
            out.setdefault(id(c), (c, []))[1].append(s.half(p))
    moves = {}
    for key, (m, shifts) in out.items():
        parts = sum_shifts(shifts)
        moves[key] = (m, parts[0] if len(parts) == 1 else Composed(parts))
    return moves


def _grid_step(slides, positions, movers=None):
    moves = _moves_at(slides, positions, movers)
    label = ", ".join(s.label(round(p, 6)) for s, p in zip(slides, positions))
    return label, tuple(moves.values())


def _line(s, others, n: int):
    """One slide's whole range, the others where they are built: `(at, ts, span)`."""
    movers = _movers((s, *others))

    def at(t: float):
        return _grid_step((s, *others), (s.lo + t * (s.hi - s.lo), *(o.at for o in others)), movers)

    return at, tuple(k / n for k in range(n + 1)), s.hi - s.lo


@declares
def turns_ok(first, second, mesh=None, *, sun=None, planets=None, ring=None, crank=None, steps=None, over=None,
          also=None, allow=None, name: str | None = None) -> RigidSweep | Swept:
    """The gears turn (spec §2.6, G2a §3.4), by rigid transforms of the evaluated solids, never a rebuild:
    `turns_ok(self, gb, sun=, planets=, ring=)` a planetary (G1); `turns_ok(a, b, mesh)` a pair (a `Mesh` of gears or
    a rack, a `WormPair`: a the worm) over one mesh period of a (a tooth; a rack's pitch; a worm's lead) at
    `steps` samples; `turns_ok(self, train)` a `Train`, every link at once over `train.period` (the longest link's),
    `also=[(self.x, self.y)]` adding pairs to keep apart (a rack passing the worm, a carried carriage passing a
    rail), each with a part that moves. The sweep starts where the members are placed. `over` may be negative: the
    other way; given, it is sampled at both ends, steps + 1 samples (a stroke: over=train.input_for(self.rack,
    80*mm) from the stroke's start); the default period is sampled `steps` times, its end being its start (a
    planetary's `over` keeps G1's `steps` samples). A touch is `gear-interference` at the first step, naming it and
    the pair; a pair or link farther apart than in mesh (its flank gap + 0.25·module) is `gear-mesh-gap`: out of
    mesh, a rack run off its end. `steps` defaults to 5 for gears.

    A stroke (D1 spec §4): `turns_ok(self, slide)` a `mech.Slide` over its whole range (`over=` a length: from where
    it is built, that far); `turns_ok(self, train, over=60*mm)` a train with a lead screw over its nut's change (or
    `over=` the screw's turn, an angle). Both are continuous: `steps` (default 10) samples, both ends, and between
    them the kernel bisects translating parts until proved apart (a turning gear or pulley: at the samples, a
    contact bisected back to where it starts); a part the stroke runs into fails, naming where they first meet, to
    0.1mm (a plain failed check, no code), and a still part touching a moving one as built is named for
    `carried=`. A `Slide`'s positions keep to its range.

    `turns_ok(self, [slide_x, slide_y])` (G2b): each pair along the motion it has relative to the other, the inside of
    the rectangle along lines; any number of slides (R1: `turns_ok(self, [x, y, z])`, the box: square to each other, or
    along one line, two carriages on one rail swept along their relative travel; two slides of one part along one
    line, neither carrying the other (a dual-drive gantry's two screws), or a slide given twice, one axis over the
    positions both reach, declared in one assembly's axes (from two, refused: give the one that carries it; covers
    takes that one slide alone); a list of one slide is that slide);
    `turns_ok(self, swing)` or
    `turns_ok(self, [swing, follower])`: a swing over its range, each follower solved at each sample, its travel
    reported. `allow=[(self.cutter, self.spoilboard, 2*mm)]` (R1, slides only): the cutter may enter that part up to
    the depth along its `tip` port's direction (a sacrificial spoilboard; a part pattern or a sub-assembly: each of its
    parts); every other contact is a collision.

    A sub-assembly's exported motion (`self.x.travel`, a motion port: A1) is swept from here as any motion, its parts
    moved in their own assembly's axes; a list takes them too."""
    source = caller_source()
    from aicad.kits.mech.swing import Follower, Swing

    second = ([motion_of(i, "turns", source) for i in second] if isinstance(second, (list, tuple))
              else motion_of(second, "turns", source))
    if isinstance(second, list) and len(second) == 1 and isinstance(second[0], Slide):
        second = second[0]  # batch 7 (m1): a list of one slide is that slide, turns_ok(self, slide)

    if allow is not None and not (isinstance(second, Slide) or (isinstance(second, (list, tuple)) and all(
            isinstance(i, Slide) for i in second))):
        raise _bad("turns allow= is for slides (a cutter entering a spoilboard as the axes move): "
                   "mech.turns_ok(self, [x, y, z], allow=[(self.cutter, self.spoilboard, 2*mm)])", source)
    for what, value in (("mesh", mesh), ("crank", crank), ("sun", sun), ("planets", planets), ("ring", ring),
                        ("over", over)):
        if value is not None and isinstance(second, Swing):
            raise _bad(f"turns of a swing takes no {what}: it sweeps the swing's whole range (Swing range=), "
                       f"mech.turns_ok(self, swing) or mech.turns_ok(self, [swing, follower])", source)
    from aicad.kits.mech.linkage import Linkage

    if isinstance(second, Linkage):
        for what, value in (("mesh", mesh), ("crank", crank), ("sun", sun), ("planets", planets), ("ring", ring),
                            ("over", over), ("allow", allow)):
            if value is not None:
                raise _bad(f"turns of a linkage takes no {what}: it sweeps the whole range (Linkage range=), "
                           f"mech.turns_ok(self, linkage)", source)
        return _linkage_turns(first, second, steps, also, name, source)
    if isinstance(second, Swing):
        second = [second]
    if isinstance(second, (list, tuple)):  # G2b: two slides, or a swing and its followers
        for what, value in (("mesh", mesh), ("crank", crank), ("sun", sun), ("planets", planets), ("ring", ring),
                            ("over", over)):
            if value is not None:
                raise _bad(f"turns of a list takes no {what}: mech.turns_ok(self, [slide_x, slide_y]) or "
                           f"mech.turns_ok(self, [swing, follower])", source)
        items = list(second)
        if len(items) >= 2 and all(isinstance(i, Slide) for i in items):
            return _grid_turns(first, items, steps, also, name, source, _allow(allow, source))
        if items and isinstance(items[0], Swing) and all(isinstance(i, Follower) for i in items[1:]):
            return _swing_turns(first, items[0], items[1:], steps, also, name, source)
        raise _bad(f"turns takes a list of Slides ([slide_x, slide_y, slide_z]) or a Swing and its Followers ([swing, "
                   f"pen]), got {value_text(second)}", source)
    if isinstance(second, Slide):
        for what, value in (("mesh", mesh), ("crank", crank), ("sun", sun), ("planets", planets), ("ring", ring)):
            if value is not None:
                raise _bad(f"turns of a slide takes no {what}: mech.turns_ok(self, slide), over= for a stroke from "
                           f"where it is built", source)
        return _slide_turns(first, second, steps, over, also, name, source, _allow(allow, source))
    if sun is not None or planets is not None or ring is not None or isinstance(second, Planetary):
        for what, value in (("mesh", mesh), ("also", also)):
            if value is not None:
                raise _bad(f"turns of a planetary takes no {what}: mech.turns_ok(self, gb, sun=self.sun, "
                           f"planets=self.planets, ring=self.ring)", source)
        return _planetary_turns(first, second, sun, planets, ring, crank, GEAR_STEPS if steps is None else steps,
                                over, name, source)
    if isinstance(second, Train):
        if mesh is not None:
            raise _bad("turns of a train takes no mesh: each link names its pair, mech.turns_ok(self, train)", source)
        if crank is not None:
            raise _bad("turns of a train takes no crank: it sweeps from the members as placed; give over= for "
                       "how far (train.input_for(member, change))", source)
        return _train_turns(first, second, steps, over, also, name, source)
    for what, value in (("crank", crank), ("also", also)):
        if value is not None:
            raise _bad(f"turns of a pair takes no {what}: it sweeps a from the pair as placed, over= for how far, "
                       f"mech.turns_ok(self.a, self.b, mesh)", source)
    return _pair_turns(first, second, mesh, GEAR_STEPS if steps is None else steps, over, name, source)
