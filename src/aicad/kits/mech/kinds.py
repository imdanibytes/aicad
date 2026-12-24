"""The `mech` motions as `aicad.mechanism.MotionKind`s (engine spec §2.1, E1 plan's amendments (b) and (c)): each
motion's `kinematics()` is one of these adapters, and `mech.turns_ok` sweeps through `Mech.sweep`. A slide, a swing
and its followers, and a linkage give the one builder its data (`sweep_build.build`: their sections, parts, stretch,
rates and terms); a list of slides is the grid's (`checks._grid_turns`); a train, a gear pair and a planetary keep
their own sweeps (`checks._train_turns` and `_lift_turns` with its belt-sign deferral, `_pair_turns`,
`_planetary_turns`: amendment (d)). A gear pair and a planetary are call shapes of `turns_ok`, not motions: it makes
their `MeshKind` and `PlanetaryKind` itself.

Every kind also gives its coordinates, bodies and poses (`moves(values)`: the sweep's own step at those values) for
the one sampler."""
import math

from aicad.checks import Moved, Spin, short_name
from aicad.core.graph import bad_check_args as _bad
from aicad.core.units import deg, require, value_text
from aicad.kits.mech.checks import (
    GEAR_STEPS, LINKAGE_FIX, LINKAGE_STEPS, STROKE_FIX, STROKE_STEPS, SWING_FIX, TRAIN_APART, _allow, _crank_start,
    _grid_turns, _label, _pair_turns, _planetary_turns, _Together, _train_turns, belt_links, grid_axes, lift_span,
    train_lifts, train_step)
from aicad.mechanism.moving import leaf_parts, named_moving, sweep_units
from aicad.kits.mech.mesh import planar_motion
from aicad.mechanism.moving import Exported
from aicad.kits.mech.sweep_build import build, carried, is_tied, mixed, tied
from aicad.kits.mech.train import pair_relation
from aicad.mechanism import Body, Coordinate, MechanismError, Rate

ALL = ("mesh", "crank", "sun", "planets", "ring", "over")
PINS = "aicad.kits.mech.kernel.pin_seats:held"  # a linkage's pins, read by the kernel by name


def _refuse(given: dict, names, text: str, source) -> None:
    """`turns_ok`'s refusal of the first of `names` given (not None), `text` formatted with it as `what`."""
    for what in names:
        if given.get(what) is not None:
            raise _bad(text.format(what=what), source)


def _pairs(x, y) -> tuple:
    return tuple((a, b) for a in leaf_parts((x,)) for b in leaf_parts((y,)))


class _Kind:
    """What every kind shares: itself as its kinematics, the kit's units (`checks.sweep_units`), no rides or touching
    pairs, and its label from its moves."""

    word = "motion"
    posed = False  # E2: whether a consumer may walk its poses itself (`MotionKind.posed`)

    def __init__(self, motion):
        self.motion = motion

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.motion!r})"

    def kinematics(self):
        return self

    @property
    def tie(self):
        """The `mech.tie` its motion follows (W2), else None."""
        return self.motion.tie if isinstance(self.motion, Exported) else None

    @property
    def ties(self) -> tuple:
        """The `mech.tie`s its motion drives (W2), in order."""
        return tuple(self.motion.ties) if isinstance(self.motion, Exported) else ()

    def units(self, assembly) -> tuple:
        return sweep_units(assembly)

    def leaves(self, parts) -> tuple:
        return leaf_parts(parts)

    def base(self) -> tuple:
        """What it moves relative to, which a motion carrying it moves it with (`Mech.parents`): its rides."""
        return self.rides()

    def anchored(self) -> tuple:
        return ()

    def rides(self) -> tuple:
        return ()

    def touching(self) -> tuple:
        return ()

    def bearing(self) -> tuple:
        return ()

    def joints(self) -> tuple:
        return ()

    # the one builder's data (`sweep_build.build`): its pair sections in order (every kind's places "belts", its held
    # bodies' pairs: W2 §2.4), whether a switch's actuator's pairs are set apart (`presses`), whether `also=`'s parts
    # are named, the refusal when there is nothing to sweep
    sections: tuple = ()
    presses = False
    names_also = True
    empty = "turns: nothing to sweep"
    # W2: the clash fix a tied family's line gives when this kind is in it (a cam drive's: valves and pistons over the
    # cycle), else None: the root's own
    tied_fix: str | None = None

    def declared(self) -> tuple:
        """The parts it moves as the motion names them (a sub-assembly as itself: a belt's clamp on it moves)."""
        return ()

    def groups(self) -> tuple:
        return ()

    def chained(self) -> tuple:
        return ()

    def terms(self) -> dict:
        return {}

    def check_parts(self, assembly, others, source) -> None:
        return None

    def stretch(self, over, source) -> tuple:
        """Its coordinate's sweep, `(from, to)`: its range."""
        [c] = self.coordinates()
        return c.lo, c.hi

    def label(self, values) -> str:
        return self.moves(values).label

    def check_args(self, given: dict, source) -> None:
        return None


