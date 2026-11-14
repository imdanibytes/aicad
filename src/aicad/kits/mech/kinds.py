"""The `mech` motions as `aicad.mechanism.MotionKind`s (engine spec §2.1, E1 plan's amendment (b)): each motion's
`kinematics()` is one of these adapters, and `mech.turns_ok` sweeps through `Mech.sweep`, which reaches the
kind's own builder in `checks` unchanged (`_slide_turns`, `_grid_turns`, `_swing_turns`, `_linkage_turns`,
`_train_turns` and `_lift_turns`, `_pair_turns`, `_planetary_turns`). A gear pair and a planetary are call shapes
of `turns_ok`, not motions: it makes their `MeshKind` and `PlanetaryKind` itself.

The kinds also give each motion's coordinates, bodies and poses (`moves(values)` as the builder's own step at those
values) for the one sampler; later E1 tasks build the sweep from them."""
import math

from aicad.checks import Moved, Roll, Spin, short_name
from aicad.core.graph import bad_check_args as _bad
from aicad.core.units import deg, mm
from aicad.kits.mech.checks import (
    GEAR_STEPS,
    LINKAGE_STEPS,
    STROKE_STEPS,
    _allow,
    _crank_start,
    _follow,
    _grid_turns,
    _label,
    _leaves,
    _linkage_turns,
    _pair_turns,
    _planetary_turns,
    _signed,
    _slide_turns,
    _spin,
    _swing_turns,
    _train_turns,
    _units,
)
from aicad.kits.mech.mesh import planar_motion
from aicad.kits.mech.train import pair_relation
from aicad.mechanism import Body, Coordinate, MechanismError, Rate

ALL = ("mesh", "crank", "sun", "planets", "ring", "over")


def _refuse(given: dict, names, text: str, source) -> None:
    """`turns_ok`'s refusal of the first of `names` given (not None), `text` formatted with it as `what`."""
    for what in names:
        if given.get(what) is not None:
            raise _bad(text.format(what=what), source)


def _pairs(x, y) -> tuple:
    return tuple((a, b) for a in _leaves((x,)) for b in _leaves((y,)))


class _Kind:
    """What every kind shares: itself as its kinematics, the kit's units (`checks._units`), no rides or touching
    pairs, and its label from its moves."""

    word = "motion"

    def __init__(self, motion):
        self.motion = motion

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.motion!r})"

    def kinematics(self):
        return self

    def units(self, assembly) -> tuple:
        return _units(assembly)

    def rides(self) -> tuple:
        return ()

    def touching(self) -> tuple:
        return ()

    def label(self, values) -> str:
        return self.moves(values).label

    def check_args(self, given: dict, source) -> None:
        return None


class SlideKind(_Kind):
    """A `mech.Slide`: one coordinate in mm; its part and carried parts one body, its drag chains another at half."""

    word = "slide"

    def coordinates(self) -> tuple:
        s = self.motion
        return (Coordinate(short_name(s.part), s.lo, s.hi, s.at, "mm", STROKE_STEPS),)

    def bodies(self) -> tuple:
        s = self.motion
        return (Body(_leaves(s.moving), 0),) + ((Body(tuple(s.chains), 0, True),) if s.chains else ())

    def moves(self, values) -> Moved:
        """As `_slide_turns`' step at position p (no range check: `Slide.to` is the user's)."""
        s, (p,) = self.motion, values
        move, half = s.shift(p), s.half(p)
        return Moved(s.label(round(p, 6)), (*((m, move) for m in s.moving), *((c, half) for c in s.chains)), (s,))

    def rates(self) -> tuple:
        return (Rate(0.0, 1.0),) + ((Rate(0.0, 0.5),) if self.motion.chains else ())

    def rides(self) -> tuple:
        return _leaves(self.motion.rides)

    def touching(self) -> tuple:
        s = self.motion
        return tuple((m, r) for m in _leaves(s.moving) for r in _leaves(s.rides))

    def check_args(self, given: dict, source) -> None:
        _refuse(given, ALL[:5], "turns of a slide takes no {what}: mech.turns_ok(self, slide), over= for a stroke "
                "from where it is built", source)

    def sweep(self, assembly, *, others=(), steps=None, over=None, also=None, allow=None, name=None, source=None):
        if others:  # a list of slides (turns_ok has refused any other list)
            return _grid_turns(assembly, [self.motion, *(o.motion for o in others)], steps, also, name, source,
                               _allow(allow, source))
        return _slide_turns(assembly, self.motion, steps, over, also, name, source, _allow(allow, source))


