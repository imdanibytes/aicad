"""Gear trains (G2a spec §3.4): pairs chained through shared shafts, as a value over the assembly's child parts.
Pure Python. The first link's a is the input, an angle; every member's motion follows: a gear's or a worm's turn
(deg) about its own axis, a rack's travel (mm) along its own x, a lead screw's nut's lift (mm) along its screw's axis
(D1: `LeadScrewPair`, its b a part or a `Slide`). `poses(input)` places every member by its link's
own placement, `turns(self, train)` proves the whole train turns.

    train = mech.Train([(drive, self.worm, self.wheel), (rack, self.pinion, self.rack, -90 * deg)],
                       same_shaft=[(self.wheel, self.pinion, 6 * mm)])
    train.ratio                         # the last member's motion per input turn: mm of rack per worm turn
    train.per_turn(self.rack, of=self.wheel)    # 113.1mm of rack per wheel turn
    poses = train.poses(train.input_at(self.rack, self.slide))   # the rack's origin at x = slide
    self.worm.on(self.worm_axis, turn=poses[self.worm].turn)
    self.wheel.at(poses[self.wheel])

Positions and changes: `poses(a)` and `input_at(member, position)` are where members are (a rack's origin along
its travel, a gear's turn); `motion(member, a)` and `input_for(member, change)` are how far they move. At input 0
the members are not at 0: the pairs' phases put them there (the probe's rack at 30.16mm)."""
import math
from dataclasses import dataclass

from aicad.checks import short_name
from aicad.core.part import Part, PartPattern
from aicad.core.pattern import Pose
from aicad.core.units import Quantity, deg, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.mesh import Mesh
from aicad.kits.mech.rack import RackSpec
from aicad.kits.mech.slide import Exported, LeadScrewPair, Slide, expand
from aicad.kits.mech.spec import GearError
from aicad.kits.mech.worm import WormPair
from aicad.core.part_fields import optional


def _belt_class():
    from aicad.kits.mech.belt import Belt  # belt imports nothing of this module; imported late, as parts are

    return Belt


def pair_relation(pair, source=None, a=None) -> tuple[str, float, float, Quantity]:
    """How b follows a in `pair`: `(kind, factor, period deg of a, module)`: "turn" b's turn per degree of a's
    (an external pair −z_a/z_b, a ring +z_a/z_b, a worm's wheel −h·z1/z2); "travel" a rack's mm per radian of
    a's turn (its pitch radius); "lift" a lead screw's nut, mm along the screw's own axis per radian (D1:
    −h·lead/2π); "belt" a belt link's slide, mm along its direction per radian of the pulley `a` (its pitch
    radius; G2b; with no `a`, the belt's first loaded pulley; along the slide's +: the real direction depends on the
    layout, which only the kernel reads, so `turns` measures it at build). The period is one tooth of a (a rack's
    pitch too, a belt pulley's groove), a worm's whole lead, a lead screw's turn. The module is a gear pair's, a worm's axial one
    (a lead screw's and a belt's None: no gear teeth to slack)."""
    if isinstance(pair, LeadScrewPair):
        h = 1.0 if pair.hand == "right" else -1.0
        return "lift", -h * pair.lead.value / (2 * math.pi), 360.0, None
    if isinstance(pair, _belt_class()):  # G2b: the slide moves the driving pulley's pitch radius per radian
        pulley = a if a is not None else next((w.part for w in pair.wraps if w.spec.loaded), None)
        if pulley is None:
            from aicad.kits.mech.belt import BeltError

            raise BeltError(f"{short_name(pair)} has no Pulley among its wraps, so nothing drives it: a belt link's a "
                            f"is the Pulley that drives the belt, (self.belt, self.pulley, slide)", source=source)
        return "belt", pulley.spec.pd.value / 2, 360.0 / pulley.spec.teeth, None
    if isinstance(pair, WormPair):
        h = 1.0 if pair.hand == "right" else -1.0
        return "turn", -h * pair.starts / pair.wheel_teeth, 360.0, pair.module
    if isinstance(pair, Mesh):
        period = 360.0 / pair.a.teeth
        if pair.rack:
            return "travel", pair.travel_per_turn.value / (2 * math.pi), period, pair.a.module
        sign = 1.0 if pair.internal else -1.0
        return "turn", sign * pair.a.teeth / pair.b.teeth, period, pair.a.module
    raise GearError(f"turns mesh takes a mech.Mesh (a gear or rack pair), a mech.WormPair, a mech.LeadScrewPair or "
                    f"a mech.Belt, got {value_text(pair)}", source=source)


