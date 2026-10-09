"""Gear trains (G2a spec §3.4): pairs chained through shared shafts, as a value over the assembly's child parts.
Pure Python. The first link's a is the input, an angle; every member's motion follows: a gear's or a worm's turn
(deg) about its own axis, a rack's travel (mm) along its own x. `poses(input)` places every member by its link's
own placement, `turns(self, train)` proves the whole train turns.

    train = mech.Train([(drive, self.worm, self.wheel), (rack, self.pinion, self.rack, -90 * deg)],
                       same_shaft=[(self.wheel, self.pinion, 6 * mm)])
    train.ratio                         # the last member's motion per input turn: mm of rack per worm turn
    train.per_turn(self.rack, of=self.wheel)    # 113.1mm of rack per wheel turn
    poses = train.poses(train.input_for(self.rack, self.travel))
    self.worm.on(self.worm_axis, turn=poses[self.worm].turn)
    self.wheel.at(poses[self.wheel])"""
import math
from dataclasses import dataclass

from aicad.checks import short_name
from aicad.core.part import Part
from aicad.core.pattern import Pose
from aicad.core.units import Quantity, deg, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.mesh import Mesh
from aicad.kits.mech.spec import GearError
from aicad.kits.mech.worm import WormPair


@dataclass(frozen=True, eq=False)
class Link:
    """One pair of a `Train`: `pair` (a `Mesh` of gears or a rack, a `WormPair`), its driving member `a` and
    driven member `b` (child parts), b in direction `at` from a."""

    pair: object
    a: Part
    b: Part
    at: Quantity