class SlideKind(_Kind):
    """A `mech.Slide`: one coordinate in mm; its part and carried parts one body, its drag chains another at half."""

    word = "slide"
    posed = True

    def coordinates(self) -> tuple:
        s = self.motion
        return (Coordinate(short_name(s.part), s.lo, s.hi, s.at, "mm", STROKE_STEPS),)

    def bodies(self) -> tuple:
        s = self.motion
        return (Body(leaf_parts(s.moving), 0),) + ((Body(tuple(s.chains), 0, True),) if s.chains else ())

    def moves(self, values) -> Moved:
        """Its part and carried parts at position p, its drag chains at half (no range check: `Slide.to` is the
        user's)."""
        s, (p,) = self.motion, values
        move, half = s.shift(p), s.half(p)
        return Moved(s.label(round(p, 6)), (*((m, move) for m in s.moving), *((c, half) for c in s.chains)), (s,))

    def rates(self) -> tuple:
        return (Rate(0.0, 1.0),) + ((Rate(0.0, 0.5),) if self.motion.chains else ())

    def rides(self) -> tuple:
        return leaf_parts(self.motion.rides)

    def touching(self) -> tuple:
        s = self.motion
        return tuple((m, r) for m in leaf_parts(s.moving) for r in leaf_parts(s.rides))

    def check_args(self, given: dict, source) -> None:
        _refuse(given, ALL[:5], "turns of a slide takes no {what}: mech.turns_ok(self, slide), over= for a stroke "
                "from where it is built", source)

    sections = ("moving_still", "also", "chained", "belts")
    presses = True  # W3: a switch's actuator's pairs, which a trips_ok on this slide owns
    empty = "turns: nothing still to sweep the moving parts against (every other part rides or moves)"

    def declared(self) -> tuple:
        return (*self.motion.moving, *self.motion.chains)

    def check_parts(self, assembly, others, source) -> None:
        s = self.motion
        named_moving(assembly, (*s.moving, *s.chains), "slide", source, motion=s)

    def stretch(self, over, source) -> tuple:
        """Its range, low to high, or from where it is built `over` further (a length, not 0, within the range)."""
        s = self.motion
        if over is None:
            return s.lo, s.hi
        p1 = s.at + require(over, "length", "turns over", source).value
        if p1 == s.at:
            raise _bad(f"turns over: a slide's stroke is a length other than 0 (negative: the other way), got "
                       f"{value_text(over)}", source)
        why = s.outside(p1, f"turns over: {short_name(s.part)} at")
        if why is not None:
            raise _bad(why, source)
        return s.at, p1

    def chained(self) -> tuple:
        """Each drag chain's loop (R1) against its slide's own parts, which it moves apart from, but the rides, and
        against the rides (the carriage touches them by design, the loop none of them)."""
        s = self.motion
        ridden = leaf_parts(s.rides)
        return (tuple((c, m) for c in s.chains for m in leaf_parts(s.moving) if m not in ridden)
                + tuple((c, r) for c in s.chains for r in ridden))

    def terms(self) -> dict:
        return {"fix": STROKE_FIX, "apart_fix": TRAIN_APART, "slide": self.motion}

    def sweep(self, assembly, *, others=(), steps=None, over=None, also=None, allow=None, name=None, source=None):
        if is_tied((self, *others)):  # W2: a tied family, swept along its free coordinates
            return tied(assembly, (self, *others), steps=steps, over=over, also=also, allow=allow, name=name,
                        source=source)
        if others and any(o.word != "slide" for o in others):  # slides, swings and linkages together
            return mixed(assembly, (self, *others), steps=steps, also=also, name=name, source=source)
        if others:  # a list of slides
            allow = _allow(allow, source)
            axes, label = grid_axes(assembly, [self.motion, *(o.motion for o in others)], name, source)
            if len(axes) == 1 and not isinstance(axes[0], _Together):  # one slide (given twice): its own sweep
                return build(assembly, (axes[0].kinematics(),), steps=steps, also=also, allow=allow, name=label,
                             source=source)
            return _grid_turns(assembly, axes, steps, also, label, name, source, allow)
        return build(assembly, (self,), steps=steps, over=over, also=also, allow=_allow(allow, source), name=name,
                     source=source)