def _spec(member):
    """A member's `spec` param (a pattern's prototype's), or None."""
    part = member.prototype if isinstance(member, PartPattern) else member
    return optional(part, "spec") if isinstance(part, Part) else None


def order_fault(pair, a, b) -> str | None:
    """Why `a` and `b` are the wrong way round for `pair`, where the kit's parts make their roles known, else None
    (swapped, a sweep turns the rack about its own z and fails `gear-interference` with advice
    to re-place parts placed right). A rack pair's rack is b: a part whose `spec` is a `RackSpec` (a `Rack`, a
    `RackPiece`); a worm pair's worm is a (`Worm`), its wheel b (`WormWheel`); a gear pair's members carry its
    specs in its order (a part whose `spec` is the mesh's b given as a, and b's its a)."""
    from aicad.kits.mech.parts import Worm, WormWheel  # parts imports nothing of this module

    if isinstance(pair, WormPair):
        if isinstance(a, WormWheel) or isinstance(b, Worm):
            return "a worm pair's worm is a and its wheel b: the worm first"
        return None
    if isinstance(pair, _belt_class()):  # G2b: the pulley that drives the belt is a
        if not any(w.spec.kind == "pulley" and w.part is a for w in pair.wraps):
            return (f"a belt link's a is one of its Pulleys, the one that drives it "
                    f"({short_name(a) if isinstance(a, Part) else value_text(a)} is not)")
        return None
    if isinstance(pair, LeadScrewPair):
        from aicad.kits.mech.catalogue.ballscrews import BallNut, BallScrew
        from aicad.kits.mech.catalogue.screws import FlangeNut, LeadScrew

        if isinstance(a, (FlangeNut, BallNut)) or isinstance(b, (LeadScrew, BallScrew)):
            kind = "ball" if pair.kind == "ball" else "lead"
            return f"a {kind} screw pair's screw is a and its nut b: the screw first"
        return None
    if not isinstance(pair, Mesh):
        return None
    if pair.rack:
        if isinstance(_spec(a), RackSpec):
            return "a rack pair is Mesh(pinion, rack): the pinion first"
        return None
    sa, sb = _spec(a), _spec(b)
    if pair.a != pair.b and sa == pair.b and sb == pair.a:
        return f"the pair is Mesh({pair.a.label}, {pair.b.label}): its a ({pair.a.label}) first"
    return None


def _pair_name(pair) -> str:
    if isinstance(pair, LeadScrewPair):
        return "lead"
    if isinstance(pair, _belt_class()):
        return "belt"
    return "drive" if isinstance(pair, WormPair) else "rack" if pair.rack else "mesh"


class _Poses(dict):
    """`Train.poses`' result: each member's Pose; a belt link's slide (G2b) is not posed, and asking for it is
    `bad-gear`, naming why."""

    unplaced: set = frozenset()
    source = None

    def __missing__(self, member):
        if member in self.unplaced:
            raise GearError(f"Train.poses: {short_name(member)} is a belt link's slide, where you place it, not a pose "
                            f"of its pulley: read its motion (train.motion, train.input_for) and place the carriage "
                            f"yourself (its Slide's at=)", source=self.source)
        raise GearError(f"Train.poses: {short_name(member) if isinstance(member, Part) else value_text(member)} is "
                        f"not a member of the train: its members are its links' a and b and the same_shaft parts",
                        source=self.source)


@dataclass(frozen=True, eq=False)
class TrainLink:
    """One pair of a `Train`: `pair` (a `Mesh` of gears or a rack, a `WormPair`), its driving member `a` and
    driven member `b` (child parts), b in direction `at` from a."""

    pair: object
    a: Part
    b: Part
    at: Quantity