class Train:
    """`mech.Train([(pair, a, b), (pair, a, b, at), ...], same_shaft=[(x, y), (x, y, n), ...])` (G2a spec §3.4):
    each link a pair (`Mesh` of gears or a rack, `WormPair`: a the worm) and its two child parts, b in direction
    `at` from a (default 0deg); each `same_shaft` item two members on one shaft, y `n` along it from x. The first
    link's a is the input. Refusals are `bad-gear`, at the line: a member no link reaches from the input, a rack
    that drives a link, a member driven two ways that disagree."""

    def __init__(self, links, same_shaft=()):
        from aicad.kits.mech.checks import _relation  # checks imports this module

        source = caller_source()
        if not isinstance(links, (list, tuple)) or not links:
            raise GearError(f"Train takes a list of links (pair, a, b) or (pair, a, b, at), got {value_text(links)}",
                            source=source)
        made = []
        for item in links:
            if not isinstance(item, tuple) or len(item) not in (3, 4):
                raise GearError(f"a Train link is (pair, a, b) or (pair, a, b, at), got {value_text(item)}",
                                source=source)
            pair, a, b, *rest = item
            if not isinstance(pair, (Mesh, WormPair)) or not isinstance(a, Part) or not isinstance(b, Part):
                raise GearError(f"a Train link is (a Mesh or WormPair, a child part, a child part), got "
                                f"{value_text(item)}", source=source)
            if a is b:
                raise GearError(f"a Train link's a and b are both {short_name(a)}: give the two members that mesh",
                                source=source)
            at = require(rest[0], "angle", "Train link at", source) if rest else 0 * deg
            made.append(Link(pair, a, b, at))
        if not isinstance(same_shaft, (list, tuple)):
            raise GearError(f"Train same_shaft takes a list of (x, y) or (x, y, n), got {value_text(same_shaft)}",
                            source=source)
        shafts = []
        for item in same_shaft:
            if (not isinstance(item, tuple) or len(item) not in (2, 3) or not isinstance(item[0], Part)
                    or not isinstance(item[1], Part)):
                raise GearError(f"a same_shaft item is (x, y) or (x, y, n), x and y child parts, got "
                                f"{value_text(item)}", source=source)
            x, y, *n = item
            shafts.append((x, y, require(n[0], "length", "Train same_shaft n", source) if n else 0 * mm))
        self.links, self.shafts, self.input = tuple(made), tuple(shafts), made[0].a
        relations = [_relation(link.pair, source) for link in made]
        self._relations = tuple(relations)
        self.factors: dict = {self.input: ("turn", 1.0)}  # member -> (kind, motion per degree / radian of input)
        self._period = relations[0][2]
        self.modules = tuple(r[3] for r in relations)
        for _ in range(len(made) + len(shafts)):
            for link, (rel, factor, _, _) in zip(made, relations):
                if link.a in self.factors:
                    kind, f = self.factors[link.a]
                    if kind != "turn":
                        raise GearError(f"Train: {short_name(link.a)} is a rack, and a rack drives nothing: start a "
                                        f"link from a gear or a worm", source=source)
                    self._reach(link.b, (rel, f * factor), source)
            for x, y, _ in shafts:
                if x in self.factors:
                    self._reach(y, self.factors[x], source)
                elif y in self.factors:
                    self._reach(x, self.factors[y], source)
        everyone = [m for link in made for m in (link.a, link.b)] + [m for x, y, _ in shafts for m in (x, y)]
        for m in everyone:
            if m not in self.factors:
                raise GearError(f"Train: {short_name(m)} is reached from no link of the input "
                                f"{short_name(self.input)}: link it, or put it on a shaft with a member "
                                f"(same_shaft=[(x, y)])", source=source)
        self.members = tuple(dict.fromkeys(everyone))

    def _reach(self, member, factor, source) -> None:
        old = self.factors.get(member)
        if old is not None and (old[0] != factor[0] or abs(old[1] - factor[1]) > 1e-12 * max(1.0, abs(old[1]))):
            raise GearError(f"Train: {short_name(member)} is driven two ways that disagree", source=source)
        self.factors[member] = factor

    def __repr__(self) -> str:
        return f"Train({', '.join(short_name(m) for m in self.members)})"

    def _factor(self, member, source):
        if member not in self.factors:
            raise GearError(f"{short_name(member) if isinstance(member, Part) else value_text(member)} is not a "
                            f"member of {self!r}", source=source)
        return self.factors[member]

    @property
    def period(self) -> Quantity:
        """One mesh period of the input: a tooth of its first gear (a rack's pitch), a worm's lead (360deg)."""
        return self._period * deg

    def per_turn(self, member, of=None):
        """`member`'s motion per turn of `of` (default the input): a rack's mm (a Quantity), else turns (a float,
        negative when it turns the other way)."""
        source = caller_source()
        kind, f = self._factor(member, source)
        base_kind, base = self._factor(of if of is not None else self.input, source)
        if base_kind != "turn":
            raise GearError(f"per_turn of: {short_name(of)} is a rack, which travels: give a member that turns",
                            source=source)
        if kind == "travel":
            return f / base * 2 * math.pi * mm
        return f / base

    @property
    def ratio(self):
        """The last link's b per turn of the input (`per_turn`): turns, or a rack's mm."""
        return self.per_turn(self.links[-1].b)

    def motion(self, member, input_angle) -> Quantity:
        """`member`'s turn (deg) or travel (mm) when the input has turned `input_angle` from 0."""
        source = caller_source()
        a = require(input_angle, "angle", "Train.motion input_angle", source).value
        kind, f = self._factor(member, source)
        return f * a * deg if kind == "turn" else f * math.radians(a) * mm

    def input_for(self, member, motion) -> Quantity:
        """The input's turn at which `member` has turned (or travelled) `motion`."""
        source = caller_source()
        kind, f = self._factor(member, source)
        value = require(motion, "angle" if kind == "turn" else "length", "Train.input_for motion", source).value
        return (value / f if kind == "turn" else math.degrees(value / f)) * deg

    def poses(self, input_angle) -> dict:
        """Every member's Pose at the input's turn `input_angle`: the input `Pose(0, 0, 0, input_angle)` (a worm's
        turn, for `.on(pair.worm_frame(), turn=...)`); each link's b where its pair puts it for a's turn (a gear
        or rack `pose_b(a's turn, at)` from a's position; a worm's wheel `pose_wheel(worm's turn, at)`, at the
        pair's layout origin); a same-shaft member at its partner's (u, v), n further along, the same turn. A
        turn is whole, never reduced mod 360deg: a rack's place reads its pinion's whole turn."""
        a0 = require(input_angle, "angle", "Train.poses input_angle", caller_source())
        out = {self.input: Pose(0 * mm, 0 * mm, 0 * mm, a0)}
        for _ in range(len(self.links) + len(self.shafts)):
            for link, (_, factor, _, _) in zip(self.links, self._relations):
                if link.a in out and link.b not in out:
                    pa = out[link.a]
                    if isinstance(link.pair, WormPair):  # pose_wheel's turn at the worm's 0, then followed whole
                        p0 = link.pair.pose_wheel(0 * deg, at=link.at, n=pa.n)
                        out[link.b] = Pose(p0.u, p0.v, p0.n, (p0.turn.value + factor * pa.turn.value) * deg)
                    elif link.pair.rack:  # pose_b is exact at any turn of the pinion
                        pb = link.pair.pose_b(angle_a=pa.turn, at=link.at)
                        out[link.b] = Pose(pa.u + pb.u, pa.v + pb.v, pa.n + pb.n, pb.turn)
                    else:
                        p0 = link.pair.pose_b(angle_a=0 * deg, at=link.at)
                        out[link.b] = Pose(pa.u + p0.u, pa.v + p0.v, pa.n + p0.n,
                                           (p0.turn.value + factor * pa.turn.value) * deg)
            for x, y, n in self.shafts:
                if x in out and y not in out:
                    out[y] = Pose(out[x].u, out[x].v, out[x].n + n, out[x].turn)
                elif y in out and x not in out:
                    out[x] = Pose(out[y].u, out[y].v, out[y].n - n, out[y].turn)
        return out