class SwingKind(_Kind):
    """A `mech.Swing`: one coordinate in deg; its part and carried parts one body turning about its axis."""

    word = "swing"
    posed = True

    def coordinates(self) -> tuple:
        s = self.motion
        return (Coordinate(short_name(s.part), s.lo, s.hi, s.at, "deg", STROKE_STEPS),)

    def bodies(self) -> tuple:
        return (Body(leaf_parts(self.motion.moving), 0),)

    def moves(self, values) -> Moved:
        """Its part and carried parts turned to angle a (`Swing.rotate`)."""
        s, (a,) = self.motion, values
        move = s.rotate(a)
        return Moved(s.label(round(a, 6)), tuple((m, move) for m in s.moving), (s,))

    def rates(self) -> tuple:
        return (Rate(1.0, 0.0, about=self.motion.about),)

    def rides(self) -> tuple:
        return leaf_parts(self.motion.rides)

    def touching(self) -> tuple:
        s = self.motion
        return tuple((m, r) for m in leaf_parts(s.moving) for r in leaf_parts(s.rides))

    def check_args(self, given: dict, source) -> None:
        _refuse(given, ALL, "turns of a swing takes no {what}: it sweeps the swing's whole range (Swing range=), "
                "mech.turns_ok(self, swing) or mech.turns_ok(self, [swing, follower])", source)

    sections = ("moving_still", "belts", "followers", "also")
    empty = "turns: nothing still to sweep the swing against"

    def declared(self) -> tuple:
        return tuple(self.motion.moving)

    def check_parts(self, assembly, others, source) -> None:
        """Its parts and each follower's, each on its own export (A1); a follower rides on the swing's part."""
        s = self.motion
        named_moving(assembly, tuple(s.moving), "swing", source, motion=s)
        for f in others:
            named_moving(assembly, tuple(f.motion.moving), "follower", source, motion=f.motion)
        for f in others:
            if f.motion.rides_on is not s.part:
                raise _bad(f"turns: the follower {short_name(f.motion.part)} rides on {short_name(f.motion.rides_on)}, "
                           f"not the swing's part {short_name(s.part)}", source)

    def terms(self) -> dict:
        return {"fix": SWING_FIX}

    def sweep(self, assembly, *, others=(), steps=None, over=None, also=None, allow=None, name=None, source=None):
        if is_tied((self, *others)):  # W2: a tied family, swept along its free coordinates
            return tied(assembly, (self, *others), steps=steps, over=over, also=also, allow=allow, name=name,
                        source=source)
        if any(o.word != "follower" for o in others):  # slides, swings and linkages together
            return mixed(assembly, (self, *others), steps=steps, also=also, name=name, source=source)
        alone = None if others else carried(assembly, self, steps=steps, also=also, name=name, source=source)
        return alone or build(assembly, (self, *others), steps=steps, also=also, name=name, source=source)