class Train(Exported):
    """`mech.Train([(pair, a, b), (pair, a, b, at), ...], same_shaft=[(x, y), (x, y, n), ...])` (G2a spec §3.4):
    each link a pair (`Mesh` of gears or a rack, `WormPair`: a the worm) and its two child parts, b in direction
    `at` from a (default 0deg); each `same_shaft` item two members on one shaft, y `n` along it from x. The first
    link's a is the input. Refusals are `bad-gear`, at the line: a member no link reaches from the input, a rack
    that drives a link, a member driven two ways that disagree.

    `carried=[(part, member), ...]`: child parts fixed to a member, moved with it by `turns` (a
    carriage jointed to the rack's `back` port, a screw in that carriage); `poses` does not place them (place them
    on the member, `joint(self.rack.back, self.carriage.mount)`).

    `turns(self, train)` sweeps each link's two members against each other, not members of different links
    (`turns(..., also=[(x, y)])` adds pairs, at least one of each moving: a member or a carried part).

    A lead screw (D1 spec §4): `(mech.LeadScrewPair(self.screw, self.nut), self.screw, self.nut)` is a lift link,
    its nut lifted along the screw's axis (`kind` `"lift"`); its b may be a `mech.Slide` (its part the member, moved
    along the slide's direction; its carried parts carried by it, its rides the train's). `carried` items may name
    a part pattern (each instance carried); `rides=[self.rods]` are parts the moving ones touch by design, never
    swept against them. `turns(self, train, over=60*mm)` sweeps a lead-screw train over the nut's stroke.

    A belt (G2b): `(self.belt, self.pulley, mech.Slide(self.carriage, ...))` is a belt link, its a the `Pulley` that
    drives the belt, its b always a `Slide`: the slide's part moves the pulley's pitch radius per radian along the
    slide's direction (`kind` `"belt"`; a 20T GT2 pulley: 40mm a turn). Its direction is resolved at build: which
    way a + turn moves the carriage depends on the wraps' senses and the clamps' runs, which only the evaluated
    layout shows, so `motion`, `per_turn` and `input_for` give a belt member's motion along the slide's + (its size,
    not its sign), and `turns` measures the sign, names it in its message and labels its steps by it. `turns`
    re-solves the belt's band at every step of the stroke; `poses` places every member but a belt link's slide
    (place the carriage yourself, by its Slide's `at`).

    `frame=` (loads from the model, 2026-10-28): a `Datum.frame` of the assembly (or a `Datum.axial`) the train's own
    axes are laid in: its poses' (u, v, n) along the frame's u, v and n, each member's own z along n, the input on
    the frame's origin. `train.place(poses)` places every posed member through it (`.at(..., axis=)`), and
    `train.put(part, pose)` one part (a member, or a part built in a member's axes: a spacer, a coupling's key).
    Without a frame the train's axes are the assembly's, and `put` is `part.at(pose)`."""

    port_name = "drive"  # not "train": an axis' train() method makes one, and self.axis.train would find it

    def __init__(self, links, same_shaft=(), carried=(), rides=(), frame=None):
        source = caller_source()
        self.layout = frame
        self.layout_axes = train_axes(frame, source)
        if not isinstance(links, (list, tuple)) or not links:
            raise GearError(f"Train takes a list of links (pair, a, b) or (pair, a, b, at), got {value_text(links)}",
                            source=source)
        made, slid = [], []
        for item in links:
            if not isinstance(item, tuple) or len(item) not in (3, 4):
                raise GearError(f"a Train link is (pair, a, b) or (pair, a, b, at), got {value_text(item)}",
                                source=source)
            pair, a, b, *rest = item
            belt = isinstance(pair, _belt_class())
            if isinstance(b, Slide):
                if not isinstance(pair, LeadScrewPair) and not belt:
                    raise GearError(f"a Train link's b is a Slide only for a lead screw or a belt: "
                                    f"(mech.LeadScrewPair(...), self.screw, slide), (self.belt, self.pulley, slide), "
                                    f"got {value_text(item)}", source=source)
                slid.append(b)
                b = b.part
            elif belt:
                raise GearError(f"a belt link drives a Slide: (self.belt, self.pulley, mech.Slide(self.carriage, "
                                f"...)), got {value_text(item)}", source=source)
            if belt and pair.closed:
                raise GearError(f"a belt link drives its slide by the belt's clamps, and a closed belt has none: give "
                                f"{short_name(pair)} ends=(self.carriage.clamp_a, self.carriage.clamp_b), or drive the "
                                f"slide another way", source=source)
            if belt and not {id(p) for p in pair.end_owners} & {id(p) for p in slid[-1].moving}:
                owners = ", ".join(short_name(p) for p in pair.end_owners)
                raise GearError(f"a belt link's slide moves the part that holds the belt's clamps ({owners}), or "
                                f"carries it: mech.Slide(self.{short_name(pair.end_owners[0])}, ...), got a slide of "
                                f"{short_name(slid[-1].part)}", source=source)
            if (not isinstance(pair, (Mesh, WormPair, LeadScrewPair, _belt_class())) or not isinstance(a, Part)
                    or not isinstance(b, Part)):
                raise GearError(f"a Train link is (a Mesh, WormPair, LeadScrewPair or Belt, a child part, a child "
                                f"part), got {value_text(item)}", source=source)
            if a is b:
                raise GearError(f"a Train link's a and b are both {short_name(a)}: give the two members that mesh",
                                source=source)
            fault = order_fault(pair, a, b)
            if fault and belt:  # a belt link's members are not a swapped pair: name its pulleys
                pulleys = [w.part for w in pair.wraps if w.spec.kind == "pulley"]
                raise GearError(f"a Train link is (belt, pulley, slide): {fault}: (self.{short_name(pair)}, "
                                f"{' or '.join(f'self.{short_name(p)}' for p in pulleys) or 'a Pulley it wraps'}, "
                                f"slide)", source=source)
            if fault:
                raise GearError(f"a Train link is (pair, a, b): {fault}, ({_pair_name(pair)}, self.{short_name(b)}, "
                                f"self.{short_name(a)}{', at' if rest else ''})", source=source)
            at = require(rest[0], "angle", "Train link at", source) if rest else 0 * deg
            made.append(TrainLink(pair, a, b, at))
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
        relations = [pair_relation(link.pair, source, link.a) for link in made]
        self._relations = tuple(relations)
        self._factors: dict = {self.input: ("turn", 1.0)}  # member -> (kind, motion per degree / radian of input)
        for _ in range(len(made) + len(shafts)):
            for link, (rel, factor, _, _) in zip(made, relations):
                if link.a in self._factors:
                    kind, f = self._factors[link.a]
                    if kind != "turn":
                        what = {"travel": "a rack", "lift": "a lead screw's nut"}.get(kind, "a belt's carriage")
                        raise GearError(f"Train: {short_name(link.a)} is {what}, and {what} drives nothing: start a "
                                        f"link from a gear, a worm, a lead screw or a belt's pulley", source=source)
                    self._reach(link.b, (rel, f * factor), source)
            for x, y, _ in shafts:
                if x in self._factors:
                    self._reach(y, self._factors[x], source)
                elif y in self._factors:
                    self._reach(x, self._factors[y], source)
        everyone = [m for link in made for m in (link.a, link.b)] + [m for x, y, _ in shafts for m in (x, y)]
        for m in everyone:
            if m not in self._factors:
                raise GearError(f"Train: {short_name(m)} is reached from no link of the input "
                                f"{short_name(self.input)}: link it, or put it on a shaft with a member "
                                f"(same_shaft=[(x, y)])", source=source)
        self.members = tuple(dict.fromkeys(everyone))
        if not isinstance(carried, (list, tuple)):
            raise GearError(f"Train carried takes a list of (part, member), got {value_text(carried)}", source=source)
        if not isinstance(rides, (list, tuple)):
            raise GearError(f"Train rides takes a list of child parts (rides=[self.rods]), got {value_text(rides)}",
                            source=source)
        self._slides = {slide.part: slide for slide in slid}  # a slide's member moves along its direction
        items = []
        for item in carried:
            if (not isinstance(item, tuple) or len(item) != 2 or not isinstance(item[0], (Part, PartPattern))
                    or not isinstance(item[1], Part)):
                raise GearError(f"a carried item is (part, member): a child part fixed to a train member, like "
                                f"(self.carriage, self.rack), got {value_text(item)}", source=source)
            items.extend((part, item[1]) for part in expand((item[0],), "Train carried", source))
        items += [(part, slide.part) for slide in slid for part in slide.carried]
        held: dict = {}
        for part, member in items:
            if member not in self._factors:
                raise GearError(f"Train carried: {short_name(member)} is not a member of the train: a part is "
                                f"carried by a member (a rack, a gear)", source=source)
            if part in self._factors:
                raise GearError(f"Train carried: {short_name(part)} is a member of the train already: it moves "
                                f"with its link", source=source)
            if part in held and held[part] is not member:
                raise GearError(f"Train carried: {short_name(part)} is carried by {short_name(held[part])} and "
                                f"{short_name(member)}: give it one carrier", source=source)
            held[part] = member
        self.carried = tuple(held.items())
        self.rides = tuple(dict.fromkeys(expand(rides, "Train rides", source)
                                         + tuple(p for slide in slid for p in slide.rides)))
        # the longest link period in input degrees: a link's own period over its a's turn per input degree
        self._period = max(period / abs(self._factors[link.a][1]) for link, (_, _, period, _) in zip(made, relations))

    @property
    def moving(self) -> tuple:
        return (*self.members, *(part for part, _ in self.carried))

    @property
    def part(self):
        """The input: its assembly's axes are the train's (`Exported.frame`)."""
        return self.input

    def ported_parts(self) -> tuple:
        """`Exported.ported_parts`, and the drag chains on the slides its links drive (as a Slide's own
        export names them): a motion port's assembly holds them as its own children too."""
        return tuple(dict.fromkeys((*super().ported_parts(), *(c for s in self._slides.values() for c in s.chains))))

    def pair_parts(self) -> tuple:
        """Each screw pair's own parts (its screw, nut, supports and coupler): an exported Train vouches for them in
        its parent's drives, as for a belt link's band (audit I11). Not in `ported_parts`: a support may
        sit in a child sub-assembly that exports it, and the Train is still this assembly's to export."""
        pairs = (p for link in self.links if isinstance(link.pair, LeadScrewPair) for p in link.pair.parts)
        return tuple(dict.fromkeys(pairs))

    def _reach(self, member, factor, source) -> None:
        old = self._factors.get(member)
        if old is not None and (old[0] != factor[0] or abs(old[1] - factor[1]) > 1e-12 * max(1.0, abs(old[1]))):
            raise GearError(f"Train: {short_name(member)} is driven two ways that disagree", source=source)
        self._factors[member] = factor

    def __repr__(self) -> str:
        return f"Train({', '.join(short_name(m) for m in self.members)})"

    def kinematics(self):
        """The train as an `aicad.mechanism.MotionKind` (`kits.mech.kinds.TrainKind`): its coordinates, bodies and
        poses, and its `turns` sweep."""
        # lazily: kinds imports mech.checks, which imports this module
        from aicad.kits.mech.kinds import TrainKind

        return TrainKind(self)

    def _factor(self, member, source):
        if member not in self._factors:
            raise GearError(f"{short_name(member) if isinstance(member, Part) else value_text(member)} is not a "
                            f"member of {self!r}", source=source)
        return self._factors[member]

    def kind(self, member) -> str:
        """`"travel"` for a rack (its motion in mm along its own x), `"lift"` for a lead screw's nut (mm along its
        screw's own z, or its `Slide`'s direction), `"belt"` for a belt link's slide (mm along its `Slide`'s
        direction, G2b), else `"turn"` (deg about its own z)."""
        return self._factor(member, caller_source())[0]

    def driver(self, member):
        """The screw of a lift member's link (its frame is the nut's lift axis), else None (a belt's pulley is
        swept, not ridden)."""
        for link in self.links:
            if link.b is member and isinstance(link.pair, LeadScrewPair):
                return link.a
        return None

    def belt_pulleys(self) -> tuple:
        """The pulleys that drive a belt link (G2b): solids of revolution, so a stroke leaves their turn out."""
        return tuple(link.a for link in self.links if isinstance(link.pair, _belt_class()))

    def along(self, member) -> tuple | None:
        """A lift member's direction (a unit vector in the assembly's axes) when its link's b is a `Slide`, else
        None (a nut lifts along its screw's own z)."""
        slide = self._slides.get(member)
        return None if slide is None else slide.vector

    def slide(self, member):
        """The `Slide` a lift member was given as (its link's b), else None: its range bounds `turns`' stroke."""
        return self._slides.get(member)

    @property
    def period(self) -> Quantity:
        """`turns(self, train)`'s default sweep, in input degrees: the longest link's mesh period (a tooth of its
        a, a rack's pitch, a worm's lead) at the input. The probe's slide: a worm lead is 360deg, a pinion tooth on
        the rack 15deg × 30 = 450deg: 450deg."""
        return self._period * deg

    def per_turn(self, member, of=None):
        """`member`'s motion per turn of `of` (default the input): a rack's mm (a Quantity), else turns (a float,
        negative when it turns the other way)."""
        source = caller_source()
        kind, f = self._factor(member, source)
        base_kind, base = self._factor(of if of is not None else self.input, source)
        if base_kind != "turn":
            what = {"travel": "a rack", "lift": "a lead screw's nut"}.get(base_kind, "a belt's carriage")
            raise GearError(f"per_turn of: {short_name(of)} is {what}, which travels: give a member that turns",
                            source=source)
        if kind != "turn":
            return f / base * 2 * math.pi * mm
        return f / base

    @property
    def ratio(self):
        """The last link's b per turn of the input (`per_turn`): turns, or a rack's mm."""
        return self.per_turn(self.links[-1].b)

    def motion(self, member, input_angle) -> Quantity:
        """How far `member` moves, its turn (deg) or travel (mm), as the input turns `input_angle`: a change, not
        a position (`poses` gives those). A belt link's slide (G2b): along the slide's + whatever the layout (its
        direction is resolved at build: `turns`' message names it)."""
        source = caller_source()
        a = require(input_angle, "angle", "Train.motion input_angle", source).value
        kind, f = self._factor(member, source)
        return f * a * deg if kind == "turn" else f * math.radians(a) * mm

    def input_for(self, member, change) -> Quantity:
        """The input turn that moves `member` by `change` (a turn, or a rack's travel), from wherever it is: a
        change, as `over=` takes (`turns(self, train, over=train.input_for(self.rack, 150*mm))`). For a position,
        `input_at`. A belt link's slide (G2b): the turn's size, its sign along the slide's + (resolved at build;
        `turns(..., over=change)` takes the carriage's change itself and measures the turn)."""
        source = caller_source()
        kind, f = self._factor(member, source)
        value = require(change, "angle" if kind == "turn" else "length", "Train.input_for change", source).value
        return (value / f if kind == "turn" else math.degrees(value / f)) * deg

    def input_at(self, member, position) -> Quantity:
        """The input turn that puts `member` at `position`, as `poses` reads it: a gear's or a worm's turn; a rack's
        origin along its travel (its own x: the pose's u for a rack running along +x, at=-90deg). Input 0 is not
        position 0: the pairs' phases place the members (the probe's rack starts 30.16mm along)."""
        source = caller_source()
        kind, f = self._factor(member, source)
        if kind == "belt":
            raise GearError(f"Train.input_at: {short_name(member)} is a belt link's slide, placed where its Slide's "
                            f"at= puts it, not by its pulley's turn: train.input_for({short_name(member)}, change) gives "
                            f"the turn for a change (its direction resolved at build)", source=source)
        value = require(position, "angle" if kind == "turn" else "length", "Train.input_at position", source).value
        start = self._position(self.poses(0 * deg)[member], kind, self.along(member))
        return (((value - start) / f) if kind == "turn" else math.degrees((value - start) / f)) * deg

    @staticmethod
    def _position(pose: Pose, kind: str, along=None) -> float:
        if kind == "turn":
            return pose.turn.value
        if kind == "lift":  # a nut's change along its screw's axis, a slide's along its direction
            if along is not None:
                return sum(c * a for c, a in zip((pose.u.value, pose.v.value, pose.n.value), along))
            return pose.n.value
        t = math.radians(pose.turn.value)
        return pose.u.value * math.cos(t) + pose.v.value * math.sin(t)

    def poses(self, input_angle) -> dict:
        """Every member's Pose at the input's turn `input_angle`: the input `Pose(0, 0, 0, input_angle)` (a worm's
        turn, for `.on(pair.worm_frame(), turn=...)`); each link's b where its pair puts it for a's turn (a gear
        or rack `pose_b(a's turn, at)` from a's position; a worm's wheel `pose_wheel(worm's turn, at)`, at the
        pair's layout origin); a lead screw's nut its screw's pose lifted along z by its lift (a `Slide` member
        along the slide's direction, D1); a same-shaft member at its partner's (u, v), n further along, the same
        turn. A turn is whole, never reduced mod 360deg: a rack's place reads its pinion's whole turn.

        The layout assumes the input at the train's frame's origin, its axis along the frame's n (`frame=`; by
        default the assembly's origin and z; a worm: on its pair's `worm_frame()`; `place`/`put` place through it); a lead screw runs along the assembly's z, so its nut's lift is along z (a `Slide` b's
        along its own direction). A worm reached through a shaft has no Pose here (its axis lies across its partner's):
        `bad-gear`, make the worm the input. A belt link's slide (G2b) is not posed: its Slide's at= places it, and
        asking the result for it is `bad-gear`, naming that."""
        source = caller_source()
        a0 = require(input_angle, "angle", "Train.poses input_angle", source)
        for link in self.links:
            if isinstance(link.pair, WormPair) and link.a is not self.input:
                raise GearError(f"Train.poses: the worm {short_name(link.a)} is driven through a shaft, and a worm's "
                                f"place is its pair's worm_frame(), across its partner's axis, not a Pose: make the "
                                f"worm the train's input (its first link's a)", source=source)
        out = _Poses({self.input: Pose(0 * mm, 0 * mm, 0 * mm, a0)})
        out.unplaced = {link.b for link in self.links if isinstance(link.pair, _belt_class())}
        out.source = source
        for _ in range(len(self.links) + len(self.shafts)):
            for link, (_, factor, _, _) in zip(self.links, self._relations):
                if isinstance(link.pair, _belt_class()):
                    continue  # a belt link's slide is placed by its Slide, not posed (G2b)
                if link.a in out and link.b not in out:
                    pa = out[link.a]
                    if isinstance(link.pair, WormPair):  # pose_wheel's turn at the worm's 0, then followed whole
                        p0 = link.pair.pose_wheel(0 * deg, at=link.at, n=pa.n)
                        out[link.b] = Pose(p0.u, p0.v, p0.n, (p0.turn.value + factor * pa.turn.value) * deg)
                    elif isinstance(link.pair, LeadScrewPair):  # a change along the axis (a slide's direction)
                        lift = factor * math.radians(pa.turn.value)
                        du, dv, dn = self.along(link.b) or (0.0, 0.0, 1.0)
                        out[link.b] = Pose(pa.u + lift * du * mm, pa.v + lift * dv * mm, pa.n + lift * dn * mm,
                                           0 * deg)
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

    def put(self, part, pose: Pose) -> Part:
        """Place `part` at `pose` in the train's frame (`frame=`): its origin at the pose's (u, v, n) along the
        frame's axes, its own z along the frame's n, its own x the frame's u turned `pose.turn` about n. Without a
        frame, `part.at(pose)`. Returns the part."""
        source = caller_source()
        if not isinstance(part, Part):
            raise GearError(f"Train.put places a child part, got {value_text(part)}", source=source)
        if not isinstance(pose, Pose):
            raise GearError(f"Train.put takes a Pose (train.poses(a)[member]), got {value_text(pose)}", source=source)
        if self.layout is None:
            return part.at(pose)
        x, y, z, axis, turn = placed_at(self.layout_axes, pose)
        return part.at(x * mm, y * mm, z * mm, turn=turn * deg, axis=axis)

    def place(self, poses) -> None:
        """Place every member `poses` holds (`train.poses(a)`) and that is not placed yet, by `put`: a worm (its
        place is its pair's `worm_frame()`) and a belt link's slide (its Slide's at=) are left to you, as are the
        members you placed yourself."""
        source = caller_source()
        if not isinstance(poses, dict):
            raise GearError(f"Train.place takes train.poses(a), got {value_text(poses)}", source=source)
        worms = {link.a for link in self.links if isinstance(link.pair, WormPair)}
        for member in self.members:
            if member in worms or not dict.__contains__(poses, member) or member.__dict__.get("_placed_by"):
                continue
            self.put(member, dict.__getitem__(poses, member))