class SwingKind(_Kind):
    """A `mech.Swing`: one coordinate in deg; its part and carried parts one body turning about its axis."""

    word = "swing"

    def coordinates(self) -> tuple:
        s = self.motion
        return (Coordinate(short_name(s.part), s.lo, s.hi, s.at, "deg", STROKE_STEPS),)

    def bodies(self) -> tuple:
        return (Body(_leaves(self.motion.moving), 0),)

    def moves(self, values) -> Moved:
        """As `_swing_turns`' step at angle a."""
        s, (a,) = self.motion, values
        move = s.rotate(a)
        return Moved(s.label(round(a, 6)), tuple((m, move) for m in s.moving), (s,))

    def rates(self) -> tuple:
        return (Rate(1.0, 0.0),)

    def rides(self) -> tuple:
        return _leaves(self.motion.rides)

    def touching(self) -> tuple:
        s = self.motion
        return tuple((m, r) for m in _leaves(s.moving) for r in _leaves(s.rides))

    def check_args(self, given: dict, source) -> None:
        _refuse(given, ALL, "turns of a swing takes no {what}: it sweeps the swing's whole range (Swing range=), "
                "mech.turns_ok(self, swing) or mech.turns_ok(self, [swing, follower])", source)

    def sweep(self, assembly, *, others=(), steps=None, over=None, also=None, allow=None, name=None, source=None):
        return _swing_turns(assembly, self.motion, [o.motion for o in others], steps, also, name, source)


class FollowerKind(_Kind):
    """A `mech.Follower`: no coordinate of its own; one dependent body the kernel solves against its swing at each
    pose, touching what it rides on."""

    word = "follower"

    def coordinates(self) -> tuple:
        return ()

    def bodies(self) -> tuple:
        return (Body(_leaves(self.motion.moving), None, True),)

    def moves(self, values) -> Moved:
        return Moved("", (), (self.motion,))

    def rates(self) -> tuple:
        return (None,)

    def touching(self) -> tuple:
        f = self.motion
        return tuple((m, r) for m in _leaves(f.moving) for r in _leaves((f.rides_on,)))

    def sweep(self, assembly, **_):
        raise MechanismError("a follower is swept with the swing it rides on: mech.turns_ok(self, [swing, follower])")


class LinkageKind(_Kind):
    """A `mech.Linkage`: one coordinate, its drive in deg; a body per moving link, dependent but the one the drive
    turns against the ground."""

    word = "linkage"

    def _links(self) -> tuple:
        return tuple(link for link in self.motion.links if link is not self.motion.ground)

    def coordinates(self) -> tuple:
        lk = self.motion
        return (Coordinate(lk.name, lk.lo, lk.hi, lk.at, "deg", LINKAGE_STEPS),)

    def bodies(self) -> tuple:
        lk = self.motion
        pin = lk.drive
        driven = pin.b if pin.a is lk.ground else pin.a if pin.b is lk.ground else None
        return tuple(Body(_leaves(lk.members(link)), 0, link is not driven) for link in self._links())

    def moves(self, values) -> Moved:
        """As `linkage_sweep`'s step at drive angle a."""
        lk, (a,) = self.motion, values
        return Moved(lk.label(round(a, 6)), lk.moves(a), (lk,))

    def rates(self) -> tuple:
        """`Linkage.rates` (per fraction of the range) per degree of the drive."""
        lk = self.motion
        rates, span = lk.rates(), lk.hi - lk.lo
        return tuple(Rate(math.degrees(rates[id(link)][0]) / span, rates[id(link)][1] / span)
                     for link in self._links())

    def touching(self) -> tuple:
        """A pin's bolts and the link they turn in, a catch's parts, and its `rides` pairs (bearing at a range
        end)."""
        lk = self.motion
        out = [(bolt, u) for pin in lk.pins for bolt in _leaves(pin.bolts) for u in _leaves(lk.members(pin.b))]
        out += [p for c in lk.catches for x, y in c.parts for p in _pairs(x, y)]
        out += [p for x, y in lk.rides for p in _pairs(x, y)]
        return tuple(out)

    def check_args(self, given: dict, source) -> None:
        _refuse(given, (*ALL, "allow"), "turns of a linkage takes no {what}: it sweeps the whole range (Linkage "
                "range=), mech.turns_ok(self, linkage)", source)

    def sweep(self, assembly, *, others=(), steps=None, over=None, also=None, allow=None, name=None, source=None):
        return _linkage_turns(assembly, self.motion, steps, also, name, source)


