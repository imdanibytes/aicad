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
    yield mech.turns(self, train)                     # every link at once, over one period of the input"""
import math

from aicad.checks import PartDistance, RigidSweep, Spin, check_part, short_name
from aicad.core.graph import ModelError
from aicad.core.part import Part, PartPattern
from aicad.core.units import Quantity, deg, mm, value_text
from aicad.errors import caller_source
from aicad.kits.mech.mesh import Mesh, planar_motion
from aicad.kits.mech.planetary import Planetary
from aicad.kits.mech.spec import GearError
from aicad.kits.mech.train import Train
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
RACK_NORMAL = (0.0, 1.0, 0.0)  # a rack's pitch-line normal in its own frame: its slack's direction


def _bad(message: str, source: str | None) -> ModelError:
    return ModelError(message, code="bad-check-args", source=source)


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


def _relation(pair, source) -> tuple[str, float, float, Quantity]:
    """How b follows a in `pair`: `(kind, factor, period deg of a, module)`: "turn" b's turn per degree of a's
    (an external pair −z_a/z_b, a ring +z_a/z_b, a worm's wheel −h·z1/z2); "travel" a rack's mm per radian of
    a's turn (its pitch radius). The period is one tooth of a (a rack's pitch too), a worm's whole lead."""
    if isinstance(pair, WormPair):
        h = 1.0 if pair.hand == "right" else -1.0
        return "turn", -h * pair.starts / pair.wheel_teeth, 360.0, pair.module
    if isinstance(pair, Mesh):
        period = 360.0 / pair.a.teeth
        if pair.rack:
            return "travel", pair.travel_per_turn.value / (2 * math.pi), period, pair.a.module
        sign = 1.0 if pair.internal else -1.0
        return "turn", sign * pair.a.teeth / pair.b.teeth, period, pair.a.module
    raise GearError(f"turns mesh takes a mech.Mesh (a gear or rack pair) or a mech.WormPair, got {value_text(pair)}",
                    source=source)


def _along(pair) -> tuple | None:
    """The slack's direction in b's own frame: a rack's pitch-line normal; else None (the line of centres)."""
    return RACK_NORMAL if isinstance(pair, Mesh) and pair.rack else None


def _spin(kind: str, factor: float, d: float) -> Spin:
    """The motion of a member whose `factor` is per degree (turn) or per radian (travel) of `d` degrees."""
    return Spin(turn=factor * d) if kind == "turn" else Spin(shift=(factor * math.radians(d), 0.0, 0.0))


def _steps(steps, source) -> int:
    if isinstance(steps, bool) or not isinstance(steps, int) or steps < 1:
        raise _bad(f"turns steps: expected a whole number of steps, at least 1, got {value_text(steps)}", source)
    return steps


def _span(over, period: float, source) -> float:
    span = _angle(over if over is not None else period * deg, "turns over", source).value
    if not (math.isfinite(span) and span > 0):
        raise _bad(f"turns over: expected an angle above 0 like one tooth, got {value_text(over)}", source)
    return span


def _pair_turns(a, b, mesh, steps, over, name, source) -> RigidSweep:
    """`turns(a, b, mesh)`: a turned from its built pose by k·over/steps (default one period), b by the pair's
    relation, each in its own frame (`Spin`), never rebuilt; a touch is `gear-interference`."""
    if mesh is None:
        raise _bad("turns of a pair: give the pair's Mesh or WormPair, mech.turns(self.a, self.b, mesh)", source)
    a, b = check_part(a, "turns a", source), check_part(b, "turns b", source)
    for what, unit in (("a", a), ("b", b)):
        if isinstance(unit, PartPattern):
            raise _bad(f"turns {what}: expected one gear, a child Part, got the pattern {unit.path}", source)
    if a is b:
        raise _bad(f"turns: a and b are both {a.path}; give the two members that mesh", source)
    kind, factor, period, module = _relation(mesh, source)
    steps, span = _steps(steps, source), _span(over, period, source)
    run = []
    for k in range(steps):
        d = k * span / steps
        run.append((f"{short_name(a)} +{d:g}deg", ((a, Spin(turn=d)), (b, _spin(kind, factor, d)))))
    return RigidSweep(steps=tuple(run), pairs=((a, b),), slack=slack_for(module), slack_along=(_along(mesh),),
                      code="gear-interference", fix=PAIR_FIX, source=source,
                      name=name if name is not None else f"turns({short_name(a)}, {short_name(b)})")


def _train_turns(assembly, train, steps, over, name, source) -> RigidSweep:
    """`turns(self, train)`: the input turned by k·over/steps (default the first link's period), every member
    by its own motion (`Spin`), each link's pair checked."""
    if not isinstance(assembly, Part):
        raise _bad(f"turns assembly: expected the assembly whose checks() this is (self), got "
                   f"{value_text(assembly)}", source)
    for m in train.members:
        check_part(m, "turns train member", source)
        if m.owner is not assembly:
            raise _bad(f"turns train: {m.path} is not a direct child of {assembly.path}: a train's members are "
                       f"the assembly's own children", source)
    steps, span = _steps(steps, source), _span(over, train.period.value, source)
    run = []
    for k in range(steps):
        d = k * span / steps
        run.append((f"{short_name(train.input)} +{d:g}deg",
                    tuple((m, _spin(kind, factor, d)) for m, (kind, factor) in train.factors.items())))
    pairs = tuple((link.a, link.b) for link in train.links)
    slack = min(slack_for(m).value for m in train.modules) * mm
    along = tuple(_along(link.pair) for link in train.links)
    return RigidSweep(steps=tuple(run), pairs=pairs, slack=slack, slack_along=along,
                      code="gear-interference", fix=TRAIN_FIX, source=source,
                      name=name if name is not None else f"turns({', '.join(short_name(m) for m in train.members)})")


def turns(first, second, mesh=None, *, sun=None, planets=None, ring=None, crank=None, steps=5, over=None,
          name: str | None = None) -> RigidSweep:
    """The gears turn (spec §2.6, G2a §3.4), by rigid transforms of the evaluated solids, never a rebuild:
    `turns(self, gb, sun=, planets=, ring=)` a planetary (G1); `turns(a, b, mesh)` a pair (a `Mesh` of gears or
    a rack, a `WormPair`: a the worm) over one mesh period of a (a tooth; a rack's pitch; a worm's lead) at
    `steps` samples; `turns(self, train)` a `Train`, every link at once. A touch is `gear-interference` at the
    first step, naming it and the pair."""
    source = caller_source()
    if sun is not None or planets is not None or ring is not None or isinstance(second, Planetary):
        return _planetary_turns(first, second, sun, planets, ring, crank, steps, over, name, source)
    if isinstance(second, Train):
        return _train_turns(first, second, steps, over, name, source)
    return _pair_turns(first, second, mesh, steps, over, name, source)