def train_axes(frame, source) -> tuple:
    """`(origin, u, v, n)` (mm, unit vectors in the assembly's axes) of a Train's `frame=`: None (the assembly's
    own), or a `Datum.frame` on the assembly's origin (its `at`, its normal and the face-frame rule's u and v,
    turned), a `Datum.axial` among them. A datum on a face or another datum is refused: give the frame its at=."""
    from aicad.core.datums import Datum

    if frame is None:
        return (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    if not isinstance(frame, Datum) or getattr(frame, "kind", None) != "frame" or frame.ref is not None:
        raise GearError(f"Train frame is a Datum.frame(at=(x, y, z), normal=..., turn=...) of the assembly (on its "
                        f"origin; a Datum.axial too), the frame the train's own axes lie in, got {value_text(frame)}",
                        source=source)
    n = frame.normal
    length = math.sqrt(sum(c * c for c in n))
    n = tuple(c / length for c in n)
    up = (0.0, 1.0, 0.0) if abs(n[2]) > 0.9 else (0.0, 0.0, 1.0)  # the face-frame rule (kernel.frames._axes)
    u = (up[1] * n[2] - up[2] * n[1], up[2] * n[0] - up[0] * n[2], up[0] * n[1] - up[1] * n[0])
    length = math.sqrt(sum(c * c for c in u))
    u = tuple(c / length for c in u)
    v = (n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0])
    a = math.radians(frame.turn)
    c, s = math.cos(a), math.sin(a)
    u, v = tuple(c * x + s * y for x, y in zip(u, v)), tuple(-s * x + c * y for x, y in zip(u, v))
    return tuple(float(c) for c in frame.at), u, v, n