class TrainKind(_Kind):
    """A `mech.Train`: one coordinate, its input's turn in deg (a gear train's sampled over its period; a lead-screw
    or belt train's over its first nut's slide range, belt signs as `Train` reads them, +1); a body per member with
    the parts it carries, dependent but the input."""

    word = "train"

    @property
    def lifts(self) -> tuple:
        t = self.motion
        return tuple(link.b for link in t.links if t.kind(link.b) in ("lift", "belt"))

    def coordinates(self) -> tuple:
        t, lifts = self.motion, self.lifts
        name = short_name(t.input)
        if not lifts:
            p = t.period.value
            return (Coordinate(name, 0.0, p, 0.0, "deg", GEAR_STEPS, True, p),)
        s = t.slide(lifts[0])
        if s is None:  # a nut on a screw with no slide: one turn (turns needs over=)
            return (Coordinate(name, 0.0, 360.0, 0.0, "deg", STROKE_STEPS),)
        lo, hi = sorted(t.input_for(lifts[0], (end - s.at) * mm).value for end in (s.lo, s.hi))
        return (Coordinate(name, lo, hi, 0.0, "deg", STROKE_STEPS),)

    def _chains(self) -> tuple:
        t = self.motion
        return tuple((c, m) for m in self.lifts if t.slide(m) is not None for c in t.slide(m).chains)

    def bodies(self) -> tuple:
        t = self.motion
        out = tuple(Body(_leaves((m, *(p for p, of in t.carried if of is m))), 0, m is not t.input)
                    for m in t.members)
        chains = tuple(c for c, _ in self._chains())
        return out + ((Body(chains, 0, True),) if chains else ())

    def moves(self, values) -> Moved:
        """As `_train_turns`' step at the input's d degrees, or `_lift_stroke`'s (belts at +1)."""
        t, (d,) = self.motion, values
        if not self.lifts:
            moves = tuple((m, t.kind(m), _spin(t.kind(m), t.motion(m, d * deg))) for m in t.members)
            spins = {m: spin for m, _, spin in moves}
            held = tuple((part, Spin(spins[member].turn, spins[member].shift, carrier=member))
                         for part, member in t.carried)
            return Moved(_label(t.input, d, moves), tuple((m, spin) for m, _, spin in moves) + held, (t,))
        gears = {m for link in t.links if t.kind(link.b) not in ("lift", "belt") for m in (link.a, link.b)}
        still = set(t.belt_pulleys()) - {member for _, member in t.carried} - gears
        moves = tuple((m, t.kind(m), _spin(t.kind(m), t.motion(m, d * deg), t.driver(m), t.along(m), m.owner))
                      for m in t.members if m not in still)
        spins = {m: s for m, _, s in moves}
        held = tuple((part, _follow(spins[member], member)) for part, member in t.carried)
        halves = tuple((c, Roll(tuple(v / 2 for v in spins[m].vector), frame=spins[m].frame))
                       for c, m in self._chains())
        label = f"{short_name(t.input)} {_signed(d)}deg" + "".join(
            f" ({short_name(m)} {_signed(t.motion(m, d * deg).value, '.4g')}mm)" for m in self.lifts)
        return Moved(label, tuple((m, s) for m, _, s in moves) + held + halves, (t,))

    def rates(self) -> tuple:
        t = self.motion

        def rate(m):
            v = abs(t.motion(m, 1 * deg).value)
            return Rate(v, 0.0) if t.kind(m) == "turn" else Rate(0.0, v)

        out = tuple(rate(m) for m in t.members)
        return out + ((Rate(0.0, rate(self._chains()[0][1]).shift / 2),) if self._chains() else ())

    def _ridden(self) -> tuple:
        t = self.motion
        return _leaves((*t.rides, *dict.fromkeys(d for d in (t.driver(m) for m in self.lifts) if d is not None)))

    def rides(self) -> tuple:
        return self._ridden()

    def touching(self) -> tuple:
        t = self.motion
        lifted = _leaves((*self.lifts, *(p for p, of in t.carried if of in self.lifts)))
        return tuple((m, r) for m in lifted for r in self._ridden())

    def check_args(self, given: dict, source) -> None:
        if given.get("mesh") is not None:
            raise _bad("turns of a train takes no mesh: each link names its pair, mech.turns_ok(self, train)", source)
        if given.get("crank") is not None:
            raise _bad("turns of a train takes no crank: it sweeps from the members as placed; give over= for "
                       "how far (train.input_for(member, change))", source)

    def sweep(self, assembly, *, others=(), steps=None, over=None, also=None, allow=None, name=None, source=None):
        return _train_turns(assembly, self.motion, steps, over, also, name, source)