class FollowerKind(_Kind):
    """A `mech.Follower`: no coordinate of its own; one dependent body the kernel solves against its swing at each
    pose, touching what it rides on."""

    word = "follower"

    def coordinates(self) -> tuple:
        return ()

    def bodies(self) -> tuple:
        return (Body(leaf_parts(self.motion.moving), None, True),)

    def moves(self, values) -> Moved:
        return Moved("", (), (self.motion,))

    def rates(self) -> tuple:
        return (None,)

    def declared(self) -> tuple:
        return tuple(self.motion.moving)

    def touching(self) -> tuple:
        """Its units and the part it rides on (the swing's)."""
        f = self.motion
        return tuple((m, f.rides_on) for m in leaf_parts(f.moving))

    def sweep(self, assembly, **_):
        raise MechanismError("a follower is swept with the swing it rides on: mech.turns_ok(self, [swing, follower])")


class LinkageKind(_Kind):
    """A `mech.Linkage`: one coordinate, its drive in deg (a pin's) or mm (a slide's); a body per moving link, dependent but the one the drive
    turns against the ground."""

    word = "linkage"
    posed = True

    def _links(self) -> tuple:
        return tuple(link for link in self.motion.links if link is not self.motion.ground)

    def coordinates(self) -> tuple:
        lk = self.motion
        return (Coordinate(lk.name, lk.lo, lk.hi, lk.at, lk.unit, LINKAGE_STEPS),)

    def bodies(self) -> tuple:
        lk = self.motion
        pin = lk.drive
        driven = pin.b if pin.a is lk.ground else pin.a if pin.b is lk.ground else None
        return tuple(Body(leaf_parts(lk.members(link)), 0, link is not driven) for link in self._links())

    def moves(self, values) -> Moved:
        """Every link at its solved pose for drive value a (`Linkage.moves`)."""
        lk, (a,) = self.motion, values
        return Moved(lk.label(round(a, 6)), lk.moves(a), (lk,))

    def rates(self) -> tuple:
        """`Linkage.rates` (per fraction of the range) per unit of the drive (a degree, or a mm of a slide's)."""
        lk = self.motion
        rates, span = lk.rates(), lk.hi - lk.lo
        plane = (lk.origin, lk.n, lk.frame)
        return tuple(Rate(math.degrees(rates[id(link)][0]) / span, rates[id(link)][1] / span, plane=plane)
                     for link in self._links())

    def base(self) -> tuple:
        """Its ground: a linkage grounded on a link another moves (the lamp's upper arm on its elbow block) rides it."""
        return leaf_parts((self.motion.ground,))

    def anchored(self) -> tuple:
        """The parts carried with its ground (its pins' bolts there), which go where the ground goes."""
        return leaf_parts(self.motion.members(self.motion.ground))

    def touching(self) -> tuple:
        """A pin's bolts and the link they turn in, a catch's parts and a slide's guides: never swept. (Its `rides`
        pairs are swept, but where they bear: `bearing`.)"""
        lk = self.motion
        out = [(bolt, u) for pin in lk.pins for bolt in leaf_parts(pin.bolts) for u in leaf_parts(lk.members(pin.b))]
        out += [p for c in lk.catches for x, y in c.parts for p in _pairs(x, y)]
        out += [p for s in lk.slides for x, y in s.guides for p in _pairs(x, y)]
        return tuple(out)

    def bearing(self) -> tuple:
        """Its `rides` pairs, each way round: swept, but forgiven at the run of touching samples at a range end
        (`RigidSweep.bears`)."""
        return tuple(p for x, y in self.motion.rides for a, b in _pairs(x, y) for p in ((a, b), (b, a)))

    def joints(self) -> tuple:
        """Its pins with a `bolt=`, held to both their links (`pin_seats.held`)."""
        return ((PINS, self.motion),) if any(p.bolts for p in self.motion.pins) else ()

    def check_args(self, given: dict, source) -> None:
        _refuse(given, (*ALL, "allow"), "turns of a linkage takes no {what}: it sweeps the whole range (Linkage "
                "range=), mech.turns_ok(self, linkage)", source)

    sections = ("links", "moving_still", "also", "belts")
    names_also = False
    empty = "turns: a linkage with nothing to sweep its links against"

    def declared(self) -> tuple:
        return tuple(self.motion.moving)

    def groups(self) -> tuple:
        """Every link's units, the ground's among them, in the linkage's order: each swept against the later ones."""
        lk = self.motion
        return tuple(leaf_parts(lk.members(link)) for link in lk.links)

    def check_parts(self, assembly, others, source) -> None:
        lk = self.motion
        named_moving(assembly, tuple(lk.moving) + (lk.ground,), "linkage", source, motion=lk)

    def terms(self) -> dict:
        return {"fix": LINKAGE_FIX}

    def sweep(self, assembly, *, others=(), steps=None, over=None, also=None, allow=None, name=None, source=None):
        if is_tied((self, *others)):  # W2: a tied family, swept along its free coordinates
            return tied(assembly, (self, *others), steps=steps, over=over, also=also, allow=allow, name=name,
                        source=source)
        if others:  # slides, swings, linkages and cam drives together
            return mixed(assembly, (self, *others), steps=steps, also=also, name=name, source=source)
        alone = carried(assembly, self, steps=steps, also=also, name=name, source=source)
        return alone or build(assembly, (self,), steps=steps, also=also, name=name, source=source)