_NAMED = {(1.0, 0.0, 0.0): "+x", (-1.0, 0.0, 0.0): "-x", (0.0, 1.0, 0.0): "+y", (0.0, -1.0, 0.0): "-y",
          (0.0, 0.0, 1.0): "+z", (0.0, 0.0, -1.0): "-z"}


def placed_at(axes, pose: Pose) -> tuple:
    """`(x, y, z, axis, turn)` for `.at(x, y, z, turn=, axis=)` that puts a part at `pose` in the frame `axes`
    (`train_axes`'): the origin along the frame's axes, its own z along n, its own x the frame's u turned
    `pose.turn` about n (the turn measured from `axis_frame(n)`'s own x)."""
    from aicad.core.placement import axis_frame

    o, u, v, n = axes
    pu, pv, pn, turn = pose.mm()
    at = tuple(o[k] + pu * u[k] + pv * v[k] + pn * n[k] for k in range(3))
    key = tuple(round(c, 12) + 0.0 for c in n)
    axis = _NAMED.get(key, n)
    x0, y0, _ = axis_frame(axis)
    phi = math.degrees(math.atan2(sum(a * b for a, b in zip(u, y0)), sum(a * b for a, b in zip(u, x0))))
    return at[0], at[1], at[2], axis, phi + turn
