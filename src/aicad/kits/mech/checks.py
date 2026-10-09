"""`meshes` and `turns` (G1 spec §2.6): the checks that prove a gearbox works,
for an assembly's `checks()`. Pure Python: each makes a kit declaration
(`aicad.checks.PartDistance`, `RigidSweep`) that the kernel measures on the
evaluated, placed solids.

    def checks(self):
        yield from gb.checks()                                     # analytic: milliseconds
        yield mech.meshes(self.sun, self.planets, gb.sun_planet)   # the measured flank gap is the mesh's, within 0.02mm
        yield mech.meshes(self.planets, self.ring, gb.planet_ring)
        yield mech.turns(self, gb, sun=self.sun, planets=self.planets, ring=self.ring, steps=5)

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

    yield mech.turns(self.a, self.b, mesh)            # a gear, rack or worm pair over one period of a
    train = mech.Train([(drive, self.worm, self.wheel), (rack, self.pinion, self.rack, -90 * deg)],
                       same_shaft=[(self.wheel, self.pinion, 6 * mm)])
    yield mech.turns(self, train)                     # every link at once, over its longest link's period

A pair or a link farther apart at any step than in mesh (its flank gap +
0.25·module, the tip clearance) fails `gear-mesh-gap`: a pinion run off its
rack's end, a wheel placed off its worm. `over` may be negative (the other
way), and a given `over` is sampled at both ends (steps + 1 samples: a
stroke's far end is where a rack runs out); a train sweeps each link's two
members, `also=[(x, y)]` more pairs, and moves the parts it carries
(`Train(..., carried=[(self.carriage, self.rack)])`) with their members."""
import math

from aicad.checks import PartDistance, RigidSweep, Spin, check_part, short_name
from aicad.core.graph import ModelError
from aicad.core.part import Part, PartPattern
from aicad.core.units import Quantity, deg, mm, value_text
from aicad.errors import caller_source
from aicad.kits.mech.mesh import Mesh, planar_motion
from aicad.kits.mech.planetary import Planetary
from aicad.kits.mech.spec import GearError
from aicad.kits.mech.train import Train, order_fault, pair_relation
from aicad.kits.mech.worm import WormPair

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


def meshes(a, b, mesh, *, tol=MESH_TOL, name: str | None = None) -> PartDistance:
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
    _order("meshes", mesh, a, b, source)
    worm = isinstance(mesh, WormPair)
    slack = slack_for(mesh.module if worm else mesh.a.module)
    return PartDistance(a=a, b=b, expected=mesh.flank_gap, tol=tol, slack=slack, slack_along=_along(mesh),
                        code="gear-mesh-gap", fix=WORM_FIX if worm else MESHES_FIX,
                        name=name if name is not None else f"meshes({short_name(a)}, {short_name(b)})", source=source)


def _planetary_turns(assembly, gb, sun, planets, ring, crank, steps, over, name, source) -> RigidSweep:
    """`turns(self, gb, sun=, planets=, ring=)` (G1): from crank c0 (the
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
        raise _bad("turns of a planetary: give sun=, planets= and ring=, as mech.turns(self, gb, sun=self.sun, "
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
                      code="gear-interference", fix=TURNS_FIX, source=source,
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


def _spin(kind: str, amount: Quantity) -> Spin:
    """A member's motion as a `Spin`: a turn (deg) about its own z, or a travel (mm) along its own x."""
    return Spin(turn=amount.value) if kind == "turn" else Spin(shift=(amount.value, 0.0, 0.0))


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
    """`turns(a, b, mesh)`: a turned from its built pose by k·over/steps (`_samples`: default one period), b by the
    pair's relation, each in its own frame (`Spin`), never rebuilt; a touch is `gear-interference`, a pair farther
    apart than in mesh (`_engaged`) `gear-mesh-gap`."""
    if mesh is None:
        raise _bad("turns of a pair: give the pair's Mesh or WormPair, mech.turns(self.a, self.b, mesh)", source)
    a, b = check_part(a, "turns a", source), check_part(b, "turns b", source)
    for what, unit in (("a", a), ("b", b)):
        if isinstance(unit, PartPattern):
            raise _bad(f"turns {what}: expected one gear, a child Part, got the pattern {unit.path}", source)
    if a is b:
        raise _bad(f"turns: a and b are both {a.path}; give the two members that mesh", source)
    kind, factor, period, module = pair_relation(mesh, source)
    _order("turns", mesh, a, b, source)
    steps, span = _steps(steps, source), _span(over, period, source)
    run = []
    for d in _samples(steps, span, over is not None):
        spin = Spin(turn=factor * d) if kind == "turn" else Spin(shift=(factor * math.radians(d), 0.0, 0.0))
        run.append((_label(a, d, ((b, kind, spin),)), ((a, Spin(turn=d)), (b, spin))))
    return RigidSweep(steps=tuple(run), pairs=((a, b),), slack=slack_for(module), slack_along=(_along(mesh),),
                      engaged=(_engaged(mesh),), code="gear-interference", fix=PAIR_FIX, apart_code="gear-mesh-gap",
                      apart_fix=PAIR_APART, source=source,
                      name=name if name is not None else f"turns({short_name(a)}, {short_name(b)})")