class MeshKind(_Kind):
    """`turns_ok(a, b, mesh)`: a gear, rack or worm pair. One sampled coordinate, a's turn over one mesh period; a
    a body, b dependent on it."""

    word = "pair"

    def __init__(self, a, b, mesh):
        super().__init__(mesh)
        self.a, self.b, self.mesh = a, b, mesh

    def coordinates(self) -> tuple:
        period = pair_relation(self.mesh)[2]
        return (Coordinate(short_name(self.a), 0.0, period, 0.0, "deg", GEAR_STEPS, True, period),)

    def bodies(self) -> tuple:
        return (Body((self.a,), 0), Body((self.b,), 0, True))

    def moves(self, values) -> Moved:
        """As `_pair_turns`' step at a's d degrees."""
        (d,) = values
        kind, factor, _, _ = pair_relation(self.mesh)
        spin = Spin(turn=factor * d) if kind == "turn" else Spin(shift=(factor * math.radians(d), 0.0, 0.0))
        return Moved(_label(self.a, d, ((self.b, kind, spin),)), ((self.a, Spin(turn=d)), (self.b, spin)))

    def rates(self) -> tuple:
        return (None, None)

    def units(self, assembly) -> tuple:
        return (self.a, self.b)

    def check_args(self, given: dict, source) -> None:
        _refuse(given, ("crank", "also"), "turns of a pair takes no {what}: it sweeps a from the pair as placed, "
                "over= for how far, mech.turns_ok(self.a, self.b, mesh)", source)

    def sweep(self, assembly, *, others=(), steps=None, over=None, also=None, allow=None, name=None, source=None):
        return _pair_turns(self.a, self.b, self.mesh, GEAR_STEPS if steps is None else steps, over, name, source)


class PlanetaryKind(_Kind):
    """`turns_ok(self, gb, sun=, planets=, ring=)`: one sampled coordinate, the crank (the carrier's turn) over one
    mesh period from where it is built; the sun and the planets dependent bodies, the ring still."""

    word = "planetary"

    def __init__(self, assembly, gb, sun, planets, ring, crank):
        super().__init__(gb)
        self.assembly, self.gb, self.sun, self.planets, self.ring, self.crank = assembly, gb, sun, planets, ring, crank

    def coordinates(self) -> tuple:
        c0, period = _crank_start(self.assembly, self.crank, None), self.gb.mesh_period.value
        return (Coordinate("crank", c0, c0 + period, c0, "deg", GEAR_STEPS, True, period),)

    def bodies(self) -> tuple:
        return (Body((self.sun,), 0, True), Body(tuple(self.planets.instances), 0, True))

    def moves(self, values) -> Moved:
        """As `_planetary_turns`' step at crank c."""
        (c,), gb = values, self.gb
        c0 = _crank_start(self.assembly, self.crank, None)
        motions = ((self.sun, planar_motion(gb.sun_pose(c0 * deg), gb.sun_pose(c * deg))),)
        motions += tuple((p, planar_motion(p0, p1)) for p, p0, p1 in
                         zip(self.planets.instances, gb.planet_poses(c0 * deg), gb.planet_poses(c * deg)))
        return Moved(f"crank {c:g}deg", motions)

    def rates(self) -> tuple:
        return (None, None)

    def check_args(self, given: dict, source) -> None:
        _refuse(given, ("mesh", "also"), "turns of a planetary takes no {what}: mech.turns_ok(self, gb, "
                "sun=self.sun, planets=self.planets, ring=self.ring)", source)

    def sweep(self, assembly, *, others=(), steps=None, over=None, also=None, allow=None, name=None, source=None):
        return _planetary_turns(assembly, self.gb, self.sun, self.planets, self.ring, self.crank,
                                GEAR_STEPS if steps is None else steps, over, name, source)