class TrainKind(_Kind):
    """A `mech.Train`: one coordinate, its input's turn in deg (a gear train's sampled over its period; a lead-screw
    or belt train's over its default sweep, the rest of its first nut's slide range from where it is built, as
    `turns_ok` sweeps it: `checks.lift_span`); a body per member with the parts it carries, dependent but the input.
    A belt link's direction is measured by the kernel (`deferred()`: the belt links, `RigidSweep.belt_links`), and
    `signed(signs)` is the train with those signs (each slide part -> +1 or -1; unsigned: `Train`'s +1)."""

    word = "train"

    def __init__(self, motion, signs=None):
        super().__init__(motion)
        self.signs = {} if signs is None else dict(signs)
        self._step = None

    @property
    def lifts(self) -> tuple:
        return train_lifts(self.motion)

    def deferred(self) -> tuple:
        return belt_links(self.motion) if self.lifts else ()

    def signed(self, signs) -> "TrainKind":
        return TrainKind(self.motion, signs)

    def coordinates(self) -> tuple:
        t, lifts = self.motion, self.lifts
        name = short_name(t.input)
        if not lifts:
            p = t.period.value
            return (Coordinate(name, 0.0, p, 0.0, "deg", GEAR_STEPS, True, p),)
        if t.slide(lifts[0]) is None:  # a nut on a screw with no slide: one turn (turns needs over=)
            return (Coordinate(name, 0.0, 360.0, 0.0, "deg", STROKE_STEPS),)
        lo, hi = sorted((0.0, lift_span(t, lifts, None, self.signs, None)))
        return (Coordinate(name, lo, hi, 0.0, "deg", STROKE_STEPS),)

    def _chains(self) -> tuple:
        t = self.motion
        return tuple((c, m) for m in self.lifts if t.slide(m) is not None for c in t.slide(m).chains)

    def bodies(self) -> tuple:
        t = self.motion
        out = tuple(Body(leaf_parts((m, *(p for p, of in t.carried if of is m))), 0, m is not t.input)
                    for m in t.members)
        chains = tuple(c for c, _ in self._chains())
        return out + ((Body(chains, 0, True),) if chains else ())

    def moves(self, values) -> Moved:
        """`turns_ok`'s own step at the input's d degrees (`checks.train_step`), belts by `signs`."""
        (d,) = values
        if self._step is None:
            self._step = train_step(self.motion, self.signs)
        return Moved(*self._step(d), (self.motion,))

    def rates(self) -> tuple:
        t = self.motion

        def rate(m):
            v = abs(t.motion(m, 1 * deg).value)
            return Rate(v, 0.0) if t.kind(m) == "turn" else Rate(0.0, v)

        out = tuple(rate(m) for m in t.members)
        return out + ((Rate(0.0, rate(self._chains()[0][1]).shift / 2),) if self._chains() else ())

    def _ridden(self) -> tuple:
        t = self.motion
        return leaf_parts((*t.rides, *dict.fromkeys(d for d in (t.driver(m) for m in self.lifts) if d is not None)))

    def rides(self) -> tuple:
        return self._ridden()

    def touching(self) -> tuple:
        t = self.motion
        lifted = leaf_parts((*self.lifts, *(p for p, of in t.carried if of in self.lifts)))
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