def _also(also, assembly, source, moving=None) -> tuple:
    """`also`'s pairs; with `moving` (a train's members and carried parts), each pair must hold one of them, else
    the pair is two still solids and the sweep proves nothing about it (`bad-check-args`, naming `carried=`)."""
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


def _train_turns(assembly, train, steps, over, also, name, source) -> RigidSweep:
    """`turns(self, train)`: the input turned by k·over/steps from where the members are placed (`_samples`:
    default `train.period`, the longest link's), every member by its own motion (`Spin`) and each carried part by
    its member's (`Spin.carrier`), each link's two members checked (and the pairs `also`)."""
    if not isinstance(assembly, Part):
        raise _bad(f"turns assembly: expected the assembly whose checks() this is (self), got "
                   f"{value_text(assembly)}", source)
    for m in train.members + tuple(part for part, _ in train.carried):
        check_part(m, "turns train member", source)
        if m.owner is not assembly:
            raise _bad(f"turns train: {m.path} is not a direct child of {assembly.path}: a train's members and "
                       f"carried parts are the assembly's own children", source)
    moving = set(train.members) | {part for part, _ in train.carried}
    extra = _also(also, assembly, source, moving)
    steps, span = _steps(steps, source), _span(over, train.period.value, source)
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
                      source=source,
                      name=name if name is not None else f"turns({', '.join(short_name(m) for m in train.members)})")


def turns(first, second, mesh=None, *, sun=None, planets=None, ring=None, crank=None, steps=5, over=None,
          also=None, name: str | None = None) -> RigidSweep:
    """The gears turn (spec §2.6, G2a §3.4), by rigid transforms of the evaluated solids, never a rebuild:
    `turns(self, gb, sun=, planets=, ring=)` a planetary (G1); `turns(a, b, mesh)` a pair (a `Mesh` of gears or
    a rack, a `WormPair`: a the worm) over one mesh period of a (a tooth; a rack's pitch; a worm's lead) at
    `steps` samples; `turns(self, train)` a `Train`, every link at once over `train.period` (the longest link's),
    `also=[(self.x, self.y)]` adding pairs to keep apart (a rack passing the worm, a carried carriage passing a
    rail), each with a part that moves. The sweep starts where the members are placed. `over` may be negative: the
    other way; given, it is sampled at both ends, steps + 1 samples (a stroke: over=train.input_for(self.rack,
    80*mm) from the stroke's start); the default period is sampled `steps` times, its end being its start (a
    planetary's `over` keeps G1's `steps` samples). A touch is `gear-interference` at the first step, naming it and
    the pair; a pair or link farther apart than in mesh (its flank gap + 0.25·module) is `gear-mesh-gap`: out of
    mesh, a rack run off its end."""
    source = caller_source()
    if sun is not None or planets is not None or ring is not None or isinstance(second, Planetary):
        for what, value in (("mesh", mesh), ("also", also)):
            if value is not None:
                raise _bad(f"turns of a planetary takes no {what}: mech.turns(self, gb, sun=self.sun, "
                           f"planets=self.planets, ring=self.ring)", source)
        return _planetary_turns(first, second, sun, planets, ring, crank, steps, over, name, source)
    if isinstance(second, Train):
        if mesh is not None:
            raise _bad("turns of a train takes no mesh: each link names its pair, mech.turns(self, train)", source)
        if crank is not None:
            raise _bad("turns of a train takes no crank: it sweeps from the members as placed; give over= for "
                       "how far (train.input_for(member, change))", source)
        return _train_turns(first, second, steps, over, also, name, source)
    for what, value in (("crank", crank), ("also", also)):
        if value is not None:
            raise _bad(f"turns of a pair takes no {what}: it sweeps a from the pair as placed, over= for how far, "
                       f"mech.turns(self.a, self.b, mesh)", source)
    return _pair_turns(first, second, mesh, steps, over, name, source)
